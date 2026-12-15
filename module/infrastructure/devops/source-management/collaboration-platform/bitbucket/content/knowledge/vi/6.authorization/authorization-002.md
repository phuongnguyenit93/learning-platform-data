# Cấp quyền Read, Write và Admin theo nhiệm vụ

Khi một nhóm phát triển dùng Bitbucket để cộng tác, không phải ai tham gia dự án cũng cần quyền thay đổi mã nguồn hoặc cấu hình repository. Một thành viên kiểm thử có thể chỉ cần xem mã; lập trình viên cần tạo branch và đẩy commit; người phụ trách repository đôi khi cần cấu hình branch restrictions, reviewer hoặc webhook. **Chọn đúng quyền theo nhiệm vụ** giúp giảm khả năng vô tình thay đổi hoặc xóa dữ liệu, đồng thời giữ quy trình pull request và phát hành dễ kiểm soát.

Bài này thuộc mô-đun **COLLABORATION_BITBUCKET**, trong bối cảnh tổ chức cộng tác bằng workspace, repository Git, phân quyền, branch, pull request (PR), code review, merge checks, Bitbucket Pipelines, webhook và runner. Ví dụ và các bước giao diện chủ yếu dùng **Bitbucket Cloud**; Bitbucket Data Center có cách quản trị và tên màn hình khác nên cần dùng tài liệu đúng sản phẩm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích các mức **Read**, **Write**, **Admin** ở repository và mức **Create** bổ sung tại project của Bitbucket Cloud.
2. Chọn quyền tối thiểu tương ứng với công việc của người đọc mã, lập trình viên, maintainer, người phụ trách phát hành và quản trị viên.
3. Phân biệt quyền cấp qua **workspace**, **project**, **repository**, nhóm thành viên và các **branch restrictions**.
4. Thực hiện các bước cấp, điều chỉnh và thu hồi quyền trong giao diện Bitbucket Cloud.
5. Kiểm tra quyền hiệu lực bằng các thao tác Git thực tế và điều tra trường hợp quyền vẫn còn sau khi đã gỡ một lượt cấp.
6. Kết hợp quyền với PR, merge checks, Pipelines và nguyên tắc quyền tối thiểu.

## 2. Xác thực và phân quyền là hai bước khác nhau

**Xác thực** trả lời: “Đây là ai?” Ví dụ, người dùng đăng nhập Atlassian, dùng SSH key để kết nối Git hoặc cung cấp API token khi gọi API.

**Phân quyền** trả lời: “Người hoặc công cụ đã xác thực được phép làm gì với tài nguyên nào?” Bitbucket kiểm tra quyền ở cấp thích hợp khi người dùng đọc repository, đẩy commit, đổi cài đặt hay hợp nhất pull request.

Một token hợp lệ không có nghĩa được phép ghi mọi repository. Tương tự, có quyền Write không có nghĩa được thay đổi mọi branch; branch restrictions có thể giới hạn nơi được push và cách được merge.

```mermaid
flowchart LR
    I["Danh tính người dùng<br/>tài khoản, nhóm, thông tin xác thực"]
    W["Quyền truy cập<br/>workspace/ứng dụng"]
    P["Quyền project<br/>áp dụng tới các repository"]
    R["Quyền riêng repository<br/>được cấp trực tiếp"]
    B["Branch restrictions<br/>và merge checks"]
    A["Thao tác thực tế<br/>clone, push, merge, quản trị"]
    I --> W
    W --> P
    W --> R
    P --> B
    R --> B
    B --> A
```

Sơ đồ mô tả **các yếu tố cùng tham gia vào quyết định truy cập**, không phải thuật toán kiểm tra quyền theo thứ tự cứng nhắc. Một người có thể nhận quyền từ nhiều nhóm và ở nhiều cấp; vì vậy phải kiểm tra nguồn cấp quyền, điều kiện nhánh và kết quả thực tế.

## 3. Read, Write và Admin ở cấp repository

Đối với **quyền thành viên trên repository trong Bitbucket Cloud**, có ba mức chính:

| Mức quyền | Làm được | Không nên kỳ vọng từ quyền đó | Đối tượng thường dùng |
| --- | --- | --- | --- |
| **Read** | Xem mã, đọc lịch sử commit, clone và fetch repository private được cấp quyền; có thể fork theo quy định. | Không cho phép push trực tiếp lên repository nguồn; không cấp quyền thay đổi cài đặt repository. | Người kiểm toán mã, nhân sự hỗ trợ, đối tác chỉ cần đọc, công cụ kiểm tra tĩnh. |
| **Write** | Có khả năng của Read và có thể đóng góp mã, tạo commit trên máy rồi push thay đổi lên branch được phép. | Không tự cho quyền chỉnh sửa quyền người dùng, xóa repository hoặc bỏ qua branch restrictions/merge checks. | Lập trình viên, thành viên trực tiếp sửa code, một số bot có nhiệm vụ ghi. |
| **Admin** | Quản lý repository, gồm cấu hình, quyền người dùng/nhóm, branch settings và khả năng xóa repository theo quyền quản trị. | Không đồng nghĩa được quản lý toàn workspace hoặc tự động vượt qua mọi chính sách của tổ chức. | Maintainer thực sự chịu trách nhiệm cài đặt repository, quản trị viên kỹ thuật được chỉ định. |

**Read → Write → Admin** là thang quyền đối với **người dùng/nhóm ở repository**. Ví dụ, nếu chỉ cần kiểm tra diff trước khi review, không nên cấp Admin. Nếu cần cập nhật code, Write thường đủ, kết hợp quy tắc bảo vệ nhánh để review trước khi merge.

Một số tính năng ngoài Git còn có quyền hoặc quy tắc riêng. Để tham gia pull request và thao tác liên quan, hãy xem thiết lập repository, quyền tài khoản, quy tắc branch và tính năng đang được sử dụng; đừng suy diễn rằng một quyền Git tự cho phép mọi thao tác PR, Pipelines hoặc webhook.

### 3.1. Phân biệt mức quyền với lệnh Git

| Thao tác | Read | Write | Admin |
| --- | :---: | :---: | :---: |
| Xem repository private đã được cấp quyền | ✓ | ✓ | ✓ |
| `git clone` và `git fetch` từ repository đó | ✓ | ✓ | ✓ |
| Tạo commit **trên máy cá nhân** sau khi clone | ✓ | ✓ | ✓ |
| `git push` vào branch được phép ghi | — | ✓ | ✓ |
| Thay đổi cấu hình quyền hoặc xóa repository | — | — | ✓ |

**Lưu ý:** Tạo commit cục bộ là chức năng Git trên bản clone. Người có Read vẫn có thể chỉnh sửa bản sao và commit cục bộ; hạn chế Read nằm ở việc **không được push vào repository nguồn**. Muốn đóng góp, người này cần được cấp quyền Write hoặc làm việc qua một fork theo chính sách của nhóm.

### 3.2. “Admin” là quyền nhạy cảm

Repository Admin có thể thay đổi danh sách người có quyền truy cập, thiết lập branch, tích hợp và các cấu hình quan trọng, thậm chí xóa repository. Đây là quyền cần được quản lý như trách nhiệm vận hành.

Chỉ cấp Admin khi công việc **thực sự cần thay đổi thiết lập quản trị repository**. Người review code, phát triển tính năng hoặc triển khai ứng dụng không tự động cần Admin. Ưu tiên ít người quản trị, có người dự phòng và quy trình theo dõi thay đổi cấu hình.

## 4. Project và workspace có các mức quyền khác

Một sai sót phổ biến là áp dụng bảng Read/Write/Admin của repository cho mọi cấp tài nguyên. **Bitbucket Cloud có cấp quyền riêng theo phạm vi**:

| Phạm vi | Các quyền hoặc vai trò tiêu biểu | Tác dụng |
| --- | --- | --- |
| **Workspace / truy cập Bitbucket** | Quyền truy cập ứng dụng, workspace admin; mô hình quản trị tùy loại workspace. | Cho phép người dùng tham gia và quản trị workspace ở phạm vi được giao. |
| **Project** | **Read, Write, Create, Admin** | Áp dụng quyền lên **toàn bộ repository trong project**, gồm repository hiện có và repository tạo về sau. |
| **Repository** | **Read, Write, Admin** | Cho phép thao tác với **một repository cụ thể**. |
| **Branch** | Restrictions về push/merge, điều kiện merge | Giới hạn hành động trên branch hoặc mẫu tên branch, bổ sung cho quyền repository. |
| **API token / access token** | Scopes tương ứng với từng loại token | Giới hạn quyền của credential; **không phải** mức vai trò người dùng Read/Write/Admin. |

### 4.1. Project có thêm mức Create

Theo mô hình Bitbucket Cloud, quyền project có thứ bậc:

**Read → Write → Create → Admin**

