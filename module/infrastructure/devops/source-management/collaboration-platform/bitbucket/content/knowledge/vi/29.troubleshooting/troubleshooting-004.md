# Xử lý push bị từ chối bởi branch restrictions

Một developer có quyền ghi vào repository nhưng khi chạy `git push` lại nhận thông báo `remote rejected` hoặc `pre-receive hook declined`. Trường hợp này thường xảy ra khi nhánh đích có branch restriction, người push không nằm trong danh sách được phép, hoặc Git đang xác thực bằng một SSH key/token không gắn với danh tính mà restriction có thể kiểm tra. Cũng có trường hợp thao tác bị chặn vì đang force-push, xóa nhánh, đẩy thẳng vào nhánh chỉ nhận thay đổi qua pull request hoặc commit chưa được ký theo policy.

**Branch restriction** là quy tắc kiểm soát thao tác trên một nhánh, nhánh theo pattern hoặc loại nhánh. Nó được áp dụng cùng với quyền ở cấp project/repository và danh tính xác thực. Vì vậy, việc có quyền Write trên repository chưa chắc đã đủ để push vào `main` hoặc `release/2.x`.

Bài thuộc chương **Xử lý sự cố** của mô-đun **COLLABORATION_BITBUCKET**. Mô-đun học cách cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Pipelines, webhook, runner và bảo mật. Nội dung dưới đây phân biệt **Bitbucket Cloud** và **Bitbucket Data Center/Server** ở những chỗ hành vi khác nhau. Các tên repository, branch và tài khoản đều là ví dụ giả.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện lỗi push bị từ chối bởi branch restriction.
2. Phân biệt quyền project/repository với branch permission.
3. Xác định đúng user, SSH key hoặc token mà Git đang dùng.
4. Kiểm tra rule áp dụng theo branch name, pattern hoặc branching model.
5. Phân biệt direct push, force push, delete branch, create branch và merge pull request.
6. Hiểu khác biệt branch restriction giữa Bitbucket Cloud và Data Center.
7. Chẩn đoán lỗi `pre-receive hook declined` mà không vội vô hiệu hóa policy.
8. Xử lý trường hợp Cloud dùng workspace/repository SSH key hoặc access token.
9. Cấu hình quyền ghi cho Bitbucket Pipelines theo đúng nhánh nguồn.
10. Phân biệt branch restriction với merge checks và GPG commit-signing policy.
11. Khắc phục bằng thay đổi có phạm vi nhỏ, có kiểm thử và được quản trị viên phê duyệt.
12. Thu thập bằng chứng cần thiết để chuyển escalations cho repository/project admin.

## 2. Hiểu đúng lỗi push bị từ chối

### 2.1. Những thông báo thường gặp

Một số thông báo Git có thể xuất hiện:

```text
! [remote rejected] main -> main (pre-receive hook declined)
error: failed to push some refs to '...'

! [remote rejected] feature/ABC-123 -> feature/ABC-123
    (pre-receive hook declined)

remote: You are not allowed to push code to this branch.
remote: The branch is restricted.
```

Thông báo cụ thể phụ thuộc sản phẩm, phiên bản và hook phía server. `pre-receive hook declined` là kết quả từ chối ở phía remote; nó **không tự chỉ ra** branch restriction là nguyên nhân duy nhất. Cần kiểm tra policy, danh tính, chữ ký commit và custom hooks.

### 2.2. Phân biệt với lỗi xác thực/kết nối

| Dấu hiệu | Nhóm nguyên nhân thường gặp | Hướng kiểm tra đầu tiên |
| --- | --- | --- |
| `Authentication failed`, `Permission denied (publickey)` | Sai credential, SSH key chưa đăng ký, credential helper dùng account cũ. | Xác định remote URL và credential/key đang được dùng. |
| `Repository not found` hoặc HTTP 404 | Sai workspace/project/repository slug hoặc identity không có quyền xem repo. | Kiểm tra URL Clone và quyền repository. |
| `403 Forbidden` | Identity hợp lệ nhưng thiếu quyền ở project/repository/API. | Kiểm tra user/token scopes và repository permissions. |
| `remote rejected` / `pre-receive hook declined` | Branch restriction, GPG signature requirement hoặc server-side hook. | Kiểm tra nhánh đích, identity và restriction đang match. |
| Push thành công nhưng PR không merge được | Merge checks, approval, build status hoặc quyền merge. | Kiểm tra PR và merge checks riêng. |

Nếu Git không kết nối được remote hoặc không xác thực được, hãy giải quyết lớp đó trước. Branch restriction chỉ có thể đánh giá khi Bitbucket đã xác định được credential/principal gửi thao tác.

## 3. Mô hình quyền cần kiểm tra

Một push được phép khi đồng thời thỏa mãn các lớp kiểm soát liên quan:

1. **Authentication:** Git kết nối bằng đúng user, SSH key hoặc token.
2. **Project/repository permission:** user hoặc credential có quyền truy cập và commit/write vào repository.
3. **Branch restriction:** thao tác cụ thể trên nhánh đích được policy cho phép hoặc có exemption.
4. **Operation policy:** loại thao tác được phép, ví dụ push thường, force push, xóa ref hoặc tạo nhánh.
5. **Server-side checks:** GPG signature, custom hooks hoặc policy bổ sung không từ chối commit.

Có quyền ở lớp trên không tự động bỏ qua restriction ở lớp dưới. Ví dụ, user có Repository Write vẫn có thể bị chặn khi đẩy trực tiếp vào nhánh production chỉ nhận thay đổi qua pull request.

### 3.1. Repository Write không đồng nghĩa được push mọi nhánh

Repository permission trả lời câu hỏi: user có thể đọc/ghi repository hay không. Branch restriction trả lời câu hỏi hẹp hơn: user được thực hiện thao tác nào trên nhánh cụ thể nào.

Ví dụ:

| Phạm vi | Quyền |
| --- | --- |
| Repository `checkout-api` | Nhóm Developers có Write. |
| Branch `feature/*` | Developers được push. |
| Branch `main` | Chỉ Release Managers được push trực tiếp. |
| Branch `main` | Thành viên được phép merge qua PR theo policy. |

