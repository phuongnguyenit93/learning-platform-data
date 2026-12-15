# Đồng bộ fork trước khi gửi thay đổi về repository gốc trong Bitbucket Cloud

> **Chương:** Nhánh và fork  
> **Module:** `COLLABORATION_BITBUCKET` — học tổ chức cộng tác phát triển trên Bitbucket thông qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Pipelines, webhook, runner và bảo mật.  
> **Phạm vi:** Bitbucket **Cloud**, repository Git và quy trình cập nhật **fork** theo repository gốc (**upstream/parent**) trước khi mở hoặc cập nhật pull request (PR). Ví dụ tên workspace, repository và nhánh đều là giả định.

Một developer tạo fork của `payment-api` để phát triển tính năng mà không cần quyền ghi trực tiếp vào repository gốc. Trong khi developer đang làm việc, nhóm bảo trì tiếp tục merge các PR khác vào `main`. Sau vài ngày, fork đã **tụt sau** repository gốc. Nếu gửi PR mà không cập nhật, có thể xảy ra conflict, build không phản ánh mã mới nhất hoặc reviewer phải yêu cầu đồng bộ lại.

**Đồng bộ fork** nghĩa là lấy những thay đổi mới của repository gốc vào fork. **Đồng bộ nhánh tính năng** nghĩa là tích hợp các thay đổi mới của nhánh đích vào nhánh đang tạo PR. Đây là hai việc liên quan nhưng **không hoàn toàn giống nhau**; bài học sẽ hướng dẫn thực hiện cả hai theo thứ tự an toàn.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt **repository gốc**, **fork**, **local clone**, **branch tính năng** và **pull request**.
2. Xác định hai Git remotes `origin` (fork của mình) và `upstream` (repository gốc), tránh đẩy commit nhầm địa chỉ.
3. Kiểm tra nhánh `main` của fork đang **ahead**, **behind** hay đã **diverged** so với `upstream/main`.
4. Đồng bộ fork bằng chức năng **Sync** trên giao diện Bitbucket Cloud, khi điều kiện cho phép.
5. Đồng bộ bằng Git CLI thông qua `fetch`, `merge --ff-only`, `merge` hoặc `rebase` với tiêu chí lựa chọn rõ ràng.
6. Xử lý merge conflict, xác minh test/commit và mở PR với source/destination đúng.
7. Nhận diện giới hạn fork liên workspace từ **01/07/2026**, quyền truy cập, branch restrictions và đặc điểm Pipelines đối với fork.

**Điều kiện thực hành:** Có Git, quyền đọc repository gốc và quyền ghi vào fork/nhánh của mình. Nếu chỉ có quyền đọc, vẫn có thể thực hiện các thao tác kiểm tra nhưng không push. Bài tập nên chạy trong repository **sandbox**; không thực hiện force-push vào repository sản xuất.

## 2. Năm đối tượng trong quy trình fork

Ví dụ một nhóm phát triển hệ thống thanh toán:

```text
Workspace: commerce-team
│
├── Repository gốc (parent/upstream): payment-api
│   └── main ── A ── B ── C ── D
│
└── Fork của developer: payment-api-mai
    ├── main ── A ── B                (đang behind 2 commit: C, D)
    └── feature/receipt ── A ── B ── X ── Y
                                  (commit tính năng)
```

Trong máy developer, Git gọi các địa chỉ repository từ xa là **remote**. Ta chủ động đặt tên:

- `origin` → fork `commerce-team/payment-api-mai`, nơi developer **được phép push**.
- `upstream` → repository gốc `commerce-team/payment-api`, nơi developer thường chỉ cần **fetch/đọc**.
- `main` → nhánh mặc định, tên có thể là `master`, `develop` hoặc tên khác trong dự án thực tế.
- `feature/receipt` → nhánh chứa thay đổi để gửi PR.
- PR có **source** là `payment-api-mai:feature/receipt` và **destination** là `payment-api:main`.

Quan hệ sau khi cập nhật fork và tích hợp `main` vào feature có thể trông như sau:

```text
Repository gốc, upstream/main:   A ── B ── C ── D
                                              │
Fork, origin/main:             A ── B ── C ── D
                                   \           \
Feature branch:                      X ── Y ──── M
                                                │
                                   Merge commit chứa cập nhật từ D
```

Đây là mô hình minh họa; Git sẽ tạo dạng đồ thị cụ thể tùy việc chọn merge hay rebase. Quan trọng nhất là PR phải chứa **thay đổi tính năng X/Y**, đồng thời được kiểm tra với trạng thái hiện tại của `upstream/main`.

### 2.1. Fork khác branch và local clone ở điểm nào?

| Khái niệm | Định nghĩa | Nơi thao tác chính |
| --- | --- | --- |
| **Repository gốc** | Kho mã do nhóm bảo trì quản lý; nhận PR sau review | `upstream` |
| **Fork** | Repository Git riêng được Bitbucket liên kết với repository gốc | `origin` của developer |
| **Local clone** | Bản sao ở máy; chứa nhánh local và cấu hình remotes | Terminal/IDE |
| **Branch tính năng** | Nhánh độc lập trong Git chứa commit đang phát triển | `feature/...` |
| **Pull request** | Yêu cầu nhóm bảo trì xem xét và merge thay đổi từ branch/fork vào nhánh đích | Giao diện Bitbucket |

