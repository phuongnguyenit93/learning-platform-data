# Truy vết công việc qua commit, build và lần triển khai với Jira và Bitbucket

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích chuỗi liên kết **Jira work item → branch/commit → pull request → build → deployment** và giá trị của chuỗi đó đối với cộng tác DevOps.
2. Dùng **Jira key** nhất quán trong tên branch, thông điệp commit và tiêu đề pull request (PR) để Bitbucket và Jira có thể liên kết hoạt động phát triển.
3. Phân biệt **commit SHA**, **pipeline/build run**, **artifact**, **deployment event** và **môi trường thực tế**; không đánh đồng merge với triển khai thành công.
4. Xem dữ liệu phát triển và phát hành trong Jira, đối chiếu chi tiết commit, build và deployment trên Bitbucket Cloud.
5. Phân tích vì sao Jira không hiển thị build/deployment dù code đã được push hoặc pipeline đã chạy, và thực hiện quy trình điều tra có bằng chứng.
6. Ghi báo cáo truy vết đủ để phục vụ code review, kiểm thử, sự cố production, phát hành và đánh giá bảo mật.

Bài thuộc chương **Jira và cộng tác** của mô-đun **COLLABORATION_BITBUCKET**. Bitbucket cung cấp workspace, repository Git, phân quyền, branch, PR, code review, merge checks và Bitbucket Pipelines; Jira giúp đội phát triển theo dõi công việc. Khi kết nối hai nền tảng, người tham gia có thể trả lời không chỉ “ticket này đã xong chưa?” mà còn **“mã nào thực hiện ticket, đã được build ra sao, và đã chạy tới môi trường nào?”**.

> **Phạm vi:** Ví dụ tập trung vào **Jira Software Cloud + Bitbucket Cloud + Bitbucket Pipelines**. Giao diện Jira có thể dùng thuật ngữ *work item* thay cho *issue*, và *space* thay cho *project* tùy phiên bản; bài dùng “công việc/Jira work item” và “Jira key” để tránh nhầm. Gói dịch vụ, quyền truy cập, hệ thống CI/CD khác hoặc Bitbucket Data Center có thể thay đổi cách kết nối/hiển thị. Tên workspace, khóa công việc, mã commit, build và deployment trong ví dụ đều **giả định**, không phải bằng chứng hệ thống thật.

## 1. Truy vết công việc nghĩa là gì?

Một ticket Jira, ví dụ `PAY-142`, mô tả việc “Từ chối số lượng sản phẩm không hợp lệ khi tạo đơn”. Tác giả có thể triển khai trên feature branch, mở PR, đợi review và merge vào `main`. Nhưng để xác định **công việc thực sự đã tới đâu**, cần một chuỗi bằng chứng xuyên suốt:

| Lớp | Đối tượng minh họa | Trả lời câu hỏi |
| --- | --- | --- |
| **Công việc** | Jira `PAY-142` | Vì sao thay đổi cần thực hiện, tiêu chí chấp nhận là gì? |
| **Branch** | `feature/PAY-142-validate-quantity` | Mã đang được phát triển trên nhánh nào? |
| **Commit** | SHA `a13f…`, thông điệp có `PAY-142` | Những thay đổi Git cụ thể nào liên quan? |
| **Pull request** | PR `#84` về `main` | Ai review, diff gì được đề nghị merge, trạng thái hợp nhất? |
| **Build** | Bitbucket Pipelines run `#213` | Test/build được thực thi cho revision nào, kết quả gì? |
| **Artifact** | Image tag hoặc digest do pipeline tạo | Bản mã đóng gói nào dự kiến đem triển khai? |
| **Deployment** | Staging run `#216`; production run `#227` | Artifact/revision nào đã được đưa tới môi trường nào và trạng thái event? |
| **Vận hành** | Release tag, health check, metrics | Hệ thống sau triển khai có thực sự chạy đúng và được người dùng sử dụng? |

**Không phải mọi lớp đều do Jira tự lưu đầy đủ.** Bitbucket/Pipelines có thể cung cấp commit, build và deployment; registry hoặc hệ thống vận hành khác giữ artifact digest, tình trạng runtime và kết quả quan sát. Jira hiển thị **liên kết/metadata** mà tích hợp chuyển sang, không thay cho kho bằng chứng gốc.

### 1.1. Sơ đồ liên kết

```mermaid
flowchart LR
    J["Jira work item<br/>PAY-142"] --> B["Git branch<br/>feature/PAY-142-..."]
    B --> C["Git commit<br/>PAY-142 ... / SHA"]
    C --> P["Bitbucket PR<br/>review và merge"]
    C --> CI["Pipelines build<br/>run, commit, status"]
    P --> CI
    CI --> A["Artifact<br/>image digest / package"]
    A --> D["Deployment<br/>staging / production"]
    D --> O["Kiểm chứng runtime<br/>health/metrics"]
    CI -. "metadata tích hợp" .-> J
    D -. "metadata tích hợp" .-> J
```

Mũi tên trong sơ đồ biểu diễn **quan hệ truy vết mong muốn**, không mặc định mọi thành phần được nền tảng tự động nối chính xác. Chẳng hạn build có thể chạy ngay khi push branch, trước khi có PR; deployment có thể lấy artifact từ một pipeline khác; và Jira cần đủ tích hợp, key hợp lệ, dữ liệu commit liên quan mới hiển thị.

### 1.2. Truy vết xuôi và ngược

**Truy vết xuôi:** Từ Jira `PAY-142`, tìm các commit liên quan, PR, build và xem nó đã tới staging/production chưa.

**Truy vết ngược:** Khi production có sự cố, bắt đầu từ deployment gần nhất, xác định artifact và commit được triển khai, tìm PR và Jira work item để biết ai yêu cầu thay đổi, vì sao và đã kiểm thử điều gì.

Hai chiều cần được hỗ trợ bằng **định danh cụ thể**, không chỉ dựa vào tên branch hoặc các câu như “đã lên môi trường”.

## 2. Điều kiện để Jira và Bitbucket liên kết được dữ liệu

### 2.1. Điều kiện kỹ thuật tối thiểu

Trước khi tìm thông tin trên một Jira work item, xác minh:

1. **Jira Cloud đã kết nối Bitbucket Cloud** qua tích hợp Atlassian được quản trị viên cấu hình. Trường hợp chưa kết nối, việc đặt Jira key trong Git không tự tạo dữ liệu phát triển trên Jira.
2. **Repository đúng workspace** đã được tích hợp và ứng dụng được phép truy cập metadata cần thiết.
3. Jira software space có tính năng **Development**/bảng thông tin phát triển được bật khi sản phẩm yêu cầu.
4. Người xem có quyền liên quan, ví dụ **View development tools** ở Jira, và có quyền repository riêng ở Bitbucket nếu muốn mở chi tiết mã.
5. Muốn thấy build/deployment từ Bitbucket Pipelines thì repository phải có **Pipelines được cấu hình và chạy**; pipeline triển khai cần các bước deployment hợp lệ.
6. Jira key phải thuộc work item **có tồn tại** và được tham chiếu đúng trong branch, commit hoặc PR.
7. Các hệ thống có thể có **độ trễ đồng bộ**; hãy kiểm tra thời gian push/pipeline trước khi kết luận tích hợp hỏng.

