# Quản lý submodule và quyền truy cập repository phụ thuộc

Một nhóm phát triển dịch vụ `checkout-api` trên Bitbucket Cloud muốn dùng chung mã hợp đồng API và thư viện xác thực với nhiều dự án. Nhóm giữ mỗi phần mã trong một Git repository riêng để owner có thể review, phát hành và quản lý quyền độc lập. **Git submodule** cho phép repository chính tham chiếu tới một commit của repository phụ thuộc mà không sao chép toàn bộ lịch sử mã vào repository chính.

Submodule giúp chia sẻ mã và phân tách quyền, nhưng tạo thêm bước tải dữ liệu và xác thực. Người clone repository chính có thể chưa có quyền đọc repository phụ; Pipelines có thể clone thành công mã chính nhưng không lấy được submodule; thay đổi trong repository phụ không tự cập nhật repository chính. Nếu không hiểu cơ chế này, nhóm dễ tạo build thiếu dependency, cấp quyền quá rộng hoặc vô tình triển khai commit chưa được review.

Bài thuộc chương **Dữ liệu và hiệu năng** của mô-đun **COLLABORATION_BITBUCKET**. Mô-đun học cách tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật quản lý thay đổi mã/phát hành theo nhóm. Phần kỹ thuật tập trung vào **Git submodule trên Bitbucket Cloud**, gồm repository riêng tư, quyền đọc, SSH access keys, access tokens, Pipelines và tối ưu clone. Các workspace/repository trong ví dụ là giả định.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mối quan hệ giữa **superproject**, submodule, Gitlink và file `.gitmodules`.
2. Tạo, clone, khởi tạo, cập nhật, kiểm tra và gỡ submodule bằng Git CLI.
3. Phân biệt commit được ghim trong superproject với branch theo dõi của repository phụ.
4. Giải thích vì sao thay đổi source ở repository phụ không tự thay đổi phiên bản được tham chiếu trong repository chính.
5. Thiết kế quyền Read/Write/Admin cho repository phụ thuộc mà không công khai source hoặc cấp quyền toàn workspace không cần thiết.
6. Chọn SSH access key, repository/project access token hoặc SSH user key phù hợp với local và CI.
7. Cấu hình Bitbucket Pipelines để xác thực và tải private submodule trong đúng step.
8. Hiểu khác biệt giữa clone depth của superproject và độ sâu fetch của submodule.
9. Tối ưu thời gian clone bằng selective initialization, shallow fetch, parallel jobs và quản lý nested submodules.
10. Xử lý lỗi URL, permission, authentication, commit không còn trên remote, detached HEAD và dữ liệu submodule không đồng bộ.
11. Xây dựng quy trình PR hai repository, kiểm tra dependency và phát hành có thể tái lập.

## 2. Submodule là gì và dữ liệu được lưu ở đâu?

**Superproject** là repository chính chứa mã ứng dụng. **Submodule** là một Git repository độc lập được gắn vào superproject tại một thư mục con. Superproject lưu **đường dẫn và commit ID** của submodule trong Git tree; nó không lưu toàn bộ nội dung repository phụ trong commit của chính mình.

```mermaid
flowchart TD
    A["Superproject: checkout-api"]
    B["Git tree của commit A1"]
    C["Gitlink: deps/shared-contracts"]
    D["Commit S7 trong repository shared-contracts"]
    E[".gitmodules<br/>path + URL"]
    F["Repository phụ thuộc<br/>shared-contracts"]
    A --> B
    B --> C
    C -->|"ghim commit"| D
    A --> E
    E -->|"vị trí để lấy repo"| F
    F --> D
```

Một submodule thường có ba phần:

| Thành phần | Nằm ở đâu? | Vai trò |
| --- | --- | --- |
| **Gitlink** | Git tree/index của superproject. | Lưu commit ID mà superproject yêu cầu submodule checkout. Git hiển thị entry này với mode `160000`. |
| **`.gitmodules`** | File được commit ở root superproject. | Khai báo tên submodule, path và URL để người khác biết repository phụ nằm ở đâu. |
| **Repository phụ** | Một Git repository riêng, thường ở Bitbucket Cloud. | Chứa source, commit, branch, tag, quyền truy cập và lịch sử riêng. |

Khi clone superproject mà chưa init submodule, thư mục submodule có thể tồn tại nhưng nội dung chưa được checkout. Điều này không có nghĩa commit cha bị thiếu; Git chỉ chưa tải repository phụ.

### 2.1. Gitlink ghim commit, không ghim branch

Giả sử repository `shared-contracts` có các commit:

```text
shared-contracts

main:  S4 --- S5 --- S6 --- S7 --- S8
                    ^
                    |
        superproject hiện ghim S6

checkout-api
main:  A1 --- A2 --- A3
              |
              +-- Gitlink deps/shared-contracts = S6
```

Nếu branch `main` của repository phụ đi từ `S6` lên `S7`, superproject vẫn dùng **`S6`** cho đến khi một commit mới của superproject thay đổi Gitlink. Đây là đặc điểm giúp build cũ có thể tái lập: commit của superproject xác định chính xác phiên bản submodule.

### 2.2. `.gitmodules` không chứa source code

Ví dụ file `.gitmodules`:

```ini
[submodule "shared-contracts"]
    path = deps/shared-contracts
    url = git@bitbucket.org:acme-eng/shared-contracts.git
```

- `shared-contracts` là tên logic của submodule.
- `deps/shared-contracts` là đường dẫn checkout bên trong superproject.
- `url` là địa chỉ Git remote của repository phụ.

`.gitmodules` là dữ liệu được commit và mọi người clone đều nhận được. URL phải ổn định, không chứa username/password/token riêng của một developer. Git lưu URL đã khởi tạo thêm trong `.git/config` cục bộ của superproject; người dùng có thể tùy chỉnh URL local mà không sửa file đã commit.

### 2.3. Relative URL và absolute URL

Submodule có thể khai báo URL tuyệt đối:

```ini
[submodule "shared-contracts"]
    path = deps/shared-contracts
    url = git@bitbucket.org:acme-eng/shared-contracts.git
```

Hoặc URL tương đối nếu các repository được bố trí cùng một cấu trúc remote:

```ini
[submodule "shared-contracts"]
    path = deps/shared-contracts
    url = ../shared-contracts.git
```

Git phân giải URL tương đối dựa trên remote mặc định của superproject. Chú ý quy tắc đường dẫn Git: repository nằm cạnh một superproject thường được tham chiếu bằng `../repo.git`, không phải `./repo.git`. URL tương đối hữu ích khi các repository được chuyển cùng nhau giữa những namespace có cùng cấu trúc, nhưng cần kiểm tra kỹ nếu superproject được fork sang workspace khác.

**Khuyến nghị:** Dùng URL tuyệt đối khi muốn cố định rõ workspace/namespace Bitbucket. Dùng URL tương đối chỉ khi nhóm kiểm soát cấu trúc repository và đã thử trên clone từ mọi remote/fork được hỗ trợ.

## 3. Khi nào nên dùng submodule?

Submodule phù hợp khi nhóm thực sự cần một **repository phụ thuộc độc lập**, có owner, vòng đời, quyền và release riêng.

