# Phân biệt branch permissions, branch restrictions và merge checks trong Bitbucket Cloud

> **Chương:** Quy tắc hợp nhất  
> **Module:** `COLLABORATION_BITBUCKET` — tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật.  
> **Phạm vi:** Bitbucket **Cloud**, chủ yếu là việc bảo vệ các nhánh `main`, `develop` và `release/*` khi nhóm cộng tác qua pull request (PR). Các tên workspace, tài khoản và repository dưới đây là ví dụ giả định.

Một đội đã đặt quy tắc “PR vào `main` phải có hai approvals và build xanh”, nhưng một developer vẫn có thể push trực tiếp lên `main`. Ở đội khác, PR có đủ reviewer và CI nhưng người thực hiện không thấy nút **Merge**. Cả hai tình huống đều cho thấy cần phân biệt **ai có quyền ghi/hợp nhất** và **một PR có đủ điều kiện để hợp nhất hay chưa**.

Trong Bitbucket Cloud, ba thuật ngữ thường đi chung:

1. **Branch permissions:** tập quy tắc giới hạn **ai được write/push** và **ai được merge qua PR** vào nhánh hoặc nhóm nhánh.
2. **Branch restrictions:** **vùng cấu hình và đối tượng quy tắc** bao trùm branch permissions cùng các merge settings/merge checks. Trong Bitbucket Cloud, branch permissions không phải một hệ thống phân quyền hoàn toàn tách khỏi branch restrictions.
3. **Merge checks:** các điều kiện về **approval, reviewer, task, build và trạng thái nhánh** được đánh giá trong quá trình merge PR.

Để hiểu chính xác, cần xem thêm **repository/project permissions** cấp quyền nền tảng và **branch restrictions** giới hạn thao tác trên những nhánh nhạy cảm. Bài học tập trung vào ranh giới giữa các cơ chế, thay vì chỉ hướng dẫn bấm từng nút.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả quan hệ giữa **repository permission**, **branch permission**, **branch restriction**, **merge check**, **branching model** và **merge strategy**.
2. Phân biệt quyền **direct write/push** với quyền **merge via pull request** trên một nhánh được bảo vệ.
3. Cấu hình một branch restriction cho tên nhánh chính xác hoặc mẫu nhánh, ở cấp repository hoặc project theo quyền quản trị.
4. Đặt các merge checks về approvals, task, build status, số commit behind và yêu cầu review lại khi source thay đổi.
5. Phân biệt **cảnh báo** merge check với **chặn merge bắt buộc** ở Bitbucket Cloud Premium.
6. Giải thích vì sao **direct push có thể đi vòng PR merge checks** nếu không có branch permission phù hợp.
7. Điều tra quyền thực tế khi có quy tắc chồng lấn ở project, repository hoặc nhiều branch patterns.
8. Thiết kế và kiểm thử chính sách cho `main`, `develop`, `release/*` mà không vô tình khóa quy trình phát hành.

**Yêu cầu thực hành:** Tài khoản có quyền xem repository Bitbucket Cloud. Việc sửa branch restrictions/merge checks cần quyền quản trị phù hợp và, với các tùy chọn nhất định, gói **Premium**. Hãy sử dụng repository **sandbox**, không thay đổi quy tắc bảo vệ nhánh sản xuất để làm bài tập.

## 2. Bức tranh tổng thể: bốn lớp kiểm soát

```text
           Workspace / Project / Repository
                 người dùng, nhóm, token
                           │
                           ▼
       [1] Quyền nền: Read / Write / Admin, v.v.
                           │
             ┌─────────────┴──────────────┐
             ▼                            ▼
      Git push trực tiếp             Merge bằng PR
             │                            │
             ▼                            ▼
   [2] Branch permission            [2] Branch permission
       WRITE access                     MERGE via PR
             │                            │
             ▼                            ▼
     Được push đến nhánh?         Người đó được merge?
             │                            │
             │                            ▼
             │                      [3] Merge checks
             │                    approval/task/build...
             │                            │
             ▼                            ▼
        Ref được cập nhật       [4] Merge strategy được chọn
                                       │
                                       ▼
                              Nhánh đích được cập nhật
```

Sơ đồ là mô hình học tập; quá trình thực tế còn xét quyền tài khoản, token, nhánh tồn tại, tính tương thích Git, trạng thái PR, quy tắc dự án và gói Bitbucket.

**Ba câu hỏi không thể thay thế nhau:**

- “Tài khoản này có quyền **Write** repository không?” → *quyền nền ở repository/project*.
- “Tài khoản này có thể **push thẳng** hoặc **bấm Merge** vào `main` không?” → *branch permissions* áp dụng cho `main`.
- “PR này đã có **đủ approval, không còn task và build đạt** chưa?” → *merge checks*.

Một commit được Git chấp nhận không tự chứng minh PR đã được review. Một PR có tất cả checks xanh cũng không tự cấp quyền merge cho người đang xem.

### 2.1. Bảng phân biệt nhanh

| Thuật ngữ | Câu hỏi chính | Phạm vi áp dụng | Ví dụ |
| --- | --- | --- | --- |
| **Repository/project permissions** | Ai có quyền cơ bản với tài nguyên? | Repository hoặc project, theo user/group | `developers` có `Write` repo |
| **Branch permissions** | Ai được write hoặc merge vào **nhánh này**? | Nhánh cụ thể, branch type hoặc pattern | Chỉ `release-managers` được merge vào `main` |
| **Branch restrictions** | Tập quy tắc nào bảo vệ nhánh và đặt điều kiện merge? | Cấu hình ở repository/project cho branch/pattern | Rule `main` bao gồm write restriction và merge checks |
| **Merge checks** | PR đã đáp ứng điều kiện hợp nhất chưa? | PR theo **destination branch** phù hợp rule | Tối thiểu 2 approvals và 1 build đạt |
| **Merge strategy** | Lịch sử Git sẽ được hợp nhất thế nào? | Tùy chọn khi merge PR | Merge commit, squash hoặc fast-forward |
| **Branching model** | Nhánh được phân loại/đặt tên ra sao? | Project/repository | Feature, release, hotfix, development |

