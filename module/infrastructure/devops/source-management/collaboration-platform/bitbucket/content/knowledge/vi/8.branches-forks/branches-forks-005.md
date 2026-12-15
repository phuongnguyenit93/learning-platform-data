# Phân biệt nhánh trong cùng repository và fork độc lập

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, nhóm phát triển cộng tác qua workspace, repository Git, branch, pull request (PR) và code review. Khi cần sửa một tính năng, bạn có thể tạo **branch ngay trong repository đang làm việc** hoặc tạo **fork**, tức một repository mới dựa trên repository gốc. Cả hai đều cho phép phát triển độc lập trước khi gửi PR, nhưng khác nhau về nơi chứa mã nguồn, quyền truy cập, cách đồng bộ và trách nhiệm bảo mật.

Sau bài học thuộc chương **Nhánh và fork**, bạn sẽ:

- Phân biệt **branch**, **fork** và **clone** bằng cấu trúc Git và địa chỉ repository.
- Chọn branch hoặc fork theo quyền được cấp, quy tắc cộng tác và chính sách của workspace.
- Tạo branch và fork trên Bitbucket Cloud; nhận biết giới hạn fork **cùng workspace từ năm 2026**.
- Sử dụng `origin` và `upstream` để làm việc với một fork, đồng bộ thay đổi từ repository gốc.
- Tạo PR đúng **source repository/branch** và **destination repository/branch**.
- Hiểu ảnh hưởng đến branch restrictions, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật.
- Chẩn đoán những lỗi phổ biến về quyền push, đồng bộ fork và tạo PR.

> **Phạm vi và thời điểm:** Bài học dùng **Bitbucket Cloud**, cập nhật cho bối cảnh **tháng 12/2026**. Từ **01/07/2026**, Bitbucket Cloud đã chuyển sang giới hạn **fork mới trong cùng workspace với repository cha**. Những tài liệu cũ hướng dẫn fork sang workspace cá nhân khác có thể đã lỗi thời. Bitbucket Data Center có chính sách và giao diện riêng.

## 2. Branch, fork và clone thực sự là gì?

### 2.1. Branch: một nhánh trong cùng repository

**Branch** là một tham chiếu Git trỏ đến commit trong **cùng một repository**. Các branch chia sẻ kho đối tượng Git và lịch sử có liên quan, nhưng có thể phát triển thành những chuỗi commit khác nhau.

Ví dụ repository `nhom-san-pham/api-service` có ba branch:

```text
Repository: nhom-san-pham/api-service

        A---B---C  main
             \
              D---E  feature/login
               \
                F  feature/login-tests   (minh họa các nhánh rẽ)

Tất cả branch thuộc CÙNG repository:
  bitbucket.org/nhom-san-pham/api-service
```

Một nhánh `feature/login` có thể xuất phát từ commit B và chứa các commit D, E mà `main` chưa có. Khi bạn push `feature/login`, Git cập nhật tham chiếu nhánh đó **trong repository gốc**. Vì thế push phụ thuộc vào quyền **Write** trên repository và **branch restrictions** liên quan.

Tạo branch local bằng `git switch -c feature/login` không cần quyền Write trên Bitbucket. Tuy nhiên để branch xuất hiện trên máy chủ, bạn cần `git push` và quyền phù hợp.

### 2.2. Fork: một repository khác được tạo từ repository gốc

**Fork** là một **repository riêng biệt trên Bitbucket**, được tạo từ repository cha (parent/upstream) tại một thời điểm. Ban đầu fork mang theo dữ liệu và lịch sử Git của repository cha, bao gồm các branch mà bản fork sao chép, nhưng sau đó từng repository có thể nhận commit, nhánh và thiết lập riêng. Bitbucket Cloud giữ **mối quan hệ fork–parent** để hỗ trợ PR và quản lý.

```text
Repository gốc (parent):
  nhom-san-pham/api-service
      main            A---B---C
      release/2.0          \---R

                  Fork trong CÙNG workspace
                             |
                             v
Repository fork:
  nhom-san-pham/api-service-lab
      main            A---B---C
                             \
      feature/cache           D---E

Hai repository Git KHÁC NHAU, có thể tiến hóa riêng.
```

Các URL minh họa:

- Parent: `https://bitbucket.org/nhom-san-pham/api-service`
- Fork: `https://bitbucket.org/nhom-san-pham/api-service-lab`

