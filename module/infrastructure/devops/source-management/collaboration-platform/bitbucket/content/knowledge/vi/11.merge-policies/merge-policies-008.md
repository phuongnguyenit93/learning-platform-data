# Giải quyết xung đột và kiểm tra lại nhánh đích trước khi hợp nhất

## 1. Mục tiêu bài học

Một pull request (PR) có thể được review và có pipeline xanh vào buổi sáng, nhưng tới lúc chuẩn bị merge thì **nhánh đích đã nhận thêm commit từ người khác**. Hai nhánh có thể sửa cùng một đoạn mã, đổi tên cùng một file hoặc thay đổi những phần khác nhau nhưng kết hợp lại tạo lỗi nghiệp vụ. Khi đó, người phụ trách cần giải quyết xung đột và **kiểm tra lại kết quả dự kiến trên nhánh đích mới nhất**, thay vì vội chọn nút **Merge**.

Bài thuộc chương **Quy tắc hợp nhất** của module cộng tác phát triển trên **Bitbucket Cloud**. Nội dung kết nối thao tác Git với pull request, code review, branch restrictions, merge checks, Bitbucket Pipelines, runner, quyền truy cập và quy trình phát hành theo nhóm.

Sau bài này, bạn có thể:

1. Phân biệt **nhánh nguồn (source)**, **nhánh đích (destination)**, **merge conflict**, **branch behind** và **semantic conflict**.
2. Phát hiện đúng loại xung đột trên PR và xác định commit hiện tại của cả hai nhánh.
3. Cập nhật nhánh nguồn bằng cách merge nhánh đích vào nguồn; biết lúc nào có thể cân nhắc rebase hoặc chức năng **Sync now**.
4. Giải quyết các trường hợp conflict phổ biến, đánh dấu đã xử lý, chạy kiểm tra và đẩy thay đổi lên đúng nhánh nguồn.
5. Xác minh lại **diff, danh tính/nhánh, reviewer, tasks, build trên commit mới nhất, merge checks** và trạng thái đích trước khi merge.
6. Hạn chế race condition khi nhiều PR cùng hướng vào một nhánh; nhận biết vai trò của **merge queue** khi được bật.
7. Thực hiện một bài lab không chạm vào nhánh production và lập biên bản xử lý xung đột có thể truy vết.

> **Phạm vi:** Ví dụ sử dụng Bitbucket Cloud tại https://bitbucket.org và Git CLI. Giao diện có thể khác theo phiên bản, quyền và gói dịch vụ. Không dùng ví dụ này để push vào nhánh được bảo vệ hoặc sửa repository production khi chưa được giao quyền.

## 2. Vì sao PR đột nhiên không thể hợp nhất?

Giả sử repo `engineering-demo/checkout-api` có nhánh đích `main`. Developer tạo nhánh `feature/PAY-218-idempotency` từ commit `A`, sau đó làm việc và mở PR. Trong lúc reviewer đọc code, người khác merge một PR vào `main`.

~~~mermaid
flowchart TD
    A["A — commit chung ban đầu"] --> B["B — main: đổi logic retry"]
    A --> C["C — feature: đổi logic retry"]
    B --> D["Nhánh đích mới nhất: main"]
    C --> E["Nhánh nguồn: feature/PAY-218-idempotency"]
    D -. "Merge cần giải quyết xung đột" .-> F["Kết quả tích hợp đã kiểm tra"]
    E -. "Merge cần giải quyết xung đột" .-> F
    F --> G["PR review lại + CI + merge checks"]
~~~

**Merge conflict** xảy ra khi Git không thể tự xác định kết quả hòa giải các thay đổi, chẳng hạn hai phía sửa những dòng chồng lấn hoặc một phía xóa file mà phía kia vẫn sửa. Bitbucket phát hiện conflict và có thể **vô hiệu hóa nút Merge** cho tới khi xung đột được giải quyết ở Git.

**Branch behind** chỉ nói rằng nhánh nguồn chưa chứa các commit mới trên đích. Một PR behind **không nhất thiết có conflict**; có thể đồng bộ nhanh, nhưng việc có merge được hay không còn tùy chiến lược merge và chính sách của repository.

**Semantic conflict** nguy hiểm hơn ở chỗ Git **không báo conflict**, nhưng hai thay đổi kết hợp tạo lỗi: ví dụ nhánh A đổi format API response, nhánh B vẫn giả định format cũ. Vì vậy, **“Git merge không conflict” không tương đương “ứng dụng vẫn đúng”**.

| Hiện tượng | Git/Bitbucket quan sát | Cần làm |
| --- | --- | --- |
| **Behind nhưng không conflict** | Source thiếu commit mới từ destination. | Xem chính sách yêu cầu cập nhật source không; kiểm tra/test trên trạng thái tích hợp. |
| **Text conflict** | Cùng phần file được sửa theo cách Git không thể hòa giải. | Chọn nội dung đúng, xóa markers, stage, tạo commit giải quyết, test. |
| **Modify/delete hoặc rename conflict** | Một phía đổi/xóa file, phía kia còn sửa/di chuyển. | Xác định file nào cần tồn tại và điều chỉnh imports/tests tương ứng. |
| **Binary/generated file conflict** | Git không tự kết hợp ảnh, file nhị phân hoặc output sinh tự động. | Chọn nguồn đúng hoặc tái tạo theo quy trình đáng tin cậy. |
| **Không conflict nhưng CI lỗi** | Git tự hợp nhất, ứng dụng/test sai sau kết hợp. | Phân tích thay đổi đích mới nhất, sửa logic và test trước merge. |
| **Conflict vừa được xử lý lại xuất hiện** | Destination có commit mới, source lại bị tụt hoặc PR khác vừa merge. | Fetch lại, kiểm tra SHA mới và đồng bộ thêm nếu cần. |

