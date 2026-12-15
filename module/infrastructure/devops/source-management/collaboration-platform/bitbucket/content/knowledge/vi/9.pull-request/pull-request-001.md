# Vai trò của pull request trong đề xuất và truy vết thay đổi

Một thành viên vừa hoàn thành tính năng kiểm tra giỏ hàng và đẩy nhánh `feature/PAY-184-cart-validation` lên Bitbucket. Nhánh đã có commit, nhưng nhóm vẫn cần trả lời: **Đề xuất thay đổi gì? Vì sao phải thay đổi? Ai đã kiểm tra? Kiểm thử nào đã chạy? Khi nào và bằng cách nào mã được đưa vào nhánh chính?** Pull request (PR) là nơi tập hợp bằng chứng và trao đổi để trả lời các câu hỏi ấy trước khi nhóm quyết định hợp nhất mã.

Trong mô-đun **COLLABORATION_BITBUCKET**, nhóm dùng workspace và repository Git để phối hợp qua branch, phân quyền, pull request, code review, merge checks, Bitbucket Pipelines, webhook và runner. Bài này tập trung vào **vai trò của PR như một đề xuất thay đổi có thể xem xét và một đầu mối truy vết quyết định** trong **Bitbucket Cloud**. Các bước giao diện chỉ mang tính minh họa: Bitbucket Data Center có các mục tương tự nhưng khả năng và tên menu có thể khác.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao PR bổ sung thông tin cộng tác và thẩm định mà bản thân commit Git chưa biểu diễn đầy đủ.
2. Xác định **source repository/branch**, **destination repository/branch**, tác giả, reviewer, diff, commit và trạng thái một PR.
3. Mô tả vòng đời từ nhu cầu nghiệp vụ → branch/commit → PR → review/CI → quyết định merge hoặc decline.
4. Dùng PR để truy vết **lý do, nội dung, phản hồi, kết quả kiểm tra và quyết định**; đồng thời nhận biết giới hạn của truy vết này.
5. Liên hệ PR với Jira work item, Bitbucket Pipelines, merge checks, branch restrictions và phát hành.
6. Xây dựng một PR nhỏ, có mô tả và bằng chứng kiểm tra đủ để đồng đội đánh giá.

## 2. Pull request là gì và không phải gì?

**Pull request** là một **đề nghị hợp nhất những thay đổi của nhánh nguồn vào nhánh đích** thông qua quy trình cộng tác trên nền tảng Bitbucket. PR chỉ ra các commit, phần khác biệt mã nguồn, người tham gia, bình luận, task, approval, kết quả build và quyết định cuối cùng. Người tạo PR đang **đề nghị** nhóm xem xét chứ chưa tự động đưa mã vào nhánh đích.

| Đối tượng | Bản chất | Trả lời câu hỏi |
| --- | --- | --- |
| **Commit Git** | Một trạng thái và thay đổi được lưu trong lịch sử Git, nhận diện bằng hash. | “Mã đã được ghi nhận ra sao?” |
| **Branch Git** | Tham chiếu di chuyển theo những commit của một luồng phát triển. | “Thay đổi này đang được phát triển ở đâu?” |
| **Pull request Bitbucket** | Đề xuất cộng tác có source, destination, diff, thảo luận và trạng thái. | “Nhóm có nên hợp nhất thay đổi này và dựa vào bằng chứng nào?” |
| **Code review** | Hoạt động con người đọc, phản hồi và đánh giá thay đổi. | “Logic, khả năng bảo trì, test và rủi ro đã được xem xét chưa?” |
| **Merge** | Thao tác cập nhật lịch sử/tham chiếu của nhánh đích theo chiến lược đã chọn. | “Đề xuất đã được đưa vào nhánh đích như thế nào?” |
| **Deploy/release** | Quá trình xây dựng và đưa bản phần mềm tới môi trường sử dụng. | “Phiên bản nào đã được phát hành/triển khai?” |

PR **không phải lệnh gốc của Git**. Git cung cấp `commit`, `branch`, `push`, `fetch` và `merge`, còn Bitbucket cung cấp đối tượng PR, reviewer, task, approval, activity và merge checks. Vì vậy, `git clone` tải về các đối tượng Git nhưng **không phải thao tác sao chép toàn bộ bình luận và trạng thái PR**.

PR cũng **không phải bằng chứng tự động rằng thay đổi đã được chấp thuận, đã qua mọi kiểm thử hay đã deploy**. Một PR đang Open chỉ mới là đề nghị; một PR Merged cho biết thay đổi đã được hợp nhất vào nhánh đích, còn việc phát hành phải được đối chiếu với hệ thống build/deploy.

### 2.1. Mô hình luồng thay đổi

```mermaid
flowchart TD
    I["Yêu cầu PAY-184<br/>Chặn số lượng giỏ hàng không hợp lệ"]
    F["Nhánh feature/PAY-184-cart-validation"]
    C["Commit mã và bài kiểm thử"]
    P["Pull request<br/>source feature → destination main"]
    R["Review, thảo luận và tasks"]
    B["CI/build status<br/>Pipelines hoặc CI tích hợp"]
    D{"Đủ điều kiện và được chấp thuận?"}
    M["Merge vào main"]
    X["Sửa thêm hoặc decline"]
    L["Pipeline/release<br/>đối chiếu bản triển khai"]
    I --> F --> C --> P
    P --> R --> D
    P --> B --> D
    D -->|"Có"| M --> L
    D -->|"Chưa"| X
    X -->|"Sửa trong cùng PR"| C
```

Sơ đồ biểu diễn vòng đời thường gặp, không ngụ ý mọi nhóm đều bật Pipelines hoặc mọi lượt review đều dẫn tới merge. Các quyền và điều kiện của repository có thể làm PR cần thêm người xét duyệt hoặc bị decline.

## 3. Vì sao nhóm cần PR?

### 3.1. Đề xuất thay đổi trước khi tích hợp

