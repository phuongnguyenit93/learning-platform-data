# Tạo nhánh từ giao diện hoặc từ Git cục bộ

Trong một dự án có nhiều lập trình viên, thay đổi trực tiếp trên nhánh `main` dễ khiến mã chưa hoàn chỉnh xuất hiện trong luồng phát hành. **Nhánh Git (branch)** cho phép một người hoặc một nhóm phát triển tính năng, sửa lỗi và kiểm thử độc lập trên cùng một repository; sau khi được review qua **pull request (PR)**, thay đổi mới được tích hợp vào nhánh đích theo quy định.

Bài học thuộc chương **Nhánh và fork** của mô-đun **COLLABORATION_BITBUCKET**. Người học sẽ thực hành hai cách tạo nhánh: **từ giao diện Bitbucket** và **từ Git cục bộ**. Quy trình kết nối với workspace, repository, phân quyền, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật, để nhóm có thể tổ chức thay đổi mã và phát hành theo cách kiểm soát được.

**Điểm quan trọng nhất:** tạo branch trong giao diện Bitbucket khiến branch xuất hiện trên **remote repository**; tạo branch bằng `git switch -c` hoặc `git checkout -b` trên máy chỉ tạo **local branch**. Muốn các thành viên khác nhìn thấy local branch trong Bitbucket, phải **push branch lên remote**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt local branch, remote branch, remote-tracking branch, HEAD và upstream tracking.
2. Chọn đúng điểm bắt đầu (base branch/tag/commit) và quy tắc đặt tên nhánh.
3. Tạo branch từ giao diện **Bitbucket Cloud** và đưa branch đó về bản clone cục bộ.
4. Tạo branch bằng **Git CLI**, push lên Bitbucket và thiết lập upstream bằng `git push -u`.
5. Nhận diện các điểm khác biệt khi thao tác trên **Bitbucket Data Center**.
6. Kiểm chứng quyền push, branch restrictions, PR, Pipelines và xử lý sự cố thường gặp.

## 2. Branch là gì và tồn tại ở đâu?

Trong Git, branch là một **ref có tên trỏ đến một commit**. Khi commit mới trên branch, ref được cập nhật sang commit mới. Branch không phải là bản sao vật lý đầy đủ của cả repository và không mặc định đồng nghĩa với môi trường triển khai.

Ví dụ:

~~~text
A --- B --- C        main
          \
           D --- E   feature/APP-142-coupon

Trước khi có D và E:
main và feature/APP-142-coupon có thể cùng trỏ vào C.
Sau khi tạo commit D, E, chỉ ref của feature tiến lên E.
~~~

| Thuật ngữ | Ý nghĩa thực tế | Ví dụ |
| --- | --- | --- |
| Local branch | Nhánh trên bản clone Git ở máy làm việc | `feature/APP-142-coupon` |
| Remote | Tên kết nối đến một repository ở xa | `origin` trỏ về Bitbucket |
| Remote branch | Nhánh thực sự lưu trong repository ở Bitbucket | `feature/APP-142-coupon` trên server |
| Remote-tracking branch | Ref cục bộ ghi nhớ trạng thái nhánh của remote sau fetch | `origin/feature/APP-142-coupon` |
| HEAD | Vị trí Git đang checkout trong bản clone, thường gắn với local branch | `HEAD → feature/APP-142-coupon` |
| Upstream branch | Nhánh mà local branch theo dõi để xác định ahead/behind, pull/push theo cấu hình | `origin/feature/APP-142-coupon` |
| Default branch | Nhánh được Bitbucket xem là mặc định cho repository | Thường là `main`, nhưng có thể khác |
| Base / branch from | Commit hoặc nhánh làm mốc tạo nhánh mới | `origin/main` hoặc `origin/develop` |

**`origin/main` không phải là `main` cục bộ.** `origin/main` được cập nhật khi fetch từ remote; `main` cục bộ có thể cũ hoặc chứa các commit riêng chưa push. Khi cần tạo feature từ trạng thái Bitbucket mới nhất, nên `git fetch origin` và chỉ rõ `origin/main` làm điểm bắt đầu.

### Tạo branch khác với tạo fork

- **Branch:** một nhánh trong **cùng repository**, thường dùng khi thành viên có quyền làm việc trên repo đó.
- **Fork:** một repository riêng được tạo từ repository nguồn; phù hợp luồng đóng góp cần tách quyền sở hữu hoặc khi không có quyền push trực tiếp vào repo nguồn.
- Cả hai có thể đưa thay đổi trở lại qua pull request, nhưng **quyền, URL remote và nguồn PR** khác nhau.

Bài này tập trung vào **tạo branch trong cùng repository**. Không tạo fork nếu chỉ cần một nhánh feature và đã có quyền phù hợp để push vào repository chung.

## 3. Kiểm tra trước khi tạo nhánh

### 3.1. Xác minh repository và quyền

Với repository **private**:

- Có quyền **Read** để clone/fetch/xem mã.
- Cần quyền **Write** phù hợp để đẩy branch lên remote; các **branch restrictions** có thể hạn chế tạo, push hoặc thao tác với pattern cụ thể.
- Cần quyền tương ứng và đáp ứng chính sách để mở PR, phê duyệt hoặc merge; **Write không mặc nhiên vượt qua merge checks**.
- Muốn chỉnh branching model hoặc branch restrictions, thường phải có vai trò **repository/project admin** theo cấu hình Bitbucket.

Không cấp Admin chỉ để giúp một người tạo nhánh. Nếu người dùng không push được, kiểm tra chính sách nhánh và quyền repository trước khi mở rộng quyền.

### 3.2. Kiểm tra bản clone hiện tại

Tại terminal trong thư mục dự án:

~~~bash
git --version
git status --short --branch
git remote -v
git branch -a
git branch --show-current
~~~

- `git status` cho biết file chưa commit và nhánh hiện tại. Nếu đang có thay đổi dở dang, cần xác định chúng có thuộc công việc mới hay không trước khi chuyển branch.
- `git remote -v` cho biết địa chỉ Bitbucket cho fetch/push; `origin` chỉ là tên mặc định thông thường.
- `git branch -a` liệt kê local và remote-tracking branches; danh sách có thể cũ nếu chưa fetch.
- `git branch --show-current` có thể rỗng khi HEAD đang ở trạng thái detached.

Để cập nhật dữ liệu từ Bitbucket mà **chưa merge** vào nhánh đang làm:

~~~bash
git fetch origin
git log -1 --oneline origin/main
~~~

Các ví dụ giả định repo có remote `origin` và default branch tên `main`. Nếu nhóm dùng `develop`, `master` hoặc tên khác, phải thay theo **branch đích thực tế** của repository. Không dùng `git reset --hard` hay `git clean` để chuẩn bị bài tập vì chúng có thể làm mất công việc cục bộ.

### 3.3. Chọn branch gốc trước khi tạo

| Nhiệm vụ | Điểm bắt đầu thường gặp | Nhánh dự định tạo |
| --- | --- | --- |
| Tính năng mới trên luồng tích hợp đơn giản | `main` mới nhất | `feature/APP-142-coupon` |
| Tính năng trong nhóm áp dụng Gitflow | `develop` | `feature/APP-142-coupon` |
| Sửa lỗi cho bản phát hành đang chuẩn bị | `release/2.4` | `bugfix/APP-183-tax` |
| Sửa sự cố khẩn ở production | Nhánh/tag production phù hợp | `hotfix/APP-205-login` |
| Thử nghiệm có thể bỏ | Base do nhóm quy định | `experiment/cache-v2` |

**Phải thống nhất cả source và target của PR.** Tạo branch từ `release/2.4` nhưng mở PR vào `main` có thể mang theo những commit ngoài phạm vi dự kiến. Branching model của Bitbucket giúp gợi ý loại và tiền tố, nhưng không thay cho việc kiểm tra base đúng.

## 4. Đặt tên branch rõ ràng và hợp lệ

Nên dùng tiền tố thể hiện ý nghĩa, mã ticket và mô tả ngắn, không có khoảng trắng:

~~~text
feature/APP-142-coupon
bugfix/APP-183-tax-rounding
hotfix/APP-205-login
release/2.4.0
chore/update-dependencies
~~~

Bitbucket Cloud cho phép cấu hình **branching model** để gợi ý loại nhánh như feature, bugfix, release và hotfix, với các prefix tương ứng. Tại workspace/project/repository, cấu hình có thể kế thừa hoặc được quản trị theo quyền cấp phù hợp. Prefix là **quy ước quản trị**, không phải cú pháp Git bắt buộc cho mọi repository.

### Những quy tắc cần nhớ

- Dùng chữ cái, số, dấu gạch ngang, gạch dưới, dấu chấm và dấu gạch chéo khi phù hợp; ưu tiên tên bắt đầu bằng chữ cái.
- Không dùng khoảng trắng, dấu `:`, `?`, `*`, `[`, dấu ngã `~`, dấu mũ `^`, chuỗi `..` hay `@{`: chúng vi phạm quy tắc Git ref hoặc gây khó khi sử dụng shell.
- Không đặt tên tiết lộ dữ liệu nhạy cảm, khóa bí mật hoặc thông tin cá nhân.
- Tránh trùng tên hiện có trên remote và tránh khác biệt chỉ ở chữ hoa/chữ thường nếu nhóm làm việc trên nhiều hệ điều hành.
- Tên nhánh dạng `feature` có thể xung đột với namespace `feature/...` theo quy tắc ref Git; xem lại khi gặp lỗi `cannot lock ref`.
- Bitbucket có thể **chuẩn hóa ký tự** khi tạo nhánh qua giao diện/Jira. Kiểm tra tên nhánh thực tế sau khi tạo, rồi dùng **đúng tên đó** trong lệnh Git.

Kiểm tra nhanh trước khi tạo trong Git:

~~~bash
git check-ref-format --branch feature/APP-142-coupon
~~~

Lệnh này kiểm tra cú pháp Git ref, **không xác nhận** nhánh đã tồn tại trên Bitbucket, người dùng có quyền push hay chính sách đặt tên của tổ chức đã được đáp ứng.

