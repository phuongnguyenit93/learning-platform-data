# Sử dụng pull request nháp và chuyển sang sẵn sàng rà soát

Khi phát triển một tính năng lớn, lập trình viên có thể muốn chia sẻ sớm hướng triển khai nhưng chưa muốn đồng đội hiểu rằng mã đã sẵn sàng để merge. **Draft pull request (pull request nháp)** giúp phân biệt rõ **“đang thực hiện / cần góp ý sớm”** với **“đã sẵn sàng để review chính thức”** trong Bitbucket. Nhờ đó nhóm có thể cộng tác trên cùng một nhánh, theo dõi diff và CI, đồng thời ngăn việc merge một PR nháp do nhầm lẫn.

Đây là bài học thuộc chương **Pull request** của mô-đun **COLLABORATION_BITBUCKET**, liên kết quy trình tạo và rà soát PR với workspace, repository Git, phân quyền, branch, code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật phục vụ phát triển và phát hành theo nhóm. Trọng tâm là **Bitbucket Cloud**; phần riêng giải thích khác biệt của **Bitbucket Data Center**.

> **Quy tắc cốt lõi:** **Draft** cho biết PR *chưa sẵn sàng để merge*. **Mark as ready** chỉ chuyển trạng thái sẵn sàng review; nó **không tự phê duyệt, không tự chạy thành công mọi test và không tự merge** PR.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích ý nghĩa của trạng thái **Draft** và **Ready for review**; phân biệt chúng với trạng thái vòng đời PR như **Open**, **Merged** và **Declined**.
2. Tạo một **draft PR** từ nhánh tính năng trên Bitbucket Cloud; xác minh source, destination, diff và commits.
3. Tiếp tục push commit, nhận phản hồi sớm và quản lý reviewer trong giai đoạn nháp.
4. Đánh giá một checklist kỹ thuật trước khi chọn **Mark as ready**.
5. Chuyển PR thường trở lại **Draft** khi xuất hiện công việc chưa hoàn tất.
6. Nhận diện khác biệt giao diện và thông báo reviewer trên Bitbucket Data Center.
7. Theo dõi tác động đối với merge checks, CI/CD, webhook và tự động hóa mà không coi draft là cơ chế bảo vệ mã duy nhất.

## 2. Hiểu đúng trạng thái của một pull request

Trong Bitbucket, một **pull request (PR)** đề xuất hợp nhất thay đổi từ **source branch** vào **destination branch**. PR có thể chứa mô tả, diff, danh sách commit, reviewer, bình luận, nhiệm vụ review và kết quả build.

**Có hai khía cạnh trạng thái khác nhau:**

| Khía cạnh | Giá trị/khái niệm | Ý nghĩa |
| --- | --- | --- |
| Vòng đời PR | **Open** | PR chưa được merge hoặc decline; vẫn đang được xử lý |
| Vòng đời PR | **Merged** | Các thay đổi đã được hợp nhất theo quy trình |
| Vòng đời PR | **Declined** | PR bị từ chối/đóng mà không merge |
| Mức sẵn sàng | **Draft** | PR còn đang thực hiện; Bitbucket không cho merge khi vẫn là draft |
| Mức sẵn sàng | **Ready for review** | PR sẵn sàng cho quy trình review/merge thông thường, nhưng vẫn phải đáp ứng quyền và merge checks |

Một draft PR thường vẫn là PR có vòng đời **Open** nhưng có thuộc tính **draft = true**. Khi chọn **Mark as ready**, thuộc tính draft chuyển thành **false**; PR không vì vậy tự trở thành **Merged**.

### Sơ đồ vòng đời

~~~mermaid
flowchart TD
    A["Push branch tính năng"] --> B{"Mở PR ở trạng thái nào?"}
    B -->|Chưa hoàn chỉnh| D["Open + Draft"]
    B -->|Đã sẵn sàng| R["Open + Ready for review"]
    D --> C["Tiếp tục code, comment, kiểm thử"]
    C --> D
    D -->|Mark as ready| R
    R -->|Cần làm tiếp| D
    R --> G["Review + CI + merge checks"]
    G -->|Chưa đạt| H["Sửa code / yêu cầu thay đổi"]
    H --> R
    G -->|Đạt và được phép merge| M["Merged"]
    D -->|Dừng công việc| X["Declined"]
    R -->|Hủy đề xuất| X
~~~

**Draft không phải một loại Git branch mới**: thao tác đánh dấu draft/ready chỉ đổi dữ liệu của PR trên Bitbucket. Nó không đổi nhánh nguồn, nhánh đích, commit SHA hay nội dung Git history. Cũng không nên dùng mỗi tiền tố **`WIP:`** trong tiêu đề để giả định có cùng cơ chế chặn merge như draft chính thức.

## 3. Khi nào nên tạo draft, khi nào nên tạo PR thường?