| Nhu cầu | Submodule có phù hợp? | Lý do |
| --- | --- | --- |
| Nhiều ứng dụng dùng chung một thư viện nội bộ, cần review/release riêng. | **Có thể phù hợp.** | Mỗi ứng dụng ghim commit được kiểm thử của thư viện. |
| Mỗi dự án cần chọn một phiên bản commit khác nhau của cùng repository. | **Có.** | Gitlink ghim commit riêng theo superproject. |
| Chỉ muốn tổ chức một thư mục source lớn thành nhiều thư mục. | Thường **không cần**. | Monorepo có thể đơn giản hơn và giảm bước auth/clone. |
| Cần thư viện đã phát hành theo SemVer, dependency resolution và binary/package caching. | Cân nhắc package registry. | Package manager phù hợp với version, checksum và cache hơn. |
| Muốn sao chép source phụ vào repo chính nhưng không cần liên kết cập nhật thường xuyên. | Cân nhắc Git subtree hoặc vendor source. | Giảm yêu cầu clone nhiều repository. |
| Muốn lưu file lớn không phải source như dataset/media. | Cân nhắc Git LFS hoặc object storage. | Submodule vẫn tạo thêm một Git repository, không phải giải pháp file lớn. |

### 3.1. Trade-off về hiệu năng và vận hành

Submodule làm tăng:

- Số lần Git fetch/clone và số kết nối mạng trong local/CI.
- Thời gian khởi tạo build, nhất là khi có nhiều repository phụ hoặc nested submodules.
- Số quyền đọc cần cấp và số credential phải duy trì.
- Độ phức tạp khi review thay đổi đồng thời ở repository phụ và superproject.
- Rủi ro phụ thuộc remote: nếu repository phụ bị chuyển, xóa hoặc không khả dụng, build mới có thể không tải được commit được ghim.

Đổi lại, nhóm có thể quản lý lịch sử và quyền độc lập, tái sử dụng code theo commit và không phải copy thủ công source qua nhiều repository.

## 4. Thêm submodule vào superproject

Giả sử:

- Workspace: `acme-eng`.
- Superproject: `checkout-api`.
- Repository phụ: `shared-contracts`.
- Đường dẫn local trong superproject: `deps/shared-contracts`.

Người thêm submodule cần quyền **Write** vào superproject và quyền đọc repository phụ. Trước khi thêm, xác nhận URL bằng nút **Clone** của repository phụ trong Bitbucket.

### 4.1. Lệnh thêm submodule

```bash
# Trong thư mục checkout-api đã clone.
git status

git submodule add \
  git@bitbucket.org:acme-eng/shared-contracts.git \
  deps/shared-contracts

# Xem cấu hình và trạng thái.
cat .gitmodules
git status
git diff --cached --submodule
git submodule status
```

Lệnh `git submodule add` tạo/cập nhật:

1. File `.gitmodules`.
2. Gitlink cho `deps/shared-contracts` trong index.
3. Checkout repository phụ ở path đã chỉ định.

Commit thay đổi vào superproject:

```bash
git add .gitmodules deps/shared-contracts
git commit -m "Add shared contracts submodule"
git push
```

Commit của superproject chỉ lưu **Gitlink tới commit hiện tại** của submodule, không copy toàn bộ commit/lịch sử của thư viện vào repository chính.

### 4.2. Kiểm tra đúng repository và commit

```bash
# Kiểm tra cấu hình submodule.
git config --file .gitmodules --get-regexp '^submodule\.'

# Kiểm tra commit đang checkout trong submodule.
git -C deps/shared-contracts rev-parse HEAD

# Xem commit mà superproject đang ghi nhận trong index.
git ls-files --stage deps/shared-contracts

# Xem status của tất cả submodule.
git submodule status --recursive
```

Đối chiếu SHA của lệnh `git -C deps/shared-contracts rev-parse HEAD` với Gitlink trong superproject. Nếu khác nhau, Git sẽ báo submodule có thay đổi commit; người commit superproject cần chủ động review và stage Gitlink.

## 5. Clone và khởi tạo submodule

### 5.1. Clone lần đầu

Cách clone và init trong một lần:

```bash
git clone --recurse-submodules \
  git@bitbucket.org:acme-eng/checkout-api.git
```

Nếu superproject đã clone:

```bash
cd checkout-api
git submodule update --init --recursive
```

Ý nghĩa:

- `--init`: khởi tạo các submodule được khai báo và chưa được đăng ký trong `.git/config`.
- `update`: tải commit mà superproject ghi nhận và checkout nó.
- `--recursive`: tiếp tục init/update các submodule lồng bên trong submodule.

Không phải mọi dự án đều cần `--recursive`; nếu không có nested submodule, bỏ cờ này để tránh fetch không cần thiết.

### 5.2. Trạng thái submodule

```bash
git submodule status --recursive
```

Các tiền tố quan trọng:

| Dấu hiệu | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| Không có tiền tố bất thường | Submodule checkout khớp commit mà superproject ghi nhận. | Có thể tiếp tục kiểm thử. |
| `-` | Submodule chưa được khởi tạo. | Chạy `git submodule update --init`. |
| `+` | Commit checkout hiện tại khác Gitlink trong superproject. | Kiểm tra commit, quyết định cập nhật Gitlink hay checkout lại. |
| `U` | Submodule có xung đột merge. | Xử lý xung đột và stage Gitlink đúng commit. |

**Detached HEAD là trạng thái bình thường** sau `git submodule update`: Git checkout đúng commit mà superproject ghim, không checkout branch phát triển. Nếu cần phát triển thư viện, chuyển sang branch trong repository submodule riêng rồi tạo PR ở repository đó.

### 5.3. Kiểm tra sau clone

```bash
git submodule status --recursive
git -C deps/shared-contracts status --short
git -C deps/shared-contracts rev-parse HEAD
git diff --submodule
```

Nếu `git submodule status` có `-`, build chưa có nội dung dependency. Nếu có `+`, kiểm tra xem local có cố ý checkout một commit khác hay chỉ là dữ liệu cũ. Không bỏ qua các dấu hiệu này trong CI nếu build yêu cầu dependency chính xác.

## 6. Cập nhật phiên bản repository phụ

Có hai quy trình khác nhau:

1. **Theo commit đã ghim:** giữ nguyên dependency version được superproject yêu cầu.
2. **Theo branch upstream:** chủ động lấy commit mới nhất từ một branch của repository phụ rồi cập nhật Gitlink.

Không nhầm hai hành vi này.

### 6.1. Cập nhật theo commit được superproject ghim

```bash
git submodule update --init --recursive
```

Lệnh này checkout commit được ghi trong superproject. Nó không tự kéo branch `main` của repository phụ lên phiên bản mới nhất.

### 6.2. Cập nhật theo branch upstream

Trong `.gitmodules` có thể khai báo branch theo dõi:

```ini
[submodule "shared-contracts"]
    path = deps/shared-contracts
    url = git@bitbucket.org:acme-eng/shared-contracts.git
    branch = main
```

Sau đó:

```bash
git submodule update --init --remote deps/shared-contracts

# Kiểm tra commit mới được checkout.
git -C deps/shared-contracts log -1 --oneline

# Superproject phải stage Gitlink mới.
git add deps/shared-contracts
git diff --cached --submodule
```

`--remote` lấy trạng thái của remote-tracking branch thay vì SHA mà superproject đang ghi nhận. Nếu không khai báo branch, Git mặc định theo remote `HEAD`. Đây là thao tác **chủ động nâng dependency**, không phải hành vi clone thông thường.

**Không đặt `git submodule update --remote` trong pipeline build thông thường** nếu muốn build tái lập. Nếu pipeline tự lấy commit mới nhất, hai lần build cùng commit superproject có thể dùng hai phiên bản dependency khác nhau.

