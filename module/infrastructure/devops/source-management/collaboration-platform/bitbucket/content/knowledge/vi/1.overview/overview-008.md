# Kiến thức Git cần có và trình tự học Bitbucket

## 1. Mục tiêu và phạm vi

Bitbucket là nền tảng cộng tác phát triển phần mềm dựa trên Git. Muốn làm việc hiệu quả với Bitbucket, người học cần hiểu trước cách Git ghi nhận thay đổi, tạo nhánh và đồng bộ mã nguồn. Sau đó mới học cách tổ chức nhóm trong workspace, phân quyền repository, tạo pull request (PR), review mã nguồn và tự động hóa kiểm tra/phát hành.

Bài học này thuộc học phần **`COLLABORATION_BITBUCKET`**, với mục tiêu học tổ chức cộng tác trên Bitbucket qua **workspace, Git repository, quyền truy cập, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật**. Ví dụ và thuật ngữ giao diện trong bài chủ yếu theo **Bitbucket Cloud**; Bitbucket Data Center có thể khác về tính năng, giao diện và cách vận hành.

Sau bài học, người học có thể:

1. Giải thích Git xử lý lịch sử phiên bản ra sao và Bitbucket bổ sung những khả năng cộng tác nào.
2. Dùng các lệnh Git cốt lõi để hoàn thành vòng đời một thay đổi: sửa → kiểm tra → commit → push → PR → review → merge.
3. Xác định trình tự học Bitbucket hợp lý, biết kỹ năng Git nào là điều kiện tiên quyết cho từng tính năng.
4. Phân biệt quyền truy cập, giới hạn nhánh, kiểm tra trước merge và kiểm tra tự động bằng Pipelines.
5. Tự đánh giá khả năng tham gia quy trình phát triển nhóm an toàn, có thể kiểm chứng.

## 2. Phân biệt Git với Bitbucket

**Git** là hệ thống quản lý phiên bản phân tán: máy của mỗi lập trình viên có thể giữ một bản sao repository cùng lịch sử commit. **Bitbucket** là dịch vụ lưu trữ Git repository và cung cấp công cụ quản lý truy cập, pull request, review, tích hợp CI/CD và kết nối hệ thống khác. Người học vẫn có thể sử dụng Git khi không có Bitbucket; ngược lại, thao tác trên Bitbucket sẽ khó hiểu nếu không nắm cách Git hoạt động.

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| Git | Theo dõi phiên bản, lịch sử commit, branch và thao tác đồng bộ | `git add`, `git commit`, `git fetch`, `git push` |
| Bitbucket repository | Nơi lưu trữ repository Git trên máy chủ, hỗ trợ thành viên cùng truy cập | Repository `service-api` của nhóm |
| Workspace / project | Tổ chức nhiều thành viên và repository theo phạm vi quản trị | Workspace của công ty, project của nhóm backend |
| Pull request và code review | Đề nghị đưa thay đổi từ một nhánh vào nhánh đích và thảo luận trước khi merge | PR từ `feature/add-healthcheck` vào `main` |
| Branch restrictions / merge checks | Quy định ai được ghi/merge và những điều kiện cần xem xét hoặc đáp ứng | Nhánh `main` hạn chế push trực tiếp; PR có build thành công |
| Bitbucket Pipelines | Tự động build, test, đóng gói hoặc triển khai từ cấu hình trong repository | Chạy unit test khi mở/cập nhật PR |
| Runner | Máy/môi trường thực thi các bước của Pipeline, có thể là hạ tầng do nhóm tự quản | Self-hosted runner trong mạng nội bộ |
| Webhook | Gửi thông báo sự kiện từ Bitbucket đến hệ thống khác qua HTTP | Báo cho hệ thống chat khi PR được merge |

Một luồng cộng tác thường có dạng:

```mermaid
flowchart LR
    A["Máy cá nhân<br/>working tree + Git"] -->|"commit, push"| B["Nhánh feature<br/>trên Bitbucket"]
    B -->|"mở pull request"| C["Review + build status<br/>+ merge checks"]
    C -->|"được phép merge"| D["Nhánh chính<br/>main"]
    D -->|"push/merge event"| E["Pipelines hoặc webhook"]
```

