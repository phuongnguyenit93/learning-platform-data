# Quản lý quyền qua nhóm thay cho cấp riêng từng người

> **Mô-đun:** `COLLABORATION_BITBUCKET` — tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; áp dụng merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Phân quyền  
> **Phạm vi:** Bitbucket **Cloud**. Các bước giao diện và mô hình quản lý thành viên có thể khác giữa workspace tự quản lý trong Bitbucket và workspace được quản lý qua Atlassian Administration.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao quản lý quyền theo **nhóm người dùng** dễ kiểm soát và kiểm toán hơn cấp riêng cho từng tài khoản.
2. Phân biệt tư cách thành viên workspace, quyền ở project và quyền riêng của repository.
3. Thiết kế nhóm theo vai trò công việc và chọn đúng mức Read, Write, Create hoặc Admin.
4. Thêm nhóm vào project để áp dụng quyền nhất quán cho nhiều repository.
5. Xử lý trường hợp ngoại lệ ở repository, quyền cấp trực tiếp cho cá nhân và nhóm có thành viên thuộc nhiều vai trò.
6. Rà soát, thu hồi quyền khi nhân sự thay đổi và kiểm chứng quyền truy cập thực tế.

## 1. Vì sao nên cấp quyền qua nhóm?

Một workspace có thể chứa nhiều project, mỗi project lại có nhiều repository. Nếu quản trị viên phải thêm từng nhân viên vào từng repository, số lượng mục cấp quyền tăng nhanh và khó duy trì khi có người chuyển nhóm, nghỉ việc hoặc tham gia dự án ngắn hạn.

Ví dụ, nhóm Commerce có 12 developer và 5 QA làm việc trên 8 repository. Nếu từng người được cấp quyền riêng, quản trị viên phải nhớ cập nhật nhiều mục khi thay đổi nhân sự. Khi dùng nhóm:

- Thêm developer mới vào nhóm `commerce-developers`.
- Gán nhóm đó quyền Write ở project Commerce.
- Các repository trong project nhận quyền project-level theo cấu hình.
- Khi developer chuyển nhóm, cập nhật membership của nhóm; sau đó kiểm tra các quyền trực tiếp hoặc quyền từ nhóm khác nếu có.

**Nguyên tắc tổ chức:** xác định vai trò và phạm vi truy cập trước, sau đó gán quyền cho nhóm tương ứng. Thành viên kế thừa quyền thông qua nhóm mà họ thuộc về.

```mermaid
flowchart TD
    U1["Developer A"] --> G1["commerce-developers"]
    U2["Developer B"] --> G1
    U3["Developer C"] --> G1
    U4["QA A"] --> G2["commerce-qa"]
    U5["QA B"] --> G2
    G1 --> P["Project: Commerce"]
    G2 --> P
    P --> R1["checkout-api"]
    P --> R2["payment-adapter"]
    P --> R3["order-worker"]
```

Trong sơ đồ, mỗi người có thể thuộc một hoặc nhiều nhóm theo trách nhiệm thực tế. Nhóm được gán quyền ở project; quyền đó áp dụng cho các repository thuộc project theo cơ chế project permissions của Bitbucket Cloud.

### Lợi ích chính

| Lợi ích | Khi cấp từng người | Khi cấp qua nhóm |
| --- | --- | --- |
| Onboarding | Thêm quyền ở nhiều project/repository | Thêm thành viên vào nhóm đã được cấu hình |
| Chuyển nhóm | Tìm và sửa nhiều mục cấp quyền | Cập nhật membership và rà soát ngoại lệ |
| Offboarding | Phải tìm quyền trực tiếp ở nhiều nơi | Xóa thành viên khỏi các nhóm, sau đó kiểm tra quyền còn lại |
| Kiểm toán | Khó giải thích vì sao từng người có quyền | Dễ đối chiếu vai trò, nhóm, phạm vi và owner |
| Tính nhất quán | Dễ cấp nhầm Read/Write/Admin giữa các repo | Dùng một chính sách chung cho cùng vai trò |

Quản lý theo nhóm không có nghĩa là không bao giờ cấp quyền trực tiếp. Một quyền ngoại lệ cho chuyên gia hỗ trợ hoặc auditor trong thời gian ngắn có thể cần thiết; ngoại lệ phải có lý do, người phê duyệt, phạm vi và ngày xem xét/thu hồi.

