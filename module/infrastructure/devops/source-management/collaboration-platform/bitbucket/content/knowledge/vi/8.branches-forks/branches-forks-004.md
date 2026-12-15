# Đẩy nhánh, theo dõi remote và đồng bộ thay đổi trên Bitbucket

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **nhánh local**, **nhánh trên Bitbucket**, **remote-tracking branch** và **upstream/tracking configuration** trong Git.
2. Tạo một feature branch, commit, **push nhánh lần đầu** với `git push -u` và kiểm tra kết quả trên Bitbucket.
3. Sử dụng `git fetch`, `git pull --ff-only` và `git push` để trao đổi thay đổi với remote mà không nhầm lẫn thao tác đọc và ghi.
4. Đồng bộ nhánh tính năng với nhánh chính bằng **merge** hoặc **rebase** có kiểm soát, xử lý xung đột và lỗi `non-fast-forward`.
5. Thiết lập và đồng bộ hai remote **`origin`** và **`upstream`** khi đóng góp qua fork.
6. Gắn quy trình đồng bộ với pull request, code review, branch restrictions, merge checks và Bitbucket Pipelines để bảo vệ lịch sử chung.

Bài thuộc chương **Nhánh và fork** của mô-đun **COLLABORATION_BITBUCKET**. Trong môi trường Bitbucket, workspace và repository Git cung cấp nơi cộng tác; việc đẩy và theo dõi nhánh đúng cách tạo nền tảng cho PR, review, kiểm tra tự động và phát hành an toàn theo nhóm.

> **Phạm vi:** Ví dụ sử dụng **Bitbucket Cloud** và Git dòng lệnh trên một repository thử nghiệm mà bạn được cấp quyền. Địa chỉ, tên workspace, repository và commit SHA trong bài chỉ là ví dụ. Giao diện Bitbucket, quyền tạo fork, branch restrictions và merge checks có thể thay đổi theo cấu hình/gói dịch vụ. Không force push hoặc xóa nhánh dùng chung khi chưa được phép.

## 1. Bốn khái niệm cần phân biệt

Khi một lập trình viên nói “nhánh của tôi đã cập nhật”, có thể họ đang nhắc đến bốn trạng thái khác nhau:

| Thành phần | Ví dụ | Nơi tồn tại | Ý nghĩa |
| --- | --- | --- | --- |
| **Local branch** | `feature/cart-validation` | Repository Git trên máy | Nhánh bạn checkout, commit và chỉnh sửa. |
| **Remote branch** | `feature/cart-validation` trên Bitbucket | Repository trên máy chủ | Nhánh đồng nghiệp và CI/CD có thể nhìn thấy khi được cấp quyền. |
| **Remote-tracking branch** | `origin/feature/cart-validation` | Tham chiếu lưu **trên máy local** | Bản ghi Git local về trạng thái remote ở lần fetch/push gần nhất, không luôn phản ánh tức thời trạng thái máy chủ. |
| **Upstream/tracking branch** | Local `feature/cart-validation` theo dõi `origin/feature/cart-validation` | Cấu hình Git local | Nhánh mặc định mà các lệnh như `git status`, `git pull` và `git push` có thể dựa vào, tùy cấu hình. |

**`origin` không có nghĩa “nhánh chính”.** Đây là tên remote mà `git clone` thường đặt cho repository được clone. Tên remote có thể là `origin`, `upstream` hoặc một tên khác do nhóm chọn.

### 1.1. Minh họa quan hệ local và remote

```mermaid
flowchart LR
    subgraph LOCAL["Máy cá nhân — repository local"]
        L["Local branch<br/>feature/cart-validation"]
        T["Remote-tracking ref<br/>origin/feature/cart-validation"]
    end
    subgraph REMOTE["Bitbucket — remote origin"]
        R["Remote branch<br/>feature/cart-validation"]
        M["Main branch<br/>main"]
    end
    L -- "git push -u origin ..." --> R
    R -- "git fetch origin" --> T
    T -. "upstream tracking" .-> L
    M -- "fetch: origin/main" --> LOCAL
```

Sơ đồ có tính khái niệm: khi fetch, Git cập nhật **remote-tracking ref**; nó không tự sửa nội dung nhánh local đang checkout. Khi push thành công, Git cập nhật remote và có thể cập nhật các tham chiếu liên quan tại local. Muốn tích hợp commit mới vào nhánh đang làm việc vẫn cần merge, rebase hoặc pull phù hợp.

### 1.2. Ba loại “upstream” dễ nhầm

Thuật ngữ *upstream* có ít nhất ba ngữ cảnh:

1. **Upstream branch:** Một local branch theo dõi `origin/feature/cart-validation`; xem bằng `git branch -vv`.
2. **Remote tên `upstream`:** Trong workflow fork, đây thường là repository gốc của nhóm, còn `origin` là fork do bạn sở hữu.
3. **Dòng tích hợp mã chính:** Nhóm gọi `main` là nơi feature branch phải cập nhật trước khi PR/merge.

Chúng có liên hệ nhưng **không phải cùng một cấu hình**. Lệnh `git push -u origin feature/cart-validation` đặt **upstream branch**, không tự tạo remote tên `upstream`.

## 2. Chuẩn bị repository và kiểm tra trước khi push

Giả sử Bitbucket có repository private:

```text
Workspace: acme-engineering
Repository: checkout-api
Default branch: main
SSH Clone URL: git@bitbucket.org:acme-engineering/checkout-api.git
```

Người học cần:

- Git đã cài, có `user.name` và `user.email` phù hợp cho commit.
- SSH key hoặc HTTPS credential hợp lệ để đọc repo; muốn push cần thêm **quyền ghi** vào nhánh được phép.
- Bản clone từ URL **thật** của Bitbucket và terminal mở đúng thư mục dự án.
- Working tree sạch hoặc biết cách giữ an toàn thay đổi đang dở trước khi đồng bộ.

Clone repo (chỉ minh họa):

```bash
git clone git@bitbucket.org:acme-engineering/checkout-api.git
cd checkout-api
```