**Lưu ý thuật ngữ:** Tài liệu Atlassian gọi trang hướng dẫn là **Use branch permissions**, còn giao diện quản trị thường đặt phần này tại **Repository settings → Branch restrictions**. Trong một cửa sổ **Add a branch restriction**, bạn có thể cấu hình **Branch permissions** và **Merge checks/Merge settings**. Vì vậy không nên hướng dẫn người học tìm ba trang quản trị độc lập có tên đúng y hệt ba thuật ngữ.

## 3. Quyền nền ở repository/project: cần nhưng chưa đủ

Trước khi xét riêng từng nhánh, một tài khoản phải có quyền thích hợp đối với repository.

| Quyền repository thường gặp | Khả năng điển hình | Giới hạn cần nhớ |
| --- | --- | --- |
| **Read** | Clone/fetch mã của private repo khi được phép; xem PR | Không tự cho phép push hoặc merge |
| **Write** | Push mã, tạo/cập nhật branch và tham gia quy trình thay đổi theo quyền | Có thể bị **branch restrictions** chặn trên nhánh bảo vệ |
| **Admin** | Quản lý nhiều thiết lập repository, bao gồm cấu hình quyền | Vẫn cần hiểu các rule đang áp dụng và hoạt động audit |

Project permissions có thể cấp quyền trên các repository thuộc project; quyền trực tiếp ở repository hoặc quyền qua **user groups** là các đường cấp khác cần xem đồng thời. Có quyền `Write` ở repository **không đồng nghĩa** có quyền `Write` vào nhánh `main` đã bảo vệ.

### 3.1. Ví dụ dễ nhầm

Giả sử:

```text
Workspace: commerce-team
Project: PAYMENTS
Repository: payment-api

Group developers:       Repository Write
Group release-managers: Repository Write
User Mai:               thuộc developers
User Linh:              thuộc release-managers
```

Khi repository chưa có branch restriction, Mai có thể có khả năng push vào `main` theo quyền Write. Khi admin đặt **write access** cho `main` chỉ cho một số cá nhân/nhóm cụ thể, quyền Write ở repository **không vượt qua** giới hạn nhánh đó.

Ngược lại, một người chỉ có Read repository **không thể nhận quyền push hiệu lực** chỉ bằng việc tên của họ xuất hiện trong cấu hình branch restriction. Các lớp quyền phải được xét đồng thời, không xem branch permission là cơ chế cấp Write nền mới.

### 3.2. Credential automation cũng cần được xét

Một Pipeline hoặc Jenkins có thể dùng **repository access token**, token phạm vi project/workspace hoặc SSH key. Quyền hiệu lực phụ thuộc loại credential, scopes và các giới hạn đối với nhánh. Đừng dùng một token có quyền rộng rồi giả định rule dành cho nhóm nhân viên sẽ bảo vệ được mọi đường tự động.

Trong quy trình phát hành, hãy ghi riêng:

- **Con người:** ai được review/merge, ai có quyền write trực tiếp.
- **Automation:** credential nào được push tag hoặc commit vào nhánh đích.
- **Quy trình:** ai được sửa rule, ai phê duyệt thay đổi rule, ai nhận cảnh báo.

Không để private token/SSH private key trong `bitbucket-pipelines.yml` hoặc tài liệu kiểm thử.

## 4. Branch permissions: write access khác merge via pull requests

Trong giao diện **Branch restrictions**, phần **Branch permissions** kiểm soát hai trục chính:

1. **Write access:** ai được **ghi trực tiếp** vào nhánh bằng Git hoặc thao tác khác được tính là write.
2. **Merge access via pull requests:** ai được **thực hiện merge PR** có destination là nhánh đó.

Atlassian ghi rõ việc cấu hình một người có quyền **Write** vào nhánh có thể đồng thời cho người đó quyền merge qua PR. Vì vậy không nên thiết kế chính sách với giả định có thể cho một tài khoản push trực tiếp nhưng tuyệt đối không có quyền merge trong mọi cách cấu hình. Cần xác nhận hiệu lực thực tế khi phân vai trò.

### 4.1. Ví dụ hai nhóm người dùng

| Tình huống trên `main` | Kết quả mong muốn | Phần cần cấu hình |
| --- | --- | --- |
| Mai (developer) push thẳng `main` | **Từ chối** | Branch permission **Write access** |
| Mai push vào `feature/payment-timeout` | **Cho phép** theo quyền repo và rule nhánh feature | Quyền nền + rule áp dụng cho `feature/*` |
| Mai tạo PR `feature/...` → `main` | **Cho phép tạo/review** khi có quyền | PR + quyền đọc/ghi phù hợp |
| Linh (release manager) bấm Merge PR vào `main` | **Cho phép nếu đủ checks** | Branch permission **Merge via PR** + merge checks |
| Mai bấm Merge PR vào `main` | **Từ chối** nếu không thuộc nhóm được merge | Branch permission **Merge via PR** |
| Linh merge PR chưa có CI xanh | **Chặn nếu rule được thực thi** | Merge checks bắt buộc |

**Điểm quan trọng:** `Write` và `Merge via PR` không phải hai nhãn thay cho `Read` và `Write` ở repository. Chúng kiểm soát **thao tác trên một nhánh cụ thể** sau khi quyền cơ bản đã được xác định.

### 4.2. Restrict direct write không giống cấm tạo PR

Chặn developer push thẳng vào `main` **không ngăn họ** tạo branch tính năng hoặc mở PR hợp lệ vào `main`. Đây là mô hình cộng tác phổ biến:

```text
feature/payment-timeout       main
      Developer                  ↑
          │                      │
          ├── push feature       │
          └── tạo PR ──► Review ──► CI ──► Release manager merge
```

Trách nhiệm được chia: developer đóng góp code trên feature branch, reviewer đánh giá, release manager hoặc maintainer có quyền merge vào nhánh được bảo vệ khi các điều kiện đạt.

## 5. Branch restrictions: nơi định nghĩa rule bảo vệ nhánh

