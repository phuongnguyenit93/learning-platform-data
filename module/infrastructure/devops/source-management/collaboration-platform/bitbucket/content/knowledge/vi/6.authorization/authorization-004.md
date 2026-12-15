# Kiểm tra quyền kế thừa và quyền được cấp trực tiếp trên Bitbucket

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **quyền kế thừa** từ phạm vi rộng hơn và **quyền cấp trực tiếp** cho người dùng hoặc nhóm ở phạm vi cụ thể.
2. Lần theo các nguồn cấp quyền của một tài khoản tại **workspace, project và repository** trong Bitbucket Cloud.
3. Xác định vì sao quyền **thực tế (effective permission)** có thể cao hơn quyền đang hiển thị ở một hàng cấu hình riêng lẻ.
4. Thực hiện kiểm tra có bằng chứng đối với quyền **Read, Write, Create, Admin**, cũng như các hạn chế riêng ở branch, pull request và quy trình CI/CD.
5. Đề xuất cách sửa quyền quá rộng, kiểm chứng việc thu hồi và tránh gián đoạn hoạt động cộng tác Git, code review, Bitbucket Pipelines, webhook và runner.

Bài thuộc chương **Phân quyền** của mô-đun **COLLABORATION_BITBUCKET**. Trong quá trình tổ chức phát triển nhóm trên Bitbucket, chỉ biết ai xuất hiện trong danh sách thành viên là chưa đủ: người quản trị cần tìm được **mọi con đường cấp quyền** dẫn đến repository, rồi xác minh thao tác người đó thật sự được phép thực hiện.

> **Phạm vi:** Ví dụ sử dụng **Bitbucket Cloud**, repository private và cấu hình người dùng/nhóm. Bitbucket Data Center, tổ chức có quản lý danh tính riêng và các gói sản phẩm có thể khác về giao diện, vai trò hoặc khả năng cưỡng chế. Bài minh họa cách điều tra quyền có kiểm chứng; không giả định tất cả tài khoản đều có quyền xem/chỉnh cài đặt. Chỉ thử nghiệm trên tài nguyên và bằng danh tính được cấp phép.

## 1. Bản chất của quyền kế thừa và quyền trực tiếp

Một repository trong Bitbucket Cloud thuộc một **workspace** và nằm trong một **project**. Người dùng có thể được cấp quyền thông qua các con đường:

- Là thành viên của một hoặc nhiều **nhóm** được cấp quyền.
- Được cấp quyền ở **project**, rồi quyền đó áp dụng đến các repository thuộc project.
- Được cấp quyền **trực tiếp tại repository** cho tài khoản của mình.
- Có quyền từ cấu hình **workspace** hoặc vai trò quản trị được áp dụng tại phạm vi liên quan.
- Sử dụng một **danh tính tự động** (token, SSH access key, ứng dụng tích hợp) với phạm vi quyền riêng, cần đánh giá độc lập với tài khoản người dùng.

### 1.1. Hai cách cấp quyền

**Quyền kế thừa (*inherited permission*)** là quyền ở cấp cha được áp dụng vào tài nguyên con theo cơ chế hỗ trợ của Bitbucket. Ví dụ, nhóm `commerce-dev` được cấp **Write** ở project `COMMERCE`; thành viên nhóm có thể có quyền Write trên các repository thuộc project đó, dù không có hàng cấp quyền cá nhân tại từng repository.

**Quyền cấp trực tiếp (*direct/explicit permission*)** là một bản ghi cấp quyền cho người dùng hoặc nhóm ngay tại phạm vi đang xem. Ví dụ, tài khoản `lan.dev` được cấp **Admin** trực tiếp trên repository `checkout-api`.

**Quyền thực tế (*effective permission*)** là kết quả sau khi Bitbucket xét các nguồn cấp quyền có liên quan. Trong mô hình quyền repository người dùng của Bitbucket Cloud, nguyên tắc trọng yếu là **mức quyền cao nhất được cấp từ các nguồn áp dụng sẽ quyết định quyền hiệu lực**, chứ không phải “cấp càng cụ thể thì luôn thắng”.

Đặc biệt:

> Nếu người dùng có **Write** từ project nhưng được gán **Read** trực tiếp tại một repository trong project đó, họ vẫn có thể có **Write** ở repository. Một bản ghi Read riêng **không phải** lệnh từ chối quyền Write được kế thừa.

Nguồn tham khảo cho quy tắc này là phần giải đáp của nhân viên Atlassian về kế thừa project/repository và tài liệu quản lý project permissions ở cuối bài.

### 1.2. Ví dụ trực quan

```mermaid
flowchart TB
    W["Workspace: acme-engineering"] --> P["Project: COMMERCE<br/>commerce-dev = Write"]
    P --> R1["Repository: checkout-api"]
    P --> R2["Repository: catalog-api"]
    U["Tài khoản: lan.dev<br/>thuộc commerce-dev"] --> G["Nhóm commerce-dev"]
    G --> P
    U -. "Read cấp trực tiếp" .-> R1
    R1 --> E1["Quyền hiệu lực: Write"]
    R2 --> E2["Quyền hiệu lực: Write"]
```

Ở `checkout-api` có hai đường dẫn cấp quyền cho `lan.dev`:

1. `lan.dev` → nhóm `commerce-dev` → project `COMMERCE` (Write) → repository `checkout-api`.
2. `lan.dev` → repository `checkout-api` (Read trực tiếp).