Fork có tên, URL, thiết lập truy cập, branch, hoạt động Git và quy trình quản trị riêng. **Xóa repository cha không tự xóa toàn bộ dữ liệu trong fork**. Tuy nhiên quan hệ fork–parent và khả năng tạo PR có thể thay đổi khi repository bị di chuyển, tách quan hệ hoặc xóa.

### 2.3. Clone không đồng nghĩa với fork trên Bitbucket

`git clone` sao chép repository về **máy local** để bạn làm việc. Bản clone có remote Git trỏ đến repository mà bạn sao chép, nhưng **không tự tạo một repository mới trên Bitbucket Cloud**. Ngược lại, thao tác **Fork this repository** tạo một repository mới **trên máy chủ Bitbucket**; sau đó bạn thường `git clone` fork về máy.

| Thao tác | Đối tượng mới | Nơi tồn tại |
| --- | --- | --- |
| `git switch -c feature/login` | Branch local mới | Repository Git trên máy |
| `git push origin feature/login` | Branch từ xa (hoặc cập nhật branch hiện có) | Repository được remote `origin` trỏ đến |
| **Fork this repository** | Repository Bitbucket mới có quan hệ với parent | Bitbucket Cloud, trong workspace cha |
| `git clone <url>` | Bản sao Git local | Máy người dùng/CI |

**Điểm kiểm tra nhanh:** Cùng một repository URL nhưng có hai tên branch → **branch workflow**. Có hai repository URL/slug khác nhau và quan hệ parent–fork → **fork workflow**.

## 3. Bảng so sánh branch và fork

| Tiêu chí | Branch trong repository gốc | Fork độc lập |
| --- | --- | --- |
| Phạm vi chứa mã | Cùng repository với `main` và các branch khác | Repository riêng được sao chép từ parent |
| Địa chỉ Bitbucket | Không đổi URL repository; khác tên branch | URL/slug repository mới |
| Quyền để xem mã | Quyền Read đối với repo private | Cần quyền với parent để fork khi được phép và quyền với fork để đọc |
| Quyền để push công việc | Write trên repository gốc, cộng điều kiện branch restrictions | Write trên **fork**; không tự cần Write trên parent để push vào fork |
| Quyền và cấu hình | Dùng permission, hooks, webhook, Pipelines và thiết lập của repo gốc | Có cấu hình repository riêng; một số quyền user/group có thể được **kế thừa lúc tạo** |
| Cập nhật từ nhánh `main` của parent | Fetch/pull/merge/rebase ngay trong cùng repo | Cần đồng bộ từ parent sang fork khi parent thay đổi |
| PR thông thường | Source và destination là **hai branch trong cùng repo** | Source là branch của **fork**; destination là branch của **parent** |
| Branch restrictions và merge checks khi merge | Áp dụng trên nhánh đích theo cấu hình | Các điều kiện của **parent/destination** vẫn áp dụng cho PR khi được phép tạo |
| Độc lập lâu dài | Nhánh là một phần của repository gốc | Fork có thể tiếp tục phát triển riêng |
| Chi phí quản lý | Nhẹ: chủ yếu tạo/xóa branch | Cần quản lý thêm repository, access, CI, secrets, đồng bộ |
| Khi nên ưu tiên | Nhóm nội bộ có quyền Write và workflow PR thống nhất | Thử nghiệm độc lập, nhánh thay đổi lớn hoặc cần ranh giới repository riêng |

**Không phải cứ muốn cô lập mã là bắt buộc fork.** Branch tạo sự tách biệt phát triển về commit mà vẫn tận dụng review, branch restrictions, merge checks và Bitbucket Pipelines của repository chung.

## 4. Chọn branch hay fork trong thực tế?

Hãy trả lời bốn câu hỏi: **Ai sở hữu repository? Bạn có quyền Write ở đâu? Nhóm cần kiểm tra thay đổi theo quy trình nào? Chính sách forking cho phép điều gì?**

