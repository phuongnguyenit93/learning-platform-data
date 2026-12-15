# Rà soát và thu hồi quyền khi chuyển nhóm hoặc nghỉ việc trong Bitbucket Cloud

> **Chương:** Phân quyền  
> **Module:** `COLLABORATION_BITBUCKET` — tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật.  
> **Phạm vi:** Rà soát và điều chỉnh quyền truy cập **Bitbucket Cloud** khi nhân sự chuyển bộ phận, thay vai trò, hết hợp đồng hoặc nghỉ việc. Một số menu nằm trong Bitbucket Cloud, một số nằm ở **Atlassian Administration** tùy cách workspace được quản lý.

Một thành viên nhóm Payment chuyển sang nhóm Frontend. Người đó cần được cấp quyền vào repository Frontend, nhưng không nên tiếp tục có quyền push hoặc merge mã thanh toán nếu trách nhiệm đã thay đổi. Khi một người nghỉ việc, vấn đề còn rộng hơn: tài khoản có thể vẫn thuộc nhóm workspace, có quyền được cấp trực tiếp vào repository, đang là reviewer mặc định hoặc từng biết một token dùng chung trong CI/CD.

**Thu hồi quyền đúng** nghĩa là xác định *toàn bộ đường cấp quyền*, gỡ đúng phạm vi, chuyển giao trách nhiệm cần thiết, xử lý thông tin xác thực liên quan và **xác minh quyền hiệu lực cuối cùng**. Chỉ bấm Remove tại một màn hình thường chưa đủ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **chuyển nhóm** với **nghỉ việc**, từ đó lựa chọn phạm vi thu hồi phù hợp.
2. Kiểm kê quyền có được qua workspace, user groups, project và repository, kể cả quyền cấp trực tiếp.
3. Thực hiện quy trình gỡ quyền theo từng cấp của Bitbucket Cloud và nhận biết trường hợp phải sử dụng Atlassian Administration.
4. Chuyển giao PR, reviewer, quyền quản trị, job CI/CD và các tích hợp đang phụ thuộc vào người rời nhóm.
5. Đánh giá API token, access token, SSH key, deploy key và secret dùng chung để thu hồi hoặc luân chuyển phù hợp.
6. Kiểm chứng người dùng không còn quyền trên **private repository** ngoài phạm vi được phép và lưu bằng chứng cho audit.

**Điều kiện thực hành:** Tài khoản có quyền xem một workspace/project/repository thử nghiệm. Các thao tác thay quyền thực tế yêu cầu vai trò quản trị tương ứng. Không dùng tài khoản của nhân viên thật hoặc repository sản xuất để thử xóa quyền.

## 2. Hai tình huống khác nhau: chuyển nhóm và nghỉ việc

| Tiêu chí | Chuyển nhóm nội bộ | Nghỉ việc / kết thúc hợp đồng |
| --- | --- | --- |
| Quyền của người dùng ở tổ chức | Thường **tiếp tục tồn tại** | Thường phải **chấm dứt theo chính sách** |
| Workspace liên quan | Có thể giữ workspace dùng chung, gỡ quyền repo/project cũ | Xem xét loại khỏi tất cả workspace công ty liên quan |
| Project/repository | Gỡ quyền cũ; cấp quyền mới theo nhiệm vụ | Gỡ toàn bộ đường truy cập không còn được phép |
| PR/review và trách nhiệm vận hành | Chuyển PR, reviewer, vai trò maintainer cho người kế nhiệm | Bàn giao và thay người sở hữu trước khi ngắt quyền |
| Token/SSH key cá nhân | Kiểm tra scope và quyền tương ứng; thu hồi token không còn cần | Thu hồi quyền/tài khoản theo IAM; đánh giá token và key liên quan |
| Shared secrets, runner, bot | Rotate khi người chuyển nhóm từng biết secret mà nhóm cũ vẫn cần bảo vệ | Rotate/revoke shared secrets có nguy cơ bị người rời công ty biết |
| Kết quả cần chứng minh | Chỉ còn quyền phù hợp vị trí **mới** | Không còn quyền truy cập tài nguyên công ty ngoài cơ chế công khai |

**Ví dụ:** Lan đang có `Write` trên project `PAYMENTS`, sẽ chuyển sang `STOREFRONT` với quyền `Write` tại đó. Mục tiêu là bỏ quyền `PAYMENTS` của Lan, giữ các quyền khác được phê duyệt và bổ sung quyền mới. Ngược lại, khi Lan nghỉ việc, phải kiểm tra **tất cả workspace** mà công ty quản lý, token/key liên quan và các tài khoản máy do Lan từng sở hữu.

Điều cần tránh là dùng một thủ tục “xóa hết mọi quyền” cho mọi trường hợp. Chuyển nhóm cần giữ hoạt động hợp pháp ở vai trò mới; nghỉ việc cần chấm dứt truy cập nhưng vẫn bảo toàn mã, lịch sử review và quy trình chạy tự động của nhóm.

## 3. Hiểu các đường cấp quyền trong Bitbucket Cloud

Bitbucket Cloud tổ chức mã theo:

```text
Workspace: commerce-team
├── Thành viên / User groups / quyền quản trị workspace
├── Project: PAYMENTS
│   ├── Project permissions (theo user và group)
│   ├── Repository: payment-api
│   │   ├── Repository permissions (theo user và group)
│   │   ├── Branch restrictions / Merge checks
│   │   └── Pull requests / Pipelines / Webhooks
│   └── Repository: payment-worker
└── Project: STOREFRONT
    └── Repository: storefront-web
```

Một người có thể đồng thời được cấp quyền bằng **nhiều đường độc lập**:

- Là thành viên của **user group** có quyền vào repository.
- Có **quyền project** được gán trực tiếp hoặc thông qua group, áp dụng cho các repository thuộc project.
- Có **quyền repository** được cấp trực tiếp cho chính tài khoản.
- Có quyền quản trị workspace/project/repository theo vai trò thích hợp.
- Sử dụng **credential riêng** (API token cá nhân, repository/project/workspace access token, SSH key) cho Git/API hoặc automation.

**Không có công thức “gỡ một nơi = hết tất cả quyền”.** Đặc biệt, Atlassian xác nhận **gỡ project permission không tự gỡ membership workspace hoặc các permission đã cấp ở repository**. Quyền gán tại từng cấp và đường qua group đều cần được kiểm tra. Với repository public, người không được cấp quyền riêng vẫn có thể xem nội dung công khai; kiểm chứng thu hồi phải dựa trên tài nguyên **private**.

### 3.1. Các mức quyền thường gặp

| Phạm vi | Các mức quyền tiêu biểu | Điều người rà soát cần biết |
| --- | --- | --- |
| **Repository** | `Read`, `Write`, `Admin` | `Write` cho phép đóng góp mã trong giới hạn branch restrictions; `Admin` quản lý repo và quyền |
| **Project** | `Read`, `Write`, `Create`, `Admin` | `Create` cho phép tạo repository trong project; quyền project áp dụng theo phạm vi project |
| **Workspace** | Membership, user groups, workspace admin và các quyền quản trị phù hợp | Có thể tác động đến nhiều repo/project và chính sách chung |
| **Branch/PR** | Branch restrictions, merge checks, default reviewers | Có quyền `Write` không bảo đảm được push trực tiếp vào `main` hoặc merge |
| **Automation credentials** | API token/access token với scopes, SSH keys | Quyền của token/key và người giữ bí mật cần đánh giá riêng |

**Phân biệt permission với vai trò review:** được gán là reviewer của một PR hoặc nằm trong danh sách default reviewers không tự đồng nghĩa với quyền `Admin`. Tuy nhiên, bỏ quyền truy cập mà không cập nhật reviewer/owner có thể khiến quy trình review hoặc merge bị tắc.

### 3.2. Quyền hiệu lực có thể đến từ nhiều nơi

Ví dụ người dùng Minh có:

```text
Minh
├── Group: payments-dev        → Project PAYMENTS: Write
├── Group: release-managers    → Repository payment-api: Admin
└── Direct permission          → Repository payment-worker: Read
```

Nếu quản trị viên chỉ gỡ `payments-dev` khỏi Minh, Minh **vẫn có thể là Admin ở `payment-api`** qua `release-managers` và còn quyền đọc `payment-worker` theo cấp trực tiếp.

Để thật sự giảm quyền, cần ghi rõ từng đường cấp và xử lý **tất cả đường không còn được phép**. Không dùng giả định rằng quyền hẹp hơn sẽ tự “ghi đè” quyền rộng hơn.

### 3.3. Thay đổi nhóm mặc định và repository hiện có

Trong Bitbucket Cloud, user groups có thể có quyền truy cập mặc định cho **repository mới**, đồng thời mỗi repository đã tồn tại có những quyền đã áp dụng trước đó. Chỉnh một thiết lập mặc định cho repository tương lai **không đảm bảo** đồng loạt sửa mọi repository hiện hữu. Đối với offboarding, hãy kiểm tra quyền thực tế tại những repository nhạy cảm và quyền project, không chỉ trang quy định mặc định của group.

## 4. Chuẩn bị phiếu rà soát: ai, quyền gì, cần giữ gì?

Trước khi thay quyền, lập một phiếu bàn giao đủ chi tiết để người khác kiểm tra và phê duyệt.

| Trường | Ví dụ giả định | Mục đích |
| --- | --- | --- |
| Người cần xử lý | `minh@example.test` | Xác định đúng tài khoản (không chỉ tên hiển thị) |
| Loại thay đổi | `INTERNAL_TRANSFER` / `OFFBOARDING` | Chọn quy trình |
| Thời điểm hiệu lực | `2027-01-15 17:00 +07:00` | Đồng bộ với HR/IAM |
| Workspace(s) | `commerce-team`, `shared-tools` | Tránh bỏ sót workspace khác |
| Project cũ / mới | `PAYMENTS` → `STOREFRONT` | Xác định phạm vi quyền mong muốn |
| Repo nhạy cảm | `payment-api`, `payment-worker` | Ưu tiên kiểm tra |
| Các nhóm đang thuộc | `payments-dev`, `release-managers` | Tìm quyền qua group |
| Quyền trực tiếp | `payment-worker: Read` | Tìm đường cấp còn sót |
| Vai trò bàn giao | Reviewer, Admin, CI owner, incident contact | Bảo đảm nhóm tiếp tục hoạt động |
| Credential có liên quan | Token ID, loại SSH key, secret dùng chung | Đánh giá revoke/rotation |
| Người phê duyệt | Quản lý nhóm cũ, nhóm mới, IAM | Dễ truy vết quyết định |
| Bằng chứng hoàn tất | Kết quả quyền mới, thử truy cập, ticket | Audit và xác minh |

Email ví dụ chỉ là placeholder, không phải tài khoản thật. Không ghi token, private key, mật khẩu hoặc giá trị secret vào phiếu rà soát.

### 4.1. Ghi trước trạng thái quyền

Với một tài khoản cần xử lý, thu thập:

1. **Danh sách workspace** mà công ty quản lý và người dùng là thành viên.
2. **Group membership** của người dùng trong từng workspace hoặc danh mục quản trị Atlassian liên quan.
3. **Project permissions** cấp theo user và group, nhất là các project có quyền `Admin`, `Create`, `Write`.
4. **Repository permissions** cấp trực tiếp và qua group; chú ý repository có dữ liệu nhạy cảm.
5. **Quyền quản trị workspace**, quyền quản lý user access, cùng vai trò admin ở repo/project.
6. **PR mở, default reviewers**, quyền merge và nhóm chịu trách nhiệm bảo vệ branch.
7. **Tích hợp tự động** mà người này sở hữu, tạo token, quản lý runner hay giữ shared secret.
8. **Ngoại lệ**: quyền được giữ ở nhóm mới, nhà thầu tiếp tục công việc khác hoặc yêu cầu lưu chứng cứ.

