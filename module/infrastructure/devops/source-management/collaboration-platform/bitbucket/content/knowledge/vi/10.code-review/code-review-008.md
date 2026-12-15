# Phân biệt gợi ý người rà soát và điều kiện bắt buộc để hợp nhất

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, pull request (PR) là nơi nhóm thảo luận, rà soát và tích hợp thay đổi mã nguồn. Khi một PR được tạo, Bitbucket có thể **tự động thêm reviewer** dựa trên cấu hình Default reviewers hoặc tệp CODEOWNERS. Tuy nhiên, việc một người xuất hiện trong danh sách reviewer không có nghĩa người đó bắt buộc phải phê duyệt; việc một reviewer đã nhấn Approve cũng không tự động có nghĩa PR đủ điều kiện merge.

Bài học thuộc chương **Rà soát mã** trong module cộng tác Bitbucket. Sau khi học, bạn có thể:

- Phân biệt **Default reviewers**, **Code owners**, người được chỉ định thủ công và **approval** của reviewer.
- Hiểu cách Bitbucket tự động gợi ý reviewer theo repository, project hoặc đường dẫn tệp.
- Xác định điều kiện nào chỉ là khuyến nghị, điều kiện nào có thể được cấu hình để chặn merge.
- Phân biệt **merge checks** với **branch permissions**, quyền Write và quyền merge.
- Cấu hình số lượng approvals, approvals từ default reviewers, trạng thái Changes requested, PR tasks và build.
- Kiểm tra enforcement theo gói Bitbucket, đặc biệt khả năng bắt buộc merge checks trên Premium.
- Thiết kế quy trình review hợp lý, tránh nhầm danh sách người được mời với chính sách phê duyệt bắt buộc.

> **Phạm vi:** Nội dung áp dụng cho **Bitbucket Cloud**. Tên mục trong giao diện có thể thay đổi theo cập nhật. Bitbucket Data Center có mô hình và tên thiết lập khác; không áp dụng nguyên xi hướng dẫn này cho Data Center.

## 2. Ba khái niệm cần tách biệt

### 2.1. Reviewer được gợi ý hoặc tự động thêm

**Reviewer** là thành viên được yêu cầu xem xét một PR. Bitbucket có thể tự động đưa người vào trường **Reviewers** khi PR được tạo, hoặc tác giả có thể tự chọn người. Việc tự động thêm người giúp PR đến đúng chuyên gia; nó **không tự thân đặt ra điều kiện bắt buộc phải có approval**.

Các nguồn gợi ý phổ biến:

- **Default reviewers ở repository:** Người dùng được cấu hình để tự động thêm vào các PR của repository.
- **Default reviewers ở project:** Người dùng được thêm vào PR của các repository thuộc project, trừ khi cấu hình repository có thiết lập riêng ghi đè.
- **Code owners:** Người hoặc nhóm chịu trách nhiệm cho các đường dẫn tệp cụ thể; Bitbucket thêm reviewer phù hợp dựa trên tệp thay đổi.
- **Reviewer do tác giả chọn:** Người tạo PR có thể bổ sung thành viên phù hợp với phạm vi thay đổi.

### 2.2. Approval là quyết định của reviewer

Sau khi xem diff và thảo luận, reviewer có thể chọn **Approve** để ghi nhận rằng họ đã rà soát và chấp thuận thay đổi tại thời điểm đó. Trạng thái này xuất hiện trong danh sách reviewer và có thể được merge check sử dụng.

Approval không đồng nghĩa:

- Người phê duyệt có quyền merge vào branch đích.
- Mọi reviewer khác đã đồng ý.
- Build/Pipelines đã thành công.
- Các task trong PR đã hoàn thành.
- PR không còn Changes requested hoặc các điều kiện khác.

### 2.3. Merge check là điều kiện trước khi hợp nhất

**Merge checks** là các điều kiện được cấu hình cho branch hoặc branch pattern nhằm khuyến nghị hoặc yêu cầu PR đáp ứng một số tiêu chí trước khi merge. Ví dụ: tối thiểu hai approvals, có approval từ default reviewer, không còn Changes requested, không còn PR task chưa giải quyết hoặc có build thành công cho commit mới nhất.