## 2. Hiểu ba lớp: thành viên, project và repository

Một điểm thường gây nhầm là **được thêm vào workspace** không đồng nghĩa với **được đọc tất cả repository**. Cần tách ba câu hỏi:

1. Người đó có phải thành viên workspace và thuộc những nhóm nào?
2. Những nhóm đó được cấp quyền gì trên project nào?
3. Repository cụ thể có quyền bổ sung hoặc ngoại lệ riêng nào?

```mermaid
flowchart TB
    W["Workspace membership"] --> G["User groups / membership"]
    G --> P["Project permissions"]
    P --> R["Repository trong project"]
    G --> D["Default access cho repository mới (nếu được cấu hình)"]
    D --> R2["Repository mới"]
    I["Quyền cấp trực tiếp / ngoại lệ repository"] --> R
```

| Lớp | Quản lý điều gì? | Ví dụ |
| --- | --- | --- |
| **Workspace membership** | Ai là thành viên của workspace, được mời và thuộc nhóm nào | Developer A là thành viên workspace `acme-engineering` |
| **User group** | Tập hợp người có vai trò/nhu cầu truy cập tương tự | `commerce-developers` |
| **Project permissions** | Quyền của user/group trên tất cả repository trong project, hiện có và mới | `commerce-developers` có Write trong project Commerce |
| **Repository permissions** | Quyền riêng cho một repository cụ thể hoặc ngoại lệ tại repo | `security-auditors` có Read ở `payment-adapter` |
| **Branch restrictions / merge checks** | Điều kiện được push/merge vào các nhánh | Chỉ cho phép merge PR khi đạt review và build checks |

Bitbucket Cloud hỗ trợ **project permissions** để quản trị viên cấp quyền cho toàn bộ repository trong một project mà không cần thiết lập từng repo. Quyền project được kế thừa xuống repository; quản trị viên repository có thể xem quyền kế thừa nhưng không chỉnh sửa nó tại repository settings. Xem [Atlassian — Configure project permissions](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/).

**Lưu ý:** quyền ở project không tự thay thế quyền workspace membership. Một người cần thuộc workspace hoặc có lời mời hợp lệ; sau đó nhóm hoặc tài khoản mới được cấp quyền project/repository phù hợp. Việc mời người vào workspace mà không cấp quyền trên project/repository có thể chỉ tạo membership, chưa cho phép đọc mã nguồn private.

## 3. Thiết kế nhóm theo vai trò và phạm vi

Tên nhóm nên cho biết **ai thuộc nhóm** và **phạm vi công việc**. Ưu tiên nhóm ổn định theo chức năng hoặc sản phẩm, tránh tạo nhóm mới cho từng cá nhân hay từng ticket ngắn hạn.

### Ví dụ nhóm cho workspace ACME

| Tên nhóm | Thành viên điển hình | Mục đích |
| --- | --- | --- |
| `workspace-admins` | Workspace administrators | Quản trị workspace, nhóm và cấu hình cấp workspace |
| `platform-engineers` | Platform Engineering | Duy trì hạ tầng, công cụ CI/CD và repository nền tảng |
| `commerce-developers` | Developer của Commerce | Phát triển mã nguồn sản phẩm Commerce |
| `commerce-qa` | QA/automation tester | Đọc mã, kiểm thử và phối hợp xác nhận thay đổi |
| `security-auditors` | Nhân sự kiểm toán/bảo mật được phê duyệt | Đọc repository trong phạm vi kiểm toán |
| `external-partners-commerce` | Đối tác được phê duyệt | Truy cập giới hạn vào project/repository được chỉ định |

Tên trên chỉ là quy ước minh họa. Nhóm cần thống nhất chữ thường, dấu gạch nối và tiền tố theo chuẩn nội bộ. Không đưa thông tin nhạy cảm hoặc tên cá nhân vào tên nhóm.

### Tránh nhóm quá rộng

Một nhóm `all-developers` có Write trên mọi project sẽ khiến thành viên chỉ cần xem mã cũng nhận quyền push vào những nơi không cần thiết. Tách theo miền sản phẩm hoặc chức năng khi quyền khác nhau.

