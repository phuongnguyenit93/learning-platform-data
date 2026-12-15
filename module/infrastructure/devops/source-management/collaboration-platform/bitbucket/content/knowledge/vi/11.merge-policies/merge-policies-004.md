# Tách quyền đẩy mã và quyền hợp nhất qua pull request trong Bitbucket Cloud

Trong một nhóm phát triển, lập trình viên cần **đẩy (push) commit lên nhánh làm việc** để chia sẻ mã và mở pull request (PR). Nhưng việc có thể push mã lên một repository **không nên đồng nghĩa** với việc ai cũng được cập nhật trực tiếp nhánh phát hành `main` hoặc tự hợp nhất PR vào nhánh đó. Bitbucket Cloud cho phép quản trị viên tách các hoạt động này bằng **repository permissions**, **branch restrictions** và **merge checks**.

Bài thuộc chương **Quy tắc hợp nhất** của mô-đun **COLLABORATION_BITBUCKET**. Trong quy trình cộng tác qua workspace, repository Git, branch, PR và code review, việc kiểm soát ai được **đưa mã lên nhánh nguồn**, ai được **push trực tiếp vào nhánh đích** và ai được **merge PR** giúp giảm rủi ro đưa thay đổi chưa được review hoặc kiểm thử vào phiên bản phát hành. Kết quả Bitbucket Pipelines, reviewer và merge checks bổ sung các điều kiện chất lượng trước khi merge.

> **Phạm vi:** Bài dùng **Bitbucket Cloud**. Tên các mục giao diện, chế độ áp dụng và tính năng theo gói dịch vụ có thể thay đổi. Bitbucket Data Center dùng các quyền/cài đặt khác ở một số chỗ. Các tên workspace, repository, nhóm người và nhánh trong bài đều là ví dụ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt quyền đọc repository, quyền **Write** trên repository, quyền **push trực tiếp vào nhánh được bảo vệ** và quyền **Merge via pull request**.
2. Giải thích tại sao developer vẫn có thể push `feature/*` và tạo PR nhưng không có quyền push `main`.
3. Cấu hình **Branch restrictions** tại repository hoặc project để tách quyền ghi trực tiếp và quyền hợp nhất qua PR.
4. Hiểu giới hạn thực tế: trong Bitbucket Cloud, người được cho phép **Write access trực tiếp trên một nhánh** cũng được phép **merge qua PR** trên nhánh đó.
5. Kết hợp quyền merge với **approvals, unresolved tasks, build status** và các merge checks khi phù hợp.
6. Kiểm thử chính sách bằng các vai trò và kịch bản cụ thể, không chỉ nhìn nút Merge.
7. Nhận biết ngoại lệ của bot/Pipelines và các rủi ro khi cấp quyền quá rộng.

## 2. Bốn thao tác khác nhau trong cùng một repository

Giả sử repository `acme-dev/customer-api` có nhánh `main` và nhánh tính năng `feature/search`. Developer An viết mã, reviewer Bình kiểm tra PR, và trưởng nhóm Chi chịu trách nhiệm cho bản phát hành.

| Thao tác | Ý nghĩa | Điều kiện cần quan tâm |
| --- | --- | --- |
| **Clone / fetch** | Đọc dữ liệu Git từ remote. | Người dùng có quyền Read phù hợp nếu repository private và xác thực thành công. |
| **Push feature branch** | Gửi commit từ local lên `feature/search`. | Có quyền Write trên repository và không bị branch restrictions chặn trên nhánh nguồn. |
| **Push trực tiếp vào `main`** | Cập nhật `main` bằng Git, không qua hành động Merge PR của giao diện. | Cần quyền Write repository **và** được phép ghi trực tiếp vào `main` theo Branch restrictions. |
| **Merge PR vào `main`** | Nhập thay đổi từ nhánh nguồn vào `main` qua quy trình PR. | Cần quyền merge phù hợp cho nhánh đích và đáp ứng những kiểm tra/hạn chế đang được thực thi. |

**Xác thực** cũng tách biệt với các quyền trên: SSH key hay API token hợp lệ chỉ chứng minh danh tính và phạm vi credential; nó không tự cho phép push/merge vào một nhánh cụ thể.

### Sơ đồ luồng thay đổi