Trong Bitbucket Cloud, các merge check thông thường có thể chỉ đưa ra **cảnh báo** nếu workspace không có gói Premium hoặc chưa bật enforcement. Để **ngăn merge khi còn check chưa đạt**, cần gói hỗ trợ và bật **Prevent a merge with unresolved merge checks**.

### 2.4. Bảng phân biệt nhanh

| Thành phần | Vai trò | Tự nó có bắt buộc merge chờ người phê duyệt không? |
| --- | --- | --- |
| Default reviewers | Tự động thêm người vào danh sách reviewer của PR | **Không.** Chỉ định người không tự tạo merge check. |
| Code owners | Gợi ý người phụ trách các tệp được thay đổi | **Không.** Việc được thêm do ownership không tự biến thành approval bắt buộc. |
| Reviewer thủ công | Tác giả yêu cầu một người xem xét | **Không.** Muốn bắt buộc approval phải có merge check tương ứng. |
| Approval | Reviewer ghi nhận đã chấp thuận PR | **Chưa chắc.** Cần kiểm tra số lượng và loại approval được yêu cầu. |
| Branch permissions | Kiểm soát ai được push hoặc merge vào branch | **Có thể giới hạn người merge**, nhưng không thay thế các điều kiện chất lượng như build/approval. |
| Merge checks | Kiểm tra approvals, build, task, Changes requested và các điều kiện khác | **Có**, nếu được cấu hình và enforcement thực sự được bật. |

**Nguyên tắc:** “Ai cần xem?” và “PR phải đạt gì mới được merge?” là hai câu hỏi cấu hình khác nhau.

## 3. Cách Bitbucket gợi ý reviewer

### 3.1. Default reviewers ở cấp repository

Quản trị viên repository có thể thêm một danh sách người sẽ tự động được đưa vào PR khi PR được tạo trong repository. Tính năng này phù hợp khi một nhóm nhỏ luôn cần rà soát mọi thay đổi, ví dụ maintainer của dịch vụ hoặc nhóm vận hành.

Đường dẫn thường dùng:

1. Mở repository trong Bitbucket Cloud.
2. Chọn **More actions (…) → Settings**.
3. Trong nhóm **Pull requests**, mở **Default reviewers**.
4. Chọn **Add reviewers**, tìm thành viên workspace có quyền truy cập repository và thêm vào danh sách.
5. Tạo một PR mới để xác nhận người được cấu hình xuất hiện trong trường Reviewers.

Default reviewer cần có quyền truy cập repository. Người được thêm không tự nhận quyền Write hoặc quyền merge chỉ vì họ là reviewer.

### 3.2. Default reviewers ở cấp project

Project có thể xác định reviewer mặc định cho các repository trong project. Khi PR được tạo trong các repository thuộc project, Bitbucket tự động thêm người được cấu hình, **trừ khi thiết lập repository có cấu hình riêng ghi đè**.

Đường dẫn thường dùng:

1. Mở project trong workspace.
2. Chọn **More actions (…) → Settings**.
3. Mở **Default reviewers** dưới nhóm Pull Requests.
4. Chọn **Add reviewers** và thêm thành viên workspace phù hợp.

Default reviewers ở cấp project phải là thành viên workspace chứa project và nên có ít nhất quyền **Read project**. Khi không thấy reviewer dự kiến trong PR, hãy kiểm tra project có cấu hình hay repository đang ghi đè danh sách đó không.

### 3.3. Code owners: gợi ý theo đường dẫn tệp

**Code owners** phù hợp khi các khu vực mã có người chịu trách nhiệm khác nhau. Ví dụ: nhóm backend phụ trách thư mục `src/api/`, nhóm bảo mật phụ trách `src/security/`, nhóm hạ tầng phụ trách `infra/`.