Khi đánh giá quyền repository, **Write** vẫn là mức cao hơn đang áp dụng. Nếu muốn tài khoản chỉ Read trong `checkout-api`, phải sửa **nguồn cấp Write** và kiểm tra tác động đến các repository khác.

## 2. Các cấp quyền và phạm vi cần đối chiếu

Không gộp mọi loại quyền thành một bảng quyền chung. Quyền đối với **project**, **repository**, **branch** và **API token** có mục đích khác nhau.

### 2.1. Quyền ở project

Theo tài liệu Bitbucket Cloud về project permissions, project có bốn mức theo thứ tự từ thấp đến cao:

| Mức project | Khả năng chính | Ảnh hưởng đến repository trong project |
| --- | --- | --- |
| **Read** | Đọc nội dung trong phạm vi project được cấp quyền | Cấp quyền đọc các repository thuộc project. |
| **Write** | Đọc và đóng góp nội dung | Cấp quyền ghi vào các repository thuộc project, tùy hạn chế branch. |
| **Create** | Tạo repository mới trong project | Bao gồm Write và Read đối với các repository trong project. |
| **Admin** | Quản trị project và các repository thuộc project | Bao gồm các mức bên dưới và năng lực quản trị tương ứng. |

Quyền project áp dụng cho các repository hiện có và repository mới thuộc project đó. Người chỉ là **repository admin** có thể nhìn thấy các quyền kế thừa từ project trong giao diện nhưng không được tùy ý sửa quyền project: việc thay đổi phải thực hiện bởi người có quyền tại **project**.

**Lưu ý:** `Create` là một mức riêng trong quản lý **project**; đừng suy luận repository đơn lẻ có nút cấp quyền `Create` giống hệt. Cũng không nhầm quyền tạo repo với quyền tạo branch Git.

### 2.2. Quyền ở repository

| Mức repository | Thao tác tiêu biểu | Điều cần lưu ý |
| --- | --- | --- |
| **Read** | Xem/clone/fetch nội dung repository private khi được cấp quyền | Không mặc nhiên được push; không đồng nghĩa có quyền xem mọi hệ thống liên kết. |
| **Write** | Đóng góp mã, push vào nhánh được phép | Có thể vẫn bị branch restrictions ngăn push/merge vào `main`. |
| **Admin** | Quản trị cài đặt repository và quyền truy cập trong phạm vi hỗ trợ | Quyền cao, có thể ảnh hưởng cấu hình bảo mật và vòng đời repository. |

Ví dụ `checkout-api` thuộc project `COMMERCE`. Project có thể cấp **Read** cho nhóm `commerce-observers`; repository có thể cấp **Write** trực tiếp cho một kỹ sư cần sửa lỗi tại riêng repo này. Khi đó người này có Write ở `checkout-api` nhưng chỉ Read ở các repo khác trong project, nếu không còn nguồn quyền nào cao hơn.

### 2.3. Nhóm ở workspace và danh tính được quản lý

**User groups** là cách quản lý thành viên tập trung. Một người có thể thuộc nhiều nhóm, chẳng hạn `commerce-developers`, `oncall-maintainers` và `security-auditors`. Mỗi nhóm có thể được cấp quyền khác nhau tại project/repository.

Phải phân biệt:

- **Thành viên workspace:** danh tính đã được tổ chức/quản trị viên quản lý; không thể tự kết luận được Write trên mọi repo private.
- **Thành viên nhóm:** nhận các quyền được gán cho nhóm ở các phạm vi có liên quan.
- **Default repository access của nhóm:** một số cài đặt nhóm cho phép quy định quyền mặc định với repository; các thiết lập đã ghi riêng tại repository có thể tồn tại độc lập với thay đổi mặc định về sau.
- **Project permissions kế thừa:** áp dụng ở cấp project cho các repo thuộc project; không được xem là hàng cấp quyền repository có thể hạ thấp tùy ý.
- **Người được cấp trực tiếp:** tài khoản có bản ghi riêng ở project hoặc repository, không nhất thiết thuộc nhóm maintainer.

Nếu tổ chức quản lý nhóm qua Atlassian Administration hoặc hệ thống danh tính doanh nghiệp, cần xác định **nguồn quản trị thành viên thực sự**. Việc xóa một người khỏi nhóm ở sai nơi quản lý có thể không thay đổi quyền như dự định.

### 2.4. Branch restrictions, merge checks và quyền triển khai

Các mức Read/Write/Admin mô tả quyền **repository nền tảng**. Một thay đổi cụ thể còn chịu tác động của các lớp kiểm soát:

| Lớp kiểm soát | Câu hỏi kiểm tra |
| --- | --- |
| **Branch restrictions** | Người có Write có được push/merge trên `main` hoặc pattern nhánh đó không? |
| **Merge checks** | PR phải đạt điều kiện về review, task, kết quả build trước khi merge? Có thực sự bị chặn hay chỉ cảnh báo? |
| **Default reviewers / code review** | Ai được đề nghị review? Có cơ chế phê duyệt độc lập không? |
| **Pipelines/deployment permissions** | Ai có thể sửa pipeline, dùng secret hoặc kích hoạt triển khai đến môi trường nhạy cảm? |
| **Webhook / runner / external CI** | Danh tính tự động nào có khả năng đọc mã, chạy lệnh hay nhận sự kiện? |