| Quyền project | Khả năng chính | Khi nên dùng |
| --- | --- | --- |
| **Read** | Đọc nội dung tất cả repository trong project. | Đội giám sát, reviewer hoặc auditor có phạm vi đọc toàn project. |
| **Write** | Đọc và chỉnh sửa nội dung các repository trong project. | Đội phát triển toàn bộ sản phẩm. |
| **Create** | Tạo repository mới trong project **và** có quyền Write trên các repository thuộc project. | Người được giao khởi tạo codebase mới trong project. |
| **Admin** | Quản lý project và repository thuộc project, bao gồm cài đặt và quyền. | Project owner, maintainer chịu trách nhiệm quản trị rộng. |

Admin bao gồm Create/Write/Read; Create bao gồm Write/Read. Nếu thành viên chỉ cần push một repository, **không cấp Project Create hoặc Project Admin**. Nếu nhóm cần đóng góp nhiều repository cùng project, Project Write có thể phù hợp hơn việc phân quyền từng repository.

### 4.2. Quyền project được kế thừa xuống repository

Giả sử project `PAY` có ba repository `checkout-api`, `billing-worker` và `payment-webhooks`. Khi nhóm `payments-developers` nhận **Project Write**, thành viên nhóm có quyền đóng góp vào cả ba repository (vẫn chịu branch restrictions).

Nếu muốn một thành viên chỉ đọc `payment-webhooks` nhưng đã cấp cho họ **Project Write**, thao tác giảm quyền riêng repository xuống Read **không thể được xem là cách thu hồi quyền kế thừa từ project**. Repository admin có thể thấy các quyền project đã được kế thừa mà không chỉnh sửa chúng từ màn hình repository.

Để giảm quyền đúng cách, hãy xem xét sửa nhóm/project permission đã cấp quyền rộng, hoặc tách repository sang project phù hợp rồi cấp quyền ở phạm vi hẹp hơn. Ngược lại, nếu người dùng được cấp quyền trực tiếp ở repository, việc gỡ họ khỏi một nhóm project có thể chưa thu hồi hết quyền.

### 4.3. Workspace admin không phải repository Write

Bitbucket Cloud đang có hai kiểu workspace cần phân biệt:

- **Workspace mới được quản lý qua Atlassian Administration:** tổ chức quản lý người dùng, nhóm, quyền truy cập ứng dụng và vai trò workspace admin trong Atlassian Administration; quyền đọc/ghi nội dung project và repository được quản lý trong Bitbucket.
- **Workspace kế thừa do Bitbucket Cloud quản lý trực tiếp:** cách mời thành viên và quản lý user groups có thể khác, với các thiết lập quyền mặc định cho repository mới.

Workspace admin có quyền quản trị phạm vi rộng, nên không gán vai trò này chỉ để giúp ai đó `git push`. Chỉ cần phân quyền **Project Write hoặc Repository Write** phù hợp cho nhiệm vụ phát triển. Trong Bitbucket Data Center, mô hình là instance → project → repository và các bước cấp quyền khác Cloud; phải theo tài liệu của instance được dùng.

## 5. Chọn quyền theo nhiệm vụ thay vì theo chức danh

Một chức danh có thể bao gồm nhiều nhiệm vụ, nhưng **mỗi nhiệm vụ mới là lý do cấp quyền**. Bảng sau là khuyến nghị xuất phát, cần điều chỉnh theo quy trình nhóm:

| Nhiệm vụ thực tế | Quyền thường đủ | Phạm vi khuyến nghị | Vì sao |
| --- | --- | --- | --- |
| Đọc mã để đánh giá thiết kế hoặc kiểm toán | Read | Repository cần xem, hoặc Project Read nếu cần toàn project | Không cần khả năng push hoặc đổi cấu hình. |
| Clone mã về máy để chạy thử và báo lỗi | Read | Repository liên quan | Bản clone và commit cục bộ không đòi quyền Write trên remote. |
| Phát triển feature, push branch và mở PR | Write | Repository đang phát triển; Project Write nếu phụ trách mọi repo trong project | Có khả năng gửi commit lên remote, vẫn chịu giới hạn nhánh. |
| Sửa lỗi trên nhiều repository của cùng một dịch vụ | Project Write | Project dịch vụ | Giảm thao tác cấp lẻ và giữ quyền nhóm nhất quán. |
| Tạo repository mới trong một project | Project Create | Project được giao | Không cần quản trị toàn project chỉ để tạo repo. |
| Thay default reviewers hoặc branch restrictions của repository | Repository Admin | Repository cần quản trị | Cấu hình là thao tác quản trị, không phải quyền Write thông thường. |
| Quản lý toàn bộ project và phân quyền nhóm | Project Admin | Project được giao | Quyền rộng cần được giới hạn ở maintainer/project owner. |
| Đọc mã bằng công cụ phân tích chất lượng | Credential có quyền/scope Read | Chỉ repo cần quét | Không cấp quyền ghi cho hệ thống chỉ đọc. |
| Bot tự tạo nhánh/chỉnh sửa tệp cấu hình | Credential có quyền/scope Write thích hợp | Chỉ repo và branch cần thiết | Không dùng Admin nếu job không sửa cài đặt. |
| Theo dõi release nhưng không trực tiếp push | Read hoặc quyền nghiệp vụ bổ sung phù hợp | Repo liên quan | Chỉ nâng lên Write khi có nhiệm vụ thay đổi mã. |