Lập trình viên có thể push nhiều commit lên một feature branch mà chưa ảnh hưởng nhánh `main`. PR giúp trình bày **đầu vào và đích hợp nhất**, phạm vi khác biệt và mục đích thực hiện. Nhờ đó, reviewer có một đối tượng rõ ràng để đánh giá thay đổi thay vì phải hỏi “hãy xem các commit vừa push ở đâu”.

**Ví dụ:** Tính năng “không cho checkout khi `quantity <= 0`” thay đổi một hàm kiểm tra dữ liệu và bổ sung test. Một PR tập trung vào thay đổi này giúp reviewer xác nhận điều kiện nghiệp vụ và trường hợp biên. Trộn cả thay đổi giao diện thanh toán, cập nhật thư viện và refactor không liên quan vào cùng PR sẽ làm khó nhận diện rủi ro.

### 3.2. Tạo một nơi chung để thảo luận và lưu quyết định

Trong PR, thành viên có thể để lại comment ở cấp PR, tệp hoặc dòng mã, giao task cụ thể, đề xuất đoạn code và thể hiện trạng thái review. Khi tác giả push commit mới vào cùng source branch, PR có thể cập nhật diff và danh sách commit để tiếp tục vòng phản hồi.

Khác với trao đổi rời rạc qua chat, PR liên kết nhận xét với **ngữ cảnh mã đã thay đổi**. Khi dòng mã bị sửa hoặc xóa ở phiên bản sau, một bình luận cũ có thể trở thành **outdated** nhưng vẫn có thể được truy tìm trong phần bình luận phù hợp nếu chưa bị xóa. Đây là lợi ích chính cho truy vết “vì sao chọn cách làm A thay vì B”.

### 3.3. Đưa kiểm tra tự động vào đúng chỗ ra quyết định

Nếu repository cấu hình Bitbucket Pipelines hoặc CI ngoài có tích hợp, Bitbucket có thể hiển thị trạng thái build gắn với commit trong PR. Reviewer có thể thấy mã ở commit nào đã qua unit test, lint, kiểm tra bảo mật hoặc các bước khác mà nhóm thiết lập.

Kết quả CI **bổ sung** bằng chứng kỹ thuật, không thay thế đánh giá của người review. “Build xanh” có thể chỉ nghĩa là những job đã cấu hình thành công, không chứng minh mọi yêu cầu nghiệp vụ, bảo mật hay khả năng vận hành đều đúng.

### 3.4. Tạo đầu mối tra cứu sau này

Khi phát sinh lỗi ở production, nhóm có thể dùng Jira issue, commit hash, PR ID và merge commit để tìm lại mô tả, diff, lý do lựa chọn giải pháp, reviewer và thời điểm hợp nhất. PR hỗ trợ điều tra nhưng **không tự thay thế hệ thống audit, release record hoặc chính sách lưu giữ dữ liệu** của doanh nghiệp.

## 4. Cấu trúc một PR trên Bitbucket Cloud

| Thành phần | Vai trò trong đề xuất | Giá trị truy vết |
| --- | --- | --- |
| **PR ID và URL** | Định danh PR trong phạm vi repository. | Một điểm tham chiếu ổn định để trao đổi công việc. |
| **Title / Description** | Nêu thay đổi, động cơ, phạm vi, cách kiểm chứng. | Ghi lại **vì sao** và **kết quả mong đợi** của thay đổi. |
| **Author** | Người tạo và chịu trách nhiệm phối hợp cập nhật PR. | Xác định đầu mối giải thích quyết định và sửa lỗi. |
| **Source repository + branch** | Nơi chứa commit đang được đề nghị. | Xác định xuất phát của thay đổi được review. |
| **Destination repository + branch** | Nơi dự kiến nhận thay đổi sau merge. | Xác định phạm vi tích hợp, ví dụ `main`. |
| **Files changed / Diff** | So sánh nội dung trong ngữ cảnh PR. | Cho thấy tệp, dòng thêm/xóa/sửa. |
| **Commits** | Danh sách commit liên quan đến PR. | Liên hệ PR với lịch sử Git và hash cụ thể. |
| **Reviewers / Approvals / Changes requested** | Người được mời xem và đánh giá. | Ghi nhận ý kiến và trạng thái xét duyệt. |
| **Comments / Tasks / Activity** | Thảo luận, công việc cần sửa, sự kiện. | Ghi lại quá trình giải quyết điểm chưa rõ hoặc chưa đạt. |
| **Build statuses / merge checks** | Phản ánh kết quả CI và điều kiện hợp nhất. | Hỗ trợ đánh giá kiểm tra tại thời điểm merge. |
| **PR status / merge strategy** | Open, Merged, Declined và cách tạo lịch sử sau merge. | Cho biết đề xuất cuối cùng đã được xử lý ra sao. |

### 4.1. Source và destination luôn cần kiểm tra

Giả sử repository `acme-eng/checkout-api` có:

```text
Source:      feature/PAY-184-cart-validation
Destination: main
```

Đây là đề nghị đưa các thay đổi của `feature/PAY-184-cart-validation` vào `main`. Nếu chọn ngược `main` làm source, PR sẽ mang ý nghĩa khác và diff có thể không phản ánh yêu cầu nghiệp vụ. Trong Bitbucket Cloud, khi tạo PR bạn chọn cả **source repository/branch** và **destination repository/branch**, điều này càng quan trọng khi làm việc với nguồn khác repository nếu mô hình và quyền hỗ trợ.

### 4.2. Diff là đối tượng thay đổi theo thời gian

PR thường hiển thị **diff hiện hành** giữa nhánh nguồn và đích theo ngữ cảnh nền tảng. Nếu tác giả push commit bổ sung, đồng đội có thể thấy các tệp và dòng khác so với lần review trước. Bitbucket Cloud có khả năng xem **Files changed** và lọc thay đổi từ lần review trước hoặc theo commit được chọn.