Fork không phải “một branch đặc biệt” trong repository gốc. Bạn có thể tạo nhiều branch trong fork. Và việc đồng bộ `main` của fork **không tự động cập nhật** mọi feature branch hiện có.

### 2.2. Quy định fork liên workspace từ tháng 7/2026

**Lưu ý hiện hành của Bitbucket Cloud:** Từ **01/07/2026**, Atlassian giới hạn **fork mới** trong **cùng workspace** với repository gốc. Những **quan hệ fork cũ giữa hai workspace** đã được tự động tách khỏi parent; Atlassian không chuyển các fork đó sang workspace gốc.

Hệ quả theo tài liệu:

- Không thể tạo fork mới thuộc workspace khác repository gốc bằng quan hệ fork chuẩn.
- Với fork cũ đã bị **detach**, PR cross-workspace đã tạo trước đó vẫn có thể xem và merge, nhưng không thể mở **PR mới từ fork đã mất quan hệ tới parent** theo luồng fork-to-parent.
- Trong cùng workspace, các repository còn quan hệ parent/fork có thể tiếp tục dùng luồng PR từ child về parent.

Trước khi xây dựng quy trình mới, kiểm tra fork nằm **đúng workspace** và còn liên kết với parent. Nếu đang dùng fork cũ ở workspace khác, phối hợp repository/workspace admin chọn mô hình mới (chẳng hạn fork cùng workspace hoặc branch với quyền thích hợp). Không giả định một repository Git tự tạo bằng `git clone` rồi push sẽ được Bitbucket coi là **fork có quan hệ parent**.

Tham khảo: [Fork a repository — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/).

## 3. Kiểm tra điều kiện trước khi đồng bộ

### 3.1. Xác định đúng các URL và quyền

Ví dụ định danh dùng xuyên suốt bài:

| Thành phần | Giá trị giả định |
| --- | --- |
| Workspace | `commerce-team` |
| Project | `PAYMENTS` |
| Parent repository | `payment-api` |
| Fork repository | `payment-api-mai` |
| Nhánh đích PR | `main` của parent |
| Nhánh tạo thay đổi | `feature/receipt` của fork |
| Parent Git URL | `git@bitbucket.org:commerce-team/payment-api.git` |
| Fork Git URL | `git@bitbucket.org:commerce-team/payment-api-mai.git` |

**Project key `PAYMENTS` không nằm bắt buộc trong Git Clone URL.** Lấy URL thật từ nút **Clone** của từng repository, không tự lắp ghép từ tên project.

Cần đủ quyền **Read** trên parent để `fetch`, **Write** trên fork để `push`, và quyền tạo PR theo chính sách. Không cần quyền push vào `main` của parent để đề nghị thay đổi qua pull request.

### 3.2. Kiểm tra nhánh mặc định và lịch sử làm việc

Trước khi đồng bộ:

1. Mở parent repository → **Branches**, xác minh nhánh đích thực tế là `main` hay tên khác.
2. Mở fork → **Branches**, xác nhận có nhánh tương ứng.
3. Xem trạng thái PR đang mở và xem có commit local chưa push không.
4. Kiểm tra chính sách branch restrictions và reviewer/merge checks.
5. Đảm bảo không có merge/rebase dở dang trên máy.

Dùng lệnh trong thư mục clone **fork**:

```bash
git status
git branch -vv
git remote -v
```

Nếu `git status` cho thấy **uncommitted changes**, hãy commit hợp lệ, hoặc lưu thay đổi vào nhánh/bản sao tạm theo quy trình trước khi chuyển nhánh. Không dùng `git reset --hard` để “làm sạch cho nhanh”: lệnh có thể làm mất thay đổi chưa lưu.

### 3.3. Quyền và bảo mật của fork

Fork có thiết lập **privacy** và **permissions** riêng. Bitbucket có các lựa chọn **Allow forks**, **Allow only private forks** và **No forks**; chính sách workspace có thể giới hạn thêm. Khi tạo fork, cần kiểm tra ai được truy cập chứ không mặc định fork riêng tư hoặc không kế thừa quyền nào.

Với mã nội bộ, đừng làm fork public nếu chưa được cho phép. Tuyệt đối không đặt API token/PAT, SSH private key hoặc secret triển khai trong repository hay URL Git được commit vào tài liệu.

## 4. Cách A — Đồng bộ fork trên giao diện Bitbucket Cloud

Bitbucket Cloud hỗ trợ **đồng bộ fork thủ công**. Theo hướng dẫn Atlassian, khi parent có commit mới và fork đang behind, giao diện fork có thể hiển thị thông báo bên phải dạng **Sync (N commits behind)**.

### 4.1. Các bước thực hiện

1. Đăng nhập Bitbucket Cloud, mở **repository fork** (`payment-api-mai`), không mở nhầm parent.
2. Xác nhận đường dẫn/breadcrumb và liên kết **parent/original repository**.
3. Tại phần thông báo cập nhật fork, tìm **Sync (N commits behind)** nếu có.
4. Mở chức năng Sync, kiểm tra nhánh và các thay đổi dự kiến.
5. Xác nhận đồng bộ nếu giao diện và quyền cho phép.
6. Mở **Branches → main** hoặc **Commits** của fork, xác minh đã có các commit mới từ parent.
7. Nếu bạn còn đang làm việc trong local clone, chạy `git fetch origin`, rồi cập nhật local branch theo phương án phù hợp; giao diện đồng bộ **không tự cập nhật cây tệp trên máy**.

