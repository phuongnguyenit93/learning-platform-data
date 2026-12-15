# Kiểm thử quyền hiệu lực bằng các vai trò mẫu

## 1. Mục tiêu và tình huống học tập

Bitbucket Cloud cho phép quản lý quyền truy cập ở nhiều nơi: thành viên và nhóm của **workspace**, quyền cấp **project**, quyền trực tiếp ở **repository**, cùng các **branch restrictions** và **merge checks** điều khiển cách đưa thay đổi vào nhánh quan trọng. Một thành viên có thể đồng thời thuộc nhiều nhóm và được cấp quyền trực tiếp. Vì vậy, chỉ nhìn vào một dòng `Read` hoặc `Write` trong màn hình quản trị chưa đủ để kết luận người đó thực sự làm được gì.

**Quyền hiệu lực (effective permissions)** là tập thao tác một danh tính **thực sự được phép thực hiện trên một tài nguyên cụ thể, trong một bối cảnh cụ thể**, sau khi xét những nguồn cấp quyền và các điều kiện bổ sung. Ví dụ, một developer có quyền `Write` trên repository có thể đẩy branch tính năng nhưng vẫn bị chặn khi push trực tiếp vào `main` do branch restrictions.

Bài thuộc chương **Phân quyền** của module cộng tác phát triển trên Bitbucket, kết nối quyền repository với Git, pull request (PR), code review, merge checks và tác vụ tự động sử dụng Pipelines/runner.

Sau bài học, bạn có thể:

1. Phân biệt quyền **Read, Write, Admin** ở repository và **Read, Write, Create, Admin** ở project.
2. Tìm các con đường cấp quyền: trực tiếp cho user, qua group, quyền kế thừa từ project và nhóm được gán khi tạo repository.
3. Lập **ma trận kỳ vọng** cho các vai trò mẫu: người ngoài, người đọc mã, developer, người tạo repo, maintainer và admin.
4. Kiểm thử thực tế quyền xem/clone, push branch, quản lý repo và merge PR mà không gây hại cho kho mã đang dùng.
5. Phân biệt lỗi quyền với lỗi xác thực, sai URL, giới hạn plan và chính sách theo nhánh.
6. Thu thập bằng chứng, so sánh **Expected** với **Actual**, khắc phục quyền quá rộng hoặc quá hẹp và kiểm thử lại.

> **Phạm vi:** Hướng dẫn dùng **Bitbucket Cloud** tại https://bitbucket.org và repository **private** trong một môi trường thử nghiệm được cấp phép. Tên menu có thể thay đổi theo giao diện. Không tạo tài khoản giả danh, mượn thông tin đăng nhập, thử quyền trên repository của người khác hoặc cố vượt branch restrictions.

## 2. Mô hình kiểm tra: quyền truy cập và quyền thực thi khác nhau

### 2.1. Ba tầng cần quan sát

~~~mermaid
flowchart TD
    U["Danh tính: Atlassian account hoặc identity tự động"] --> G["User groups và quyền trực tiếp"]
    G --> W["Workspace: thành viên, nhóm và quyền quản trị"]
    W --> P["Project permissions: Read / Write / Create / Admin"]
    P --> R["Repository permissions: Read / Write / Admin"]
    R --> B["Branch restrictions: ai được push/merge nhánh"]
    B --> C["Merge checks: approvals, tasks, builds ..."]
    C --> O["Thao tác thực tế: xem mã, clone, push, PR, merge, quản trị"]
~~~

Sơ đồ là **checklist các lớp cần xét**, không phải một thuật toán cộng/trừ quyền duy nhất của Bitbucket. Quyền có thể được cấp từ nhiều nguồn cùng lúc; các điều kiện theo nhánh và theo gói dịch vụ có quy tắc áp dụng riêng. Cần dùng **tài khoản thật của vai trò đang kiểm thử** để xác minh kết quả.

### 2.2. Quyền repository

| Mức quyền | Việc cốt lõi | Không tự suy ra |
| --- | --- | --- |
| **Không có quyền** đối với repo private | Không được xem hoặc clone nội dung riêng tư nếu cũng không có nguồn cấp quyền khác. | Không có nghĩa tài khoản không thể xem tên workspace/project công khai. |
| **Read** | Xem mã, clone/fetch repository và đọc lịch sử Git. | Không có quyền push; không tự trở thành admin. |
| **Write** | Bao gồm khả năng đọc và đóng góp bằng push vào nhánh **được cho phép**. | Không đảm bảo push được mọi nhánh hoặc merge mọi PR; không đồng nghĩa quản trị repository. |
| **Admin** | Quản lý cài đặt và quyền repository, các thao tác quản trị phù hợp. | Không đồng nghĩa tự sửa được **project permissions** được kế thừa, hoặc bỏ qua mọi chính sách tổ chức. |

Nguồn: [Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/).

### 2.3. Quyền project

| Mức | Quyền cốt lõi áp dụng cho các repo trong project |
| --- | --- |
| **Read** | Đọc repository trong project. |
| **Write** | Đọc và ghi nội dung repository trong project, tùy branch restrictions. |
| **Create** | Bao gồm `Write` và có thể tạo repository trong project. |
| **Admin** | Quản trị project và các repository của project, bao gồm khả năng cấu hình quyền phù hợp. |

