# Tạo fork và xác định quan hệ origin với upstream

## Mục tiêu và bối cảnh

Trong chương **Nhánh và fork** của mô-đun **COLLABORATION_BITBUCKET**, một nhóm có thể tổ chức cộng tác phát triển bằng branch trong cùng repository hoặc bằng **fork**. Fork hữu ích khi muốn có một repository riêng để thử nghiệm, chuẩn bị thay đổi và gửi **pull request (PR)** về repository gốc. Việc dùng fork phải phù hợp với workspace, quyền truy cập, chính sách bảo mật, code review, merge checks và các quy trình Bitbucket Pipelines, webhook, runner, phát hành của nhóm.

Sau bài học, bạn có thể:

1. Phân biệt **fork trên Bitbucket**, **clone về máy**, **branch** và **remote Git**.
2. Tạo fork trong Bitbucket Cloud, kiểm tra workspace, project, quyền riêng tư, quyền kế thừa và chính sách cho phép fork.
3. Xác định đúng `origin` (repository được clone, thường là **fork**) và `upstream` (repository **gốc** do mình tự thêm vào Git).
4. Dùng `fetch`, `merge --ff-only` và `push` để cập nhật fork an toàn, tránh vô tình ghi lên repository gốc.
5. Tạo nhánh thay đổi trên fork và mở PR từ **fork/feature** về **repository gốc/nhánh đích**.
6. Giải thích sự khác nhau giữa remote tên `upstream` với **upstream tracking branch** trong Git, đồng thời xử lý lỗi thường gặp.

> **Phạm vi:** Hướng dẫn minh họa **Bitbucket Cloud** tại https://bitbucket.org. Bitbucket Data Center có chính sách và giao diện riêng. Tên workspace/repository trong bài là giả lập. Chỉ tạo fork hoặc đẩy commit trên tài nguyên mà bạn được cấp quyền.

> **Thay đổi dịch vụ cần biết:** Từ **01/07/2026**, Bitbucket Cloud không còn hỗ trợ **tạo fork mới sang workspace khác**. Fork mới cần được tạo **trong cùng workspace với repository cha**. Các liên kết cha–con của fork cũ ở workspace khác đã bị tách; PR cross-workspace đã tạo trước đó có thể tiếp tục được xem và merge, nhưng không thể tạo PR cross-workspace mới sau khi liên kết đã tách. Đây là quy tắc sản phẩm cần xét cùng quyền tạo repository và forking policy. Nguồn: [Atlassian – Fork a repository](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/).

## 1. Hiểu fork, clone, branch và remote

### 1.1. Bốn khái niệm khác nhau

| Khái niệm | Nơi tồn tại | Mục đích chính | Tác động đến repository gốc |
| --- | --- | --- | --- |
| **Branch** | Bên trong một repository Git | Phát triển một tuyến thay đổi riêng | Chỉ ảnh hưởng nhánh gốc khi merge hoặc có thao tác ghi vào nhánh đó |
| **Fork** | Một repository riêng trên Bitbucket Cloud, có quan hệ với repository cha | Tách nơi chứa branch/commit, quản lý quyền và PR | Không tự cập nhật repository cha; cần PR và merge |
| **Clone** | Bản sao Git local trên laptop/máy build | Sửa, test và commit tại máy | Không tự gửi thay đổi đi; cần push |
| **Git remote** | Cấu hình trong `.git/config` của **một bản clone local** | Đặt tên ngắn cho địa chỉ repository từ xa | Không tạo fork, không cấp quyền và không thay đổi quan hệ cha–con |

**Điểm dễ nhầm:** Chọn **Fork this repository** tạo một repository Bitbucket mới. Chạy `git clone` tạo một repository **trên máy local**. Chạy `git remote add upstream ...` chỉ thêm một **địa chỉ remote local**, hoàn toàn không đăng ký quan hệ fork mới với Bitbucket.

Trong nhiều workflow, Bitbucket lưu quan hệ **parent → fork** trên website để hỗ trợ PR; đồng thời người lập trình tự đặt tên **`origin` và `upstream` trong Git local**. Hai tầng thông tin này có liên quan về mục đích nhưng **không phải cùng một đối tượng cấu hình**.

### 1.2. Ví dụ xuyên suốt

Giả sử nhóm có repository gốc:

~~~text
Workspace:  team-platform
Project:    BACKEND
Repository: orders-api
HTTPS URL:  https://bitbucket.org/team-platform/orders-api.git
Branch chính: main
~~~

Minh muốn thử cải thiện phần xử lý retry nhưng chưa được cấp quyền ghi vào repository gốc. Với điều kiện quản trị viên cho phép, Minh tạo fork **trong cùng workspace**:

~~~text
Workspace:  team-platform
Project:    EXPERIMENTS
Fork name:  orders-api-minh-fork
HTTPS URL:  https://bitbucket.org/team-platform/orders-api-minh-fork.git
~~~

Sau đó Minh clone fork về máy. Sơ đồ hai lớp quan hệ:

~~~mermaid
flowchart TB
  A["Bitbucket: parent repository<br/>team-platform/orders-api"] -->|"Quan hệ fork do Bitbucket quản lý"| B["Bitbucket: fork repository<br/>team-platform/orders-api-minh-fork"]
  A -->|"Đích PR khi đóng góp lại"| E["Pull request về parent/main"]
  B -->|"Nguồn PR: feature branch"| E
  C["Local Git clone của fork"] -->|"remote origin: fetch/push"| B
  C -->|"remote upstream: fetch"| A
~~~

Đọc sơ đồ theo hai câu:

- **Ở Bitbucket:** `orders-api-minh-fork` là một fork có parent `orders-api`.
- **Ở máy Minh:** `origin` trỏ đến **fork**; `upstream` là một tên remote do Minh **chủ động tạo** để đọc cập nhật từ **parent**.

## 2. Điều kiện để được tạo fork trên Bitbucket Cloud

Trước khi mở hộp thoại Fork, kiểm tra đầy đủ quyền và chính sách.

### 2.1. Quyền đọc và quyền tạo repository

- Với **private parent repository**, bạn phải được cấp quyền đọc hợp lệ để xem nội dung; quyền Read không tự bảo đảm có thể tạo fork.
- Bạn cần quyền **tạo repository/fork trong workspace của parent** theo vai trò và chính sách hiện hành.
- Nếu parent đặt **No forks**, thao tác tạo fork qua Bitbucket không được cho phép. Nếu đặt **Allow only private forks**, fork phải private.
- Nếu workspace/project có ràng buộc quyền riêng tư hoặc forking, quy tắc cấp cao hơn vẫn áp dụng.
- **Từ 01/07/2026**, chọn workspace khác với parent không còn là con đường tạo fork mới được hỗ trợ.

### 2.2. Phân biệt ba tùy chọn forking

| Tùy chọn ở repository | Ý nghĩa | Ghi nhớ khi tạo fork |
| --- | --- | --- |
| **Allow forks** | Cho phép fork; trong phạm vi chính sách, fork có thể là public | Hiện nay fork mới vẫn phải ở **cùng workspace** với parent |
| **Allow only private forks** | Cho phép fork nhưng chỉ ở chế độ private | Không được đổi fork thành public trái chính sách parent |
| **No forks** | Không cho phép dùng chức năng Fork | Có thể chọn workflow branch nếu được cấp Write |

