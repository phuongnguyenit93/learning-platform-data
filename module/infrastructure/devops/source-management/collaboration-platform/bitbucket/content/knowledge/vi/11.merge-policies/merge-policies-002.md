# Bảo vệ nhánh chính khỏi đẩy trực tiếp, xóa và ghi lại lịch sử

Nhánh `main` thường là điểm tích hợp các thay đổi đã được review và kiểm thử, thậm chí là nguồn đầu vào cho Bitbucket Pipelines để đóng gói hoặc phát hành. Nếu một thành viên vô tình push trực tiếp một commit lỗi, xóa nhánh hoặc dùng `git push --force` làm thay đổi lịch sử đã chia sẻ, cả nhóm có thể mất dấu phiên bản cần kiểm tra hoặc phát hành không đúng mã nguồn. Giải pháp là **bảo vệ nhánh chính bằng nhiều quy tắc độc lập** thay vì chỉ yêu cầu mọi người “cẩn thận”.

Trong mô-đun **COLLABORATION_BITBUCKET**, đội phát triển tổ chức cộng tác trên Bitbucket bằng workspace, repository Git, phân quyền, branch, pull request (PR), code review, merge checks, Pipelines, webhook, runner và các biện pháp bảo mật. Bài này hướng dẫn cách thiết kế, cấu hình và kiểm chứng chính sách bảo vệ nhánh tích hợp của **Bitbucket Cloud**; Bitbucket Data Center có màn hình và quy tắc quản lý khác nên không áp dụng nguyên xi hướng dẫn Cloud.

> **Nguyên tắc quan trọng:** Quyền Write đối với repository **không đồng nghĩa** được push, xóa hoặc ghi lại lịch sử của mọi nhánh. Bitbucket Cloud dùng **branch restrictions** để kiểm soát chính xác các hành động đó trên nhánh hoặc mẫu tên nhánh.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nêu rủi ro khi **push trực tiếp**, **xóa nhánh** và **ghi lại lịch sử** của `main`.
2. Phân biệt quyền **Repository Write/Admin**, **Write access của branch**, **Merge access via pull requests**, các tùy chọn cho phép xóa/ghi lại lịch sử và **merge checks**.
3. Cấu hình branch restriction cho `main` trong Bitbucket Cloud, bảo đảm thay đổi thông thường đi qua PR.
4. Áp dụng chính sách trên repository hoặc toàn project, phát hiện quy tắc chồng lấn.
5. Kiểm chứng không phá hủy xem nhánh chính đã được bảo vệ hay chưa và xử lý thông báo push bị từ chối.
6. Xây dựng ngoại lệ cho trường hợp khẩn cấp hoặc tự động hóa theo nguyên tắc quyền tối thiểu.
7. Phân biệt điều kiện review/CI với bảo vệ ở tầng Git và biết cách phản ứng khi sự cố xảy ra.

## 2. Ba rủi ro khác nhau đối với main

| Rủi ro | Một ví dụ | Tác động có thể xảy ra | Biện pháp chính |
| --- | --- | --- | --- |
| **Đẩy trực tiếp** (*direct push*) | Thành viên có Write chạy `git push origin main` mà chưa mở PR. | Commit đi vào `main` không qua review, approval hay merge checks của PR; có thể kích hoạt pipeline. | Giới hạn **Write access** đối với `main`, chỉ cho nhóm được ủy quyền merge **via pull requests**. |
| **Xóa nhánh** (*branch deletion*) | Người dùng xóa nhầm remote branch `main`. | Nhánh tích hợp không còn là ref bình thường; công cụ và pipeline dựa vào tên nhánh có thể thất bại. | **Không bật** `Allow deleting this branch` trong branch restriction. |
| **Ghi lại lịch sử** (*history rewrite*) | Người dùng force-push một lịch sử đã rebase lên `main`. | Mã commit cũ có thể không còn thuộc lịch sử nhánh, gây phân kỳ bản clone và khó truy vết bản phát hành. | **Không bật** `Allow rewriting branch history`; chỉ cho phép cập nhật hợp lệ. |

Ba biện pháp trên **cần được xét riêng**. Chỉ cấm xóa nhánh không cấm push trực tiếp. Chỉ cấm force-push không buộc commit phải qua PR. Chỉ yêu cầu 2 approvals cũng **không chặn direct push** nếu người dùng vẫn được phép push thẳng vào `main`.

### 2.1. Minh họa: lịch sử Git bị viết lại

Giả sử `main` đang chứa ba commit đã chia sẻ:

```text
A --- B --- C                 origin/main (trước sự cố)
       \
        D --- E               lịch sử mới người dùng muốn đưa lên
```

Một push bình thường cập nhật ref khi commit mới nối tiếp lịch sử cũ. Ngược lại, **non-fast-forward push** có thể tìm cách chuyển ref từ `C` sang `E` dù `E` không chứa `C` trong chuỗi tổ tiên. Thao tác như vậy thường đòi **force push** và chính là loại rủi ro mà quy tắc ngăn ghi lại lịch sử cần chặn.

Lệnh `git commit --amend` hoặc `git rebase -i` có thể **viết lại lịch sử cục bộ**; Bitbucket không chặn người dùng thực hành các lệnh này trên máy họ. Quy tắc branch bảo vệ **ref ở remote**, khi Git muốn push kết quả viết lại lên `main`. Kể cả `git push --force-with-lease` — an toàn hơn `--force` trong một số tình huống cộng tác — vẫn là hành động có thể viết lại lịch sử và **không được dùng để bỏ qua** chính sách nhánh chính.

## 3. Các lớp kiểm soát phải phối hợp