**Không phải mọi fork đều luôn có nút Sync.** Ví dụ parent không có commit mới, fork đã detach, bạn thiếu quyền hoặc nhánh/quan hệ không phù hợp. Khi không thấy nút hoặc bị lỗi, dùng Git CLI để kiểm tra nguyên nhân trước khi thay quyền quản trị.

### 4.2. Đừng nhầm với “Sync now” trên trang PR

Trong Bitbucket, **Sync now** có thể xuất hiện trên trang **Commits/Branches của pull request** khi **nhánh source** tụt sau **nhánh destination**. Đây là luồng **tích hợp branch đích vào branch source**, có thể tạo merge commit và cần quyền ghi vào branch source.

So sánh:

| Thao tác trên giao diện | Mục đích | Đối tượng thường thay đổi |
| --- | --- | --- |
| **Fork Sync (N commits behind)** | Cập nhật fork theo parent | Nhánh tương ứng trong fork |
| **PR/Branch Sync now** | Đưa commit mới của destination vào branch source PR | Nhánh source của PR |
| **Merge pull request** | Đưa thay đổi source vào destination sau review | Nhánh đích PR của parent |

Nếu bạn bấm **Sync now** trong PR, đừng kết luận `main` của fork đã đồng bộ. Kiểm tra từng ref thực tế. Khi xuất hiện conflict hoặc branch restriction, đồng bộ qua giao diện có thể không thành công; giải quyết ở local clone và push lên fork theo quyền cho phép.

## 5. Cách B — Cấu hình hai remote để đồng bộ bằng Git CLI

Dùng CLI khi muốn xem chính xác lịch sử, giữ khả năng kiểm soát merge/rebase hoặc giải quyết conflict.

### 5.1. Clone fork và thêm upstream

Nếu chưa có bản local:

```bash
# Clone fork do bạn có quyền ghi; tên thư mục bên dưới chỉ là ví dụ.
git clone git@bitbucket.org:commerce-team/payment-api-mai.git
cd payment-api-mai

# Kiểm tra origin đang trỏ về fork.
git remote -v

# Thêm địa chỉ repository gốc để lấy cập nhật.
git remote add upstream git@bitbucket.org:commerce-team/payment-api.git

# Kiểm tra hai URL fetch/push.
git remote -v
```

Kết quả mong đợi:

```text
origin    git@bitbucket.org:commerce-team/payment-api-mai.git (fetch)
origin    git@bitbucket.org:commerce-team/payment-api-mai.git (push)
upstream  git@bitbucket.org:commerce-team/payment-api.git (fetch)
upstream  git@bitbucket.org:commerce-team/payment-api.git (push)
```

Dù Git hiển thị địa chỉ `(push)` cho upstream, **không có nghĩa bạn được phép push** vào parent. Tránh dùng `git push upstream ...` trong quy trình fork. Nếu muốn giảm rủi ro thao tác nhầm, tổ chức có thể áp dụng cấu hình remote push an toàn và branch restrictions; quyền trên server vẫn là kiểm soát cuối cùng.

Nếu `upstream` đã tồn tại, **không gọi lại** `git remote add upstream`. Kiểm tra URL trước:

```bash
git remote get-url origin
git remote get-url upstream
```

Chỉ nếu đã xác minh remote bị cấu hình sai và được phép chỉnh, dùng `git remote set-url upstream <URL_PARENT_ĐÚNG>`. Không chạy `git remote remove origin` hoặc đổi bừa `origin` để tránh đẩy commit vào sai repository.

### 5.2. Fetch không phải merge

```bash
# Cập nhật danh sách commit/remote-tracking refs từ fork.
git fetch origin

# Lấy commit/refs từ repository gốc.
git fetch upstream

# Xem các remote-tracking branches.
git branch -r

# Kiểm tra trạng thái working tree và nhánh đang đứng.
git status
```

Sau hai lệnh fetch:

- `origin/main` là trạng thái mới tải về của **fork**.
- `upstream/main` là trạng thái mới tải về của **repository gốc**.
- `main` vẫn là **nhánh local**; fetch không tự merge vào nó.
- `feature/receipt` vẫn là branch local đang phát triển; fetch cũng không tự cập nhật branch đó.

Điều này giúp bạn **quan sát trước khi thay đổi**. Tránh `git pull` không nêu remote/branch rõ ràng khi repo có hai remote: kết quả phụ thuộc tracking config của branch.

## 6. Đánh giá fork đang behind, ahead hay diverged

### 6.1. Đếm commit chênh lệch

Sau `git fetch origin` và `git fetch upstream`:

```bash
# Lấy số commit chỉ có ở mỗi phía.
git rev-list --left-right --count origin/main...upstream/main

# Xem commit có ở upstream nhưng chưa có ở fork.
git log --oneline origin/main..upstream/main

# Xem commit có ở fork nhưng chưa có ở upstream.
git log --oneline upstream/main..origin/main

# Xem đồ thị hai phía.
git log --oneline --graph --decorate origin/main upstream/main
```

Với `git rev-list --left-right --count A...B`, cột đầu là số commit **chỉ ở A**, cột hai là số commit **chỉ ở B**. Vì vậy khi `A=origin/main`, `B=upstream/main`:

| Ví dụ kết quả | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| `0 0` | Hai ref trỏ cùng lịch sử/commit phù hợp; đã đồng bộ | Có thể chuyển sang xử lý feature branch |
| `0 3` | Fork `main` behind parent 3 commit, không có commit riêng | Có thể fast-forward |
| `2 0` | Fork có 2 commit riêng; parent không có commit mới so với fork | Cần xác định vì sao `main` fork chứa commit riêng |
| `2 3` | Hai phía **diverged** | Cần chọn merge/rebase/quy trình khôi phục theo chính sách |

Lệnh đếm ref **không phải** công cụ kiểm tra chất lượng code. Có thể hai nhánh có cùng kết quả tệp nhưng khác commit SHA do rebase; vẫn cần đọc diff, test và PR.

### 6.2. Vì sao cần giữ main của fork gần upstream/main?

Một quy ước dễ vận hành là:

- `main` của fork chủ yếu phản ánh `upstream/main`.
- Mỗi thay đổi mới nằm trên **feature branch** riêng.
- PR tạo từ feature branch của fork về `main` của parent.

Nếu developer commit thẳng vào `main` của fork, lần đồng bộ sau có thể bị diverged. Không phải luôn sai về Git, nhưng quy trình review sẽ phức tạp hơn. Với repository phục vụ nhóm, nên tránh dùng `main` của fork làm nơi phát triển tính năng.

## 7. Đồng bộ main của fork bằng fast-forward (khuyến nghị mặc định)

Phương án sau áp dụng khi `main` của fork **không có commit riêng** ngoài lịch sử `upstream/main` và local `main` không chứa commit khác chưa được xử lý.

```bash
# Đảm bảo không có thay đổi chưa lưu.
git status

# Lấy ref mới nhất của cả hai remote.
git fetch origin
git fetch upstream

# Chọn main ở local.
git switch main

# Nếu local main tụt sau origin/main, cập nhật theo fast-forward.
git merge --ff-only origin/main

# Đưa cập nhật từ parent vào local main nhưng không tạo merge commit.
git merge --ff-only upstream/main

# Đẩy local main đã cập nhật lên fork, KHÔNG đẩy lên parent.
git push origin main
```

**Giải thích:** `--ff-only` chỉ thành công khi Git có thể di chuyển pointer nhánh tiến lên trên **cùng một đường lịch sử** mà không tạo merge commit. Nếu thấy `fatal: Not possible to fast-forward, aborting`, Git đã **dừng an toàn**; không dùng `--force` hoặc `reset --hard` để chữa lỗi bằng mọi giá.

Sau push, chạy lại:

```bash
git fetch origin
git fetch upstream

# Mong đợi: 0 0 nếu fork main đã khớp parent main.
git rev-list --left-right --count origin/main...upstream/main

git log -1 --oneline origin/main
git log -1 --oneline upstream/main
```

Dữ liệu có thể thay đổi đồng thời ở parent sau lúc fetch. Vì vậy `0 0` chỉ chứng minh khớp **tại trạng thái các remote-tracking refs vừa lấy**, không đảm bảo repository gốc sẽ không nhận thêm commit sau đó.

### 7.1. Nếu local main chưa tồn tại

Một số clone chỉ có remote-tracking branch, hoặc repo thực tế dùng nhánh mặc định `master`. Đừng tạo `main` tùy tiện nếu upstream đang dùng tên khác. Kiểm tra:

```bash
git branch -a
git remote show origin
git remote show upstream
```

Sau đó chọn **nhánh đúng của dự án**. Ví dụ có `origin/main` nhưng chưa có `main` local, có thể dùng `git switch -c main --track origin/main` trong repository sandbox, sau khi chắc chắn tên nhánh phù hợp.

### 7.2. Nếu main của fork đã diverged

Khi `rev-list` trả về `2 3`, hãy **đọc hai commit phía fork** để biết chúng chứa gì:

```bash
git log --oneline upstream/main..origin/main
git log --oneline origin/main..upstream/main
```

Nếu fork `main` có các commit cần giữ, một lựa chọn là **merge** `upstream/main` vào `main` (tạo merge commit) thay vì ép lịch sử:

```bash
# Chỉ làm sau khi hiểu commit riêng của fork và local tree sạch.
git switch main
git merge upstream/main

# Nếu merge hoàn tất, chạy test rồi push về fork.
git push origin main
```

Tuy nhiên, phương án này khiến `main` của fork **không còn là bản sao fast-forward thuần** của parent; cần xem liệu nhóm có muốn giữ các commit riêng ở `main` không. Nếu muốn chuyển các commit riêng sang feature branch và khôi phục `main`, hãy sao lưu refs, xin review và lập kế hoạch riêng. **Không dùng `git push --force` hoặc `git reset --hard` trên nhánh chung** mà không có phê duyệt và bằng chứng bảo toàn commit.

## 8. Đồng bộ branch tính năng với main mới nhất của parent

Ngay cả khi fork `main` đã cập nhật, PR của `feature/receipt` có thể vẫn behind parent. Cần chọn cách đưa commit mới của parent vào **feature branch**.

### 8.1. Chọn merge khi branch đã chia sẻ hoặc PR đang review

```bash
# Lấy upstream/main mới nhất.
git fetch upstream

# Chọn branch tính năng (đã tồn tại trên local).
git switch feature/receipt

# Đưa commit upstream vào feature branch.
git merge upstream/main

# Kiểm tra trạng thái và chạy build/test của dự án.
git status
git log --oneline -5

# Đẩy thay đổi đến branch tính năng của fork.
git push origin feature/receipt
```

