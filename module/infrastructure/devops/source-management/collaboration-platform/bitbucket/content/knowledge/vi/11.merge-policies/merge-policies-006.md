# Phân biệt kiểm tra khuyến nghị và kiểm tra bắt buộc theo gói Cloud

Khi một lập trình viên nhấn **Merge** trên pull request (PR), Bitbucket Cloud có thể hiển thị cảnh báo rằng PR **chưa đủ hai lượt phê duyệt**, **còn task chưa xử lý** hoặc **build cuối chưa thành công**. Nhưng **cảnh báo không luôn đồng nghĩa hệ thống ngăn được việc merge**. Đây là khác biệt thiết yếu giữa **recommended merge checks (kiểm tra khuyến nghị)** và **required/enforced merge checks (kiểm tra bắt buộc)**.

Bài học thuộc chương **Quy tắc hợp nhất** của mô-đun **COLLABORATION_BITBUCKET**. Người học sẽ vận dụng kiểm tra merge trong cộng tác qua workspace, repository Git, phân quyền, branch, pull request, code review, Bitbucket Pipelines, webhook, runner và quy trình bảo mật phát hành theo nhóm.

> **Kết luận cần nhớ trước tiên:** Trên **Bitbucket Cloud Free/Standard**, các merge checks tích hợp có thể **khuyến nghị và cảnh báo**; người có quyền merge vẫn có thể tiếp tục merge khi điều kiện chưa đạt. Trên **Bitbucket Cloud Premium**, quản trị viên có thể **bật “Prevent a merge with unresolved merge checks”** để chặn thao tác merge PR khi còn check chưa đạt. **Chỉ nâng cấp lên Premium không tự làm mọi check trở thành bắt buộc**.

## 1. Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Phân biệt **merge check**, **merge checklist**, **branch permission/restriction**, **build status** và **quyền merge**.
2. So sánh chính xác cơ chế **khuyến nghị** và **bắt buộc** trên các gói Bitbucket Cloud.
3. Nhận biết các kiểm tra sẵn có: số approval, default reviewers, Changes requested, task, build cuối và số commit đi sau nhánh đích.
4. Cấu hình điều kiện cho **branch hoặc branch pattern** tại repository, nhận biết phạm vi project/workspace của **custom merge checks**.
5. Kiểm tra điều kiện thực thi bằng PR thử, không merge sai vào `main` hoặc bỏ qua chính sách.
6. Bảo vệ nhánh đích trước cách **merge tại Git local rồi push trực tiếp**, vốn có thể đi vòng qua merge checks của PR.
7. Kết nối CI/CD, Pipelines, runner, webhook và việc reset approval để đánh giá chính xác mã sẽ được merge.

## 2. Thuật ngữ: điều gì xảy ra trước khi merge?

| Khái niệm | Giải thích | Ví dụ |
| --- | --- | --- |
| **Pull request** | Đề xuất đưa thay đổi từ source branch vào destination branch | `feature/PAY-247-discount → main` |
| **Merge check** | Điều kiện về review, task, build, trạng thái nhánh... được kiểm tra trước merge | Cần ít nhất hai approval |
| **Merge checklist** | Danh sách kết quả của các check hiển thị trên PR hoặc hộp thoại merge | “1 of 2 approvals” |
| **Recommended check** | Check không đạt tạo thông báo/cảnh báo, **không tự chặn** người có quyền merge | “Build chưa đạt” nhưng nút Merge vẫn dùng được |
| **Enforced / required check** | Check được hệ thống thực thi; khi chưa đạt, thao tác merge PR **bị chặn** | Không thể merge cho tới khi CI đạt |
| **Branch restriction** | Giới hạn ai có thể push, xóa hoặc merge vào branch/pattern | Chỉ release maintainer được merge vào `main` |
| **Build status** | Kết quả một build gắn với commit do Pipelines/CI khác gửi về | Success, failed, in progress |
| **Reviewer approval** | Người review đã chấp thuận mã | Reviewer Lan chọn Approve |
| **Custom merge check** | Kiểm tra tự tạo bằng ứng dụng Forge, khác với check tích hợp sẵn | Yêu cầu ticket đã được phê duyệt |

**Điểm phân biệt quan trọng:** Nút **Merge** thuộc luồng **pull request**; trong khi `git push` có thể đưa commit lên branch đích theo quyền Git. Merge check chỉ trong luồng PR **không tự bảo vệ** được mọi cách cập nhật refs. Vì thế, **branch restriction** và **merge check** phải được cấu hình phối hợp.

### Ba lớp kiểm soát

~~~mermaid
flowchart TD
    A["Tác giả push feature branch"] --> B["Tạo pull request vào main"]
    B --> C["Lớp 1: quyền/branch restrictions"]
    C --> D["Lớp 2: merge checks - reviewer, task, build"]
    D --> E{"Đã bật enforce trong Premium?"}
    E -->|"Không"| F["Hiển thị cảnh báo khi check chưa đạt"]
    E -->|"Có"| G["Chặn merge PR khi check chưa đạt"]
    F --> H["Người có quyền có thể quyết định merge"]
    G --> I["Chỉ xét merge khi checks đạt"]
    H --> J["Luồng triển khai theo chính sách"]
    I --> J
~~~

Trong sơ đồ, lớp quyền có thể **chặn người không được phép merge** ở mọi gói. Điều kiện CI/review là một lớp khác; **không được hiểu rằng việc đặt check ở Free/Standard có hiệu lực bắt buộc chỉ vì branch bị hạn chế quyền ghi**.

## 3. So sánh theo gói Bitbucket Cloud

Theo tài liệu Atlassian về **Suggest or require checks before a merge**, mọi gói Cloud đều có thể **thiết lập các kiểm tra khuyến nghị**. Khả năng **bắt buộc giải quyết check trước khi merge PR** là tính năng **Premium**.

