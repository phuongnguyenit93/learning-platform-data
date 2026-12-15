# Chuyển repository giữa project hoặc workspace

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, nhóm phát triển thường phải tái tổ chức kho mã khi một sản phẩm chuyển sang đội phụ trách mới, khi nhiều repository được gom theo sản phẩm hoặc khi tổ chức hợp nhất các workspace. Hai thao tác dễ bị nhầm lẫn là **đổi project của repository** và **chuyển quyền sở hữu repository sang workspace khác**. Chúng có ảnh hưởng rất khác nhau đến địa chỉ Git, quyền truy cập, cấu hình kiểm soát nhánh và tự động hóa.

Bài học thuộc chương **Kho mã** của module cộng tác phát triển trên Bitbucket. Người học sẽ thực hành cách xác định đúng mục tiêu di chuyển và kiểm tra tác động đối với repository Git, branch, pull request (PR), code review, merge checks, Bitbucket Pipelines, webhook, runner và những thành phần bảo mật liên quan.

Sau bài học, bạn có thể:

- Phân biệt **workspace**, **project** và **repository** trong Bitbucket Cloud.
- Chuyển repository sang project khác **trong cùng workspace** bằng cài đặt repository.
- Khởi tạo yêu cầu **transfer repository** sang workspace khác, hiểu bước chấp thuận của phía nhận và chọn project đích.
- Xác định trước các tác động đối với quyền truy cập, Git remote URL, project permissions, branch restrictions, reviewer và cấu hình Pipelines.
- Cập nhật Git remote tại máy cá nhân, kiểm tra khả năng fetch/push sau khi chuyển và phối hợp sửa các tích hợp bên ngoài.
- Lập kế hoạch kiểm tra trước và sau chuyển để hạn chế gián đoạn làm việc nhóm.

> **Phạm vi:** Nội dung áp dụng cho **Bitbucket Cloud** tại `https://bitbucket.org`. Bitbucket Data Center có giao diện, quyền và quy trình di chuyển khác. Tên menu trong Cloud có thể được Atlassian điều chỉnh theo thời gian; hãy dựa vào tên chức năng tương ứng khi thao tác.

## 2. Hiểu cấu trúc sở hữu repository

```mermaid
flowchart TD
    W1["Workspace: engineering-team"] --> P1["Project: BACKEND"]
    W1 --> P2["Project: PLATFORM"]
    P1 --> R["Repository: catalog-api"]
    P2 --> R2["Repository: service-utils"]
    W2["Workspace: platform-team"] --> P3["Project: SERVICES"]
    R -. "Đổi project trong cùng workspace" .-> P2
    R -. "Transfer ownership sang workspace khác" .-> P3
```

| Thành phần | Vai trò | Điều cần nhớ khi chuyển |
| --- | --- | --- |
| **Workspace** | Không gian sở hữu repository và quản lý thành viên, nhóm, tùy chọn chung. | Workspace ID là một phần của URL Git; đổi workspace làm thay đổi URL repository. |
| **Project** | Nhóm các repository liên quan trong **một workspace**, có thể có quyền và chính sách cấp project. | Đổi project trong cùng workspace không chuyển quyền sở hữu repository sang workspace khác. |
| **Repository** | Kho Git cụ thể với mã nguồn, commit, branch, tag, PR và các tính năng liên quan. | Repository được gán vào project, có quyền và cấu hình riêng bên cạnh các thiết lập kế thừa. |
| **Repository slug** | Định danh repo trong đường dẫn, ví dụ `catalog-api`. | Slug phải duy nhất trong từng workspace; hai project khác nhau trong cùng workspace không thể có hai repo trùng slug. |
| **Git remote** | URL mà máy của thành viên dùng để `clone`, `fetch`, `pull`, `push`. | Đổi project trong cùng workspace thường giữ nguyên URL; transfer workspace khiến URL đổi. |

Ví dụ một repository có URL:

```text
https://bitbucket.org/engineering-team/catalog-api.git
```

Nếu chuyển từ project `BACKEND` sang project `PLATFORM` nhưng vẫn thuộc workspace `engineering-team`, URL Git vẫn sử dụng `engineering-team/catalog-api` vì **project không nằm trong URL Git**.

Nếu chuyển repository sang workspace `platform-team` và giữ nguyên slug `catalog-api`, URL mới sẽ là:

```text
https://bitbucket.org/platform-team/catalog-api.git
```

Tên workspace và repo ở trên chỉ là ví dụ. Trong thực tế, hãy sao chép URL từ nút **Clone** của repository sau khi chuyển để tránh sai workspace ID hoặc slug.

### Hai con đường xử lý

