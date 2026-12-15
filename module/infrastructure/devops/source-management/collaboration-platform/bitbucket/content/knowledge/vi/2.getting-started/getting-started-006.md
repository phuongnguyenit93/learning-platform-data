# Thực hiện vòng thay đổi đầu tiên từ clone đến hợp nhất

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, một thay đổi mã nguồn của nhóm thường đi qua các bước: **lấy repository về máy (clone) → tạo branch → chỉnh sửa → kiểm tra → commit → push → mở pull request (PR) → code review → merge**. Đây là vòng làm việc cơ bản giúp người học tham gia cộng tác bằng Git mà vẫn giữ lịch sử thay đổi rõ ràng và kiểm soát được chất lượng trước khi hợp nhất.

Sau bài học, bạn có thể:

- Clone đúng repository từ một workspace trên Bitbucket Cloud và nhận biết nhánh mặc định.
- Tạo nhánh tính năng riêng, thực hiện thay đổi nhỏ, kiểm tra và commit bằng Git.
- Push nhánh lên Bitbucket, tạo PR với **source** và **destination** đúng, mời người review.
- Đọc phản hồi, cập nhật PR, kiểm tra merge checks/Pipelines nếu repository có cấu hình.
- Hợp nhất thay đổi đúng quyền hạn, đồng bộ nhánh làm việc cục bộ và xác nhận kết quả.
- Xử lý các vướng mắc cơ bản về xác thực, quyền truy cập, nhánh cũ và xung đột merge.

> **Phạm vi:** Bài học thuộc chương **Bắt đầu** của nội dung cộng tác phát triển trên Bitbucket. Hướng dẫn dùng **Bitbucket Cloud** và Git CLI. Phương pháp cũng áp dụng cho dự án có Bitbucket Pipelines, webhook, runner hoặc quy định bảo mật; cách cấu hình chi tiết các công cụ đó thuộc phần chuyên sâu. Giao diện và tên nút trên Bitbucket có thể thay đổi theo thời điểm.

## 2. Bức tranh tổng thể

```mermaid
flowchart TD
    A["Repository trên Bitbucket Cloud"] --> B["git clone: sao chép về máy"]
    B --> C["Tạo nhánh riêng từ nhánh mặc định"]
    C --> D["Sửa tài liệu hoặc mã nguồn"]
    D --> E["Kiểm tra và git commit"]
    E --> F["git push: đưa nhánh lên Bitbucket"]
    F --> G["Tạo pull request: source → destination"]
    G --> H["Review, thảo luận và kiểm tra tự động"]
    H --> I{"Đáp ứng điều kiện merge?"}
    I -- "Chưa" --> J["Sửa tiếp, commit và push"]
    J --> H
    I -- "Có" --> K["Merge PR vào nhánh đích"]
    K --> L["Đồng bộ Git cục bộ và xác nhận kết quả"]
```

Các khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa trong vòng thay đổi |
| --- | --- |
| **Repository (repo)** | Kho Git chứa mã nguồn, tài liệu và lịch sử commit. Trong Bitbucket Cloud, repo thuộc một workspace. |
| **Remote** | Bản repository truy cập qua mạng. Khi clone, Git thường tự đặt tên remote là `origin`. |
| **Local branch** | Nhánh trên máy bạn dùng để viết thay đổi; chưa tự xuất hiện trên Bitbucket. |
| **Remote branch** | Nhánh đã được push lên repository trên Bitbucket, ví dụ `origin/docs/first-change`. |
| **Commit** | Một bản ghi thay đổi trong lịch sử Git, kèm mã định danh, tác giả và thông điệp. |
| **Push** | Gửi commit/nhánh cục bộ lên remote khi có quyền ghi. |
| **Pull request (PR)** | Đề nghị đưa thay đổi từ **source branch** vào **destination branch**, cho phép so sánh diff, review và kiểm tra trước khi merge. |
| **Merge** | Hợp nhất các thay đổi được chấp nhận vào nhánh đích. |

**Không nhầm `git pull` và pull request:** `git pull` là lệnh lấy và tích hợp thay đổi từ remote vào nhánh local; *pull request* là quy trình đề xuất, thảo luận và hợp nhất thay đổi trên Bitbucket.

## 3. Điều kiện để bắt đầu

Bạn cần:

1. Một tài khoản Atlassian đã đăng nhập vào [Bitbucket Cloud](https://bitbucket.org/), có quyền xem repository. Để push vào repository nhóm, thông thường bạn còn cần quyền ghi vào nhánh thích hợp.
2. Repository thực hành đã tồn tại trong workspace và có nhánh mặc định, ví dụ `main`. Nếu tổ chức dùng `master` hoặc tên khác, **thay `main` trong toàn bộ ví dụ bằng tên nhánh thực tế**.
3. Git CLI đã cài đặt và có thể gọi từ Terminal, Git Bash hoặc PowerShell. Kiểm tra:

   ```bash
   git --version
   ```

4. Cách xác thực Git với Bitbucket đã được cấu hình phù hợp:
   - **SSH:** máy có SSH key và public key đã được thêm vào tài khoản Bitbucket; lấy địa chỉ SSH từ nút **Clone**.
   - **HTTPS:** dùng Git Credential Manager khi khả dụng hoặc API token có phạm vi quyền phù hợp theo chính sách tổ chức. Không dùng mật khẩu đăng nhập website Atlassian như một giải pháp chung cho Git CLI.

Đối với **API token** khi dùng Git qua HTTPS, các scope thường cần là `read:repository:bitbucket` cho clone và thêm `write:repository:bitbucket` cho push. Không nhúng token vào URL được lưu trong lịch sử shell hoặc file cấu hình remote. Nếu chỉ có quyền đọc hoặc repo bật hạn chế nhánh, hãy nhờ quản trị viên cấp quyền phù hợp hoặc thực hành trên repo/fork được phép sử dụng.

Các lệnh trong bài sử dụng **ví dụ giả định**:

| Thành phần | Giá trị ví dụ | Khi thực hành |
| --- | --- | --- |
| Workspace ID | `company-demo` | Dùng workspace được cấp quyền. |
| Repository slug | `team-handbook` | Dùng tên repo hiện trên Bitbucket. |
| Nhánh mặc định | `main` | Xác minh trong repo của bạn. |
| Nhánh thay đổi | `docs/first-change` | Đổi thành tên nhánh riêng, duy nhất. |
| File cần chỉnh | `docs/quick-start.md` | Dùng file thực hành hoặc thay đổi được nhóm cho phép. |

Không cần có quyền quản trị workspace để làm bài, nhưng bạn phải được phép push và mở PR theo chính sách repo. Nếu thực hành trên repository chung, hãy chọn thay đổi nhỏ đã được thống nhất.

## 4. Bước 1 — Clone repository từ Bitbucket Cloud

1. Trong Bitbucket, vào đúng **workspace → repository** muốn làm việc.
2. Ở trang repo, chọn **Clone**, sau đó chọn **SSH** hoặc **HTTPS** phù hợp với cách bạn đã cấu hình.
3. Sao chép **nguyên lệnh clone do Bitbucket hiển thị**. Ví dụ dạng SSH:

   ```bash
   git clone git@bitbucket.org:company-demo/team-handbook.git
   ```

   Nếu dùng HTTPS, cấu trúc thường là:

   ```bash
   git clone https://bitbucket.org/company-demo/team-handbook.git
   ```

4. Mở terminal ở nơi bạn muốn lưu dự án, chạy lệnh clone thực tế và chuyển vào thư mục repo:

   ```bash
   cd team-handbook
   git status
   git remote -v
   git branch -a
   ```

Kết quả mong đợi: `git status` báo thư mục làm việc sạch (*working tree clean*); `git remote -v` cho biết `origin` trỏ tới Bitbucket; `git branch -a` cho biết các nhánh local và remote có thể xem.

**Vì sao nên lấy URL từ nút Clone?** Địa chỉ thực tế có thể chứa username, workspace ID và slug repo khác nhau. Tự gõ nhầm URL có thể dẫn đến clone nhầm repository hoặc lỗi *repository not found*.

> **Cẩn trọng:** Địa chỉ HTTPS có chứa token, nếu được đưa trực tiếp vào câu lệnh, có thể bị lưu trong lịch sử terminal hoặc cấu hình `remote`. Với người mới, nên ưu tiên SSH đã thiết lập đúng hoặc trình quản lý thông tin xác thực được công ty chấp thuận.

## 5. Bước 2 — Xác nhận nhánh gốc và tạo nhánh riêng

Trước khi thay đổi, kiểm tra bạn đang đứng trên nhánh nào:

```bash
git branch --show-current
git status
```

Giả sử nhánh mặc định là `main`, trước tiên đồng bộ nhánh local với remote:

```bash
git switch main
git pull --ff-only origin main
```

Lệnh `--ff-only` chỉ cập nhật khi có thể tiến thẳng lịch sử mà không tự tạo merge commit mới. Trong repo mới clone, đây là cách dễ kiểm soát việc lấy thay đổi gần nhất. Nếu nhánh mặc định khác `main`, dùng đúng tên nhánh đó.

Sau đó tạo và chuyển sang nhánh mới:

```bash
git switch -c docs/first-change
git branch --show-current
```

Kết quả mong đợi là `docs/first-change`. Nếu Git quá cũ và không hỗ trợ `git switch`, có thể sử dụng `git checkout -b docs/first-change`.

**Vì sao dùng nhánh riêng?** Nhánh mặc định thường là nơi tích hợp thay đổi của nhiều thành viên. Tạo nhánh cá nhân giúp bạn làm việc độc lập, xin review và tuân thủ các quy tắc bảo vệ nhánh, tránh push trực tiếp vào `main`.

Quy ước tên nhánh có thể tùy nhóm: `feature/short-description`, `fix/issue-id`, `docs/first-change`. Nếu nhóm liên kết Bitbucket với Jira, tên nhánh/commit có thể cần mã issue theo quy định dự án.

## 6. Bước 3 — Chỉnh sửa, kiểm tra và commit

### 6.1. Thực hiện thay đổi nhỏ, dễ review

Ví dụ, bạn được giao bổ sung hướng dẫn khởi động cho một dự án thử nghiệm:

- Mở `docs/quick-start.md` trong trình soạn thảo. Nếu file chưa tồn tại, tạo thư mục `docs` và file mới **chỉ khi đó là yêu cầu thực hành được cho phép**.
- Thêm một đoạn hướng dẫn ngắn, chẳng hạn điều kiện chuẩn bị và lệnh chạy ứng dụng theo dự án.
- Lưu file và quay lại terminal.

Không đưa mật khẩu, SSH private key, API token, file `.env`, dữ liệu khách hàng hoặc thông tin bí mật khác vào Git. Đảm bảo thay đổi phù hợp với quy định của repository.

### 6.2. Xem thay đổi trước khi stage

```bash
git status
git diff
git diff --check
```

- `git status` chỉ ra file đã sửa, file mới và các file chưa được stage.
- `git diff` hiển thị thay đổi **chưa stage** của các file đã được Git theo dõi; với file mới chưa theo dõi (*untracked*), lệnh này chưa hiển thị nội dung.
- `git diff --check` giúp phát hiện một số lỗi định dạng khoảng trắng.

Nếu đây là dự án phần mềm, chạy bộ kiểm tra tương ứng với thay đổi, ví dụ unit test, lint hoặc build **theo hướng dẫn chính thức của chính dự án**. Không mặc định rằng mọi repository đều sử dụng cùng một công cụ build.

### 6.3. Stage đúng file và tạo commit

```bash
git add docs/quick-start.md
git diff --cached
git status
git commit -m "docs: add first quick-start guide"
```

Ở bước `git diff --cached`, bạn cần thấy chính xác nội dung dự định đưa vào commit. Chỉ dùng `git add .` khi đã rà soát toàn bộ file thay đổi và chắc chắn không có file ngoài phạm vi.

Nếu Git yêu cầu thông tin tác giả, đặt tên và email cho Git theo danh tính công việc:

```bash
git config user.name "Nguyen Van An"
git config user.email "an@example.com"
```

Hai lệnh trên đặt cấu hình **cho repository hiện tại** (không có `--global`). Thay giá trị ví dụ bằng thông tin được nhóm chấp thuận. Tên/email tác giả Git khác với tên hiển thị trong hồ sơ Atlassian; cấu hình Git đúng giúp truy vết thay đổi. Sau đó chạy lại lệnh commit.

### 6.4. Kiểm tra commit đã được tạo

```bash
git status
git log -1 --oneline
```

Nếu không còn thay đổi chưa commit, `git status` sẽ thông báo working tree clean. `git log -1 --oneline` hiển thị mã commit rút gọn và thông điệp vừa đặt.

**Thực hành tốt:** Mỗi commit nên thể hiện một thay đổi có chủ đích. Ví dụ tài liệu chỉ nên chứa nội dung hướng dẫn; không trộn thêm thay đổi cấu hình bảo mật hoặc tính năng khác vào cùng commit khi không cần thiết.

## 7. Bước 4 — Push nhánh lên Bitbucket

Lần đầu đưa nhánh mới lên remote:

```bash
git push -u origin docs/first-change
```

`origin` là remote của repo đã clone. Tùy chọn `-u` thiết lập quan hệ theo dõi giữa nhánh local `docs/first-change` và nhánh trên remote. Với các commit tiếp theo của cùng nhánh, bạn thường có thể chạy đơn giản:

```bash
git push
```

Mở Bitbucket, vào danh sách **Branches** hoặc trang nguồn của repository và xác nhận nhánh `docs/first-change` đã xuất hiện.

Nếu bị từ chối push, đọc kỹ thông báo: tài khoản có thể thiếu quyền ghi, thiếu xác thực Git, hoặc nhánh bị hạn chế. Không nên cố push lên `main` hay dùng `--force` để vượt qua lỗi. Khi có hạn chế do tổ chức đặt ra, yêu cầu chủ repo hỗ trợ.

## 8. Bước 5 — Tạo pull request từ nhánh thay đổi

Từ trang repository trên Bitbucket Cloud:

1. Chọn **Create → Pull request** (hoặc mở khu vực **Pull requests** rồi chọn tạo mới theo giao diện hiện có).
2. Kiểm tra hai đầu của PR thật kỹ:

   | Trường | Giá trị minh họa | Vai trò |
   | --- | --- | --- |
   | **Source** | `docs/first-change` | Nhánh chứa commit bạn đã push. |
   | **Destination** | `main` | Nhánh cần nhận thay đổi. |
   | **Title** | `docs: add first quick-start guide` | Tóm tắt kết quả mong muốn. |
   | **Reviewers** | Thành viên được phân công | Người đọc diff, góp ý và phê duyệt theo quyền của repo. |

3. Viết mô tả giúp reviewer hiểu **lý do thay đổi**, **nội dung thay đổi**, **cách bạn kiểm tra** và **điểm cần chú ý**.
4. Xem các tab **Diff** và **Commits** để kiểm tra không có file nhạy cảm, thay đổi ngoài phạm vi hoặc commit không mong muốn.
5. Chọn **Create pull request**.

Ví dụ nội dung mô tả PR:

```markdown
## Mục đích
Bổ sung hướng dẫn khởi động nhanh cho người mới tham gia dự án.

## Thay đổi
- Thêm phần yêu cầu chuẩn bị trong docs/quick-start.md.
- Bổ sung các bước mở và chạy ứng dụng mẫu.

## Kiểm tra
- Đọc lại tài liệu và kiểm tra liên kết.
- git diff --check: không phát hiện lỗi khoảng trắng.

## Lưu ý
Chỉ thay đổi tài liệu, không sửa mã nguồn hoặc cấu hình triển khai.
```

**Phân biệt:** PR chưa phải merge. Việc tạo PR chỉ mở đề xuất cho thành viên cùng kiểm tra. Commit và branch nguồn vẫn tồn tại riêng cho đến khi có hành động hợp nhất.

## 9. Bước 6 — Review, kiểm tra tự động và cập nhật PR

### 9.1. Đọc review và sửa phản hồi

Reviewer có thể:

- Đọc diff và lịch sử commit, đặt câu hỏi ở cấp PR, file hoặc dòng mã.
- Gửi comment hoặc task cần xử lý.
- Chọn **Approve** khi nội dung đáp ứng tiêu chí review và các quy định của nhóm.

Khi reviewer yêu cầu chỉnh sửa, **tiếp tục làm trên chính nhánh đang mở PR**:

```bash
git switch docs/first-change
# Sửa file theo phản hồi bằng trình soạn thảo
git diff
git add docs/quick-start.md
git commit -m "docs: clarify setup steps after review"
git push
```

Bitbucket sẽ cập nhật diff/commits của PR theo nhánh nguồn được push. Trả lời các comment quan trọng, đánh dấu task hoàn thành theo quyền được cấp và đề nghị reviewer xem lại. Chính sách repo có thể yêu cầu phê duyệt lại sau khi có commit mới.

### 9.2. Kiểm tra merge checks và Bitbucket Pipelines

Trước khi merge, kiểm tra các tín hiệu ở trang PR:

| Tín hiệu | Ý nghĩa | Việc nên làm |
| --- | --- | --- |
| **Approvals** | Reviewers đã phê duyệt đến mức yêu cầu hay chưa. | Chờ đúng số lượng phê duyệt nếu có quy tắc bắt buộc. |
| **Unresolved tasks** | Có vấn đề được reviewer đánh dấu cần giải quyết. | Xử lý và trao đổi, không bỏ qua task. |
| **Build / Pipelines status** | Nếu repo có CI/CD, pipeline có thể kiểm thử, lint hoặc build commit/PR. | Mở log của bước thất bại, sửa nguyên nhân và push lại. |
| **Merge checks / branch restrictions** | Quy định nhóm áp dụng cho nhánh đích, ví dụ yêu cầu review hoặc build thành công. | Thực hiện yêu cầu; không yêu cầu tắt bảo vệ để nhanh chóng merge. |
| **Conflicts / branch behind** | Nhánh nguồn có thể xung đột hoặc chưa cập nhật thay đổi mới của nhánh đích. | Đồng bộ và giải quyết xung đột trước khi merge. |

Không phải repository nào cũng bật Pipelines hoặc yêu cầu cùng một số lượng approvals. Điều kiện thực tế phụ thuộc cấu hình workspace/repository, quyền của tài khoản và chính sách nhóm. Webhook hoặc runner có thể tham gia tự động hóa, nhưng **không cần tự tạo** chúng để thực hiện vòng thay đổi đầu tiên.

### 9.3. Khi nhánh `main` đã thay đổi trong lúc bạn làm việc

Ví dụ người khác vừa merge thay đổi vào `main`. Trước khi xử lý, bảo đảm đã commit hoặc cất giữ công việc chưa lưu. Một cách dễ hiểu cho người mới là tích hợp nhánh đích vào nhánh đang làm:

```bash
git switch docs/first-change
git fetch origin
git merge origin/main
```

Nếu không có xung đột, Git sẽ cập nhật lịch sử nhánh local. Kiểm tra lại thay đổi/test, rồi:

```bash
git push
```

Nếu xuất hiện **merge conflict**:

1. Chạy `git status` để xem các file xung đột.
2. Mở từng file, xem các khối `<<<<<<<`, `=======`, `>>>>>>>` để chọn nội dung đúng hoặc kết hợp hợp lý.
3. Xóa các marker xung đột, lưu file và chạy kiểm tra phù hợp.
4. Chạy `git add <duong-dan-file-da-giai-quyet>`, rồi `git commit` để kết thúc merge nếu Git yêu cầu.
5. Chạy `git push` và xem lại PR.

Nếu muốn hủy lần merge đang xử lý trước khi hoàn tất, có thể dùng `git merge --abort`, với điều kiện hiểu tác động đối với trạng thái hiện tại. Không tự sử dụng `git push --force` trên nhánh chia sẻ chỉ để xử lý conflict.

> Nhiều nhóm dùng **rebase** hoặc chức năng **Sync** của Bitbucket thay vì merge nhánh đích vào nhánh nguồn. Với bài đầu tiên, hãy ưu tiên quy trình mà nhóm quy định. Rebase có thể viết lại commit và cần thận trọng đặc biệt khi nhánh đã được người khác sử dụng.

## 10. Bước 7 — Merge pull request

Chỉ tiến hành merge khi:

- Diff chính xác và không chứa thông tin bí mật.
- Các phản hồi cần thiết đã được giải quyết.
- Đã đạt yêu cầu review, kiểm thử và **merge checks** của repo.
- Người thực hiện có quyền merge theo chính sách của nhóm.

Trên PR, người được phép chọn **Merge**, xem lại **destination branch** và tùy chọn merge, rồi xác nhận. Bitbucket có thể cho phép nhiều chiến lược merge, tùy cấu hình:

| Phương án | Cách thay đổi xuất hiện trong lịch sử | Khi cân nhắc |
| --- | --- | --- |
| **Merge commit** | Giữ các commit của nhánh nguồn và có thể thêm merge commit. | Muốn giữ ngữ cảnh nhánh và lịch sử review. |
| **Squash** | Gộp thay đổi của PR thành một commit trên nhánh đích. | Muốn lịch sử nhánh đích gọn khi PR có nhiều commit nhỏ. |
| **Fast-forward** | Di chuyển con trỏ nhánh khi lịch sử cho phép, thường không sinh merge commit. | Khi chính sách dự án cho phép và đồ thị commit tương thích. |

Nếu dự án quy định chiến lược cụ thể, hãy làm đúng quy định. Không tự chọn squash chỉ vì giao diện có tùy chọn, vì cách này ảnh hưởng đến lịch sử và mã commit dùng để truy vết.

Sau khi hoàn thành, PR thường hiển thị trạng thái **Merged**, kèm thông tin người merge và thời điểm. Bitbucket có thể có lựa chọn xóa nhánh nguồn sau khi hợp nhất; chỉ sử dụng khi chắc chắn nhánh đó không còn phục vụ công việc khác.

**Không thấy nút Merge hoặc bị chặn?** Có thể thiếu quyền, chưa đủ approvals, build chưa đạt, có task chưa giải quyết, xung đột hoặc quy tắc nhánh đích đang ngăn merge. Đọc thông báo cụ thể trên PR và trao đổi với người phụ trách; không mặc định đó là lỗi giao diện.

## 11. Bước 8 — Đồng bộ local và xác nhận kết quả

Sau khi PR đã được merge vào `main`, trở về nhánh gốc và lấy trạng thái mới nhất:

```bash
git switch main
git pull --ff-only origin main
git status
git log -5 --oneline
```

Kiểm tra nội dung của `docs/quick-start.md` trên nhánh `main` đã có thay đổi. Có thể mở tab **Source/Commits** trên Bitbucket để đối chiếu. Nếu PR được merge bằng squash, commit trên `main` có thể có mã khác commit trên feature branch; nên xác minh **nội dung và trạng thái PR**, không chỉ tìm đúng mã commit cũ.

Khi nhánh feature không còn cần thiết, có thể cân nhắc xóa nhánh theo quy trình dọn dẹp của nhóm. Lệnh `git branch -d docs/first-change` chỉ xóa nhánh local nếu Git đánh giá việc xóa an toàn; với PR squash, Git có thể không coi các commit cũ là đã merge và từ chối lệnh này. Không dùng `-D` nếu chưa xác nhận chắc chắn mọi thay đổi cần thiết đã có trên nhánh đích.

**Trạng thái cuối của một vòng thay đổi thành công:**

```text
Repository Bitbucket (origin)
  main  ──────────────────────●  (đã có thay đổi được duyệt)
             ↑                │
     PR từ docs/first-change  │
             └── reviewed ────┘

Máy cá nhân
  main  ── git pull --ff-only ──> cập nhật cùng nội dung nhánh đích
```

## 12. Sự cố thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `Repository not found` khi clone | URL sai, chưa được mời vào repo riêng tư, hoặc dùng sai tài khoản. | Lấy URL từ nút **Clone**, kiểm tra quyền repo và tài khoản xác thực. |
| `Permission denied (publickey)` | SSH key chưa được nạp hoặc chưa được thêm vào Bitbucket. | Kiểm tra cấu hình SSH và public key liên kết với đúng tài khoản. |
| `Authentication failed` khi dùng HTTPS | Phương thức xác thực chưa phù hợp, token sai/hết hạn/thiếu scope. | Dùng Git Credential Manager hoặc API token scoped đúng cách; không nhập mật khẩu web thay cho token nếu không được hỗ trợ. |
| `nothing to commit, working tree clean` | Không có thay đổi mới hoặc các thay đổi đã được commit. | Kiểm tra `git status`, vị trí repo và nội dung file vừa sửa. |
| `src refspec ... does not match any` | Tên branch push không tồn tại local hoặc nhánh chưa có commit cần thiết. | Kiểm tra `git branch --show-current`, `git log -1` và tên nhánh trong lệnh push. |
| `non-fast-forward` khi push | Nhánh remote có commit mới bạn chưa có. | `git fetch`, xem lịch sử và đồng bộ theo quy trình nhóm; tránh force push. |
| PR hiển thị sai file hoặc quá nhiều commit | Chọn sai source/destination, tạo nhánh từ cơ sở cũ hoặc stage file ngoài phạm vi. | Kiểm tra tab **Diff/Commits**, sửa nhánh cục bộ phù hợp trước khi yêu cầu review. |
| PR không thể merge | Chưa đủ review, task chưa xong, pipeline lỗi, branch restriction hoặc conflict. | Xem lý do chặn ngay trong PR và xử lý đúng điều kiện. |
| Merge xong nhưng local chưa thấy thay đổi | Nhánh `main` local chưa cập nhật hoặc đang đứng trên nhánh khác. | `git switch main`, `git pull --ff-only origin main`; xác minh nội dung file. |

## 13. Bài thực hành có thể tự kiểm chứng

**Bối cảnh:** Nhóm quản lý tài liệu bắt đầu dự án có repo `team-handbook`. Bạn được giao thêm một hướng dẫn ngắn cho thành viên mới và phải gửi PR để một đồng nghiệp kiểm tra trước khi đưa vào nhánh mặc định.

**Nhiệm vụ:**

1. Clone đúng repo được cấp quyền, xác nhận `origin` và nhánh mặc định.
2. Tạo branch cá nhân, ví dụ `docs/<ten-viet-tat>-first-change`, từ nhánh mặc định đã cập nhật.
3. Tạo/sửa một file Markdown theo yêu cầu của nhóm, khoảng 5–15 dòng hướng dẫn có ý nghĩa.
4. Kiểm tra diff, chạy kiểm tra liên quan, stage đúng file và tạo commit có thông điệp rõ ràng.
5. Push branch lên Bitbucket. Mở PR vào nhánh mặc định với tiêu đề, mô tả, mục kiểm tra và reviewer phù hợp.
6. Nhờ reviewer nhận xét; nếu có góp ý, sửa trên cùng nhánh và push thêm commit.
7. Khi đáp ứng mọi điều kiện của repo, người có quyền merge sẽ hợp nhất PR.
8. Kéo nhánh đích mới nhất về local và xác nhận nội dung thay đổi đã có.

**Mẫu ghi nhận kết quả (không chứa bí mật):**

```text
Workspace / Repository: ...
Nhánh đích: ...
Nhánh thay đổi: ...
File đã sửa: ...
Commit message: ...
Đã kiểm tra diff/test: ...
Link pull request: ...
Trạng thái review / build: ...
Trạng thái PR cuối: ...
Đã đồng bộ nhánh đích local: Có/Chưa
```

### Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| Tính độc lập | Thay đổi được thực hiện trên nhánh riêng, không push trực tiếp lên nhánh mặc định. |
| Tính chính xác | PR có source/destination đúng và chỉ bao gồm thay đổi được giao. |
| Khả năng review | Commit và mô tả PR rõ ràng; đã xem diff và phản hồi review hợp lý. |
| Chất lượng | Hoàn thành các kiểm tra và merge checks bắt buộc của repo, nếu có. |
| Kết thúc vòng | PR được merge theo đúng quyền, thay đổi xuất hiện trên nhánh đích và local đã đồng bộ. |

Nếu bạn chỉ có quyền đọc repository hoặc chưa có reviewer/ quyền merge, có thể hoàn thành các bước cục bộ trên một repository thực hành được cấp phép và **ghi rõ bước bị chặn cùng lý do**. Không tự thay đổi phân quyền workspace hoặc tắt merge checks để đạt trạng thái Merged.

## 14. Ghi nhớ

- **Clone** tạo bản sao Git tại máy; **branch** tách công việc cá nhân; **commit** ghi lịch sử; **push** đưa nhánh lên Bitbucket.
- **Pull request** là nơi đưa thay đổi vào quy trình cộng tác với review, thảo luận và kiểm tra trước khi merge.
- **Source** phải là nhánh chứa thay đổi, **destination** là nhánh muốn nhận thay đổi; hãy kiểm tra cả hai trước khi tạo PR.
- **Merge checks, Pipelines, quyền truy cập và branch restrictions** giúp bảo vệ nhánh tích hợp; mỗi repository có thể cấu hình khác nhau.
- Sau khi merge, **cập nhật nhánh đích ở local** và kiểm tra nội dung đã xuất hiện để kết thúc một vòng thay đổi đầy đủ.

## Tài liệu tham khảo chính thức

- [Atlassian — Clone a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/)
- [Atlassian — Clone and make a change on a new branch](https://support.atlassian.com/bitbucket-cloud/docs/clone-and-make-a-change-on-a-new-branch/)
- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Atlassian — Review a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/)
- [Atlassian — Merge a pull request in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request-in-bitbucket-cloud/)
- [Atlassian — Using API tokens with Git commands](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/)
- [Atlassian — Change the remote URL to your repository](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/)