**Branch restriction** trong Bitbucket Cloud là một cấu hình được gắn với **tên nhánh, kiểu nhánh hoặc mẫu tên nhánh**. Một rule có thể bao gồm cả:

- Người/nhóm được **write** vào nhánh.
- Người/nhóm được **merge qua PR** vào nhánh.
- Các **merge checks** được chọn cho PR hướng tới nhánh đó.
- Những giới hạn hoạt động như xóa nhánh hoặc rewrite history, tùy khả năng và trường giao diện.

### 5.1. Cấu hình ở repository (thực hành trên sandbox)

Người có quyền **Repository Admin**:

1. Mở Bitbucket Cloud → workspace → đúng repository.
2. Chọn **More actions (…) → Settings**.
3. Trong **Workflow**, chọn **Branch restrictions**.
4. Chọn **Add a branch restriction**.
5. Ở **Branch or pattern / By name or pattern**, nhập `main`.
6. Trong **Branch permissions**, thiết lập nhóm được phép **Write access** và **Merge access via pull requests** phù hợp.
7. Mở nhóm **Merge checks** hoặc tab **Merge settings**, đặt các yêu cầu mà nhóm cần.
8. Chọn **Save**, sau đó đọc lại rule đã lưu.

Tên tab hoặc nhãn nút có thể khác giữa các lần cập nhật giao diện, nhưng cơ sở vẫn là **Repository settings → Branch restrictions**. Đừng dùng tên `Main branch` hoặc `Default branch` trong thiết lập repository như một cách thay thế: đổi nhánh mặc định **không** tự đặt rule bảo vệ.

### 5.2. Branch cụ thể, mẫu nhánh và branch type

| Cách chọn | Ví dụ | Khi hữu ích |
| --- | --- | --- |
| **Tên chính xác** | `main` | Bảo vệ nhánh chính |
| **Mẫu tên** | `release/*` | Áp dụng cho nhánh release theo quy ước đặt tên |
| **Mẫu rộng** | `*` | Có thể áp dụng rất nhiều nhánh; cần chú ý xung đột |
| **Branch type** | Release / Feature / Hotfix | Khi repository/project có **branching model** được thiết lập |

Đối với mẫu, cần kiểm tra cách Bitbucket khớp tên nhánh thực tế và những **namespace** liên quan. Ví dụ `release/*` nhằm bao phủ nhánh thuộc họ release, không có nghĩa tất cả tên nhánh của đội đều tuân theo đúng mẫu đó. Không tự suy ra cú pháp glob của Git hoàn toàn giống cú pháp branch patterns ở Bitbucket.

**Ví dụ dễ sót:** nhóm bảo vệ `release/*`, nhưng một người đặt branch phát hành là `releases/2.1`. Rule có thể không áp dụng như mong đợi. Trước khi đưa rule vào production, tạo danh sách tên nhánh phải được và không được khớp, rồi kiểm tra bằng tài khoản thử nghiệm.

### 5.3. Không chỉ xem mỗi rule `main`

Một repository có thể có đồng thời:

```text
Rule 1: main       → chỉ release-managers được merge
Rule 2: release/*  → chỉ release-managers được merge
Rule 3: *          → giới hạn write theo chính sách chung
```

Vì `*` có thể khớp cả `main`, người quản trị phải xem **tất cả restriction phù hợp với nhánh**, không chỉ rule có tên giống hệt nhánh. Những rule chồng lấn không nên được xem như một danh sách “rule cuối cùng ghi đè rule trước” kiểu CSS.

## 6. Quy tắc chồng lấn ở repository và project

Atlassian giải thích branch restrictions có thể chồng lấn và việc áp dụng phụ thuộc **loại hạn chế, mức độ cụ thể và quyền người dùng/nhóm**. Đặc biệt, khi có rule ở **project** lẫn **repository**, các hạn chế thường được đánh giá theo phía **hạn chế hơn**, không đơn giản là “repository luôn ghi đè project”.

### 6.1. Rule ở project áp dụng cho đâu?

Để cấu hình quy tắc chung cho các repository trong cùng project:

1. Vào đúng **Project**.
2. Mở **More actions (…) → Settings**.
3. Chọn **Branch restrictions** hoặc khu vực tương ứng trong **Workflow**.
4. Thêm rule cho `main`, `develop` hay mẫu tên.
5. Kiểm tra các repository bị ảnh hưởng và khả năng thay đổi theo gói/quyền hiện tại.

**Lợi ích:** Các repository mới hoặc hiện có trong project có thể được quản trị nhất quán hơn, ví dụ tất cả PR vào `main` cần đạt một mức kiểm tra tối thiểu.

**Hạn chế:** Một repo có thể cần workflow khác; không phải lúc nào admin repository cũng có thể giảm yêu cầu đã đặt ở project.

### 6.2. Ví dụ giới hạn ở project không bị nới bởi repo

Giả sử project `PAYMENTS` có merge check:

```text
Project rule: PR vào main cần ít nhất 1 successful build.
```

Repository `payment-worker` không dùng Pipelines, nên repo admin bỏ chọn merge check build trong **Repository settings**. Theo giải thích chính thức của Atlassian, thao tác này **không vô hiệu hóa** điều kiện project: yêu cầu build ở project hạn chế hơn vẫn được xét.

Giải pháp quản trị đúng là **xem lại thiết kế chính sách ở project**, ví dụ đặt rule chung đủ linh hoạt và bổ sung rule chặt ở các repo có CI, hoặc đưa repo ngoại lệ sang cấu trúc quản trị phù hợp khi chính sách cho phép. Không bypass bằng cách push trực tiếp hoặc cấp quyền Admin để tránh checklist.

### 6.3. Khi rule theo tên và pattern cùng khớp

Ví dụ `main` vừa khớp rule `main` vừa khớp `*`. Mức hạn chế hiệu lực không nhất thiết là giao của hai danh sách người dùng theo cách suy luận thủ công; tài liệu **Use branch permissions** nêu cả những trường hợp người/nhóm được phép ở hai rule khác nhau được xử lý khác với quy tắc chung “mức nghiêm nhất”.

