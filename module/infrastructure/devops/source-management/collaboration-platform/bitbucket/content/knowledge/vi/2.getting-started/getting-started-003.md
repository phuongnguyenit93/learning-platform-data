# Tham gia workspace và kiểm tra quyền truy cập ban đầu

## 1. Mục tiêu bài học

Bitbucket là nền tảng cộng tác phát triển dựa trên Git. Nhóm làm việc trong **workspace**, quản lý mã nguồn ở **repository**, tổ chức phân quyền và phối hợp qua branch, pull request (PR), code review. Những chủ đề như merge checks, Bitbucket Pipelines, webhook, runner và bảo mật sẽ có ý nghĩa thực tế khi mỗi thành viên đã vào đúng workspace và được cấp đúng quyền.

Trong bài **Bắt đầu** này, bạn sẽ thực hiện các thao tác nền tảng trên **Bitbucket Cloud**:

- Nhận biết workspace, project, repository và tài khoản Atlassian của mình.
- Tiếp nhận lời mời tham gia workspace đúng tổ chức và đúng tài khoản.
- Kiểm tra quyền truy cập repository theo nguyên tắc cấp quyền tối thiểu.
- Xác nhận có thể xem mã nguồn, kiểm tra kết nối Git ở chế độ chỉ đọc và phân biệt lỗi quyền với lỗi xác thực.
- Biết thông tin cần gửi cho quản trị viên khi thiếu quyền.

> **Phạm vi:** Hướng dẫn áp dụng cho Bitbucket Cloud tại `https://bitbucket.org`. Giao diện, tên mục và chính sách có thể thay đổi theo tổ chức hoặc phiên bản. Bitbucket Data Center tự quản trị có quy trình khác; hãy đối chiếu tài liệu nội bộ nếu nhóm sử dụng Data Center.

## 2. Hiểu đúng phạm vi quyền truy cập

Một cấu trúc thông dụng của Bitbucket Cloud:

```text
Atlassian account (tài khoản đăng nhập cá nhân)
└── Workspace: nhom-san-pham
    ├── Nhóm người dùng: Developers, Reviewers, Administrators...
    ├── Project: BACKEND
    │   ├── Repository: api-service
    │   └── Repository: auth-service
    └── Project: FRONTEND
        └── Repository: web-client
```

| Thành phần | Ý nghĩa | Điều cần kiểm tra |
| --- | --- | --- |
| **Atlassian account** | Danh tính dùng để đăng nhập Bitbucket Cloud. | Email/tài khoản có đúng tài khoản nhận lời mời không? |
| **Workspace** | Không gian cộng tác, chứa thành viên, project, repository và thiết lập chung. | Tên và `workspace ID` có đúng nhóm được mời không? |
| **Project** | Nhóm các repository liên quan; có thể có quyền ở cấp project. | Bạn có nhìn thấy project cần làm việc không? |
| **Repository** | Kho Git chứa mã nguồn, lịch sử commit, branch và PR. | Bạn cần quyền gì với repository cụ thể? |
| **User group** | Nhóm người dùng được cấp quyền theo vai trò, thuận tiện quản trị. | Bạn đã được thêm vào nhóm phù hợp và nhóm đó có quyền với repo hiện hữu chưa? |

Địa chỉ minh họa:

- Workspace: `https://bitbucket.org/nhom-san-pham/`
- Repository: `https://bitbucket.org/nhom-san-pham/api-service`
- Địa chỉ clone SSH: `git@bitbucket.org:nhom-san-pham/api-service.git`

**Tham gia workspace không đồng nghĩa có quyền với mọi repository.** Quản trị viên có thể thêm thành viên vào nhóm mặc định, nhưng quyền của nhóm trên từng repository hoặc project mới quyết định khả năng đọc/ghi. Repository **public** còn có thể đọc được dù chưa được cấp quyền; vì vậy dùng repo **private** được giao để xác minh quyền thực tế.

## 3. Chuẩn bị trước khi nhận lời mời

Trước khi bắt đầu, cần có:

1. **Đúng danh tính:** Email công việc dùng để nhận lời mời, tài khoản Atlassian tương ứng và phương thức đăng nhập được tổ chức cho phép (mật khẩu/SSO).
2. **Đúng đích:** Tên workspace, workspace ID, tên project, repository cần sử dụng và vai trò dự kiến (ví dụ `Read` cho người quan sát; `Write` cho lập trình viên).
3. **Đầu mối hỗ trợ:** Người gửi lời mời, quản trị viên workspace hoặc chủ repository để xác nhận nếu quyền chưa đủ.
4. **Thiết bị phù hợp:** Trình duyệt để kiểm tra quyền giao diện; nếu sẽ làm việc với Git, chuẩn bị Git và phương thức xác thực SSH hoặc HTTPS theo quy định nhóm.

