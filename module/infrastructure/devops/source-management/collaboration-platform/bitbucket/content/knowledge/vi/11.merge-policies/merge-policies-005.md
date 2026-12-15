# Cấu hình số phê duyệt, nhiệm vụ còn mở và kết quả build

> **Mô-đun:** `COLLABORATION_BITBUCKET` — học tổ chức cộng tác phát triển trên Bitbucket thông qua workspace, repository Git, phân quyền, branch, pull request và code review; kết hợp merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Quy tắc hợp nhất  
> **Phạm vi:** **Bitbucket Cloud**. Hướng dẫn dùng repository minh họa `checkout-api` trong workspace `acme-engineering`, nhánh đích `main`. Giao diện và khả năng bắt buộc thực thi phụ thuộc quyền quản trị và gói dịch vụ; không áp dụng nguyên xi cho Bitbucket Data Center.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **merge checks** là gì và phân biệt cảnh báo với điều kiện **bắt buộc** trước khi merge pull request (PR).
2. Cấu hình **số lượt phê duyệt tối thiểu**, **không còn nhiệm vụ PR chưa giải quyết** và **số build thành công trên commit mới nhất** cho một nhánh/nhóm nhánh.
3. Hiểu approval của tác giả PR, default reviewers, trạng thái `Changes requested` và cách cập nhật source branch ảnh hưởng đến checklist.
4. Phân biệt **task**, comment và review; biết cách tạo, xử lý và xác minh unresolved tasks.
5. Liên kết Bitbucket Pipelines hoặc hệ thống CI được phê duyệt để Bitbucket ghi nhận build status đúng commit.
6. Kiểm thử chính sách qua các trường hợp thiếu approval, còn task, build failed/in progress và PR hợp lệ.
7. Kết hợp merge checks với **branch restrictions** để hạn chế việc push thẳng vượt qua quy trình review.

## 1. Merge checks nằm ở đâu trong quy trình cộng tác?

Nhóm phát triển thường không muốn một thay đổi được hợp nhất vào `main` chỉ vì có người nhấn nút **Merge**. Trước khi tích hợp, thay đổi cần được người khác xem, các vấn đề được ghi thành task phải được giải quyết và kiểm thử tự động phải đạt.

Bitbucket Cloud cung cấp **merge checks**: các điều kiện trong danh sách kiểm tra của PR. Điều kiện có thể được **đề xuất** cho người merge hoặc **bắt buộc** khi gói và cấu hình cho phép.

```mermaid
flowchart TD
    A["Developer push branch và mở PR"] --> B["Bitbucket hiện Merge checklist"]
    B --> C{"Đủ approval?"}
    C -- "Chưa" --> D["Reviewer xem và approve"]
    D --> C
    C -- "Đủ" --> E{"Còn unresolved PR tasks?"}
    E -- "Có" --> F["Author sửa, reviewer xác nhận và resolve"]
    F --> E
    E -- "Không" --> G{"Build status của commit mới nhất đạt?"}
    G -- "Chưa" --> H["Sửa lỗi/CI, chạy lại và kiểm tra status"]
    H --> G
    G -- "Đạt" --> I{"Có quyền và không có merge conflict?"}
    I -- "Không" --> J["Giải quyết quyền/branch restriction/conflict"]
    J --> I
    I -- "Có" --> K["Merge PR theo chính sách"]
    K --> L["CI sau merge / phát hành / dọn nhánh"]
```

Sơ đồ mô tả **quy trình mong muốn**. Với gói/cấu hình chỉ có merge checks dạng khuyến nghị, Bitbucket có thể cho phép merge dù checklist còn cảnh báo; khi đó không được tuyên bố sản phẩm đã ngăn merge một cách kỹ thuật.

### Ba điều kiện trọng tâm

| Điều kiện | Kiểm tra gì? | Ví dụ cho `main` |
| --- | --- | --- |
| **Minimum number of approvals** | PR đạt số approval tối thiểu từ reviewer đủ điều kiện | Ít nhất **2** lượt phê duyệt |
| **No unresolved pull request tasks** | Không còn task PR ở trạng thái mở | **0** unresolved tasks |
| **Minimum number of successful builds for the last commit with no failed builds and no in progress builds** | Commit cuối của source branch có đủ build status thành công và không có status thất bại/đang chạy | Ít nhất **1** build thành công, **0** failed, **0** in progress |

Ví dụ này là **chính sách đề xuất để học**, không phải giá trị mặc định của Bitbucket. Một repository nhỏ có thể cần một approval; repository liên quan thanh toán hoặc phát hành có thể đặt số cao hơn và thêm điều kiện khác. Luôn theo chính sách bảo mật và năng lực reviewer thực tế.

## 2. Các lớp kiểm soát cần phân biệt

| Lớp kiểm soát | Dùng để làm gì? | Điều không tự làm được |
| --- | --- | --- |
| **Repository/project permissions** | Quyền Read, Write, Admin và phạm vi truy cập | Không chứng minh code đã được review hay build đạt |
| **Branch restrictions** | Quy định ai được push, merge qua PR hoặc thay đổi nhánh đích | Không thay cho số approvals/task/build |
| **Merge checks** | Đề xuất hoặc yêu cầu điều kiện trước khi merge PR | Không tự bảo vệ khỏi một `git push` thẳng vào nhánh nếu direct push vẫn được phép |
| **Default reviewers / Code owners** | Tự chọn người được mời review | Người được thêm reviewer không đồng nghĩa đã approve |
| **Bitbucket Pipelines / CI ngoài** | Chạy test, lint, build và công bố build status | Build xanh không chứng minh thiết kế hay an toàn bảo mật đã được duyệt |
| **Deployment controls** | Kiểm soát môi trường staging/production, approvals, rollback | PR MERGED không đồng nghĩa production đã deploy thành công |

**Ví dụ rủi ro:** nhóm đã đặt merge checks yêu cầu hai approvals, nhưng một người có Write vẫn được phép push trực tiếp vào `main`. Họ có thể merge local và push commit thẳng; PR checks không chạy cho thao tác đó. Vì vậy, để thực thi quy trình review nhất quán, cần kết hợp **hạn chế direct push** bằng branch restrictions. Atlassian có bài phân tích trường hợp PR hiển thị MERGED do commit được push trực tiếp dù merge checks chưa đạt.