```mermaid
flowchart TD
    A["Developer: push feature/search"] --> B["Branch nguồn: feature/search"]
    B --> C["Tạo pull request → main"]
    C --> D["Code review và Bitbucket Pipelines"]
    D --> E{"Merge checks và quyền merge đã đạt?"}
    E -->|"Chưa"| F["Cập nhật mã / bổ sung approval / sửa build"]
    F --> D
    E -->|"Đã đạt"| G["Người được phép merge"]
    G --> H["Nhánh đích: main"]
    I["Push trực tiếp main"] --> J{"Có Write access cho main?"}
    J -->|"Không"| K["Bitbucket từ chối push"]
    J -->|"Có"| H
```

Mô hình này cho phép người viết mã đóng góp qua PR, còn việc cập nhật nhánh phát hành được kiểm soát riêng. **Branch restrictions** xác định người có quyền thực hiện hành động; **merge checks** xác định các điều kiện PR cần đáp ứng khi được áp dụng/cưỡng chế.

## 3. Ba lớp quyền trong Bitbucket Cloud

### 3.1. Repository permissions: quyền nền

Ở cấp repository, các quyền cơ bản thường được hiểu như sau:

| Quyền repository | Tác dụng điển hình |
| --- | --- |
| **Read** | Xem và clone mã (đối với repository private cần được cấp quyền). |
| **Write** | Đọc và push commit/branch khi không bị chính sách nhánh chặn. Có thể tham gia quy trình PR theo quyền hiệu lực. |
| **Admin** | Quản trị repository, quyền và các thiết lập như branch restrictions. Cần giới hạn người có vai trò quản trị. |

Quyền repository có thể được cấp trực tiếp hoặc qua nhóm/project, tùy cấu hình Bitbucket Cloud. **Write là điều kiện nền để đóng góp mã nhưng không phải giấy phép cập nhật mọi branch.** Quyền Admin cũng không thay thế việc thiết kế quy trình bảo vệ branch và giám sát thao tác quan trọng.

### 3.2. Branch restrictions: kiểm soát theo nhánh đích

Trong **Branch restrictions**, Bitbucket Cloud phân biệt:

- **Write access:** Ai được **đẩy mã trực tiếp lên branch** đã chọn (theo tên, kiểu hoặc pattern)?
- **Merge access via pull requests:** Ai được **hợp nhất PR vào branch** đó?

Ví dụ: `feature/*` mở cho nhóm `developers` phát triển; `main` chỉ cho người phụ trách phát hành push trực tiếp khi có lý do đặc biệt, trong khi nhóm `release-managers` có quyền merge PR vào `main`.

**Giới hạn cần nhớ:** Theo hướng dẫn Branch permissions hiện hành của Atlassian, một user/group đã được cấp **Write access** trực tiếp trên branch cũng tự có khả năng **merge via pull request** trên branch đó. Bởi vậy hai ô cấu hình **không phải hai danh sách độc lập hoàn toàn**. Nếu muốn tách nhiệm vụ thật rõ ràng, hãy **giới hạn danh sách người được push trực tiếp** vào nhánh được bảo vệ, chỉ bổ sung quyền merge PR cho người/phạm vi thích hợp, và kiểm tra quyền hiệu lực thực tế.

### 3.3. Merge checks: điều kiện trước khi nhập thay đổi

Sau khi cấp quyền merge, nhóm vẫn cần xác định **một PR phải đạt những kiểm tra nào**:

- Số lượng approval tối thiểu và/hoặc approval từ default reviewers.
- Không còn trạng thái **Changes requested**, nếu cấu hình kiểm tra này.
- Không còn **unresolved PR tasks**, nếu bật kiểm tra tương ứng.
- Có số lượng build thành công tối thiểu trên commit mới nhất, không có build thất bại/đang chạy theo chính sách được chọn.
- Nhánh nguồn không chậm quá nhiều commit so với nhánh đích, hoặc các điều kiện khác được hỗ trợ.

**Lưu ý về gói dịch vụ:** Bitbucket Cloud cho phép thiết lập các kiểm tra khuyến nghị; trên các gói không có chế độ cưỡng chế tương ứng, trạng thái chưa đạt có thể chỉ tạo **cảnh báo** mà người có quyền merge vẫn tiếp tục được. Khả năng bật **Prevent a merge with unresolved merge checks** và một số kiểm soát nâng cao thuộc **Bitbucket Premium**. Vì vậy **Merge checks được cấu hình ≠ chắc chắn hệ thống đã chặn Merge**; phải xác nhận chính xác chế độ đang hiệu lực. Branch permissions giới hạn người push/merge là cơ chế riêng cần được kiểm tra đồng thời.