## 5. Cách A — Tạo nhánh từ giao diện Bitbucket Cloud

Phù hợp khi nhóm muốn chọn **branch type** theo cấu hình dự án, tạo nhánh gắn với công việc Jira hoặc không muốn gõ lệnh Git để tạo ref trên server.

### 5.1. Tạo branch từ repository

1. Đăng nhập Bitbucket Cloud tại `bitbucket.org`, mở đúng **workspace → repository**.
2. Chọn nút **Create** của repository.
3. Chọn **Branch** trong nhóm **This repository**.
4. Nếu có **Branching model**, chọn **Type** (ví dụ **Feature**); nếu giao diện cho chọn nguồn **Branch from**, chọn đúng nhánh/tag gốc theo workflow. Kiểm tra branch nguồn được đề xuất trước khi lưu.
5. Nhập phần tên, ví dụ `APP-142-coupon` để tạo tên thực tế theo prefix `feature/`, hoặc nhập tên đầy đủ theo cách giao diện yêu cầu.
6. Chọn **Create**. Nếu tên bị trùng hoặc vi phạm quy tắc, điều chỉnh và thử lại.
7. Mở **Branches** hoặc **Source → branch selector**, xác nhận branch mới xuất hiện và kiểm tra **commit đầu nhánh** đúng với điểm bắt đầu.

Giao diện Atlassian có thể hiển thị thao tác tương đương từ trang **Branches → Create branch** hoặc từ Jira Software đã tích hợp. Tài liệu hiện hành của Bitbucket Cloud mô tả lối vào **Create → Branch**; hãy dùng đúng menu trên workspace đang vận hành.

**Sau bước này branch đã được tạo ở Bitbucket**, nhưng máy của bạn chưa tự có local branch mới; cần checkout ở mục 6 để sửa và commit mã.

### 5.2. Ví dụ chọn nhánh đích

Giả sử Bitbucket có `main` và `develop`. Nhóm quy định feature bắt đầu từ `develop`:

~~~text
Repository: checkout-api
Branch type: Feature
Branch from: develop
Branch name: APP-142-coupon
Tên sau khi tạo: feature/APP-142-coupon
~~~

Nếu không có trường `Branch from` trong biểu mẫu Cloud hiện tại, xem quy tắc của branching model và nhánh phát triển mà giao diện đã chọn. Trường hợp bắt buộc tạo từ một commit/base cụ thể mà giao diện không hỗ trợ, hãy dùng **Git CLI với start-point rõ ràng** ở mục 7.

### 5.3. Kiểm tra branch vừa tạo trên server

Trong bản clone đã có remote tương ứng:

~~~bash
git ls-remote --heads origin feature/APP-142-coupon
~~~

Nếu command trả về một SHA và tên ref `refs/heads/feature/APP-142-coupon`, branch đã tồn tại trên remote mà bạn truy cập. Đây chỉ là kiểm tra **đọc**; chưa chứng minh quyền push.

## 6. Lấy branch được tạo trên giao diện về Git cục bộ

**Tình huống:** branch `feature/APP-142-coupon` đã được tạo trong Bitbucket Cloud, và trên máy đã có clone repository `checkout-api`.

Trước khi chuyển branch, xem `git status` để tránh vô tình mang thay đổi chưa commit từ công việc khác sang branch này.

~~~bash
# Cập nhật refs từ Bitbucket, không tự merge vào branch hiện tại
git fetch origin

# Xác nhận branch remote-tracking đã hiện diện
git branch -r

# Tạo local branch mới và track đúng remote branch đã tạo trên UI
git switch --track origin/feature/APP-142-coupon

# Kiểm tra branch hiện tại và upstream
git status --short --branch
git branch -vv
~~~

`git switch --track origin/feature/APP-142-coupon` chỉ phù hợp khi **local branch cùng tên chưa tồn tại**. Nó tạo local branch và đặt upstream là remote-tracking branch được chỉ định. Trên Git phiên bản cũ, dùng:

~~~bash
git fetch origin
git checkout -b feature/APP-142-coupon --track origin/feature/APP-142-coupon
~~~

Nếu local branch **đã tồn tại**, không chạy lại `-b` hoặc `--track` để tạo trùng. Có thể dùng:

~~~bash
git switch feature/APP-142-coupon
git branch -vv
~~~

Nếu nhánh local đã tồn tại nhưng chưa có upstream, sau khi kiểm tra nguồn gốc và trạng thái branch:

~~~bash
git branch --set-upstream-to=origin/feature/APP-142-coupon feature/APP-142-coupon
~~~

**Lưu ý:** đặt upstream **không tự hợp nhất hai lịch sử** và không tự ghi đè commit. Nếu local branch có commit khác remote, phải so sánh và xử lý qua Git/PR theo chính sách của nhóm.

### Sau khi có local branch, sửa và push mã

Ví dụ sửa file `src/coupon.ts` (giả định file thật sự tồn tại):

~~~bash
git status
git add src/coupon.ts
git diff --cached
git commit -m "feat: implement coupon validation"
git push
~~~