## 3. Điều kiện chuẩn bị và vai trò

Trước khi cấu hình:

- Có **repository Bitbucket Cloud** đang dùng pull request.
- Người thực hiện có **quyền admin repository** để sửa branch restrictions và merge checks ở mức repository. Nếu thiết lập cấp project, phải dùng quyền quản trị project tương ứng.
- Đã xác định rõ **nhánh đích** (`main`, `develop` hoặc pattern như `release/*`) và mức rủi ro của từng nhánh.
- Có ít nhất số reviewer đáp ứng chính sách (ví dụ hai reviewer độc lập nếu đặt hai approvals); họ cần quyền đọc PR.
- Nếu bắt buộc build: đã có Pipelines hoặc CI ngoài được kết nối, chạy trên PR/commit và báo build status về Bitbucket.
- Đã xác minh **gói dịch vụ**: các merge checks dạng khuyến nghị có sẵn rộng rãi; chức năng **Prevent a merge with unresolved merge checks** để ngăn merge khi chưa đạt cần **Bitbucket Cloud Premium**.
- Nhóm thống nhất điều kiện nào được xem là đạt, ai chịu trách nhiệm xử lý lỗi và cách giải quyết trường hợp khẩn cấp có kiểm soát.

Không thay đổi policy trên repository production khi chưa có phê duyệt quản trị. Thực hành nên bắt đầu bằng repository thử nghiệm hoặc nhánh thử theo quyền được cấp.

### Mức quyền thực tế

- **Developer/author:** tạo nhánh, mở PR, sửa mã và CI, giải quyết vấn đề được giao.
- **Reviewer:** đọc diff, bình luận, tạo task, approve hoặc yêu cầu thay đổi.
- **Repository admin:** cấu hình branch restrictions và merge checks tại repository.
- **Workspace/project admin:** quản trị chính sách phạm vi rộng hơn và các tính năng theo quyền tổ chức.
- **CI maintainer:** bảo đảm pipeline hoặc dịch vụ build báo trạng thái đúng commit, an toàn credentials.

Người có quyền merge **không nhất thiết** được phép sửa merge checks. Ngược lại, quyền admin không có nghĩa nên bỏ qua review trong hoạt động hằng ngày.

## 4. Cấu hình merge checks trên Bitbucket Cloud

Các bước sau dựa trên tài liệu Atlassian **Suggest or require checks before a merge**. Tên nút có thể hơi khác ở giao diện hiện hành.

### Bước 1 — Mở Branch restrictions

1. Đăng nhập Bitbucket Cloud và vào repository đích, ví dụ `checkout-api`.
2. Cạnh tên repository ở sidebar, chọn **More actions (…) → Settings**.
3. Trong nhóm **Workflow**, mở **Branch restrictions**.
4. Chọn **Add a branch restriction**.
5. Ở **Branch or pattern**, nhập đúng tên nhánh đích, chẳng hạn `main`. Không dùng `feature/*` nếu mục tiêu là bảo vệ merge **vào main**.

Mẫu pattern có thể dùng cho nhiều nhánh nhưng phải kiểm tra phạm vi khớp. Một nhánh `main` và pattern `release/*` không có cùng mức rủi ro hoặc lịch phát hành; cấu hình theo chính sách từng lớp.

### Bước 2 — Thiết lập branch permissions

Trên phần **Branch permissions**:

- **Write access:** giới hạn người/nhóm được push trực tiếp vào `main` theo quy trình công ty; tránh cho phép toàn bộ developer push trực tiếp nếu muốn mọi thay đổi qua PR.
- **Merge access via pull requests:** chỉ định những người/nhóm được phép merge PR vào `main` khi có chính sách phân quyền rõ ràng.
- Không cấp thêm quyền quản trị hoặc nới hạn chế cho người chưa được phê duyệt chỉ để làm ví dụ chạy được.

**Đây là bước quan trọng để tránh bypass:** merge checks áp dụng cho thao tác merge PR; nếu direct push được mở rộng, chính sách có lỗ hổng vận hành.

### Bước 3 — Chọn ba merge checks

Trong phần **Add merge checks** hoặc tab **Merge settings** (tùy giao diện):

1. Bật **Minimum number of approvals** → chọn **2**.
2. Bật **No unresolved pull request tasks**.
3. Bật **Minimum number of successful builds for the last commit with no failed builds and no in progress builds** → chọn **1**.
4. Kiểm tra lại nhánh/pattern, quyền Write và Merge, rồi chọn **Save**.

Ví dụ mục tiêu sau cấu hình:

```text
Repository: checkout-api
Target branch/pattern: main

Branch permissions:
  Direct write: restricted to approved maintainers
  Merge via PR: approved merge group

Merge checks:
  Minimum number of approvals: 2
  No unresolved pull request tasks: enabled
  Minimum successful builds on last commit: 1
  No failed builds on last commit: required by build check
  No in-progress builds on last commit: required by build check

Enforcement:
  Prevent merge with unresolved checks: enable only if Premium is available
```

**Đây là bản mô tả cấu hình để học, không phải YAML mà Bitbucket tự đọc.** Merge checks mặc định được cấu hình ở **Branch restrictions** trên giao diện/API quản trị, không phải qua một file `bitbucket-pipelines.yml` hay `.bitbucket/CODEOWNERS`.

### Bước 4 — Bắt buộc thực thi nếu dùng Premium

Nếu workspace sử dụng **Bitbucket Cloud Premium**, người có quyền cấu hình có thể bật **Prevent a merge with unresolved merge checks**. Khi được bật phù hợp, người merge không thể thực hiện merge PR nếu còn merge checks chưa đạt.

Một số tính năng Premium liên quan:

- **Reset approvals when the source branch is modified:** yêu cầu reviewer approve lại khi source branch thay đổi.
- **Keep approvals if there is no change to the diff in the pull request:** có thể giữ approval nếu thay đổi source không làm thay đổi diff cần review, theo cấu hình Premium.
- **Prevent a merge with unresolved merge checks:** thực thi checklist bắt buộc.

**Đừng nhầm** một hàng checklist có dấu cảnh báo với việc merge bị chặn. Với gói không có tùy chọn enforcement, nhiều checks chỉ là **khuyến nghị**; quy trình nhóm phải dựa vào người có quyền merge thực hiện checklist và kiểm tra thủ công.

### Bước 5 — Kiểm tra trong PR thực tế

1. Tạo PR thử nghiệm từ một branch mới vào `main`.
2. Mở trang PR, xem **Merge checklist**/panel bên phải; tìm các mục approvals, tasks, builds.
3. Đối chiếu số lượng và trạng thái với chính sách đã lưu.
4. Dùng các tình huống kiểm thử ở mục 10 để xác nhận cảnh báo hoặc chặn merge hoạt động như mong đợi.
5. Ghi lại nhánh đích, rule được áp dụng, gói dịch vụ và kết quả test.

**Không kết luận cấu hình hoạt động chỉ vì đã bấm Save.** Kiểm chứng trong PR bằng tình huống thiếu điều kiện mới xác nhận hành vi thực tế của workspace.

## 5. Kiểm tra 1: Số phê duyệt tối thiểu

Reviewers có thể bình luận, tạo task, **Approve** hoặc đánh dấu **Changes requested**. Chỉ một số hành động được tính vào mục **Minimum number of approvals**.

### 5.1. Hai approval nghĩa là gì?

Khi đặt **2**:

- PR cần đạt ít nhất hai approval đủ điều kiện để mục này thành công.
- **Tác giả PR có thể approve PR của chính mình nhưng approval đó không được tính** vào số approval cần thiết của merge check theo tài liệu Atlassian.
- Người được thêm vào danh sách reviewer **chưa được tính** chỉ vì họ nhận lời mời.
- Comment “LGTM” bằng chữ hoặc reaction không thay thế thao tác **Approve** trong Bitbucket.
- Một người không thể tạo hai approval độc lập chỉ bằng việc approve nhiều lần.

Ví dụ:

| Trạng thái review | Số approval được tính | Kết quả check `>= 2` |
| --- | ---: | --- |
| Chưa reviewer nào approve | 0 | Không đạt |
| Reviewer A approve | 1 | Không đạt |
| Reviewer A và B approve | 2 | Đạt (nếu không còn checks khác) |
| Tác giả approve + reviewer A approve | 1 | Không đạt |
| A và B đã approve, rồi source branch thay đổi | Tùy chính sách reset approval | Kiểm tra lại trên commit/diff mới |

### 5.2. Default reviewers khác Code owners

Bitbucket có các cơ chế tự mời reviewer:

- **Default reviewers:** cấu hình người review mặc định cho PR.
- **Code owners:** chọn reviewer dựa trên đường dẫn file thay đổi từ `.bitbucket/CODEOWNERS`.
- **Manual reviewers:** người tạo PR hoặc người có quyền thêm thủ công.

Các nguồn chọn reviewer không tự thay thế check số lượng approval. Nếu muốn thêm điều kiện rằng **một số approval phải đến từ default reviewers**, Bitbucket Cloud có check riêng **Minimum number of approvals from default reviewers**. Điều này khác yêu cầu "hai approval bất kỳ" và vẫn không mặc nhiên bảo đảm mọi Code owner đã approve.

### 5.3. No changes are requested

Check **No changes are requested** là điều kiện khác với approvals và unresolved tasks:

- Reviewer chọn trạng thái **Changes requested** để biểu thị thay đổi chưa được chấp thuận.
- Một PR có đủ số approval nhưng vẫn còn reviewer yêu cầu sửa cần được xem xét theo chính sách.
- Nếu bật check này, Bitbucket báo trạng thái chưa đạt khi có reviewer còn yêu cầu thay đổi.
- Có thể dùng tùy chọn **Reset requested changes when the source branch is modified** nếu phù hợp quy trình, nhưng không nên tự coi mọi commit mới đã giải quyết mọi nhận xét.

**Nguyên tắc:** merge checks là hàng rào tối thiểu; chất lượng review vẫn cần kiểm tra diff, test, khả năng vận hành, tính bảo mật và mức ảnh hưởng thực tế.

## 6. Kiểm tra 2: Không còn nhiệm vụ pull request chưa giải quyết

Một **task** trong PR là việc có thể theo dõi trạng thái hoàn thành, thường được tạo từ comment hoặc khu vực Tasks của PR. Task không giống một comment thông thường.

| Đối tượng | Ý nghĩa | Có ảnh hưởng tới `No unresolved pull request tasks`? |
| --- | --- | --- |
| Comment thường | Nhận xét, câu hỏi, thông tin trao đổi | **Không**, trừ khi được tạo thành task |
| Unresolved task | Một yêu cầu cần người xử lý hoặc xác nhận | **Có**: chưa đạt |
| Resolved task | Task đã được giải quyết theo thao tác trong PR | **Không** còn bị tính là unresolved |
| Reviewer request changes | Trạng thái đánh giá tổng thể của reviewer | Xét bằng check riêng `No changes are requested` |
| Build failed | Trạng thái CI | Xét bằng build check, không phải task |

### 6.1. Tạo task khi review

Trong trang PR:

1. Mở tab diff/Files changed và chọn đoạn code có vấn đề.
2. Viết comment cụ thể: vị trí, rủi ro, tiêu chí hoàn tất và đề xuất sửa nếu có.
3. Dùng lựa chọn **Create task** trên comment hoặc bôi chọn đoạn văn rồi chọn tạo task, tùy giao diện.
4. Giao tiếp rõ ai sẽ xử lý; author sửa code ở source branch và push commit.
5. Sau khi kiểm chứng thay đổi, người có quyền phù hợp **Resolve** task.