## 4. Thiết kế ma trận quyền theo trách nhiệm

Xét nhóm phát triển API với bốn vai trò:

- **Developer:** An, Bình, Dũng; làm việc trên `feature/*`.
- **Reviewer:** nhóm kỹ sư được giao xem mã, nhận xét và phê duyệt PR.
- **Release manager:** Chi, có trách nhiệm quyết định đưa thay đổi vào nhánh phát hành.
- **Repository admin:** người cấu hình quyền/branch restrictions; quyền này chỉ cấp cho số ít người cần quản trị.

Một chính sách minh họa:

| Vai trò | Push `feature/*` | Push trực tiếp `main` | Merge PR vào `main` | Review / Approve |
| --- | --- | --- | --- | --- |
| Developer | Có, khi có Write repository | Không | Không | Có thể review theo phân công/quyền |
| Reviewer | Nếu có Write phù hợp | Không | Không, trừ khi đồng thời thuộc nhóm có quyền merge | Có |
| Release manager | Nếu có Write phù hợp | Không cần cấp theo mặc định | Có | Có thể review nhưng không nên tự thay thế yêu cầu approval độc lập |
| Người được cấp quyền sửa khẩn cấp trực tiếp | Theo quyền được cấp | Có, chỉ trong phạm vi thật cần | **Có thể merge PR tự động theo quy tắc Write access** | Theo quyền và quy trình |
| Repository admin | Theo quyền và branch restrictions hiệu lực | Không nên dùng Admin như tài khoản phát triển thường ngày | Theo quyền hiệu lực và chính sách | Theo phân công |

Bảng mô tả **mục tiêu phân quyền của nhóm**, không phải các vai trò cố định có sẵn trong Bitbucket. Một người có thể thuộc nhiều nhóm; quyền thực tế là kết quả của các quyền nền, nhiều branch restrictions chồng lấn và các chính sách hiện hành.

**Thực hành tốt:** Không đưa toàn bộ nhóm `developers` vào danh sách **Write access** trực tiếp của `main` chỉ để họ có thể merge PR. Hãy dùng ô **Merge access via pull requests** cho đúng nhóm được phép merge, vì cấp quyền Write trực tiếp mở thêm một con đường cập nhật `main` ngoài PR.

## 5. Cấu hình trong giao diện Bitbucket Cloud

Thao tác này dành cho người có quyền quản trị tương ứng. Người học có thể thực hành trong repository thử nghiệm được tổ chức cho phép; tránh tự đổi chính sách của repository sản xuất.

### 5.1. Chọn đúng repository và nhánh cần bảo vệ

1. Đăng nhập Bitbucket Cloud bằng tài khoản được cấp quyền quản trị.
2. Mở đúng **workspace → project → repository**.
3. Trong menu repository, chọn **More actions (…) → Settings**.
4. Dưới nhóm **Workflow**, mở **Branch restrictions**.
5. Chọn **Add a branch restriction**.
6. Trong trường branch/pattern, chọn `main` (hoặc `release/*` theo quy trình nhóm).

Bitbucket có thể cung cấp các kiểu nhánh theo branching model và pattern có dấu `*`. Nếu cấu hình `main`, đừng mặc định rule đó cũng bảo vệ `release/1.8`; cần xem các tên branch/pattern thực tế.

### 5.2. Thiết lập Write access và Merge via pull requests

Trong phần **Branch permissions** của restriction vừa tạo:

1. Ở **Write access**, chọn tùy chọn giới hạn ghi trực tiếp cho **những người/nhóm cụ thể**. Trong tình huống mẫu, chỉ cấp cho một tài khoản hoặc nhóm vận hành được phép xử lý trường hợp khẩn cấp; nếu chính sách giao diện và quy trình cho phép khóa hoàn toàn ghi trực tiếp, áp dụng cấu hình phù hợp và xác minh.
2. Ở **Merge access via pull requests**, chọn chỉ **những người/nhóm được phép merge**; ví dụ `release-managers`.
3. Kiểm tra cẩn thận **người được cấp Write trực tiếp** vì họ có thể có quyền merge PR theo mặc định, ngay cả khi không được nhập vào danh sách Merge riêng.
4. Lưu bằng **Save** và kiểm tra rule đã xuất hiện đúng branch/pattern.