**Ví dụ khác biệt:** Một người có thể là trưởng nhóm nhưng chỉ cần Read ở repository của nhóm khác. Một người có thể là thực tập sinh nhưng cần Write trên feature branch của repository được giao. Quyền phải bám vào công việc và phạm vi, không dựa trên thâm niên.

### 5.1. Ma trận nhiệm vụ mẫu

Giả sử workspace `acme-eng` có project `PAYMENTS` chứa `checkout-api` và `billing-worker`. Dùng ma trận sau để chuẩn bị phân quyền:

| Nhóm/đối tượng | checkout-api | billing-worker | Quyền quản trị project |
| --- | --- | --- | --- |
| `payments-developers` | Write | Write | Không |
| `payments-maintainers` | Admin, nếu thực sự quản trị hai repo | Admin, nếu thực sự quản trị hai repo | Chỉ khi chịu trách nhiệm toàn project |
| `security-auditors` | Read | Read | Không |
| `external-reviewer` | Read (tạm thời) | Không cấp | Không |
| `ci-report-bot` | Read | Không cấp | Không |

Cách thực thi có thể là Project Write cho `payments-developers`, Project Read cho `security-auditors` và các quyền riêng repository cho đối tượng chỉ liên quan một codebase. Đối với maintainer, **không tự động chuyển từ Repository Admin lên Project Admin** khi họ chỉ quản lý một repository.

## 6. Cấp quyền trong Bitbucket Cloud

### 6.1. Cấp quyền project cho nhóm

Điều kiện: bạn đã có quyền quản trị project thích hợp và biết nhóm cần cấp quyền. Tên menu có thể thay đổi theo phiên bản giao diện.

1. Đăng nhập Bitbucket Cloud, chọn đúng **workspace**.
2. Vào **Projects → View all projects** và chọn project, ví dụ `PAYMENTS`.
3. Cạnh tên project, chọn **More actions (…) → Settings**.
4. Trong phần **General**, chọn **Project permissions**.
5. Chọn **Add users or groups**.
6. Tìm group `payments-developers` và chọn quyền **Write**.
7. Chọn **Confirm**, sau đó kiểm tra nhóm xuất hiện với quyền đúng trong danh sách.

Thêm nhóm `security-auditors` bằng cách tương tự, nhưng chọn **Read**. Nếu chỉ một người cần quyền tạm thời, có thể cấp cho cá nhân trong phạm vi thích hợp; nhóm vẫn là cách quản lý ưu tiên khi nhiều người cùng chức năng.

**Lưu ý tác động:** Một quyền Project Write vừa cấp sẽ ảnh hưởng tới **mọi repository trong project**, kể cả repository được tạo về sau. Trước khi bấm Confirm, kiểm tra project có repository nào chứa mã cần phân tách quyền hay không.

### 6.2. Cấp quyền riêng cho repository

Khi chỉ cần một repository:

1. Mở repository, ví dụ `checkout-api`.
2. Chọn **More actions (…) → Settings** bên cạnh tên repository.
3. Mở **Repository permissions** (tên mục liên quan người dùng/nhóm có thể thay đổi theo giao diện).
4. Thêm người dùng/nhóm hoặc điều chỉnh mức quyền hiện có, tùy khả năng của màn hình.
5. Chọn **Read**, **Write** hoặc **Admin** theo nhiệm vụ và xác nhận.
6. Kiểm tra người dùng đã có đúng quyền và không nhận quyền rộng hơn từ project hay group khác.

Nếu quyền hiển thị là **inherited from project**, repository admin có thể xem nhưng không thể chỉnh nó từ đây. Hãy quay về **Project permissions** và nhờ project admin sửa lượt cấp quyền gốc. Không cố “ghi đè xuống Read” khi nguồn quyền rộng hơn vẫn còn.

