# Liên kết workspace với tổ chức Atlassian

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích workspace Bitbucket Cloud và Atlassian organization có vai trò gì trong hệ sinh thái Atlassian Cloud.
2. Phân biệt liên kết workspace với tổ chức, tạo workspace trong tổ chức, quản lý người dùng tập trung và di chuyển dữ liệu.
3. Xác định hai vai trò bắt buộc: Bitbucket workspace admin và Atlassian organization admin.
4. Chọn đúng Atlassian organization trước khi liên kết, đặc biệt khi doanh nghiệp có nhiều tổ chức.
5. Thực hiện quy trình **Link Bitbucket** trong Atlassian Administration và xác minh kết quả.
6. Hiểu tác động của liên kết đối với quyền truy cập, nhóm người dùng, billing, API tokens, Pipelines, integrations và audit logs.
7. Nhận biết workspace đã được liên kết thủ công, tạo trực tiếp trong Atlassian Administration hoặc tự động liên kết.
8. Xử lý các trường hợp workspace không xuất hiện, thiếu quyền admin, đã liên kết ở tổ chức khác hoặc là personal workspace.
9. Lập checklist quản trị để hoàn tất việc liên kết có kiểm soát và có thể kiểm toán.

Bài học thuộc chương **Workspace và project** của mô-đun **COLLABORATION_BITBUCKET**. Nội dung tập trung vào Bitbucket Cloud và cách gắn một workspace hiện có vào Atlassian organization để quản trị sản phẩm, truy cập và hoạt động trong cùng hệ sinh thái Atlassian.

> **Phạm vi:** Quy trình trong bài này dành cho **Bitbucket Cloud**. Không áp dụng cho Bitbucket Data Center hoặc Bitbucket Server tự host. Nếu doanh nghiệp đang dùng Data Center, cần xử lý theo mô hình quản trị Data Center và kế hoạch Cloud migration riêng.

## 1. Hiểu workspace và Atlassian organization

### 1.1. Workspace là gì?

Trong Bitbucket Cloud, workspace là không gian cấp cao để nhóm tổ chức repositories, projects, thành viên và một số thiết lập cộng tác. Repository thuộc workspace và URL thường có dạng:

```text
https://bitbucket.org/<workspace-id>/<repository-slug>
```

Workspace giúp nhóm:

- Tập hợp repositories của một sản phẩm, nhóm hoặc đơn vị.
- Tổ chức repository theo projects.
- Quản lý thành viên, nhóm và quyền truy cập.
- Cấu hình một số thiết lập bảo mật và cộng tác ở cấp workspace.
- Theo dõi hoạt động phát triển qua commits, branches, pull requests và Pipelines.

Workspace ID xuất hiện trong URL repository. Vì vậy, workspace ID là một định danh kỹ thuật có ảnh hưởng đến liên kết và tích hợp; không nên thay đổi tùy tiện khi chỉ muốn đổi tên hiển thị.

### 1.2. Atlassian organization là gì?

Atlassian organization là phạm vi quản trị trong Atlassian Cloud. Tổ chức có thể quản lý các ứng dụng Atlassian như Jira, Confluence và Bitbucket, cùng các chức năng quản trị liên quan đến:

- Danh sách ứng dụng và subscriptions.
- Quản trị tổ chức và vai trò admin.
- Người dùng, tài khoản được quản lý và chính sách truy cập theo khả năng/plan.
- Billing và subscriptions.
- Audit logs ở phạm vi tổ chức.
- Tích hợp với identity provider (IdP), domain và Atlassian Guard khi được cấu hình.

Một công ty có thể có nhiều Atlassian organizations. Ví dụ, một tổ chức được dùng cho sản phẩm Jira/Confluence chính, một tổ chức khác được tạo trong quá trình thử nghiệm hoặc do một nhóm trước đây tự quản lý.

### 1.3. Liên kết workspace có nghĩa là gì?

Liên kết workspace là thao tác gắn một Bitbucket Cloud workspace hiện có vào một Atlassian organization. Sau khi liên kết:

- Workspace xuất hiện trong danh sách **Atlassian apps** của tổ chức.
- Tổ chức có thể quản trị quan hệ ứng dụng, billing và truy cập theo khả năng được triển khai cho workspace.
- Hoạt động của workspace có thể xuất hiện trong organization audit log.
- Workspace có thể tiếp cận các khả năng dành cho workspace đã liên kết, tùy plan và rollout.

Liên kết **không đồng nghĩa với việc chuyển repositories sang một workspace mới**, cũng không phải thao tác import dữ liệu từ Bitbucket Data Center. Đây là thao tác liên kết phạm vi quản trị.

### 1.4. Phân biệt các khái niệm dễ nhầm

| Khái niệm | Mục đích | Có phải thao tác Link Bitbucket không? |
| --- | --- | --- |
| Link workspace to organization | Gắn workspace hiện có vào organization | Có |
| Create workspace in Atlassian Administration | Tạo workspace mới ngay trong organization | Không cần liên kết workspace đó sau khi tạo |
| Claim/verify email domain | Xác minh quyền kiểm soát domain và quản lý tài khoản theo chính sách | Không |
| Centralized user management | Quản trị người dùng qua Atlassian Administration/IdP theo trạng thái triển khai | Không tự động hoàn tất chỉ bằng thao tác Link |
| Transfer repositories | Chuyển repositories từ workspace này sang workspace khác | Không |
| Bitbucket Cloud Migration Assistant | Di chuyển dữ liệu từ Bitbucket Server/Data Center lên Cloud | Không |

Không dùng từ “migration” để mô tả việc liên kết nếu không có hoạt động chuyển dữ liệu thực tế.