Một người được Write không có nghĩa được push trực tiếp lên mọi branch, được merge PR bất chấp chính sách hoặc được triển khai production. Ngược lại, một đường truy cập của token/runner có thể tồn tại dù một tài khoản người dùng đã được gỡ quyền repository.

## 3. Cách tính quyền hiệu lực: ví dụ có nhiều nguồn

Trong bảng dưới đây, giả định mỗi người chỉ có đúng các nguồn quyền được liệt kê và đang kiểm tra **quyền nền tảng đối với repository private**, chưa xét hạn chế trên nhánh.

| Người dùng | Quyền từ project/nhóm | Quyền cấp trực tiếp tại repo | Quyền hiệu lực đối với repo |
| --- | --- | --- | --- |
| **An** | Nhóm `commerce-readers`: Project Read | Không có | **Read** |
| **Bình** | Nhóm `commerce-dev`: Project Write | Repo Read | **Write** |
| **Chi** | Nhóm `commerce-readers`: Project Read | Repo Admin | **Admin** |
| **Dũng** | Project Read | Repo Write cho `checkout-api` | **Write** tại `checkout-api`; có thể chỉ Read ở repo khác |
| **Hà** | Hai nhóm: Project Read và Project Write | Không có | **Write** |
| **Minh** | Không có nguồn cấp quyền nào đã xác định | Không có | **Chưa có bằng chứng được truy cập repo private** |

### 3.1. Tình huống A — Repo Read không hạ Project Write

`Bình` có quyền Write kế thừa từ project. Quản trị viên thêm bản ghi Read cá nhân tại `checkout-api` vì muốn Bình chỉ đọc repo này.

**Kết quả:** Mục tiêu giảm quyền **chưa đạt**, vì Write từ project vẫn còn hiệu lực. Để đạt Read, cần thay đổi quyền Project Write của Bình/nhóm mà Bình thuộc về, hoặc thay đổi phạm vi repo/project sao cho nguồn quyền rộng không còn áp dụng. Sau đó đánh giá lại các repo khác bị ảnh hưởng.

### 3.2. Tình huống B — Nâng quyền cục bộ là hợp lý

`Dũng` được Project Read; cần sửa `checkout-api` trong một đợt triển khai. Maintainer cấp Repo Write cho Dũng ở repo này.

**Kết quả:** Dũng có thể làm việc với repo được cấp bổ sung, trong khi quyền ở các repo khác vẫn là Read nếu không có nguồn Write khác. Đây là mô hình **mức thấp ở project, cấp quyền cao hơn ở nơi cần thiết**.

### 3.3. Tình huống C — Gỡ một quyền không đồng nghĩa hết quyền

`Chi` là thành viên nhóm có Project Read và có Repo Admin trực tiếp. Quản trị viên xóa Repo Admin của Chi.

**Kết quả:** Chi vẫn có thể đọc repository theo Project Read. Nếu mục tiêu là **thu hồi toàn bộ**, cần kiểm tra cả nhóm, project, workspace và các bản ghi cấp trực tiếp khác.

### 3.4. Tình huống D — Quyền cao có thể đến từ nhóm ít được chú ý

`Hà` thuộc nhóm `commerce-readers` (Read) và nhóm `release-operators` (Write). Người điều tra chỉ nhìn nhóm readers nên kết luận Hà không thể push.

**Kết quả:** Kết luận sai. Phải liệt kê **mọi nhóm** mà Hà là thành viên và mọi phạm vi nơi mỗi nhóm được cấp quyền.

## 4. Sơ đồ truy vết quyền

Khi điều tra quyền, hãy vẽ hoặc lập bảng các cạnh:

```mermaid
flowchart TB
    U["Người dùng: ha.dev"] --> G1["Nhóm: commerce-readers"]
    U --> G2["Nhóm: release-operators"]
    U --> X["Cấp trực tiếp tại repository"]
    G1 --> P1["COMMERCE project<br/>Read"]
    G2 --> P2["COMMERCE project<br/>Write"]
    P1 --> R["checkout-api"]
    P2 --> R
    X --> R
    R --> E["Quyền hiệu lực ở repo:<br/>mức cao nhất phù hợp"]
    E --> B["Branch restrictions / merge checks<br/>quyết định thao tác cụ thể"]
```

Thành phần ghi nhận cho mỗi đường cấp quyền:

- **Đối tượng:** tài khoản, nhóm hoặc danh tính tích hợp.
- **Nguồn:** Workspace User groups / Project permissions / Repository permissions hoặc phạm vi khác.
- **Mức quyền:** Read, Write, Create hoặc Admin, đúng với cấp đang xem.
- **Đích áp dụng:** project nào, repository nào, nhánh hoặc môi trường nào.
- **Người quản trị nguồn:** ai có quyền sửa cấp quyền đó.
- **Bằng chứng và thời điểm kiểm tra:** cấu hình hiện tại, ảnh chụp được phép lưu, kết quả thao tác kiểm thử.

**Không áp dụng công thức “lấy quyền ghi ở cấp gần nhất”**. Trong Bitbucket Cloud, người dùng có thể được cấp nhiều quyền cùng lúc; một quyền thấp hơn không mặc nhiên phủ định quyền cao hơn từ nguồn khác.

## 5. Kiểm tra nguồn quyền trên giao diện Bitbucket Cloud

Ví dụ muốn kiểm tra vì sao tài khoản `binh.dev` có thể ghi vào repository private `acme-engineering/checkout-api` thuộc project `COMMERCE`.

### Bước 1 — Xác nhận tài nguyên và danh tính