**Cách làm đáng tin:** giữ cấu hình đơn giản, lập bảng rõ người/nhóm được phép, kiểm tra **trạng thái thực** với đúng vai trò và đúng loại thao tác; nếu rule chồng lấn phức tạp, đối chiếu tài liệu về **Branch permissions overlap** và điều chỉnh trước khi áp dụng production. Không nên tự tuyên bố một công thức ưu tiên duy nhất cho mọi loại restriction.

## 7. Merge checks: điều kiện cho việc merge PR

Merge checks đánh giá **chất lượng và trạng thái quy trình** của PR trước khi cập nhật **destination branch**. Chúng không xác định liệu developer có quyền Read/Write repository, và cũng **không thay thế branch permission hạn chế direct push**.

### 7.1. Những điều kiện phổ biến

| Merge check | Nó kiểm tra gì? | Khi nào dùng |
| --- | --- | --- |
| **Minimum number of approvals** | PR có đủ số approval theo cấu hình | Yêu cầu code review |
| **Minimum approvals from default reviewers** | Có đủ approval từ các reviewer mặc định | Bắt buộc người phụ trách module tham gia |
| **No changes are requested** | Không còn trạng thái yêu cầu thay đổi từ reviewer | Ngăn merge khi phản hồi chưa được xử lý |
| **No unresolved PR tasks** | Task trong PR đã được giải quyết | Đảm bảo các hành động review được theo dõi |
| **Minimum successful builds on last commit** | Commit mới nhất có đủ build thành công, không còn build failed/in progress theo điều kiện | Liên kết CI với phiên bản code thực sự merge |
| **Maximum commits behind destination** | Source không tụt quá xa nhánh đích | Giảm rủi ro tích hợp thiếu cập nhật |
| **Reset requested changes on source update** | Xử lý lại trạng thái yêu cầu thay đổi khi source đổi | Cho phép vòng review kế tiếp |
| **Reset approvals on source update** | Yêu cầu reviewer approve lại khi source thay đổi | Bảo vệ khỏi việc thêm code sau khi đã approve |
| **Keep approvals when diff unchanged** | Giữ approval nếu cập nhật source không làm thay đổi diff | Tránh review lại vô ích khi hợp lệ |
| **Automatic merge when builds pass** | Cho phép hàng đợi merge khi chỉ còn chờ build và các điều kiện khác đã đạt | Luồng CI có nhiều bước |

Một số tính năng, như **reset approvals** hoặc **enforce merge checks**, phụ thuộc gói **Premium**. Nhãn chi tiết có thể thay đổi theo giao diện/giấy phép. Không đánh dấu “đã bật” nếu trang Settings thực tế không hỗ trợ.

### 7.2. Approval của chính người tạo PR

Tài liệu Atlassian cho biết PR author có thể có thao tác **approve** chính PR của mình, nhưng approval đó **không được tính** vào số approval tối thiểu cần đạt merge check. Vì vậy “tác giả tự approve + một reviewer khác” không nhất thiết đáp ứng rule cần hai approvals.

Tương tự, đặt **hai default reviewers** không có nghĩa cả hai đã approve. Cần kiểm tra số approval thực tế và check riêng đối với default reviewers nếu nhóm muốn yêu cầu nhóm này tham gia.

### 7.3. Merge checks có thể chỉ cảnh báo

Đây là điểm rất dễ hiểu sai:

- Ở gói **không có Premium**, nhiều merge checks ở giao diện chủ yếu là **khuyến nghị/cảnh báo**. Người có quyền merge vẫn có thể thực hiện merge dù checklist còn mục chưa đạt.
- Với **Bitbucket Cloud Premium**, admin có thể chọn **Prevent a merge with unresolved merge checks** để **thực thi chặn merge** khi các điều kiện chưa đạt.
- Một số tùy chọn bổ sung như **reset approvals after source changes** cũng nằm trong nhóm Premium.
- **Branch permissions** kiểm soát quyền write/merge là cơ chế khác với việc bật chế độ **chặn** theo checklist.

Đừng trình bày “tôi đã đặt minimum 2 approvals” như bằng chứng kỹ thuật rằng PR **không thể merge với 1 approval**, nếu chưa xác minh chế độ enforcement của gói và cấu hình thực tế.

### 7.4. Build status không phải chỉ là một dòng log

Merge check CI thường xét **status gắn với commit gần nhất** của PR. Một lần chạy Pipelines thành công trên commit cũ không đảm bảo commit mới được kiểm thử.

Ví dụ PR có:

```text
PR #42: feature/payment-timeout → main
Source HEAD trước: abc111 (2 builds passed)
Source HEAD mới:   def222 (không có build status)
```

Nếu rule yêu cầu ít nhất một build thành công trên commit mới nhất, `abc111` xanh **không thay thế** kiểm tra ở `def222`. Build có thể đến từ Bitbucket Pipelines, tích hợp CI khác hoặc commit status REST API, tùy cấu hình.

Khi có merge queue, automatic merge hoặc CI bên ngoài, kiểm tra các điều kiện thực thi và nguồn status của commit; không coi trạng thái một workflow khác là bằng chứng đã đạt merge check tương ứng.

## 8. Cấu hình merge checks cho một nhánh bảo vệ

Để thiết lập trên repository sandbox:

1. Vào **Repository settings → Workflow → Branch restrictions**.
2. Chọn **Add a branch restriction** cho `main`, hoặc mở rule `main` đã tồn tại.
3. Đặt **Branch permissions** về direct write và merge access cho người/nhóm phù hợp.
4. Trong **Merge checks/Merge settings**, chọn:
   - **Minimum number of approvals:** ví dụ 2.
   - **No unresolved pull request tasks**.
   - **Minimum number of successful builds:** ví dụ 1.
   - **Maximum number of commits behind destination:** ví dụ 0 nếu muốn bắt kịp hoàn toàn.
5. Nếu dùng Premium và nhóm yêu cầu **cưỡng chế**, bật **Prevent a merge with unresolved merge checks** cùng các tùy chọn reset approvals phù hợp.
6. **Save**, tạo PR thử nghiệm và xác minh check hiển thị trên PR.
7. Thử ít nhất một trường hợp **chưa đạt** và một trường hợp **đã đạt** bằng tài khoản và nhánh sandbox.