| Câu hỏi | Nếu câu trả lời là... | Thao tác |
| --- | --- | --- |
| Repository có tiếp tục thuộc **workspace hiện tại** không? | **Có** | Chọn project khác trong **Repository settings → Repository details**. |
| Repository cần thuộc **workspace khác** không? | **Có** | Thực hiện **Transfer repository** và chờ quản trị viên/đại diện phía nhận chấp thuận. |
| Chỉ muốn nhóm khác được đọc hoặc đóng góp, nhưng vẫn giữ chủ sở hữu? | **Có** | Cân nhắc cấp **repository/project permissions** thích hợp thay vì chuyển repository. |
| Cần tạo bản sao độc lập để phát triển nhánh sản phẩm khác? | **Có** | Đánh giá clone/fork hoặc kế hoạch tạo repository mới; transfer là thao tác **đổi chủ sở hữu**, không tạo bản sao thứ hai. |

## 3. Chuẩn bị chung trước khi chuyển

Chuyển repo đang hoạt động có thể ảnh hưởng đến đồng đội đang push code, PR chưa merge, hệ thống build, webhook và quyền của service account. Nên chọn một khoảng thời gian phối hợp với nhóm, thông báo rõ **repository nào, nơi đến, người phụ trách và thời điểm xác nhận kết quả**.

### 3.1. Thu thập thông tin nền

Ghi lại các thông tin sau trong kênh quản trị được phép:

- Workspace ID nguồn, project nguồn, repository name/slug, URL Git hiện tại và trạng thái **Private/Public**.
- Workspace ID đích và project đích; xác nhận project đã tồn tại và khả năng nhận repository.
- Người có quyền quản trị repo nguồn và người quản trị workspace đích có thể chấp thuận transfer.
- Nhánh mặc định, branch restrictions, merge checks, default reviewers, PR đang mở và quy tắc review.
- Thành viên/nhóm có quyền **Read / Write / Admin**, quyền cấp project và các tài khoản tự động (bot/service account).
- Bitbucket Pipelines đang dùng hay không; các biến **workspace/repository/deployment**, runner, môi trường deployment và tích hợp CI/CD.
- Webhook, dịch vụ bên ngoài, cấu hình triển khai, tài liệu và các script có lưu URL cũ.
- Issue tracker và wiki của repository nếu được bật, cùng chính sách riêng tư của chúng.

Nếu cần đối chiếu mã nguồn trước và sau transfer, một thành viên có quyền đọc có thể chạy tại bản clone hiện hữu:

```bash
git remote -v
git branch -a
git log -1 --oneline
git ls-remote --heads origin
git ls-remote --tags origin
```

`git ls-remote` chỉ đọc thông tin các ref hiện có trên remote. Hãy lưu **mã commit của nhánh mặc định và những tag phát hành quan trọng**, tránh đưa mật khẩu, API token hoặc khóa bí mật vào biên bản.

### 3.2. Xác định quyền thực hiện

- **Đổi project:** người thao tác cần quyền chỉnh sửa thông tin repository và khả năng gán repo vào project đích; nếu thiếu quyền, hãy nhờ quản trị viên thực hiện.
- **Transfer workspace:** theo Atlassian, cần **quyền quản trị repository ở nguồn** để gửi yêu cầu. Người sở hữu hoặc quản trị viên phía nhận cần chấp thuận; trong bước chấp thuận sẽ chọn project ở workspace đích.
- **Tái cấu hình sau transfer:** cần người quản trị thích hợp tại workspace/project/repository đích để cấp quyền, đặt chính sách nhánh và sửa cấu hình Pipelines.

Không nên sử dụng tài khoản dùng chung hay tự cấp quyền vượt mức chỉ để hoàn thành việc chuyển. Nếu dự án có quy trình phê duyệt nội bộ, thực hiện quy trình đó trước khi thay đổi quyền sở hữu.

### 3.3. Kiểm tra tính tương thích về quyền riêng tư

Project trong Bitbucket Cloud có thể là public hoặc private. **Không thể chuyển một public repository sang private project** theo hướng dẫn thao tác thêm repository vào project của Atlassian. Khi transfer sang workspace khác, tính riêng tư của workspace, project, repository, issue tracker và wiki cũng có thể ảnh hưởng đến khả năng chấp thuận.

Không tự đổi repository từ Private thành Public để khắc phục lỗi giao diện: làm như vậy có thể công khai mã nguồn. Hãy chọn project đích và cấu hình tương thích với chính sách bảo mật trước, rồi trao đổi với quản trị viên nếu giao diện báo lỗi.

## 4. Trường hợp A — Chuyển repository sang project khác trong cùng workspace

**Ví dụ:** Repository `catalog-api` hiện thuộc project `BACKEND` của workspace `engineering-team`. Nhóm muốn gán repo sang project `PLATFORM`, vẫn giữ workspace `engineering-team`.

### Bước 1: Xác minh project đích