Vì vậy, khi cần bằng chứng chính xác ở một thời điểm, ghi thêm **commit SHA được xem**, thời điểm và trạng thái build/approval. Chỉ gửi đường dẫn tới source branch có thể không đủ, vì branch có thể tiến thêm commit.

## 5. Một PR có các vai trò tham gia nào?

| Vai trò | Trách nhiệm điển hình | Không tự suy ra |
| --- | --- | --- |
| **Author** | Mô tả thay đổi, liên kết issue, cập nhật commit và giải quyết feedback. | Quyền tự merge hoặc miễn review. |
| **Reviewer** | Đọc diff, kiểm tra logic/test, nêu comment/task, approve hoặc yêu cầu thay đổi. | Quyền push vào `main` hay quản trị repository. |
| **Maintainer / người merge** | Đối chiếu các điều kiện, quyền và chiến lược merge rồi thực hiện merge. | Quyền bỏ qua mọi chính sách hoặc an toàn tuyệt đối của code. |
| **Repository/project admin** | Thiết lập branch restrictions, merge checks, default reviewers và quyền theo phạm vi. | Mọi thay đổi cấu hình đều nên làm không cần phê duyệt. |
| **CI system / Pipelines** | Chạy kiểm thử/build và công bố status theo commit. | Có khả năng phê duyệt nghiệp vụ thay con người. |
| **Người quản lý công việc/Jira** | Xác nhận yêu cầu và trạng thái công việc theo quy trình tổ chức. | Có sẵn quyền truy cập vào mọi repository private trên Bitbucket. |

**Quyền truy cập:** Theo hướng dẫn Bitbucket Cloud, người có **Read** với repository có thể xem và bình luận, và cũng có thể approve PR. Quyền **Write** cho phép đóng góp mã trên nhánh được phép; quyền merge còn chịu **branch restrictions**. Bởi vậy, “đã có reviewer approve” và “được phép merge” là hai điều kiện riêng.

## 6. Vòng đời một đề xuất thay đổi

### 6.1. Chuẩn bị yêu cầu và branch

Nhóm có một Jira work item giả định `PAY-184`: từ chối giỏ hàng với số lượng không hợp lệ. Người phát triển tạo nhánh từ `main` theo quy ước:

```bash
git clone https://bitbucket.org/acme-eng/checkout-api.git
cd checkout-api
git switch main
git pull --ff-only origin main
git switch -c feature/PAY-184-cart-validation
```

Lệnh giả định repository tồn tại, tài khoản được cấp quyền và working tree sạch. Các URL/nội dung ví dụ dùng tên giả định, không trỏ tới dữ liệu công ty có thật. Tạo branch và commit có thể làm trên Git cục bộ; PR chỉ được tạo khi branch nguồn đã được đẩy lên dịch vụ hoặc có branch trên remote.

### 6.2. Commit và push thay đổi

Sau khi chỉnh sửa và kiểm thử các tệp đúng phạm vi:

```bash
git status
git diff
git add src/checkout/validate-cart.ts test/checkout.spec.ts
git diff --cached
git commit -m "PAY-184 Reject invalid cart quantities"
git push -u origin feature/PAY-184-cart-validation
```

`git diff --cached` cho biết chính xác thay đổi sắp được commit. Lệnh `git push` đưa nhánh lên remote, nhưng **không tự tạo PR** trừ khi nhóm có automation riêng. Việc gắn mã Jira vào tên nhánh/commit sẽ hỗ trợ truy vết nếu tích hợp Bitbucket–Jira được cấu hình.

### 6.3. Tạo PR trong Bitbucket Cloud

1. Mở repository `checkout-api`, chọn **Create → Pull request**.
2. Kiểm tra **Source** là `feature/PAY-184-cart-validation` và **Destination** là `main`.
3. Đặt **Title** rõ nhiệm vụ và mã issue, ví dụ `PAY-184: Reject invalid cart quantities`.
4. Viết **Description** với bối cảnh, hành vi trước/sau, thay đổi chính, cách kiểm thử và rủi ro.
5. Chọn **Reviewers**, kiểm tra tab **Diff** và **Commits** để chắc không lẫn thay đổi ngoài phạm vi.
6. Nếu giao diện cung cấp, cân nhắc tùy chọn **Close branch** sau merge theo quy định dọn nhánh của nhóm.
7. Chọn **Create pull request** để gửi đề nghị review.

**Không cần chờ tính năng hoàn hảo mới mở PR:** một draft PR (khi được hỗ trợ trong giao diện/nhóm) có thể giúp trao đổi sớm, nhưng trạng thái draft không thay cho việc xử lý task và test trước khi merge.

### 6.4. Review và cập nhật PR

Reviewer đọc thay đổi trong **Files changed**, xem lịch sử trong **Commits** và dùng **Overview / Activity** để thảo luận. Họ có thể:

- Bình luận vào toàn PR khi cần hỏi về thiết kế.
- Gắn bình luận vào tệp/dòng mã để nêu vấn đề cụ thể.
- Tạo **task** từ bình luận để xác định việc cần hoàn tất.
- Xem build status và đối chiếu commit mới nhất.
- Thể hiện trạng thái review như **Approve** hoặc **Changes requested** tùy luồng giao diện.

Nếu reviewer phát hiện trường hợp `quantity = 0` chưa có test, tác giả sửa trên **cùng feature branch**:

```bash
git switch feature/PAY-184-cart-validation
# Bổ sung test và chỉnh sửa mã theo feedback
git add src/checkout/validate-cart.ts test/checkout.spec.ts
git commit -m "PAY-184 Cover zero quantity edge case"
git push
```

PR được cập nhật theo commit mới. Task được đánh dấu giải quyết khi nhóm đã xác nhận yêu cầu được đáp ứng. **Approval cũ có thể bị reset khi nhánh thay đổi** nếu workspace/repository bật chính sách tương ứng; luôn xem trạng thái review và kết quả kiểm thử **của phiên bản hiện tại**.

