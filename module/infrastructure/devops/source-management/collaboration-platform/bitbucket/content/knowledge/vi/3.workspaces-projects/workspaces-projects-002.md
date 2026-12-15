# Tạo workspace và lựa chọn cấu trúc quản lý nhóm

Khi một nhóm bắt đầu đưa mã nguồn lên Bitbucket, quyết định đầu tiên không chỉ là đặt tên repository. Nhóm cần xác định **workspace nào sở hữu kho mã, project nào gom các repository liên quan và ai được phép quản lý từng phạm vi**. Cấu trúc hợp lý giúp thành viên tìm đúng mã, quản trị viên áp dụng quyền nhất quán và nhóm mở rộng mà không phải di chuyển tài nguyên thường xuyên.

Bài học tập trung vào **Bitbucket Cloud**, nơi workspace là cấp tổ chức tài nguyên cao nhất trong Bitbucket. Bitbucket Data Center có mô hình khác: người quản trị làm việc với project và repository trong một instance; không áp dụng các bước tạo workspace của Cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của workspace, project, repository và branch trong cấu trúc Bitbucket Cloud.
2. Xác định khi nào nên tạo workspace riêng và khi nào nên dùng project trong workspace hiện có.
3. Tạo workspace mới qua Atlassian Administration theo mô hình quản trị hiện hành, hoặc nhận biết khi cần quản trị viên tổ chức cấp quyền.
4. Thiết kế quy ước đặt tên, nhóm repository và phân quyền theo vai trò của nhóm.
5. Kiểm tra cấu trúc, quyền truy cập và khả năng mở rộng trước khi đưa repository vào sử dụng.

## 2. Hiểu cấu trúc trước khi tạo

Trong Bitbucket Cloud, workspace là nơi chứa các project và repository mà nhóm sở hữu, cộng tác và quản lý. Một project gom các repository theo sản phẩm, miền nghiệp vụ hoặc luồng công việc. Repository chứa lịch sử Git, tệp và nhánh của một codebase.

```mermaid
flowchart TD
    O["Atlassian Administration<br/>Tổ chức, danh tính, quyền truy cập ứng dụng"]
    W["Bitbucket Cloud workspace<br/>Phạm vi sở hữu và quản trị"]
    P1["Project: PAYMENTS"]
    P2["Project: IDENTITY"]
    R1["Repository: checkout-api"]
    R2["Repository: billing-worker"]
    R3["Repository: identity-service"]
    B1["Branch: main / feature/*"]
    O --> W
    W --> P1
    W --> P2
    P1 --> R1
    P1 --> R2
    P2 --> R3
    R1 --> B1
```

Các cấp này giải quyết những câu hỏi khác nhau:

| Cấp | Vai trò | Ví dụ |
| --- | --- | --- |
| **Atlassian organization** | Quản lý tổ chức, người dùng, nhóm và quyền truy cập ứng dụng theo chính sách tổ chức. | `Sao Mai Engineering` |
| **Workspace** | Phạm vi Bitbucket Cloud chứa các project/repository, thiết lập workspace và quyền quản trị tương ứng. | `saomai-eng` |
| **Project** | Gom các repository liên quan và áp dụng quyền ở phạm vi nhiều repository. | `PAYMENTS` |
| **Repository** | Chứa một codebase và lịch sử Git của codebase đó. | `checkout-api` |
| **Branch** | Dòng phát triển bên trong repository để thực hiện thay đổi. | `main`, `feat/validate-cart` |

**Atlassian organization và Bitbucket workspace không phải một đối tượng.** Organization là phạm vi quản trị danh tính và ứng dụng Atlassian; workspace là phạm vi tài nguyên của Bitbucket Cloud. Một tổ chức có thể quản lý quyền truy cập Bitbucket cho nhân viên, trong khi các project và repository bên trong workspace vẫn có cấu hình quyền nội dung riêng.

URL repository trên Bitbucket Cloud có dạng:

```text
https://bitbucket.org/<workspace-id>/<repository-slug>
```

Ví dụ: `https://bitbucket.org/saomai-eng/checkout-api`. `workspace-id` là định danh dạng slug xuất hiện trong URL; `repository-slug` xác định repository. Hai giá trị này ảnh hưởng đến địa chỉ mà thành viên dùng để truy cập hoặc clone mã.

## 3. Quyết định ranh giới workspace

Không nên tạo một workspace mới chỉ vì một nhóm có tên riêng hoặc bắt đầu một dự án mới. Workspace là một ranh giới quản trị và sở hữu tương đối rộng. Hãy xem xét các tiêu chí sau:

| Tiêu chí | Nên cân nhắc workspace riêng khi... | Thường chỉ cần project khi... |
| --- | --- | --- |
| **Danh tính và tổ chức** | Đơn vị vận hành cần phạm vi quản trị người dùng hoặc ứng dụng riêng, chẳng hạn một công ty con có quy trình quản trị độc lập. | Các đội thuộc cùng tổ chức, dùng chung hệ thống danh tính và chính sách thành viên. |
| **Bảo mật và quyền truy cập** | Có ranh giới dữ liệu hoặc đối tác cần cô lập rõ ràng ở cấp workspace. | Các đội có thể chia sẻ workspace nhưng chỉ được xem project/repository được cấp quyền. |
| **Quản trị và trách nhiệm** | Có nhóm quản trị, chủ sở hữu và quy trình vận hành riêng. | Một nhóm quản trị chung có thể quản lý nhiều sản phẩm qua project permissions. |
| **Cách tổ chức công việc** | Tài nguyên cần thuộc một đơn vị sở hữu khác hoặc được quản lý theo chính sách độc lập. | Chỉ cần tách sản phẩm, miền nghiệp vụ, đội phát triển hoặc môi trường theo project/repository. |
| **Mở rộng** | Cần giữ độc lập quyền quản trị và vòng đời tài nguyên khi các đơn vị phát triển tách biệt. | Số lượng repository tăng nhưng các quy tắc và nhóm quản trị vẫn tương đồng. |

Một quy tắc thực hành tốt là **dùng ít workspace nhất có thể mà vẫn đáp ứng ranh giới sở hữu, quản trị và bảo mật**. Ví dụ, một công ty có các đội Payments, Identity và Platform cùng dùng một chính sách danh tính có thể tạo một workspace `saomai-eng`, sau đó tạo ba project tương ứng. Không cần tạo ba workspace chỉ vì có ba đội.

Ngược lại, nếu một đơn vị đối tác cần sở hữu kho mã, quản lý thành viên và áp dụng chính sách riêng, workspace tách biệt có thể phù hợp hơn. Việc tách workspace không tự bảo đảm an toàn: vẫn phải cấu hình quyền thành viên, quyền project/repository, chính sách nội dung công khai và thông tin xác thực.

### 3.1. Khi nào cấu trúc quá nhỏ hoặc quá lớn?

- **Một workspace cho mỗi repository:** tạo nhiều điểm quản trị, thành viên phải chuyển workspace thường xuyên và khó áp dụng quy ước chung. Chỉ cân nhắc khi repository thực sự thuộc một ranh giới sở hữu/quản trị riêng.
- **Một workspace cho mọi đối tượng bên ngoài:** có thể làm mờ ranh giới giữa mã nội bộ, mã đối tác và dữ liệu cần hạn chế. Hãy xem xét yêu cầu truy cập trước khi gom chung.
- **Một project cho toàn bộ repository:** phù hợp với nhóm nhỏ có cùng quyền và mục đích; trở nên khó quản lý khi sản phẩm, chủ sở hữu và quyền truy cập khác nhau.
- **Một project cho từng branch hoặc từng môi trường:** sai cấp tổ chức. Branch là luồng thay đổi trong repository; môi trường triển khai nên được quản lý bằng cấu hình CI/CD và deployment environments phù hợp.
- **Tách project theo tên đội trong khi quyền không theo đội:** làm cấu trúc khó hiểu. Project nên thể hiện ranh giới sản phẩm/nghiệp vụ hoặc nhóm repository có chính sách chung thực sự.

