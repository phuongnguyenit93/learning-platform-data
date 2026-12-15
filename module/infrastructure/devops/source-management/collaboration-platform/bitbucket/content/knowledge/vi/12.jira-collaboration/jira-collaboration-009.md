# Phân biệt quyền đọc mã với quyền xem công việc trong Jira

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, nhóm phát triển lưu mã nguồn trên repository Git, tạo branch, pull request (PR), thực hiện code review và dùng Bitbucket Pipelines để kiểm thử. Jira Cloud quản lý công việc tương ứng, chẳng hạn yêu cầu `API-142` sửa lỗi xác thực. Khi hai sản phẩm được tích hợp, Jira có thể hiển thị liên kết đến commit, branch, PR, build và deployment của Bitbucket. Nhưng **thấy công việc Jira không có nghĩa được xem mã nguồn**, và **được đọc repository không có nghĩa được xem công việc Jira**.

Sau bài học thuộc chương **Jira và cộng tác**, bạn có thể:

- Phân biệt quyền **Read/Write/Admin** trên Bitbucket repository với quyền **Browse Projects/Browse spaces**, quyền xem Jira work item và **View development tools**.
- Hiểu tại sao Jira và Bitbucket sử dụng **hai phạm vi phân quyền riêng**, dù cùng dùng Atlassian account hoặc đã kết nối ứng dụng.
- Giải thích bốn trường hợp: chỉ xem mã, chỉ xem Jira, xem cả hai, không xem bên nào.
- Nhận biết **work item security** (issue security), quyền project/space và mức truy cập của project team-managed.
- Hiểu vì sao người dùng xem được **Development panel** nhưng nhấn liên kết commit/PR lại bị 404 trên Bitbucket.
- Kiểm tra và báo đúng nguyên nhân thiếu quyền mà không tự cấp Admin, công khai repository hoặc làm lộ mã nguồn.
- Đề xuất quyền tối thiểu cho developer, reviewer, product owner và cộng tác viên bên ngoài.

> **Phạm vi:** Hướng dẫn dành cho **Bitbucket Cloud + Jira Cloud**, không áp dụng nguyên xi cho Bitbucket Data Center hoặc Jira Data Center. Trong giao diện Jira Cloud, các thuật ngữ **issue → work item** và **project → space** có thể xuất hiện song song; khi nhắc `Browse Projects` hay `Browse spaces`, bài học đang nói về quyền xem dự án/không gian công việc Jira tương ứng.

## 2. Quyền truy cập nằm ở hai hệ thống độc lập

Hãy hình dung hai tài nguyên cùng liên quan đến một chức năng:

```text
BITBUCKET CLOUD                            JIRA CLOUD
───────────────────                        ────────────────────────────
Workspace: nhom-san-pham                    Site: nhom-san-pham.atlassian.net
Repository: api-service                     Project / Space: API
Branch: feature/API-142                     Work item: API-142
Commit: 7a8b9c0                            Trạng thái: In Progress
Pull request: #36                          Người phụ trách: Lan

   Quyền Bitbucket                          Quyền Jira
   - Repository Read/Write/Admin            - Truy cập sản phẩm/site
   - Project permissions                    - Browse Projects / Browse spaces
   - Workspace groups                       - Project/space role, permission scheme
   - Branch restrictions                    - Work item / issue security
                                            - View development tools
                 ╲                        ╱
                  ╲____ TÍCH HỢP ________╱
                    Issue key trong branch,
                    commit hoặc PR
```

Việc **kết nối** hai ứng dụng và ghi issue key trên branch/commit/PR tạo **liên kết dữ liệu phát triển**; nó **không hợp nhất quyền** của hai hệ thống. Mỗi ứng dụng tiếp tục xác thực người dùng và áp dụng quyền của chính mình khi mở tài nguyên.