1. Mở workspace hiện tại, chọn **Projects** và kiểm tra project `PLATFORM` đã tồn tại.
2. Kiểm tra project đích là public hay private, quyền thành viên, các branch restrictions, merge checks, branching model và default reviewers cấp project.
3. Bảo đảm quyền riêng tư của repository tương thích với project đích. Nếu project chưa tồn tại, nhờ **workspace admin** tạo project theo chính sách nhóm.

### Bước 2: Đổi project của repository

1. Mở repository `catalog-api` trên Bitbucket Cloud.
2. Bên cạnh tên repository ở thanh bên, chọn **More actions (⋯) → Settings** để mở **Repository settings**.
3. Ở **Repository details**, tìm trường **Project**.
4. Chọn project đích `PLATFORM` trong danh sách.
5. Chọn **Save repository details**.

Theo tài liệu Atlassian, breadcrumb ở đầu trang sẽ cập nhật để hiển thị project mới. Chọn tên project trên breadcrumb để xác nhận repository đã nằm ở vị trí mong muốn.

### Bước 3: Xác minh sau khi đổi project

1. Mở **Projects → PLATFORM** trong workspace `engineering-team`; kiểm tra repo `catalog-api` xuất hiện.
2. Xác nhận URL Clone vẫn dùng workspace ID và slug cũ. Thông thường **không cần** đổi `git remote` ở máy.
3. Kiểm tra người cần làm việc có quyền đọc/ghi qua **project permissions** hoặc **repository permissions** đúng như mong muốn.
4. Mở các cấu hình **branch restrictions**, **merge checks**, **default reviewers** và **merge strategies** để xem chính sách project mới tác động thế nào lên repo.
5. Nếu nhóm dùng Pipelines, chạy một lượt kiểm tra phù hợp và xác nhận các service account hoặc key còn quyền cần thiết.

**Điểm cần chú ý:** Quyền và quy tắc đặt ở cấp project có thể được áp dụng tới các repository thuộc project đó. Vì vậy dù URL Git không đổi, khả năng push/merge hay danh sách reviewer tự động có thể thay đổi sau khi gán repo sang project mới.

## 5. Trường hợp B — Transfer repository sang workspace khác

**Ví dụ:** Repository `engineering-team/catalog-api` chuyển quyền sở hữu sang workspace `platform-team` và được xếp vào project `SERVICES`. Đây là một thao tác chuyển chủ sở hữu, gồm **bên gửi** và **bên nhận**.

```mermaid
sequenceDiagram
    participant S as Quản trị repo nguồn
    participant B as Bitbucket Cloud
    participant D as Quản trị workspace đích
    S->>B: Repository settings → Transfer repository
    S->>B: Nhập Workspace ID đích
    B-->>S: Thông báo transfer đang chờ
    B-->>D: Gửi lời mời chấp thuận qua email
    D->>B: Chọn project đích và Accept
    B-->>S: Repository thuộc workspace mới
    B-->>D: URL repo được cập nhật
```

### Bước 1: Phối hợp với phía nhận

Người phụ trách workspace đích cần xác nhận:

- Workspace ID **chính xác** (khác tên hiển thị của workspace).
- Project đích có tồn tại, người nhận có thể chấp thuận transfer và chính sách riêng tư cho phép tiếp nhận repo.
- Kế hoạch cấp quyền lại cho nhóm lập trình, reviewer, bot và tài khoản triển khai.
- Kế hoạch thay thế các biến/secret, runner và tích hợp ở nơi đến.

Nếu định giữ cấu trúc project giống workspace nguồn, hãy tạo project tương ứng tại workspace đích trước khi thực hiện transfer.

### Bước 2: Gửi yêu cầu transfer ở workspace nguồn

1. Mở repository `catalog-api` tại workspace `engineering-team`.
2. Chọn **More actions (⋯) → Settings** bên cạnh tên repository.
3. Trong **Repository details**, chọn **Manage repository** ở góc trên bên phải.
4. Chọn **Transfer repository**.
5. Nhập **Workspace ID** của nơi đến, ví dụ `platform-team` (không phải URL đầy đủ và không phải project key).
6. Kiểm tra tên workspace đích một lần nữa, rồi chọn **Transfer** để gửi yêu cầu.

Bitbucket hiển thị thông tin rằng yêu cầu chuyển đang chờ xử lý. Atlassian gửi email có liên kết chấp thuận hoặc từ chối cho chủ sở hữu/quản trị viên workspace nhận. Khi chưa được chấp thuận, repo **chưa hoàn tất chuyển giao**; người gửi có thể thu hồi yêu cầu từ giao diện nếu cần.

### Bước 3: Phía nhận chấp thuận và chọn project