| Tình huống | Nên chọn | Vì sao |
| --- | --- | --- |
| Đã có giải pháp sơ bộ nhưng thiếu test | **Draft** | Chia sẻ hướng code mà chưa khuyến khích merge |
| Cần kiến trúc sư xem sớm API mới | **Draft** | Có thể nhận góp ý trước khi hoàn thiện |
| Thay đổi lớn được chia thành nhiều commit | **Draft** | Giữ ngữ cảnh thảo luận và cập nhật thêm commit |
| Thay đổi đã đạt yêu cầu review, test và mô tả | **Ready for review** | Đưa vào luồng review chính thức |
| Reviewer phát hiện yêu cầu lớn chưa hoàn thành | **Mark as draft** nếu phù hợp | Báo rõ PR quay lại giai đoạn đang làm |
| Muốn giữ bí mật thay đổi với mọi thành viên repo | **Không dùng Draft như giải pháp bảo mật** | Người có quyền repo vẫn có thể nhìn thấy PR/branch theo quyền |
| Không còn muốn tiếp tục PR | **Decline** theo quy trình | Đây là kết thúc đề xuất, khác tạm chuyển về nháp |

**Draft không thay thế quyền truy cập**. Với repository private, nhóm vẫn phải quản lý Read/Write/Admin, branch restrictions và quyền vào project/workspace. Với repository public, draft **không biến nội dung thành private**.

## 4. Chuẩn bị nhánh và quyền trước khi mở draft

Giả sử nhóm sử dụng repository private `team-commerce/checkout-api`, nhánh đích `main` và nhánh tính năng `feature/APP-142-discount`. Người phát triển có quyền push lên nhánh feature nhưng không được push trực tiếp lên `main`.

**Trước khi tạo PR:**

1. Xác nhận đúng **workspace**, **repository** và nhánh đích. Trong fork workflow, source và destination có thể thuộc **hai repository khác nhau**.
2. Đảm bảo code đang ở **source branch** và đã push ít nhất phần thay đổi cần thảo luận lên Bitbucket.
3. Kiểm tra diff không chứa file ngoài phạm vi, credential, secret, dữ liệu cá nhân hoặc file generated lớn không cần thiết.
4. Đặt tiêu đề/tóm tắt mô tả *đã làm gì*, *chưa làm gì* và *muốn được góp ý phần nào*.
5. Xác định reviewer cần phản hồi sớm; không nhất thiết mời cả nhóm ngay từ đầu.

Ví dụ lệnh kiểm tra trên bản clone:

~~~bash
# Xác nhận remote và nhánh đang làm việc
git remote -v
git status --short --branch
git branch --show-current

# Cập nhật refs mà không tự merge vào local branch hiện hành
git fetch origin

# Xem các commit riêng của feature
git log --oneline origin/main..HEAD

# Xem thay đổi của feature từ merge base so với main
git diff --stat origin/main...HEAD
git diff origin/main...HEAD

# Publish nhánh feature nếu đã có quyền và đã xem diff
git push -u origin feature/APP-142-discount
~~~

**Không chạy `git push origin main` để tạo draft PR.** PR cần nhánh nguồn riêng với nhánh đích và những thay đổi có thể đối chiếu. Nếu repository dùng `develop` thay cho `main`, thay tên nhánh đích theo quy trình thật của nhóm. Khi làm việc trên fork, cấu hình remote có thể khác; luôn kiểm tra `git remote -v`.

## 5. Tạo draft pull request trên Bitbucket Cloud

### 5.1. Thao tác trên giao diện

Theo hướng dẫn chính thức của Atlassian:

1. Mở repository `checkout-api` trong đúng workspace trên **Bitbucket Cloud**.
2. Chọn **Create → Pull request** trong mục **This repository**.
3. Tại **Source**, chọn repository và branch chứa thay đổi: `feature/APP-142-discount`.
4. Tại **Destination**, chọn repository/branch dự kiến merge vào, ví dụ `main`.
5. Viết **Title** và **Description**. Mô tả nên nói rõ đây là công việc nháp, mức độ hoàn thiện và loại góp ý mong muốn.
6. Tại **Reviewers**, có thể chọn người muốn nhận góp ý; cũng có thể **để trống** và thêm sau.
7. Kiểm tra **Diff** và **Commits** để chắc chắn PR không chứa thay đổi ngoài nhiệm vụ.
8. Chọn **Create as draft**, **không chọn Create pull request** nếu muốn tạo nháp.
9. Mở lại PR, xác nhận có dấu/trạng thái **Draft** và chưa thể merge.

Sau bước 8, bạn đã có một PR nháp có số định danh/đường dẫn riêng để gắn vào ticket Jira hoặc thông báo thủ công cho người cần hỗ trợ. Việc tạo draft không tự sửa nội dung của source branch.

### 5.2. Mẫu tiêu đề và mô tả phù hợp

~~~markdown
Tiêu đề: APP-142: hỗ trợ tính mã giảm giá theo đơn hàng

## Mục đích
Cho phép checkout kiểm tra mã giảm giá trước khi tính tổng thanh toán.

## Đã hoàn thành
- Bổ sung hàm kiểm tra coupon.
- Thêm unit test cho mã hợp lệ.
- Chuẩn bị giao diện API.

## Chưa hoàn thành
- Chưa xử lý đủ các trường hợp coupon hết hạn.
- Chưa bổ sung integration test với payment service.
- Tài liệu API còn cập nhật.

## Cần góp ý sớm
- Quy tắc làm tròn giá trị khuyến mãi.
- Thiết kế lỗi trả về khi coupon không hợp lệ.

## Điều kiện để Mark as ready
- Unit/integration test đạt.
- Không còn TODO ảnh hưởng hành vi chính.
- Mô tả rủi ro và kế hoạch rollback được cập nhật.
~~~