| Hành vi / tính năng | Cloud Free | Cloud Standard | Cloud Premium |
| --- | --- | --- | --- |
| Tạo branch và pull request | Có | Có | Có |
| Cấu hình các merge checks tích hợp để **cảnh báo** | Có | Có | Có |
| Khi check tích hợp chưa đạt, mặc định luôn bị chặn merge? | **Không** | **Không** | **Không, trừ khi bật enforcement** |
| Bật **Prevent a merge with unresolved merge checks** | Không | Không | **Có** |
| Tự reset approval khi source branch thay đổi | Không thuộc tập Premium-only | Không thuộc tập Premium-only | **Có tùy chọn Premium** |
| Giữ approval khi diff thực tế không đổi | Không thuộc tập Premium-only | Không thuộc tập Premium-only | **Có, phối hợp với reset approvals** |
| Cấu hình branch permissions để hạn chế người push/merge | Có theo khả năng quản trị của Cloud | Có | Có |
| Tích hợp CI/build status vào PR | Có theo tích hợp và giới hạn dịch vụ | Có | Có |
| **Required** custom merge checks bằng Forge | Không | Không | **Có** |
| Custom merge checks ở cấp **project/workspace** | Không | Không | **Có** |

**Điều kiện kép để “bắt buộc” đối với built-in merge checks:**

1. Workspace/repository dùng **Premium**.
2. Check liên quan được cấu hình, và lựa chọn **Prevent a merge with unresolved merge checks** được **bật trên quy tắc áp dụng**.

Chỉ thỏa mãn điều kiện (1) **không đủ**. Trong Premium, người quản trị vẫn có thể cố ý chọn **recommended** để nhóm xem cảnh báo nhưng không bị chặn. Cần quan sát trạng thái cấu hình thực tế, không suy đoán từ tên gói hay màu biểu tượng.

### Ví dụ đơn giản

Giả sử PR `feature/PAY-247-discount → main` có:

~~~text
Số approval yêu cầu: 2
Số approval hợp lệ: 1
Task chưa xử lý: 1
Số build thành công của commit cuối: 0
Người định merge: có quyền Merge vào main
~~~

- **Free/Standard, chỉ recommended:** checklist cảnh báo cả ba điều kiện; người được cấp quyền merge **vẫn có thể merge** qua PR.
- **Premium, chưa bật Prevent a merge...:** kết quả tương tự ở khía cạnh enforcement của check.
- **Premium, đã bật Prevent a merge...:** PR **bị chặn merge** khi bất kỳ check bắt buộc nào chưa đạt; người dùng thấy các mục cần khắc phục.
- **Dù ở gói nào**, nếu branch restriction không cho tài khoản đó merge vào `main`, người đó không được merge **vì quyền**, không phải vì check approval/build.

## 4. Danh mục built-in merge checks và ý nghĩa

Các tên dưới đây bám theo tài liệu **Suggest or require checks before a merge** của Atlassian. Khi giao diện Cloud thay đổi, tên hoặc vị trí có thể được điều chỉnh; hãy đối chiếu thông tin ngay tại trang **Branch restrictions / Merge checks**.

| Kiểm tra / tùy chọn | Điều mà Bitbucket đánh giá | Lỗi diễn giải phổ biến |
| --- | --- | --- |
| **Minimum number of approvals** | PR có đủ số phê duyệt yêu cầu | Tính cả tự approval của tác giả |
| **Minimum number of approvals from default reviewers** | Có đủ phê duyệt từ nhóm default reviewers đã cấu hình | Cho rằng mọi approval của reviewer ngẫu nhiên đều đáp ứng |
| **No changes are requested** | Không còn reviewer có trạng thái **Changes requested** | Nhầm bình luận thường với trạng thái Request changes |
| **No unresolved pull request tasks** | Không còn task review chưa được đánh dấu resolved | Cho rằng trả lời comment là task tự đóng |
| **Minimum number of successful builds for the last commit with no failed builds and no in progress builds** | Commit gần nhất đáp ứng số build thành công và không có build lỗi/đang chạy theo cấu hình | Dùng trạng thái build của commit cũ hoặc một nhánh khác |
| **Maximum number of commits behind destination branch** | Source không đi sau nhánh đích vượt giới hạn | Cho rằng check này tự rebase/merge nhánh giúp tác giả |
| **Reset requested changes when the source branch is modified** | Có thể tự reset trạng thái **Changes requested** khi source thay đổi | Nghĩa rằng lỗi đã được sửa đúng chỉ nhờ push |
| **Allow automatic merge when builds pass** | Cho phép lên lịch merge khi các check khác đạt và đang chờ build, tùy cấu hình | Tưởng rằng công cụ sẽ bỏ qua build fail hoặc check chưa đạt |

**Chú ý:** Không phải mỗi hàng đều là một điều kiện “đếm điểm đạt/không đạt”; ví dụ **Reset requested changes...** là tùy chọn **điều chỉnh trạng thái review**. Trong khi đó, **Allow automatic merge when builds pass** điều phối thời điểm merge khi các điều kiện phù hợp. Không nên gộp tất cả thành “8 chốt chặn độc lập”.

### 4.1. Quy tắc đếm approvals

Theo Atlassian, **tác giả PR có thể bấm Approve chính PR của mình**, nhưng approval đó **không được tính** vào điều kiện **Minimum number of approvals**. Ví dụ yêu cầu hai approvals:

~~~text
Tác giả Minh: Approved chính PR      -> không được tính
Reviewer Lan: Approved              -> tính 1
Reviewer Huy: Chưa review           -> chưa tính
=> Check minimum approvals chưa đạt
~~~

Nếu đã có hai approvals từ người phù hợp nhưng một reviewer khác đang **Changes requested**, check **No changes are requested** có thể vẫn chưa đạt. Một check đạt **không làm các check khác tự đạt**.

### 4.2. Default reviewers và Code owners

**Minimum number of approvals from default reviewers** là một điều kiện riêng với số approvals tổng. Nếu tổ chức cần người phụ trách security, kiến trúc hoặc module có quyền duyệt, hãy thiết kế danh sách reviewer phù hợp, kiểm tra cơ chế default reviewer/code owner và tránh chỉ dựa vào tổng số approve.

Ví dụ PR có **3 approval tổng cộng** nhưng **0 approval từ default reviewers**. Với quy tắc “cần một approval từ default reviewers”, PR vẫn chưa đạt. Khả năng người reviewer có hợp lệ hay không cần kiểm tra lại theo cách Atlassian áp dụng cho repository đó.