Bitbucket Cloud đọc tệp **`.bitbucket/CODEOWNERS`** ở **destination branch** của PR. Khi tạo PR, Bitbucket so khớp đường dẫn tệp thay đổi với các quy tắc trong tệp này rồi thêm những người/nhóm tương ứng vào danh sách reviewer. Nếu source branch có một phiên bản CODEOWNERS khác, phiên bản trên destination branch vẫn là nguồn được dùng cho PR đó.

Ví dụ tối giản:

```text
# .bitbucket/CODEOWNERS
# Mọi tệp mặc định do nhóm backend xem
* @my-workspace/backend

# Các thay đổi trong thư mục bảo mật cần nhóm security
/src/security/* @my-workspace/security

# Các tệp pipeline cần người phụ trách CI
/bitbucket-pipelines.yml @my-workspace/platform
```

Trong cú pháp CODEOWNERS của Bitbucket Cloud:

- Email có thể được ghi trực tiếp.
- Username được đặt tiền tố `@`.
- Group dùng dạng `@workspace-slug/group-slug`.
- Quy tắc khớp cuối cùng có độ ưu tiên cao hơn quy tắc trước đó.
- Có thể chọn chiến lược nhóm như `all`, `random` hoặc `least_busy` theo cú pháp được hỗ trợ.

Ví dụ:

```text
# Chọn tất cả thành viên của nhóm frontend
*.js @my-workspace/frontenders:all

# Chọn tối đa 2 người ít bận review nhất trong nhóm backend
*.py @my-workspace/backenders:least_busy(2)
```

Default reviewers và Code owners có tính **bổ sung**: reviewer từ hai nguồn này đều có thể được thêm vào cùng PR. Nếu cùng một người khớp nhiều quy tắc, Bitbucket xử lý theo cơ chế chọn reviewer; hãy kiểm tra danh sách thực tế trên PR.

**Code owners vẫn là cơ chế gợi ý/định tuyến review.** Để biến approval của một nhóm reviewer thành điều kiện merge, phải cấu hình merge check phù hợp, ví dụ **Minimum number of approvals from default reviewers**, và xác minh reviewer đó được tính vào nhóm default reviewers theo thiết lập của repository.

### 3.4. Người được gợi ý có thể được chỉnh sửa

Danh sách reviewer tự động được thêm là đầu vào cho PR. Tác giả có thể xem, bổ sung hoặc bỏ người phù hợp với quy trình của nhóm; Bitbucket cũng cung cấp thao tác nhanh để thêm lại Default reviewers hoặc Code owners đã bị bỏ khỏi danh sách. Vì vậy, nếu chính sách yêu cầu một nhóm chuyên môn phải phê duyệt, **không dựa riêng vào việc người đó được tự động thêm**. Hãy cấu hình merge check và enforcement.

## 4. Approval và trạng thái review

Trong PR, reviewer đọc Description, diff, bình luận và build rồi ghi nhận kết quả:

| Trạng thái / hành động | Ý nghĩa | Tác động có thể có đến merge |
| --- | --- | --- |
| **Approve** | Reviewer đã chấp thuận thay đổi | Có thể được tính vào số approvals nếu thỏa điều kiện của merge check. |
| **Changes requested** | Reviewer yêu cầu tác giả sửa trước khi chấp thuận | Merge check **No changes are requested** có thể báo chưa đạt. |
| **Comment** | Reviewer trao đổi hoặc đặt câu hỏi | Không tự động tương đương approval hoặc Changes requested. |
| **Task chưa giải quyết** | Ghi nhận một việc cần thực hiện trong PR | Merge check **No unresolved pull request tasks** có thể yêu cầu hoàn tất. |
| **Resolve thread/task** | Đánh dấu thảo luận hoặc việc đã được xử lý | Cần kiểm tra đúng vấn đề đã được giải quyết; thao tác đóng thread không tự chứng minh code đã sửa đúng. |

### 4.1. Approval có giới hạn

Một người có thể là reviewer nhưng chưa approve. Một PR có thể có một approval nhưng vẫn thiếu số lượng tối thiểu. Tác giả PR có thể approve PR của chính mình trong giao diện, nhưng approval của tác giả **không được tính** vào số approval cần thiết cho merge check.