Nếu dùng HTTPS, hãy lấy URL từ nút **Clone** của repo và xác thực bằng cơ chế Bitbucket/tổ chức hiện hỗ trợ; không chèn token vào URL hoặc commit.

Kiểm tra:

```bash
git status -sb
git remote -v
git branch --show-current
git branch -a
git branch -vv
git remote show origin
```

Diễn giải kết quả:

| Lệnh | Điều cần quan sát |
| --- | --- |
| `git status -sb` | Nhánh đang checkout, working tree có file sửa chưa commit không, và trạng thái ahead/behind nếu có upstream. |
| `git remote -v` | URL fetch/push có trỏ đúng workspace và repository không. |
| `git branch --show-current` | Tên nhánh local đang checkout. |
| `git branch -a` | Local branches và remote-tracking refs hiện biết. |
| `git branch -vv` | Upstream của từng local branch và trạng thái lệch commit. |
| `git remote show origin` | Thông tin remote, HEAD branch, nhánh tracking và cấu hình push/pull. |

**Không nhầm tài khoản:** Có thể xác thực SSH thành công nhưng remote trỏ sai workspace hoặc tài khoản chỉ có quyền Read. Trước lần push đầu tiên, kiểm tra cả URL và quyền repository/branch. Với repository dùng chung, không làm việc trực tiếp trên `main` nếu chính sách yêu cầu PR.

## 3. Tạo feature branch, commit và push lần đầu

### Bước 1 — Cập nhật nhánh chính local

Trong một bản clone sạch và giả sử nhánh mặc định của repo là `main`:

```bash
git switch main
git fetch origin
git pull --ff-only origin main
git status -sb
```

`git fetch origin` đọc các thay đổi từ remote, còn `git pull --ff-only origin main` chỉ cập nhật nhánh local nếu có thể **fast-forward** mà không tạo merge commit. Nếu lệnh báo không fast-forward, hãy kiểm tra lịch sử trước khi tiếp tục; không ép Git ghi đè.

Nếu nhánh local `main` chưa tồn tại, xác minh `origin/main` có trên remote rồi tạo nhánh local theo dõi:

```bash
git fetch origin
git switch --track origin/main
```

Git thường chọn tên `main` cho nhánh local mới theo remote-tracking branch. Nếu repo dùng nhánh chính tên khác, thay `main` bằng tên thực tế trong toàn bộ ví dụ.

### Bước 2 — Tạo nhánh tính năng

```bash
git switch -c feature/cart-validation
git branch --show-current
```

Lệnh này tạo nhánh mới từ commit `main` hiện tại. Nó **chưa tạo nhánh remote** trên Bitbucket.

### Bước 3 — Thêm thay đổi và commit

Tạo file `cart-validation-note.md` tại gốc repository bằng trình soạn thảo:

```markdown
# Cart validation

Ghi chú thử nghiệm cho quy trình kiểm tra giỏ hàng.

- Xác minh số lượng phải lớn hơn không.
- Viết unit test trước khi tạo pull request.
```

Sau đó:

```bash
git status
git add cart-validation-note.md
git diff --cached
git commit -m "docs: describe cart validation checks"
git log -1 --oneline
```

Commit mới chỉ có trên máy cho đến khi push. **`git commit` không đồng nghĩa `git push`.** Trước commit cần kiểm tra staged diff, tránh đưa secret, dữ liệu cá nhân, file `.env` hoặc artifact build vào repository.

### Bước 4 — Push lần đầu và thiết lập tracking

```bash
git push -u origin feature/cart-validation
```

Trong đó:

- `push` gửi các commit và cập nhật branch trên remote theo quyền được cấp.
- `origin` là remote mục tiêu; đối với clone repo chung, đây thường là Bitbucket repository của nhóm.
- `feature/cart-validation` là branch cụ thể sẽ được đẩy.
- `-u` (hay `--set-upstream`) thiết lập tracking của local branch với `origin/feature/cart-validation` sau khi push thành công.

Kiểm tra:

```bash
git status -sb
git branch -vv
git remote -v
git ls-remote --heads origin feature/cart-validation
```

`git ls-remote --heads` hỏi **máy chủ** về branch và SHA hiện tại; điều này hữu ích khi cần xác minh push đã lên đúng repository, thay vì chỉ nhìn remote-tracking ref local.

Khi tracking đã thiết lập và cấu hình push phù hợp, từ nhánh đó các lần tiếp theo thường chỉ cần:

```bash
git push
```

Trong Bitbucket, mở trang **Branches**, chọn `feature/cart-validation` và đối chiếu commit mới. Có thể tạo pull request từ feature branch vào `main` theo chính sách review/merge checks của nhóm.

## 4. Kiểm tra và thay đổi upstream tracking

### 4.1. Đọc trạng thái tracking

```bash
git branch -vv
git status -sb
```

Ví dụ đầu ra minh họa:

```text
* feature/cart-validation  a3f91d2 [origin/feature/cart-validation] docs: ...
  main                     91ae7b0 [origin/main] chore: ...
```

Dấu `*` là local branch đang checkout. Phần `[origin/feature/cart-validation]` cho biết nhánh remote đang được theo dõi.

Để xem upstream của **nhánh hiện tại**:

```bash
git rev-parse --abbrev-ref --symbolic-full-name '@{upstream}'
```

Kết quả dự kiến:

```text
origin/feature/cart-validation
```

Dấu nháy đơn giúp giữ nguyên ký hiệu `@{upstream}` ở một số shell, đặc biệt PowerShell; trên Git Bash cũng dùng được. Nếu Git báo “no upstream configured”, local branch chưa được gắn tracking.

### 4.2. Thiết lập tracking sau khi nhánh remote đã tồn tại

Nếu bạn đã push mà chưa dùng `-u`:

```bash
git branch --set-upstream-to=origin/feature/cart-validation feature/cart-validation
```

Điều kiện: ref `origin/feature/cart-validation` phải hiện có ở máy, có thể cần `git fetch origin` trước. Lệnh không đẩy commit hoặc đổi nội dung branch.