Sơ đồ mô tả quy trình thường gặp, **không có nghĩa mọi PR tự động chạy Pipeline hoặc mọi điều kiện merge đều được cưỡng chế**. Các tính năng đó phụ thuộc cấu hình repository và gói Bitbucket.

## 3. Kiến thức Git bắt buộc trước khi học Bitbucket

### 3.1. Repository, commit và ba vùng làm việc

Một **repository (repo)** chứa các tệp dự án và lịch sử phiên bản do Git quản lý. **Commit** là một điểm ghi nhận trạng thái của các tệp đã được đưa vào vùng chuẩn bị; commit có mã định danh, tác giả, thời điểm, thông điệp và liên kết đến commit cha. Git không tự tạo commit khi bạn lưu tệp trong trình soạn thảo.

| Vùng | Chức năng | Lệnh quan sát hoặc thao tác |
| --- | --- | --- |
| Working tree | Tệp đang mở và chỉnh sửa trên máy | `git status`, `git diff` |
| Staging area (index) | Tập thay đổi đã chọn để đưa vào commit tiếp theo | `git add <tệp>`, `git diff --cached` |
| Local repository | Lịch sử commit lưu trên máy | `git commit`, `git log` |

Ghi nhớ chu trình **sửa tệp → `git diff` → `git add` → `git diff --cached` → `git commit`**. `git add` chỉ chọn nội dung cho commit; `git commit` chỉ cập nhật lịch sử **cục bộ**. Cần `git push` mới gửi commit lên remote khi có quyền.

**Ví dụ:** Bạn chỉnh hai tệp `README.md` và `config.local` nhưng chỉ muốn chia sẻ tài liệu. Dùng `git add README.md` để chuẩn bị đúng tệp; kiểm tra `git diff --cached` trước khi commit. Không nên dùng `git add .` theo thói quen khi chưa xem `git status`, vì có thể thêm nhầm khóa, dữ liệu hoặc tệp tạm. `.gitignore` giúp bỏ qua các tệp chưa được theo dõi; nó **không tự xóa** một tệp đã được Git theo dõi khỏi lịch sử.

### 3.2. Branch, HEAD, merge và rebase

**Branch** là một tên tham chiếu đến commit mới nhất trên một hướng phát triển, chẳng hạn `main` hoặc `feature/add-healthcheck`. **HEAD** cho biết vị trí hiện tại mà bạn đang làm việc. Tạo branch giúp một tính năng được phát triển và review riêng, không cần sửa trực tiếp nhánh chính.

Các thao tác cần biết:

```bash
git branch                         # Xem danh sách nhánh cục bộ
git switch main                    # Chuyển sang nhánh main (nếu tồn tại)
git switch -c feature/add-docs     # Tạo và chuyển sang nhánh mới
git log --oneline --graph --decorate --all -n 12
```

**Merge** tích hợp hai hướng phát triển; tùy lịch sử, Git có thể fast-forward hoặc tạo merge commit. **Rebase** áp lại commit của một nhánh trên một nền mới và làm thay đổi mã định danh của các commit được áp lại. Người mới cần làm chắc `merge` và cách xử lý conflict trước; chỉ dùng `rebase` khi đã hiểu việc viết lại lịch sử và đã thống nhất quy ước nhóm. Không tự ý rebase/force-push nhánh đang được nhiều người cùng sử dụng.

**Merge conflict** xuất hiện khi Git không thể tự quyết định cách kết hợp các thay đổi. Conflict phải được người thực hiện kiểm tra nội dung, sửa phần đánh dấu xung đột, chạy kiểm thử liên quan và hoàn tất merge; không nên chọn máy móc toàn bộ thay đổi của một phía.

### 3.3. Remote, origin, fetch, pull và push