Nếu giao diện không hiển thị đầy đủ quyền đã được kế thừa, ghi rõ **chưa xác minh** và kiểm tra thêm ở project/repo. Không kết luận “không có quyền” chỉ vì một danh sách trống.

### 4.2. Mẫu ma trận Before → After

| Tài nguyên | Đường cấp hiện tại | Quyền trước | Quyền mong muốn sau chuyển nhóm | Thao tác |
| --- | --- | --- | --- | --- |
| Project `PAYMENTS` | Group `payments-dev` | Write | Không còn | Gỡ người khỏi group cũ |
| Repo `payment-api` | Group `release-managers` | Admin | Không còn | Gỡ quyền qua group hoặc membership phù hợp |
| Repo `payment-worker` | Direct user | Read | Không còn | Gỡ quyền trực tiếp tại repo |
| Project `STOREFRONT` | Group `frontend-dev` | Chưa có | Write | Cấp quyền theo group mới |
| Workspace `commerce-team` | Member | Member | Giữ | Không xóa workspace membership |
| PR #104 của `payment-api` | Assigned reviewer | Reviewer | Chuyển maintainer | Cập nhật PR/default reviewers |

Với **nghỉ việc**, cột quyền mong muốn với private resources thường là **Không còn**. Riêng tác vụ cần tiếp tục hoạt động phải được chuyển cho người hoặc service identity phù hợp trước.

## 5. Hai mô hình quản lý người dùng: Bitbucket và Atlassian Administration

Bitbucket Cloud tồn tại các workspace được quản lý người dùng trực tiếp tại `bitbucket.org` và các workspace được quản lý qua **Atlassian Administration**. Vị trí thao tác khác nhau; cần xác định mô hình trước khi bắt đầu.

### 5.1. Nhận diện mô hình workspace

1. Mở workspace đúng trong Bitbucket Cloud.
2. Chọn biểu tượng **Settings → Workspace settings**.
3. Kiểm tra phần **Access Management**:
   - Nếu thấy **User groups** và **User directory**, workspace có thể đang dùng quy trình quản lý trên `bitbucket.org`.
   - Nếu giao diện đưa đến **User management / Atlassian Administration**, thao tác quản lý product access nằm trong Atlassian Administration.
4. Nếu không thấy menu tương ứng, kiểm tra quyền. Không đoán rằng sản phẩm đã bị lỗi.

### 5.2. Thu hồi membership ở workspace quản lý trên Bitbucket

Với workspace quản lý trực tiếp trong Bitbucket, **workspace admin** có thể:

1. Mở **Workspace settings → User directory**.
2. Tìm chính xác tài khoản.
3. Dùng **View access** để xem nhóm và quyền trực tiếp có thể được hiển thị.
4. Chọn menu **Actions → Remove** với **đúng tài khoản**.
5. Xác nhận theo hộp thoại và kiểm tra người dùng không còn trong workspace.

Theo hướng dẫn Atlassian, thao tác **Remove from workspace** này loại người đó khỏi workspace và thu hồi truy cập vào các repository của workspace. Đây là thao tác phù hợp khi không còn quyền workspace, **không phù hợp** nếu người chuyển nhóm vẫn cần quyền tại một project khác trong cùng workspace.

**Giới hạn của View access:** danh sách này có thể liệt kê group và quyền cấp trực tiếp nhưng không hiển thị tường minh toàn bộ repository truy cập **qua mọi group**. Cần kiểm tra thêm group/project/repository quan trọng.

### 5.3. Thu hồi product access qua Atlassian Administration

Với workspace có quản lý hợp nhất, người có vai trò **User access admin** thích hợp sẽ:

1. Mở workspace và chọn **User management** để sang Atlassian Administration, hoặc truy cập trang quản lý tổ chức theo quy trình được cấp.
2. Tìm đúng tài khoản cần xử lý.
3. Tại chi tiết tài khoản, mở phần **Product access**.
4. Tìm đúng **Bitbucket workspace** cần loại quyền.
5. Chọn **More (…) → Remove product access** và xác nhận.
6. Kiểm tra trạng thái quyền của tài khoản trong workspace đã đổi theo mong đợi.

Đối với tài khoản **managed account**, đội IAM có thể sử dụng quy trình vô hiệu hóa tài khoản hoặc SCIM/IdP provisioning của tổ chức. **Xóa product access khỏi một workspace**, **deactivate managed account** và **delete account** là các tác vụ khác nhau. Không dùng xóa vĩnh viễn account như bước mặc định để giải quyết quyền của một repository; việc này có thể ảnh hưởng tài nguyên khác và nghĩa vụ lưu dữ liệu.

### 5.4. Ngoại lệ cần xét trước khi vô hiệu hóa tài khoản

Một số workspace cũ có thể gắn với **personal workspace** của người tạo. Atlassian ghi nhận trường hợp không thể loại chủ thể khỏi personal workspace theo cách thông thường; vô hiệu hóa hoặc xóa account gắn với workspace như vậy có thể làm gián đoạn quyền truy cập các repository. Nếu workspace công ty đang phụ thuộc vào tài khoản cá nhân, hãy chuyển quyền sở hữu và tài nguyên theo hướng dẫn hỗ trợ trước khi xử lý account.

Không tự suy ra mọi workspace đều có thể thu hồi người dùng bằng cùng một thao tác.

## 6. Quy trình chuyển nhóm nội bộ từng bước

Tình huống: Minh chuyển từ nhóm Payment sang Frontend nhưng tiếp tục làm việc trong workspace `commerce-team`.