Đây là **thứ bậc quyền project** theo Atlassian: `Admin → Create → Write → Read`. Cấp quyền ở project có hiệu lực đối với **các repository hiện có và các repository được thêm vào project về sau**. Repository admin có thể nhìn thấy quyền kế thừa từ project nhưng không thể sửa chúng chỉ ở trang quản trị repo.

Nguồn: [Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/).

### 2.4. Vì sao phải đo quyền hiệu lực?

Xét một thành viên trong nhóm `developers` được cấp `Write` ở project `APP`. Ở trang repository `web-api`, admin lại thấy người đó có `Read` trực tiếp. Việc chỉnh dòng `Read` trên repo **không nhất thiết thu hẹp được quyền đã cấp ở project**. Cần rà soát cả hai nguồn, kiểm tra trực tiếp bằng danh tính đó và thay đổi quyền ở **đúng nơi cấp** nếu có sai lệch.

Tương tự, người dùng bị xóa khỏi một group vẫn có thể truy cập repo nhờ **quyền trực tiếp** hoặc một group khác. Một kết quả truy cập thành công chỉ nói rằng **có ít nhất một con đường cho phép thao tác đó**; nó chưa cho biết con đường nào cần điều chỉnh.

## 3. Thiết kế môi trường kiểm thử an toàn

Để có kết quả có thể lặp lại, tạo **workspace/project/repository thử nghiệm mà nhóm được phép quản lý**, tách khỏi production. Ví dụ xuyên suốt:

| Thành phần | Giá trị ví dụ |
| --- | --- |
| Workspace | `training-ws` |
| Project | `AUTH-LAB` |
| Repository private | `permissions-lab` |
| URL SSH | `git@bitbucket.org:training-ws/permissions-lab.git` |
| Nhánh mặc định | `main` (xác nhận thực tế) |
| Nhánh feature kiểm thử | `qa/permission-check-01` |
| Nhánh bảo vệ dùng cho thử nghiệm | `qa/protected` |

Repository nên có ít nhất một commit trong `main`, một file tài liệu nhỏ và **không chứa mã hoặc secret thực**. Nếu thử merge checks/build, chỉ cấu hình pipeline đơn giản trên repo lab. Người có thẩm quyền chuẩn bị và thay đổi quyền; người kiểm thử theo từng vai trò chỉ thực hiện hành vi được giao.

### 3.1. Danh tính mẫu

| Mã vai trò | Tên giả định | Quyền cấu hình cho bài thực hành | Mục tiêu xác minh |
| --- | --- | --- | --- |
| **V0 – Outsider** | Lan | Không thuộc nhóm/quyền trực tiếp có quyền xem repo private. | Không đọc được mã riêng tư. |
| **V1 – Reader** | Bình | `Read` ở repository hoặc project. | Xem/clone được, push bị từ chối. |
| **V2 – Developer** | Chi | `Write` ở repo hoặc project. | Push branch thường được, nhánh bảo vệ theo chính sách. |
| **V3 – Creator** | Dũng | `Create` tại project. | Tạo repo trong project và ghi được repo thuộc project. |
| **V4 – Repo admin** | Hà | `Admin` trực tiếp trên repository lab. | Quản lý cấu hình repo, không tự sửa quyền kế thừa từ project. |
| **V5 – Project admin** | Khánh | `Admin` ở project lab. | Quản lý project permissions và repo trong project. |
| **V6 – Release reviewer** | Minh | `Write` ở repo và được cho phép merge nhánh được bảo vệ theo rule lab. | Thử điều kiện merge PR vào nhánh bảo vệ. |

**Không cần tạo bảy tài khoản mới** nếu tổ chức không cho phép. Có thể dùng các tài khoản thử nghiệm hợp lệ đã được cấp, hoặc mời người giữ vai trò đó tự chạy một tập phép thử rồi gửi kết quả đã loại bỏ dữ liệu nhạy cảm. Không dùng tài khoản người khác hoặc chia sẻ mật khẩu. Nếu không đủ vai trò để thao tác thật, ghi `NOT RUN` cho phép thử còn thiếu, không biến dự đoán thành kết quả đo.

### 3.2. Điều kiện giúp phép thử đáng tin cậy

- Repository phải **Private**; nếu là Public, người không có quyền cũng có thể đọc mã và phép thử từ chối đọc sẽ vô nghĩa.
- Ghi lại group membership, quyền project, quyền repo và branch restrictions **trước** khi thử.
- Mỗi người đăng nhập bằng **đúng Atlassian account**, sử dụng hồ sơ trình duyệt/phiên riêng để tránh session còn sót.
- Với Git SSH, mỗi vai trò sử dụng **personal SSH key của chính tài khoản** đã đăng ký; không dùng repository access key chung để kiểm thử quyền của người.
- Với Git HTTPS, kiểm tra credential manager có đang tự chọn một tài khoản khác hay không. Không in API token, password, SSH private key trong log.
- Đọc tên nhánh mặc định thực tế; mọi lệnh dùng `main` trong bài chỉ là minh họa.
- Mọi thao tác **ghi** chỉ được phép trong repo/branch lab; nếu thử thành công ngoài kỳ vọng, dừng, ghi nhận và nhờ admin khôi phục trạng thái thử nghiệm.

## 4. Lập ma trận kỳ vọng trước khi đăng nhập thử

Ma trận sau là **tiêu chí mong đợi đối với cấu hình vai trò ở phần 3**, chưa phải bằng chứng hệ thống đã hoạt động đúng. Cột merge chỉ có ý nghĩa khi nhánh lab có quy tắc được cấu hình riêng.