```mermaid
flowchart LR
    U["Developer<br/>Repository Write"]
    F["feature/PAY-184-validation<br/>push theo nhiệm vụ"]
    PR["Pull request<br/>review và CI"]
    MC["Merge checks<br/>theo gói/cấu hình"]
    MAIN["main<br/>được bảo vệ"]
    G["Direct push / delete / force-push<br/>không được cấp phép"]
    U --> F --> PR --> MC -->|"Người có merge access"| MAIN
    U -.-> G
    G -.->|"Branch restriction từ chối"| MAIN
```

Mỗi lớp trả lời một câu hỏi khác nhau:

| Lớp | Câu hỏi | Đối tượng quản lý |
| --- | --- | --- |
| **Quyền repository/project** | Ai được đọc và đóng góp vào repository? | Read, Write, Admin và quyền kế thừa từ project. |
| **Branch write restriction** | Ai được cập nhật trực tiếp ref `main`? | Danh sách người/nhóm được cấp **Write access** cho branch. |
| **Merge access via pull requests** | Ai được thực hiện merge PR vào `main`? | Người/nhóm được phép merge qua PR. |
| **Allow deleting this branch** | Có cho phép xóa ref của nhánh này không? | Kiểm soát xóa nhánh remote. |
| **Allow rewriting branch history** | Có cho phép cập nhật làm thay đổi lịch sử ref không? | Kiểm soát force/non-fast-forward update. |
| **Merge checks** | PR đã có approvals, không còn tasks, build đạt... chưa? | Các điều kiện review/CI trước merge. |
| **Pipelines và chính sách phát hành** | Commit được tích hợp có đủ điều kiện build/deploy không? | Job CI/CD, secrets, quyền runner và môi trường. |

Một người có quyền **Admin repository** có thể quản trị các thiết lập phù hợp; vì thế cần hạn chế số tài khoản Admin và kiểm soát việc sửa chính sách. Quyền Admin **không phải lý do** để mặc định dùng push trực tiếp; cơ chế ngoại lệ phải được phê duyệt riêng.

## 4. Chính sách đề xuất cho repository cộng tác

Giả sử workspace giả định `acme-eng` có project `PAYMENTS` và repository private `checkout-api`. Nhóm chọn `main` là nhánh tích hợp bảo vệ, còn developer làm việc trên `feature/*`.

| Vai trò/nhóm | Push `feature/*` | Push trực tiếp `main` | Merge PR vào `main` | Xóa/rewrite `main` |
| --- | :---: | :---: | :---: | :---: |
| `payments-developers`, có Repository Write | Có | **Không** | Không, nếu chưa được trao quyền merge | **Không** |
| `payments-reviewers`, có quyền đọc và review | Theo quyền repository riêng | **Không** | Chỉ nếu được cấp thêm quyền phù hợp | **Không** |
| `release-maintainers`, có quyền Write phù hợp và được ủy quyền merge | Có | Không trong luồng thông thường | **Có**, khi PR và điều kiện đã đạt | **Không** |
| Tài khoản khẩn cấp `break-glass`, được cấp quyền hạn chế | Theo nhu cầu | Chỉ nếu tổ chức chủ đích tạo ngoại lệ, có phê duyệt | Theo phạm vi được cấp | Không mặc định; ngoại lệ riêng cần phê duyệt |
| Bot/CI chỉ chạy test | Đọc source theo credential thích hợp | **Không** | **Không** | **Không** |

Đây là **ma trận mục tiêu**, không phải kết quả quyền được tạo tự động khi đặt tên group. Cần thực sự cấu hình repository/project permissions, branch restrictions, API credentials và kiểm tra quyền hiệu lực của từng nhóm.

**Ưu tiên luồng không có direct writer thông thường** cho `main`. Nếu giao diện cho phép nhóm trống dưới lựa chọn “Only specific people or groups have write access”, đây là cách hướng tới từ chối direct push của mọi người trong luồng thường lệ; kiểm chứng việc merge PR vẫn hoạt động cho nhóm được cấp **Merge access via pull requests**. Trong một số tổ chức cần tài khoản bảo trì khẩn cấp, hãy quy định người được cấp, thời gian, phê duyệt và audit thay vì mở rộng quyền cho toàn nhóm.

> **Chú ý quan hệ quyền:** Theo ví dụ Atlassian, người/nhóm được chọn trong **Write access** có thể đồng thời nhận quyền merge qua PR. Vì vậy đừng đưa một nhóm lớn vào danh sách được push `main` chỉ vì muốn họ merge. Hãy thiết kế quyền **Merge access** riêng.

## 5. Cấu hình branch restriction cho main trên Bitbucket Cloud

### 5.1. Điều kiện trước khi cấu hình

Người thực hiện cần có quyền quản trị repository phù hợp, có khả năng xem danh sách người/nhóm và hiểu nhánh đích thực tế. Trước khi thay đổi:

1. Xác nhận **đúng workspace/repository**; dựa vào URL, slug, project thay vì chỉ tên hiển thị.
2. Kiểm tra repository đang dùng `main` hay nhánh mặc định tên khác (ví dụ `master`, `develop`). Quy tắc trên nhánh tên `main` **không bảo vệ** `master`.
3. Xem các quy tắc đang tồn tại ở **repository và project**; tránh tạo quy tắc mâu thuẫn hoặc chồng lên nhau không kiểm soát.
4. Xác định người được merge PR và ai chịu trách nhiệm thay đổi cấu hình nếu pipeline/production gặp sự cố.
5. Thống nhất mức review/CI: ví dụ ít nhất 1 approval, không còn task và build trên commit mới nhất đạt yêu cầu, với lưu ý về Premium ở phần 8.