Chỉ mở lời mời từ tổ chức đáng tin cậy. Đối chiếu người gửi, tên workspace và tên miền đích; khi nghi ngờ, xác nhận qua kênh công việc đã biết trước khi nhấn liên kết. Không chuyển tiếp mã xác thực, đường dẫn đăng nhập cá nhân hoặc API token cho người khác.

## 4. Tham gia workspace

### Bước 1 — Nhận và kiểm tra lời mời

Quản trị viên thường mời thành viên qua email từ chức năng quản lý thành viên của workspace, hoặc cấp quyền ở cấp project/repository. Kiểm tra rằng địa chỉ được mời và tên workspace trùng với thông tin nhóm cung cấp.

Nếu chưa nhận được lời mời, kiểm tra thư rác và xác minh với quản trị viên xem họ đã dùng đúng email hay chưa. Đừng tự tạo một workspace có tên gần giống để thay thế.

### Bước 2 — Đăng nhập bằng tài khoản được mời

Mở lời mời theo quy trình Atlassian, đăng nhập hoặc tạo tài khoản Atlassian khi được yêu cầu, hoàn tất xác minh email, SSO hoặc xác thực hai bước theo chính sách tổ chức. Nếu trình duyệt đang đăng nhập tài khoản cá nhân khác, hãy chuyển sang tài khoản công việc trước khi tiếp nhận lời mời.

Khi lời mời đã được chấp nhận, kiểm tra xem workspace có xuất hiện trong danh sách workspace của tài khoản. Đôi khi phải làm mới trang hoặc đăng nhập lại sau khi tài khoản/phiên SSO được cập nhật.

### Bước 3 — Chọn đúng workspace

Từ ảnh đại diện tài khoản, chọn workspace trong danh sách gần đây hoặc mở **All workspaces** để xem các workspace bạn là thành viên. Mở đúng workspace và đối chiếu **workspace ID** trên URL với thông tin được cấp.

Ví dụ bạn được mời đến `nhom-san-pham` nhưng đang ở `demo-ca-nhan`: việc không thấy repository `api-service` trong `demo-ca-nhan` chưa chứng minh rằng bạn thiếu quyền. Hãy chuyển đúng workspace trước khi điều tra.

### Bước 4 — Tìm project và repository được giao

Đi tới **Projects** hoặc **Repositories**, tìm project và tên repository, rồi mở trang **Source** để xác nhận có thể đọc nội dung. Với repo vừa tạo và còn trống, giao diện có thể chỉ hiển thị chỉ dẫn khởi tạo Git; đây không nhất thiết là lỗi quyền.

Nếu đã ở đúng workspace nhưng không tìm thấy repo **private**, lưu lại workspace ID và repo slug để nhờ quản trị viên kiểm tra quyền. Thành viên thông thường có thể không nhìn thấy màn hình quản trị nhóm hoặc mục **Repository settings**; điều đó không tự chứng minh họ không có quyền đọc mã nguồn.

## 5. Phân biệt quyền workspace và quyền repository

Trên Bitbucket Cloud, quyền có thể được cấp trực tiếp cho tài khoản hoặc thông qua nhóm ở cấp repository, project hoặc workspace. Các màn hình quản lý sau thường chỉ dành cho người có quyền quản trị:

- **Workspace settings → User groups:** Quản lý nhóm thành viên, quyền workspace và quyền mặc định cho repository.
- **Project settings → Project permissions:** Quản lý quyền thành viên/nhóm trên project.
- **Repository settings → User and group access** (hoặc mục quyền tương đương): Xem và điều chỉnh quyền trực tiếp hoặc theo nhóm tại repository.
- **User directory / View access:** Hỗ trợ quản trị viên kiểm tra danh tính, nhóm và quyền trực tiếp; quyền thừa hưởng từ nhóm có thể cần kiểm tra riêng tại trang nhóm/repository.

Những đường dẫn này có thể khác theo giao diện Atlassian Administration và cấu hình workspace. Khi bạn không thấy các mục quản trị, nhờ admin đối chiếu thay vì suy đoán.

