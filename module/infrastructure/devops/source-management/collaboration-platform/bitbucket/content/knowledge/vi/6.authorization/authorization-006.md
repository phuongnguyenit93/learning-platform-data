# Thiết kế quyền cho cộng tác viên bên ngoài

## Mục tiêu bài học

Trong chương **Phân quyền** của mô-đun **COLLABORATION_BITBUCKET**, doanh nghiệp có thể cần mời chuyên gia tư vấn, nhà thầu, đơn vị kiểm thử, đội tích hợp hoặc đối tác phát triển cùng làm việc trên Bitbucket. Họ có thể cần xem mã nguồn, chỉnh sửa một vài repository hoặc tham gia pull request, nhưng không vì thế mà cần quyền quản trị toàn bộ workspace.

Bài này hướng dẫn thiết kế và quản lý **quyền truy cập Bitbucket Cloud cho cộng tác viên bên ngoài** trong một quy trình nhóm có repository Git, branch, pull request, code review, merge checks, Pipelines, webhook, runner và phát hành. Trọng tâm là **quyền tối thiểu, ranh giới tài nguyên, bằng chứng phê duyệt và khả năng thu hồi**.

Sau bài học, người học có thể:

1. Phân biệt **thành viên workspace**, **quyền tại project**, **quyền tại repository**, **group** và **quyền trên branch/merge**.
2. Chuyển yêu cầu hợp tác thành một ma trận phân quyền **Read, Write, Admin** và lựa chọn có cần quyền **Create** cấp project hay không.
3. Thiết kế nhóm hoặc cấp quyền trực tiếp để chỉ lộ những repository được phép, tránh cấp quyền thừa qua project/group mặc định.
4. Thiết lập quy trình mời, xác nhận danh tính, kiểm thử quyền, giám sát và thu hồi cộng tác viên.
5. Phân tích rủi ro từ Git clone/fork, CI/CD, Pipelines secrets, token và các quyền kế thừa, rồi áp dụng branch restrictions và code review thích hợp.