Nếu source branch thay đổi sau khi review, approval cũ có thể không còn phản ánh diff hiện tại. Trên Bitbucket Premium, có thể cấu hình **Reset approvals when the source branch is modified** để yêu cầu reviewer duyệt lại khi source branch được cập nhật. Cũng có tùy chọn giữ approval nếu diff không thay đổi. Cần chọn theo chính sách rủi ro của nhóm.

### 4.2. Reviewer không mặc nhiên là người có quyền merge

Reviewer có quyền Read có thể đọc và góp ý nhưng không nhất thiết có quyền merge PR. Ai được merge còn phụ thuộc **repository permissions**, **branch permissions** và cấu hình **Merge access via pull requests** cho branch đích. Tương tự, một người có quyền merge không có nghĩa PR của họ đã đạt approvals và build checks.

## 5. Merge checks: những điều kiện có thể cấu hình

Merge checks được cấu hình theo branch hoặc branch pattern, kết hợp với branch permissions. Các điều kiện tích hợp sẵn thường gặp:

| Merge check | Điều kiện được kiểm tra | Ví dụ mục đích |
| --- | --- | --- |
| **Minimum number of approvals** | Có đủ số approval được tính hay chưa | PR cần ít nhất 2 người phê duyệt. |
| **Minimum number of approvals from default reviewers** | Có đủ approval từ default reviewers hay chưa | Cần một maintainer hoặc reviewer mặc định xác nhận. |
| **No changes are requested** | Có reviewer nào đang để trạng thái Changes requested không | Không merge khi còn yêu cầu thay đổi chưa được giải quyết theo check. |
| **No unresolved pull request tasks** | Có task PR nào còn mở không | Buộc xử lý các việc reviewer đã tạo. |
| **Minimum number of successful builds for the last commit with no failed builds and no in progress builds** | Commit mới nhất có đủ build thành công, không có build fail hoặc đang chạy không | Đòi hỏi CI xanh trên chính commit mới nhất. |
| **Maximum number of commits behind destination branch** | Source branch có tụt quá xa so với destination không | Yêu cầu cập nhật base trước khi merge. |
| **Reset requested changes when the source branch is modified** | Khi source branch thay đổi, trạng thái Changes requested có được reset không | Tránh trạng thái review cũ không còn phù hợp. |
| **Allow automatic merge when builds pass** | Cho phép xếp hàng merge sau khi các điều kiện khác đạt và build hoàn tất | Giảm thao tác chờ CI, vẫn phụ thuộc kết quả build. |

Một số tùy chọn bổ sung chỉ có trên **Bitbucket Premium**, gồm:

- **Prevent a merge with unresolved merge checks:** chặn merge nếu còn merge check chưa đạt.
- **Reset approvals when the source branch is modified:** xóa approvals cũ khi source branch thay đổi để yêu cầu review lại.
- **Keep approvals if there is no change to the diff:** giữ approvals khi cập nhật source branch không làm thay đổi diff hiện có.

### 5.1. Cảnh báo và enforcement khác nhau

Đây là điểm quan trọng nhất của bài học:

| Cấu hình | Trải nghiệm của người merge |
| --- | --- |
| Merge check được cấu hình nhưng **chưa bật enforcement** | Bitbucket cảnh báo các điều kiện chưa đạt; người có quyền merge vẫn có thể tiếp tục. |
| Gói **Premium** và bật **Prevent a merge with unresolved merge checks** | Người dùng không thể merge PR khi còn merge check chưa đạt; Bitbucket hiển thị checklist các mục cần xử lý. |
| Branch permissions không cho người dùng merge | Người đó không thể merge dù các merge check đã đạt; cần người có quyền merge thực hiện. |

Không nên diễn đạt “đã bật merge check” đồng nghĩa “đã chặn merge”. Hãy kiểm tra gói workspace, cài đặt enforcement và quyền merge thực tế.

### 5.2. Approval từ default reviewers không phải là CODEOWNERS tự động bắt buộc