Ngược lại, không tạo nhóm `developer-A`, `developer-B` nếu họ có cùng vai trò và cùng phạm vi. Nhóm được thiết kế theo **quyền cần có**, không theo số người.

### Thành viên nhiều nhóm

Một người có thể thuộc nhiều nhóm: ví dụ developer vừa là `commerce-developers` vừa là `security-champions`. Khi rà soát quyền của người đó, cần xem tất cả nhóm, quyền cấp trực tiếp và quyền project/repository. **Xóa một membership không đảm bảo người đó mất toàn bộ quyền** nếu còn nhóm khác hoặc quyền cấp trực tiếp.

## 4. Chọn đúng mức quyền

Bitbucket Cloud dùng các mức quyền khác nhau ở project và repository. Không nhầm mức **Create** ở project với quyền **Write** ở repository.

### 4.1. Project permissions

| Mức quyền | Ý nghĩa | Ai thường cần? |
| --- | --- | --- |
| **Read** | Chỉ đọc nội dung các repository trong project | QA chỉ cần xem mã, auditor, người tích hợp cần đọc |
| **Write** | Truy cập, sửa và tạo nội dung trên các repository trong project | Developer, automation maintainer khi cần quyền người dùng phù hợp |
| **Create** | Tạo repository trong project và có Write trên các repository của project | Người phụ trách cần tạo repository mới trong project |
| **Admin** | Toàn quyền quản trị project và các repository thuộc project, gồm thay đổi settings và permissions | Chủ sở hữu project/nhóm quản trị được chỉ định |

Các mức này có tính phân cấp: Admin bao gồm Create, Write và Read; Create bao gồm Write và Read. Do đó, không cấp Create cho developer chỉ vì họ cần push code. Phần lớn developer cần Write; chỉ người thực sự tạo repository trong project mới cần Create.

### 4.2. Repository permissions

| Mức quyền | Ý nghĩa | Ai thường cần? |
| --- | --- | --- |
| **Read** | Xem, clone và fork mã; không push thay đổi | Người chỉ cần đọc |
| **Write** | Đóng góp bằng cách push thay đổi vào repository, trong giới hạn các quy tắc khác | Developer |
| **Admin** | Thay đổi repository settings, quản lý quyền và xóa repository | Repository owner/maintainer được chỉ định |

**Create không phải mức repository permission**. Đây là mức ở project. Tài liệu Atlassian mô tả các mức repository là Admin, Write và Read. Xem [Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/).

### 4.3. Quyền không thay thế kiểm soát branch

Write cho phép người dùng đóng góp vào repository, nhưng không có nghĩa mọi nhánh đều cho phép push trực tiếp. Branch restrictions có thể hạn chế ai được push/merge; merge checks có thể yêu cầu approvals, build thành công và không còn task mở. Code review và CI/CD là các cổng kiểm soát riêng.

Ví dụ, nhóm `commerce-developers` có Write ở project Commerce; nhánh `main` vẫn có thể được bảo vệ để thay đổi chỉ được hợp nhất qua pull request và các điều kiện đã cấu hình.

### 4.4. Phân biệt quyền workspace

Quyền quản trị workspace tác động tới cài đặt và phạm vi workspace. Quyền tạo repository trong project và quyền quản trị project nên được cấp có chủ đích ở đúng lớp. Một người có quyền Admin workspace thường có khả năng tác động rộng hơn nhiều so với người chỉ cần Write trên project. Giữ số lượng workspace admins ở mức tối thiểu.

## 5. Quy trình thiết kế ma trận quyền

Trước khi tạo nhóm, lập ma trận cho từng project. Ví dụ:

| Nhóm | Project Commerce | Project Platform | Lý do |
| --- | --- | --- | --- |
| `workspace-admins` | Theo vai trò quản trị workspace | Theo vai trò quản trị workspace | Quản trị cấp workspace, số lượng hạn chế |
| `commerce-developers` | Write | Không cấp mặc định | Cần phát triển mã Commerce |
| `commerce-qa` | Read | Không cấp | Cần đọc và xác minh thay đổi Commerce |
| `platform-engineers` | Không cấp mặc định | Write | Duy trì công cụ và hạ tầng nền tảng |
| `security-auditors` | Read theo đợt kiểm toán | Read theo đợt kiểm toán | Phạm vi kiểm toán được phê duyệt |
| `external-partners-commerce` | Read hoặc Write giới hạn theo hợp đồng | Không cấp | Chỉ truy cập phần việc được giao |