### 4.3. Build phải thuộc commit cuối

Build A thành công trên commit `abc123`, sau đó source branch có commit `def456` sửa API. Check yêu cầu build thành công trên **last commit** phải được đánh giá với `def456`; không coi kết quả của `abc123` là bằng chứng mới.

Build có thể đến từ **Bitbucket Pipelines**, hệ thống CI tích hợp hoặc commit status REST API. Hãy đảm bảo webhook/CI gửi trạng thái lên đúng **repository và SHA**, không chỉ gửi một thông báo chung vào Slack.

## 5. Những tùy chọn Premium cần phân biệt

### 5.1. Prevent a merge with unresolved merge checks

Đây là công tắc **enforcement** quan trọng nhất cho các check tích hợp:

- **Tắt:** checklist có thể báo chưa đạt, nhưng người có quyền vẫn có thể merge qua PR.
- **Bật trong Premium:** Bitbucket không cho thực hiện merge qua PR khi những điều kiện kiểm tra liên quan còn chưa đạt; cần xử lý checklist trước.
- **Không có trong Free/Standard:** phải xem các check là **cảnh báo**, kết hợp quy trình con người và branch permissions cho những điều thực sự có thể giới hạn.

**Không nhầm tùy chọn này với** “Minimum number of approvals”. Chọn 2 approvals chỉ xác định **ngưỡng**; chọn **Prevent a merge...** mới xác định **hành vi chặn** khi ngưỡng chưa đạt trong Premium.

### 5.2. Reset approvals when the source branch is modified

Premium cung cấp tùy chọn **Reset approvals when the source branch is modified**: khi source branch thay đổi, các approvals trước đó bị reset và reviewer phải duyệt lại. Điều này bảo vệ khỏi việc tác giả đẩy commit khác sau khi được approve rồi merge mã mà reviewer chưa đọc.

Tùy chọn liên quan **Keep approvals if there is no change to the diff in the pull request** cho phép giữ approvals khi lịch sử thay đổi nhưng **effective diff** không đổi, ví dụ một empty commit hoặc một trường hợp rebase không làm đổi nội dung PR.

| Sự kiện | Không bật reset approvals | Bật reset approvals Premium |
| --- | --- | --- |
| Reviewer approve, không có commit mới | Approval vẫn hiển thị | Approval vẫn hiển thị |
| Push commit làm diff đổi | Có thể giữ approval, tùy các thiết lập khác | Approval được reset, cần review lại |
| Rebase không làm diff đổi | Có thể giữ approval | Nếu bật thêm **Keep approvals...**, có thể giữ approval |
| Reviewer chọn Request changes | Là trạng thái khác approval | Xem riêng **Reset requested changes...** |

Đừng đồng nhất **reset approvals** với **reset requested changes**. Tự reset trạng thái yêu cầu sửa chỉ khiến cảnh báo đổi trạng thái, **không chứng minh lỗi thực sự đã được sửa**.

### 5.3. Các kiểm tra tùy chỉnh bằng Forge

Bitbucket Cloud còn hỗ trợ **custom merge checks** do ứng dụng **Atlassian Forge** cung cấp. Đây **không phải** built-in approvals/builds; muốn sử dụng cần app triển khai check và quyền quản trị phù hợp.

- Ở cấp **repository**, có thể thêm custom check phù hợp; trên Premium có lựa chọn **required** để bắt buộc check phải thành công.
- **Project-level** và **workspace-level** custom merge checks là khả năng **Premium**; người quản trị cấp tương ứng thiết lập theo chính sách.
- Custom check ở cấp workspace/project có thể **kế thừa** xuống tài nguyên con. Một required check ở cấp workspace không thể bị repository tùy ý vô hiệu hóa; kiểm tra ở nhiều cấp có thể hoạt động bổ sung.
- Check được đánh dấu **not required** vẫn chạy và báo kết quả nhưng **không ngăn merge** chỉ vì nó thất bại.
- App có thể định nghĩa **pre-merge**, **on-merge** hoặc cả hai; required on-merge check không đạt có thể khiến merge thất bại sau khi người dùng kích hoạt hành động.

**Không nhầm hai cơ chế enforcement:** công tắc **Prevent a merge with unresolved merge checks** liên quan đến các built-in checks; thuộc tính **required** của Forge custom check được cấu hình theo chính custom check. Cả hai đều cần kiểm tra thực tế và gói phù hợp.

## 6. Branch restrictions không phải merge checks

**Branch restrictions/permissions** xác định **ai được phép làm gì đối với branch**, còn merge checks xác định **điều kiện chất lượng/quy trình trước merge PR**.

| Cơ chế | Câu hỏi mà cơ chế trả lời | Ví dụ |
| --- | --- | --- |
| Quyền repository | Người dùng có thể đọc/ghi/quản trị kho mã không? | Nhân viên mới chỉ có Read |
| Branch **Write access** | Ai được phép push trực tiếp vào `main`? | Chỉ một nhóm duy trì được ghi |
| Branch **Merge access via pull requests** | Ai được phép merge PR vào `main`? | Chỉ maintainers/release team |
| **Merge check approvals** | Đã có đủ reviewer approve chưa? | Cần 2 approvals |
| **Merge check builds** | Build commit cuối đã đạt chưa? | 1 successful build, không có failed build |
| **Enforcement Premium** | Check chưa đạt có chặn merge PR hay chỉ cảnh báo? | Bật **Prevent a merge...** |

Khi hạn chế **Merge access via pull requests**, người không thuộc nhóm được phép merge sẽ bị chặn **dù checklist hoàn toàn xanh**. Ngược lại, người có quyền merge có thể vượt qua **recommended checks** trên gói không có enforcement. Hai lớp kiểm soát có mục đích khác nhau.

### 6.1. Vì sao cần giới hạn push trực tiếp vào main?