### 6.5. Quyết định cuối: merge hoặc decline

Khi điều kiện đáp ứng, người có quyền thực hiện **Merge** theo chiến lược được cho phép. Nếu nhóm quyết định chưa chấp nhận đề xuất ở trạng thái hiện tại, PR có thể được **Declined**.

Theo hành vi Bitbucket Cloud, **Decline không tự xóa hoặc thay đổi source/destination branch**. Các comment/task của PR vẫn được lưu trong PR đã decline; PR declined **không thể mở lại**, nên muốn đề xuất cùng branch phải tạo PR mới. Một PR được merge và branch nguồn được dọn dẹp cũng không có nghĩa mọi dấu vết PR biến mất: commit, PR metadata và các hệ thống tích hợp có cách lưu riêng.

## 7. Viết mô tả PR để người khác hiểu được quyết định

Một tiêu đề như “Fix bug” không đủ để người tiếp quản biết bug gì và đánh giá đã đúng chưa. Mô tả tốt nên cho thấy:

- **Vì sao:** yêu cầu nghiệp vụ, sự cố hoặc rủi ro được xử lý.
- **Thay đổi gì:** phạm vi code, hành vi trước/sau, tác động API/dữ liệu.
- **Đã kiểm chứng như thế nào:** test, lint, kiểm tra thủ công, dữ liệu kiểm thử.
- **Reviewer cần chú ý gì:** trường hợp biên, hiệu năng, bảo mật, migration, tương thích ngược.
- **Liên kết truy vết:** issue/ticket, tài liệu quyết định và các phụ thuộc.

### 7.1. Ví dụ mô tả PR có thể tái sử dụng

```markdown
## Bối cảnh
PAY-184: API checkout hiện chấp nhận số lượng sản phẩm <= 0.

## Hành vi mong muốn
Từ chối giỏ hàng có quantity không hợp lệ và trả lỗi rõ nghĩa.

## Thay đổi
- Thêm kiểm tra quantity trước khi tính tổng giỏ hàng.
- Bổ sung unit test cho quantity âm, bằng 0 và hợp lệ.

## Kiểm chứng
- Đã chạy unit test cục bộ.
- Xác nhận CI của commit mới nhất sau khi PR được tạo.

## Rủi ro và ảnh hưởng
- Client cần xử lý mã lỗi mới; nhờ reviewer API xác nhận contract.

## Liên kết
- Jira: PAY-184 (ví dụ giả định).
```

**Lưu ý:** Chỉ ghi “đã chạy” khi thực sự thực hiện kiểm thử. Với PR có migration dữ liệu hoặc thay đổi nhạy cảm, ghi rõ kế hoạch rollback, bước chuyển đổi hoặc điều kiện triển khai để reviewer đánh giá đầy đủ.

### 7.2. Tại sao PR nhỏ thường dễ truy vết?

Một PR chỉ giải quyết một mục tiêu làm mối quan hệ **yêu cầu → commit → review → merge** rõ ràng. PR gồm nhiều mục tiêu không liên quan tạo ra rủi ro: một reviewer approve phần mình hiểu nhưng bỏ sót phần khác, người vận hành khó xác định commit nào liên quan tới sự cố.

Không có giới hạn số dòng “đúng” cho mọi dự án. Hãy phân chia theo **hành vi có thể kiểm tra độc lập**: một thay đổi đồng bộ nhiều tệp nhưng phục vụ một mục tiêu vẫn có thể là một PR hợp lý.

## 8. Truy vết thay đổi: kết nối thông tin qua các hệ thống

PR là **điểm liên kết**, không phải nơi lưu duy nhất của mọi bằng chứng. Một chuỗi truy vết tiêu biểu:

```mermaid
flowchart LR
    A["Jira PAY-184<br/>Vì sao cần sửa"]
    B["Branch feature/PAY-184-...<br/>Nơi thực hiện"]
    C["Git commits<br/>Đã sửa gì"]
    D["PR #42<br/>Ai review, trao đổi gì"]
    E["CI/build theo commit<br/>Kiểm thử nào đã chạy"]
    F["Merge vào main<br/>Quyết định tích hợp"]
    G["Release/deployment record<br/>Phiên bản chạy ở đâu"]
    A --> B --> C --> D --> F --> G
    E --> D
```

`#42` chỉ là ID giả định. Sơ đồ có chủ đích tách **bằng chứng review/CI** khỏi **bằng chứng triển khai**.

| Câu hỏi khi điều tra | Nguồn nên tra cứu | Dữ liệu cần ghi nhận |
| --- | --- | --- |
| Yêu cầu nào dẫn tới thay đổi? | Jira hoặc hệ thống quản lý công việc | Issue key, tiêu chí nghiệm thu, quyết định nghiệp vụ. |
| Ai đưa mã lên để xem xét? | PR và danh sách commit | PR ID/URL, author, source/destination. |
| Mã cụ thể nào được đề xuất? | Git commit, PR Commits/Files changed | Commit SHA, diff, tên tệp. |
| Reviewer phản đối hay chấp thuận điều gì? | PR Activity, comment, task, review status | Thảo luận, phản hồi, thời điểm, trạng thái task. |
| CI nào đã chạy? | PR build status, Bitbucket Pipelines hoặc CI ngoài | SHA được kiểm, job, kết quả, link log. |
| Ai/bao giờ hợp nhất? | PR Activity/merge details và lịch sử Git | Thời điểm merge, nhánh đích, merge strategy, commit trên đích. |
| Có thật đã phát hành không? | Release tag, build artifact, deployment log | Mã phiên bản, digest/artifact, môi trường, thời gian deploy. |

### 8.1. Liên kết Bitbucket với Jira work item

Khi Bitbucket Cloud và Jira được tích hợp đúng, nhóm có thể gắn mã issue như `PAY-184` trong **branch name**, **commit message** hoặc **PR title** để Jira hiển thị các hoạt động phát triển liên quan. Để liên kết PR đáng tin cậy, hãy đặt issue key **ngay trong title khi tạo PR**, hoặc trong commit liên quan; không chỉ đặt nó trong comment hoặc mô tả rồi kỳ vọng mọi liên kết tự sinh.