Nếu đồng nghiệp đã push branch đó và máy bạn chưa có local branch tương ứng:

```bash
git fetch origin
git switch --track origin/feature/cart-validation
```

Git tạo local branch theo dõi remote-tracking branch. Với một branch đã có local, cần tránh dùng `git switch -c` với tên trùng.

### 4.3. Gỡ tracking sai

Nếu local branch đang theo dõi sai nhánh, trước tiên kiểm tra URL remote và lịch sử. Sau đó có thể:

```bash
git branch --unset-upstream feature/cart-validation
git branch --set-upstream-to=origin/feature/cart-validation feature/cart-validation
```

Chỉ dùng lệnh thứ hai khi ref đúng thực sự tồn tại. Việc gỡ upstream không xóa local branch, không xóa remote branch và không làm mất commit.

### 4.4. Ahead, behind và diverged nghĩa là gì?

Giả sử `git status -sb` hiện:

```text
## feature/cart-validation...origin/feature/cart-validation [ahead 2, behind 1]
```

Đây là kết quả so sánh **commit reachable từ local branch và từ upstream-tracking ref tại local**:

- **ahead 2:** local có hai commit chưa được chứa trong nhánh remote-tracking.
- **behind 1:** nhánh remote-tracking có một commit local chưa chứa.
- **ahead và behind cùng lúc:** hai nhánh đã **phân kỳ (diverged)**.

Để so sánh với trạng thái máy chủ mới nhất, cần `git fetch origin` trước. Các con số này **không biểu thị số file hoặc số dòng khác nhau**, và không phản ánh lập tức khi đồng nghiệp vừa push.

## 5. Phân biệt fetch, pull, merge, rebase và push

| Lệnh | Chức năng | Có đổi working branch? | Có ghi remote? |
| --- | --- | --- | --- |
| `git fetch origin` | Tải commit/ref mới từ remote vào kho local | Không tự tích hợp vào branch đang checkout | Không |
| `git pull --ff-only` | Fetch rồi cập nhật nhánh hiện tại **chỉ nếu fast-forward** | Có, khi thành công | Không |
| `git merge origin/main` | Tích hợp commit từ nhánh tham chiếu vào branch đang checkout | Có, có thể tạo merge commit | Không |
| `git rebase origin/main` | Chuyển các commit local lên một base mới bằng cách phát lại commit | Có, viết lại commit SHA của nhánh được rebase | Không |
| `git push origin <branch>` | Gửi commit và cập nhật ref của remote | Không trực tiếp sửa working tree | Có |

### 5.1. Fetch để xem trước khi tích hợp

```bash
git fetch origin
git log --oneline --graph --decorate --all -12
git diff --stat main..origin/main
```

`git log` giúp nhìn cấu trúc lịch sử; `git diff --stat` cho thấy khác biệt nội dung tại hai đầu commit. Nếu đang trên branch tính năng, `git fetch` không tự kéo commit `main` vào branch đó.

### 5.2. Pull fast-forward khi bám sát remote cùng tên

Khi local `main` đang theo dõi `origin/main` và không có commit riêng:

```bash
git switch main
git pull --ff-only
```

Lệnh pull không có tham số dựa vào upstream của nhánh local. Nếu branch chưa có upstream, Git có thể yêu cầu chỉ định remote/branch. Bạn có thể dùng:

```bash
git pull --ff-only origin main
```

**Lưu ý:** Khi đang checkout `feature/cart-validation` theo dõi `origin/feature/cart-validation`, `git pull --ff-only` cập nhật **feature branch theo feature branch trên remote**; lệnh này **không** có nghĩa cập nhật feature branch theo `origin/main`.

### 5.3. Vì sao nên ghi rõ chiến lược pull?

Khi hai nhánh phân kỳ, `git pull` có thể được cấu hình theo merge hoặc rebase, và các phiên bản Git có thể yêu cầu bạn chỉ rõ chiến lược. Để tránh tạo merge commit không dự định, dùng `--ff-only` khi chỉ muốn đồng bộ nhanh các commit từ cùng upstream.

Nếu `--ff-only` thất bại, cần xác định commit nào đến từ đâu và thống nhất cách tích hợp. **Không dùng `git reset --hard origin/main` để “đồng bộ nhanh”** khi nhánh có commit riêng, vì lệnh có thể làm mất tham chiếu đến công việc local chưa được lưu ở nơi khác.

## 6. Đồng bộ feature branch với main: merge hoặc rebase

Khi PR chưa merge, các thành viên khác có thể đưa commit mới vào `main`. Bạn cần đánh giá liệu feature branch có nên cập nhật theo base mới để kiểm thử và giảm xung đột hay không.

### 6.1. Kiểm tra trạng thái trước

```bash
git status
git fetch origin
git log --oneline --left-right --graph origin/main...feature/cart-validation
```

Ba dấu chấm `...` biểu diễn so sánh theo lịch sử **symmetric difference** trong `git log`: các commit chỉ thuộc một phía. Không giả định mọi khác biệt đều là xung đột.

Trước khi merge/rebase, nên có working tree sạch; commit hoặc lưu an toàn thay đổi còn dở. Nếu đang làm việc trên nhánh shared, trao đổi với đồng đội trước khi viết lại lịch sử.

### 6.2. Cách A — Merge main vào feature branch

Trên feature branch:

```bash
git switch feature/cart-validation
git fetch origin
git merge origin/main
```

Git sẽ tích hợp thay đổi từ `origin/main`. Nếu hai lịch sử có commit khác nhau, Git có thể tạo **merge commit**; nếu có xung đột, việc merge tạm dừng để xử lý.

Sau khi merge thành công:

```bash
git status
git log --oneline --graph --decorate -10
git push
```

**Ưu điểm:** Giữ nguyên SHA của các commit feature đã push trước đó, dễ dùng khi nhiều người cùng làm trên branch. **Đánh đổi:** Có thể tạo thêm merge commit, làm đồ thị lịch sử phức tạp hơn.

### 6.3. Cách B — Rebase feature branch lên main

Nếu feature branch là nhánh riêng của bạn và nhóm cho phép lịch sử tuyến tính:

```bash
git switch feature/cart-validation
git fetch origin
git rebase origin/main
```

Git phát lại các commit đặc thù của feature branch trên base mới. Điều này **thay đổi SHA** của các commit được phát lại. Nếu có xung đột, rebase tạm dừng ở commit liên quan.

**Rủi ro quan trọng:** Nếu nhánh feature đã được push và đồng nghiệp dựa vào các SHA cũ, rebase có thể gây phân kỳ. Chỉ rebase nhánh đã công bố khi nhóm thống nhất và biết cách phối hợp. Nếu cần cập nhật remote sau rebase, push thông thường có thể bị từ chối vì non-fast-forward; **không** vội dùng `--force`.

```bash
# Chỉ khi đã xác nhận nhánh thuộc quyền kiểm soát của bạn,
# không ai còn dựa vào lịch sử cũ, và chính sách cho phép:
git push --force-with-lease origin feature/cart-validation
```

`--force-with-lease` kiểm tra một số điều kiện về trạng thái remote so với thông tin local trước khi ghi đè; nó **giảm** rủi ro làm mất thay đổi của người khác nhưng **không loại bỏ hoàn toàn rủi ro** (ví dụ có fetch chạy nền cập nhật remote-tracking ref). Không dùng trên nhánh được bảo vệ hoặc nhánh chung nếu không có thỏa thuận rõ ràng. Khi không chắc, chọn **merge**.

### 6.4. So sánh hai lựa chọn

| Tiêu chí | Merge | Rebase |
| --- | --- | --- |
| Cách xử lý commit | Kết nối hai lịch sử, có thể tạo merge commit | Phát lại commit trên base mới |
| SHA của commit feature đã có | Thường giữ nguyên | Thay đổi đối với commit được phát lại |
| Phù hợp với nhánh nhiều người cùng sử dụng | Thường an toàn hơn | Cần phối hợp kỹ |
| Đồ thị lịch sử | Có thể có nhánh và merge commit | Có thể tuyến tính hơn |
| Push sau khi đồng bộ | Thường fast-forward được nếu remote chưa có thay đổi mới | Có thể cần cập nhật lịch sử remote theo chính sách |
| Lựa chọn mặc định cho người mới | **Merge** nếu nhóm chưa có quy định khác | Chỉ dùng sau khi hiểu lịch sử và quy tắc nhóm |

Không có lựa chọn “đúng với mọi đội”. Ưu tiên chiến lược đã được nhóm công bố và các merge checks/branch restrictions có hiệu lực.

## 7. Giải quyết xung đột khi đồng bộ

Xung đột có thể xảy ra khi feature branch và `main` sửa cùng vùng mã hoặc một bên xóa/đổi tên file mà bên kia tiếp tục sửa.

### 7.1. Nhận diện xung đột

Ví dụ sau `git merge origin/main`:

```text
CONFLICT (content): Merge conflict in src/cart/validator.ts
Automatic merge failed; fix conflicts and then commit the result.
```

Chạy:

```bash
git status
git diff --name-only --diff-filter=U
```

Git có thể chèn markers vào tệp:

```text
<<<<<<< HEAD
return quantity >= 0;
=======
return quantity > 0;
>>>>>>> origin/main
```

Đây là **nội dung minh họa** cho một xung đột. Người xử lý phải hiểu yêu cầu nghiệp vụ và quyết định mã cuối cùng: chẳng hạn số lượng phải lớn hơn 0 hay cho phép 0. Không giải quyết xung đột chỉ bằng cách xóa markers mà không kiểm thử logic.

### 7.2. Tiếp tục merge

Sau khi chỉnh file thành nội dung đúng:

```bash
git add src/cart/validator.ts
git status
git merge --continue
```

Git tiếp tục hoàn tất merge và tạo commit khi cần. Chạy các bài test thích hợp trước khi push. Nếu không thể xử lý an toàn, dùng `git merge --abort` để quay lại trạng thái trước merge (miễn là Git có thể khôi phục; thay đổi chưa lưu cần được bảo vệ).

### 7.3. Tiếp tục rebase

Khi rebase tạm dừng vì xung đột:

```bash
git status
# Chỉnh nội dung file xung đột, sau đó:
git add src/cart/validator.ts
git rebase --continue
```

Để dừng và cố gắng khôi phục trạng thái trước rebase:

```bash
git rebase --abort
```

**Không trộn lẫn:** Sau xung đột của `merge`, dùng `git merge --continue`; sau xung đột của `rebase`, dùng `git rebase --continue`. Không tiếp tục nếu còn markers hoặc test chưa đạt. Nếu một file có nhiều hunks xung đột, xử lý tất cả.

## 8. Lỗi non-fast-forward và push bị từ chối

Khi đồng nghiệp đã push một commit mới lên cùng remote branch, bạn có thể gặp:

```text
! [rejected] feature/cart-validation -> feature/cart-validation (non-fast-forward)
error: failed to push some refs
```

Điều này thường có nghĩa remote có commit mà lịch sử local chưa chứa, nên Git từ chối cập nhật để tránh bỏ qua thay đổi đã có.

### 8.1. Quy trình xử lý an toàn

1. Kiểm tra remote URL và branch đang checkout; đảm bảo không nhầm repo.
2. Fetch dữ liệu mới, xem hai phía khác nhau ở commit nào.
3. Nếu nhánh đang được chia sẻ, trao đổi với đồng nghiệp về commit mới.
4. Tích hợp thay đổi, xử lý xung đột và chạy lại test.
5. Push bình thường nếu lịch sử cho phép.

```bash
git status -sb
git remote -v
git fetch origin
git log --oneline --left-right --graph \
  origin/feature/cart-validation...feature/cart-validation

git switch feature/cart-validation
git merge origin/feature/cart-validation
# Giải quyết xung đột nếu có; chạy test, sau đó:
git push
```