**Remote** là một tên cấu hình trỏ đến repository ở nơi khác. Theo quy ước, `origin` thường là tên remote được tạo khi `clone`, nhưng có thể đổi tên. `origin/main` là **remote-tracking branch** lưu thông tin nhánh `main` ở remote theo lần cập nhật gần nhất, không phải một branch đang mở trực tiếp trên máy chủ.

| Lệnh | Ý nghĩa | Điểm cần nhớ |
| --- | --- | --- |
| `git clone <URL>` | Sao chép repository và thiết lập remote ban đầu | Cần URL cùng quyền truy cập phù hợp |
| `git remote -v` | Xem các remote và URL | Hữu ích khi push sai repository |
| `git fetch origin` | Tải commit/tham chiếu mới từ remote | Không tự sửa working tree đang làm việc |
| `git pull` | Fetch rồi tích hợp thay đổi vào nhánh hiện tại | Cách tích hợp phụ thuộc tùy chọn/cấu hình merge hoặc rebase |
| `git pull --ff-only origin main` | Cập nhật nhánh hiện tại nếu có thể fast-forward | Dừng nếu hai lịch sử đã phân kỳ, tránh merge ngoài ý muốn |
| `git push -u origin <branch>` | Đẩy nhánh lên remote, đặt upstream | Không thay thế được việc mở và review PR |

Hai tình huống thường nhầm lẫn:

- **`commit` thành công nhưng chưa thấy trên Bitbucket:** kiểm tra nhánh rồi `push`; commit chỉ nằm trên máy cho đến khi được gửi đi.
- **Nhìn thấy commit mới ở Bitbucket nhưng máy vẫn cũ:** chạy `fetch` để cập nhật thông tin remote, sau đó tích hợp thay đổi đúng nhánh bằng `pull` hoặc `merge` tùy quy trình.

### 3.4. Lịch sử, chênh lệch và khả năng truy vết

Cần thành thạo `git status`, `git diff`, `git show` và `git log` để trả lời ba câu: *Tệp nào đã thay đổi? Thay đổi gì? Commit nào đã đưa thay đổi đó vào dự án?* Nên viết commit nhỏ, cùng một mục đích, thông điệp nói rõ hành động, ví dụ `docs: explain local setup` hoặc `fix: handle missing token`.

Các lệnh có khả năng hủy hoặc viết lại lịch sử, như `git reset --hard` và `git push --force`, cần được học riêng và dùng có kiểm soát. Chúng không cần thiết cho quy trình PR căn bản.

## 4. Mô hình tổ chức và cộng tác của Bitbucket

Trong Bitbucket Cloud, cách hiểu thực dụng là:

```text
Workspace (không gian cộng tác của tổ chức)
└── Project (nhóm các repository theo sản phẩm/đội)
    └── Repository (mã nguồn Git + cài đặt repository)
        ├── Branches (main, feature/*, release/*, ...)
        ├── Pull requests / code reviews
        ├── Branch restrictions / merge checks
        └── Pipelines / webhooks / integrations
```

Các đối tượng có nhiệm vụ khác nhau:

- **Workspace/project:** tổ chức đội nhóm và phạm vi quản trị. Project giúp phân nhóm repository nhưng không thay thế repository Git.
- **Repository permission:** xác định ai có quyền xem, ghi hoặc quản trị repository. Quyền cụ thể phải kiểm tra theo vai trò và cấu hình thực tế.
- **Branch restrictions:** đặt giới hạn đối với branch hoặc mẫu tên branch, ví dụ hạn chế push trực tiếp vào `main` và giới hạn người được merge PR.
- **Pull request:** đề xuất tích hợp một nhánh nguồn vào nhánh đích. PR tập hợp chênh lệch mã, thảo luận, reviewer, build status và kết quả merge.
- **Merge checks:** đặt điều kiện như số lượt phê duyệt, task review còn mở hoặc build thành công. **Ở Bitbucket Cloud, chế độ cảnh báo và khả năng chặn merge khác nhau theo gói/cấu hình; việc cưỡng chế những kiểm tra chưa đạt là tính năng Premium.** Không được suy đoán rằng PR tự bị khóa chỉ vì giao diện hiển thị một cảnh báo.