1. Quản trị viên hoặc người được phép của `platform-team` mở email yêu cầu transfer.
2. Chọn liên kết đến trang **Transfer repository ownership** và đăng nhập đúng tài khoản nếu cần.
3. Kiểm tra repository và workspace nguồn/đích trên màn hình.
4. Chọn project **SERVICES** trong workspace nhận.
5. Chọn **Accept**.

Sau khi được chấp thuận, repository xuất hiện trong workspace đích, Bitbucket cập nhật URL repository trên server và repository được gán vào project đã chọn. Nếu người nhận chọn **Reject**, yêu cầu không hoàn tất và bên gửi được thông báo.

### Bước 4: Kiểm tra quyền sau transfer

Đây là bước **bắt buộc** về vận hành và bảo mật:

- Theo Atlassian, repository được chuyển **mất các nhóm quyền truy cập (access groups) từ nơi cũ** và **không tự kế thừa nhóm quyền mặc định** của nơi nhận. Quản trị viên cần cấp lại quyền thích hợp.
- Người sở hữu cũ **vẫn có quyền quản trị** repository ở vị trí mới theo hướng dẫn transfer của Atlassian; xem lại **Repository permissions / User and group access** và điều chỉnh hoặc thu hồi nếu không còn phù hợp.
- Kiểm tra các quyền cấp **project** tại đích, vì chúng có thể cấp quyền cho mọi repo trong project, kể cả repo vừa chuyển.
- Xác minh service account, token, SSH key hoặc access key phục vụ CI/CD có đúng phạm vi và quyền sau chuyển.
- Xem lại project-level branch restrictions, merge checks, default reviewers và merge strategies; các cài đặt cấp project ở workspace nguồn cần được tái cấu hình ở project mới nếu muốn duy trì chính sách tương đương.

**Repository không trở thành công khai chỉ vì chuyển workspace.** Tuy nhiên cần kiểm tra tính riêng tư, quyền kế thừa và đối tượng thực tế có thể truy cập ở nơi đến để tránh để lộ mã nguồn hoặc chặn nhầm đồng đội.

## 6. Cập nhật URL Git remote sau khi chuyển workspace

Sau transfer, đường dẫn Git đổi theo **workspace ID đích**. Atlassian khuyến nghị mọi thành viên đang có bản clone phải cập nhật remote URL hoặc clone lại. **Không cần xóa thư mục `.git`, không cần tạo commit mới và không cần viết lại lịch sử Git** để điều chỉnh địa chỉ remote.

### 6.1. Xem URL hiện tại

Tại thư mục repo ở máy:

```bash
git remote -v
git branch --show-current
```

Ví dụ remote cũ:

```text
origin  git@bitbucket.org:engineering-team/catalog-api.git (fetch)
origin  git@bitbucket.org:engineering-team/catalog-api.git (push)
```

### 6.2. Lấy URL mới từ nút Clone và cập nhật

Trên repository đã được chuyển, chọn **Clone** rồi sao chép URL **SSH hoặc HTTPS** phù hợp. Nếu repo local dùng remote `origin` và SSH:

```bash
git remote set-url origin git@bitbucket.org:platform-team/catalog-api.git
git remote -v
```

Hoặc nếu muốn sử dụng HTTPS với trình quản lý thông tin xác thực:

```bash
git remote set-url origin https://bitbucket.org/platform-team/catalog-api.git
git remote -v
```

Các URL trên là ví dụ. Nếu remote thực tế của bạn mang tên `bitbucket` hoặc tên khác, dùng đúng tên đó thay cho `origin`. Nếu repository có URL push tùy chỉnh (`pushurl`), cần kiểm tra riêng và cập nhật theo cấu hình đã phê duyệt.

**Không đưa API token hoặc mật khẩu vào URL** được lưu ở `.git/config`, tài liệu nhóm hoặc lịch sử shell. Sử dụng SSH key hoặc trình quản lý thông tin xác thực và phương thức xác thực được tổ chức cho phép.

### 6.3. Xác minh khả năng kết nối

```bash
git ls-remote --heads origin
git fetch origin
git remote -v
```

Hai lệnh đầu chủ yếu xác minh **quyền đọc** và URL remote. Nếu nhóm cần xác minh quyền ghi, nên dùng một **nhánh thử nghiệm** trong repository được phép, tạo commit hợp lệ và mở PR theo quy trình. **Không dùng `git push --force` hoặc push thẳng vào nhánh mặc định** chỉ để kiểm tra sau khi chuyển.

Khi fetch bị lỗi, kiểm tra tài khoản đăng nhập, SSH key/API token, quyền repo ở workspace mới và danh sách nhóm/quyền đã được cấp lại. Không coi một URL cũ còn mở được là bằng chứng rằng hệ thống bên ngoài đã cập nhật đầy đủ; nên sửa mọi tham chiếu cứng đến URL cũ.

### 6.4. Những nơi khác cần sửa đường dẫn

