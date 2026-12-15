# Phân biệt quyền truy cập repository và quyền thao tác nhánh

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, một thành viên có thể **clone repository** thành công nhưng không thể **push lên `main`**; người khác có thể **push lên `feature/login`** nhưng không thể **merge pull request (PR)** vào `main`. Các tình huống này thường không phải lỗi Git: hệ thống đang thực thi những lớp phân quyền khác nhau.

Bài học thuộc chương **Phân quyền** của nền tảng cộng tác Bitbucket. Sau khi học, bạn sẽ:

- Phân biệt **quyền truy cập repository** với **branch permissions/branch restrictions** và **merge checks**.
- Hiểu quyền **Read, Write, Admin** tại repository, quyền kế thừa từ project/nhóm và các giới hạn áp dụng trên nhánh.
- Dự đoán quyền đối với thao tác đọc, push trực tiếp, merge qua PR, xóa nhánh và rewrite lịch sử.
- Xem nơi quản trị viên cấu hình repository permissions, project permissions và branch restrictions.
- Phân tích lỗi bị từ chối, đề xuất quyền tối thiểu và kiểm tra cấu hình mà không đẩy thay đổi thử lên nhánh bảo vệ.

> **Phạm vi:** Ví dụ dùng **Bitbucket Cloud** tại https://bitbucket.org, repository Git **private** và giao diện quản trị hiện hành. Bitbucket Data Center có màn hình và mô hình quyền khác. Tên nút có thể thay đổi theo cập nhật giao diện và gói dịch vụ.

## 2. Hai câu hỏi phân quyền khác nhau

**Quyền truy cập repository** trả lời: *“Tài khoản này có được vào repository và đóng góp mã nguồn hay không?”* Đây là quyền nền tảng, thường được cấp trực tiếp cho người dùng, qua group hoặc kế thừa từ project.

**Quyền thao tác nhánh** trả lời: *“Nếu đã được thao tác trên repository, tài khoản này có được push trực tiếp, merge PR, xóa hoặc sửa lịch sử của nhánh cụ thể không?”* Quy tắc này được cấu hình bằng **branch restrictions**, dựa trên tên nhánh, mẫu tên hoặc loại nhánh.

**Merge checks** thêm câu hỏi thứ ba: *“Pull request đã đáp ứng điều kiện review, build/Pipelines và công việc tồn đọng để merge chưa?”* Có quyền merge chưa chắc có thể hoàn tất merge khi các điều kiện bắt buộc chưa đạt.

```text
Người dùng / nhóm / project
           |
           v
    Quyền repository
    Read / Write / Admin
           |
           v
    Branch restrictions
    - Write access (push trực tiếp)
    - Merge access via pull requests
    - Giới hạn xóa / rewrite lịch sử
           |
           v
    Merge checks (nếu merge PR)
    - Phê duyệt code review
    - Build/Pipelines đạt yêu cầu
    - Không còn nhiệm vụ PR chưa giải quyết
           |
           v
   Thao tác được phép thực hiện
```

Mô hình trên là **sơ đồ ra quyết định để học**, không phải thuật toán nội bộ chính xác của Bitbucket. Đặc biệt, quyền thao tác nhánh **không tạo quyền repository còn thiếu**; nhiều quy tắc branch chồng lấn có thể có cách kết hợp riêng.

| Tiêu chí | Quyền repository | Branch restrictions | Merge checks |
| --- | --- | --- | --- |
| Đối tượng | Repository và tài khoản/nhóm | Nhánh, mẫu tên nhánh hoặc loại nhánh | PR có nhánh đích thuộc phạm vi áp dụng |
| Câu hỏi | Có được đọc/ghi/quản trị kho mã không? | Ai được push/merge hoặc thay đổi lịch sử nhánh này? | PR đã đạt điều kiện chất lượng trước khi merge chưa? |
| Quyền/tùy chọn điển hình | Read, Write, Admin | Write access, Merge access via pull requests | Số approvals, build thành công, PR tasks |
| Nơi cấu hình thường gặp | Repository settings → Repository permissions | Repository settings → Branch restrictions | Branch restrictions → Merge settings/checks |
| Phạm vi áp dụng | Tất cả nhánh trong repo ở mức quyền nền | Chỉ nhánh phù hợp quy tắc | Các PR có nhánh đích phù hợp |
| Có cấp quyền đọc repo mới? | Có thể | Không | Không |