Một developer có Write ở repository nhưng không nằm trong danh sách được push trực tiếp vào `main` sẽ bị từ chối khi push thẳng vào nhánh này. Developer vẫn có thể push nhánh feature của mình và mở PR nếu quyền/branch rules cho phép.

### 3.2. Quyền project và repository có thể cùng áp dụng

Ở Data Center, branch permissions có thể được đặt ở cấp project cho mọi repository thuộc project hoặc thêm ở cấp repository. Restriction ở project và repository có thể cùng áp dụng. Trên Cloud, project branch restrictions cũng được thực thi trên mọi repository trong project; repository rules có thể bổ sung restriction riêng.

Khi một repository có hành vi khác các repository cùng project, kiểm tra cả hai cấp thay vì chỉ mở Repository settings.

## 4. Branch restriction kiểm soát những thao tác nào?

Các lựa chọn cụ thể khác nhau giữa Cloud và Data Center, nhưng những nhóm kiểm soát thường gặp là:

| Thao tác | Restriction liên quan | Điều cần kiểm tra |
| --- | --- | --- |
| Push commit mới vào nhánh hiện có | Write access / Prevent all changes / Prevent changes without a pull request | User có quyền ghi trực tiếp không? Nhánh có chỉ nhận merge qua PR không? |
| Force push hoặc rebase làm thay đổi lịch sử remote | Prevent rewriting history | Rule có cấm viết lại lịch sử không? |
| Xóa branch hoặc tag | Prevent deletion | User có exemption cho thao tác xóa không? |
| Tạo branch mới | Prevent branch creation hoặc rule ngăn tạo branch trùng pattern | Nhánh mới có khớp rule không? |
| Cập nhật tag | Branch permission pattern hoặc restriction áp dụng ref | Rule có match tag không, đặc biệt ở Data Center? |
| Merge pull request | Merge access via PR và merge checks | User có quyền merge? PR có đủ approval/build/tasks không? |

### 4.1. Prevent changes without a pull request

Restriction này chặn push trực tiếp vào nhánh được bảo vệ. Thay đổi phải đi qua pull request. Nếu người dùng chạy:

```bash
git push origin HEAD:main
```

remote sẽ từ chối khi policy yêu cầu thay đổi chỉ được đưa vào `main` thông qua PR. Cách xử lý đúng là push lên nhánh feature được phép, tạo PR tới `main`, hoàn tất review và merge checks.

### 4.2. Prevent rewriting history

Force push, rebase rồi push lại hoặc cập nhật ref theo cách viết lại lịch sử có thể bị chặn:

```bash
git push --force origin feature/ABC-123
git push --force-with-lease origin feature/ABC-123
```

`--force-with-lease` giảm nguy cơ ghi đè thay đổi mới của người khác nhưng vẫn là force update. Nếu policy cấm rewrite history, dùng tùy chọn này cũng không làm push được phép.

### 4.3. Prevent deletion

Xóa remote branch là một thao tác riêng:

```bash
git push origin --delete feature/ABC-123
```

User có quyền push commit vẫn có thể không có quyền xóa branch/tag. Không thay đổi restriction xóa chỉ để xử lý lỗi push commit thông thường.

### 4.4. Prevent branch creation

Trong Data Center, branch permissions thông thường được thực thi khi cập nhật branch/tag đã tồn tại; chúng không tự ngăn mọi thao tác tạo branch mới. Có restriction riêng **Prevent branch creation** để chặn việc tạo branch khớp rule. Restriction **Prevent all changes** cũng có thể chặn push và việc tạo branch trùng khớp pattern theo mô tả của Atlassian.

Vì vậy, khi chỉ tạo branch mới mà bị từ chối, kiểm tra đúng restriction tạo branch và pattern đang match. Đừng kết luận rằng mọi branch permission đều cấm tạo nhánh.

## 5. Khác biệt giữa Bitbucket Cloud và Data Center

### 5.1. Bitbucket Cloud

Trong Cloud, branch restrictions thường được quản lý tại:

- **Repository:** Repository settings → Branch restrictions.
- **Project:** Project settings → Branch restrictions.

Các nhóm cấu hình gồm:

- **Write access:** ai được push trực tiếp vào branch.
- **Merge access via pull requests:** ai được merge thay đổi qua PR.
- **Branch type/pattern:** áp dụng cho nhánh theo branching model hoặc tên/pattern.
- **Pipelines write access:** cho phép pipeline từ một nhánh nguồn được ghi vào nhánh đích theo cấu hình.
- **Merge checks:** điều kiện review/build/task trước khi merge PR.

### 5.2. Bitbucket Data Center/Server

Trong Data Center/Server, branch permissions thường nằm tại:

- **Project settings → Branch permissions:** áp dụng cho các repository của project.
- **Repository settings → Branch permissions:** bổ sung restriction cho một repository.

Admin chọn branch name, branch pattern hoặc branching model; chọn restriction cần ngăn; sau đó có thể thêm user, group hoặc access key làm exemption. Không thêm exemption nghĩa là restriction áp dụng cho tất cả principal nằm trong phạm vi.

### 5.3. So sánh nhanh

| Khía cạnh | Bitbucket Cloud | Bitbucket Data Center/Server |
| --- | --- | --- |
| Tên giao diện | Branch restrictions / branch permissions | Branch permissions |
| Cấp cấu hình | Project và repository | Project và repository |
| Phạm vi nhánh | Branch type hoặc branch pattern | Branch name, branch pattern hoặc branching model |
| Quyền push | Write access và user/group restrictions | Commit/write permission kết hợp branch restrictions |
| Merge qua PR | Merge access via PR và merge checks | PR permission, merge checks và branch restrictions |
| Force push | Kiểm tra quyền rewrite/history theo rule hiện có | Prevent rewriting history |
| Delete | Restriction xóa branch/tag theo rule | Prevent deletion |
| Ngoại lệ | User/group hoặc cơ chế Pipelines write access theo tính năng | User, group hoặc access key có thể là exemption |
| Credential identity | Personal SSH key cần thiết cho branch restriction theo user; access tokens có giới hạn đã biết | User SSH key hoặc system access key theo cấu hình và exemption |