## 4. Tạo workspace Bitbucket Cloud

### 4.1. Kiểm tra trước khi tạo

Trước khi yêu cầu tạo workspace, hãy xác nhận:

1. Tổ chức đã có Atlassian organization và ai là organization admin hoặc user access admin.
2. Đã có workspace phù hợp mà nhóm có thể tham gia hay chưa. Nếu đã có workspace của công ty, hãy xem xét tạo project mới trong đó.
3. Tên hiển thị và workspace ID dự kiến có tuân theo quy ước tên của tổ chức không.
4. Ai sẽ chịu trách nhiệm quản trị workspace, thành viên, nhóm và nội dung.
5. Workspace cần chính sách riêng nào về nội dung công khai, quyền truy cập, fork và token.

Không tạo workspace thử nghiệm bằng tài khoản cá nhân rồi đưa mã công ty vào đó khi chưa thống nhất quyền sở hữu và quy trình quản trị. Quyền quản lý ứng dụng và dữ liệu nên thuộc tổ chức có trách nhiệm vận hành mã nguồn.

### 4.2. Luồng tạo workspace mới hiện hành

Với workspace Bitbucket Cloud mới thuộc một tổ chức Atlassian, việc khởi tạo được thực hiện trong **Atlassian Administration**:

1. Mở `https://admin.atlassian.com` và đăng nhập bằng tài khoản có quyền quản trị phù hợp.
2. Chọn **Atlassian apps** trong thanh điều hướng.
3. Chọn **Add app**, sau đó chọn **Bitbucket**.
4. Nhập tên workspace. Atlassian tạo workspace ID dựa trên tên này.
5. Xem lại thông tin và chọn **Agree and add** để tạo workspace.
6. Truy cập Bitbucket Cloud và kiểm tra workspace đã xuất hiện trong danh sách workspace của tài khoản.

Nếu tổ chức giới hạn việc tạo workspace hoặc cấp quyền sử dụng ứng dụng, người tạo có thể phải gửi yêu cầu để organization admin phê duyệt. Khi được cấp quyền, người dùng nhận thông báo mời và cần chấp nhận lời mời để truy cập workspace.

**Lưu ý về thay đổi sản phẩm:** Bitbucket Cloud đang chuyển việc quản trị workspace mới vào Atlassian Administration. Tài liệu Atlassian hiện hành nêu rõ không còn tạo workspace mới trực tiếp từ giao diện Bitbucket Cloud. Workspace cũ được quản trị trực tiếp trong Bitbucket có thể vẫn tồn tại theo mô hình cũ; Atlassian hiện không hỗ trợ chuyển đổi workspace cũ đó thành workspace thuộc organization trong Atlassian Administration. Vì vậy, hãy xác định mô hình quản trị của workspace đang dùng trước khi làm theo hướng dẫn giao diện.

### 4.3. Chọn tên và workspace ID

Nên chọn tên hiển thị dễ hiểu với thành viên, ví dụ `Sao Mai Engineering`. Workspace ID nên ngắn, ổn định, không chứa tên cá nhân và dễ dùng trong URL, ví dụ `saomai-eng`.

Phân biệt hai trường:

| Trường | Mục đích | Tác động khi đổi |
| --- | --- | --- |
| **Workspace name** | Tên hiển thị trong giao diện để thành viên nhận biết workspace. | Có thể đổi mà không làm thay đổi URL repository. |
| **Workspace ID** | Định danh dạng slug xuất hiện trong URL của repository, snippet và static website thuộc workspace. | Đổi ID làm thay đổi các URL đó; thành viên và tích hợp có thể phải cập nhật địa chỉ. |