Mẫu này giúp reviewer hiểu chính xác *điều gì đang được xin góp ý* và *điều gì chưa phải kết quả cuối*. Tránh chỉ đặt tiêu đề “WIP” nhưng không có mô tả; người nhận sẽ khó biết cách hỗ trợ.

## 6. Trong giai đoạn Draft: tiếp tục code và nhận góp ý

### 6.1. Push commit mới sẽ cập nhật PR

Draft PR vẫn gắn với source branch. Khi bạn tiếp tục sửa và push commit vào branch đó, phần **Commits/Diff** của PR sẽ được cập nhật theo cách Bitbucket xử lý PR thông thường.

~~~bash
# Đứng trên đúng feature branch
git switch feature/APP-142-discount

# Sửa code trong editor, sau đó xem thay đổi
git status --short
git add src/discount.ts tests/discount.test.ts
git diff --cached

git commit -m "test: cover expired discount codes"
git push origin feature/APP-142-discount
~~~

Các đường dẫn ví dụ phải thay bằng tệp có thật trong project. Không chạy `git add .` một cách thiếu kiểm soát nếu workspace có nhiều tệp tạm. Draft **không tự lưu thay đổi chưa commit** từ máy người dùng; chỉ nội dung đã push lên Bitbucket mới hiện ra trong PR.

### 6.2. Review nháp vẫn được hỗ trợ

Bitbucket cho phép reviewer của draft **xem code, bình luận, approve hoặc request changes** theo cơ chế review. Bạn có thể yêu cầu một reviewer tập trung vào kiến trúc hoặc xử lý lỗi thay vì duyệt toàn bộ ngay.

Trong draft, hãy:

- Gắn bình luận vào dòng code hoặc tệp thay đổi.
- Tạo task rõ ràng cho việc chưa hoàn tất.
- Giải quyết phản hồi và cập nhật lại mô tả checklist.
- Theo dõi CI và build status cho mỗi commit mới.
- Xem lại reviewer mặc định/code owners trước khi chuyển ready.

**Quan trọng:** Trạng thái approve/request changes đã ghi trên draft **được giữ khi chuyển sang Ready** theo tài liệu Atlassian. Nhưng nếu có commit mới hoặc chính sách reset approvals của repo, kết quả duyệt có thể được tính lại hoặc cần review lại. Không dựa vào approval sớm để bỏ qua kiểm tra trên **commit cuối**.

### 6.3. Cơ chế thông báo trên Cloud

Theo tài liệu **Draft pull requests – Bitbucket Cloud**, reviewer được thêm vào draft **không nhận email mời review ngay khi tạo draft**; họ được thông báo khi tác giả chọn **Mark as ready**. Vì vậy:

- Nếu thực sự muốn **góp ý sớm**, đừng chỉ thêm reviewer rồi chờ email tự động: hãy chia sẻ **liên kết draft** bằng kênh nhóm đã thống nhất.
- Dù email mời review được trì hoãn, draft **không phải chế độ im lặng tuyệt đối**; thông báo từ comment, webhook, ứng dụng liên kết hoặc thay đổi theo dõi có thể có quy tắc khác.
- Không dùng draft để che một thay đổi bảo mật khỏi những người đã có quyền truy cập repository.

## 7. Khi nào một draft đủ điều kiện “sẵn sàng rà soát”?

**Mark as ready** nên là một cam kết về *chất lượng đầu vào review*, không phải việc “đã hết giờ làm” hoặc “cứ gửi cho reviewer”.

| Tiêu chí | Cách kiểm tra | Kỳ vọng trước Mark as ready |
| --- | --- | --- |
| Phạm vi thay đổi | Đọc **Diff**, tên file và danh sách commit | Chỉ có thay đổi thuộc nhiệm vụ |
| Logic chính | Unit/integration test hoặc kiểm thử thủ công có ghi nhận | Luồng chức năng chính hoạt động |
| Trạng thái CI | Pipelines/Jenkins/Bamboo và build status | Các bước kiểm tra bắt buộc đạt |
| Chất lượng mã | Lint, format, kiểm tra lỗi, code scan nếu có | Không còn lỗi chặn review |
| Bảo mật | Rà secret, token, dữ liệu thật, quyền và dependency | Không có bí mật hoặc dữ liệu cấm trong patch |
| Kiến trúc/API | Mô tả quyết định và trade-off | Reviewer hiểu lý do lựa chọn |
| Tài liệu và test | README/API note, test cases, migration nếu cần | Có đủ bằng chứng để đánh giá |
| Phạm vi rollout | Config/deployment/feature flag/rollback | Rủi ro được xác định |
| Reviewer | Người phụ trách/code owners/default reviewers | Đúng người có đủ thông tin |
| Nhánh đích | Source và destination, tình trạng behind/conflict | Không chọn nhầm base, xử lý xung đột cần thiết |

**Không cần tất cả công việc đều hoàn mỹ** mới có thể xin review: đây là một **ngưỡng kỹ thuật và quy trình do nhóm đặt ra**. Ví dụ nhóm có thể cho phép Ready khi một vài task tài liệu không chặn merge vẫn đang mở, miễn các kiểm tra bắt buộc được hiển thị rõ và xử lý trước merge.

### Checklist tác giả trước khi nhấn Ready

