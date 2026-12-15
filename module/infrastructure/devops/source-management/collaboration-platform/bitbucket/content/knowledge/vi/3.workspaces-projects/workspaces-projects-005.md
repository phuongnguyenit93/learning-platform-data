# Mời thành viên, quản lý nhóm và thu hồi lời mời

Trong Bitbucket, việc thêm một người vào nhóm phát triển không chỉ là gửi email mời. Quản trị viên còn phải xác định người đó được tham gia **workspace** nào, thuộc **nhóm (group)** nào, có quyền truy cập **project/repository** nào và khi không còn cần cộng tác thì thu hồi những quyền gì. Nếu cấu hình không đúng, một thành viên mới có thể thấy mã nguồn ngoài phạm vi công việc; ngược lại, một người đã chấp nhận lời mời vẫn có thể không mở được repository do thiếu quyền.

Bài học thuộc chương **Workspace và project** của mô-đun **COLLABORATION_BITBUCKET**, tập trung vào thao tác cộng tác và kiểm soát quyền trên **Bitbucket Cloud**. Nội dung kết nối việc mời người dùng với các luồng Git, branch, pull request, code review, merge checks, Bitbucket Pipelines và hệ thống tích hợp trong quá trình phát triển theo nhóm. Cuối bài có phần phân biệt với Bitbucket Data Center.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **lời mời đang chờ**, **thành viên đã tham gia**, **quyền truy cập workspace** và **quyền truy cập repository**.
2. Xác định workspace đang quản lý người dùng trực tiếp trong Bitbucket Cloud hay thông qua **Atlassian Administration**.
3. Mời thành viên bằng email, cấp quyền qua nhóm, kiểm tra quyền project/repository và xử lý lời mời chưa được chấp nhận.
4. Hủy lời mời sai hoặc không còn cần thiết; phân biệt hủy lời mời với xóa thành viên/thu hồi quyền đã cấp.
5. Áp dụng nguyên tắc **quyền tối thiểu (least privilege)** và kiểm tra lại quyền sau mỗi thao tác.

## 2. Hiểu đúng các đối tượng quản trị

| Đối tượng | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| Atlassian account | Danh tính cá nhân đăng nhập dịch vụ Atlassian | Địa chỉ email phải đúng với tài khoản được mời; hai email có thể thuộc hai tài khoản khác nhau. |
| Workspace | Không gian cộng tác chứa project, repository và cấu hình của Bitbucket Cloud | Có quyền truy cập workspace **không đồng nghĩa** có quyền ghi vào mọi repository. |
| Project | Nhóm các repository cùng sản phẩm/đơn vị công việc | Có thể cấp quyền cho người dùng hoặc nhóm trên **toàn bộ repository** thuộc project. |
| Repository | Kho Git và thiết lập liên quan đến mã nguồn | Thường dùng quyền **Read**, **Write**, **Admin**; quyền project hoặc group có thể đã cấp quyền tại đây. |
| User group | Tập người dùng có chung vai trò, ví dụ developers, reviewers, contractors | Cho phép cấp, thay đổi và thu hồi quyền theo nhóm thay vì cấu hình từng người riêng lẻ. |
| Invitation (lời mời) | Yêu cầu gửi đến email để người nhận tham gia dịch vụ/workspace hoặc nhóm | Trạng thái **pending** khác với tài khoản đã được cấp quyền và đang sử dụng dịch vụ. |
| App/product access | Quyền được sử dụng Bitbucket Cloud trong một tổ chức quản trị tập trung | Với workspace quản lý qua Atlassian Administration, bước này khác với việc cấp quyền nội dung trong project/repository. |

Quyền truy cập một repository có thể đến từ nhiều đường: người dùng được cấp trực tiếp, thuộc nhóm có quyền, nhận quyền từ project hoặc có vai trò quản trị cao hơn. Khi điều chỉnh hoặc thu hồi quyền, **cần kiểm tra toàn bộ các đường cấp quyền đang có**, đồng thời kiểm tra branch restrictions và các chính sách khác.

Ví dụ:

~~~text
Workspace: software-company
|
+-- Project: SALES
|   +-- repository: sales-api
|   +-- repository: sales-web
|
+-- Project: PLATFORM
    +-- repository: shared-infra

Các nhóm quản trị (minh họa):
  sales-developers  -> Write project SALES
  sales-reviewers   -> Read project SALES
  platform-team     -> Write project PLATFORM
  external-auditors -> Read repository sales-api (có thời hạn)
~~~

Nếu thêm một thành viên vào nhóm **sales-developers**, người đó có thể được quyền ghi các repository của project SALES. Việc mời người đó vào workspace trước hoặc sau khi cấp quyền phải tuân theo mô hình quản trị của workspace cụ thể.