### 6.3. Quy trình release dependency được khuyến nghị

1. Owner repository `shared-contracts` tạo branch và PR.
2. CI của repository phụ chạy test, security scan và merge checks.
3. Reviewer duyệt và merge vào branch phát hành.
4. Owner repository phụ tạo tag/version nếu quy trình release yêu cầu.
5. Maintainer superproject chạy `git submodule update --remote` hoặc checkout commit đã chọn.
6. Review diff của Gitlink và release note của dependency.
7. CI superproject chạy lại integration tests với commit mới.
8. Mở PR superproject, reviewer xác nhận thay đổi dependency, merge và phát hành.

**Mỗi thay đổi Gitlink là một thay đổi dependency** và cần được review giống như nâng version một thư viện.

### 6.4. Xem diff giữa hai commit của submodule

```bash
git diff --submodule=log
```

Hoặc:

```bash
git submodule summary
```

Các lệnh này giúp reviewer xem những commit nào được thêm/bỏ giữa phiên bản cũ và mới. Nếu cần kiểm tra nội dung, mở commit/PR tương ứng trong repository phụ.

## 7. Quyền truy cập repository phụ thuộc trên Bitbucket Cloud

Một người có quyền Read trên `checkout-api` **không tự động** có quyền Read trên `shared-contracts`. Hai repository có thể khác owner, project, workspace hoặc nhóm được cấp quyền.

### 7.1. Quyền repository cơ bản

| Role | Khả năng trong repository | Vai trò với submodule |
| --- | --- | --- |
| **Read** | Xem, clone và fork code; không push. | Thường đủ cho developer/build chỉ tiêu thụ dependency. |
| **Write** | Đóng góp code, push branch theo restrictions. | Chỉ cấp cho người/team cần phát triển repository phụ. |
| **Admin** | Quản lý settings, quyền, xóa repository. | Chỉ cấp cho owner/admin của dependency. |

Quyền của superproject và repository phụ phải được cấp riêng. Nếu submodule private, người clone/build cần danh tính có **Read** đối với repository phụ, hoặc access key/token có phạm vi đọc tương ứng.

### 7.2. Phân quyền theo trách nhiệm

Ví dụ tổ chức:

| Nhóm | Superproject `checkout-api` | Submodule `shared-contracts` |
| --- | --- | --- |
| Team Checkout | Read/Write theo vai trò. | Read. |
| Team Platform | Read hoặc Write theo ownership. | Admin/Write theo vai trò owner. |
| CI pipeline của checkout | Có quyền clone source theo cấu hình Pipelines. | Chỉ Read để fetch submodule. |
| Release automation | Quyền được phê duyệt riêng. | Read; không cần push nếu chỉ build. |

Không cấp Write/Admin cho pipeline chỉ cần clone dependency. Nếu một bot cần cập nhật Gitlink, nó chỉ cần quyền Write trên **superproject** sau khi quy trình review/approval cho phép; nó không nhất thiết cần quyền Write vào repository phụ.

### 7.3. Public hay Private?

- **Public submodule:** bất kỳ ai có URL có thể clone; không cần credential cho repository đó, nhưng phải chấp nhận source công khai.
- **Private submodule:** chỉ user/token/key có quyền mới đọc được.
- Không chuyển repository sang Public để khắc phục lỗi CI 401/403. Kiểm tra URL, quyền Read và credential trước.

## 8. Chọn cơ chế xác thực phù hợp

Bitbucket Cloud hỗ trợ nhiều cách xác thực Git. Với dependency riêng tư, chọn phương án có **phạm vi nhỏ nhất** mà vẫn phù hợp với môi trường.

| Cơ chế | Phạm vi | Phù hợp với | Lưu ý |
| --- | --- | --- | --- |
| **Personal SSH key** | Theo quyền của user. | Developer làm việc hằng ngày. | Khi user có quyền thêm repo, key có thể truy cập các repo ấy. |
| **Repository Access key (SSH)** | Read-only trên repository gắn key. | Build server/CI cần clone một private repo. | Có thể thêm public key vào nhiều repo; phải theo dõi blast radius. |
| **Project Access key (SSH)** | Read-only các repository trong project. | Nhiều dependency cùng project. | Rộng hơn repo key; đánh giá mọi repo trong project. |
| **Repository access token (HTTPS)** | Một repository, scopes giới hạn. | Script/CI cần Git HTTPS tới một repo. | Không dùng như user đăng nhập; giữ token trong secret store. |
| **Project access token (HTTPS)** | Một project và các repo trong project. | Automation cần nhiều repo trong một project. | Là tính năng Premium; scope và expiry phải được xem xét. |
| **Workspace access token** | Workspace và tài nguyên được cấp. | Automation cần nhiều project/repo. | Phạm vi rộng; không chọn nếu chỉ cần một submodule. |

### 8.1. Repository Access key cho clone SSH read-only

Repository Access key cho phép một user/service xác thực qua SSH để clone/pull repository public hoặc private. Key:

- Cấp **read-only** trên repository gắn key.
- Không yêu cầu thêm user trong plan.
- Có thể được thêm vào nhiều repository.
- Không thể đồng thời gắn với một account.
- Phù hợp cho automation chỉ cần tải mã.

Quy trình tổng quát:

1. Tạo SSH key pair riêng cho automation (không tái sử dụng key cá nhân).
2. Giữ private key ở nơi bảo mật của client/runner.
3. Mở **Repository settings → Access keys** của repository phụ.
4. Thêm public key với nhãn nhận biết owner và mục đích.
5. Kiểm tra clone/pull read-only; không thử push như một cách xác minh quyền.
6. Ghi ngày tạo, owner, repository được phép, lịch rotation và cách revoke.

Nếu chỉ một repository phụ được dùng, **repo-level Access key** thường là lựa chọn hẹp nhất. Nếu nhiều repo nằm trong một project và cùng một pipeline cần đọc, cân nhắc **Project Access key**, nhưng hãy xem danh sách repo thuộc project trước khi thêm key.

### 8.2. Project Access key và workspace key

| Cấp | Phạm vi | Khi cân nhắc |
| --- | --- | --- |
| Repository | Một repository gắn key. | Một dependency riêng. |
| Project | Các repo trong project. | Một nhóm thư viện cùng project. |
| Workspace | Phạm vi workspace; cần đọc kỹ quyền của loại key/token đang chọn. | Chỉ khi automation thật sự cần phạm vi rộng. |

**Không đồng nhất Access key với Access token.** SSH access keys và HTTPS access tokens có cơ chế/quyền khác nhau. Đọc đúng trang cấu hình của cấp repository/project/workspace và kiểm tra role trước khi sử dụng.

### 8.3. Access token qua HTTPS

Repository access token là credential theo **một repository**, dùng cho scripting và CI/CD; token có scopes giới hạn, có thể đặt expiry và revoke. Project access token tương tự nhưng giới hạn ở project và là tính năng **Premium**.

Git CLI dùng username đặc biệt `x-token-auth` cho repository/project access token:

```bash
# Ví dụ tương tác; Git hỏi password/token trong prompt.
git clone \
  https://x-token-auth@bitbucket.org/acme-eng/shared-contracts.git
```

Khi Git hỏi password, cung cấp token. Nếu chạy automation, dùng secret manager hoặc credential helper đã được phê duyệt. **Không commit token vào `.gitmodules`, `bitbucket-pipelines.yml` hoặc URL remote trong Git config được chia sẻ.**