### 6.3. Sửa hoặc thu hồi quyền

Khi người dùng chuyển dự án, đổi nhiệm vụ hoặc rời nhóm:

1. Xác định **mọi nguồn cấp quyền**: quyền cá nhân ở repository, group ở repository, project permissions và vai trò quản trị liên quan.
2. Gỡ hoặc hạ đúng lượt cấp quyền tại cấp tương ứng; không chỉ xóa một dòng nếu người đó thuộc nhiều nhóm.
3. Kiểm tra xem repository khác trong project có quyền được kế thừa hay không.
4. Nếu tài khoản rời công ty, quản trị viên tổ chức cần xử lý quyền truy cập ứng dụng và phiên/credential theo quy trình; repository permission không thay thế việc thu hồi danh tính.
5. Xác nhận tài khoản không còn truy cập nội dung ngoài nhiệm vụ.

**Không thể thu hồi bản clone đã tải xuống chỉ bằng thay đổi quyền trên server.** Với mã nhạy cảm, cần chính sách thiết bị, dữ liệu và ứng phó sự cố phù hợp.

## 7. Kết hợp Write/Admin với branch restrictions và PR

Read/Write/Admin trả lời người dùng được phép làm gì **trong repository nói chung**. Branch restrictions xác định **branch nào được push hoặc merge bởi ai**; merge checks xác định điều kiện kiểm tra trước khi merge pull request.

Ví dụ nhóm phát triển dùng `main` làm nhánh ổn định:

- Nhóm `payments-developers` có **Write** để push `feat/*`.
- Nhánh `main` giới hạn **direct push**, chỉ cho phép đúng đối tượng được xác định theo quy tắc.
- Merge PR vào `main` cần người có quyền merge theo branch restrictions và thỏa các merge checks của repository/project.
- Maintainer có **Admin** để duy trì các thiết lập khi được ủy quyền, nhưng không nên dùng đặc quyền quản trị làm đường tắt bỏ review.

```mermaid
flowchart LR
    D["Developer: Write"]
    F["Feature branch<br/>feat/cart-validation"]
    P["Pull request"]
    V["Review và kiểm thử"]
    M["main được bảo vệ"]
    D -->|"push được phép"| F
    F --> P
    P --> V
    V -->|"merge nếu thỏa điều kiện"| M
```

Đường đi này giúp người có Write vẫn làm việc hiệu quả mà không nhất thiết được push thẳng lên `main`.

### 7.1. Cấu hình hạn chế branch

Một repository admin có thể vào **Repository settings → Branch restrictions**, chọn branch hoặc pattern như `main` và quy định ai được push/merge. Khi muốn áp dụng cho mọi repo cùng project, có thể cân nhắc **Project settings → Branch restrictions** để duy trì chính sách nhất quán.

Các **merge checks** như số approval tối thiểu, kết quả build, task chưa giải quyết có thể là cảnh báo hoặc điều kiện cưỡng chế **tùy gói và cấu hình**. Trong Bitbucket Cloud, việc chặn merge khi còn checks chưa đạt cần tính năng cưỡng chế tương ứng (ví dụ tùy chọn Premium). Đừng viết quy trình “đã cấu hình check tức là chắc chắn bị chặn” nếu gói hiện tại chỉ hiển thị cảnh báo.

### 7.2. Những quyền không tự suy ra được

| Có quyền này | Không nên kết luận rằng... |
| --- | --- |
| Repository Read | Có thể push commit vào repository nguồn. |
| Repository Write | Có thể push mọi nhánh, merge mọi PR hoặc bỏ qua merge checks. |
| Repository Admin | Có thể quản lý mọi project/workspace hoặc mọi tổ chức Atlassian. |
| Project Read | Có quyền xem mọi repository private của workspace khác. |
| Project Write | Có quyền thay đổi project permissions hoặc tạo repository mới. |
| API token có scope Write | Tài khoản chủ token chắc chắn có quyền Git Write đối với mọi repository. |

Để ra quyết định chính xác, phải xác định **đúng đối tượng, đúng cấp quyền, nguồn cấp và chính sách nhánh**.

## 8. Áp dụng quyền trong Pipelines, webhook và runner

Các công cụ tự động cũng cần quyền phù hợp. Quyền người dùng trong giao diện Bitbucket và **scopes của credential** như API token hoặc repository access token là hai loại kiểm soát khác nhau.