**Không bật yêu cầu build ở project sản xuất nếu có repository chưa tạo build status.** Nếu không có cách phát hành status thành công, nhóm có thể tự khóa luồng merge. Hãy xác định nguồn CI và cách khôi phục trước.

### 8.1. Ví dụ `bitbucket-pipelines.yml` để minh họa kiểm thử PR

```yaml
# Ví dụ dự án Node.js, chỉ dùng trong repository thực hành.
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Test PR
          script:
            - npm ci
            - npm test
```

`bitbucket-pipelines.yml` mô tả **job tạo tín hiệu CI**; nó không tự đặt quyền branch hay bật merge checks. Admin vẫn phải cấu hình policy trong **Branch restrictions**, và cần xác minh pipeline có chạy cho loại PR đang xét.

Với PR có source từ **fork**, Bitbucket Cloud không tự kích hoạt pull-request Pipelines như PR có source branch trong cùng repository, theo điều kiện trigger sản phẩm. Trong trường hợp đó cần cơ chế test cho fork được tổ chức phê duyệt; không chia sẻ secrets production cho code từ nguồn chưa tin cậy.

## 9. Chặn direct push: lý do merge checks riêng lẻ chưa đủ

Giả sử repo có check yêu cầu **2 approvals** và **build xanh**, nhưng developer vẫn có quyền push trực tiếp vào `main`. Người đó có thể chạy Git:

```bash
# CHỈ VÍ DỤ MINH HỌA ĐƯỜNG THAO TÁC.
# KHÔNG chạy lệnh push tới nhánh production để thử bypass.
git push origin main
```

Nếu quyền và branch restrictions cho phép write, Git server có thể nhận commit mà **không đi qua thao tác merge PR**; lúc đó merge checks dành cho PR không được đánh giá cho lần push đó. Việc Bitbucket sau đó đánh dấu một PR là merged do nội dung đã có trên nhánh **không chứng minh** checks đã được thực thi.

### 9.1. Cấu hình phối hợp để tránh đường vòng

- Giới hạn **Write access** trực tiếp vào `main` cho đúng phạm vi tối thiểu theo yêu cầu vận hành (hoặc không cho nhóm developer push trực tiếp).
- Chỉ định **Merge via pull requests** cho nhóm maintainer/release manager phù hợp.
- Bật **merge checks** kiểm soát approval/task/build, và **enforce** ở Premium khi cần chặn thật.
- Kiểm tra automation token/bot có thể push trực tiếp vào `main` vì những đường này cũng cần kiểm soát riêng.
- Theo dõi log/audit và thay đổi cấu hình rule; bảo vệ quyền Admin để tránh một người tự nới quy tắc.

Không nên trả lời sự cố bằng cách chỉ “tăng số approval lên 3”. Nếu direct push còn mở, tăng merge checks không bảo vệ con đường đó.

### 9.2. Một rule chưa phải toàn bộ chính sách

Có thể cần thêm những lớp ngoài phạm vi bài:

- Restrict xóa nhánh/viết lại lịch sử khi tính năng cung cấp.
- Require signed commits cho thao tác push nếu phù hợp gói/chính sách.
- Kiểm soát repository/project administrators và quyền token.
- Code owners/default reviewers, scan dependency và quy trình release.
- Bảo mật runner/Pipelines và quản lý secrets theo nguyên tắc đặc quyền tối thiểu.

**Chữ ký commit, CI và approvals** giải quyết ba loại rủi ro khác nhau; không thể thay thế branch restrictions hoặc quyền truy cập nền.

## 10. Ma trận chính sách đề xuất cho main, develop và release

Ví dụ repo `payment-api` trong workspace `commerce-team`; nhóm gồm `developers`, `maintainers`, `release-managers`, bot `release-bot`.

| Nhánh đích | Ai write trực tiếp? | Ai merge qua PR? | Merge checks đề xuất | Lý do |
| --- | --- | --- | --- | --- |
| `main` | Chỉ automation/ngoại lệ cần thiết được kiểm soát; developer không được direct push | `release-managers` và người thực sự cần quyền theo quy định | 2 approvals; ≥1 build thành công; không task; không changes requested | Bảo vệ mã sản xuất |
| `develop` | Chỉ người được xác định rõ, ưu tiên PR thay direct push | `maintainers` và nhóm được giao | 1 approval; ≥1 build; không task | Tích hợp tính năng thường xuyên |
| `release/*` | Rất hạn chế, theo kế hoạch hotfix | `release-managers` | 2 approvals; build phù hợp release; kiểm tra behind | Giảm rủi ro sửa nhánh phát hành |
| `feature/*` | Developer được phép theo quyền repo | PR merge sẽ do **nhánh đích** quyết định | Không cần áp checklist như `main` vào tất cả feature nếu không cần | Khuyến khích làm việc trên branch riêng |

**Đây là thiết kế đề xuất, không phải chính sách mặc định của Bitbucket Cloud.** Thực tế cần kiểm tra các giới hạn ở nhánh, nhóm người dùng, CI và gói. Nếu người được cấp direct write đồng thời được cấp merge theo cơ chế của Bitbucket, chính sách phải phản ánh điều đó.

### 10.1. Kịch bản minh họa

```text
Tài khoản: Mai — developer, Write repository
Tài khoản: Linh — maintainer, Write repository và được merge main
PR #42: feature/payment-timeout → main

Policy main:
  Direct write: developer không được
  Merge via PR: release-managers
  Checks: 2 approvals, 1 successful build, zero unresolved tasks
  Enforcement: Premium / prevent unresolved merge checks
```