> **Phạm vi:** Ví dụ sử dụng **Bitbucket Cloud** (https://bitbucket.org). Bitbucket Data Center có mô hình quản lý khác. Các tên công ty, tài khoản, email và repository đều giả lập. Tên nút có thể thay đổi theo giao diện hoặc theo cách workspace được quản lý trong Atlassian Administration; hãy đối chiếu chức năng tương ứng. Không cấp quyền thật cho người ngoài khi chưa có xác nhận từ người sở hữu dữ liệu và người quản trị.

## 1. Cộng tác viên bên ngoài là ai?

**Cộng tác viên bên ngoài** là người không thuộc đội nhân sự vận hành chính của tổ chức nhưng được mời làm việc với một phạm vi mã nguồn cụ thể, ví dụ:

- **Nhà thầu triển khai:** chỉnh sửa `frontend-portal` và gửi pull request trong 8 tuần.
- **Chuyên gia bảo mật:** đọc `auth-service` và review PR trong 5 ngày.
- **Đội QA thuê ngoài:** đọc mã hoặc kết quả kiểm thử ở hai repository trong một đợt nghiệm thu.
- **Đối tác tích hợp:** cần xem SDK và ví dụ mẫu, không có lý do truy cập kho backend nội bộ.
- **Hệ thống CI của nhà cung cấp:** cần clone một repository bằng một danh tính máy riêng, không phải dùng chung tài khoản con người.

Trong Bitbucket Cloud, **“external collaborator” không mặc nhiên là một vai trò quyền riêng** tương đương Guest/Visitor. Khi có quyền, người đó dùng một **Atlassian account** riêng và được cấp quyền theo các cơ chế Bitbucket dành cho user/group/project/repository. Việc xác định “bên ngoài” là trách nhiệm của quy trình cấp quyền của tổ chức.

Cần tách ba câu hỏi:

1. **Ai đang đăng nhập?** Tài khoản Atlassian cá nhân của cộng tác viên, quy trình SSO nếu tổ chức áp dụng hoặc danh tính automation.
2. **Được phép thao tác trên những tài nguyên nào?** Những project/repository cụ thể, có thể được cấp trực tiếp hoặc thông qua group.
3. **Làm được thao tác gì?** Read, Write, Admin, quyền tạo repo, quyền push/merge trên branch, và các thao tác API nếu sử dụng token.

Một người có thể đăng nhập Bitbucket thành công nhưng không được thấy một repository private. Ngược lại, được **Read** repository private nghĩa là có thể đọc hoặc clone nội dung: chính sách này phải được xem là **cấp quyền truy cập mã nguồn thật**, không chỉ cho xem một phần giao diện.

## 2. Hiểu các tầng quyền trong Bitbucket Cloud

### 2.1. Quyền tại repository

Theo Atlassian, repository private có thể cấp cho **user** hoặc **group** một trong ba mức:

| Mức | Có thể làm | Không nên suy diễn |
| --- | --- | --- |
| **Read** | Xem và clone mã; fork nếu chính sách cho phép; xem nội dung được phép | Không được push mã lên repository gốc; **không** có nghĩa không thể sao chép dữ liệu |
| **Write** | Read và có thể đóng góp mã/push trong phạm vi được chính sách branch cho phép | Không tự động có quyền thay đổi repository settings, branch restrictions hoặc bypass merge policy |
| **Admin** | Quản lý repository settings, phân quyền, cấu hình và các thao tác quản trị, kể cả xóa repository | Không nên cấp chỉ để giúp cộng tác viên tạo một branch hoặc mở PR |

**Mẫu mặc định phù hợp:** cộng tác viên chỉ cần đánh giá mã thì **Read**; cần sửa mã thì cân nhắc **Write**, đồng thời hạn chế nhánh tích hợp; **Admin** phải là ngoại lệ được phê duyệt rõ.

Repository **public** cho phép bất cứ ai đọc mã công khai, kể cả người không được mời. Việc đặt quyền Read cho một cộng tác viên không có tác dụng giữ bí mật mã nếu repository vẫn public. Đối với dự án nội bộ, kiểm tra trạng thái **Private** trước khi cấp quyền.

### 2.2. Quyền tại project có phạm vi rộng hơn

Bitbucket Cloud cho phép cấp quyền **project**; quyền này áp dụng cho **tất cả repository hiện tại và tương lai trong project**. Bốn mức quyền project có thứ tự tăng:

| Mức project | Ý nghĩa |
| --- | --- |
| **Read** | Đọc các repository trong project |
| **Write** | Đọc và ghi các repository trong project |
| **Create** | Quyền Write và được tạo repository mới trong project |
| **Admin** | Toàn quyền quản trị project và repository thuộc project |

Ví dụ project `BACKEND` có `orders-api`, `billing-api` và `identity-service`. Nếu một nhà thầu chỉ được phép sửa `orders-api` nhưng admin cấp **Project Write**, người đó có thể có quyền ghi cả ba repository. Trong trường hợp này, **Repository Write riêng cho `orders-api`** là phương án chính xác hơn.

Điểm cần đặc biệt nhớ:

- **Quyền project kế thừa** đến repository; repository admin có thể **nhìn thấy nhưng không chỉnh sửa** quyền project kế thừa từ trang Repository permissions.
- **Xóa quyền tại project không tự xóa mọi quyền khác** nếu user còn nhận quyền từ workspace group hoặc cấp trực tiếp tại repository.
- **Project Create** không phải cách đơn giản để “cho tạo branch”; nó cho phép tạo **repository mới** và kéo theo quyền Write trong project.

### 2.3. Group trong workspace và quyền mặc định

Workspace có nhóm người dùng (*User groups*). Group giúp cấp hoặc thu hồi nhiều người với cùng nhiệm vụ, nhưng cũng có thể gây lộ quyền nếu quản trị không kiểm tra **default repository access**.

| Cấu hình group | Hệ quả cần kiểm tra |
| --- | --- |
| **Default repository access = Read/Write/Admin** | Có thể áp dụng quyền tương ứng lên các repository mới hoặc repository đã chọn theo thao tác quản trị |
| **Default repository access = None / No access** | Không tự cấp quyền mã nguồn qua nhóm này; có thể bổ sung quyền vào repository đích |
| **Workspace: Administer workspace** | Quyền quản trị workspace và repository rất rộng, không phù hợp mặc định cho cộng tác viên |
| **Project permissions** | Group được cấp ở project thì quyền trải rộng tới các repository của project |
| **Repository permissions** | Cấp đúng repository cần hợp tác, thuận tiện thu hồi theo phạm vi |

**Khuyến nghị triển khai:** Nếu nhiều cộng tác viên từ cùng đối tác có cùng phạm vi, hãy tạo group như `ext-vendor-alpha-orders` với **default repository access = None** và chỉ cấp quyền group trên `orders-api`. Nếu chỉ có một người làm nhiệm vụ ngắn, cấp trực tiếp tại repository cũng hợp lý miễn quản lý được thời hạn và kiểm tra các nguồn quyền khác.

Lưu ý giao diện Group có thể phân biệt **quyền mặc định cho repository tạo mới** và **quyền với các repository hiện có**. Một thay đổi ở trang group không nhất thiết ghi đè các ngoại lệ đã cấu hình tại repository. Sau mọi thay đổi, phải kiểm tra **quyền hiệu lực trên repository đích và repository không thuộc phạm vi**.

### 2.4. Branch restrictions và merge checks là lớp quyền khác

Quyền **Write** cho phép đóng góp mã nhưng có thể được giới hạn bởi **Branch restrictions**: ai được push, ai được merge qua pull request, và nhánh nào bị khóa. **Merge checks** bổ sung yêu cầu review, trạng thái build, task và số người phê duyệt.

~~~mermaid
flowchart TD
    A["Danh tính Atlassian của cộng tác viên"] --> B["Workspace membership / group"]
    B --> C["Quyền project (nếu được cấp)"]
    B --> D["Quyền repository trực tiếp / qua group"]
    C --> E["Quyền hiệu lực ở repository đích"]
    D --> E
    E --> F{"Thao tác cần làm?"}
    F -->|Đọc / clone| G["Cần Read"]
    F -->|Push / merge| H["Cần Write và vượt qua branch restrictions"]
    H --> I["PR, review, merge checks phù hợp"]
~~~

Sơ đồ thể hiện các **nguồn quyền cần kiểm kê**, không phải thuật toán tính quyền nội bộ đầy đủ của Bitbucket. Với user nằm trong nhiều group hoặc có quyền kế thừa, không đoán bằng cách nhìn một dòng; xác minh thực tế tại các trang permissions và bằng tài khoản thử nghiệm.

## 3. Thiết kế quyền từ nhu cầu công việc

Trước khi mở giao diện cấp quyền, hãy lập phiếu yêu cầu rõ ràng.

| Thông tin cần có | Câu hỏi phải trả lời |
| --- | --- |
| **Danh tính** | Họ tên, email Atlassian nào sẽ dùng? Ai xác nhận người được mời đúng là người của đối tác? |
| **Đơn vị và owner nội bộ** | Cộng tác viên thuộc nhà cung cấp nào? Ai chịu trách nhiệm phê duyệt và định kỳ kiểm tra? |
| **Thời gian** | Ngày bắt đầu, ngày kết thúc, ngày tái xét; xử lý gia hạn bằng cách nào? |
| **Tài nguyên** | Workspace, project và **danh sách repository cụ thể** nào? |
| **Nhiệm vụ** | Chỉ đọc, review PR, tạo branch/commit, mở PR hay thực hiện merge? |
| **Loại mã** | Có chứa dữ liệu khách hàng, secret, mô hình nội bộ, license hoặc nghĩa vụ hợp đồng không? |
| **Tích hợp** | Có cần Pipelines, runner, webhook, package, môi trường deploy, bot hay API token không? |
| **Phê duyệt** | Người sở hữu mã, quản trị viên và bộ phận bảo mật/pháp chế (nếu cần) đã chấp thuận phạm vi chưa? |

Sau đó chọn mức quyền **nhỏ nhất** cho đúng phạm vi.

### 3.1. Ma trận quyền mẫu

Giả sử workspace private `team-platform` có bốn repository:

- `web-portal`: giao diện khách hàng;
- `orders-api`: dịch vụ xử lý đơn hàng;
- `identity-service`: xác thực nội bộ, mức nhạy cảm cao;
- `infra-deploy`: cấu hình release/hạ tầng.

| Vai trò | web-portal | orders-api | identity-service | infra-deploy | Cách làm việc |
| --- | --- | --- | --- | --- | --- |
| **Vendor UI developer** | **Write** | Không quyền | Không quyền | Không quyền | Nhánh `vendor/*` → PR, nội bộ merge |
| **External API reviewer** | Không quyền | **Read** | Không quyền | Không quyền | Đọc và nhận xét PR liên quan |
| **External QA** | **Read** | **Read** nếu kiểm thử cần mã | Không quyền | Không quyền | Xem source/test; không push |
| **Internal maintainer** | **Admin/Write** theo trách nhiệm | **Admin/Write** | Quyền theo sở hữu | Quyền theo sở hữu | Review, cấu hình bảo vệ branch, merge |
| **Build automation** | Token chỉ đúng repo và scope cần | Token riêng nếu cần | Không quyền | Không quyền | Checkout/test với secret quản lý tập trung |

**Không** cấp Project Write nếu project còn chứa `identity-service` hoặc `infra-deploy` mà cộng tác viên không được xem. **Không** đưa cộng tác viên vào group nội bộ `developers` có quyền mặc định rộng chỉ vì đó là cách mời nhanh.

### 3.2. Quyết định group hay cấp trực tiếp

| Tình huống | Phương án quản lý phù hợp |
| --- | --- |
| Một chuyên gia đánh giá một repository trong 3 ngày | **User-level Read** trực tiếp tại repo đích, ghi ngày hết hạn vào phiếu truy cập |
| Năm nhà thầu cùng sửa một repo trong 2 tháng | **Group riêng** với default None, cấp **Write** chỉ repo đó |
| Một đội ngoài phải đọc **mọi repo** trong project được phê duyệt | **Project Read** sau khi xác minh cả repo mới sinh trong project vẫn thuộc phạm vi hợp đồng |
| Nhóm cần sửa hai repo nằm rải rác hai project | Hai **repository-level Write** hoặc group gắn đúng hai repo; tránh Project Write quá rộng |
| Đối tác chỉ cần REST API đọc trạng thái của một repo | Xem xét **repository access token** với scope cần thiết, quản trị riêng với quyền người dùng |

**Không coi service token là tài khoản dùng chung cho con người.** Token/SSH key dùng cho automation phải có chủ vận hành, phạm vi, ngày hết hạn và nơi lưu bí mật riêng. Nhà thầu dùng tài khoản Atlassian của chính mình để hành động có thể truy vết.

## 4. Quy trình cấp quyền có kiểm soát

### 4.1. Bước 1 — Kiểm tra danh tính và yêu cầu

1. Nhận yêu cầu từ **owner nội bộ**; xác nhận danh sách repo và mục tiêu cụ thể.
2. Xác minh email Atlassian của người được mời qua kênh nội bộ/đối tác đã được xác nhận. Không dựa vào tên hiển thị hoặc địa chỉ email gửi tới chưa xác thực.
3. Xác định ngày bắt đầu và ngày dừng quyền; ghi người thực hiện thu hồi.
4. Kiểm tra **NDA/điều khoản bảo mật** và hạn chế dữ liệu nếu tổ chức yêu cầu.
5. Kiểm tra repo **Private** và không có bí mật/khóa được đưa lên Git một cách bất cẩn. Vì Read cho phép clone, chỉ cấp khi chủ repo chấp nhận người ngoài có thể có bản sao mã.

Nếu người bên ngoài chỉ cần biết hành vi API, hãy cân nhắc chia sẻ **tài liệu đã sàng lọc, SDK công khai hoặc test fixture** thay cho quyền đọc toàn bộ repository nhạy cảm.

### 4.2. Bước 2 — Kiểm tra chính sách mời ở workspace

Trong Bitbucket Cloud:

1. Workspace admin mở **Settings → Workspace settings → Access management → Access controls**.
2. Tại **Invite permissions**, chọn cách phù hợp, ví dụ **Admins only** để quản trị viên là người chịu trách nhiệm mời thành viên.
3. Chọn **Update** để lưu và xác minh lại thiết lập.

Đừng nhầm **Invite permissions** với **repository permissions**: quyền được mời một người vào workspace không có nghĩa người đó được đọc tất cả repository.

**Chi tiết đáng chú ý về domain:** Atlassian mô tả chế độ hạn chế domain email dành cho lời mời của **All members**, còn khi chọn **Admins only**, workspace admin vẫn có thể mời người từ domain khác. Vì thế **domain allowlist trong giao diện không tự thay thế quy trình duyệt đối tác của admin**. Nếu công ty yêu cầu whitelist domain ở mức bảo mật, cần thêm quy trình phê duyệt và rà soát danh tính.

### 4.3. Bước 3 — Tạo group hẹp hoặc chuẩn bị quyền trực tiếp

**Phương án A — Group cho nhiều người cùng phạm vi:**

1. Workspace admin mở **Workspace settings → User groups**.
2. Chọn **Create group**; tên gợi ý `ext-vendor-alpha-ui`.
3. Chọn **default repository access = None/No access** nếu giao diện yêu cầu quyền mặc định.
4. Không bật **Administer workspace** hay quyền tạo repository theo group.
5. Tại repository `web-portal`, mở **More actions (…) → Settings → Repository permissions**.
6. Thêm group `ext-vendor-alpha-ui` với **Write** chỉ cho repo đó.
7. Mở một repository ngoài phạm vi, ví dụ `identity-service`, và xác nhận group **không có quyền** ở đó.

**Phương án B — Một cộng tác viên cho một repository:**

1. Vào **Repository settings → Repository permissions** và tìm mục thêm user/group nếu giao diện cho phép.
2. Chọn đúng Atlassian account hoặc email đã được xác minh; cấp **Read** hoặc **Write** theo phiếu yêu cầu.
3. Nếu luồng hiện tại yêu cầu thêm người từ workspace, vào **Workspace settings → User groups → Add members**, mời đúng email và sau đó **gán quyền repository đích**.
4. Kiểm tra người vừa thêm không bị group mặc định hoặc project-level access cấp thêm quyền ngoài phạm vi.

Tài liệu Atlassian mô tả cả luồng quản lý qua **User groups** và quyền repository. Tên nút/vị trí có thể khác giữa workspace truyền thống và workspace được quản lý bởi Atlassian Administration; nguyên tắc thực hiện vẫn là **kiểm tra tài nguyên cụ thể sau khi mời**.

### 4.4. Bước 4 — Chỉ dùng Project permissions khi thật sự cần

Nếu hợp đồng yêu cầu truy cập **toàn bộ project**, người quản trị project có thể:

1. Mở project đúng workspace.
2. Chọn **More actions (…) → Settings → Project permissions**.
3. Chọn **Add users or groups**.
4. Chọn user/group đã được xác minh và mức **Read** hoặc **Write**.
5. Lưu và kiểm tra danh sách repository của project, kể cả repo dự kiến tạo trong tương lai.

**Cảnh báo phạm vi:** Project Read/Write áp dụng **tất cả repo trong project, cũ và mới**. Muốn sửa quyền kế thừa đó, phải quay lại **Project permissions**; đổi một mục repository không nhất thiết vô hiệu quyền từ project.

### 4.5. Bước 5 — Kiểm tra trạng thái lời mời

Nếu người được mời chưa có tài khoản Atlassian phù hợp, Bitbucket có thể gửi email yêu cầu tạo tài khoản/đăng nhập trước khi có thể truy cập. Cần xác minh họ đã **chấp nhận lời mời bằng đúng tài khoản**. Khi workspace có Atlassian Administration hoặc SSO, kiểm tra cách tổ chức quản lý user trước khi coi quyền là có hiệu lực.

Không chia sẻ mật khẩu, API token, SSH private key hay tài khoản cá nhân nội bộ “cho tiện”. Người ngoài nên dùng phương thức đăng nhập được tổ chức chấp thuận và bật MFA/2SV theo chính sách.

## 5. Bảo vệ quy trình góp mã: Write không đồng nghĩa được merge

Ngay cả khi cộng tác viên có Write trên `web-portal`, quy trình nhóm thường yêu cầu **mọi thay đổi vào `main` đều thông qua PR**:

~~~text
Cộng tác viên (Write repo)
       │
       ├── git clone / tạo branch vendor/feature-123
       │
       ├── commit và push lên branch được phép
       │
       └── tạo pull request → review nội bộ
                                      │
                              chạy build / kiểm thử
                                      │
                                 merge checks
                                      │
                           maintainer có quyền merge
                                      │
                                   main
~~~

### 5.1. Cấu hình branch restrictions

Repository admin vào **More actions (…) → Settings → Branch restrictions**, chọn **Add a branch restriction** rồi chọn nhánh/nhóm nhánh cần bảo vệ, chẳng hạn `main` và `release/*`.

Ví dụ thiết kế:

| Hành động | Nhánh `vendor/*` | Nhánh `main` |
| --- | --- | --- |
| Cộng tác viên Write | Có thể push nếu rule cho phép | **Không cho push trực tiếp** |
| Maintainer nội bộ | Có thể review, hỗ trợ | Có thể merge theo quyền được cấp |
| PR vào `main` | Được tạo từ nhánh hợp lệ | Chỉ người/nhóm được chỉ định có quyền merge |
| Build và code review | Theo chính sách nhóm | Kiểm tra trước khi merge |

Đặt **người/nhóm có quyền write** và **người/nhóm được merge via pull request** theo vai trò. Sau khi lưu rule, **kiểm thử với tài khoản cộng tác viên** chứ không chỉ bằng admin (admin có thể có quyền khác).

### 5.2. Merge checks và gói dịch vụ

Các kiểm tra hữu ích gồm:

- Số lượt **approval** cần có;
- **Không còn unresolved PR tasks**;
- Build/test thành công trên commit cuối;
- Điều kiện liên quan trạng thái review, yêu cầu phê duyệt lại khi thay đổi diff.

**Phân biệt khả năng nhắc nhở và chặn merge:** Trong Bitbucket Cloud, các check khuyến nghị có trên nhiều gói; tính năng **Prevent a merge with unresolved merge checks** để bắt buộc chặn merge thuộc **Premium**. Nếu không có Premium, lời cảnh báo của merge checks **không chắc là hàng rào chặn merge**. Vì vậy cần kết hợp **Branch restrictions giới hạn người được merge** và quy trình phê duyệt nội bộ.

### 5.3. Reviewer, CODEOWNERS và trách nhiệm merge

Một cộng tác viên có thể viết và mở PR, nhưng nhóm có thể yêu cầu reviewer nội bộ từ đúng đội sở hữu thư mục. Khi dùng default reviewers, CODEOWNERS hoặc quy trình kiểm tra riêng, hãy xác nhận **các cơ chế này đang thực sự hoạt động** trong repo/gói hiện tại và không coi việc “đã chỉ định reviewer” là bằng chứng code đã được duyệt.

Quy định nội bộ nên chỉ rõ:

- Người nào được **yêu cầu sửa và phê duyệt nội dung**;
- Người nào được **merge**;
- Khi nào bắt buộc **pipeline xanh**;
- Ai chịu trách nhiệm **rollback** nếu release gây lỗi.

## 6. Fork, clone và giới hạn kiểm soát dữ liệu

Quyền Read đủ để tải mã về máy bằng `git clone`. Một khi người dùng đã có bản sao, thao tác **gỡ quyền Bitbucket không xóa bản sao trên thiết bị của họ**.

Nếu quy trình cần fork:

- Repo private có thể chọn **Allow only private forks** hoặc **No forks** theo chính sách.
- Từ **01/07/2026**, Bitbucket Cloud không còn hỗ trợ tạo **fork mới sang workspace khác**; fork mới nằm trong workspace chứa repository cha.
- Tránh giả định “mời bên ngoài với Read thì họ tự fork về workspace cá nhân”: mô hình cross-workspace fork đã thay đổi.
- Nếu không được tạo fork nhưng cần góp mã, dùng **branch trong repo gốc** khi cộng tác viên có Write và branch restriction thích hợp, hoặc phối hợp gửi patch theo quy trình được phê duyệt.

**No forks** không ngăn clone/tải mã từ người đã có quyền Read. Đối với phần mã quá nhạy cảm để cho sao chép, giải pháp có thể là **không cấp quyền source**, thay bằng môi trường thử nghiệm có kiểm soát hoặc giao diện API/test data đã được phê duyệt.

## 7. Pipelines, runner, webhook và bí mật

Thiết kế quyền cho người ngoài không dừng ở Git. Các thao tác push/PR có thể kích hoạt build, kiểm thử, tạo artifact hoặc các luồng deploy trong Bitbucket Pipelines và hệ thống bên ngoài.

### 7.1. Tách quyền truy cập mã và quyền vận hành

| Thành phần | Rủi ro khi cấp quyền quá rộng | Cách kiểm soát |
| --- | --- | --- |
| **Pipelines** | Mã do nhà thầu push có thể ảnh hưởng job build và cách xử lý secret | Rà soát trigger, branch restrictions, biến nhạy cảm, quyền deployment |
| **Deployment environments** | Người ngoài kích hoạt bước triển khai môi trường thật | Phân tách quyền và duyệt deploy theo môi trường, chỉ người có trách nhiệm được thực thi |
| **Runner tự quản** | Job có thể thực thi trên tài nguyên mạng/máy của nhóm | Cô lập runner, giới hạn secret và quyền hạ tầng, kiểm tra job nào được chạy |
| **Webhook** | Payload hoặc receiver tích hợp lan truyền thay đổi sang công cụ khác | Xác minh endpoints, cách xác thực, bộ lọc repo/branch và quyền của bot nhận event |
| **Token/SSH keys** | Secret của nhân viên hoặc bot bị chia sẻ với nhà thầu | Cấp danh tính riêng, token tối thiểu theo repo/job, rotate và revoke khi hoàn tất |
| **Package / artifact / registry** | Quyền publish/triển khai rộng hơn quyền viết mã | Tách quyền publish, review và release khỏi quyền sửa feature branch |

Không mặc định rằng cấp **Repository Write** tự trao quyền xem toàn bộ secret hoặc quản trị runner: các quyền và cơ chế truy cập cần **kiểm tra theo đúng tính năng**. Tuy nhiên mã do người ngoài đóng góp có thể **được pipeline thực thi**, nên phải đánh giá cả đường đi từ **PR → build → secret → deployment**.

### 7.2. Một workflow tối thiểu để kiểm thử an toàn

1. Cộng tác viên chỉ push vào branch `vendor/*`.
2. PR từ branch này chạy unit test/lint trong môi trường hạn chế, không nhận secret production.
3. Maintainer nội bộ review diff, kiểm tra các file pipeline/infra đặc biệt nhạy cảm.
4. Build đủ điều kiện và reviewer phê duyệt trước khi người nội bộ merge vào `main`.
5. Deploy production dùng bước riêng do người/nhóm phát hành điều khiển.

Đây là **quy trình thiết kế gợi ý**, không phải cấu hình mặc định của mọi repository. Cần kiểm tra chính sách Pipelines và quyền deployment thực tế của dự án.

## 8. Xác minh quyền bằng các bài kiểm tra rõ ràng

Sau khi gửi lời mời, admin nên kiểm tra từ **tài khoản cộng tác viên** và từ **một tài khoản không được cấp quyền**.

### 8.1. Ma trận nghiệm thu

| Tình huống | Cách kiểm tra | Kỳ vọng |
| --- | --- | --- |
| Repo cần xem | Người ngoài đăng nhập và mở Source của repo được cấp Read/Write | Xem được |
| Repo ngoài phạm vi | Cùng tài khoản thử mở `identity-service` | Không truy cập mã private |
| Clone với Read | Sao chép URL từ nút Clone, `git ls-remote` hoặc clone với danh tính thật | Đọc được remote |
| Push với Read | Trên repo **test**, thử push nhánh riêng | Bị từ chối |
| Push với Write | Trên repo **test**, push nhánh `vendor/test-123` | Thành công nếu nhánh cho phép |
| Push trực tiếp `main` | Trên repo **test** có branch restriction | Bị từ chối theo chính sách |
| Tạo PR | Mở PR từ branch test | PR được tạo, reviewer nội bộ nhận được |
| Merge PR | Người ngoài thử thao tác theo quyền được cấp | Bị giới hạn nếu không thuộc nhóm được merge |
| Pipeline | PR test chạy build an toàn, kiểm tra trạng thái | Hoạt động theo thiết kế, không có secret production |
| Group/project kế thừa | Kiểm tra Repository permissions, Project permissions và group | Không có quyền ngầm ngoài danh sách duyệt |

**Thử nghiệm ghi** phải thực hiện trong **repository sandbox** hoặc nhánh thử nghiệm do owner cho phép; tránh thử push trực tiếp lên production `main`. Không nhúng mật khẩu/token vào lệnh hoặc ảnh chụp màn hình.

### 8.2. Lệnh Git chỉ đọc để kiểm tra remote

Trong terminal với tài khoản đã được cấp quyền và phương thức HTTPS/SSH phù hợp:

~~~bash
# Thay URL giả lập bằng URL Clone thực tế từ Bitbucket.
git ls-remote https://bitbucket.org/team-platform/web-portal.git HEAD
~~~

Nếu đã clone repository:

~~~bash
git remote -v
git branch --show-current
git status
~~~

`git ls-remote` là thao tác đọc; nó không tạo commit hoặc push. Với repo private, Git có thể hỏi thông tin xác thực. Lỗi `401`, `403`, `Permission denied` hoặc `Repository not found` có thể đến từ **sai danh tính/token**, **thiếu quyền**, **sai URL** hoặc **chính sách workspace**, cần phân tích đúng nguyên nhân.

### 8.3. Đọc quyền hiệu lực trong UI

- Vào **Workspace settings → User directory** để xem thành viên và sử dụng **View access** nếu tính năng hiện diện.
- Atlassian lưu ý một số màn hình **View access** cho thấy group thành viên và quyền trực tiếp, **không liệt kê đầy đủ repo được truy cập thông qua group**. Vì vậy phải kiểm tra tiếp **User groups → Repositories**.
- Trong **Project settings → Project permissions**, kiểm tra các user/group có Read/Write/Create/Admin kế thừa.
- Trong **Repository settings → Repository permissions**, kiểm tra quyền user/group riêng cho repo, kể cả các ngoại lệ.

Đừng kết luận “đã xóa quyền” chỉ vì người đó không còn xuất hiện ở một bảng; có thể họ còn quyền từ group hoặc project khác.

## 9. Thu hồi quyền và kết thúc hợp đồng

Một bản thiết kế phân quyền hoàn chỉnh phải có **quy trình offboarding**, được ghi ngay từ khi onboarding.

### 9.1. Quy trình thu hồi

1. Owner nội bộ xác nhận **ngày kết thúc** và danh sách repo/nhóm/tài nguyên mà cộng tác viên từng sử dụng.
2. Gỡ user khỏi **nhóm bên ngoài** tương ứng; kiểm tra họ còn thuộc group nội bộ hoặc group khác không.
3. Gỡ các quyền **repository trực tiếp**; kiểm tra project permission và mọi đường cấp quyền khác.
4. Nếu không còn nhiệm vụ, xóa quyền/membership **workspace** theo quy trình quản trị.
5. Kiểm tra **API token**, **SSH key**, credential của bot và secret của hệ thống tích hợp mà đối tác từng quản lý; thu hồi hoặc rotate khi cần.
6. Rà soát webhook, runner, Pipelines variable, deployment access và tài khoản trong công cụ liên quan **nếu đối tác từng được cấp**.
7. Kiểm thử tài khoản đó không còn truy cập repository private; ghi bằng chứng, thời gian và người xác minh.
8. Hoàn tất yêu cầu của hợp đồng về **xử lý bản clone, dữ liệu, thiết bị và bản sao mã** vì Bitbucket không tự xóa dữ liệu đã được tải ra ngoài.

### 9.2. Những trường hợp dễ bỏ sót

| Sai lầm | Hệ quả | Cách tránh |
| --- | --- | --- |
| Xóa người khỏi một group nhưng vẫn để quyền trực tiếp | Người đó vẫn xem được một số repo | Kiểm tra cả repository + project + group |
| Hạ quyền ở repo khi có Project Write | Quyền kế thừa vẫn còn | Sửa tại **Project permissions** |
| Quên tài khoản thứ hai của người ngoài | Danh tính khác còn quyền | Xác nhận danh tính và danh sách tài khoản được duyệt |
| Chỉ revoke token cá nhân, bỏ sót automation credential | Bot vẫn tiếp tục truy cập | Kiểm kê token theo tài nguyên và secret store |
| Tưởng gỡ quyền là xóa hết bản clone | Mã đã tải vẫn còn trên thiết bị bên ngoài | Quy định bàn giao, hoàn trả/xóa dữ liệu và kiểm soát hợp đồng |
| Không kiểm tra quyền theo thời hạn | Quyền tồn tại vô thời hạn sau dự án | Đặt mốc review và người chịu trách nhiệm ngay khi cấp |

Bitbucket Cloud không mặc định cung cấp một **ngày hết hạn tự động cho mọi quyền user/group repository**. Nếu tổ chức cần quyền có thời hạn, phải thực hiện bằng quy trình tái xét hoặc automation đã kiểm thử phù hợp; **không giả định** rằng chỉ ghi ngày kết thúc vào ticket thì Bitbucket sẽ tự thu hồi.

### 9.3. Mẫu sổ theo dõi quyền

~~~text
Mã yêu cầu: EXT-2026-017 (minh họa)
Người được mời: contractor.one@vendor.example
Đơn vị: Vendor Alpha
Owner nội bộ: Platform Team Lead
Bắt đầu: 2026-12-15
Hết hạn: 2027-01-15

Workspace: team-platform
Repository: web-portal
Quyền được duyệt: Write (chỉ repository này)
Cách cấp: group ext-vendor-alpha-ui
Project permissions: Không
Workspace admin: Không
Branch: vendor/*; không push/merge trực tiếp vào main
PR reviewer: maintainer nội bộ
Pipelines/deployment: Không quyền quản trị hoặc secret production

Người phê duyệt: [Owner repo]
Người cấp: [Workspace/repo admin]
Ngày kiểm tra quyền: [Ngày, kết quả]
Ngày dự kiến thu hồi: 2027-01-15
Người chịu trách nhiệm thu hồi: [Tên]
Bằng chứng đóng yêu cầu: [Kết quả xác minh không còn quyền]
~~~

Địa chỉ email trong mẫu sử dụng domain `.example`, không phải người dùng thật. Sổ theo dõi chỉ chứa thông tin cần cho quản trị; không lưu token hay mật khẩu.

## 10. Bài thực hành tình huống

### Tình huống A — Chuyên gia kiểm thử 5 ngày

Một chuyên gia bảo mật cần đọc `orders-api` để báo cáo lỗi. Project `BACKEND` đồng thời chứa `billing-api` và `identity-service`. Họ không sửa mã.

**Câu hỏi:** Nên cấp Project Read hay Repository Read? Có cần Admin không?

**Phương án:** Cấp **Repository Read cho `orders-api`**, không cấp Project Read vì quá rộng. Không cấp Admin. Ghi hạn 5 ngày và quy trình thu hồi, xác minh không thể đọc hai repo còn lại. Nếu chỉ cần báo cáo kỹ thuật thay vì mã thật, có thể chuẩn bị một bản báo cáo/fixture không chứa bí mật.

### Tình huống B — Nhà thầu phát triển UI trong hai tháng

Ba lập trình viên Vendor Alpha cùng sửa `web-portal`. Họ cần tạo commit, push branch và mở PR; nội bộ giữ quyền merge và deploy.

**Phương án:** Tạo group `ext-vendor-alpha-ui`, default repository access **None**, cấp **Write** trên `web-portal`. Đặt branch restrictions chặn push/merge `main` với người ngoài. Dùng PR có reviewer nội bộ, build phù hợp, xem xét Premium nếu cần **bắt buộc** check. Không cấp nhóm nội bộ `developers` nếu nhóm đó có quyền tới các repo khác.

### Tình huống C — Nhà thầu yêu cầu Project Write “cho tiện”

Bên ngoài muốn sửa hai repo `ui-widget` và `ui-assets`; project cũng chứa `core-auth`. Người quản trị đề nghị Project Write vì chỉ cần một thao tác.

**Phân tích:** Project Write áp dụng cho **cả `core-auth`**, không đáp ứng phạm vi được duyệt. Nên cấp **Repository Write chỉ hai repo**, hoặc tách các repo được phép vào project phù hợp sau khi có quyết định kiến trúc. Không cấp quyền rộng để bù cho quy trình thao tác rườm rà.

### Tình huống D — Kết thúc hợp đồng nhưng vẫn clone được mã

Một người đã bị gỡ khỏi group đối tác nhưng vẫn `git clone` thành công một repository private.

**Hướng điều tra:** Kiểm tra xem tài khoản còn **Project Read**, repository direct access, group khác hoặc credential/danh tính khác không. Nếu repo đang public thì clone ẩn danh vẫn hợp lệ. Sau khi sửa các đường cấp quyền, kiểm thử lại bằng đúng danh tính; xử lý bản sao mã đã tải theo cam kết hợp đồng.

### Câu hỏi tự kiểm tra

1. Vì sao **Read** là quyền có tác động đáng kể với mã nguồn private, dù người dùng không push được?
2. Một nhà thầu chỉ cần sửa một repo trong project có 10 repo. Vì sao **Project Write** là lựa chọn có rủi ro?
3. Nếu muốn chặn người ngoài merge `main`, chỉ cấp **Write** có đủ không? Cần thiết lập nào khác?
4. Tại sao phải kiểm tra **group mặc định**, **project-level rights** và **direct repository rights** khi mời hoặc thu hồi người ngoài?
5. Nếu merge checks được hiển thị dưới dạng cảnh báo nhưng tổ chức cần chặn merge thực sự, cần kiểm tra điều kiện gói nào?
6. Vì sao việc tắt forking không đảm bảo người đã có Read không sao chép mã?
7. Một cộng tác viên bị xóa khỏi workspace có tự động làm các bản Git clone trên laptop biến mất không?

### Checklist hoàn thành

- [ ] Đã xác nhận danh tính, owner nội bộ, mục đích, thời hạn và phạm vi repository.
- [ ] Đã chọn **Read/Write** tối thiểu; không cấp Admin/Create nếu không có lý do được duyệt.
- [ ] Đã kiểm tra **Private/Public** và không để quyền project/group mặc định cấp rộng ngoài phạm vi.
- [ ] Đã xác minh **Repository permissions**, **Project permissions** và các group liên quan.
- [ ] Đã cấu hình branch restrictions và người được merge; phân biệt merge checks cảnh báo với Premium enforcement.
- [ ] Đã đánh giá quy trình fork/clone và các rủi ro Pipelines, runner, webhook, deployment secrets.
- [ ] Đã kiểm thử cả repo được cấp và repo không được cấp bằng danh tính phù hợp.
- [ ] Đã lập lịch tái xét/thu hồi và lưu bằng chứng, không lưu thông tin bí mật.

## Tài liệu tham khảo chính thức

- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): mức quyền Read/Write/Admin và cấu hình tại repository.
- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): quyền Read/Write/Create/Admin, phạm vi kế thừa, cách gỡ quyền.
- [Atlassian — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): thành viên, nhóm, lời mời và các hạn chế invite/domain.
- [Atlassian — Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/): group, default repository access và quyền trong workspace.
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): kiểm soát ai push/merge theo nhánh.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): điều kiện review/build và Premium enforcement.
- [Atlassian — Fork a repository](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/): giới hạn fork trong cùng workspace từ 01/07/2026.
- [Atlassian — Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/): các chính sách bảo vệ private content ở cấp workspace.
- [Atlassian — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/): tác động số lượng thành viên và gói dịch vụ; kiểm tra chi phí khi mời người ngoài.

> **Ghi nhớ:** Thiết kế quyền cho cộng tác viên bên ngoài là một **chu kỳ gồm phê duyệt → cấp quyền hẹp → kiểm thử → theo dõi → thu hồi**. Một quyền đúng tên nhưng **sai phạm vi** vẫn có thể để lộ nhiều mã nguồn hơn công việc yêu cầu.