## 2. Vì sao doanh nghiệp cần liên kết workspace?

### 2.1. Quản trị ứng dụng tập trung

Khi workspace xuất hiện trong Atlassian Administration, tổ chức có một điểm quản lý chung để xem các ứng dụng Atlassian liên quan. Điều này hữu ích khi doanh nghiệp dùng Bitbucket cùng Jira Cloud hoặc Confluence Cloud.

### 2.2. Quản trị billing theo hệ sinh thái

Việc liên kết là nền tảng để Bitbucket tham gia trải nghiệm billing mới của Atlassian. Tổ chức có thể xem quan hệ sản phẩm và subscription trong Atlassian Administration theo trạng thái billing đã được triển khai.

**Liên kết không lập tức gộp hóa đơn, thay đổi phương thức thanh toán hoặc bắt đầu một trial mới.** Theo tài liệu Atlassian, billing của Bitbucket vẫn giữ nguyên ngay sau thao tác liên kết; các thay đổi billing tiếp theo phụ thuộc quá trình chuyển đổi của Atlassian.

### 2.3. Audit và kiểm soát

Hoạt động của workspace đã liên kết có thể được xem trong organization audit log. Điều này giúp đội quản trị:

- Theo dõi hoạt động quản trị ở phạm vi tổ chức.
- Hỗ trợ điều tra sự cố và rà soát thay đổi.
- Tích hợp quy trình giám sát/audit với hệ thống nội bộ nếu API và quyền truy cập phù hợp.

Audit log không thay thế toàn bộ logs của repository, Pipelines hoặc hệ thống SIEM. Hãy xác định rõ log nào được ghi ở cấp organization, workspace, repository và pipeline.

### 2.4. Tiếp cận khả năng mới

Atlassian nêu các lợi ích cho workspace đã liên kết, bao gồm:

- Quản trị người dùng và ứng dụng tập trung hơn trên Atlassian Cloud.
- Trải nghiệm billing hợp nhất.
- Các khả năng Rovo Dev và Rovo Dev Agents theo điều kiện plan/rollout.
- Khả năng cài đặt Forge apps; workspace chưa liên kết không thể cài Forge apps.
- Bitbucket Packages và khả năng container registry được Atlassian công bố là các khả năng sắp triển khai trong tài liệu hiện hành.

Không giả định mọi tính năng đều khả dụng ngay sau khi bấm Link. Hãy kiểm tra plan, quyền, vùng triển khai và thông báo chính thức của Atlassian.

## 3. Điều kiện và quyền cần có

### 3.1. Hai vai trò bắt buộc

Người thực hiện phải đồng thời có:

1. **Bitbucket workspace admin** trên workspace sắp liên kết.
2. **Atlassian organization admin** trên organization đích.

Hai quyền này thuộc hai phạm vi quản trị khác nhau. Workspace admin không tự động là organization admin; organization admin cũng không mặc nhiên là workspace admin của mọi workspace.

### 3.2. Workspace admin

Workspace admin có quyền quản trị workspace, bao gồm các thiết lập và nhóm người dùng cấp workspace theo quyền được cấp. Trong giao diện Bitbucket, nhóm quản trị thường được nhận diện bằng nhãn **Admin** trong phần User groups.

Để kiểm tra:

1. Đăng nhập Bitbucket Cloud bằng tài khoản dự kiến thực hiện liên kết.
2. Mở workspace cần liên kết.
3. Mở **Workspace settings**.
4. Chọn **User groups**.
5. Xác định nhóm có nhãn **Admin**.
6. Kiểm tra tài khoản của bạn có nằm trong nhóm quản trị này hay không.

Tên menu có thể thay đổi nhẹ theo giao diện và rollout. Nếu không thấy Workspace settings hoặc User groups, kiểm tra quyền và workspace đang mở.

### 3.3. Organization admin

Organization admin quản trị Atlassian organization trong `admin.atlassian.com`. Vai trò này khác với:

- **Site admin:** quản trị một site cụ thể.
- **Product admin:** quản trị một sản phẩm theo phạm vi được cấp.
- **Billing admin:** quản lý billing/subscriptions theo quyền được cấp.
- **User access admin:** quản lý quyền truy cập ứng dụng theo cấu hình tổ chức.

Không suy ra rằng người có quyền Billing admin hoặc Product admin có thể thực hiện Link Bitbucket. Hãy xác minh đúng vai trò **Organization admin** theo hướng dẫn của Atlassian.

### 3.4. Nếu bạn chỉ có một trong hai quyền

Nếu bạn là workspace admin nhưng chưa là organization admin, có hai hướng:

**Hướng A — Được cấp quyền Organization admin**

- Liên hệ organization admin hiện tại.
- Yêu cầu cấp quyền organization admin nếu vai trò công việc và chính sách nội bộ cho phép.
- Sau khi quyền được cấp, đăng nhập lại và thực hiện quy trình Link Bitbucket.

**Hướng B — Mời organization admin vào nhóm workspace admin**

1. Trong Bitbucket, mở **Workspace settings**.
2. Chọn **User groups**.
3. Chọn nhóm có nhãn **Admin**.
4. Chọn **Add members**.
5. Nhập email của organization admin.
6. Chọn **Confirm**.
7. Người được mời phải chấp nhận email invitation.
8. Sau khi đã là workspace admin, người đó đăng nhập Atlassian Administration và thực hiện liên kết.

Chọn hướng phù hợp với nguyên tắc least privilege của doanh nghiệp. Không cấp organization admin rộng hơn mức cần thiết chỉ để xử lý một thao tác nếu có thể mời đúng organization admin vào workspace admin group.

## 4. Chọn đúng organization trước khi liên kết

### 4.1. Vì sao cần thận trọng?