~~~text
[ ] Source branch đúng và đã push commit cuối cần review.
[ ] Destination branch đúng với nhánh dự kiến merge.
[ ] Không còn debug log, secret, file tạm hoặc thay đổi ngoài phạm vi.
[ ] Diff và commit list đã được tự review.
[ ] Unit/integration test và CI yêu cầu đạt hoặc có giải trình được duyệt.
[ ] Đã ghi rủi ro, thay đổi API/DB và cách rollback nếu cần.
[ ] PR description, tài liệu và liên kết ticket được cập nhật.
[ ] Đã giải quyết hoặc phân loại các task/bình luận từ review sớm.
[ ] Reviewer/code owners đã đầy đủ.
[ ] Người nhận biết phần nào cần review và tiêu chí hoàn thành.
~~~

## 8. Chuyển draft PR sang Ready for review trên Cloud

### 8.1. Thao tác

1. Mở **draft PR** cần chuyển đổi.
2. Xác nhận trạng thái **Draft**, kiểm tra lại nhánh nguồn/đích và commit gần nhất.
3. Chỉnh sửa **Description** để bỏ các thông tin “chưa hoàn thành” đã được giải quyết, ghi test/CI và rủi ro.
4. Kiểm tra trường **Reviewers**; thêm reviewer phù hợp hoặc sử dụng các nút quick add cho **Default reviewers/Code owners** khi có cấu hình.
5. Chọn **Mark as ready**.
6. Kiểm tra dấu Draft không còn, phần **Activity** ghi sự kiện **Ready for review** và email thông báo đến các reviewer đã thêm theo quy tắc Cloud.
7. Theo dõi phản hồi review, build status và merge checks như một PR thông thường.

**Kết quả:** PR trở nên *đủ điều kiện được xét merge*; nhưng chỉ được merge khi **quyền**, **tình trạng conflict**, **approval**, **build** và **merge checks** thực tế cho phép. **Không tự merge** sau nút Mark as ready.

### 8.2. Điều gì không thay đổi khi Mark as ready?

- Không tạo Git commit mới.
- Không thay đổi nội dung hay tên source branch/destination branch.
- Không tự sửa conflict, test lỗi hoặc task review.
- Không thay đổi quyền repository của reviewer hoặc tác giả.
- Không tự triển khai code lên production.
- Không reset tất cả lịch sử comment/review; các trạng thái reviewer trước đó được bảo toàn theo chính sách Atlassian, với lưu ý về reset do commit mới/merge checks.

## 9. Chuyển PR thường trở lại Draft

Có những PR đã chuyển Ready nhưng sau đó phát hiện lỗi kiến trúc, yêu cầu sản phẩm thay đổi hoặc cần thêm migration. Thay vì để nhóm hiểu nhầm PR vẫn có thể merge, tác giả có thể đưa nó trở lại trạng thái nháp.

Trên Bitbucket Cloud:

1. Mở PR ở trạng thái Ready và xác minh chưa bị merged/declined.
2. Mở **menu hành động (…) của PR**.
3. Chọn **Mark as draft**.
4. Kiểm tra nhãn **Draft** xuất hiện lại và mục **Activity** ghi thay đổi **Draft**.
5. Cập nhật mô tả **việc còn thiếu**; tiếp tục commit và kiểm thử.
6. Khi hoàn thành, dùng **Mark as ready** một lần nữa.

Chuyển Ready → Draft **không xóa PR** và không làm mất bình luận đã có. Khi PR quay lại Draft, khả năng merge bị chặn. Không dùng **Decline** như cách “tạm lưu nháp”: Decline là một trạng thái vòng đời khác; việc khôi phục/mở lại phụ thuộc chính sách/nền tảng và có thể cần tạo PR mới.

**Phân biệt với yêu cầu sửa từ reviewer:** một reviewer chọn **Request changes** không tự đồng nghĩa tác giả đã chuyển PR thành Draft. Nhóm cần thống nhất lúc nào phải đổi trạng thái và lúc nào chỉ cập nhật commit rồi tiếp tục review.

## 10. Khác biệt khi sử dụng Bitbucket Data Center

Atlassian hỗ trợ **draft PR từ Bitbucket Data Center 8.18 trở lên**. Instance cũ hơn cần kiểm tra khả năng sản phẩm hoặc kế hoạch nâng cấp; đặt “WIP” trong tiêu đề không thay thế chức năng chặn merge của draft.

### 10.1. Tạo draft trên Data Center

1. Mở đúng **instance → project → repository**.
2. Chọn **Create pull request** từ thanh bên hoặc trang **Pull requests**.
3. Chọn **source branch/tag** và **destination branch**, xem **Diff/Commits**, chọn **Continue** khi giao diện yêu cầu.
4. Nhập tiêu đề và mô tả.
5. Thêm **reviewer cá nhân hoặc reviewer group** nếu cần, hoặc để trống để mời sau.
6. Chọn **Create as draft**; kiểm tra dấu **DRAFT** trên PR.
7. Khi sẵn sàng, chọn **Mark as ready** trên trang PR; nếu muốn quay lại nháp, dùng **menu (…) → Mark as draft**.

Nút, vị trí và quyền có thể khác theo phiên bản Data Center và plugin tại instance. Trong Data Center, nhánh đích và quyền merge còn chịu cấu hình project/repository và chính sách quản trị của doanh nghiệp.

### 10.2. Khác biệt về thông báo và danh sách draft