Theo tài liệu Atlassian, người có **Read** hoặc cao hơn có thể tạo task từ comment; reviewer có thể tạo và resolve task, còn author/admin có quyền quản lý rộng hơn trên task. Quyền cụ thể tùy vai trò và giao diện.

### 6.2. Không chỉ trả lời “đã sửa”

Ví dụ một reviewer tạo task:

```text
File: src/payments/retry.ts

Task: Thêm giới hạn số lần retry và unit test cho lỗi timeout.
Điều kiện hoàn tất: Không retry vô hạn; test timeout đạt trong CI.
```

Author trả lời “Fixed” và push commit là **bước xử lý**, nhưng task có thể vẫn nằm ở trạng thái unresolved. Cần:

- Xác minh commit/diff đã giải quyết yêu cầu.
- Xem test liên quan nếu cần.
- Bấm **Resolve task** (hoặc thao tác tương đương) để đóng trạng thái.
- Kiểm tra Merge checklist đã cập nhật **No unresolved pull request tasks** thành đạt.

**Không giải quyết task giả tạo** để vượt policy. Nếu reviewer và author bất đồng về yêu cầu, ghi quyết định và người chịu trách nhiệm trong PR trước khi resolve.

### 6.3. Kiểm tra task trong PR mới và PR cũ

Task thường gắn với cuộc thảo luận trong PR cụ thể. Khi tạo PR mới thay cho PR bị decline, đừng giả định task hoặc approvals của PR cũ được tự động chuyển sang PR mới. Reviewer cần kiểm tra lại thay đổi hiện hành.

## 7. Kiểm tra 3: Build thành công ở commit mới nhất

Đây là phần dễ cấu hình sai nhất vì từ **build** có thể được hiểu theo nhiều cách:

- Một **Bitbucket Pipelines pipeline** chạy khi PR được tạo hoặc source branch được push.
- Một build từ **Jenkins, GitHub Actions, CircleCI** hoặc CI khác đã tích hợp build status vào Bitbucket.
- Một job trong pipeline; **nhiều step không chắc tạo nhiều build statuses độc lập**.
- Một build status gắn với **commit SHA** cụ thể, không phải kết quả “gần đây nhất của repository”.

### 7.1. Check quan sát commit nào?

Check chính thức có tên:

**Minimum number of successful builds for the last commit with no failed builds and no in progress builds.**

Hệ thống kiểm tra **commit mới nhất của source branch trong PR**. Nếu cấu hình yêu cầu một successful build:

1. Commit cuối phải có **ít nhất 1 build status SUCCESSFUL**.
2. Không được có build status **FAILED** trên cùng commit được xét.
3. Không được còn build status **INPROGRESS** trên cùng commit được xét.

Một commit cũ trên PR đã build xanh **không đủ** nếu tác giả vừa push commit mới chưa chạy xong CI. Ngược lại, pipeline chạy thành công trên `main` không tự thay thế build status của commit cuối trên nhánh nguồn.

| Commit cuối của source branch | Build statuses quan sát được | Check ≥ 1 thành công + không failed/in progress |
| --- | --- | --- |
| `a1b2c3` | 1 × SUCCESSFUL | Đạt |
| `a1b2c3` | Không có status | Không đạt |
| `a1b2c3` | 1 × INPROGRESS | Không đạt |
| `a1b2c3` | 1 × FAILED | Không đạt |
| `a1b2c3` | 1 × SUCCESSFUL và 1 × FAILED | Không đạt |
| `a1b2c3` | 2 × SUCCESSFUL và 1 × INPROGRESS | Không đạt |
| `d4e5f6` (commit mới) | Status xanh chỉ nằm trên commit cũ `a1b2c3` | Không đạt cho commit mới |

**Đừng nhầm số build đạt với số step trong pipeline.** Nếu một pipeline chạy 4 script `npm ci`, `npm run lint`, `npm test`, `npm run build` thì không có nghĩa Bitbucket ghi nhận 4 successful build statuses. Hãy kiểm tra thực tế trong panel **Builds** của PR trước khi đặt ngưỡng.

### 7.2. Cấu hình Bitbucket Pipelines tối thiểu

Với một ứng dụng Node.js có `package.json`, lockfile và các scripts tương ứng, file `bitbucket-pipelines.yml` tại gốc repository có thể chứa:

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Validate pull request
          caches:
            - node
          script:
            - npm ci
            - npm run lint
            - npm test
            - npm run build
```

**Đây là ví dụ học tập, không phải cấu hình chạy được cho mọi dự án.** Chỉ giữ những lệnh có trong `package.json`, cập nhật phiên bản runtime theo dự án, và bảo vệ secrets bằng cơ chế CI phù hợp. Pipelines phải được bật và có quyền thực thi; runner cần được cấu hình riêng nếu dùng self-hosted runner.

Sau khi push branch và tạo PR:

1. Mở PR, xem **Builds** trong sidebar hoặc cột build status ở tab **Commits**.
2. Mở build gần nhất và xác định **commit SHA** mà pipeline gắn vào.
3. Xác nhận toàn bộ job cần thiết pass và status của commit cuối được Bitbucket ghi nhận.
4. Nếu build failed, mở log để sửa lỗi; không giải quyết bằng cách xóa test hoặc bỏ qua bước kiểm tra.
5. Push commit sửa lỗi hoặc chạy lại theo quy trình và **xem lại toàn bộ statuses** đang gắn với commit được kiểm tra.

Nếu dự án chưa bật Pipelines hoặc không có CI tích hợp, check yêu cầu build có thể khiến PR không đạt vì **thiếu status**, dù code có vẻ chạy được trên máy author.

### 7.3. CI bên ngoài và build status API

Bitbucket cho phép các CI khác công bố trạng thái build qua tích hợp hoặc **Commit Status REST API**. Khi cùng một commit có nhiều build status, merge check đánh giá tất cả statuses liên quan, không chỉ dòng mới nhất trong giao diện.

Ví dụ, một tích hợp tạo ba status cho commit `abc123`:

```text
key=unit-tests        state=SUCCESSFUL
key=integration-test  state=FAILED
key=lint              state=SUCCESSFUL