**Không thể hoàn tác theo quy trình admin hiện tại.**

Theo tài liệu Atlassian được cập nhật ngày 10-12-2026, workspace đã liên kết không thể được unlink hoặc chuyển sang Atlassian organization khác bằng thao tác admin thông thường. Đây là giới hạn hiện tại của sản phẩm.

Do đó, chọn sai organization có thể tạo ra vấn đề quản trị lâu dài. Không nên bấm Link khi chưa xác minh chủ sở hữu organization đích.

### 4.2. Kiểm tra tổ chức hiện có

1. Mở `https://admin.atlassian.com/`.
2. Đăng nhập bằng Atlassian account công ty.
3. Xem danh sách organizations mà tài khoản có quyền truy cập.
4. Ghi nhận tên organization và xác nhận với đội quản trị nội bộ.
5. Kiểm tra tổ chức nào đang quản lý Jira Cloud, Confluence Cloud và các tích hợp Jira–Bitbucket của công ty.

Nếu một hoặc nhiều organizations xuất hiện, không mặc định chọn organization đầu tiên trong danh sách.

### 4.3. Tiêu chí chọn organization

Atlassian khuyến nghị ưu tiên organization đang đóng vai trò trung tâm của hệ sinh thái doanh nghiệp:

- Đang quản lý Jira Cloud và Confluence Cloud chính.
- Đã tích hợp với Active Directory hoặc IdP của công ty.
- Đang chứa các tích hợp Jira–Bitbucket, nơi commits, branches và pull requests liên kết với Jira issues.
- Có đội quản trị, quy trình audit và billing phù hợp.
- Được chủ sở hữu sản phẩm và bộ phận bảo mật xác nhận.

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Đây có phải organization chính của công ty? | Xác nhận từ Atlassian organization owner/admin |
| Jira/Confluence chính nằm ở đây? | Danh sách apps trong Atlassian Administration |
| IdP/AD đã tích hợp ở đây? | Xác nhận từ đội IAM/Identity |
| Jira–Bitbucket integrations đang dùng organization này? | Kiểm tra app links/integration và dự án đại diện |
| Đội billing và security đồng ý? | Xác nhận từ owner tương ứng |

### 4.4. Nếu công ty chưa có organization

Nếu `admin.atlassian.com` không hiển thị organization nào:

1. Xác nhận bạn đang dùng đúng Atlassian account công ty.
2. Hỏi IT/Atlassian administrator xem organization đã tồn tại dưới tài khoản khác chưa.
3. Chỉ khi doanh nghiệp thực sự chưa có organization, người có thẩm quyền mới tạo organization theo hướng dẫn Atlassian.
4. Đặt tên organization theo quy ước doanh nghiệp.
5. Xem kỹ màn hình trial/app trước khi xác nhận; Atlassian có thể yêu cầu chọn app để khởi tạo organization.
6. Sau khi organization được tạo, quay lại quy trình liên kết workspace.

Không tạo organization thử nghiệm cá nhân để liên kết workspace công ty. Nếu luồng tạo organization hiển thị trial cho một ứng dụng không cần thiết, đọc điều kiện và xử lý subscription theo hướng dẫn Atlassian; không mặc định rằng trial không tạo nghĩa vụ billing về sau.

## 5. Quy trình liên kết workspace hiện có

### 5.1. Chuẩn bị trước thao tác

Trước khi mở wizard, xác minh:

- Đúng workspace cần liên kết.
- Workspace là shared/team workspace đủ điều kiện.
- Tài khoản thao tác là workspace admin.
- Tài khoản thao tác là organization admin của tổ chức đích.
- Organization đích đã được chủ sở hữu xác nhận.
- Workspace chưa được liên kết với organization khác.
- Không có thông báo hoặc thay đổi quản trị đang chờ xử lý.

Nếu workspace đã xuất hiện trong **Atlassian apps** của organization, bỏ qua thao tác liên kết; không cố chạy lại wizard.

### 5.2. Các bước trong Atlassian Administration

1. Mở `https://admin.atlassian.com/`.
2. Chọn đúng Atlassian organization. Nếu tài khoản có nhiều organization, xác minh lại tên organization.
3. Trong menu bên trái, chọn **Apps** hoặc **Atlassian apps** dưới mục Apps.
4. Ở góc trên bên phải, mở menu **More actions** (`...`).
5. Chọn **Link Bitbucket**.
6. Trên màn hình tiếp theo, đọc hướng dẫn rồi chọn **Next**.
7. Chọn workspace Bitbucket cần liên kết trong danh sách.
8. Xác minh workspace được chọn là workspace chính xác.
9. Chọn **Link** để hoàn tất.
10. Quay lại trang **Apps / Atlassian apps** và refresh.
11. Xác nhận workspace xuất hiện trong danh sách ứng dụng của organization.

Chỉ liên kết **một workspace mỗi lần** theo wizard hiện tại. Nếu có nhiều workspace, hoàn tất và xác minh từng workspace trước khi thao tác workspace tiếp theo.

### 5.3. Sơ đồ quy trình

```mermaid
flowchart TD
    A["Xác nhận workspace và organization"] --> B{"Đã liên kết chưa?"}
    B -- "Có" --> C["Kiểm tra workspace trong Atlassian apps"]
    B -- "Chưa" --> D["Kiểm tra hai vai trò admin"]
    D --> E{"Workspace đủ điều kiện?"}
    E -- "Không / chưa xuất hiện" --> F["Kiểm tra eligibility, loại workspace và thông báo Atlassian"]
    E -- "Có" --> G["admin.atlassian.com"]
    G --> H["Chọn đúng organization"]
    H --> I["Apps / Atlassian apps"]
    I --> J["More actions > Link Bitbucket"]
    J --> K["Next > chọn workspace"]
    K --> L["Xác minh workspace và Link"]
    L --> M["Refresh Atlassian apps"]
    M --> N["Xác nhận workspace xuất hiện"]
```