Atlassian ghi nhận tình huống **PR được đánh dấu Merged dù enforced merge checks chưa đạt**: một người thực hiện **merge hai nhánh tại local**, sau đó **push merge commit trực tiếp** lên destination branch. Vì thay đổi đã có trên nhánh đích, Bitbucket có thể nhận diện PR đã merge mà không cần qua hành động Merge của giao diện.

~~~text
Luồng PR mong muốn:
feature -> PR -> kiểm tra approvals/build/tasks -> Merge vào main

Luồng có nguy cơ đi vòng nếu quyền Write quá rộng:
feature + main -> merge ở máy local -> push main -> Bitbucket ghi nhận PR đã merge
                            (không đi qua kiểm tra Merge của PR)
~~~

**Biện pháp:** cấu hình **branch restriction hạn chế direct push vào nhánh được bảo vệ**, đồng thời giới hạn người có quyền merge qua PR. Cần rà soát cả access token, service account, bot và CI có quyền Write; không giữ một credential ghi thẳng vào `main` chỉ vì “để tiện release”.

**Không coi merge checks là một policy áp dụng tự động cho mọi lệnh Git.** Kể cả khi dùng Premium, phải kiểm tra đường ghi trực tiếp vào branch. Hướng dẫn này không yêu cầu người học thử bypass vào repository thật; phần kiểm thử được thực hiện an toàn trên repository đào tạo.

### 6.2. Mẫu cấu hình phòng thủ nhiều lớp

~~~mermaid
flowchart TD
    U["Developer có Write trên feature"] --> P["Tạo PR vào main"]
    P --> A["2 approvals hợp lệ"]
    P --> T["0 unresolved tasks và 0 changes requested"]
    P --> CI["Build/test commit cuối thành công"]
    A --> G["Merge checklist"]
    T --> G
    CI --> G
    G --> E["Enforce Premium"]
    E --> M["Maintainer được phép Merge PR"]
    D["Push trực tiếp vào main"] --> R["Branch Write restriction"]
    R -->|"Không được phép"| X["Từ chối push"]
~~~

Đây là **mô hình kiến trúc**, không phải quy tắc nói rằng mọi gói đều bắt buộc các check như trên. Nếu không có Premium, các điều kiện review/build trong sơ đồ là **khuyến nghị**, cần kèm quy trình trách nhiệm và biện pháp truy cập phù hợp.

## 7. Cấu hình built-in checks trong repository Bitbucket Cloud

### 7.1. Chuẩn bị

Giả sử repository đào tạo có:

~~~text
Workspace ID : training-commerce
Repository   : checkout-api
Branch đích  : main
Source       : feature/PAY-247-discount
Nhóm merge   : release-maintainers
Điều kiện    : 2 approvals, 0 task còn mở, 1 build cuối thành công
Gói          : Thử nghiệm trên Free/Standard và Premium
~~~

Để cấu hình, cần quyền **repository administration** phù hợp; thay đổi policy production còn cần phê duyệt của nhóm. Xác định trước ai sẽ được phép **push trực tiếp** và ai được phép **merge qua PR**.

### 7.2. Các bước theo giao diện Cloud

1. Mở đúng **workspace → repository**.
2. Trên thanh bên, chọn **More actions (…) → Settings**.
3. Trong nhóm **Workflow**, chọn **Branch restrictions**.
4. Chọn **Add a branch restriction**.
5. Tại **Branch or pattern**, nhập `main`. Kiểm tra quy tắc áp dụng đúng nhánh; với pattern như `release/*`, cần đối chiếu quy tắc wildcard thực tế.
6. Trong phần **Branch permissions**, giới hạn **Write access** vào `main` và **Merge access via pull requests** theo nhóm được phê duyệt.
7. Mở **Add merge checks** hoặc **Merge settings**, tùy giao diện.
8. Chọn **Minimum number of approvals = 2**.
9. Chọn **No unresolved pull request tasks**; thêm **No changes are requested** nếu quy trình yêu cầu.
10. Chọn **Minimum number of successful builds for the last commit = 1**, với điều kiện không có build thất bại/đang chạy theo lựa chọn được cung cấp.
11. **Nếu đang ở Premium** và mục tiêu là **bắt buộc**, bật **Prevent a merge with unresolved merge checks**.
12. Chọn **Save**, mở lại rule để **đọc lại từng thiết lập**; xác nhận không tạo trùng hoặc xung đột với rule khác.

Nếu dùng **Free/Standard**, bước 11 không có: các mục approvals/tasks/build ở bước 8–10 là **khuyến nghị**. Không thông báo cho nhóm rằng server chắc chắn chặn merge khi chỉ mới lưu các ngưỡng check.

**Lưu ý đường dẫn UI:** trang Atlassian đôi lúc hiển thị **Add merge checks**, đôi lúc **Merge settings tab** cho cùng khu vực cấu hình. Luôn xác minh tiêu đề rule và target branch sau khi Save.

### 7.3. Quyền merge và quyền ghi trực tiếp

Để có tính bảo vệ thực tế:

- **Write access vào main**: nên giới hạn tối đa; không cho tất cả developers push trực tiếp nếu muốn buộc làm qua PR.
- **Merge access via pull requests**: cấp cho maintainers hoặc nhóm được phê duyệt.
- **Repository Write** của developer: vẫn có thể dùng để push vào nhánh feature nếu branch restrictions cho phép.
- **Quyền quản trị và service accounts**: kiểm kê riêng, vì tài khoản tự động có thể được cấp quyền rộng vượt ý định.

**Đừng thử `git push --force` vào main để kiểm tra chính sách.** Dùng một branch thử và tài khoản kiểm thử; với rule production, xác nhận bằng quản trị và bài test được phê duyệt.

## 8. Cách kiểm chứng: warning khác blocked như thế nào?

Cấu hình là một chuyện; xác thực **hành vi trên PR thử** mới cho biết điều kiện có thật sự được enforce hay không.

### 8.1. Chuẩn bị PR thử nghiệm không đụng mã production

1. Trong **repository đào tạo riêng**, tạo một branch `feature/test-merge-check` từ `main`.
2. Tạo commit tài liệu nhỏ, ví dụ cập nhật README thử nghiệm.
3. Push lên Bitbucket và tạo PR vào `main`.
4. Giữ PR chưa có approvals, hoặc cố ý để lại **một task chưa resolved**.
5. Mở trang PR và quan sát **Merge checklist** bằng tài khoản có **quyền merge hợp lệ**.