Không dùng tên menu hoặc giả định về token của Cloud để cấu hình Data Center, và ngược lại. Kiểm tra tài liệu đúng sản phẩm/version trước khi sửa policy.

## 6. Kiểm tra branch name, pattern và branching model

Một restriction chỉ ảnh hưởng push nếu nhánh đích match với rule. Lỗi phổ biến là kiểm tra nhầm tên branch đang checkout thay vì ref đích trong lệnh push.

### 6.1. Xác định đúng nhánh đích

Các lệnh sau có thể đẩy commit tới các ref khác nhau:

```bash
# Đẩy branch hiện tại tới branch cùng tên trên origin.
git push origin HEAD

# Đẩy HEAD tới nhánh main.
git push origin HEAD:refs/heads/main

# Đẩy branch local feature/ABC-123 tới nhánh remote feature/ABC-123.
git push origin feature/ABC-123:refs/heads/feature/ABC-123
```

Nếu lệnh có dạng `local-ref:remote-ref`, restriction được đánh giá trên ref phía remote. Xem lại command, script CI và cấu hình push URL để biết đích thực sự.

### 6.2. Branch name và branch pattern

Ví dụ:

| Pattern | Ý nghĩa thực tế |
| --- | --- |
| `main` | Chỉ nhánh tên main. |
| `release/*` | Nhóm nhánh release theo cách wildcard của sản phẩm. |
| `feature/*` | Nhánh feature theo quy ước nhóm. |
| `*` | Có thể match phạm vi rất rộng; kiểm tra semantics của sản phẩm. |

Trên Cloud, Atlassian minh họa pattern như `PROJECT-*` cho các nhánh có tên như `PROJECT-1234`, `PROJECT-new` và `PROJECT-1.1`. Một restriction dùng pattern rộng có thể chồng lên rule cụ thể cho `main`.

Trên Data Center 10.1, branch permission patterns dùng cú pháp wildcard phong phú hơn:

- `?` khớp một ký tự, không gồm path separator.
- `*` khớp không hoặc nhiều ký tự, không gồm path separator.
- `**` khớp không hoặc nhiều path segments.
- Pattern so khớp với suffix của fully qualified ref.
- Pattern áp dụng cho refs được push, gồm branch và tag.

Ví dụ ở Data Center:

| Pattern | Ví dụ ref match |
| --- | --- |
| `PROJECT-*` | `refs/heads/PROJECT-1234`, `refs/heads/stable/PROJECT-new` |
| `heads/**/master` | `refs/heads/master`, `refs/heads/stable/master` |
| `tags/` | Tags và nhánh có namespace tags theo semantics của pattern. |

Không sao chép cú pháp Data Center sang Cloud. Nếu rule có vẻ đúng nhưng vẫn không khớp, dùng tài liệu pattern của phiên bản và sản phẩm đang chạy.

### 6.3. Rule chồng lấn

Một branch có thể match nhiều restriction:

- Rule cụ thể cho `main`.
- Rule wildcard cho `*`.
- Rule theo branch type như release.
- Rule cấp project và rule bổ sung ở repository.

Trên Cloud, Atlassian xác nhận rule cụ thể và wildcard đều có thể áp dụng cho cùng branch; quyền user/group và các rule chồng lấn có quy tắc ưu tiên riêng. Trên Data Center, nhiều branch permissions cũng có thể cùng match; các exemption phải được kiểm tra ở từng rule liên quan.

Đừng chỉ sửa rule có tên `main` rồi bỏ qua wildcard hoặc project rule đang áp dụng.

## 7. Xác định đúng danh tính Git đang dùng

Đây là bước rất quan trọng khi quyền nhìn trên giao diện có vẻ đúng nhưng push vẫn bị từ chối.

### 7.1. Xác định remote và branch đích

Chạy các lệnh chỉ đọc:

```bash
git remote -v
git remote get-url --push origin
git branch --show-current
git status -sb
git ls-remote --heads origin main
```

Kiểm tra:

- Remote có trỏ đúng workspace/project/repository không?
- Push URL có khác fetch URL không?
- Lệnh/script có đẩy vào branch khác với branch đang checkout không?
- Nhánh remote có tồn tại hay đây là lần tạo branch đầu tiên?
- Repository có fork/remote upstream khác nhau không?

`git ls-remote` chỉ kiểm tra khả năng đọc ref; thành công không chứng minh quyền push.

### 7.2. Nếu dùng HTTPS

Git có thể đang dùng credential được lưu từ lần đăng nhập trước. Kiểm tra user account, credential helper và token được cấu hình cho host Bitbucket. Không in token ra terminal, log hoặc ticket.

Trên Bitbucket Cloud, một số access token dùng cho Git có thể bị branch restrictions từ chối; Atlassian ghi nhận hiện trạng này trong KB về `pre-receive hook declined` và liên kết feature request BCLOUD-22400. Khi cần kiểm soát branch restriction theo user, dùng phương thức xác thực user được Bitbucket hỗ trợ cho use-case đó; đừng đổi sang một token khác hoặc cấp quyền rộng hơn để thử mò.

Trên Data Center, kiểm tra token type, permission và hỗ trợ của phiên bản. Token hợp lệ ở REST API không đồng nghĩa mọi thao tác Git/branch đều được hỗ trợ.

### 7.3. Nếu dùng SSH trên Bitbucket Cloud

Bitbucket Cloud có các vị trí đăng ký SSH key khác nhau:

- Personal Settings → SSH keys.
- Workspace Settings → SSH keys.
- Repository Settings → Access keys.

Khi branch restriction cần xác định user đang push, SSH key được thêm ở workspace hoặc repository có thể không cung cấp danh tính user mà rule cần. Atlassian hướng dẫn trường hợp này: nếu người dùng đang push bằng workspace/repository key, hãy kiểm tra và chuyển public key cá nhân sang **Personal Settings → SSH keys** để push được đánh giá theo đúng user.