| Câu hỏi | Nơi quyết định | Điều không được suy ra |
| --- | --- | --- |
| Ai có thể xem hoặc clone mã nguồn repository private? | Quyền repository/project/group trong **Bitbucket** | Không suy ra từ việc họ là assignee hoặc reporter trong Jira. |
| Ai có thể push hoặc chỉnh branch? | Quyền Write và branch restrictions trong **Bitbucket** | Không suy ra từ quyền Edit work items trong Jira. |
| Ai thấy Jira project/space và work item? | **Jira**: Browse, vai trò, mức bảo mật work item | Không suy ra từ quyền Read/Write trên Bitbucket. |
| Ai thấy mục Development của Jira work item? | **Jira**: quyền View development tools và cấu hình tích hợp | Không suy ra từ việc tài khoản có quyền clone Git. |
| Ai mở được chi tiết commit/PR private khi nhấn từ Jira? | **Bitbucket** xét quyền truy cập tài nguyên đích | Mục Development có đường dẫn không tự cấp quyền Bitbucket. |
| Ai được merge PR về `main`? | **Bitbucket**: repository/branch permissions và merge checks | Jira work item đã Done không tự cấp Merge access. |

**Điểm dễ nhầm:** Cùng một email đăng nhập Atlassian không đồng nghĩa quyền của hai ứng dụng giống nhau. Quyền được gán theo **tài nguyên và cơ chế riêng**: Bitbucket workspace/repository và Jira site/project/work item.

## 3. Quyền đọc mã trong Bitbucket Cloud

### 3.1. Repository public và private

- **Public repository:** Nội dung công khai có thể được đọc mà không cần cấp Read riêng. Không dùng repository public để lưu mã nguồn, token hoặc dữ liệu nội bộ.
- **Private repository:** Người dùng chỉ xem/clone được khi quyền đối với repository cho phép. Việc thấy tên workspace hay có tài khoản Atlassian không bảo đảm đọc được repo.

Các cấp quyền repository thông dụng:

| Cấp quyền Bitbucket | Tác vụ điển hình | Không tự trao quyền nào? |
| --- | --- | --- |
| **Read** | Xem Source, lịch sử Git, clone repository private; xem nội dung phục vụ review tùy loại tài nguyên | Không cho push vào repo; không cấp quyền xem Jira work item. |
| **Write** | Đóng góp commit/branch trong giới hạn được phép | Không tự cho push `main` khi branch restriction chặn; không cấp quyền Jira. |
| **Admin** | Quản trị repository, thiết lập và quyền truy cập | Không trở thành Jira project administrator chỉ vì là Bitbucket admin. |
| **Không có quyền** | Không đọc được nội dung repository private | Không bị loại khỏi Jira nếu đã có quyền Jira riêng. |

Quyền có thể được **gán trực tiếp**, qua **workspace user groups** hoặc **kế thừa từ Bitbucket project permissions**. Bitbucket project là cách nhóm repository; nó **không phải** Jira project, ngay cả khi hai đối tượng có cùng tên.

> **Chú ý về API token:** Khi gọi REST API, ngoài quyền người dùng trên repo, token còn cần **scope** tương ứng. Ví dụ scope `read:repository:bitbucket` cho đọc repository không tự bao gồm scope đọc pull request API. Việc một REST endpoint trả 403/401 vì scope khác với việc tài khoản không xem được Jira.

### 3.2. Quyền đọc không đồng nghĩa quyền thay đổi

Người có Read có thể clone repository private để xem mã, nhưng **không được push** branch lên repository gốc. Người có Write vẫn phải tuân thủ **branch restrictions**, **merge checks** và chính sách review. Quyền truy cập Jira không thể “bù” cho thiếu Write hoặc Merge access trong Bitbucket.

Ví dụ: Lan có quyền sửa và chuyển trạng thái Jira work item `API-142`, nhưng chỉ được Read tại `api-service`. Lan có thể đọc mã nhưng không tự push sửa lỗi vào repo gốc; cần được cấp Write đúng quy trình hoặc cộng tác theo workflow được cho phép.

## 4. Quyền xem công việc trong Jira Cloud

### 4.1. Truy cập Jira site không đồng nghĩa được xem project

Đăng nhập được vào Jira Cloud hoặc có quyền sử dụng sản phẩm không chứng minh bạn được xem mọi Jira project/space. Trong **company-managed project**, quyền **Browse Projects** (giao diện mới có thể gọi **Browse spaces**) thuộc permission scheme quyết định ai có thể tìm và đọc công việc của project, tùy các hạn chế khác.

Ví dụ một nhân viên được mời vào Jira site nhưng chưa thuộc group/role được cấp Browse Projects cho project `API`: nhân viên có thể đăng nhập nhưng không thấy issue `API-142` trong danh sách hoặc qua liên kết trực tiếp.