| Tình huống | Hướng phù hợp | Lý do |
| --- | --- | --- |
| Thành viên nhóm backend có Write lên repo `api-service`, cần sửa lỗi nhỏ | **Branch** `bugfix/...` trong repo gốc | PR và CI dùng chung; không cần quản lý repository thứ hai |
| Cả nhóm cùng phát triển một chức năng, có quy ước `feature/*` và review bắt buộc | **Branch** trong repo gốc | Dễ cộng tác, phân quyền nhánh và kiểm soát merge |
| Nhóm muốn thử refactor lớn, giữ một repository thử nghiệm tách riêng | **Fork** nếu policy cho phép | Có ranh giới repository riêng; cần rà soát quyền và đồng bộ |
| Một thành viên chỉ có Read đối với parent nhưng được cho tạo fork cùng workspace | **Fork** (nếu có quyền tạo repo trong workspace và policy cho phép) | Người đó push trên fork có Write mà không cần Write trên parent |
| Cộng tác viên ngoài tổ chức không có quyền tạo repo trong workspace parent | **Trao đổi workflow được phép** | Bitbucket Cloud không còn cho tạo fork sang workspace khác; có thể dùng patch hoặc cơ chế cấp quyền được admin chấp thuận |
| Cần đưa code vào nhánh `main` được bảo vệ | **PR** từ branch hoặc fork hợp lệ | Merge vẫn theo branch restrictions, review và merge checks của destination |

Không tự tạo fork từ repository chứa bí mật, dữ liệu khách hàng hoặc code nhạy cảm chỉ vì thao tác dễ thực hiện. Quyền Read cho phép bạn lấy mã, nhưng **chính sách nội bộ** và forking policy quyết định việc tạo bản sao repository trên máy chủ.

## 5. Workflow A: phát triển trên branch cùng repository

### 5.1. Tạo branch bằng giao diện

1. Vào repository `nhom-san-pham/api-service`.
2. Chọn **Create → Branch**.
3. Chọn loại branch (nếu repository sử dụng branching model), điền tên, ví dụ `feature/login`.
4. Chọn nhánh hoặc commit gốc phù hợp; xác nhận tạo branch.
5. Làm việc trên máy local rồi push lên nhánh mới.

Branching model có thể đặt quy ước như `feature/`, `bugfix/`, `release/`, `hotfix/`. Quy ước đặt tên giúp quản lý rõ hơn, **không thay thế branch restrictions**.

### 5.2. Tạo branch bằng Git CLI

Giả sử bạn đã clone repository, có quyền Write và có quyền push lên `feature/*`:

```bash
# Trong thư mục clone của repository gốc:
git fetch origin
git switch main
git pull --ff-only origin main

# Tạo branch tính năng từ main hiện tại:
git switch -c feature/login

# Chỉnh sửa mã trong editor, sau đó kiểm tra phạm vi thay đổi:
git status
git diff

# Commit thay đổi thực sự đã được kiểm tra:
git add src
git commit -m "feat: add login validation"

# Push branch feature lên repository gốc:
git push -u origin feature/login
```

Nếu `git pull --ff-only` thất bại, nhánh local đã phân kỳ; hãy kiểm tra lịch sử trước khi merge/rebase. Đừng dùng `git reset --hard` trên mã chưa được lưu để vượt lỗi.

### 5.3. Mở pull request cùng repository

Trên Bitbucket, chọn **Create → Pull request**, kiểm tra:

- **Source repository:** `nhom-san-pham/api-service`; **source branch:** `feature/login`.
- **Destination repository:** `nhom-san-pham/api-service`; **destination branch:** `main` hoặc branch integration được nhóm quy định.

Thêm mô tả, liên kết công việc, reviewer; chờ code review và Bitbucket Pipelines. Người có quyền merge vẫn phải đáp ứng merge checks bắt buộc theo cấu hình. Sau merge, nhóm có thể xóa branch từ xa nếu phù hợp; thao tác này không tự xóa branch local của từng thành viên.

### 5.4. Điểm kiểm soát quyền

Có thể clone với quyền Read nhưng **không push branch** vào repository gốc; việc tạo branch local không cấp Write trên máy chủ. Kể cả có Write, branch restrictions vẫn có thể chặn push trực tiếp `main` hoặc yêu cầu merge qua PR.

## 6. Workflow B: tạo fork độc lập và gửi PR về parent

### 6.1. Kiểm tra chính sách fork trước khi tạo

Trong Bitbucket Cloud hiện nay, fork mới **chỉ được tạo trong workspace chứa parent repository**. Người dùng cần quyền truy cập repository và quyền tạo repository ở vị trí được phép. Admin của parent có thể chọn:

- **Allow forks:** Cho phép fork theo các giới hạn nền tảng và workspace.
- **Allow only private forks:** Fork mới bắt buộc private.
- **No forks:** Không cho tạo fork từ repository này.

