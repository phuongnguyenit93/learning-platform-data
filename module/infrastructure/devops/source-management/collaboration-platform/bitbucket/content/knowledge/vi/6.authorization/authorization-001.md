# Phân biệt quyền quản trị workspace, project và repository

Trong một nhóm dùng Bitbucket để phát triển phần mềm, câu hỏi **“ai được quản trị?”** phải luôn đi kèm **“quản trị ở phạm vi nào?”**. Người quản lý toàn bộ workspace cần công cụ cấp quyền và thiết lập chính sách chung; người phụ trách một project cần tổ chức những repository của sản phẩm; người quản trị một repository cần cấu hình kho mã và quy trình thay đổi của riêng kho đó. Trao quá nhiều quyền có thể khiến một thao tác nhầm ảnh hưởng tới hàng loạt nhóm; trao thiếu quyền làm tắc việc tạo repository, tổ chức review hoặc xử lý sự cố.

Bài học thuộc chương **Phân quyền** của mô-đun **`COLLABORATION_BITBUCKET`**, hỗ trợ mục tiêu tổ chức cộng tác qua workspace, Git repository, branch, pull request (PR) và code review; đồng thời kiểm soát merge checks, Bitbucket Pipelines, webhook, runner và bảo mật trong quy trình phát hành theo nhóm. Trọng tâm là **phân biệt phạm vi quản trị**, hiểu sự khác nhau giữa quyền hệ thống và vai trò làm việc, rồi kiểm tra quyền thực tế trước khi thao tác.

> **Phạm vi sản phẩm:** Phần giải thích theo mô hình **Bitbucket Cloud**, nơi có workspace chứa project và repository. **Bitbucket Data Center** dùng cách tổ chức và quản trị theo instance/project/repository, không nên gán nguyên mô hình workspace của Cloud sang Data Center. Tên màn hình, quyền chi tiết, cách kế thừa quyền, mức cưỡng chế merge checks và tính năng quản trị có thể phụ thuộc phiên bản, gói dịch vụ và chính sách tổ chức. Khi cấp quyền thật, luôn xác minh ở giao diện và tài liệu tương ứng với môi trường đang sử dụng.

## 1. Mục tiêu bài học

Sau bài này, người học có thể:

1. Phân biệt quản trị viên **workspace**, quản trị viên **project** và quản trị viên **repository** bằng phạm vi tác động và trách nhiệm.
2. Giải thích vì sao quyền `read`, `write`, `admin` khác với vai trò *developer*, *reviewer* và *maintainer*.
3. Xác định các nguồn tạo nên quyền hiệu lực: thành viên, nhóm, quyền ở từng cấp, branch restrictions và merge checks.
4. Thiết kế phân quyền cho một nhóm nhiều repository theo nguyên tắc **ít quyền nhất**.
5. Kiểm tra và xử lý tình huống người dùng xem được mã nhưng không push/merge được, hoặc quản trị viên kho không thể sửa cấu hình workspace.

## 2. Ba phạm vi quản trị trong Bitbucket Cloud

```mermaid
flowchart TD
    W["Workspace: acme-engineering"]
    W --> P1["Project: PAY / Payments"]
    W --> P2["Project: IDN / Identity"]
    P1 --> R1["Repository: payments-api"]
    P1 --> R2["Repository: payments-web"]
    P1 --> R3["Repository: payments-infra"]
    P2 --> R4["Repository: identity-service"]

    A["Workspace admin"] -. "Quản trị phạm vi workspace" .-> W
    B["Project admin PAY"] -. "Quản trị phạm vi PAY" .-> P1
    C["Repository admin"] -. "Quản trị kho payments-api" .-> R1
```

Sơ đồ thể hiện **phạm vi trách nhiệm**, không biểu diễn tất cả quy tắc kế thừa quyền. Một quyền được cấp ở cấp trên có thể tác động đến tài nguyên cấp dưới theo cơ chế Bitbucket hỗ trợ; điều này không khiến quản trị viên cấp dưới trở thành quản trị viên cấp trên.