Nếu hai phía không conflict, Git hoàn tất merge và có thể tạo merge commit. Lợi thế là **giữ SHA của các commit feature đã publish**, thường phù hợp cho branch đang có PR, comment và review. Nhược điểm là lịch sử có thêm merge commit.

Nếu nhánh tính năng chưa có commit riêng và trỏ theo lịch sử cũ của parent, merge có thể fast-forward. Kết quả cụ thể phụ thuộc đồ thị Git.

### 8.2. Chọn rebase khi branch riêng, chưa chia sẻ hoặc đã thống nhất

`rebase` đặt lại các commit tính năng lên đỉnh `upstream/main` và **tạo commit mới với SHA mới**:

```bash
git fetch upstream
git switch feature/receipt

# Chỉ dùng khi bạn hiểu hệ quả rewrite history.
git rebase upstream/main

# Chạy test và kiểm tra lịch sử mới.
git log --oneline --graph -8
```

Nếu feature branch đã push lên `origin` trước đó, sau rebase push thường bị từ chối do non-fast-forward. **Không tự động force-push vào branch dùng chung hoặc đang review.** Nếu nhóm cho phép rewrite trên branch do một người sở hữu, hãy thông báo reviewer, bảo đảm không ai còn xây dựng trên SHA cũ và chỉ dùng `--force-with-lease` theo quy trình được phê duyệt.

| Tiêu chí | Merge `upstream/main` | Rebase `upstream/main` |
| --- | --- | --- |
| Commit SHA feature đã tồn tại | Thường giữ nguyên | Đổi SHA của các commit được replay |
| Hình dạng lịch sử | Có thể thêm merge commit | Tuyến tính hơn |
| Branch có nhiều người dùng | Thường ít gây gián đoạn hơn | Cần phối hợp vì rewrite history |
| PR có review/comment | Ít ảnh hưởng định danh commit cũ hơn | Có thể ảnh hưởng nhận xét theo commit/diff |
| Khi nên chọn | Feature branch đã chia sẻ, cần an toàn | Feature branch riêng, nhóm đồng ý |

**Không bắt buộc mọi PR phải rebase.** Điều quan trọng là feature branch được kiểm tra với nhánh đích mới nhất, đúng chính sách nhóm và không mất commit.

## 9. Xử lý conflict trong khi đồng bộ

Conflict xảy ra khi hai phía thay đổi những phần Git không thể tự hợp nhất. Ví dụ upstream sửa cách tính thuế, feature branch cũng sửa cùng khối mã.

### 9.1. Nhận biết và giải quyết khi merge

Sau `git merge upstream/main`, Git có thể báo:

```text
Auto-merging src/payment/calculate.ts
CONFLICT (content): Merge conflict in src/payment/calculate.ts
Automatic merge failed; fix conflicts and then commit the result.
```

Trong file có thể xuất hiện marker:

```typescript
<<<<<<< HEAD
const taxRate = config.legacyRate;
=======
const taxRate = config.standardRate;
>>>>>>> upstream/main
```

Đây là ví dụ minh họa, **không phải** giải pháp code đúng. Cần đọc cả hai thay đổi, tham khảo owner và chọn logic đáp ứng yêu cầu; xóa marker sau khi đã giải quyết nội dung.

Quy trình:

```bash
# Xem file còn conflict.
git status

# Sửa các file conflict trong IDE/editor, sau đó stage phần đã giải quyết.
git add src/payment/calculate.ts

# Hoàn thành merge khi các conflict đã được xử lý.
git commit

# Chạy test của repository, sau đó mới push fork.
git push origin feature/receipt
```

Nếu quyết định hủy merge trước khi commit:

```bash
git merge --abort
```

`git merge --abort` cố đưa working tree về trạng thái trước merge; nếu trước khi merge đã có thay đổi local chưa lưu, thao tác khôi phục có thể phức tạp. Vì vậy cần **working tree sạch trước khi bắt đầu**.

### 9.2. Giải quyết khi rebase

Khi `git rebase upstream/main` dừng vì conflict:

```bash
git status

# Sau khi sửa file và xóa conflict markers:
git add src/payment/calculate.ts
git rebase --continue
```

Nếu không thể tiếp tục hoặc chọn chiến lược khác:

```bash
git rebase --abort
```

**Không dùng `git commit` thay cho `git rebase --continue`** theo thói quen khi đang trong rebase. Luôn đọc `git status` và trạng thái rebase hiện tại.

### 9.3. Checklist trước khi tiếp tục push

- File không còn marker `<<<<<<<`, `=======`, `>>>>>>>` vô tình sót lại.
- Test và lint được chạy theo tiêu chuẩn repository.
- Không đưa credentials hoặc file `.env` có secret vào diff.
- Commit merge/rebase chứa đúng thay đổi, không xóa nhầm logic mới ở parent.
- `git status` không còn merge/rebase đang dở.
- Địa chỉ push là **origin (fork)**, không phải upstream (parent).

## 10. Gửi pull request từ fork về repository gốc

Sau khi đã đồng bộ fork, cập nhật feature branch và kiểm thử, mở PR để nhóm bảo trì review.

### 10.1. Đẩy feature branch lên fork

Với nhánh mới chưa có remote-tracking branch:

```bash
git status
git branch --show-current

# Push branch tính năng lên FORK và thiết lập tracking.
git push -u origin feature/receipt
```

Không dùng `git push upstream feature/receipt`: quy trình fork-to-parent thông thường **không yêu cầu đẩy trực tiếp** vào parent. Việc parent được bảo vệ bởi quyền và branch restrictions là có chủ đích.

### 10.2. Tạo PR trên Bitbucket Cloud

1. Mở fork hoặc repository có thay đổi, chọn **Create → Pull request** (nhãn có thể khác theo phiên bản giao diện).
2. Xác nhận **Source repository** là `payment-api-mai`, source branch là `feature/receipt`.
3. Chọn **Destination repository** là **parent** `payment-api`, destination branch là `main`.
4. Xem phần so sánh commit và diff; bảo đảm PR **không vô tình chứa commit không liên quan**.
5. Đặt tiêu đề và mô tả: mục tiêu thay đổi, cách kiểm tra, ảnh hưởng migration/deployment và liên kết issue/Jira phù hợp.
6. Chọn reviewer theo quy tắc repository/project; tạo PR.
7. Theo dõi comment, tasks, approvals, build status và merge checks; xử lý phản hồi trước khi merge.

**Mấu chốt:** Đồng bộ fork **không đồng nghĩa** đã gửi code cho repository gốc. Commit trên fork chỉ chuyển vào parent khi PR được maintainer chấp nhận và merge, hoặc khi nhóm thực hiện một luồng tích hợp khác được phép.

### 10.3. Nếu parent có commit mới sau khi mở PR

Trong thời gian review, parent có thể merge thêm PR khác. Khi đó:

- Kiểm tra Bitbucket có báo source branch behind destination không.
- Nếu có **Sync now** và không có conflict, người có quyền có thể dùng theo hướng dẫn; sau đó kiểm tra commit/PR.
- Hoặc đồng bộ tại local: `git fetch upstream`, `git switch feature/receipt`, `git merge upstream/main`, chạy test rồi `git push origin feature/receipt`.
- Nếu conflict, giải quyết như phần 9 và yêu cầu review lại những phần mã bị tác động.
- Không tự xóa branch, tắt merge checks hoặc force-push vì muốn PR chuyển sang trạng thái mergeable.

### 10.4. Sau khi PR được merge

1. Xác nhận PR đã **Merged** và commit mong đợi đã có trong parent.
2. Fetch upstream/main, cập nhật fork/main theo quy trình phần 7.
3. Nếu feature branch không còn cần, xóa nó ở fork/local theo chính sách và chỉ sau khi chắc chắn không có công việc chưa lưu.
4. Không xóa fork hoặc những branch có PR khác đang dùng chỉ vì một PR đã merge.
5. Đối chiếu kết quả Pipelines/Deployments trên parent nếu nhóm yêu cầu.

## 11. Pipelines, merge checks và những giới hạn bảo mật

### 11.1. Pipeline cho pull request đến từ fork

Bitbucket Pipelines có một lưu ý quan trọng trong tài liệu **Pipeline start conditions**: **pull-request pipelines không tự được kích hoạt từ pull request có source là fork repository**.

Vì vậy, nếu PR từ fork về parent không xuất hiện đúng pipeline PR như một PR giữa hai branch trong cùng repo, **không tự kết luận CI đã bị lỗi**. Cần xác định chiến lược kiểm thử đã được nhóm duyệt, ví dụ:

- Chạy test trên feature branch của fork nếu fork có Pipelines và cấu hình phù hợp.
- Để maintainer chạy build/kiểm thử theo quy trình tổ chức.
- Sử dụng CI bên ngoài có quyền thích hợp và cách xử lý PR từ fork an toàn.

Không vì thiếu pipeline tự động mà bỏ qua **merge checks**, yêu cầu review hoặc thử nghiệm. Đừng cấp quyền ghi vào parent hoặc chia sẻ secret production cho một fork chỉ để khiến CI chạy.

### 11.2. Hạn chế secret trong CI

Fork có thể chứa mã do người đóng góp thay đổi. Nếu chạy code từ fork trong môi trường CI có biến nhạy cảm (cloud credentials, token ghi repository, khóa deploy), code đó có thể cố đọc và gửi bí mật ra ngoài.

Nhóm cần xác định **mức độ tin cậy của người đóng góp**, phạm vi token, nơi chạy runner và quyền truy cập secret. Với PR đến từ fork không đáng tin, ưu tiên build không có secret nhạy cảm hoặc dùng cơ chế kiểm soát được tổ chức chấp thuận.

### 11.3. Quyền repository và branch restrictions

Các biểu hiện thường gặp:

- Có quyền **Read trên parent** nhưng không push được: bình thường trong mô hình fork.
- Có quyền **Write trên fork** nhưng không đồng bộ được `main`: có thể do **branch restrictions** của fork.
- **Sync now** thất bại: Atlassian ghi nhận branch restrictions có thể cản tác vụ merge vào source branch.
- PR đã có approval nhưng không merge: có thể chưa đạt số approval, task/build checks hoặc quyền merge được yêu cầu.

Thay vì vô hiệu hóa chính sách, liên hệ maintainer, cập nhật fork/feature branch tại nơi được phép rồi làm PR đúng quy trình.

## 12. Khắc phục những vấn đề thường gặp