Không sửa chính sách trên repository thật nếu chưa có nhiệm vụ và quyền được ủy quyền. Thực hành an toàn có thể bắt đầu bằng **repository thử nghiệm riêng** rồi chuyển sang repository thật sau khi đã duyệt phương án.

### 5.2. Mở Branch restrictions

Đường đi thông dụng trong Bitbucket Cloud:

1. Đăng nhập Bitbucket Cloud và mở repository `checkout-api`.
2. Cạnh tên repository, chọn **More actions (…) → Settings**.
3. Trong nhóm **Workflow**, chọn **Branch restrictions**.
4. Kiểm tra danh sách restrictions đang có; chọn **Add a branch restriction** để thêm quy tắc.
5. Ở **Branch or pattern / By name or pattern**, chọn đúng `main`. Không dùng mẫu `*` trừ khi chủ đích bảo vệ mọi branch.

Tên tab/menu có thể được Atlassian thay đổi. Nếu repository chịu quy tắc ở project, cần kiểm tra thêm `Project settings → Branch restrictions`; không đánh giá hiệu lực chỉ từ một danh sách trong repository.

### 5.3. Hạn chế push trực tiếp nhưng vẫn cho merge PR

Trong **Branch permissions** của quy tắc `main`:

1. Ở **Write access**, chọn **Only specific people or groups have write access**.
2. **Không chọn toàn bộ nhóm developer**. Theo chính sách, để trống danh sách nếu giao diện hỗ trợ và mục tiêu là không ai push trực tiếp; nếu cần ngoại lệ thì chỉ chọn maintainer/bot được phê duyệt.
3. Ở **Merge access via pull requests**, chọn **Only specific people or groups have merge access** và thêm nhóm `release-maintainers`.
4. Kiểm tra quyền merge thực tế của nhóm này; người thực hiện vẫn phải có quyền repository phù hợp và thỏa branch restrictions.
5. Không trao quyền direct write chỉ để một người có thể merge. Kiểm tra kỹ mối quan hệ giữa hai nhóm quyền hiển thị trên màn hình trước khi lưu.

**Kết quả mong đợi:** Developer có thể `git push` lên `feature/PAY-184-validation` và mở PR, nhưng **không push commit trực tiếp** lên `main`. Người được phân công merge có thể dùng quy trình PR để đưa thay đổi lên `main` sau review và kiểm tra.

### 5.4. Không cho xóa và không cho ghi lại lịch sử

Ở phần cài đặt branch restriction cho `main`, giữ hai tùy chọn **không được bật**:

- **Allow deleting this branch:** **OFF / không chọn**. Giao diện có thể diễn đạt trạng thái thành **Deleting this branch is not allowed**.
- **Allow rewriting branch history:** **OFF / không chọn**. Không cho người dùng force-push lịch sử mới lên nhánh chính.

Đây là những tùy chọn **cho phép** hành động nguy hiểm, không phải các hộp “Enable protection”. **Đánh dấu cả hai** sẽ có ý nghĩa ngược với mục tiêu bảo vệ. Sau khi cấu hình, kiểm tra lại phần tóm tắt quy tắc xem đã ghi rõ không cho xóa và không cho viết lại lịch sử hay chưa.

Theo tài liệu chính thức, Bitbucket Cloud hỗ trợ riêng các restriction loại `delete` và `force`. Tên và vị trí chính xác của checkbox trong UI có thể khác theo bản cập nhật; đừng dùng API hoặc một hướng dẫn cũ khi không hiểu ý nghĩa của cờ `value`. Trước khi thực thi, đối chiếu lại cấu hình hiển thị và kiểm chứng bằng môi trường thử nghiệm.

### 5.5. Lưu và kiểm tra phạm vi

1. Chọn **Save**.
2. Trở về danh sách branch restrictions để xác nhận có quy tắc cho chính xác `main`.
3. Xem phần tóm tắt: ai **Write access**, ai **Merge access**, có cho **Delete** hoặc **Rewrite history** không.
4. Kiểm tra các restriction khác phù hợp `main` như `*`, `release/*` hoặc rule cấp project.
5. Đề nghị người thuộc nhóm developer, maintainer và CI xác nhận quyền thực tế theo ma trận ở phần 11.

Một bản cấu hình “có vẻ đúng” chưa đủ; điều quan trọng là **quyền hiệu lực** khi kết hợp tất cả rule và quyền người dùng.

## 6. Áp dụng chính sách ở cấp project

Nếu project `PAYMENTS` có các repository `checkout-api`, `billing-worker` và `payment-webhooks` cùng yêu cầu bảo vệ `main`, project admin có thể thiết lập branch restrictions **ở cấp project** để áp dụng tới toàn bộ repository trong project.

Các bước chung:

1. Trong workspace, mở **Projects → View all projects**.
2. Chọn project `PAYMENTS`.
3. Chọn **More actions (…) → Settings → Branch restrictions**.
4. Chọn **Add a branch restriction**, chọn nhánh hoặc pattern `main`.
5. Cấu hình quyền Write/Merge, xóa và rewrite theo chính sách của project.
6. Lưu, rồi kiểm tra hiệu lực tại **từng repository**.

Ưu điểm của cấp project là hạn chế quên cấu hình ở repository mới. Rủi ro là thay đổi một quy tắc project có thể ảnh hưởng **nhiều repository ngay lập tức**. Đảm bảo mọi repository trong project dùng cùng tên nhánh chính; nếu repository có `master` hoặc `production`, quy tắc `main` sẽ không tự bao phủ.

### 6.1. Pattern và quy tắc chồng lấn