**Ví dụ quyền hợp lý cho nhóm nhỏ:** thành viên có quyền tạo và push branch tính năng; nhánh `main` hạn chế push trực tiếp; một số người có quyền merge sau review; tự động kiểm thử khi PR được cập nhật. Cần kiểm tra cả branch restrictions lẫn trạng thái *enforce* merge checks để biết quy trình có thật sự được áp dụng.

## 5. Trình tự học Bitbucket theo quan hệ phụ thuộc

Không nên bắt đầu bằng việc cấu hình Pipeline hoặc quyền quản trị trước khi hiểu commit và branch. Một lộ trình theo thứ tự sau giúp từng bước đều có kết quả kiểm chứng được:

| Chặng | Kiến thức trọng tâm | Bài thực hành / tiêu chí đạt |
| --- | --- | --- |
| **0. Chuẩn bị** | Cài Git, cấu hình tên/email commit; biết phương thức xác thực Git qua HTTPS hoặc SSH; được cấp quyền repository | `git --version` chạy được, clone repo thử nghiệm thành công |
| **1. Git cục bộ** | Working tree, staging, commit, status, diff, log, .gitignore | Tạo hai commit nhỏ; giải thích chính xác tệp nào được staged |
| **2. Đồng bộ remote** | Clone, origin, fetch, pull, push, upstream; phân biệt local/remote branch | Push nhánh mới, fetch thay đổi từ một máy/người khác |
| **3. Branch và tích hợp** | Feature branch, merge, lịch sử phân kỳ, xử lý conflict; giới thiệu rebase | Giải quyết một conflict thử nghiệm và kiểm tra lại nội dung |
| **4. Tổ chức Bitbucket** | Workspace, project, repository; quyền xem/ghi/quản trị, lựa chọn branch mặc định | Xác định đúng chỗ tạo repo và ai được phép push |
| **5. Cộng tác qua PR** | Branch → PR → reviewer → comment/task → cập nhật → approve → merge | Mở một PR có mô tả và nhận ít nhất một lượt review |
| **6. Bảo vệ nhánh** | Branch restrictions, merge checks, merge strategy, default reviewers | Thiết lập quy định cho `main` và thử trạng thái PR đạt/chưa đạt check |
| **7. CI/CD với Pipelines** | YAML cấu hình, trigger, step, build logs, biến môi trường và secrets | Tự động chạy một bài test khi PR thay đổi |
| **8. Tích hợp và vận hành** | Webhook, self-hosted runner, nguyên tắc bảo vệ thông tin, xử lý pipeline lỗi | Mô tả được sự kiện kích hoạt webhook và vị trí runner chạy job |

**Thứ tự tối thiểu cho lập trình viên:** chặng 0–5 đủ để bắt đầu tham gia review hằng ngày; chặng 6–8 cần thiết khi chịu trách nhiệm quản trị chất lượng, tích hợp hệ thống hoặc phát hành. Người học vẫn nên hiểu ý nghĩa cơ bản của chặng 6–8 ngay cả khi không có quyền admin.

### Các mối liên hệ cần nhớ

- Không hiểu **commit và staging** thì khó đánh giá nội dung thực sự trong PR.
- Không hiểu **branch, remote và merge** thì khó giải quyết PR conflict hoặc tình huống nhánh bị tụt sau `main`.
- Không hiểu **quyền repository** thì khó phân biệt lỗi xác thực Git với việc thiếu quyền push/merge.
- Không hiểu **PR và build status** thì khó cấu hình merge checks phù hợp.
- Không hiểu **Pipelines** thì khó quyết định khi nào cần runner riêng và khi nào chỉ cần webhook thông báo.

## 6. Thực hành xuyên suốt: đưa một thay đổi vào `main`

Giả sử nhóm có repository tên `du-an-mau` với nhánh chính `main` và muốn bổ sung phần hướng dẫn chạy dự án trong `README.md`. URL, tên workspace và nhánh dưới đây là **ví dụ**, cần thay bằng giá trị do người quản trị cung cấp. Ví dụ dùng Git 2.23+ vì có lệnh `git switch`.