Atlassian đã thay thế **App passwords** bằng API tokens: không thể tạo App password mới từ **09/09/2025**, và App passwords cũ bị vô hiệu hóa từ **09/06/2026**. Vì vậy, hướng dẫn cũ trong một số bài KB còn nhắc App password **không còn là giải pháp hợp lệ ở thời điểm hiện tại**. Hãy dùng SSH access key hoặc token hiện hành.

### 8.4. Phân biệt username/token và quyền Git

- Token chỉ có Repository Read có thể clone/pull, không push.
- Token cần quyền Write nếu automation thật sự phải push; không cấp Write chỉ để build.
- Token không thay đổi quyền user/team trên giao diện Bitbucket.
- Token bị revoke sẽ không dùng được cho request mới; Git config/cache cục bộ vẫn có thể còn chuỗi token cũ và phải được dọn an toàn.
- Project token chỉ áp dụng project tương ứng; không dùng nó để đọc repository ở project khác.

## 9. Cấu hình submodule private trong Bitbucket Pipelines

Đây là điểm dễ gây lỗi nhất khi chuyển từ local sang CI:

**Bitbucket Pipelines không tự clone/init submodule trong Build setup của step.** Phải cấu hình xác thực rồi chạy `git submodule update --init` trong script của **từng step cần submodule**. Một step đã tải submodule không làm cho container của step khác tự có dữ liệu ấy.

### 9.1. Cách SSH: Pipelines key của superproject + Access key ở repo phụ

Đây là cách phù hợp cho CI chỉ cần Read dependency.

**Bước A — Tạo/kiểm tra SSH key của Pipelines trong superproject**

1. Mở repository `checkout-api` trên Bitbucket.
2. Chọn **Repository settings → Pipelines → SSH keys**.
3. Chọn tạo key pair hoặc dùng key riêng đã được phê duyệt.
4. Copy **public key**.
5. Private key được Pipelines quản lý trong ngữ cảnh repository chạy build.

**Bước B — Cấp Read-only access vào repository phụ**

1. Mở repository `shared-contracts`.
2. Chọn **Repository settings → Access keys**.
3. Chọn **Add key**.
4. Dán public key từ Pipelines của `checkout-api`.
5. Ghi nhãn, ví dụ `checkout-api-pipelines-read`.
6. Lưu và xác minh key xuất hiện trong Access keys.

Key của Pipelines không tự có quyền trên private repo khác chỉ vì hai repository cùng workspace. Repository phụ phải **chấp nhận public key** của pipeline hoặc có một cơ chế xác thực Read khác.

### 9.2. Cấu hình YAML để init submodule

Ví dụ superproject có `.gitmodules`:

```ini
[submodule "shared-contracts"]
    path = deps/shared-contracts
    url = git@bitbucket.org:acme-eng/shared-contracts.git
```

Pipeline:

```yaml
image: atlassian/default-image:5

pipelines:
  default:
    - step:
        name: Build with private submodule
        script:
          - git submodule update --init --recursive
          - git submodule status --recursive
          - test -f deps/shared-contracts/README.md
          - ./ci/test.sh
```

**Giả định:** repository đã có file `ci/test.sh`; key Pipelines đã được thêm vào Access keys của `shared-contracts`; URL SSH khớp URL Clone trong Bitbucket. Pipeline chỉ đọc source phụ.

**Không cần** sửa URL trong `.gitmodules` để nhúng secret. Dùng SSH URL và key đã cấu hình đúng ở Bitbucket.

### 9.3. Mỗi step cần submodule phải tự tải

Ví dụ:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Unit tests
          script:
            - git submodule update --init deps/shared-contracts
            - ./ci/unit-test.sh
      - step:
          name: Integration tests
          script:
            - git submodule update --init deps/shared-contracts
            - ./ci/integration-test.sh
```

Hai step Docker có filesystem/container riêng. Việc step Unit tests đã clone submodule không đảm bảo step Integration tests có checkout của nó. Nếu không cần dependency ở một step, đừng tải submodule để tiết kiệm thời gian và dữ liệu.

### 9.4. SSH host verification

Pipelines Cloud tự bổ sung host fingerprint cho Bitbucket trong môi trường chạy. Với self-hosted runner hoặc môi trường local, phải bảo đảm `known_hosts` tin cậy và xác minh đúng host key. **Không tắt kiểm tra host key hoặc SSL verification** để làm cho submodule clone chạy được; điều đó có thể khiến pipeline kết nối tới server giả mạo.

## 10. Cấu hình HTTPS khi SSH không phù hợp

Nếu tổ chức dùng HTTPS, có thể dùng repository access token có quyền Read trên submodule. Ví dụ này chỉ mô tả **cách Git nhận credential tương tác**, không đưa token vào URL được commit:

```bash
# Khởi tạo URL từ .gitmodules vào .git/config của superproject.
git submodule init deps/shared-contracts

# Nếu cần override URL cho môi trường local, chỉ sửa .git/config.
git config submodule.shared-contracts.url \
  https://bitbucket.org/acme-eng/shared-contracts.git

# Git dùng credential helper hoặc hỏi password trong prompt.
# Username cho repository access token là x-token-auth.
git config --get submodule.shared-contracts.url
git submodule update deps/shared-contracts
```

Khi cần token trong CI, cấu hình credential helper/askpass theo chính sách bảo mật của runner để Git nhận token từ **secured variable**. Tránh:

- Ghi token trực tiếp vào `.gitmodules`.
- Dùng URL dạng `https://x-token-auth:TOKEN@bitbucket.org/...` trong file được commit.
- In token hoặc URL đã chứa token ra log.
- Lưu token vào cache/artifact hoặc cấu hình runner dùng chung.

SSH Access key thường đơn giản hơn cho submodule private chỉ cần Read. HTTPS access token phù hợp khi nền tảng automation đã có credential helper/secret manager được quản lý tốt.

## 11. Pipelines và giới hạn clone depth

### 11.1. Clone depth của superproject

Bitbucket Pipelines có cấu hình `clone.depth`. Mặc định là **50 commit gần nhất**; có thể đặt `full` hoặc số nguyên dương. Cấu hình này kiểm soát clone của repository đang chạy pipeline.

```yaml
clone:
  depth: 2

pipelines:
  default:
    - step:
        name: Build
        script:
          - git rev-parse --short HEAD
          - git submodule update --init --recursive
          - ./ci/build.sh
```

Đặt depth nhỏ có thể giảm dữ liệu superproject tải về, nhưng có thể làm hỏng những tác vụ cần lịch sử dài: `git describe`, tính merge base, release notes, version từ tag hoặc phân tích commit. Chọn depth theo **yêu cầu build**, không mặc định `1` cho mọi pipeline.

### 11.2. Shallow clone của submodule là cấu hình riêng

`clone.depth` của Pipelines không thay thế cho tùy chọn depth trong `git submodule update`.

```bash
# Fetch shallow cho các submodule được init.
git submodule update --init --recursive --depth 1
```

Hoặc trong `.gitmodules`:

```ini
[submodule "shared-contracts"]
    path = deps/shared-contracts
    url = git@bitbucket.org:acme-eng/shared-contracts.git
    shallow = true
```

`shallow = true` khuyến nghị clone submodule với depth 1 khi Git khởi tạo lần đầu, trừ khi người dùng yêu cầu non-shallow. Dùng shallow chỉ khi commit được superproject ghim có thể được lấy trong phạm vi history cần thiết. Nếu Git không lấy được một commit cũ/không còn reachable trong shallow history, thử fetch sâu hơn hoặc full history có kiểm soát.