| Sự kiện | Kết quả kỳ vọng |
| --- | --- |
| Mai push vào `feature/payment-timeout` | Thành công nếu có quyền và không có rule chặn feature |
| Mai push thẳng vào `main` | Bị từ chối do write restriction |
| Mai mở PR vào `main` | Có thể mở và tham gia review theo quyền |
| Mai nhấn Merge PR vào `main` | Không được merge nếu không thuộc nhóm có merge access |
| Linh nhấn Merge khi mới có 1 approval | Bị chặn **nếu enforce Premium đã bật** |
| Linh nhấn Merge khi 2 approvals và build xanh nhưng task còn mở | Bị chặn nếu rule yêu cầu zero unresolved tasks |
| Linh nhấn Merge khi mọi check đã đạt | Có thể merge nếu quyền hợp lệ, không conflict và không có hạn chế khác |

**Phần nào do ai quyết định?** Lỗi push trực tiếp thuộc **branch write permission**; nút Merge biến mất thuộc **merge via PR access**; checklist đỏ thuộc **merge checks**; Git conflict thuộc tính tương thích thay đổi mã, không tự xử lý chỉ bằng policy.

## 11. Nhận diện rule phù hợp theo destination branch

Merge checks được đánh giá theo **destination branch** của PR. Ví dụ:

```text
PR A: feature/add-receipt → develop
PR B: hotfix/null-tax     → release/2.1
PR C: release/2.1        → main
```

- PR A chịu chính sách `develop`.
- PR B chịu chính sách phù hợp `release/*`.
- PR C chịu chính sách `main`.

Khi người dùng **retarget** PR từ `develop` sang `release/2.1`, các checks/merge permissions và đánh giá conflict có thể thay đổi ngay cả khi source branch không có commit mới. Reviewer cần xem lại diff và quy trình phát hành theo nhánh mới.

### 11.1. Tại sao không đưa mọi merge checks vào source branch?

Branch permission có thể giới hạn write trên cả source và destination; nhưng điều kiện “PR phải có hai approvals trước khi merge vào main” gắn với **nhánh sẽ nhận code**. Một feature branch có thể được push nhiều lần mà chưa đạt approval, vì nó đang là nơi developer sửa code theo review. Nếu ép chính sách của `main` lên mọi feature branch, có thể gây cản trở workflow không cần thiết.

### 11.2. Squash/merge commit/fast-forward không phải merge check

**Merge strategy** quyết định hình dạng lịch sử Git sau khi merge:

| Strategy | Hình dạng lịch sử | Điều nó không làm |
| --- | --- | --- |
| **Merge commit** | Giữ commits source và tạo commit merge (theo tình huống) | Không tự cấp quyền hoặc thay approval |
| **Squash** | Gộp thay đổi thành một commit tại destination | Không tự đảm bảo build mới hoặc task đã giải quyết |
| **Fast-forward** | Di chuyển ref không tạo merge commit trong điều kiện phù hợp | Không tự bypass branch restrictions hợp lệ |

Khi chọn strategy ở hộp thoại merge, branch permissions và merge checks vẫn là câu chuyện **quyền và điều kiện**; strategy là câu chuyện **lịch sử Git**. Một team có thể quy định squash mặc định và đồng thời yêu cầu 2 approvals; hai lựa chọn không mâu thuẫn.

## 12. Điều tra lỗi theo từng lớp thay vì gỡ hết rule

| Hiện tượng | Lớp cần xét trước | Kiểm tra | Cách xử lý an toàn |
| --- | --- | --- | --- |
| `git push origin main` bị từ chối | Repo Write + branch **Write access** | Quyền user/group, branch restriction cho `main` và rule chồng lấn | Push feature branch và mở PR; chỉ cấp ngoại lệ có duyệt |
| PR hiện tại không có nút **Merge** cho người này | Branch **Merge via PR** | Rule cho destination, nhóm người dùng và quyền repo | Bổ sung đúng người/nhóm nếu hợp lệ |
| PR có merge checklist cảnh báo nhưng vẫn Merge được | **Enforcement** của merge checks | Gói Cloud và `Prevent a merge with unresolved merge checks` | Bật enforcement Premium nếu bắt buộc |
| Repo admin bỏ chọn build check mà PR vẫn yêu cầu build | **Project-level restriction** | Rule project và repo cùng khớp | Điều chỉnh thiết kế rule ở cấp phù hợp |
| PR có 2 approvals, nhưng check vẫn đỏ | Merge check dành cho **default reviewers** hoặc reset approvals | Phân loại reviewer; số approval được tính | Xin approval đúng người, xem Activity |
| Author tự approve nhưng vẫn thiếu approval | Cách đếm **minimum approvals** | Người nào đã approve | Cần reviewer độc lập theo rule |
| Build xanh cũ nhưng check hiện thiếu build | **Last commit** build status | SHA HEAD source và build statuses | Chạy CI trên commit mới |
| PR source vừa push thì approvals biến mất | Premium **Reset approvals on source change** | Rule và Activity | Yêu cầu reviewer xem lại commit mới |
| Có PR review nhưng developer vẫn push `main` được | **Direct Write access chưa bảo vệ** | Rule `main` và credential đã dùng push | Giới hạn write, kiểm tra bot/automation |
| Restriction cho `release/*` không áp vào `releases/2.1` | **Tên/pattern** không khớp | So tên nhánh thật và pattern | Sửa mẫu theo quy ước đã thống nhất |
| `main` bị chặn bất ngờ dù rule riêng cho phép | Rule `*` hoặc **project** chồng lấn | Tất cả rules khớp destination | Rà precedence, làm rõ và test trên sandbox |
| PR CI từ fork không có build | Trigger **Pipelines** và source là fork | PR source repository và pipeline config | Tạo chiến lược CI phù hợp fork, không bỏ checks |
| PR không Merge được vì conflict | Git history, merge base | Commits, Diff, Git merge | Giải quyết conflict và test, không tự nới quyền |
| User có Write repo nhưng không thấy Settings | Quyền **Admin** thiếu | Repo/project role | Liên hệ admin, không tăng quyền chỉ để test |
| Merge xảy ra dù checks chưa đạt | Có thể **direct push** hoặc enforcement chưa bật | Audit refs, branch rule, trạng thái Premium | Khóa direct push, thực thi checks và điều tra sự kiện |
| Token CI bị lỗi khi đẩy tag | Quyền credential/branch pattern | Scopes, remote, tag protections khi có | Rà quyền tối thiểu, không dùng token Admin toàn workspace |