| Công việc tự động | Khả năng cần thiết | Lựa chọn an toàn |
| --- | --- | --- |
| Job chạy kiểm thử và chỉ tải mã | Đọc repository | Dùng credential/quyền đọc phù hợp; Bitbucket Pipelines nội bộ có cơ chế tải source theo thiết lập job. |
| Job cập nhật version file và push branch | Ghi vào repository/branch đích | Credential có quyền Write đủ dùng; hạn chế branch và không ghi thẳng `main` khi chính sách yêu cầu PR. |
| Bot đọc trạng thái pull request | Đọc thông tin PR | Cấp scope API phù hợp với endpoint; không suy ra chỉ có repository Read là đủ cho mọi PR API. |
| Bot cập nhật PR hoặc cấu hình webhook | Quyền API theo tác vụ | Chỉ cấp scopes/đặc quyền endpoint yêu cầu; tránh dùng Admin chung nếu không cần. |
| Runner chạy job build | Chạy mã từ pipeline và truy cập tài nguyên build | Runner không phải người dùng Git; bảo vệ bí mật, nguồn chạy và quyền môi trường riêng. |

Token **không được làm tăng quyền vốn có của tài khoản** trong trường hợp token đại diện cho người dùng. Repository/project/workspace access tokens có mô hình scopes và điều kiện cấp riêng, nên cần đọc tài liệu đúng **loại token**, thay vì chuyển máy móc Read/Write/Admin của thành viên thành tên scope.

Đặt secret trong hệ thống quản lý bí mật hoặc biến CI/CD được bảo vệ. Không commit token, mật khẩu, SSH private key vào repository; không xuất credential ra log, artifact hoặc bình luận PR.

## 9. Thực hành: thiết kế và kiểm chứng quyền cho nhóm Payments

### 9.1. Yêu cầu

Workspace giả định `acme-eng`, project `PAYMENTS` có hai repository:

```text
acme-eng
└── PAYMENTS (project)
    ├── checkout-api
    └── billing-worker
```

Nhân sự:

- **An** phát triển tính năng cho cả hai repository, cần push feature branch và tạo PR.
- **Bình** kiểm tra bảo mật trên cả hai repository, chỉ cần đọc mã.
- **Chi** chịu trách nhiệm cấu hình branch restrictions của riêng `checkout-api`.
- **Dũng** là cộng tác viên chỉ được đọc `checkout-api` trong thời hạn dự án.

Mục tiêu: An được **Project Write**; Bình được **Project Read**; Chi được **Repository Admin** trên `checkout-api`; Dũng được **Repository Read** trên `checkout-api` và không có quyền ở `billing-worker`. Nếu Chi cũng thuộc `payments-developers`, cần lưu ý quyền Write kế thừa ở `billing-worker` và kiểm tra có phù hợp nhiệm vụ không.

### 9.2. Các bước thực hiện

1. Tạo/kiểm tra group `payments-developers`, `security-auditors` theo mô hình user management của workspace.
2. Cấp **Project Write** cho `payments-developers` và thêm An vào nhóm này.
3. Cấp **Project Read** cho `security-auditors` và thêm Bình.
4. Cấp **Repository Admin** cho Chi tại `checkout-api`; chỉ cấp khi nhiệm vụ quản trị cấu hình đã được chấp thuận.
5. Cấp **Repository Read** cho Dũng tại `checkout-api`, không cấp thêm ở project hoặc repo khác; đặt lịch thu hồi quyền khi kết thúc hợp tác.
6. Tại `checkout-api`, cấu hình branch restrictions phù hợp với yêu cầu review trên `main`.
7. Kiểm tra từng trường hợp bằng tài khoản có vai trò tương ứng; không sử dụng tài khoản admin chung để kết luận quyền người dùng.

### 9.3. Kiểm tra bằng Git

Với mỗi tài khoản đã xác thực qua HTTPS hoặc SSH, kiểm tra khả năng đọc bằng:

```bash
git clone https://bitbucket.org/acme-eng/checkout-api.git
cd checkout-api
git fetch origin
git status
```

Tài khoản **Read** có thể clone/fetch khi có quyền vào repository private nhưng sẽ không được phép push lên repository nguồn. Không cần cố push vào nhánh `main` để kiểm tra giới hạn; hãy xác minh quyền trong giao diện và chỉ thử ghi trên branch thử nghiệm trong môi trường được cho phép.

Với **An** (Write), có thể tạo branch thử nghiệm và push một thay đổi hợp lệ:

```bash
git switch -c feat/permissions-demo
# Chỉnh sửa một tệp thử nghiệm được nhóm cho phép
git add .
git commit -m "Demo feature branch workflow"
git push -u origin feat/permissions-demo
```