| Phạm vi | Đối tượng được quản lý | Ví dụ công việc quản trị | Ranh giới cần nhớ |
| --- | --- | --- | --- |
| **Workspace administration** | Không gian làm việc, thành viên, nhóm, cài đặt tổ chức và tài nguyên thuộc phạm vi workspace. | Quản lý thành viên/nhóm, chính sách truy cập chung và các chức năng quản trị workspace được cung cấp. | Quyền quản trị ở cấp này có phạm vi rộng; không cấp chỉ vì một người cần sửa cài đặt một repository. |
| **Project administration** | Một project và thiết lập/quyền ở phạm vi project; các repository trực thuộc có thể chịu tác động theo cơ chế hỗ trợ. | Quản lý thông tin project, nhóm có quyền với project, quy tắc tổ chức repository. | Quản trị project `PAY` không mặc nhiên là quản trị project `IDN` hoặc toàn workspace. |
| **Repository administration** | Một Git repository cụ thể và cài đặt liên quan. | Cấp quyền truy cập kho, quản lý cấu hình repository, branch restrictions, PR/merge checks và tích hợp trong phạm vi được cấp. | Không tự động có quyền quản lý thành viên toàn workspace hay thay đổi project khác. |

**Ví dụ:** Bạn được giao quản lý cấu hình PR cho `payments-api`. Nhu cầu có thể được đáp ứng bằng quyền quản trị **repository** đó. Việc cấp quyền quản trị cả `acme-engineering` sẽ làm tăng phạm vi rủi ro và vi phạm nguyên tắc ít quyền nhất nếu không có trách nhiệm rộng hơn.

### 2.1. Workspace admin: quản lý không gian cộng tác

Workspace là nơi tổ chức có thể tập trung tài khoản, nhóm và nhiều project/repository. Người quản trị workspace thường chịu trách nhiệm:

- Quản lý thành viên và nhóm có quyền tham gia không gian làm việc theo các tính năng được hỗ trợ.
- Điều phối việc cấp/thu hồi quyền và phân công quản trị ở phạm vi dưới.
- Quản lý các tùy chọn tổ chức, bảo mật, liên kết và cài đặt workspace mà tài khoản/gói được cấp.
- Đảm bảo không gian làm việc có người chịu trách nhiệm khi thành viên chuyển đội, tài khoản bị thu hồi hoặc cấu trúc project thay đổi.
- Kiểm tra quyền truy cập trên diện rộng khi có sự cố bảo mật hoặc yêu cầu kiểm toán.

Quyền này đặc biệt nhạy cảm vì phạm vi tác động có thể bao trùm nhiều project, repository và thành viên. **Không** dùng tài khoản workspace admin thường trực cho các hoạt động hằng ngày nếu tài khoản công việc có quyền thấp hơn đã đủ. Xác thực mạnh, rà soát định kỳ và giới hạn số quản trị viên là những kiểm soát cần thiết.

### 2.2. Project admin: quản lý phạm vi sản phẩm hoặc dự án

Một project như `PAY` có thể gồm `payments-api`, `payments-web`, `payments-infra`. Người quản trị project giúp thống nhất cách tổ chức và phân quyền trong phạm vi sản phẩm:

- Quản lý thông tin, mục đích, owner và danh mục repository thuộc project.
- Cấu hình hoặc phối hợp cấp quyền ở cấp project, nếu tính năng và quyền hiệu lực cho phép.
- Tổ chức quy trình tạo/đưa repository vào project, chuyển giao owner và duy trì quy chuẩn của nhóm.
- Phối hợp với repository admin để đảm bảo nhánh bảo vệ, PR review và CI/CD áp dụng nhất quán.

**Không suy ra** người quản trị project có thể thay đổi mọi cấu hình của từng repository trong mọi phiên bản/gói Bitbucket. Khả năng quản lý repository, quyền kế thừa và thao tác với tích hợp cần được kiểm tra theo cơ chế cụ thể. Một người có quyền quản trị project `PAY` cũng không tự động có quyền quản lý project `IDN`.

### 2.3. Repository admin: quản lý một kho mã

Người quản trị repository tập trung vào **vận hành và bảo vệ kho Git cụ thể**:

- Quản lý người/nhóm có quyền với repository trong giới hạn hệ thống.
- Thiết lập cài đặt repository, nhánh mặc định và quyền truy cập kho.
- Cấu hình **branch restrictions** và **merge checks** phù hợp để giảm merge thiếu review hoặc thiếu kiểm thử, khi có quyền và tính năng hỗ trợ.
- Quản lý hoặc phối hợp cấu hình PR, Pipelines, webhook, biến môi trường, runner và các tích hợp theo chính sách tổ chức.
- Hỗ trợ xử lý vấn đề truy cập, đổi tên/chuyển ownership và quản lý vòng đời kho khi được giao.

Một repository admin có thể thực hiện những thao tác ảnh hưởng lớn đến **chính repository đó**. Đặc biệt, khả năng điều chỉnh bảo vệ nhánh, credential triển khai hoặc webhook phải được quản lý cẩn trọng. Tuy nhiên, việc quản trị `payments-api` không đồng nghĩa được sửa thành viên workspace hay quản trị `identity-service`.

## 3. Tách quyền truy cập khỏi vai trò làm việc

Trong quá trình review, các tên gọi **developer**, **reviewer**, **tech lead** hay **release manager** mô tả công việc. Chúng không nhất thiết là các mức quyền hệ thống được Bitbucket định nghĩa tương ứng. Một reviewer có thể cần xem diff, comment và approve, nhưng **được mời làm reviewer không đồng nghĩa có quyền merge hoặc thay đổi cấu hình kho**.

Các mức quyền thường gặp cần hiểu theo khả năng thao tác, với lưu ý rằng tên/chi tiết ở từng phạm vi có thể khác:

| Nhóm quyền | Mục đích chung | Ví dụ nhu cầu | Không nên tự suy ra |
| --- | --- | --- | --- |
| **Read** | Xem hoặc lấy nội dung repository mà người dùng được phép tiếp cận. | Đọc mã, clone/fetch, tham khảo tài liệu kỹ thuật. | Có thể push, cấu hình repository hoặc tự động có quyền approve PR. |
| **Write** | Đóng góp thay đổi vào repository trong giới hạn cho phép. | Push nhánh tính năng, tạo PR, sửa commit. | Có thể push vào nhánh bảo vệ, merge khi chưa đủ checks hoặc thay đổi quyền repository. |
| **Admin** | Quản lý cài đặt và quyền trong **phạm vi được cấp**. | Quản trị cấu hình repo hoặc project/workspace được giao. | Trở thành admin ở mọi cấp, được phép bỏ qua mọi quy tắc merge hoặc có quyền nghiệp vụ phê duyệt phát hành. |

**Ví dụ:** Nhân viên phát triển có quyền `write` tại `payments-api` nhưng bị từ chối push lên `main`. Đây có thể là kết quả **đúng chính sách** vì nhánh `main` có branch restrictions yêu cầu đưa thay đổi qua PR, không phải dấu hiệu thiếu quyền quản trị workspace.

Khi xét quyền trên Bitbucket, cần tách bốn câu hỏi:

1. Người dùng **được xác thực** bằng tài khoản, SSH key hoặc credential hợp lệ chưa?
2. Người dùng/nhóm có **quyền truy cập repository** từ các nguồn cấp quyền hợp lệ chưa?
3. Hành động cụ thể có chịu **branch restrictions** hoặc **merge checks** không?
4. Người dùng có quyền **quản lý cấu hình** ở đúng phạm vi nơi cần thay đổi không?

Một câu trả lời “có” ở bước trước **không thay thế** các điều kiện ở bước sau.

## 4. Quyền hiệu lực: cá nhân, nhóm, project và repository

Không nên nhìn duy nhất một dòng “người dùng có quyền write” rồi kết luận người đó có thể làm mọi việc. Quyền hiệu lực thường chịu tác động của nhiều nguồn:

- **Tư cách thành viên và nhóm:** người dùng có thể thuộc nhiều nhóm với các quyền khác nhau.
- **Quyền ở cấp workspace hoặc project:** có thể tạo quyền truy cập xuống repository theo cơ chế được hỗ trợ.
- **Quyền cấp trực tiếp cho repository:** có thể khác với quyền mà người quản trị nghĩ người dùng đang có.
- **Quyền thông qua token, SSH key, access key hoặc tài khoản dịch vụ:** danh tính tác vụ tự động cần được đánh giá riêng với tài khoản cá nhân.
- **Các giới hạn cho thao tác:** branch restrictions, trạng thái PR, merge checks và quyền triển khai có thể khiến thao tác bị chặn dù đã đọc/ghi được kho.