### 6.1. Bước 1 — Xác nhận quyền mới và thời điểm

Trưởng nhóm cũ và mới thống nhất:

- Repo/project nào Minh **không còn cần**.
- Repo/project nào Minh **được phép truy cập** trong vai trò mới.
- Các quyền `Admin`, `Create`, `Write`, `Read` phù hợp.
- Khi nào việc chuyển có hiệu lực, có cần giai đoạn bàn giao có giới hạn thời gian hay không.

Nếu cần tiếp tục đọc một repository cũ trong giai đoạn bàn giao, ghi **quyền Read tạm thời, lý do và ngày thu hồi**. Không giữ `Write` hoặc `Admin` không thời hạn vì “biết đâu cần”.

### 6.2. Bước 2 — Chuyển giao trách nhiệm đang mở

Trước khi gỡ quyền cũ:

1. Rà PR mở mà Minh là **author**, **reviewer** hoặc người đang xử lý task.
2. Xem **default reviewers** ở cấp project/repository, thay Minh bằng người kế nhiệm khi phù hợp.
3. Kiểm tra Minh có đang là admin duy nhất của một project/repository hoặc người duy nhất biết cách khôi phục pipeline/runner không.
4. Chuyển quyền quản lý các lịch CI, deployment, webhook, access token và tài liệu vận hành mà Minh phụ trách.
5. Bàn giao incident contact, branch protection exception và quyền merge/release nếu được cấp.

Giữ **lịch sử commit, tác giả và nhận xét PR** phục vụ truy vết; không rewrite commit chỉ để thay tên người từng tham gia.

### 6.3. Bước 3 — Gỡ quyền ở nhóm cũ

Nếu quyền đến từ **group**, gỡ tài khoản ra khỏi group cũ tại **Workspace settings → User groups** hoặc trong Atlassian Administration tùy mô hình. Nếu quyền đến từ **project**, mở:

**Projects → chọn project → More actions (…) → Settings → Project permissions → Remove** ở mục người dùng hoặc group thích hợp.

**Lưu ý:** gỡ một người **khỏi project** không tự xóa quyền repo được cấp trực tiếp, cũng không loại họ khỏi workspace. Không xóa toàn bộ group có nhiều thành viên chỉ để gỡ quyền một người.

### 6.4. Bước 4 — Gỡ quyền repository cấp trực tiếp

Với từng repository trong phạm vi cần thu hồi:

1. Mở repository → **… → Settings**.
2. Vào **Repository permissions**.
3. Tìm chính xác người dùng hoặc group và kiểm tra quyền hiện tại.
4. Gỡ quyền **được cấp trực tiếp** cho người đó nếu không còn cần.
5. Kiểm tra các nhóm khác mà người đó thuộc, nhất là nhóm có quyền Admin hoặc Write.

Nếu thông tin quyền được kế thừa từ project, sửa tại **Project permissions** hoặc điều chỉnh group membership tương ứng; đừng cố sửa quyền kế thừa ở sai cấp.

### 6.5. Bước 5 — Cấp quyền theo nhóm mới

Tại project hoặc repository nhóm mới:

1. Ưu tiên đưa Minh vào group `frontend-dev` có quyền phù hợp, thay vì cấp nhiều quyền trực tiếp rời rạc.
2. Kiểm tra group mới có quyền `Write` ở đúng project/repository, không tự động mở rộng sang mọi project.
3. Kiểm tra branch restrictions vẫn được áp dụng: `Write` không đồng nghĩa được push trực tiếp vào nhánh được bảo vệ.
4. Ghi lại quyền tạm thời, người phê duyệt và ngày rà soát tiếp theo.

### 6.6. Bước 6 — Kiểm tra cả hai phía

- **Phía cũ:** Minh không còn xem hoặc ghi vào **private** repository nằm ngoài phạm vi bàn giao.
- **Phía mới:** Minh clone/đọc hoặc tạo PR theo quyền mới, không có quyền quản trị quá mức.
- **PR/review:** người kế nhiệm vẫn nhận thông báo/review; không có default reviewer bắt buộc đã nghỉ nhóm.
- **CI/CD:** job cần thiết vẫn chạy bằng credential còn hợp lệ.

Nếu Minh vẫn truy cập repo Payment sau khi gỡ group cũ, kiểm tra quyền project cấp trực tiếp, quyền repo, group khác hoặc credential khác. Không báo hoàn tất khi chưa tìm được đường cấp còn sót.

## 7. Quy trình nghỉ việc hoặc kết thúc hợp đồng

Với offboarding, yêu cầu thường là **chấm dứt quyền tại tất cả tài nguyên thuộc công ty**, đồng thời giữ hoạt động cần thiết.

### 7.1. Trước thời điểm offboarding

- Nhận yêu cầu hợp lệ từ HR/IAM, xác thực **đúng danh tính**, thời điểm hiệu lực và phạm vi workspace.
- Liệt kê tất cả workspace liên quan, các group, project/repo permissions trực tiếp, vai trò admin.
- Lập danh sách PR/issue, ownership ở Pipelines, runner, webhook, tài khoản robot và credential liên quan.
- Bổ nhiệm người thay thế cho vai trò admin và quy trình phát hành quan trọng.
- Lập kế hoạch thu hồi đúng thời điểm; với trường hợp bảo mật khẩn, ưu tiên ngăn truy cập ngay và bàn giao sau theo quy trình ứng cứu.

### 7.2. Tại thời điểm offboarding

Tùy mô hình quản trị:

1. Đội IAM vô hiệu hóa **managed account** hoặc gỡ **Bitbucket product/workspace access** theo chính sách.
2. Với workspace quản lý trên Bitbucket, workspace admin dùng **User directory → Remove**.
3. Kiểm tra các workspace khác mà người đó vẫn còn quyền do công ty quản lý.
4. Gỡ các quyền dự phòng và quyền trực tiếp nếu quy trình quản lý danh tính không bao phủ chúng.
5. Thu hồi API token cá nhân/SSH key theo khả năng quản trị của tổ chức, đồng thời xử lý token/key của automation mà cá nhân từng biết hoặc sở hữu.
6. Chuyển người review, quản lý repository, owner deployment và thông tin liên hệ cần thiết.
7. Ghi kết quả và người thực hiện vào ticket offboarding, không ghi giá trị bí mật.

**Bỏ người khỏi một workspace không đồng nghĩa xóa tài khoản Atlassian trên mọi tổ chức.** Tùy mục tiêu, cần phối hợp người có quyền quản trị ở tổ chức và các workspace tương ứng.

### 7.3. Không xóa tài nguyên hoặc lịch sử để “dọn tài khoản”

Các hành động thường **không cần** khi offboarding:

- Xóa repository do người đó tạo.
- Rewrite commit history để thay author.
- Xóa PR/comment/approval cũ chỉ vì tác giả không còn trong nhóm.
- Xóa service account hoặc runner mà nhiều hệ thống đang sử dụng khi chưa bàn giao.
- Xóa toàn bộ group hoặc nới branch protections để repo vẫn merge được.

Lịch sử phát triển và bằng chứng review có thể cần giữ phục vụ debug, audit hoặc pháp lý. Thu hồi **quyền tương lai**, đồng thời giữ **dữ liệu dự án** theo chính sách.

## 8. Credential và đường truy cập ngoài quyền người dùng

Việc thu hồi quyền user không tự giải quyết mọi secret mà người đó từng tạo, sở hữu hoặc được biết. Trong Bitbucket Cloud cần xét hai loại độc lập:

- **Credential gắn với cá nhân:** Atlassian API token, personal SSH key, Git credential manager, quyền truy cập Atlassian/Bitbucket.
- **Credential dành cho tài nguyên/automation:** repository/project/workspace access token, repository access key, Pipelines SSH key, webhook secret, deploy credential ở nhà cung cấp cloud, bot/service account.

### 8.1. Ma trận xử lý credential

| Credential / đường truy cập | Khi chuyển nhóm | Khi nghỉ việc |
| --- | --- | --- |
| **API token cá nhân** | Revoke token không còn phù hợp vai trò; kiểm tra ứng dụng phụ thuộc | IAM/user chủ sở hữu thực hiện thu hồi/vô hiệu hóa; kiểm tra quyền tài khoản sau offboarding |
| **Personal SSH key** | Kiểm tra có còn cần cho quyền mới; xóa key máy bị ngừng dùng | Thu hồi key/tài khoản theo quy trình, tránh để thiết bị cũ còn quyền |
| **Repository access token** | Đánh giá hệ thống có cần token, ai biết giá trị; rotate nếu cần | Rotate/revoke nếu người rời công ty từng giữ secret hoặc quyền quản lý |
| **Project/workspace access token** | Rà phạm vi rộng hơn nhiệm vụ mới | Ưu tiên rotate/revoke nếu có khả năng bị lộ, xem ảnh hưởng nhiều repo |
| **Repository access key / Pipelines SSH key** | Chuyển chủ sở hữu và quyền quản lý; thay nếu người cũ biết private key | Rotate keypair/gỡ public key cũ nếu cần; kiểm tra CI |
| **Webhook secret / cloud deploy credential** | Đổi nếu người cũ biết hoặc đã kiểm soát cấu hình | Thu hồi/thay tại **hệ thống phát hành**, cập nhật consumer |
| **Bot/service account** | Chuyển owner, giữ chức năng cần thiết và quyền tối thiểu | Không xóa mù quáng; định danh người quản lý mới và review permissions |

**Nguyên tắc:** xóa một biến trong Pipelines hoặc một record trong Vault chỉ xóa **nơi lưu**; muốn vô hiệu hóa một token/key còn hợp lệ thì phải **thu hồi tại nơi cấp quyền**. Khi tạo token mới trước khi xóa token cũ, bảo đảm tất cả hệ thống phụ thuộc đã chuyển và có bằng chứng kiểm tra.

### 8.2. Nơi kiểm tra trong Bitbucket

- **Repository settings → Security → Access tokens:** token ở phạm vi repository.
- **Project settings → Security → Access tokens:** token ở phạm vi project, nếu tính năng/gói có hỗ trợ.
- **Workspace settings → Security → Access tokens:** token ở phạm vi workspace, nếu có hỗ trợ.
- **Repository settings → Pipelines / Deployments:** variables, SSH keys và môi trường sử dụng secret.
- **Workspace settings → Pipelines:** biến dùng chung cho nhiều repository.
- **Repository settings → Webhooks:** URL nhận sự kiện và secret/tích hợp liên quan.
- **Atlassian Account → Security:** quản lý API token cá nhân và khóa liên quan theo quyền sở hữu.

Project/workspace access token là tính năng phụ thuộc gói Bitbucket Cloud; nếu không thấy menu có thể do quyền hoặc gói dịch vụ. Không cần trích xuất **giá trị** của secured variable để kiểm kê: chỉ ghi tên, owner, phạm vi và kế hoạch luân chuyển.

### 8.3. Khi nào thu hồi ngay, khi nào luân chuyển có kiểm tra?

| Tình huống | Trình tự ưu tiên |
| --- | --- |
| Chuyển nhóm có kế hoạch, không có dấu hiệu lộ secret | Tạo credential mới → cập nhật hệ thống → thử nghiệm → thu hồi credential cũ |
| Nghỉ việc theo lịch và shared secret đang phục vụ production | Chuẩn bị thay credential, sắp lịch cutover đúng hạn, bảo đảm người rời công ty không còn giữ quyền sau mốc hiệu lực |
| Nghi credential đã bị đánh cắp hoặc sử dụng trái phép | **Revoke ngay**, đánh giá log/sự cố, cấp credential mới và khôi phục dịch vụ |
| Bot vẫn cần chạy nhưng người owner nghỉ | Bổ nhiệm owner mới, xác minh quyền và secret; không xóa bot nếu gây gián đoạn |
| Không biết ai dùng token | Đánh dấu `UNKNOWN`, tìm consumer/audit trước khi quyết định hoặc xử lý như rủi ro theo chính sách |