Các lệnh sau comment chỉ chạy khi thực sự có thay đổi. Mục tiêu là kiểm chứng **Write cho phép gửi commit lên branch được phép**, chứ không thử vượt qua hạn chế nhánh. Sau đó An mở pull request theo quy trình nhóm.

Với **Chi** (Repository Admin), xác minh có thể mở cài đặt quyền hoặc branch restrictions của `checkout-api`, nhưng không suy ra có quyền quản trị `billing-worker`. Với **Dũng**, kiểm tra chỉ đọc được `checkout-api`; mọi quyền ở repo khác phải được kiểm tra độc lập vì có thể còn đến từ project hoặc các nhóm khác.

### 9.4. Bảng kết quả kỳ vọng

| Người | Đọc checkout-api | Push branch được phép trong checkout-api | Sửa cài đặt checkout-api | Đọc billing-worker |
| --- | :---: | :---: | :---: | :---: |
| An: Project Write | ✓ | ✓ | — | ✓ |
| Bình: Project Read | ✓ | — | — | ✓ |
| Chi: Repository Admin chỉ tại checkout-api | ✓ | ✓ (theo hạn chế nhánh) | ✓ | Không, nếu không có nguồn quyền khác |
| Dũng: Repository Read chỉ tại checkout-api | ✓ | — | — | Không, nếu không có nguồn quyền khác |

Kết quả chỉ đúng theo **các lượt cấp quyền nêu trong tình huống**. Nếu tài khoản thuộc nhóm khác, có quyền trực tiếp khác, hoặc repo public, kết quả hiệu lực có thể khác. Luôn kiểm chứng bằng tài khoản thực tế và quyền hiện hành.

## 10. Phân tích sự cố quyền truy cập

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Thành viên không clone được repo private | Chưa được cấp Read; chưa có quyền truy cập Bitbucket/workspace; credential sai | Kiểm tra quyền ứng dụng và repo/project rồi xác minh xác thực SSH/HTTPS. |
| Clone được nhưng không push được feature branch | Chỉ có Read; thiếu credential scope Write; branch restrictions; sai remote | Kiểm tra Git remote, mức quyền, scope và branch đích. |
| Đã giảm repository xuống Read nhưng vẫn push được | Vẫn có Project Write hoặc quyền từ nhóm khác | Kiểm tra toàn bộ nguồn quyền, sửa tại cấp project/group thực sự cấp quyền. |
| Repository admin không sửa được project permissions | Quyền project là cấu hình kế thừa; repository admin không quản trị project | Nhờ Project Admin thực hiện thay đổi ở Project settings. |
| Có Write nhưng không merge vào main được | Branch restrictions hoặc merge checks; thiếu quyền merge cụ thể | Kiểm tra chính sách branch và các điều kiện PR. |
| Bị thu hồi quyền một chỗ nhưng vẫn đọc được | Còn quyền ở nhóm/repository khác, hoặc repository public | Kiểm tra danh sách lượt cấp quyền và privacy của repo. |
| CI không gọi được một REST endpoint | API scopes thiếu quyền đặc thù; token hết hạn; sai credential | Đọc yêu cầu scope chính xác của endpoint, kiểm tra token và quyền tài nguyên. |

### 10.1. Quy trình xử lý khi có vẻ “người dùng bị cấp quá nhiều quyền”

1. Xác định repository, project, workspace và **thao tác cụ thể** đang gây bất ngờ.
2. Xác định người dùng/credential đã thực hiện thao tác, kiểm tra nhóm và quyền cấp trực tiếp.
3. Xem project permissions kế thừa, repository permissions và vai trò workspace/admin.
4. Xem branch restrictions và trạng thái repository public/private.
5. Thu hẹp **lượt cấp quyền gốc**, tránh chỉ sửa một quyền thấp hơn trong khi quyền rộng hơn vẫn tồn tại.
6. Kiểm chứng lại bằng người dùng/credential thật, cập nhật tài liệu phân quyền hoặc yêu cầu cấp quyền.

Đối với công việc nhạy cảm, quản trị viên nên theo dõi lịch sử thay đổi quyền bằng khả năng audit có sẵn theo gói/cấu hình của tổ chức, bổ sung quy trình phê duyệt và định kỳ soát các quyền Admin.

## 11. Checklist khi cấp quyền