| Tình huống | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Tạo draft | **Create → Pull request → Create as draft** | **Create pull request → Create as draft** |
| Reviewer được thêm lúc tạo draft | Theo tài liệu Cloud, email mời review **chờ đến Mark as ready** | Theo tài liệu Data Center, reviewer được thêm **nhận email về draft** |
| Chuyển sang sẵn sàng | **Mark as ready** | **Mark as ready** |
| Chuyển PR thường sang draft | **Menu (…) → Mark as draft** | **Menu (…) → Mark as draft** |
| Merge khi đang Draft | **Không đủ điều kiện merge** | **Không đủ điều kiện merge** |
| Tìm draft trong danh sách | **Pull requests → Status filter → Draft** | **Pull requests → Show drafts** |
| Hỗ trợ tính năng | Theo chức năng Cloud đang cung cấp | Có từ **Data Center 8.18** |

**Lưu ý:** email còn phụ thuộc cấu hình mail, quyền người nhận và notification preferences. Bảng mô tả hành vi chuẩn trong tài liệu Atlassian, không phải lời bảo đảm mọi môi trường đều gửi email thành công. Data Center có thể gắn thêm reviewer theo **default reviewers/code owners**, vì vậy phải xem trường Reviewers trước khi tạo draft nếu không muốn cả nhóm nhận thông báo sớm.

## 11. Reviewer, approval và merge checks: ba việc riêng biệt

Trước khi merge một PR Ready, nhóm cần phân biệt:

- **Ready for review**: tác giả thông báo PR đã đủ điều kiện để reviewer xem xét.
- **Approval / Request changes**: reviewer đưa ra quyết định review ở thời điểm đang xem.
- **Merge checks**: quy tắc kỹ thuật/quản trị kiểm soát việc merge, chẳng hạn tối thiểu số approvals, build thành công, không còn task chặn, nhánh không quá cũ.

| Trạng thái PR | Có thể bình luận/review? | Có thể merge? | Có tự đáp ứng merge checks? |
| --- | --- | --- | --- |
| Open + Draft | **Có**, có thể approve/request changes | **Không** khi còn Draft | **Không** |
| Open + Ready | **Có** | Chỉ nếu quyền/kiểm tra cho phép | **Không** |
| Merged | Chủ yếu theo dõi lịch sử | Đã merge | Không còn là ứng viên merge |
| Declined | Theo dõi lịch sử | Không | Không còn là ứng viên merge |

**Tương tác với approval:**

1. Reviewer có thể approve draft để cho tác giả biết một phần giải pháp đã ổn.
2. Khi chuyển draft → ready, approval đã có được giữ theo tài liệu draft PR.
3. Nếu tác giả push commit mới, cấu hình merge checks có thể yêu cầu approval lại hoặc reset approvals; xem trạng thái trên **commit cuối**.
4. Một PR Ready với approvals đầy đủ nhưng build cuối thất bại vẫn **không nên merge**, và có thể bị chặn nếu merge check được enforce.

Trong **Bitbucket Cloud**, các merge checks cơ bản có thể được cấu hình ở mức **cảnh báo/gợi ý** tùy gói; khả năng **bắt buộc không cho merge khi checks chưa đạt** thuộc tính năng Premium theo tài liệu Atlassian. Đừng hiểu nút **Mark as ready** là cách bypass merge checks hoặc quyền của nhánh `main`.

## 12. Bitbucket Pipelines, runner và CI trong giai đoạn Draft

### 12.1. Draft không đồng nghĩa “CI sẽ không chạy”

Việc tạo PR nháp không tự vô hiệu hóa mọi trigger CI. Với **Bitbucket Pipelines**, job được xét chạy theo cấu hình trong `bitbucket-pipelines.yml` và các sự kiện/điều kiện mà Pipelines hỗ trợ; với **Jenkins/Bamboo**, hành vi do webhook, polling và cấu hình job quyết định. Atlassian Data Center nêu rõ **Bamboo có thể build draft PR như PR thường**.

Ví dụ pipeline dùng cho nhánh và PR trên Bitbucket Cloud:

~~~yaml
image: node:22

pipelines:
  branches:
    'feature/*':
      - step:
          name: Unit tests on feature branches
          script:
            - npm ci
            - npm test

  pull-requests:
    '**':
      - step:
          name: Pull request validation
          script:
            - npm ci
            - npm test
~~~

Mẫu này chỉ minh họa một dự án Node.js có `package-lock.json` và script `npm test`; không phải bảo đảm chạy trong mọi repository. Cấu hình **không có điều kiện kiểm tra draft**. Nếu PR là Draft nhưng trigger PR khớp, đừng giả định bước kiểm thử sẽ tự bỏ qua.

### 12.2. Phân loại job phù hợp theo trạng thái

Một thiết kế tốt thường tách:

| Loại job | Giai đoạn Draft | Giai đoạn Ready |
| --- | --- | --- |
| Lint, unit test, static analysis | **Nên chạy sớm** để nhận lỗi nhanh | **Tiếp tục kiểm tra** trên commit cuối |
| Integration/contract test | Chạy nếu có tài nguyên và phạm vi phù hợp | Cần kết quả theo chính sách trước merge |
| Security scan | **Không nên bỏ qua chỉ vì draft** | Phải đạt yêu cầu bảo mật |
| Deploy preview/ephemeral environment | Có thể chạy theo chính sách và môi trường cô lập | Có thể dùng cho review |
| Deploy production | **Không được chỉ dựa vào nhãn Draft/Ready** | Cần approval, permission và điều kiện deploy riêng |