Ví dụ:

```text
Jira issue:     PAY-184
Branch:         feature/PAY-184-cart-validation
Commit message: PAY-184 Reject invalid cart quantities
PR title:       PAY-184: Reject invalid cart quantities
```

Truy vết Jira phụ thuộc cấu hình tích hợp, quyền người dùng, cách nhận diện issue key và trạng thái đồng bộ. Đặc biệt, quyền xem Jira work item **không tự cấp quyền xem repository/PR private** trong Bitbucket. Nếu link chỉ về 404/403, kiểm tra quyền cả hai hệ thống thay vì suy ra mã nguồn đã biến mất.

### 8.2. Tại sao commit SHA quan trọng?

Tên branch như `feature/PAY-184-cart-validation` có thể tiến tới commit mới sau mỗi lần push; tag cũng có thể bị di chuyển nếu chính sách cho phép. **Commit SHA** nhận diện một commit cụ thể. Khi cần chứng minh chính xác phiên bản đã review/test/merge, nên ghi SHA tương ứng ở thời điểm xét duyệt.

Ví dụ người học có thể ghi:

```text
Issue: PAY-184
PR: https://bitbucket.org/acme-eng/checkout-api/pull-requests/42
Source: feature/PAY-184-cart-validation
Destination: main
Reviewed source commit: <full SHA ở thời điểm review>
CI run: <đường dẫn đến run gắn với SHA>
Merge strategy: <chiến lược thực tế>
Destination commit after merge: <full SHA trên main>
Release/deploy reference: <mã bản phát hành hoặc deployment ID nếu có>
```

Địa chỉ và các giá trị đặt trong dấu ngoặc nhọn chỉ là mẫu minh họa; đừng bịa SHA, ID pipeline hoặc kết quả test khi ghi báo cáo thực tế.

## 9. Review, approval, task và merge checks khác nhau ra sao?

Một PR có comment “OK” chưa chắc đã có approval; một PR có approval chưa chắc đã hoàn tất task hoặc CI. Các trạng thái này cần phân biệt:

| Thành phần | Ý nghĩa | Điều cần tránh |
| --- | --- | --- |
| **Comment** | Nhận xét hoặc câu hỏi về PR/tệp/dòng mã. | Coi comment đồng nghĩa approve hoặc yêu cầu sửa đã được xử lý. |
| **Task** | Việc cụ thể cần hoàn thành để giải quyết feedback. | Đánh dấu resolved khi chưa xác minh thay đổi. |
| **Approval** | Reviewer thể hiện sự chấp thuận phiên bản PR theo trạng thái hiện tại. | Bỏ qua các commit mới sau lúc approval hoặc chính sách reset approval. |
| **Changes requested** | Reviewer yêu cầu sửa trước khi chấp nhận. | Coi đó là lỗi Git hay tự ý bỏ qua mà không thảo luận. |
| **Build status** | Kết quả chạy kiểm thử/build ở commit. | Coi build xanh là bảo đảm toàn bộ yêu cầu. |
| **Merge checks** | Điều kiện đề xuất/bắt buộc trước khi merge. | Cho rằng check luôn chặn merge trên mọi gói Bitbucket Cloud. |
| **Branch restrictions** | Giới hạn ai được push/merge ở branch/pattern. | Cho rằng quyền Write cho phép thao tác với mọi branch. |

Trong **Bitbucket Cloud**, các merge checks thông thường có thể chỉ **cảnh báo** trên gói không có tính năng cưỡng chế. Tùy chọn **Prevent a merge with unresolved merge checks** để chặn merge khi chưa đạt điều kiện thuộc **Bitbucket Premium** và phải được cấu hình. Branch restrictions cần phối hợp để tránh đường đi push trực tiếp bỏ qua PR. Ngoài ra, người tạo PR có thể tự approve, nhưng approval của chính tác giả **không được tính vào số approval tối thiểu** trong merge check tương ứng.

### 9.1. Kiểm tra CI trên đúng commit

Một tình huống thường gặp:

1. Commit `C1` đã chạy test và có kết quả xanh.
2. Reviewer yêu cầu bổ sung xử lý lỗi; tác giả push commit `C2`.
3. Trên PR vẫn có lịch sử build xanh của `C1`, nhưng `C2` đang chờ chạy hoặc đã thất bại.

Quyết định merge cần kiểm tra kết quả test của **commit mới nhất phù hợp với PR** và các điều kiện nhóm yêu cầu. Bitbucket hiển thị build status trên PR và trong danh sách Commits khi Pipelines hoặc CI tích hợp cung cấp trạng thái. Nếu dùng runner tự quản, bản chất runner chỉ là **môi trường thực thi job**, không phải người duyệt PR.

### 9.2. Dùng comment và task để lưu quyết định có chất lượng

**Ví dụ comment chưa tốt:**

> Sai rồi, sửa đi.

**Ví dụ comment có thể truy vết:**

> Tại sao hàm nhận quantity = 0? Theo PAY-184, giá trị này phải bị từ chối. Vui lòng thêm test cho 0 và -1, rồi cập nhật xử lý lỗi API.

Tác giả nên trả lời “đã sửa ở commit SHA nào, test nào bổ sung” rồi nhờ reviewer xác nhận task. Tránh comment chỉ có “done” nếu người đọc không biết đã thay đổi những gì.

## 10. Trạng thái của PR và ý nghĩa truy vết

| Trạng thái | Ý nghĩa | Cần xem thêm |
| --- | --- | --- |
| **Open** | PR vẫn đang chờ đánh giá hoặc điều kiện merge. | Diff, commit mới, reviewer, task, CI. |
| **Merged** | Đề xuất đã được hợp nhất vào nhánh đích bằng chiến lược được chọn. | Commit đích sau merge, lịch sử và deployment thực tế. |
| **Declined** | Đề xuất hiện tại bị từ chối/đóng mà không merge bằng PR đó. | Lý do decline, comment/task và có PR thay thế hay không. |