Ngoài bản clone Git của lập trình viên, cần tìm và sửa các địa chỉ phụ thuộc workspace/slug:

- File tài liệu và README, liên kết ở wiki, các link trên Jira/issue tracker hoặc hệ thống quản lý công việc bên ngoài.
- Lệnh `git clone` trong CI/CD bên ngoài, job build, deployment script, shell script và file cấu hình quản lý mã nguồn.
- URL repository trong môi trường IDE, credential manager, hệ thống mirror/backup và các bot tự động.
- Webhook hoặc ứng dụng nhận sự kiện nếu chúng lọc theo workspace ID, URL repo hoặc một định danh cụ thể.
- Các liên kết đến PR, commit, branch hoặc tài liệu được chia sẻ bên ngoài Bitbucket.

Bitbucket có cơ chế cập nhật URL trên server khi transfer, nhưng **không nên dựa hoàn toàn vào URL cũ** hoặc giả định mọi tích hợp sẽ tự theo dõi thay đổi. Kiểm tra lại từng liên kết và tích hợp quan trọng.

## 7. Đánh giá tác động đối với các thành phần của nhóm

| Thành phần | Đổi project trong cùng workspace | Transfer sang workspace khác |
| --- | --- | --- |
| **Git commit / branch / tag** | Repository vẫn là kho mã hiện tại; xác minh lịch sử sau thao tác. | Lịch sử commit đi cùng repo theo hướng dẫn Atlassian; đối chiếu branch/tag quan trọng sau transfer. |
| **URL Git** | Không đổi nếu workspace ID và slug không đổi. | Đổi theo workspace ID đích; cập nhật remote tại máy và các script. |
| **Issue tracker / wiki** | Vẫn thuộc repository; kiểm tra quyền và hiển thị. | Atlassian nêu issue tracker và wiki đi cùng repository; kiểm tra quyền riêng tư và liên kết. |
| **Project permissions** | Quyền cấp project mới có thể áp dụng cho repository. | Cần xem quyền project đích và cấu hình lại quyền thành viên/nhóm phù hợp. |
| **Access groups** | Kiểm tra quan hệ quyền cấp project/repo. | Nhóm quyền repo cũ bị mất và nhóm mặc định nơi nhận không tự kế thừa; cấp lại quyền. |
| **Branch restrictions / merge checks** | Kiểm tra quy tắc từ project mới và cài đặt cấp repo. | Cài đặt ở project cũ không tự xuất hiện tại project mới; tái thiết lập nếu cần. |
| **Default reviewers / merge strategy** | Danh sách/chính sách cấp project mới có thể ảnh hưởng PR. | Kiểm tra và tạo lại cài đặt cấp project đích theo quy định của nhóm. |
| **PR đang mở, review và liên kết** | Xác minh trạng thái, quyền reviewer và điều kiện merge. | Kiểm tra PR còn mở, reviewer, link và quyền sau khi thay đổi chủ sở hữu; không mặc định mọi tích hợp tiếp tục hoạt động. |
| **Bitbucket Pipelines** | Kiểm tra build với quyền và chính sách project mới. | Kiểm tra cấu hình chạy build và môi trường; **Deployment variables không được transfer** theo tài liệu Atlassian. |
| **Workspace variables / runners** | Vẫn ở workspace hiện tại nhưng phải kiểm tra quyền/khả năng sử dụng. | Phụ thuộc workspace đích; rà soát và thiết lập biến/runner cần thiết ở nơi nhận. |
| **Webhooks / tích hợp ngoài** | Kiểm tra điều kiện nhận sự kiện và quyền nếu thay project. | Kiểm thử lại endpoint, subscription, token và các hệ thống dùng URL cũ. |

### 7.1. Pipelines và bí mật triển khai

Một rủi ro được Atlassian ghi rõ: **Deployment variables đã cấu hình cho Bitbucket Pipelines không được chuyển theo repository** khi transfer workspace. Trước khi gửi yêu cầu chuyển, người được cấp quyền phải kiểm kê **tên, phạm vi môi trường, mục đích và nơi lưu** các biến này. Chỉ sao lưu giá trị bí mật trong **kho bí mật được tổ chức cho phép**; không đưa vào Markdown, ticket công khai, comment PR hoặc log.

Sau khi transfer:

1. Vào **Repository settings → Pipelines → Deployments** và thiết lập lại các biến deployment cần thiết.
2. Rà soát **Repository variables** và **Workspace variables**, vì các biến cấp workspace gắn với workspace sở hữu và không nên giả định môi trường mới có cùng cấu hình.
3. Xác minh các runner (nếu nhóm dùng self-hosted runners), quyền truy cập tài nguyên build, artifact và môi trường deployment.
4. Chạy pipeline kiểm thử an toàn, sau đó xác minh riêng quy trình deploy theo chính sách nhóm; không kích hoạt triển khai production chỉ để thử kết nối.