### 11.3. Tải song song submodule

Nếu superproject có nhiều submodule độc lập:

```bash
git submodule update --init --recursive --jobs 4
```

`--jobs 4` cho phép Git clone/fetch nhiều submodule song song. Chọn số jobs theo băng thông, CPU, disk và giới hạn remote. Tăng jobs quá cao có thể làm CI chạm rate limits, tốn băng thông hoặc gây timeout thay vì nhanh hơn.

### 11.4. Chỉ tải submodule cần thiết

Nếu một pipeline chỉ cần thư viện hợp đồng:

```bash
git submodule update --init deps/shared-contracts
```

Không cần clone tất cả dependency trong repository nếu step chỉ sử dụng một phần. Với nhiều module tùy chọn, cân nhắc tổ chức script/build matrix theo thành phần để chỉ tải các submodule cần thiết.

### 11.5. Nested submodules

Nếu `shared-contracts` lại có một submodule `schema-definitions`, cần:

```bash
git submodule update --init --recursive
git submodule status --recursive
```

Mỗi repository phụ lồng nhau cần có URL hợp lệ và quyền Read riêng cho danh tính chạy pipeline. Một key có quyền ở repository cấp một không tự động có quyền ở mọi nested repo. Kiểm tra cả `.gitmodules` ở từng tầng.

## 12. Tối ưu hiệu năng và dung lượng

### 12.1. Đo trước khi tối ưu

Ghi thời gian và dung lượng của từng giai đoạn:

| Chỉ số | Đo ở đâu? | Dùng để quyết định |
| --- | --- | --- |
| Thời gian checkout superproject | Logs của step trước script. | Điều chỉnh `clone.depth`, LFS và kích thước repo chính. |
| Thời gian submodule init/update | Đo riêng quanh lệnh Git. | Shallow, jobs, selective paths, auth/network. |
| Số submodule/nested depth | `git submodule status --recursive`. | Có thể giảm dependency không cần thiết không? |
| Dung lượng clone | Disk usage trong runner/local. | Giảm lịch sử, file không cần, artifact hoặc repo lớn. |
| Tỷ lệ lỗi auth/fetch | CI logs đã che secrets. | Kiểm tra access key/token, network, host key và availability. |
| Tính ổn định build | Build cùng commit nhiều lần. | Xác nhận Gitlink được pin, không tự lấy branch mới. |

Không tối ưu bằng cách bỏ kiểm tra xác thực hoặc bỏ `git submodule status`; việc build nhanh nhưng lấy sai dependency không phải tối ưu hợp lệ.

### 12.2. Các biện pháp ưu tiên

1. **Giảm số submodule:** chỉ tách repository khi cần ownership, release hoặc quyền độc lập.
2. **Giảm phạm vi checkout:** dùng pathspec để chỉ init dependency cần thiết.
3. **Shallow clone có kiểm thử:** `--depth 1` hoặc `shallow = true` nếu commit ghim luôn lấy được.
4. **Parallel fetch vừa phải:** dùng `--jobs N` khi nhiều repo độc lập.
5. **Không lặp tải ở step không dùng:** init submodule chỉ trong step thực sự cần.
6. **Giữ dependency ổn định:** dùng Gitlink commit; tránh `--remote` trong build tái lập.
7. **Tối ưu repository phụ:** xóa binary lớn khỏi lịch sử nếu phù hợp, dùng LFS/package registry khi thích hợp, giảm dữ liệu không cần clone.
8. **Đánh giá cache có kiểm soát:** cache dependency đã xác định và có key/version phù hợp; không cache private credential hoặc cấu hình Git có token.

### 12.3. Cẩn trọng khi cache thư mục Git

Cache nguyên thư mục `.git` hoặc `.git/modules` có thể chứa refs, remote URLs, cấu hình cục bộ và trạng thái checkout cũ. Nếu cache không được key theo commit/URL/toolchain và không kiểm tra integrity, build có thể sử dụng dữ liệu cũ hoặc sai phiên bản. **Không cache credential/token** và không chia sẻ cache giữa các trust boundaries khác nhau.

Ưu tiên dùng cache package manager hoặc artifact đã version hóa nếu mục tiêu là giảm thời gian tải dependency. Nếu buộc phải cache Git object database, tách object cache khỏi credential/config, khóa theo nguồn tin cậy và xác minh Gitlink trước khi build.

## 13. Quy trình thay đổi submodule trong PR

Một thay đổi dependency gồm **hai PR/đơn vị review**:

1. PR ở repository phụ để thay đổi source và tạo commit mới.
2. PR ở superproject để thay Gitlink trỏ tới commit mới.

```mermaid
flowchart TD
    A["Developer tạo branch trong shared-contracts"]
    B["PR dependency + tests + review"]
    C["Merge commit S8 vào repository phụ"]
    D["Checkout/update superproject tới S8"]
    E["Stage Gitlink deps/shared-contracts"]
    F["PR checkout-api hiển thị commit cũ → mới"]
    G["Integration tests + review"]
    H["Merge superproject"]
    A --> B --> C --> D --> E --> F --> G --> H
```

### 13.1. Cập nhật Gitlink sau khi dependency được merge

```bash
# Trong superproject, sau khi PR dependency đã được merge.
git submodule update --init --remote deps/shared-contracts

# Xác nhận commit được chọn.
git -C deps/shared-contracts log -1 --oneline
git -C deps/shared-contracts status --short

# Ghi Gitlink mới vào index.
git add deps/shared-contracts
git diff --cached --submodule

git commit -m "Update shared contracts dependency"
git push -u origin feature/update-shared-contracts
```

Tạo PR trong Bitbucket cho superproject. Reviewer cần xem:

- Commit mới đã được merge/review trong repository phụ chưa?
- Nội dung thay đổi có ảnh hưởng API/ABI/schema không?
- CI superproject có test với commit mới không?
- Các môi trường deploy có lấy cùng Gitlink đã review không?
- Có cần cập nhật release notes/lockfile/package metadata khác không?

### 13.2. Không để dependency trôi theo branch trong production

Một branch `main` của submodule có thể thay đổi liên tục. Nếu production build dùng `--remote`, kết quả phụ thuộc thời điểm build, không chỉ commit superproject. Với build release:

- Ghim commit cụ thể trong superproject.
- Ghi SHA của submodule trong build metadata/provenance.
- Review và merge Gitlink như dependency upgrade.
- Dùng tag/release name để con người nhận diện, nhưng Gitlink SHA vẫn là nguồn xác định nội dung.

## 14. Bảo mật URL, credentials và cấu hình submodule

### 14.1. Không lưu bí mật trong `.gitmodules`

**Không được commit URL có token/password**:

```ini
# KHÔNG an toàn: token bị commit vào repository.
[submodule "shared-contracts"]
    path = deps/shared-contracts
    url = https://user:secret-token@bitbucket.org/acme-eng/shared-contracts.git
```

Nếu URL như vậy đã được commit:

1. Revoke/rotate token ngay.
2. Xem lịch sử Git: xóa dòng khỏi commit mới không xóa bí mật khỏi các commit cũ.
3. Thực hiện quy trình xử lý secret đã lộ, kể cả cache/fork/clone.
4. Thay URL bằng SSH hoặc HTTPS sạch.

### 14.2. Review thay đổi `.gitmodules`

URL submodule là một phần của mã nguồn có thể điều khiển nơi CI kết nối. Khi PR thay đổi `.gitmodules`, reviewer phải:

- Xác nhận hostname/namespace thuộc tổ chức hoặc vendor được phép.
- Kiểm tra repository mới có owner, license và quyền phù hợp.
- Đảm bảo không chuyển sang HTTP không mã hóa hoặc URL chứa credentials.
- Kiểm tra nested submodules và redirect/URL rewrite nếu có.
- Xác minh pipeline không gửi credential tới host không tin cậy.
- Không nới global Git protocol policy để cho phép mọi protocol.

Git mặc định cho phép các protocol phổ biến như HTTPS/SSH; một số protocol khác bị hạn chế hoặc cần người dùng cho phép. Không đặt `protocol.allow=always` hoặc `protocol.file.allow=always` toàn cục chỉ để chữa lỗi submodule. Nếu môi trường thực sự cần một protocol đặc biệt, giới hạn phạm vi cấu hình và review nguồn URL.

### 14.3. Không nhúng token vào log và process arguments

Khi dùng HTTPS token:

- Dùng secured variables hoặc secret manager.
- Ưu tiên credential helper/interactive prompt hoặc cơ chế askpass đã kiểm soát.
- Không bật `set -x` trong đoạn xử lý secret.
- Không echo URL đã có token.
- Không đưa `.git/config` chứa token vào artifact/cache.
- Revoke token khi hết nhu cầu hoặc có dấu hiệu lộ.

### 14.4. Tách quyền đọc dependency khỏi quyền ghi

CI thường chỉ cần clone dependency. Vì vậy:

- Dùng repo Access key Read-only hoặc repo access token Read.
- Không cấp repo Write/Admin cho pipeline build.
- Chỉ cấp Write cho bot cập nhật dependency nếu có use-case rõ, branch protection và review độc lập.
- Nếu project access key/token được dùng cho nhiều dependency, liệt kê toàn bộ repository mà credential có thể đọc.

## 15. Cập nhật URL và xử lý repository bị chuyển

Khi repository phụ chuyển workspace hoặc đổi slug:

1. Xác nhận URL mới từ Bitbucket **Clone** button.
2. Thay URL trong `.gitmodules` bằng PR ở superproject.
3. Đồng bộ cấu hình local:

```bash
git submodule sync --recursive
git submodule update --init --recursive
```

`git submodule sync` cập nhật URL trong `.git/config` của các submodule đã được khởi tạo theo giá trị trong `.gitmodules`. Nó không tự tạo quyền Read hoặc credential cho URL mới.

Nếu cần sửa URL chỉ cho một môi trường local, có thể thay cấu hình `submodule.<name>.url` trong `.git/config` mà không sửa `.gitmodules`. Tuy nhiên, các thành viên khác và CI vẫn dùng URL đã commit; đây không phải cách thay đổi URL chính thức cho cả nhóm.

## 16. Gỡ submodule đúng cách

### 16.1. Xóa khỏi superproject

Nếu muốn bỏ hẳn một submodule:

```bash
# Trong superproject.
git submodule deinit -f -- deps/shared-contracts
git rm -f deps/shared-contracts

# Kiểm tra .gitmodules và thay đổi được stage.
git status
git diff --cached
git commit -m "Remove shared contracts submodule"
```

Git sẽ stage việc xóa Gitlink và chỉnh sửa `.gitmodules` nếu phù hợp. Sau khi commit, các clone mới không còn khai báo submodule này.

### 16.2. Deinit khác remove

| Lệnh | Kết quả |
| --- | --- |
| `git submodule deinit deps/shared-contracts` | Gỡ đăng ký local trong `.git/config` và xóa working tree submodule; không tự xóa khai báo Gitlink khỏi superproject. |
| `git rm deps/shared-contracts` | Xóa Gitlink khỏi index/working tree và cập nhật `.gitmodules` khi phù hợp; cần commit thay đổi superproject. |
| `git submodule update --init` | Khởi tạo lại submodule đã được khai báo nếu cần. |

Chỉ deinit nếu muốn bỏ checkout local; dùng `git rm` và commit khi muốn **loại dependency khỏi repository chính**. Không dùng `deinit -f` khi submodule có thay đổi local chưa lưu.

### 16.3. Thu hồi quyền sau khi bỏ dependency

Sau khi bỏ submodule khỏi superproject:

- Xác định các pipeline/repository khác còn dùng key/token không.
- Thu hồi access key/token không còn cần.
- Xóa secured variables và runner configuration liên quan.
- Không xóa repository phụ nếu còn consumer khác.
- Cập nhật owner và inventory dependency.

## 17. Troubleshooting: lỗi thường gặp với submodule

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Clone superproject thành công nhưng thư mục submodule rỗng. | Chưa init/update submodule. | Chạy `git submodule update --init --recursive`. |
| Pipelines không thấy submodule dù local hoạt động. | Pipelines không tự clone/init submodule trong Build setup. | Cấu hình auth và chạy `git submodule update --init` trong script của step. |
| Lỗi `Permission denied (publickey)`. | Public key Pipelines chưa được thêm vào Access keys của repo phụ, hoặc URL/host sai. | Kiểm tra SSH key, host, URL Clone và Access keys. |
| Lỗi `Repository not found`/404. | Sai workspace/repo slug hoặc private repo không cấp Read. | Xác minh URL và quyền đọc repository phụ. |
| Lỗi `Authentication failed` qua HTTPS. | Token sai/hết hạn, username sai hoặc credential cache cũ. | Dùng repo access token đúng scope, username `x-token-auth`, xóa credential cũ an toàn. |
| Tài liệu CI cũ yêu cầu App password. | Hướng dẫn đã lỗi thời sau deprecation. | Dùng API/access token hiện hành hoặc SSH Access key. |
| Lỗi `Host key verification failed`. | Host key chưa được tin cậy hoặc thay đổi ngoài dự kiến. | Kiểm tra fingerprint/known_hosts, không tắt verification. |
| `git submodule status` có `-`. | Chưa init. | `git submodule update --init`. |
| `git submodule status` có `+`. | Checkout commit khác Gitlink. | Checkout lại commit ghim hoặc stage Gitlink mới có review. |
| `git submodule status` có `U`. | Xung đột submodule khi merge. | Chọn commit đúng, checkout submodule và stage Gitlink sau khi review. |
| CI dùng commit dependency mới ngoài dự kiến. | Script dùng `--remote` hoặc tự checkout branch. | Dùng commit ghim và bỏ cập nhật remote tự động trong build. |
| Lỗi `not our ref` hoặc không fetch được SHA. | Commit Gitlink không còn reachable/remote đã bị rewrite hoặc quyền thiếu. | Kiểm tra commit có tồn tại, remote đúng, branch/tag giữ commit và quyền Read. |
| Nested submodule thiếu nội dung. | Không dùng `--recursive` hoặc nested repo thiếu auth. | `git submodule update --init --recursive`, cấp quyền từng tầng. |
| Build quá chậm khi có nhiều submodule. | Fetch lịch sử lớn/không cần thiết hoặc tải quá nhiều repo. | Chọn pathspec, shallow clone, `--jobs N`, giảm dependency. |
| Shallow update không lấy được commit ghim. | Commit không nằm trong history nông/remote không cung cấp theo depth. | Tăng depth hoặc full history theo nhu cầu. |
| Pipeline step thứ hai không có submodule. | Step có container/filesystem riêng. | Init lại trong từng step cần dependency hoặc truyền artifact đã đóng gói. |
| Đổi URL nhưng CI vẫn dùng URL cũ. | `.git/config` local chưa sync theo `.gitmodules`. | `git submodule sync --recursive`, sau đó update. |
| Repository phụ bị chuyển workspace. | `.gitmodules` URL cũ và access key/token cũ. | PR cập nhật URL, cấp Read ở repo mới và cập nhật CI. |
| `git submodule update` yêu cầu protocol bị từ chối. | URL dùng protocol không được Git cho phép theo mặc định. | Kiểm tra URL/protocol, dùng HTTPS/SSH; không mở global `protocol.allow=always`. |