Ma trận này là ví dụ; quyền cuối cùng phải căn cứ công việc, phân loại dữ liệu, thỏa thuận đối tác và chính sách doanh nghiệp.

**Cách ra quyết định cho từng ô:**

1. Người dùng cần xem mã hay cần sửa mã?
2. Có cần quản lý settings, quyền thành viên hoặc repository không?
3. Có cần tạo repository mới trong project không?
4. Repository nào chứa dữ liệu nhạy cảm hoặc nằm ngoài phạm vi vai trò?
5. Quyền có cần thời hạn hoặc phê duyệt lại không?

Nếu câu trả lời chỉ là “cần đọc mã”, bắt đầu bằng Read. Nếu cần push thay đổi, cân nhắc Write. Create/Admin phải có lý do quản trị cụ thể.

## 6. Tạo nhóm và quản lý membership trong Bitbucket Cloud

Giao diện quản lý nhóm phụ thuộc mô hình quản trị workspace.

### 6.1. Workspace tự quản lý user groups trong Bitbucket

Với workspace có mục **User groups** trong Bitbucket Cloud:

1. Chọn workspace từ avatar hoặc danh sách **All workspaces**.
2. Mở **Settings → Workspace settings**.
3. Trong **Access management**, chọn **User groups**.
4. Chọn **Create group**.
5. Đặt tên nhóm theo vai trò/phạm vi, ví dụ `commerce-developers`.
6. Thêm thành viên bằng username hoặc email theo quyền được phép.
7. Xem lại cài đặt quyền workspace và **Default repository access** nếu giao diện có hiển thị.
8. Chọn **Confirm/Submit** để lưu và kiểm tra danh sách thành viên.

Có thể chọn một nhóm làm **default group** để thành viên mới được thêm vào nhóm đó khi lời mời workspace được chấp nhận. Tuy nhiên, membership trong default group **không tự cấp quyền trên mọi project/repository** nếu nhóm chưa được cấp quyền tương ứng. Dùng default group để tiếp nhận/kiểm tra thành viên mới trước khi gán quyền cần thiết.

Một số workspace có cài đặt quyền mặc định cho repository mới. Hãy hiểu rõ phạm vi trước khi chọn Read/Write/Admin; nhóm có quyền mặc định rộng có thể được thêm vào các repository mới theo cấu hình. Các repository đã tồn tại có thể cần được cấp quyền riêng qua project/repository settings.

### 6.2. Workspace được quản lý qua Atlassian Administration

Nếu workspace thuộc một organization trong **Atlassian Administration**, quản lý thành viên/nhóm có thể nằm ở `admin.atlassian.com` và nhóm mặc định theo organization. Tài liệu Bitbucket hướng dẫn workspace thuộc organization sử dụng tài liệu **Default groups and permissions** tương ứng.

Trong mô hình này, thực hiện hai phần:

- Quản lý nhóm và thành viên theo quy trình của organization/Atlassian Administration.
- Trong Bitbucket, cấp nhóm đó quyền trên project hoặc repository phù hợp.

Không giả định rằng một nhóm được tạo trong Atlassian Administration đã tự có quyền đọc tất cả repository Bitbucket. Kiểm tra project permissions sau khi nhóm đã tồn tại.

## 7. Gán nhóm vào project để áp dụng quyền cho nhiều repository

Đây là cách phù hợp khi nhiều repository trong cùng một project có chung nhóm người dùng và mức quyền.

**Các bước trên Bitbucket Cloud:**

1. Mở workspace và chọn **Projects**.
2. Mở project cần phân quyền, ví dụ `Commerce`.
3. Chọn **More actions (…)** cạnh tên project → **Settings**.
4. Trong mục **General**, chọn **Project permissions**.
5. Chọn **Add users or groups**.
6. Nhập tên nhóm đã tạo và chọn đúng kết quả.
7. Chọn quyền phù hợp: **Read**, **Write**, **Create** hoặc **Admin**.
8. Chọn **Confirm** để lưu.
9. Kiểm tra nhóm xuất hiện trong danh sách và quyền đã chọn.