| Phạm vi Jira | Ý nghĩa |
| --- | --- |
| **Quyền truy cập site/sản phẩm** | Cho phép sử dụng các chức năng Jira trong phạm vi đã được cấp; không tự mở mọi project. |
| **Browse Projects / Browse spaces** | Cho phép xem project và các work item được phép nhìn thấy. |
| **Project/space role và permission scheme** | Xác định người/nhóm được cấp Browse, Edit, Comment, Transition... |
| **Work item security / issue security level** | Tiếp tục giới hạn ai có thể xem **một work item cụ thể** ngay trong project đã được phép truy cập. |
| **View development tools** | Cho xem Development panel và thông tin công cụ phát triển liên kết. |

Jira có nhiều quyền khác như Create work items, Edit work items, Add comments, Transition work items. **Được xem issue không tự cho chỉnh sửa, bình luận hoặc chuyển trạng thái**; mỗi hành động còn phụ thuộc quyền tương ứng.

### 4.2. Work item security hạn chế từng công việc

Trong company-managed project, quản trị viên có thể đặt **work item security scheme** (trước đây là issue security scheme). Một security level như `Security Team Only` có thể chỉ cho nhóm được định danh thấy các issue nhạy cảm.

Ví dụ:

- Minh có **Browse Projects** đối với project `API`.
- Work item `API-142` là nhiệm vụ thông thường, không bị hạn chế thêm → Minh có thể xem.
- Work item `API-199` có security level `Security Team Only` mà Minh không thuộc nhóm được cấp → Minh **không** xem được `API-199`, dù vẫn xem được project `API`.

**Quyền xem project là điều kiện nền; security level có thể tiếp tục thu hẹp quyền xem từng issue.** Không nên hạ mức bảo mật chỉ để “sửa lỗi không thấy issue” nếu dữ liệu cần được giữ kín.

### 4.3. Project/space team-managed

Với **team-managed project/space**, Jira dùng cơ chế mức truy cập và vai trò khác company-managed:

- **Open:** Những người đăng nhập Jira site có quyền thành viên mặc định theo cấu hình loại project.
- **Limited:** Người dùng Jira site có thể xem và bình luận theo quyền Viewer mặc định, không tự chỉnh sửa/tạo công việc.
- **Private:** Chỉ người được thêm vào project/space (và các quản trị viên đủ quyền) có thể xem công việc liên quan.

Các mức này là mô hình của Jira; không thay thế quyền Bitbucket. Trước khi kiểm tra một quyền cụ thể, xác định **project team-managed hay company-managed**, tránh chỉ dẫn sai menu.

## 5. Quyền View development tools: thêm một lớp nữa trong Jira

Trong Jira work item, vùng **Development** có thể hiển thị branch, commit, PR, build, deployment và thông tin tích hợp tương ứng khi Jira admin đã kết nối công cụ phát triển. Để **nhìn thấy vùng Development**, người dùng cần quyền **View development tools** trong Jira project/space, ngoài khả năng xem work item đó.

Luồng kiểm tra theo tài liệu Atlassian:

```text
Bạn có mở được Jira work item?
              |
       +------+------+
       |             |
      Không          Có
       |             |
  Kiểm tra Browse    Có View development tools?
  / issue security          |
                     +------+------+
                     |             |
                    Không          Có
                     |             |
                Không có panel    Jira + Bitbucket có
                Development      kết nối và có dữ liệu?
                                   |
                              +----+----+
                              |         |
                             Không      Có
                              |         |
                         Kiểm tra      Hiện metadata /
                         tích hợp      liên kết dev
                                           |
                                           v
                                     Nhấn mở PR/commit:
                                     Bitbucket kiểm tra
                                     quyền repository riêng
```

**Phân biệt hiển thị metadata với xem nội dung:** Bạn có thể thấy số lượng PR hoặc commit, tên liên kết, trạng thái phát triển trong Jira nhưng **không mở được mã nguồn hoặc chi tiết PR private trên Bitbucket**. Atlassian ghi nhận tình huống bấm liên kết từ Jira dẫn đến **404** do thiếu quyền Bitbucket. Đó là kiểm soát truy cập ở hệ thống đích, không mặc nhiên lỗi liên kết Jira.

Không giả định tất cả thông tin chi tiết trong Development dialog đều hiển thị cho mọi người: Jira còn xét quyền ứng dụng được liên kết đối với từng thông tin.

### 5.1. Issue key giúp liên kết, không tạo quyền

Giả sử repository đã kết nối với Jira:

```text
Jira work item: API-142
Bitbucket branch: feature/API-142-validate-token
Git commit: API-142 Add tests for expired tokens
Pull request title: API-142 Validate access token expiration
```

Issue key `API-142` trong branch/commit/PR có thể giúp Jira nhận thông tin phát triển sau khi đồng bộ. Nhưng từ khóa này không “mở khóa” repository private cho người dùng Jira; nó cũng không cấp Browse Projects cho người dùng chỉ có quyền Bitbucket.

**Smart Commits** còn có thể dùng commit message để thêm comment, log work hoặc chuyển trạng thái Jira. Tính năng đó cần kết nối, ánh xạ danh tính và **quyền Jira tương ứng**; không tự hoạt động chỉ vì người push có Bitbucket Write.

## 6. Ma trận bốn trường hợp quyền truy cập

Giả sử Bitbucket có private repository `nhom-san-pham/api-service` và Jira Cloud có project `API` với work item `API-142` **không bị issue security bổ sung**. Tất cả ví dụ dưới giả định người dùng đã đăng nhập đúng tài khoản và ứng dụng liên kết thành công.

| Người dùng | Bitbucket repo Read? | Jira: Browse project và xem issue? | Xem mã private? | Xem work item? |
| --- | --- | --- | --- | --- |
| **Lan – Developer** | Có | Có | **Có** | **Có** |
| **Minh – Auditor mã** | Có | Không | **Có** | **Không** |
| **Hoa – Product owner** | Không | Có | **Không** | **Có** |
| **Quân – Chưa được cấp** | Không | Không | **Không** | **Không** |

### 6.1. Lan: có quyền cả hai

Lan clone được `api-service` và mở được Jira work item `API-142`. Nếu Lan còn có **View development tools**, Lan có thể xem thông tin liên kết trong Development panel. Lan vẫn **không** được push/merge `main` chỉ nhờ có hai quyền đọc; cần kiểm tra Write, branch restrictions và merge checks riêng.

### 6.2. Minh: xem mã được, Jira issue không xem được

Minh có Bitbucket Read nên có thể xem Source và clone repo private. Nhưng Jira thông báo issue không tồn tại hoặc không có quyền truy cập khi Minh mở `API-142`. Hướng điều tra: project role/permission scheme, Browse Projects và issue security trong **Jira**, không yêu cầu nâng Bitbucket Read thành Admin.

### 6.3. Hoa: xem Jira được, không mở được mã

Hoa xem `API-142` và, nếu được cấp **View development tools**, có thể thấy đường dẫn PR `#36` hoặc commit liên quan. Nhấn liên kết sang Bitbucket private repo có thể trả 404 hoặc màn hình thiếu quyền. Cần kiểm tra **Bitbucket repository permissions**; Jira access không cấp quyền đọc source.

Nếu Hoa chỉ cần theo dõi tiến độ, có thể **không cần** cấp quyền repo Read. Nhóm có thể chia sẻ tóm tắt kết quả phát triển qua Jira mà không mở rộng phạm vi xem mã.

### 6.4. Quân: chưa có quyền cả hai

Quân chưa thể xem Jira work item hoặc repository private. Không thể kết luận tích hợp lỗi chỉ từ việc cả hai liên kết đều không mở. Việc cấp quyền cần dựa trên vai trò công việc thực sự; có thể chỉ cần Jira Browse hoặc chỉ cần repo Read.

### 6.5. Điều kiện bổ sung làm thay đổi kết luận

Ma trận trên chỉ xét **quyền đọc nền tảng**. Các trường hợp sau cần kiểm tra riêng:

1. **Work item có issue security:** Lan/Hoa có Jira Browse vẫn có thể bị chặn xem issue đó.
2. **Không có View development tools:** Lan/Hoa vẫn có thể đọc Jira issue nhưng không có Development panel.
3. **Bitbucket repo public:** Người không có quyền Read riêng vẫn có thể xem nội dung public; không nên áp dụng tư duy của private repo.
4. **API token thiếu scope:** Tài khoản có quyền nhưng script có thể không gọi được endpoint; đó là vấn đề token/scope, không phải quyền Jira.
5. **Project team-managed private:** Cách cấp quyền xem khác company-managed; cần xác minh access level/role.

## 7. Cách kiểm tra quyền theo từng hệ thống

### 7.1. Thành viên tự kiểm tra an toàn