1. Đăng nhập bằng tài khoản có quyền xem cấu hình liên quan, mở **đúng workspace**.
2. Xác nhận tên project, repository, URL và trạng thái **Private**.
3. Xác định tài khoản cần kiểm tra bằng định danh do tổ chức quản lý, tránh suy ra từ tên hiển thị trùng nhau.
4. Ghi lại thời điểm kiểm tra; quyền có thể thay đổi trong lúc đang điều tra.

Nếu tài khoản thực hiện audit không có quyền xem các cấp cần thiết, phối hợp với quản trị viên tương ứng. Không dùng thông tin đăng nhập của người khác để xem thêm.

### Bước 2 — Kiểm tra thành viên và nhóm tại workspace

Trong **Workspace settings**, tìm **User directory**, **User groups** hoặc mục quản lý thành viên tương đương:

1. Tìm `binh.dev`.
2. Liệt kê **tất cả nhóm** mà tài khoản thuộc về, không dừng ở nhóm đầu tiên.
3. Với từng nhóm, ghi lại vai trò tại workspace và các cấu hình quyền repository mặc định nếu có.
4. Nếu giao diện có **View access** hoặc chức năng tương đương, dùng để đối chiếu nhóm và nguồn quyền đang hiện hành.
5. Đối chiếu tài khoản này có thuộc một nhóm admin hoặc nhóm dùng cho nhiệm vụ vận hành hay không.

Ghi chú: Quyền truy cập do default group settings gán cho repository hiện có có thể được quản lý độc lập tại repository. Việc chỉnh một mục mặc định của nhóm hôm nay **không chứng minh** mọi repository cũ đã đổi quyền.

### Bước 3 — Kiểm tra Project permissions

Trong project `COMMERCE`, mở **Project settings → Project permissions** (tên menu có thể thay đổi):

1. Tìm bản ghi gán trực tiếp cho tài khoản `binh.dev`, nếu có.
2. Tìm từng nhóm của Bình trong danh sách gán quyền project.
3. Ghi rõ mức **Read, Write, Create hoặc Admin** và nguồn gán (người dùng/nhóm).
4. Đánh dấu đây là **quyền ở project được áp dụng cho các repository trong project**.
5. Nếu cần sửa quyền, thực hiện bằng tài khoản có quyền quản trị **project**; repo admin không tự sửa được các bản ghi kế thừa này.

Project permissions giúp quản trị nhiều repo cùng một chính sách; chính vì vậy một thay đổi ở project có thể ảnh hưởng **toàn bộ repository trong project**, kể cả repo được tạo sau này.

### Bước 4 — Kiểm tra Repository permissions

Mở `checkout-api` → **Repository settings → Repository permissions** hoặc **User and group access** theo giao diện:

1. Xem các bản ghi người dùng cấp trực tiếp cho Bình.
2. Xem các nhóm của Bình được gán trực tiếp cho repository.
3. Nhận diện các quyền **kế thừa từ project** được hiển thị riêng; bản ghi này cần sửa tại nguồn project.
4. Đối chiếu tất cả nguồn đang tồn tại, không chỉ hàng chứa tên Bình.
5. Ghi lại các cấp quyền khác nhau và kết luận quyền hiệu lực đối với repo.

Nếu một hàng kế thừa không sửa được trong màn hình repository, đó có thể là hành vi đúng của phân quyền ở cấp cha. **Không cần tạo thêm hàng Read ở repo để “ghi đè” quyền Write kế thừa**.

### Bước 5 — Kiểm tra nhánh và quy trình thay đổi

Trong phần cấu hình bảo vệ branch, default reviewers và merge checks (nếu có và tài khoản được phép xem):

- Kiểm tra pattern áp dụng cho `main` hoặc nhánh cần thao tác.
- Xác định quyền push, quyền merge và quy trình phê duyệt.
- Đối chiếu kết quả CI được yêu cầu; phân biệt điều kiện có tác dụng **chặn** với điều kiện chỉ **cảnh báo** trong gói/cấu hình hiện tại.
- Kiểm tra các trường hợp ngoại lệ/bypass theo chính sách tổ chức.

Người có **Write** ở repo nhưng bị chặn push lên `main` là tình huống bình thường khi dùng nhánh tính năng và PR. Không kết luận hệ thống tính quyền sai chỉ vì một thao tác trên nhánh được bảo vệ bị từ chối.

### Bước 6 — Kết luận và lưu bằng chứng

Ví dụ bản ghi audit:

| Trường | Kết quả minh họa |
| --- | --- |
| Người dùng | `binh.dev` |
| Repo | `acme-engineering / COMMERCE / checkout-api` |
| Cấp qua nhóm | `commerce-dev` → Project Write |
| Cấp trực tiếp | `binh.dev` → Repo Read |
| Quyền repo hiệu lực | **Write** |
| Quy tắc nhánh `main` | Chỉ merge qua PR sau review và CI theo chính sách |
| Kết luận | Quyền trực tiếp Read **không giảm** Write được kế thừa |
| Người có quyền xử lý | Project admin của `COMMERCE` |

Không lưu token, session cookie, khóa SSH hay thông tin nội bộ nhạy cảm vào bằng chứng; giới hạn quyền truy cập bản ghi audit.

## 6. Dùng thao tác thực tế để xác minh quyền

Giao diện là nguồn bằng chứng cấu hình, nhưng cần kiểm chứng **trong đúng ngữ cảnh** khi phân tích một lỗi hoặc sự cố phân quyền.