## 3. Xác định nơi quản lý thành viên: hai mô hình Bitbucket Cloud

Atlassian đang sử dụng **hai mô hình quản trị** cho các workspace Cloud. Đây là điểm cần kiểm tra **trước** khi làm theo hướng dẫn giao diện.

| Tiêu chí | Workspace quản trị trong Bitbucket (mô hình trước đây) | Workspace được tạo/quản trị trong Atlassian Administration |
| --- | --- | --- |
| Quản lý người dùng và mời tham gia | Tại **Workspace settings → User groups / User directory** trong Bitbucket | Tại **admin.atlassian.com**, theo tổ chức và quyền quản trị |
| Ai quản lý lời mời? | Theo invite permissions của workspace; workspace admin và đôi khi thành viên được cho phép | **Organization admin** hoặc **User access admin** có phạm vi Bitbucket thích hợp |
| Quản lý nhóm | Nhóm workspace trong Bitbucket | Nhóm/quyền truy cập ứng dụng trong Atlassian Administration; quyền nội dung vẫn được áp dụng trong Bitbucket |
| Cấp quyền project/repository | Trong Bitbucket | Vẫn trong Bitbucket, sau khi người dùng có app access phù hợp |
| Cách nhận diện nhanh | Workspace settings có mục **User groups** thuộc **Access management** | Workspace mới có mục **User management** dẫn sang Atlassian Administration; User groups kiểu cũ có thể không hiện |

**Cách xác định:**

1. Mở workspace Bitbucket Cloud cần quản trị.
2. Vào biểu tượng **Settings → Workspace settings**.
3. Tìm khu vực **Access management** và **User groups**. Nếu có giao diện nhóm workspace cũ, dùng quy trình ở **mục 4**.
4. Nếu quản lý thành viên qua **User management** dẫn sang Atlassian Administration, dùng quy trình ở **mục 5**.
5. Nếu không thấy các mục tương ứng, kiểm tra lại **vai trò quản trị** của tài khoản; người dùng thường có thể không thấy chức năng này.

Lưu ý: việc **liên kết** một workspace cũ vào một tổ chức Atlassian không nhất thiết tự chuyển mô hình quản trị người dùng cũ sang mô hình mới. Cần kiểm tra giao diện và cấu hình thực tế thay vì suy đoán từ tên tổ chức.

## 4. Mời thành viên trong workspace quản trị trực tiếp ở Bitbucket Cloud

### 4.1. Chuẩn bị trước khi gửi lời mời

Hãy xác minh:

- Email người nhận chính xác, thuộc tổ chức/đối tác được phép truy cập.
- Mục đích cộng tác: xem mã (**Read**), push thay đổi (**Write**) hay quản trị (**Admin**).
- Người đó cần truy cập **project/repository nào**, trong bao lâu và ai phê duyệt.
- **Default group** của workspace đang được cấu hình thế nào. Người được mời qua một số luồng sẽ được thêm vào nhóm mặc định; nhóm này không nên được cấp quyền quá rộng.
- Giới hạn người dùng/gói dịch vụ và chính sách mời người ngoài tổ chức.

**Đặc biệt:** *default group* là nhóm mà người mới được đưa vào theo quy trình mời. **Default repository access** lại là quyền nhóm tự động được gán cho repository mới; đây là **hai cấu hình khác nhau** và có thể dẫn đến phạm vi truy cập không mong muốn.

### 4.2. Mời qua nhóm của workspace

Với tài khoản có quyền phù hợp:

1. Chọn workspace cần quản lý từ danh sách **All workspaces** hoặc menu hồ sơ.
2. Vào **Settings → Workspace settings → User groups**.
3. Chọn **Add members**.
4. Nhập email chính xác của thành viên (giao diện có thể cho phép nhập nhiều email một lần).
5. Chọn **User groups** phù hợp với vai trò cần cấp. Nếu cần, tạo nhóm trước bằng **Create group**, sau đó cấu hình quyền.
6. Kiểm tra lại email, nhóm và phạm vi truy cập; chọn **Confirm**.
7. Xác minh trạng thái thành viên hoặc lời mời. Nếu tài khoản chưa sẵn sàng, Bitbucket có thể gửi email hướng dẫn tạo tài khoản/tham gia.
8. Sau khi người dùng tham gia, thử mở repository đúng quyền được cấp và kiểm tra repository không thuộc phạm vi của họ.

Ví dụ: mời **lan@example.com** vào nhóm **sales-developers**. Nếu nhóm đã có quyền **Write** ở project SALES, sau khi lời mời hoàn tất, Lan có thể push nhánh lên các repository thuộc SALES theo chính sách nhánh. Nếu project SALES chưa cấp quyền cho nhóm, phải cấp quyền tại project trước khi kiểm tra quyền Git.

### 4.3. Hạn chế ai được gửi lời mời