**Kiểm tra Bitbucket:**

1. Xác nhận đúng workspace và repository, ví dụ `nhom-san-pham/api-service`.
2. Mở trang **Source**; với repo private, nếu xem được nội dung, bạn có quyền đọc phù hợp trong phiên đó.
3. Nếu làm việc bằng Git, chạy lệnh **chỉ đọc** từ bản clone khi đã cấu hình xác thực:

```bash
# Chỉ liệt kê remote refs, không push hay sửa repository server:
git ls-remote git@bitbucket.org:nhom-san-pham/api-service.git HEAD
```

4. Nếu bị chặn, ghi lại thông báo lỗi và tài khoản hiện đang đăng nhập. Không thử push lên `main` để “kiểm tra quyền”.

**Kiểm tra Jira:**

1. Đăng nhập đúng Jira site, ví dụ `https://nhom-san-pham.atlassian.net`.
2. Mở trực tiếp Jira work item `API-142` hoặc tìm trong project/space `API`.
3. Nếu thấy issue, kiểm tra vùng **Development** nếu cần xem hoạt động Git.
4. Nếu không thấy Development, hỏi Jira admin về **View development tools** và việc đã kết nối Bitbucket chưa.
5. Nếu issue không mở được, hỏi Jira admin về **Browse Projects/Browse spaces**, project role và security level của issue.

**Không** dùng kết quả đăng nhập một ứng dụng để khẳng định quyền của ứng dụng còn lại. Khi một liên kết không mở, cần xác minh **URL đích** và **danh tính tại hệ thống đích**.

### 7.2. Bitbucket admin kiểm tra repository và project permissions

Tại Bitbucket Cloud:

1. Mở repository → **More actions (…) → Settings**.
2. Vào **Repository permissions** để xem người dùng và group có Read/Write/Admin.
3. Nếu repository thuộc Bitbucket project có quyền kế thừa, mở **Projects → project → More actions (…) → Settings → Project permissions**.
4. Xác nhận group membership của người dùng và quyền hiệu lực trên đúng repository.
5. Nếu chỉ cần xem mã, cấp **Read** theo quy trình phê duyệt, không cấp Write/Admin để khắc phục lỗi 404.

Quyền Bitbucket project áp dụng cho các repository trong project đó; thay đổi cấp project có thể ảnh hưởng nhiều repository. Nên ưu tiên nhóm quyền được quản trị và phạm vi tối thiểu.

### 7.3. Jira admin kiểm tra Browse và issue security

Với **company-managed Jira project**:

1. Mở Jira project/space → **Project settings/Space settings → Permissions**.
2. Tìm quyền **Browse Projects/Browse spaces** và xem user, group hoặc role nào được cấp.
3. Kiểm tra người dùng thuộc đúng group/role hay chưa, và project đang áp dụng permission scheme nào.
4. Nếu một issue riêng không mở được, kiểm tra **Work item security/Issue security level** và những người được phép truy cập mức đó.
5. Nếu cần hiển thị Development panel, kiểm tra thêm **View development tools** trên project/space.

Với **team-managed Jira project**:

1. Mở **Space/Project settings → Access**.
2. Kiểm tra trạng thái **Open / Limited / Private**, vai trò và danh sách thành viên.
3. Nếu project private, thêm đúng người vào vai trò cần thiết khi được ủy quyền.

**Lưu ý:** Permission scheme của company-managed Jira project có thể được **dùng chung bởi nhiều project**. Không sửa sơ đồ quyền trên production chỉ vì một người không mở được issue, vì thay đổi có thể ảnh hưởng các dự án khác.

### 7.4. Jira admin kiểm tra tích hợp phát triển

Khi người dùng **xem được Jira issue** nhưng không thấy dữ liệu phát triển:

- Xác nhận đã cấp **View development tools** trong Jira project.
- Xác nhận Jira site đã kết nối đúng Bitbucket workspace/repository.
- Kiểm tra branch/commit/PR có tham chiếu đúng **issue key** hay không.
- Chờ đồng bộ nếu dữ liệu vừa được push, rồi kiểm tra trạng thái tích hợp.
- Nếu panel có dữ liệu nhưng mở URL Bitbucket bị 404, quay lại **quyền repo private** thay vì tạo lại kết nối ngay.

## 8. Chẩn đoán lỗi: quyền hay tích hợp?