Ví dụ cấu hình khái niệm:

```text
Repository: acme-dev/customer-api
Protected branch: main

Write access (direct push):
  emergency-maintainers (danh sách hạn chế)

Merge access via pull requests:
  release-managers

Effective merge access có thể bao gồm:
  release-managers + emergency-maintainers

Developer vẫn push feature/* theo quyền Write repository,
nhưng không được push trực tiếp main.
```

Nếu tổ chức yêu cầu **không ai được phép push trực tiếp `main`**, hãy dùng kiểu hạn chế tương ứng mà giao diện hiện tại hỗ trợ và **kiểm tra bằng tài khoản thử nghiệm**. Không dựa vào việc để trống một danh sách khi chưa xác minh ý nghĩa của nó. Đồng thời rà soát các quyền ngoại lệ, người quản trị và thông tin quyền kế thừa.

### 5.3. Thêm merge checks phù hợp

Trong restriction cho `main`, mở khu vực **Merge settings / Add merge checks** theo giao diện:

| Kiểm tra | Thiết lập ví dụ | Tác dụng |
| --- | --- | --- |
| Minimum approvals | `2` | Khuyến khích/cưỡng chế ít nhất hai approval hợp lệ theo cấu hình. |
| No changes requested | Bật | Cảnh báo/chặn nếu reviewer còn trạng thái yêu cầu thay đổi. |
| No unresolved pull request tasks | Bật | Đảm bảo task được giải quyết trước khi merge nếu kiểm tra được thực thi. |
| Successful builds | `1` hoặc nhiều hơn theo chính sách | Dựa trên build status của commit mới nhất (Pipelines hoặc tích hợp CI). |
| Reset approvals on source change | Khi gói/tính năng hỗ trợ | Buộc review lại sau khi source branch thay đổi. |

Nếu workspace có **Premium** và cần cưỡng chế kiểm tra, bật tùy chọn tương ứng **Prevent a merge with unresolved merge checks**. Với gói khác, thông báo thiếu approval/build **có thể chỉ là lời nhắc** và không ngăn người có quyền merge; cần có quy trình review thực tế, và không công bố policy như một bảo đảm kỹ thuật khi chưa kiểm tra.

### 5.4. Cấu hình ở cấp project khi nhiều repository cùng chính sách

Nếu project có nhiều repository phải tuân cùng chính sách, quản trị viên có thể cấu hình **Project settings → Branch restrictions**. Các hạn chế cấp project được thực thi trên các repository trong project. Khi repository có thêm rule riêng, cần kiểm tra **tổng hợp các rule** và xác nhận không có quyền ngoài ý muốn.

Các rule có thể **chồng lấn**, ví dụ pattern `*` cùng với rule cụ thể `main`. Không suy đoán rule mới sẽ tự ghi đè hoàn toàn rule cũ; theo tài liệu Atlassian, người/nhóm được cho phép bởi các rule chồng lấn có thể được tổng hợp trong kết quả. Cần thử bằng tài khoản phù hợp với từng nhánh thực tế.

## 6. Quy trình Git khi developer được push feature nhưng không được merge

Developer An có quyền Write trong repository `customer-api`, nhưng bị giới hạn quyền ghi và merge trên `main`.

```bash
git clone https://bitbucket.org/acme-dev/customer-api.git
cd customer-api

# Đồng bộ nhánh nền theo quy ước nhóm
git switch main
git pull --ff-only origin main

# Tạo branch dành riêng cho công việc
git switch -c feature/validate-customer

# Sau khi thay đổi mã và kiểm tra .gitignore / secret:
git add src/customers/validate.ts test/customers/validate.spec.ts
git commit -m "fix: validate customer input"
git push -u origin feature/validate-customer
```

Đây là lệnh minh họa, chỉ chạy khi repository, tệp và quyền thực tế tồn tại; nhánh mặc định có thể không phải `main`. Nếu Git yêu cầu xác thực, dùng SSH key hoặc HTTPS credential phù hợp với remote. Việc `git push` feature thành công nghĩa là có quyền cập nhật **nhánh nguồn**; **không chứng minh có quyền push vào `main`**.

An mở PR trên Bitbucket:

```text
Source:      feature/validate-customer
Destination: main
Title:       fix: validate customer input
Reviewer:    nhóm backend / security theo chính sách
```

Reviewer kiểm tra diff, yêu cầu sửa nếu cần và approve. Pipeline chạy test/scan theo cấu hình. Khi các điều kiện đạt, người có **Merge access via pull requests** (ví dụ Chi) tiến hành merge. Các commit được đưa vào `main` theo chiến lược merge đã bật, dù An không được phép push trực tiếp `main`.

### Cần kiểm tra phạm vi PR trước khi merge

```bash
git fetch origin

# Các commit của feature chưa nằm ở nhánh đích
git log origin/main..origin/feature/validate-customer --oneline

# Diff từ điểm tách nhánh đến source
git diff --stat origin/main...origin/feature/validate-customer
```

Lệnh `git diff A...B` so sánh từ merge-base(A, B) đến `B`. Hãy kiểm tra thêm tab **Commits** và **Files changed** trên PR để chắc chắn không có tệp nhạy cảm, commit ngoài phạm vi hoặc nhánh đích sai.

## 7. Kiểm tra phân quyền theo vai trò, tránh thay đổi dữ liệu thật

Không nên thử quyền bằng cách cố push commit vào `main` của repository sản xuất. Hãy tạo **repository/branch thử nghiệm** hoặc sử dụng môi trường được quản trị viên cho phép rồi dùng các tài khoản thử nghiệm hợp lệ.

### Ma trận kiểm thử mẫu

| Tình huống thử nghiệm | Kết quả kỳ vọng nếu cấu hình theo phần 5 |
| --- | --- |
| Developer push lên `feature/test-permissions` | **Cho phép** nếu có Write repository và nhánh source không bị chặn. |
| Developer push trực tiếp lên `main` thử nghiệm | **Từ chối** vì không có Write access trên nhánh bảo vệ. |
| Developer tạo PR `feature/test-permissions → main` | **Cho phép** theo quyền và chính sách PR. |
| Developer thử merge PR vào `main` | **Từ chối** nếu không có Merge access hiệu lực. |
| Release manager được cấp Merge access hợp nhất PR | **Cho phép khi đáp ứng các giới hạn và merge checks đang được thực thi**. |
| Người chỉ có Write access trực tiếp `main` thử merge PR | **Có thể được cho phép theo quyền merge tự động kế thừa từ direct Write**; phải xác minh. |
| Release manager merge khi build chưa đạt / thiếu approval | **Cảnh báo hoặc từ chối** tùy gói, cấu hình cưỡng chế và các quy tắc khác. |
| Người chỉ có Read mở PR / push feature | Không suy ra có quyền push; phải kiểm tra quyền thực tế. |

Đối với hoạt động push thử, dùng commit và branch **chỉ phục vụ thực hành**, có thể xóa theo chính sách sau khi xác nhận. Nếu thử bị chặn, lưu **tên tài khoản thử, nhánh, hành động, thông báo lỗi và thời điểm**; tránh gửi token hoặc khóa SSH trong báo cáo. Nếu tài khoản đang có nhiều nhóm quyền, hãy ghi nhận tư cách thành viên trước khi kết luận policy đúng/sai.

### Phân biệt lỗi xác thực, quyền repository và branch restriction

| Hiện tượng | Khả năng cần kiểm tra |
| --- | --- |
| `Permission denied (publickey)` khi kết nối SSH | Chưa chứng minh danh tính SSH; kiểm tra key/agent và public key đăng ký. |
| HTTPS báo `401` hoặc liên tục yêu cầu credential | Token/Git Credential Manager chưa hợp lệ. |
| Không push được bất kỳ branch nào | Thiếu Write repository, token thiếu scope hoặc remote sai. |
| Push `feature/*` được nhưng `main` bị từ chối | Branch restrictions trên `main` đang kiểm soát Write access. |
| Tạo được PR nhưng không thấy / không dùng được Merge | Thiếu Merge access, PR chưa đủ điều kiện hoặc còn conflict. |
| Có quyền merge nhưng PR hiển thị build/approval chưa đạt | Kiểm tra merge checks và có bật **chế độ cưỡng chế** hay chỉ cảnh báo. |
| Một người bị hạn chế vẫn merge được | Có thể thuộc nhóm/role khác, được Write trực tiếp, gặp rule chồng lấn hoặc có ngoại lệ; cần kiểm tra quyền hiệu lực. |