### 6.1. Kiểm tra quyền đọc Git

Trên máy của **người dùng cần kiểm tra** hoặc bằng danh tính thử nghiệm được phép, dùng remote đúng repo:

```bash
git remote -v
git ls-remote origin
```

`git ls-remote origin` thành công cho thấy credential hiện dùng có thể đọc ref của remote. Tuy nhiên cần xác nhận:

- URL `origin` đúng workspace/repository được kiểm tra.
- SSH key, HTTPS credential hoặc token thuộc **đúng danh tính** đang đánh giá.
- Nếu repository Public, khả năng đọc không chứng minh người đó đã được cấp Read cho repo private.

Nếu lệnh thất bại, kiểm tra lần lượt mạng, URL, danh tính và quyền; lỗi xác thực chưa đủ để kết luận thiếu phân quyền.

### 6.2. Kiểm tra quyền ghi không phá hủy

Chỉ trên **repository sandbox** và nhánh thử nghiệm được nhóm cho phép, người dùng có thể:

```bash
git switch -c test/permission-audit
```

Tạo một file `permission-audit.md` chứa ghi chú vô hại bằng trình soạn thảo, rồi:

```bash
git add permission-audit.md
git diff --cached
git commit -m "docs: verify permitted write access"
git push -u origin test/permission-audit
```

Lệnh minh họa giả định file đã được tạo và danh tính Git được cấu hình đúng. Kiểm tra nhánh và commit trên Bitbucket bằng chính tài khoản mục tiêu. Không push vào `main` khi nhánh được bảo vệ; không dùng `--force` để vượt qua lỗi.

Nếu không có quyền tạo branch hoặc repo đang chứa dữ liệu production, **không tự mở rộng quyền để thử**. Có thể dùng bằng chứng từ màn hình quyền cộng với kiểm tra đọc, rồi ghi rõ phần quyền ghi chưa được kiểm chứng thực nghiệm.

### 6.3. Kiểm tra review/merge độc lập

Nếu mục tiêu là đánh giá quyền merge PR, tạo PR thử trong sandbox và quan sát:

1. Người dùng có thể tạo PR từ nhánh được phép hay không.
2. Merge checks có yêu cầu reviewer, trạng thái test hay task chưa hoàn tất không.
3. Nút merge có bị chặn hoặc chỉ hiện cảnh báo, theo gói/cấu hình của repo.
4. Có đường bypass hợp lệ nào được cấp cho tài khoản không.

**Không thực hiện merge thật** nếu bài thử chỉ nhằm kiểm tra hiển thị quyền và chưa được phép hợp nhất thay đổi. Đối với branch restrictions và merge checks, tránh suy ra đơn giản từ tên vai trò ở repo.

### 6.4. Quyền đọc kết quả pipeline không đồng nghĩa quyền deploy

Một developer được Write có thể kích hoạt pipeline khi push nhánh phù hợp; quyền đọc log, chỉnh biến bảo mật và deploy staging/production còn phụ thuộc cài đặt của Pipelines, môi trường và danh tính thực thi. Nếu đang kiểm tra quyền CI/CD, hãy thực hiện checklist riêng cho repository, pipeline, secret, runner và quyền triển khai, thay vì cho rằng quyền repo giải thích toàn bộ.

## 7. Quy trình điều tra sự cố: “Tôi đã gỡ quyền nhưng người dùng vẫn truy cập”

Giả sử quản trị viên gỡ tài khoản `chi.dev` khỏi danh sách **direct users** của `checkout-api`. Chi vẫn clone repo thành công.

### Nguyên nhân thường gặp

| Khả năng | Bằng chứng cần kiểm tra | Hành động phù hợp |
| --- | --- | --- |
| Chi còn thuộc nhóm được cấp ở project | Danh sách membership và Project permissions | Gỡ nguồn quyền tại project hoặc chỉnh nhóm theo phạm vi đã phê duyệt. |
| Chi thuộc một nhóm thứ hai có quyền cao hơn | Danh sách mọi nhóm của tài khoản | Rà soát cả nhóm vận hành/admin, không chỉ nhóm phát triển. |
| Repository còn bản ghi quyền cấp trực tiếp khác | Repository permissions của người/nhóm | Xóa hoặc điều chỉnh đúng bản ghi dư thừa. |
| Chi có vai trò quản trị ở phạm vi rộng hơn | Quyền workspace/project và chính sách quản trị danh tính | Phối hợp quản trị viên cấp cao có thẩm quyền. |
| Bản clone local còn chứa mã đã tải từ trước | Quyền remote mới và lịch sử sử dụng | Phân biệt **bản mã đã có trên máy** với khả năng fetch thêm sau khi thu hồi. |
| Repo đang Public | Visibility của repository | Đánh giá lại mức riêng tư và phê duyệt chính sách. |
| Một khóa/token tích hợp có quyền riêng | Danh mục access key, token và log tích hợp | Thu hồi/luân chuyển credential thuộc phạm vi được phép. |
| Người thử đang dùng credential khác | SSH agent, HTTPS credential manager, Git remote | Kiểm chứng đúng danh tính xác thực thực tế. |

### Các bước xử lý