| Hiện tượng | Khả năng cần kiểm tra đầu tiên | Cách xử lý phù hợp |
| --- | --- | --- |
| Xem được Jira issue và link PR, nhấn PR sang Bitbucket bị **404** | **Bitbucket repo private**; chưa có repository access | Nhờ Bitbucket admin xác nhận Read trên repo đích. |
| Clone Git thành công nhưng Jira issue báo “not found/no permission” | **Jira Browse** hoặc issue security; sai Jira site/key | Kiểm tra project/space role và security level, xác nhận đúng issue. |
| Mở Jira issue được nhưng không có **Development panel** | Thiếu **View development tools** hoặc chưa bật tích hợp | Kiểm tra Jira permission trước, sau đó kết nối phát triển. |
| Có Development panel nhưng không có commit/PR mong đợi | Issue key chưa được tham chiếu, repository chưa đồng bộ, kết nối sai site/workspace | Xem tên branch/commit/PR và trạng thái tích hợp. |
| Jira Development có số PR nhưng không mở được một số chi tiết | Quyền của ứng dụng liên kết có thể hạn chế dữ liệu | Xác minh quyền trên Bitbucket với repository cụ thể. |
| Chỉ xem được vài Jira issue trong cùng project | **Work item security level** hoặc thiết lập quyền theo vai trò | Kiểm tra security level của từng issue; không mở rộng Browse bừa bãi. |
| Có Bitbucket Write nhưng không push được `main` | **Branch restrictions** | Dùng feature branch + PR; chỉ sửa restriction khi có yêu cầu được duyệt. |
| Jira issue Done nhưng reviewer không merge được PR | Bitbucket Merge access hoặc merge checks chưa đạt | Kiểm tra branch restrictions, approval và build, không đổi quyền Jira. |
| REST API repo trả **401/403** dù UI Bitbucket xem được | Token/credential/scope không phù hợp | Kiểm tra scope API token và cách xác thực; không tự suy ra Jira thiếu quyền. |
| Truy cập được repo public nhưng Jira issue không xem được | Repo public không cần Read riêng, Jira vẫn có quyền riêng | Kiểm tra Jira Browse và security level. |
| Cùng email Atlassian nhưng chỉ thấy dữ liệu của một ứng dụng | Vai trò/grants sản phẩm khác nhau | Rà soát riêng user/group/permission scheme của từng ứng dụng. |

**Không kết luận nguyên nhân chỉ từ HTTP status.** Với tài nguyên private, ứng dụng có thể trả **404** để không tiết lộ sự tồn tại của đối tượng; cũng có thể là URL sai, slug đổi hoặc issue bị xóa. Hãy kiểm tra URL và quyền qua kênh quản trị được phép.

## 9. Liên kết Jira–Bitbucket có ý nghĩa gì đối với bảo mật?

### 9.1. Tích hợp không phải cơ chế chia sẻ mã tự động

Việc Jira hiển thị PR/commit từ Bitbucket không có nghĩa công ty cho tất cả người dùng Jira đọc mã private. Nên dùng nguyên tắc **least privilege**:

| Vai trò | Quyền Bitbucket thường cần | Quyền Jira thường cần |
| --- | --- | --- |
| Developer làm việc trên mã | Write trên repo liên quan, branch restrictions phù hợp | Browse project, xem issue; Edit/Transition tùy nhiệm vụ |
| Reviewer chỉ rà soát mã | Read trên repo cần review | Chỉ cần Jira Browse nếu phải đọc yêu cầu nghiệp vụ trong issue |
| Product owner theo dõi công việc | Có thể **không cần** repo Read | Browse project/issue phù hợp; View development tools nếu cần xem tiến độ tích hợp |
| QA xác nhận yêu cầu | Read repo khi cần phân tích mã/test, không bắt buộc | Browse issue, các quyền test/transition được ủy quyền |
| Đối tác bên ngoài | Chỉ phạm vi repo được duyệt hoặc không cấp | Chỉ những Jira project/issue được duyệt; issue security khi cần |

Đây là **mô hình tham khảo**, không phải quy định chung. Quyền thực tế phải tuân theo chính sách bảo mật, dữ liệu và trách nhiệm của từng tổ chức.

### 9.2. Tránh rò rỉ thông tin qua commit và PR