Các tùy chọn cài đặt có thể nằm trong Jira Administration, tích hợp development tools hoặc màn hình kết nối Bitbucket. Chỉ người có quyền quản trị được phép kết nối, cấp lại quyền hay đổi cấu hình tổ chức.

### 2.2. Có quyền Jira không đồng nghĩa đọc được repository private

Một thành viên có thể xem issue `PAY-142` và thấy liên kết PR nhưng khi mở link Bitbucket nhận `403`/`404` vì không có quyền Read repository. **Jira permissions và Bitbucket permissions là hai hệ thống riêng.** Không “sửa” bằng cách gửi token hay ảnh chụp mã nội bộ cho người chưa được cấp phép.

Ngược lại, một developer có quyền đọc repository chưa chắc có quyền xem work item hạn chế trong Jira. Khi kiểm tra truy vết, phải đối chiếu cả **nguồn dữ liệu** lẫn quyền truy cập đến nguồn.

### 2.3. Phân biệt integration và tự động chuyển trạng thái

Việc liên kết development data với Jira là một chuyện. Tự động chuyển issue từ **To Do → In Progress → Done** theo branch, PR hoặc deploy là một **chính sách workflow/automation riêng**, có thể cần cấu hình và quyền. Không giả định commit chứa Jira key sẽ tự đóng ticket; càng không đồng nhất trạng thái **Done** với đã deploy production.

## 3. Jira key: mắt xích định danh xuyên suốt

Một Jira key thường có dạng `PAY-142` hoặc `SHOP-27`: phần chữ/số đại diện không gian dự án, theo sau là dấu `-` và số thứ tự. Dùng **đúng key** được Jira cung cấp, không tạo key tùy tiện chỉ vì thấy định dạng hợp lệ.

### 3.1. Quy ước đề xuất cho nhóm

| Nơi đặt | Ví dụ | Mục đích |
| --- | --- | --- |
| Tên branch | `feature/PAY-142-validate-quantity` | Liên kết code work và hỗ trợ liên kết **build theo branch**. |
| Commit message | `PAY-142 Reject negative quantity in order validation` | Gắn commit với issue; rất quan trọng để liên kết **deployment** chứa commit. |
| PR title | `PAY-142 fix(checkout): reject non-positive quantity` | Giúp người review, Jira và hoạt động PR truy về work item. |
| PR description | `Related: PAY-142` và mục đích/test | Cung cấp bối cảnh, tiêu chí chấp nhận và bằng chứng; không thay thế commit key. |
| Release/đợt triển khai | Link Jira/PR và artifact SHA/digest | Hỗ trợ đối chiếu work item với bản phát hành thật. |

Atlassian hướng dẫn **đặt Jira key trong tên branch** để gắn build và **trong commit message** để gắn deployment với work item. Vì vậy, quy ước tốt nhất là dùng key ở **cả branch, commit và PR** khi chính sách công ty cho phép.

### 3.2. Ví dụ Git từng bước

Giả sử repository Bitbucket private `acme-engineering/checkout-api`, nhánh đích `main`. Sau khi clone đúng repo:

```bash
git status -sb
git remote -v
git fetch origin
git switch main
git pull --ff-only origin main
git switch -c feature/PAY-142-validate-quantity
```

Sau khi sửa mã và test, kiểm tra file trước commit:

```bash
git status
git diff
git add src/orders/order-validator.ts tests/order-validator.test.ts
git diff --cached
git commit -m "PAY-142 Reject invalid order quantities"
git log -1 --format="%H %s"
git push -u origin feature/PAY-142-validate-quantity
```

Các đường dẫn `src/...` chỉ **minh họa**; người học phải thay bằng file có thật. Không chạy `git add` nếu còn secret, dữ liệu cá nhân hoặc thay đổi không thuộc ticket. Nếu branch đã tồn tại thì dùng `git switch` thích hợp, không tạo trùng.

Tạo PR đến `main` với tiêu đề chứa `PAY-142`. Ghi rõ phạm vi thay đổi, test, rủi ro và liên kết issue. Việc PR chứa key **không làm cho build/deployment chắc chắn được liên kết** nếu pipeline không được cấu hình hoặc commit được deploy không có key phù hợp.

### 3.3. Vì sao cần lưu commit SHA?

Branch tên `feature/PAY-142-validate-quantity` là một con trỏ **có thể thay đổi** sau push/rebase. Commit SHA xác định một revision Git cụ thể. Reviewer có thể hỏi “đã test bản nào?” và người vận hành cần trả lời bằng **SHA hoặc artifact digest**, không chỉ tên branch.

```bash
git rev-parse HEAD
git show --stat --oneline HEAD
git log --oneline --grep="PAY-142" --all
```

Lệnh `git log --grep` chỉ tìm trong **lịch sử hiện có tại bản clone và các refs được xét**, không phải một công cụ kiểm tra chắc chắn mọi commit của tất cả fork/repository. Trước khi so với Bitbucket remote, cần `git fetch` đúng remote.

### 3.4. Một commit có nhiều Jira keys

Một thay đổi chung có thể phục vụ hai Jira work items, ví dụ `PAY-142` và `PAY-154`. Khi thực sự liên quan cả hai, tác giả có thể ghi cả hai key theo quy ước nhóm. Tuy nhiên:

- Không chèn một key chỉ để tăng chỉ số “ticket đã có commit”.
- Nếu hai mục tiêu độc lập, cân nhắc **tách commit hoặc PR** để truy vết chính xác hơn.
- Một deployment chứa nhiều commit được liên kết với nhiều Jira keys không có nghĩa mọi issue đều đã được **QA hoặc chấp thuận**.
- Reviewer phải kiểm tra ảnh hưởng chung và ticket nào chịu trách nhiệm thay đổi.

## 4. Cách liên kết xuất hiện trong Jira và Bitbucket

### 4.1. Xem từ Jira work item

Với tài khoản có quyền trong Jira:

1. Mở Jira work item `PAY-142`.
2. Tìm **Development** hoặc mục hiển thị dữ liệu phát triển liên quan, tùy giao diện.
3. Xem các liên kết **Branches, Commits, Pull requests**.
4. Nếu Pipelines đã kết nối và gửi dữ liệu, xem **Builds** và **Deployments**, có thể trong Development dialog hoặc khu vực **Releases/Deployments**.
5. Mở build/deployment để xem chi tiết ở công cụ gốc, ghi mã run, trạng thái, thời gian và commit.
6. Đối chiếu issue key có thật sự thuộc code đang chạy không; kiểm tra nếu kết quả chỉ là run của branch cũ.

Jira có thể hiển thị chỉ báo/biểu tượng trên board, trang Development hoặc release view. Vị trí phụ thuộc phiên bản, cấu hình của software space và quyền người xem. Không coi việc một tab không có trên màn hình là chứng cứ duy nhất rằng hệ thống chưa triển khai.

### 4.2. Xem từ Bitbucket