### 5.4. Xác minh sau khi liên kết

Người thực hiện ghi nhận:

- Tên organization đích.
- Tên workspace và workspace ID.
- Ngày giờ thực hiện.
- Tài khoản thực hiện và vai trò admin.
- Workspace xuất hiện trong Atlassian apps.
- Có hay không thông báo tiếp theo về billing/user management migration.

Nếu quy trình quản trị yêu cầu, lưu ảnh chụp màn hình danh sách Atlassian apps và ticket/change record. Không đưa thông tin nhạy cảm hoặc dữ liệu người dùng không cần thiết vào tài liệu kiểm toán.

## 6. Điều gì thay đổi và điều gì được giữ nguyên?

### 6.1. Các tác động của việc liên kết

| Hạng mục | Sau khi liên kết |
| --- | --- |
| Organization app list | Workspace xuất hiện trong Atlassian apps |
| Organization audit log | Có thể xem hoạt động của workspace trong audit log tổ chức |
| Quản trị sản phẩm | Có quan hệ quản trị tập trung hơn giữa workspace và Atlassian Cloud organization |
| Billing | Là nền tảng cho trải nghiệm billing mới; không gộp hóa đơn ngay tại thời điểm Link |
| Tính năng theo organization | Workspace có thể đủ điều kiện cho Forge apps, Rovo Dev và khả năng mới theo plan/rollout |
| User access hiện tại | Không tự động xóa hoặc giảm quyền truy cập hiện có |

### 6.2. Những điều không tự động xảy ra khi bấm Link

Theo tài liệu Atlassian về liên kết workspace:

- Không có user, group hoặc dữ liệu workspace nào tự động bị di chuyển chỉ vì đến thời hạn 15-03-2026.
- Liên kết không lập tức thay đổi danh sách người dùng hiện tại.
- Group permissions và admin roles hiện có trong Bitbucket không bị thay đổi chỉ bởi thao tác Link.
- Billing method không lập tức đổi, hóa đơn không tự động hợp nhất và không tự động kích hoạt trial mới.
- Pipelines, build processes, integrations và service accounts hiện có tiếp tục hoạt động.
- API tokens và service account access không bị thay đổi bởi thao tác liên kết.
- Security settings như MFA, key/token access được giữ nguyên tại thời điểm liên kết.
- Các tính năng Bitbucket hiện có không bị loại bỏ và user access không bị giảm chỉ vì workspace được liên kết.

**Liên kết không phải là một lần migration dữ liệu hoặc chuyển đổi quyền người dùng.** Atlassian có thể triển khai billing engine và centralized user management theo từng giai đoạn sau khi liên kết. Hãy đọc thông báo migration cụ thể của workspace/organization trước khi thực hiện các thay đổi quản trị tiếp theo.

### 6.3. Không nhầm liên kết với claim domain hoặc bật SSO

Liên kết workspace với organization không tự nó:

- Chứng minh doanh nghiệp sở hữu email domain.
- Claim/verify domain trong Atlassian Administration.
- Cấu hình SAML SSO hoặc authentication policy.
- Đồng bộ group từ IdP.
- Tự động cấp hoặc thu hồi quyền repository.

Đây là các cấu hình identity/security riêng. Nếu tổ chức muốn bật domain claim, SSO, SCIM hoặc Atlassian Guard, cần thiết kế và thực hiện theo quy trình IAM riêng.

## 7. Tình trạng triển khai và thời hạn năm 2026

### 7.1. Thời hạn 15-03-2026 có ý nghĩa gì?

Tài liệu Atlassian hiện hành được cập nhật ngày **10-12-2026** nêu rằng workspace Bitbucket Cloud cần được liên kết với Atlassian organization trước **15-03-2026** để tiếp tục chuyển sang nền tảng billing mới.

Đây là hạn hoàn thành **bước liên kết**, không phải ngày migration dữ liệu.

Tài liệu nêu rõ:

- Từ ngày 16-03-2026, Atlassian tự tạo organization mới nếu cần và tự liên kết các paid team workspaces đủ điều kiện chưa được liên kết.
- Việc này không có nghĩa user, groups hoặc dữ liệu workspace được migrate ngay trong ngày đó.
- Không có thay đổi chức năng tức thời cho người dùng chỉ vì đến ngày deadline.

Vì ngày hiện tại của bài học là sau deadline, quản trị viên cần **kiểm tra trạng thái thực tế** trong Atlassian Administration thay vì giả định workspace vẫn đang chờ thao tác thủ công.

### 7.2. Kiểm tra workspace đã được tự động liên kết

1. Mở `admin.atlassian.com`.
2. Chọn organization mà công ty đang quản lý.
3. Mở **Apps / Atlassian apps**.
4. Tìm workspace theo tên và workspace ID.
5. Nếu đã xuất hiện, ghi nhận trạng thái đã liên kết; không cần thực hiện Link lần nữa.
6. Nếu chưa xuất hiện, kiểm tra workspace có thuộc nhóm đủ điều kiện không và đọc notification/email từ Atlassian.

### 7.3. Eligibility

Chỉ workspace đủ điều kiện mới xuất hiện trong danh sách **Select a workspace to link** của wizard.

Nếu workspace không xuất hiện:

- Không kết luận ngay rằng workspace đã bị mất.
- Xác nhận tài khoản đăng nhập có đúng quyền admin.
- Kiểm tra workspace có phải personal workspace hay không.
- Kiểm tra workspace đã được liên kết vào organization khác chưa.
- Xem notification về eligibility/rollout từ Atlassian.
- Liên hệ Atlassian Support nếu workspace thuộc phạm vi cần liên kết nhưng vẫn không được hiển thị.

Tài liệu công bố việc tự động liên kết áp dụng cho **eligible paid team workspaces**. Không suy rộng điều này thành mọi workspace Free, mọi personal workspace hoặc mọi workspace chưa đủ điều kiện.

## 8. Personal workspace và shared/team workspace

### 8.1. Personal workspace là gì?

Personal workspaces là loại workspace legacy được Bitbucket tự tạo cho người dùng trong giai đoạn trước đây. Chúng có giới hạn chức năng và không hỗ trợ một số tính năng ở cấp organization.

Atlassian xác nhận **personal Bitbucket workspaces không thể liên kết trực tiếp với Atlassian organizations**.

### 8.2. Shared/team workspace

Shared workspace là workspace được tạo thủ công bởi người dùng hoặc được tạo trong Atlassian Administration để phục vụ một nhóm/tổ chức.

Các workspace mới được tạo từ Atlassian Administration thuộc organization ngay từ đầu. Chúng không cần thực hiện lại thao tác Link Bitbucket.

### 8.3. Cách nhận biết personal workspace

Theo hướng dẫn Atlassian, một dấu hiệu kiểm tra trong giao diện là:

1. Mở workspace trên Bitbucket.
2. Chọn **Settings** → **Workspace settings**.
3. Tìm nhóm **Security**.
4. Nếu có mục **SSH keys** trong khu vực Security, workspace là shared workspace.
5. Nếu không có mục SSH keys ở vị trí đó, workspace có thể là personal workspace; xác minh bằng hướng dẫn hỗ trợ của Atlassian trước khi kết luận.

Đây là dấu hiệu theo giao diện tài liệu hóa, không thay thế xác nhận từ Atlassian Support khi workspace có cấu hình hoặc rollout khác.

### 8.4. Nếu đang có personal workspace

Không cố ép personal workspace vào wizard liên kết. Quy trình đúng là:

1. Xác định repository và dữ liệu cần giữ.
2. Tạo shared/team workspace phù hợp với organization.
3. Lập kế hoạch chuyển repositories và nội dung cần thiết theo hướng dẫn **Migrate a Bitbucket Cloud workspace to another workspace**.
4. Kiểm tra thành viên, groups, repository permissions, webhooks, Pipelines, access keys và integrations sau chuyển đổi.
5. Kiểm thử clone/fetch/push, pull requests và automation.
6. Chỉ sau khi xác minh mới retire workspace cũ theo quyết định của owner.

Việc chuyển workspace có thể cần thao tác thủ công và có giới hạn dữ liệu. Không coi đây là thao tác tương đương với Link Bitbucket.

## 9. Troubleshooting

### 9.1. Không thấy workspace trong danh sách chọn

Kiểm tra lần lượt:

1. Bạn đã chọn đúng organization chưa?
2. Tài khoản hiện tại có phải workspace admin của workspace cần liên kết không?
3. Tài khoản đó có phải organization admin của organization đích không?
4. Bạn có đăng nhập nhầm Atlassian account cá nhân/công ty không?
5. Workspace đã được liên kết vào organization khác chưa?
6. Workspace có phải personal workspace không?
7. Workspace có đủ điều kiện để xuất hiện trong wizard không?

Atlassian chỉ hiển thị workspace đủ điều kiện trong danh sách. Nếu workspace chưa eligible, theo dõi notification từ Atlassian.

### 9.2. Không thấy nút Link Bitbucket

Nguyên nhân có thể:

- Tài khoản thiếu organization admin role.
- Tài khoản thiếu workspace admin role.
- Workspace đã liên kết.
- Bạn đang ở sai organization.
- Giao diện hoặc rollout của organization chưa hiển thị thao tác.

Cách xử lý:

1. Xác nhận quyền admin ở cả hai phạm vi.
2. Kiểm tra Apps → Atlassian apps xem workspace đã có chưa.
3. Thử tải lại Atlassian Administration.
4. Nếu vẫn không thấy, thử browser khác hoặc cửa sổ private/incognito.
5. Hỏi organization admin xác nhận trạng thái liên kết.
6. Liên hệ Atlassian Support nếu quyền đúng nhưng thao tác vẫn không xuất hiện.

### 9.3. Workspace đã tồn tại trong organization

Mở danh sách **Atlassian apps** và tìm workspace:

- Nếu đúng workspace đã xuất hiện, không cần làm gì thêm.
- Nếu đang tạo workspace mới, chọn tên/ID duy nhất theo yêu cầu của Bitbucket.
- Không tạo workspace trùng chỉ để vượt qua thông báo “already exists”.

### 9.4. Bạn là workspace admin nhưng không phải organization admin

Chọn một trong hai hướng:

- Nhờ organization admin cấp quyền phù hợp.
- Mời organization admin vào workspace admin group, chờ họ chấp nhận invitation rồi để họ thực hiện liên kết.

Không chia sẻ tài khoản hoặc mật khẩu admin để người khác bấm Link thay bạn.

### 9.5. Workspace đã được liên kết vào organization khác

Atlassian hiện không hỗ trợ unlink hoặc chuyển workspace sang organization khác bằng thao tác admin thông thường.

Hành động:

1. Dừng thao tác và không tạo organization mới để thử lại.
2. Ghi nhận organization đang sở hữu workspace.
3. Xác minh đây có phải organization được doanh nghiệp chủ động chọn hay không.
4. Liên hệ Atlassian Support để xác nhận giới hạn và theo dõi feature request BCLOUD-23320 nếu cần.
5. Không xóa workspace hoặc organization để tìm cách chuyển liên kết; thao tác xóa có thể gây mất dữ liệu và không phải quy trình chuyển workspace được hỗ trợ.