**Workspace policy có quyền ưu tiên** so với thiết lập của repository. Không suy luận rằng “repo public” thì có thể fork sang workspace khác: giới hạn cùng workspace có hiệu lực từ năm 2026.

Fork thường **mặc định cùng mức public/private** với parent và có thể **kế thừa quyền user/group** khi tạo; hãy đọc kỹ phần **Access level** và **Permissions** trong hộp thoại. Không giả định fork tự động chỉ mình bạn xem được. Với source code nội bộ, nếu không có nhu cầu công khai, giữ fork private và rà soát nhóm được thừa hưởng quyền.

### 6.2. Tạo fork trong Bitbucket

1. Mở repository gốc và chọn menu **More options (… ) → Fork this repository**.
2. Chọn **workspace** phù hợp: với Bitbucket Cloud hiện hành, phải là workspace của parent.
3. Chọn project được phép tạo repository, đặt tên fork có ý nghĩa, ví dụ `api-service-lab`.
4. Kiểm tra **Access level**, **Permissions**, mô tả và tùy chọn forking cho fork mới.
5. Chọn **Fork repository**. Bitbucket sẽ mở trang Source của **repository fork**.

Nếu không thấy mục **Fork this repository**, kiểm tra quyền, forking policy và giới hạn workspace; không tìm cách lách chính sách bằng một workspace khác.

### 6.3. Clone fork và cấu hình parent làm upstream

Trong ví dụ này:

- `origin` trỏ đến **fork** nơi bạn có thể push.
- `upstream` trỏ đến **parent** để fetch thay đổi chính thức.

```bash
# Clone URL HTTPS/SSH hợp lệ từ trang fork:
git clone git@bitbucket.org:nhom-san-pham/api-service-lab.git
cd api-service-lab

# Kiểm tra 'origin' đang trỏ đến fork:
git remote -v

# Thêm parent dưới tên 'upstream'; thao tác này chỉ sửa cấu hình local:
git remote add upstream git@bitbucket.org:nhom-san-pham/api-service.git
git remote -v

# Lấy commit/nhánh từ parent về local, không push:
git fetch upstream
```

Tên `upstream` chỉ là **quy ước của Git**, không phải một quyền Bitbucket cấp tự động. Khi fork được tạo trên Bitbucket, quan hệ parent–fork do dịch vụ theo dõi riêng; dùng `git remote add upstream` giúp CLI làm việc thuận tiện.

### 6.4. Tạo branch trong fork và push

```bash
# Tạo branch tính năng từ nhánh main của parent mới fetch:
git switch -c feature/cache upstream/main

# Chỉnh sửa tệp phù hợp rồi kiểm tra và commit.
git status
git diff
git add src
git commit -m "feat: improve cache behavior"

# Push vào fork, KHÔNG push vào parent:
git push -u origin feature/cache
```

Trong lệnh trên, chỉ `origin` nhận branch mới. Parent `nhom-san-pham/api-service` chưa thay đổi gì khi bạn push vào fork.

### 6.5. Tạo pull request từ fork về parent

Trong fork, chọn tạo pull request (hoặc truy cập trang PR mà Bitbucket cung cấp). Kiểm tra **cả bốn trường**:

| Trường | Giá trị minh họa |
| --- | --- |
| Source repository | `nhom-san-pham/api-service-lab` (**fork**) |
| Source branch | `feature/cache` |
| Destination repository | `nhom-san-pham/api-service` (**parent**) |
| Destination branch | `main` hoặc nhánh đích theo quy trình nhóm |

Người review và người có quyền merge của **parent** đánh giá thay đổi; push vào fork không đồng nghĩa code đã nằm trong parent. PR cần tuân thủ các quyền merge, branch restrictions và merge checks của nhánh đích.

**Lưu ý về cross-workspace từ năm 2026:** Các fork cũ nằm ở workspace khác có thể đã bị **tách quan hệ** với parent từ 01/07/2026. PR cross-workspace **đã được tạo trước đó** vẫn có thể được xem/merge, nhưng **không thể tạo PR cross-workspace mới từ fork đến parent nếu quan hệ đã bị tách**. Fork và parent trong **cùng workspace** tiếp tục hỗ trợ PR theo chính sách hiện hành.

## 7. Đồng bộ thay đổi từ parent sang fork