**Runner** tự lưu trữ chỉ là môi trường chạy job. Runner không tự hiểu draft là một ranh giới bảo mật và không tự cấp quyền merge. Với PR từ fork hoặc nguồn không tin cậy, bảo vệ token, secret, deployment variables và quyền truy cập hạ tầng theo cơ chế riêng; không cấp credential production cho bước chạy mã chưa được tin cậy.

## 13. Webhook, bot và REST API khi trạng thái Draft thay đổi

Nếu tổ chức dùng bot gửi thông báo Slack, dashboard PR hoặc pipeline điều phối bên ngoài, cần phân biệt rõ **PR được tạo/cập nhật** với **PR đã được phép merge**.

Theo tài liệu sự kiện của Bitbucket Cloud:

- Webhook `pullrequest:created` cho biết một PR được tạo.
- Webhook `pullrequest:updated` cho biết PR có cập nhật.
- Đối tượng `pullrequest` có thuộc tính boolean **`draft`** và **`state`**.
- `draft: true` nghĩa là PR đang nháp; `draft: false` nghĩa là không phải nháp. Trường `state` phản ánh vòng đời như `OPEN`, `MERGED`, `DECLINED`.

Minh họa **cấu trúc rút gọn** của dữ liệu mà bot có thể xử lý (không phải toàn bộ payload webhook thực tế):

~~~json
{
  "event_key": "pullrequest:updated",
  "pullrequest": {
    "id": 42,
    "title": "APP-142: hỗ trợ mã giảm giá",
    "state": "OPEN",
    "draft": false,
    "source": {"branch": {"name": "feature/APP-142-discount"}},
    "destination": {"branch": {"name": "main"}}
  }
}
~~~

**Lưu ý về schema:** trên Bitbucket Cloud, event key thường được truyền qua header webhook (ví dụ `X-Event-Key`), không bắt buộc là field `event_key` trong body; ví dụ chỉ mô tả dữ liệu quan tâm. Không tự dựng webhook parser theo ví dụ rút gọn mà bỏ qua schema chính thức.

### Logic kiểm tra trạng thái cho một bot

~~~text
Nhận sự kiện pullrequest:created / pullrequest:updated
  -> Kiểm tra chữ ký/xác thực webhook theo cơ chế mà tích hợp hỗ trợ
  -> Xác định repository, PR id và trạng thái hiện tại
  -> Nếu PR state != OPEN: không bắt đầu review mới
  -> Nếu draft == true: ghi nhận WIP, không đánh dấu ready
  -> Nếu draft == false: xem xét enqueue review/checks theo policy
  -> Trước hành động quan trọng: đọc lại trạng thái PR bằng API
  -> Chỉ hệ thống merge có quyền và checks hợp lệ mới được merge
~~~

**Không dựa hoàn toàn vào một event đến một lần**: webhook có thể được gửi lại, đến trễ, bị thiếu hoặc các event cập nhật không nhất thiết chỉ phản ánh đổi draft. Bot nên xử lý **idempotent**, so sánh trạng thái hiện tại của PR và sử dụng API/đường xác thực phù hợp.

Với **Data Center**, Atlassian mô tả các webhook được cập nhật để biểu thị draft/ready và các sự kiện audit cho việc tạo/chuyển đổi draft. **Không giả định event key/schema Data Center giống Cloud**; hãy dùng tài liệu dành riêng cho phiên bản instance.

## 14. Ví dụ quy trình đầy đủ của một sprint

**Bối cảnh:** Nhóm Checkout của workspace `team-commerce` phát triển `feature/APP-142-discount` trên repository `checkout-api`. Quy tắc nhóm:

- Nhánh đích là `main`, có branch restrictions.
- PR yêu cầu **hai reviewer** và build cuối thành công trước merge.
- Pipeline có unit test, integration test và kiểm tra bảo mật.
- Chỉ release maintainer được triển khai production.

### Ngày 1: bắt đầu tính năng và mở draft

Lập trình viên tạo branch từ `main` và push một phần logic:

~~~bash
git fetch origin
git switch -c feature/APP-142-discount origin/main

# Sửa file trong editor; commit chỉ các file liên quan
git add src/discount.ts
git commit -m "feat: introduce discount calculation"
git push -u origin feature/APP-142-discount
~~~

Trong Bitbucket, lập trình viên chọn **Create → Pull request**, source = `feature/APP-142-discount`, destination = `main`, ghi phần “chưa hoàn tất” và chọn **Create as draft**. Người phụ trách API được gửi **link trực tiếp** để góp ý sớm; nhóm không xem đây là PR đã sẵn sàng merge.

### Ngày 2: nhận góp ý và hoàn thành kiểm thử

Reviewer chỉ ra lỗi làm tròn giá; tác giả cập nhật code, bổ sung test:

~~~bash
git switch feature/APP-142-discount
git add src/discount.ts tests/discount.test.ts
git diff --cached
git commit -m "fix: handle discount rounding and expiry"
git push origin feature/APP-142-discount
~~~

Lập trình viên kiểm tra **Diff**, **Commits**, pipeline, giải quyết task kỹ thuật và cập nhật mô tả rủi ro. Dù một reviewer đã approve ý tưởng ở giai đoạn draft, nhóm vẫn yêu cầu kiểm tra **commit cuối**.