Ví dụ lệnh tạo branch và commit cục bộ trong **repo đào tạo**:

~~~bash
git status --short --branch
git fetch origin
git switch -c feature/test-merge-check origin/main

# Tạo hoặc sửa một file tài liệu trong repo đào tạo, sau đó:
git add README.md
git diff --cached
git commit -m "docs: verify merge policy behavior"
git push -u origin feature/test-merge-check
~~~

Lệnh này là **mẫu**, không chạy được nếu README.md không tồn tại hoặc không có thay đổi; hãy tạo một thay đổi thực tế an toàn trong repository thử. Không đổi branch trên môi trường có công việc chưa commit nếu không xử lý trước.

### 8.2. Kỳ vọng theo từng cấu hình

| Cấu hình của PR thử | Số approvals | CI cuối | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| Free/Standard, recommended | 0/2 | Chưa có build | Có warning, người có quyền vẫn có thể merge |
| Premium nhưng enforcement **tắt** | 0/2 | Chưa có build | Có warning, chưa bị chặn bởi built-in checks |
| Premium và enforcement **bật** | 0/2 | Chưa có build | Merge PR **bị chặn** |
| Premium enforced | 2/2 | Build fail | Merge PR **bị chặn** do build |
| Premium enforced | 2/2 | Build thành công, task còn mở | Merge PR **bị chặn** do task |
| Premium enforced | 2/2 | Build thành công, không task/Changes requested | Check có thể đạt; vẫn phải có quyền và không conflict |
| Bất kỳ gói, người dùng bị branch restriction chặn merge | Checks đều xanh | Build thành công | Không merge được do **quyền**, không phải check |

**Không thực hiện merge thật** chỉ để chứng minh Free/Standard cho phép merge sai. Dùng giao diện/checklist của repository đào tạo, kiểm tra trạng thái nút/hộp thoại và dừng trước bước xác nhận Merge; nếu tổ chức cần thử end-to-end, phải có branch test riêng, commit có thể hoàn tác và người chịu trách nhiệm rõ ràng.

### 8.3. Cách ghi bằng chứng kiểm chứng

~~~text
Repository thử:
Gói Cloud được xác nhận:
Target branch/pattern:
Branch restrictions Write/Merge:
Minimum approvals:
No changes requested:
No unresolved tasks:
Minimum successful builds for last commit:
Prevent a merge with unresolved merge checks: ON/OFF/không khả dụng
Người kiểm tra có quyền merge?: Có/Không
Trạng thái PR và SHA commit cuối:
Checklist thực tế:
Nút Merge: cảnh báo hay bị chặn?
Kết luận: recommended / enforced / bị chặn do quyền
~~~

Bằng chứng cần ghi **gói thực tế và trạng thái công tắc**, không chỉ ghi “có merge checks”. Không lưu token, mật khẩu, thông tin nhạy cảm hoặc toàn bộ mã private trong báo cáo.

## 9. Kết nối Bitbucket Pipelines, CI bên ngoài và runner

### 9.1. Check build dựa vào status, không tự chạy test

Một merge check “**Minimum number of successful builds**” **không tự tạo job kiểm thử**. Nó chỉ đọc kết quả build/commit status đã được hệ thống CI cung cấp cho Bitbucket.

Nguồn build status có thể là:

- **Bitbucket Pipelines** chạy test trên Cloud.
- **Jenkins/Bamboo** hoặc CI bên ngoài gửi trạng thái build vào Bitbucket.
- Một tích hợp sử dụng **commit status REST API** với quyền cần thiết.

Nếu không có build status của **commit cuối**, check “ít nhất 1 successful build” sẽ không đạt. Tương tự, một build status đã fail cần được xử lý theo quy tắc hiện hành; không dùng kết quả success của SHA cũ để biện minh rằng PR đã xanh.

### 9.2. Ví dụ Pipelines cho PR

Giả sử repo Node.js có `package-lock.json` và script `npm test`:

~~~yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Validate pull request
          script:
            - npm ci
            - npm test
~~~

Khi PR được cập nhật và trigger phù hợp, Pipelines chạy, đính build status vào commit theo cơ chế Bitbucket. Với merge check yêu cầu **1 successful build on last commit**, hãy xác minh:

1. Pipelines đã **được bật** và file cấu hình hợp lệ.
2. PR hiện tại kích hoạt đúng pipeline, không chỉ chạy pipeline trên nhánh khác.
3. Build status gắn với **commit mới nhất** mà Bitbucket đang kiểm tra.
4. Không còn build **failed** hoặc **in progress** bị check coi là chưa đạt.
5. Runner tự lưu trữ (nếu dùng) đang online, phù hợp nhãn và có đủ quyền/mạng truy cập dependencies.

**Runner không quyết định quyền merge.** Runner chỉ thực thi job; **merge checks** đánh giá kết quả build được trả về. Nếu CI bị lỗi mạng, rule enforced Premium có thể khiến PR không merge được, vì vậy cần quy trình sửa CI hoặc ngoại lệ có phê duyệt — không nên tắt toàn bộ policy để giảm tắc nghẽn tạm thời.

### 9.3. Build status bị giả mạo hoặc gắn sai SHA

Khi tích hợp CI bên ngoài:

- Chỉ cấp credential có quyền cập nhật build status cho hệ thống CI đáng tin cậy.
- Xác minh URL webhook, repository ID, branch và **commit SHA**.
- Tránh để người không tin cậy tự gửi trạng thái “SUCCESS” cho commit tùy ý.
- Đặt tên build status/CI key rõ ràng để reviewer biết test nào đã chạy.
- Nếu thay đổi yêu cầu deploy production, kiểm tra thêm quyền deployment và approvals riêng, không xem build xanh là giấy phép triển khai.

## 10. Review, draft PR và thay đổi source branch

### 10.1. Draft không phải shortcut để merge