Trong Bitbucket Cloud, tìm:

- **Commits:** SHA, thông điệp chứa Jira key, tác giả/committer, thời điểm, diff.
- **Branches:** branch có key, commit đầu hiện tại và trạng thái tương ứng.
- **Pull requests:** source/destination, tiêu đề có key, reviewer, approvals, merge checks và commit sau review.
- **Pipelines:** run id/number, branch/SHA, status, từng step và liên kết log.
- **Deployments:** environment, run, người trigger, thời điểm, trạng thái, commits được tính trong deployment và Jira work items liên quan.

Bitbucket có thể hiển thị popover hoặc liên kết đến Jira khi gặp key, nếu tích hợp đã kết nối. Đây là **mối liên kết điều hướng**, không thay thế xác minh mã đã tới môi trường thật.

### 4.3. Đọc kết quả sao cho đúng

| Dấu hiệu trên Jira/Bitbucket | Có thể kết luận | **Không được kết luận ngay** |
| --- | --- | --- |
| Có branch liên kết | Có branch với Jira key, đã được hệ thống ghi nhận. | Mã đã được merge hoặc deploy. |
| Có commit liên kết | Có commit nhắc tới issue, trong phạm vi tích hợp. | Commit đó đã vào artifact production. |
| PR đã Merged | Quy trình merge đã hoàn tất ở repo/branch đích. | Pipeline triển khai đã chạy và production đã cập nhật. |
| Build `SUCCESSFUL` | Những bước build/test đã thực thi ở run đó báo thành công. | Mọi test nghiệp vụ, security và runtime đều đạt. |
| Deployment `SUCCESSFUL` đến staging | Pipeline ghi nhận bước deployment đến staging thành công. | Production đã được cập nhật. |
| Deployment `SUCCESSFUL` đến production | Công cụ triển khai báo hoàn tất một bước production. | Người dùng chắc chắn đang chạy đúng code; còn cần kiểm chứng runtime/rollout. |
| Jira status `Done` | Workflow Jira đã chuyển sang Done. | Mã đã đi qua các môi trường hoặc đã được người dùng sử dụng. |

**Chốt ý:** Trạng thái issue, trạng thái build và trạng thái deployment là **ba chiều độc lập**. Việc quy đổi chúng thành “đã hoàn thành” phải theo định nghĩa Done của đội và dữ liệu thực tế.

## 5. Truy vết commit và pull request

### 5.1. Từ công việc đến commit

Trong Jira work item, mở phần Commits, chọn một commit và xác nhận:

1. Repository chứa commit có đúng hệ thống cần sửa không?
2. Commit SHA và message có Jira key phù hợp không?
3. Diff có thực sự đáp ứng tiêu chí ticket hay chỉ chạm vào file liên quan?
4. Có thêm commit sửa bug, thêm test hoặc chỉnh sửa sau review chưa?
5. Có commit ở fork/nhánh khác chưa trở thành tổ tiên của nhánh phát hành không?

Ví dụ reviewer nhìn thấy:

```text
PAY-142 Reject invalid order quantities
Repository: checkout-api
Commit: a13f4c9...
Branch: feature/PAY-142-validate-quantity
```

Các giá trị chỉ minh họa. Reviewer cần xem diff và test, không chỉ suy từ tiêu đề commit.

### 5.2. Từ commit đến PR

Kiểm tra PR chứa commit đó:

- PR đang **Open, Merged hay Declined**?
- PR **source** có phải branch chứa commit không, **destination** có đúng nhánh release không?
- Reviewer có xem phiên bản mới nhất sau khi tác giả push thêm commit không?
- Merge checks, build status và các task blocking đã đạt chưa?
- Hình thức merge là merge commit, squash, fast-forward hay rebase?

Đặc biệt với **squash merge**, SHA của các commit feature có thể **không là tổ tiên của `main`**, dù code đã vào `main` qua một **squash commit SHA mới**. Nếu squash commit message không giữ Jira key và liên kết commit bị thay đổi theo flow, việc truy vết deployment qua issue có thể không phản ánh như mong đợi. Hãy đối chiếu PR, squash commit trên `main` và cấu hình tích hợp; đưa Jira key vào commit message liên quan là biện pháp quan trọng.

### 5.3. Kiểm tra commit có nằm trong nhánh đích

Khi SHA commit nguồn còn tồn tại trong local clone, có thể dùng:

```bash
git fetch origin
git merge-base --is-ancestor a13f4c9 origin/main
```

Exit code `0` nghĩa commit được nêu là ancestor của `origin/main`; `1` là không phải tổ tiên. Lệnh có thể báo lỗi nếu SHA không tồn tại trong clone. **Không dùng kết quả “không là ancestor” để khẳng định code chưa merge** khi PR dùng squash/rebase hoặc được chuyển qua cherry-pick; phải kiểm tra commit mới và nội dung diff.

### 5.4. Dấu vết sau cherry-pick hoặc rebase

Cherry-pick tạo commit mới với SHA khác nhưng nội dung tương đương theo diff áp dụng; rebase cũng có thể thay SHA. Muốn truy vết qua các flow đó, nhóm nên giữ:

- Jira key trong commit message mới.
- Link PR và lý do chuyển commit sang nhánh khác.
- Base/target branch và SHA mới.
- Kết quả test/CI trên revision thực sự dùng để release.

Không đánh đồng **một commit được nhắc tới trong Jira** với commit **được đóng gói để triển khai**.

## 6. Truy vết build với Bitbucket Pipelines

### 6.1. Build là gì trong ngữ cảnh này?

Build/pipeline run là lần chạy các bước được cấu hình cho một sự kiện/nhánh/commit. Nó có thể gồm:

- Lấy mã tại một revision cụ thể.
- Cài dependency, lint, unit/integration tests.
- Biên dịch và đóng gói.
- Quét dependency hoặc phân tích bảo mật nếu đã cấu hình.
- Xuất artifact có thể triển khai.
- Ghi trạng thái run: thành công, thất bại, đang chạy hoặc bị hủy.

Không phải pipeline nào cũng **tạo artifact** hoặc **deploy**. Một pipeline chỉ chạy `npm test` là bằng chứng test, không tự có deployment.

### 6.2. Mối liên kết từ tên branch tới Jira

Atlassian hướng dẫn đặt Jira key trong tên branch để build được liên kết với Jira work item. Ví dụ:

```text
feature/PAY-142-validate-quantity
```

Khi Pipelines chạy cho commit trên branch này, integration có thể gửi trạng thái build tương ứng đến `PAY-142`.

**Điều kiện:** Tích hợp đã hoạt động và Pipelines được bật, YAML/trigger hợp lệ, run thực sự xảy ra. Nếu branch không có Jira key, hãy đối chiếu thêm commit/PR và quy tắc liên kết hiện hành; không mặc định dữ liệu build sẽ tự xuất hiện ở work item.

### 6.3. YAML pipeline minh họa

Ví dụ giả định repository Node.js đã có script `test`:

```yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: PR unit tests
          script:
            - npm ci
            - npm test
  branches:
    main:
      - step:
          name: Main branch build
          script:
            - npm ci
            - npm test
            - npm run build
```