Do đó, hãy chốt workspace ID theo tên tổ chức hoặc đơn vị ổn định, không theo một dự án ngắn hạn. Trước khi đổi ID, cần kiểm kê liên kết tài liệu, remote URL trong bản clone, webhook, pipeline, script và tích hợp bên ngoài.

### 4.4. Xác nhận workspace sau khi tạo

Sau khi tạo, quản trị viên nên kiểm tra:

- Workspace có đúng chủ sở hữu/tổ chức và đúng ID đã thống nhất.
- Nhóm quản trị có người chịu trách nhiệm và có người dự phòng khi quản trị viên chính vắng mặt.
- Thành viên truy cập được workspace theo vai trò; người chưa được cấp quyền không thể tự suy ra quyền truy cập chỉ từ URL.
- Chính sách nội dung công khai và quyền fork phù hợp với yêu cầu của tổ chức.
- Quy trình mời thành viên, thu hồi quyền và xử lý tài khoản rời tổ chức đã rõ ràng.

## 5. Thiết kế project và repository

### 5.1. Dùng project để gom các repository liên quan

Trong Bitbucket Cloud, project là cấp nhóm repository bên trong workspace. Project phù hợp để gom các repository có cùng sản phẩm, miền nghiệp vụ, chủ sở hữu hoặc chính sách truy cập. Quyền project có thể áp dụng cho toàn bộ repository thuộc project, giúp quản trị viên không phải cấp quyền từng repository một.

Ví dụ cấu trúc cho một công ty phát triển nền tảng thương mại điện tử:

```text
Workspace: saomai-eng
│
├── Project: PAYMENTS
│   ├── checkout-api
│   ├── billing-worker
│   └── payment-webhooks
│
├── Project: IDENTITY
│   ├── identity-service
│   └── account-portal
│
└── Project: PLATFORM
    ├── deployment-config
    └── observability-tools
```

Ví dụ này giúp người học tìm repository theo miền chức năng. Nếu một repository cần vòng đời, chủ sở hữu hoặc quyền truy cập khác hẳn các repository còn lại, hãy xem xét chuyển nó sang project phù hợp thay vì duy trì ngoại lệ quyền phức tạp.

### 5.2. Đặt tên project và project key

Khi tạo project, chọn **Create → Project**, nhập tên, project key và mô tả ngắn, sau đó tạo project. Chỉ workspace administrator mới có thể tạo project theo hướng dẫn Bitbucket Cloud hiện hành.

- **Project name:** tên dễ đọc, ví dụ `Payments`.
- **Project key:** mã ngắn, duy nhất trong workspace và được dùng trong URL project, ví dụ `PAY`.
- **Description:** nêu mục đích, phạm vi codebase và đội chịu trách nhiệm.
- **Visibility:** chọn project private hoặc public theo chính sách.

Quy ước gợi ý:

| Thành phần | Quy ước | Ví dụ |
| --- | --- | --- |
| Workspace name | Tên tổ chức hoặc đơn vị | `Sao Mai Engineering` |
| Workspace ID | Chữ thường, ngắn, ổn định | `saomai-eng` |
| Project name | Tên sản phẩm/miền nghiệp vụ | `Payments` |
| Project key | Chữ in hoa, ngắn, dễ nhớ | `PAY` |
| Repository | Tên chức năng hoặc dịch vụ, dùng dấu gạch nối | `checkout-api` |
| Branch | Loại thay đổi và mô tả ngắn | `feat/validate-cart` |

Tránh đưa số phiên bản, tên nhân viên hoặc tên sprint vào workspace ID/project key nếu chúng có thể thay đổi nhanh. Mô tả project nên nêu owner, mục tiêu và kênh liên hệ nội bộ theo quy ước của tổ chức.

### 5.3. Chọn ranh giới repository

Project không thay thế repository. Hãy tạo repository theo codebase có vòng đời và trách nhiệm phát triển rõ ràng:

- Một dịch vụ có thể build, test và phát hành độc lập thường phù hợp với repository riêng.
- Một ứng dụng có nhiều thành phần gắn chặt, thay đổi và phát hành cùng nhau có thể phù hợp với monorepo.
- Một thư viện dùng chung có thể là repository riêng nếu cần versioning, phân quyền hoặc phát hành độc lập.
- Không tạo repository riêng chỉ để chứa một branch, một pull request hoặc một môi trường triển khai.

Khi tạo repository trong Bitbucket Cloud, chọn workspace sở hữu, project, tên repository, quyền riêng tư và hệ thống quản lý phiên bản. Với mô-đun này, chọn Git nếu nhóm không có yêu cầu khác. Nên giữ repository ở chế độ **Private** trừ khi có lý do và phê duyệt rõ ràng để công khai mã.

Repository đã tồn tại trong workspace có thể được gán vào project thông qua thiết lập repository hoặc chức năng thêm repository hiện có của project. Theo tài liệu Bitbucket Cloud, không thể chuyển một public repository vào private project; cần kiểm tra trạng thái công khai trước khi sắp xếp lại.

## 6. Thiết kế quyền truy cập theo cấp

Một workspace có thể có nhiều thành viên, nhưng **là thành viên workspace không đồng nghĩa được quyền đọc hoặc ghi mọi repository**. Phải phân biệt quyền truy cập ứng dụng/workspace với quyền truy cập nội dung.

### 6.1. Mô hình workspace thuộc Atlassian organization

Với workspace mới được provision trong Atlassian Administration:

- **Organization admin hoặc user access admin** quản lý người dùng và cấp quyền truy cập ứng dụng Bitbucket trong tổ chức.
- **Workspace admin** được chỉ định trong Atlassian Administration để quản trị workspace.
- Quyền đối với nội dung Bitbucket như project và repository tiếp tục được cấu hình trong Bitbucket Cloud.

Vì vậy, khi nhân viên đăng nhập được Atlassian nhưng không thấy repository, cần kiểm tra cả quyền truy cập Bitbucket/workspace trong Atlassian Administration và quyền nội dung ở project/repository trong Bitbucket.

### 6.2. Quyền project trong Bitbucket Cloud

Bitbucket Cloud cung cấp bốn mức quyền project theo thứ bậc:

| Quyền | Khả năng chính | Khi nào dùng |
| --- | --- | --- |
| **Read** | Xem nội dung repository trong project. | Người cần đọc mã, kiểm tra hoặc tham khảo. |
| **Write** | Đọc và chỉnh sửa nội dung các repository trong project. | Lập trình viên đóng góp mã. |
| **Create** | Tạo repository trong project và có quyền Write trên các repository thuộc project. | Người phụ trách tạo repository theo quy trình đã duyệt. |
| **Admin** | Quản trị project và repository trong project, bao gồm thiết lập và quyền. | Chủ sở hữu kỹ thuật hoặc quản trị viên được ủy quyền. |

Các mức quyền có tính kế thừa: Admin bao gồm Create, Write và Read; Create bao gồm Write và Read. Vì Create cấp khả năng tạo repository và ghi vào các repository trong project, không nên cấp quyền này cho mọi thành viên chỉ vì họ cần đóng góp mã.

Quyền project áp dụng cho repository trong project. Nếu một repository có ngoại lệ quyền riêng, quản trị viên cần kiểm tra cả thiết lập repository. Khi gỡ người dùng khỏi project, việc đó không tự động xóa họ khỏi workspace hoặc thu hồi mọi quyền riêng đã cấp trực tiếp ở nơi khác.

### 6.3. Nhóm thành viên và workspace cũ

Nhóm (group) giúp gán quyền theo vai trò thay vì thêm từng người riêng lẻ. Có thể tổ chức nhóm theo trách nhiệm như:

| Nhóm ví dụ | Trách nhiệm | Quyền gợi ý |
| --- | --- | --- |
| `workspace-admins` | Quản trị workspace và chính sách chung | Workspace admin, giới hạn thành viên |
| `payments-maintainers` | Chịu trách nhiệm project Payments | Project Admin hoặc quyền phù hợp với trách nhiệm |
| `payments-developers` | Phát triển dịch vụ Payments | Project Write |
| `payments-readers` | Đọc mã và hỗ trợ kiểm tra | Project Read |
| `security-auditors` | Kiểm tra theo phạm vi được giao | Read ở các project cần kiểm toán |

Trong các workspace cũ được quản trị trực tiếp trong Bitbucket, user groups có thể chứa cả **default repository access** và **workspace member permissions**. Quyền mặc định của group có thể được áp dụng cho repository tạo mới; repository đã tồn tại cần được rà soát và cập nhật riêng. Không giả định thay đổi quyền mặc định sẽ tự sửa mọi repository cũ.

Với workspace được quản lý trong Atlassian Administration, hãy làm theo mô hình quản lý người dùng/nhóm tại organization; không áp dụng nguyên xi quy trình mời thành viên của workspace cũ. Trong cả hai mô hình, hãy dùng nhóm có tên rõ nghĩa, giới hạn số workspace admin và định kỳ rà soát thành viên.

## 7. Ví dụ thực hành: thiết kế workspace cho công ty Sao Mai

Giả sử Sao Mai có ba đội Payments, Identity và Platform. Các đội dùng cùng hệ thống tài khoản nhân viên, cùng bộ phận quản trị và cùng chính sách bảo vệ mã nguồn. Payments có ba repository, Identity có hai repository và Platform có hai repository.

**Bước 1 — Chọn ranh giới.** Một workspace `saomai-eng` là phù hợp vì ba đội cùng thuộc một tổ chức và có thể dùng chung quy trình quản trị. Không tạo workspace riêng cho từng đội chỉ để phân nhóm công việc.

**Bước 2 — Tạo workspace qua tổ chức.** Organization admin thêm Bitbucket trong Atlassian Administration, đặt tên `Sao Mai Engineering` và xác nhận workspace ID `saomai-eng`. Workspace admin được chỉ định để quản trị thiết lập workspace.

**Bước 3 — Tạo project.** Tạo `Payments` với key `PAY`, `Identity` với key `ID` và `Platform` với key `PLAT`. Mô tả từng project ghi rõ mục tiêu và đội chịu trách nhiệm.

**Bước 4 — Tạo repository.** Đặt `checkout-api`, `billing-worker`, `payment-webhooks` trong PAY; `identity-service`, `account-portal` trong ID; `deployment-config`, `observability-tools` trong PLAT. Giữ các repository private theo chính sách nội bộ.

**Bước 5 — Cấp quyền.** Cấp Project Write cho các nhóm phát triển tương ứng, Project Read cho nhóm kiểm toán khi cần, và Project Admin cho một số maintainer được ủy quyền. Chỉ workspace admin mới được quản lý thiết lập workspace; số người có quyền này cần được giới hạn.

**Bước 6 — Kiểm tra quyền thực tế.** Dùng tài khoản thử nghiệm hoặc nhờ thành viên từng vai trò xác nhận: Payments developer có thể truy cập repository Payments, không mặc nhiên truy cập Identity nếu chưa được cấp; người chỉ có Read không thể push mã; người không có quyền không nhìn thấy nội dung private.

Sơ đồ kết quả:

```mermaid
flowchart TD
    W["Workspace: saomai-eng"]
    P["PAY · Payments"]
    I["ID · Identity"]
    L["PLAT · Platform"]
    W --> P
    W --> I
    W --> L
    P --> A["checkout-api"]
    P --> B["billing-worker"]
    P --> C["payment-webhooks"]
    I --> D["identity-service"]
    I --> E["account-portal"]
    L --> F["deployment-config"]
    L --> G["observability-tools"]
```

## 8. Kiểm tra trước khi đưa vào vận hành

Hãy dùng danh sách sau khi thiết lập cấu trúc:

- [ ] Workspace thuộc đúng Atlassian organization và có chủ sở hữu rõ ràng.
- [ ] Workspace ID ngắn, đúng quy ước và đã được kiểm tra trước khi chia sẻ URL.
- [ ] Chỉ tạo workspace mới khi có nhu cầu về ranh giới sở hữu, bảo mật hoặc quản trị độc lập.
- [ ] Project phản ánh sản phẩm/miền nghiệp vụ hoặc nhóm repository có chính sách chung.
- [ ] Mỗi repository có mục đích, owner và phạm vi codebase rõ ràng.
- [ ] Project visibility và repository privacy được kiểm tra riêng; không suy ra repository private chỉ từ tên project.
- [ ] Quyền project được cấp theo nhóm và theo nguyên tắc tối thiểu cần thiết.
- [ ] Quyền repository riêng được rà soát để phát hiện ngoại lệ ngoài quyền project.
- [ ] Thành viên mới, thành viên rời nhóm và tài khoản đối tác có quy trình cấp/thu hồi quyền.
- [ ] Có người dự phòng chịu trách nhiệm quản trị workspace và project.

### 8.1. Hiểu đúng trạng thái public/private

Project và repository có thể có thiết lập hiển thị khác nhau. Trong Bitbucket Cloud, project private chỉ chứa repository private; project public có thể hiển thị thông tin project với mọi người nhưng repository bên trong vẫn có thể private. Vì vậy, phải kiểm tra **cả visibility của project và privacy của từng repository** trước khi chia sẻ liên kết ra ngoài.

Nếu workspace có yêu cầu cấm nội dung public, workspace admin có thể áp dụng chính sách ngăn nội dung công khai trong workspace và xử lý những project/repository public hiện có trước khi bật chính sách. Không dựa vào việc workspace có tên công ty hoặc repository khó đoán để coi mã nguồn đã được bảo vệ.

### 8.2. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Tạo workspace mới cho mỗi đội mà không có ranh giới quản trị riêng. | Phân tán thành viên, cấu hình và tài nguyên. | Ưu tiên project trong workspace chung. |
| Dùng một project cho các repository có chủ sở hữu và quyền hoàn toàn khác nhau. | Phải duy trì nhiều ngoại lệ quyền, khó kiểm toán. | Tách project theo ranh giới quyền hoặc trách nhiệm. |
| Cấp Project Admin/Create cho toàn bộ lập trình viên. | Mở rộng khả năng tạo repository hoặc thay đổi cấu hình ngoài nhu cầu. | Dùng Write cho người phát triển; chỉ định maintainer/admin có chủ đích. |
| Cho rằng thành viên workspace mặc nhiên được đọc mọi repository. | Chẩn đoán sai lỗi truy cập và cấp quyền quá rộng. | Kiểm tra quyền ứng dụng, project và repository theo từng cấp. |
| Đổi workspace ID sau khi đã tích hợp rộng. | URL repository và liên kết liên quan thay đổi. | Chốt ID sớm; lập kế hoạch cập nhật URL khi buộc phải đổi. |
| Đưa repository public vào private project. | Bitbucket Cloud không cho phép thao tác chuyển này. | Kiểm tra visibility trước khi sắp xếp repository vào project. |

## 9. Bitbucket Cloud và Bitbucket Data Center

Workspace là khái niệm tổ chức tài nguyên của **Bitbucket Cloud**. Trong **Bitbucket Data Center**, cấu trúc quản lý thông thường là instance → project → repository; người quản trị quản lý người dùng/nhóm và project permissions theo cấu hình của hệ thống tự vận hành. Do đó:

- Hướng dẫn tạo workspace qua `admin.atlassian.com` chỉ dành cho Bitbucket Cloud.
- Không tìm workspace trong Data Center như một cấp bắt buộc; hãy xác định project và repository trong instance.
- Data Center project cũng gom repository và hỗ trợ quản lý quyền theo nhóm ở cấp project.
- Quy trình xác thực, cấp quyền và giao diện quản trị phụ thuộc cấu hình Data Center của tổ chức.