### Các mức quyền repository thường gặp

| Quyền | Khả năng chính | Giới hạn cần nhớ |
| --- | --- | --- |
| **None / Chưa được cấp** | Không có quyền truy cập repository private tương ứng. | Được mời vào workspace vẫn có thể ở mức này. |
| **Read** | Xem và clone mã nguồn, đọc lịch sử. | Không thể push thay đổi trực tiếp vào repo. |
| **Write** | Có quyền đóng góp/push vào repo theo chính sách. | Branch restrictions có thể chặn push vào `main`; quyền Write không mặc nhiên cho phép merge mọi PR. |
| **Admin** | Quản lý thiết lập repository và quyền truy cập repo. | Là quyền nhạy cảm, chỉ cấp khi công việc thực sự yêu cầu. |

**Workspace admin** là quyền quản trị ở phạm vi workspace, khác với quyền đóng góp mã nguồn thông thường. Một số nhóm có thể cho thành viên tạo repository nhưng không cho sửa thiết lập workspace. Đừng suy quyền từ tên nhóm `Developers` hay `Administrators`; hãy kiểm tra quyền thực tế được gán cho repo cụ thể.

Ví dụ: Minh là thành viên nhóm `Developers`. Nhóm có quyền `Read` trên `auth-service` và `Write` trên `api-service`. Minh có thể clone cả hai repo, nhưng chỉ có thể push lên những branch được phép ở `api-service`. Một merge check yêu cầu review vẫn có thể ngăn Minh tự merge PR dù Minh có quyền Write.

## 6. Kiểm tra quyền bằng giao diện trước, Git sau

Nên kiểm tra theo thứ tự từ ít tác động đến nhiều tác động. Không tạo branch, commit, PR hoặc thay đổi cấu hình chỉ để thử quyền khi chưa được nhóm đồng ý.

### 6.1. Kiểm tra truy cập qua trình duyệt

1. Xác nhận đang đăng nhập đúng tài khoản Atlassian.
2. Chọn workspace chính xác và đối chiếu workspace ID.
3. Mở **repository private** được giao bằng đường dẫn chính thức.
4. Kiểm tra có xem được **Source**, **Commits**, **Branches** hoặc các mục liên quan đến repository hay không.
5. Ghi lại mức quyền mong muốn từ người phụ trách (`Read`, `Write` hoặc `Admin`). Nếu không có quyền xem thiết lập, yêu cầu admin xác nhận quyền được gán qua nhóm/dự án/repository.

Đọc được mã nguồn trên trình duyệt xác nhận **quyền xem** tại thời điểm kiểm tra, nhưng không chứng minh được quyền push qua Git. Với repo public, khả năng xem/clone còn không chứng minh đã tham gia workspace.

### 6.2. Kiểm tra xác thực Git ở chế độ chỉ đọc

Git có hai cách phổ biến để kết nối Bitbucket Cloud:

- **SSH:** Dùng khóa SSH công khai đã gắn với đúng tài khoản Bitbucket, khóa bí mật giữ trên thiết bị cá nhân.
- **HTTPS:** Dùng cơ chế đăng nhập do nhóm quy định, chẳng hạn Git Credential Manager hoặc API token có phạm vi quyền phù hợp. **Không dùng mật khẩu tài khoản Atlassian làm mật khẩu Git**, không chèn token vào URL hoặc lưu token trong lệnh dùng chung.

Bitbucket Cloud đã thay thế **app password** bằng **API token**; app password hiện hữu đã bị vô hiệu hóa từ **09/06/2026**. Hãy sử dụng phương thức hiện hành theo hướng dẫn của tổ chức.

Với SSH, sau khi cấu hình khóa công khai, bạn có thể kiểm tra việc nhận diện tài khoản:

```bash
ssh -T git@bitbucket.org
```

Thông báo kết nối/xác thực SSH có thể cho biết khóa đang hoạt động, nhưng **không khẳng định bạn có quyền đọc hay ghi một repository cụ thể**. Lệnh SSH kiểm tra kết nối có thể kết thúc khác cách bạn mong đợi vì Bitbucket không cung cấp shell tương tác.

Tiếp theo, sử dụng URL clone SSH lấy từ chính trang repository. Ví dụ với repository private `api-service`:

```bash
# Lệnh chỉ đọc; không tạo commit, branch hay thay đổi từ xa.
git ls-remote git@bitbucket.org:nhom-san-pham/api-service.git HEAD
```