Đây là lỗi rất dễ gây nhầm: user có tên trong Write access nhưng key thực tế lại đại diện cho workspace/repository, không phải user đó.

### 7.4. Nếu dùng SSH trên Data Center

Data Center hỗ trợ SSH user keys cho người dùng và system access keys cho automation. Branch permission có thể tạo exemption cho user, group hoặc access key. Kiểm tra:

1. Public key có được đăng ký đúng user hoặc đúng project/repository access key không?
2. Private key mà SSH agent thực sự gửi có khớp public key đó không?
3. System access key có được thêm làm exemption cho đúng restriction không?
4. Access key có Read hay Read/Write theo nhu cầu không?
5. SSH base URL/port và remote URL có trỏ đúng instance không?

Không đưa private key vào Bitbucket; chỉ đăng ký public key. Nếu nhiều key đang được nạp, kiểm tra fingerprint và key được SSH client chọn.

### 7.5. Xác định SSH key đang được gửi

Các lệnh sau giúp xem danh sách fingerprint hoặc debug quá trình chọn key:

```bash
ssh-add -l
ssh -vT git@bitbucket.org
```

Với Data Center, thay hostname/port theo SSH clone URL của instance, ví dụ:

```bash
ssh -vT -p 7999 git@bitbucket.example.com
```

Output verbose có thể chứa username, hostname và đường dẫn file. Trước khi chia sẻ, loại bỏ thông tin nội bộ không cần thiết; không chia sẻ private key hoặc token.

## 8. Quy trình chẩn đoán theo thứ tự

Thực hiện lần lượt để không sửa sai lớp quyền:

1. **Ghi lại lỗi nguyên văn:** branch/ref bị từ chối, protocol và timestamp.
2. **Xác nhận remote:** kiểm tra URL fetch/push và repository đích.
3. **Xác nhận operation:** push mới, cập nhật branch hiện có, force push, delete hay push tag?
4. **Xác nhận identity:** user HTTPS hay SSH key nào đang được sử dụng?
5. **Kiểm tra repository permission:** identity có quyền Write/commit trên repo không?
6. **Kiểm tra project restriction:** có rule cấp project áp dụng lên repository không?
7. **Kiểm tra repository restriction:** branch name, pattern, branching model và rule chồng lấn.
8. **Kiểm tra restriction type:** write access, changes via PR, rewrite history, deletion hoặc branch creation.
9. **Kiểm tra server-side policy:** GPG signing, custom hook hoặc app policy.
10. **Thử lại trên nhánh sandbox:** chỉ sau khi admin xác nhận thay đổi cần thiết.

### 8.1. Sơ đồ chẩn đoán

```mermaid
flowchart TD
    A["git push bị remote reject"] --> B["Xác nhận remote và ref đích"]
    B --> C{"Đúng repository và branch?"}
    C -- "Không" --> D["Sửa remote hoặc push refspec"]
    C -- "Có" --> E["Xác định identity HTTPS/SSH"]
    E --> F{"Credential đại diện đúng user/service?"}
    F -- "Không" --> G["Sửa credential hoặc SSH key location"]
    F -- "Có" --> H["Kiểm tra repository/project Write"]
    H --> I{"Có quyền ghi repository?"}
    I -- "Không" --> J["Nhờ admin cấp đúng quyền repo/project"]
    I -- "Có" --> K["Kiểm tra branch rules và pattern"]
    K --> L{"Thao tác có bị restriction chặn?"}
    L -- "Có" --> M["Dùng PR hoặc xin exemption hẹp có phê duyệt"]
    L -- "Không" --> N["Kiểm tra GPG và server-side hooks"]
    N --> O["Test lại trên branch sandbox và ghi kết quả"]
```

## 9. Các nguyên nhân thường gặp và cách khắc phục

| Triệu chứng/nguyên nhân | Cách xác minh | Cách khắc phục phù hợp |
| --- | --- | --- |
| User không nằm trong Write access list. | Mở branch rule và xem danh sách user/group. | Admin thêm đúng user hoặc group cần thiết. |
| User có Repository Write nhưng branch bị bảo vệ. | Kiểm tra branch-specific restriction. | Dùng PR hoặc thêm user vào danh sách write access nếu nghiệp vụ cho phép. |
| Project restriction đang áp dụng. | Mở Project settings → Branch restrictions/permissions. | Sửa rule ở đúng cấp; không chỉ sửa repository rule. |
| Pattern wildcard match ngoài dự kiến. | So khớp branch/ref đích với từng pattern. | Thu hẹp pattern và test trên branch sandbox. |
| Rule cụ thể bị chồng với wildcard. | Kiểm tra tất cả rule có thể match. | Điều chỉnh rule chồng lấn theo policy và xác minh effective access. |
| Push trực tiếp vào branch chỉ nhận PR. | Kiểm tra Prevent changes without a pull request hoặc policy tương đương. | Push feature branch và mở PR. |
| Force push bị chặn. | Xác định lệnh có `--force`/`--force-with-lease` hoặc rebase. | Tránh rewrite lịch sử; nếu thực sự cần, xin exception theo quy trình. |
| Xóa branch/tag bị chặn. | Kiểm tra Prevent deletion. | Dùng quy trình dọn branch được phê duyệt hoặc nhờ maintainer. |
| Tạo branch mới bị chặn. | Kiểm tra Prevent branch creation hoặc rule Prevent all changes. | Dùng tên branch được phép hoặc xin điều chỉnh rule. |
| Cloud đang dùng workspace/repository SSH key. | Kiểm tra key location và identity được Bitbucket nhận diện. | Với thao tác của user, chuyển public key sang Personal Settings. |
| Cloud đang push bằng access token. | Kiểm tra credential helper/CI secret và branch restriction. | Dùng auth method được hỗ trợ cho branch restrictions; với Pipelines, cấu hình Pipelines write access. |
| Data Center system access key chưa là exemption. | Xem restriction exemptions và fingerprint access key. | Admin thêm đúng access key làm exemption nếu policy cho phép. |
| Commit chưa ký GPG. | Kiểm tra repository security setting và chữ ký commit. | Ký commit bằng key được xác minh theo policy. |
| Custom hook hoặc plugin từ chối push. | Xem server logs, hook logs và app logs. | Nhờ admin/app owner xử lý đúng hook; không tắt hàng loạt hook. |
| Remote push URL trỏ nhầm repository. | So sánh `git remote -v` với nút Clone. | Sửa remote URL về đúng repository. |