**Ví dụ:** Pipeline deploy tới staging dùng `DEPLOY_HOST` và `DEPLOY_TOKEN` ở nhóm biến deployment. Sau khi transfer, code `bitbucket-pipelines.yml` vẫn có thể được lưu trong Git, nhưng pipeline có thể thất bại nếu các biến triển khai không được thiết lập lại ở workspace/repository đích.

### 7.2. Webhook, runner và hệ thống ngoài

Webhook thường gửi sự kiện push, PR hoặc build sang dịch vụ khác. Dù URL endpoint trong cấu hình có thể vẫn tồn tại, **ứng dụng nhận** đôi khi kiểm tra repository workspace/slug, chữ ký hoặc token; vì vậy phải thử một sự kiện có kiểm soát và xem log phía nhận. Với runner, xác nhận runner online, loại runner phù hợp và chính sách cho phép repo mới sử dụng runner đó.

Những mục này là **checklist xác minh** sau chuyển, không khẳng định Bitbucket tự động xóa mọi webhook, runner hoặc repository variable. Tác động thực tế còn phụ thuộc cách nhóm cấu hình từng tích hợp.

## 8. Quy trình kiểm tra trước và sau chuyển

### Trước khi chuyển

| Việc cần xác nhận | Người phụ trách gợi ý | Bằng chứng |
| --- | --- | --- |
| Workspace/project nguồn và đích, mức Private/Public | Người sở hữu repo và quản trị viên đích | Tên, ID, project và chế độ hiển thị đã xác nhận. |
| Quyền quản trị bên gửi và người chấp thuận bên nhận | Quản trị viên | Các tài khoản có thể truy cập trang tương ứng. |
| Trạng thái PR, branch, commit và tag quan trọng | Tech lead / maintainer | Danh sách branch, mã commit và PR đang mở. |
| Quyền truy cập người dùng, nhóm và service account | Quản trị viên | Bảng quyền cần tái lập, không chứa bí mật. |
| Policies: branch restrictions, merge checks, reviewers | Chủ repo / lead | Checklist các chính sách mục tiêu. |
| Pipelines, Deployment variables, workspace variables, runner | DevOps | Danh mục cấu hình và cách phục hồi secret an toàn. |
| Webhook, external CI/CD và link hard-coded | DevOps / người vận hành | Danh sách hệ thống cần kiểm tra URL/sự kiện. |
| Thông báo lịch chuyển cho các thành viên | Người điều phối | Thành viên biết thời điểm và người hỗ trợ. |

### Sau khi chuyển

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Repo xuất hiện đúng workspace/project đích | Trang Source và breadcrumb hiển thị nơi đến mong muốn. |
| Commit, branch, tag và tài liệu quan trọng | Dữ liệu Git khớp danh mục đã ghi nhận. |
| Repo Private/Public và quyền nhóm | Chỉ đúng người được phép có quyền đọc, ghi, quản trị. |
| URL clone SSH/HTTPS | Bản clone test có thể `git fetch` qua URL mới. |
| Push/PR theo quy trình nhóm | Người có quyền tạo branch, mở PR; các hạn chế nhánh hoạt động đúng. |
| Reviewer, merge checks, branch restrictions | Chính sách kiểm soát thay đổi tương đương mục tiêu đã thống nhất. |
| Pipelines và biến deployment | Build/test đạt; biến deployment được thiết lập lại an toàn ở nơi đến. |
| Runner/webhook và tích hợp | Sự kiện thử có kiểm soát được xử lý thành công, không dùng URL cũ. |
| PR còn mở, wiki, issue tracker và liên kết | Có thể truy cập và hiển thị đúng quyền sau chuyển. |
| Thành viên được thông báo URL mới | Máy cá nhân, script CI và tài liệu đã cập nhật. |