- [ ] Nhiệm vụ đã rõ: chỉ đọc, đóng góp mã, tạo repository hay quản trị cấu hình?
- [ ] Đúng đối tượng: người dùng, nhóm phát triển hoặc credential của ứng dụng?
- [ ] Phạm vi đã tối thiểu: một repository hay toàn project?
- [ ] Mức quyền đã tối thiểu: Read, Write, Create hay Admin?
- [ ] Đã kiểm tra quyền đang kế thừa từ project và từ nhóm khác?
- [ ] Đã kiểm tra nhánh được phép push/merge và merge checks?
- [ ] Thời hạn và người chịu trách nhiệm thu hồi quyền đã được xác định?
- [ ] Có bản ghi nội bộ về lý do cấp quyền Admin và người phê duyệt?
- [ ] Đã kiểm chứng quyền hiệu lực bằng vai trò thực tế?
- [ ] Bot/runner chỉ có scopes và secret cần thiết, không dùng credential cá nhân chia sẻ?

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Một người chỉ cần clone repository để đọc và kiểm toán mã. Cấp Read, Write hay Admin?  
**Đáp án:** **Read** ở repository cần kiểm tra, hoặc Project Read nếu phải xem tất cả repository trong project.

**Câu 2.** Người có Read clone code về máy, sửa file và tạo commit cục bộ được không?  
**Đáp án:** **Được.** Git cho phép thay đổi/commit trong bản clone. Quyền Read không cho phép push commit lên repository nguồn.

**Câu 3.** Người cần đẩy commit lên feature branch và tạo PR. Nên cấp quyền nào?  
**Đáp án:** **Write** ở repository đó (hoặc Project Write khi cần mọi repository của project), kết hợp chính sách PR và branch restrictions.

**Câu 4.** Người quản lý tạo repository mới trong một project nhưng không cần chỉnh mọi cấu hình project. Mức phù hợp là gì?  
**Đáp án:** **Project Create**, vì quyền này cho phép tạo repository và bao gồm Write/Read. Không cần Project Admin nếu không làm nhiệm vụ quản trị.

**Câu 5.** Một người có Project Write được “hạ” xuống Read ở một repository trong cùng project chỉ bằng cách chỉnh Repository Read không?  
**Đáp án:** **Không thể dựa vào cách đó để thu hồi quyền kế thừa.** Phải sửa quyền ở project/nhóm cấp quyền rộng hoặc tổ chức lại phạm vi tài nguyên, rồi kiểm chứng thực tế.

**Câu 6.** Một người có Repository Write nhưng bị từ chối merge vào `main`. Điều này có nhất thiết là lỗi không?  
**Đáp án:** **Không.** Branch restrictions và merge checks có thể chủ đích giới hạn merge nhằm bảo vệ nhánh chính.

**Câu 7.** Một công cụ CI chỉ cần đọc source và báo cáo kết quả. Có nên cấp Repository Admin không?  
**Đáp án:** **Không.** Chỉ cấp quyền/scope đọc và quyền API cần thiết. Admin chỉ dành cho tác vụ thực sự cần sửa thiết lập quản trị.

**Câu 8.** Một người đã bị gỡ Repository Write trực tiếp nhưng vẫn push được. Bạn kiểm tra điều gì đầu tiên?  
**Đáp án:** Kiểm tra quyền **Project Write/Create/Admin** kế thừa, quyền qua user groups hoặc một quyền khác trên repository, rồi kiểm chứng nguồn quyền đang có hiệu lực.

## 13. Ghi nhớ

**Read** dùng cho người cần xem và tải mã; **Write** dùng cho người cần đóng góp commit vào branch được phép; **Admin** dành cho người thực sự quản trị cài đặt repository. **Project Create** là quyền bổ sung để tạo repository trong project; **Project Admin** rộng hơn Repository Admin. Khi cấp quyền trong Bitbucket Cloud, luôn bắt đầu từ **nhiệm vụ → phạm vi → mức quyền → nhóm → kiểm chứng**. Kết hợp quyền tối thiểu với branch restrictions, PR, code review và merge checks để quản lý thay đổi mã nguồn theo nhóm.

### Tài liệu tham khảo chính thức

- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): quyền Repository Read, Write và Admin, cách cấp và thay đổi quyền.
- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): Project Read, Write, Create, Admin và cơ chế kế thừa quyền.
- [Atlassian — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): nhóm người dùng, quyền workspace và repository.
- [Atlassian — What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/): mô hình workspace được quản lý trong Atlassian Administration.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): branch restrictions, review và merge settings.
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): áp dụng chính sách branch/merge checks cho toàn project.
- [Atlassian — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): phân biệt API token scopes với quyền thao tác của người dùng.