**Draft PR** dùng khi code chưa sẵn sàng để được xem xét merge. Chuyển draft thành **Ready for review** không tạo approval, không khắc phục task và không làm CI tự chuyển sang success. Khi PR Ready, các merge checks liên quan mới cần được đáp ứng trước thao tác merge theo hành vi gói và rule.

### 10.2. Request changes và task

Reviewer có thể chọn **Request changes**, mở **task** hoặc gửi comment thông thường. Chỉ comment “Please fix” **không đồng nghĩa** tạo review status Changes requested. Check **No changes are requested** nhìn vào trạng thái reviewer, còn **No unresolved pull request tasks** nhìn vào danh sách task. Có thể bật **cả hai** để tránh bỏ sót yêu cầu chính thức.

### 10.3. Khi source branch nhận commit mới

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant B as Bitbucket Cloud
    participant CI as CI / Pipelines
    participant R as Reviewer
    D->>B: Push commit mới vào feature
    B->>CI: Kích hoạt pipeline theo cấu hình
    B-->>R: Diff thay đổi
    CI-->>B: Build status của SHA mới
    B->>B: Đánh giá merge checks và reset approvals theo cấu hình
    R->>B: Review lại/Approve khi mã đạt
    B-->>D: Checklist mới
~~~

**Kiểm tra cần làm:** sau khi PR nhận commit mới, xem cả **approval hiện hành**, **Changes requested**, **task** và **build của last commit**. Không chỉ nhìn một biểu tượng xanh trên danh sách PR mà bỏ qua panel checks.

## 11. Custom merge checks theo workspace/project/repository

Khi check tích hợp không đủ cho chính sách doanh nghiệp, có thể xây một **Forge custom merge check**. Ví dụ:

- Yêu cầu ticket phát hành có trạng thái **Approved for Release**.
- Chặn thay đổi file nhạy cảm nếu thiếu xác nhận từ security owner.
- Xác minh hợp đồng API tương thích hoặc báo cáo kiểm thử bảo mật riêng.
- Kiểm tra version/manifest phải đồng bộ với artifact phát hành.

**Quy trình cấp cao:**

1. Xây dựng và cài đặt **Forge app** cung cấp custom merge check theo tài liệu Atlassian.
2. Vào **Custom merge checks** trong khu vực Workflow của tài nguyên phù hợp.
3. Chọn check do app cung cấp, gắn với **target branch/pattern**.
4. Kiểm tra cấp cấu hình: **repository** hoặc trên Premium là **project/workspace**.
5. Nếu cần chặn merge và workspace dùng Premium, bật **required** cho check.
6. Thử một PR không đạt và một PR đạt trong repository đào tạo.

### Phạm vi kế thừa và tác động vận hành

| Cấp | Phạm vi tác động | Lưu ý |
| --- | --- | --- |
| Repository | Các PR đích của repository phù hợp branch rule | Có thể chọn check do Forge app cung cấp |
| Project (Premium) | Các PR của nhiều repository trong project | Quản trị project theo phân quyền |
| Workspace (Premium) | Các PR của nhiều project/repository trong workspace | Tác động rất rộng, cần change management |

Một check **required** ở workspace có thể được kế thừa và không thể bị vô hiệu hóa ở cấp thấp hơn. Một check **not required** vẫn thực thi và báo kết quả nhưng **không tự chặn merge**. Khi cùng một check được bật ở nhiều cấp, có thể tạo các lần đánh giá độc lập; nên tránh cấu hình trùng không có chủ đích.

Với **pre-merge** check, hệ thống đánh giá dựa trên sự kiện thay đổi PR; với **on-merge** check, hệ thống có thể chạy kiểm tra khi người dùng thực hiện Merge. Không thiết kế CI theo giả định mọi custom check đều có thời điểm thực thi giống nhau.

## 12. Quy trình phân quyền và thay đổi chính sách an toàn

Trên môi trường production, bật enforcement có thể khiến nhiều PR chưa đủ review/build bị dừng. Cần lập kế hoạch triển khai:

1. **Khảo sát:** thống kê repository/branch đích, số PR mở, tình trạng CI, độ trễ build và quyền admin/service account.
2. **Thiết kế:** chọn số approvals, default reviewers, task, Changes requested, build cuối, giới hạn behind theo rủi ro thực tế.
3. **Kiểm thử:** dùng repository đào tạo hoặc nhánh thử; xác nhận warning và blocked khác nhau đúng như dự kiến.
4. **Cấu hình quyền:** giới hạn direct push và quyền Merge via pull requests; rà soát bot và token.
5. **Cấu hình check:** chọn built-in checks; Premium bật enforcement nếu mục tiêu là chặn.
6. **Truyền thông:** ghi ai phê duyệt, ngoại lệ có thể xảy ra, chủ sở hữu CI và cách xử lý build lỗi.
7. **Đưa vào dùng:** theo dõi tỷ lệ PR bị block, thời gian review, build flaky, nhu cầu hỗ trợ.
8. **Rà soát:** sau một chu kỳ phát hành, điều chỉnh ngưỡng mà không hạ thấp tiêu chuẩn bảo mật thiếu căn cứ.

### Mẫu chính sách tham khảo

~~~text
Tên policy: Protected-main
Gói yêu cầu để enforce: Bitbucket Cloud Premium
Target: main
Direct push: hạn chế theo branch restriction
Merge via PR: nhóm release-maintainers
Minimum approvals: 2 (không tính author self-approval)
Default reviewer approvals: >= 1 (nếu cần theo cấu trúc nhóm)
No changes requested: ON
No unresolved PR tasks: ON
Successful builds on last commit: >= 1, không failed/in progress
Maximum commits behind destination: theo ngưỡng đã phê duyệt
Reset approvals on source modification: ON (Premium)
Keep approvals if no diff changes: theo rủi ro và policy
Prevent a merge with unresolved merge checks: ON (Premium)
Exceptions: qua quy trình phê duyệt chính thức và audit
~~~

**Đây là chính sách mẫu, không phải cấu hình bắt buộc cho mọi repository.** Một dự án tài liệu đơn giản có thể cần số build khác; mã xử lý tiền hoặc hạ tầng quan trọng có thể cần thêm approvals, security scan và change approval.