### 17.1. Trình tự điều tra sáu bước

1. **Gitlink:** SHA trong superproject có đúng commit tồn tại ở repository phụ không?
2. **URL:** `.gitmodules` có đúng workspace/repository/path và protocol không?
3. **Identity:** Git đang dùng SSH key, access token hay credential helper nào?
4. **Permission:** Identity có Read trên repository phụ và nested repositories không?
5. **Pipeline:** Step đã chạy `git submodule update` chưa, đúng step chưa, runner có network/known_hosts không?
6. **Performance:** Clone depth, nested depth, số submodule và jobs có phù hợp không?

Không biến repository phụ thành Public hoặc cấp Admin chỉ để thử sửa lỗi 401/403.

## 18. Bài thực hành tổng hợp

### 18.1. Bối cảnh sandbox

Tạo hai repository giả định trong một workspace thử nghiệm:

- Superproject: `checkout-demo`.
- Submodule: `shared-contracts-demo`.

Nội dung submodule chỉ chứa một file `contracts/version.txt` với giá trị `v1`. Không dùng source code, token hay dữ liệu doanh nghiệp thật.

### 18.2. Tạo repository phụ

Trong `shared-contracts-demo`:

1. Tạo file `contracts/version.txt` chứa `v1`.
2. Commit và push vào branch `main`.
3. Kiểm tra repository là Private và người thực hành có quyền Read.

### 18.3. Thêm submodule vào superproject

Trong `checkout-demo`:

```bash
git clone git@bitbucket.org:acme-lab/checkout-demo.git
cd checkout-demo

git submodule add \
  git@bitbucket.org:acme-lab/shared-contracts-demo.git \
  deps/shared-contracts

git add .gitmodules deps/shared-contracts
git commit -m "Add shared contracts demo submodule"
git push
```

### 18.4. Kiểm tra clone và commit ghim

```bash
git clone --recurse-submodules \
  git@bitbucket.org:acme-lab/checkout-demo.git \
  checkout-demo-check

cd checkout-demo-check
git submodule status --recursive
cat deps/shared-contracts/contracts/version.txt
git -C deps/shared-contracts rev-parse HEAD
```

Ghi lại SHA của submodule. Đây là phiên bản dependency mà commit superproject đang ghim.

### 18.5. Thử nghiệm thay đổi repository phụ

1. Mở PR trong `shared-contracts-demo` để đổi `version.txt` thành `v2`.
2. Review, merge và ghi lại SHA mới.
3. Quay về superproject, chạy:

```bash
git submodule update --init --remote deps/shared-contracts
git -C deps/shared-contracts rev-parse HEAD
git add deps/shared-contracts
git diff --cached --submodule
```

4. Tạo PR trong `checkout-demo` để cập nhật Gitlink.
5. Kiểm tra CI/integration test và review commit dependency mới trước khi merge.

### 18.6. Cấp quyền cho Pipelines

1. Trong `checkout-demo`, mở **Repository settings → Pipelines → SSH keys** và tạo key.
2. Copy public key.
3. Trong `shared-contracts-demo`, mở **Repository settings → Access keys** và thêm public key.
4. Trong pipeline step cần dependency, chạy:

```yaml
image: atlassian/default-image:5

pipelines:
  default:
    - step:
        name: Verify private submodule
        script:
          - git submodule update --init --recursive
          - test -f deps/shared-contracts/contracts/version.txt
          - cat deps/shared-contracts/contracts/version.txt
```

5. Chạy pipeline và xác minh checkout thành công.
6. Trong sandbox, thử bỏ public key khỏi Access keys của repository phụ rồi chạy lại. Pipeline phải không thể clone private submodule; khôi phục key sau khi kiểm thử.

### 18.7. Kiểm thử hiệu năng

Chạy hai lần:

```bash
# Cấu hình cơ bản.
time git submodule update --init --recursive

# Khi có nhiều submodule và commit cho phép shallow fetch.
time git submodule update --init --recursive --depth 1 --jobs 2
```

Ghi thời gian, số submodule và kết quả. Nếu repository phụ chỉ có một commit nhỏ, chênh lệch có thể không đáng kể; bài học là **đo dữ liệu thực**, không tối ưu theo cảm giác.

### 18.8. Ma trận kết quả

| Case | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| S01 | Clone superproject không recurse. | Gitlink có nhưng working tree submodule chưa init. |
| S02 | Chạy `git submodule update --init`. | Checkout đúng commit được ghim. |
| S03 | Đọc SHA submodule và Gitlink. | SHA khớp. |
| S04 | Merge commit mới trong repo phụ, không cập nhật superproject. | Superproject vẫn dùng SHA cũ. |
| S05 | Dùng `--remote`, stage Gitlink và xem diff. | Gitlink thay đổi sang commit mới, cần PR superproject. |
| S06 | Pipeline key có Access key ở repo phụ. | CI clone private submodule thành công. |
| S07 | Gỡ key khỏi repo phụ trong sandbox. | CI không thể đọc submodule private. |
| S08 | Thêm nested submodule. | `--recursive` cần auth cho từng repository lồng nhau. |
| S09 | Shallow fetch không đủ history. | Tăng depth/full history theo nhu cầu. |
| S10 | Chạy `git submodule status --recursive`. | Phân biệt trạng thái chưa init, lệch SHA và conflict. |

**Tiêu chí đạt:** Người học giải thích được commit pin, chứng minh quyền đọc repository phụ được cấp riêng, pipeline clone được dependency bằng credential read-only và nhận diện ảnh hưởng của shallow/recursive/parallel fetch.

## 19. Checklist quản lý submodule cho nhóm

**Thiết kế dependency**

- [ ] Có lý do cần repository độc lập; đã so sánh monorepo/package registry/subtree.
- [ ] Mỗi submodule có owner, mô tả, license và lịch release.
- [ ] Path và URL trong `.gitmodules` rõ ràng, không chứa credential.
- [ ] Commit Gitlink được review và pin cụ thể.
- [ ] Nested submodules được khai báo/kiểm kê, tránh dependency tree không cần thiết.

**Quyền truy cập**

- [ ] Người/CI có Read trên mọi repository phụ cần dùng.
- [ ] Không công khai private repository để chữa lỗi CI.
- [ ] Dùng repo Access key hoặc repo token khi chỉ cần một repository.
- [ ] Project key/token chỉ dùng khi cần nhiều repo trong cùng project.
- [ ] Workspace credential không bị cấp quá rộng.
- [ ] Credential có owner, expiry/rotation và revoke playbook.
- [ ] Không dùng App password cũ; đã chuyển sang cơ chế token/key hiện hành.

**Pipelines và hiệu năng**

- [ ] Pipeline step cần submodule tự chạy `git submodule update --init`.
- [ ] SSH public key của pipeline đã được thêm vào Access keys của repo phụ.
- [ ] Mọi nested repo đều có quyền đọc phù hợp.
- [ ] `clone.depth` và submodule `--depth` được phân biệt.
- [ ] Chỉ init dependency cần thiết; `--jobs` vừa phải.
- [ ] Cache không chứa credentials hoặc Git config nhạy cảm.
- [ ] CI xác minh `git submodule status --recursive` và Gitlink SHA.