Ngay cả khi Jira issue bị giới hạn bởi security level, người có quyền Read trên Bitbucket có thể nhìn thấy **commit messages, branch names, PR titles/descriptions và tệp mã** trong phạm vi repo. Vì vậy:

- Không đặt bí mật, mật khẩu, token, dữ liệu khách hàng hoặc chi tiết nhạy cảm của Jira issue vào commit message/branch name.
- Chỉ dùng issue key và mô tả kỹ thuật ở mức phù hợp; cân nhắc liệu tên ticket có tiết lộ thông tin nội bộ.
- Với repo public, đừng cho rằng Jira issue private khiến thông tin xuất hiện trong source code cũng private.
- Không để Bitbucket Pipelines log, artifact hoặc webhook payload làm lộ dữ liệu không nên chia sẻ.
- Nếu cần tạo bản sao repo/fork hoặc cấp Read cho bên ngoài, đánh giá quyền và chính sách trước.

**Hai chiều bảo vệ là độc lập:** Jira work item security bảo vệ thông tin công việc **trong Jira**; Bitbucket repository permissions bảo vệ mã nguồn **trong Bitbucket**. Cả hai đều cần cấu hình đúng.

### 9.3. API token và tài khoản dịch vụ

Khi tích hợp tự động, token Bitbucket cần scope Git/REST phù hợp và chỉ hoạt động trong quyền mà token được cấp. Token/API credential dùng cho Jira có phạm vi và quyền Jira riêng. Không dùng token Bitbucket làm bằng chứng được đọc Jira work item; không chia sẻ token trong PR, issue hoặc tài liệu. Hãy lưu secrets trong secret manager phù hợp.

## 10. Bài thực hành: kiểm tra chéo quyền và liên kết phát triển

**Bối cảnh:** Một nhóm giả định dùng private repository `nhom-san-pham/api-service` và Jira issue `API-142`. Repository đã tích hợp với Jira, có branch `feature/API-142-validate-token` và PR `#36`.

### Phần A — Lập ma trận quyền trên giấy

Với Lan, Minh, Hoa và Quân theo mục 6, điền:

| Người dùng | Mở Bitbucket Source | Mở Jira API-142 | Thấy Jira Development khi có quyền riêng | Mở chi tiết PR private từ Jira |
| --- | --- | --- | --- | --- |
| Lan: Bitbucket Read + Jira Browse | ... | ... | ... | ... |
| Minh: Chỉ Bitbucket Read | ... | ... | ... | ... |
| Hoa: Chỉ Jira Browse | ... | ... | ... | ... |
| Quân: Không quyền nào | ... | ... | ... | ... |

**Đáp án hướng dẫn:**

- Lan đọc được code và issue; nếu có View development tools thì thấy panel; có thể mở PR private nếu được quyền với repo/PR liên quan.
- Minh đọc được code, không mở được Jira issue; đương nhiên không xem panel của issue không được xem.
- Hoa mở được issue; nếu có View development tools thì có thể thấy panel và liên kết nhưng **không** được mở PR private nếu Bitbucket chưa cấp quyền.
- Quân không xem được cả hai tài nguyên private/restricted.

### Phần B — Kiểm tra quyền với sự cho phép của quản trị viên

1. Chọn repository và Jira project/issue **được phép sử dụng cho thực hành**.
2. Với tài khoản thử nghiệm có Read repo, mở **Bitbucket Source** và ghi nhận kết quả, không push.
3. Với tài khoản thử nghiệm có Jira Browse, mở Jira issue và ghi nhận kết quả.
4. Nếu được cấp View development tools, mở panel, quan sát liên kết branch/PR, thử mở link Bitbucket và ghi nhận xem có bị chặn do repo private không.
5. Nếu được admin mô phỏng thiếu Browse hoặc thiếu Read, ghi lỗi đã che thông tin nhạy cảm và xác định **hệ thống sở hữu quyền cần chỉnh**.
6. Hoàn nguyên mọi quyền tạm thời theo quy trình; không tự thay đổi cấu hình production.

### Phần C — Biên bản xác minh

```text
Jira site / project / work item: [site] / [project] / [key]
Bitbucket workspace / repository: [workspace] / [repo]
Tài khoản thử nghiệm: [danh tính được phép ghi nhận]
Bitbucket Source: đọc được / không đọc được
Jira work item: xem được / không xem được
Jira Development panel: có / không
Liên kết từ Jira sang PR/commit: mở được / 404 / 403 / khác
Quyền Bitbucket đã xác nhận: [Read/Write/None, nguồn group/project]
Quyền Jira đã xác nhận: [Browse, issue security, View development tools]
Chẩn đoán: [thiếu quyền ở hệ thống nào / lỗi tích hợp / chưa rõ]
Đề xuất: [quyền tối thiểu hoặc kiểm tra cụ thể]
```