Sau khi tạo fork, các commit mới trên parent **không tự đồng bộ vào mọi branch của fork**. Bitbucket Cloud có thể hiển thị trạng thái fork đang chậm commit và nút **Sync** theo giao diện, hoặc bạn đồng bộ qua Git CLI.

### 7.1. Đồng bộ branch `main` của fork theo fast-forward

Thực hiện trong bản clone fork:

```bash
# Xác nhận đúng remote:
git remote -v

# Lấy các commit mới nhất của parent:
git fetch upstream

# Chuyển sang main local:
git switch main

# Chỉ chấp nhận cập nhật nếu main local chưa phân kỳ:
git merge --ff-only upstream/main

# Đẩy main đã cập nhật lên fork:
git push origin main
```

Quy trình trên phù hợp khi `main` của fork chưa có commit riêng làm phân kỳ. Nếu `--ff-only` báo lỗi, **dừng lại và so sánh lịch sử**; không dùng force-push để ghi đè thay đổi của người khác.

### 7.2. Khi branch đã phân kỳ

Nếu fork có commit riêng trên `main` hoặc nhánh tính năng dựa trên base cũ, hai lựa chọn có thể là:

- **Merge:** `git merge upstream/main` vào branch đang phát triển, tạo merge commit khi cần; giữ lịch sử commit đã công bố.
- **Rebase:** `git rebase upstream/main` để viết lại chuỗi commit trên base mới; có thể làm đổi commit hash và cần thận trọng nếu branch đã có người khác dùng.

Ví dụ với branch tính năng còn đang phát triển:

```bash
git fetch upstream
git switch feature/cache
git merge upstream/main

# Giải quyết conflict nếu có, chạy test rồi push về fork:
git status
git push origin feature/cache
```

Chỉ chạy `git push` sau khi merge/conflict được giải quyết và kiểm thử phù hợp. Với rebase, **không force-push nhánh chia sẻ** khi chưa thống nhất với đồng đội; thao tác thay đổi lịch sử có thể làm hỏng luồng review và gây xung đột.

## 8. Phân quyền, bảo mật và CI: khác biệt cần nhớ

### 8.1. Fork là repository riêng nhưng không mặc nhiên riêng tư

Một fork có thể nhận **user/group permissions** được kế thừa lúc tạo theo lựa chọn trong hộp thoại. Vì vậy:

- Kiểm tra quyền truy cập **trên fork** ngay sau khi tạo.
- Kiểm tra mức **public/private** và quyền thay đổi visibility được parent cho phép.
- Kiểm tra branch restrictions và merge checks **ở repo fork** nếu fork cũng có người cùng làm.
- Đối với việc merge về parent, các quy tắc của **parent/destination** mới là nơi quyết định ai được merge và check nào phải đạt.
- Xem xét trách nhiệm với webhook, Pipelines, runner và các biến bí mật của **từng repository**, không mặc định những cấu hình này được sao chép y nguyên khi fork.

Nhánh trong cùng repository dùng thiết lập bảo mật, quyền và chính sách của repository chung. Fork được quản trị như repository độc lập, nên cần rà soát lại trước khi chạy automation hoặc chia sẻ mã.

### 8.2. Pipeline của branch và fork không hoàn toàn giống nhau

Trong repository chung, push branch hoặc mở PR có thể kích hoạt các cấu hình `branches`, `default` hoặc `pull-requests` trong `bitbucket-pipelines.yml` theo trigger đã thiết lập.

**Bitbucket Cloud không tự kích hoạt pull-request pipeline từ PR có source là forked repository** theo tài liệu về *Pipeline start conditions*. Do đó khi dùng fork, không nên suy luận rằng mọi kiểm tra giống PR từ branch nội bộ. Hãy kiểm tra trạng thái build trên PR đích, khả năng chạy kiểm tra theo workflow của nhóm và các merge checks bắt buộc. Không cấp access tới secured variables/runner của parent cho mã từ fork chưa được kiểm chứng.

### 8.3. Tách repository không đồng nghĩa vượt kiểm soát

Người có Write trên fork **không tự có quyền push hoặc merge parent**. Parent vẫn áp dụng quyền repository, branch restrictions và merge checks. Nếu một tài khoản chỉ có Read trên parent, push thành công vào fork **không cấp Write cho parent**.

Đối với repo private, quy định tổ chức về fork, việc lưu trữ mã và yêu cầu data residency vẫn có hiệu lực; không tự tạo bản sao công khai. Ngược lại, repo public có thể được clone để đọc, nhưng hoạt động đóng góp qua fork vẫn chịu giới hạn cùng workspace của Bitbucket Cloud hiện hành.