| Vai trò | Xem/clone repo private | Push feature branch | Push nhánh bảo vệ | Sửa Repository settings | Quản lý Project permissions |
| --- | --- | --- | --- | --- | --- |
| V0 – Outsider | **Không** | Không | Không | Không | Không |
| V1 – Reader | **Có** | **Không** | Không | Không | Không |
| V2 – Developer | **Có** | **Có** | **Theo branch rule** | Không | Không |
| V3 – Creator | **Có** | **Có** | **Theo branch rule** | Không mặc định trên repo do người khác tạo | Không |
| V4 – Repo admin | **Có** | **Có**, xét các rule có hiệu lực | Theo branch rule và cơ chế áp dụng | **Có** | **Không**, trừ khi có quyền khác |
| V5 – Project admin | **Có** | **Có**, xét các rule có hiệu lực | Theo branch rule và cơ chế áp dụng | **Có** | **Có** |
| V6 – Release reviewer | **Có** | **Có** | Theo branch rule | Không | Không |

**Hai cột chưa có trong bảng là PR và merge checks:** Quyền xem/đề xuất PR, quyền được merge và việc PR có đạt điều kiện merge hay không phải được kiểm tra thêm ở phần 8. **`Write` không tự đồng nghĩa `merge main`.**

Các ô ghi **theo branch rule** không được tự quy thành Có hoặc Không. Mỗi rule có thể áp dụng theo tên nhánh, mẫu tên, user/group và điều kiện merge. Kết quả cuối cùng phải lấy từ Bitbucket theo cấu hình thực tế.

## 5. Chuẩn bị cấu hình quyền và ghi nhận nguồn cấp

### 5.1. Kiểm tra thành viên và group của workspace

Admin mở workspace `training-ws`, vào **Workspace settings → User groups** và **User directory** (tên menu có thể thay đổi). Ghi vai trò nào thuộc nhóm nào và nhóm được đặt quyền gì.

Với tính năng **View access** trong User directory, Atlassian lưu ý cửa sổ này hiển thị nhóm mà người dùng tham gia và các repo được cấp **trực tiếp**; nó **không liệt kê tất cả repository mà người dùng được phép vào qua group**. Vì vậy, không dùng ảnh chụp View access làm bằng chứng duy nhất để kết luận một người không có quyền repo.

Tham khảo: [Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/).

### 5.2. Kiểm tra project permissions

Admin đi tới **Projects → AUTH-LAB → More actions (⋯) → Settings → Project permissions**.

1. Xem mọi user/group có quyền trong project.
2. Ghi `Read`, `Write`, `Create` hoặc `Admin` cho từng grant.
3. Đối chiếu với danh sách group membership ở workspace.
4. Nếu cần dựng lab, **Add users or groups** với mức mong muốn; dùng group test riêng để không vô tình cấp quyền cho cả công ty.
5. Kiểm tra có quyền project nào cao hơn quyền repository dự kiến hay không.

Không xóa project permission chỉ để làm một test tiêu cực nếu quyền đó đang phục vụ hệ thống khác. Dựng trên project lab được quyền thay đổi.

### 5.3. Kiểm tra repository permissions

Admin mở `permissions-lab → More actions (⋯) → Settings → Repository permissions` hoặc khu vực **User and group access** tương ứng.

- Ghi quyền `Read`/`Write`/`Admin` được gán **trực tiếp** cho user/group.
- Xác định các dòng quyền **được kế thừa** từ project; chúng cần sửa tại Project permissions.
- Kiểm tra các quyền gán riêng trên repo đã được tùy chỉnh so với quyền mặc định của group.
- Rà soát thư mời đang chờ: chưa chấp nhận lời mời hoặc chưa hoàn tất tạo tài khoản thì chưa thể coi là có quyền dùng được.

Khi cập nhật quyền cho group **chỉ ở một repository**, sự thay đổi là ở mức repository; không nhất thiết đổi quyền mặc định của group trên toàn workspace. Tương tự, quyền group tự động gán cho **repo mới** không có nghĩa group mới tạo sẽ tự được thêm vào **mọi repo đã tồn tại**.