## 13. Tình huống thực hành: cùng check, hai kết quả khác nhau

**Bối cảnh:** nhóm `team-commerce` vận hành repo private `checkout-api`. PR `feature/PAY-247-discount → main` có:

~~~text
Đã cấu hình:
  Minimum approvals = 2
  No changes requested = true
  No unresolved PR tasks = true
  Successful builds on last commit >= 1

Thực trạng:
  Lan: Approved
  Huy: Changes requested
  Task còn mở: 1
  Build trên last commit: failed
  Người thao tác: thành viên có quyền Merge qua PR
~~~

### 13.1. Trường hợp A: Cloud Standard

Admin đã lưu merge checks nhưng không có Premium enforcement. PR hiển thị **cảnh báo** về approval, Changes requested, task và build. Vì người thao tác có quyền merge, các check tích hợp **không tự chặn thao tác Merge**.

**Đánh giá:** trạng thái kỹ thuật **không an toàn để merge**. Nếu nhóm muốn chặn bằng server theo các điều kiện này, cần tính năng Premium enforcement hoặc giải pháp khác được hỗ trợ; **không được tuyên bố Standard đã ngăn mọi merge vi phạm chỉ vì có checklist**.

### 13.2. Trường hợp B: Cloud Premium, enforce tắt

Dù workspace là Premium, nếu **Prevent a merge with unresolved merge checks** chưa được bật trên rule thích hợp, check chưa đạt vẫn là **cảnh báo**, tương tự tình huống A xét theo các built-in checks.

**Bài học:** kiểm chứng **trạng thái cấu hình**, không suy đoán từ nhãn gói.

### 13.3. Trường hợp C: Cloud Premium, enforce bật

Admin bật enforcement cho `main`; PR phải xử lý:

1. Tác giả sửa lỗi mà Huy yêu cầu và push commit mới.
2. CI chạy lại trên commit mới, build phải **thành công** theo ngưỡng.
3. Task được giải quyết có kiểm chứng.
4. Reviewer kiểm tra diff, Huy bỏ Changes requested hoặc approve khi đã đạt.
5. Đủ hai approvals hợp lệ theo check và chính sách reset approvals.
6. Người có quyền merge xem checklist cuối, sau đó mới tiến hành Merge.

Nếu PR vẫn bị chặn sau khi các mục hiển thị đã xanh, tiếp tục kiểm tra **branch permissions, rule khác có hiệu lực, conflict, custom required checks, trạng thái draft và quyền user**. Không nên xóa rule tùy tiện để “làm cho nút Merge xuất hiện”.

### 13.4. Trường hợp D: người dùng vẫn có quyền push trực tiếp vào main

Kể cả khi Premium enforced, việc ai đó dùng local Git merge rồi push lên `main` có thể làm Bitbucket **ghi nhận PR đã merge mà không đi qua luồng Merge của PR**. Do đó phải hạn chế **Write access vào main** và quản trị credential CI/service account.

## 14. Bảng chẩn đoán lỗi cấu hình

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| PR thiếu approval nhưng vẫn merge được | Free/Standard hoặc Premium chưa bật enforcement | Kiểm tra plan và **Prevent a merge...** trên rule áp dụng |
| Premium có check nhưng vẫn chỉ thấy warning | Rule hiện hành chưa bật Prevent a merge..., hoặc check không áp dụng branch | Mở lại **Branch restrictions** và đọc cấu hình |
| Không thấy công tắc Prevent a merge... | Không dùng Premium, thiếu quyền hoặc giao diện khác | Xác minh gói/quyền, tham khảo tài liệu Cloud |
| PR đủ approvals nhưng không merge được | Changes requested, task, build, behind limit, custom check hoặc branch permission | Xem từng mục của merge checklist và branch restriction |
| Tác giả tự Approve nhưng check 2 approvals chưa đạt | Self-approval không tính cho minimum approvals | Nhờ reviewer đủ điều kiện review |
| Build trên nhánh feature xanh nhưng check vẫn đỏ | Commit status không khớp SHA PR cuối, failed/in-progress build khác hoặc tích hợp CI sai | Mở **Commits/Builds** của PR, kiểm tra last commit và job status |
| Không có build status | Pipelines chưa bật, trigger không khớp, runner offline hoặc CI không báo kết quả | Sửa CI/config; không tự chọn success giả |
| Approval tự biến mất sau push | Premium reset approvals đang bật | Yêu cầu review lại trên diff mới |
| Task đã trả lời nhưng vẫn unresolved | Comment không tự resolve task | Reviewer/tác giả xử lý task theo workflow |
| Check yêu cầu không còn Changes requested nhưng bot nghĩ đã đạt | Bot đọc event cũ, reviewer status chưa cập nhật hoặc API cache | Truy vấn PR trạng thái hiện tại, xem review status |
| Custom check hiện warning nhưng không chặn | Check để **not required** hoặc không dùng Premium | Kiểm tra cấp cấu hình, thuộc tính required và Forge app |
| Workspace policy không thấy trên repo | Custom check branch selector không khớp, quyền hoặc inheritance cần xem lại | Kiểm tra workspace/project/repository scopes |
| PR bị đánh dấu merged dù check đỏ | Có thể đã merge tại local rồi push trực tiếp vào destination | Xem commit graph/audit và hạn chế Write access main |
| User không merge được dù check toàn xanh | Không có Merge via pull requests, branch restriction chặn | Kiểm tra quyền thay vì tắt check |
| PR Draft không merge được | Draft chưa ở trạng thái Ready | Mark as ready sau khi sẵn sàng rồi đánh giá checks |
| Nhiều PR bị block vì test flaky | CI bất ổn hoặc yêu cầu check chưa phù hợp | Sửa flakiness/runner, điều chỉnh policy có phê duyệt |

## 15. Câu hỏi tự kiểm tra