`git push` không có đối số hoạt động theo cấu hình tracking/push.default của Git; với branch được tạo từ UI và checkout theo `--track`, upstream thường đã đúng. Để tường minh và không phụ thuộc cấu hình, có thể dùng:

~~~bash
git push origin feature/APP-142-coupon
~~~

Sau khi push, trở lại **Bitbucket → Branches/Commits** để xác minh commit mới thực sự xuất hiện trên branch tính năng, không phải trên `main`.

## 7. Cách B — Tạo branch ngay trên Git cục bộ

Phù hợp khi lập trình viên đang ở terminal/IDE, muốn chọn chính xác base commit hoặc muốn bắt đầu ngay trong bản clone. Có thể dùng cho **Bitbucket Cloud và Data Center**, vì thao tác tạo local branch là của Git.

### 7.1. Tạo branch từ trạng thái remote mới nhất

Giả sử repository đã được clone, remote tên `origin`, nhánh tích hợp là `main`:

~~~bash
# 1. Kiểm tra thay đổi chưa commit và remote hiện tại
git status --short --branch
git remote -v

# 2. Cập nhật thông tin commit/branch từ Bitbucket
git fetch origin

# 3. Tạo và chuyển sang local branch mới từ đầu origin/main
git switch -c feature/APP-142-coupon origin/main

# 4. Xác minh tên nhánh và commit đầu
git branch --show-current
git log -1 --oneline
git status --short --branch
~~~

`git switch -c` vừa tạo branch **vừa chuyển HEAD** sang branch đó. Mốc `origin/main` chỉ rõ **remote-tracking ref sau fetch**, tránh dùng local `main` đã cũ. Nếu tổ chức dùng `develop` làm nhánh tích hợp, thay bằng `origin/develop`.

**Đặc điểm ở thời điểm này:** branch chỉ có **trên máy đang làm việc**. Atlassian chưa thấy branch mới trong Bitbucket; đồng đội không thể fetch branch đó từ server.

### 7.2. Chỉnh sửa, commit và publish branch

~~~bash
# Thay đổi mã bằng editor/IDE trước khi chạy
git status

# Chỉ stage đúng file trong phạm vi công việc
git add src/coupon.ts tests/coupon.test.ts
git diff --cached

# Tạo commit local
git commit -m "feat: add coupon validation and tests"

# Publish branch mới và thiết lập upstream
git push -u origin feature/APP-142-coupon
~~~

Những file trên là minh họa, lệnh `git add` sẽ thất bại nếu file không tồn tại; chọn đúng file thật trong repository. `git push -u origin <branch>` tạo/cập nhật branch trên Bitbucket theo quyền được cấp và đặt **upstream** để những lần làm việc sau có thể dùng `git push`, `git pull` theo cấu hình hiện hành.

**Chi tiết dễ nhầm:** vì tạo branch từ `origin/main`, Git có thể tự chọn `origin/main` làm upstream ban đầu theo `branch.autoSetupMerge`. Lệnh **`git push -u origin feature/APP-142-coupon`** sẽ thiết lập lại upstream thành **`origin/feature/APP-142-coupon`**, đúng với branch tính năng vừa công bố.

Kiểm tra:

~~~bash
git branch -vv
git status --short --branch
git ls-remote --heads origin feature/APP-142-coupon
~~~

Kỳ vọng:

~~~text
* feature/APP-142-coupon <SHA> [origin/feature/APP-142-coupon] feat: ...
~~~

Kết quả thực tế có thể có ký tự, thông tin ahead/behind hoặc tên commit khác. Điều cần xác minh là **upstream trỏ đến chính branch tính năng trên origin** và remote có ref tương ứng.

### 7.3. Không cần tạo commit mới để publish branch

Với một branch được tạo từ `origin/main` nhưng chưa có commit riêng, về mặt Git bạn vẫn có thể tạo ref trên remote:

~~~bash
git push -u origin feature/APP-142-coupon
~~~

Branch remote sẽ trỏ đến **cùng commit gốc**. Vì vậy, trong PR có thể **chưa có diff** cho đến khi bạn tạo và push commit thay đổi. Không phải mọi quy trình cần publish branch trống ngay; nhóm có thể chờ đến khi có commit đầu tiên.

### 7.4. Tương đương cho phiên bản Git cũ

Nếu Git chưa hỗ trợ `switch`, dùng:

~~~bash
git fetch origin
git checkout -b feature/APP-142-coupon origin/main
git push -u origin feature/APP-142-coupon
~~~

**Không dùng `git checkout -B` hoặc `git switch -C`** để xử lý tên branch đã tồn tại một cách tùy tiện: chúng có thể đặt lại branch theo start-point và làm commit local khó tìm lại. Nếu Git báo branch exists, hãy kiểm tra branch đó trước.

## 8. So sánh hai cách tạo nhánh