## 10. Khắc phục cụ thể trên Bitbucket Cloud

### 10.1. Kiểm tra Write access

Repository admin:

1. Mở repository → **Repository settings → Branch restrictions**.
2. Tìm restriction match với branch đích.
3. Chọn Edit.
4. Kiểm tra **Write access**.
5. Xác minh user có trong danh sách được phép hoặc là thành viên của group được phép.
6. Kiểm tra restriction cấp project có cùng áp dụng không.
7. Lưu thay đổi được duyệt và thử lại bằng user identity đúng.

Nếu branch chỉ nhận PR, người dùng phải push lên nhánh nguồn được phép và mở PR thay vì push thẳng vào nhánh đích.

### 10.2. Kiểm tra SSH key location

Nếu user đã được thêm vào Write access nhưng push SSH vẫn bị từ chối:

1. Kiểm tra public key đang nằm trong Personal Settings, Workspace Settings hay Repository Access keys.
2. Nếu key dùng cho thao tác của một user nhưng lại đăng ký ở workspace/repository, làm theo hướng dẫn Atlassian để chuyển key sang Personal Settings.
3. Xác minh SSH agent gửi đúng private key tương ứng.
4. Thử push lại vào branch sandbox được phép.

Không xóa workspace/repository key đang được automation khác dùng trước khi xác định consumer. Nếu key phục vụ bot, hãy chuyển sang phương thức automation phù hợp và kiểm thử riêng.

### 10.3. Access token và branch restrictions

Atlassian KB về `pre-receive hook declined` ghi nhận push bằng repository/workspace access token trong khi branch restrictions được cấu hình là trường hợp hiện không được hỗ trợ, liên kết feature request `BCLOUD-22400`. Đây là giới hạn của Bitbucket Cloud theo KB, không phải kết luận áp dụng cho mọi loại token và mọi sản phẩm.

Khi gặp trường hợp này:

- Xác định chính xác token type và nơi token được tạo.
- Không giả định đổi scope token là đủ.
- Với người dùng, dùng credential user-based được hỗ trợ để branch restriction có thể xác định principal.
- Với Pipelines, kiểm tra mục **Pipelines write access** ở restriction và scope OAuth của step.
- Theo dõi tài liệu/feature request hiện hành vì khả năng sản phẩm có thể thay đổi.

### 10.4. Cho phép Pipelines ghi vào nhánh đích

Bitbucket Cloud có cấu hình **Pipelines write access** để tin cậy pipeline chạy từ một nhánh nguồn cụ thể. Ví dụ pipeline chạy từ branch `release` có thể cập nhật changelog hoặc version commit vào `main` trong khi feature branches vẫn bị hạn chế.

Quy trình:

1. Repository admin mở **Repository settings → Branch restrictions**.
2. Edit restriction của branch đích.
3. Trong trường **Pipelines write access**, nhập đúng branch nguồn mà pipeline chạy, ví dụ `release`.
4. Lưu rule.
5. Đảm bảo step push khai báo scopes `read:git:bitbucket` và `write:git:bitbucket` theo tài liệu Pipelines.
6. Thử trên repository/branch sandbox trước khi áp dụng vào nhánh production.

Không thêm bot user vào danh sách exemption chỉ để pipeline có thể push nếu tính năng Pipelines write access đáp ứng use-case. Giới hạn branch nguồn được tin cậy và kiểm tra YAML/permissions của step.

### 10.5. Kiểm tra rule chồng lấn cấp project/repository

Project branch restrictions được áp dụng trên mọi repository trong project. Repository branch restrictions cũng có thể tồn tại đồng thời. Kiểm tra:

- Rule cấp project có pattern rộng không?
- Repository có rule riêng cho cùng branch không?
- User/group có trong đúng restriction cần thiết không?
- Rule cụ thể và wildcard có tạo kết quả khác dự kiến không?

Không thêm user vào một rule mà không kiểm tra rule khác vẫn chặn thao tác.

## 11. Khắc phục cụ thể trên Bitbucket Data Center

### 11.1. Kiểm tra quyền project/repository

1. Mở Project settings → Permissions.
2. Xác nhận user/group có quyền project phù hợp.
3. Mở Repository settings → Permissions.
4. Xác nhận user/group có quyền commit/write trên repository.
5. Kiểm tra user đang dùng đúng account directory.

Branch permissions là lớp restriction bổ sung, được kiểm tra sau quyền project/repository. Nếu user không có quyền commit ở repository, thêm exemption vào branch permission không tự cấp quyền ghi repository.

### 11.2. Kiểm tra branch permissions

Project admin hoặc repository admin:

1. Mở Project settings → Branch permissions hoặc Repository settings → Branch permissions.
2. Xem tất cả rule theo branch name, branch pattern và branching model.
3. Kiểm tra restriction đang bật.
4. Kiểm tra danh sách exemption user/group/access key.
5. Xác định rule nào áp dụng cho ref đích.
6. Nếu cần, thêm exemption có phạm vi hẹp và có phê duyệt.

Project-level permissions áp dụng cho các repository của project; repository-level permissions có thể bổ sung restriction riêng. Không giả định rule ở repository sẽ xóa hoặc ghi đè mọi rule cấp project.

### 11.3. Kiểm tra loại restriction

Data Center có các restriction thường gặp:

- **Prevent all changes:** chặn push tới nhánh phù hợp và có thể chặn tạo branch trùng pattern.
- **Prevent branch creation:** chặn tạo branch mới khớp rule.
- **Prevent deletion:** chặn xóa branch/tag.
- **Prevent rewriting history:** chặn force push/rebase làm thay đổi lịch sử.
- **Prevent changes without a pull request:** chặn direct push, yêu cầu thay đổi qua PR.