1. Cloud Standard đã cấu hình “Minimum number of approvals = 2”. Khi PR chỉ có một approval, người có quyền merge có **luôn bị chặn** không?
2. Cloud Premium có check nhưng không bật **Prevent a merge with unresolved merge checks**. PR fail build có được chặn do check tích hợp không?
3. “Require 2 approvals” và “chỉ maintainer được merge” khác nhau thế nào?
4. Vì sao cần hạn chế **direct push** vào nhánh `main` khi đã có Premium enforced?
5. Approval của tác giả PR có được tính vào minimum approvals Cloud không?
6. Nếu source branch push commit mới, việc reset approvals là tự động trong mọi gói không?
7. Nếu Pipelines chạy trên commit cũ nhưng commit cuối chưa có build status, check **successful builds on last commit** có đạt không?
8. Custom Forge check đánh dấu **not required** bị fail có tự chặn merge không?
9. Trên Premium, required custom check ở workspace có thể được repository con tự ý tắt không?
10. Tại sao **No changes are requested** khác với **No unresolved pull request tasks**?

### Đáp án tham khảo

1. **Không.** Trên Standard built-in merge check cảnh báo, không tự chặn người có quyền merge.
2. **Không**, nếu enforcement của rule chưa bật; Premium không tự biến check thành bắt buộc.
3. Check approvals là **điều kiện review**; branch Merge permission xác định **ai có quyền thao tác**.
4. Vì có thể merge local rồi push trực tiếp lên destination, khiến PR được đánh dấu merged mà không qua Merge PR checks.
5. **Không** tính self-approval của tác giả vào ngưỡng minimum approvals.
6. **Không.** Reset approvals on source branch modification là tùy chọn Premium cần bật theo chính sách.
7. **Không.** Check đánh giá build thành công của **commit cuối**, không dùng success từ SHA cũ.
8. **Không**; not required vẫn chạy nhưng không chặn merge chỉ vì thất bại.
9. **Không**; required check kế thừa từ workspace không thể bị cấp repository tùy tiện vô hiệu hóa.
10. Một check đánh giá **reviewer status**, check còn lại đánh giá **task chưa resolved**; comment/task/status là các loại dữ liệu khác nhau.

## 16. Checklist áp dụng trên Bitbucket Cloud

**Kiểm tra chính sách và gói**

- [ ] Xác định gói **Free, Standard hay Premium** thực tế của workspace.
- [ ] Đọc **Branch restrictions** áp dụng cho đúng branch hoặc pattern.
- [ ] Phân biệt **recommended warning** với **Premium enforced blocking**.
- [ ] Nếu cần bắt buộc, kiểm tra **Prevent a merge with unresolved merge checks = ON**.
- [ ] Rà soát check khác có tính kế thừa hoặc custom required checks.

**Kiểm tra quyền và bảo mật**

- [ ] Giới hạn **direct Write/push** vào nhánh đích quan trọng.
- [ ] Quy định rõ người/nhóm được **Merge via pull requests**.
- [ ] Kiểm kê quyền service account, bot, token và Jenkins/Bamboo/runner.
- [ ] Không coi merge checks là thay thế cho kiểm soát branch, secret hoặc triển khai production.

**Kiểm tra chất lượng PR**

- [ ] Approvals đúng ngưỡng và đúng nhóm default reviewers nếu cần.
- [ ] Không còn **Changes requested** và blocking tasks chưa resolved.
- [ ] Build status của **commit cuối** đầy đủ và thành công theo check.
- [ ] Source không đi sau destination vượt giới hạn.
- [ ] Không còn Draft/conflict hoặc các rào cản merge khác.
- [ ] Sau commit mới, xem lại reset approvals và trạng thái CI.

**Kiểm chứng thực tế**

- [ ] Dùng PR thử trong repository đào tạo để quan sát warning/blocked.
- [ ] Không merge thử trên nhánh production hoặc cố tình bypass policy.
- [ ] Lưu biên bản với tên rule, gói, quyền, checklist và kết quả kiểm tra (không chứa secret).

## 17. Tổng kết và tài liệu tham khảo

**Khuyến nghị** và **bắt buộc** là hai chế độ thực thi khác nhau của merge checks:

- **Free/Standard:** các built-in merge checks cung cấp tín hiệu/cảnh báo cho reviewer và người merge; **không tự bảo đảm mọi điều kiện đều được thực thi**.
- **Premium:** có thể **enforce** khi bật đúng lựa chọn; còn có các tùy chọn reset approvals và cấu hình **required custom Forge checks** theo phạm vi.
- **Không có công tắc thay thế cho phân quyền nhánh:** nếu còn direct push vào `main`, người có quyền có thể đi vòng luồng Merge của PR.
- **CI và code review phải đánh giá commit cuối**; build xanh của commit cũ, một approval của tác giả hay task chưa xử lý đều không nên được coi là điều kiện đã đạt.
- **Chỉ xác nhận trạng thái policy sau khi kiểm thử:** xem gói, target rule, công tắc enforce, Merge checklist và quyền thực tế.

Tài liệu chính thức để đối chiếu:

1. [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — bảng các built-in checks, phân biệt warning và Premium enforce, cách cấu hình.
2. [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/) — giới hạn người push và merge theo branch/pattern.
3. [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/) — quyền, kiểm tra và cấu hình trên cấp project.
4. [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) — tìm Branch restrictions và merge strategies.
5. [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/) — Merge checklist và giới hạn hành động merge.
6. [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/) — build status theo commit và Premium requirements.
7. [Atlassian — Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/) — Forge, required/not required, cấp workspace/project/repository.
8. [Atlassian — Why a PR can merge despite failing enforced merge checks](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/) — lưu ý bypass bằng local merge và direct push, cập nhật **21/04/2026**.
9. [Atlassian — Differences administering Bitbucket Data Center and Cloud](https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/) — sự khác biệt khi chuyển nền tảng.
10. [Atlassian — Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/) — thiết lập và kích hoạt kiểm thử CI.

*Lưu ý thời điểm:* Nội dung được đối chiếu với tài liệu Atlassian trong **tháng 12/2026**. Chính sách sản phẩm, quyền cấu hình, tên menu và khả năng của từng gói có thể thay đổi; khi áp dụng production, cần xác minh trực tiếp trên workspace/repository và hướng dẫn Atlassian hiện hành.