Đây là **cấu hình học tập**, chỉ hợp lệ thực tế khi repository có `package.json`, các script và quyền Pipelines phù hợp. Những bước này **không triển khai** sang staging/production.

Một run trên branch feature có thể khác với run ở `main` sau merge. Với squash hoặc merge commit, SHA `main` có thể mới; reviewer phải xác nhận run đang xem kiểm tra **đúng revision** mà policy yêu cầu.

### 6.4. Cách kiểm chứng build

1. Từ Jira `PAY-142`, mở mục **Builds** nếu có và chọn run phù hợp.
2. Trong Bitbucket, ghi **pipeline number/ID** và **repository**.
3. Xác nhận **branch, commit SHA, trigger** của run.
4. Đọc từng step quan trọng (test, build, scan) và trạng thái thực.
5. Với lỗi, xem log đã được giới hạn quyền; không copy secret/token vào Jira.
6. Nếu run hoàn tất, ghi thời điểm kết thúc, trạng thái và artifact được sinh.
7. Nếu có push mới sau run, so SHA; **test xanh ở commit cũ không chứng minh commit mới đã kiểm tra**.

Mẫu ghi:

```text
Jira: PAY-142
Repository: checkout-api
Branch: feature/PAY-142-validate-quantity
Commit: <full-SHA-thuc-te>
Pipeline run: <link/ID-thuc-te>
Result: SUCCESSFUL/FAILED/IN_PROGRESS (theo dữ liệu thực)
Steps: lint, unit test, build (ghi cái thật sự chạy)
Artifact: <tag/digest-thuc-te-neu-co>
```

**Không bịa số lượng test hoặc trạng thái PASS.** Nếu chỉ có một ví dụ mô phỏng, đánh dấu rõ là mô phỏng.

## 7. Truy vết deployment và môi trường

### 7.1. Deployment khác build

Một **build** có thể tạo artifact hoặc xác minh code, nhưng **deployment** là sự kiện đưa ứng dụng/artifact vào môi trường cụ thể (staging, production...). Bitbucket Pipelines có cơ chế **deployment environments** và các step gắn `deployment:` để theo dõi trên Deployments dashboard.

Yêu cầu kiểm tra:

- Môi trường `staging`, `production` hoặc tên cụ thể do repo cấu hình.
- Artifact và revision nào được deploy.
- Pipeline run/step nào, người kích hoạt nếu manual.
- Trạng thái deployment event và thời gian.
- Bước kiểm tra sau triển khai: health check, smoke test, quan sát metrics.

**Một trạng thái deployment thành công chỉ phản ánh thông tin công cụ gửi/ghi nhận**, chưa chứng minh traffic thực tế đã chuyển sang phiên bản mới khi dùng blue/green, canary hay feature flag.

### 7.2. Mẫu Pipelines có deployment

Ví dụ **minh họa**, giả sử môi trường `staging` đã được cấu hình trong Bitbucket và script triển khai của nhóm tồn tại:

```yaml
image: node:22

pipelines:
  branches:
    main:
      - step:
          name: Build and test
          script:
            - npm ci
            - npm test
            - npm run build
      - step:
          name: Deploy to staging
          deployment: staging
          script:
            - ./scripts/deploy-staging.sh
            - ./scripts/smoke-staging.sh
```

Script `deploy-staging.sh` và `smoke-staging.sh` phải **được tạo và kiểm thử riêng** trên môi trường được cấp phép; không tồn tại mặc định trong Bitbucket. Quyền deployment, biến môi trường nhạy cảm và runner phải được thiết lập riêng. Tránh gắn quyền production vào pipeline thử nghiệm.

Nếu muốn một bước deploy production, cần chính sách phù hợp về manual approval, branch restrictions, environments và CI/CD owner; **không sao chép YAML staging rồi thêm secret production trực tiếp**.

### 7.3. Mối liên kết từ commit message tới Jira deployment

Trong tích hợp Jira–Bitbucket Pipelines, Atlassian hướng dẫn đặt Jira key ở **commit message**. Ví dụ:

```bash
git commit -m "PAY-142 Enforce positive order quantities"
```

Khi một deployment chứa commit được liên kết đó, metadata deployment có thể xuất hiện trên Jira work item `PAY-142`. Không nên chỉ đặt key trong tên branch rồi cho rằng deployment chắc chắn sẽ xuất hiện.

**Điểm dễ sai:** Nếu commit chứa Jira key **không reachable từ commit dùng cho deployment** theo quy tắc tính toán của Bitbucket, Jira có thể không hiển thị deployment dù bạn từng push commit và pipeline thành công. Điều này cần kiểm tra đặc biệt sau cherry-pick, squash, rebase hoặc triển khai artifact được build từ một commit khác.

### 7.4. Kiểm tra trên Deployments dashboard

Trong Bitbucket Cloud:

1. Mở đúng repository và trang **Deployments**.
2. Chọn environment cần kiểm tra, ví dụ `staging`.
3. Xem **history** các deployment và chọn lần thực thi tương ứng.
4. Ghi **status, time, actor/trigger, pipeline run** và các commit liên quan.
5. Đối chiếu diff giữa deployment này với deployment trước (nếu được hỗ trợ).
6. Xem các **linked Jira work items** ở deployment summary khi tích hợp đã hoạt động.
7. Từ Jira issue, mở deployment tương ứng và xác minh link hai chiều.

Theo tài liệu Atlassian, deployment summary có thể hiển thị môi trường, lịch sử, trạng thái, người kích hoạt, các commit, diff và Jira work items liên kết. Một lần redeploy hoặc chạy lại deployment không nhất thiết tạo một bộ diff mới; cần đọc **lần deploy được hiển thị** và timeline thực tế.

### 7.5. Từ deployment thành công đến “đang chạy ở production”

Để khẳng định một sửa lỗi đã hoạt động với người dùng, cần thêm dữ liệu vận hành:

| Bằng chứng | Mục đích |
| --- | --- |
| Deployment record `production` | Công cụ ghi nhận hành động triển khai và trạng thái. |
| Artifact digest/release tag | Xác định **chính xác gói** được triển khai. |
| Runtime version/commit endpoint, nếu có | Kiểm tra service thực sự khởi chạy artifact dự kiến. |
| Health checks và smoke tests | Xác nhận dịch vụ phản hồi sau khi deploy. |
| Metrics/logs/traces đã ẩn dữ liệu nhạy cảm | Quan sát lỗi, độ trễ và tác động người dùng. |
| Feature flag/traffic rollout | Biết phiên bản mới đã được bật cho ai và tỷ lệ bao nhiêu. |

Vì vậy, **“deployed to production” và “feature available to every customer” không tự động tương đương**.

## 8. Phân tích hai chiều theo một ví dụ hoàn chỉnh

### 8.1. Bối cảnh

Nhóm thương mại có Jira work item `PAY-142`: “Từ chối quantity âm khi tạo đơn”. Dịch vụ `checkout-api` do nhóm Checkout quản lý trong workspace `acme-engineering`.

Kịch bản giả định:

| Thời điểm | Sự kiện | Dấu vết cần lưu |
| --- | --- | --- |
| T1 | Tạo branch `feature/PAY-142-validate-quantity` | Repository, branch, Jira link |
| T2 | Commit `a13f4c9…` sửa validator | SHA, message có `PAY-142`, diff |
| T3 | Commit `bc218d0…` thêm unit test | SHA, message và test |
| T4 | PR `#84` mở về `main` | Source/destination, reviews, checks |
| T5 | Build PR `#213` thành công | Run ID, tested SHA, steps, kết quả |
| T6 | PR merged bằng squash | PR result, **squash commit SHA mới** trên `main` |
| T7 | Build main `#218` tạo artifact | Main SHA, artifact digest/tag |
| T8 | Deployment staging `#220` hoàn tất | Environment, run, SHA/artifact |
| T9 | Deployment production `#227` hoàn tất | Environment, run, artifact, thời gian |
| T10 | Smoke test và giám sát | Kết quả thực tế, release owner |

Các số `#213`, `#220`, SHA và trạng thái trong bảng chỉ **mô phỏng** để tập đọc chuỗi sự kiện. Chúng không phải dữ liệu hệ thống thật.

### 8.2. Truy vết xuôi từ PAY-142

Người quản lý chất lượng mở `PAY-142` rồi:

1. Xác nhận issue có branch, commit và PR đúng repo.
2. Mở PR `#84`, kiểm tra **Merged**, phương thức merge và commit đích.
3. Xác nhận build PR có pass trên revision được review.
4. Với merge bằng squash, tìm **squash commit SHA** và xem Jira key có được giữ phù hợp trong commit message không.
5. Tìm **build main** gắn với squash commit, không lấy build của feature branch thay.
6. Mở Deployments; đối chiếu staging/production và artifact thực.
7. Nếu Jira không hiển thị deployment, kiểm tra mối liên kết commit ↔ deployment (phần 10) thay vì tự ghi “chưa triển khai”.
8. Đọc smoke test và kết quả giám sát nếu ticket yêu cầu xác minh production.

**Kết luận đầy đủ** cần phân biệt “mã đã merge”, “build qua test”, “đã deploy staging”, “đã deploy production” và “đã xác minh nghiệp vụ”.

### 8.3. Truy vết ngược từ sự cố production

Giả sử lúc T11, cảnh báo production tăng lỗi HTTP `400` bất thường. On-call thực hiện:

1. Xem deployment gần nhất trên môi trường production và ghi timestamp.
2. Xác định artifact digest, image tag, pipeline run và commit SHA của lần triển khai.
3. Đối chiếu danh sách commit/PR giữa deployment trước và sau.
4. Tìm các Jira work items liên kết, trong đó có thể có `PAY-142`.
5. Kiểm tra mục tiêu nghiệp vụ của `PAY-142` và thay đổi API contract.
6. Đối chiếu telemetry để xác minh lỗi có phải hậu quả của validation mới hay không.
7. Nếu cần rollback, dùng runbook được cấp quyền, xét tác động dữ liệu và artifact; không tự đổi YAML hoặc bypass môi trường.
8. Ghi kết quả điều tra vào Jira/incident record với link bằng chứng được phép xem.

Mục đích truy vết ngược là **tìm mối tương quan có bằng chứng**, không tự kết luận commit cuối cùng hoặc tác giả của nó là nguyên nhân.

## 9. Mẫu báo cáo truy vết một Jira work item

Đội DevOps có thể dùng mẫu sau trong ticket nội bộ hoặc báo cáo phát hành:

```markdown
## Thông tin công việc
- Jira: PAY-142
- Mục đích / tiêu chí chấp nhận: [...]
- Service owner: [...]
- Repository: acme-engineering/checkout-api

## Source control
- Branch: [...]
- Commit liên quan: [SHA + link + message]
- PR: [link + source/destination + status]
- Merge strategy / commit sau merge: [...]

## Build và artifact
- Pipeline PR: [run + revision + trạng thái thực]
- Pipeline nhánh đích: [run + revision + trạng thái thực]
- Test/scan đã chạy: [...]
- Artifact: [tag/digest hoặc ghi không có]

## Deployment
| Môi trường | Run/event | Revision / artifact | Trạng thái | Thời điểm |
| --- | --- | --- | --- | --- |
| Staging | [...] | [...] | [...] | [...] |
| Production | [...] | [...] | [...] | [...] |

## Xác minh sau deployment
- Smoke test: [...]
- Health check / telemetry: [...]
- Feature flag / rollout: [...]
- Giới hạn chưa kiểm tra: [...]

## Kết luận
- Code đã merge? [...]
- Đã build/test revision mục tiêu? [...]
- Deployment staging / production? [...]
- Đã xác minh runtime? [...]
- Người xác nhận và link bằng chứng: [...]
```

Đừng dùng chữ **PASS** nếu chỉ mới có kế hoạch test. Chỗ nào thiếu dữ liệu hãy ghi `UNKNOWN` hoặc “chưa kiểm chứng”, kèm người có trách nhiệm bổ sung.

### 9.1. Ma trận bằng chứng tối thiểu

| Câu hỏi | Nguồn bằng chứng ưu tiên |
| --- | --- |
| Có commit nào thực hiện ticket? | Git commit SHA/diff; Jira Development liên kết. |
| Có PR review và merge chưa? | Bitbucket PR, merge result, approval/checks. |
| Code đã qua kiểm thử chưa? | Pipeline run đúng SHA và logs/artifact kết quả. |
| Code đã tới staging? | Bitbucket Deployments staging hoặc hệ thống CD được tích hợp. |
| Code đã tới production? | Deployment production + artifact/revision + runtime check. |
| Có rollback? | Deployment history, release/runbook, trạng thái hiện tại. |
| Jira không hiển thị link thì sao? | Kiểm tra key, tích hợp, quyền và source-of-truth của công cụ. |

## 10. Khắc phục tình huống không thấy build hoặc deployment trong Jira