## 3. Quyền truy cập repository

### 3.1. Read, Write và Admin

Theo mô hình quyền repository của Bitbucket Cloud:

| Quyền | Có thể làm | Không nên suy ra |
| --- | --- | --- |
| **Read** | Xem, clone, đọc lịch sử Git và fork khi được phép. | Không có quyền push nhánh lên repository gốc. |
| **Write** | Đóng góp mã nguồn, push lên các nhánh mà quy tắc cho phép. | Không mặc nhiên được push vào nhánh bảo vệ, merge mọi PR hoặc sửa thiết lập repository. |
| **Admin** | Quản lý thiết lập và quyền truy cập của repository, thực hiện các thao tác quản trị. | Không nên coi mọi workflow/merge check đều có thể bỏ qua; cần xem chính sách thực tế. |
| **None / không có quyền** | Không đọc được repository **private** tương ứng. | Việc là thành viên workspace không bảo đảm nhìn thấy mọi repo. |

Repository **public** có thể được đọc mà không cần quyền thành viên. Vì thế, việc xem mã công khai hoặc clone thành công một repo public **không chứng minh** tài khoản đã được cấp Read cho repo private.

### 3.2. Quyền đến từ đâu?

Một thành viên có thể nhận quyền từ nhiều nơi:

1. **Trực tiếp trên repository**: tài khoản được thêm riêng hoặc một group được cấp quyền.
2. **Group trong workspace**: quản trị viên duy trì thành viên và quyền repository của group.
3. **Project permissions**: quyền trên project áp dụng cho các repository cũ và mới thuộc project đó.
4. **Thiết lập mặc định khi tạo repository**: có thể khiến group được gán quyền mặc định cho repo mới, không bảo đảm repo cũ cũng như vậy.

**Project permissions** có các mức **Read, Write, Create, Admin** và có tính phân cấp: Create bao gồm khả năng tạo repo và các quyền thấp hơn; quyền ở cấp project có thể được kế thừa xuống repository. Quản trị viên repository có thể xem quyền project được áp dụng nhưng không nhất thiết chỉnh được quyền kế thừa đó từ trang repository.

> **Không cộng quyền bằng cách đoán:** Nếu người dùng có nhiều group, quyền project và quyền riêng tại repository, hãy xem quyền hiệu lực mà Bitbucket áp dụng và các thiết lập đang có. Đừng kết luận chỉ từ một group có tên “Developers” hoặc một ô hiển thị mức Write.

### 3.3. Ví dụ nền tảng

Repository private `nhom-san-pham/api-service` có hai thành viên:

- **Lan** có Read: được xem mã và clone; lệnh `git push` đến repository gốc sẽ bị từ chối bất kể nhánh đích.
- **Minh** có Write: có thể đóng góp lên những nhánh **không bị restriction chặn**; việc đẩy trực tiếp lên `main` còn tùy branch restrictions.

Nếu quản trị viên nâng Lan từ Read lên Write, đó mới là bước cho phép đóng góp ở **cấp repository**. Sau đó, các quy tắc nhánh vẫn quyết định Lan được push/merge ở đâu.

## 4. Quyền thao tác nhánh: branch restrictions

### 4.1. Khi nào cần branch restrictions?

Giả sử mọi lập trình viên có Write với `api-service`. Nhóm muốn:

- Mỗi người có thể push code lên nhánh `feature/*` phục vụ PR.
- Không cho mọi người push trực tiếp lên `main`.
- Chỉ nhóm duy trì bản phát hành được merge PR vào `main`.
- Hạn chế xóa nhánh quan trọng hoặc rewrite lịch sử.

Đó là trách nhiệm của **branch restrictions**, không phải lý do để hạ tất cả lập trình viên xuống Read. Nếu hạ xuống Read, họ mất khả năng push cả nhánh tính năng lên repository gốc.

### 4.2. Các loại hạn chế

| Hạn chế | Ý nghĩa thực tế |
| --- | --- |
| **Write access** | Ai có thể **push trực tiếp** lên nhánh phù hợp (ví dụ `main`). |
| **Merge access via pull requests** | Ai được thực hiện merge PR vào nhánh đích phù hợp. |
| **Branch deletion / history rewrite** | Hạn chế xóa nhánh, force-push hoặc viết lại lịch sử khi cấu hình hỗ trợ. |
| **Branch name/pattern/type** | Xác định các nhánh được bảo vệ, chẳng hạn `main`, `release/*` hoặc nhóm loại nhánh trong branching model. |