Sự kết hợp và thứ tự áp dụng quyền phụ thuộc Bitbucket Cloud/Data Center, cấu hình, phiên bản và loại quyền. **Không dùng một phép cộng quyền tự nghĩ ra như “cứ là project admin thì chắc chắn là repo admin”**. Hãy kiểm tra quyền hiệu lực trong giao diện/quy trình của nền tảng đang dùng và thử hành động phù hợp bằng danh tính đại diện.

### 4.1. Ví dụ xác định quyền hiệu lực

Nhóm `Payments Developers` được phép đóng góp vào `payments-api`. Nhóm `Payments Maintainers` chịu trách nhiệm cấu hình và bảo vệ kho. Thành viên An có quyền write thông qua nhóm phát triển; Bình phụ trách quản trị cấu hình kho; Cường quản lý nhóm và thành viên workspace.

| Người | Trách nhiệm công việc | Phạm vi quyền cần cấp | Hành động được mong đợi |
| --- | --- | --- | --- |
| **An** | Developer | Đọc/ghi các repository được phân công. | Tạo branch, push thay đổi hợp lệ, mở PR. |
| **Bình** | Maintainer/repository admin | Quản trị `payments-api` trong phạm vi phù hợp. | Điều chỉnh branch restrictions và cấu hình repository theo quy trình. |
| **Cường** | Workspace admin | Quản trị `acme-engineering`. | Quản lý thành viên/nhóm và chính sách ở cấp workspace. |
| **Dung** | Reviewer từ nhóm bảo mật | Quyền xem và khả năng review cần thiết, theo cấu hình. | Đọc PR, comment và chấp thuận khi được phép; không cần sửa cấu hình workspace. |

Nếu An được yêu cầu cập nhật merge checks, người phụ trách nên cân nhắc để Bình thực hiện, hoặc cấp **quyền có phạm vi đủ hẹp** theo chính sách thay vì nâng An thành workspace admin. Nếu Cường đang là workspace admin, vai trò đó không tự thay thế trách nhiệm của reviewer trong đánh giá một PR cụ thể.

### 4.2. Branch restrictions và merge checks không giống quyền admin

Ba cơ chế thường bị nhầm lẫn:

| Cơ chế | Kiểm soát điều gì? | Ví dụ |
| --- | --- | --- |
| **Quyền repository** | Ai được đọc, đóng góp hoặc quản lý repository. | Nhóm `Payments Developers` có quyền write. |
| **Branch restrictions** | Ai được push/merge hoặc thực hiện hành động trên nhánh khớp quy tắc, theo khả năng cấu hình. | Chỉ người được chỉ định mới được thao tác trực tiếp trên `main`. |
| **Merge checks** | Những điều kiện PR phải thỏa để merge, với mức thực thi tùy tính năng/gói. | Yêu cầu approval, hoàn tất các task và build đạt. |

**Approval** là ý kiến rà soát; **quyền merge** là khả năng thao tác; **merge check** là điều kiện quy trình. Một PR có hai approval vẫn có thể không merge được vì thiếu quyền, task chưa hoàn thành, pipeline lỗi hoặc giới hạn nhánh. Ngược lại, người có quyền quản trị không nên mặc nhiên vượt quy trình: kiểm tra xem các check là cảnh báo hay được cưỡng chế trong gói dịch vụ thực tế.

## 5. Bảng so sánh quyền theo thao tác

Bảng dưới là **định hướng phân công trách nhiệm**, không phải bảng cấp quyền cố định có thể áp dụng nguyên xi cho mọi phiên bản Bitbucket:

| Tác vụ | Workspace admin | Project admin | Repository admin |
| --- | --- | --- | --- |
| Quản lý thành viên và nhóm toàn workspace | **Phạm vi quản trị chính** | Không có quyền toàn workspace chỉ nhờ vai trò này. | Không có quyền toàn workspace chỉ nhờ vai trò này. |
| Tạo hoặc cấu hình project | Theo quyền workspace được cấp. | Quản lý project mình phụ trách; tạo project khác cần quyền phù hợp. | Không mặc nhiên tạo/quản trị project khác. |
| Quản lý quyền ở cấp project `PAY` | Theo chính sách và quyền của workspace. | **Phạm vi quản trị chính** nếu tính năng hỗ trợ. | Không mặc nhiên quản trị quyền project. |
| Quản lý quyền repository `payments-api` | Có thể thực hiện nếu quyền hiệu lực và chính sách cho phép. | Có thể được phép qua quyền project, cần xác minh. | **Phạm vi quản trị chính** của repository được giao. |
| Sửa branch restrictions / merge checks | Cần quyền cấu hình có hiệu lực trên repository. | Có thể cần thêm quyền repository tương ứng. | Thường nằm trong công việc quản trị repository khi được cấp. |
| Chỉnh pipeline, webhook, runner hoặc secret | Phụ thuộc phạm vi tích hợp, quyền repo/workspace và chính sách CI/CD. | Không mặc nhiên kiểm soát mọi runner hoặc deployment. | Chỉ các cấu hình nằm trong quyền được cấp; có thể phối hợp DevOps. |
| Clone/commit/push/approve/merge | Phụ thuộc quyền repo, nhánh và quy trình. | Phụ thuộc quyền repo, nhánh và quy trình. | Phụ thuộc chính sách tương ứng; **admin không đồng nghĩa review đã đạt**. |

Với một người vừa là workspace admin vừa là developer, các quyền kỹ thuật có thể cùng tồn tại. Tuy nhiên, tổ chức vẫn nên quy định rõ **ai tạo thay đổi, ai review và ai phê duyệt ngoại lệ**, tránh để một cá nhân tự thay chính sách rồi tự merge thay đổi nhạy cảm mà không có dấu vết.

## 6. Thiết kế phân quyền theo nguyên tắc ít quyền nhất

Nguyên tắc **least privilege** yêu cầu mỗi cá nhân hoặc tài khoản tự động chỉ nhận quyền cần thiết, trong phạm vi cần thiết và trong khoảng thời gian cần thiết. Đây là phương án mặc định khi mở rộng Bitbucket cho nhiều nhóm.

### 6.1. Các quyết định cần chốt trước

1. **Phân loại tài nguyên:** repository nào chứa mã thông thường; repository nào chứa IaC, cấu hình triển khai, thông tin nhạy cảm hoặc thành phần dùng chung.
2. **Xác định owner:** ai chịu trách nhiệm workspace, project và từng repository; ai nhận báo động CI/CD và ai xử lý yêu cầu cấp quyền.
3. **Tách nhóm công việc:** nhóm đọc, nhóm phát triển, người duy trì, người quản trị và tài khoản tự động.
4. **Cấp theo nhóm:** ưu tiên cấp quyền cho nhóm được quản lý tập trung, hạn chế các grant cá nhân khó theo dõi.
5. **Bảo vệ nhánh:** xác định quy trình PR, reviewer độc lập, kiểm thử và chính sách merge cho `main` hoặc branch phát hành.
6. **Kiểm tra quyền hiệu lực:** thử bằng danh tính đại diện ở từng nhóm, gồm tình huống có quyền đọc nhưng không được sửa hoặc merge.
7. **Ghi nhận và rà soát:** lưu người duyệt yêu cầu quyền, lý do, thời hạn nếu có, và định kỳ thu hồi quyền không còn cần thiết.

### 6.2. Ma trận phân quyền minh họa

Với workspace `acme-engineering`, project `PAY` và các repository thanh toán:

| Nhóm | Phạm vi | Mức quyền dự kiến | Lý do |
| --- | --- | --- | --- |
| `Workspace Owners` | Workspace `acme-engineering` | Quản trị workspace | Quản lý nhóm, thành viên và cài đặt chung. |
| `PAY Project Maintainers` | Project `PAY` | Quản trị project nếu hỗ trợ | Quản lý cấu trúc và quyền cấp project. |
| `PAY API Maintainers` | Repository `payments-api` | Quản trị repository | Cấu hình nhánh, tích hợp và bảo vệ kho. |
| `PAY Developers` | Repository cần đóng góp | Write | Tạo branch, push và mở PR. |
| `Security Reviewers` | Repository có PR cần rà soát | Quyền xem và review phù hợp | Đánh giá thay đổi bảo mật mà không cần quyền quản trị toàn workspace. |
| Tài khoản CI/CD | Kho và môi trường liên quan | Quyền tối thiểu cho tác vụ | Build/test/deploy được ủy quyền, tránh quyền admin rộng. |