## 8. Tình huống tổ chức: release manager độc lập với developer

**Tình huống:** Nhóm phát triển dịch vụ thanh toán có 6 developer, 2 reviewer và 1 release manager. API thanh toán cần hạn chế thay đổi trực tiếp trên nhánh phát hành để giảm rủi ro sai nghiệp vụ.

### Quy trình đề xuất

1. Developer có Write repository để push feature branch riêng và cập nhật PR.
2. Rule `main` giới hạn **Write access trực tiếp** vào một nhóm vận hành rất nhỏ hoặc không cấp cho nhân viên phát triển thường ngày.
3. Rule `main` cấp **Merge access via pull requests** cho release manager hoặc nhóm được ủy quyền theo quy trình.
4. PR cần ít nhất **hai approval từ reviewer phù hợp**, không còn task bắt buộc và có build/test pass; phải kiểm tra khả năng cưỡng chế của gói Bitbucket đang dùng.
5. Khi nguồn PR đổi sau review, nhóm yêu cầu kiểm tra lại; nếu có tính năng reset approvals, cấu hình phù hợp.
6. Release manager xác nhận branch đích, kết quả kiểm tra và lịch phát hành rồi mới merge.
7. Bitbucket Pipelines hoặc tích hợp triển khai chạy theo cấu hình của nhóm; người merge PR **không tự động là người bấm deploy** nếu quy trình phát hành tách riêng.

### Vì sao không cho developer push trực tiếp `main`?

Nếu developer có thể push trực tiếp, họ có thể cập nhật `main` mà **không đi qua hành động merge PR**, làm giảm hiệu quả những merge checks chỉ áp dụng khi merge pull request. Việc yêu cầu PR tạo ra bản ghi review và điểm kiểm soát chung. Tuy nhiên, một số nhánh khẩn cấp hoặc tài khoản vận hành vẫn có thể được cấp quyền ngoại lệ; các ngoại lệ cần được giới hạn, giám sát và có quy trình phê duyệt rõ ràng.

### Nếu cần sửa nóng production?

Quy trình xử lý sự cố có thể dùng nhánh `hotfix/*` và PR vào nhánh release với người review/merge được chỉ định. Nếu tổ chức cho phép **push trực tiếp khẩn cấp**, quyền đó phải được quản lý theo cách riêng: ai cấp, dùng khi nào, ghi nhật ký ở đâu, kiểm tra hậu kiểm ra sao và thu hồi khi xong. Tránh cấp quyền đặc biệt thường trực cho cả nhóm chỉ vì có thể phát sinh một tình huống khẩn cấp.

## 9. Bot, runner và Bitbucket Pipelines có được push/merge không?

Tích hợp CI/CD có thể tạo commit cập nhật phiên bản, changelog, tag, hoặc mở PR tự động. Nhưng credential của **runner/Pipelines** phải được cấp quyền theo đúng nhiệm vụ:

- **Pipeline chỉ chạy test/build:** thường không cần quyền ghi trực tiếp lên `main`; dùng quyền truy cập phù hợp với nguồn mã và tài nguyên cần thiết.
- **Pipeline tạo PR:** cần khả năng ghi vào branch nguồn và quyền API/PR phù hợp; sau đó vẫn đi qua review và merge checks.
- **Pipeline cập nhật `main` theo yêu cầu phát hành:** cân nhắc cơ chế **Pipelines write access** được Atlassian hỗ trợ cho các branch source đáng tin cậy, với scopes Git cần thiết và kiểm soát theo policy. Không mặc định mọi Pipeline đều được quyền push nhánh bảo vệ.
- **Runner tự quản lý:** là môi trường thực thi công việc, không tự tạo quyền Git; phạm vi quyền phụ thuộc credential, cấu hình Pipelines và branch restrictions.
- **Webhook:** là thông báo sự kiện đến hệ thống bên ngoài; nhận webhook không có nghĩa hệ thống đó được phép push hoặc merge.

Đừng dùng token cá nhân của developer làm credential chung cho bot nếu có cách cấp quyền dịch vụ phù hợp. Hạn chế scopes, bảo vệ secrets trong hệ thống CI/CD, xoay vòng/thu hồi credential khi cần và theo dõi các hành động tự động có ảnh hưởng đến nhánh phát hành.

## 10. Những hiểu nhầm dễ gây hỏng chính sách

