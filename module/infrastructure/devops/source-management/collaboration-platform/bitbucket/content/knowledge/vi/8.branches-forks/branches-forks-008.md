# Quản lý nhánh chưa hợp nhất và dọn nhánh sau khi hợp nhất

> **Mô-đun:** `COLLABORATION_BITBUCKET` — học cộng tác phát triển trên Bitbucket thông qua workspace, repository Git, phân quyền, branch, pull request và code review; kết hợp merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Nhánh và fork  
> **Phạm vi:** Bitbucket **Cloud** và Git CLI. Bài học tập trung vào nhánh tính năng, nhánh sửa lỗi và việc dọn nhánh an toàn; menu giao diện, chính sách và khả năng tự động hóa có thể khác theo gói dịch vụ, quyền và phiên bản sản phẩm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **nhánh đang phát triển**, **nhánh chưa hợp nhất**, **pull request đang mở**, **nhánh đã hợp nhất** và **nhánh không còn sử dụng**.
2. Kiểm kê nhánh trên Bitbucket và tại máy cá nhân, tìm người phụ trách, PR, thay đổi chưa tích hợp và rủi ro khi xóa.
3. Quyết định nên **tiếp tục, đồng bộ, chuyển giao, đóng PR hay xóa nhánh** theo trạng thái thực tế.
4. Dọn nhánh nguồn sau khi merge bằng giao diện Bitbucket hoặc Git, đồng thời dọn nhánh local và remote-tracking một cách đúng đắn.
5. Giải thích giới hạn của lệnh `git branch --merged` trong các chiến lược **squash**, **rebase** hoặc **cherry-pick**.
6. Thiết lập quy trình nhóm bảo vệ nhánh quan trọng và duy trì repository gọn mà không làm thất lạc công việc.

## 1. Vì sao cần quản lý vòng đời nhánh?

Trong một repository làm việc nhóm, một ticket có thể sinh ra branch `feature/COM-142-payment-timeout`, một bugfix sinh ra `fix/COM-155-order-status`, và một thử nghiệm sinh ra `experiment/new-checkout-cache`. Khi thay đổi hoàn tất, branch vẫn có thể tồn tại trên Bitbucket và trên nhiều laptop.

Giữ quá nhiều nhánh không cần thiết gây ba vấn đề:

- **Khó tìm công việc đang thực sự tiến hành:** danh sách branch hoặc remote-tracking bị nhiễu bởi nhánh đã đóng.
- **Dễ dùng nhầm mã cũ:** đồng đội có thể checkout nhánh cũ rồi tiếp tục trên nền không còn phù hợp.
- **Khó truy vết trách nhiệm:** không rõ nhánh đã được review, đã merge, còn thay đổi chưa phát hành hay đã bỏ.

Nhưng **xóa nhánh quá sớm** cũng nguy hiểm: branch là một tham chiếu tới commit; nếu xóa tham chiếu cuối cùng đến các commit chưa được tích hợp và sau này Git dọn đối tượng không còn tham chiếu, có thể mất khả năng khôi phục công việc. Vì vậy, mỗi nhánh cần **trạng thái, owner và quyết định đóng vòng đời có bằng chứng**.

```mermaid
flowchart TD
    A["Tạo nhánh từ main"] --> B["Đang phát triển"]
    B --> C["Push và mở pull request"]
    C --> D["Review + CI + merge checks"]
    D --> E{"Kết quả?"}
    E -- "Cần sửa" --> F["Bổ sung commit / đồng bộ với main"]
    F --> D
    E -- "Được duyệt" --> G["Merge vào nhánh đích"]
    E -- "Không còn cần" --> H["Decline PR / quyết định bỏ công việc"]
    G --> I["Xác nhận nội dung đã tích hợp"]
    I --> J["Xóa nhánh nguồn trên remote"]
    J --> K["Dọn local và remote-tracking"]
    H --> L{"Có commit chưa tích hợp cần giữ?"}
    L -- "Có" --> M["Bàn giao / lưu thay đổi được duyệt"]
    L -- "Không" --> N["Phê duyệt xóa nhánh bỏ dở"]
    M --> N
    N --> K
```

**Nhánh Git, pull request và bản triển khai là ba thực thể khác nhau.** Xóa branch nguồn sau merge không xóa pull request khỏi lịch sử Bitbucket và không phải thao tác rollback. Merge xong chưa đồng nghĩa đã deploy lên staging/production.

## 2. Những trạng thái cần phân biệt