Nếu có một tham chiếu `HEAD` được trả về và lệnh thành công, việc xác thực Git và đọc tham chiếu từ repo đó đã hoạt động. Repository trống có thể chưa có `HEAD` nên không có dòng tham chiếu; phải xét thêm mã thoát và trạng thái repo trong giao diện. Khi lệnh báo lỗi, đọc kỹ thông báo: nguyên nhân có thể là URL sai, thiếu khóa SSH, dùng nhầm tài khoản hoặc thiếu quyền repo.

Nếu nhóm dùng HTTPS, lấy **Clone → HTTPS** từ trang repository và sử dụng trình quản lý thông tin xác thực đã được phê duyệt. Không yêu cầu đồng đội gửi token/mật khẩu để bạn thử trên máy mình.

### 6.3. Xác nhận quyền Write mà không sửa repository

Đối với người được phân vai trò phát triển, nhờ quản trị viên hoặc người quản lý repository xác nhận quyền **Write** (trực tiếp hoặc qua group/project) và quy định branch. Kiểm tra các **branch restrictions** và quy tắc PR của nhóm.

Khi có yêu cầu thực hành được phê duyệt, hãy tạo branch tính năng theo quy ước nhóm và đóng góp bằng PR. Không push thử vào `main`, không chỉnh quyền và không tạo pipeline/webhook chỉ để kiểm tra quyền ban đầu. Quyền đẩy mã và quyền **merge** là hai kiểm tra riêng: merge checks có thể yêu cầu phê duyệt review hoặc build đạt kết quả trước khi merge.

## 7. Xử lý tình huống thiếu quyền

| Triệu chứng | Khả năng cần kiểm tra | Hướng xử lý an toàn |
| --- | --- | --- |
| Không thấy workspace sau khi nhận lời mời | Đăng nhập sai Atlassian account; lời mời chưa được chấp nhận; quy trình SSO chưa hoàn tất. | Xác nhận email được mời, hoàn tất đăng nhập/SSO, nhờ admin kiểm tra trạng thái lời mời. |
| Thấy workspace nhưng không thấy repo private | Chưa có quyền ở project/repo; nhóm mặc định không được cấp repo cũ; sai repo slug. | Kiểm tra URL repo từ chủ repo; nhờ admin kiểm tra group, project permission và repository access. |
| Xem Source được nhưng `git ls-remote` bị `Permission denied (publickey)` | SSH key chưa được thêm, key agent chưa tải khóa, hoặc SSH đang dùng danh tính khác. | Kiểm tra cấu hình SSH cá nhân, key gắn đúng Bitbucket account; không gửi private key cho người khác. |
| `Repository not found` hoặc lỗi 403 khi truy cập repo private | Đường dẫn sai; repo đã đổi tên; tài khoản Git/web không có quyền tương ứng. | Đối chiếu workspace ID/repo slug và hỏi admin xác nhận quyền; không coi một thông báo lỗi là bằng chứng duy nhất. |
| Clone được nhưng push bị từ chối | Chỉ có Read, quy tắc branch, chính sách repo hoặc phương thức xác thực không đủ quyền. | Kiểm tra quyền Write và nhánh đích; dùng branch feature được cho phép thay vì đẩy vào nhánh bảo vệ. |
| Có quyền Write nhưng không merge được PR | Merge checks, yêu cầu reviewer, build/Pipelines hoặc hạn chế nhánh. | Xem trạng thái PR và các điều kiện merge; hoàn tất review và kiểm tra CI theo quy trình nhóm. |
| Không thấy phần Pipelines, runner, webhook hoặc cài đặt repo | Vai trò không có quyền cấu hình tương ứng hoặc tính năng chưa bật. | Hỏi owner/admin về vai trò cần thiết; không xin quyền Admin chỉ để xem mã nguồn. |

Một số chính sách tổ chức (xác thực hai bước, SSO, giới hạn domain mời, trạng thái gói dịch vụ) cũng có thể ảnh hưởng đến việc truy cập. Nếu quyền có vẻ đúng mà thao tác vẫn bị chặn, báo quản trị viên kèm lỗi đã loại bỏ thông tin bí mật.

### Mẫu yêu cầu cấp quyền rõ ràng