| Tiêu chí | Tạo trong giao diện Bitbucket | Tạo bằng Git cục bộ |
| --- | --- | --- |
| Nơi nhánh xuất hiện ngay sau thao tác | **Remote** repository trên Bitbucket | **Local** clone của người thao tác |
| Làm việc với file trên máy | Phải fetch và checkout/switch branch về máy | Có thể sửa file ngay trên local branch |
| Chọn điểm bắt đầu | Theo branching model và tùy chọn UI | Tường minh theo `origin/main`, tag hoặc commit SHA |
| Quy ước tên | UI có thể gợi ý prefix/chuẩn hóa tên | Người dùng nhập đúng tên Git, tự tuân thủ quy ước |
| Bước để đồng đội nhìn thấy branch | Đã có trên server; đồng đội fetch | Phải `git push -u origin <branch>` |
| Upstream trên local | Đặt khi checkout/track branch remote | Đặt với `git push -u` khi publish |
| Phù hợp | Người muốn quản trị qua GUI, chọn loại nhánh hoặc bắt đầu từ Jira | Người dùng CLI/IDE, cần kiểm soát start-point chính xác |
| Rủi ro điển hình | Tạo từ sai branch, local chưa fetch, tên được chuẩn hóa ngoài dự kiến | Tạo từ local main cũ, quên push, tracking sai |

Cả hai tạo **Git branch bình thường**. Một branch được tạo qua GUI không khác về bản chất Git so với branch được tạo qua terminal nếu cùng commit đầu, cùng tên và cùng remote repository.

## 9. Khác biệt với Bitbucket Data Center

Bitbucket Data Center dùng cấu trúc **instance → project → repository** và có thể được doanh nghiệp tự triển khai trên mạng nội bộ. Quy trình Git local ở mục 7 vẫn áp dụng, nhưng URL clone, đăng nhập, branch permissions và giao diện quản trị phụ thuộc phiên bản/thiết lập Data Center.

Để tạo branch từ GUI trên Data Center:

1. Mở đúng **project → repository** trên instance Bitbucket Data Center.
2. Chọn **Create branch** trong thanh bên repository.
3. Chọn **Branch type** nếu branching model đã bật. Có thể chọn **Custom** theo cấu hình khi muốn loại nhánh khác.
4. Xác định **Branch from**: một branch hoặc tag, ví dụ `develop`.
5. Nhập **Branch name**, kiểm tra prefix được sinh bởi branching model.
6. Chọn **Create branch** và xác nhận trang nguồn mã hiển thị branch mới.
7. Trên bản clone cục bộ, thực hiện `git fetch origin` rồi `git switch --track origin/<tên-branch>` nếu branch local chưa tồn tại.

Khả năng chọn **Branch from** là điểm quan trọng trong hướng dẫn Data Center; nếu cùng tên nhánh nhưng chọn tag phát hành khác làm base, lịch sử PR sẽ không giống nhau. Ngoài ra, Data Center có thể sử dụng **branch permissions** kế thừa từ project, plugin hook hoặc yêu cầu tên nhánh do quản trị viên đặt.

**Branching model** ở Data Center có thể cấu hình tại **Project settings → Branches** hoặc **Repository settings → Branches** tùy phạm vi. Người chỉ cần tạo branch thường không cần quyền chỉnh model.

## 10. Kết nối branch với pull request, code review và CI/CD

### 10.1. Quy trình từ branch đến PR

~~~mermaid
flowchart TD
    A["Chọn base branch và quy tắc đặt tên"] --> B{"Tạo branch ở đâu?"}
    B -->|"Bitbucket UI"| C["Tạo remote branch rồi fetch/checkout local"]
    B -->|"Git local"| D["git switch -c từ origin/main"]
    C --> E["Sửa file, commit và push"]
    D --> E
    E --> F["Branch có commit trên Bitbucket"]
    F --> G["Mở PR: feature → main/develop"]
    G --> H["Review + build/Pipelines + merge checks"]
    H --> I{"Đạt chính sách?"}
    I -->|"Chưa"| J["Sửa trên feature, push và review tiếp"]
    J --> H
    I -->|"Có"| K["Merge theo quyền và chính sách"]
~~~

Quy trình gợi ý:

1. Xác định nhánh đích từ đầu, ví dụ `main`.
2. Tạo branch feature từ base phù hợp.
3. Thay đổi và commit ở branch feature; push lên Bitbucket.
4. Mở **Pull request** với **Source = feature/APP-142-coupon**, **Destination = main**.
5. Reviewer đọc diff, bình luận hoặc yêu cầu sửa; CI chạy test.
6. Chỉ merge khi đủ phê duyệt, kết quả build và các điều kiện được cấu hình.

Trong Bitbucket Cloud, có **branch restrictions** để giới hạn push/merge trên `main`; **merge checks** cho các điều kiện review/build. Khả năng **bắt buộc** toàn bộ merge checks phụ thuộc gói (đặc biệt Premium). Không xem một lời cảnh báo “chưa đủ approvals” là rào chắn cưỡng chế nếu chính sách gói chưa hỗ trợ.

### 10.2. Pipelines chạy khi nào?

**Bitbucket Pipelines** là CI/CD tích hợp trên **Bitbucket Cloud**, có thể cấu hình điều kiện theo branch, PR và trigger khác trong file `bitbucket-pipelines.yml`. Ví dụ dự án Node.js có `package-lock.json` và script `npm test`:

~~~yaml
image: node:22

pipelines:
  branches:
    'feature/*':
      - step:
          name: Test feature branch
          script:
            - npm ci
            - npm test
  pull-requests:
    '**':
      - step:
          name: Validate pull request
          script:
            - npm ci
            - npm test
~~~

Ví dụ `feature/*` phù hợp convention một cấp như `feature/APP-142-coupon`; nếu nhóm dùng cấu trúc nhánh nhiều cấp, phải kiểm tra cú pháp wildcard theo tài liệu Pipelines. Cần **bật Pipelines** trên repo và có quyền/cấu hình phù hợp. Tạo branch **chỉ ở Git local** chưa gửi sự kiện push tới Bitbucket; pipeline dựa trên sự kiện push sẽ chỉ được xét sau khi branch/commit xuất hiện trên server. Tạo branch ở GUI cũng không tự bảo đảm một pipeline build được kích hoạt nếu không có trigger phù hợp.

### 10.3. Webhook, runner và trách nhiệm bảo mật

- **Webhook** thường phát sự kiện từ Bitbucket cho CI/bot; kiểm tra server nhận đúng repository, branch, payload và event filter.
- **Self-hosted runner** của Cloud chạy các bước Pipelines ở hạ tầng riêng; runner không thay thế branch, không tự cấp quyền Git và không chuyển repository Cloud thành tự lưu trữ.
- Với **Jenkins/Bamboo**, phải cấu hình job để nhận diện branch mới (multibranch scan, webhook hoặc trigger theo công cụ) rồi trả build status về PR nếu workflow yêu cầu.
- Không đưa token, secret hoặc thông tin nhạy cảm vào **tên branch, commit message hoặc file cấu hình đã commit**. Quyền branch và merge checks không thể bảo vệ secret đã bị push lên Git history.

## 11. Cách kiểm tra branch đã tạo đúng

| Cần xác minh | Câu lệnh / vị trí | Kỳ vọng |
| --- | --- | --- |
| Local đang đứng trên branch nào? | `git branch --show-current` | `feature/APP-142-coupon` |
| Local có thay đổi ngoài dự kiến? | `git status --short --branch` | Thay đổi trong phạm vi tác vụ |
| Branch bắt đầu từ commit nào? | `git merge-base origin/main HEAD` và `git log --graph` | Mốc chung phù hợp với base đã chọn |
| Remote đã có branch chưa? | `git ls-remote --heads origin feature/APP-142-coupon` | Có ref `refs/heads/feature/APP-142-coupon` |
| Upstream đã đúng? | `git branch -vv` | Trỏ `origin/feature/APP-142-coupon` |
| Branch hiển thị trên Bitbucket? | **Branches** / **Source branch selector** | Tên và commit đúng |
| Nội dung branch so với base? | `git diff --stat origin/main...HEAD` | Chỉ những file dự kiến |
| CI có chạy? | **Pipelines** hoặc job CI bên ngoài | Build cho commit/push tương ứng |
| Có thể mở PR đúng chiều? | **Pull requests → Create pull request** | Source feature, destination main/develop |
| Nhánh main được bảo vệ? | **Repository settings → Branch restrictions** | Không được push trái chính sách |

Lưu ý: `git merge-base origin/main HEAD` cho biết một tổ tiên chung, **không tự chứng minh** branch được tạo từ base đúng ở thời điểm ban đầu nếu lịch sử đã merge/rebase. Cần kết hợp thông tin commit và quy trình làm việc. Khi kiểm tra diff, `git diff origin/main...HEAD` so sánh từ merge base đến feature; nó khác với `git diff origin/main HEAD` là so sánh hai snapshot hiện tại.

## 12. Các sự cố thường gặp