**Review và vận hành**

- [ ] PR dependency được review trong repository phụ.
- [ ] PR superproject review thay đổi Gitlink và integration tests.
- [ ] Không tự động dùng `--remote` trong release build tái lập.
- [ ] URL thay đổi được cập nhật bằng PR và `git submodule sync`.
- [ ] Có quy trình remove/deinit, thu hồi key/token và cập nhật inventory.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Git submodule là gì?  
**Đáp án:** Một Git repository độc lập được superproject tham chiếu qua path và commit ID, thay vì sao chép toàn bộ lịch sử mã vào repository chính.

**Câu 2.** Gitlink lưu nội dung source hay commit ID?  
**Đáp án:** Commit ID của submodule mà superproject yêu cầu checkout.

**Câu 3.** File nào lưu path và URL submodule?  
**Đáp án:** `.gitmodules` ở root của superproject.

**Câu 4.** Khi branch `main` của submodule tiến từ S6 lên S7, superproject tự dùng S7 không?  
**Đáp án:** Không. Superproject tiếp tục ghim S6 cho đến khi Gitlink được cập nhật và commit.

**Câu 5.** Lệnh nào khởi tạo và cập nhật submodule?  
**Đáp án:** `git submodule update --init --recursive`.

**Câu 6.** Vì sao submodule thường ở detached HEAD sau update?  
**Đáp án:** Git checkout commit cụ thể mà superproject ghi nhận, không nhất thiết checkout branch.

**Câu 7.** `git submodule update --remote` khác lệnh update thường thế nào?  
**Đáp án:** `--remote` theo remote-tracking branch thay vì commit SHA được superproject ghim; dùng để nâng dependency có chủ đích.

**Câu 8.** Có nên chạy `--remote` trong mọi production build không?  
**Đáp án:** Không nếu cần build tái lập; hãy dùng Gitlink commit đã review.

**Câu 9.** Quyền Read của superproject có tự cấp Read cho submodule private không?  
**Đáp án:** Không. Repository phụ có quyền riêng.

**Câu 10.** Repository Access key của Bitbucket Cloud cấp quyền gì?  
**Đáp án:** Read-only trên repository được gắn key.

**Câu 11.** Pipelines SSH key của superproject có tự đọc mọi repo cùng workspace không?  
**Đáp án:** Không. Public key phải được thêm vào Access keys của repository phụ hoặc có cơ chế Read khác.

**Câu 12.** Vì sao Pipelines cần chạy `git submodule update` trong script?  
**Đáp án:** Bitbucket Pipelines không tự clone/init submodule trong Build setup của step.

**Câu 13.** Nếu Step A đã clone submodule, Step B có chắc dùng được không?  
**Đáp án:** Không. Các step có môi trường/container riêng; step cần dependency phải tải hoặc nhận artifact phù hợp.

**Câu 14.** Có thể commit token vào URL trong `.gitmodules` không?  
**Đáp án:** Không. Token sẽ lộ trong lịch sử Git, logs và clone; dùng SSH key hoặc secret/credential helper.

**Câu 15.** App password còn dùng được sau ngày 09/06/2026 không?  
**Đáp án:** Không. Atlassian đã ngừng tạo mới từ 09/09/2025 và vô hiệu hóa app passwords cũ từ 09/06/2026.

**Câu 16.** `clone.depth` của Pipelines có thay thế `git submodule update --depth` không?  
**Đáp án:** Không. Một cái kiểm soát clone superproject, cái còn lại kiểm soát fetch/clone submodule.

**Câu 17.** `--jobs 4` có luôn nhanh hơn không?  
**Đáp án:** Không. Tăng song song có thể gây nghẽn network, CPU, disk hoặc rate limits.

**Câu 18.** Dấu `+` trong `git submodule status` có nghĩa gì?  
**Đáp án:** Commit submodule đang checkout khác commit mà superproject ghi nhận.

**Câu 19.** Khi đổi URL submodule, lệnh nào đồng bộ cấu hình local?  
**Đáp án:** `git submodule sync --recursive`, sau đó update lại submodule.

**Câu 20.** Muốn bỏ hẳn submodule khỏi superproject, chỉ chạy `git submodule deinit` có đủ không?  
**Đáp án:** Không. `deinit` chỉ bỏ đăng ký/working tree local; cần `git rm` Gitlink, cập nhật `.gitmodules` và commit superproject.

## 21. Ghi nhớ

Git submodule là một **dependency Git được ghim bằng commit**, không phải branch tự động cập nhật. Superproject giữ Gitlink và `.gitmodules`; khi dependency thay đổi, repository phụ có PR/review riêng, sau đó superproject cập nhật Gitlink trong một PR khác. Với Bitbucket Cloud, quyền Read trên repository chính không tự cấp Read trên repository phụ. **Repository Access key SSH read-only** là lựa chọn hẹp cho CI cần clone; project-level key/token chỉ nên dùng khi thực sự cần nhiều repo trong cùng project. Bitbucket Pipelines không tự init submodule trong Build setup: cấu hình auth và chạy `git submodule update --init --recursive` ở từng step cần dependency. Tối ưu bằng selective fetch, shallow history khi phù hợp và số jobs vừa phải; không đánh đổi xác thực, Gitlink pin hoặc reproducibility để lấy tốc độ.

### Tài liệu tham khảo chính thức

- [Git — git-submodule](https://git-scm.com/docs/git-submodule): add/init/update/status/sync/deinit, detached HEAD, `--remote`, recursive và depth/jobs.
- [Git — gitmodules](https://git-scm.com/docs/gitmodules): cấu trúc `.gitmodules`, path, URL tuyệt đối/tương đối, branch và shallow settings.
- [Git — gitsubmodules](https://git-scm.com/docs/gitsubmodules): mô hình superproject, Gitlink và submodule repository.
- [Atlassian — Git Submodule not being cloned in Bitbucket Pipeline build](https://support.atlassian.com/bitbucket-cloud/kb/git-submodule-not-being-cloned-in-the-pipeline-build/): Pipelines không tự clone submodule; cấu hình SSH key/Access key và init trong script.
- [Atlassian — Set up Repository Access keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/): key SSH read-only cho private repository và build automation.
- [Atlassian — Difference between Repository, Project and Workspace Access keys](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-repository-project-and-workspace-access-keys/): khác biệt phạm vi access keys theo cấp.
- [Atlassian — Use multiple SSH keys in your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/use-multiple-ssh-keys-in-your-pipeline/): thêm public key của pipeline vào repository Bitbucket khác và quản lý nhiều key.
- [Atlassian — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/): token gắn repository/project/workspace, scopes, expiry, revoke và giới hạn.
- [Atlassian — Access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-tokens/): token theo repository và Git HTTPS.
- [Atlassian — Access tokens for a project](https://support.atlassian.com/bitbucket-cloud/docs/project-access-tokens/): project token, Premium và phạm vi repository trong project.
- [Atlassian — Using access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/using-access-tokens/): Git CLI, username `x-token-auth` và token qua prompt/credential.
- [Atlassian — Git clone behavior](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/): clone depth, mặc định 50 commit và tùy chọn clone trong Pipelines.
- [Atlassian — Revoke an App password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/): App passwords dừng tạo 09/09/2025 và vô hiệu hóa 09/06/2026.
- [Atlassian — Clone a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/): URL HTTPS/SSH và xác thực Git trong Bitbucket Cloud.