Nếu muốn yêu cầu approval từ default reviewers, cấu hình **Minimum number of approvals from default reviewers** với số lượng phù hợp. Thiết lập này là merge check riêng, không phát sinh chỉ vì danh sách Default reviewers hoặc CODEOWNERS có người.

Với CODEOWNERS, Bitbucket thêm reviewer theo tệp thay đổi; tài liệu mô tả đó là suggested reviewers. Không giả định mọi code owner đều phải approve chỉ vì có trong CODEOWNERS. Nếu quy trình cần một approval bắt buộc, hãy thiết kế danh sách default reviewers/merge check phù hợp và thử nghiệm trên PR thực tế trước khi áp dụng.

## 6. Cấu hình một quy trình review có thể kiểm soát

### 6.1. Cấu hình Default reviewers

**Repository-level:**

1. Mở repository → **More actions (…) → Settings**.
2. Chọn **Default reviewers** trong nhóm Pull Requests.
3. Thêm maintainer hoặc người phụ trách review chung của repository.
4. Tạo PR mới để xác nhận họ xuất hiện trong danh sách reviewer.

**Project-level:**

1. Mở project → **More actions (…) → Settings**.
2. Chọn **Default reviewers**.
3. Thêm reviewer dùng chung cho các repository trong project.
4. Kiểm tra từng repository có cấu hình riêng ghi đè project hay không.

### 6.2. Cấu hình CODEOWNERS

1. Tạo `.bitbucket/CODEOWNERS` tại gốc repository.
2. Định nghĩa pattern theo đường dẫn và người/nhóm chịu trách nhiệm.
3. Commit file lên **destination branch** mà PR sẽ nhắm tới.
4. Mở PR mới thay đổi các đường dẫn tương ứng để xác nhận reviewer được thêm.
5. Kiểm tra quy tắc chồng lấn: quy tắc cuối khớp sẽ có ưu tiên; một PR chạm nhiều khu vực có thể nhận reviewer từ nhiều nhóm.

Ví dụ:

```text
# .bitbucket/CODEOWNERS
* @my-workspace/maintainers
/src/security/* @my-workspace/security
/infra/* @my-workspace/platform
/db/migrations/* @my-workspace/database
```

Tệp này **chỉ định người được mời review**. Nếu nhóm bảo mật phải approve trước khi merge, cần cấu hình thêm merge check có số approval từ reviewer mặc định hoặc cơ chế custom phù hợp. CODEOWNERS không thay thế branch permissions.

### 6.3. Cấu hình branch permissions và merge checks

Đối với branch bảo vệ như `main`:

1. Mở repository → **More actions (…) → Settings**.
2. Trong nhóm Workflow, chọn **Branch restrictions**.
3. Chọn **Add a branch restriction**, đặt branch/pattern là `main`.
4. Trong **Branch permissions**, cấu hình **Write access** và **Merge access via pull requests** theo vai trò.
5. Trong **Merge settings / Add merge checks**, chọn số approvals, số approvals từ default reviewers, không còn Changes requested, không còn PR tasks và build thành công.
6. Nếu workspace có Premium và cần thực thi bắt buộc, bật **Prevent a merge with unresolved merge checks**.
7. Lưu, rồi thử bằng các vai trò khác nhau để xác nhận quyền push, quyền merge và merge checks hoạt động đúng.

Không cấp quyền Write cho tất cả chỉ để họ được đưa vào danh sách reviewer. Người review có thể chỉ cần Read; quyền merge là một quyền khác được kiểm soát tại branch.

### 6.4. Ví dụ chính sách cho repository dịch vụ

Giả sử repository `api-service` có cấu hình:

- Developers: Write repository để push branch tính năng.
- Maintainers: có quyền merge PR vào `main`.
- Security: là default reviewer cho PR thay đổi `src/security/*`.
- PR vào `main`: cần ít nhất 2 approvals, trong đó ít nhất 1 từ default reviewers; không có Changes requested, không còn task mở, có 2 build thành công trên commit mới nhất.
- Workspace Premium: bật enforcement để ngăn merge khi chưa đạt các điều kiện trên.