1. **Xác nhận hiện tượng:** repo nào, thao tác nào, tài khoản/credential nào và thời điểm nào vẫn truy cập được?
2. **Phân biệt dữ liệu đã sao chép và truy cập mới:** Thu hồi quyền Git không thể tự xóa bản clone hoặc các artifact người dùng đã tải trước đó.
3. **Liệt kê tất cả nguồn cấp quyền** ở workspace, nhóm, project, repository và danh tính tự động liên quan.
4. **Loại bỏ nguyên nhân tại nguồn**, không chỉ xóa một hàng có mức quyền thấp.
5. **Kiểm chứng lại bằng credential mục tiêu**, không dùng token admin để thử thay.
6. **Ghi nhận thay đổi** và thông báo cho service owner, CI/CD owner nếu quyền đã dùng cho tác vụ tự động.

> **Điểm quan trọng:** Xóa thành viên khỏi một project không tự xóa họ khỏi workspace hoặc loại bỏ các quyền được cấp độc lập ở repository. Để thu hồi toàn bộ quyền, cần kiểm tra từng lớp.

## 8. Cách sửa quyền quá rộng theo nguyên tắc tối thiểu

### 8.1. Bắt đầu từ mô hình quyền mong muốn

Ví dụ nhóm cần:

| Đối tượng | Project COMMERCE | Repo checkout-api | Repo catalog-api |
| --- | --- | --- | --- |
| `commerce-observers` | Read | Read kế thừa | Read kế thừa |
| `checkout-devs` | Read | Write được cấp bổ sung | Read kế thừa |
| `catalog-devs` | Read | Read kế thừa | Write được cấp bổ sung |
| `commerce-project-admins` | Admin | Admin kế thừa | Admin kế thừa |

Mô hình này giới hạn quyền **Write** vào đúng repo nhóm cần đóng góp. Nếu cấp nhóm `checkout-devs` **Project Write**, nhóm này có thể được Write cả `catalog-api`; thêm Repo Read ở `catalog-api` **không giảm** quyền đó.

### 8.2. Kế hoạch chỉnh sửa có kiểm soát

1. Xác định quyền hiện tại và quyền mong muốn của từng nhóm/người.
2. Xác định cấp **nguồn** tạo ra quyền vượt mức mong muốn.
3. Đánh giá phạm vi ảnh hưởng: thay Project Write thành Read có thể giảm quyền ở mọi repo thuộc project.
4. Lập danh sách nhóm/người cần được **bổ sung quyền tại từng repo** trước hoặc cùng lúc với việc giảm quyền project, để tránh gián đoạn công việc hợp lệ.
5. Người có quyền quản trị thực hiện chỉnh sửa tại cấp thích hợp.
6. Kiểm tra lại quyền hiệu lực và các thao tác chính (đọc, push feature branch, review/merge, CI/CD khi liên quan).
7. Ghi nhận người phê duyệt, lý do, thay đổi trước/sau và thời điểm rà soát kế tiếp.

Không gán Admin rộng chỉ vì gặp một lỗi push hoặc pipeline. Cần xác định lỗi đến từ xác thực, quyền repository, branch restriction hay credential tự động trước khi thay chính sách.

### 8.3. Chỉnh quyền trong nhóm và project hay tại repository?

| Nhu cầu | Phạm vi ưu tiên |
| --- | --- |
| Tất cả repo trong project cần cùng mức truy cập | **Project permissions** cho nhóm phù hợp. |
| Một repo cần thêm quyền cho nhóm chuyên trách | **Repository permissions** cấp bổ sung. |
| Cần giảm quyền ở một repo nhưng project đang cấp cao hơn | **Điều chỉnh quyền project/nhóm hoặc cấu trúc phạm vi**, không dựa vào Repo Read để hạ quyền. |
| Người mới vào hoặc rời nhóm | **Membership** tại nguồn quản lý nhóm, rồi rà soát direct grants. |
| Giới hạn push/merge nhánh `main` | **Branch restrictions/merge checks**, không chỉ Read/Write của repository. |
| CI tự động cần đọc mã | **Danh tính/token/SSH key dành cho tích hợp**, cấp scope tối thiểu và quản lý vòng đời riêng. |

## 9. Những ngộ nhận cần tránh

**“Cấp Read trực tiếp ở repo luôn ghi đè Project Write.”** Sai đối với nguyên tắc kế thừa quyền repository được tài liệu Bitbucket Cloud mô tả; quyền hiệu lực có thể là mức cao nhất trong các quyền được cấp.

**“Tôi xóa quyền trực tiếp thì người dùng mất hết quyền.”** Chưa chắc; thành viên có thể được cấp qua nhóm, project hoặc cấp quản trị khác.

**“Một người không nằm trong danh sách user trực tiếp thì không có quyền.”** Sai; nhóm và quyền kế thừa là hai nguồn cần kiểm tra.

**“Thành viên workspace có quyền ghi mọi repo.”** Không thể suy ra; phải xác định các quyền thực tế tại các repo private.

**“Một người có Write chắc chắn push được vào `main`.”** Không nhất thiết; branch restrictions có thể chặn push/merge trên nhánh đó.

**“API báo quyền Write nên biết chắc Write được cấp ở đâu.”** Không. Một số API trả về **quyền hiệu lực** mà không phân biệt đầy đủ quyền explicit và inherited; để tìm nguyên nhân phải đọc cấu hình cấp quyền ở từng nguồn.

**“Gỡ user thì token CI dùng tài khoản đó chắc chắn không còn tác dụng.”** Cần kiểm tra loại credential và chủ sở hữu thực tế, vì access keys/tokens/ứng dụng có phạm vi và vòng đời riêng; không suy từ quyền cá nhân trên giao diện.