Tài liệu nền: [Atlassian — Resolve merge conflicts](https://support.atlassian.com/bitbucket-cloud/docs/resolve-merge-conflicts).

## 3. Trước khi động vào Git: xác định đúng nguồn, đích và quyền

Một PR minh họa:

| Trường | Giá trị ví dụ | Điểm phải kiểm tra |
| --- | --- | --- |
| Workspace | `engineering-demo` | Đúng workspace đang sở hữu repo. |
| Repository | `checkout-api` | Không nhầm repo khác có branch cùng tên. |
| PR | `#57` | Trạng thái **Open**, không phải Merged/Declined. |
| Source branch | `feature/PAY-218-idempotency` | Nhánh có commit cần đưa vào. |
| Destination branch | `main` | Nhánh nhận thay đổi sau merge. |
| Source remote | `origin` | Repo/nhánh mà bạn được phép push. |
| Destination remote | `origin` hoặc `upstream` | Khác nhau nếu source đến từ fork. |

### 3.1. Xác minh trên Bitbucket Cloud

1. Mở PR đúng theo URL và kiểm tra **Source → Destination**.
2. Mở các tab **Diff/Files changed**, **Commits**, **Overview/Activity**.
3. Đọc cảnh báo về **Merge conflicts**, **branch behind**, build, approvals và unresolved tasks.
4. Xác minh **merge strategy** nhóm sử dụng (Merge commit, Squash, Rebase/Fast-forward nếu được phép).
5. Ghi người đang sở hữu nhánh nguồn: nếu nhiều người cùng push, thống nhất người sẽ cập nhật branch.
6. Không đổi **destination** chỉ để làm biến mất conflict, vì việc đó có thể gửi mã tới sai nhánh hoặc phát hành tính năng chưa sẵn sàng.

### 3.2. Xác minh trên máy

Đứng trong bản clone đúng repository:

~~~bash
git remote -v
git status
git branch --show-current
git fetch origin
git branch -a
git log -1 --format="%H %s" origin/main
git log -1 --format="%H %s" origin/feature/PAY-218-idempotency
~~~

**Điều kiện trước khi merge/rebase:** `git status` phải không có thao tác merge/rebase/cherry-pick dang dở và không có thay đổi local chưa được quản lý. Nếu đang sửa file khác, hãy **commit phần hợp lệ vào nhánh đúng hoặc lưu an toàn theo quy trình team**, không chạy lệnh có thể làm mất thay đổi.

Số SHA từ `origin/main` và `origin/feature/...` là **ảnh chụp tại thời điểm fetch**. Mỗi lần đích nhận commit mới, các giá trị có thể thay đổi; cần fetch lại trước quyết định cuối.

### 3.3. Nhận diện nhánh lệch

~~~bash
git log --oneline --left-right origin/main...origin/feature/PAY-218-idempotency
git rev-list --left-right --count origin/main...origin/feature/PAY-218-idempotency
git diff --stat origin/main...origin/feature/PAY-218-idempotency
~~~

Ở `git rev-list --left-right --count A...B`, hai số lần lượt là số commit **chỉ ở A** và **chỉ ở B** (theo tập symmetric difference). Ví dụ `3 2` nghĩa là đích `main` có 3 commit phía nguồn chưa có và feature có 2 commit phía đích chưa có. Đây là thông tin quan hệ lịch sử, **không phải phép đo số conflict**.

Với `git diff A...B`, ba dấu chấm lấy **merge-base(A,B)** làm mốc so sánh tới B; cách hiểu này khác `git log A...B`. Nếu đã xảy ra squash/rebase hoặc source fork, phải kiểm tra commit graph và diff thực tế của PR, không suy từ một lệnh duy nhất.

## 4. Chọn phương án cập nhật nhánh nguồn

Trong đa số đội phát triển có PR và nhiều người dùng chung branch, phương án dễ giải thích và ít phá lịch sử là **merge destination mới nhất vào source**, giải quyết conflict ở source rồi push source. Hai phương án khác cần cân nhắc kỹ:

| Phương án | Cách thực hiện | Ưu điểm | Giới hạn/rủi ro |
| --- | --- | --- | --- |
| **Merge destination → source** | `git merge origin/main` khi đang đứng trên feature. | Giữ SHA commit cũ; không rewrite history đã chia sẻ; phù hợp PR đang review. | Có thêm merge commit; cần test kết quả tích hợp và xem lại diff. |
| **Rebase source lên destination** | `git rebase origin/main` khi đứng trên feature. | Lịch sử tuyến tính nếu được phép; đưa commit feature lên base mới. | **Đổi SHA** các commit được replay; push lại thường cần force-with-lease; có thể làm thay đổi trạng thái review và ảnh hưởng người khác. |
| **Sync now** trên Bitbucket | Tại branch/Commits có tùy chọn **Sync now → Sync** khi khả dụng. | Tiện với branch đang behind và không có tình huống cần xử lý thủ công. | Không thay thế việc đọc diff/test; khi có conflict phức tạp vẫn phải xử lý ở local. |
| **Merge queue** ở nhánh đích | Dùng nút **Add to Merge Queue** khi repo đã cấu hình. | Kiểm thử kết quả merge dự kiến với đích và các PR trong queue. | Cần gói và Pipelines hỗ trợ, do admin cấu hình; không miễn trừ review hoặc giải quyết conflict. |

**Quy ước ví dụ của bài:** Trừ khi phần riêng về rebase nói khác, luôn dùng **Merge destination vào source**. Không thực hiện `git merge feature` khi đang checkout `main` rồi push `main` từ máy chỉ để “sửa conflict”; đó là thao tác trực tiếp vào nhánh đích và có thể bỏ qua quy trình PR của nhóm.

Tài liệu tham khảo: [Merge a pull request in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request-in-bitbucket-cloud/) và [Git — git-merge](https://git-scm.com/docs/git-merge).

## 5. Quy trình an toàn: merge đích mới nhất vào source

Giả sử PR từ `feature/PAY-218-idempotency` sang `main` trong **cùng một repository** và cả hai branch đều đã được push. Mỗi bước đều có điểm dừng để tránh ghi nhầm.

### Bước 1 — Đồng bộ thông tin remote

~~~bash
git fetch origin
git switch feature/PAY-218-idempotency
git status
git pull --ff-only origin feature/PAY-218-idempotency
~~~

`git pull --ff-only` chỉ cho phép cập nhật local nếu có thể fast-forward và **không tự tạo merge commit ngoài kế hoạch**. Nếu báo local/remote đã phân kỳ, dừng để xem commit graph, hỏi người đã push và chọn cách đồng bộ phù hợp; **không dùng `git reset --hard` hoặc force push để “làm sạch” cho nhanh**.

Nếu local branch chưa tồn tại nhưng đã có trên remote, có thể tạo nhánh tracking:

~~~bash
git fetch origin
git switch --track origin/feature/PAY-218-idempotency
~~~

Chỉ chạy lệnh tracking khi nhánh local chưa tồn tại và tên branch/source đúng. Với Git phiên bản cũ, có thể dùng `git checkout -b <name> origin/<name>` theo cú pháp tương đương.

### Bước 2 — Thử merge đích vào source

Đang đứng trên **source branch**, không phải `main`:

~~~bash
git branch --show-current
git merge origin/main
~~~

Hai kết quả có thể xảy ra:

- **Merge sạch:** Git tạo merge commit hoặc fast-forward tùy lịch sử; tiếp tục chạy test và kiểm tra diff trước push.
- **Có conflict:** Git dừng khi đang merge, ghi thông tin xung đột trong working tree/index. Không được push source khi còn file unresolved; chuyển sang bước 3.

Không dùng `git merge -X ours`, `git checkout --ours .` hoặc `git checkout --theirs .` một cách đại trà để giấu conflict: chúng có thể làm mất sửa đổi hợp lệ của một phía.

### Bước 3 — Liệt kê conflict

~~~bash
git status
git diff --name-only --diff-filter=U
git ls-files -u
~~~

Ý nghĩa:

- `git status` có thể hiển thị `both modified`, `deleted by us`, `deleted by them` hoặc các dạng xung đột khác.
- `--diff-filter=U` chỉ các đường dẫn có trạng thái **unmerged**.
- `git ls-files -u` liệt kê entry ở nhiều stage của Git index; hữu ích khi công cụ diff không hiển thị rõ tất cả phía.

Lưu tên file cần xử lý; nếu conflict liên quan phần mã của domain khác (payment, bảo mật, migration), liên hệ owner có chuyên môn trước khi chọn kết quả.

### Bước 4 — Hiểu và chỉnh conflict markers

Ví dụ cả source và destination cùng sửa file `src/payment/retry.js`. Sau `git merge origin/main` ở **source branch**, nội dung có thể hiển thị:

~~~javascript
<<<<<<< HEAD
const retries = 1; // feature: giảm retry để tránh giao dịch lặp
=======
const retries = 3; // main: tăng retry cho lỗi mạng tạm thời
>>>>>>> origin/main
~~~

Trong **merge này**, `HEAD` đại diện cho **feature đang checkout** và `origin/main` đại diện cho phía đưa vào. Hai thay đổi không nhất thiết loại trừ nhau; nếu nghiệp vụ cần retry 3 lần nhưng mỗi request phải có idempotency key, cách giải quyết đúng có thể là thiết kế lại code:

~~~javascript
const retries = 3;
// Mỗi lần retry phải dùng lại cùng idempotency key được kiểm soát.
~~~

Nội dung trên chỉ để minh họa quyết định hợp nhất. **Không thay thế** phân tích kỹ thuật cụ thể về retry, idempotency, transaction và rủi ro phát sinh giao dịch trùng.

**Quy trình chỉnh:** Đọc cả hai phía, xác định mục đích của commit ở source/destination, chọn logic cuối cùng có kiểm chứng; xóa toàn bộ `<<<<<<<`, `=======` và `>>>>>>>`, lưu file rồi chạy test. Không để nguyên markers vào commit. Dùng trình soạn thảo có 3-way merge view nếu giúp đối chiếu tốt hơn.

Lệnh tham khảo để xem từng phiên bản của file khi đang merge:

~~~bash
git show :1:src/payment/retry.js
git show :2:src/payment/retry.js
git show :3:src/payment/retry.js
~~~

Trong **merge thông thường**, stage `1` là base chung, stage `2` là phiên bản từ source đang checkout (`ours`), stage `3` là phía được merge vào (`theirs`). Với **rebase**, ý nghĩa `ours/theirs` dễ gây nhầm vì cơ chế replay commit trên base mới; hãy đọc phần 8 trước khi dùng các tùy chọn đó.

### Bước 5 — Stage file đã hòa giải và hoàn tất merge

Chỉ sau khi xử lý mọi file:

~~~bash
git diff --check
git diff --name-only --diff-filter=U
git add src/payment/retry.js
git status
git merge --continue
~~~

`git diff --check` phát hiện một số lỗi whitespace, **không phải công cụ quét toàn bộ conflict marker**. Cần kiểm tra cả file đã xử lý và dùng lệnh tìm marker trong các file liên quan (ví dụ `git grep -n '<<<<<<<' -- src/payment/retry.js`) hoặc chức năng kiểm tra của editor/CI.

Nếu có nhiều file, `git add` từng file **sau khi thực sự hòa giải**. Lệnh `git merge --continue` tạo merge commit khi đang có merge chưa hoàn tất; nếu Git báo không còn merge đang chạy, kiểm tra `git status` và lịch sử trước khi làm tiếp. Không tạo thêm một commit rỗng chỉ để làm đẹp lịch sử.

Nếu quyết định **hủy thao tác merge đang dở**:

~~~bash
git merge --abort
git status
~~~

`git merge --abort` cố khôi phục trạng thái trước merge, nhưng Git cảnh báo việc này có thể không khôi phục hoàn hảo các chỉnh sửa chưa commit trong một số tình huống. Vì vậy điều kiện **working tree sạch trước khi merge** rất quan trọng; không dùng `reset --hard` thay thế theo thói quen.

### Bước 6 — Chạy kiểm thử trước khi push

Kiểm tra lại toàn bộ nội dung:

~~~bash
git status
git log -5 --oneline --decorate
git diff --stat origin/main...HEAD
git diff --check origin/main...HEAD
~~~

Sau đó chạy bộ test/lint/build **thực tế của repository** (không có một lệnh chung cho mọi ngôn ngữ). Với thay đổi liên quan DB, API hoặc authentication, bổ sung integration/contract/security tests phù hợp. Chỉ ghi PASS khi đã chạy và quan sát kết quả.

Nếu test thất bại do cách xử lý conflict, sửa trên **source branch**, tạo commit mới rồi review lại; không bỏ qua lỗi để đẩy merge commit.

### Bước 7 — Push đúng source branch

~~~bash
git branch --show-current
git push origin feature/PAY-218-idempotency
~~~

Trong quy trình merge ở phần này, push là **non-force**. Nếu bị từ chối non-fast-forward, rất có thể source remote đã có commit mới từ người khác. **Dừng, fetch và điều tra**; không tự chuyển sang `--force`.

Trở lại Bitbucket PR `#57`, refresh trang và kiểm tra conflict warning đã biến mất hay chưa. PR vẫn **Open**; push source không đồng nghĩa đã merge vào destination.

## 6. Khi PR dùng fork hoặc source repository khác

Không phải PR nào cũng có source và destination ở cùng remote. Với fork, local thường có:

~~~text
origin    git@bitbucket.org:contributor/checkout-api.git
upstream  git@bitbucket.org:engineering-demo/checkout-api.git
~~~

Ở đây `origin` là **fork mà contributor có quyền push**, còn `upstream` là repository gốc chứa destination `main`. **Phải xác minh `git remote -v` thực tế**, không suy theo tên.

Để lấy destination mới:

~~~bash
git fetch upstream
git fetch origin
git switch feature/PAY-218-idempotency
git pull --ff-only origin feature/PAY-218-idempotency
git merge upstream/main
~~~

Giải quyết conflict, chạy test và hoàn tất merge như phần 5. Khi cập nhật PR, push **nhánh nguồn về fork**, không đẩy trực tiếp vào `upstream/main`:

~~~bash
git push origin feature/PAY-218-idempotency
~~~

Nhóm dự án gốc có thể không cho contributor push upstream, và đó là thiết kế quyền bình thường. Nếu bạn thiếu quyền cập nhật source branch của người khác, phối hợp với chủ fork/author, không mượn token quản trị hay dùng bot có quyền rộng hơn để đi đường vòng.

## 7. Các loại conflict thường gặp và cách giải quyết đúng

### 7.1. Text conflict: cùng sửa một đoạn

Ví dụ hai bên sửa điều kiện giới hạn retry. Cần đối chiếu **ý định hành vi**, không chỉ ưu tiên “nhánh mới hơn”. Nếu reviewer chọn phiên bản phía source nhưng làm mất kiểm tra lỗi đã merge trên destination, conflict sẽ biến thành lỗi hồi quy.

**Kiểm tra:** test nhánh đích mới, test thay đổi nguồn và integration test ở tình huống hai luồng kết hợp. Đừng chỉ kiểm tra code có compile.

### 7.2. Modify/delete conflict

Một nhánh xóa `src/legacy-payment.js`, nhánh kia sửa file này. Git không biết file có nên tồn tại hay không. Cần hỏi:

- File đã được thay bằng module mới nào?
- Logic vừa sửa có phải **được port sang module mới**, thay vì khôi phục file cũ?
- Các import, routing, schema và test còn dùng file cũ không?

Sau khi quyết định, dùng editor tạo/kết hợp nội dung đúng, hoặc `git rm <path>` nếu thật sự cần giữ thao tác xóa, rồi stage và test. **Không chọn “giữ file” chỉ để hết conflict**, vì có thể khôi phục mã đã bị xóa có chủ đích vì lý do bảo mật.

### 7.3. Rename/rename hoặc rename/modify

Hai bên đổi tên một file khác nhau hoặc một bên đổi tên còn bên kia sửa nội dung. Xác định **đường dẫn cuối cùng được đội chấp nhận**, di chuyển nội dung hợp lệ vào đó, sửa imports và tài liệu liên quan, stage các đường dẫn đã thêm/xóa. Xem `git status` để biết Git còn ghi entry unmerged nào.

### 7.4. Binary, file generated và lockfile

Ảnh, font, artifact nhị phân không thể ghép từng dòng bằng conflict markers. Với file generated hoặc lockfile do các thay đổi dependency, nhiều trường hợp tốt nhất là:

1. Xác định **input/source of truth** cho file.
2. Kết hợp source và dependency declaration đúng theo yêu cầu.
3. Chạy generator/package manager **phiên bản được dự án quy định** để tái tạo output.
4. Kiểm tra diff cuối, license/dependency changes và test build.

Không tự chọn toàn bộ `ours` hoặc `theirs` để thắng conflict của lockfile nếu điều đó bỏ qua một dependency quan trọng. Với binary, cần chọn phiên bản đúng hoặc tái dựng từ nguồn; reviewer nên kiểm chứng bằng công cụ chuyên dụng.

### 7.5. Config, migration, phân quyền và secret

Những conflict trong `bitbucket-pipelines.yml`, deployment config, IAM, permissions, schema migration, webhook hay cơ chế token có thể **rất nhạy cảm dù chỉ vài dòng**. Cần chủ sở hữu DevOps/security và thử nghiệm trên môi trường an toàn. Không in secret vào PR comment/log để minh họa conflict. Nếu một nhánh đã thu hồi quyền hoặc thay khóa bí mật, không khôi phục cấu hình cũ chỉ vì `ours` có vẻ quen thuộc.

### 7.6. Semantic conflict không có marker

Ví dụ:

- PR A đổi API từ `amount` sang `amount_minor_units`.
- PR B thêm validation vẫn đọc `amount`.
- Git tự merge vì hai nhánh sửa file khác nhau.
- Kiểm thử tích hợp sau merge mới phát hiện validation không chạy đúng.

**Bài học:** Sau khi giải quyết conflict, phải chạy **test phù hợp trên kết quả tích hợp**; kể cả Git không báo conflict vẫn cần kiểm tra logic giữa các module.

## 8. Phương án thay thế: rebase nhánh nguồn lên đích mới nhất

Rebase **replay các commit source** trên commit đích mới thay vì tạo một merge commit kết hợp hai nhánh. Nhóm có thể chọn để duy trì lịch sử tuyến tính, nhưng đây là thao tác **đổi commit ID** và thường không phù hợp khi nhiều người cùng làm trên source.

**Chỉ cân nhắc khi:** Branch do bạn sở hữu, người tham gia đã đồng ý, không có PR phụ thuộc chưa chuẩn bị, không có chính sách cấm force push và bạn hiểu ảnh hưởng tới approvals/CI.

### 8.1. Thực hiện trên nhánh cá nhân được cho phép

~~~bash
git fetch origin
git switch feature/PAY-218-idempotency
git status
git rebase origin/main
~~~

Nếu conflict:

~~~bash
git status
# Sửa từng file bằng editor, kiểm tra đúng logic và xóa conflict markers.
git add src/payment/retry.js
git rebase --continue
~~~

Có thể phải lặp bước sửa/add/continue **nhiều lần**, vì rebase replay từng commit. Khi cần hủy:

~~~bash
git rebase --abort
~~~

Không dùng `git rebase --skip` tùy tiện: lệnh này **bỏ qua một commit đang replay** và có thể làm mất sửa đổi cần thiết. Đọc commit đang áp dụng và thảo luận với maintainer trước nếu đó không phải commit rỗng/đã được tích hợp tương đương.

### 8.2. Đừng nhầm ours/theirs trong rebase

Khi **merge** destination vào source, `ours` thường là source (branch đang checkout), `theirs` là destination (nhánh được đưa vào).

Khi **rebase** source lên destination, Git đang áp dụng các commit source lên nền destination. Trong conflict tại một bước replay, `ours` thường biểu diễn **chuỗi hiện đã rebase lên destination**, còn `theirs` là **commit source đang được replay**. Vì thế, dùng `--ours` trong rebase để “giữ code của mình” thường cho kết quả **ngược ý định**. Hãy xem diff/3-way view và ý nghĩa commit, tránh shortcut kiểu chọn toàn bộ một phía.

### 8.3. Push sau rebase là một quyết định phối hợp

Do SHA commit đã đổi, `git push` thường bị remote từ chối non-fast-forward. Với **nhánh cá nhân được phê duyệt rewrite**, sau khi fetch, kiểm tra remote còn đúng trạng thái mà bạn dự kiến rồi mới xem xét:

~~~bash
git push --force-with-lease origin feature/PAY-218-idempotency
~~~

**Không phải lệnh mặc định.** `--force-with-lease` an toàn hơn `--force` nhờ kiểm tra ref remote có đổi so với kỳ vọng, nhưng **không bảo vệ tuyệt đối** nếu môi trường có tác vụ tự fetch tự động, hoặc bạn chưa xác minh những commit của người khác. Trên nhánh dùng chung, nhánh được bảo vệ hoặc PR có nhiều người phụ thuộc, ưu tiên **merge destination → source** để tránh rewrite.

Sau rebase, kiểm tra **PR diff, commit list, trạng thái review/approvals và build**. Theo cấu hình của Bitbucket, approvals có thể bị reset sau source branch update; reviewer phải xem phần code thay đổi trên commit mới.

Tham khảo: [Git — git-rebase](https://git-scm.com/docs/git-rebase).

## 9. Kiểm tra lại nhánh đích và PR sau khi xử lý conflict

Đây là phần **quan trọng nhất của bài**: không chỉ làm cho nút Merge khả dụng mà phải xác minh **những gì thực sự sắp đi vào nhánh đích**.

### 9.1. Lấy SHA đích mới nhất

Ngay trước quyết định merge, chạy trong bản clone:

~~~bash
git fetch origin
git log -1 --format="%H %s" origin/main
git log -1 --format="%H %s" origin/feature/PAY-218-idempotency
git rev-list --left-right --count origin/main...origin/feature/PAY-218-idempotency
~~~

Đối chiếu **SHA đích** với SHA bạn đã dùng khi giải quyết conflict. Nếu `main` lại được cập nhật, cần **tính lại trạng thái PR**, xem có phải đồng bộ nguồn và chạy lại test hay không. Giữa lần fetch cuối và thời điểm người merge bấm nút, đích vẫn có thể đổi; trang PR/merge queue phải phản ánh trạng thái mới nhất.

**Không thể đảm bảo trạng thái “đích mới nhất mãi mãi” chỉ bằng một lần fetch**. Đối với nhánh bận, nhóm cần chính sách merge ngay sau check, hoặc sử dụng merge queue nếu phù hợp.

### 9.2. Xem diff và commit đúng ngữ cảnh

Trong Bitbucket PR:

1. Xác nhận **Source/Destination** không bị đổi nhầm.
2. Mở **Files changed/Diff** và tìm các file vừa xử lý conflict.
3. Kiểm tra không xuất hiện file ngoài phạm vi, commit của nhánh khác hoặc cấu hình bảo mật bị khôi phục nhầm.
4. Mở **Commits** để biết có merge commit mới trên source hoặc commit được replay sau rebase.
5. So sánh hành vi mong muốn với issue/ticket, tài liệu API và code của destination mới nhất.

Với local clone:

~~~bash
git diff --stat origin/main...origin/feature/PAY-218-idempotency
git diff --check origin/main...origin/feature/PAY-218-idempotency
git log --oneline origin/main..origin/feature/PAY-218-idempotency
~~~

**Điểm cần nhớ:** Diff ba chấm đại diện thay đổi phía source so với merge base; nó **không luôn mô tả đầy đủ kết quả hợp nhất cuối cùng**, nhất là khi destination có thay đổi mới hoặc có semantic conflict. Vì vậy kiểm tra thêm build/test với kết quả tích hợp thực tế.

### 9.3. Kiểm tra lại review và tasks

Các câu hỏi phải trả lời trước merge:

| Câu hỏi | Dữ liệu cần kiểm chứng |
| --- | --- |
| Tác giả đã mô tả cách giải quyết conflict? | Comment PR, commit message và thay đổi trong Files changed. |
| Reviewer đã xem phần code mới sau merge/rebase? | Activity/Review status và xác nhận lại khi cần. |
| Có **Changes requested** hoặc task chưa giải quyết? | Sidebar merge checks và danh sách Tasks. |
| Approval còn hợp lệ trên commit cuối cùng? | Chính sách reset approvals của repo/project; số approvals hiện tại. |
| Người merge có quyền đúng trên destination? | Branch restrictions, repository/project permissions. |
| PR đã từng là Draft? | Đã **Ready for review**; draft không thể merge. |

**Merge conflict đã hết không có nghĩa review đã đạt.** Sau source update, một số policy đặt lại approvals hoặc yêu cầu review thêm nếu diff thay đổi; cần nhìn vào trạng thái thực tế của PR, không dựa vào email cũ.

### 9.4. Kiểm tra CI trên commit mới và trên kết quả tích hợp

Các lớp kiểm tra:

1. **Source branch CI:** test các commit mới nhất trên source sau khi xử lý conflict.
2. **PR build/merge checks:** kiểm tra trạng thái build liên kết với **latest commit** theo quy tắc repo.
3. **Integration result check:** test code dự kiến khi source hợp nhất vào **đích mới nhất**, quan trọng để phát hiện semantic conflict.
4. **Release-specific tests:** migration, contract tests, permission tests, smoke test, rollout/rollback theo mức rủi ro.

Một pipeline xanh trên `feature` trước khi `main` nhận commit mới **không bảo đảm** code sẽ xanh sau khi merge. Nếu source đã merge destination mới nhất rồi test thành công, bằng chứng mạnh hơn, nhưng đích vẫn có thể thay đổi lần nữa trước hành động merge.

**Không chép credential/secret vào comment hoặc log** khi cần chứng minh pipeline. Đặc biệt với runner tự quản lý, kiểm soát quyền truy cập repository private, cache, environment variables và không tự kích hoạt deploy production chỉ để thử conflict.

### 9.5. Chọn merge strategy đúng

| Merge strategy | Hành vi tổng quát | Điều cần cân nhắc |
| --- | --- | --- |
| **Merge commit** | Giữ các commit nguồn và tạo commit merge trên đích khi cần. | Truy vết nhánh; có thể có merge commit cập nhật destination ở source. |
| **Fast-forward** | Chỉ di chuyển đích khi lịch sử cho phép; không tạo merge commit. | Nhánh nguồn thường phải chứa các commit đích mới nhất. |
| **Squash** | Gộp thay đổi nguồn thành commit kết quả trên đích. | SHA trên đích khác commit nguồn; dễ gây nhầm khi so sánh các PR phụ thuộc. |
| **Rebase + merge/fast-forward** | Bitbucket có thể replay commit trong quá trình merge server-side. | Commit SHA sau merge khác; không nhất thiết rewrite source branch của PR. |

Chọn chiến lược trong **Merge pull request dialog** theo repository policy; không tự thay đổi chiến lược để né checks hoặc giấu commit không mong muốn. Với PR phụ thuộc, squash có thể làm diff và commit graph của PR kế tiếp khó hiểu; cần kiểm tra lại từng PR liên quan.

Nguồn: [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/).

## 10. Merge checks và branch restrictions: hai lớp bảo vệ khác nhau

**Branch restrictions** quyết định **ai** được push, merge, hoặc thao tác lên nhánh theo policy. **Merge checks** đánh giá **điều kiện** cần hoàn tất trước merge.

| Kiểm tra thường gặp | Mục tiêu | Khi destination vừa cập nhật |
| --- | --- | --- |
| **Minimum approvals** | Có đủ reviewer phù hợp. | Xác nhận approvals có còn hiệu lực sau source update. |
| **No changes requested** | Không còn yêu cầu sửa đang chặn. | Xem comment về đoạn conflict mới giải quyết. |
| **No unresolved tasks** | Các việc bắt buộc đã được xử lý. | Đừng auto-resolve chỉ vì code đã compile. |
| **Successful builds on latest commit** | Có kết quả CI phù hợp trên commit nguồn mới nhất. | Test lại sau merge destination vào source hoặc thay đổi source. |
| **Maximum commits behind destination** | Giới hạn mức source bị tụt sau đích. | Sau khi đích đổi cần kiểm tra lại ngưỡng. |
| **Allowed merge users/groups** | Người merge có quyền với nhánh đích. | Xác minh tài khoản thật và quyền project/repository. |

**Tính bắt buộc theo gói:** Theo Atlassian, các merge checks có thể chỉ mang tính **khuyến nghị/cảnh báo**; tính năng **Prevent a merge with unresolved merge checks** để chặn merge bắt buộc thuộc **Premium**. Nếu PR có cảnh báo nhưng vẫn merge được, phải xem **cấu hình/gói hiện hành** chứ không suy rằng mọi check đã bị bỏ qua trái phép.

**Giới hạn quan trọng:** Atlassian cũng ghi nhận trường hợp merge commit được tạo cục bộ và push thẳng vào destination khiến PR được đánh dấu Merged theo commit graph **dù merge checks UI không đạt**. Do đó, khi cần enforce quy trình PR, phải **hạn chế direct push vào destination** bằng branch restrictions phù hợp, không chỉ trông cậy vào merge checks.

Nguồn: [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) và [Why a pull request is merged despite failing merge checks](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/).

## 11. Khi nhánh đích có nhiều PR cạnh tranh: merge queue

Trong repo có nhiều PR cùng đích `main`, việc từng PR đều xanh nhưng sau merge lại làm hỏng branch có thể xảy ra. **Merge queues** trên Bitbucket Cloud được thiết kế để kiểm tra **kết quả merge dự kiến**, với đích mới nhất và các thay đổi đứng trước trong hàng đợi.

Theo tài liệu Atlassian hiện hành:

- Chức năng yêu cầu **gói Standard hoặc Premium**, Bitbucket Pipelines được bật và cấu hình `merge-queues` phù hợp trong `bitbucket-pipelines.yml`.
- **Repository admin** tạo và quản lý queue tại **Repository settings → Workflow → Merge queues**.
- Mỗi queue có **target branch** và merge strategy được hỗ trợ; admin cần kích hoạt queue sau khi cấu hình pipeline.
- Khi PR đạt merge checks, người có quyền chọn **Add to Merge Queue** (thay vì Merge trực tiếp nếu queue đang áp dụng).
- Bitbucket tạo **merge result commit** để test, xét PR theo thứ tự; khi build đạt và điều kiện còn phù hợp, đích được cập nhật.
- Nếu có conflict hoặc build thất bại, PR bị đưa ra khỏi queue và **vẫn Open** để tác giả xử lý. Những PR phía sau phụ thuộc vào kết quả đó có thể phải được kiểm tra lại.

~~~mermaid
flowchart LR
    P1["PR #57 đã review"] --> Q["Merge queue: main"]
    P2["PR #58 đã review"] --> Q
    Q --> R["Tạo merge result theo thứ tự"]
    R --> B{"Build/kiểm tra đạt?"}
    B -- "Có" --> M["Cập nhật main"]
    B -- "Không / conflict" --> O["PR còn Open, xử lý và thử lại"]
~~~

**Merge queue không thay thế việc sửa conflict hoặc review.** Nó cung cấp cơ chế kiểm tra kết quả tích hợp có thứ tự, giảm khoảng thời gian đích đổi giữa kiểm thử và merge. Nếu repository **không bật queue**, áp dụng quy trình fetch/check/test/merge với sự phối hợp của người có quyền.

Nguồn: [Atlassian — Manage pull requests with merge queues](https://support.atlassian.com/bitbucket-cloud/docs/manage-pull-requests-with-merge-queues/).

## 12. Checklist kiểm tra cuối cùng trước khi bấm Merge

Dùng checklist cho PR có conflict vừa được xử lý hoặc nhánh đích vừa nhận commit mới.

| Nhóm | Câu hỏi | Tiêu chí chấp nhận |
| --- | --- | --- |
| **Identity** | Đang ở đúng repo/PR/author và có quyền merge đích? | Workspace, repo, ID và tài khoản khớp. |
| **Source/Destination** | Có đúng branch nguồn và đích? | Không bị đổi nhầm sang `main`/`develop` khác. |
| **Destination freshness** | SHA đích mới nhất đã được fetch/kiểm tra? | Không dựa vào commit đích cũ khi đã có thay đổi mới. |
| **Conflict status** | Có còn file unmerged hay cảnh báo conflict? | Git status sạch, PR không báo conflict chưa xử lý. |
| **Resolution review** | Reviewer/domain owner đã xem quyết định hòa giải? | Code mong muốn của cả hai nhánh được giữ hoặc loại bỏ có chủ đích. |
| **Diff/Commits** | Có file/commit ngoài phạm vi? | Diff hợp lý, đặc biệt config, migration và quyền. |
| **Functional tests** | Test phù hợp đã chạy trên code tích hợp? | Build/unit/integration/contract/security tests đạt theo rủi ro. |
| **CI latest commit** | Pipeline/runner chạy trên commit liên quan gần nhất? | Trạng thái phù hợp, không dùng log/build từ commit cũ. |
| **Reviewers/Tasks** | Approvals và tasks còn hợp lệ? | Đủ check theo cấu hình thực tế. |
| **Merge policy** | Branch restrictions/merge checks có đủ và được enforce không? | Người merge được phép, không bỏ qua quy trình để hoàn tất nhanh. |
| **Merge strategy** | Chiến lược đã được team thống nhất? | Không gây thay đổi commit history ngoài dự kiến. |
| **Operations** | Cần release notes, feature flag, rollback hoặc theo dõi sau merge? | Chủ sở hữu và bước hậu kiểm rõ ràng. |

### Phiếu ghi nhận trước merge

~~~text
Repository / PR: ...
Source -> Destination: ...
Destination SHA đã kiểm tra: ...
Source SHA sau xử lý: ...
Loại conflict: Text / Rename / Modify-delete / Semantic / Không có
Cách xử lý: Merge destination vào source / Rebase / Sync / Queue / ...
File và quyết định hòa giải quan trọng: ...
Lệnh kiểm tra Git, kết quả: ...
Test/lint/build đã chạy trên commit nào: ...
Kết quả pipeline và link PR: ...
Reviewers/approval/tasks đã kiểm tra: ...
Merge checks: Recommend / Enforce / Queue / Không áp dụng
Người được phép merge: ...
Thời điểm kiểm tra lại destination: ...
Rủi ro còn lại / kế hoạch hậu kiểm: ...
~~~

Nếu một mục quan trọng chưa thể kiểm chứng, ghi **BLOCKED/NOT RUN** và người xử lý, không đánh dấu “PASS” bằng suy đoán.

## 13. Xử lý các lỗi và tình huống bất thường

| Lỗi/hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Bitbucket báo conflict, nút Merge không dùng được | Git không tự hòa giải hai nhánh. | Fetch; merge destination vào source; sửa và push source; refresh PR. |
| `git merge` báo “You have not concluded your merge” | Merge trước vẫn dang dở. | `git status`, giải quyết file và `git merge --continue` hoặc abort có kiểm soát. |
| `git merge` báo local changes would be overwritten | Working tree/index có chỉnh sửa chưa được quản lý. | Commit/lưu an toàn theo quy trình trước khi merge; không dùng reset hard bừa bãi. |
| Chỉ thấy “behind” nhưng không có conflict | Destination đi trước, thay đổi chưa xung đột cú pháp. | Kiểm tra policy, đồng bộ nếu cần, test tích hợp và so sánh SHA đích. |
| `git diff --name-only --diff-filter=U` rỗng nhưng app lỗi | Không có Git conflict, có thể có semantic conflict. | Kiểm tra contract, integration tests và thay đổi destination. |
| `git push` vào source bị non-fast-forward | Remote source đã nhận commit mới hoặc lịch sử local đổi. | Fetch, xem `git log --left-right`, phối hợp; không tự force. |
| Rebase gặp conflict nhiều lần | Nhiều commit được replay lên base mới. | Xử lý từng commit, `git add`/`git rebase --continue`; abort nếu không an toàn. |
| Chọn `--ours` trong rebase làm mất code feature | Ý nghĩa ours/theirs khi rebase khác merge. | Đọc stage/commit và khôi phục lựa chọn đúng; không tự chọn toàn bộ một phía. |
| PR không còn conflict nhưng approval mất | Source branch update đã làm reset approvals theo policy. | Mời reviewer xem code mới, xác minh checks hiện hành. |
| Pipeline xanh nhưng merge vẫn bị chặn | Check khác chưa đạt, branch bị behind, thiếu quyền hoặc PR draft. | Đọc merge checks, tasks, branch restriction, source/dest. |
| PR được merge dù checks đang cảnh báo | Check có thể ở chế độ recommend hoặc có đường direct push. | Kiểm tra plan/enforcement và cấu hình hạn chế direct push. |
| Merge local xong push thẳng vào `main` | Vượt quy trình PR; có thể làm PR tự chuyển Merged. | Không dùng cách này để giải conflict; rà soát và xử lý theo quản trị sự cố. |
| PR diff hiện code từng được squash merge | Commit graph của source và đích có SHA khác. | Phân tích lịch sử/merge base, loại commit trùng có kiểm soát hoặc chia PR mới. |
| Conflict file generated/lockfile lặp đi lặp lại | Input source/dependency declaration chưa thống nhất. | Kết hợp input đúng rồi tái tạo file bằng công cụ/phiên bản được dự án chấp thuận. |
| Queue loại PR ra sau khi build lỗi/conflict | Merge result không an toàn theo queue. | Đọc log queue, cập nhật source/đích, test lại và đưa vào queue khi đạt. |
| Vừa kiểm tra xong thì `main` có commit mới | Race condition với PR khác. | Tải lại PR, fetch SHA mới, chạy lại phần test chịu ảnh hưởng; dùng queue nếu có. |

### Khi có rủi ro bảo mật

Nếu conflict liên quan secret, quyền ghi, policy pipeline, webhook credentials, artifact, IAM hoặc migration dữ liệu sản xuất, ưu tiên **dừng merge và nhờ đúng owner**. Không dán token vào PR để chẩn đoán; không mở rộng quyền hoặc tắt merge checks chỉ để nút Merge sáng lên. Sự cố phát hiện secret đã commit đòi hỏi quy trình xử lý riêng: thu hồi/luân phiên credential và xem xét lịch sử đã lan truyền.

## 14. Bài thực hành: Hai PR thay đổi cùng đoạn code

**Bối cảnh lab:** Repo private `training-team/checkout-lab` có branch `main`. Hai thành viên được cấp quyền tạo branch và PR; một PR đổi quy tắc retry, PR còn lại bổ sung idempotency. Không sử dụng repository production.

### Phần A — Tạo tình huống xung đột có kiểm soát

1. Người hướng dẫn chuẩn bị commit chung trong `main` chứa file `src/retry.js` với một dòng `const retries = 2;`.
2. Từ commit đó, tạo hai nhánh: `feature/QA-101-retry-policy` và `feature/QA-102-idempotency`.
3. Trên branch thứ nhất, đổi thành `const retries = 3;`, commit, push và mở PR vào `main`.
4. Trên branch thứ hai, đổi **cùng dòng** thành `const retries = 1;`, commit, push và mở PR vào `main`.
5. Reviewer kiểm tra cả hai PR. Người được cấp quyền merge PR thứ nhất theo policy lab để `main` nhận code mới; PR thứ hai có thể báo conflict.

Những thao tác tạo/merge trên chỉ dùng trong repo lab. Nếu `main` trong lab đã có thay đổi ngoài kế hoạch, dừng và kiểm tra, không force reset để tạo lại tình huống.

### Phần B — Giải quyết conflict trên branch thứ hai

Với bản clone được phép:

~~~bash
git fetch origin
git switch feature/QA-102-idempotency
git pull --ff-only origin feature/QA-102-idempotency
git merge origin/main
git status
git diff --name-only --diff-filter=U
~~~

Mở `src/retry.js`, xem cả hai phía; người học **không tự chọn 1 hoặc 3 theo sở thích**, mà giải thích cách xử lý đúng bằng yêu cầu kỹ thuật của lab và bổ sung test nếu cần. Sau khi hòa giải:

~~~bash
git add src/retry.js
git diff --check
git status
git merge --continue
git push origin feature/QA-102-idempotency
~~~

Sau khi hoàn tất, kiểm tra trên PR thứ hai để thấy conflict warning được giải quyết. Nếu phát hiện vẫn có conflict, xác minh nhánh đích lại thay đổi hay chưa.

### Phần C — Kiểm tra lại destination và kết quả review

1. Fetch lại và ghi SHA `origin/main` và source mới.
2. So sánh `git diff --stat origin/main...origin/feature/QA-102-idempotency` và PR Diff.
3. Chạy test unit/integration của lab trên trạng thái tích hợp; nếu lab có CI, đối chiếu **latest commit build**.
4. Ghi reviewers, approvals, tasks, branch restrictions và merge checks hiện tại.
5. Kiểm tra đúng source/destination, chiến lược merge dự kiến; chỉ merge khi điều kiện của lab đạt.
6. Sau merge, xác minh code cuối trên `main` và trạng thái PR **Merged**. Nếu nhóm dùng merge queue, thay hành động merge trực tiếp bằng xếp queue theo cấu hình lab.

### Phần D — So sánh lựa chọn rebase bằng lý thuyết

Trên giấy hoặc nhánh test **riêng không chia sẻ**, mô tả điều gì xảy ra nếu thay `git merge origin/main` bằng `git rebase origin/main`:

- Commit SHA nào có thể đổi và vì sao?
- Tại sao `ours/theirs` có thể khiến người mới nhầm?
- Vì sao `--force-with-lease` không nên là thao tác mặc định với branch có nhiều người dùng?
- Reviewer/build/checks nào cần kiểm tra lại sau source update?

**Không bắt buộc chạy force push** để hoàn thành bài lab.

### Mẫu báo cáo thực hành

~~~text
Workspace / Repo / PR: ...
Source -> Destination: ...
Destination SHA lúc tạo PR: ...
Destination SHA sau PR thứ nhất: ...
Loại conflict: ...
File/đoạn gây conflict: ...
Quyết định hòa giải và lý do: ...
Lệnh Git đã chạy và trạng thái: ...
Source SHA sau xử lý: ...
Destination SHA khi chuẩn bị merge: ...
Đã kiểm tra diff/commit: Có / Chưa
Test trên kết quả tích hợp: PASS / FAIL / NOT RUN
Pipelines/merge checks/reviewers: ...
Merge strategy / merge queue: ...
Kết quả PR: Merged / Open / Blocked
Bằng chứng và hành động tiếp theo: ...
~~~

### Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| **Đúng nhánh** | Có bằng chứng source/destination và SHA tại thời điểm kiểm tra. |
| **An toàn Git** | Không ghi thẳng lên nhánh bảo vệ, không reset/force để che conflict. |
| **Giải quyết conflict** | Biết đọc markers, stage đúng file, kết thúc merge và giải thích quyết định logic. |
| **Nhận biết semantic conflict** | Hiểu vì sao merge không conflict vẫn phải test tích hợp. |
| **Pre-merge check** | Xác minh lại destination mới nhất, diff, test, approvals và merge checks. |
| **Cộng tác** | Reviewers và owner xác nhận các thay đổi bị ảnh hưởng, không tự giải quyết phạm vi người khác. |
| **Truy vết** | Báo cáo kết quả thực tế và điều kiện còn thiếu, không gán PASS giả định. |

## 15. Ghi nhớ

- **Merge conflict** là tình trạng Git không thể tự kết hợp một số thay đổi; **branch behind** chỉ biểu thị thiếu commit mới từ destination; **semantic conflict** có thể tồn tại dù Git merge không báo lỗi.
- Để giữ quy trình PR, thường **merge destination vào source**, xử lý conflict ở source, chạy test và **push source**, không push trực tiếp vào destination.
- Dùng `git status`, `git diff --name-only --diff-filter=U` và 3-way view để xử lý; kiểm tra logic nghiệp vụ, không chọn hàng loạt `ours/theirs`.
- **Rebase đổi SHA commit**, có rủi ro trên branch chia sẻ; `--force-with-lease` không phải công cụ sửa lỗi mặc định.
- Trước merge, **fetch/xem lại SHA của destination**, kiểm tra PR diff, latest-build status, reviewer/tasks, branch restrictions và merge checks.
- **Merge checks có thể recommend hoặc enforce**; muốn ngăn bypass cần phối hợp với branch restrictions hạn chế direct push.
- Với repo nhiều PR cập nhật liên tục, **merge queue** (khi được bật và cấu hình) giúp kiểm thử merge result theo thứ tự; vẫn cần review và sửa conflict.

## Tài liệu tham khảo chính thức

- [Atlassian — Resolve merge conflicts](https://support.atlassian.com/bitbucket-cloud/docs/resolve-merge-conflicts)
- [Atlassian — Merge a pull request in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request-in-bitbucket-cloud/)
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Atlassian — Manage pull requests with merge queues](https://support.atlassian.com/bitbucket-cloud/docs/manage-pull-requests-with-merge-queues/)
- [Atlassian — Why a pull request is merged despite failing merge checks](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/)
- [Git — git-merge](https://git-scm.com/docs/git-merge)
- [Git — git-rebase](https://git-scm.com/docs/git-rebase)
- [Git — git-diff](https://git-scm.com/docs/git-diff)