Lưu ý về **Write và Merge**: Trong Bitbucket Cloud, người được cho phép **Write access trực tiếp** trong một branch permission có thể đồng thời có **merge via pull request** đối với nhánh đó. Tài liệu Atlassian minh họa người được phép viết trực tiếp cũng được cấp quyền merge PR. Vì vậy khi thiết kế chính sách “chỉ được merge qua PR”, cần xem **cả hai** ô Write access và Merge access; không cho rằng chúng luôn tách biệt tuyệt đối.

Với thao tác xóa hoặc rewrite, đừng dùng force-push làm cách kiểm tra. Đây là thao tác có thể làm mất lịch sử, phá đồng bộ nhánh và ảnh hưởng pipeline hoặc webhook.

### 4.3. Mẫu nhánh và quy tắc chồng lấn

Quản trị viên có thể tạo restriction theo **tên chính xác**, **pattern** dùng ký tự `*` hoặc **branch type** nếu bật branching model:

| Mẫu | Ý định của nhóm | Ví dụ phù hợp |
| --- | --- | --- |
| `main` | Bảo vệ nhánh chính | `main` |
| `release/*` | Quản lý nhánh chuẩn bị phát hành | `release/1.5`, `release/2.0` |
| `feature/*` | Xác định nhánh tính năng theo quy ước | `feature/login` |
| `*` | Phạm vi rộng, cần rà soát kỹ | Có thể bao phủ cả `main` và nhiều nhánh khác |

Nếu restriction `main` và `*` cùng áp dụng, **cả hai quy tắc đều tham gia** vào việc xét quyền. Không được mặc định “quy tắc có tên cụ thể luôn ghi đè mọi thứ”: tài liệu Atlassian mô tả cách kết hợp quyền người dùng/nhóm và xung đột Allow/Deny riêng. Khi có nhiều restriction trùng phạm vi, quản trị viên cần đối chiếu bảng **Branch permissions overlap** trong tài liệu chính thức và kiểm tra kết quả hiệu lực.

### 4.4. Project branch restrictions

Ngoài restriction ở cấp repository, quản trị viên có thể đặt **branch restrictions cho project** để thống nhất quy tắc trên **tất cả repository của project**. Các restriction này được thực thi tương tự restriction của repository. Khi một repo có rule rõ ràng nhưng thao tác vẫn bị chặn, hãy kiểm tra **cả cấu hình project** trước khi thay đổi quy tắc trong repo.

## 5. Merge checks: có quyền merge chưa đủ

**Branch permissions** kiểm tra **ai** có thể merge vào nhánh; **merge checks** kiểm tra **PR đã đáp ứng điều kiện cần thiết chưa**. Những điều kiện thường gặp gồm:

- Số lượng approval tối thiểu; approval từ default reviewers.
- Không còn trạng thái **Changes requested** hoặc PR tasks chưa giải quyết.
- Số build thành công tối thiểu cho commit mới nhất; không có build thất bại/đang chạy theo chính sách.
- Nhánh nguồn không lạc hậu quá ngưỡng so với nhánh đích.

Các build có thể đến từ **Bitbucket Pipelines**, hệ thống CI tích hợp hoặc commit status API. Khi CI kiểm tra thất bại, nhóm nên sửa lỗi tại nhánh tính năng và chạy kiểm tra lại, thay vì xin quyền Admin để bỏ qua review.

**Phân biệt cảnh báo và cưỡng chế:** Trong Bitbucket Cloud, các merge checks thông thường có thể được cấu hình như **khuyến nghị**; trên gói không có chế độ cưỡng chế tương ứng, người có quyền merge vẫn có thể nhận cảnh báo rồi tiếp tục merge. Để **chặn merge khi còn check chưa đạt**, gói hỗ trợ như **Bitbucket Premium** cần bật tùy chọn **Prevent a merge with unresolved merge checks**. Không mô tả mọi merge check được bật là “chặn merge” nếu chưa kiểm tra trạng thái enforcement và gói dịch vụ.