**Không dùng quyền Admin như cách khắc phục mọi lỗi**. Đầu tiên tìm loại thao tác bị chặn (push trực tiếp hay merge PR), nhánh đích, danh tính thực và rule cụ thể. Quyết định cuối cùng phải được xác nhận bởi chủ sở hữu policy.

## 13. Kiểm thử chính sách bằng ma trận vai trò

Một rule chưa được thử chưa chắc bảo vệ đúng nhánh. Nên dùng sandbox với ba tài khoản/vai trò:

- `developer-test`: Write repository, không có quyền merge `main`.
- `maintainer-test`: thuộc nhóm được merge `main`.
- `automation-test`: credential CI riêng, quyền được cấp đúng tác vụ.

### 13.1. Bước chuẩn bị

1. Tạo repository **private sandbox** riêng, có `main` và `feature/policy-test`.
2. Ghi lại quyền nền của các tài khoản và user groups.
3. Đặt branch restriction cho `main` (write/merge) và merge checks theo ví dụ phần 10.
4. Xác minh có **ít nhất một admin khác** có thể cứu cấu hình nếu owner tự khóa quyền.
5. Thiết lập pipeline kiểm thử đơn giản nếu kiểm tra điều kiện build; không dùng secret production.
6. Lập bảng kết quả mong đợi trước khi chạy, bảo đảm không có ai thao tác trên repo thật.

### 13.2. Ma trận test

| ID | Vai trò | Hành động | Mong đợi | Bằng chứng |
| --- | --- | --- | --- | --- |
| T1 | Developer | Push vào `feature/policy-test` | Pass nếu không bị rule feature chặn | Branch commit SHA |
| T2 | Developer | Thử push vào `main` **của sandbox** | Denied | Thông báo Git / ref không đổi |
| T3 | Developer | Tạo PR feature → main | Pass | PR ID |
| T4 | Developer | Thử Merge PR | Không có quyền nếu không thuộc merge group | Trạng thái nút Merge |
| T5 | Maintainer | Merge PR với 0 approvals | **Bị chặn nếu Premium enforce bật**; nếu không thì có thể chỉ cảnh báo | Checklist + UI |
| T6 | Maintainer | Merge PR khi đủ approvals nhưng CI fail | Bị chặn khi check được enforce | Build status/merge checklist |
| T7 | Maintainer | Merge PR đủ approvals, CI xanh, không còn task | Hợp lệ nếu không conflict và không thiếu quyền | PR Merged |
| T8 | Admin | Thử quy tắc `main` + pattern `*` chồng lấn | Đúng bảng quyền đã phê duyệt | Kết quả phân quyền theo tài khoản |
| T9 | Admin | Tạo PR vào `release/training` | Áp rule `release/*` phù hợp | Merge checklist tương ứng |

**Thận trọng:** T2 chỉ nên thực hiện trên sandbox, bằng một commit thử nghiệm vô hại và dưới quyền được cấp phép. Không làm “thử bypass” trên nhánh production. Nếu sandbox không cho phép kiểm thử write denial bằng push, có thể chỉ kiểm tra UI rule và đánh dấu xác minh hành vi còn **PENDING**, không khẳng định Pass.

### 13.3. Ví dụ lệnh kiểm tra Git an toàn

```bash
# Chỉ chạy trong repository SANDBOX được phép.
git status
git remote -v
git fetch origin

# Tạo branch tính năng ở local nếu chưa có.
git switch -c feature/policy-test origin/main

# Sau khi sửa nội dung thử nghiệm, commit và push lên feature.
git add README.md
git commit -m "docs: exercise branch protections"
git push -u origin feature/policy-test

# Đối chiếu branch và SHA tại remote.
git ls-remote --heads origin main feature/policy-test
```

Ví dụ giả định có `README.md` và bạn đã sửa đúng tệp này. Các lệnh trên **không** push trực tiếp vào `main`. Muốn kiểm thử hạn chế direct push trên sandbox, phải được owner chấp thuận và ghi rõ hành động có thể bị từ chối.

`git push --dry-run` có thể giúp xem lệnh dự định, nhưng **không phải bằng chứng đủ chắc** rằng server sẽ thực thi toàn bộ branch permission trong một lần push thật. Kiểm tra thực tế theo quyền và quy trình sandbox mới đáng tin.

## 14. Tình huống thực tế: nhánh main tưởng đã được bảo vệ

Nhóm Payment có repository `payment-api`. Admin đã đặt:

```text
Repository:
  developers: Write
  release-managers: Write

Branch restriction for main:
  Merge checks:
    Minimum approvals: 2
    Minimum successful builds on last commit: 1
    No unresolved PR tasks
```

Nhóm chưa cấu hình **Write access** của `main` và đang dùng gói không có **enforcement Premium**.

### 14.1. Dấu hiệu rủi ro

Một developer có thể push trực tiếp `main` nếu không có restriction khác chặn đường đó. Ngoài ra, khi PR thiếu một approval, UI có thể hiển thị **warning** nhưng không chặn một người đủ quyền merge. Do đó câu “chúng tôi đã đặt ba merge checks” **không tương đương** “mọi thay đổi vào main đều được kiểm soát kỹ thuật”.

### 14.2. Kế hoạch khắc phục

1. Rà đúng **người/nhóm và credential** có quyền Write repository.
2. Thiết lập **branch permissions** giới hạn direct write vào `main`; ưu tiên PR cho developer.
3. Chỉ định nhóm được **merge via PR**, lưu ý người được cấp write vào branch có thể có quyền merge tương ứng.
4. Chuyển sang **Premium và bật enforcement** nếu tổ chức cần merge checks chặn thực sự.
5. Kết nối Pipelines hoặc CI phù hợp để tạo status cho commit mới nhất.
6. Kiểm tra rule `*`, `main` và chính sách project có chồng lấn không.
7. Thực hiện T1–T7 trên sandbox với đúng quyền; ghi kết quả và người phê duyệt.
8. Rà lại khi có thành viên rời nhóm, token được luân chuyển hoặc cần tạo nhánh release mới.