Khi một PR chỉ thay đổi tài liệu:

- Default reviewers của repository vẫn được thêm.
- CODEOWNERS có thể thêm reviewer khác nếu pattern phù hợp.
- Merge checks vẫn đánh giá số approvals/build/tasks theo branch đích.

Khi một PR thay đổi `src/security/token.ts`:

- Reviewer Security được thêm theo CODEOWNERS trên destination branch.
- Nếu Security cũng thuộc danh sách default reviewers và merge check yêu cầu một approval từ default reviewers, cần bảo đảm approval hợp lệ từ nhóm được cấu hình.
- Việc người Security xuất hiện trong danh sách chưa đủ; họ phải **Approve** và các check khác cũng phải đạt.

## 7. Ma trận tình huống: ai được mời và điều gì chặn merge?

| Tình huống | Reviewer được gợi ý? | Approval bắt buộc? | Có thể merge không? |
| --- | --- | --- | --- |
| Có Default reviewers nhưng không cấu hình approval merge check | Có, theo cấu hình | Không chỉ vì họ được thêm | Người có merge access có thể merge nếu không còn điều kiện khác. |
| CODEOWNERS khớp một tệp nhưng không có merge check | Có, code owner được thêm | Không chỉ vì CODEOWNERS | Phụ thuộc quyền merge và các check khác. |
| Có 2 reviewers nhưng chưa ai Approve; merge check yêu cầu 2 approvals và enforcement bật | Có | Có, chưa đủ | Không merge được cho đến khi đủ approval. |
| Có 2 approvals nhưng merge check yêu cầu 1 approval từ default reviewers và chưa có | Có thể | Có | Không đạt check default reviewer; enforcement quyết định có bị chặn hay chỉ cảnh báo. |
| Reviewer đã Approve nhưng build commit mới nhất đang chạy | Có | Build check chưa đạt | Chờ build hoàn tất; nếu enforcement bật thì chưa merge được. |
| Reviewer để Changes requested | Có | Có thể bị check No changes are requested chặn | Cần xử lý góp ý và trạng thái review theo quy trình. |
| Có task PR chưa giải quyết | Có | Có thể bị check No unresolved pull request tasks chặn | Resolve task sau khi xác minh hoàn thành. |
| Tất cả merge checks đạt nhưng người thao tác không có merge access | Có thể | Các check đã đạt | Người đó vẫn không merge được; cần người có quyền merge. |
| Merge checks cảnh báo nhưng không bật enforcement | Có | Check được khuyến nghị | Người có merge access vẫn có thể tiếp tục; cần hiểu rủi ro và chính sách nhóm. |

**Cách suy luận:** Trước tiên kiểm tra ai có quyền thao tác với branch đích; tiếp theo kiểm tra merge checks; cuối cùng kiểm tra reviewer và trạng thái approval thực tế. Đừng dùng danh sách reviewer để suy ra toàn bộ điều kiện merge.

## 8. Những nhầm lẫn thường gặp

1. **“Đã thêm reviewer nên phải chờ người đó approve.”** Sai nếu không có merge check yêu cầu approval phù hợp hoặc quy định ngoài hệ thống.
2. **“CODEOWNERS là danh sách người có quyền quản trị.”** Sai. CODEOWNERS là quy tắc định tuyến người review theo tệp; không tự cấp Read, Write, Admin hoặc merge access.
3. **“Reviewer có quyền merge.”** Không mặc nhiên. Quyền merge được kiểm soát bởi quyền repository và branch permissions.
4. **“Có hai approvals là đủ.”** Có thể còn cần approval từ default reviewers, build, task, không Changes requested hoặc check khác.
5. **“Merge check đã bật nên chắc chắn bị chặn.”** Không chính xác. Trên gói không có enforcement, Bitbucket có thể chỉ cảnh báo. Cần kiểm tra Premium và tùy chọn Prevent a merge.
6. **“Approve một lần thì không cần review lại.”** Source branch có thể thay đổi sau approval; cấu hình reset approvals hoặc thay đổi diff có thể yêu cầu đánh giá lại.
7. **“Build xanh nghĩa là code đúng.”** Build chỉ xác nhận các check đã chạy đạt; test có thể thiếu case, cấu hình pipeline có thể chưa bao phủ hành vi cần kiểm tra.
8. **“Tất cả code owner đều bắt buộc approve.”** Không. Họ được gợi ý theo CODEOWNERS; muốn bắt buộc cần merge check và cách cấu hình phù hợp.