Trước khi làm theo hướng dẫn, xác định URL dịch vụ và sản phẩm mà nhóm đang dùng. Không dùng ảnh chụp hoặc tên menu của Cloud để suy ra thao tác tương đương trong Data Center.

## 10. Tự kiểm tra

**Câu 1.** Công ty có bốn đội phát triển cùng dùng một hệ thống danh tính và cùng nhóm quản trị. Mỗi đội sở hữu một sản phẩm. Nên bắt đầu bằng bốn workspace hay một workspace với bốn project?  
**Đáp án:** Một workspace với bốn project thường phù hợp hơn. Chỉ tách workspace khi có ranh giới sở hữu, bảo mật hoặc quản trị độc lập.

**Câu 2.** Workspace ID là `saomai-eng`. Nếu đổi tên hiển thị workspace, URL repository có đổi không? Nếu đổi workspace ID thì sao?  
**Đáp án:** Đổi tên hiển thị không làm đổi URL repository. Đổi workspace ID làm thay đổi URL của repository, snippet và static website trong workspace.

**Câu 3.** Một lập trình viên cần push mã vào repository thuộc project Payments. Mức quyền project nào thường đáp ứng nhu cầu đóng góp mã mà không cấp quyền quản trị?  
**Đáp án:** Project Write. Create và Admin có quyền rộng hơn; không cấp nếu người dùng không cần tạo repository hoặc quản trị project.

**Câu 4.** Một người đã được cấp quyền truy cập Bitbucket trong Atlassian Administration nhưng không đọc được repository private. Cần kiểm tra gì?  
**Đáp án:** Kiểm tra người đó đã được cấp quyền vào đúng workspace hay chưa, sau đó kiểm tra project permissions và repository permissions trong Bitbucket Cloud. Quyền sử dụng ứng dụng không tự động cấp quyền đọc mọi repository.

**Câu 5.** Nhóm muốn gom ba repository hiện có vào một project private. Một repository đang public. Có thể chuyển trực tiếp cả ba vào project private không?  
**Đáp án:** Không thể chuyển public repository vào private project trong Bitbucket Cloud. Cần xử lý visibility của repository theo chính sách trước khi sắp xếp lại.

**Câu 6.** Nhóm đang dùng Bitbucket Data Center tự quản trị. Có nên truy cập `admin.atlassian.com` để tạo workspace theo bài này không?  
**Đáp án:** Không. Data Center sử dụng mô hình instance → project → repository; quy trình tạo workspace ở Atlassian Administration dành cho Bitbucket Cloud.

## 11. Ghi nhớ

Hãy chọn **workspace theo ranh giới sở hữu, quản trị và bảo mật**; chọn **project theo nhóm repository có chung mục đích hoặc chính sách**; chọn **repository theo codebase và vòng đời phát triển**. Cấp quyền theo vai trò ở đúng cấp và kiểm tra quyền thực tế trước khi đưa mã nguồn vào sử dụng. Với Bitbucket Cloud mới, workspace được tạo và quản lý quyền truy cập ứng dụng qua Atlassian Administration, còn quyền nội dung project/repository vẫn được cấu hình trong Bitbucket.

### Tài liệu tham khảo

- [Atlassian — Join or create a workspace](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/): quy trình tạo workspace Cloud mới trong Atlassian Administration.
- [Atlassian — What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/): vai trò workspace, mô hình quản trị mới và tác động khi đổi workspace ID.
- [Atlassian — Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/): tạo project, project key và visibility.
- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): các mức quyền Read, Write, Create và Admin.
- [Atlassian — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): cấp quyền workspace, nhóm thành viên và quyền repository.
- [Atlassian — Add repositories to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-repositories-to-a-project/): thêm repository hiện có vào project và giới hạn visibility.
- [Atlassian — Creating projects in Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver101/creating-projects-1721010589.html): mô hình project trong Bitbucket Data Center.