Ma trận này là **đề xuất chính sách**, không tự thực thi bằng cách viết tên nhóm. Cần kiểm tra cơ chế cấp quyền hiện có ở từng cấp và tính năng review của bản Bitbucket đang sử dụng. Không giả định quyền `read` luôn đủ cho mọi nút approve/comment.

### 6.3. Tài khoản tự động cũng cần quản lý quyền

Bitbucket Pipelines, runner, webhook, integration và bot có thể dùng access token, SSH key, biến môi trường và tài khoản dịch vụ. Với những định danh này cần:

- Xác định ai là chủ sở hữu và quy trình thu hồi/xoay vòng credential.
- Giới hạn phạm vi token/khóa theo thao tác cần dùng; không cấp workspace admin chỉ để chạy một bước `git clone`.
- Cấp biến triển khai nhạy cảm theo môi trường và công việc phù hợp; tránh in secret ra log.
- Kiểm soát ai được chỉnh `bitbucket-pipelines.yml`, runner và endpoint webhook vì những thay đổi này có thể mở đường đến credential hoặc hệ thống bên ngoài.
- Rà soát quyền của bot khi nhóm ngừng sử dụng tích hợp hoặc chuyển repository sang project/workspace khác.

Quyền chạy pipeline và quyền sửa cài đặt pipeline **không nhất thiết cùng một mức**. Cần đánh giá riêng theo cách nền tảng và tổ chức triển khai.

## 7. Quy trình kiểm tra quyền trên giao diện Bitbucket Cloud

Các màn hình sau mang tính định hướng; vị trí và tên mục có thể thay đổi. Người kiểm tra cần là người có thẩm quyền xem các thiết lập tương ứng.

### 7.1. Bắt đầu từ đúng tài nguyên

1. Xác nhận workspace đang mở, ví dụ `acme-engineering`, tránh thao tác nhầm workspace cá nhân.
2. Tìm project, ví dụ `PAY`, rồi repository cụ thể, ví dụ `payments-api`.
3. Ghi rõ **tài khoản/nhóm**, **tác vụ mong muốn** và **tài nguyên đích** trước khi tìm nguyên nhân.
4. Mở cài đặt **Workspace settings**, **Project settings** hoặc **Repository settings** đúng với phạm vi cần kiểm tra.
5. Tìm các mục quản lý thành viên, nhóm hoặc quyền truy cập tương ứng; ghi lại quyền cấp trực tiếp, qua nhóm và từ cấp cao nếu được hỗ trợ.
6. Nếu thao tác liên quan push/merge, kiểm tra thêm **branch restrictions**, **merge checks** và trạng thái PR.

**Ví dụ yêu cầu:** “Nhóm `PAY Developers` cần push branch `feature/PAY-142-refund` lên `payments-api`, nhưng không được đẩy trực tiếp lên `main`”. Đây là yêu cầu ở **repository và branch**. Chỉ cần xem nhóm có quyền write và quy tắc nhánh có đúng dự kiến không; không có lý do mặc định để cấp quyền workspace admin.

### 7.2. Xác minh bằng thao tác phù hợp

Lệnh Git chỉ đọc có thể giúp phân biệt sự cố mạng/xác thực với việc truy cập repository:

```bash
# Thay workspace và repository bằng giá trị thật trong môi trường của bạn.
git ls-remote git@bitbucket.org:acme-engineering/payments-api.git HEAD
```

Lệnh trả về thông tin tham chiếu của kho nếu có quyền đọc và SSH được cấu hình đúng. Nó **không chứng minh** người dùng được push, approve PR, merge hay cấu hình repository. Với quyền ghi, hãy thử thao tác trên **branch thử nghiệm được phép** và tuân thủ quy trình nhóm; không thử push lên `main` bằng cách cố vô hiệu hóa branch restrictions.

Khi giao diện cho thấy quyền của nhóm đã đúng nhưng người dùng vẫn không làm được việc, đối chiếu tên tài khoản, thành viên nhóm, workspace/repository, nguồn cấp quyền và các giới hạn thao tác. Đừng nâng lên admin trước khi tìm ra điều kiện đang chặn.

## 8. Tình huống thực tế: ba yêu cầu cấp quyền