| Triệu chứng | Khả năng xảy ra | Cách kiểm tra | Cách xử lý an toàn |
| --- | --- | --- | --- |
| `fatal: remote upstream already exists` | Đã cấu hình upstream | `git remote -v` | Kiểm tra URL, không thêm trùng |
| `Repository not found` khi fetch | URL sai hoặc thiếu quyền Read | Clone URL, Git/SSH credential | Dùng URL đúng, xin quyền cần thiết |
| Fork không có **Sync** | Parent chưa đi trước, fork đã detach hoặc UI/quyền không phù hợp | Liên kết parent, branch, workspace | Dùng CLI để xem refs; hỏi admin khi cần |
| Fork trước đây khác workspace, nay không mở được PR mới đến parent | Quan hệ cross-workspace fork bị detach từ 01/07/2026 | Workspace ID và trang fork details | Chọn mô hình fork cùng workspace/branch phù hợp |
| `fatal: Not possible to fast-forward` | Fork `main` hoặc local main đã có commit riêng | `git rev-list`, `git log` hai phía | Kiểm tra divergence, chọn merge/chuyển commit riêng, không reset mù quáng |
| `CONFLICT (content)` | Hai phía sửa cùng vùng nội dung | `git status` | Sửa conflict, test, hoàn thành merge/rebase |
| `non-fast-forward` khi push feature | Remote branch đã thay đổi, hoặc bạn vừa rebase | `git fetch origin`, `git log --graph` | Hợp nhất đúng cách; không force trên branch chia sẻ |
| `Permission denied (publickey)` | SSH key sai/không đăng ký hoặc thiếu quyền | `git remote -v`, cấu hình SSH/key | Đăng ký key đúng, cấp quyền tối thiểu |
| `Sync now` bị lỗi | Không có quyền push vào source branch do restriction | Branch restrictions, thông báo UI | Giải quyết tại local hoặc nhờ admin theo quy trình |
| PR diff chứa cả commit của parent hoặc commit lạ | Chọn sai source/destination, feature branch dựa sai điểm gốc | Repo/branch trong PR và `git log` | Chỉnh branch/PR đúng, không merge vội |
| Không thấy PR Pipelines chạy từ fork | Giới hạn trigger của Bitbucket Pipelines | Tệp `bitbucket-pipelines.yml`, loại PR | Dùng kế hoạch CI dành cho fork đã được duyệt |
| Clone local vẫn cũ sau khi bấm Sync trên web | Web đổi refs ở server, máy chưa fetch/merge | `git fetch origin`, `git status` | Cập nhật local theo quy trình, không sửa `main` bằng tay |
| `git rebase` liên tục conflict | Feature branch thay đổi nhiều so với main | Kiểm tra commits và vùng xung đột | Cân nhắc merge, phối hợp reviewer/owner |
| Code đã push lên fork nhưng parent chưa có | Chưa tạo/merge PR | PR list và destination | Tạo PR đúng hướng, chờ review/merge |

Đừng giải quyết mọi lỗi bằng cách chuyển `upstream` thành `origin`, xóa `.git`, bật Admin hoặc force-push. Các thao tác đó có thể che nguyên nhân và gây mất dữ liệu.

## 13. Tình huống hoàn chỉnh: đồng bộ fork đang behind 3 commit

Nhóm Payment quản lý `commerce-team/payment-api`. Mai có fork `commerce-team/payment-api-mai` và feature branch `feature/receipt`. Sau một tuần, `upstream/main` có ba commit mới, trong khi `origin/main` chưa thay đổi.

### 13.1. Kiểm tra trước khi sửa

```bash
cd payment-api-mai
git status
git remote -v

git fetch origin
git fetch upstream

git rev-list --left-right --count origin/main...upstream/main
```

Kết quả dự kiến:

```text
0 3
```

Nghĩa là fork main **không có commit riêng**, đang behind parent 3 commit. Mai có thể cập nhật fast-forward mà không rewrite history:

```bash
git switch main
git merge --ff-only origin/main
git merge --ff-only upstream/main
git push origin main
```

### 13.2. Đồng bộ feature branch

Vì `feature/receipt` đã push và có reviewer đang xem, Mai chọn **merge** thay vì rebase:

```bash
git switch feature/receipt
git merge upstream/main

# Sau khi giải quyết conflict (nếu có) và chạy test:
git status
git push origin feature/receipt
```

Nếu có conflict ở phần tính thuế, Mai phối hợp owner xác định logic đúng, bổ sung test hồi quy, commit kết quả merge và push vào **fork**.

### 13.3. Kiểm tra PR

Mai mở PR:

```text
Source:      commerce-team/payment-api-mai : feature/receipt
Destination: commerce-team/payment-api     : main
Title:       Add receipt validation
Checks:      Code review, unit tests, security and branch policies
```

Reviewer xác nhận diff chỉ gồm thay đổi tính năng và việc tích hợp `main` mong đợi. Nếu Pipelines PR không tự chạy vì source là fork, cả nhóm sử dụng quy trình build đã phê duyệt, không tự coi thiếu build là đã đạt kiểm thử.

**Kết quả đạt:** Fork `main` đã cập nhật, feature branch tương thích với `upstream/main`, PR đúng hướng, không mất lịch sử commit và các điều kiện review/CI được xử lý.

## 14. Bài thực hành

### Bài A — Kiểm kê remotes, chỉ đọc