| Tình huống | Dấu hiệu | Quyết định thông thường |
| --- | --- | --- |
| **Đang làm, chưa có PR** | Nhánh remote có commit mới, ticket có người nhận, chưa mở PR | Giữ nhánh, khuyến khích cập nhật ticket/PR khi phù hợp |
| **PR đang mở và hoạt động** | PR `OPEN`, review/CI đang tiến hành | Giữ nhánh, giải quyết review và conflict |
| **PR đang mở nhưng bỏ lâu** | Không có cập nhật trong một khoảng do nhóm quy định | Trao đổi owner và quyết định tiếp tục/chuyển giao/đóng |
| **Nhánh lệch sau `main`** | Destination có commit mới, có thể conflict | Cập nhật nhánh theo chính sách merge/rebase, kiểm thử lại |
| **PR đã merge** | PR `MERGED`, commit/patch đã vào đích | Xác nhận không còn dùng nhánh, có thể dọn source |
| **PR bị từ chối (`DECLINED`)** | Thay đổi không được chấp nhận hoặc thay bằng giải pháp khác | Kiểm tra commit còn cần, ghi lý do, cân nhắc dọn |
| **Nhánh không có PR, không rõ owner** | Không rõ ticket, thiếu cập nhật, tên cũ | Kiểm kê và liên hệ owner trước khi quyết định |
| **Nhánh bảo vệ/nhánh phát hành** | `main`, `develop`, `release/*` hay `hotfix/*` đang phục vụ quy trình | Theo chính sách vòng đời riêng; không áp dụng dọn đại trà |
| **Nhánh trong fork** | Source PR thuộc repository fork của contributor | Owner fork quản lý source; kiểm tra khác biệt quyền và vị trí xóa |

**"Chưa hợp nhất" không đồng nghĩa "không có giá trị".** Một nhánh chưa merge có thể chứa thử nghiệm hữu ích, một hotfix đang chờ release hoặc thay đổi cần người mới tiếp quản. Cũng không nên chỉ nhìn ngày commit cuối để kết luận nhánh bị bỏ: review đang chờ, external dependency hoặc điều kiện phát hành có thể khiến branch tạm dừng.

### Ba phép kiểm tra khác nhau

1. **Trạng thái PR trên Bitbucket:** `OPEN`, `MERGED` hoặc `DECLINED` cho biết diễn biến review của PR tương ứng.
2. **Quan hệ commit trong Git:** commit của nhánh có nằm trong lịch sử nhánh đích không? Lệnh Git giúp đánh giá, nhưng có giới hạn.
3. **Nội dung thực sự đã có trên đích:** đôi khi thay đổi đã được tích hợp bằng squash, rebase hoặc cherry-pick nên commit SHA khác nhau.

Không dùng một phép kiểm tra đơn lẻ làm điều kiện xóa mọi loại nhánh.

## 3. Kiểm kê nhánh trên Bitbucket Cloud

Trong giao diện Bitbucket:

1. Mở **repository** trong workspace/project đúng.
2. Vào mục **Branches** để xem danh sách branch, thông tin commit và thao tác nhánh; dùng bộ lọc/tìm kiếm khi có.
3. Xem **Pull requests**: đối chiếu PR mở, đã merge, bị decline; kiểm tra **source repository/branch**, **destination**, người tạo, reviewer, nội dung discussion và build.
4. Với nhánh cần điều tra, mở **Commits**/**Diff** hoặc chức năng **Compare** khi giao diện cung cấp.
5. Kiểm tra ticket liên quan và xác nhận owner trước khi sửa/xóa.

Bitbucket Cloud có hướng dẫn **Manage unmerged branches** mô tả việc theo dõi feature branch và so sánh branch. Tuy vậy, việc giao diện gắn nhãn **active/merged** có thể dựa trên số commit nhánh đang **ahead** so với default branch; nó không phải hệ thống trạng thái công việc chính thức. Một nhánh bị squash merge có thể vẫn được xem là "ahead" về SHA, còn nhánh được tạo từ nhánh đã merge có thể bị xem là merged dù không có PR riêng. Luôn đối chiếu PR và thay đổi thực tế.

**Đề xuất mẫu kiểm kê:**

| Nhánh | Owner | PR/ticket | Commit cuối | Khác biệt với `main` | Hành động | Người xác nhận |
| --- | --- | --- | --- | --- | --- | --- |
| `feature/COM-142-payment-timeout` | Developer A | PR #62, OPEN | Gần đây | Có thay đổi | Hoàn tất review | Developer A |
| `fix/COM-155-order-status` | Developer B | PR #59, MERGED | Đã merge | Không cần tiếp tục | Xóa sau kiểm tra | Developer B |
| `experiment/new-checkout-cache` | Developer C | Không có PR | Cũ | Có 3 commit riêng | Đánh giá/bàn giao trước khi xóa | Tech lead |
| `release/2026-q4` | Release owner | Release | Còn sử dụng | Khác `main` theo quy trình | Giữ theo chính sách release | Release owner |

Các tên, số PR và tình huống trong bảng chỉ để minh họa.

### Kiểm kê với Git CLI

Sau khi clone và có quyền đọc repository:

```bash
git fetch origin

# Liệt kê nhánh local
git branch -vv

# Liệt kê tham chiếu remote-tracking đã fetch
git branch -r

# Xem commit cuối được tham chiếu bởi từng nhánh remote-tracking
git for-each-ref --sort=-committerdate \
  --format='%(refname:short) | %(committerdate:short) | %(objectname:short) | %(subject)' \
  refs/remotes/origin
```

**Phạm vi kết quả:** `refs/remotes/origin/*` là các **remote-tracking references trên máy** của bạn tại thời điểm fetch. Để biết trạng thái Bitbucket hiện tại, phải fetch đúng remote và xem PR/UI; dữ liệu local có thể cũ.

`git for-each-ref` hiển thị **ngày commit**, không phải “ngày cuối ai đó push”, “ngày tạo branch” hay “ngày cuối reviewer làm việc”. Nếu cùng commit được dùng trên nhiều nhánh, ngày commit giống nhau. Một nhánh có commit cũ nhưng PR vẫn đang được review không nhất thiết là nhánh không dùng.

Để xem điểm khác biệt giữa một branch và `origin/main`:

```bash
git fetch origin

# Các commit có trên branch nhưng không có trong lịch sử main
git log --oneline origin/main..origin/feature/COM-142-payment-timeout

# Xem thay đổi kể từ tổ tiên chung (hữu ích cho so sánh kiểu PR)
git diff --stat origin/main...origin/feature/COM-142-payment-timeout

# Xem nhánh đã cách đích bao xa về commit
git rev-list --left-right --count \
  origin/main...origin/feature/COM-142-payment-timeout
```

Hai số do `git rev-list --left-right --count` trả về thể hiện số commit riêng của phía trái (main) và phía phải (feature) theo lịch sử. Đây là số **commit khác nhau**, không phải số dòng mã hoặc mức độ quan trọng. Đổi tên branch ví dụ bằng đúng tên branch thật trước khi chạy.

## 4. Phân loại nhánh chưa hợp nhất: tiếp tục, đồng bộ, chuyển giao hay bỏ?

Nhánh chưa hợp nhất cần quyết định theo **giá trị công việc**, **owner**, **rủi ro** và **trạng thái PR**.

### Trường hợp A — Nhánh còn được phát triển

Nếu ticket vẫn có người phụ trách và thay đổi còn cần:

- Giữ branch.
- Cập nhật description PR hoặc ticket về phần việc còn lại.
- Nhờ reviewer xử lý nhận xét còn mở; kiểm tra CI trên commit mới nhất.
- Nếu nhánh lâu ngày lệch `main`, đồng bộ một cách có kiểm soát (mục 5).
- Khi tất cả điều kiện merge đạt, merge qua PR thay vì xóa branch để làm sạch danh sách.

### Trường hợp B — PR tồn tại nhưng lâu không cập nhật

Đừng tự xóa vì nhánh có “tuổi” cao. Liên hệ author và owner qua ticket/PR, xác nhận:

1. Yêu cầu còn tồn tại không?
2. Có blocker về thiết kế, bảo mật, phụ thuộc ngoài hoặc lịch phát hành không?
3. Ai sẽ tiếp tục, khi nào kiểm tra lại?
4. Có commit hoặc giải pháp cần chuyển cho nhánh khác không?
5. Nếu ngừng triển khai, ai phê duyệt việc decline PR và xóa branch?

Gợi ý **chính sách nội bộ**, không phải mặc định Bitbucket: sau 14 ngày không có cập nhật, bot hoặc người quản lý nhắc owner; sau 30 ngày vẫn không có phản hồi, đưa vào danh sách rà soát. Các ngưỡng phải phù hợp nhịp sprint/release và loại nhánh. Không tự động xóa chỉ dựa vào số ngày.

### Trường hợp C — Nhánh không còn cần và PR bị decline

Nếu tính năng bị hủy hoặc thay bằng giải pháp khác:

1. Ghi lý do rõ ràng trong ticket/PR.
2. Xác định commit nào chưa nằm trên đích và liệu có cần chuyển chúng sang branch khác.
3. Thống nhất với owner cách bảo tồn nội dung hữu ích (chẳng hạn patch được phê duyệt, PR/tài liệu tham chiếu hoặc nhánh bàn giao) trước khi xóa tham chiếu.
4. Decline PR nếu không merge; xác nhận không có công việc được giao phụ thuộc vào source branch.
5. Chỉ sau đó dọn branch theo quyền và quy trình của nhóm.

**Lưu ý:** PR `DECLINED` chỉ cho biết PR không được chấp nhận; nó **không chứng minh** mọi commit trên branch đã an toàn để bỏ.

### Trường hợp D — Branch không có PR và không rõ owner

Tìm commit author, mã ticket, tài liệu thảo luận và người sở hữu repository. Có thể một nhánh đang phục vụ thử nghiệm mà contributor chưa mở PR, hoặc là bản chạy tạm của môi trường riêng. Đặt trạng thái cần rà soát, liên hệ owner/team lead và ghi quyết định trước khi xóa.

## 5. Đồng bộ nhánh với đích mà vẫn giữ công việc

Khi `main` có commit mới và branch đang cần review, có hai cách Git phổ biến.

### Cách 1 — Merge `origin/main` vào nhánh

```bash
git fetch origin
git switch feature/COM-142-payment-timeout
git status

# Khi working tree sạch, tích hợp commit mới từ main
git merge origin/main

# Nếu có conflict: sửa từng file, kiểm thử, rồi hoàn tất merge
git status
git push origin feature/COM-142-payment-timeout
```

Ưu điểm: không viết lại các commit đã push trên branch, thường phù hợp branch có nhiều người cùng làm. Nhược điểm: có thêm merge commit trong lịch sử branch. Trước khi merge, đảm bảo working tree sạch và biết đang đứng trên đúng branch.

### Cách 2 — Rebase trên `origin/main`

```bash
git fetch origin
git switch feature/COM-142-payment-timeout
git status

# Chỉ dùng khi chính sách team chấp nhận viết lại lịch sử branch
git rebase origin/main

# Sau khi giải quyết conflict, kiểm thử lại
# Với branch đã push, lịch sử mới có thể cần force-with-lease
git push --force-with-lease origin feature/COM-142-payment-timeout
```

Rebase đặt lại các commit của branch lên nền mới, tạo commit SHA mới. **Chỉ làm khi bạn sở hữu branch hoặc mọi contributor đã thống nhất**, vì force push có thể làm người khác mất đồng bộ hoặc thay đổi commit đang được review. Không force-push vào `main`, `release/*` hoặc nhánh được bảo vệ. Nếu lệnh conflict, làm theo `git status` và `git rebase --continue` sau khi xử lý; nếu cần dừng, dùng `git rebase --abort`.

Trong Bitbucket Cloud, giao diện branch có thể cung cấp **Sync now**; hướng dẫn Atlassian mô tả thao tác chọn chiến lược đồng bộ. Dù dùng UI hay Git, cần **chạy lại test/CI và xem diff PR** sau khi thay đổi lịch sử hoặc giải quyết conflict.

## 6. Sau khi PR được hợp nhất: xác minh rồi mới dọn

Đối với một PR từ branch `feature/COM-142-payment-timeout` vào `main`, một chu trình an toàn là:

1. Xác nhận PR trên Bitbucket có trạng thái **MERGED** và đúng destination `main`.
2. Kiểm tra các điều kiện merge mà repository yêu cầu đã được đáp ứng; không nhầm build cũ với build trên commit mới nhất.
3. Xem commit/merge strategy và bảo đảm nội dung mong muốn đã nằm ở nhánh đích.
4. Kiểm tra source branch không còn được dùng cho PR khác, cherry-pick chưa hoàn tất hoặc công việc đang chia sẻ.
5. Xác nhận không phải nhánh lâu dài, nhánh release, hotfix đang chờ phát hành hoặc nhánh bị policy cấm xóa.
6. Xóa source branch trên Bitbucket nếu đạt các điều kiện trên; sau đó mới dọn local và remote-tracking.

**Đừng suy rằng PR merge = thay đổi đã chạy trên production.** Bitbucket Pipelines có thể vẫn đang build/test/deploy, staging có thể lỗi hoặc production cần phê duyệt thủ công. Quy trình phát hành của nhóm quyết định có cần giữ nhánh hotfix/release tới khi hoàn tất release hay không.

### Xóa source branch ngay trong hộp thoại Merge

Bitbucket Cloud hỗ trợ lựa chọn **Close source branch / Delete source branch** khi merge PR có source và destination **trong cùng repository**. Thao tác dọn source branch trên remote sau khi merge thành công, không xóa nhánh local trên laptop.

- Mở PR đã đạt review và merge checks.
- Chọn **Merge**, xem merge strategy và destination.
- Chọn tùy chọn đóng/xóa source branch nếu phù hợp.
- Xác nhận merge; kiểm tra PR chuyển sang MERGED và source branch không còn trong danh sách branch remote.

Các nhãn có thể khác giữa màn hình hoặc phiên bản. Không coi tùy chọn này là lệnh xóa mọi nhánh sau merge: branch restrictions có thể chặn xóa hoặc source branch đang ở **fork repository khác**.

### Bật mặc định dọn source branch sau merge

Theo tài liệu Atlassian, tại **Repository settings → Workflow → Branching model** hoặc **Project settings → Workflow → Branching model**, quản trị viên có thể cấu hình **Delete source branch by default**.

- **Off**: hộp chọn xóa source branch mặc định không được chọn (Atlassian mô tả Off là mặc định).
- **On**: với **PR mới được tạo** sau khi bật, hộp chọn xóa source branch mặc định được chọn.
- Người merge có thể thay đổi lựa chọn trong thao tác merge khi được phép.
- Cấu hình mới **không tự cập nhật những PR đã có trước đó**.
- Nếu branch permission/branch restriction cấm xóa, mặc định này không thể vượt qua chính sách.

Bật mặc định chỉ khi nhóm đã thống nhất mô hình branch ngắn hạn, đủ cơ chế bảo vệ nhánh quan trọng và có yêu cầu lưu nhánh release riêng nếu cần. Quản trị viên phải kiểm tra thiết lập ở đúng project/repository đang dùng.

## 7. Dọn nhánh bằng giao diện Bitbucket

Với branch đã được xác minh đủ điều kiện xóa:

1. Mở repository → **Branches**.
2. Tìm đúng source branch theo tên đầy đủ; kiểm tra PR liên quan và commit cuối.
3. Mở menu **More options (…)** của branch.
4. Chọn **Delete branch**, đọc hộp thoại xác nhận, xác minh đúng tên rồi xác nhận.

Bitbucket Cloud cũng có thao tác **Delete multiple** trong danh sách Branches khi cần xóa nhiều branch. **Không chọn hàng loạt theo thời gian hoặc theo nhãn merged nếu chưa rà từng nhánh**. Với mỗi branch, cần có owner, trạng thái PR, đánh giá commit chưa tích hợp và xác nhận của người có quyền.

Một branch có PR đang mở hoặc bị branch restrictions bảo vệ có thể không cho xóa. Không nới quyền/xóa restriction chỉ để “dọn cho sạch”; kiểm tra tình huống, trao đổi repository admin và xử lý đúng quy trình.

### Nếu source ở một fork

Khi PR được mở từ **fork** vào upstream repository, source branch thuộc **fork** và có quyền quản lý khác. Tùy chọn xóa source trong PR không áp dụng giống trường hợp hai nhánh cùng repo. Contributor có thể dọn branch trong **fork của mình** sau khi xác nhận thay đổi đã được upstream tích hợp; maintainer không nên giả định mình được phép xóa remote branch của fork.

Cần phân biệt tên remote: `origin` trên máy contributor có thể trỏ tới fork, còn `upstream` trỏ tới repo gốc. Trước bất kỳ lệnh delete nào, xác minh `git remote -v` để tránh xóa branch ở sai nơi.

## 8. Dọn nhánh local và remote-tracking bằng Git

Có **ba loại tên** rất dễ nhầm:

| Ví dụ | Nó là gì? | Lệnh dọn |
| --- | --- | --- |
| `feature/COM-142-payment-timeout` | Branch local trên máy | `git branch -d <tên-nhánh>` |
| `origin/feature/COM-142-payment-timeout` | Remote-tracking reference trên máy | `git fetch --prune origin` sau khi branch remote đã bị xóa |
| `feature/COM-142-payment-timeout` trên Bitbucket | Branch remote thực sự | Xóa qua UI hoặc `git push origin --delete <tên-nhánh>` |

**Không nhầm `git fetch --prune` với việc xóa remote branch trên Bitbucket.** Nó chỉ dọn những remote-tracking references đã không còn tồn tại trên remote.

### 8.1. Dọn branch local sau merge

```bash
git fetch origin
git switch main
git pull --ff-only origin main

# Liệt kê nhánh local mà commit đầu mút đã nằm trong lịch sử origin/main
git branch --merged origin/main

# Xóa an toàn một branch local đã kiểm tra
git branch -d feature/COM-142-payment-timeout
```

`git branch -d` từ chối xóa nếu Git đánh giá branch chưa được merge theo điều kiện áp dụng; đó là **hàng rào an toàn** cần được xem xét, không phải lỗi để bỏ qua ngay. Phải thoát branch trước khi xóa; branch đang được checkout trong một worktree khác cũng không thể xóa theo cách thông thường. Dùng `git worktree list` để biết branch có còn được worktree sử dụng không.

**Không dùng `git branch -D` hàng loạt.** `-D` buộc xóa branch local kể cả khi commit chưa được hợp nhất. Chỉ cân nhắc trong trường hợp đặc biệt khi đã xác minh nội dung được tích hợp bằng cách khác hoặc được phép bỏ, và có bằng chứng/đường khôi phục phù hợp.

### 8.2. Xóa branch remote bằng Git

Khi chủ branch hoặc người có quyền đã kiểm tra PR, đích merge và policy:

```bash
# Xác nhận remote thực tế để tránh xóa nhầm fork/upstream
git remote -v
git fetch origin

# Đảm bảo không đánh nhầm tên branch
git branch -r

# Chỉ thực hiện với đúng branch đã có quyết định xóa
git push origin --delete feature/COM-142-payment-timeout
```

Lệnh này **xóa branch trên remote Bitbucket**. Nó có thể bị chặn bởi quyền Write hoặc branch restriction; nếu vậy dừng và kiểm tra chính sách. Không dùng lệnh này trên `main`, `develop`, `release/*` hoặc nhánh chia sẻ có owner khác nếu chưa có phê duyệt phù hợp.

### 8.3. Dọn thông tin branch remote đã mất

Sau khi branch trên Bitbucket đã bị xóa (bởi UI, PR merge hoặc lệnh Git):

```bash
# Đồng bộ thông tin, dọn các remote-tracking refs không còn tồn tại
git fetch --prune origin

# Kiểm tra lại
git branch -r
git branch -vv
```

`git fetch --prune origin` không xóa branch local do bạn tạo; nếu muốn xóa local, dùng `git branch -d` sau khi kiểm tra. Nếu nhiều thành viên clone chung repo, mỗi người cần dọn remote-tracking trên máy mình.

### 8.4. Vì sao `--merged` có thể gây nhầm?

Lệnh `git branch --merged origin/main` dựa trên **quan hệ commit ancestry**. Nó chính xác cho câu hỏi “commit đầu mút của branch có phải tổ tiên của `origin/main` không?”, nhưng **không luôn trả lời** câu hỏi “nội dung branch đã được đưa vào `main` chưa?”.

- **Merge commit thông thường:** commit source thường nằm trong lịch sử destination; Git dễ nhận biết bằng ancestry.
- **Fast-forward merge:** nhánh đích trỏ tới commit source; ancestry thể hiện việc hợp nhất.
- **Squash merge:** nhiều commit được gộp thành **commit mới**, nên commit source không nhất thiết là tổ tiên của destination. `--merged` có thể không liệt kê branch dù nội dung đã có trong `main`.
- **Rebase merge:** commit SHA có thể đổi, và branch cũ không còn cùng ancestry ở đầu mút.
- **Cherry-pick:** patch được áp dụng lên commit mới; kiểm tra ancestry không phát hiện tính tương đương nội dung.

Vì vậy, với branch bị `git branch -d` từ chối nhưng PR đã merge bằng squash, **không tự động dùng `-D`**. Xác minh PR MERGED, diff/commit sau merge, quyền sở hữu và quyết định không còn cần nhánh trước khi xóa bằng cơ chế phù hợp. Với thay đổi liên quan phát hành/hotfix, giữ theo quy trình release cho đến khi đủ điều kiện.

## 9. Đặt chính sách dọn nhánh cho nhóm

Một chính sách rõ sẽ tránh phải tranh luận hoặc ra quyết định vội khi danh sách branch tăng.

### Quy ước lifecycle đề xuất

| Trạng thái công việc | Người chịu trách nhiệm | Chu kỳ kiểm tra | Hành động |
| --- | --- | --- | --- |
| Đang phát triển | Tác giả branch | Mỗi sprint/đợt cập nhật | Push thay đổi, cập nhật ticket, tạo PR |
| PR đang review | Tác giả + reviewers | Theo SLA review của nhóm | Xử lý comment, kiểm tra CI, merge checks |
| Bị blocker | Owner ticket | Khi blocker thay đổi | Ghi nguyên nhân và điều kiện tiếp tục |
| Không hoạt động | Owner + tech lead | Rà soát sau ngưỡng do nhóm đặt | Tiếp tục, chuyển giao, decline hoặc lưu |
| PR đã merge | Tác giả/merge owner | Sau xác nhận merge và release policy | Dọn remote source và local |
| Không còn cần | Owner + người phê duyệt | Theo quyết định ticket | Kiểm tra unmerged commits trước khi xóa |
| Nhánh bảo vệ/release | Release owner | Theo vòng phát hành | Duy trì và bảo vệ theo chính sách riêng |

Gợi ý ngưỡng chỉ mang tính **đề xuất nội bộ**: nhắc owner nếu 14 ngày không có cập nhật, đưa vào phiên rà soát sau 30 ngày. Điều này không phải cấu hình mặc định của Bitbucket hay mệnh lệnh tự động xóa.

### Branch restrictions và merge checks

Người quản trị nên dùng **Branch restrictions** để giới hạn push/merge/xóa với nhánh quan trọng. Ví dụ bảo vệ `main`, `develop` và nhánh `release/*` theo cách đội ngũ đang sử dụng. Nếu có kiểm soát **Allow deleting this branch**, quy tắc cần áp dụng đúng nhánh và đúng nhóm người.

Merge checks nên phản ánh yêu cầu review/test của nhóm, như approvals và build thành công trước merge. Việc Bitbucket Cloud **chặn cứng** một số merge checks có thể phụ thuộc gói tính năng; cần kiểm tra quyền thực thi thực tế. Dọn branch không được dùng làm cách vượt PR review, CI hoặc merge restrictions.

### Ai được quyền dọn?

- **Developer/author:** đề xuất xóa branch của mình sau merge, kiểm tra không còn công việc đang làm.
- **Reviewer/tech lead:** xác nhận trạng thái các nhánh bị bỏ hoặc bàn giao khó đánh giá.
- **Repo admin:** quản trị branch restrictions, chính sách mặc định xóa source và xử lý trường hợp bị chặn hợp lệ.
- **Release owner:** quyết định vòng đời nhánh hotfix/release còn phục vụ triển khai.
- **Automation:** chỉ nhắc, tạo danh sách rà soát hoặc thực hiện cleanup sau khi đủ bằng chứng và theo chính sách cho phép.

Tự động hóa có thể dùng Bitbucket REST API và webhook để thu thập PR state/branch metadata, nhưng nên bắt đầu bằng **chế độ chỉ báo cáo**. Không dùng script chạy một lệnh delete dựa hoàn toàn vào ngày commit cuối.

## 10. Tình huống dễ xóa nhầm

### 10.1. Nhánh đã squash merge nhưng `git branch -d` báo chưa merge

**Nguyên nhân:** Git thấy commit đầu mút cũ không nằm trong lịch sử `main`, mặc dù patch có thể đã được gộp thành commit mới. **Hành động:** xác minh PR MERGED và nội dung hiện có trên nhánh đích; ghi nhận merge strategy, kiểm tra có commit mới khác sau khi merge không. Chỉ dọn branch sau khi owner xác nhận không còn thay đổi riêng.

### 10.2. Nhánh chưa merge nhưng Bitbucket hiển thị là “merged”

**Nguyên nhân có thể:** phân loại theo số commit ahead so với default branch, không dựa hoàn toàn vào PR. **Hành động:** kiểm tra PR history, `git log`, diff và ticket. Không suy từ nhãn branch để xóa.

### 10.3. PR đang mở nhưng source branch bị xóa

PR có thể mất khả năng tiếp tục review/merge theo quy trình thường dùng. **Hành động:** ngừng cleanup, kiểm tra còn local branch hoặc commit tham chiếu, liên hệ owner để phục hồi một branch được phép nếu cần. Không tạo lại branch từ commit ngẫu nhiên mà chưa xác minh patch.

### 10.4. Nhánh bị xóa trên Bitbucket nhưng vẫn thấy `origin/feature/...` trên máy

Đây là **remote-tracking reference cũ**. Sau khi xác minh remote branch thật đã mất, dùng `git fetch --prune origin`. Lệnh này không xóa remote branch mới nào.

### 10.5. Nút Delete branch bị vô hiệu hóa

Có thể do branch restrictions cấm xóa hoặc PR đang hoạt động; hoặc tài khoản thiếu quyền cần thiết. **Hành động:** kiểm tra **Repository settings → Branch restrictions**, người/nhóm có Write và điều kiện xóa. Không tự nới quyền bảo vệ chỉ để xóa branch.

### 10.6. Nhầm branch trong fork với upstream

`origin` trên contributor máy có thể là fork, còn `upstream` là repository gốc. **Hành động:** đọc `git remote -v` và kiểm tra source repository trong PR. Chỉ xóa branch ở remote thuộc quyền của bạn và đã được xác minh.

### 10.7. Dọn branch được dùng để triển khai

Một số tổ chức dùng `release/*` hoặc `hotfix/*` làm căn cứ cho release pipeline hoặc công cụ vận hành. **Hành động:** kiểm tra vòng đời release, artifact, deployment, rollback và owner; chỉ dọn theo chính sách phát hành riêng.

### 10.8. Xóa nhánh có commit chưa hợp nhất

Xóa remote branch có thể làm mất một ref quan trọng. **Hành động:** trước khi xóa cần xác minh commit chưa tích hợp, ý kiến owner và nơi lưu thay đổi cần giữ. Không dựa vào giả định rằng reflog trên server sẽ luôn giúp khôi phục. Với branch chưa hợp nhất mà đã được quyết định bỏ, ghi quyết định và thông báo nhóm trước thao tác.

## 11. Quy trình mẫu: từ PR được merge tới repository gọn

**Bối cảnh:** nhóm Commerce đã merge PR #62 từ `feature/COM-142-payment-timeout` vào `main`. Repository có CI trên pull request và pipeline sau merge.

### Trong Bitbucket

1. Mở PR #62; xác nhận trạng thái **MERGED**, source/destination đúng và các thảo luận quan trọng đã kết thúc.
2. Kiểm tra commit/merge strategy; không có công việc khác tiếp tục dùng source branch.
3. Nếu nhóm dùng **Close source branch** khi merge, xác nhận source đã mất trên remote.
4. Nếu source còn, người có quyền chọn **Branches → menu (...) → Delete branch** sau khi được phép.
5. Ghi nhận việc dọn vào ticket hoặc bảng rà soát nếu chính sách nhóm yêu cầu.

### Trên máy của developer

```bash
git remote -v
git fetch --prune origin
git switch main
git pull --ff-only origin main

# Xác minh local branch còn hay không
git branch -vv

# Nếu branch local đã được hợp nhất theo ancestry
git branch --merged origin/main

# Chỉ xóa sau khi kiểm tra trạng thái công việc và merge strategy
git branch -d feature/COM-142-payment-timeout

# Xác minh không còn tracking ref remote đã xóa
git branch -r
git status
```

Nếu branch được squash merge, `git branch -d` có thể từ chối. Đó là tình huống cần **kiểm tra lại** theo mục 8.4 chứ không phải tín hiệu chạy `git branch -D` ngay. Lệnh `git pull --ff-only` có thể từ chối nếu local `main` đã bị chỉnh sửa khác remote; cần xem lịch sử và xử lý, không reset/force để đi tiếp.

### Bằng chứng hoàn thành

| Bằng chứng | Ý nghĩa |
| --- | --- |
| PR #62 ở trạng thái MERGED | Review và hợp nhất đã diễn ra |
| Commit/patch hợp nhất có trên `main` | Nội dung mong muốn đã vào đích |
| Source branch không còn trong Branches trên Bitbucket | Remote branch đã dọn |
| `git fetch --prune` và `git branch -r` | Local remote-tracking đã đồng bộ |
| Local branch được dọn khi đủ điều kiện | Máy cá nhân không còn branch bỏ |
| Ticket/release cập nhật khi cần | Công việc và triển khai có thể truy vết |

## 12. Bài thực hành và tự kiểm tra

**Yêu cầu:** thực hiện trên **repository thử nghiệm** có quyền quản lý branch; không dọn branch thật của nhóm khi chưa được đồng ý. Tạo tối thiểu ba branch minh họa:

- `feature/TRAIN-101-readme`: mở PR, review và merge vào `main`.
- `experiment/TRAIN-102-cache`: có commit chưa merge; owner quyết định giữ để nghiên cứu.
- `fix/TRAIN-103-typo`: thử nghiệm riêng, owner quyết định không tiếp tục và ghi lý do.

Thực hiện:

1. Tạo bảng kiểm kê với branch, owner, PR state, commit ahead/behind và quyết định.
2. Với `TRAIN-101`, chọn xóa source branch trong Merge dialog hoặc xóa qua giao diện khi PR đã MERGED; ghi lại merge strategy.
3. Dùng `git fetch --prune origin` để làm mới remote-tracking; dùng `git branch -d` với branch local khi đáp ứng điều kiện.
4. Với `TRAIN-102`, **không xóa** vì còn commit chưa tích hợp cần nghiên cứu; mô tả điều kiện để được dọn trong tương lai.
5. Với `TRAIN-103`, xác nhận commit không còn cần, ghi lý do dừng và kiểm tra quyền trước khi xóa branch chưa merge.
6. Mô tả vì sao squash merge có thể khiến `--merged` không nhận diện nội dung đã tích hợp.
7. Đề xuất quy tắc cleanup cho nhóm, gồm người chịu trách nhiệm, danh sách nhánh bảo vệ và cách xử lý PR không hoạt động.

### Tiêu chí đạt

- Phân biệt chính xác remote branch, local branch và remote-tracking ref.
- Có bằng chứng PR state và thay đổi chưa hợp nhất cho từng quyết định.
- Dọn nhánh đã merge mà không xóa nhánh đang hoạt động/được bảo vệ.
- Biết `git branch -d` an toàn hơn `-D` và hiểu giới hạn khi squash/rebase.
- Biết cách chỉnh mặc định xóa source branch và giới hạn của tính năng.
- Có quy tắc thông báo owner trước khi dọn nhánh chưa merge.

### Câu hỏi tự kiểm tra

1. Vì sao nhánh không cập nhật 30 ngày không tự động có nghĩa là có thể xóa?
2. Sau khi PR được squash merge, tại sao `git branch --merged origin/main` có thể không liệt kê source branch?
3. `git fetch --prune origin` có xóa branch thật trên Bitbucket hay không?
4. Thao tác nào xóa branch local, thao tác nào xóa branch trên remote?
5. Vì sao nên xác minh `git remote -v` trước khi dùng `git push origin --delete`?
6. Vì sao nhánh trong fork có cách quản lý source khác nhánh cùng repository?
7. Khi nào Bitbucket cấm xóa branch dù PR đã merge?
8. Xóa source branch sau merge có đồng nghĩa phiên bản đã deploy production thành công không?
9. Khi PR bị decline, những câu hỏi nào phải trả lời trước khi xóa source branch?
10. Các vai trò developer, tech lead, repo admin và release owner nên tham gia cleanup ở bước nào?

## 13. Tài liệu tham khảo chính thức

- [Atlassian — Manage unmerged branches](https://support.atlassian.com/bitbucket-cloud/docs/manage-unmerged-branches/): theo dõi feature branch, so sánh branch và xóa nhánh chưa merge.
- [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/): thao tác với branch, xóa branch, thiết lập mặc định dọn source và xóa hàng loạt.
- [Atlassian — Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/): mặc định **Delete source branch by default** ở project và giới hạn áp dụng.
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/): merge strategy, close source branch và revert PR.
- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/): source/destination, review và lựa chọn đóng branch.
- [Atlassian — Delete button disabled for a branch](https://support.atlassian.com/bitbucket-cloud/kb/the-delete-button-is-disabled-and-unable-to-delete-the-branch-from-the-repository/): branch restrictions và PR hoạt động.
- [Atlassian — Non-merged branches appear in merged category](https://support.atlassian.com/bitbucket-cloud/kb/non-merged-branches-appear-in-the-merged-category/): giới hạn phân loại branch theo trạng thái ahead của default branch.
- [Git Documentation — git-branch](https://git-scm.com/docs/git-branch): liệt kê, kiểm tra merged và xóa branch local.
- [Git Documentation — git-fetch](https://git-scm.com/docs/git-fetch): cập nhật remote-tracking refs và `--prune`.
- [Git Documentation — git-push](https://git-scm.com/docs/git-push): xóa ref remote bằng `--delete`.

> **Ghi nhớ:** Xác định trạng thái công việc và nội dung đã tích hợp **trước** khi xóa. Dùng Bitbucket PR và chính sách branch để quyết định, Git để xác minh commit và dọn local; không dùng ngày commit cuối hoặc kết quả `--merged` làm cơ sở duy nhất để xóa nhánh.