Project permissions áp dụng cho **repository cũ và mới** thuộc project. Nếu bạn là repository admin, có thể nhìn thấy quyền được kế thừa từ project nhưng không chỉnh sửa quyền kế thừa đó tại repository settings. Đây là điểm giúp giảm việc cấp quyền lặp lại cho từng repo.

### Ví dụ phân quyền

Giả sử project `Commerce` có:

- `checkout-api`
- `payment-adapter`
- `order-worker`

Cấp `commerce-developers` quyền Write ở project Commerce sẽ cho nhóm quyền Write trên các repository trong project theo cơ chế kế thừa. Khi thêm repository mới vào cùng project, project permissions tiếp tục áp dụng.

| Nhóm | Mức quyền project Commerce | Kết quả mong muốn |
| --- | --- | --- |
| `commerce-developers` | Write | Có thể đóng góp vào các repository Commerce |
| `commerce-qa` | Read | Có thể xem mã trong phạm vi Commerce |
| `security-auditors` | Read | Có thể đọc repository trong đợt kiểm toán |
| `workspace-admins` | Admin theo vai trò được giao | Quản trị project và repository thuộc project |

Không cần thêm cùng nhóm vào từng repository nếu quyền project đã đáp ứng đúng nhu cầu.

## 8. Dùng repository-level permissions cho ngoại lệ có kiểm soát

Không phải mọi repository trong một project đều có cùng độ nhạy cảm hoặc cùng người chịu trách nhiệm. Khi một repository cần ngoại lệ, có thể dùng **Repository permissions** ở repo đó.

Ví dụ: project Commerce có 8 repository; nhóm `external-partners-commerce` không được gán quyền ở project, nhưng đối tác cần Read duy nhất trên `checkout-sdk`. Có thể cấp quyền repo-level cho đúng repository nếu phù hợp với chính sách, đồng thời kiểm tra đối tác không còn quyền thông qua nhóm khác hoặc quyền cấp trực tiếp.

**Các bước:**

1. Mở repository cần thay đổi.
2. Chọn **More actions (…) → Settings**.
3. Chọn **Repository permissions** hoặc **User and group access** theo giao diện workspace.
4. Chọn **Add users or groups** nếu có, tìm nhóm và gán mức Read/Write/Admin phù hợp.
5. Kiểm tra danh sách quyền sau khi lưu.

Repository-level permissions phù hợp cho ngoại lệ theo repository. Không nên tạo quá nhiều ngoại lệ vì chúng khiến quyền khó kiểm toán và dễ bị bỏ quên khi nhóm thay đổi.

**Lưu ý về quyền kế thừa và quyền trực tiếp:**

- Quyền project áp dụng trên các repository thuộc project.
- Quyền cấp trực tiếp cho người dùng hoặc nhóm ở repository là một đường cấp quyền riêng.
- Thay đổi quyền ở một nơi không nhất thiết xóa quyền được cấp từ nơi khác.
- Khi gỡ nhóm khỏi project, người đó vẫn có thể còn quyền do membership ở nhóm khác hoặc do được cấp trực tiếp tại repository.
- Khi chỉnh sửa quyền group từ repository, thay đổi đó có thể trở thành cấu hình riêng của repository; đừng giả định nó sẽ cập nhật membership hoặc quyền của nhóm trên toàn workspace.

Vì vậy, trước khi gỡ hoặc giảm quyền, kiểm tra **mọi đường cấp quyền** cho nhóm/người dùng đó.

## 9. Quy trình onboarding, chuyển vai trò và offboarding

### 9.1. Onboarding nhân viên mới

1. Xác minh tài khoản và workspace đích.
2. Xác định vai trò, project và repository cần truy cập.
3. Thêm nhân viên vào nhóm phù hợp.
4. Kiểm tra nhóm được gán đúng project permissions.
5. Kiểm tra quyền repo ngoại lệ nếu công việc cần.
6. Xác nhận người dùng có thể truy cập đúng phạm vi; không cấp Admin chỉ để giải quyết lỗi thiếu quyền.