**Declined không giống với “xóa code”**: branch/commit có thể vẫn tồn tại, tùy cách dọn nhánh. Merged cũng không đồng nghĩa branch nguồn vẫn còn; khi merge có thể chọn đóng/xóa source branch nếu quy trình cho phép.

### 10.1. Merge strategy ảnh hưởng khả năng nối commit

| Chiến lược merge | Kết quả tổng quát | Lưu ý khi tra cứu lịch sử |
| --- | --- | --- |
| **Merge commit** | Giữ các commit từ feature và tạo merge commit khi cần. | Thường dễ theo dấu nhánh và các commit nguồn. |
| **Squash** | Gom thay đổi thành commit mới trên nhánh đích. | SHA các commit feature không trở thành các commit riêng trên `main`; nên giữ PR URL và SHA nguồn. |
| **Fast-forward** | Di chuyển nhánh đích tới commit mới nếu lịch sử cho phép. | Có thể không xuất hiện merge commit riêng; cần xem PR metadata. |
| **Rebase + merge/fast-forward** | Replay commit theo chiến lược của Bitbucket. | SHA có thể thay đổi do commit được tạo lại; kiểm tra SHA thực tế ở nhánh đích. |

Thao tác `git merge` hoặc `git push` trực tiếp tại máy cũng có thể đưa code vào nhánh đích nếu quyền cho phép, nhưng **không bảo đảm metadata/trạng thái PR được ghi nhận như thao tác merge trên giao diện**. Đặc biệt, một số kiểu squash thực hiện thủ công có thể để PR vẫn Open dù thay đổi đã được áp dụng trên nhánh đích. Nếu tổ chức cần truy vết quyết định qua PR, hãy thống nhất quy trình merge và tránh đường đi ngoài luồng.

### 10.2. Revert khác với xóa lịch sử

Khi phát hiện lỗi sau merge, nhóm có thể tạo thay đổi **revert** qua Git/Bitbucket rồi mở PR mới để xem xét. Revert tạo lịch sử mới nhằm đảo ngược hành vi, không có nghĩa commit cũ hoặc lịch sử review bị xóa. Bitbucket Cloud hỗ trợ thao tác **Revert** từ PR đã merge theo luồng tạo branch và PR đảo ngược.

Nên liên kết PR revert với PR gốc, issue lỗi, lý do và kết quả test để chuỗi truy vết không bị đứt.

## 11. Giới hạn: PR hỗ trợ truy vết, nhưng không phải nhật ký bất biến

Các sự kiện và bình luận trên Bitbucket có thể được chỉnh sửa/xóa tùy khả năng và quyền; người có quyền quản trị có thể thay đổi cấu hình repository; một số branch/tag có thể bị dời hoặc xóa. Do đó, **PR là đầu mối truy vết trong quy trình phát triển**, nhưng không tự bảo đảm lưu giữ bất biến cho mục đích pháp lý/kiểm toán.

Cần đặc biệt lưu ý:

- **Bình luận có thể bị xóa hoặc trở nên outdated** sau khi mã thay đổi; phải dùng Activity/diff theo commit phù hợp để đọc đúng bối cảnh.
- **Approval có thể thay đổi** khi có commit mới hoặc theo thiết lập reset; không dùng ảnh chụp của một lần approve cũ để chứng minh toàn bộ phiên bản sau đã được review.
- **PR ID không tự chứa toàn bộ artifact build**. Muốn chứng minh deploy cần build ID, artifact digest, release và deployment log.
- **Tên/email trong Git commit có thể do tác giả cấu hình**; không coi chúng một mình là xác minh danh tính. Nếu tổ chức cần bảo đảm cao hơn, dùng chính sách danh tính, xác thực và chữ ký commit phù hợp.
- **Git SHA nhận diện đối tượng Git, không nêu lý do nghiệp vụ**. Đọc commit và PR/Jira liên quan để hiểu vì sao thay đổi xảy ra.
- **Quyền xem PR phụ thuộc repository**: người có quyền Jira không tự được đọc Bitbucket private repo; hạn chế sao chép diff nhạy cảm ra kênh công khai.
- **Webhook chỉ gửi sự kiện**, không tự thay thế lưu trữ audit dài hạn; hệ thống nhận cần xác minh nguồn và xử lý idempotent/retry theo thiết kế của mình.
- **Dữ liệu CI/CD và comment có chính sách lưu giữ khác nhau** tùy sản phẩm, gói và thiết lập; nếu cần kiểm toán lâu dài, hãy thiết kế lưu trữ riêng đúng quy định.

Tách rõ **quy trình thẩm định thay đổi** (PR) và **đảm bảo tuân thủ dài hạn** (audit log, retention, evidence archive). Khi cần bằng chứng chính thức, người quản trị phải xác định nguồn, thời điểm, quyền và chính sách lưu giữ thực tế.

## 12. Thực hành tình huống: từ PAY-184 đến PR đã merge

### 12.1. Bối cảnh

Nhóm `PAYMENTS` có repository `checkout-api`. Nhánh `main` được giới hạn push trực tiếp. **An** phát triển thay đổi, **Bình** là reviewer API và **Chi** là người có quyền merge theo quy trình. Issue `PAY-184` yêu cầu từ chối quantity không hợp lệ trước khi tính tiền.

Đầu vào của bài thực hành:

- Repository giả định `acme-eng/checkout-api`, nhánh đích `main`.
- Branch nguồn `feature/PAY-184-cart-validation`.
- Tệp mã `src/checkout/validate-cart.ts` và test `test/checkout.spec.ts`.
- Một CI kiểm thử unit test, nếu nhóm đã bật Bitbucket Pipelines hoặc công cụ ngoài.

### 12.2. Thực hiện đề xuất