| Lỗi / triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `fatal: not a git repository` | Terminal đang ở thư mục không chứa Git checkout | Chuyển vào đúng thư mục đã clone; kiểm tra repo |
| `fatal: invalid reference: origin/main` | Chưa fetch, remote sai hoặc nhánh mặc định tên khác | `git remote -v`, `git fetch origin`, `git branch -r` |
| `a branch named ... already exists` | Local branch đã tồn tại | Xem `git branch` và `git switch <branch>`, không force-create |
| `cannot lock ref ... exists` | Xung đột namespace nhánh như `feature` và `feature/xxx` | Kiểm tra tên ref hiện có; chọn tên mới theo quy ước |
| `git switch` bị từ chối vì local changes | Đổi branch có thể làm ghi đè file chưa commit | Xem `git status`, commit đúng phạm vi hoặc stash có chủ đích |
| Branch tạo local không hiện trên Bitbucket | Chưa push hoặc push nhầm remote | `git remote -v`, `git push -u origin <branch>` |
| Branch tạo trong UI nhưng không hiện ở local | Chưa fetch hoặc xem sai remote | `git fetch origin` rồi `git branch -r` |
| `Permission denied (publickey)` | SSH key/tài khoản không được xác thực | Xác nhận SSH key và quyền repo; kiểm tra host key an toàn |
| HTTPS báo authentication failed | Token/credential thiếu, hết hạn hoặc helper sai | Dùng cơ chế xác thực Bitbucket hiện hành, không dán token vào log |
| `pre-receive hook declined` / push bị từ chối | Branch restrictions, hooks hoặc quy tắc tên | Xem thông báo server và quy định repo, không bỏ qua policy |
| `rejected (non-fast-forward)` | Remote branch đã tiến lên hoặc tạo trùng tên với lịch sử khác | Fetch, so sánh commit, trao đổi đồng đội; không force push tùy tiện |
| `fatal: The current branch has no upstream branch` | Chưa thiết lập tracking | `git push -u origin <branch>` nếu muốn publish; hoặc thiết lập upstream đã có |
| Push thành công nhưng PR không thấy thay đổi | Branch chưa có commit riêng hoặc chọn sai source/destination | Kiểm tra `git log`, `git diff` và hướng PR |
| Pipeline không chạy | Branch chỉ mới ở local hoặc pattern trigger không khớp | Push lên server; xem `bitbucket-pipelines.yml` và trạng thái Pipelines |
| PR không merge được | Branch restrictions, reviewer, build hoặc merge checks chưa đạt | Xem điều kiện thực tế; sửa mã và hoàn tất quy trình |

**Không dùng `git push --force`, `git switch -C` hoặc `git reset --hard` để chữa lỗi tạo branch theo thói quen.** Những lệnh này có thể ghi đè tham chiếu/đánh mất trạng thái cục bộ; hãy xác định chính xác lỗi trước.

## 13. Hoàn tất công việc và dọn nhánh an toàn

Sau khi PR được merge, nếu repository/nhóm cho phép, có thể chọn **Delete source branch** trong thao tác merge hoặc xóa branch trên trang **Branches**. Việc xóa branch trên Bitbucket **không tự xóa local branch** trên máy lập trình viên.

Với một branch đã được xác nhận merge và không còn công việc chưa push:

~~~bash
# Chuyển khỏi branch muốn xóa
git switch main

# Cập nhật thông tin remote, dọn các ref tracking đã bị xóa trên server
git fetch --prune origin

# Xóa local branch đã được merge nếu Git xác nhận an toàn
git branch -d feature/APP-142-coupon
~~~

`git branch -d` chỉ xóa local branch nếu Git cho rằng nó đã được merge theo tiêu chí kiểm tra tương ứng; với **squash merge**, Git có thể không nhận ra ancestry là đã merge dù thay đổi đã ở nhánh đích. Trong trường hợp đó, **kiểm tra lại commit và PR** trước khi quyết định có cần xóa branch bằng cơ chế khác. Đừng dùng `-D` một cách tự động.

Nếu còn branch trên server và bạn có quyền xóa:

~~~bash
# Chỉ chạy sau khi xác minh branch đã merge và đúng repository
git push origin --delete feature/APP-142-coupon
~~~

Đây là thao tác **xóa remote branch**, khác hoàn toàn `git branch -d`. Branch restrictions có thể chặn xóa một số branch; hãy tuân thủ chính sách bảo vệ.

## 14. Bài tập thực hành: cùng một mục tiêu, hai cách làm

**Bối cảnh:** nhóm phát triển ứng dụng đặt hàng có repository private `shop-team/order-api`, nhánh tích hợp `main` và yêu cầu mỗi tính năng phải đi qua PR, một lượt code review và build thành công. Người học có quyền Read/Write repo nhưng không có quyền admin. Nhiệm vụ là tạo `feature/ORD-315-order-note` từ trạng thái `main` mới nhất, thêm kiểm thử rồi mở PR về `main`.

### Phương án A — Tạo qua giao diện

1. Mở repo **order-api** trong workspace **shop-team**.
2. Chọn **Create → Branch**; chọn Feature và nguồn `main` theo thiết lập.
3. Nhập `ORD-315-order-note`, tạo branch và xác minh tên đầy đủ.
4. Ở máy local chạy:

~~~bash
git fetch origin
git switch --track origin/feature/ORD-315-order-note
git status --short --branch
~~~

5. Sửa code và test trên branch mới, review diff staged, commit, push:

~~~bash
git add src/order.ts tests/order.test.ts
git diff --cached
git commit -m "feat: support order notes"
git push origin feature/ORD-315-order-note
~~~

### Phương án B — Tạo từ Git local

1. Đảm bảo đang trong bản clone đúng repo và không có thay đổi chưa xử lý:

~~~bash
git remote -v
git status --short --branch
git fetch origin
git switch -c feature/ORD-315-order-note origin/main
~~~

2. Sửa và kiểm thử trong editor; sau đó:

~~~bash
git add src/order.ts tests/order.test.ts
git diff --cached
git commit -m "feat: support order notes"
git push -u origin feature/ORD-315-order-note
git branch -vv
~~~

3. Trở lại Bitbucket → **Branches**, xác nhận branch đã xuất hiện. Mở PR **feature/ORD-315-order-note → main** và kiểm tra reviewer/build.