Đối chiếu thao tác bị từ chối với restriction tương ứng. Không gỡ toàn bộ branch permissions nếu chỉ có một loại thao tác cần được cấp ngoại lệ.

### 11.4. Kiểm tra access key exemption

Data Center cho phép thêm user, group hoặc access key làm exemption trong branch permission. Nếu CI dùng system SSH access key:

1. Xác định fingerprint của public key.
2. Kiểm tra key được gắn vào đúng repository/project.
3. Mở restriction áp dụng cho nhánh đích.
4. Xác nhận access key được thêm làm exemption nếu automation cần quyền này.
5. Kiểm tra quyền Read/Read-Write của key và giới hạn repository.
6. Thử push vào branch sandbox và xác nhận audit trail.

Không cấp Write toàn project cho một key chỉ cần cập nhật một repository.

## 12. Branch restrictions và merge checks không giống nhau

Đây là hai lớp thường bị nhầm:

| Cơ chế | Kiểm soát | Ví dụ |
| --- | --- | --- |
| Branch restriction/permission | Ai được push, rewrite, delete hoặc thay đổi nhánh bằng cách nào. | Chỉ Release Managers được push trực tiếp vào main. |
| Merge access via PR | Ai được merge pull request vào nhánh. | Chỉ Maintainers được merge PR vào release. |
| Merge checks | PR phải thỏa điều kiện nào trước khi merge. | Có 2 approvals và build pass. |
| Repository/project permission | Ai có quyền đọc/ghi/quản trị repository/project. | Developers có Write ở checkout-api. |

Merge checks chủ yếu áp dụng cho thao tác merge PR. Nếu nhánh production vẫn cho phép direct push, một người có thể push commit trực tiếp và bỏ qua các điều kiện review/build của PR. Vì vậy, muốn bắt buộc mọi thay đổi đi qua review, cần cấu hình restriction chặn direct push hoặc chỉ cho phép thay đổi qua PR.

Trên Bitbucket Cloud, khả năng **enforce** một số merge checks phụ thuộc Premium. Nếu plan chỉ cảnh báo unresolved checks, người dùng vẫn có thể merge. Hãy kiểm tra plan và tùy chọn ngăn merge khi checks chưa đạt.

## 13. GPG commit signing và server-side hooks

Một push có thể bị từ chối dù branch restriction có vẻ đã đúng vì repository yêu cầu commit được ký và xác minh bằng GPG. Atlassian Cloud KB ghi nhận trường hợp `pre-receive hook declined` xảy ra khi commit không có chữ ký hợp lệ và setting **Require all commits to have a verified signature** được bật.

Kiểm tra:

1. Repository settings → Repository details → Advanced.
2. Xác minh setting yêu cầu mọi commit có verified signature có bật không.
3. Kiểm tra commit mới nhất có chữ ký hợp lệ không.
4. Xác minh public GPG key đã đăng ký và email/identity khớp policy.
5. Ký commit bằng key được tổ chức phê duyệt rồi thử push lại.

Một số lệnh kiểm tra chữ ký:

```bash
git log -1 --show-signature
git log -1 --format=%G?
git config --show-origin --get commit.gpgsign
```

Giá trị chữ ký và cấu hình cần được đọc cùng với policy của repository; không bật/tắt enforcement để né lỗi. Nếu đã xác nhận branch rule và signature đều đúng mà push vẫn bị từ chối, nhờ admin kiểm tra custom pre-receive hooks, plugin logs và server logs trên Data Center.

## 14. Ví dụ khắc phục theo tình huống

### Tình huống A: Developer push trực tiếp vào main

**Hiện tượng:** User có Repository Write nhưng lệnh `git push origin HEAD:main` bị từ chối.

**Kiểm tra:** Branch `main` có restriction chỉ nhận thay đổi qua PR.

**Cách xử lý:** Tạo/push feature branch được phép, mở PR tới main, hoàn tất review và merge checks. Không cần cấp quyền direct push vào main.

### Tình huống B: User được phép nhưng SSH push vẫn bị từ chối trên Cloud

**Hiện tượng:** Tên user có trong Write access, nhưng push SSH trả `pre-receive hook declined`.

**Kiểm tra:** Public SSH key được thêm vào Workspace Settings hoặc Repository Access keys thay vì Personal Settings.

**Cách xử lý:** Với thao tác của user, đăng ký key ở Personal Settings và bảo đảm SSH client dùng đúng private key. Nếu key đang phục vụ bot, chuyển bot sang phương thức automation phù hợp và kiểm thử riêng.

### Tình huống C: Force push sau rebase bị từ chối

**Hiện tượng:** Push thường có thể thực hiện trên feature branch nhưng `git push --force-with-lease` bị chặn.

**Kiểm tra:** Branch rule bật Prevent rewriting history.

**Cách xử lý:** Dùng commit mới theo kiểu fast-forward nếu có thể. Chỉ xin exemption force-push trong trường hợp cần thiết, có owner và phê duyệt; không vô hiệu hóa rule cho toàn bộ nhánh release/main.

### Tình huống D: Pipeline cần cập nhật version file trên main

**Hiện tượng:** Build pass nhưng lệnh push version/changelog vào main bị từ chối.

**Kiểm tra:** Pipeline chạy từ branch `release` nhưng branch restriction chưa tin cậy nguồn này hoặc step thiếu Git write scopes.

**Cách xử lý:** Cấu hình Pipelines write access cho branch nguồn đã phê duyệt, khai báo `read:git:bitbucket` và `write:git:bitbucket`, rồi thử trên sandbox.

### Tình huống E: Data Center CI dùng system access key

**Hiện tượng:** CI clone được repository nhưng push vào release branch bị từ chối.

**Kiểm tra:** Key có quyền Read nhưng chưa được thêm exemption cho restriction cần thiết, hoặc chưa có Read/Write theo yêu cầu.

**Cách xử lý:** Repository/project admin xác minh fingerprint và thêm đúng key làm exemption nếu chính sách cho phép; giới hạn key trong phạm vi repo cần thiết.

### Tình huống F: Push bị từ chối dù không thấy branch restriction