**Ví dụ:** developer mới của Commerce được thêm vào `commerce-developers`. Nhóm đã có Write trên project Commerce, vì vậy developer nhận quyền phù hợp với các repository trong project. Không cần thêm tài khoản vào từng repository.

### 9.2. Chuyển nhóm hoặc thay đổi vai trò

Khi một developer chuyển từ Commerce sang Platform:

1. Xác nhận thời điểm chuyển giao với owner hai nhóm.
2. Xóa người đó khỏi `commerce-developers` nếu không còn nhiệm vụ Commerce.
3. Thêm vào `platform-engineers` nếu nhiệm vụ mới yêu cầu.
4. Kiểm tra quyền trực tiếp ở project/repository cũ và các nhóm khác.
5. Xác nhận người dùng không còn truy cập dữ liệu vượt phạm vi công việc mới.

Không chỉ thêm vào nhóm mới rồi bỏ qua nhóm cũ; điều đó có thể khiến quyền cũ tiếp tục tồn tại.

### 9.3. Offboarding

Khi nhân viên rời tổ chức hoặc đối tác kết thúc hợp đồng:

1. Thu hồi hoặc vô hiệu hóa tài khoản theo quy trình identity/organization.
2. Gỡ khỏi các nhóm Bitbucket/Atlassian tương ứng.
3. Kiểm tra quyền cấp trực tiếp ở project/repository.
4. Kiểm tra quyền quản trị, SSH/access keys, tokens, app passwords hoặc credential automation liên quan theo quy trình bảo mật.
5. Xác nhận các pull request, webhook, runner và hoạt động còn lại có owner thay thế.
6. Lưu bằng chứng thu hồi và thời điểm hoàn thành.

Xóa thành viên khỏi một nhóm chỉ loại bỏ quyền đi qua nhóm đó. Nếu người dùng vẫn thuộc nhóm khác hoặc còn quyền trực tiếp, họ có thể tiếp tục truy cập.

## 10. Rà soát và kiểm toán quyền

Một lần cấu hình đúng hôm nay không đảm bảo quyền luôn đúng. Nhóm cần lịch rà soát định kỳ và rà soát theo sự kiện: đổi team, đổi dự án, kết thúc hợp đồng, sự cố bảo mật, tạo project/repository mới hoặc thay đổi phân loại dữ liệu.

### 10.1. Kiểm tra thành viên và quyền

Trong workspace có **User groups/User directory**:

- Mở **Workspace settings → User groups** để xem nhóm, thành viên và quyền nhóm.
- Dùng **User directory** để tìm thành viên; tính năng **View access** có thể hiển thị các nhóm người đó thuộc và những repository có quyền trực tiếp.
- Kiểm tra riêng quyền được cấp qua nhóm và quyền cấp trực tiếp; một số chế độ xem direct access không liệt kê toàn bộ repository người dùng truy cập thông qua nhóm.
- Mở **Project settings → Project permissions** để kiểm tra nhóm nào được cấp Read/Write/Create/Admin.
- Mở **Repository settings → Repository permissions** để tìm các ngoại lệ.

Nếu workspace quản lý thành viên qua Atlassian Administration, thực hiện kiểm tra group membership ở đó và đối chiếu lại quyền project/repository trong Bitbucket.

### 10.2. Checklist kiểm toán

| Câu hỏi | Bằng chứng cần có | Hành động khi không đạt |
| --- | --- | --- |
| Mỗi nhóm có owner chịu trách nhiệm? | Tên owner/đầu mối trong danh mục nội bộ | Chỉ định owner và người thay thế |
| Thành viên còn làm đúng vai trò? | Danh sách thành viên và nhóm | Gỡ thành viên không còn nhiệm vụ |
| Quyền project có tối thiểu cần thiết? | Danh sách Project permissions | Giảm Read/Write/Create/Admin về mức phù hợp |
| Có user được cấp trực tiếp ngoài nhóm? | Repository permissions / User directory | Ghi lý do, owner và hạn rà soát; thu hồi nếu không cần |
| Có nhóm quyền cao quá rộng? | Danh sách Admin/Create và thành viên | Thu hẹp thành viên, tách nhóm quản trị |
| Nhóm mới có được cấp vào repository hiện có? | Project permissions hoặc repo permissions | Thêm nhóm vào project hoặc repo phù hợp |
| Repository mới có nhận quyền mặc định đúng? | Kiểm tra default access và project | Sửa cấu hình hoặc gán project permissions |
| Nhánh quan trọng có được bảo vệ? | Branch restrictions, merge checks | Cấu hình quy tắc theo rủi ro |
| Người rời tổ chức đã bị thu hồi mọi đường truy cập? | Kết quả offboarding và kiểm tra quyền | Xử lý quyền trực tiếp/nhóm/credential còn sót |