### 14.3. Kết luận

Một cấu hình đầy đủ phải trả lời riêng:

- **Ai được push vào main?** → branch **Write access**.
- **Ai được bấm Merge PR vào main?** → branch **Merge via pull requests**.
- **PR phải thỏa điều kiện nào?** → **merge checks**.
- **Những checks đó chỉ cảnh báo hay bắt buộc?** → **enforcement và gói Premium**.
- **Ai có quyền sửa hoặc vô hiệu hóa policy?** → quản trị repository/project và quyền tổ chức.

**Bảo vệ nhánh cần phối hợp quyền, điều kiện và kiểm chứng**, không chỉ bật một checkbox.

## 15. Bài tập và câu hỏi tự đánh giá

### Bài A — Phân loại cơ chế

Cho các yêu cầu sau:

| Yêu cầu | Bạn sẽ cấu hình ở đâu? |
| --- | --- |
| Dev được clone repo nhưng không được push | Repository Read/Write permissions |
| Dev được push feature, không push main | Branch restrictions → Branch permissions / Write access |
| Chỉ release manager được merge PR vào main | Branch permissions → Merge access via pull requests |
| PR vào main phải có 2 approvals | Merge checks |
| PR phải có 1 build xanh tại HEAD mới nhất | Merge checks + CI/Pipelines cung cấp build status |
| Tạo tên nhánh release theo mẫu | Branching model / quy ước đặt tên |
| PR merge theo squash | Merge strategy, không phải branch permission |
| Không cho direct push đi vòng PR checks | Branch Write restriction kết hợp PR workflow |

**Yêu cầu:** Giải thích tại sao không thể chỉ dùng một cơ chế để đáp ứng toàn bộ các dòng.

### Bài B — Tìm sai lầm trong cấu hình

Một admin nói: “Tôi đã yêu cầu 2 approvals ở `main`, nên developer không thể đưa commit trực tiếp vào `main`”.

Trả lời:

1. Vì sao phát biểu có thể sai dù merge checks đã lưu?
2. Cần thêm **branch permission** nào?
3. Premium thay đổi ý nghĩa của merge checks ra sao?
4. Cần kiểm thử với loại tài khoản/credential nào?
5. Nếu có rule project buộc 1 build xanh, việc tắt check ở repo có đủ bỏ yêu cầu không?

### Bài C — Xây dựng chính sách cho hai loại nhánh

Thiết kế một bảng quyền với:

- `main`: nhánh production, chỉ người release có quyền merge, 2 approvals, build xanh.
- `develop`: nhánh tích hợp, maintainer được merge, 1 approval, build xanh.
- `feature/*`: developer được làm việc tự do theo quyền repo, không được bypass chính sách main.

Tạo ma trận: **nhánh, nhóm được write, nhóm được merge, merge checks, enforce/warn, bằng chứng test**. Ghi những điều kiện cần Premium và điều kiện phụ thuộc vào CI.

### Câu hỏi tự đánh giá

1. Vì sao **branch permissions** và **branch restrictions** không nên coi là hai hệ thống hoàn toàn độc lập trong Bitbucket Cloud?
2. `Write` repository có bảo đảm được push thẳng `main` khi branch restriction áp dụng không?
3. Nhóm nào có quyền **merge via PR** và nhóm nào có quyền **write trực tiếp** có cần giống nhau không?
4. Một rule `*` có thể ảnh hưởng rule `main` như thế nào?
5. Điều gì xảy ra khi project yêu cầu ít nhất một successful build nhưng repository bỏ chọn check này?
6. Sự khác nhau giữa **merge check warning** và **enforced merge check** là gì?
7. Vì sao một người có quyền push thẳng `main` có thể đi vòng điều kiện PR?
8. Nếu PR có 2 approvals, liệu tự động đạt check yêu cầu approvals từ default reviewers không?
9. Khi push thêm commit, vì sao build xanh trước đó có thể không đủ?
10. Khi PR retarget từ `develop` sang `main`, cần đọc lại policy của nhánh nào?
11. Merge strategy `squash` có làm cho PR không cần approvals nữa không?
12. Vì sao cần kiểm tra quyền token/runner ngoài quyền nhóm người dùng?
13. Nếu không thấy nút Merge, bạn kiểm tra branch permission hay Pipelines trước?
14. Vì sao không nên kiểm thử việc cố push vào nhánh production?
15. Một kết quả PR Merged có đủ chứng minh branch restrictions và merge checks đã được thực thi đúng không?

**Tiêu chí đạt:** Người học phân biệt được quyền nền, branch write/merge permissions và PR merge checks; thiết kế được chính sách theo destination; hiểu giới hạn của warning so với enforce; chỉ ra được rủi ro direct push và lập phép thử an toàn.

## 16. Tài liệu tham khảo chính thức

Tài liệu sau dành cho **Bitbucket Cloud**, không nhầm với giao diện và khái niệm “Branch permissions” của Bitbucket Data Center:

- [Use branch permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Configure a project's branch restrictions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Cannot override project level merge check at repository level — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/cannot-override-project-level-merge-check-at-repository-level/)
- [Merge a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Merge button is not visible on Bitbucket Cloud pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/merge-button-is-not-visible-on-bitbucket-cloud-pull-request/)
- [Why a pull request is merged despite failing the merge checks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/)
- [Set up and use custom merge checks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/)
- [Configure project permissions for users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [Grant repository access to users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Git push — Git documentation](https://git-scm.com/docs/git-push)
- [Git merge — Git documentation](https://git-scm.com/docs/git-merge)

**Ghi nhớ:** **Branch restriction** là nơi đặt quy tắc; **branch permissions** quyết định **ai được ghi/merge** vào nhánh; **merge checks** quyết định **PR đã đủ điều kiện hay chưa**. Merge checks thiếu enforcement có thể chỉ cảnh báo, còn direct push không bị hạn chế có thể bỏ qua toàn bộ quy trình PR. Muốn bảo vệ mã nguồn theo nhóm, hãy thiết kế **cả quyền, điều kiện, CI và kiểm chứng** trước khi áp dụng vào nhánh phát hành.