## 9. Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Không thấy project đích trong danh sách | Project không thuộc workspace hiện tại, chưa được tạo hoặc người dùng thiếu quyền. | Kiểm tra đúng workspace, project đích và quyền thao tác; nếu sang workspace khác, dùng **Transfer repository**. |
| Lỗi khi chuyển repo public vào private project | Cấu hình riêng tư không tương thích. | Xác minh chính sách repository/project; không đổi public/private tùy tiện. |
| Transfer bị chặn do privacy, wiki/issue tracker | Quyền riêng tư workspace, project, repo hoặc tính năng liên quan không tương thích. | Soát các lớp quyền riêng tư, hỏi admin trước khi thay đổi. |
| Không thấy **Transfer repository** | Người thao tác thiếu quyền admin hoặc giao diện có vị trí menu khác. | Kiểm tra quyền repo nguồn; tìm **Manage repository → Transfer repository**. |
| Đã gửi transfer nhưng repo chưa có ở workspace mới | Yêu cầu còn chờ được chấp thuận hoặc bị từ chối. | Kiểm tra banner đang chờ, email người nhận và kết quả Accept/Reject. |
| `git fetch`/ `git pull` báo không tìm thấy repo | URL remote còn trỏ workspace cũ, tài khoản thiếu quyền hoặc SSH/HTTPS chưa đúng. | Lấy URL mới từ **Clone**, dùng `git remote set-url`, kiểm tra quyền và xác thực. |
| Sau transfer, đồng đội không còn đọc/ghi được | Access groups của nguồn không đi theo và không tự kế thừa nhóm đích. | Quản trị viên đích cấp lại quyền repo/project phù hợp. |
| PR bị chặn merge sau đổi project | Quy tắc cấp project mới có thể khác hoặc reviewers thiếu quyền. | Kiểm tra merge checks, branch restrictions và default reviewers. |
| Pipelines báo thiếu biến deployment | Deployment variables không được transfer. | Tạo lại biến ở Pipelines → Deployments bằng kho bí mật được phép. |
| Runner không được dùng hoặc webhook không có sự kiện | Runner gắn với workspace khác, hoặc tích hợp dùng URL/định danh cũ. | Kiểm tra quyền, cấu hình runner và URL/filter/secret của webhook. |
| Repo đích đã có repo trùng slug | Repository slug phải duy nhất trong workspace đích. | Phối hợp quản trị viên đặt tên/slug hợp lệ cho một phía trước khi chuyển. |

### Khi phát hiện sai quyền truy cập

Ưu tiên làm rõ ai đang có quyền xem mã trước khi tiếp tục phát triển. Quản trị viên nên điều chỉnh quyền ở workspace/project/repository theo chính sách bảo mật và ghi lại thay đổi. Không tự mở public repo hoặc chia sẻ token để khắc phục lỗi truy cập.

### Khi có lỗi sau transfer

Không cố sửa bằng cách xóa repo nguồn/đích, xóa lịch sử, `git push --force` hoặc sao chép `.git` giữa các dự án. Transfer là thao tác của Bitbucket Cloud; hãy kiểm tra **trạng thái yêu cầu, quyền người nhận, URL mới và cấu hình** trước. Nếu cần phục hồi, phối hợp với quản trị viên và Atlassian Support theo trạng thái thực tế, tránh giả định luôn có nút hoàn tác một lần nhấn.

## 10. Tình huống minh họa

### Tình huống 1: Chỉ tái phân loại một service

Nhóm có workspace `engineering-team`, project `BACKEND` và `PLATFORM`. Repository `catalog-api` sẽ được đội nền tảng quản lý nhưng tổ chức vẫn muốn giữ nguyên workspace.

**Cách làm:** Xác nhận quyền của project `PLATFORM`, đổi trường **Project** trong Repository details, bấm Save, rồi kiểm tra repository xuất hiện trong project mới. Các máy đã clone repo vẫn dùng URL `engineering-team/catalog-api.git`. Phải kiểm tra lại project permissions và merge checks áp dụng trên repository.

### Tình huống 2: Bàn giao dịch vụ sang workspace đội khác

Repository `catalog-api` cần thuộc workspace `platform-team`, project `SERVICES`. Nhóm dùng Bitbucket Pipelines để kiểm thử và triển khai staging.

**Cách làm:** Kiểm kê quyền, biến deployment và các tích hợp; quản trị viên repo nguồn gửi transfer tới `platform-team`; quản trị viên nơi nhận chọn `SERVICES` rồi Accept; cấp lại quyền, khôi phục Deployment variables từ kho bí mật, kiểm thử runner và webhook. Lập trình viên cập nhật remote sang `platform-team/catalog-api.git` và thử fetch/PR.

### Tình huống 3: Chỉ cần đội khác review code

Đội QA cần quyền đọc và phản hồi PR của repository nhưng quyền sở hữu repo vẫn thuộc đội phát triển ban đầu.

**Cách làm:** Xem xét cấp quyền Read hoặc quyền phù hợp trên project/repository và mời reviewer theo chính sách. Không cần chuyển project hoặc workspace chỉ để một nhóm khác xem mã; tránh tạo thêm công việc cập nhật URL và quyền không cần thiết.

## 11. Bài thực hành có thể tự kiểm chứng

**Bối cảnh:** Trong môi trường học tập được phép quản trị, bạn có workspace `training-dev` với project `APP` và `SHARED`, cùng workspace `training-platform` với project `SERVICES`. Một repository thử nghiệm `hello-service` có nhánh `main`, một vài commit và một pipeline mẫu. Người học cần phân biệt phương án đổi project và transfer workspace.

**Phần A — Đổi project trong cùng workspace:**