| Phạm vi | Quy tắc ví dụ | Mục đích |
| --- | --- | --- |
| Nhánh chính duy nhất | `main` | Chỉ bảo vệ một tên branch cụ thể. |
| Nhánh release | `release/*` | Áp dụng quy trình hạn chế cho nhiều nhánh release. |
| Mọi branch | `*` | Phạm vi cực rộng; phải đánh giá kỹ tác động. |
| Branch type của Branching model | `production` / `development` | Áp dụng theo loại nhánh được cấu hình trong model. |

Một repository có thể đồng thời khớp quy tắc `main` và `*`, hoặc có cả project-level và repository-level restriction. Atlassian mô tả kết quả chồng lấn có thể **không đơn giản là “rule cụ thể nhất thắng”**; ví dụ hai danh sách allow khác nhau có thể kết hợp quyền theo ngữ cảnh. Không đoán thứ tự ưu tiên. Xem toàn bộ rule, loại hành động và **thử quyền hiệu lực trên repository/nhánh test** trước khi áp dụng diện rộng.

Đừng đánh đồng **Branching model** (đặt tên/nhóm nhánh và gợi ý luồng làm việc) với **Branch restrictions** (quy tắc hạn chế thực sự). Có prefix `feature/` trong model không có nghĩa `main` được tự động bảo vệ.

## 7. Tại sao phải chặn direct push ngay cả khi đã có PR và merge checks?

Một quy trình PR tốt thường đi như sau:

```mermaid
flowchart TD
    D["Developer: Write tại repository"]
    F["Push feature branch"]
    PR["Tạo PR vào main"]
    R["Review / comment / tasks"]
    CI["Pipelines / CI theo commit"]
    M{"Quyền merge và checks hợp lệ?"}
    MAIN["Merge PR vào main"]
    DENY["Push trực tiếp vào main"]
    D --> F --> PR
    PR --> R --> M
    PR --> CI --> M
    M -->|"Đạt"| MAIN
    D -.-> DENY
    DENY -.->|"Branch restriction chặn"| MAIN
```

Nếu một người vẫn có quyền push trực tiếp `main`, họ có thể **hợp nhất nhánh ở local rồi push kết quả**. Trong Bitbucket Cloud, PR đôi khi được nhận diện thành Merged khi các commit liên quan xuất hiện ở nhánh đích, **dù các merge checks của PR chưa đạt**. Đây không phải bằng chứng PR đã trải qua kiểm soát mong muốn, mà là lý do cần khóa đường direct push. Tài liệu kỹ thuật: [Atlassian — Why a pull request is merged despite failing the merge checks?](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/).

Trong thực tế, **tầng Git/branch permissions** quyết định liệu cập nhật ref vào `main` có được phép không, còn **tầng PR/merge checks** quyết định liệu một đề xuất được hợp nhất trên giao diện có đạt quy trình xét duyệt hay không. Dùng cả hai để tránh điểm yếu vòng qua quy trình.

## 8. Phối hợp merge checks với quyền nhánh

Bitbucket Cloud cho phép cấu hình **merge checks** cho PR hướng tới nhánh/pattern nhất định:

| Merge check | Tình huống ví dụ | Điều cần xác nhận |
| --- | --- | --- |
| **Minimum number of approvals** | Ít nhất 1–2 reviewer đồng ý. | Reviewer phù hợp và approval còn hiệu lực sau commit mới. |
| **Minimum number of approvals from default reviewers** | Cần reviewer mặc định theo chính sách. | Nhóm default reviewers đã được cấu hình đúng. |
| **No changes are requested** | Không còn trạng thái yêu cầu sửa. | Tác giả đã xử lý góp ý và reviewer xác nhận. |
| **No unresolved pull request tasks** | Các task quan trọng đã được giải quyết. | Task không chỉ bị đánh dấu xong hình thức. |
| **Minimum number of successful builds for the last commit** | CI pass trên commit mới nhất. | Không dựa vào build xanh của commit cũ. |
| **Maximum number of commits behind destination branch** | PR không quá lệch so với `main`. | Đồng bộ branch phù hợp để giảm conflict. |

**Giới hạn quan trọng theo gói:** Trên Bitbucket Cloud, các check có thể được hiển thị ở dạng **khuyến nghị/cảnh báo**. Để ngăn merge khi một hoặc nhiều check chưa đạt, cần **Bitbucket Premium** và bật tùy chọn **Prevent a merge with unresolved merge checks**. Một dòng “1 approval required” trên màn hình **không tự chứng minh** rằng người có quyền bị khóa nút Merge nếu workspace không bật cơ chế cưỡng chế phù hợp.

Branch restrictions ngăn những cập nhật Git trái phép **không phụ thuộc** vào việc có Premium hay không; merge checks là lớp kiểm soát bổ sung cho PR. Sau khi cấu hình, hãy dùng PR giả định tại repository thử nghiệm để quan sát warning so với blocked status của chính gói đang sử dụng.

### 8.1. Pipelines phải kiểm tra đúng commit

Nếu dự án Node.js có `package-lock.json` và script `npm test`, một cấu hình PR pipeline minh họa là:

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: PR unit tests
          script:
            - npm ci
            - npm test