Không đặt token vào URL Git được chia sẻ, lệnh shell lưu trong lịch sử, tài liệu PR hoặc log; sử dụng credential manager hoặc secret store phù hợp.

## 9. Bàn giao pull request, code review và quyền quản trị

Offboarding có thể làm một quy trình cộng tác bị tắc dù quyền người dùng đã được gỡ đúng.

### 9.1. Pull requests và reviewers

Với repository cũ, kiểm tra:

1. PR **Open** do người rời nhóm tạo: ai sẽ tiếp tục xử lý và phản hồi comment?
2. PR mà người đó đang là **reviewer**: ai sẽ nhận nhiệm vụ đánh giá thay thế?
3. Các **Default reviewers** ở project/repo: xóa hoặc thay người nếu còn tên nhân sự cũ.
4. Merge checks: có yêu cầu số approval hoặc reviewer cụ thể không? Nhóm còn đủ reviewer hợp lệ không?
5. Các task/review comment chưa giải quyết: giao lại người xử lý và giữ lịch sử quyết định.

Bình luận và commit cũ có thể vẫn tồn tại dù tài khoản đã được thu hồi. Đừng xóa dữ liệu kiểm toán chỉ để bảng PR “sạch”.

### 9.2. Admin cuối cùng và bảo vệ nhánh

Trước khi loại một admin:

- Đảm bảo có **quản trị viên thay thế** ở các workspace/project/repository cần thiết.
- Xác minh người thay thế có thể xem **Repository permissions**, **Branch restrictions**, **Merge checks** và **Pipelines**.
- Kiểm tra bảo vệ `main`, `release/*` và các đường ngoại lệ merge/push.
- Nếu một pipeline hoặc deployment có vai trò phê duyệt thuộc người cũ, chuyển cho đúng nhóm trước thời hạn.

Không cần nới lỏng branch restrictions hoặc vô hiệu hóa merge checks vì reviewer/admin rời nhóm. Hãy thay người phụ trách và kiểm tra quy trình với PR thử nghiệm.

### 9.3. CI/CD, webhook và runner

Nếu người rời nhóm từng quản lý runner hoặc webhook:

- Ghi tên runner, nơi vận hành, service account, secret store và người vận hành mới.
- Kiểm tra job Pipelines/CI ngoài không dùng API token **cá nhân** của nhân sự đã nghỉ.
- Luân chuyển deploy keys, cloud credentials, package registry tokens khi cần.
- Chạy thử pipeline trên một thay đổi an toàn theo quy định, xác nhận build status còn được báo về PR.
- Kiểm tra webhook receiver và các triển khai có liên kết tới repository; cập nhật owner/on-call.

Sự tồn tại của file `bitbucket-pipelines.yml` trong Git không chứng minh rằng runner, variables hoặc token ngoài Bitbucket đã được bàn giao.

## 10. Xác minh hậu kiểm và cách tránh kết luận sai

**Mục tiêu xác minh:** Quyền còn lại đúng theo yêu cầu, đường truy cập không được phép đã bị loại và công việc của nhóm tiếp tục hoạt động.

### 10.1. Kiểm tra quyền hiệu lực sau thay đổi

| Phép kiểm tra | Chuyển nhóm | Nghỉ việc |
| --- | --- | --- |
| Workspace membership | Giữ/gỡ theo vai trò mới | Không còn ở workspace công ty thuộc phạm vi |
| Group membership | Không thuộc nhóm cũ, thuộc nhóm mới hợp lệ | Không còn các nhóm cấp quyền trong phạm vi |
| Project permissions | Không có quyền cũ ngoài ngoại lệ được duyệt | Không còn quyền project không được phép |
| Repository direct permissions | Không còn quyền cũ | Không còn direct permissions |
| Repository private qua group khác | Đã rà và xử lý | Đã rà và xử lý |
| Admin roles | Đã chuyển giao | Không còn quyền quản trị |
| API token/SSH key & shared secrets | Chỉ còn quyền phù hợp vị trí mới | Credential liên quan đã thu hồi/luân chuyển |
| PR/review/CI | Người kế nhiệm đảm nhiệm | Hoạt động bình thường bằng owner/credential mới |

Kiểm tra bằng màn hình quyền trước và sau, kết hợp **một phiên xác thực mới được phép** nếu cần thử Git/API. Nếu kiểm thử Git báo thành công, cần xác định thực sự đang dùng danh tính/credential dự kiến, không phải SSH agent hoặc Git credential cache của người quản trị.

### 10.2. Không dùng public repository để chứng minh quyền đã bị thu hồi

Một người không còn thuộc workspace vẫn có thể clone **public repository** vì mã công khai. `git ls-remote` thành công trên repo public **không chứng minh offboarding thất bại**. Ngược lại, chỉ nhìn thấy lỗi `404` cũng chưa đủ kết luận đã revoke đầy đủ quyền, vì có thể URL sai hoặc repo bị xóa.

Để xác minh, ưu tiên:

- Danh sách user/group permission và product access sau thay đổi.
- Truy cập thử vào **private repository** mà người đó từng được cấp quyền, từ một phiên tách biệt và được cho phép.
- Kết quả kiểm chứng các credential/keys bị thu hồi.
- Nhật ký tác vụ hoặc sự kiện quản trị nếu hệ thống/gói và quyền có hỗ trợ.