Trong kiểu workspace cũ, workspace admin có thể vào **Workspace settings → Access controls** để xem/cập nhật **Invite permissions**:

- **Admins only:** chỉ workspace admin có quyền mời thành viên mới.
- **All members:** những đối tượng đủ điều kiện có thể mời; có thể áp dụng chính sách hạn chế **email domain** cho người mời không phải workspace admin.

Quyền mời không đồng nghĩa quyền **Admin** cho người mới. Atlassian nêu rõ workspace admin vẫn có thể mời đến các domain theo quyền admin ngay cả khi có quy tắc domain cho thành viên. Khi công ty cần kiểm soát chặt người tham gia, ưu tiên chỉ quản trị viên được gửi lời mời và xem xét thành viên trong default group trước khi cấp quyền nội dung.

### 4.4. Mời trực tiếp vào project hoặc repository

Có trường hợp chỉ cần cộng tác ở phạm vi hẹp:

1. Mở **project → Settings → Project permissions** hoặc **repository → Settings → Repository permissions / User and group access**.
2. Chọn **Add users or groups / Add members**, tùy màn hình.
3. Chọn user hoặc group; chọn quyền phù hợp.
4. Lưu và kiểm tra người dùng có đủ quyền tham gia workspace theo quy trình mời hay chưa.

**Nên ưu tiên cấp quyền qua nhóm ở project** khi nhiều người cùng vai trò. Với người ngoài cần xem đúng một repository, cấp quyền ở phạm vi repository phù hợp hơn. Đừng cấp toàn workspace nếu chỉ cần đọc một kho mã.

## 5. Mời thành viên trong workspace dùng Atlassian Administration

Đối với workspace **được quản trị trong Atlassian Administration**, danh tính, lời mời và quyền truy cập ứng dụng được quản lý tập trung. Thông thường cần vai trò **Organization admin** hoặc **User access admin** phụ trách Bitbucket. Quản trị viên chỉ có quyền project hoặc repository không tự có quyền mời người vào Bitbucket workspace theo mô hình này.

### 5.1. Quy trình mời người