### 10.1. Bảng chẩn đoán

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra và khắc phục |
| --- | --- | --- |
| Không có Development panel | Chưa kết nối app/tính năng chưa bật hoặc thiếu quyền Jira | Nhờ admin xác minh tích hợp, tính năng và `View development tools`. |
| Có PR nhưng không có commit liên kết | Jira key thiếu/sai ở commit hoặc dữ liệu chưa đồng bộ | Xem commit message thật, trạng thái integration và thời điểm push. |
| Jira có branch nhưng không có build | Pipelines chưa bật, chưa có run hoặc branch/trigger không khớp | Xem Pipelines runs, tên branch có Jira key và cấu hình YAML. |
| Build hiển thị trên Jira nhưng không thấy deployment | Không có deployment step hoặc commit có Jira key không nằm trong ancestry được deploy | Xem deployment history, `deployment:`, SHA/artifact và commit message liên quan. |
| Jira có staging nhưng không có production | Chưa có event production liên kết hoặc quyền/môi trường khác | Kiểm tra chính xác môi trường production, run và log. |
| Pipeline production xanh nhưng issue thiếu deployment | Key không có trong commit được tính cho deployment hoặc liên kết chưa đồng bộ | Đối chiếu revision chạy deploy và reachability của commit key. |
| PR merged nhưng Jira issue vẫn In Progress | Không có automation chuyển trạng thái hoặc workflow không cho phép | Kiểm tra automation/workflow; không kết luận integration code hỏng. |
| Link PR trong Jira mở `404` | Không có quyền Bitbucket repo private hoặc URL/resource đã thay đổi | Đối chiếu quyền và URL; xin Read qua quy trình quản trị. |
| Build `#100` PASS nhưng PR có commit mới | Run gắn với SHA cũ | Tìm pipeline run mới; không lấy PASS cũ làm bằng chứng. |
| Deployment event thành công nhưng runtime chưa cập nhật | Rollout/flag/cache, artifact khác hoặc health check thiếu | Đối chiếu artifact digest, runtime version, rollout và telemetry. |
| Jira hiển thị deployment cũ sau redeploy | Cách hiển thị lịch sử/redeploy hoặc lần thành công đầu được ưu tiên | Xem **Deployments history** ở Bitbucket và timeline thực, không dựa duy nhất một thẻ Jira. |
| Tìm PR ở nhầm workspace/fork | Source/destination repository khác | Kiểm tra remote URL, repository slug và PR đích. |

### 10.2. Trình tự điều tra hiệu quả

1. **Xác minh đúng issue key** và quyền của người xem.
2. **Xác minh tích hợp:** Jira software space đã kết nối Bitbucket Cloud, repository liên quan và thông tin có đồng bộ.
3. **Xác minh Git:** Branch/commit/PR có key, SHA, repository và revision phù hợp.
4. **Xác minh build:** Run có thật, thuộc branch/SHA nào, bước test nào đã chạy.
5. **Xác minh deployment:** Có step deployment và environment chính xác, run đã thực thi chưa.
6. **Xác minh reachability:** Commit mang Jira key có thuộc tập commit liên quan deployment không.
7. **Xác minh quyền/độ trễ:** Nếu có event trong Bitbucket nhưng Jira chưa thấy, xem quyền tích hợp và trạng thái đồng bộ; chỉ admin được sửa app connection.
8. **Ghi rõ kết quả:** “Không thấy trên Jira” khác với “không có sự kiện triển khai”.

### 10.3. Kiểm tra reachability của một commit

Trên bản clone có quyền:

```bash
git fetch origin
git log --oneline --grep="PAY-142" origin/main
git merge-base --is-ancestor <ISSUE_COMMIT_SHA> <DEPLOYED_COMMIT_SHA>
```

Thay hai placeholder bằng SHA thật và **đảm bảo các Git objects tồn tại local**. Exit code `0` biểu thị quan hệ tổ tiên giữa hai commit được đưa vào lệnh; đó là một dấu hiệu cần thiết trong nhiều flow dùng commit ancestry, **không phải bảo đảm duy nhất** về cách Jira/Bitbucket tính deployment association.

Nếu đã squash/rebase, commit nguồn có thể không còn là ancestor. Hãy xem commit đích mới và Jira key trong **message của commit thực sự được deploy**. Không sửa lịch sử production để “làm cho panel đẹp”; ưu tiên khôi phục truy vết bằng bản ghi đúng và cách làm nhất quán cho các PR sau.

## 11. Theo dõi nhiều công việc bằng Jira JQL và báo cáo phát hành

Khi tích hợp phát triển và CI/CD đã có dữ liệu, Jira có thể cho phép tìm kiếm bằng **JQL** theo trạng thái phát triển, build hoặc deployment. Cú pháp khả dụng phụ thuộc loại Jira Cloud, version của chức năng và trường dữ liệu mà app đồng bộ.

Ví dụ tài liệu Atlassian có các trường:

```text
development[pullrequests].open
development[commits].all
development[builds].failing
```

Một ví dụ truy vấn theo số build lỗi (tùy sản phẩm hỗ trợ):

```jql
development[builds].failing > 0
```

Khi dùng JQL phục vụ dashboard Sprint/Epic/Release:

- Kiểm tra truy vấn trong **Advanced issue search** ở Jira hiện tại.
- Không tự suy rằng tên trường JQL cho deployment giống hệt các trường commit/build.
- Tách **đếm số sự kiện** với **trạng thái revision mới nhất**; một issue có build fail cũ và build pass mới có thể có nhiều event.
- Xác minh dữ liệu rỗng là không có event hay do integration/permission chưa đầy đủ.
- Báo cáo release nên dựa vào deployment event và artifact, không chỉ số issue đã đóng.

Ở trang release/version của Jira, nếu được cấu hình, nhóm có thể xem commits, PRs, builds và deployment status của các work items trong bản phát hành. Đây là **màn hình tổng hợp hữu ích** nhưng cần click về nguồn chi tiết để ra quyết định.

## 12. Chất lượng dữ liệu truy vết và các trường hợp phức tạp

### 12.1. Nhiều repository cùng thực hiện một issue

Ví dụ `PAY-142` cần sửa `checkout-api` và `checkout-web`. Cả hai repo có thể chứa commit/PR nhắc tới `PAY-142`, nhưng mỗi repo có pipeline và artifact riêng.

Để tránh kết luận sai:

1. Liệt kê **đầy đủ repository** có thay đổi liên quan.
2. Xác định deployment event của **từng dịch vụ**, không lấy deployment của backend làm bằng chứng frontend đã lên production.
3. Ghi rõ dependency giữa hai deployment nếu cần cùng tương thích API.
4. Dùng release plan/feature flag để quản lý thứ tự triển khai.

### 12.2. Một deployment chứa nhiều Jira issues

Một pipeline deploy từ `main` có thể chứa 15 commits thuộc 5 Jira work items. Đó là **một sự kiện triển khai** nhưng liên quan **nhiều thay đổi nghiệp vụ**. Không tính “một Jira issue = một deployment” hoặc coi mọi issue có cùng tình trạng kiểm thử.

### 12.3. Branch bị xóa sau merge

Branch tên `feature/PAY-142-...` có thể bị xóa sau khi PR merge. Dữ liệu Git commit, PR, build và deployment vẫn có thể còn trong thời gian lưu giữ của hệ thống, nhưng không được giả định mọi link lịch sử luôn tồn tại. Lưu SHA, PR ID và deployment record giúp audit không lệ thuộc vào branch sống.

### 12.4. Artifact không có mã nguồn trực tiếp

Container image, package hoặc binary có thể được tạo qua nhiều job, pipeline hoặc công cụ CI bên ngoài Bitbucket. Một commit chứa Jira key chưa chắc là revision thực sự được deploy nếu build lấy artifact cũ hoặc tag bị ghi đè.

Vì vậy:

- Ưu tiên **digest bất biến** thay vì chỉ dùng tag dễ ghi đè khi hệ thống hỗ trợ.
- Gắn build provenance/SHA vào artifact metadata nếu có quy trình.
- So artifact được deploy với artifact build đã kiểm thử.
- Nếu dùng CI/CD ngoài Bitbucket, phải xác minh tool đó đã kết nối Jira và gửi đúng events; không mặc định Jira tự biết mọi deployment.