**Hiện tượng:** Repository admin không tìm thấy rule chặn branch đích.

**Kiểm tra:** GPG commit signing, project-level rule, custom hook, plugin policy hoặc remote push URL.

**Cách xử lý:** Kiểm tra theo thứ tự ở phần 8, thu thập server-side logs và chuyển cho admin/app owner nếu nguyên nhân nằm ở hook.

## 15. Bài thực hành tổng hợp

### 15.1. Bối cảnh sandbox

Tạo repository thử nghiệm `branch-policy-lab` với các nhánh:

- `main`: nhánh được bảo vệ.
- `develop`: nhánh tích hợp.
- `feature/lab-001`: nhánh làm việc.
- `release/1.0`: nhánh phát hành.

Tạo các vai trò giả định:

- Alice: Developer, có Repository Write.
- Bob: Release Manager.
- CI service: automation chỉ được push theo nhánh nguồn đã duyệt.

Chỉ thực hành trong repository sandbox. Không tạm tắt restriction trên nhánh production.

### 15.2. Cấu hình policy

1. Cho Alice có Repository Write.
2. Cấu hình main chỉ nhận thay đổi qua PR.
3. Giới hạn direct write vào main cho Release Managers.
4. Bật Prevent rewriting history trên main và feature/lab-001 để thử riêng thao tác force push.
5. Bật Prevent deletion trên main/release; tạo sẵn release/1.0 trong sandbox trước khi thử xóa.
6. Cho Developers push vào feature branches.
7. Nếu dùng Cloud Pipelines, cấu hình write access cho branch nguồn release theo tài liệu.
8. Nếu dùng Data Center CI, thử access key exemption trong một repository thử nghiệm.

### 15.3. Thực hiện các phép thử

```bash
# Tạo và chuyển sang feature branch.
git switch -c feature/lab-001
git add .
git commit -m "Add branch policy lab"

# Push feature branch.
git push -u origin feature/lab-001

# Thử direct push vào main trong sandbox.
git push origin HEAD:main

# Thử force push vào nhánh đã được bảo vệ.
git push --force-with-lease origin feature/lab-001

# Thử xóa branch được bảo vệ.
git push origin --delete release/1.0
```

Ghi nhận lệnh nào được phép và lệnh nào bị từ chối. Không coi một lần push thành công là bằng chứng mọi loại restriction đều không hoạt động.

### 15.4. Ma trận kết quả

| ID | Thử nghiệm | Kết quả mong đợi |
| --- | --- | --- |
| B01 | Alice push feature/lab-001. | Thành công nếu branch rule cho phép. |
| B02 | Alice direct push main. | Bị chặn nếu main chỉ nhận PR. |
| B03 | Alice mở PR vào main. | PR được tạo nếu quyền và source branch hợp lệ. |
| B04 | Alice merge PR khi không có merge permission. | Bị chặn. |
| B05 | Alice force push vào branch cấm rewrite. | Bị từ chối. |
| B06 | Alice xóa branch/tag có Prevent deletion. | Bị từ chối. |
| B07 | User không có Repository Write push vào repo. | Bị từ chối ở lớp repository permission. |
| B08 | Cloud SSH key đặt ở Workspace Access Keys nhưng branch rule cần user identity. | Push user-based có thể bị từ chối; chuyển key cá nhân theo KB. |
| B09 | Cloud pipeline chạy từ release với Pipelines write access và scopes đúng. | Có thể push tới nhánh đích được cấu hình. |
| B10 | Commit thiếu chữ ký khi repository yêu cầu verified GPG signature. | Push bị từ chối bởi signing policy. |

### 15.5. Tiêu chí đạt

Người học đạt yêu cầu khi:

- Xác định được branch/ref bị từ chối.
- Xác định được credential và principal thực tế.
- Tìm được restriction match và cấp cấu hình.
- Phân biệt direct push, PR merge, force push, delete và branch creation.
- Khắc phục bằng quyền/exemption có phạm vi nhỏ hoặc đi qua PR.
- Ghi lại bằng chứng và xác minh policy vẫn bảo vệ nhánh quan trọng.

## 16. Checklist xử lý sự cố

**Thông tin Git**

- [ ] Đã lưu nguyên văn error message và timestamp.
- [ ] Đã xác nhận remote fetch URL và push URL.
- [ ] Đã xác định branch/ref đích, không chỉ branch local.
- [ ] Đã phân loại thao tác: push mới, update, force push, delete hay tag.
- [ ] Đã xác định protocol HTTPS/SSH.

**Identity và quyền**

- [ ] Đã xác định user/token/SSH key thực sự dùng.
- [ ] Cloud: đã kiểm tra key ở Personal, Workspace hay Repository settings.
- [ ] Cloud: đã kiểm tra access token có đang dùng cùng branch restrictions không.
- [ ] Data Center: đã kiểm tra SSH user key hoặc system access key.
- [ ] Đã xác nhận project/repository Write permission.
- [ ] Đã kiểm tra group membership và user directory.

**Branch restriction**

- [ ] Đã kiểm tra project-level và repository-level rules.
- [ ] Đã kiểm tra branch name, pattern và branching model.
- [ ] Đã kiểm tra rule wildcard chồng lấn.
- [ ] Đã kiểm tra Write access và Merge access via PR.
- [ ] Đã kiểm tra Prevent changes without PR.
- [ ] Đã kiểm tra Prevent rewriting history.
- [ ] Đã kiểm tra Prevent deletion/branch creation.
- [ ] Đã kiểm tra user/group/access-key exemptions.

**Các policy khác**

- [ ] Đã kiểm tra GPG commit signing nếu có.
- [ ] Đã kiểm tra merge checks riêng với push permission.
- [ ] Đã kiểm tra custom hooks/plugin/server logs nếu branch rule không giải thích được lỗi.
- [ ] Đã thử lại trên branch sandbox.
- [ ] Thay đổi quyền có owner, lý do và phê duyệt.
- [ ] Không vô hiệu hóa branch protection rộng hơn nhu cầu.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Có Repository Write có nghĩa là luôn push được vào main không?  
**Đáp án:** Không. Branch restriction có thể giới hạn người được push trực tiếp vào main.