### 9.6. Organization không xuất hiện

Kiểm tra:

- Bạn đang đăng nhập đúng Atlassian account công ty chưa?
- Tài khoản có organization admin role không?
- Công ty đã có organization do một admin khác tạo chưa?
- Có nhiều organizations cùng tên hoặc tên gần giống không?

Liên hệ IT/Atlassian admin để xác minh organization chính trước khi tạo mới.

### 9.7. Managed account bị hạn chế

Nếu giao diện báo kiểu thông điệp “Your administrator now manages your account” hoặc không cho dùng account như dự kiến:

- Kiểm tra account hiện tại có bị quản lý bởi organization khác không.
- Xác nhận email/Atlassian account đang dùng có đúng với account workspace admin không.
- Không tạo tài khoản trùng để né chính sách.
- Liên hệ organization admin hoặc Atlassian Support để xử lý trạng thái managed account.

### 9.8. Link hoàn tất nhưng không thấy workspace trong danh sách

1. Refresh Apps / Atlassian apps.
2. Kiểm tra organization đang được chọn.
3. Tìm bằng workspace name và workspace ID.
4. Đăng xuất/đăng nhập lại nếu giao diện chưa refresh.
5. Ghi lại thời điểm, bước đã thực hiện và thông báo lỗi.
6. Nếu vẫn không xuất hiện, mở ticket Atlassian Support kèm thông tin đã làm sạch.

## 10. Checklist quản trị trước và sau liên kết

### 10.1. Trước khi Link

- [ ] Đã xác nhận đây là Bitbucket Cloud workspace.
- [ ] Đã xác định workspace là shared/team workspace.
- [ ] Đã kiểm tra workspace chưa nằm trong Atlassian apps của organization.
- [ ] Đã xác nhận người thao tác là Bitbucket workspace admin.
- [ ] Đã xác nhận người thao tác là Atlassian organization admin.
- [ ] Đã xác định organization chính của doanh nghiệp.
- [ ] Đã rà soát Jira, Confluence, IdP/AD và Jira–Bitbucket integrations.
- [ ] Đã xác nhận owner nội bộ đồng ý chọn organization đích.
- [ ] Đã hiểu workspace không thể unlink/transfer sang org khác theo giới hạn hiện tại.
- [ ] Đã kiểm tra thông báo eligibility và trạng thái auto-link năm 2026.

### 10.2. Sau khi Link

- [ ] Workspace xuất hiện trong Apps / Atlassian apps.
- [ ] Tên và workspace ID đúng.
- [ ] Organization đích đúng.
- [ ] Existing workspace users và groups vẫn được xác minh.
- [ ] Repository permissions không có thay đổi ngoài dự kiến.
- [ ] Pipelines và integrations hiện có hoạt động.
- [ ] API tokens/service accounts không bị thay đổi ngoài dự kiến.
- [ ] MFA và key/token access vẫn theo cấu hình hiện tại.
- [ ] Billing/subscription được kiểm tra theo trạng thái chuyển đổi, không giả định đã gộp.
- [ ] Organization audit log có thể được kiểm tra nếu quyền/plan hỗ trợ.
- [ ] Có ticket hoặc change record ghi lại kết quả.

### 10.3. Bảng RACI gợi ý

| Công việc | Workspace admin | Organization admin | IAM/Security | Billing admin |
| --- | --- | --- | --- | --- |
| Xác minh workspace | R | C | I | I |
| Chọn organization | C | A/R | C | C |
| Cấp workspace admin | A/R | C | I | I |
| Thực hiện Link Bitbucket | R | A/R | I | I |
| Kiểm tra user/group access | R | A/C | C | I |
| Kiểm tra IdP/SSO policy | C | C | A/R | I |
| Kiểm tra billing | I | C | I | A/R |
| Lưu bằng chứng/audit | R | A | C | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Điều chỉnh theo cơ cấu và chính sách nội bộ.

RACI là cách phân công trách nhiệm của tổ chức; người trực tiếp chạy wizard **Link Bitbucket** vẫn phải đồng thời có cả hai vai trò workspace admin và organization admin. Nếu hai vai trò do hai người khác nhau đảm nhiệm, cần cấp quyền phù hợp trước khi thực hiện, không chia sẻ tài khoản quản trị.

## 11. Bài thực hành: liên kết workspace trong môi trường thử nghiệm

**Mục tiêu:** Thực hiện quy trình liên kết một shared/team workspace Bitbucket Cloud sandbox vào Atlassian organization thử nghiệm đã được phê duyệt.

**Điều kiện:** Học viên phải được cấp workspace admin và organization admin trong môi trường lab. Không thực hiện trên workspace công ty hoặc organization production nếu chưa được chủ sở hữu cho phép.

### Phần A — Xác định phạm vi

1. Đăng nhập Bitbucket Cloud.
2. Ghi workspace name và workspace ID.
3. Kiểm tra Workspace settings → User groups.
4. Xác nhận tài khoản lab thuộc nhóm Admin.
5. Xác nhận workspace là shared/team workspace.
6. Mở Atlassian Administration và ghi organization đích.
7. Xác nhận tài khoản có organization admin role.

### Phần B — Chọn organization

1. Kiểm tra organization đã có Atlassian apps nào.
2. Xác nhận organization có phải tổ chức lab được chỉ định không.
3. Ghi nhận lý do chọn organization này.
4. Xác nhận người hướng dẫn đã đồng ý vì thao tác không thể tự unlink.

### Phần C — Thực hiện liên kết