Theo [Set repository privacy and forking options](https://support.atlassian.com/bitbucket-cloud/docs/set-repository-privacy-and-forking-options/), dropdown forking được cấu hình cho repository **private**; với repository public, mọi người có thể đọc mã công khai, nên không nên coi nút Fork là biện pháp bảo vệ thông tin. Quyền đọc source, quyền fork, quyền tạo repository và quyền ghi là những ràng buộc khác nhau.

### 2.3. Fork có quyền truy cập riêng và có thể kế thừa permission

Trong hộp thoại Fork, Bitbucket có lựa chọn **Access level** và **Permissions**. Theo tài liệu Atlassian, fork mặc định có thể dùng mức public/private và danh sách user/group permissions tương ứng repository gốc; người tạo fork cần **kiểm tra lại** trước khi xác nhận.

Đối với mã nội bộ:

1. Ưu tiên **Private** cho fork nếu parent private hoặc dữ liệu chưa được phê duyệt công bố.
2. Rà soát quyền người dùng/nhóm kế thừa, chỉ giữ người có nhu cầu cộng tác.
3. Đừng giả định fork “của riêng mình” chỉ có mình xem được nếu tùy chọn kế thừa quyền đang bật.
4. Fork có thể cần quyền project phù hợp và chịu chi phí/giới hạn số user/repository của gói dịch vụ.
5. Không dùng fork để vượt chính sách branch, bảo mật hoặc phê duyệt mã của công ty.

> **Cẩn trọng:** `No forks` không ngăn người đã có Read tải mã bằng `git clone`. Với dữ liệu nhạy cảm, ranh giới kiểm soát chính là quyền đọc source và quy định xử lý dữ liệu.

## 3. Tạo fork từ giao diện Bitbucket

Ví dụ trong bài: fork `orders-api` thành `orders-api-minh-fork` trong workspace `team-platform`.

1. Đăng nhập Bitbucket Cloud bằng Atlassian account đã được cấp quyền.
2. Mở **Source** hoặc trang chính của **repository gốc** `team-platform/orders-api`.
3. Chọn **More options (…)** ở góc repository rồi chọn **Fork this repository**.
4. Trong hộp thoại Fork, kiểm tra **Workspace**: phải là `team-platform` – workspace của parent.
5. Chọn **Project** được phép chứa fork, ví dụ `EXPERIMENTS`. Nếu project private, đảm bảo fork cũng private.
6. Nhập **Name** cho fork, ví dụ `orders-api-minh-fork`; Bitbucket sẽ sử dụng tên/slug hợp lệ trong URL.
7. Kiểm tra **Access level** và danh sách **Permissions** kế thừa; điều chỉnh theo mục tiêu và chính sách.
8. Xem tùy chọn Advanced/Forking nếu xuất hiện; không vô tình mở rộng quyền cho người khác fork hoặc công khai nội dung.
9. Chọn **Fork repository** và kiểm tra trang **Source** của repository vừa tạo.
10. Xác nhận đây là **fork**, không phải repository gốc, bằng tên và quan hệ parent hiển thị trên Bitbucket.

Kết quả mong đợi:

~~~text
Parent: team-platform/orders-api
   |
   +-- Fork: team-platform/orders-api-minh-fork

Repository fork có lịch sử/branch tương ứng thời điểm fork.
Các commit mới trên parent sẽ không tự đồng bộ vào fork.
~~~

Lưu ý: tên nút và vị trí của **More options** có thể thay đổi theo giao diện. Nếu không thấy **Fork this repository**, cần xác minh **No forks**, quyền tạo repo, quy định workspace hoặc loại repository; đừng tự tạo một kho riêng rồi giả định Bitbucket sẽ hiểu đó là fork có quan hệ parent.

### 3.1. Tại sao không fork vào workspace cá nhân?

Trước đây, nhiều workflow lưu fork của từng developer ở workspace cá nhân. Theo thông báo chính thức, Bitbucket Cloud **chấm dứt tạo fork mới liên workspace từ 01/07/2026** và tách quan hệ fork/parent của fork cũ đang nằm khác workspace. Nếu tổ chức dùng mô hình đó, cần chuyển sang một trong các hướng được hỗ trợ:

- **Branch trong repository gốc** khi developer có Write và chính sách cho phép.
- **Fork private trong cùng workspace** với repository gốc, nếu có quyền tạo fork.
- Một quy trình đưa thay đổi khác được admin phê duyệt, chẳng hạn gửi patch qua kênh kiểm soát để maintainer áp dụng.

Đừng cho rằng fork cũ ở workspace khác vẫn gửi được **PR mới** về parent sau khi liên kết bị tách. Các PR cross-workspace đã tạo trước đó vẫn có thể được xem và merge theo tài liệu Atlassian.

## 4. Clone fork và hiểu remote origin

Trên **trang fork** vừa tạo, chọn **Clone** và sao chép đúng HTTPS hoặc SSH URL. Ví dụ dưới đây dùng HTTPS; Git phải được cài và account có quyền truy cập.

~~~bash
# Thực hiện trong thư mục làm việc của bạn, không nhập token trong URL.
git clone https://bitbucket.org/team-platform/orders-api-minh-fork.git
cd orders-api-minh-fork

# Liệt kê remote sau khi clone.
git remote -v
~~~

Đầu ra minh họa:

~~~text
origin  https://bitbucket.org/team-platform/orders-api-minh-fork.git (fetch)
origin  https://bitbucket.org/team-platform/orders-api-minh-fork.git (push)
~~~

**Vì sao origin là fork?** Khi chạy `git clone URL`, Git tự đặt tên remote của **URL đang được clone** là `origin` (trừ khi người dùng dùng tùy chọn đặc biệt như `--origin`). Vì URL nhập ở trên thuộc fork, nên `origin` trỏ fork.

`origin` **không phải tên dành riêng cho repository gốc**. Nếu bạn clone trực tiếp `orders-api`, `origin` sẽ trỏ parent. Vì vậy phải kiểm tra địa chỉ trước khi push:

~~~bash
git remote get-url origin
git remote get-url --push origin
git branch --show-current
git status
~~~

Nếu repo hoặc nhánh bị đổi tên, hãy dùng URL mới từ nút **Clone** thay vì tự đoán. Ví dụ dùng SSH của cùng fork:

~~~bash
git clone git@bitbucket.org:team-platform/orders-api-minh-fork.git
~~~

Git HTTPS có thể dùng Git Credential Manager hoặc API token có scope. Git SSH cần SSH key đã đăng ký. **Không dùng app password Bitbucket Cloud cũ**, đã ngừng hoạt động từ 09/06/2026; không để token trong URL hoặc shell history.

## 5. Thêm upstream trỏ về repository gốc

Sau khi clone fork, thông thường **chưa có remote tên `upstream`**. Thêm remote này thủ công để đọc commit mới từ parent:

~~~bash
# Đang ở thư mục local clone của fork.
git remote add upstream https://bitbucket.org/team-platform/orders-api.git

# Xác nhận cả hai remote.
git remote -v
~~~

Kết quả mong đợi:

~~~text
origin    https://bitbucket.org/team-platform/orders-api-minh-fork.git (fetch)
origin    https://bitbucket.org/team-platform/orders-api-minh-fork.git (push)
upstream  https://bitbucket.org/team-platform/orders-api.git (fetch)
upstream  https://bitbucket.org/team-platform/orders-api.git (push)
~~~

Mặc dù `git remote -v` hiển thị cả `(push)` cho `upstream`, **điều đó không có nghĩa bạn có quyền push** hoặc nên push lên parent. Các dòng trên chỉ phản ánh URL cấu hình. Mẫu cộng tác được khuyến nghị là:

- `git fetch upstream`: đọc cập nhật từ **parent**.
- `git push origin <branch>`: gửi commit của bạn tới **fork**.
- Tạo PR trên Bitbucket: nguồn là fork, đích là parent.

### 5.1. Kiểm tra cấu hình rõ ràng

~~~bash
git remote
git remote get-url origin
git remote get-url upstream
git remote show origin
git remote show upstream
~~~

Các lệnh `git remote show` có thể liên hệ server để đọc trạng thái, nên cần kết nối mạng và quyền đọc hợp lệ. Muốn chỉ kiểm tra URL lưu trong local config, hai lệnh `git remote get-url` là đủ.

Ví dụ đặt remote bằng SSH:

~~~bash
git remote add upstream git@bitbucket.org:team-platform/orders-api.git
~~~

Chỉ chạy **một** trong hai lệnh thêm `upstream` (HTTPS hoặc SSH). Nếu remote đã có, Git sẽ báo `remote upstream already exists`; khi đó **kiểm tra URL hiện tại** và, nếu thực sự sai, dùng:

~~~bash
git remote set-url upstream https://bitbucket.org/team-platform/orders-api.git
~~~

Không dùng `git remote add upstream` lần hai và không dùng `git remote rename origin upstream` để “đổi parent”: như vậy có thể mất tên remote đang trỏ fork, làm sai đích push.

### 5.2. So sánh ba địa chỉ dễ nhầm

| Tên/quan hệ | Ví dụ | Được tạo ở đâu? |
| --- | --- | --- |
| **Parent của fork trên Bitbucket** | `team-platform/orders-api` | Được Bitbucket quản lý khi bấm Fork |
| **Local remote `origin`** | `team-platform/orders-api-minh-fork` | Do `git clone` tạo khi clone **fork** |
| **Local remote `upstream`** | `team-platform/orders-api` | Do `git remote add upstream ...` tại máy local |

Nếu mở local repository trên **máy thứ hai**, `upstream` không tự theo sang máy đó: nó lưu trong `.git/config` của từng bản clone. Tương tự, xóa tên remote `upstream` trên máy **không tách quan hệ parent–fork** được Bitbucket quản lý.

## 6. Đồng bộ commit mới từ parent về fork

Sau vài ngày, repository parent có thể có commit mới trên nhánh `main`. Fork của bạn không nhất thiết được cập nhật tự động. Atlassian mô tả cách đồng bộ thủ công và đôi khi hiển thị thông báo **Sync** trong giao diện fork; có thể cập nhật bằng Git CLI để hiểu rõ dữ liệu.

### 6.1. Bước 1 — Fetch từ upstream

~~~bash
git fetch upstream
git branch -r
~~~

Đầu ra ví dụ:

~~~text
origin/HEAD -> origin/main
origin/main
upstream/main
~~~

`git fetch upstream` tải các ref và đối tượng Git từ parent, cập nhật remote-tracking refs như `upstream/main`. **Nó chưa merge vào branch đang làm** và chưa push gì tới fork. Đừng suy ra tên nhánh mặc định luôn là `main`: nếu parent dùng `master`, `develop` hay tên khác, hãy thay tương ứng.

### 6.2. Bước 2 — Cập nhật main local khi có thể fast-forward

Trước hết bảo đảm bạn **không có thay đổi chưa commit** để tránh nhầm trạng thái, rồi:

~~~bash
git status
git switch main
git merge --ff-only upstream/main
~~~

`--ff-only` chỉ cho phép di chuyển `main` theo lịch sử parent nếu không cần tạo merge commit và không cần viết lại lịch sử. Nếu Git báo `Not possible to fast-forward, aborting`, **lệnh đã dừng an toàn**: fork/main đã phân nhánh hoặc có commit riêng. Hãy kiểm tra nguyên nhân trước khi chọn merge/rebase theo quy định nhóm; không dùng `reset --hard` để “ép khớp” vì có thể mất commit chưa được đẩy.

Nếu cập nhật thành công, và bạn có quyền ghi lên fork, gửi phiên bản `main` về fork:

~~~bash
git push origin main
~~~

Lệnh này **push vào fork**. Nó không tạo PR, không thay đổi `upstream/main` và không ghi vào repository gốc.

> **Tình huống hay gặp:** Nếu `main` trong fork đã có commit riêng, phải xem diff và quyết định hợp nhất/rebase bằng quy trình nhóm. Với mã đang được review, hãy trao đổi với người sở hữu branch trước khi rebase vì có thể thay đổi commit hash. Không force-push nhánh chia sẻ nếu chưa thống nhất.

### 6.3. Bước 3 — Đồng bộ feature branch khi cần

Giả sử bạn đã tạo branch `docs/add-retry-note` và muốn lấy thay đổi mới từ parent:

~~~bash
git switch docs/add-retry-note
git merge upstream/main
git status
~~~

Nếu có conflict, Git sẽ yêu cầu xử lý; hãy xem tệp xung đột, sửa nội dung, chạy test và hoàn thành merge theo trạng thái Git. Thao tác này áp dụng commit mới của parent lên **feature branch local**, không tự cập nhật fork và không tự tạo PR.

Sau khi giải quyết xong và đã kiểm tra:

~~~bash
git push origin docs/add-retry-note
~~~

Đây là ví dụ **merge**. Một đội có thể chọn `git rebase upstream/main` để tạo lịch sử tuyến tính; cần hiểu rebase viết lại commit của branch feature và tác động đến PR trước khi áp dụng. Đối với người mới, cách merge thường dễ kiểm soát hơn khi branch đã chia sẻ.

### 6.4. Giải thích Sync trên giao diện Bitbucket

Theo tài liệu Atlassian, khi fork đi sau parent, Bitbucket Cloud có thể hiển thị thông báo tương tự `Sync (1 commit behind)`. Thao tác Sync liên quan tới **cập nhật fork trên Bitbucket**. Quy trình Git local giúp bạn thấy rõ ba bước độc lập:

1. `fetch upstream`: lấy dữ liệu parent về local.
2. `merge`: cập nhật branch local.
3. `push origin`: gửi branch local đã cập nhật lên fork.

Không cần thực hiện **cả Sync UI và merge/push thủ công** cho cùng cập nhật nếu không có lý do; làm trùng thao tác có thể gây khó hiểu về lịch sử. Dùng cách do nhóm quy định và kiểm tra trạng thái trước/sau.

## 7. Tạo nhánh trên fork rồi gửi pull request về parent

Sau khi fork `main` được đồng bộ, Minh làm việc với tài liệu mới trên một feature branch của fork.

### 7.1. Làm việc trong local clone

~~~bash
git switch main
git status

# Tạo branch mới từ main đã cập nhật.
git switch -c docs/add-retry-note

# Ví dụ thay đổi trên máy (Git Bash/macOS/Linux).
echo "Ghi chú: mô tả chính sách retry của API." > RETRY_NOTES.md
git add RETRY_NOTES.md
git commit -m "docs: add API retry note"

# Gửi branch mới lên fork và thiết lập tracking branch.
git push -u origin docs/add-retry-note
~~~

Điều kiện: bạn có quyền ghi **fork** và có thông tin xác thực HTTPS/SSH thích hợp. Lệnh `git push -u origin ...` đặt nhánh local theo dõi **`origin/docs/add-retry-note`** để những lần `git push`/`git pull` sau có thể dùng cấu hình tracking đó.

### 7.2. Tạo PR về repository gốc

1. Mở repository **fork** trên Bitbucket hoặc dùng chức năng **Create → Pull request**.
2. Chọn **Source repository**: `team-platform/orders-api-minh-fork`.
3. Chọn **Source branch**: `docs/add-retry-note`.
4. Chọn **Destination repository**: **repository gốc** `team-platform/orders-api`.
5. Chọn **Destination branch** theo chính sách, ví dụ `main`.
6. Ghi tiêu đề, lý do thay đổi, cách test và rủi ro; chọn reviewer có quyền.
7. Kiểm tra **Diff** và **Commits** xem chỉ chứa thay đổi mong muốn.
8. Chọn **Create pull request** rồi chờ code review, merge checks, Pipelines và người có quyền merge thực hiện.

~~~text
SOURCE                                      DESTINATION
team-platform/orders-api-minh-fork          team-platform/orders-api
└── docs/add-retry-note                     └── main
                \                           /
                 \____ Pull Request ______/
                        review + checks
                              |
                            merge
~~~

**PR không phải push vào parent.** Bạn gửi thay đổi lên fork rồi đề nghị nhóm sở hữu parent xét duyệt. Người có quyền merge với parent sẽ thực hiện hợp nhất sau khi các điều kiện được đáp ứng.

### 7.3. Những kết quả có thể xảy ra sau PR

- Reviewer yêu cầu sửa: commit thêm trên `docs/add-retry-note` và push lại lên `origin`; PR hiện có nhận cập nhật từ source branch.
- Parent có commit mới: fetch `upstream`, cập nhật feature branch theo chiến lược nhóm, kiểm tra build rồi push lại fork.
- PR được merge: parent có thay đổi trên branch đích; fork và local clone **không nhất thiết tự đồng bộ**, cần fetch/sync lại khi làm việc tiếp.
- PR chưa thể tạo: kiểm tra fork-parent relationship, quyền, đúng workspace, source/destination và thay đổi cross-workspace từ 01/07/2026.

## 8. Hai nghĩa khác nhau của từ upstream trong Git

Đây là phần dễ nhầm nhất khi học remote Git.

### 8.1. `upstream` là một **tên remote** do người dùng chọn

~~~bash
git remote add upstream https://bitbucket.org/team-platform/orders-api.git
git fetch upstream
~~~

Trong hai lệnh trên, `upstream` chỉ là **nhãn** cho URL parent. Bạn có thể đặt nhãn đó là `parent` hoặc `central`:

~~~bash
git remote add parent https://bitbucket.org/team-platform/orders-api.git
git fetch parent
~~~

Tên `upstream` trở thành **quy ước dễ hiểu** trong fork workflow nhưng **Git không bắt buộc** phải đặt tên như vậy. Nếu đã tạo `upstream` thì không tạo thêm `parent` trùng URL khi chưa có mục đích rõ.

### 8.2. *Upstream tracking branch* là nhánh local đang theo dõi

Khi thực hiện:

~~~bash
git push -u origin docs/add-retry-note
git branch -vv
~~~

Git có thể hiển thị:

~~~text
* docs/add-retry-note a1b2c3d [origin/docs/add-retry-note] docs: add API retry note
  main                d4e5f6a [origin/main] initial project version
~~~

Ở đây `origin/docs/add-retry-note` là **upstream tracking branch** của branch local. Nó **không phải** remote tên `upstream`. `-u` là viết tắt của `--set-upstream` (thiết lập tracking), chứ không có nghĩa đổi tên remote thành `upstream`.

| Câu hỏi | Câu trả lời |
| --- | --- |
| `git fetch upstream` đọc từ đâu? | Từ URL thuộc remote có **tên `upstream`**, thường là parent |
| `git push origin docs/add-retry-note` ghi vào đâu? | Remote có **tên `origin`**, thường là fork |
| `git branch -vv` hiển thị `[origin/docs/add-retry-note]` nghĩa là gì? | Branch local đang theo dõi một **remote-tracking branch** trên `origin` |
| `git remote add upstream ...` có tự thiết lập tracking branch không? | **Không** |
| `git push -u origin ...` có tạo fork trên Bitbucket không? | **Không**; nó chỉ push branch và cấu hình tracking |

Để kiểm tra upstream tracking branch của nhánh hiện tại:

~~~bash
git branch -vv
git rev-parse --abbrev-ref --symbolic-full-name "@{upstream}"
~~~

Dòng `@{upstream}` là cú pháp Git cho tracking branch; không nhất thiết có remote tên `upstream`. Nếu chưa cấu hình tracking, Git có thể báo `no upstream configured`. Dùng `git push -u origin TEN_NHANH` khi bạn chủ động muốn nhánh theo dõi phiên bản trên fork.

## 9. Xử lý các vấn đề phổ biến

| Tình huống | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Không thấy **Fork this repository** | Parent đặt `No forks`, không có quyền hoặc UI khác | Kiểm tra Repository settings → Forking; liên hệ admin |
| Không chọn được workspace cá nhân khi Fork | Quy định từ **01/07/2026** | Dùng fork cùng workspace với parent hoặc workflow branch |
| Fork có nhiều người xem hơn dự tính | Kế thừa user/group permissions từ parent | Rà soát Access level và Permissions ngay khi tạo |
| `git remote -v` chỉ hiện `origin` | `git clone` tự tạo origin; upstream chưa được thêm | Chạy `git remote add upstream URL_PARENT` sau khi kiểm tra đích |
| `remote upstream already exists` | Đã có remote cùng tên | `git remote get-url upstream`, nếu cần dùng `git remote set-url upstream URL_PARENT` |
| `origin` trỏ parent thay vì fork | Đã clone parent, không phải fork | Kiểm tra URL; nếu mục đích thực sự là fork, clone đúng fork hoặc sửa origin theo quy trình đã thống nhất |
| `git fetch upstream` báo `Repository not found` | URL parent sai, parent private hoặc không có quyền đọc | Sao chép đúng URL Clone, kiểm tra account và quyền Read |
| `git push upstream main` bị từ chối | Không có quyền ghi parent hoặc branch restrictions | Không push parent; dùng `git push origin TEN_NHANH` và PR |
| `git merge --ff-only upstream/main` thất bại | Nhánh local đã phân kỳ với parent | Kiểm tra commit riêng; chọn merge/rebase có chủ đích, không reset mạnh |
| `git branch -vv` hiển thị `origin/...` nhưng vẫn có remote upstream | Hai khái niệm upstream khác nhau | Kiểm tra `git remote -v` và tracking branch riêng |
| PR từ fork về parent không tạo được | Chọn nhầm repository/branch, fork-parent bị tách, thiếu quyền | Kiểm tra Source/Destination và chính sách fork cùng workspace |
| PR có diff ngoài ý muốn | Branch feature tạo từ trạng thái fork quá cũ hoặc chứa commit riêng | Fetch/đồng bộ parent, so sánh log và tạo branch sạch |
| Git hỏi mật khẩu/401 | Credential/token sai, dùng app password cũ | Dùng GCM/API token hoặc SSH theo quy định, không để secret trong URL |
| Pipeline trên fork gây rủi ro | Pipeline có thể chạy mã chưa được review; secrets/tích hợp riêng | Rà soát trigger, quyền deployment/runner và bí mật trước khi chạy |

Không cần dùng `git push --force`, `git reset --hard` hay thao tác **Detach fork** để chữa những lỗi cấu hình thông thường. **Detach fork** trong Bitbucket là thao tác một chiều, không thể hoàn tác; chỉ thực hiện khi có quyết định quản trị và hiểu tác động tới quan hệ PR.

## 10. Kiểm tra và thực hành

### Bài A — Đọc sơ đồ quan hệ

Cho tình huống:

~~~text
Parent repository: team-platform/payment-api
Fork repository:   team-platform/payment-api-qa-fork

Local git remote -v:
origin    https://bitbucket.org/team-platform/payment-api-qa-fork.git (fetch)
origin    https://bitbucket.org/team-platform/payment-api-qa-fork.git (push)
upstream  https://bitbucket.org/team-platform/payment-api.git (fetch)
upstream  https://bitbucket.org/team-platform/payment-api.git (push)
~~~

Hãy giải thích:

1. Nếu chạy `git fetch upstream`, dữ liệu đến từ repository nào?
2. Nếu chạy `git push origin feature/add-test`, dữ liệu được gửi tới repository nào?
3. Có thể kết luận người dùng có quyền `git push upstream main` chỉ nhờ dòng `(push)` không?
4. Xóa remote tên `upstream` khỏi local có làm mất quan hệ fork trên Bitbucket không?
5. Tạo PR hợp lệ về repository gốc thì source và destination cần là gì?

**Đáp án kỳ vọng:** (1) Parent `payment-api`; (2) fork `payment-api-qa-fork`; (3) không; (4) không; (5) source là branch của fork, destination là branch được chọn ở parent.

### Bài B — Cấu hình hai remote trên repository sandbox

**Yêu cầu chuẩn bị:** Một parent repository **sandbox** và một fork **cùng workspace**, không chứa thông tin nhạy cảm; quyền đọc parent, quyền ghi fork và Git/credential hợp lệ. Nếu chưa có các quyền đó, chỉ đọc/giải thích lệnh mà không thử ghi lên tài nguyên công ty.

~~~bash
# Lấy URL của fork từ nút Clone, ví dụ:
git clone https://bitbucket.org/team-platform/orders-api-minh-fork.git
cd orders-api-minh-fork

# Khi mới clone, xác định origin.
git remote -v

# Thêm parent của fork làm upstream.
git remote add upstream https://bitbucket.org/team-platform/orders-api.git

# Xác nhận quan hệ local.
git remote get-url origin
git remote get-url upstream

# Lấy branch/commit từ parent, không đổi working tree.
git fetch upstream
git branch -r
~~~

**Đầu ra cần có:** `origin` trỏ đến **fork**, `upstream` trỏ đến **parent** và có remote-tracking branch phù hợp. Tùy nhánh mặc định, kết quả có thể có `upstream/main` hoặc `upstream/master`.

### Bài C — Mô phỏng quy trình đóng góp

Trên sandbox đã xác minh quyền:

1. Đồng bộ nhánh chính của fork với parent theo hướng dẫn ở mục 6 nếu không có divergence.
2. Tạo branch `docs/fork-guide` trên fork; thêm một tệp Markdown nhỏ.
3. Commit với thông điệp `docs: add fork workflow note`.
4. `git push -u origin docs/fork-guide`; **không push upstream**.
5. Tạo PR từ fork/`docs/fork-guide` về parent/`main`.
6. Kiểm tra reviewer, Diff, Commits và trạng thái build; không merge nếu bài thực hành chỉ yêu cầu tạo PR.

Nếu nhóm không cho phép dùng fork, thay bài bằng **branch/PR trong repository sandbox được cấp Write**; không tự tìm cách vượt `No forks`.

### Checklist hoàn thành

- [ ] Tôi phân biệt **fork** (repository trên Bitbucket), **clone** (bản sao local), **branch** và **remote**.
- [ ] Tôi biết fork mới Bitbucket Cloud phải ở **cùng workspace với parent** từ 01/07/2026.
- [ ] Tôi biết kiểm tra privacy, quyền tạo fork và quyền kế thừa trước khi tạo.
- [ ] Tôi biết dùng **Clone** của fork và xác nhận `origin` qua `git remote -v`.
- [ ] Tôi biết thêm `upstream` trỏ parent và kiểm tra bằng `git remote get-url upstream`.
- [ ] Tôi hiểu `git fetch upstream` khác với `git push origin TEN_NHANH`.
- [ ] Tôi biết cách đồng bộ nhánh chính an toàn bằng `merge --ff-only` khi điều kiện phù hợp.
- [ ] Tôi phân biệt remote tên `upstream` và **upstream tracking branch**.
- [ ] Tôi biết cấu hình PR từ **fork/feature** về **parent/nhánh đích**.
- [ ] Tôi không nhầm việc có URL push với việc được phép push; luôn tuân thủ quyền và code review.

### Câu hỏi tự kiểm tra

1. Vì sao sau `git clone` một fork, `origin` thông thường trỏ fork chứ không trỏ repository gốc?
2. Có phải `git remote add upstream URL_PARENT` sẽ tạo fork mới trên Bitbucket không?
3. Khi `git fetch upstream` thành công, thay đổi đã xuất hiện trong working tree chưa?
4. Sau `git push -u origin docs/add-retry-note`, upstream tracking branch thường là nhánh nào?
5. Khi fork/main đã phân nhánh với parent/main, vì sao `git merge --ff-only upstream/main` có thể thất bại?
6. Tại sao phải kiểm tra inherited permissions và mức public/private của fork?
7. Khi parent branch có merge checks và Pipeline, PR từ fork cần thỏa những điều kiện gì?
8. Điều gì thay đổi đối với workflow cross-workspace forks từ 01/07/2026?

## Tài liệu tham khảo chính thức

- [Atlassian – Fork a repository](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/): Tạo fork, quyền kế thừa, policy và giới hạn cross-workspace fork có hiệu lực 01/07/2026.
- [Atlassian – Branch or fork your repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-or-fork-your-repository/): Khi nào dùng branch hoặc fork.
- [Atlassian – Set repository privacy and forking options](https://support.atlassian.com/bitbucket-cloud/docs/set-repository-privacy-and-forking-options/): Allow forks, Allow only private forks, No forks và ràng buộc workspace.
- [Atlassian – How to auto sync forked repositories in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/how-to-auto-sync-forked-repositories-in-bitbucket-cloud/): Đồng bộ fork từ parent qua upstream remote hoặc chức năng Sync.
- [Atlassian – Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/): Chọn source/destination và review PR.
- [Atlassian – Change the remote URL to your repository](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/): Kiểm tra URL HTTPS/SSH và sửa remote khi URL thay đổi.
- [Git – Working with Remotes](https://git-scm.com/book/en/v2/Git-Basics-Working-with-Remotes): Ý nghĩa `origin`, `git remote`, `git fetch` và `git push`.
- [Git – git-branch Documentation](https://git-scm.com/docs/git-branch): Ý nghĩa upstream tracking branch và `--set-upstream-to`.

> **Ghi nhớ:** Bitbucket quản lý **quan hệ fork → parent**, còn Git local quản lý **remote origin → fork** và **remote upstream → parent** theo cách bạn cấu hình. Hãy **fetch từ upstream, commit/push vào origin, rồi tạo PR về parent**; sau cùng tuân thủ quyền, review và kiểm tra build của nhóm.