**Nhầm 1 — “Đã có Write trên repository thì chắc chắn push được `main`.”**  
Sai. Branch restrictions có thể chặn push trực tiếp vào `main` trong khi vẫn cho push `feature/*`.

**Nhầm 2 — “Đã được merge PR thì cũng được push trực tiếp.”**  
Không nhất thiết. Merge access qua PR có thể được cấp cho người không nằm trong danh sách Write access trực tiếp của nhánh đích.

**Nhầm 3 — “Write access trực tiếp và Merge access qua PR là hai danh sách hoàn toàn độc lập.”**  
Chưa đúng. Trong cơ chế Bitbucket Cloud được Atlassian mô tả, người có direct Write access trên nhánh cũng có quyền merge qua PR. Cần kiểm tra **quyền hiệu lực**, đặc biệt khi nhóm quyền giao nhau.

**Nhầm 4 — “Đã thiết lập hai approvals thì Bitbucket chắc chắn chặn merge nếu thiếu.”**  
Không phải với mọi gói và cấu hình. Merge checks có thể chỉ cảnh báo; muốn cưỡng chế phải có chế độ/tính năng phù hợp và bật kiểm tra cần thiết.

**Nhầm 5 — “Cấm push trực tiếp là đã bảo đảm mã được review.”**  
Vẫn cần reviewer phù hợp, kiểm tra PR, merge checks, quy trình xử lý thay đổi sau approval và khả năng kiểm toán.

**Nhầm 6 — “Admin hoặc bot luôn được phép bỏ qua tất cả chính sách.”**  
Không nên suy ra điều đó. Kiểm tra quyền cụ thể, rule chồng lấn, chức năng ngoại lệ và scopes credential; chính sách quản trị phải được thử trước khi công bố là bảo vệ thành công.

**Nhầm 7 — “Rule `main` tự động bảo vệ `release/1.8`.”**  
Sai nếu không có rule hoặc pattern tương ứng. Kiểm tra danh sách branch/pattern mà policy áp dụng, gồm cả branch mới.

## 11. Checklist triển khai và kiểm tra chính sách

- [ ] Đã xác định **repository**, project và branch cần bảo vệ.
- [ ] Danh sách người có **Write repository** không rộng hơn nhu cầu cộng tác.
- [ ] Write access **trực tiếp trên `main`** được giới hạn đúng người/nhóm, kể cả ngoại lệ khẩn cấp.
- [ ] Merge access via PR được cấp cho đúng nhóm chịu trách nhiệm phát hành.
- [ ] Đã xem xét việc direct Write access có thể kéo theo quyền merge qua PR.
- [ ] Không có branch restrictions cấp repository/project chồng lấn ngoài dự kiến.
- [ ] Các nhánh `main`, `develop`, `release/*` có chính sách phù hợp mục đích riêng.
- [ ] Merge checks về approval, task, build được thiết lập và kiểm tra **chế độ cưỡng chế hoặc chỉ cảnh báo**.
- [ ] Đã thử bằng tài khoản developer, release manager và người chỉ có Read trong repo thực hành.
- [ ] Đã xác nhận developer push feature được nhưng không push trực tiếp protected branch.
- [ ] Đã xác nhận chỉ người có Merge access hiệu lực mới merge được PR vào protected branch.
- [ ] Đã kiểm tra các trường hợp Pipelines/runner/bot có quyền ghi tự động (nếu sử dụng).
- [ ] Có quy trình xử lý sự cố, thu hồi quyền và xem xét lại policy định kỳ.

## 12. Bài thực hành

**Bối cảnh giả định:** Repository thử nghiệm `acme-dev/customer-api-sandbox`, nhóm `developers` gồm An/Bình và nhóm `release-managers` gồm Chi. Bạn có quyền quản trị môi trường thực hành; nếu chỉ có quyền Read, hãy mô tả cấu hình và mô phỏng kết quả trên giấy.

### Phần A — Phân quyền cho nhánh

1. Cho `developers` quyền Write repository để có thể push nhánh `feature/*`.
2. Tạo Branch restriction cho `main`; không thêm nhóm `developers` vào danh sách **Write access trực tiếp** của `main`.
3. Chỉ cấp **Merge access via pull requests** trên `main` cho `release-managers` và những người thuộc ngoại lệ đã được xác nhận.
4. Cấu hình merge checks khuyến nghị: tối thiểu một hoặc hai approvals, không còn task chưa xử lý, build thành công.
5. Ghi lại gói Bitbucket đang dùng và liệu các merge checks có đang **cưỡng chế** hay chỉ **cảnh báo**.