### Bước 1 — Chuẩn bị danh tính và lấy mã nguồn

```bash
git --version
git config --global user.name "Nguyen Van A"
git config --global user.email "a@example.com"

git clone https://bitbucket.org/workspace-mau/du-an-mau.git
cd du-an-mau
git remote -v
git status
```

Tên và email ở trên chỉ là minh họa; sử dụng thông tin định danh được nhóm chấp nhận. `user.email` là thông tin gắn với commit, **không phải mật khẩu/token đăng nhập**. Với Bitbucket Cloud, hãy dùng phương thức xác thực được tổ chức cho phép (ví dụ SSH key hoặc cơ chế token tương thích khi dùng HTTPS); không chèn secret vào URL hoặc commit.

### Bước 2 — Tạo nhánh và chuẩn bị commit

```bash
git switch main
git pull --ff-only origin main
git switch -c feature/docs-onboarding

# Sửa README.md bằng trình soạn thảo trước khi chạy các lệnh sau.
git status --short
git diff -- README.md
git add README.md
git diff --cached
git commit -m "docs: add onboarding instructions"
git push -u origin feature/docs-onboarding
```

Ở bước này, hãy giải thích được vì sao đã có commit cục bộ nhưng PR chưa xuất hiện: **push** chỉ chuyển nhánh/commit lên Bitbucket; **PR là thao tác cộng tác riêng** cần tạo trên giao diện hoặc qua API.

### Bước 3 — Mở PR và thực hiện code review

1. Trên repository Bitbucket, tạo PR từ **`feature/docs-onboarding` → `main`**.
2. Đặt tiêu đề chỉ ra mục tiêu, mô tả **vấn đề**, **nội dung đã thay đổi**, **cách kiểm tra** và rủi ro nếu có. Tránh PR gồm nhiều mục đích không liên quan.
3. Thêm reviewer có hiểu biết về phần mã/tài liệu vừa sửa. Reviewer xem diff, đặt câu hỏi, đánh dấu task hoặc yêu cầu chỉnh sửa khi cần.
4. Tác giả cập nhật nội dung trên **cùng branch** bằng commit mới và push; PR thường tự cập nhật diff.
5. Khi thảo luận và kiểm thử hoàn tất, người có quyền phù hợp chọn chiến lược merge theo quy ước repository.

Mẫu mô tả PR ngắn:

```markdown
## Mục đích
Bổ sung hướng dẫn chạy dự án để thành viên mới tự thiết lập môi trường.

## Thay đổi
- Thêm bước cài đặt và lệnh kiểm tra.
- Chỉnh mô tả biến môi trường (không đưa giá trị bí mật vào tài liệu).

## Xác minh
- Đã làm theo các bước hướng dẫn trên môi trường sạch.
- Không thay đổi mã chạy production.
```

**Code review chất lượng** không chỉ là nhấn Approve. Người review nên kiểm tra tính đúng đắn, phạm vi thay đổi, khả năng kiểm thử, thông tin nhạy cảm, sự tương thích và những phản hồi còn bỏ ngỏ.

### Bước 4 — Xử lý khi branch bị xung đột với `main`

Nếu có người khác sửa cùng đoạn của `README.md` trên `main`, người thực hiện có thể đưa thay đổi mới vào feature branch bằng merge:

```bash
git switch feature/docs-onboarding
git fetch origin
git merge origin/main
```

Nếu Git báo conflict: chạy `git status` để biết tệp xung đột; mở tệp, sửa các khối có dấu `<<<<<<<`, `=======`, `>>>>>>>`; kiểm tra lại kết quả rồi tiếp tục:

```bash
git add README.md
git commit
git push
```

Hai lệnh `git add` và `git commit` cuối ở đây áp dụng **khi một merge có conflict đang chờ hoàn tất**. Nếu merge thành công ngay, Git có thể đã hoàn tất merge/commit và không cần tạo commit bổ sung. Có thể dùng `git merge --abort` để hủy lần merge đang xung đột khi chưa muốn giải quyết. Hãy chạy kiểm thử liên quan và xem lại diff sau khi xử lý.