### 10.3. Lịch rà soát đề xuất

- **Khi onboarding/offboarding:** cập nhật ngay theo quy trình nhân sự.
- **Khi chuyển nhóm hoặc dự án:** kiểm tra cả quyền mới và quyền cũ.
- **Định kỳ hàng quý hoặc theo chính sách:** rà soát Admin, Create, quyền của đối tác và quyền truy cập repository nhạy cảm.
- **Sau sự cố:** kiểm tra tài khoản, nhóm, quyền trực tiếp và credentials liên quan đến phạm vi sự cố.

Tần suất cụ thể phụ thuộc phân loại dữ liệu và chính sách tổ chức; repository chứa mã nguồn nhạy cảm có thể cần rà soát thường xuyên hơn.

## 11. Tình huống thực tế và cách xử lý

| Tình huống | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Nhân viên mới thuộc workspace nhưng không đọc được repo | Chưa có quyền project/repo; default group chưa được gán quyền | Kiểm tra membership và Project permissions; gán nhóm phù hợp |
| Nhóm mới không truy cập được repository cũ | Nhóm không tự động được thêm vào repo/project hiện có | Thêm nhóm vào Project permissions hoặc repo cần thiết |
| Nhóm có quyền trên repository mới nhưng không có ở repo cũ | Cấu hình default access cho repo mới khác với quyền hiện có | Rà soát các repo hiện có và cập nhật theo project/repo permissions |
| Gỡ nhân viên khỏi nhóm nhưng vẫn truy cập được repo | Họ còn thuộc nhóm khác hoặc có quyền trực tiếp | Xem toàn bộ group memberships và direct grants |
| Developer cần push nhưng chỉ có Read | Gán nhầm mức quyền hoặc nhóm chưa được gán Write | Xác minh đúng project/repo và cấp Write cho nhóm phù hợp |
| Developer có thể push nhưng không merge vào main | Branch restrictions hoặc merge checks chặn | Kiểm tra pull request, approvals, build và quyền merge |
| Người dùng được cấp Create dù chỉ cần sửa code | Nhầm Create với Write ở project | Giảm về Write nếu không cần tạo repository |
| Repository admin không chỉnh sửa được project permission | Quyền đó được kế thừa từ project | Thực hiện thay đổi tại Project settings |
| Đối tác nhìn thấy nhiều repository hơn phạm vi hợp đồng | Gán quyền Write/Read quá rộng ở project hoặc qua nhóm khác | Thu hẹp group/project scope; dùng repo-level access nếu cần |
| Đổi default access nhưng quyền repository hiện có không đổi | Default access không cập nhật các repo cũ trong mô hình/cấu hình đang dùng | Kiểm tra và cập nhật riêng repository hiện có; không giả định tự đồng bộ |

## 12. Bài thực hành tổng hợp

**Bối cảnh:** Workspace `acme-engineering` có hai project:

- `Commerce`: chứa `checkout-api`, `payment-adapter` và `order-worker`.
- `Platform`: chứa `ci-templates` và `deploy-tools`.

Nhóm có 4 developer Commerce, 2 QA, 3 platform engineer, 1 auditor và 2 đối tác tích hợp. Người quản trị muốn quản lý quyền qua nhóm và tránh cấp riêng từng người.

### Nhiệm vụ