Kết quả merge check: KHÔNG ĐẠT vì vẫn còn FAILED.
```

Nếu job được chạy lại, hệ thống nên cập nhật **đúng key của cùng job/check** theo thiết kế tích hợp, để status lỗi cũ của job đó được thay bằng kết quả chạy lại khi thực sự thành công. Đừng công bố một key mới sau mỗi lần retry rồi bỏ lại status FAILED cũ; điều này có thể khiến PR tiếp tục bị chặn dù retry đã thành công. **Không ghi status SUCCESSFUL giả** hoặc sử dụng quyền API rộng hơn cần thiết để vượt merge checks.

Tham khảo [Atlassian KB — Merge check fails when commit build statuses are created via API](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-merge-check-functionality-doesnt-work-for-commit-build-status-updated-through-api/).

### 7.4. Khi commit có `[skip ci]`

Một commit dùng `[skip ci]` hoặc `[ci skip]` có thể không tạo pipeline build status mới như mong đợi. Nếu `main` yêu cầu ít nhất một build thành công cho **commit cuối của PR**, lệnh skip CI có thể khiến check chưa đạt. Không cố lách kiểm thử bằng cách dùng `[skip ci]` ở PR nhạy cảm. Hãy tuân thủ policy để có build status tin cậy hoặc triển khai phương án kiểm tra được tổ chức phê duyệt.

### 7.5. Có cần hai successful builds không?

Chọn ngưỡng **2** chỉ khi pipeline/tích hợp **thực sự công bố hai statuses độc lập có ý nghĩa**, chẳng hạn test và security scan, và nhóm xác minh chúng được cập nhật đúng commit. Nếu chỉ có một pipeline status, ngưỡng hai có thể khiến mọi PR bị kẹt.

Nếu muốn chắc chắn **một test cụ thể** hoặc **một kiểm tra bảo mật cụ thể** thành công, chỉ đếm hai status chưa chắc chứng minh đúng loại check đã chạy. Có thể cần thiết kế CI, custom merge check hoặc kiểm soát bổ sung để kiểm tra đúng tên/trạng thái được yêu cầu.

## 8. Cảnh báo khác với bắt buộc: kiểm tra gói dịch vụ

Bitbucket Cloud cung cấp merge checklist dạng **khuyến nghị** rộng rãi. Với **Premium**, quản trị viên có thể bật tính năng **Prevent a merge with unresolved merge checks** để bắt buộc tất cả checks được cấu hình phải đạt.

| Tình huống | Chỉ có checks khuyến nghị | Có Premium và đã bật enforcement |
| --- | --- | --- |
| PR thiếu 1 approval | Hiển thị cảnh báo, có thể vẫn cho merge theo quyền | Chặn merge cho đến khi đủ approval |
| PR còn 1 task unresolved | Hiển thị cảnh báo | Chặn merge cho đến khi task được resolve |
| Commit cuối có build failed | Hiển thị cảnh báo | Chặn merge cho đến khi check đạt |
| Không có kết quả CI | Có thể hiển thị thiếu build | Chặn merge nếu check build là bắt buộc |
| User được phép push trực tiếp vào `main` | PR check không kiểm soát direct push | **Vẫn** không kiểm soát direct push; cần branch restriction |

**Tính năng Premium không có nghĩa mọi check tự được bật.** Cần cấu hình check, bật enforcement và kiểm thử. Nếu gói hiện tại không hỗ trợ enforcement, một số mục chỉ là cảnh báo — nhóm phải dùng kỷ luật review, giới hạn người merge, rà soát merge và cân nhắc yêu cầu tính năng/gói phù hợp để thực thi kỹ thuật.

### Có thể tự động merge khi build pass?

Bitbucket Cloud có tùy chọn **Allow automatic merge when builds pass** trong các trường hợp hỗ trợ. Khi các điều kiện khác đã đạt, người có quyền có thể chọn merge trong lúc build đang chạy; hệ thống thực hiện khi build thành công, hoặc không merge nếu build thất bại. Đây **không phải** cách bỏ qua approvals/tasks. Với repository cần kiểm soát chặt, phải kiểm tra tính năng này và các điều kiện thực sự được áp dụng trước khi sử dụng.

## 9. Kết hợp branch permissions với merge checks

Nếu không hạn chế direct push, thao tác sau có thể cập nhật `main` mà không dùng nút Merge của PR:

```bash
# Ví dụ minh họa rủi ro, KHÔNG thực hiện trên repository thật
git switch main
git merge feature/example
git push origin main
```

Các lệnh này **không phải hướng dẫn bypass**: mục đích là nhận diện lỗ hổng cấu hình. Nếu user có quyền push thẳng, một commit đã merge local có thể được đẩy lên remote và Bitbucket có thể đánh dấu PR liên quan MERGED, dù checklist PR còn chưa đạt. **Phòng ngừa** bằng branch restrictions giới hạn direct write và yêu cầu thay đổi qua PR cho nhánh nhạy cảm.

### Ví dụ ma trận kiểm soát

| Vai trò | Push trực tiếp `main` | Merge PR vào `main` | Ghi chú |
| --- | --- | --- | --- |
| Developer thông thường | Không | Theo nhóm được phê duyệt, khi checks đạt | Tạo feature branch và PR |
| Reviewer | Không theo mặc định | Chỉ khi có quyền Merge | Approve không tự cấp Merge |
| Maintainer/release owner | Theo chính sách, thường hạn chế tối đa | Có, sau kiểm tra | Quản lý phát hành và sự cố |
| Workspace/repository admin | Có thể có quyền cao hơn | Theo quyền và chính sách | Không mặc nhiên được miễn quy trình bảo mật |
| CI runner/automation | Không theo mặc định | Chỉ theo nhiệm vụ được duyệt | Dùng credential tối thiểu |

Với nhánh `release/*` hoặc `hotfix/*`, có thể cần chính sách khác: người phụ trách release và quy trình khẩn cấp rõ ràng. **Không xóa branch restrictions để xử lý lỗi build thông thường.**

## 10. Kiểm thử cấu hình bằng một ma trận tình huống

Đừng kiểm tra policy chỉ với một PR đã đạt hết điều kiện. Cần tạo các trường hợp **có chủ đích không đạt** trên repository thử nghiệm để kiểm tra cảnh báo hoặc enforcement.

Giả sử cấu hình `main`:

- `Minimum approvals = 2` (không tính approval của author).
- `No unresolved PR tasks`.
- `Minimum successful builds on last commit = 1`, không FAILED hoặc INPROGRESS.
- `Prevent merge with unresolved checks` nếu có Premium và được bật.
- Direct push vào `main` bị giới hạn.

| Kịch bản | Approvals tính vào check | Unresolved tasks | Build statuses của commit cuối | Kết quả |
| --- | ---: | ---: | --- | --- |
| A. PR mới chưa review | 0 | 0 | 1 SUCCESSFUL | Không đạt: thiếu approvals |
| B. Một reviewer approve | 1 | 0 | 1 SUCCESSFUL | Không đạt: thiếu 1 approval |
| C. Author + một reviewer approve | 1 | 0 | 1 SUCCESSFUL | Không đạt: approval của author không tính |
| D. Hai reviewer approve, còn task | 2 | 1 | 1 SUCCESSFUL | Không đạt: unresolved task |
| E. Hai reviewer approve, task đã resolve | 2 | 0 | 1 FAILED | Không đạt: build failed |
| F. Hai reviewer approve, task đã resolve | 2 | 0 | 1 INPROGRESS | Không đạt: build đang chạy |
| G. Hai reviewer approve, task đã resolve | 2 | 0 | Không có build status | Không đạt: thiếu successful build |
| H. Hai reviewer approve, task đã resolve | 2 | 0 | 1 SUCCESSFUL + 1 FAILED | Không đạt: có failed build |
| I. Hai reviewer approve, task đã resolve | 2 | 0 | 1 SUCCESSFUL | **Đạt ba checks** |
| J. Author push commit mới sau khi I đạt | Xem chính sách reset | 0 | Commit mới chưa có status | Chưa đạt build cho commit mới |

Kịch bản I **chỉ chứng minh ba checks này đạt**; PR vẫn có thể bị chặn bởi merge conflict, branch restrictions, điều kiện khác hoặc thiếu quyền người merge. Với gói không enforce, trạng thái “không đạt” có thể hiện **warning** nhưng không chặn thao tác Merge.

### Quy trình test chi tiết

1. Tạo nhánh `feature/TRAIN-301-merge-checks`, push một thay đổi nhỏ, mở PR vào `main`.
2. Đảm bảo build có ít nhất một status hợp lệ trên commit cuối.
3. Khi chưa có approvals, mở Merge checklist và chụp/ghi lại check thiếu approval.
4. Để reviewer A approve; xác minh check vẫn chưa đạt nếu ngưỡng là 2.
5. Tạo task từ một comment; sau khi reviewer B approve, xác minh task còn mở khiến checklist chưa đạt.
6. Xử lý task trên một commit mới, theo dõi build chạy lại và approval reset nếu có cấu hình.
7. Xác nhận task được resolve, approvals đạt và build trên commit mới nhất SUCCESSFUL.
8. Kiểm tra nút Merge hoặc thử thao tác trong môi trường thử theo quyền; ghi nhận có **chặn kỹ thuật** hay chỉ cảnh báo.
9. Không merge vào môi trường production trong bài thực hành; chỉ sử dụng nhánh và repository được phép.
10. Tổng hợp bằng chứng: branch/pattern, số approvals, task count, commit SHA, build statuses, gói/enforcement và kết quả.

## 11. Quy trình vận hành: khi checklist không đạt

### Thiếu approval

- Kiểm tra reviewer đã được yêu cầu review, có quyền truy cập repository và đủ chuyên môn.
- Đọc trạng thái Approve/Changes requested; nhờ người phù hợp review commit/diff mới nhất.
- Không tự tạo tài khoản thứ hai để approve hoặc yêu cầu author approve nhằm đủ chỉ tiêu.
- Nếu policy yêu cầu approvals của **default reviewers**, bảo đảm nhóm reviewer đó được cấu hình và đã approve.
- Khi source branch thay đổi sau review, kiểm tra chính sách reset approvals và mời reviewer xem lại nếu cần.

### Còn unresolved tasks

- Mở danh sách task; xác định task thuộc file/nhận xét nào.
- Author sửa code hoặc giải thích phương án, push commit, chạy test.
- Reviewer/author có quyền xác minh và resolve task.
- Đảm bảo task đã chuyển **Resolved**; trả lời comment bằng chữ không tự thay trạng thái task.
- Nếu task không còn phù hợp, ghi quyết định và người chịu trách nhiệm trước khi đóng.

### Build chưa đạt

- Mở PR → **Builds** và xác định commit cuối.
- Đọc log đúng pipeline/step; phân biệt lỗi test, môi trường, dependency, secret hay timeout.
- Kiểm tra pipeline có trigger trên PR và có thể dùng runner/credential phù hợp.
- Nếu CI bên ngoài: kiểm tra commit SHA, state, key và kết nối API.
- Không sửa check bằng cách đặt ngưỡng 0 hoặc tắt status lỗi để “qua bài”; xử lý gốc rễ và chạy lại.
- Với pipeline chưa có status, kiểm tra việc dùng `[skip ci]` hoặc thiếu quyền/chưa bật Pipelines.

## 12. Các lỗi cấu hình và hiểu nhầm thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Hướng khắc phục |
| --- | --- | --- |
| Không thấy check trên PR | Branch restriction đặt sai tên/pattern hoặc chưa lưu | Kiểm tra đích PR và mục Branch restrictions, xác minh bằng PR mới |
| PR thiếu 2 approvals mà vẫn merge được | Check chỉ khuyến nghị; chưa có hoặc chưa bật Premium enforcement | Kiểm tra gói và **Prevent a merge with unresolved merge checks** |
| Tác giả approve nhưng số đếm không tăng | Approval của author không được tính | Nhờ reviewer độc lập có quyền xem xét |
| Một reviewer bấm Approve hai lần | Mỗi người chỉ là một reviewer hợp lệ | Cần reviewer thứ hai, không tính số click |
| Có đủ approvals nhưng PR vẫn chưa đạt | Còn task, build lỗi, Changes requested hoặc merge check khác | Xem từng mục Merge checklist |
| Có comment chưa trả lời nhưng check task vẫn xanh | Comment thường chưa phải task | Tạo task rõ nếu việc bắt buộc hoàn tất |
| Author nói đã sửa, task vẫn unresolved | Chưa Resolve task | Xác minh diff và resolve theo quy trình |
| Một reviewer yêu cầu sửa nhưng hai người khác approve | `No changes are requested` là check độc lập | Xem và xử lý request changes |
| Build cũ thành công nhưng PR vẫn chặn | Commit cuối source vừa thay đổi | Chạy CI cho commit hiện tại |
| Pipeline có 3 step, check yêu cầu 2 builds không đạt | Step không đồng nghĩa 2 independent build statuses | Kiểm tra `Builds` và cấu hình ngưỡng đúng số status |
| Cùng commit có build FAILED và SUCCESSFUL | Check yêu cầu không có failed statuses | Sửa lỗi/CI integration, cập nhật đúng status key khi rerun |
| CI báo success nhưng Bitbucket không thấy | Chưa publish build status vào đúng commit/repo hoặc thiếu permission | Kiểm tra tích hợp CI/API và SHA |
| CI luôn chạy nhưng PR không nhận status | YAML PR trigger sai, Pipelines chưa bật, sai branch, runner lỗi | Kiểm tra trigger và pipeline logs |
| Có `[skip ci]` khiến build thiếu | Commit cuối không tạo build status theo chính sách | Chạy lại/điều chỉnh workflow đã được phê duyệt |
| Merge checklist xanh nhưng vẫn lỗi merge | Merge conflict, thiếu merge access hoặc restriction khác | Xem thông báo Merge và branch permissions |
| PR đã MERGED dù checklist chưa đạt | Direct push/merge local hoặc check advisory | Bảo vệ direct push vào nhánh đích; kiểm tra audit |
| Reviewer approve xong nhưng author push commit mới, approval biến mất | Premium reset approvals sau source change | Review lại commit/diff mới; kiểm tra cấu hình |
| Muốn buộc đúng người Code owner approve nhưng chỉ cấu hình số approvals | Count approvals không đồng nghĩa bắt buộc owner xác định | Xem default reviewers, custom checks và quy trình bổ sung |
| Chọn minimum builds = 2 khi chỉ có một pipeline status | Ngưỡng vượt quá số build statuses thực tế | Dùng 1 hoặc thiết kế hai kiểm tra độc lập đúng mục đích |

## 13. Thiết kế chính sách cho từng loại nhánh

Một policy hợp lý dựa trên **rủi ro**, không phải đặt số cao nhất ở mọi nơi.

| Nhánh/pattern | Phê duyệt tối thiểu (ví dụ) | Không còn task | Build thành công trên commit cuối (ví dụ) | Bổ sung |
| --- | ---: | --- | ---: | --- |
| `main` | 2 | Bật | 1 | Hạn chế direct push; build và review bắt buộc nếu Premium |
| `develop` | 1 | Bật | 1 | Review nhanh nhưng vẫn chạy test |
| `release/*` | 2 | Bật | 1 | Release owner, smoke test, kế hoạch rollback |
| `hotfix/*` | 1–2 theo mức khẩn cấp | Bật | 1 | Phê duyệt khẩn cấp có ghi nhận, không bỏ kiểm soát bảo mật |
| `feature/*` | Thường không đặt merge checks *vào* feature nếu không có PR tương ứng | Theo workflow | Theo workflow | Check nằm ở **nhánh đích** mà PR muốn merge |

Các số trên là **mẫu để thảo luận**, không phải chuẩn bắt buộc hay gợi ý thay đổi policy production ngay. Nếu nhóm đặt checks ở repository/project, cần xem mọi rule tương ứng với nhánh đích, tránh tạo phạm vi rộng không chủ ý hoặc tưởng một rule áp dụng cho nhánh khác.

### Trường hợp đặc biệt: thay đổi khẩn cấp

Nếu production sự cố nghiêm trọng, quy trình incident có thể quy định quyền phê duyệt khẩn cấp và cách triển khai. Điều này phải được thiết kế, giới hạn quyền, có log và review hậu kiểm **từ trước**. Không tạm vô hiệu hóa toàn bộ merge checks hay nới direct push chỉ để tiết kiệm vài phút, vì rủi ro đối với mã và dữ liệu có thể lớn hơn.

### Branch policy vẫn cần CI/CD an toàn

- Dùng variables/secret manager cho credentials; không đưa token vào `bitbucket-pipelines.yml`, PR comment hoặc build log.
- Runner tự quản lý cần được cập nhật và phân quyền; không cho PR không tin cậy chạy trên runner có quyền production nếu chưa có thiết kế bảo mật.
- Webhook hoặc CI ngoài cần xác minh nguồn và cập nhật build status đúng commit; tránh dùng một tài khoản admin cá nhân làm credential tự động hóa.
- Sau merge, pipeline deploy và phê duyệt môi trường production có thể hoạt động độc lập với merge checks trước merge.

## 14. Bài thực hành tổng hợp

**Bối cảnh:** Nhóm Commerce có repository thử nghiệm `checkout-api-training`, branch `main`. Nhóm thống nhất policy:

- Ít nhất **2 approvals hợp lệ**.
- **0 unresolved PR tasks**.
- Ít nhất **1 successful build status trên commit cuối**, không có failed hoặc in-progress status.
- Trên Premium, bật **Prevent a merge with unresolved merge checks**.
- Không cho developer thông thường push trực tiếp vào `main`.

### Nhiệm vụ

1. Đọc ma trận policy trên và giải thích ý nghĩa từng check; phân biệt chúng với branch permissions.
2. Trong repo thử, mở **Settings → Branch restrictions**, tạo rule cho `main`.
3. Cấu hình nhóm được phép Write/Merge và ba merge checks theo policy.
4. Nếu có Premium, bật enforcement; nếu không, ghi rõ checklist chỉ mang tính khuyến nghị.
5. Kích hoạt/kiểm tra Pipelines hoặc CI ngoài để tạo build status trên PR; dùng một thay đổi nhỏ có thể kiểm thử.
6. Tạo PR `feature/TRAIN-401-merge-check-demo`; xác minh các check thiếu khi mới mở.
7. Reviewer A và B approve; một reviewer tạo task từ comment; xác nhận check task vẫn chưa đạt.
8. Author sửa, reviewer xác nhận và resolve task; chờ build của commit cuối thành công, kiểm tra số approvals sau lần push.
9. Dùng ma trận ở mục 10 để tạo ít nhất ba tình huống không đạt; ghi warning/chặn thực tế.
10. Ghi kết quả và bài học: điều gì xảy ra nếu reviewer không approve, task không resolve, build failed hoặc người có quyền vẫn push trực tiếp?

### Mẫu báo cáo thực hành

```text
Repository: acme-engineering/checkout-api-training
Target branch: main
Branch permissions: direct push restricted
Plan: [Standard/Premium - kiểm tra thực tế]
Enforcement: [advisory/required - kiểm tra thực tế]

Policy:
  min approvals: 2
  unresolved tasks: 0
  min successful builds on latest source commit: 1
  failed/in-progress build statuses: 0

PR thử: #<ID-PR>
Source commit SHA: <SHA>
Reviewer A: <approved/not approved>
Reviewer B: <approved/not approved>
Unresolved task count: <số>
Build statuses: <SUCCESSFUL/FAILED/INPROGRESS>
Merge checklist: <pass/warning/block>
Next action: <ai làm gì và khi nào>
```

**Không nộp token, private key, log chứa secrets, dữ liệu khách hàng hoặc mã nguồn private không được phép.** Nếu chỉ có quyền developer, nhờ người quản trị thiết lập trong môi trường lab thay vì yêu cầu cấp Admin trên repository thật.

### Tiêu chí đạt

| Tiêu chí | Bằng chứng |
| --- | --- |
| Đúng nhánh đích | Rule khớp `main` và PR thực sự nhắm vào `main` |
| Approval | Hiểu author self-approval không được tính; đạt số reviewer thực |
| Tasks | Phân biệt comment và task; resolved count bằng 0 |
| Build | Kiểm tra status ở commit cuối; không có failed/in-progress |
| Enforcement | Phân biệt warning và blocking theo plan, cấu hình và test |
| Branch permissions | Biết direct push có thể bypass PR merge checks |
| CI/CD | Tích hợp status đúng SHA và có log để chẩn đoán |
| Giải quyết lỗi | Không xóa các điều kiện để che giấu build/review chưa đạt |
| Bảo mật | Không tiết lộ credentials và không dùng runner quyền cao vô kiểm soát |

### Câu hỏi tự kiểm tra

1. Tại sao đặt minimum approvals = 2 không được giải quyết bằng cách tác giả tự approve?
2. Reviewer bình luận “cần thêm test” có luôn khiến `No unresolved pull request tasks` thất bại không?
3. Ai và khi nào nên bấm Resolve task?
4. Nếu hai người đã approve nhưng còn một task chưa resolve, kết quả ra sao?
5. Nếu commit cuối có 1 status SUCCESSFUL và 1 FAILED, có đủ điều kiện build không?
6. Vì sao hai step của một pipeline không nhất thiết được tính thành hai successful builds?
7. Build của commit trước có được dùng thay build của commit vừa push không?
8. Điều gì khác nhau giữa merge check khuyến nghị và **Prevent a merge with unresolved merge checks**?
9. Có Premium nhưng chưa bật enforcement thì có thể xem mọi check là bắt buộc không?
10. Tại sao cần branch restrictions cấm direct push vào `main`?
11. Khi source branch thay đổi, approval có thể bị ảnh hưởng thế nào?
12. Nếu CI ngoài đăng status theo key mới ở mỗi lần retry, rủi ro là gì?
13. Vì sao trạng thái PR MERGED không chứng minh production đã deploy?
14. Nếu check xanh nhưng merge vẫn lỗi, nên kiểm tra những lớp quyền/điều kiện nào?

## 15. Tài liệu tham khảo chính thức

- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): các checks về approvals, tasks, build, trạng thái request changes, Premium enforcement và ví dụ cấu hình theo nhánh.
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/): Merge checklist, điều kiện merge, quyền cần có và chiến lược hợp nhất.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): nơi mở Branch restrictions, Default reviewers và cài đặt PR.
- [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/): xem build status trên commit và PR.
- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): comment, task, thao tác tạo/resolve và trách nhiệm reviewer.
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): cấu hình chính sách branch cho nhiều repository thuộc project.
- [Atlassian — Why a pull request is merged despite failing merge checks](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/): nguy cơ direct push vượt quy trình PR và cách dùng branch restrictions.
- [Atlassian — Merge check fails when commit build statuses are created via API](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-merge-check-functionality-doesnt-work-for-commit-build-status-updated-through-api/): nhiều build statuses trên một commit và cách cập nhật key đúng khi retry.
- [Atlassian — Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/): điều kiện kiểm tra tùy chỉnh qua Forge app, phạm vi và enforcement.
- [Atlassian — Allow merge checks to succeed when skip CI build is present](https://support.atlassian.com/bitbucket-cloud/kb/allow-merge-checks-to-succeed-when-skip-ci-build-is-present/): trường hợp commit cuối bỏ qua CI.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): cú pháp pipeline, trigger và cách tổ chức bước kiểm thử.

> **Ghi nhớ:** Đặt **đúng số approval**, **không còn PR task chưa resolve**, và **build statuses trên commit cuối phải đạt**. Muốn những điều kiện đó thực sự chặn thao tác merge trên Bitbucket Cloud, cần **Premium enforcement** được bật phù hợp; đồng thời phải **hạn chế direct push** vào nhánh bảo vệ để không bỏ qua pull request review.