Lệnh trên minh họa cho shell hỗ trợ dấu `\` nối dòng (Git Bash/macOS/Linux). Trong PowerShell, có thể viết lệnh `git log` trên **một dòng** thay vì dùng `\`.

Nếu chỉ muốn cập nhật local branch và **không có commit riêng**, `git pull --ff-only` thường đủ. Nếu đã phân kỳ, hãy chủ động chọn chiến lược thay vì ép push.

### 8.2. Những việc không nên làm

- Không `git push --force` để “bỏ lỗi” khi không biết remote có commit nào.
- Không `git reset --hard origin/feature/cart-validation` nếu còn commit hoặc thay đổi local chưa được bảo quản.
- Không đổi branch restriction hoặc cấp Admin rộng chỉ để làm push được.
- Không giả định `git pull` mặc định sẽ xử lý phân kỳ theo chiến lược nhóm mong muốn; kiểm tra cấu hình hoặc dùng cờ tường minh.

Nếu lỗi là **permission denied** hoặc nhánh bị bảo vệ, đây không phải non-fast-forward: cần xác minh tài khoản SSH/HTTPS, quyền repo và branch restrictions.

## 9. Đồng bộ khi đóng góp qua fork: origin và upstream

Trong workflow fork, bạn không nhất thiết có quyền push trực tiếp vào repository gốc. Bạn có thể tạo **fork** theo quyền và chính sách workspace, push branch vào fork của mình rồi tạo PR đến repo gốc.

Ví dụ:

```text
Repository gốc: acme-engineering/checkout-api
Fork của Mai:   mai-labs/checkout-api
```

### 9.1. Cấu trúc hai remote

```mermaid
flowchart LR
    A["Máy của Mai<br/>local checkout-api"] -- "push" --> B["origin<br/>mai-labs/checkout-api<br/>fork"]
    C["upstream<br/>acme-engineering/checkout-api<br/>repo gốc"] -- "fetch" --> A
    B -- "Pull request" --> C
    C -. "main cập nhật" .-> A
```

Trong sơ đồ, **`origin` là fork**, **`upstream` là repository gốc**. Đây là **quy ước tên remote**, không phải thuộc tính đặc biệt của Git; cần kiểm tra bằng `git remote -v`.

### 9.2. Clone fork và thêm upstream

Sau khi fork đã được tạo trong Bitbucket:

```bash
git clone git@bitbucket.org:mai-labs/checkout-api.git
cd checkout-api
git remote add upstream git@bitbucket.org:acme-engineering/checkout-api.git
git remote -v
git fetch upstream
```

URL phải được lấy từ nút **Clone** của hai repository thực tế. Đọc repository gốc cần quyền Read; không có quyền push lên repo gốc vẫn có thể đóng góp qua PR nếu tính năng và chính sách cho phép.

Nếu `upstream` đã tồn tại, **đừng thêm lần nữa**. Kiểm tra bằng `git remote -v` và chỉ khi biết địa chỉ sai mới dùng:

```bash
git remote set-url upstream git@bitbucket.org:acme-engineering/checkout-api.git
```

### 9.3. Đồng bộ nhánh chính của fork với repo gốc

Giả sử nhánh chính ở cả hai repo là `main`, không có thay đổi riêng trên `main` của fork và bạn được quyền push fork:

```bash
git fetch upstream
git switch main
git merge --ff-only upstream/main
git push origin main
```

Diễn giải:

1. `git fetch upstream` tải commit và refs từ **repository gốc**.
2. `git switch main` chuyển local branch chính về đúng vị trí thao tác.
3. `git merge --ff-only upstream/main` đưa local `main` tiến đến commit mới của gốc **chỉ khi không có phân kỳ**.
4. `git push origin main` đưa trạng thái mới lên **fork**.

Nếu `main` của fork có commit riêng hoặc bị phân kỳ, `merge --ff-only` sẽ không thành công. Dừng để so sánh lịch sử và quyết định hợp nhất theo chính sách, không reset/force push bừa bãi. Một số giao diện Bitbucket có khả năng đồng bộ fork; hành vi và điều kiện cụ thể vẫn cần xác minh.

### 9.4. Tạo feature branch từ upstream mới nhất

Sau khi local `main` đã đồng bộ:

```bash
git switch main
git switch -c feature/cart-validation
```

Tạo commit cho thay đổi của bạn, rồi push lên **fork**:

```bash
git push -u origin feature/cart-validation
```

PR sẽ có **source** là feature branch ở fork và **destination** là nhánh phù hợp trong repo gốc, ví dụ `acme-engineering/checkout-api:main`. Kiểm tra cặp repo/branch trên giao diện trước khi gửi PR. Người không có quyền push vào gốc **không nên đổi remote rồi cố push lên upstream** chỉ vì PR chưa được merge.

### 9.5. Đồng bộ feature branch với upstream mới khi PR còn mở

Nếu nhánh `upstream/main` tiến lên, từ feature branch:

```bash
git switch feature/cart-validation
git fetch upstream
git merge upstream/main
git push origin feature/cart-validation
```

Đây là **merge từ nhánh chính của repo gốc** vào feature branch tại fork. Nếu nhóm chọn rebase và branch là riêng của bạn, xem cảnh báo ở phần 6 trước khi thực hiện. Việc cập nhật fork `origin/main` **không tự động cập nhật** mọi feature branch đang mở.

### 9.6. Trường hợp Bitbucket không cho phép fork hoặc PR từ fork

Một số workspace/repo có chính sách hạn chế fork hoặc khả năng tạo PR xuyên repository. Khi đó, theo hướng dẫn tổ chức, bạn có thể:

- Xin quyền tạo feature branch trong repository gốc và push theo chính sách.
- Đề nghị maintainer tạo nhánh thử nghiệm hoặc cung cấp cách đóng góp khác.
- Dùng repository sandbox được phép để học quy trình trước khi áp dụng cho mã công ty.

Không tạo fork trong workspace cá nhân hoặc công khai nếu chính sách dữ liệu nội bộ không cho phép. Fork là **một repository khác** có khả năng lưu bản sao mã, không chỉ là một branch.

## 10. Pull request, branch restrictions và CI/CD sau khi push

Push thành công chưa có nghĩa thay đổi được hợp nhất hoặc triển khai. Trên Bitbucket, quy trình điển hình:

1. Developer tạo branch và commit trên local.
2. Push feature branch lên remote mà mình có quyền (repo nhóm hoặc fork).
3. Tạo **pull request** từ source branch đến destination branch đúng.
4. Đồng nghiệp thực hiện **code review**; pipeline chạy lint/test/build theo cấu hình.
5. **Merge checks** và branch restrictions xác định ai có thể merge và điều kiện bắt buộc, tùy gói/cấu hình thực tế.
6. Sau merge, nhánh đích trên remote có commit mới; các bản clone khác cần fetch/pull để nhận thay đổi.

### 10.1. Cần kiểm tra những gì khi tạo PR?

| Hạng mục | Kiểm tra |
| --- | --- |
| **Repository source/destination** | Đúng repository, đặc biệt nếu PR từ fork. |
| **Branch source/destination** | Không mở PR vào nhầm `develop`, `main` hoặc nhánh phát hành. |
| **Commit và diff** | Các commit muốn review nằm trong PR; không lẫn thay đổi chưa liên quan. |
| **Build status** | Pipeline tương ứng với commit của PR đã hoàn tất và có kết quả phù hợp. |
| **Reviewer** | Có người phù hợp, đáp ứng chính sách phê duyệt của nhóm. |
| **Branch restrictions** | Không push/merge trực tiếp để vượt quy tắc. |
| **Bảo mật** | Không có secret, credential, dữ liệu cá nhân hoặc artifact nhạy cảm trong diff. |

**Đồng bộ nhánh là một phần của chất lượng PR**, nhưng không thay thế test và review. Nếu `main` thay đổi sau khi pipeline chạy, nhóm có thể cần chạy lại kiểm thử theo commit mới/merge result theo quy trình.

### 10.2. Pipelines, webhook và runner liên quan thế nào?

- **Bitbucket Pipelines:** Một lần push lên branch có thể kích hoạt job nếu cấu hình `bitbucket-pipelines.yml` áp dụng cho branch/PR đó. Tên branch được quy định trong YAML phải khớp branch thực tế.
- **Webhook:** Push/PR có thể phát sự kiện đến ứng dụng ngoài. Đồng bộ nhiều commit có thể kích hoạt lại các quy trình tự động; không dùng branch test để gọi nhầm môi trường production.
- **Runner:** Nếu pipeline dùng runner tự quản lý, quyền network, labels, secrets và phạm vi repo/workspace vẫn do hệ thống quản lý; push không tự cấp quyền mới cho runner.
- **Bảo vệ nhánh:** Quyền Write ở repository không đồng nghĩa bạn được push trực tiếp vào `main` hoặc bỏ qua merge checks.

Ví dụ cấu hình Pipelines *minh họa*, dành cho project Node.js đã có scripts phù hợp:

```yaml
image: node:22