### Bước 5 — Merge và đồng bộ lại máy cá nhân

Sau khi người có quyền merge đã tích hợp PR theo đúng chính sách:

```bash
git switch main
git pull --ff-only origin main
git log --oneline --graph --decorate -n 10
```

Xác minh thay đổi xuất hiện trên `main` và lịch sử khớp với chiến lược merge đã chọn. Khi PR dùng **squash merge**, Git có thể không nhận diện commit của feature branch là tổ tiên trực tiếp của `main` dù nội dung đã được đưa vào; vì vậy đừng xóa nhánh chỉ dựa vào giả định rằng lịch sử commit luôn giống nhau.

## 7. Sau Git và PR: học các tính năng Bitbucket theo đúng vai trò

### 7.1. Branch restrictions, merge checks và chiến lược merge

Khi đã mở và review PR thành thạo, chuyển sang bài toán bảo vệ nhánh dùng chung:

- **Branch restrictions** trả lời: *Ai được push trực tiếp? Ai được merge vào `main`?* Quy tắc có thể áp dụng cho một nhánh hoặc một mẫu tên.
- **Merge checks** trả lời: *PR có đạt điều kiện review và kiểm thử chưa?* Ví dụ: số approval, task review chưa giải quyết, trạng thái build của commit mới nhất.
- **Merge strategy** trả lời: *Lịch sử Git sau khi tích hợp sẽ trông như thế nào?* Merge commit, squash và fast-forward tạo hình dạng lịch sử khác nhau.

**Lưu ý về gói dịch vụ:** Bitbucket Cloud cho phép hiển thị/cảnh báo một số merge checks ở nhiều gói, nhưng **ngăn merge khi các check chưa đạt** đòi hỏi tính năng cưỡng chế được cung cấp trong gói phù hợp, theo tài liệu hiện hành là **Premium**. Người quản trị cần thử bằng một PR mẫu chưa đạt điều kiện, không chỉ đánh dấu một tùy chọn rồi mặc định đã an toàn.

### 7.2. Bitbucket Pipelines: tự động kiểm tra thay đổi

**CI** (Continuous Integration) thường chạy build, lint, test khi mã thay đổi. **CD** (Continuous Delivery/Deployment) tiếp tục chuẩn bị hoặc thực hiện phát hành theo quy trình được phê duyệt. Bitbucket Pipelines định nghĩa các bước trong tệp `bitbucket-pipelines.yml` ở **thư mục gốc repository**.

Ví dụ **chỉ dành cho dự án Node.js** có `package.json`, lockfile hợp lệ và script `test`:

```yaml
image: node:24

pipelines:
  pull-requests:
    '**':
      - step:
          name: Test thay doi trong PR
          script:
            - npm ci
            - npm test
```

Khi Pipelines được bật và PR phù hợp trigger, Bitbucket có thể chạy step, lưu log và thể hiện trạng thái build. Lệnh `npm ci` yêu cầu lockfile; dự án thuộc ngôn ngữ khác cần thay image/lệnh tương ứng. **Một pipeline chạy thành công không tự đồng nghĩa với việc có chính sách chặn merge**: muốn bắt buộc build xanh trước khi merge cần cấu hình merge checks và kiểm tra hiệu lực theo gói.

Các nội dung tiếp theo để học là trigger theo branch/tag, custom pipeline, biến môi trường, cache, artifact, deployment, quyền của job và cách đọc log khi thất bại. Secret phải lưu trong cơ chế quản lý biến/bí mật phù hợp; không ghi token trực tiếp vào YAML.

### 7.3. Runner và webhook: giống tên, khác nhiệm vụ