```

Đây chỉ là **ví dụ về CI**, không phải thiết lập bảo vệ nhánh. Pipeline cần được bật, dự án phải hỗ trợ các lệnh trên và secret phải được quản lý an toàn. Trạng thái build chỉ có giá trị đối với commit/job đã thực sự chạy; job xanh không thay review nghiệp vụ. Runner thực thi job theo cấu hình nhưng không tự cấp quyền bỏ qua branch restrictions.

### 8.2. Tự động hóa được phép push main là ngoại lệ nhạy cảm

Bitbucket Cloud có khả năng cấu hình **Pipelines write access** cho các pipeline từ **source branch tin cậy** nhất định. Ví dụ job phát hành từ `release/*` cần cập nhật version trên `main`. Nếu chọn dùng ngoại lệ:

- Chỉ định đúng source branch của pipeline được tin cậy và phạm vi thao tác bắt buộc.
- Xem xét rủi ro script trong branch được phép thay đổi hoặc bị ảnh hưởng bởi PR chưa review.
- Chỉ dùng scopes/credential tối thiểu; quản lý secrets và kiểm soát runner.
- Theo dõi commit do bot tạo và ghi rõ lý do, thời gian, người duyệt tự động hóa.
- Không trao đặc quyền push cho mọi pipeline hoặc dùng một API token Admin chia sẻ trong mọi job.

Trường hợp không thực sự cần direct write nên để bot **tạo branch + PR** như developer. Đây thường là cách thuận tiện hơn để giữ review và merge checks thống nhất.

## 9. Kiểm chứng chính sách an toàn, không phá main

**Không dùng lệnh xóa hoặc force-push trên `main` thật để kiểm tra.** Một lệnh thử sai có thể gây hậu quả nếu cấu hình đang thiếu. Quy trình kiểm chứng nên kết hợp xem cấu hình, thử thao tác vô hại và thực hành với **repository sandbox có dữ liệu không quan trọng**.

### 9.1. Kiểm tra trạng thái bằng lệnh chỉ đọc

Trong bản clone đã xác thực:

```bash
git remote -v
git branch -a
git ls-remote --heads origin main
git fetch origin
git log --oneline --graph --decorate -n 12 origin/main
```

Các lệnh này **không xóa hoặc force-push** nhánh. Chúng giúp xác nhận remote và ref hiện tại. `git ls-remote` không kiểm chứng được nhánh có đang bị khóa push hay không; cần đối chiếu UI hoặc hành vi được thử trong sandbox.

### 9.2. Ma trận kiểm chứng bằng vai trò

| Kiểm tra | Tài khoản | Kết quả mong đợi | Thực hành an toàn |
| --- | --- | --- | --- |
| Developer push feature branch | Developer có Write | Thành công khi branch không bị hạn chế khác. | Chỉ push branch test, ví dụ `feature/permissions-smoke`. |
| Developer push trực tiếp main | Developer không có branch Write | **Bị từ chối**. | Xem quyền cấu hình; thử với nhánh `protected-test` trong sandbox thay vì `main` thật. |
| Maintainer merge PR đạt yêu cầu | Nhóm có Merge access | Thành công nếu quyền và policy cho phép. | PR nhỏ trên sandbox; kiểm tra SHA đích sau merge. |
| Người thường xóa protected branch | Không được phép Delete | **Bị từ chối**. | Chỉ thử xóa **nhánh thử nghiệm có thể khôi phục** trong sandbox, tuyệt đối không xóa main production. |
| Người thường force-push protected branch | Không được phép Rewrite | **Bị từ chối**. | Dùng sandbox với commit đã sao lưu và branch test; không force-push main production. |
| PR thiếu approval hoặc build | Có Merge access | Cảnh báo hoặc từ chối **tùy gói và cưỡng chế**. | Quan sát checklist trên PR thử nghiệm; kiểm tra Premium config. |
| Pipeline tự động push main | Credential/job | Bị từ chối trừ khi có ngoại lệ tin cậy được cấp. | Kiểm tra pipelines write access và scopes trước khi thử job sandbox. |

**Không coi `git push --dry-run` là bằng chứng chắc chắn server sẽ chặn push thật**: một lệnh dry-run có thể không đi qua đầy đủ tất cả kiểm tra như một cập nhật ref thực sự. Vì vậy, cần kiểm chứng bằng chính sách đã lưu và hành vi trên sandbox.

### 9.3. Lệnh cần nhận diện là nguy hiểm

Những lệnh dưới đây chỉ là **ví dụ phải tránh đối với nhánh được bảo vệ**, **không chạy** trong thực hành trên repository thật:

```text
# MINH HỌA HÀNH VI NGUY HIỂM — KHÔNG CHẠY TRÊN MAIN
git push origin main                     # direct push không qua PR
git push --force origin main             # cố ghi lại lịch sử
git push --force-with-lease origin main  # vẫn có khả năng ghi lại lịch sử
git push origin --delete main            # cố xóa ref nhánh
```

Lệnh `git push origin main` không phải lúc nào cũng sai; nó chỉ trái quy trình khi nhóm yêu cầu main được cập nhật qua PR. Ngược lại, cả force-push và xóa remote main đều là hành động có nguy cơ cao, không nên dùng để “thử bảo vệ có hiệu lực hay không”.

## 10. Xử lý khi push bị từ chối

Thông báo lỗi Git có thể chứa `pre-receive hook declined`, `permission denied` hoặc thông tin branch bị hạn chế. Cần phân biệt lỗi:

| Hiện tượng | Khả năng thường gặp | Cách xử lý |
| --- | --- | --- |
| Push vào `feature/*` bị từ chối | Thiếu Repository/Project Write, credential sai/hết hạn, branch restriction khác. | Kiểm tra quyền, token/SSH và đúng remote/branch. |
| Push trực tiếp `main` bị từ chối | **Chính sách mong đợi:** không được direct write. | Push lên feature branch, mở PR; không yêu cầu Admin chỉ để lách quy trình. |
| `git push --force` vào `main` bị từ chối | Không bật **Allow rewriting branch history**. | Giữ lịch sử main; xử lý thay đổi bằng commit mới/PR. |
| Xóa `main` bị từ chối | Không bật **Allow deleting this branch** hoặc quyền Write không phù hợp. | Giữ nguyên main; không gỡ protection chỉ để xóa. |
| PR chưa đủ approval vẫn hiện Merge | Check có thể đang chỉ cảnh báo trên gói không Premium. | Xem merge check config, gói và tùy chọn cưỡng chế. |
| PR bị chặn Merge dù reviewer đã approve | Thiếu merge access, còn task, changes requested, CI lỗi hoặc nhánh chưa đồng bộ. | Xem checklist, quyền và commit mới nhất. |
| Một người bị thu hồi quyền trực tiếp nhưng vẫn push được | Có quyền khác kế thừa từ group/project hoặc pipeline ngoại lệ. | Kiểm tra toàn bộ nguồn cấp quyền và các branch restrictions chồng lấn. |
| Bot không push được version bump | Pipeline source branch chưa tin cậy, scopes thiếu hoặc branch write không cho phép. | Xem cấu hình ngoại lệ/bot theo chính sách, ưu tiên bot tạo PR. |

### 10.1. Đừng khắc phục bằng force-push hoặc đổi tài khoản tùy tiện

Khi `git push` bị từ chối vì non-fast-forward, hãy kiểm tra xem nhánh bạn đang cập nhật đã có commit mới không:

```bash
git fetch origin
git status
git log --oneline --graph --decorate --all -n 25
```

Nếu lỗi là xung đột do cập nhật remote, sử dụng `merge` hoặc `rebase` trên **feature branch** theo quy trình của nhóm, xử lý conflict và test lại. Không dùng force-push lên nhánh chính để vượt qua Git, vì vừa có thể xóa đường dẫn lịch sử, vừa trái chính sách review.

## 11. Thực hành: thiết kế bảo vệ nhánh cho nhóm Payments

### 11.1. Bối cảnh

Nhóm có repository `checkout-api` trong project `PAYMENTS`:

- **An** và **Bình** là developer, có Repository Write để làm feature branch.
- **Chi** là maintainer, được cấp quyền merge PR vào `main`.
- **Dũng** làm kiểm thử, có quyền Read, cần xem PR và kết quả build.
- **Release bot** chỉ được cập nhật changelog bằng PR; không có quyền xóa hoặc viết lại lịch sử.

Yêu cầu của nhóm:

1. Các developer chỉ đưa thay đổi vào main bằng PR.
2. Không được xóa hoặc viết lại lịch sử của main.
3. Chỉ Chi hoặc nhóm maintainer được merge vào main.
4. PR cần ít nhất một approval và build đạt trên commit phù hợp; muốn chặn cứng khi chưa đạt phải xem gói Premium.
5. Bot không dùng quyền Admin và không có đường direct push vào main.

### 11.2. Thiết lập trên repository sandbox

**Bước A — Chuẩn bị:** Tạo một repository thử nghiệm đã được nhóm phê duyệt, có nhánh `main`, tài khoản developer và maintainer thử nghiệm. Không thao tác phá hủy lên repository production.

**Bước B — Branch restriction:** Vào `Repository settings → Branch restrictions`; chọn `main` và:

- **Write access:** Không cấp cho developer; chỉ lập ngoại lệ direct writer nếu có phê duyệt.
- **Merge access via pull requests:** Nhóm maintainer được ủy quyền.
- **Allow deleting this branch:** Tắt.
- **Allow rewriting branch history:** Tắt.

**Bước C — Merge checks:** Cấu hình tối thiểu 1 approval và build thành công theo quy trình. Nếu tổ chức có **Premium** và muốn chặn merge tự động khi check chưa đạt, bật **Prevent a merge with unresolved merge checks**.

**Bước D — Thử luồng hợp lệ:** An push branch `feature/permissions-demo`, mở PR vào `main`; Bình review; Pipelines chạy (nếu đã cấu hình); Chi merge khi yêu cầu đạt.

**Bước E — Kiểm chứng giới hạn:** Dùng branch `protected-test` có restriction tương đương để thử từ chối direct push, delete và rewrite **trong sandbox**, sao lưu các commit cần thiết trước. Không thử hành động xóa/force-push trên `main` thật.

### 11.3. Mẫu ghi nhận kết quả

| Kịch bản | Kỳ vọng | Kết quả thực tế cần điền |
| --- | --- | --- |
| An push feature branch | Được phép | PASS/FAIL, commit SHA và lý do nếu lỗi |
| An direct push protected branch | Bị từ chối | PASS/FAIL, thông báo đã loại bí mật |
| An xóa protected-test | Bị từ chối | PASS/FAIL, trạng thái ref |
| An rewrite protected-test | Bị từ chối | PASS/FAIL, trạng thái commit |
| Chi merge PR đã đủ điều kiện | Được phép | PR ID, reviewer, SHA sau merge |
| Chi merge PR thiếu điều kiện | Bị từ chối nếu Premium cưỡng chế; nếu không, có thể chỉ cảnh báo | Gói/cấu hình và thông báo thực tế |
| Release bot yêu cầu push main | Bị từ chối nếu không có ngoại lệ | Credential/job, phạm vi quyền |

Không ghi “PASS” chỉ vì giao diện hiển thị rule: hãy điền **quyền thực tế**, ngày kiểm tra và người thực hiện. Nếu một kết quả khác kỳ vọng, quay lại cấu hình và tìm nguồn quyền rộng hơn trước khi tiếp tục.

## 12. Ứng phó khi main đã bị thay đổi hoặc xóa

Branch restrictions giảm rủi ro nhưng **không thay thế giám sát và quy trình ứng cứu**. Nếu phát hiện main đã bị xóa hoặc rewrite do cấu hình thiếu, tài khoản đặc quyền hoặc token bị lộ:

1. **Ngăn thay đổi tiếp diễn:** tạm ngưng các job có thể tự động đẩy mã, kiểm tra credential và phân quyền đáng nghi. Không vội force-push một lịch sử “chắc là đúng”.
2. **Ghi nhận bằng chứng:** thời điểm, người hoặc bot thực hiện, Git commit SHA trước/sau, PR/CI/deployment liên quan, audit events nếu có.
3. **Đối chiếu nguồn đáng tin cậy:** bản clone còn giữ commit, tag release, artifact/deployment record, CI run và thông tin từ maintainer; xác định **commit thực sự cần khôi phục**.
4. **Đánh giá ảnh hưởng:** pipeline, webhook, runner, branch đích của PR, build đang chạy và các bản clone đang theo dõi nhánh.
5. **Khôi phục theo quy trình có phê duyệt:** chỉ maintainer/incident owner thực hiện thao tác phù hợp sau khi sao lưu bằng chứng và đánh giá khả năng gây mất commit khác.
6. **Sửa nguyên nhân gốc:** khôi phục branch restrictions, thu hồi/rotate credential lộ, giảm quyền direct writer, bổ sung giám sát và diễn tập sandbox.

Các lệnh **chỉ đọc** để khảo sát trên clone còn thông tin:

```bash
git fetch origin
git branch -a
git log --oneline --graph --decorate --all -n 40
git ls-remote --heads origin main
```

Nếu một commit đã mất khỏi lịch sử remote, có thể còn bản sao trên clone hoặc hệ thống khác, nhưng **không bảo đảm lúc nào cũng khôi phục được**. Tuyệt đối không xem `git reflog` trên máy cá nhân là bản sao lưu đầy đủ của remote. Việc cần thay đổi nhánh chính để cứu dữ liệu phải do người chịu trách nhiệm xử lý trong kịch bản sự cố, không phải thao tác thực hành phổ thông.

## 13. Những hiểu nhầm cần tránh

- **“Chỉ đổi default branch thành main là đã bảo vệ.”** Sai: default branch xác định nhánh được mở/chọn mặc định; protection cần **branch restrictions** riêng.
- **“Có Write repository là được force-push mọi nơi.”** Sai: branch restrictions có thể chặn xóa, ghi lại lịch sử và push vào nhánh cụ thể.
- **“Chỉ có Admin mới được phép merge.”** Sai: người được cấp quyền repository phù hợp và **Merge access via pull requests** có thể merge mà không cần Repository Admin.
- **“Chặn merge bằng approval là đủ.”** Sai: direct push còn được phép sẽ tạo đường vào main bên ngoài PR; đồng thời merge check có thể chỉ cảnh báo nếu chưa được cưỡng chế.
- **“Allow deleting this branch = bật bảo vệ xóa.”** Sai: đây là lựa chọn **cho phép** xóa. Muốn bảo vệ thì tắt.
- **“Allow rewriting branch history = bật bảo vệ lịch sử.”** Sai: đây là lựa chọn **cho phép** rewrite. Muốn bảo vệ thì tắt.
- **“Cứ thêm rule main thì chắc thắng rule *.”** Sai: quyền có thể chồng lấn; kiểm chứng kết quả hiệu lực.
- **“Project settings chỉ có tác dụng với repository cũ.”** Sai: quy tắc ở cấp project áp dụng cho các repository trong project theo chính sách, bao gồm repository được quản lý sau đó.
- **“Force-with-lease không phải force-push.”** Sai: `--force-with-lease` chỉ thêm kiểm tra kỳ vọng ref, vẫn có thể cập nhật non-fast-forward.
- **“Merge PR có nghĩa đã deploy.”** Sai: deployment và phát hành do quy trình riêng kiểm soát.
- **“Bảo vệ main thì phải cấm mọi thay đổi Git ở mọi nơi.”** Sai: cho developer push feature branch để cộng tác, hạn chế chính xác các ref nhạy cảm.
- **“Cloud và Data Center có cùng API/UI bảo vệ nhánh.”** Sai: Bitbucket Data Center dùng nhóm branch permissions và tùy chọn riêng; đối chiếu sản phẩm, phiên bản và quyền quản trị thực tế.

## 14. Checklist cho quản trị viên

- [ ] Đúng workspace, project, repository và tên nhánh chính thật sự?
- [ ] Rule áp dụng chính xác cho `main` hoặc branch type/pattern đã duyệt?
- [ ] Developer có thể push feature branch nhưng **không có direct Write** vào main?
- [ ] Người có **Merge access via pull requests** được giới hạn theo vai trò?
- [ ] `Allow deleting this branch` đang **OFF**?
- [ ] `Allow rewriting branch history` đang **OFF**?
- [ ] Có rule `*` hoặc project-level nào chồng lấn làm thay đổi hiệu lực?
- [ ] Repository Admin và quyền sửa branch restrictions được giới hạn và giám sát?
- [ ] Merge checks, approval, task và build được cấu hình đúng; **Premium enforcement** được xác minh nếu yêu cầu chặn cứng?
- [ ] Pipelines/bot/runner chỉ có quyền cần thiết và không bypass bằng direct push ngoài ý muốn?
- [ ] Đã thử luồng developer → PR → maintainer merge trên sandbox?
- [ ] Đã diễn tập từ chối direct push/delete/rewrite trên **protected-test**, không phá main production?
- [ ] Đã có người chịu trách nhiệm xử lý sự cố, lưu bằng chứng và thu hồi ngoại lệ?

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Một developer có Repository Write nhưng không có Write access của branch `main`. Có thể push trực tiếp vào `main` không?  
**Đáp án:** Không. Repository Write cho phép đóng góp theo phạm vi, còn branch restrictions có thể chặn cập nhật trực tiếp `main`.

**Câu 2.** Muốn ngăn xóa `main`, bạn chọn bật hay tắt `Allow deleting this branch`?  
**Đáp án:** **Tắt**, vì đây là tùy chọn **cho phép** xóa.

**Câu 3.** Muốn ngăn force-push và non-fast-forward update vào `main`, bạn chọn gì?  
**Đáp án:** **Tắt `Allow rewriting branch history`** trong restriction phù hợp, rồi kiểm chứng ở môi trường thử nghiệm.

**Câu 4.** Vì sao chỉ yêu cầu 2 approvals vẫn chưa bảo đảm main đi qua review?  
**Đáp án:** Người được direct push có thể đưa commit thẳng vào main, ngoài thao tác merge PR. Phải giới hạn Write access và phối hợp với merge checks.

**Câu 5.** Nhóm được phép merge PR vào `main` có bắt buộc phải được push trực tiếp `main` không?  
**Đáp án:** Không. Có thể thiết lập **Merge access via pull requests** riêng với direct Write access; cần xác nhận quyền hiệu lực và mối quan hệ hai nhóm quyền trong giao diện.

**Câu 6.** PR có một approval nhưng chưa có build xanh. Trên gói không có Premium, check bị thiếu có chắc chặn nút Merge không?  
**Đáp án:** Không chắc. Merge check có thể chỉ cảnh báo. Muốn cưỡng chế cần tính năng gói Premium và bật **Prevent a merge with unresolved merge checks**.

**Câu 7.** Nếu project có rule `*` và repository có rule `main`, có thể chắc chắn rule main tự ghi đè rule * không?  
**Đáp án:** Không. Cần đọc toàn bộ quy tắc chồng lấn và kiểm chứng quyền hiệu lực.

**Câu 8.** Lệnh `git push --force-with-lease origin main` có an toàn để kiểm chứng protection trên production không?  
**Đáp án:** Không. Nó vẫn có thể ghi lại lịch sử nếu được phép. Chỉ kiểm chứng hành vi nguy hiểm trên protected-test của sandbox có sao lưu.

**Câu 9.** Bot cần cập nhật version file trong main. Lựa chọn phù hợp trước tiên là gì?  
**Đáp án:** Cho bot tạo branch và mở PR để giữ review/CI. Chỉ dùng **Pipelines write access** hoặc ngoại lệ direct push khi có yêu cầu thực sự và kiểm soát chặt.

**Câu 10.** Một người có Repository Admin có nên làm direct push main để “sửa nhanh” mọi lúc không?  
**Đáp án:** Không. Admin dùng để quản trị cấu hình; việc bỏ qua review cần quy trình khẩn cấp và kiểm soát/phê duyệt riêng, không phải mặc định.

**Câu 11.** Sau khi thêm rule, có nên kiểm tra bằng cách xóa thử main thật không?  
**Đáp án:** **Tuyệt đối không.** Kiểm tra UI, quyền hiệu lực và thử hành vi xóa trên nhánh sandbox có thể khôi phục.

**Câu 12.** Nếu đã lỡ force-push làm mất commit khỏi main, bước đầu tiên có phải force-push lịch sử cũ lên ngay?  
**Đáp án:** Không. Trước hết ngăn thay đổi tiếp, ghi nhận bằng chứng, xác định SHA đúng và tác động, rồi khôi phục theo quy trình sự cố được phê duyệt.

## 16. Ghi nhớ

Muốn bảo vệ nhánh chính trong Bitbucket Cloud, áp dụng đồng thời: **(1) giới hạn Write access để ngăn direct push; (2) cấp Merge access via pull requests cho người được ủy quyền; (3) tắt Allow deleting this branch; (4) tắt Allow rewriting branch history; (5) cấu hình review, CI và merge checks phù hợp gói dịch vụ; (6) kiểm chứng bằng sandbox và rà soát quyền theo định kỳ.** Nhánh `main` được bảo vệ không có nghĩa quy trình chậm đi: developer vẫn làm việc trên feature branch, gửi PR và phối hợp review để tích hợp an toàn, có thể truy vết.

### Tài liệu tham khảo chính thức

- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): Write access, Merge access via pull requests, branch types/patterns và quyền chồng lấn.
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): quy tắc cấp project, áp dụng trên nhiều repository và Pipelines write access.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): truy cập Branch restrictions, chiến lược merge và các thiết lập quản lý PR.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): các merge checks và điều kiện cưỡng chế Premium.
- [Atlassian — Branch restrictions REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branch-restrictions/): khả năng hạn chế push, ngăn xóa, ngăn rewrite và các loại restriction `push`/`force`/`delete`.
- [Atlassian — The delete button is disabled and unable to delete the branch](https://support.atlassian.com/bitbucket-cloud/kb/the-delete-button-is-disabled-and-unable-to-delete-the-branch-from-the-repository/): giải thích trạng thái `Allow deleting this branch` và điều kiện chặn xóa.
- [Atlassian — Unable to push: pre-receive hook declined](https://support.atlassian.com/bitbucket-cloud/kb/unable-to-push-to-repository-pre-receive-hook-declined-error/): phân tích lỗi quyền Write và `Allow rewriting branch history`.
- [Atlassian — Why a pull request is merged despite failing the merge checks?](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/): rủi ro local merge rồi direct push làm PR được đánh dấu merged ngoài quy trình review.
- [Atlassian — Git fast forwards and branch management](https://support.atlassian.com/bitbucket-cloud/docs/git-fast-forwards-and-branch-management/): fast-forward, các thay đổi lịch sử Git và quản lý branch.
- [Atlassian — Differences administering Bitbucket Data Center and Cloud](https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/): khác biệt quy tắc và khả năng quản trị giữa hai sản phẩm.