## 9. Xử lý sự cố

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Reviewer mặc định không xuất hiện | Chưa cấu hình, repository settings ghi đè project, người dùng thiếu quyền truy cập | Kiểm tra Default reviewers ở cả repository và project, quyền của reviewer và tạo PR mới để thử. |
| Code owner không được thêm | CODEOWNERS không có trên destination branch, pattern không khớp, username/group sai | Mở CODEOWNERS trên branch đích, kiểm tra thứ tự pattern và định dạng owner. |
| Reviewer có trong PR nhưng chưa có approval | Người đó chưa review hoặc chưa nhấn Approve | Kiểm tra trạng thái Reviewers, không coi việc được gán là đã phê duyệt. |
| Đủ số reviewer nhưng merge check vẫn báo thiếu approvals | Chưa đủ số người Approve, approval của tác giả không được tính, hoặc thiếu approval từ default reviewers | Mở merge checklist, kiểm tra đúng loại approval và người đã approve. |
| Đã đủ approval nhưng merge vẫn bị cảnh báo | Build fail/đang chạy, task chưa resolve, Changes requested, source branch quá cũ | Đọc từng merge check trên PR và kiểm tra commit mới nhất. |
| Người review không thể merge | Thiếu Merge access via pull requests hoặc quyền repository | Kiểm tra branch permissions và người/group được phép merge vào branch đích. |
| PR vẫn merge được dù merge check chưa đạt | Enforcement chưa bật hoặc workspace không có gói hỗ trợ enforcement | Xác nhận gói Premium và tùy chọn Prevent a merge with unresolved merge checks. |
| Approval biến mất sau khi push commit mới | Cấu hình Reset approvals when source branch is modified hoặc diff thay đổi theo chính sách | Kiểm tra merge settings; yêu cầu reviewer xem lại phần diff mới. |
| Task đã resolve nhưng check vẫn báo unresolved | Còn task khác chưa giải quyết hoặc trạng thái chưa cập nhật | Mở Tasks panel, rà soát toàn bộ task và tải lại PR. |
| Default reviewers và CODEOWNERS cùng thêm người | Hai nguồn reviewer là additive | Đây là hành vi dự kiến; rà soát danh sách và chính sách số approval cần thiết. |

Khi báo quản trị viên, cung cấp workspace, repository, PR, branch đích, danh sách reviewer, trạng thái approval, merge checklist và thông tin gói dịch vụ. Không gửi token, password, SSH private key hoặc dữ liệu nhạy cảm trong ảnh chụp màn hình/log.

## 10. Bài thực hành có hướng dẫn

**Bối cảnh:** Nhóm backend quản lý repository private `api-service`. Mục tiêu là mọi PR đều được maintainer nhìn thấy; thay đổi trong `src/security/` cần nhóm Security tham gia review; PR vào `main` phải có ít nhất 2 approvals và build thành công.

### Phần A — Thiết lập người được gợi ý

1. Trong **Repository settings → Default reviewers**, thêm maintainer.
2. Tạo `.bitbucket/CODEOWNERS` trên branch `main`:

```text
* @my-workspace/backend-maintainers
/src/security/* @my-workspace/security
```

3. Commit và merge CODEOWNERS vào `main` qua PR theo quy trình nhóm.
4. Tạo PR thử nghiệm thay đổi một tệp trong `src/security/`.
5. Xác nhận maintainer và reviewer Security được gợi ý trong danh sách. Ghi nhận ai đến từ Default reviewers, ai đến từ CODEOWNERS.

### Phần B — Thiết lập điều kiện merge