| Thành phần | Sự kiện/đầu vào | Kết quả | Khi cần học sâu |
| --- | --- | --- | --- |
| Pipeline step | Điều kiện trigger trong `bitbucket-pipelines.yml` | Chạy script build/test/deploy và trả trạng thái | Cần tự động hóa chất lượng mã |
| Self-hosted runner | Pipeline phân phối job tới runner có nhãn phù hợp | Job chạy trên hạ tầng do nhóm quản lý | Cần môi trường hoặc kết nối nội bộ đặc thù |
| Webhook | Sự kiện như push, tạo/cập nhật/merge PR | Gửi HTTP request kèm payload đến endpoint ngoài | Cần báo sự kiện cho hệ thống chat, issue tracker hoặc dịch vụ riêng |

Runner **không phải** một webhook receiver và webhook **không tự chạy các lệnh test của Pipeline**. Với runner tự quản, cần xem xét quyền truy cập mạng, cô lập tiến trình, lưu trữ secret, khả năng thực thi mã chưa tin cậy và cập nhật phiên bản runner. Với webhook, dùng HTTPS và **webhook secret**; ở phía nhận, xác minh chữ ký HMAC trên **raw request body** (header `X-Hub-Signature`) bằng phép so sánh an toàn theo thời gian trước khi xử lý sự kiện.

## 8. Bảo mật cơ bản cần học song song

1. **Phân quyền tối thiểu:** cấp đúng quyền đọc, ghi, quản trị cho từng người hoặc công cụ; định kỳ rà soát quyền khi đổi vai trò.
2. **Bảo vệ nhánh chính:** hạn chế push trực tiếp và quy định review/kiểm thử; xác minh các checks có được cưỡng chế trong gói đang dùng hay không.
3. **Bảo vệ bí mật:** không commit API token, SSH private key, mật khẩu hoặc tệp `.env` chứa secret; lưu thông tin nhạy cảm qua cơ chế được phê duyệt của tổ chức.
4. **Xử lý lộ secret đúng cách:** thu hồi/đổi secret ngay; chỉ xóa nội dung trong commit sau **không loại bỏ** secret khỏi lịch sử Git trước đó.
5. **Xác thực an toàn:** dùng SSH key hoặc cơ chế token phù hợp với loại kết nối; bảo vệ tài khoản bằng xác thực nhiều yếu tố khi được hỗ trợ và tuân thủ chính sách công ty.
6. **Không tin đầu vào bên ngoài:** PR từ nguồn không tin cậy, biến môi trường, webhook payload và runner có quyền hệ thống đều cần giới hạn quyền và kiểm tra trước khi thực thi.

## 9. Những lỗi phổ biến và cách tự chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Bước kiểm tra |
| --- | --- | --- |
| `fatal: not a git repository` | Lệnh chạy ngoài thư mục repo | Xem thư mục hiện tại, chuyển đến thư mục đã clone |
| Commit đã tạo nhưng Bitbucket chưa có | Chưa push, hoặc push nhầm remote/branch | `git status -sb`, `git remote -v`, `git branch -vv` |
| Push bị `non-fast-forward` | Remote có commit mới mà nhánh cục bộ chưa tích hợp | `git fetch origin`, xem lịch sử rồi merge/rebase theo quy ước |
| `Permission denied (publickey)` hoặc lỗi 401/403 | Khóa SSH, token, URL hoặc quyền repository không đúng | Kiểm tra loại URL, phương thức xác thực và quyền được cấp |
| PR báo conflict | Nhánh nguồn/đích có thay đổi khó tự hợp nhất | Fetch nhánh đích, xử lý conflict trên feature branch, chạy test |
| Pipeline không chạy | Chưa bật Pipelines, thiếu/sai cấu hình hoặc không khớp trigger | Kiểm tra tệp YAML ở gốc repo, trigger và trang Pipelines |
| Pipeline xanh nhưng vẫn/không bị chặn merge | Merge checks khác với trạng thái build; khả năng enforce phụ thuộc cấu hình/gói | Kiểm tra branch restrictions, điều kiện check và thử PR không đạt |
| Webhook không tạo kết quả mong đợi | Sai endpoint, event trigger, xác thực hoặc xử lý payload | Kiểm tra lịch sử delivery, mã HTTP và log phía nhận |

Để xem bức tranh tổng thể trước khi sửa lỗi đồng bộ, dùng:

```bash
git status -sb
git branch -vv
git remote -v
git log --oneline --graph --decorate --all -n 15
```

Đọc kết quả rồi mới quyết định merge/rebase hay sửa quyền. Không xử lý lỗi push bằng force-push tùy tiện.

## 10. Bài thực hành tổng hợp và tiêu chí hoàn thành

**Tình huống:** Hai thành viên An và Bình cùng tham gia repository demo trên Bitbucket. An được quyền tạo feature branch nhưng không push trực tiếp lên `main`; Bình được chỉ định review. Mục tiêu là thay đổi tài liệu rồi đưa thay đổi qua đầy đủ các chốt kiểm soát.

1. An clone repository, tạo branch `feature/update-guide`, sửa đúng một tệp, xem diff, stage và commit có thông điệp rõ ràng, rồi push.
2. An mở PR tới `main`, ghi mục đích và bằng chứng kiểm tra; Bình xem diff, để lại ít nhất một nhận xét có thể hành động.
3. An cập nhật branch để giải quyết nhận xét. Nếu có conflict giả lập, An giải quyết trên nhánh và kiểm tra lại.
4. Nhóm bật một Pipeline chạy kiểm tra phù hợp với dự án; nếu được cấp quyền quản trị, thử thiết lập branch restriction và merge check trên repo demo.
5. Bình kiểm tra PR đạt chính sách, tiến hành merge bằng quyền phù hợp; cả hai fetch/pull để xác minh `main` mới nhất.
6. Nhóm diễn giải một sự kiện webhook khi PR được merge và nêu khi nào cần dùng self-hosted runner thay cho runner do Bitbucket cung cấp.

**Checklist tự đánh giá:**

- [ ] Giải thích đúng sự khác nhau giữa working tree, staging area, commit cục bộ và branch trên Bitbucket.
- [ ] Sử dụng được `status`, `diff`, `add`, `commit`, `fetch`, `pull` và `push` đúng ngữ cảnh.
- [ ] Phân biệt được `main`, feature branch và `origin/main`.
- [ ] Mở được PR có mục đích, phạm vi thay đổi và cách xác minh rõ ràng.
- [ ] Biết cách phản hồi review, cập nhật PR và xử lý merge conflict.
- [ ] Chỉ rõ khác biệt giữa repository permission, branch restriction và merge check.
- [ ] Đọc được cấu hình Pipeline đơn giản và tìm log khi job lỗi.
- [ ] Phân biệt chức năng của webhook và runner, nêu cách bảo vệ secret của từng loại.
- [ ] Giải thích vì sao merge check đang cảnh báo chưa chắc đã chặn merge.

Nếu chưa đạt ba mục đầu, hãy thực hành thêm Git trên repository demo trước khi cấu hình CI/CD; đây là những kỹ năng nền quyết định khả năng sử dụng Bitbucket đúng cách.

## 11. Tài liệu tham khảo chính thức

- [Pro Git – Recording Changes to the Repository](https://git-scm.com/book/en/v2/Git-Basics-Recording-Changes-to-the-Repository): working tree, staging và commit.
- [Pro Git – Remote Branches](https://git-scm.com/book/en/v2/Git-Branching-Remote-Branches) và [Rebasing](https://git-scm.com/book/en/v2/Git-Branching-Rebasing): đồng bộ nhánh, merge/rebase.
- [Atlassian – Get started with Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-cloud/): thiết lập repository, branch và pull request.
- [Atlassian – Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) và [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): review, giới hạn branch và điều kiện merge.
- [Atlassian – Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines): cấu hình và chạy CI/CD.
- [Atlassian – Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/) và [Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): chạy job trên hạ tầng tự quản và xác minh webhook.

> **Ghi nhớ:** Git cung cấp cơ chế phiên bản; Bitbucket tổ chức con người, quyền và quy trình quanh Git. Trình tự học hiệu quả là **Git cơ bản → Git với remote → branch/merge → workspace và repository → PR/review → bảo vệ nhánh → Pipelines → webhook/runner và bảo mật**.