1. Đề xuất các nhóm và vai trò của từng nhóm.
2. Tạo ma trận Read/Write/Create/Admin cho hai project.
3. Giải thích vì sao developer thông thường không cần Create hoặc Admin.
4. Gán các nhóm vào project bằng Project permissions.
5. Tạo một ngoại lệ repository có phạm vi giới hạn cho đối tác nếu tình huống yêu cầu.
6. Mô phỏng chuyển một developer từ Commerce sang Platform và lập các bước thu hồi quyền cũ.
7. Kiểm tra quyền trực tiếp và quyền qua nhóm trước khi kết thúc.

### Đáp án gợi ý

| Nhóm | Commerce | Platform | Lý do |
| --- | --- | --- | --- |
| `workspace-admins` | Admin theo vai trò quản trị workspace | Admin theo vai trò quản trị workspace | Quản trị cấp workspace, số lượng hạn chế |
| `commerce-developers` | Write | Không cấp | Phát triển sản phẩm Commerce |
| `commerce-qa` | Read | Không cấp | Đọc mã và kiểm thử Commerce |
| `platform-engineers` | Không cấp mặc định | Write | Duy trì công cụ nền tảng |
| `security-auditors` | Read theo đợt kiểm toán | Read theo đợt kiểm toán | Chỉ đọc, có phạm vi và thời hạn |
| `external-partners` | Read hoặc quyền repo cụ thể | Không cấp | Truy cập đúng hợp đồng |

Không cấp Create cho các nhóm developer nếu họ không có trách nhiệm tạo repository trong project. Đối tác chỉ cần xem một repository thì nên xem xét cấp Read ở đúng repo hoặc một project chứa riêng phần mã họ được phép xem; không mở rộng quyền trên cả project nếu không cần.

### Tiêu chí hoàn thành

- Nhóm được thiết kế theo vai trò và phạm vi truy cập.
- Quyền project được gán đúng và áp dụng cho các repository trong project.
- Biết phân biệt project permission, repository permission và workspace membership.
- Không cấp Create/Admin quá rộng.
- Mô tả được cách kiểm tra và thu hồi quyền còn sót khi nhân sự chuyển vai trò hoặc rời tổ chức.

### Câu hỏi tự kiểm tra

1. Vì sao thêm người vào workspace không nhất thiết cho phép họ clone repository private?
2. Project permission Write khác Create như thế nào?
3. Nếu một nhóm mới được tạo, tại sao cần kiểm tra quyền của nhóm trên repository đã tồn tại?
4. Gỡ người dùng khỏi một nhóm có đảm bảo người đó mất toàn bộ quyền repository không? Vì sao?
5. Khi nào nên dùng Project permissions, khi nào cần Repository permissions?
6. Tại sao branch restrictions và merge checks vẫn cần thiết dù developer có Write?
7. Vì sao nhóm Admin cần ít thành viên và được rà soát thường xuyên?
8. Với workspace quản lý qua Atlassian Administration, phần nào cần kiểm tra ở Atlassian Admin và phần nào ở Bitbucket?

## 13. Tài liệu tham khảo chính thức

Các tài liệu dưới đây mô tả **Bitbucket Cloud**; workspace được quản lý qua Atlassian Administration có thể có luồng quản lý nhóm khác.

- [Atlassian — Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/): tạo nhóm, thành viên, quyền workspace và repository mặc định.
- [Atlassian — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): mời thành viên, default group và cấp quyền cho nhóm ở project/repository.
- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): mức Read/Write/Create/Admin, quyền kế thừa, thêm/gỡ nhóm và kiểm tra quyền.
- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): quyền Read/Write/Admin ở repository và quyền nhóm.
- [Atlassian — User is unable to create Bitbucket Cloud repositories](https://support.atlassian.com/bitbucket-cloud/kb/user-is-unable-to-create-bitbucket-cloud-repositories/): quyền tạo repository được quản lý ở project permissions; phân biệt Create và Admin.
- [Atlassian — Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/): lưu ý thiết lập nhóm và quyền sau khi chuyển workspace.

> **Ghi nhớ:** Quản lý theo nhóm giúp quyền bám sát vai trò và dễ thay đổi khi nhân sự luân chuyển. Hãy quản lý membership ở đúng nơi, gán quyền project cho phạm vi chung, chỉ dùng quyền repository cho ngoại lệ có lý do, và luôn kiểm tra cả quyền nhóm lẫn quyền cấp trực tiếp.