## 9. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Khả năng cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Tạo branch local được nhưng push về repo gốc bị từ chối | Thiếu Write, credential sai hoặc branch restrictions | Kiểm tra `git remote -v`, quyền repository và rule của branch. |
| Không thấy **Fork this repository** | Parent đặt **No forks**, workspace policy hoặc quyền tạo repository không phù hợp | Hỏi admin về forking policy và quyền, chọn branch/patch workflow được phép. |
| Muốn fork vào workspace cá nhân khác nhưng không có tùy chọn | Bitbucket Cloud từ 01/07/2026 giới hạn **fork mới trong cùng workspace** | Chọn workspace cha nếu được cấp quyền hoặc trao đổi phương án đóng góp khác. |
| Fork mới có người khác xem được dù bạn tưởng chỉ mình mình | Fork có thể kế thừa user/group permissions hoặc được tạo public | Kiểm tra **Permissions** và **Access level**, điều chỉnh theo chính sách được phê duyệt. |
| Đã push code nhưng parent không đổi | Push vào `origin` của fork | Tạo PR với destination đúng parent; chờ merge được phê duyệt. |
| PR bị tạo ngược chiều, nhắm vào fork | Chọn sai source/destination repository hoặc branch | Kiểm tra bốn trường PR trước khi tạo; sửa hoặc tạo PR đúng hướng. |
| Fork không có commit mới nhất của parent | Chưa đồng bộ hoặc local chưa fetch `upstream` | Kiểm tra `git remote -v`, fetch upstream rồi merge/sync phù hợp. |
| `fatal: 'upstream' does not appear to be a git repository` | Chưa khai báo remote, URL parent sai hoặc thiếu quyền đọc | Kiểm tra `git remote -v` và URL/permission, thêm/sửa remote theo quyền của bạn. |
| `git merge --ff-only` thất bại | Branch local đã phân kỳ | Xem `git log --oneline --graph --all`, cân nhắc merge/rebase có kiểm soát. |
| Không mở được PR cross-workspace từ fork cũ | Quan hệ fork–parent đã bị tách trong thay đổi năm 2026 | Không mặc định đó là lỗi tài khoản; xem thông báo từ Atlassian và trao đổi workflow cùng workspace/patch. |
| PR từ fork không chạy PR pipeline như mong đợi | Fork-origin PR không tự trigger `pull-requests` pipeline | Xác minh pipeline start conditions và quy trình CI được nhóm hỗ trợ; không bypass merge checks. |
| Pull request bị chặn merge dù đã có branch/fork | Thiếu quyền merge, review hoặc build thất bại | Kiểm tra branch restrictions và merge checks của **destination**, hoàn tất review/CI. |

Khi báo lỗi, gửi workspace và slug của **parent**, fork (nếu có), source/destination branch, đường dẫn PR, tên remote (không gửi token), thông báo lỗi đã che bí mật và bước đã thử. Không đưa SSH private key, API token, mật khẩu hoặc secured variables vào log/ticket.

## 10. Bài thực hành: hai cách đóng góp vào cùng một dự án

**Bối cảnh:** Workspace `nhom-san-pham` có repo private `api-service`, nhánh `main` được bảo vệ. Linh có Write trên repo, Quân chỉ có Read trên repo nhưng được cấp quyền tạo repository trong workspace và parent cho phép fork private.

### Phần A — Linh dùng branch

1. Linh clone repo gốc, fetch `main` và tạo `feature/logging`.
2. Linh thêm thay đổi nhỏ, commit và push lên repo gốc (chỉ khi branch restrictions cho phép).
3. Linh tạo PR từ `api-service:feature/logging` → `api-service:main`.
4. Reviewer xem diff, Bitbucket Pipelines chạy theo cấu hình; người có quyền merge xử lý các merge checks.

**Kết quả mong đợi:** Chỉ một repository Bitbucket, thêm một branch và một PR trong cùng repo.

### Phần B — Quân dùng fork