### Ngày 3: chuyển ready và hoàn tất review

1. Đối chiếu checklist ở mục 7.
2. Thêm hai reviewer chính thức; kiểm tra code owners/default reviewers.
3. Chọn **Mark as ready**.
4. Reviewer nhận thông báo theo quy tắc Cloud; kiểm tra code và yêu cầu sửa nếu phát hiện lỗi.
5. Build cuối đạt; đủ approvals và không còn blocking task theo chính sách.
6. Người có quyền merge thực hiện **Merge**; CI/CD chỉ triển khai theo luồng release đã phê duyệt.

**Nếu integration test thất bại sau khi Ready:** tác giả có thể chọn **Mark as draft** nếu cần thay đổi lớn, hoặc giữ Ready để sửa theo yêu cầu review tùy quy ước nhóm. Trong cả hai trường hợp, không bypass merge checks để đưa mã lỗi vào `main`.

## 15. Sự cố thường gặp và hướng xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không tìm thấy draft trong trang Pull requests | Bộ lọc danh sách ẩn draft theo mặc định | Cloud: **Status → Draft**; Data Center: **Show drafts** |
| Chỉ thấy nút Create pull request, không thấy Create as draft | Sai màn hình, phiên bản/nền tảng không hỗ trợ hoặc quyền/giao diện khác | Kiểm tra trang tạo PR, phiên bản Data Center và tài liệu hiện hành |
| Người được thêm làm reviewer không nhận email ngay | **Cloud** trì hoãn email mời review tới lúc **Mark as ready** | Nếu cần góp ý sớm, chia sẻ liên kết draft có chủ đích |
| Data Center reviewer nhận email ngay dù PR nháp | Hành vi được ghi trong tài liệu Data Center | Kiểm tra danh sách reviewers/default reviewers trước khi tạo |
| Draft vẫn có comment và approval | Draft **không cấm** review sớm | Giữ phản hồi, nhưng xem lại commit cuối và merge checks |
| Draft không có nút Merge hoặc merge bị chặn | Đây là hành vi đúng của draft | Hoàn tất công việc, chọn **Mark as ready**, sau đó kiểm tra điều kiện merge |
| Mark as ready nhưng chưa merge được | Thiếu quyền, approvals, build, unresolved tasks hoặc conflict | Xem merge checklist/branch permissions; không tăng quyền bừa bãi |
| Đã Mark as ready nhưng reviewer không thấy PR | Sai repository, chưa thêm reviewer, filter hoặc notification lỗi | Kiểm tra URL, Reviewers, activity và quyền truy cập |
| Pipeline vẫn chạy dù PR là Draft | Trigger CI dựa vào branch/PR events, không nhất thiết kiểm tra draft | Xem `bitbucket-pipelines.yml`, webhook/CI rules, tránh giả định tự skip |
| Bot thông báo “ready” cho PR nháp | Bot chỉ kiểm tra `state = OPEN` mà bỏ qua `draft` | Thêm điều kiện dựa trên trạng thái draft và kiểm tra lại API |
| PR bỗng cần reviewer duyệt lại sau commit mới | Merge check reset approvals hoặc diff có thay đổi | Yêu cầu review commit cuối và đọc chính sách repo |
| Tạo PR nhưng Diff không đúng | Source/destination đảo chiều, chọn sai branch hoặc branch chưa push | Xem source/destination, `git remote -v`, `git log` và diff |
| Không thể chuyển PR đã merge sang draft | PR đã kết thúc vòng đời | Tạo branch/PR mới theo quy trình thay đổi kế tiếp |

## 16. Bài tập thực hành và gợi ý đáp án

**Tình huống:** Repository `sales-api` có branch `main` được bảo vệ và `feature/SALES-281-export`. Nhóm cần thêm xuất báo cáo CSV; phần xử lý dữ liệu đã có nhưng thiếu kiểm tra phân quyền và integration test. Bitbucket Cloud đang bật Pipelines và có hai reviewer mặc định.

### Nhiệm vụ

1. Chọn **Draft hay Ready** khi tạo PR ở thời điểm hiện tại? Vì sao?
2. Nêu các bước UI để tạo PR đúng nhánh và trạng thái.
3. Nếu tác giả muốn hỏi kiến trúc sư về cách xuất CSV **trước** khi sẵn sàng, có nên chỉ thêm người này vào Reviewers rồi chờ email tự động trên Cloud?
4. Nếu một reviewer approve draft, sau đó tác giả push commit sửa phân quyền, approval cũ có luôn đủ để merge không?
5. Nêu ít nhất năm điều kiện nên kiểm tra trước khi chọn **Mark as ready**.
6. Sau khi chuyển Ready, một lỗi bảo mật quan trọng xuất hiện. Có thể chuyển lại draft không? Làm như thế nào?
7. Webhook bot thấy `state: OPEN` và `draft: true`. Có nên coi PR này là “ready”?
8. Nếu chuyển sang Bitbucket Data Center 8.17, có thể giả định nút **Create as draft** có sẵn không?

### Đáp án tham khảo