**Bước 1 — An chuẩn bị PR.** An ghi lại kết quả test thật, push branch và mở PR với title `PAY-184: Reject invalid cart quantities`, mô tả trước/sau và đề nghị Bình review.

**Bước 2 — Bình kiểm tra.** Bình mở **Files changed** để đọc logic, **Commits** để xem SHA, rồi tạo task “bổ sung test cho quantity = 0”. Bình đánh dấu **Changes requested** nếu cơ chế review của nhóm hỗ trợ.

**Bước 3 — An xử lý góp ý.** An bổ sung test, push commit lên cùng branch, trả lời task với SHA liên quan và yêu cầu Bình review lại. PR được cập nhật; không cần tạo PR mới chỉ vì thêm commit.

**Bước 4 — Kiểm tra CI.** Hai người xác định **commit mới nhất** của PR và mở build status tương ứng; nếu build chưa chạy hoặc lỗi, ghi rõ trạng thái thay vì báo “đã pass”.

**Bước 5 — Quyết định.** Bình approve khi đã hiểu và đồng ý với hành vi; Chi xem merge checks và quyền branch rồi merge theo chính sách. Nếu yêu cầu không còn hợp lệ, họ có thể chọn Decline và ghi lý do.

**Bước 6 — Hoàn tất truy vết.** Ghi URL PR, issue PAY-184, SHA trên nhánh đích sau merge, build liên quan và release/deploy record **nếu thực sự có**. Xóa feature branch chỉ khi không còn công việc phụ thuộc và tổ chức cho phép.

### 12.3. Bảng bằng chứng mẫu

| Giai đoạn | Minh chứng cần giữ | Ví dụ ghi nhận |
| --- | --- | --- |
| Yêu cầu | Jira issue/tiêu chí nghiệm thu | `PAY-184`: quantity phải lớn hơn 0. |
| Thực hiện | Nhánh nguồn và commit SHA | `feature/PAY-184-cart-validation`, SHA thực tế. |
| Đề xuất | PR ID, title, source/destination | PR giả định `#42` vào `main`. |
| Review | Comment/task, phản hồi, approval | Task test 0 được giải quyết, reviewer xác nhận. |
| CI | Run URL và SHA đã kiểm | Unit test ở commit mới nhất: ghi kết quả thật. |
| Tích hợp | Thời gian merge, strategy, commit đích | Ghi theo lịch sử PR/Git. |
| Phát hành | Tag, artifact và deployment record | Chỉ ghi nếu có hoạt động deploy. |

Kết quả mong đợi: người học có thể trả lời rõ **ai đề xuất, vì sao, mã nào, ai góp ý, thay đổi nào được kiểm thử, quyết định gì và đã tích hợp tới đâu**, không nhầm “đã merge” với “đã deploy”.

## 13. Các lỗi thường gặp khi dùng PR để truy vết

| Hiện tượng | Nguyên nhân phổ biến | Cách xử lý |
| --- | --- | --- |
| PR có rất nhiều thay đổi ngoài yêu cầu | Branch tạo từ sai nhánh hoặc mang commit của nhiệm vụ khác. | Đối chiếu source/destination, merge base, commits và diff trước khi gửi review. |
| Người xem không hiểu mục đích | Title/description quá chung chung. | Bổ sung issue key, hành vi trước/sau, test và rủi ro. |
| PR thiếu liên kết Jira | Tích hợp chưa đúng hoặc issue key không có trong title/commit tại lúc tạo. | Kiểm tra tích hợp; dùng key đúng ngay khi mở PR mới và trên commit/branch. |
| Reviewer đã approve nhưng PR vẫn chưa merge được | Thiếu quyền merge, còn task/CI/check hoặc branch restriction. | Kiểm tra checklist, quyền nhánh và các điều kiện của gói/cấu hình. |
| Build xanh nhưng commit cuối cùng chưa được test | Source branch có commit mới sau build. | Xem status theo SHA của commit mới nhất và chạy lại job cần thiết. |
| Comment cũ “biến mất” khỏi diff | Dòng mã đã thay đổi, comment bị đánh dấu outdated. | Xem danh sách comment outdated hoặc Activity. |
| PR declined nhưng tác giả tiếp tục push và không thấy PR cập nhật | Decline đóng đề xuất, không cập nhật theo branch mới. | Tạo PR mới từ nhánh phù hợp sau khi thống nhất tiếp tục. |
| Tìm mã sau squash bằng SHA commit feature trên main không thấy | Squash tạo commit mới trên đích. | Theo PR URL và tìm commit squash trên nhánh đích. |
| Jira hiển thị PR nhưng người nhận bấm link Bitbucket bị từ chối | Quyền Jira không cấp quyền đọc repository private. | Cấp Read đúng phạm vi hoặc chia sẻ tóm tắt phù hợp chính sách. |
| PR merged nhưng deployment chưa có | Merge và deploy là các giai đoạn riêng. | Tra cứu Pipelines, artifact, tag và deployment log. |

## 14. Checklist trước khi gửi và trước khi merge

**Đối với tác giả PR:**

- [ ] Source và destination đúng repository/branch.
- [ ] Tên và mô tả PR giải thích *vì sao*, *thay đổi gì* và *đã kiểm tra ra sao*.
- [ ] Có issue key/đường dẫn công việc liên quan khi tổ chức dùng Jira.
- [ ] Diff không lẫn mã của task khác, tệp build phát sinh hoặc secret.
- [ ] Commit message rõ nghĩa; tác giả đã xem diff và kiểm thử phù hợp.
- [ ] Đã chọn reviewer có hiểu biết về code/miền nghiệp vụ.
- [ ] Đã ghi rủi ro, ảnh hưởng API/dữ liệu và cách xử lý khi có sự cố.

**Đối với reviewer hoặc người merge:**