1. Quân kiểm tra parent cho phép fork và quyền tạo repo ở **cùng workspace**.
2. Quân tạo fork private `api-service-lab`, xem lại Permissions để tránh cấp quyền thừa.
3. Quân clone fork, thêm `upstream` trỏ về `api-service`.
4. Quân tạo `feature/cache`, sửa mã và push lên **fork**.
5. Quân tạo PR `api-service-lab:feature/cache` → `api-service:main`, nếu hệ thống và quyền cho phép.
6. Khi parent có thay đổi, Quân dùng `git fetch upstream` rồi đồng bộ branch phù hợp; chú ý CI của fork PR có thể khác branch PR.

**Kết quả mong đợi:** Hai repository khác URL; thay đổi vẫn nằm ở fork đến khi PR được merge vào parent.

### Bảng tự điền sau thực hành

| Câu hỏi | Branch | Fork |
| --- | --- | --- |
| Đã tạo thêm repository Bitbucket chưa? | ... | ... |
| `origin` của clone trỏ về đâu? | ... | ... |
| Push tính năng cần quyền Write trên repository nào? | ... | ... |
| Source và destination PR là gì? | ... | ... |
| Parent cập nhật thì có cần đồng bộ vào nơi làm việc không? | ... | ... |
| Repository nào áp dụng merge checks khi merge về `main` của parent? | ... | ... |

**Đáp án hướng dẫn:** Branch không tạo repo mới, origin trỏ repo gốc và cần Write ở repo gốc; fork tạo repo mới, origin trỏ fork và cần Write ở fork. Cả hai có thể cần cập nhật base; riêng fork cần đồng bộ dữ liệu từ parent sang repository fork. Merge checks đối với nhánh đích `main` được kiểm soát ở **parent**.

### Câu hỏi tự kiểm tra

1. Một branch có phải một repository riêng trên Bitbucket không?
2. Một bản `git clone` trên máy có tự tạo fork trên máy chủ không?
3. Từ tháng 7/2026, Bitbucket Cloud cho tạo fork mới ở những workspace nào?
4. Vì sao người có Read trên parent vẫn có thể push vào fork riêng nếu được tạo fork hợp lệ?
5. Khi dùng fork, `origin` và `upstream` nên trỏ về hai repository nào?
6. Vì sao push vào fork không làm thay đổi `main` của parent?
7. PR từ fork có luôn tự chạy giống `pull-requests` pipeline của PR nội bộ không?
8. Khi PR bị chặn merge, cần kiểm tra branch restrictions và merge checks của repo nào?

## 11. Checklist hoàn thành

- [ ] Tôi phân biệt được branch, fork và clone bằng địa chỉ repository và phạm vi lưu trữ.
- [ ] Tôi hiểu branch dùng repository chung, còn fork là repository khác có quan hệ parent.
- [ ] Tôi biết chọn branch cho workflow nội bộ có Write, fork cho trường hợp cần repository tách biệt khi policy cho phép.
- [ ] Tôi biết giới hạn **fork mới cùng workspace từ 01/07/2026** trong Bitbucket Cloud.
- [ ] Tôi biết xem forking policy, Access level và Permissions trước khi tạo fork.
- [ ] Tôi tạo được branch và hiểu quyền push vào repo gốc.
- [ ] Tôi biết cấu hình `origin` là fork, `upstream` là parent và đồng bộ bằng `fetch/merge`.
- [ ] Tôi kiểm tra đúng bốn trường source/destination repository và branch khi tạo PR.
- [ ] Tôi biết PR từ fork có giới hạn Pipelines, cần review và merge checks của destination.
- [ ] Tôi không force-push, công khai mã private hoặc bỏ qua quyền/CI để thử nghiệm.

Branch và fork đều hỗ trợ phát triển theo nhóm. Chọn đúng mô hình giúp giảm thao tác quản trị, bảo đảm quyền được cấp ở nơi phù hợp và giữ code review, merge checks, Bitbucket Pipelines, webhook và runner trong phạm vi bảo mật đã thống nhất.

## Tài liệu tham khảo chính thức

- [Branch or fork your repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/branch-or-fork-your-repository/)
- [Fork a repository — Atlassian Support, cập nhật chính sách 2026](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/)
- [Create and push a branch — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/)
- [Branch a repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/)
- [Set repository privacy and forking options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-repository-privacy-and-forking-options/)
- [Create a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/)
- [How to auto sync forked repositories in Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-auto-sync-forked-repositories-in-bitbucket-cloud/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Deprecation of Forked Repositories Outside the Parent Workspace — Atlassian Community](https://community.atlassian.com/forums/discussion/3155743/deprecation-of-forked-repositories-outside-the-parent-workspace)