1. Vào **Repository settings → Branch restrictions**, thêm restriction cho `main`.
2. Cấu hình quyền Write và Merge access qua PR theo vai trò.
3. Thêm merge check **Minimum number of approvals = 2**.
4. Thêm **Minimum number of successful builds for the last commit with no failed builds and no in progress builds = 1** (hoặc số build theo quy trình).
5. Nếu workspace có Premium, bật **Prevent a merge with unresolved merge checks** để kiểm tra enforcement.
6. Tạo PR thử nghiệm và quan sát merge checklist ở các trạng thái khác nhau: chưa approve, một approval, đủ approval nhưng build đang chạy, build pass.

### Phần C — Phân biệt kết quả

| Kịch bản thử | Kết quả cần quan sát |
| --- | --- |
| Reviewer được thêm nhưng chưa Approve | Có người trong danh sách, nhưng chưa có approval. |
| Có 2 approvals nhưng build chưa pass | Merge check build chưa đạt. |
| Build pass nhưng chỉ có 1 approval | Merge check approval chưa đạt. |
| Đủ approvals/build nhưng người dùng không có merge access | Người dùng đó không thể merge. |
| Tất cả check đạt, người dùng có merge access | PR có thể được merge theo quy trình. |

**Lưu ý:** Chỉ làm thực hành trên repository thử nghiệm hoặc theo ủy quyền. Không tự thay đổi branch restrictions hay tắt enforcement trên repository sản xuất để tạo tình huống.

### Câu hỏi tự kiểm tra

1. Default reviewers khác Minimum number of approvals from default reviewers như thế nào?
2. CODEOWNERS có tự buộc mọi owner phải Approve không?
3. Vì sao reviewer có quyền Read vẫn có thể được gợi ý nhưng không thể merge?
4. Khi nào một merge check chỉ cảnh báo, khi nào nó thực sự chặn merge?
5. Approval của tác giả PR có được tính vào số approval cần thiết không?
6. Nếu PR đã được approve rồi source branch có commit mới, điều gì cần kiểm tra?
7. Build pass nhưng PR vẫn không merge được: hãy nêu ít nhất ba điều kiện khác cần kiểm tra.

## 11. Checklist hoàn thành

- [ ] Tôi phân biệt được reviewer được gợi ý, approval và merge check.
- [ ] Tôi biết cấu hình Default reviewers ở repository và project.
- [ ] Tôi hiểu project-level reviewers có thể bị cấu hình repository ghi đè.
- [ ] Tôi biết CODEOWNERS trong `.bitbucket` gợi ý reviewer theo tệp và được đọc từ destination branch.
- [ ] Tôi hiểu reviewer được tự động thêm không tự tạo nghĩa vụ approval bắt buộc.
- [ ] Tôi phân biệt Minimum number of approvals với Minimum number of approvals from default reviewers.
- [ ] Tôi biết các điều kiện build, Changes requested, PR tasks và branch cập nhật có thể ảnh hưởng merge.
- [ ] Tôi biết branch permissions kiểm soát ai được merge, khác với merge checks kiểm soát điều kiện merge.
- [ ] Tôi hiểu khác biệt giữa cảnh báo và enforcement; biết yêu cầu Premium khi cần chặn merge bắt buộc.
- [ ] Tôi có thể đọc merge checklist và hướng dẫn tác giả xử lý đúng điều kiện chưa đạt.

Một quy trình code review rõ ràng phải xác định cả **ai cần tham gia** lẫn **điều kiện nào phải đạt trước khi merge**. Khi kết hợp Default reviewers, CODEOWNERS, branch permissions và merge checks đúng cách, nhóm Bitbucket có thể đưa đúng chuyên gia vào PR, bảo đảm approvals và CI theo chính sách, đồng thời giữ quyền merge trong phạm vi được kiểm soát.

## Tài liệu tham khảo chính thức

- [Use pull requests for code review — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/)
- [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Add default reviewers to a project — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/add-default-reviewers-to-a-project/)
- [Set up and use code owners — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Merge a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Check build status in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/)