- [ ] Đã xem diff và commit gần nhất thay vì chỉ dựa vào review cũ.
- [ ] Comment và task quan trọng đã được giải quyết/ghi quyết định.
- [ ] Các approval phản ánh trạng thái hiện tại của PR.
- [ ] CI/build status được kiểm tra trên commit mới nhất phù hợp.
- [ ] Đã xác nhận branch restrictions, merge checks và quyền merge.
- [ ] Chiến lược merge được chọn phù hợp quy ước lịch sử và rollback.
- [ ] URL PR, commit đích sau merge và liên kết release được ghi khi cần truy vết.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `git push` lên feature branch chưa đồng nghĩa với mở pull request?  
**Đáp án:** Push chỉ cập nhật các đối tượng/tham chiếu Git trên remote; PR là đối tượng cộng tác riêng của Bitbucket với source/destination, reviewer, bình luận và trạng thái.

**Câu 2.** Một PR dự kiến đưa tính năng vào `main`. Source và destination nên là gì?  
**Đáp án:** Source là feature branch chứa thay đổi; destination là `main` hoặc nhánh tích hợp do nhóm quy định.

**Câu 3.** Reviewer bình luận “thêm test cho quantity = 0” và tác giả push thêm commit. Nên tạo PR mới không?  
**Đáp án:** Thường không. Push commit lên cùng source branch sẽ cập nhật PR; kiểm tra lại review status và CI cho commit mới.

**Câu 4.** “PR được approve” có đủ để kết luận đã merge không?  
**Đáp án:** Không. Approval là một phần của review; merge còn phụ thuộc quyền, trạng thái, branch restrictions và merge checks.

**Câu 5.** Nhóm muốn chặn merge khi còn task hoặc build chưa pass. Merge checks mặc định có luôn chặn được không?  
**Đáp án:** Không. Trên Bitbucket Cloud, điều kiện có thể chỉ cảnh báo; chức năng cưỡng chế check cần gói/cấu hình hỗ trợ, ví dụ Premium và bật tùy chọn ngăn merge khi check chưa đạt.

**Câu 6.** PR đã merge theo Squash. Vì sao SHA commit nguồn có thể không xuất hiện riêng trên `main`?  
**Đáp án:** Squash tạo commit mới gộp thay đổi, nên tra cứu cần kết hợp PR metadata với SHA commit đích.

**Câu 7.** Tại sao chỉ đặt issue key trong comment hoặc sửa PR title sau khi tạo có thể không tạo liên kết Jira như mong đợi?  
**Đáp án:** Việc nhận diện liên kết có thể diễn ra khi tạo PR và dựa vào title hoặc commit chứa issue key; cần tích hợp đúng và đặt key từ đầu.

**Câu 8.** PR bị Declined, các branch đã tự bị xóa chưa?  
**Đáp án:** Chưa. Decline không làm thay đổi source/destination branch; comment/task của PR declined vẫn được giữ, nhưng muốn đề xuất lại phải tạo PR mới.

**Câu 9.** Một build xanh của commit `C1` có đủ chứng minh commit `C2` mới push đã đạt CI không?  
**Đáp án:** Không. Phải xem build status của đúng commit mới nhất và các kiểm tra cần thiết.

**Câu 10.** PR có thể cung cấp bằng chứng deploy production không?  
**Đáp án:** PR cho biết đề xuất và kết quả hợp nhất; phải đối chiếu release artifact, tag, pipeline và deployment record để xác định phiên bản đang chạy.

**Câu 11.** Một người thấy PR trong Jira nhưng không đọc được diff ở Bitbucket private repository. Nguyên nhân có thể là gì?  
**Đáp án:** Jira và Bitbucket có mô hình quyền riêng; quyền xem issue không tự cấp quyền Read trên repository Bitbucket.

**Câu 12.** Khi điều tra lỗi sáu tháng sau, vì sao cần lưu commit SHA bên cạnh link PR?  
**Đáp án:** Branch và diff hiện hành có thể thay đổi; SHA giúp xác định phiên bản mã cụ thể đã được xem hoặc kiểm thử tại thời điểm nhất định.

## 16. Ghi nhớ

**Pull request là đề nghị tích hợp mã có bằng chứng và thảo luận**, giúp nhóm đi từ “có commit mới” sang “hiểu thay đổi, đánh giá rủi ro và ghi nhận quyết định”. Muốn truy vết tốt, hãy kết nối **issue → branch/commit → PR → review/task → CI theo SHA → merge → release/deploy**. PR là mắt xích quan trọng của quy trình cộng tác trên Bitbucket, nhưng cần thêm dữ liệu Git, Jira, Pipelines và hệ thống phát hành để trả lời trọn vẹn những gì đã thay đổi và khi nào thay đổi thực sự được đưa vào sử dụng.

### Tài liệu tham khảo chính thức

- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/): tạo PR, source/destination, title/description và reviewer.
- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): diff, comments, tasks, activity, approvals và commit review.
- [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/): ý nghĩa cộng tác và review.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): merge checks và khả năng cưỡng chế trên Premium.
- [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/): build statuses theo commit.
- [Atlassian — Decline a pull request](https://support.atlassian.com/bitbucket-cloud/docs/decline-a-pull-request/): trạng thái declined và việc giữ lại comments/tasks.
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/): chiến lược merge và tác động lên lịch sử commit.
- [Atlassian — Integrate Bitbucket and Jira](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-cloud-and-jira-together/): liên kết work item và hoạt động phát triển.
- [Atlassian — Jira issue keys do not show on Pull Request Jira tab](https://support.atlassian.com/bitbucket-cloud/kb/jira-issue-keys-do-not-show-on-pull-request-jira-tab/): các điều kiện nhận diện key khi tạo PR.
- [Atlassian — Why can I not see the Bitbucket repository while I can see commit and pull request information in Jira?](https://support.atlassian.com/bitbucket-cloud/kb/why-can-i-not-see-the-bitbucket-repository-while-i-can-see-commit-and-pull-request-information-in-jira/): quyền Jira và Bitbucket là độc lập.