Một repository có thể cho phép Minh merge PR về mặt **branch permissions**, nhưng PR vẫn chưa thể merge khi bật bắt buộc hai approvals và Pipelines đang fail.

## 6. Ma trận quyền theo thao tác thực tế

Giả sử repository private `api-service` có cấu hình minh họa:

- Nhóm **Developers** có **Write** trên repository.
- Nhánh `feature/*` cho phép Developers push theo quy định nhóm.
- Nhánh `main` chỉ nhóm **Release Maintainers** được push trực tiếp và merge PR (xem lại các quyền Write tự kèm merge nếu cấu hình cho phép).
- PR vào `main` phải được review và có build thành công; chế độ cưỡng chế merge checks được bật trên gói hỗ trợ.

| Thao tác | Lan: Read trên repo | Minh: Write, Developers | Huy: Write, Release Maintainers |
| --- | --- | --- | --- |
| Xem hoặc clone `api-service` | Được | Được | Được |
| Tạo nhánh `feature/x` **trên máy cá nhân** | Được, nếu đã có bản clone | Được | Được |
| Push `feature/x` lên repo gốc | Không | Được nếu không bị rule khác chặn | Được nếu không bị rule khác chặn |
| Push trực tiếp lên `main` | Không | Không | Được nếu có trong danh sách được phép và không bị rule khác chặn |
| Gửi PR từ nhánh đã được push | Không tự suy ra khả năng tạo PR từ mọi nguồn; phụ thuộc quyền và quy trình | Thường dùng quy trình PR | Thường dùng quy trình PR |
| Merge PR vào `main` | Không | Không nếu không có merge access phù hợp | Chỉ khi có quyền merge **và** các check bắt buộc đạt |
| Chỉnh branch restrictions | Không | Không | Chỉ khi **có quyền quản trị cấu hình**, quyền Write đơn thuần chưa đủ |

**Điểm dễ nhầm:** Tạo branch bằng `git switch -c feature/x` là thao tác **local**, không kiểm tra quyền Write trên server. Quyền chỉ được xét khi push lên repository gốc hoặc thực hiện thao tác qua giao diện/API.

## 7. Quy trình kiểm tra và cấu hình

### 7.1. Thành viên: kiểm tra quyền mà không thay đổi mã nguồn

1. Xác nhận đăng nhập đúng Atlassian account, đúng workspace/repository **private**.
2. Mở **Source** và **Branches** để xem khả năng đọc.
3. Kiểm tra URL clone và thử Git **chỉ đọc** nếu đã thiết lập xác thực SSH:

```bash
# Ví dụ minh họa; thay workspace/repo theo tài nguyên được giao.
# Lệnh chỉ đọc thông tin nhánh, không push và không tạo commit.
git ls-remote --heads git@bitbucket.org:nhom-san-pham/api-service.git
```

4. Nhờ quản trị viên xác nhận quyền **Read/Write/Admin** đang có trên repo, quyền **project** kế thừa và thành viên của các group.
5. Với nhánh định sửa, kiểm tra restriction phù hợp ở **repo và project**; khi merge PR, xem cả merge access và trạng thái merge checks.

Lệnh `git ls-remote` thành công chỉ xác nhận khả năng **đọc tham chiếu Git** ở repository đích. Nó **không chứng minh** có quyền push, force-push, merge hoặc sửa cấu hình.

### 7.2. Quản trị viên: kiểm tra quyền repository

1. Mở repository và chọn **More actions (…) → Settings**.
2. Vào **Repository permissions** (hoặc mục quản lý người dùng/nhóm tương đương trong giao diện).
3. Tìm tài khoản và group liên quan; kiểm tra quyền **Read, Write, Admin**.
4. Nếu có **project permissions**, mở project chứa repo → **More actions (…) → Settings → Project permissions** để xem quyền kế thừa.
5. Cấp **mức quyền tối thiểu** cho nhu cầu: reviewer chỉ cần đọc và review theo quy trình; người phát triển cần Write để push nhánh tính năng; người chỉnh cấu hình cần quyền quản trị được ủy quyền.

Không nên cấp Admin chỉ vì người dùng báo “không push được main”; nguyên nhân có thể là restriction đúng theo chính sách và chỉ cần dùng PR.

### 7.3. Quản trị viên: kiểm tra branch restrictions