**Giới hạn không thể xóa:** thu hồi quyền server-side không xóa các **clone mã đã tải**, ảnh chụp màn hình, file xuất hoặc bí mật từng bị sao chép. Đây là vấn đề chính sách dữ liệu và thiết bị, cần phối hợp quy trình offboarding thiết bị/tài liệu của tổ chức.

### 10.3. Bằng chứng hoàn tất

Mỗi thay đổi nên có:

```text
Case ID: ACCESS-TRANSFER-2027-004
Account: minh@example.test
Action: INTERNAL_TRANSFER
Effective time: 2027-01-15 17:00 +07:00
Workspace: commerce-team

Old access checked:
- PAYMENTS group grants removed: PASS
- payment-api direct Admin removed: PASS
- payment-worker direct Read removed: PASS

New access checked:
- STOREFRONT project Write: PASS
- Workspace membership retained: YES

Handover:
- PR reviewer reassigned: PASS
- Pipeline owner reassigned: PASS
- Shared secrets assessed: PASS

Verification:
- Old private repo access: DENIED (controlled test)
- New repo workflow: PASS
Owner approval: RECORDED
Evidence location: organization-approved ticket
```

Đây là dữ liệu giả định để học; tài liệu thực tế cần giới hạn thông tin cá nhân theo chính sách và **không đính kèm secret**.

## 11. Tình huống mẫu: chuyển nhóm Payment sang Frontend

Đội có workspace `commerce-team`, project `PAYMENTS` và `STOREFRONT`. Minh chuyển nhóm, nhưng bảng quyền ban đầu cho thấy:

| Đường cấp | Hiện trạng |
| --- | --- |
| `payments-dev` group | Write vào project `PAYMENTS` |
| `release-managers` group | Admin repo `payment-api` |
| Quyền trực tiếp | Read repo `payment-worker` |
| `frontend-dev` group | Chưa tham gia |
| PR #104 | Minh là reviewer |
| Jenkins | Minh là owner vận hành nhưng job dùng bot riêng |

**Kế hoạch hành động:**

1. Trưởng nhóm cũ và mới xác nhận Minh cần `Write` trong `STOREFRONT`, không còn quyền ở `PAYMENTS`.
2. Bàn giao PR #104 cho reviewer thay thế; cập nhật default reviewers nếu danh sách chứa Minh.
3. Bổ nhiệm người quản lý Jenkins mới và xác nhận bot/secret đang có owner độc lập.
4. Gỡ Minh khỏi `payments-dev` và `release-managers`, đồng thời gỡ Read trực tiếp ở `payment-worker`.
5. Thêm Minh vào `frontend-dev` có project permission phù hợp.
6. Giữ membership workspace `commerce-team` vì Minh vẫn làm việc trong workspace.
7. Kiểm chứng Minh không còn quyền trên private repository Payment và có thể làm PR hợp lệ ở Frontend.

**Sai lầm cần tránh:** gỡ duy nhất nhóm `payments-dev` rồi đánh dấu hoàn tất. Làm vậy bỏ sót đường cấp **Admin** qua `release-managers` và quyền **Read trực tiếp**.

## 12. Tình huống mẫu: nghỉ việc và token Jenkins đang dùng

Một developer nghỉ việc cuối tuần. Người này có quyền project `Admin`, từng cấu hình Jenkins và biết giá trị một repository access token mà Jenkins dùng cho `payment-api`.

**Không đủ nếu chỉ:** xóa người khỏi `payments-dev`. Còn các rủi ro sau:

- Quyền Admin ở project được cấp trực tiếp chưa bị gỡ.
- Membership workspace hoặc Atlassian product access chưa được xử lý.
- Repository access token Jenkins là credential **độc lập với user** và có thể vẫn hoạt động.
- Jenkins có thể ngừng build nếu xóa token mà chưa cấp thay thế.
- Default reviewers hoặc PR còn nhắc người rời công ty.
- Người đó có thể đã clone mã private từ trước; phải tuân thủ chính sách thiết bị/dữ liệu.

**Quy trình phù hợp:**

1. Kiểm kê tài khoản, Admin roles, workspace(s), project/repo permissions, PR/reviewer, token/key và hệ thống phụ thuộc.
2. Chuyển quyền quản lý project, Jenkins và thông tin release cho người kế nhiệm.
3. Trước ngày nghỉ, phát hành token mới phạm vi tối thiểu cho Jenkins và kiểm tra CI bằng token mới, nếu có thời gian chuyển tiếp.
4. Tại thời điểm hiệu lực, IAM/Bitbucket admin thu hồi product/workspace access và các quyền còn lại; revoke token cũ, đánh giá SSH keys, shared secrets.
5. Xác minh người cũ không còn quyền private repo; Jenkins vẫn checkout, test và báo build status.
6. Lưu ticket và bằng chứng bàn giao/thu hồi.

Nếu phát hiện token bị nghi lộ, **thu hồi khẩn** thay vì chờ tới ngày nghỉ; ưu tiên bảo vệ dữ liệu rồi khôi phục Jenkins.

## 13. Checklist áp dụng thực tế

### Trước khi thay quyền

- [ ] Xác định đúng Atlassian/Bitbucket account, loại thay đổi, thời gian hiệu lực, phạm vi các workspace.
- [ ] Có phê duyệt từ người quản lý/owner hợp lệ và danh sách quyền mong muốn sau thay đổi.
- [ ] Kiểm kê workspace membership, groups, project permissions và repository permissions cấp trực tiếp.
- [ ] Rà các quyền `Admin`, `Create`, branch restrictions và các ngoại lệ phát hành.
- [ ] Rà PR đang mở, default reviewers, tasks, quyền merge và người sở hữu quy trình release.
- [ ] Rà API tokens, SSH keys, access tokens, Pipelines, webhook, runner và shared secrets.

### Thực hiện