### Tình huống A — Một lập trình viên cần tạo pull request

Minh mới vào nhóm `Payments` và phải sửa lỗi API trong `payments-api`. Minh chỉ cần được cấp khả năng đọc/đóng góp vào repository theo chính sách; Minh tạo branch tính năng, push và mở PR. Nếu `main` chặn push trực tiếp, đó là **hành vi đúng**, và cách làm là gửi PR để được kiểm thử và review.

**Quyết định:** Cấp quyền repository theo nhóm phát triển, xác minh khả năng tạo branch/PR. Không cấp workspace admin hay project admin để giải quyết việc viết mã.

### Tình huống B — Tech lead cần thống nhất chính sách cho nhiều repository

Lan phụ trách project `PAY` gồm `payments-api`, `payments-web`, `payments-infra`. Lan cần quản lý danh mục project và phối hợp chính sách bảo vệ nhánh. Quyền project admin có thể phù hợp cho công việc ở phạm vi `PAY`; với cấu hình đặc thù trên từng repository, cần kiểm tra liệu quyền project có cho phép thao tác đó hay phải cấp thêm hoặc giao cho repository admin.

**Quyết định:** Phân quyền trong phạm vi project và các repository cần thiết, kiểm tra quyền hiệu lực trước khi thao tác. Không cấp quyền quản trị project `IDN` hay toàn workspace nếu Lan không cần.

### Tình huống C — Bộ phận IT cần thu hồi quyền người rời công ty

Người dùng nghỉ việc từng tham gia nhiều project và nhóm. Chỉ xóa quyền trên một repository là không đủ nếu quyền còn được cấp qua nhóm khác, workspace hoặc credential của tích hợp. Người quản trị workspace/bộ phận danh tính cần phối hợp vô hiệu hóa truy cập tổ chức, rà soát nhóm, token, SSH key và tài khoản tự động liên quan theo quy trình.

**Quyết định:** Xử lý ở cấp tổ chức/workspace và xác minh các grant ở project/repository; lưu bằng chứng thu hồi quyền. Người quản trị một repository không nên tự coi việc xóa một grant cục bộ là đã hoàn tất toàn bộ offboarding.

## 9. Lỗi phân quyền thường gặp và cách chẩn đoán

| Hiện tượng | Có thể do | Bước kiểm tra đúng |
| --- | --- | --- |
| Xem được repository nhưng không push được branch tính năng. | Chỉ có read, dùng sai tài khoản/key, hoặc branch bị giới hạn. | Kiểm tra write của user/nhóm và branch restrictions. |
| Push branch tính năng được nhưng bị chặn push `main`. | Nhánh `main` được bảo vệ. | Tạo PR, xác nhận chính sách thay vì yêu cầu workspace admin. |
| Đã approve PR nhưng nút merge bị vô hiệu. | Thiếu quyền merge, task chưa xong, check CI lỗi hoặc rule nhánh. | Xem thông báo của PR, branch restrictions, merge checks và quyền. |
| Được mời làm reviewer nhưng không approve được. | Quyền review/đọc không phù hợp hoặc thiết lập PR giới hạn thao tác. | Kiểm tra quyền hiệu lực và quy trình reviewer của phiên bản đang dùng. |
| Quản trị repository không thể thêm người vào workspace. | Tài khoản chỉ có phạm vi quản trị repo. | Chuyển yêu cầu tới workspace admin, tránh cấp rộng vượt nhu cầu. |
| Project admin không chỉnh được một webhook hoặc runner. | Cấu hình nằm ở phạm vi repository, workspace hoặc CI khác. | Xác định **nơi lưu cấu hình** và quyền tương ứng. |
| Người dùng vẫn xem được mã sau khi đã bị xóa quyền trực tiếp. | Còn quyền qua nhóm, cấp project/workspace, token hoặc credential khác. | Rà soát tất cả nguồn cấp quyền và danh tính sử dụng. |
| Một bot triển khai được vào production dù developer không được phép. | Bot hoặc runner có credential và phạm vi môi trường độc lập. | Kiểm tra token/key, quyền deployment và chủ sở hữu pipeline. |