**Lưu ý:** các đường dẫn tệp là ví dụ, cần thay bằng file thật của project và chạy test thực tế. Không thực hiện cả hai phương án với **cùng tên branch** trong cùng repository tại cùng thời điểm: phương án A đã tạo nhánh remote, phương án B tạo nhánh mới cùng tên có thể dẫn đến xung đột hoặc upstream trỏ sai. Hãy chọn một phương án cho một lần thực hành, hoặc dùng hai tên branch riêng.

### Tiêu chí hoàn thành

- Nhánh được tạo từ commit `main` dự kiến.
- Local đang ở đúng feature branch và upstream là `origin/feature/ORD-315-order-note`.
- Commit mới xuất hiện trên Bitbucket, không được push vào `main`.
- PR chọn đúng source/destination; reviewer nhìn thấy code diff và kết quả test.
- Branch restrictions và merge checks được giữ nguyên; không dùng quyền admin để bỏ qua quy trình.

## 15. Câu hỏi tự kiểm tra

1. Bạn tạo `feature/search` bằng nút Create trên Bitbucket. Vì sao `git branch` ở máy chưa hiện tên này?
2. Bạn chạy `git switch -c feature/search origin/main` nhưng không push. Thành viên khác có fetch được `feature/search` từ Bitbucket không?
3. Tác dụng cụ thể của `-u` trong `git push -u origin feature/search` là gì?
4. Vì sao tạo feature từ `origin/main` sau `git fetch` thường an toàn hơn từ local `main` đã lâu chưa cập nhật?
5. Repo có branch protections với `main`. Quyền Write có đủ để push trực tiếp `main` không?
6. PR hiển thị “No changes”. Những nguyên nhân khả dĩ là gì?
7. Sự khác biệt chính giữa branch và fork khi người đóng góp không có quyền push vào repo nguồn?
8. Xóa branch trên Bitbucket có tự xóa local branch không?

**Gợi ý đáp án:** (1) branch mới có trên remote, local cần fetch và switch/checkout; (2) không; (3) publish branch và đặt upstream theo dõi `origin/feature/search`; (4) local `main` có thể cũ, còn `origin/main` vừa cập nhật phản ánh remote; (5) không nếu branch restrictions chặn; (6) chưa có commit khác base, commit chưa push, hoặc chọn nhầm source/destination; (7) fork là repository riêng với quyền sở hữu khác, branch nằm trong cùng repo; (8) không, phải dọn local branch riêng khi an toàn.

## 16. Checklist và tài liệu tham khảo

**Checklist trước khi mở PR**

- [ ] Đã xác định đúng workspace, repository, remote và quyền Read/Write.
- [ ] Đã kiểm tra `git status`; không làm mất thay đổi chưa commit.
- [ ] Đã xác định chính xác base branch và nhánh đích PR.
- [ ] Đã tuân thủ branching model/quy tắc tên branch.
- [ ] Đã tạo branch đúng **trên UI hoặc local**, không tạo trùng ngoài dự kiến.
- [ ] Nếu tạo trên UI, đã `fetch` và checkout local với upstream đúng.
- [ ] Nếu tạo local, đã `push -u` và xác minh branch xuất hiện trên Bitbucket.
- [ ] Đã kiểm tra diff, commit và upstream bằng Git CLI.
- [ ] Pipeline/CI chạy đúng branch và build status được ghi nhận.
- [ ] PR có source/destination đúng, reviewer và merge checks theo chính sách.
- [ ] Không commit token, password hoặc secret vào branch.

**Nguồn chính thức để tra cứu khi thao tác:**

1. [Atlassian — Create and push a branch (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/): luồng tạo trên UI, fetch/checkout, commit và push.
2. [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/): tạo nhánh qua Bitbucket, terminal/Jira, quy tắc tên, xóa branch.
3. [Atlassian — Clone and make a change on a new branch](https://support.atlassian.com/bitbucket-cloud/docs/clone-and-make-a-change-on-a-new-branch/): clone, checkout và push branch.
4. [Atlassian — Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/): các loại nhánh/prefix và quản trị model.
5. [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) và [Configure branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): bảo vệ nhánh/merge checks.
6. [Atlassian — Branches, Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/branches-1791787541.html): tạo từ UI Data Center với Branch from/type/name.
7. [Git — git-switch](https://git-scm.com/docs/git-switch), [git-branch](https://git-scm.com/docs/git-branch), [git-push](https://git-scm.com/docs/git-push), [git-fetch](https://git-scm.com/docs/git-fetch): cú pháp, start-point, tracking và publish branch.
8. [Atlassian — Deploy with pull requests](https://support.atlassian.com/bitbucket-cloud/docs/deploy-with-pull-requests/): ví dụ kích hoạt Pipelines theo branch/PR.

*Ghi chú thời điểm:* Bài được biên soạn từ tài liệu Atlassian và Git đối chiếu vào **tháng 12/2026**. Giao diện, quyền và hành vi Pipelines có thể thay đổi theo sản phẩm/phiên bản/gói; hãy kiểm tra menu và chính sách repository thực tế trước khi áp dụng vào môi trường sản xuất.