1. Vào `admin.atlassian.com`.
2. Chọn organization lab.
3. Mở Apps → Atlassian apps.
4. Chọn More actions (`...`) → Link Bitbucket.
5. Chọn Next.
6. Chọn workspace sandbox.
7. Xác minh tên/ID workspace.
8. Chọn Link.
9. Refresh Apps / Atlassian apps.

### Phần D — Xác minh

1. Xác nhận workspace xuất hiện trong app list.
2. Kiểm tra lại thành viên và groups trong Bitbucket.
3. Kiểm tra repository access của tài khoản lab.
4. Chạy một thao tác Git read-only như clone/fetch repository thử nghiệm.
5. Kiểm tra một pipeline sandbox nếu repository có cấu hình.
6. Xác nhận không có thay đổi bất ngờ với integrations, service accounts hoặc API tokens.
7. Kiểm tra organization audit log nếu lab plan/quyền hỗ trợ.

### Phần E — Báo cáo lab

```text
LAB: Link Bitbucket workspace to Atlassian organization
BITBUCKET_PLATFORM: CLOUD
WORKSPACE_NAME: <LAB_WORKSPACE_NAME>
WORKSPACE_ID: <LAB_WORKSPACE_ID>
WORKSPACE_TYPE: <SHARED_TEAM_OR_PERSONAL>
WORKSPACE_ADMIN: <ACCOUNT_ALIAS>
ORGANIZATION_NAME: <LAB_ORG_NAME>
ORGANIZATION_ADMIN: <ACCOUNT_ALIAS>
ELIGIBILITY: <ELIGIBLE_NOT_ELIGIBLE_ALREADY_LINKED>
LINK_ACTION: <MANUAL_AUTO_LINK_ALREADY_LINKED>
LINKED_AT: <TIMESTAMP_AND_TIMEZONE>
WORKSPACE_VISIBLE_IN_ATLASSIAN_APPS: <YES_NO>
USER_ACCESS_CHECK: <PASS_FAIL>
GROUP_PERMISSION_CHECK: <PASS_FAIL>
REPOSITORY_ACCESS_CHECK: <PASS_FAIL>
PIPELINE_INTEGRATION_CHECK: <PASS_FAIL_NOT_AVAILABLE>
AUDIT_LOG_CHECK: <PASS_FAIL_NOT_AVAILABLE>
IRREVERSIBLE_LIMITATION_ACKNOWLEDGED: YES
ISSUES: <NONE_OR_DESCRIPTION>
```

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Scope | Xác định đúng Bitbucket Cloud và loại workspace |
| Roles | Có cả workspace admin và organization admin |
| Organization | Chọn đúng organization lab và có xác nhận |
| Linking | Hoàn tất wizard hoặc chứng minh đã được auto-linked |
| Verification | Workspace xuất hiện trong Atlassian apps |
| Access | User/group/repository access được kiểm tra |
| Operations | Pipeline/integrations được kiểm tra khi có |
| Governance | Ghi nhận không thể unlink/transfer và lưu báo cáo |

## 12. Câu hỏi tự kiểm tra

**1. Workspace trong Bitbucket Cloud là gì?**  
Là không gian cấp cao để tổ chức repositories, projects, thành viên và một số thiết lập cộng tác.

**2. Atlassian organization có vai trò gì?**  
Là phạm vi quản trị các ứng dụng và khả năng quản trị Atlassian Cloud như users, apps, billing và audit.

**3. Liên kết workspace có phải là chuyển repositories sang workspace khác không?**  
Không. Đây là thao tác gắn workspace hiện có vào organization.

**4. Ai được thực hiện Link Bitbucket?**  
Người đó phải đồng thời là Bitbucket workspace admin và Atlassian organization admin.

**5. Workspace admin có tự động là organization admin không?**  
Không. Đây là hai vai trò ở hai phạm vi quản trị khác nhau.

**6. Organization admin có tự động là workspace admin không?**  
Không. Cần được cấp quyền admin trên workspace cụ thể.

**7. Nút Link Bitbucket nằm ở đâu?**  
Trong Atlassian Administration, chọn Apps/Atlassian apps, mở More actions (`...`) rồi chọn Link Bitbucket.

**8. Vì sao phải chọn đúng organization trước khi liên kết?**  
Vì workspace đã liên kết không thể unlink hoặc chuyển sang organization khác bằng thao tác admin thông thường.

**9. Có thể liên kết nhiều workspace cùng lúc không?**  
Wizard hiện tại xử lý một workspace mỗi lần.

**10. Làm sao biết workspace đã liên kết?**  
Kiểm tra workspace có xuất hiện trong danh sách Atlassian apps của organization hay không.

**11. Nếu workspace không xuất hiện trong wizard thì sao?**  
Kiểm tra quyền admin, account đăng nhập, loại workspace và eligibility; chỉ workspace đủ điều kiện mới xuất hiện.

**12. Personal workspace có thể liên kết trực tiếp không?**  
Không. Atlassian xác nhận personal workspaces không thể link trực tiếp với organization.

**13. Personal workspace cần làm gì để dùng khả năng organization?**  
Tạo shared/team workspace và lập kế hoạch migrate repositories/nội dung theo hướng dẫn Atlassian.

**14. Workspace mới tạo trong Atlassian Administration có cần Link Bitbucket không?**  
Không. Workspace đã được tạo trong organization ngay từ đầu.

**15. Deadline 15-03-2026 là ngày migration dữ liệu phải không?**  
Không. Đây là deadline hoàn tất bước liên kết, không phải ngày chuyển user/group/data.