1. Tại repository, chọn **More actions (…) → Settings**.
2. Trong mục **Workflow**, mở **Branch restrictions**.
3. Chọn **Add a branch restriction** hoặc sửa quy tắc hiện có.
4. Chọn nhánh/mẫu cần áp dụng (ví dụ `main`).
5. Tại tab **Branch permissions**, cấu hình **Write access** và **Merge access via pull requests**. Kiểm tra các quyền xóa/rewrite nếu có.
6. Trong phần **Merge settings / Add merge checks**, cấu hình điều kiện approvals/build/tasks phù hợp, kiểm tra chế độ **recommend** hoặc **enforce** theo gói.
7. Lưu thay đổi. Kiểm tra thêm restriction chồng lấn và restriction ở **project**.

Nếu đặt ở cấp project: vào **Projects → View all projects**, chọn project → **More actions (…) → Settings → Branch restrictions**. Quy tắc project áp dụng cho các repo trong project, nên cần xem xét ảnh hưởng trước khi lưu.

> **Thực hành an toàn:** Trong môi trường học tập, chỉ cấu hình restriction trên repository thử nghiệm đã được ủy quyền. Không dùng `git push --force`, xóa nhánh thật hoặc tắt merge checks trên repo sản xuất để “thử quyền”.

## 8. Chẩn đoán các lỗi phân quyền phổ biến

| Triệu chứng | Lớp cần xem trước | Cách xử lý |
| --- | --- | --- |
| Không xem được repo private, clone báo không tìm thấy hoặc 403 | Danh tính đăng nhập, quyền repository/project | Kiểm tra đúng workspace và repo slug, nhóm được cấp quyền Read, trạng thái token/SSH. |
| Xem/clone được nhưng không push lên **bất kỳ** nhánh nào | Quyền Write trên repo; phương thức xác thực và scope | Kiểm tra tài khoản có Write và credential có khả năng ghi; nếu thiếu, yêu cầu cấp quyền hợp lệ. |
| Push được `feature/login` nhưng không push được `main` | **Branch restrictions → Write access** của `main` | Tạo PR từ nhánh tính năng thay cho push trực tiếp; hỏi admin nếu quy tắc sai. |
| Có Write nhưng không thấy/không thực hiện được merge PR vào `main` | **Merge access via pull requests**, quyền repo, quyền được cấp từ Write branch restriction | Kiểm tra danh sách người/nhóm được merge và các rule trùng phạm vi. |
| Nút merge hiện nhưng PR báo thiếu approval/build | **Merge checks** và chế độ cưỡng chế | Yêu cầu review, giải quyết PR tasks, sửa build; kiểm tra gói Premium/enforcement nếu vẫn merge được dù có cảnh báo. |
| Push `release/1.2` bị từ chối dù repo không có rule riêng | **Project branch restrictions** hoặc pattern chồng lấn | Kiểm tra project, `release/*` và `*`; đối chiếu quyền hiệu lực. |
| Push báo `Permission denied (publickey)` hoặc lỗi credential | **Authentication** (SSH/HTTPS, key/token), chưa đủ kết luận lỗi branch | Xác minh đúng tài khoản và phương thức xác thực trước khi rà soát quyền. |
| Push chỉ fail khi force-push hoặc xóa nhánh | Quy tắc rewrite/delete, branch protection | Dừng thao tác phá lịch sử, hỏi admin về quy trình khôi phục hoặc đổi lịch sử được cho phép. |

Đừng kết luận 403/404 luôn là branch restriction: Bitbucket có thể che repository private khi không có quyền, còn lỗi Git có thể xuất phát từ token, SSH key, URL sai, branch restrictions hoặc quyền repository.

### Mẫu thông tin báo cho quản trị viên

```text
Workspace: nhom-san-pham
Repository: api-service (private)
Account/group: [tài khoản công việc] / Developers
Quyền mong đợi: Write lên feature/*; merge main chỉ qua PR theo quy trình nhóm
Thao tác: push feature/login hoặc merge PR #123 vào main
Kết quả: [thông báo lỗi không chứa token/private key]
Đã kiểm tra: repo đúng; có thể clone; branch restriction/review/build cần đối chiếu
Đề nghị: xác nhận quyền repository/project và restriction/merge checks đang áp dụng.
```

Không chia sẻ password, API token, SSH private key, cookie đăng nhập hoặc log chứa thông tin bí mật khi nhờ hỗ trợ.