- [ ] Bàn giao admin/reviewer/service owner trước khi cắt quyền nếu không có rủi ro khẩn.
- [ ] Gỡ đúng group cũ, project grants và direct repository grants không còn được phép.
- [ ] Với chuyển nhóm, cấp quyền mới **đủ dùng** và giới hạn quyền tạm thời có hạn.
- [ ] Với nghỉ việc, xử lý tất cả workspace/product access và managed account theo mô hình quản trị đúng.
- [ ] Rotate/revoke credential liên quan; xác nhận dịch vụ dùng credential mới nếu cần.
- [ ] Giữ lịch sử code review và thông tin dự án theo chính sách.

### Xác minh và kết thúc

- [ ] Không còn đường cấp quyền trái phép qua group khác, project hay repository.
- [ ] Truy cập private repository cũ bị từ chối trong phiên xác thực mới phù hợp.
- [ ] Quyền ở nhóm mới hoạt động theo yêu cầu; branch restrictions vẫn đúng.
- [ ] PR, default reviewer, pipeline, webhook, runner và release workflow có owner mới và hoạt động.
- [ ] Credential cũ đã bị revoke hoặc có kế hoạch/điều kiện rõ ràng; không còn bí mật vô chủ.
- [ ] Ghi bằng chứng, timestamp, người phê duyệt và người xác nhận; đóng ticket offboarding khi đạt.

**Tiêu chí hoàn tất:** kiểm kê đã bao phủ **mọi đường cấp quyền liên quan**, thao tác thay quyền có bằng chứng, automation không bị bỏ chủ và những quyền còn lại đúng với vai trò mới hoặc trạng thái nghỉ việc.

## 14. Thực hành và câu hỏi tự kiểm tra

### Bài A — Chỉ đọc: truy vết quyền hiệu lực

Trong workspace thử nghiệm mà bạn có quyền:

1. Chọn một tài khoản mẫu và ghi các group mà tài khoản thuộc về.
2. Tại project thử nghiệm, kiểm tra xem user/group có project permission nào.
3. Ở repository private thử nghiệm, kiểm tra quyền được cấp trực tiếp cho user và quyền từ group/project (nếu có thể xem).
4. Vẽ ít nhất **hai đường** có thể cấp quyền cho cùng một repository.
5. Giải thích vì sao gỡ một group chưa chắc làm người đó mất hết quyền.

Không tự tạo hoặc thu hồi quyền của nhân viên thật.

### Bài B — Lập kế hoạch chuyển nhóm

Giả sử An có `PAYMENTS: Write` qua group A, `payment-api: Admin` qua group B và `payment-worker: Read` trực tiếp. An chuyển sang nhóm Frontend và cần `STOREFRONT: Write`.

Hãy lập bảng **Before / Target / Action / Evidence** cho từng đường cấp. Xác định ai phải tiếp nhận PR, default reviewer và trách nhiệm CI đang mở.

**Đáp án gợi ý:** gỡ An khỏi group A và B nếu không còn nhiệm vụ cũ, gỡ quyền Read trực tiếp của `payment-worker`, cấp Write tại `STOREFRONT` qua group phù hợp, giữ workspace membership nếu vẫn cần, kiểm chứng private repo Payment không truy cập được, bàn giao reviewer/CI.

### Bài C — Phân tích nghỉ việc

Một nhân viên nghỉ việc đã được gỡ khỏi project `PAYMENTS` nhưng vẫn hiện trong **Users on Plan**, có một repository access token Jenkins và từng là reviewer mặc định.

Trả lời:

1. Vì sao user vẫn có thể nằm trong workspace hoặc trên danh sách tính phí?
2. Cần kiểm tra **User directory** hay **Atlassian Administration** ở trường hợp nào?
3. Làm gì với token Jenkins trước/đúng thời điểm thu hồi?
4. Làm sao giữ PR/merge checks hoạt động khi reviewer cũ đã rời công ty?
5. Bằng chứng nào đủ để xác nhận đã chấm dứt quyền trên **private** repo?

### Câu hỏi tự kiểm tra

1. Gỡ quyền project có tự gỡ quyền trực tiếp ở repository không?
2. Có nên Remove toàn bộ workspace khi người dùng chỉ chuyển giữa hai project cùng workspace không?
3. Vì sao quyền được cấp qua group khác dễ gây sót khi offboarding?
4. Trong workspace quản lý bằng Atlassian Administration, ai xử lý product access?
5. `Write` ở repository có bảo đảm được push trực tiếp vào branch `main` không?
6. Vì sao nên chuyển reviewer/admin trước khi ngắt quyền theo lịch?
7. Xóa Pipelines variable có làm token bên ngoài hết hiệu lực không?
8. Tại sao `git clone` thành công trên public repo chưa chứng minh người đã nghỉ còn quyền?
9. Thu hồi quyền Bitbucket có xóa bản clone cục bộ trước đây không?
10. Nếu nghi private key bị lộ, có nên đợi tới ngày nghỉ việc mới revoke không?

## 15. Tài liệu tham khảo chính thức

Tài liệu về Bitbucket **Cloud**; giao diện và mô hình quản trị có thể thay đổi theo workspace/tổ chức:

- [How to remove users from a Bitbucket Cloud workspace — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-bitbucket-cloud-users-from-the-plan/)
- [Grant access to a workspace — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/)
- [Organize workspace members into groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/)
- [Configure project permissions for users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [Grant repository access to users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Manage your plan and billing — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/)
- [Revoke repository access token — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-repository-access-token/)
- [Revoke project access token — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-project-access-token/)
- [Deactivate a managed account — Atlassian Support](https://support.atlassian.com/user-management/docs/deactivate-a-managed-account/)
- [Variables and secrets in Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Configure repository settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-repository-settings/)

Khi làm trên môi trường sản xuất, xác minh đúng **mô hình quản lý người dùng** và chính sách IAM/HR của tổ chức; phối hợp owner của repository và người quản trị quyền trước khi thực hiện thu hồi.