1. Đăng nhập [Atlassian Administration](https://admin.atlassian.com/) và chọn **organization** đúng.
2. Vào **Directory → Users → Invite users** (nếu tổ chức dùng centralized user management).
3. Nhập email cá nhân cần mời; tránh mời nhầm email/tài khoản Atlassian khác của cùng một người.
4. Chọn **vai trò/app access** cho Bitbucket workspace phù hợp; nhóm mặc định liên quan có thể được gán theo vai trò.
5. Nếu cần, chọn thêm **group** cho người dùng hoặc hoàn tất việc phân nhóm sau khi người đó tham gia.
6. Rà soát danh sách email, workspace/ứng dụng, vai trò và nhóm; nhấn **Invite users**.
7. Kiểm tra trạng thái ở **Directory → Users**, rồi vào Bitbucket để cấp hoặc xác nhận **project permissions / repository permissions**.

Giao diện tổ chức có thể khác theo chế độ quản trị người dùng **centralized** hoặc **original**. Nếu thấy bộ menu khác, sử dụng mục Invite/Users tương đương theo hướng dẫn hiện hành. Người dùng được tạo bởi hệ thống danh tính (SCIM/Google Workspace) có thể **không nhận email mời thủ công**; khi đó cần kiểm tra cơ chế provisioning và app access.

### 5.2. Quyền ứng dụng và quyền mã nguồn là hai bước

~~~mermaid
flowchart TD
    A["Kiểm tra người dùng và email"] --> B{"Workspace quản trị ở đâu?"}
    B -->|Bitbucket| C["Mời vào User groups trong workspace"]
    B -->|Atlassian Admin| D["Mời/cấp Bitbucket app access tại tổ chức"]
    C --> E["Xác minh thành viên hoặc lời mời đã chấp nhận"]
    D --> E
    E --> F["Cấp group + project/repository permissions"]
    F --> G["Kiểm tra quyền Git, PR và phạm vi repository"]
    G --> H{"Còn cần quyền?"}
    H -->|Có| I["Rà soát định kỳ"]
    H -->|Không| J["Thu hồi quyền theo đúng mô hình quản trị"]
~~~

Ví dụ: nhân viên mới được mời vào Bitbucket Cloud qua Atlassian Administration và xuất hiện trong Directory, nhưng vẫn nhận lỗi khi clone **sales-api**. Nguyên nhân có thể là tài khoản đã có **app access** nhưng **chưa được cấp quyền Read** đối với repository hoặc project SALES. Kiểm tra ở đúng tầng quyền, không gửi nhiều lời mời trùng lặp.

## 6. Tổ chức và quản lý nhóm theo vai trò

### 6.1. Vì sao dùng group?

Quản trị từng người sẽ khó bảo trì khi số lượng repository tăng lên. Nếu có 20 nhà phát triển và 12 repository, việc cấp từng quyền riêng lẻ dễ sinh sai sót. Nhóm theo vai trò giúp áp dụng cùng chính sách cho nhiều người, tiếp nhận thành viên mới và thu hồi quyền khi thành viên chuyển nhóm.

Ví dụ thiết kế nhóm:

| Group minh họa | Phạm vi quyền mong muốn | Người thuộc nhóm |
| --- | --- | --- |
| checkout-developers | **Write** project CHECKOUT | Kỹ sư xây tính năng checkout |
| checkout-reviewers | **Read** project CHECKOUT; review PR theo thiết lập | Người review không cần push mã |
| release-maintainers | Quyền cần thiết cho thao tác phát hành ở phạm vi giới hạn | Kỹ sư phụ trách release |
| audit-readonly | **Read** repository được phê duyệt trong thời hạn kiểm toán | Kiểm toán viên nội bộ/đối tác |
| workspace-admins | Quyền quản trị workspace hoặc ứng dụng khi thực sự cần | Số ít quản trị viên được ủy quyền |

Các tên này chỉ là ví dụ. **Người có quyền Read không mặc nhiên được merge PR**; quyền thao tác phụ thuộc chính sách repository, branch restrictions, merge checks và gói/tính năng được bật.

### 6.2. Các mức quyền dự án và kho mã

Trong Bitbucket Cloud, **Project permissions** có bốn mức phổ biến theo thứ tự bao hàm:

| Mức ở project | Ý nghĩa |
| --- | --- |
| Read | Xem và clone mã nguồn thuộc project |
| Write | Quyền Read và cập nhật mã trong repository thuộc project (trong giới hạn chính sách nhánh) |
| Create | Quyền Write và tạo repository trong project |
| Admin | Quản trị cấu hình, quyền và repository thuộc project |

Ở mức **Repository permissions**, các mức phổ biến là **Read**, **Write**, **Admin**. Việc tạo repository nên quản lý ở project bằng quyền Create/Admin theo tài liệu sản phẩm mới, thay vì trông chờ một cấu hình tạo repo cũ trên group.

**Không cấp Admin chỉ để xem pull request hoặc push code.** Người có quyền quản trị repository có thể thay đổi thiết lập, phân quyền và xóa repository, nên phải được phê duyệt riêng.

### 6.3. Tạo và cập nhật nhóm

**Đối với workspace quản trị trong Bitbucket:**

1. Vào **Workspace settings → User groups → Create group**.
2. Đặt tên theo đội/vai trò, ví dụ **payments-developers**.
3. Cấu hình **workspace permissions** và **default repository access** theo yêu cầu (thường không mặc định Admin).
4. Thêm thành viên cần thiết và gán quyền cho group tại **Project permissions** hoặc **Repository permissions**.
5. Kiểm tra nhóm có quyền trên repository **đang tồn tại**; tạo nhóm mới không bảo đảm tự được cấp quyền tại tất cả repo cũ.
6. Khi đổi quyền default cho **repository mới**, xem lại quyền trên **repository đã tồn tại** vì chúng có thể không thay đổi theo.

**Đối với workspace quản trị bằng Atlassian Administration:**

1. Quản lý **nhóm người dùng và app access** trong tổ chức theo quyền admin được cấp.
2. Tại Bitbucket Cloud, mở **Project permissions** hoặc **Repository permissions** để gán group với quyền nội dung.
3. Kiểm tra nhóm mặc định và nhóm có vai trò quản trị; không xem mọi group của tổ chức là có quyền Git một cách tự động.

Một người có thể thuộc nhiều nhóm, ví dụ **payments-developers** và **oncall-maintainers**. Do đó, xóa người này khỏi một nhóm có thể **chưa thu hồi hết quyền** nếu nhóm khác hoặc quyền trực tiếp vẫn cho phép truy cập.

### 6.4. Quyền nhóm và chính sách Git cần phối hợp

Giả sử nhóm developers có **Write** trên repository. Quyền này có thể cho phép push các nhánh thông thường, nhưng doanh nghiệp vẫn nên đặt **branch restrictions** trên **main** và yêu cầu PR được review, build thành công trước khi merge. **Group permissions** quyết định ai được tham gia tài nguyên; **branch restrictions và merge checks** quyết định các thay đổi mã được thực hiện theo quy trình nào.

Khi bật Bitbucket Pipelines hoặc webhook, không cấp Admin cho tất cả thành viên chỉ để xem trạng thái build. Hãy phân quyền vừa đủ cho người thiết lập pipeline, runner, secrets và webhook; giới hạn tài khoản hoặc token tích hợp riêng với thành viên con người.

## 7. Hủy lời mời đang chờ và gửi lại lời mời

**Hủy lời mời (cancel invitation)** dành cho trường hợp lời mời **chưa được chấp nhận hoặc chưa hoàn tất**. Đây không phải cách gỡ quyền của một người đang là thành viên hoạt động.

| Tình huống | Thao tác đúng |
| --- | --- |
| Gõ sai email hoặc mời nhầm người | Hủy lời mời pending, kiểm tra trạng thái, sau đó mời lại đúng email |
| Lời mời quá hạn hoặc không còn nhu cầu | Hủy lời mời đang chờ, kiểm tra không còn pending ở nhóm liên quan |
| Người nhận chưa thấy email | Kiểm tra email, hộp Spam/Junk, bộ lọc mail; có thể **Resend invitation** |
| Người đã chấp nhận và có quyền mã nguồn | Dùng quy trình **thu hồi quyền thành viên/app access**, không chỉ hủy lời mời |
| Người được mời vào nhiều nhóm | Kiểm tra pending invitation trong **tất cả nhóm** đã mời |

### 7.1. Hủy trong workspace quản trị tại Bitbucket

1. Vào **Workspace settings → User groups**.
2. Mở từng nhóm mà email được mời tham gia.
3. Mở danh sách **Invitations pending / Pending invitations**.
4. Tìm đúng địa chỉ email, chọn **Cancel invitation**.
5. Kiểm tra các nhóm khác để chắc chắn email đó không còn lời mời pending. Nếu email bị nhập sai, chỉ mời lại sau khi đã xử lý lời mời cũ.

Tài liệu hỗ trợ Bitbucket nhấn mạnh cần xóa lời mời đang chờ ở **mọi nhóm liên quan** nếu muốn loại bỏ hoàn toàn trạng thái mời của người dùng. Các nhãn menu có thể khác giữa phiên bản giao diện.

### 7.2. Hủy trong workspace quản trị bằng Atlassian Administration

1. Đăng nhập **admin.atlassian.com** với vai trò quản trị phù hợp; chọn đúng organization.
2. Vào **Directory → Users**, tìm email được mời và kiểm tra trạng thái.
3. Nếu có hành động **Cancel invitation**, thực hiện trên đúng người dùng đang pending. Nếu giao diện không cung cấp hành động này, sử dụng quy trình quản trị người dùng/app access tương ứng và **xác minh lời mời không còn hiệu lực**; không giả định menu Bitbucket cũ áp dụng cho workspace này.
4. Kiểm tra app access Bitbucket, nhóm liên quan và danh sách người dùng; nếu cần mời lại, hãy bảo đảm lời mời cũ đã được xử lý.

Một số tài khoản được cung cấp qua **SCIM hoặc Google Workspace** có trạng thái được đồng bộ từ IdP. Trong tình huống này, thay đổi trong Atlassian Admin có thể cần thực hiện đúng nguồn danh tính hoặc chính sách đồng bộ; gửi email mời riêng chưa chắc giải quyết được nguyên nhân.

### 7.3. Gửi lại lời mời

Với workspace quản trị tại Bitbucket:

- Mở **Workspace settings → User groups → [nhóm] → Invitations pending**, chọn **Resend invitation**.
- Nếu mời từ repository, vào phần **Settings → User and group access**, tìm lời mời pending và chọn gửi lại.

Với Atlassian Administration:

- Trong **Directory → Users**, quản trị viên có quyền phù hợp có thể tìm người dùng và sử dụng **Resend invitation** nếu chức năng hiển thị.
- Không phải mọi vai trò user access admin đều được quyền gửi lại lời mời ở **cấp organization**; chức năng có thể cần organization admin.

Trước khi gửi lại, yêu cầu người nhận kiểm tra Spam/Junk, bộ lọc doanh nghiệp, địa chỉ email, cài đặt nhận **Product Invitations**, cũng như đường dẫn email có bị công cụ bảo mật của tổ chức thay thế hay chặn.

## 8. Thu hồi quyền của thành viên đã tham gia

Khi một nhân viên chuyển nhóm, nhà thầu hết hợp đồng hoặc tài khoản bị cấp sai, **việc xóa một lời mời cũ không cắt quyền truy cập hiện tại**.

### 8.1. Thu hồi theo phạm vi nhỏ nhất cần thiết

Nếu người dùng vẫn làm việc ở công ty nhưng không còn tham gia project CHECKOUT:

1. Xóa người đó khỏi nhóm CHECKOUT (hoặc bỏ quyền group trên project nếu thay đổi cho cả nhóm).
2. Xóa quyền cấp **trực tiếp** tại project/repository nếu có.
3. Kiểm tra họ có tiếp tục được quyền qua nhóm khác, group mặc định hoặc quyền cấp ở phạm vi workspace hay không.
4. Thử quyền bằng tài khoản kiểm thử/quy trình được phê duyệt; xác nhận không thể đọc hoặc push repository riêng tư ngoài phạm vi.

**Lưu ý:** xóa người dùng khỏi **Project permissions** không tự động xóa họ khỏi workspace và không loại bỏ quyền đã cấp ở mức repository hoặc từ đường cấp quyền khác. Không nên tuyên bố đã thu hồi toàn bộ quyền chỉ sau một thao tác xóa ở project.

### 8.2. Xóa thành viên khỏi workspace cũ

Với workspace còn quản lý người dùng trong Bitbucket:

1. Mở **Workspace settings → User directory**.
2. Tìm người dùng.
3. Chọn **More actions (… ) → Remove**.
4. Xác nhận và kiểm tra người đó không còn quyền đối với các repository riêng tư thuộc workspace.

Thao tác này nhằm thu hồi quyền trên workspace đó; nó không xóa toàn bộ **Atlassian account** của người dùng ở các tổ chức/dịch vụ khác.

### 8.3. Thu hồi quyền app trong Atlassian Administration

Với workspace do Atlassian Administration quản trị:

1. Vào **User management** từ workspace hoặc đăng nhập **admin.atlassian.com**.
2. Chọn organization, vào **Directory → Users**, mở hồ sơ người dùng.
3. Tìm mục **Product access / App access** của Bitbucket workspace liên quan.
4. Dùng **Remove product access** hoặc thao tác tương ứng theo giao diện và quyền admin.
5. Kiểm tra lại quyền trong Bitbucket, nhóm, project/repository và các tích hợp được người đó quản lý.

Thu hồi **Bitbucket app access** chỉ liên quan phạm vi ứng dụng/workspace được chọn; **Remove user** khỏi toàn organization có hậu quả rộng hơn và không phải lựa chọn mặc định nếu chỉ muốn gỡ quyền một repository.

### 8.4. Kiểm tra an toàn khi offboarding

Khi xử lý nghỉ việc hoặc tài khoản bị lộ, hãy kiểm tra cùng quy trình quản trị bảo mật:

- **SSH keys, API tokens, app passwords/credentials** hoặc tài khoản tích hợp riêng có được cấp và cần thu hồi/luân chuyển không.
- Người đó có quyền quản trị **Bitbucket Pipelines, deployment variables, runner, webhook** hay không.
- Repo có phải **public** hay không; rút quyền khỏi workspace không thể ngăn đọc một repository công khai.
- Có yêu cầu bàn giao quyền sở hữu, người phê duyệt PR, pipeline hoặc khóa triển khai không.
- Có quyền ngoài Bitbucket, ví dụ Jira, hệ thống CI/CD, cloud provider, IdP, mà quy trình rời nhóm cần xử lý riêng không.

Sau thu hồi, lưu bản ghi tác nghiệp nội bộ: người phê duyệt, thời điểm, workspace, các quyền đã kiểm tra và kết quả. Không lưu token hoặc thông tin bí mật vào bản ghi.

## 9. Ví dụ tình huống đầy đủ

**Bối cảnh:** Nhóm phát triển hệ thống thanh toán có workspace **payments-team**, project **PAY**, hai repository **payment-api** và **payment-ui**. Nhân viên mới **minh@example.com** cần phát triển tính năng, còn đối tác **audit@example.com** chỉ cần đọc **payment-api** trong hai tuần.

**Thiết kế quyền:**

| Người | Nhóm/phạm vi | Quyền | Lý do |
| --- | --- | --- | --- |
| Minh | **pay-developers** tại project PAY | Write | Phát triển trên cả hai repository |
| Đối tác | Quyền riêng tại **payment-api** | Read | Chỉ xem một repository, trong thời gian được phê duyệt |
| Chủ dự án | Nhóm quản trị project được phê duyệt | Admin ở project PAY | Quản trị quyền và repository liên quan |

**Thực hiện:**

1. Xác định workspace đang dùng kiểu quản trị nào.
2. Mời Minh theo email đúng; thêm vào nhóm **pay-developers** và cấp nhóm quyền **Write** tại PAY.
3. Mời đối tác đúng phạm vi; tránh vô tình thêm vào nhóm mặc định có quyền **Write** tất cả repository.
4. Kiểm tra Minh có thể clone và push nhánh **feature/** trong payment-api, nhưng không thể push trực tiếp lên **main** nếu branch restriction đã chặn.
5. Kiểm tra đối tác clone được payment-api nhưng **không** clone được payment-ui, **không** push được mã.
6. Nếu địa chỉ đối tác bị nhập thành **aduit@example.com**, hủy lời mời pending tới địa chỉ sai; xác nhận không còn lời mời ở các nhóm, rồi gửi lại đến **audit@example.com**.
7. Sau hai tuần, thu hồi quyền **Read** của đối tác và xác minh họ không còn truy cập repository riêng tư; nếu họ được cấp app access chỉ cho mục đích này, xem xét thu hồi app access theo đúng mô hình quản trị.

**Điểm cần chứng minh:** danh sách thành viên đúng **chưa đủ**. Phải kiểm tra hành vi thực tế (xem/clone/push, mở PR, phạm vi repository) và đường cấp quyền còn hiệu lực.

## 10. Sự cố thường gặp và cách xử lý

| Triệu chứng | Khả năng nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Không tìm thấy nút **Add members** | Workspace do Atlassian Admin quản trị hoặc người thao tác thiếu quyền | Xác định mô hình ở mục 3; kiểm tra vai trò admin |
| Người được mời không nhận email | Sai email, lọc spam, đã tắt nhận invitation, hệ thống mail chặn | Kiểm tra email, email preference, bộ lọc và Resend invitation |
| Người được mời đã đăng nhập nhưng không thấy repository | Chỉ có workspace/app access; chưa có quyền project/repository | Xác minh group và Project/Repository permissions |
| Người được mời thấy nhiều repository ngoài dự kiến | Default group/quyền project hoặc nhóm khác quá rộng | Rà soát default group và các quyền kế thừa/cấp trực tiếp |
| Hủy lời mời một lần mà vẫn thấy pending | Email còn lời mời ở nhóm khác | Kiểm tra và hủy ở tất cả nhóm liên quan |
| Xóa quyền ở project nhưng vẫn clone được repo | Quyền riêng tại repository hoặc group khác vẫn còn | Kiểm tra các đường cấp quyền khác và repo public/private |
| Thành viên mới có thể push nhánh nhưng không push **main** | Branch restriction đang hoạt động | Đây có thể là chính sách mong muốn; dùng PR theo quy trình |
| Xóa nhóm mặc định bị chặn | Workspace cần default group hợp lệ | Chọn nhóm mặc định khác trước, kiểm tra quyền của nhóm mới |
| Trạng thái mời không đổi dù đã đồng bộ user | Danh tính được cấp từ IdP/SCIM hoặc thao tác ở sai hệ thống | Kiểm tra nguồn provisioning và app role/group mapping |
| Người dùng có app access nhưng Bitbucket báo 403 | Thiếu quyền nội dung hoặc chính sách giới hạn tài nguyên | Kiểm tra repo/project, token và quyền tổ chức riêng biệt |

## 11. Quy trình quản trị đề xuất

Một quy trình đơn giản nhưng kiểm soát được:

1. **Yêu cầu truy cập:** người đề xuất nêu email, workspace, project/repository, mức quyền, lý do và ngày hết hạn (nếu có).
2. **Phê duyệt:** project owner hoặc người chịu trách nhiệm xác nhận phạm vi; quyền Admin cần phê duyệt riêng.
3. **Mời:** đúng hệ thống quản trị, đúng email và nhóm mặc định an toàn.
4. **Cấp quyền:** ưu tiên group tại project; dùng quyền repository khi cần phạm vi hẹp.
5. **Kiểm tra:** thực hiện thử nghiệm thực tế và ghi nhận người đã xác minh.
6. **Theo dõi:** rà soát lời mời pending định kỳ; hủy lời mời không sử dụng hoặc gửi lại sau khi xác minh thông tin.
7. **Rà soát/thu hồi:** khi chuyển nhóm, kết thúc hợp tác hoặc đến ngày hết hạn, gỡ toàn bộ đường cấp quyền cần thiết.

**Checklist thao tác nhanh:**

~~~text
[ ] Email đã được xác minh
[ ] Đúng workspace / đúng organization
[ ] Đã xác định kiểu quản trị Bitbucket hay Atlassian Administration
[ ] Có người phê duyệt và phạm vi quyền rõ ràng
[ ] Default group không mở rộng quyền ngoài dự kiến
[ ] Quyền project/repository cấp qua group phù hợp
[ ] Đã kiểm tra clone / push / PR theo vai trò
[ ] Lời mời pending được theo dõi và xử lý
[ ] Thu hồi quyền được kiểm tra ở mọi nguồn cấp
[ ] Đã kiểm tra secret/token và quyền tích hợp khi offboarding
~~~

## 12. Liên hệ với Bitbucket Data Center

Các thao tác **workspace invitation** ở trên dành cho **Bitbucket Cloud**. **Bitbucket Data Center** thường dùng cấu trúc **instance → project → repository**, quản lý người dùng/nhóm qua hệ thống danh tính nội bộ, directory (ví dụ LDAP/AD) hoặc cấu hình của ứng dụng và cấp quyền tại project/repository. Không thể áp dụng nguyên các menu **Workspace settings → User groups → Invitations pending** cho một instance Data Center.

Trong Data Center, nếu cần cho thành viên mới tham gia, phải thực hiện đúng quy trình **tạo/đồng bộ danh tính, cấp nhóm, cấp quyền project/repository**, rồi kiểm tra Git/PR. Khi người đó rời nhóm, việc vô hiệu hóa hoặc xóa tài khoản tại nguồn danh tính và kiểm tra các quyền liên quan cần được điều phối với người quản trị hạ tầng.

## 13. Bài tập thực hành

Bạn quản trị workspace **commerce** chứa hai project **STORE** và **FINANCE**. Nhóm **store-dev** có quyền Write project STORE; nhóm **finance-admin** có quyền Admin tại project FINANCE.

**Yêu cầu:**

1. Mời **tester@example.com** để xem mã STORE nhưng không sửa và không xem FINANCE.
2. Một quản trị viên lỡ gửi lời mời đến **tseter@example.com**. Mô tả cách hủy lời mời đó.
3. Đối tác **partner@example.com** đã chấp nhận lời mời, được cấp trực tiếp Read repository STORE và đồng thời thuộc **store-dev**. Có đủ không nếu chỉ xóa quyền Read trực tiếp khi đối tác kết thúc hợp đồng?
4. Nếu workspace thuộc Atlassian Administration, ai được mời người mới, nơi nào cấp app access và nơi nào cấp quyền nội dung?
5. Nếu tester có quyền Read nhưng không thể merge một PR, liệu có cần cấp Admin để sửa?

**Gợi ý đáp án:**

1. Tạo/chọn nhóm có **Read** tại STORE, hoặc quyền Read ở repository phù hợp; xác minh tester không có quyền FINANCE và không thuộc nhóm mặc định có quyền rộng.
2. Kiểm tra pending invitation tại mô hình quản trị phù hợp; hủy ở đúng email sai và mọi nhóm liên quan trước khi mời lại.
3. **Chưa đủ.** Đối tác còn quyền **Write** từ nhóm store-dev; cần gỡ các quyền nhóm và các đường cấp quyền khác, rồi xác minh.
4. **Organization admin/User access admin** thích hợp cấp quyền người dùng/ứng dụng tại Atlassian Administration; **Project/Repository permissions** quản lý trong Bitbucket.
5. **Không.** Kiểm tra chính sách PR/branch restrictions/merge checks và vai trò dự kiến; không nâng lên Admin chỉ để bỏ qua kiểm tra.

## 14. Tóm tắt kiến thức và nguồn tham khảo

- Mời người vào workspace là **bước tiếp nhận danh tính**; quyền Git thực tế phụ thuộc nhóm, project, repository và các chính sách bảo vệ nhánh.
- Workspace Cloud có thể quản lý người dùng trong **Bitbucket** hoặc **Atlassian Administration**; xác định đúng mô hình trước khi thao tác.
- Nên cấp quyền qua nhóm theo chức năng công việc và dùng mức **Read/Write/Create/Admin** phù hợp với phạm vi tương ứng.
- **Cancel invitation** dành cho lời mời đang chờ; thành viên đã tham gia cần **remove access** theo đúng tầng quyền.
- Thu hồi quyền phải xét **tất cả nguồn quyền**: trực tiếp, nhóm, project, workspace/app access, token và hệ thống tích hợp.

Tài liệu Atlassian để tra cứu thao tác và cập nhật giao diện:

1. [What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/) — phân biệt workspace cũ và workspace trong Atlassian Administration.
2. [Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/) — mời thành viên, nhóm mặc định và kiểm soát quyền mời trong Bitbucket.
3. [Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/) — nhóm, quyền mặc định, thay đổi quyền group và xóa nhóm.
4. [Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/) — Read/Write/Create/Admin, cấp và thu hồi quyền project.
5. [Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/) — quyền repository.
6. [Invite a user — Atlassian Administration](https://support.atlassian.com/user-management/docs/invite-a-user/) — quản trị danh tính và lời mời tập trung.
7. [How to remove users from a Bitbucket Cloud workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-bitbucket-cloud-users-from-the-plan/) — gỡ quyền ở hai mô hình workspace.
8. [Email notifications not working in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/email-notifications-not-working/) — xử lý pending invitations và gửi lại email.
9. [What are default groups in Atlassian?](https://support.atlassian.com/platform-experiences/docs/what-are-default-groups-in-atlassian/) — nhóm mặc định của Atlassian Administration.

*Lưu ý phiên bản:* Giao diện Bitbucket Cloud và Atlassian Administration tiếp tục thay đổi. Bài học nêu hai luồng quản trị theo tài liệu Atlassian tra cứu **tháng 12/2026**; trước khi thao tác trên workspace thật, xác minh menu, vai trò và chính sách áp dụng cho tổ chức.