pipelines:
  branches:
    'feature/*':
      - step:
          name: Test feature branch
          script:
            - npm ci
            - npm test
```

Cấu hình này không tự triển khai và chỉ chạy khi Pipelines được bật, cấu hình hợp lệ và sự kiện/branch khớp theo quy tắc của Bitbucket. Đừng suy rằng mọi branch `feature/*` đã được bảo vệ chỉ vì test có thể chạy.

## 11. Dọn dẹp branch và remote-tracking refs sau merge

Khi PR đã được merge và nhánh không còn cần thiết, nhóm có thể dọn branch theo chính sách:

### 11.1. Xóa local feature branch sau khi chắc chắn an toàn

```bash
git switch main
git fetch origin
git pull --ff-only
git branch -d feature/cart-validation
```

`git branch -d` kiểm tra branch đã được merge theo điều kiện an toàn của Git; nếu branch chưa merge theo cách Git nhận diện (ví dụ squash merge), lệnh có thể từ chối. Hãy **xác minh PR đã merge và các commit cần giữ đã tồn tại ở nhánh đích** trước khi quyết định xóa local branch. Không dùng `-D` khi chưa hiểu rủi ro.

### 11.2. Xóa remote branch khi được phép

```bash
git push origin --delete feature/cart-validation
```

Lệnh này yêu cầu **xóa branch trên remote**, ảnh hưởng các thành viên cùng sử dụng và có thể bị branch restrictions từ chối. Chỉ thực hiện sau khi merge/đóng PR, theo quyền và quy định retention của nhóm; không xóa nhánh phát hành hoặc nhánh chính.

### 11.3. Prune khác xóa remote branch

```bash
git fetch --prune origin
git branch -a
```

`git fetch --prune origin` dọn **remote-tracking refs local** cho những branch đã bị xóa trên remote. Lệnh này **không xóa branch trên Bitbucket** và không tự xóa local feature branch.

Nếu một nhánh local vẫn theo dõi remote branch đã bị xóa, `git branch -vv` có thể hiển thị `[gone]`. Hãy kiểm tra PR/lịch sử trước khi dọn local branch hoặc gán upstream mới.

## 12. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `fatal: The current branch ... has no upstream branch` | Push nhánh mới chưa thiết lập tracking | Dùng `git push -u origin <ten-nhanh>` sau khi xác minh remote và branch. |
| `git pull` yêu cầu chỉ định remote/branch | Nhánh chưa có upstream hoặc cấu hình chưa rõ | Kiểm tra `git branch -vv`; dùng `git pull --ff-only origin <branch>` khi phù hợp. |
| `non-fast-forward` khi push | Remote có commit không nằm trong lịch sử local | Fetch, so commit, merge/rebase được phê duyệt, test rồi push lại. |
| `git pull --ff-only` thất bại | Lịch sử phân kỳ | Dừng, đọc log và chọn chiến lược hợp lệ; không reset/force để che lỗi. |
| `Permission denied (publickey)` | Khóa SSH sai, thiếu tài khoản/quyền | Kiểm tra URL, SSH config/credential và quyền Bitbucket. |
| `403` hoặc `repository not found` | Sai workspace/slug, tài khoản không có quyền | Đối chiếu nút Clone và quyền repository, không đoán URL. |
| Push `main` bị chặn | Branch restrictions/merge checks hoặc thiếu quyền | Push lên feature branch và tạo PR. |
| `remote origin already exists` | Repo đã có remote `origin` | Kiểm tra `git remote -v`; chỉ sửa URL có chủ đích. |
| `fatal: couldn't find remote ref main` | Remote dùng tên nhánh chính khác hoặc chưa có nhánh | Xem `git remote show origin` và `git branch -a`. |
| `branch ... already exists` | Local branch trùng tên | `git switch <branch>` hoặc chọn tên khác; không xóa branch chỉ để tạo lại. |
| `upstream/main` không tồn tại | Chưa thêm/fetch remote upstream hoặc tên nhánh khác | Kiểm tra `git remote -v`, fetch và xác nhận default branch repo gốc. |
| `git push` cập nhật nhầm repo | Local remote URL đang trỏ fork hoặc repo khác | Kiểm tra `git remote -v` trước khi push, đặc biệt trong workflow fork. |
| `[gone]` trong `git branch -vv` | Remote-tracking branch bị xóa | Kiểm tra trạng thái PR và nhánh remote; dọn local hoặc đổi tracking có chủ đích. |
| Merge/rebase xung đột | Hai phía sửa cùng phần mã | Xem `git status`, giải quyết, test và dùng đúng lệnh continue/abort. |

### 12.1. Bộ lệnh chẩn đoán an toàn

```bash
git status -sb
git remote -v
git branch -vv
git fetch origin
git remote show origin
git log --oneline --graph --decorate --all -15
```

Trong workflow fork, kiểm tra thêm `git remote -v` rồi `git fetch upstream` nếu remote đó đã được tạo hợp lệ. Các lệnh `status`, `remote`, `branch`, `log` dùng để quan sát; `fetch` cập nhật dữ liệu remote-tracking nhưng không tự merge mã.

### 12.2. Tránh sửa nhầm khi có thay đổi chưa commit

Nếu `git status` cho thấy file đang sửa, **không đổi nhánh/merge/rebase một cách máy móc**. Bạn có thể hoàn thành commit đang làm, hoặc lưu tạm bằng `git stash` nếu hiểu rõ nội dung cần khôi phục:

```bash
git status
git stash push -m "wip before sync"
# Sau khi thao tác đồng bộ hoàn tất:
git stash list
git stash apply
```

Lệnh `git stash push` mặc định có thể **không bao gồm file chưa được theo dõi**; cần kiểm tra trước. `git stash apply` giữ bản stash để bạn có thể xác minh nội dung, có thể phát sinh xung đột; không dùng `git stash drop` trước khi đã chắc chắn khôi phục đầy đủ. Stash không thay thế backup của công việc quan trọng.

## 13. Case study: hai lập trình viên cùng sửa checkout-api

### Bối cảnh

Nhóm Commerce quản lý repository Bitbucket private `acme-engineering/checkout-api`. Nhánh `main` được bảo vệ; mọi thay đổi cần PR và pipeline xanh. An và Bình cùng làm trên feature branch `feature/cart-validation` để triển khai kiểm tra số lượng sản phẩm.

**Trạng thái ban đầu:**

1. An tạo local feature branch và push bằng `git push -u origin feature/cart-validation`.
2. Bình fetch và checkout branch tracking từ `origin/feature/cart-validation`.
3. Bình commit một unit test và push; remote branch có commit mới mà local của An chưa có.
4. An có thêm commit sửa validation ở máy mình rồi thử `git push`.

Git từ chối **non-fast-forward** vì Bình đã đưa thay đổi lên remote.

### Cách xử lý đề xuất

An thực hiện:

```bash
git status -sb
git fetch origin
git log --oneline --left-right --graph \
  origin/feature/cart-validation...feature/cart-validation

git switch feature/cart-validation
git merge origin/feature/cart-validation
```

Nếu xung đột, An sửa đúng logic, chạy unit test, hoàn tất merge rồi:

```bash
git push
```

Sau đó nhóm tạo/cập nhật PR vào `main`, review diff và kiểm tra trạng thái Bitbucket Pipelines. Nếu `main` cũng có commit mới, An cân nhắc merge `origin/main` vào feature branch rồi kiểm thử lại theo quy trình.

**Bài học:** Push bị từ chối có thể là **một cơ chế bảo vệ lịch sử**. Dùng fetch để nhìn commit mới, tích hợp công việc của đồng đội, rồi push; không dùng force push để “thắng” remote. Nhánh tracking và quyền PR giúp nhóm cùng quản lý một thay đổi mà không mất commit.

## 14. Bài thực hành

**Bối cảnh:** Bạn có repository sandbox Bitbucket `git-sync-lab` thuộc workspace được cấp phép. Repository có nhánh `main`, một README và quyền tạo feature branch. Bài tập không yêu cầu quyền admin.

### Phần A — Tạo, push và theo dõi branch

1. Clone repo, kiểm tra `git remote -v` và `git branch -vv`.
2. Fetch và cập nhật local `main` bằng `git pull --ff-only`.
3. Tạo nhánh `feature/sync-practice` và file `sync-practice.md` mô tả mục đích.
4. Stage, xem diff, commit, push bằng `git push -u origin feature/sync-practice`.
5. Chạy `git branch -vv` và `git ls-remote --heads origin feature/sync-practice`.
6. Mở trang Branches trên Bitbucket; đối chiếu SHA của commit.

### Phần B — Đồng bộ thay đổi từ remote

1. Nhờ người hướng dẫn/đồng đội được cấp quyền tạo thêm một commit trên **nhánh thử nghiệm** (hoặc dùng clone thứ hai của chính bạn trong sandbox).
2. Ở clone thứ nhất, chạy `git fetch origin` và so sánh local branch với remote-tracking branch.
3. Nếu local không có commit riêng, dùng `git pull --ff-only` để đồng bộ.
4. Nếu cả hai phía có commit, lập sơ đồ commit và thực hiện **merge** theo chính sách lab; kiểm tra xung đột và chạy test phù hợp.
5. Push lại, xác nhận cả hai commit của hai phía xuất hiện trên Bitbucket.

### Phần C — Mô phỏng fork (nếu workspace cho phép)

1. Tạo fork demo từ repo gốc trong workspace sandbox được phép.
2. Clone fork thành `origin` và thêm repo gốc thành `upstream`.
3. Chạy `git remote -v`, `git fetch upstream`, xác minh `upstream/main`.
4. Đồng bộ local `main` bằng `git merge --ff-only upstream/main`, rồi push lên `origin/main` nếu quyền cho phép.
5. Tạo branch tính năng, push lên fork và xác định **source/destination repo + branch** khi mở PR.

Nếu không được phép fork mã của tổ chức, chỉ mô phỏng hai remote bằng sơ đồ và mô tả lệnh sẽ thực hiện trên tài nguyên được cấp phép. Không tạo repo công khai chứa mã nội bộ để làm bài.

### Phần D — Phân tích một lỗi

Giả sử sau lệnh push Git báo:

```text
! [rejected] feature/sync-practice -> feature/sync-practice (non-fast-forward)
```

Viết một quy trình xử lý gồm: xác minh URL và nhánh, fetch, quan sát commit mới, chọn merge/rebase phù hợp, xử lý xung đột, kiểm tra test và push lại. Giải thích vì sao không được force push mặc định.

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Đúng repository | `git remote -v` khớp workspace và repo sandbox. |
| Push và tracking | Feature branch có trên Bitbucket, `git branch -vv` cho thấy đúng upstream branch. |
| Hiểu fetch/pull | Phân biệt fetch chỉ cập nhật refs, pull có thể tích hợp vào current branch. |
| Đồng bộ lịch sử | Có thể giải thích ahead/behind và xử lý non-fast-forward mà không mất commit. |
| Đồng bộ fork | Phân biệt `origin` là fork, `upstream` là repo gốc và biết push vào đúng nơi. |
| Quy trình PR | Chọn đúng source/destination, kiểm tra reviewer và CI theo chính sách. |
| Bảo mật | Không push token/secret, không bypass branch restrictions, không force push trái phép. |

## 15. Câu hỏi tự kiểm tra

**1. `git push -u origin feature/x` khác `git push origin feature/x` ở điểm nào?**  
Cả hai đều cố gắng push branch tới remote; `-u` còn thiết lập upstream tracking cho local branch khi thao tác thành công.

**2. `origin/feature/x` có nằm trên máy chủ Bitbucket không?**  
Tên `origin/feature/x` là **remote-tracking ref lưu tại local**, dùng để phản ánh branch `feature/x` của remote `origin` ở lần cập nhật gần nhất.

**3. Sau `git fetch origin`, working branch đã có commit mới của `origin/main` chưa?**  
Chưa chắc. Fetch tải thông tin và cập nhật remote-tracking refs, không tự merge vào branch đang checkout.

**4. `git pull --ff-only` khi đứng ở `feature/x` có tự cập nhật từ `main` không?**  
Không. Khi có upstream, nó cập nhật current branch theo **upstream branch** của chính branch đó, không mặc định theo `main`.

**5. Tại sao `git status -sb` có thể hiển thị `ahead 2, behind 1`?**  
Vì local và upstream-tracking branch đã phân kỳ; mỗi phía có commit mà phía kia chưa chứa. Cần fetch để bảo đảm remote-tracking mới nhất trước khi so.

**6. Khi nào nên dùng merge thay cho rebase?**  
Khi nhánh đã được nhiều người sử dụng hoặc cần giữ SHA của các commit đã chia sẻ; merge thường an toàn hơn về lịch sử công khai.

**7. Tại sao `--force-with-lease` vẫn cần thận trọng?**  
Vì đây vẫn là thao tác có thể viết lại lịch sử remote. Điều kiện kiểm tra giúp giảm rủi ro nhưng không bảo đảm không ảnh hưởng đồng đội, đặc biệt khi thông tin remote-tracking bị cập nhật ngoài ý muốn.

**8. Trong workflow fork, push nên gửi đến `origin` hay `upstream`?**  
Thông thường gửi đến **`origin` (fork của bạn)** rồi tạo PR về `upstream` (repo gốc); phải kiểm tra URL và quyền thực tế.

**9. `git fetch --prune origin` có xóa branch trên Bitbucket không?**  
Không. Nó dọn các remote-tracking refs local không còn tồn tại trên remote.

**10. Push thành công có nghĩa PR đã merge và code đã deploy không?**  
Không. Push chỉ cập nhật branch remote; PR, review, merge checks, pipelines và triển khai là các bước riêng cần điều kiện tương ứng.

**11. Lỗi non-fast-forward có nên xử lý bằng `git push --force` không?**  
Không. Trước hết phải fetch, so commit và tích hợp thay đổi một cách có kiểm soát; force push có nguy cơ ghi đè lịch sử đồng nghiệp.

**12. Vì sao nên kiểm tra `git remote -v` trước khi push trong repo fork?**  
Vì tên remote chỉ là cấu hình local; `origin` có thể trỏ fork hoặc repo khác. Push nhầm nơi có thể gây lộ mã hoặc làm sai quy trình review.

## Tóm tắt

**Đẩy nhánh** đưa commit local lên Bitbucket, trong khi **tracking** giúp Git biết nhánh remote nào là đối tác đồng bộ của local branch. `git fetch` cập nhật dữ liệu remote-tracking, `git pull --ff-only` chỉ fast-forward theo upstream, còn merge/rebase tích hợp thay đổi theo chiến lược của nhóm. Khi gặp phân kỳ hoặc non-fast-forward, hãy đọc lịch sử trước khi sửa và ưu tiên bảo toàn commit đồng đội. Trong workflow **fork**, cần xác định rõ `origin` (fork) và `upstream` (repository gốc), đồng bộ từ gốc nhưng push vào nơi mình có quyền, rồi mở PR đúng đích. Những thao tác này là nền tảng để cộng tác Git an toàn với branch restrictions, code review, Bitbucket Pipelines và phát hành DevOps.