```text
Chào anh/chị,
Em đã đăng nhập Bitbucket bằng tài khoản công việc và thấy workspace:
- Workspace ID: nhom-san-pham
- Project: BACKEND
- Repository private: api-service
- Quyền cần cho công việc: Write trên các branch feature/* (theo quy định nhóm)
- Hiện trạng: xem Source được, nhưng không thể push branch tính năng.
- Bằng chứng: thông báo lỗi đã che thông tin nhạy cảm, thời điểm và lệnh đã chạy.
Nhờ anh/chị kiểm tra quyền nhóm/project/repository và branch restrictions giúp em.
```

Không gửi mật khẩu, mã 2FA, private SSH key hoặc API token trong yêu cầu hỗ trợ. Nếu đính kèm log, che email cá nhân khi không cần, URL chứa credential, token và thông tin nội bộ nhạy cảm.

## 8. Tình huống thực hành

**Bối cảnh:** Nhóm `nhom-san-pham` quản lý `api-service` và `auth-service`. Lan vừa vào nhóm backend, cần đọc cả hai repo và đóng góp lên branch `feature/*` của `api-service`. Quản trị viên mời Lan qua email công việc.

**Cách thực hiện:**

1. Lan kiểm tra nguồn gốc lời mời, đăng nhập đúng tài khoản Atlassian và tham gia workspace `nhom-san-pham`.
2. Lan mở `api-service`, đọc `Source` và kiểm tra được URL Git từ mục `Clone`.
3. Lan chạy `git ls-remote` với URL SSH của `api-service` để xác nhận truy cập Git chỉ đọc.
4. Lan kiểm tra `auth-service`: đọc được mã nguồn nhưng không giả định có quyền Write.
5. Lan hỏi quản trị viên xác nhận `Write` trên `api-service` và quy tắc branch `feature/*`; nếu chưa được cấp, Lan gửi mẫu yêu cầu nêu rõ mục đích.
6. Sau khi xác nhận quyền và quy trình nhóm, Lan mới tạo branch tính năng, mở PR và tham gia code review. Mọi merge phải tuân thủ merge checks và kết quả Pipelines tương ứng.

**Kết quả mong đợi:** Lan có bằng chứng đã vào đúng workspace, xác định được repository cần làm, phân biệt được quyền đọc/ghi, biết phương thức Git phù hợp và không phát sinh thay đổi ngoài phạm vi được giao.

### Tự kiểm tra

1. Bạn đã nhìn thấy workspace trong danh sách nhưng repo private vẫn ẩn. Vì sao lời mời workspace chưa đủ để kết luận rằng bạn có quyền repo?
2. Tại sao clone một repository public thành công không chứng minh quyền thành viên?
3. Khác biệt giữa tài khoản Atlassian đăng nhập trình duyệt và xác thực SSH/HTTPS của Git là gì?
4. Nếu có Write nhưng không thể push vào `main` hoặc merge PR, bạn nên kiểm tra điều gì trước?
5. Bạn cần cung cấp những thông tin nào để quản trị viên cấp đúng quyền mà không lộ bí mật?

## 9. Checklist hoàn thành

- [ ] Tôi biết workspace ID, project và repository private được giao.
- [ ] Tôi đã nhận lời mời và đăng nhập đúng tài khoản Atlassian của tổ chức.
- [ ] Tôi đã đối chiếu workspace trong danh sách và URL chính thức.
- [ ] Tôi đã kiểm tra xem được repository private cần làm việc.
- [ ] Nếu sử dụng Git, tôi đã xác minh kết nối chỉ đọc bằng URL clone chính thức.
- [ ] Tôi đã xác nhận quyền Read/Write/Admin thực tế và các giới hạn branch/PR với người phụ trách.
- [ ] Tôi đã bật/tuân thủ xác thực hai bước, SSO và cách lưu credential theo chính sách nhóm.
- [ ] Nếu thiếu quyền, tôi biết báo đúng người, đúng repository, đúng loại quyền và kèm lỗi đã che thông tin bí mật.

Khi các mục phù hợp với vai trò của bạn đã đạt, bạn có thể tiếp tục học workflow Git, branch, pull request và code review trong Bitbucket. Quyền ban đầu được thiết lập đúng cũng là nền tảng để áp dụng merge checks, Pipelines, webhook, runner và chính sách bảo mật một cách nhất quán.

## Tài liệu tham khảo chính thức

- [Join or create a workspace — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/)
- [Grant access to a workspace — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/)
- [Organize workspace members into groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/)
- [Grant repository access to users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Configure SSH and two-step verification — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/)
- [API tokens — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens)
- [Revoke an App password (thời điểm ngừng hỗ trợ) — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/)