1. **Draft**, vì tính năng chưa có kiểm tra phân quyền và integration test, không nên sẵn sàng merge.
2. **Create → Pull request → Source feature/SALES-281-export → Destination main → Title/Description → Diff/Commits → Create as draft**.
3. **Không nên chỉ chờ email.** Trên Cloud, lời mời reviewer của draft được hoãn đến Ready theo tài liệu; gửi **link draft** và câu hỏi rõ ràng nếu cần góp ý sớm.
4. **Không chắc.** Approval trên draft được bảo toàn khi chuyển Ready, nhưng chính sách reset approvals và commit mới có thể yêu cầu duyệt lại; merge checks phải được đánh giá lại.
5. Kiểm tra đúng source/destination, diff, test/CI, quyền truy cập dữ liệu, tài liệu/rollback, reviewer phù hợp, task đã xử lý và không có secret.
6. **Có**, nếu PR chưa kết thúc: mở **menu (…) → Mark as draft**; bổ sung mô tả phần còn thiếu, sửa và sau đó Mark as ready trở lại.
7. **Không.** `state = OPEN` chỉ nói PR chưa kết thúc; `draft = true` nghĩa là vẫn nháp.
8. **Không.** Atlassian ghi nhận draft PR ở **Data Center từ 8.18**, cần kiểm tra phiên bản trước khi dùng tính năng.

## 17. Checklist áp dụng trong nhóm

**Khi tạo draft:**

- [ ] Nhánh tính năng đã push và đúng repository/workspace.
- [ ] Source và destination chính xác.
- [ ] Title/description nêu rõ mục đích, việc chưa xong và nơi cần feedback.
- [ ] Diff không chứa secret hoặc file ngoài phạm vi.
- [ ] Chọn **Create as draft**, xác nhận nhãn Draft và không thể merge.
- [ ] Chỉ chia sẻ draft cho người phù hợp; hiểu hành vi thông báo theo Cloud/Data Center.

**Trước Mark as ready:**

- [ ] Kiểm tra diff, commits và commit cuối.
- [ ] Build/test/security checks cần thiết đạt hoặc có giải trình theo quy trình.
- [ ] Code review sớm và task quan trọng đã được xử lý.
- [ ] Mô tả PR, ticket, tài liệu và rủi ro đã cập nhật.
- [ ] Reviewer/default reviewers/code owners phù hợp.
- [ ] Nhánh đích chính xác, conflict và các hạn chế merge được xác minh.

**Sau Mark as ready:**

- [ ] Activity ghi **Ready for review** và reviewer được thông báo theo cơ chế hệ thống.
- [ ] Không hiểu **Ready** là tự động **Approved/Merged**.
- [ ] Theo dõi approvals, changes requested, merge checks và build của commit cuối.
- [ ] Nếu yêu cầu thay đổi lớn, dùng **Mark as draft** và cập nhật công việc còn lại.
- [ ] Chỉ merge/triển khai khi đúng người có quyền và điều kiện phát hành được đáp ứng.

## 18. Tóm tắt và nguồn tham khảo

- **Draft** là tín hiệu “đang làm” và là **chặn merge trực tiếp đối với PR**, nhưng không tự ngăn push vào một nhánh không được bảo vệ, không tự tắt CI và không biến repository thành private.
- Trên **Bitbucket Cloud**, tạo qua **Create → Pull request → Create as draft**, chuyển bằng **Mark as ready**; để quay lại nháp, dùng **menu (…) → Mark as draft**.
- Reviewer vẫn có thể góp ý hoặc approve draft. Những trạng thái review này được bảo toàn khi đổi sang Ready, nhưng có thể chịu **merge checks/reset approvals** do thay đổi mã.
- **Data Center hỗ trợ draft PR từ 8.18**, có thể khác Cloud về cách thông báo reviewer và bộ lọc danh sách.
- Với webhook/API, cần phân biệt **`state`** (vòng đời PR) và **`draft`** (mức sẵn sàng). Bot/CI không được tự coi mọi PR Open là đã ready.
- **Mark as ready** mở quy trình review/merge thông thường; **không thay thế kiểm thử, approval, branch restrictions hoặc bảo mật triển khai**.

Tài liệu Atlassian chính thức đối chiếu khi thực hành:

1. [Draft pull requests — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/) — tạo draft, Mark as ready, Mark as draft, thông báo reviewer và bộ lọc Draft.
2. [Create a pull request for review — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/) — source/destination, title, description, reviewers, diff và commits.
3. [Review code in a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/) — bình luận, review, nhiệm vụ và trạng thái approvals.
4. [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — approvals, build status, tasks và tính năng enforce merge checks.
5. [Merge a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/) — quyền merge, merge checklist và chiến lược hợp nhất.
6. [Event payloads — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/) — webhook `pullrequest:created`, `pullrequest:updated`, thuộc tính `draft` và `state`.
7. [Draft pull requests — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/draft-pull-requests-1354498120.html) — giao diện draft, reviewer notifications, Show drafts, webhook và tích hợp Bamboo.
8. [Pull requests — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/pull-requests-776639997.html) — draft PR có từ phiên bản 8.18.
9. [Git — git-push](https://git-scm.com/docs/git-push) và [git-diff](https://git-scm.com/docs/git-diff) — cách chuẩn bị branch và kiểm tra thay đổi trước khi tạo PR.

*Lưu ý phiên bản:* Nội dung được biên soạn và đối chiếu tài liệu Atlassian/Git trong **tháng 12/2026**. Giao diện, khả năng theo gói, quy tắc thông báo và phiên bản Data Center có thể khác giữa các tổ chức; hãy xác minh trên workspace/instance thật trước khi triển khai production.