**16. Atlassian xử lý paid team workspaces đủ điều kiện chưa link như thế nào từ 16-03-2026?**  
Atlassian có thể tự tạo organization nếu cần và tự động liên kết các workspace paid team đủ điều kiện chưa được liên kết.

**17. Việc auto-link có nghĩa tất cả Free hoặc personal workspaces đều được link không?**  
Không. Tài liệu nói rõ về eligible paid team workspaces; không suy rộng sang mọi loại workspace.

**18. Link có xóa user hoặc group hiện tại không?**  
Không. Việc liên kết tự nó không thay đổi user access, group permissions hoặc admin roles hiện tại.

**19. Link có làm thay đổi ngay billing không?**  
Không. Billing method không lập tức thay đổi, không gộp hóa đơn hoặc tự động kích hoạt trial chỉ vì thao tác Link.

**20. Link có làm ngừng Pipelines không?**  
Không. Atlassian nêu Pipelines, build processes và integrations hiện có tiếp tục hoạt động sau liên kết.

**21. API tokens và service accounts có bị reset không?**  
Không do thao tác liên kết; API tokens và service account access hiện tại được giữ nguyên.

**22. Link có tự bật SSO hoặc claim domain không?**  
Không. Domain verification, SSO, SCIM và Atlassian Guard là các cấu hình identity/security riêng.

**23. Lợi ích audit của liên kết là gì?**  
Hoạt động workspace có thể xuất hiện trong organization audit log, giúp quản trị và điều tra theo phạm vi tổ chức.

**24. Nếu công ty có nhiều organizations, nên chọn tổ chức nào?**  
Ưu tiên organization trung tâm đang quản lý Jira/Confluence, IdP/AD và các Jira–Bitbucket integrations chính.

**25. Nếu tôi là workspace admin nhưng không phải organization admin thì sao?**  
Nhờ organization admin cấp quyền phù hợp hoặc mời họ vào workspace admin group để họ thực hiện liên kết.

**26. Nếu workspace đã liên kết nhầm organization thì có thể tự sửa không?**  
Không. Hiện không hỗ trợ unlink/transfer bằng thao tác admin thông thường; cần liên hệ Atlassian Support để xác nhận giới hạn.

**27. Có nên xóa organization để chuyển workspace sang tổ chức khác không?**  
Không. Xóa organization/workspace có thể gây mất dữ liệu và không phải quy trình chuyển liên kết được hỗ trợ.

**28. Nếu không thấy nút Link Bitbucket thì kiểm tra gì?**  
Kiểm tra hai vai trò admin, organization đang chọn, trạng thái đã liên kết và thử tải lại giao diện.

**29. Link có làm giảm tính năng Bitbucket hoặc user access không?**  
Không. Tài liệu Atlassian nêu liên kết không loại bỏ tính năng Bitbucket và không giảm user access.

**30. Sau khi link cần xác minh gì?**  
Workspace xuất hiện trong Atlassian apps, đúng organization, user/groups/repository permissions, Pipelines/integrations và hồ sơ change record.

## Tài liệu tham khảo

1. [Linking Your Bitbucket Cloud Workspace to an Atlassian Organization — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/linking-your-bitbucket-cloud-workspace-to-an-atlassian-organization/) — Quy trình Link Bitbucket, hai vai trò admin, eligibility, deadline 2026 và giới hạn unlink/transfer. Tài liệu được cập nhật ngày 10-12-2026.
2. [Add a new Atlassian app or collection to your organization — Atlassian Support](https://support.atlassian.com/organization-administration/docs/add-a-new-product-to-your-organization/) — Liên kết workspace, tác động tới users/groups, billing, integrations, security và troubleshooting.
3. [What is a workspace? — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/) — Khái niệm workspace và mô hình workspace được quản trị trong Atlassian Administration.
4. [Join or create a workspace — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/) — Tạo workspace mới trong organization bằng Atlassian Administration.
5. [Difference between shared and personal workspaces — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-shared-and-personal-workspaces/) — Khác biệt personal/shared workspace và cách nhận biết.
6. [Migrate a Bitbucket Cloud workspace to another workspace — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/) — Giới hạn personal workspace và hướng xử lý chuyển nội dung sang shared workspace.
7. [How to remove or unlink a Bitbucket workspace from an organization — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-or-unlink-already-linked-bitbucket-workspace-from-an-organization/) — Xác nhận hiện không hỗ trợ unlink hoặc chuyển workspace sang organization khác.
8. [Grant access to a workspace — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/) — Quản lý quyền truy cập workspace và repository.
9. [Manage your plan and billing — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/) — Quản lý billing và subscription của Bitbucket Cloud.

## Tóm tắt

**Liên kết Bitbucket workspace với Atlassian organization là thao tác gắn workspace hiện có vào phạm vi quản trị Atlassian Cloud.** Người thực hiện phải có cả quyền Bitbucket workspace admin và Atlassian organization admin. Trước khi mở **Apps → Atlassian apps → More actions → Link Bitbucket**, cần xác nhận đúng organization vì workspace đã liên kết hiện không thể unlink hoặc chuyển sang organization khác bằng thao tác admin thông thường. Sau khi Link, workspace xuất hiện trong app list và có thể đưa hoạt động vào organization audit log; thao tác này tự nó không migrate users/groups, thay đổi quyền hiện tại, reset API tokens, dừng Pipelines hoặc lập tức gộp billing. Theo tài liệu cập nhật tháng 12-2026, deadline 15-03-2026 đã qua và Atlassian tự liên kết eligible paid team workspaces từ 16-03-2026. Personal workspaces không thể link trực tiếp; cần chuyển nội dung sang shared/team workspace theo quy trình riêng. Luôn kiểm tra eligibility, xác minh trạng thái đã liên kết và lưu bằng chứng quản trị sau thao tác.