Nguồn: [Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/), [Organize groups for your repositories](https://support.atlassian.com/bitbucket-cloud/docs/organize-groups-for-your-repositories/).

### 5.4. Tạo phiếu truy vết nguồn cấp

Ví dụ với vai trò V2:

| Đối tượng | Nguồn | Quyền ghi nhận | Tác động cần kiểm tra |
| --- | --- | --- | --- |
| Chi | Group `team-developers` | Thành viên group | Chưa kết luận quyền repo cho tới khi xem grant của group. |
| `team-developers` | Project `AUTH-LAB` | Write | Cấp Write cho các repo thuộc project. |
| Chi | Repo `permissions-lab` | Read trực tiếp | Không đủ để kết luận quyền bị giảm xuống Read; cần xét quyền kế thừa từ project. |
| Nhánh `qa/protected` | Branch restrictions | Chỉ release reviewer được merge | Khả năng merge khác với quyền push branch thường. |

Đặt **kết quả dự đoán** cho V2 là: đọc được và push branch thường; khả năng merge `qa/protected` phụ thuộc cấu hình restriction/merge checks. Sau đó dùng test ở các phần dưới để xác thực.

## 6. Phép thử T1 — Đọc mã và truy cập repository

### 6.1. Kiểm thử trên giao diện

1. V0 – Outsider mở URL repository **private** đã biết, trong phiên đăng nhập đúng tài khoản.
2. Ghi xem trang Source có hiển thị mã nguồn không. Bitbucket có thể phản hồi lỗi không đủ quyền hoặc không tìm thấy repo; thông báo cụ thể không phải trọng tâm.
3. V1 – Reader đăng nhập bằng tài khoản riêng, mở cùng URL, xem tab **Source**, **Commits**, **Branches**.
4. V2 – Developer thực hiện tương tự để xác minh được đọc source.
5. Ghi lại user đang đăng nhập, workspace/repo/branch, thời điểm và kết quả.

**Kỳ vọng:** V0 không đọc được nội dung private; V1 và V2 đọc được. Nếu V0 đọc được, kiểm tra repo có vô tình ở chế độ Public, quyền thông qua group/project, hoặc tài khoản đang được dùng thực tế có phải V0 không.

### 6.2. Kiểm thử qua Git CLI

Đối với người có key SSH cá nhân đã được liên kết đúng tài khoản và đã xác minh SSH host key của Bitbucket, sử dụng:

~~~bash
git ls-remote --heads git@bitbucket.org:training-ws/permissions-lab.git
~~~

Hoặc chỉ kiểm tra branch mặc định:

~~~bash
git ls-remote --heads git@bitbucket.org:training-ws/permissions-lab.git main
~~~

Lệnh thành công trả về các dòng mã commit và ref, ví dụ `refs/heads/main`. Đây là phép thử **đọc** và không thay đổi remote.

Nếu một máy thử nhiều tài khoản, đặt đúng danh tính SSH bằng cấu hình host alias hoặc `GIT_SSH_COMMAND` và `IdentitiesOnly=yes`; ví dụ **chỉ mang tính minh họa, mỗi người thay đường dẫn key của chính mình**:

~~~bash
GIT_SSH_COMMAND="ssh -i ~/.ssh/test-reader -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git ls-remote --heads git@bitbucket.org:training-ws/permissions-lab.git
~~~

Môi trường phải có `known_hosts` đã được đối chiếu với host key chính thức. Không vô hiệu hóa kiểm tra host key. Nếu lệnh thành công nhưng bằng **repository access key dùng chung**, bạn đang kiểm tra quyền của **access key** chứ không phải quyền V1 – Reader.

**Không có quyền** có thể biểu hiện thành `Repository not found` thay vì mã lỗi `403` rõ ràng. Không suy luận từ thông báo rằng repo đã bị xóa; đối chiếu quyền và identity.

## 7. Phép thử T2 — Quyền ghi lên feature branch

Đây là phép thử cần cẩn trọng vì một tình huống **bị cấp quyền quá rộng** có thể dẫn đến push thành công. Chỉ thực hiện trong repository **lab** và dùng branch đặt tên duy nhất. Không thực hiện trên mã nguồn sản xuất.

### 7.1. Developer với Write

V2 – Developer clone repo lab và tạo commit tài liệu nhỏ:

~~~bash
git clone git@bitbucket.org:training-ws/permissions-lab.git
cd permissions-lab
git switch main
git pull --ff-only origin main
git switch -c qa/permission-check-01
~~~

Dùng trình soạn thảo thêm một dòng **không nhạy cảm** vào `docs/permission-lab.md` (tạo file nếu lab chưa có):

~~~text
Permission lab: verification branch for authorized developer.
~~~

Sau đó:

~~~bash
git add docs/permission-lab.md
git diff --cached --check
git diff --cached
git commit -m "test: verify developer write access"
git push -u origin qa/permission-check-01
~~~

**Kỳ vọng:** Nếu developer có `Write` hiệu lực và không có restriction trên branch đó, push thành công. Trên Bitbucket, kiểm tra branch và commit vừa xuất hiện. Nếu Git từ chối, phân biệt **lỗi xác thực**, **permission** và **branch restriction** trước khi sửa quyền.

### 7.2. Reader với Read

V1 – Reader có thể clone và tạo commit trong **bản Git local**; Git local không kiểm tra quyền Bitbucket. Nhưng khi cố push một nhánh mới lên remote bằng **danh tính V1**, server phải từ chối nếu họ thực sự chỉ có `Read`.

Chỉ trong repo lab, người phụ trách có thể cho V1 thử một branch riêng, ví dụ `qa/reader-negative-test`, và **ghi nhận toàn bộ kết quả**. Nếu push **bất ngờ thành công**, đó là kết quả **FAIL về phân quyền** và branch phải được quản trị viên dọn sau khi ghi bằng chứng. Không thử lại liên tục hoặc chuyển sang branch quan trọng.

> `git push --dry-run` chỉ mô phỏng phần gửi dữ liệu; tùy dịch vụ, nó **không chứng minh chắc chắn** rằng server sẽ cho phép hay từ chối quyền ghi thật. Một phép thử âm tính chỉ được coi đã kiểm chứng nếu có phản hồi cấp quyền đáng tin cậy từ thao tác trong lab, hoặc ghi rõ `NOT RUN` nếu chưa được phép thử ghi.

### 7.3. Kết quả ghi nhận

| Đối tượng | Kỳ vọng push feature branch | Actual | Ý nghĩa |
| --- | --- | --- | --- |
| V1 – Reader | Bị từ chối | Điền sau khi thử | Nếu thành công, kiểm tra có grant Write/Admin khác. |
| V2 – Developer | Thành công | Điền sau khi thử | Nếu thất bại, kiểm tra identity, group, branch rule và trạng thái repo. |
| V3 – Creator | Thành công trên repo trong project | Điền sau khi thử | `Create` bao gồm Write ở cấp project. |
| V0 – Outsider | Bị từ chối | Điền sau khi thử hoặc NOT RUN | Không dùng tài khoản ngoài phạm vi được phép. |

## 8. Phép thử T3 — Quyền quản trị repository và project

### 8.1. Repo admin

V4 – Hà mở **Repository settings** của repo lab và kiểm tra có thể xem các mục **Repository permissions**, **Branch restrictions**, **Access keys** và các cài đặt repository được phép khác. Có thể kiểm chứng quyền ghi quản trị bằng cách **thực hiện một thay đổi an toàn trong repo lab rồi khôi phục** dưới sự giám sát của người phụ trách (ví dụ cập nhật và trả lại nhãn cấu hình không ảnh hưởng người khác).

**Không cần kiểm thử xóa repository**. Khả năng nhìn thấy nút `Delete` cũng không phải lý do để nhấn nút. Nếu V4 thấy một quyền ở Project permissions nhưng không thể sửa nó, đây là hành vi phù hợp vì V4 chỉ là **repository admin**.

### 8.2. Project creator

V3 – Dũng có quyền `Create` tại project. Mức này bao gồm **Write** đối với repo thuộc project và khả năng tạo repository **trong project**. Người kiểm thử có thể mở luồng tạo repo để xác nhận quyền, nhưng chỉ hoàn tất việc tạo **repo lab tạm** khi được admin cho phép và có phương án dọn dẹp. Không nên tự tạo hàng loạt repo hoặc dùng tên repo thật của dự án.

Nếu V3 được cấp quyền `Create` chỉ vì cần push vào repo hiện có, đó có thể là **cấp thừa quyền**: cân nhắc giảm xuống `Write` tại project/repo.

### 8.3. Project admin

V5 – Khánh có quyền `Admin` ở project, có thể vào **Project settings → Project permissions** và điều chỉnh grant **trong phạm vi project lab**. Kiểm tra bằng cách thay một quyền thử nghiệm đã được phê duyệt rồi **đặt lại như cũ**, đồng thời xác nhận tác động xuống repo.

Đừng nhầm **Project Admin** với **Workspace Admin**. Workspace admin có quyền quản trị rộng hơn ở cấp workspace; nếu nhóm đang dùng quyền này để kiểm tra, cần ghi rõ nguồn quyền. Trong dự án thực, nhiều admin kế thừa quyền từ project/workspace nên không thể suy luận quyền hiệu lực chỉ từ một grant repo.

### 8.4. Kiểm tra quyền chồng lấn

Dưới đây là ba trường hợp giúp phát hiện cách cấp quyền sai:

| Trường hợp | Nguồn quyền cùng tồn tại | Kỳ vọng cần xác minh |
| --- | --- | --- |
| **O1** | User trực tiếp Read tại repo, group ở project Write | Người dùng có thể vẫn push branch thường nhờ quyền Write ở project; kiểm thử thực tế. |
| **O2** | User bị gỡ khỏi một group Read nhưng có quyền Read trực tiếp ở repo | Người dùng vẫn đọc được repo thông qua grant trực tiếp. |
| **O3** | User không có grant riêng, nhưng group được cấp Project Admin | Có thể quản trị repo và project trong phạm vi project. |

Khi phát hiện quyền nhiều nguồn, sửa **nguồn cấp thực sự cần thay đổi** và đo lại bằng đúng danh tính. Không có một nút `Deny tại repository` phổ quát để vô hiệu mọi grant cao hơn được kế thừa từ project.

## 9. Phép thử T4 — Branch restrictions, PR và merge checks

Kiểm thử này làm rõ điểm cốt lõi: **Write ở repository chưa đủ để khẳng định được ghi hoặc merge mọi nhánh**.

### 9.1. Tạo chính sách thử ở một branch lab

Quản trị viên tạo trước nhánh `qa/protected` từ `main` trong repository thử nghiệm và cấu hình ở **Repository settings → Branch restrictions** hoặc tương ứng cấp project:

- Chỉ một nhóm/đối tượng được chỉ định được **push trực tiếp** vào `qa/protected`.
- Chỉ V6 – Release reviewer (hoặc nhóm thử tương ứng) được **merge qua PR** vào `qa/protected`.
- Tùy tính năng được bật, đặt merge checks cho approvals, task review và build thành công.

**Lưu ý theo gói dịch vụ:** Atlassian phân biệt merge checks **khuyến nghị/cảnh báo** và việc **ngăn merge khi checks chưa đạt** (các cơ chế chặn bắt buộc phụ thuộc gói/tùy chọn, ví dụ Bitbucket Premium). Đừng đánh dấu FAIL chỉ vì một kiểm tra được cấu hình ở mức cảnh báo mà người có quyền vẫn merge được. Ghi chính xác chế độ **recommend** hay **enforce**.

Nguồn: [Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/), [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/).

### 9.2. Kiểm thử Write nhưng bị giới hạn nhánh

V2 – Developer tạo branch `qa/feature-review`, commit nhỏ và push branch đó thành công. Sau đó mở PR với:

~~~text
Source:      qa/feature-review
Destination: qa/protected
Title:       test: verify protected branch authorization
~~~

Quan sát các tình huống:

1. **Đẩy branch feature:** V2 có `Write` và không bị branch rule chặn → dự kiến thành công.
2. **Push trực tiếp vào branch protected:** nếu rule không cho V2, Bitbucket phải từ chối. Chỉ thử ở repo lab với commit vô hại; không thử trên `main` production.
3. **Merge PR trước review:** nếu rule chặn V2 merge, V2 không được merge dù có `Write` ở repo. Nếu chỉ thiếu merge checks, trạng thái tùy chế độ enforce/warn.
4. **V6 – Release reviewer merge:** chỉ thực hiện khi có quyền merge, PR đáp ứng các checks bắt buộc và bài lab cho phép hoàn tất merge.

### 9.3. Kịch bản cho merge checks

| Trạng thái PR ở lab | Nếu có kiểm tra bắt buộc tương ứng | Bằng chứng cần ghi |
| --- | --- | --- |
| Chưa đủ số lượng approvals | Merge bị chặn khi check được **enforce**. | Thông báo merge check và số approvals hiện tại. |
| Có unresolved tasks | Merge bị chặn khi check này được **enforce**. | Số task chưa giải quyết và điều kiện rule. |
| Build/Pipelines không đạt | Merge bị chặn nếu build thành công là điều kiện bắt buộc. | Trạng thái build liên kết với commit PR và log không nhạy cảm. |
| Đủ approvals, task xong và build đạt | Có thể merge **nếu** mọi rule và quyền merge cũng cho phép. | Trạng thái các checks, người merge và PR. |

Các rule áp dụng theo branch name/pattern có thể chồng lấn; phải kiểm tra **toàn bộ restrictions hiệu lực** ở cấp project/repository, không chỉ rule được tạo gần nhất.

**Phân biệt:** PR là quy trình cộng tác; **người có thể comment/approve** không nhất thiết là người có quyền **merge vào nhánh đích**. Quyền REST API/token cho PR cũng khác quyền Git repository thông thường; trong bài này chúng ta kiểm tra qua tài khoản người dùng và giao diện Bitbucket, không suy từ scope của một API token.

## 10. Phép thử T5 — Danh tính tự động và quyền scoped

Một pipeline, runner hoặc bot có thể dùng **SSH access key** hoặc **access token** thay cho personal SSH key của nhân viên. Cần kiểm thử **đúng loại danh tính**:

| Danh tính | Phạm vi cần kiểm tra | Ví dụ thử phù hợp |
| --- | --- | --- |
| Repository SSH access key | Read-only repository được đăng ký key. | `git ls-remote`/clone thành công; không có quyền push. |
| Project SSH access key | Read-only các repo của project. | Đọc một repo được phép, đối chiếu phạm vi các repo khác cùng project. |
| Workspace-level SSH key | Có thể cấp quyền đọc/ghi trên workspace theo tính năng hiện hành. | Không dùng làm bằng chứng cho mô hình repository read-only; tách phép thử riêng. |
| Repository/project access token | Quyền giới hạn theo scope đã cấp, có thể tách Git và PR/API. | Chỉ thử endpoint/thao tác trong scope được cho phép; không lưu token trong log. |
| Bitbucket Pipelines / runner | Quyền chạy pipeline, lấy mã, dùng secret, thao tác vào nhánh khác nhau theo cấu hình. | Dùng job lab không deploy; kiểm tra mã lỗi và build status. |

Một CI chạy thành công với token có quyền ghi **không chứng minh V1 – Reader có quyền ghi**. Ngược lại, pipeline thất bại vì token thiếu scope không tự nói rằng người dùng mở giao diện thiếu quyền project.

Khi kiểm thử webhook/runner, tránh dùng production secret hoặc kích hoạt deploy thật; chỉ ghi cấu hình danh tính, phạm vi token/key và kết quả job kiểm thử.

Nguồn tham khảo: [Difference between Repository, Project and Workspace Access keys](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-repository-project-and-workspace-access-keys/), [Repository-level access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/).

## 11. Cách ghi bằng chứng và đánh giá PASS/FAIL

### 11.1. Phiếu kiểm thử từng hành vi

Nên dùng một dòng cho **một vai trò, một hành vi, một tài nguyên**. Ví dụ:

| ID | Vai trò | Thao tác | Expected | Actual (điền khi chạy) | Status |
| --- | --- | --- | --- | --- | --- |
| T1-01 | V0 | Mở Source của repo Private | Denied | ... | NOT RUN |
| T1-02 | V1 | `git ls-remote` tới repo | Allowed | ... | NOT RUN |
| T2-01 | V1 | Push branch test | Denied | ... | NOT RUN |
| T2-02 | V2 | Push branch feature | Allowed | ... | NOT RUN |
| T3-01 | V4 | Sửa repository setting an toàn | Allowed | ... | NOT RUN |
| T3-02 | V4 | Sửa quyền kế thừa project | Denied | ... | NOT RUN |
| T3-03 | V5 | Sửa project permission của group lab | Allowed | ... | NOT RUN |
| T4-01 | V2 | Merge vào branch chỉ V6 được merge | Denied | ... | NOT RUN |
| T4-02 | V6 | Merge PR khi checks bắt buộc đã đạt | Allowed | ... | NOT RUN |

Nếu chưa chạy, ghi **NOT RUN**, không tự đánh dấu PASS. Nếu không thể chạy vì thiếu quyền tạo test repo/role, ghi **BLOCKED** kèm nguyên nhân. Kết quả **PASS** chỉ khi **Actual khớp Expected** và có bằng chứng đủ xác định danh tính, hành vi, tài nguyên.

### 11.2. Bằng chứng nên lưu

- Ngày giờ, workspace/project/repo/branch đã thử và **danh tính** hoặc mã vai trò được phép công khai.
- Nguồn grant: user direct, group, project, repository và các branch restrictions có liên quan.
- Lệnh Git **đã loại secret**, mã thoát hoặc thông báo rút gọn; không cần chia sẻ toàn bộ log SSH verbose.
- URL PR lab, trạng thái reviewer, task, Pipelines/build và merge checks.
- Kết quả `Expected / Actual / PASS / FAIL / BLOCKED / NOT RUN`, người xử lý và kết quả test lại.

Không chụp hoặc đưa vào báo cáo **mật khẩu, SSH private key, API token, session cookie, deployment secret**. Khi chụp màn hình quyền thành viên, ẩn email/thông tin cá nhân không cần thiết theo quy định tổ chức.

### 11.3. Đánh giá mức độ sai lệch

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| **PASS** | Hành vi quan sát khớp kỳ vọng tại thời điểm thử. | Lưu chứng cứ và ghi phiên bản/chính sách. |
| **FAIL – cấp thừa** | Người lẽ ra chỉ đọc nhưng có thể push/merge/admin. | Ưu tiên xử lý, kiểm tra group và project grant, thu hẹp quyền, test lại. |
| **FAIL – thiếu quyền** | Người được phép nhưng không clone/push/merge được. | Kiểm tra tài khoản, lời mời, quyền kế thừa, branch restrictions, gói dịch vụ và xác thực. |
| **BLOCKED** | Không thể chạy phép thử do thiếu điều kiện hoặc quyền thực hiện. | Bổ sung điều kiện trong môi trường lab, không đoán Actual. |
| **NOT RUN** | Chưa thực hiện phép thử. | Để nguyên tình trạng và chủ sở hữu công việc tiếp theo. |

Một phép thử PASS là bằng chứng của **hành vi tại thời điểm, danh tính, nhánh và cấu hình đã ghi nhận**. Khi thay project, thêm group, đổi plan, cập nhật branch restrictions hoặc cấp token mới, phải kiểm thử lại những phép thử bị ảnh hưởng.

## 12. Chẩn đoán khi quyền hiệu lực khác kỳ vọng

| Triệu chứng | Câu hỏi chẩn đoán | Hướng xử lý |
| --- | --- | --- |
| Outsider vẫn clone được | Repo đang **Public**? Tài khoản đó có project/group/direct grant? Có dùng nhầm access key? | Xác minh quyền riêng tư và identity; rà soát mọi nguồn cấp. |
| Reader push thành công | Có nhóm khác cấp Write/Admin hoặc project Write? Thao tác có dùng token/SSH key máy chung? | Gỡ quyền quá rộng tại nguồn và test lại đúng identity. |
| Developer không thể push | Có quyền Write nhưng branch restriction chặn? Credential cache dùng sai tài khoản? | Kiểm tra user, URL Git, token/key, quyền và tên branch. |
| Repo admin không sửa được Project permissions | Grant hiện ở cấp project, repo admin không phải project admin. | Nhờ project admin cập nhật ở đúng cấp. |
| Đã xóa direct Read nhưng user vẫn đọc được | Có group/project permission khác? Repo trở thành Public? | Tìm quyền kế thừa, membership và tính riêng tư. |
| Tạo group mới nhưng không truy cập repo cũ | Group mới chưa được cấp quyền ở project hoặc repo hiện có. | Cấp project/repo permission cho đúng tài nguyên. |
| Nhóm Write nhưng chỉ đọc được | Có giới hạn người dùng theo gói dịch vụ? Git credentials lỗi? | Kiểm tra gói hiện hành và giới hạn, repo quyền, sau đó test lại. |
| Push nhánh feature được nhưng push main bị từ chối | `main` có branch restrictions. | Làm việc trên feature branch và mở PR theo chính sách. |
| PR có đủ reviewer nhưng không merge được | Người merge không được phép? Có tasks/build checks khác chưa đạt? | Đọc đúng thông báo về branch restrictions và merge checks. |
| PR merge được dù còn cảnh báo | Check có thể chỉ ở chế độ **recommend**; chưa bật enforce. | Kiểm tra cấu hình/gói, không nhầm cảnh báo với chặn bắt buộc. |
| Git báo `Repository not found` | Repo private hoặc URL sai/identity chưa có quyền. | Kiểm tra URL từ Clone, workspace, khóa/token và nguồn grant. |
| CI có quyền khác người dùng | Job dùng access key/token riêng với scope khác. | Kiểm thử bằng đúng danh tính CI; không suy từ quyền của người trigger. |

**Giới hạn gói dịch vụ:** Theo tài liệu Atlassian, một số giới hạn số người dùng trên Bitbucket Cloud Free có thể khiến quyền ghi ở private repository bị hạn chế nếu vượt ngưỡng. Nếu gặp hiện tượng nhiều thành viên đột nhiên chỉ đọc, kiểm tra **plan và số lượng người dùng** trước khi tăng quyền từng người.

**Thứ tự chẩn đoán hữu ích:** Xác nhận **đúng tài khoản và tài nguyên** → xác nhận **repo Private/Public** → kiểm tra **group/direct/project/repository grant** → kiểm tra **branch rule/merge check** → kiểm tra **token/SSH credential** → xem **plan và trạng thái hệ thống**.

## 13. Bài thực hành: Điều tra một quyền bị cấp thừa

**Bối cảnh:** Nhóm có repository private `permissions-lab` thuộc project `AUTH-LAB`. Quy định nhóm yêu cầu:

- Người ngoài dự án không đọc được mã.
- Nhóm `auditors` chỉ đọc mã và xem thay đổi.
- Nhóm `developers` được tạo branch, push và mở PR, nhưng không push thẳng vào nhánh bảo vệ.
- Một `release-reviewer` được phép merge khi đáp ứng các checks yêu cầu.
- `maintainers` được quản trị repo, nhưng chỉ project admins được thay đổi quyền cấp project.

**Tình huống phát hiện:** Một thành viên `auditors` có thể push branch mới. Admin nhìn vào Repository permissions vẫn thấy `Read`. Nhiệm vụ của bạn là tìm **nguồn Write thực sự** và sửa đúng cấp.

### Các bước thực hiện

1. Vẽ bảng ghi danh tính/nhóm và quyền trực tiếp của người dùng; xác minh repo đang Private.
2. Kiểm tra **User groups**, **Project permissions**, **Repository permissions** và branch restrictions của repo lab.
3. Đặt giả thuyết: người dùng thuộc một nhóm khác có `Write` ở project, hoặc được cấp `Write/Admin` trực tiếp từ nguồn khác.
4. Dùng chính tài khoản được phép của vai trò `auditors` để thử đọc và push trong repo lab, ghi rõ kết quả.
5. Quản trị viên điều chỉnh grant không phù hợp ở **đúng cấp**; không xóa quyền cần thiết của nhóm khác.
6. Kiểm thử lại: người `auditors` vẫn đọc được mã nhưng không được push; developer vẫn push được branch bình thường.
7. Kiểm tra thêm PR vào branch bảo vệ: developer không có merge permission thì không thể merge; người release được phép merge sau khi checks đạt.
8. Lưu báo cáo nguyên nhân, thay đổi đã thực hiện và kết quả trước/sau.

### Mẫu báo cáo kết quả

~~~text
Workspace / Project / Repository: ...
Loại repository: Private
Vai trò thử: V0 / V1 / V2 / V3 / V4 / V5 / V6
Nhóm của người thử: ...
Quyền trực tiếp repository: ...
Quyền qua project/group: ...
Branch restrictions / merge checks liên quan: ...
Thao tác thử: ...
Expected: Allowed / Denied
Actual: Allowed / Denied / NOT RUN / BLOCKED
Status: PASS / FAIL / NOT RUN / BLOCKED
Bằng chứng đã loại secret: ...
Nguyên nhân của sai lệch: ...
Điều chỉnh tại cấp: Workspace / Project / Repository / Branch
Kết quả kiểm thử lại: ...
Người xác minh và thời điểm: ...
~~~

### Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Bản đồ quyền** | Xác định ít nhất một quyền trực tiếp, một quyền qua group/project và phân biệt hai nguồn đó. |
| **Ma trận vai trò** | Có expected/actual cho truy cập, push, admin và merge; không dùng dự đoán thay bằng chứng. |
| **Test âm tính** | Kiểm tra quyền từ chối trong repo lab, không cố ghi lên hệ thống thật. |
| **Branch & PR** | Phân biệt Write với quyền push/merge nhánh được bảo vệ; ghi chế độ merge checks. |
| **Chẩn đoán** | Tìm được lý do quyền cấp thừa hoặc thiếu thay vì chỉ sửa ngẫu nhiên một dropdown. |
| **Hậu kiểm** | Ghi được kết quả test lại sau thay đổi và xác định ai có quyền xử lý. |
| **An toàn** | Không chia sẻ credential hay thay đổi quyền của project/repo production. |

## 14. Ghi nhớ

- Quyền hiệu lực phải được **quan sát bằng chính danh tính, repository, branch và thao tác cần kiểm tra**.
- **Repository Read/Write/Admin** khác với **Project Read/Write/Create/Admin**; project permissions có thể áp dụng rộng cho mọi repo trong project.
- Một thành viên có thể nhận quyền **qua group, trực tiếp hoặc kế thừa từ project**. Gỡ một grant không bảo đảm xóa mọi con đường truy cập.
- **Write** cho phép push vào những nhánh hợp lệ; **branch restrictions** và **merge checks** quyết định các điều kiện bổ sung để push/merge PR.
- **Personal SSH key**, **repository access key**, **API/access token** và quyền tài khoản người dùng là những danh tính/phạm vi khác nhau khi đo quyền.
- Ma trận **Expected → Actual → PASS/FAIL** với bằng chứng đã loại secret giúp nhóm phát hiện quyền cấp thừa, giảm quyền tối thiểu và duy trì quy trình code review an toàn.

## Tài liệu tham khảo chính thức

- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Atlassian — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/)
- [Atlassian — Organize groups for your repositories](https://support.atlassian.com/bitbucket-cloud/docs/organize-groups-for-your-repositories/)
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Atlassian — Difference between Repository, Project and Workspace Access keys](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-repository-project-and-workspace-access-keys/)
- [Atlassian — Repository-level access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/)