**Câu 2.** `pre-receive hook declined` có luôn nghĩa branch restriction không?  
**Đáp án:** Không. GPG signing requirement, custom hooks hoặc policy khác cũng có thể từ chối push.

**Câu 3.** Branch restriction kiểm tra nhánh local hay nhánh remote?  
**Đáp án:** Ref/branch đích ở remote mà lệnh push đang cập nhật.

**Câu 4.** `Prevent changes without a pull request` có tác dụng gì?  
**Đáp án:** Chặn direct push vào branch được bảo vệ; thay đổi phải qua PR.

**Câu 5.** `--force-with-lease` có vượt qua Prevent rewriting history không?  
**Đáp án:** Không. Đây vẫn là force update/rewrite history.

**Câu 6.** Quyền push commit và quyền xóa branch có giống nhau không?  
**Đáp án:** Không. Prevent deletion là restriction riêng.

**Câu 7.** Trong Data Center, branch permissions có luôn ngăn tạo branch mới không?  
**Đáp án:** Không. Có restriction riêng Prevent branch creation; các branch permissions thông thường được thực thi khi cập nhật branch/tag đã tồn tại.

**Câu 8.** Project branch restrictions có thể ảnh hưởng nhiều repository không?  
**Đáp án:** Có. Project rule áp dụng cho các repository trong project.

**Câu 9.** Data Center có thể thêm access key làm exemption không?  
**Đáp án:** Có. Branch permission có thể tạo exemption cho user, group hoặc access key.

**Câu 10.** Vì sao Cloud SSH key ở Workspace Settings có thể làm user push bị từ chối?  
**Đáp án:** Branch restriction cần danh tính user; workspace key có thể không cung cấp identity user cần để kiểm tra.

**Câu 11.** Khi user push qua Cloud branch restrictions, SSH key cá nhân nên được đăng ký ở đâu?  
**Đáp án:** Personal Settings → SSH keys.

**Câu 12.** Cloud access token có luôn hoạt động với branch restrictions không?  
**Đáp án:** Atlassian KB hiện ghi nhận repository/workspace access token chưa được hỗ trợ trong trường hợp branch restrictions được cấu hình; cần xác minh theo tài liệu hiện hành.

**Câu 13.** Pipelines Cloud có cơ chế riêng để push vào branch được bảo vệ không?  
**Đáp án:** Có. Pipelines write access có thể tin cậy pipeline từ branch nguồn cụ thể và step cần scopes Git read/write phù hợp.

**Câu 14.** Merge checks có ngăn direct push không?  
**Đáp án:** Không. Merge checks kiểm tra điều kiện merge PR; cần branch restriction để chặn direct push nếu muốn bắt buộc review.

**Câu 15.** Vì sao cần kiểm tra project rule lẫn repository rule?  
**Đáp án:** Cả hai cấp có thể áp dụng lên cùng repository/branch.

**Câu 16.** Data Center branch patterns có hỗ trợ `**` không?  
**Đáp án:** Có. `**` khớp không hoặc nhiều path segments theo tài liệu Data Center 10.1.

**Câu 17.** Nếu user có quyền Write nhưng push vào branch release bị chặn, nên làm gì trước?  
**Đáp án:** Xác định đúng identity, branch ref, pattern và restriction đang match.

**Câu 18.** Nếu branch restriction đúng nhưng push vẫn bị từ chối, cần kiểm tra gì?  
**Đáp án:** GPG signature enforcement, custom hooks, plugin policy và server logs.

**Câu 19.** Có nên tạm tắt toàn bộ branch restrictions để sửa lỗi không?  
**Đáp án:** Không. Dùng exemption hoặc điều chỉnh có phạm vi nhỏ, có phê duyệt và kiểm thử.

**Câu 20.** Bằng chứng nào giúp admin xử lý nhanh một push bị từ chối?  
**Đáp án:** Error nguyên văn, repository URL, ref đích, protocol, identity/fingerprint, thao tác push và restriction/pattern đang áp dụng.

## 18. Ghi nhớ

Push bị từ chối bởi branch restriction thường không phải lỗi Git local; remote đã nhận diện credential và từ chối thao tác trên ref đích. Hãy xác định remote, branch, operation và identity trước, sau đó kiểm tra repository/project permission, branch pattern, restriction type và rule chồng lấn. Trên Cloud, đặc biệt kiểm tra vị trí SSH key: thao tác của user cần key ở Personal Settings; workspace/repository key có thể không cung cấp danh tính user cho branch restriction. Cloud access token cũng có giới hạn đã được Atlassian ghi nhận; Pipelines có cơ chế write access riêng. Trên Data Center, project/repository branch permissions có thể chồng lấn và access key có thể được thêm làm exemption. Phân biệt direct push với PR merge checks, force push với push thường và xóa branch với cập nhật commit. Khắc phục bằng quyền tối thiểu, đi qua PR hoặc exemption có phạm vi hẹp; không tắt rộng policy để né một lỗi.

### Tài liệu tham khảo chính thức

- [Atlassian — Git push is rejected using SSH key with branch restrictions, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/git-push-is-rejected-using-ssh-key-with-branch-restrictions/): xác định branch restriction và vị trí personal/workspace/repository SSH key.
- [Atlassian — Unable to push to repository: pre-receive hook declined, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/unable-to-push-to-repository-pre-receive-hook-declined-error/): access token limitation, SSH key identity, Write access, force push và GPG signing enforcement.
- [Atlassian — Use branch permissions, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): write access, merge access via PR, branch type/pattern và rule overlap.
- [Atlassian — Configure a project's branch restrictions, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): project restrictions, Pipelines write access, scopes và merge checks.
- [Atlassian — Using branch permissions, Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/using-branch-permissions-1721010690.html): project/repository branch permissions, restriction types và exemptions.
- [Atlassian — Branch permission patterns, Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/branch-permission-patterns-1721010709.html): wildcard syntax, refs, branches và tags.
- [Atlassian — Suggest or require checks before a merge, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): merge checks, approvals, build status, tasks và Premium enforcement.