### 12.5. Smart Commits và automation là lớp riêng

Trong một số tích hợp, **Smart Commits** cho phép cú pháp trong commit message để cập nhật công việc, thời gian hoặc trạng thái theo quy tắc hỗ trợ. Đó **không phải yêu cầu** để tạo liên kết commit/build/deployment cơ bản, và có thể cần bật/quyền riêng. Bài này tập trung vào **truy vết**, không hướng dẫn tự động chuyển ticket; tránh đưa lệnh Smart Commit vào mã production khi chưa hiểu cấu hình Jira.

## 13. Bảo mật, quyền truy cập và quản trị dữ liệu

### 13.1. Bảo vệ bí mật trong commit, log và issue

- **Không đưa secret vào commit message, code, PR hoặc Jira ticket** để dễ tra cứu; Jira key và liên kết định danh là đủ.
- Pipeline log có thể chứa URL nội bộ, token vô tình in ra và dữ liệu thử nghiệm; khi đưa vào Jira chỉ chia sẻ **link có phân quyền** và kết quả đã được lọc.
- Deployment variables/credentials nên lưu trong cơ chế secrets được hỗ trợ, phân tách theo môi trường và cấp quyền tối thiểu.
- Webhook consumer cần xác minh nguồn sự kiện và chống xử lý lặp/idempotency; không tin một request lạ vì có Jira key.
- Runner tự quản lý có quyền truy cập mạng/máy chủ riêng: một trạng thái CI xanh **không chứng minh runner đã được cấu hình an toàn**.

### 13.2. Kiểm soát tác động tới production

Một người có quyền Write ở repository không mặc nhiên có quyền deploy production. Phải xem **deployment permissions**, branch restrictions, merge checks và quyền dịch vụ/tài khoản tự động.

Nếu pipeline triển khai sản xuất chứa Jira key, hãy ghi rõ ai phê duyệt, run nào được kích hoạt và artifact nào được dùng. Khi cần rollback hoặc redeploy, dùng runbook và quyền được cấp; **không chỉnh Jira status để thay thế hành động vận hành**.

### 13.3. Nguyên tắc báo cáo có thể kiểm chứng

Nên viết:

> “PAY-142 được liên kết với PR #84; build #218 trên main SHA X đã thành công. Deployment #227 báo thành công ở production với artifact digest Y. Smoke test Z đang chờ xác minh.”

Không nên viết:

> “PAY-142 Done nên tất cả người dùng đã có tính năng.”

Ví dụ câu trên minh họa **mức độ chính xác trong diễn đạt**, không xác nhận các run số #84/#218/#227 có tồn tại. Nếu thiếu event hoặc bằng chứng, ghi **UNKNOWN / chưa xác minh**.

## 14. Bài thực hành: truy vết từ Jira tới staging

**Bối cảnh lab:** Jira Software Cloud sandbox có công việc `SHOP-27`: “Thêm kiểm tra đầu vào số lượng”. Bitbucket workspace sandbox `devops-lab` có repository `order-api`, nhánh chính `main`, Pipelines và environment `staging`. Người học có quyền phù hợp; không triển khai production trong bài tập.

### Phần A — Xác minh tích hợp

1. Mở Jira `SHOP-27` và xác minh Development/Builds/Deployments có được hiển thị trong môi trường lab không.
2. Ghi chú quyền nào cần có ở Jira và Bitbucket để xem liên kết.
3. Nếu không có tích hợp, **không tự kết nối bằng admin credential người khác**; mô phỏng chuỗi bằng bảng và ghi rõ giới hạn.

### Phần B — Tạo và liên kết thay đổi mã

1. Clone repo sandbox hợp lệ, kiểm tra `git remote -v`.
2. Tạo branch `feature/SHOP-27-validate-input` từ nhánh nền được chỉ định.
3. Viết thay đổi minh họa vô hại cùng unit test nhỏ.
4. Commit với message **có `SHOP-27`** và ghi SHA.
5. Push branch và mở PR có key trong title, đích là `main`.
6. Ghi các links/IDs của branch, commit và PR vào mẫu báo cáo.

### Phần C — Kiểm tra build

1. Nếu Pipelines đang bật, chờ run của branch/PR theo cấu hình lab.
2. Mở run và ghi ID, branch, SHA, trạng thái và các steps đã chạy.
3. Kiểm tra build có xuất hiện trên Jira `SHOP-27` không; nếu không, dùng checklist phần 10 tìm lý do.
4. Không ghi “pass” khi run pending hoặc skipped.

### Phần D — Kiểm tra deployment staging

**Chỉ khi lab cho phép và script deployment an toàn đã có:**

1. Sau review/merge được phê duyệt, chạy pipeline có step `deployment: staging`.
2. Xem Bitbucket Deployments staging và ghi run, environment, SHA/artifact, status.
3. Xem Jira `SHOP-27` có hiển thị deployment liên kết không.
4. Nếu mất liên kết, kiểm tra commit message của revision deploy và ancestry (đặc biệt khi squash).
5. Ghi smoke test trên staging, không suy rằng production cũng đã cập nhật.

Nếu lab **không có staging thật**, chỉ phân tích deployment giả định; không dựng script triển khai vào môi trường thực hoặc thêm credential production để hoàn thành bài.

### Phần E — Truy vết ngược

Người hướng dẫn cung cấp một deployment event lab. Học viên phải xác định:

- Pipeline/build và commit SHA liên quan.
- Repository, PR, branch và Jira work item phù hợp.
- Các bài test nào được ghi nhận cho revision đó.
- Artifact/tag nào được triển khai và môi trường nào.
- Phần thông tin còn thiếu để kết luận vận hành an toàn.

### Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| **Định danh xuyên suốt** | Đúng Jira key trong branch, commit, PR; SHA được ghi lại. |
| **Phân biệt tầng** | Biết commit, build, artifact, deployment và runtime là những đối tượng khác nhau. |
| **Truy vết xuôi** | Từ work item đến Git, PR, run CI và staging event. |
| **Truy vết ngược** | Từ deployment tới artifact/SHA, PR, Jira key và lý do thay đổi. |
| **Kiểm chứng kết quả** | Trạng thái build/deploy gắn đúng run và revision; không dùng PASS giả. |
| **Chẩn đoán** | Biết vì sao deployment có thể không xuất hiện do key, integration hoặc ancestry. |
| **Bảo mật** | Không share token/secret hoặc vượt quyền repo/deployment. |

## 15. Tình huống đánh giá: Jira báo Done nhưng production chưa thay đổi

Giả sử `PAY-142` được chuyển sang Done ngay khi PR merge. Tester báo staging đã thấy validation mới, trong khi production vẫn chấp nhận đầu vào âm.

**Đừng kết luận Jira/Bitbucket tích hợp sai ngay.** Kiểm tra theo thứ tự:

1. Jira Done do con người chuyển hay automation theo PR? Điều kiện “Done” đã bao gồm production deploy chưa?
2. PR merged vào nhánh nào? Source/merge SHA là gì?
3. Build main gắn với SHA nào, đã tạo artifact nào?
4. Staging và production có **cùng artifact digest** hay không?
5. Deployment production nào gần nhất, run và thời điểm? Có event mới sau PR merge không?
6. Runtime production đang chạy revision nào? Có feature flag, canary, cache hoặc rollback không?
7. Các deployment có liên kết về issue trong Jira không? Nếu không, có thể vẫn đã deploy nhưng metadata chưa được nối đúng.
8. Nếu production chưa cập nhật, báo đúng trạng thái “chưa deploy production” hoặc “chưa xác minh runtime”, không sửa Jira bằng thao tác thiếu bằng chứng.

### Kết luận mẫu

```text
PAY-142:
- PR: Merged vào main, mã đã có trong build main.
- Build: Thành công trên SHA được ghi nhận.
- Staging: Đã deploy artifact X, smoke test đạt trong lab.
- Production: Chưa có bằng chứng deployment artifact X; runtime vẫn
  cho thấy hành vi cũ.
- Quyết định: Không coi tính năng đã phát hành tới production; phối hợp
  release owner kiểm tra kế hoạch triển khai và rollback.
```

Kết luận phân biệt **trạng thái công việc Jira** với **trạng thái vận hành**, giúp nhóm hành động đúng thay vì tranh luận quanh một nhãn Done.

## 16. Câu hỏi tự kiểm tra

**1. Vì sao cần Jira key trong cả branch và commit message?**  
Branch key giúp các hoạt động mã, đặc biệt build trên branch, được liên kết với công việc; commit key là đầu mối quan trọng để liên kết deployment chứa commit. Dùng cả hai làm truy vết ổn định hơn.

**2. Merged PR có nghĩa mã đã có ở production chưa?**  
Chưa. Merge chỉ cập nhật nhánh đích; cần build, artifact, deployment production và kiểm tra runtime theo quy trình.

**3. Build xanh chứng minh điều gì?**  
Các bước được cấu hình trong run gắn với revision cụ thể đã thành công. Không chứng minh mọi trường hợp nghiệp vụ, bảo mật hoặc production đã đạt.

**4. Deployment successful có nghĩa mọi người dùng đã sử dụng code mới chưa?**  
Không chắc. Cần xác minh runtime version, artifact, rollout/feature flag và các health checks.

**5. Vì sao Jira có thể không hiển thị deployment dù Pipelines chạy thành công?**  
Có thể chưa có deployment step, tích hợp lỗi/thiếu quyền, key thiếu ở commit message hoặc commit có key không reachable từ revision được deploy.

**6. Khi dùng squash merge, tại sao SHA commit feature có thể không nằm trong lịch sử main?**  
Squash tạo commit tổng hợp mới với SHA khác; cần đối chiếu PR/squash commit và giữ Jira key trong message mới để truy vết.

**7. Nếu Jira hiển thị link PR nhưng người xem nhận 404 khi mở Bitbucket thì sao?**  
Kiểm tra quyền repository private riêng ở Bitbucket; quyền Jira không tự cấp quyền xem mã.

**8. Jira issue Done có tự động phản ánh deployment production không?**  
Không. Done do workflow/automation riêng; deployment là sự kiện CI/CD cần bằng chứng.

**9. Vì sao phải lưu artifact digest, không chỉ commit SHA?**  
Vì có thể có nhiều build/artifact khác nhau từ cùng source hoặc tag bị thay đổi; digest giúp xác định gói được triển khai chính xác hơn.

**10. Trong một deployment có nhiều Jira issues, phải ghi trạng thái thế nào?**  
Ghi một deployment event với danh sách các work items liên quan, đồng thời đánh giá từng issue theo tiêu chí và test riêng; không coi tất cả đã được QA.

**11. Nếu pipeline sử dụng CI/CD bên ngoài Bitbucket, Jira có tự thấy tất cả deployment không?**  
Không mặc định. Cần kết nối công cụ đó, có cấu hình gửi dữ liệu và Jira keys phù hợp.

**12. Muốn truy vết ngược một lỗi production nên bắt đầu từ đâu?**  
Từ deployment hiện hành và artifact/revision thực tế, sau đó tra build, commit, PR, Jira work items và bằng chứng kiểm thử.

**13. Vì sao cần kiểm tra quyền khi chia sẻ log và Jira links?**  
Vì log có thể chứa dữ liệu nhạy cảm; link Jira không cấp quyền Bitbucket và chia sẻ mã/credential sai người có thể gây rủi ro.

**14. Đâu là khác biệt giữa “không thấy trên Jira” và “không deploy”?**  
Không thấy trên Jira có thể chỉ là thiếu dữ liệu liên kết/tích hợp. Muốn kết luận không deploy cần kiểm tra lịch sử deployment và trạng thái runtime tại nguồn có thẩm quyền.

## Tài liệu tham khảo

1. [Integrate Bitbucket with Jira — Atlassian Support](https://support.atlassian.com/jira-cloud-administration/docs/integrate-bitbucket-with-jira/) — Kết nối Jira Cloud và Bitbucket Cloud để hiển thị branch, commit, PR, builds và deployments.
2. [Integrate Jira and Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/integrate-jira-and-pipelines/) — Cách dùng Jira key trong branch/commit và đồng bộ trạng thái builds/deployments.
3. [View development information for a work item — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/view-development-information-for-an-issue/) — Bảng Development và yêu cầu quyền xem development tools.
4. [Reference work items in your development work — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/) — Liên kết công việc với branch, commit và PR.
5. [Set up your deployment integration — Atlassian Support](https://support.atlassian.com/jira-cloud-administration/docs/set-up-your-deployment-integration/) — Điều kiện cấu hình pipeline, tích hợp và Jira key để hiển thị deployments.
6. [Set up and monitor deployments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/) — Xem môi trường, lịch sử deployment, commit, diff và Jira work items liên quan.
7. [JQL developer status — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/jql-developer-status/) — Các trường JQL về trạng thái commits, PR và builds.
8. [Bitbucket Cloud deployments missing under Jira issue key — Atlassian KB](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-deployments-are-missing-under-a-jira-issue-key/) — Tình huống thiếu liên kết deployment do commit mang Jira key không nằm trong lịch sử có thể truy tới từ revision triển khai.

## Tóm tắt

Truy vết công việc trên Jira và Bitbucket cần kết nối được **mục đích nghiệp vụ → branch/commit/PR → build → artifact → deployment → kiểm chứng runtime**. Jira key là dấu định danh chung, nhưng phải được đặt đúng chỗ: **branch** giúp liên kết build, còn **commit message** đặc biệt quan trọng để liên kết deployment. Người học phải đối chiếu **commit SHA, pipeline run, artifact và environment** thay vì chỉ dựa vào trạng thái Done, Merged hoặc SUCCESSFUL. Khi thông tin không xuất hiện trong Jira, hãy kiểm tra tích hợp, quyền, key, revision và Git ancestry trước khi kết luận mã chưa triển khai. Chuỗi bằng chứng rõ ràng giúp code review, phát hành, quản trị thay đổi và điều tra sự cố DevOps đáng tin cậy hơn.