## 9. Bài thực hành tình huống

**Bối cảnh:** Nhóm phát triển backend dùng `api-service`. Quản trị viên đặt repo Write cho nhóm **Developers**, giới hạn direct push `main` cho **Release Maintainers**, cho Developers push `feature/*`, chỉ Release Maintainers được merge PR vào `main`, đồng thời yêu cầu PR được review và build thành công.

**Phân tích từng trường hợp:**

1. **Lan có Read, clone thành công.** Lan tạo `feature/login` ở máy rồi push lên repo gốc → **không được**, vì thiếu Write tại repository. Tạo branch local không làm tăng quyền.
2. **Minh có Write, push `feature/login` thành công.** Minh push trực tiếp lên `main` → **bị restriction chặn**, vì thiếu Write access của nhánh đích.
3. **Minh mở PR `feature/login` → `main`.** Minh có thể gửi code để review nhưng không được tự merge nếu không thuộc nhóm được phép merge; phải chờ người có merge access.
4. **Huy thuộc Release Maintainers.** Huy có thể được phép merge PR vào `main`. Nếu merge checks bắt buộc chưa đạt, Huy vẫn cần đợi approvals/build.
5. **Một pipeline phát hành muốn đẩy version bump vào `main`.** Không chỉ dựa vào quyền Write của một bot: quản trị viên phải xem cơ chế cho phép **Pipelines write access** từ nhánh nguồn đáng tin, token/scopes và branch restrictions phù hợp. Đặc biệt, chính sách phải giữ kiểm soát với các nguồn không đáng tin.

**Bài tập phân quyền:** Bạn được yêu cầu “cho tất cả người viết code được push nhánh tính năng, nhưng `main` chỉ merge qua PR sau review + Pipelines xanh”. Hãy mô tả:

- Quyền repository tối thiểu của nhóm Developers.
- Branch restrictions cần dùng cho `main` và tác động của việc whitelist người có direct Write.
- Nhóm người nên có Merge access via pull requests.
- Điều kiện merge checks và trạng thái cưỡng chế cần kiểm tra.
- Vì sao chỉ cấp **Read** cho Developers hoặc chỉ bật **merge checks** sẽ không đạt đầy đủ mục tiêu.

**Đáp án gợi ý:** Developers cần **Write** ở repo để push nhánh tính năng; hạn chế Write access trực tiếp trên `main`, chỉ mở merge access cho nhóm có trách nhiệm, bật checks về review và CI. Muốn ngăn merge chưa đạt checks thì cần cấu hình enforcement đúng theo gói hỗ trợ; kiểm tra rule ở repository và project để tránh chồng lấn.

## 10. Checklist hoàn thành

- [ ] Tôi phân biệt được quyền **repository**, **branch restrictions** và **merge checks**.
- [ ] Tôi biết Read không cho push, Write không đồng nghĩa được push lên mọi nhánh hay merge mọi PR.
- [ ] Tôi hiểu quyền từ user/group/project và có thể áp dụng cho nhiều repository.
- [ ] Tôi xác định được nhánh nguồn, nhánh đích, loại thao tác (push trực tiếp hay merge PR).
- [ ] Tôi biết cách xem Write access, Merge access via pull requests và các rule trùng pattern.
- [ ] Tôi hiểu một số Write access theo branch restriction có thể đồng thời cho phép merge PR.
- [ ] Tôi phân biệt cảnh báo merge checks và chặn merge bắt buộc trên gói hỗ trợ.
- [ ] Tôi biết quy trình kiểm tra chỉ đọc và thông tin cần gửi admin khi thiếu quyền.
- [ ] Tôi không sử dụng force-push, xóa nhánh hoặc thay đổi quyền production để thử nghiệm.

Phân quyền hợp lý cho Bitbucket là nền tảng để cộng tác Git, code review và phát hành an toàn. Khi kết hợp đúng repository permissions, branch restrictions và merge checks, nhóm vẫn có thể phát triển trên nhánh tính năng trong khi bảo vệ nhánh phát hành và tích hợp Bitbucket Pipelines, webhook, runner theo quyền cần thiết.

## Tài liệu tham khảo chính thức

- [Grant repository access to users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Configure project permissions for users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [Use branch permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Configure a project's branch restrictions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Organize workspace members into groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/)