### Phần B — Thử luồng developer

Trong repo sandbox, An tạo branch và push một commit kiểm thử vô hại:

```bash
git switch main
git pull --ff-only origin main
git switch -c feature/check-permissions

# Tạo/sửa tệp tài liệu của bài thực hành, rồi:
git add README.md
git commit -m "docs: practice branch permissions"
git push -u origin feature/check-permissions
```

An mở PR `feature/check-permissions → main`. Người có quyền review xem thay đổi. **Không cần cố push thật lên `main` sản xuất** để chứng minh quyền bị chặn: chỉ thử trên repository sandbox với nội dung và tài khoản được phép.

### Phần C — Kiểm tra quyền merge và điều kiện chất lượng

1. Khi PR chưa đủ approval hoặc build chưa chạy, ghi nhận nút Merge và trạng thái kiểm tra đối với Chi; phân biệt cảnh báo và cưỡng chế.
2. Cho một tài khoản developer **không** có Merge access thử thao tác Merge trong sandbox; ghi nhận kết quả.
3. Khi task/test/approval đạt yêu cầu, Chi thử merge PR (nếu được phép thực hành) và xác minh branch `main` nhận thay đổi.
4. Xem xét một người được cấp direct Write access trên `main`: người đó có quyền merge PR theo policy hiện hành hay không?
5. Rà soát lại rule `*` hoặc project restriction để loại trừ quyền ngoài ý muốn.

### Câu hỏi tự kiểm tra

1. Quyền Write repository khác quyền Write trực tiếp trên `main` ở điểm nào?
2. Vì sao developer có thể tạo PR vào `main` nhưng không thể tự merge?
3. Một release manager có Merge access qua PR có bắt buộc phải được push trực tiếp vào `main` không?
4. Vì sao cấp direct Write access trên `main` có thể làm giảm hiệu quả của chính sách buộc review?
5. Nếu merge check có cấu hình hai approvals nhưng nút Merge vẫn bấm được khi mới một approval, cần kiểm tra điều gì?
6. Vì sao cần thử rule bằng các nhóm có quyền giao nhau?
7. Pipeline muốn push commit tự động vào nhánh phát hành cần được đánh giá những quyền và rủi ro nào?

**Gợi ý trả lời:** (1) Write repository là quyền nền, branch rule giới hạn thao tác trên `main`; (2) PR là đề xuất, còn Merge access trên nhánh đích được kiểm soát riêng; (3) không; (4) có thể cập nhật nhánh mà không đi qua PR checks; (5) gói dịch vụ và chế độ cưỡng chế; (6) quyền từ nhóm/rule có thể cộng dồn; (7) quyền Git/PR phù hợp, credential tối thiểu, branch restrictions, nguồn Pipeline đáng tin cậy và kiểm tra phát hành.

## 13. Tài liệu chính thức

- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): Write access, Merge access via pull requests, ví dụ chính sách nhánh và rule chồng lấn.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): cấu hình merge checks, approvals, build và khả năng cưỡng chế với Premium.
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): áp dụng restrictions cấp project, branch patterns và Pipelines write access.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): các thiết lập quản lý PR và quyền merge.
- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): quyền Read/Write/Admin.
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/): thao tác merge và điều kiện trong giao diện PR.

## Tổng kết

Trong Bitbucket Cloud, **Write repository** cho phép developer đóng góp mã, còn **Branch restrictions** xác định ai có thể push trực tiếp vào nhánh được bảo vệ và ai có thể merge PR vào đó. Khi thiết kế chính sách, cần nhớ người có direct Write access trên branch cũng có thể có quyền merge PR; vì vậy hãy cấp quyền ghi trực tiếp thật hạn chế và kiểm tra quyền hiệu lực. Kết hợp **review, tasks, Bitbucket Pipelines và merge checks** với chế độ thực thi phù hợp để thay đổi chỉ vào nhánh phát hành sau khi được kiểm chứng. Một chính sách tốt phải được xác minh bằng **vai trò, branch và tình huống thử nghiệm cụ thể**, không chỉ bằng việc đã lưu cấu hình.