**Nguyên tắc xử lý:** Xác minh danh tính → xác định tài nguyên → kiểm tra quyền cấp trực tiếp/qua nhóm/cấp trên → kiểm tra giới hạn branch và PR → điều chỉnh đúng phạm vi tối thiểu → thử lại. Tránh “sửa nhanh” bằng cách nâng quyền quản trị rộng rồi quên thu hồi.

## 10. Bài tập thực hành đề xuất

Giả sử tổ chức có workspace `acme-engineering`, project `PAY` và ba repository `payments-api`, `payments-web`, `payments-infra`. Bạn cần thiết kế quyền cho năm nhóm: `Workspace Owners`, `PAY Project Maintainers`, `PAY API Maintainers`, `PAY Developers` và `Security Reviewers`.

**Yêu cầu thực hiện trên môi trường thử nghiệm được cấp phép:**

1. Vẽ sơ đồ phạm vi của ba cấp, ghi rõ ai quản trị workspace, project và từng repository.
2. Gán cho `PAY Developers` quyền đủ để đọc mã, tạo branch tính năng và mở PR nhưng không thể tự push trực tiếp vào `main`.
3. Chỉ định người có quyền chỉnh branch restrictions và merge checks cho `payments-api`; xác nhận người này không cần quyền quản trị toàn workspace.
4. Thiết kế review có người rà soát độc lập, pipeline kiểm thử và điều kiện merge phù hợp tính năng môi trường.
5. Thử bằng ít nhất hai danh tính đại diện: một developer và một maintainer. Xác minh các thao tác **được phép** và **bị chặn theo chủ đích**.
6. Ghi nhận khác biệt nếu giao diện/phiên bản đang dùng không hỗ trợ một cấp quyền hoặc merge check cụ thể; đề xuất phương án kiểm soát tương đương được tổ chức duyệt.

**Kết quả mong đợi:** Bạn giải thích được tại sao developer không cần admin, repository admin không nhất thiết là project/workspace admin, và một PR hợp lệ vẫn phải tuân theo quyền merge cùng các điều kiện kiểm tra trước khi tích hợp.

## 11. Checklist phân quyền an toàn

**Trước khi cấp quyền**

- [ ] Đã xác định danh tính, tài nguyên và tác vụ cần thiết.
- [ ] Đã phân biệt quyền workspace, project và repository.
- [ ] Đã ưu tiên nhóm thay vì cấp hàng loạt quyền cá nhân.
- [ ] Đã chọn quyền thấp nhất đủ thực hiện công việc.
- [ ] Đã đánh giá repository nhạy cảm, secret CI/CD và quyền triển khai.

**Sau khi cấp quyền**

- [ ] Đã xác minh quyền hiệu lực từ các nguồn cấp quyền liên quan.
- [ ] Đã thử đọc/ghi vào branch được phép và xác nhận nhánh bảo vệ hoạt động.
- [ ] Đã kiểm tra PR, reviewer, merge checks và trạng thái pipeline tương ứng.
- [ ] Đã ghi nhận người phê duyệt và người sở hữu quyền.
- [ ] Đã có quy trình rà soát/thu hồi khi nhân sự hoặc nhu cầu thay đổi.

**Khi cần ngoại lệ**

- [ ] Có lý do, phạm vi, người phê duyệt và thời hạn rõ ràng.
- [ ] Hạn chế tối đa tài khoản có quyền admin rộng hoặc credential dùng chung.
- [ ] Ghi lại thao tác với nhánh/repository quan trọng để có thể truy vết.
- [ ] Thu hồi quyền tạm thời và thực hiện rà soát sau sự cố.

## 12. Ghi nhớ

Trong Bitbucket Cloud, **workspace admin** quản lý không gian cộng tác cấp cao; **project admin** quản lý phạm vi project được giao; **repository admin** quản lý cấu hình của repository cụ thể. Quyền **read/write/admin** là quyền hệ thống trong từng phạm vi; các vai trò **developer/reviewer/maintainer** là trách nhiệm công việc, không tự động thay thế quyền Git hay chính sách merge. Muốn biết một người có thể làm gì, cần xét quyền hiệu lực, branch restrictions, merge checks và cài đặt CI/CD liên quan. Thiết kế quyền ít nhất, ưu tiên nhóm và kiểm thử các hành động được phép/bị chặn giúp tổ chức cộng tác và phát hành mã theo nhóm an toàn hơn.