Biên bản không chứa access token, mật khẩu, private key, mã nguồn nhạy cảm hoặc thông tin cá nhân không cần thiết.

## 11. Câu hỏi tự kiểm tra

1. Có Bitbucket Read trên `api-service` có tự mở được Jira issue `API-142` không? Vì sao?
2. Có quyền xem Jira work item có tự mở được linked commit/PR của repository private không?
3. Quyền **View development tools** khác quyền **Browse Projects** ở điểm nào?
4. Trong Jira company-managed, tại sao có Browse Projects vẫn không thấy một issue có security level giới hạn?
5. Phân biệt company-managed và team-managed project khi kiểm tra quyền xem.
6. Vì sao nhấn từ Development panel sang Bitbucket có thể trả 404 dù Jira hiển thị PR?
7. Nếu reviewer chỉ cần đọc mã và thảo luận PR, vì sao không nên cấp Admin?
8. Nếu developer không push được `main` nhưng vẫn xem mã được, lỗi này thuộc Jira hay Bitbucket? Cần kiểm tra gì?
9. Tại sao issue key trong commit message không phải cơ chế cấp quyền?
10. Nếu Jira issue nhạy cảm nằm trong repo public thông qua branch name/commit message, điều gì cần lưu ý?

## 12. Checklist hoàn thành

- [ ] Tôi phân biệt được quyền Bitbucket repository với quyền Jira project/space và work item.
- [ ] Tôi biết các cấp Read/Write/Admin của Bitbucket không cấp quyền Jira.
- [ ] Tôi biết Jira Browse Projects/Browse spaces, project role và issue security quyết định quyền xem công việc.
- [ ] Tôi hiểu team-managed project có mô hình Open/Limited/Private khác company-managed.
- [ ] Tôi biết **View development tools** là quyền bổ sung để hiển thị Development panel.
- [ ] Tôi hiểu thấy PR/commit liên kết trong Jira không tự cấp quyền đọc Bitbucket private.
- [ ] Tôi dùng được ma trận bốn trường hợp để chẩn đoán quyền của người dùng.
- [ ] Tôi biết kiểm tra Repository permissions, Bitbucket Project permissions và Jira Project permissions ở đúng hệ thống.
- [ ] Tôi biết phân biệt lỗi quyền, token/scope, branch restriction và lỗi tích hợp.
- [ ] Tôi đề xuất quyền tối thiểu, giữ private repository và issue security phù hợp.
- [ ] Tôi không đưa dữ liệu nhạy cảm vào Git, PR, Jira issue hoặc biên bản hỗ trợ.

Kết hợp Jira và Bitbucket mang lại khả năng truy vết công việc đến branch, commit, PR và Pipelines, nhưng **tích hợp không phải trao đổi quyền truy cập giữa hai hệ thống**. Việc kiểm tra riêng **quyền đọc mã trong Bitbucket**, **quyền xem công việc trong Jira**, **View development tools** và **bảo mật từng issue** giúp nhóm cộng tác hiệu quả mà không cấp quyền quá mức.

## Tài liệu tham khảo chính thức

- [Grant repository access to users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Configure project permissions for users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [View development information for a work item — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/view-development-information-for-an-issue/)
- [Why can I not see the Bitbucket repository while I can see commit and pull request information in Jira? — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/why-can-i-not-see-the-bitbucket-repository-while-i-can-see-commit-and-pull-request-information-in-jira/)
- [Space access and configuration permissions — Atlassian Support](https://support.atlassian.com/jira-cloud-administration/docs/permissions-for-company-managed-projects/)
- [What are work item security schemes? — Atlassian Support](https://support.atlassian.com/jira-cloud-administration/docs/what-are-work-item-security-schemes/)
- [Team-managed space permissions — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/next-gen-permissions/)
- [Reference work items in your development spaces — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/)
- [Users with Jira access can't view any projects or work items — Atlassian Support](https://support.atlassian.com/jira/kb/new-users-in-the-developers-group-do-not-have-access-to-any-projects-in-jira/)