1. Ghi lại workspace ID, repository slug, project, URL Git và mã commit mới nhất trước khi chuyển.
2. Xác minh project `SHARED` tồn tại, quyền riêng tư và branch restrictions của project đó phù hợp.
3. Với tài khoản có quyền, chọn **Repository settings → Repository details → Project: SHARED → Save repository details**.
4. Kiểm tra breadcrumb, danh sách repository trong project `SHARED`, URL Clone và chính sách cấp project.
5. Trả lời: Có cần chạy `git remote set-url` không? Vì sao?

**Phần B — Lập kế hoạch và kiểm tra transfer workspace:**

1. Xác định người có quyền admin tại repo nguồn và quản trị viên `training-platform`.
2. Liệt kê quyền nhóm, PR chưa merge, biến Deployment, runner và webhook cần kiểm tra; **không chép giá trị secret**.
3. Trên repository thử nghiệm được phép chuyển, gửi **Transfer repository** tới workspace ID `training-platform`.
4. Để người nhận chấp thuận, chọn project `SERVICES` và xác nhận repo xuất hiện ở workspace mới.
5. Sao chép URL mới từ nút Clone; cập nhật remote ở bản clone thử và chạy `git ls-remote --heads origin` cùng `git fetch origin`.
6. Kiểm tra và tái lập đúng quyền, Deployment variables, CI/CD, runner, webhook và merge checks theo cấu hình mục tiêu.
7. Ghi lại những mục kiểm tra đạt/chưa đạt; báo cho người quản trị những mục chưa đạt. Nếu không có quyền admin, chỉ lập kế hoạch/đánh giá read-only và mô tả phần cần người được cấp quyền thực hiện.

**Mẫu báo cáo thực hành (không chứa bí mật):**

```text
Repository: ...
Workspace/project nguồn: ...
Workspace/project đích: ...
Loại thao tác: Đổi project / Transfer workspace
URL Git trước chuyển: ...
URL Git sau chuyển: ...
Mã commit nhánh mặc định trước/sau: ...
Trạng thái PR/branch/tag: ...
Đã kiểm tra quyền người dùng và nhóm: Có/Chưa
Đã xác minh merge checks/reviewers: Có/Chưa
Đã kiểm tra biến Deployment và Pipelines: Có/Chưa/Không áp dụng
Đã kiểm tra runner/webhook: Có/Chưa/Không áp dụng
Kết quả git fetch qua URL mới: ...
Các mục cần xử lý thêm: ...
```

### Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| Chọn thao tác | Phân biệt đúng thay project trong workspace với transfer sang workspace khác. |
| Quyền | Xác định được admin nguồn, phía nhận và quyền người dùng/nhóm cần tái lập. |
| Tính toàn vẹn | Xác nhận branch, commit, tag và repository tại nơi đến. |
| Kết nối Git | Biết trường hợp nào cần cập nhật URL remote, kiểm thử fetch qua URL đúng. |
| Chính sách nhóm | Kiểm tra quyền project, branch restrictions, merge checks, default reviewers. |
| Vận hành | Xác định được biến Deployment không đi theo transfer và kiểm thử Pipelines/webhook/runner phù hợp. |
| Bảo mật | Không công khai repository, tiết lộ secret hoặc vượt quyền để xử lý lỗi. |

## 12. Ghi nhớ

- **Đổi project** là chuyển cách phân nhóm repository trong **cùng workspace**; URL Git dùng workspace ID + repository slug nên thông thường không đổi.
- **Transfer repository** là chuyển quyền sở hữu sang **workspace khác**; người gửi cần quyền quản trị, phía nhận phải chấp thuận và chọn project đích.
- Sau transfer, **cập nhật Git remote URL**, **cấp lại quyền truy cập nhóm** và **kiểm tra quyền admin còn tồn tại**.
- **Deployment variables của Pipelines không được transfer**; cần ghi nhận và thiết lập lại qua quy trình quản lý bí mật an toàn.
- Project-level permissions, branch restrictions, merge checks, default reviewers và tự động hóa có thể ảnh hưởng ngay đến quá trình cộng tác sau chuyển.
- Kết thúc thao tác chỉ khi đã xác minh **mã nguồn, quyền, URL Git, pipeline và tích hợp** tại nơi đến, đồng thời thông báo đầy đủ cho thành viên liên quan.

## Tài liệu tham khảo chính thức

- [Atlassian — Add repositories to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-repositories-to-a-project/)
- [Atlassian — Transfer repository ownership](https://support.atlassian.com/bitbucket-cloud/docs/transfer-repository-ownership/)
- [Atlassian — Transfer repositories and groups to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/transfer-repositories-and-groups-to-a-workspace/)
- [Atlassian — Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/)
- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Atlassian — Add default reviewers to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-default-reviewers-to-a-project/)
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Change the remote URL to your repository](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/)