Trong một fork sandbox đã clone:

1. Chạy `git remote -v` và ghi **origin** đang trỏ đến đâu.
2. Thêm **upstream** nếu chưa có, lấy URL bằng nút Clone của parent.
3. Chạy `git fetch origin`, `git fetch upstream`.
4. Dùng `git rev-list --left-right --count origin/main...upstream/main` và giải thích hai số; thay `main` bằng nhánh thật nếu dự án không dùng tên đó.
5. Dùng `git log --oneline origin/main..upstream/main` để liệt kê commit mà fork đang thiếu.
6. **Không push hoặc reset** trong bài thực hành này.

### Bài B — Đồng bộ fork và feature branch

Trên repository **thử nghiệm** mà bạn có quyền:

1. Tạo fork cùng workspace, clone về máy, cấu hình `upstream`.
2. Cho parent có một commit mới; fetch và xác định fork đang behind.
3. Đồng bộ fork `main` với `merge --ff-only`; push về `origin`.
4. Trên feature branch, tạo một thay đổi nhỏ và tích hợp `upstream/main` bằng merge.
5. Chạy test, push branch và tạo PR từ fork về parent.
6. Ghi **source/destination**, bằng chứng commit mới đã đến fork và status PR; không nhất thiết merge trong bài tập nếu không có người review.

### Bài C — Chọn phương án phù hợp

| Tình huống | Quyết định gợi ý |
| --- | --- |
| Fork main behind 5 commit, không có commit riêng | `fetch` → `merge --ff-only` → `push origin main` |
| Fork main có commit chưa có ở parent | Kiểm tra divergence và bảo vệ commit riêng; không reset/force mù quáng |
| Feature branch đã chia sẻ, PR đang review | Ưu tiên merge `upstream/main` và push bình thường |
| Feature branch chỉ có trên máy developer, chưa chia sẻ | Có thể cân nhắc rebase `upstream/main` |
| PR xuất hiện conflict | Giải quyết tại local, chạy test, push fork |
| Fork cũ khác workspace, mất liên kết parent | Phối hợp admin chọn fork cùng workspace hoặc nhánh mới |
| PR từ fork không có Pipelines PR tự động | Xem giới hạn trigger và áp dụng cách chạy CI đã duyệt |
| Fork public chứa mã công ty | Kiểm tra chính sách và quyền riêng tư ngay; báo owner/security |

### Câu hỏi tự kiểm tra

1. `origin` và `upstream` nên trỏ đến đâu khi clone **fork**?
2. `git fetch upstream` có tự đưa commit vào nhánh `main` local không?
3. `0 4` trong `rev-list --left-right --count origin/main...upstream/main` có nghĩa gì?
4. `Sync (N commits behind)` trên fork khác **Sync now** trên PR ở điểm nào?
5. Khi `merge --ff-only` thất bại, vì sao không nên dùng `reset --hard` ngay?
6. Khi nào chọn merge và khi nào cân nhắc rebase cho feature branch?
7. Vì sao cần push feature branch lên **fork**, không push trực tiếp vào parent?
8. Một PR từ fork có tự kích hoạt Bitbucket Pipelines pull-request pipeline không?
9. Với fork khác workspace đã detach sau 01/07/2026, khả năng tạo PR mới tới parent bị ảnh hưởng ra sao?
10. Vì sao PR vẫn phải review và chạy test dù fork đã đồng bộ thành công?

**Tiêu chí hoàn thành:** Bạn phân biệt rõ parent/fork/feature, kiểm tra được ahead/behind, cập nhật fork mà không phá lịch sử, tích hợp branch tính năng, giải quyết conflict có kiểm thử và tạo PR đúng chiều dưới chính sách Bitbucket Cloud hiện hành.

## 15. Tài liệu tham khảo

Các nguồn dành cho **Bitbucket Cloud** và Git:

- [Fork a repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/)
- [Branch or fork your repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/branch-or-fork-your-repository/)
- [How to auto sync forked repositories in Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-auto-sync-forked-repositories-in-bitbucket-cloud/)
- [Create a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/)
- [Merge a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request-in-bitbucket-cloud/)
- [Resolve merge conflicts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/resolve-merge-conflicts/)
- [Set repository privacy and forking options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-repository-privacy-and-forking-options/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Bitbucket Cloud PR “Unable to sync branch” — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-unable-to-sync-branch/)
- [Git upstreams and forks — Atlassian Git Tutorials](https://www.atlassian.com/git/tutorials/git-forks-and-upstreams/)
- [What does git fetch do? — Atlassian Git Tutorials](https://www.atlassian.com/git/tutorials/syncing/git-fetch)
- [Merging vs. rebasing — Atlassian Git Tutorials](https://www.atlassian.com/git/tutorials/merging-vs-rebasing/)
- [Git remote — Git documentation](https://git-scm.com/docs/git-remote)
- [Git merge — Git documentation](https://git-scm.com/docs/git-merge)
- [Git rebase — Git documentation](https://git-scm.com/docs/git-rebase)

**Tóm lại:** *Fetch trước để quan sát; cập nhật fork `main` an toàn; tích hợp `upstream/main` vào feature branch; chạy kiểm thử; push lên fork; mở PR về parent; để review và merge checks quyết định việc hợp nhất.* Đồng bộ fork là một bước **chuẩn bị** cho cộng tác, không phải cách thay thế review hoặc quyền quản trị.