**“Thêm Deny hoặc None vào group sẽ chặn mọi nguồn cấp quyền khác.”** Không được mặc định. “None” trong cài đặt nhóm mặc định có ngữ nghĩa theo phạm vi, không phải một quy tắc phủ định quyền ở mọi cấp. Xác minh hành vi của chính quyền áp dụng và thiết kế thu hồi tại **nguồn cấp**.

## 10. Case study: phát hiện quyền ghi ngoài phạm vi

### Bối cảnh

Workspace `acme-engineering` chứa project `COMMERCE` với hai repository private:

- `checkout-api`: nhóm Checkout chịu trách nhiệm.
- `catalog-api`: nhóm Catalog chịu trách nhiệm.

Tài khoản `lan.dev` thuộc nhóm `checkout-devs`. Công ty muốn Lan có Write ở `checkout-api` và chỉ Read ở `catalog-api`. Tuy nhiên, `checkout-devs` đang có **Project Write** với `COMMERCE`. Một repo admin thêm `lan.dev = Read` tại `catalog-api` và cho rằng đã giới hạn quyền.

### Phân tích quyền

| Nguồn | Giá trị | Áp dụng đến `catalog-api`? |
| --- | --- | --- |
| Nhóm `checkout-devs` tại Project COMMERCE | Write | Có |
| Người dùng `lan.dev` tại repo catalog-api | Read | Có |
| Quyền hiệu lực ở repo | **Write** | Lan vẫn có khả năng ghi trong phạm vi không bị hạn chế bởi branch rules |

### Cách khắc phục

1. Service owner xác nhận mục tiêu là Checkout Write, Catalog Read.
2. Project admin đổi `checkout-devs` từ Project Write về Project Read sau khi đánh giá ảnh hưởng đến tất cả các repo thuộc project.
3. Repo admin cấp **Write** cho `checkout-devs` **tại repo `checkout-api`**.
4. Không giữ bản ghi Read cá nhân ở `catalog-api` nếu không có nhu cầu riêng và quyền đó đã được nhóm cấp.
5. Xác minh Lan có thể đọc hai repo, chỉ có Write ở `checkout-api` (trong phạm vi nhánh được phép), và không thể push lên nhánh thử của `catalog-api`. Với repo thực tế, thực hiện kiểm tra không phá hủy theo phê duyệt.
6. Rà soát PR đang mở và job CI/CD bị ảnh hưởng khi đổi quyền Project Write → Read.
7. Cập nhật ma trận quyền và biên bản thay đổi.

**Kết quả mong muốn:** Không còn nguồn cấp quyền Write rộng cho nhóm Checkout ở project; nhu cầu đóng góp mã vào Checkout vẫn được đáp ứng bằng quyền cấp riêng tại repo.

## 11. Bài thực hành

**Bối cảnh lab:** Workspace thử nghiệm `devops-lab` có project `PAYMENTS` và hai repository private `payment-api`, `payment-docs`. Các nhóm `payments-developers` và `payments-auditors` là những danh tính thử nghiệm được phép quản lý trong phạm vi lab.

### Phần A — Lập ma trận quyền

Giả sử cấu hình ban đầu:

| Nguồn cấp quyền | Quyền |
| --- | --- |
| `payments-developers` tại Project PAYMENTS | Write |
| `payments-auditors` tại Project PAYMENTS | Read |
| `user-a` thuộc payments-developers | Thành viên nhóm |
| `user-b` thuộc payments-auditors | Thành viên nhóm |
| `user-b` cấp trực tiếp tại payment-api | Admin |
| `user-a` cấp trực tiếp tại payment-docs | Read |

Nhiệm vụ:

1. Xác định quyền hiệu lực của `user-a` và `user-b` trên **cả hai repository**.
2. Giải thích vì sao `user-a` không tự giảm từ Write xuống Read trên `payment-docs`.
3. Chỉ ra nguồn cấp quyền tạo ra Admin cho `user-b` trên `payment-api`.
4. Đề xuất mô hình để developers có **Write ở payment-api nhưng chỉ Read ở payment-docs**.

### Phần B — Tìm bằng chứng trên giao diện (nếu có quyền)

1. Ghi workspace, project và repository đang khảo sát.
2. Tại Workspace settings, liệt kê membership của `user-a` và `user-b`.
3. Tại Project permissions, ghi bản cấp quyền cho hai nhóm.
4. Tại Repository permissions, ghi direct grants và các quyền được hiển thị là inherited.
5. Đối chiếu kết luận ở Phần A, lưu ảnh hoặc bản ghi cấu hình đã che thông tin nhạy cảm.
6. Kiểm tra branch restrictions của `main` để giải thích vì sao quyền Write không bảo đảm được push nhánh chính.

Nếu không có quyền cấu hình, chỉ thực hiện mô phỏng bằng ma trận và mô tả thao tác sẽ nhờ quản trị viên có quyền thực hiện. Không tạo hoặc sửa tài nguyên tổ chức khi chưa được ủy quyền.

### Phần C — Kiểm chứng sau điều chỉnh

Trong sandbox và theo phê duyệt:

1. Giảm quyền `payments-developers` tại project từ Write xuống Read.
2. Cấp Write cho nhóm đó riêng tại repo `payment-api`.
3. Tính lại quyền hiệu lực trước/sau.
4. Kiểm tra khả năng đọc remote qua `git ls-remote origin` cho đúng danh tính và đúng URL.
5. Nếu được phép, tạo/push một nhánh kiểm tra trên `payment-api`; không dùng thao tác phá hủy để thử mất quyền ở `payment-docs`.
6. Ghi nhận branch restrictions, merge checks và kết quả pipeline có liên quan.

### Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| Nhận diện nguồn quyền | Có bảng đủ membership, project, repo direct grants và quyền liên quan. |
| Tính quyền hiệu lực | Không nhầm direct Read với lệnh hạ Project Write. |
| Phân biệt phạm vi | Biết Project Create khác Repo Write; biết branch/deployment có chính sách riêng. |
| Đề xuất sửa quyền | Đúng nguyên tắc cấp ít ở project và bổ sung theo repo cần thiết. |
| Xác minh | Có bằng chứng giao diện/kiểm tra Git thực hiện bằng danh tính đúng, giới hạn kiểm tra được ghi rõ. |
| Bảo mật | Không dùng admin token trong log, không share credential, không force push hoặc vô hiệu kiểm soát. |

## 12. Câu hỏi tự kiểm tra

**1. Quyền kế thừa khác quyền được cấp trực tiếp ở đâu?**  
Quyền kế thừa đến từ phạm vi rộng hơn như project hoặc từ một nhóm được cấp quyền; quyền trực tiếp được ghi riêng cho đối tượng ở phạm vi đang kiểm tra. Cả hai có thể cùng tác động đến quyền hiệu lực.

**2. Nếu project cấp Write còn repo cấp Read cho cùng người, quyền repo hiệu lực là gì?**  
Thông thường là **Write** theo mô hình quyền Bitbucket Cloud đang xét, vì quyền cao hơn vẫn được cấp từ project. Repo Read không tự hạ mức đó.

**3. Vì sao xóa Repo Admin của một người có thể vẫn cho phép người đó clone?**  
Vì họ có thể còn Project Read hoặc quyền từ nhóm khác; phải kiểm tra tất cả đường cấp quyền.

**4. Người có Project Create có thể làm gì thêm so với Project Write?**  
Có quyền tạo repository trong project theo phạm vi được hỗ trợ, cùng các quyền Write/Read đi kèm.

**5. Vì sao không chỉ kiểm tra hàng có username trong Repository permissions?**  
Vì quyền có thể đến từ nhóm, project hoặc vai trò quản trị cấp rộng; một hàng riêng lẻ không thể hiện toàn bộ quyền hiệu lực.

**6. Quyền Write có bảo đảm merge vào `main` không?**  
Không. Branch restrictions, merge checks và chính sách PR có thể giới hạn việc push/merge trên nhánh chính.

**7. Nếu API trả về quyền hiệu lực, có cần xem danh sách cấp quyền nữa không?**  
Có. API hiệu lực có thể không chỉ rõ **nguồn** cấp quyền; muốn giảm/thu hồi phải tìm đúng bản ghi cấp quyền.

**8. Khi thu hồi quyền, vì sao phải kiểm tra token, access key và runner?**  
Vì các danh tính tự động có thể vẫn truy cập mã hoặc kích hoạt CI/CD theo cấu hình riêng và không nhất thiết bị ảnh hưởng như quyền người dùng.

**9. Vì sao không thể thu hồi bản Git clone đã có bằng cách gỡ Read?**  
Gỡ quyền chỉ chặn hoặc thay đổi truy cập mới; các bản sao dữ liệu đã tải về trước đó vẫn có thể còn trên máy hoặc artifact.

## Tài liệu tham khảo chính thức

Các trang sau giúp xác minh thuật ngữ và đường dẫn cấu hình theo phiên bản Bitbucket Cloud đang dùng:

1. [Configure project permissions for users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/) — Quyền project Read, Write, Create, Admin và quyền kế thừa.
2. [Grant repository access to users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/) — Quyền Read, Write, Admin và quản lý truy cập cấp repo.
3. [Organize workspace members into groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/) — Nhóm thành viên và quyền truy cập repository của nhóm.
4. [Use branch permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/) — Quy tắc hạn chế thao tác trên branch.
5. [Bitbucket Cloud REST API — Repository permissions](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/) — API quyền hiệu lực, không bảo đảm phân biệt đầy đủ nguồn explicit/inherited.
6. [Atlassian Community: Project permissions versus repository permissions](https://community.atlassian.com/forums/Bitbucket-questions/Is-one-able-to-override-project-permissions-at-the-repo-level/qaq-p/2845838) — Giải thích từ nhân viên Atlassian về việc **mức quyền cao hơn vẫn có hiệu lực**, ngay cả khi repo được gán mức thấp hơn.

## Tóm tắt

Kiểm tra quyền Bitbucket cần đi từ **danh tính và nhóm**, qua **workspace/project**, đến **repository**, rồi đánh giá **branch restrictions, merge checks và quyền tích hợp DevOps**. Quyền ở repo có thể đến từ nhiều nguồn, và một bản cấp trực tiếp thấp hơn không tự phủ định quyền cao hơn được kế thừa. Để giảm quyền chính xác, hãy tìm nguồn tạo ra quyền cao, thay đổi ở đúng cấp, kiểm tra tác động đến các repo khác và xác minh bằng danh tính thực tế. Một lần kiểm tra đạt yêu cầu phải trả lời được ba câu hỏi: **ai có quyền, quyền đến từ đâu và thao tác nào thực sự được phép?**
