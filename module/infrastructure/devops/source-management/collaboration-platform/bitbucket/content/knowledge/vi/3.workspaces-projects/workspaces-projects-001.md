# Phạm vi quản lý của workspace và project trong Bitbucket Cloud

> **Chương:** Workspace và project  
> **Module:** `COLLABORATION_BITBUCKET` — học cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Pipelines, webhook, runner và bảo mật.  
> **Phạm vi bài học:** Bitbucket **Cloud**. Giao diện, quyền khả dụng và một số tính năng có thể khác theo gói dịch vụ hoặc cách tổ chức quản lý tài khoản Atlassian.

Khi một nhóm có nhiều dịch vụ và nhiều người tham gia, không thể quản lý mã nguồn chỉ bằng danh sách repository rời rạc. Bitbucket Cloud dùng **workspace** để gom tài nguyên và quản trị thành viên ở phạm vi chung; trong workspace, **project** gom những repository có chung sản phẩm hoặc luồng công việc và cho phép quản lý một số chính sách đồng nhất. Mã Git, branch, commit và pull request thực tế vẫn nằm ở **repository**.

Bài học này giúp trả lời ba câu hỏi thực tế: *Cấu hình nào có phạm vi toàn workspace? Cấu hình nào áp dụng cho một project gồm nhiều repository? Khi nào phải đi vào từng repository?*

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Vẽ đúng quan hệ giữa **workspace → project → repository** trong Bitbucket Cloud.
2. Nêu được tài nguyên và quyền quản trị thường nằm ở từng cấp, phân biệt **thành viên workspace**, **quyền project** và **quyền repository**.
3. Chọn cấp phù hợp để đặt quyền truy cập, người review mặc định, branch restrictions, merge checks và cấu hình Pipelines.
4. Giải thích cách một project tác động đến các repository hiện có và repository mới, cũng như các ngoại lệ cần kiểm tra.
5. Kiểm tra tình huống người dùng không nhìn thấy repository, không tạo được repository hoặc không merge được PR mà không tự ý nới quyền.

**Điều kiện thực hành:** Có tài khoản Bitbucket Cloud và quyền xem tối thiểu một workspace, project và repository. Bạn có thể đọc các khu vực hiển thị; tạo project hoặc thay đổi quyền cần vai trò quản trị tương ứng. Ví dụ tên tài nguyên trong bài là giả định.

## 2. Ba cấp quản lý và ranh giới của chúng

Xem cấu trúc của nhóm xây dựng một nền tảng thương mại điện tử:

```text
Bitbucket Cloud
└── Workspace: commerce-team
    ├── Members / User groups / Workspace settings
    ├── Project: PAYMENTS
    │   ├── Project permissions
    │   ├── Project branch restrictions / Default reviewers
    │   ├── Repository: payment-api
    │   │   ├── Source / Branches / Commits / Pull requests
    │   │   ├── Pipelines / Deployments
    │   │   └── Repository settings
    │   └── Repository: payment-worker
    └── Project: STOREFRONT
        ├── Project permissions
        └── Repository: storefront-web
```

Đây là **cấu trúc quản trị**, không phải cây thư mục Git. Ba repository là ba kho Git độc lập; không có cơ chế tự động dùng chung commit, branch hoặc PR chỉ vì hai repository cùng project.

| Cấp | Phạm vi chính | Những việc tiêu biểu | Không nên nhầm với |
| --- | --- | --- | --- |
| **Workspace** | Không gian hợp tác bao trùm các project và repository thuộc workspace | Danh tính workspace, thành viên/nhóm, quản trị workspace, biến CI dùng chung, quản lý gói dịch vụ | Một repository chứa toàn bộ mã |
| **Project** | Nhóm repository **trong cùng một workspace** | Tổ chức repository theo sản phẩm, thiết lập project permissions, branch restrictions, default reviewers, branching model và một số chiến lược merge | Project của Jira hoặc một nhánh Git |
| **Repository** | Một kho Git và vòng đời thay đổi mã của nó | File, lịch sử, branch, PR, review, pipeline chạy theo repo, webhook, biến và quyền riêng của repo | Một thư mục con của project |

Có thể ghi nhớ:

- **Workspace** trả lời: *Đội/đơn vị nào sở hữu và quản trị nhóm tài nguyên này?*
- **Project** trả lời: *Những repository nào cùng phạm vi sản phẩm, và nhóm cần chính sách chung nào?*
- **Repository** trả lời: *Mã nguồn nào đang thay đổi, ai được làm gì với kho Git này, build/PR nào có kết quả gì?*

**Phạm vi không gian:** project thuộc **một workspace**, repository thuộc **một project** trong workspace đó. Một repository không cùng lúc nằm trong hai project. Việc tạo hoặc chuyển repository vào project phải xét đúng workspace; thay đổi project không làm hai repository hợp nhất lịch sử Git.

### 2.1. Hai loại định danh dễ nhầm

- **Workspace ID/slug:** định danh xuất hiện trong URL repository Bitbucket Cloud, ví dụ `https://bitbucket.org/commerce-team/payment-api/`.
- **Project key:** mã ngắn như `PAYMENTS`, dùng để nhận diện project trong giao diện và URL project; khác với repository slug `payment-api`.
- **Repository slug:** định danh riêng của kho mã trong URL repository.

Ví dụ minh họa:

```text
Workspace ID:  commerce-team
Project name:  Payment Services
Project key:   PAYMENTS
Repository:    payment-api
Repository URL: https://bitbucket.org/commerce-team/payment-api/
```

Điểm quan trọng: **project key không mặc định là một đoạn trong URL repository**. Không suy ra địa chỉ clone của repository từ project key; hãy lấy URL clone trực tiếp tại repository.

## 3. Workspace quản lý những gì?

Một workspace tạo ranh giới quản trị cho nhóm cộng tác. Trong Bitbucket Cloud, thành viên có thể thuộc nhiều workspace và chỉ thấy những tài nguyên mà quyền của họ cho phép. Vì vậy, **đang đăng nhập đúng tài khoản** không đồng nghĩa **đang ở đúng workspace** hoặc **có quyền xem mọi repository trong workspace**.

### 3.1. Thành viên, nhóm và vai trò quản trị

Workspace thường có các chức năng như:

- **Quản lý thành viên:** mời người dùng, kiểm tra người đang có quyền và vai trò của họ.
- **User groups:** gom người dùng theo trách nhiệm, chẳng hạn `developers`, `reviewers`, `release-managers`, để cấp và kiểm tra quyền dễ hơn.
- **Workspace administration:** cấu hình và quản trị tài nguyên chung. Quyền quản trị workspace rộng hơn quyền chỉ được đọc hoặc ghi một repository.
- **Quản lý các project và repository** thuộc workspace, ở mức vai trò phù hợp.
- **Kế hoạch sử dụng/billing và cấu hình tổ chức liên quan** mà quản trị viên được phép thấy.

Ví dụ một nhân viên thuộc group `developers` trong workspace có thể được cấp **Write** tại project `PAYMENTS` nhưng chỉ **Read** tại project `STOREFRONT`. Thành viên workspace không tự động có quyền push vào tất cả các repository.

**Phân biệt quản trị viên:** workspace admin có quyền quản trị ở cấp workspace; project admin được giao quản trị project cụ thể; repository admin quản trị một kho mã cụ thể. Vai trò quản trị tổ chức Atlassian (nếu công ty dùng Atlassian Administration) còn là một lớp quản trị riêng; không tự đồng nhất tên gọi giữa các lớp.

### 3.2. Những cấu hình dùng chung ở workspace

Một ví dụ quan trọng là **Workspace variables** cho Bitbucket Pipelines. Biến được định nghĩa ở workspace có thể được sử dụng trong các build của repository thuộc workspace, giảm lặp cấu hình như địa chỉ registry hoặc thông số chung.

```text
Workspace settings
└── Pipelines
    └── Workspace variables
        ├── CONTAINER_REGISTRY_HOST=registry.example.test
        └── COMPANY_ENV=training
```

Các giá trị trên chỉ để minh họa. Biến trùng tên ở phạm vi thấp hơn có thể ghi đè giá trị workspace theo thứ tự ưu tiên của Pipelines; đừng coi workspace variable là cấu hình bất biến cho mọi repository. Cũng cần hạn chế người có quyền quản lý giá trị nhạy cảm và đánh dấu **secured** khi thích hợp.

Một số cơ chế xác thực hoặc runner cũng có tùy chọn cấu hình ở cấp workspace và cấp thấp hơn. Khi thao tác, luôn xem nhãn trong giao diện để biết **phạm vi thực tế** của credential, runner hoặc tài nguyên.

### 3.3. Ranh giới bảo mật giữa các workspace

Tách workspace có thể hữu ích khi các nhóm cần chủ sở hữu, thành viên hoặc chính sách quản trị khác nhau; tuy nhiên việc tạo thêm workspace không tự thực hiện thiết kế phân quyền tốt. Cần xem danh sách thành viên, group, quyền project/repo, token và tích hợp trên từng workspace.

Ví dụ: nhóm nội bộ và nhóm đối tác cùng cộng tác trên dự án nhưng không cần xem toàn bộ mã. Trước khi mời đối tác vào workspace hiện có, hãy đánh giá phạm vi truy cập project/repository cần thiết và cơ chế chia sẻ phù hợp; cấp đúng quyền tối thiểu. Đừng dùng workspace membership như bằng chứng rằng mọi người đã được phép xem mã nhạy cảm.

## 4. Project quản lý những gì?

**Project** là lớp nhóm repository và áp dụng quản trị theo **nhóm repository**. Với mô hình ví dụ, `PAYMENTS` có thể tập hợp `payment-api`, `payment-worker` và sau này là `payment-gateway`. Tên project, key, mô tả và trạng thái hiển thị giúp người dùng tìm đúng phạm vi.

Trong giao diện Bitbucket Cloud, mở **Projects → View all projects → chọn project → … → Settings** để tìm các thiết lập cấp project, tùy quyền và phiên bản giao diện.

### 4.1. Tên, key, mô tả và tính riêng tư của project

Thông tin **Project details** thường gồm:

| Thuộc tính | Tác dụng | Ví dụ |
| --- | --- | --- |
| **Name** | Tên hiển thị cho người dùng | `Payment Services` |
| **Key** | Mã định danh ngắn dùng trong đường dẫn/điều hướng project | `PAYMENTS` |
| **Description** | Mô tả mục đích nhóm repository | `API và job xử lý thanh toán` |
| **Privacy** | Quy định project hiển thị công khai hay riêng tư | `Private` |
| **Avatar** | Nhận diện hình ảnh của project | Biểu tượng nhóm |

Cần tách bạch **privacy của project** và **quyền trên repository**:

- **Private project** chỉ có thể chứa **private repositories**.
- **Public project** có thể chứa cả repository công khai lẫn riêng tư; project công khai **không** biến repository riêng tư thành công khai.
- Người dùng vẫn cần quyền thích hợp mới đọc hoặc ghi được private repository.
- Không thể đưa một public repository vào private project mà giữ nguyên trạng thái như vậy.

Nếu chuyển repository giữa project, kiểm tra lại quyền và các chính sách project có thể áp dụng; không chỉ nhìn tên project mới.

### 4.2. Project permissions: cấp quyền cho một nhóm repository

Đây là chức năng quan trọng nhất khi nhiều repository cùng thuộc một project. Các quyền được cấp ở project áp dụng cho **các repository hiện có và repository được tạo sau này** trong project.

| Quyền project | Ý nghĩa |
| --- | --- |
| **Read** | Đọc các repository thuộc project |
| **Write** | Bao gồm Read; có thể đóng góp nội dung mã trong repository thuộc project |
| **Create** | Bao gồm Write và Read; có thể **tạo repository trong project** |
| **Admin** | Quản trị project và repository thuộc project, bao gồm thiết lập và quyền |

Thứ bậc quyền: `Read → Write → Create → Admin` (mỗi mức cao hơn bao hàm mức thấp hơn). **Create ở đây nghĩa là tạo repository trong project, không phải tự tạo project mới**. Theo hướng dẫn Bitbucket Cloud, việc tạo **project** thuộc quyền workspace admin.

Ví dụ cấp quyền theo nhóm:

| Group | Project PAYMENTS | Project STOREFRONT | Giải thích |
| --- | --- | --- | --- |
| `payments-dev` | Write | Không cấp tại project | Sửa mã trong các repository thanh toán |
| `qa-team` | Read | Read | Đọc mã và kết quả review; không mặc nhiên được push |
| `payments-maintainers` | Admin | Không cấp tại project | Quản trị chính sách project thanh toán |
| `new-repo-creators` | Create | Không cấp tại project | Được tạo repo mới ở `PAYMENTS` |

**Chú ý về quyền hiệu lực:** quyền thực tế của một người có thể đến từ nhiều nguồn như project permissions, quyền repository được cấp riêng và các group khác. Nếu xóa quyền project của một người, quyền được cấp ở workspace hoặc trực tiếp tại repository **không tự biến mất**. Repository admin có thể xem những quyền kế thừa từ project nhưng không được sửa chúng tại repo. Muốn kiểm tra tại sao một người vẫn có quyền, hãy lần theo **tất cả đường cấp quyền**, thay vì chỉ nhìn một trang.

### 4.3. Branch restrictions và merge checks cấp project

Tại project, quản trị viên có thể thiết lập **Branch restrictions** áp dụng cho toàn bộ repository trong project, ví dụ:

```text
Project PAYMENTS
└── Branch restrictions
    ├── main: hạn chế push trực tiếp
    ├── main: giới hạn người được merge
    └── main: đề xuất/đòi hỏi approval, build thành công hoặc task đã giải quyết
```

Các quy tắc branch ở cấp project được **thực thi trên từng repository thuộc project**. Điều này hữu ích khi tất cả dịch vụ thanh toán cần quy trình PR và review thống nhất. Repository vẫn có thể có quy tắc riêng; nếu có nhiều quy tắc trùng vùng áp dụng, phải kiểm tra **quy tắc hiệu lực** thay vì mặc định rằng quy tắc repo luôn thắng.

**Merge checks** có thể nhắc nhở về approval, task và build; việc **chặn merge khi điều kiện chưa đạt** tùy chế độ cấu hình và tính năng/gói dịch vụ (ví dụ Bitbucket Premium). Đừng ghi trong quy định nội bộ rằng mọi merge check đều luôn chặn merge trên mọi gói.

Ví dụ vận hành:

1. Admin đặt hạn chế push trực tiếp vào `main` và merge checks ở project `PAYMENTS`.
2. Developer có quyền Write vào repository `payment-api`, push lên nhánh tính năng và mở PR về `main`.
3. Người review xem diff và Pipeline; nếu có điều kiện chưa đạt, PR cần được xử lý theo chính sách.
4. Khi có thêm repository `payment-gateway` trong `PAYMENTS`, các branch restrictions ở project cũng áp dụng cho repository đó.

### 4.4. Default reviewers, branching model và merge strategy

Ngoài quyền truy cập, project còn là chỗ chuẩn hóa một số thói quen cộng tác:

- **Default reviewers:** chỉ định reviewer mặc định cho PR trong repository của project. Repository có thể có thiết lập riêng thay thế hành vi mặc định của project; kiểm tra khi một PR không tự thêm đúng người.
- **Branching model:** gợi ý các loại branch như `feature/`, `release/`, `hotfix/`, cùng nhánh phát triển/production theo cách nhóm tổ chức Git.
- **Merge strategies:** xác định cách hình thành lịch sử khi gộp PR. Thiết lập project phản ánh vào repository **mới tạo** trong project; với repository **được thêm vào project sau đó**, có thể phải vào repository và chọn kế thừa thiết lập project.

Điểm dễ nhầm: **không phải mọi cài đặt project đều kế thừa theo cùng một cơ chế**. Project permissions và project branch restrictions có tính áp dụng toàn project; merge strategies có ngoại lệ về repository được chuyển/thêm vào. Khi thiết kế quy trình nhóm, hãy kiểm tra một repository đã tồn tại và một repository mới để xác nhận hành vi.

### 4.5. Các tính năng bảo mật ở phạm vi project

Bitbucket Cloud hỗ trợ những cơ chế truy cập dành cho project, chẳng hạn **Project access keys** cho truy cập Git theo phạm vi project. Theo tài liệu, project access key dùng để đọc/clone các repository thuộc project và không tự có quyền push. **Project access tokens** cũng tồn tại, nhưng tính năng và phạm vi API của token cần xem gói dịch vụ (có tính năng Premium) và scope được cấp.

Phân biệt:

| Cơ chế | Phạm vi minh họa | Lưu ý |
| --- | --- | --- |
| **Người dùng + group + Project permissions** | Nhân viên làm việc với repo trong project | Dùng quyền tối thiểu theo vai trò |
| **Project access key** | Máy tự động clone/pull một hoặc nhiều repo của project | Không dùng như quyền write mặc định |
| **Project access token** | Tích hợp/API được cấp scope cho project | Kiểm tra gói dịch vụ, quyền và vòng đời token |
| **Repository access key/token** | Một repository | Phạm vi hẹp hơn khi chỉ cần một repo |
| **Workspace credential/tài nguyên** | Nhiều project/repository | Chỉ dùng nếu thực sự cần phạm vi rộng |

Không nhúng token hoặc khóa riêng vào repository, tài liệu PR hoặc log; đặt secret ở nơi quản lý bí mật phù hợp và luân chuyển khi cần.

## 5. Repository là ranh giới của mã nguồn và luồng thay đổi

Project quản lý **tập hợp** repository, còn repository chứa phần lớn thao tác Git hằng ngày:

- **Source / Branches / Commits:** tệp tại một nhánh/commit, các nhánh và lịch sử mã.
- **Pull requests:** thay đổi giữa nhánh nguồn/đích, reviewer, comment, tasks, merge.
- **Repository permissions:** quyền riêng cho user/group tại repo, bên cạnh quyền được cấp từ project.
- **Repository settings:** quyền repo, branch restrictions riêng, webhook, cấu hình liên quan đến CI/CD và các tính năng khác.
- **Pipelines / Deployments:** lần chạy CI, step/log, môi trường triển khai của repository.

Ví dụ `payment-api` và `payment-worker` cùng project `PAYMENTS` nhưng mỗi repository có PR #12 riêng, branch `main` riêng và pipeline riêng. “PR đã merge ở project” là cách nói không chính xác; hãy chỉ rõ PR thuộc **repository nào**.

### 5.1. Những gì không tự dùng chung theo project

Không nên suy rằng project sẽ tự:

- Gộp mã hai repository thành một cây mã hoặc đồng bộ commit/branch giữa chúng.
- Chạy một pipeline của repo này khi repo khác được push, nếu chưa thiết kế tích hợp phù hợp.
- Biến một repository riêng tư thành công khai vì project đang public.
- Cấp quyền truy cập một repository thuộc workspace khác chỉ vì cùng tên project.
- Dùng chung toàn bộ repo variables, webhook và deployment settings chỉ nhờ cùng project.

Ví dụ, `bitbucket-pipelines.yml` là file trong **từng repository**. **Workspace variables** có phạm vi dùng chung workspace; **repository variables** và **deployment variables** có phạm vi hẹp hơn. Các biến Pipelines trùng tên có thứ tự ưu tiên theo tài liệu: `Pipeline > Deployment > Repository > Workspace`.

### 5.2. Chọn đúng cấp cấu hình

| Yêu cầu của nhóm | Cấp nên kiểm tra đầu tiên | Vì sao |
| --- | --- | --- |
| Mời thành viên vào workspace hoặc quản lý user groups | **Workspace settings** | Chủ thể và nhóm thành viên thuộc workspace |
| Dùng một giá trị cấu hình CI chung cho nhiều repo | **Workspace settings → Pipelines → Workspace variables** | Phạm vi dùng chung nhiều repository |
| Cấp Write cho nhóm trên **mọi repo** của một product | **Project settings → Project permissions** | Áp dụng cả repo cũ và repo mới trong project |
| Cho phép một người tạo **repository trong project** | **Project permissions → Create** | Create khác với quyền tạo project |
| Áp quy tắc bảo vệ `main` cho mọi repo của một project | **Project settings → Branch restrictions** | Chính sách nhóm repository |
| Tự thêm reviewer cho các PR của nhóm repository | **Project settings → Default reviewers** | Review mặc định ở phạm vi project |
| Cấu hình branching model chung | **Project settings → Branching model** | Thống nhất quy ước nhánh |
| Chỉ cấp quyền cho một repo đặc biệt | **Repository settings → Repository permissions** | Cần phạm vi repo cụ thể |
| Đổi lệnh chạy test hoặc build | **Repository → Source → bitbucket-pipelines.yml** | Định nghĩa CI nằm trong Git của repo |
| Điều tra pipeline đang lỗi | **Repository → Pipelines** | Mỗi run gắn với repo và commit |
| Chọn secret riêng của repo/triển khai | **Repository settings → Pipelines / Deployments** | Secret cần tách theo mục đích và môi trường |
| Tạo webhook khi repo có push hoặc PR | **Repository settings → Webhooks** | Hook gắn với sự kiện của repository |
| Kiểm tra ai có quyền merge PR cụ thể | **Repository + Project branch restrictions, merge checks và quyền hiệu lực** | Chính sách nhiều cấp có thể cùng tác động |

## 6. Hướng dẫn định vị trong Bitbucket Cloud

Giao diện có thể thay đổi, nhưng cách đi từ phạm vi rộng đến hẹp vẫn giống nhau.

### 6.1. Tìm workspace

1. Đăng nhập Bitbucket Cloud.
2. Mở ảnh đại diện/tài khoản và danh sách workspace (có thể có mục **All workspaces**).
3. Chọn đúng workspace; kiểm tra tên workspace ở vùng điều hướng.
4. Nếu có quyền quản trị, vào **Settings → Workspace settings** để xem nhóm thành viên, thiết lập chung và các mục Pipelines.

Nếu không tìm thấy workspace mong đợi, kiểm tra lời mời, tài khoản đăng nhập và quyền được cấp. Không tự suy ra lỗi hệ thống chỉ vì workspace không xuất hiện trong danh sách.

### 6.2. Tìm project và quyền project

1. Ở workspace đã chọn, mở **Projects** rồi **View all projects**.
2. Mở project theo name hoặc key; xem mô tả và danh sách repo.
3. Chọn menu **… → Settings** gần tên project.
4. Trong **Project permissions**, xem user/group và các mức Read/Write/Create/Admin.
5. Kiểm tra thêm **Branch restrictions**, **Default reviewers**, **Branching model**, **Merge strategies** nếu vai trò cho phép.

Cần thông báo với quản trị viên **đúng project key**, repository mẫu và hành động cần thực hiện. Ví dụ: “Trong project PAYMENTS, group qa-team cần quyền Read để review repository payment-api”.

### 6.3. Tìm repository và quyền repository

1. Từ project, mở repository tương ứng.
2. Đọc lại breadcrumb/workspace và repository slug; kiểm tra branch mặc định.
3. Mở **… → Settings** cạnh tên repository để tìm các mục quản trị.
4. Khi xét quyền, đối chiếu quyền ở **project** và **repository**; repo admin có thể thấy quyền kế thừa nhưng không sửa trực tiếp quyền project tại đây.

### 6.4. Đưa repository vào project phù hợp

Với quyền tương ứng, bạn có thể tạo repository từ project hoặc thay đổi trường **Project** trong **Repository settings** để chuyển một repository hiện có sang project khác **thuộc cùng workspace**. Bitbucket yêu cầu lựa chọn project cho repository mới trong mô hình Projects.

Trước khi di chuyển, cần xem:

- **Tính riêng tư:** không đặt public repo vào private project.
- **Quyền truy cập:** người được quyền ở project cũ có thể khác project mới; quyền riêng tại repo cần kiểm tra.
- **Quy tắc chung:** branch restrictions và review/merge settings cấp project mới có thể thay đổi cách làm việc.
- **Liên kết/tích hợp:** xác minh workflow, PR, CI và tài liệu phụ thuộc chính sách project trước và sau thay đổi.

Di chuyển repository sang project khác là thay đổi **phân loại/quản trị**; không tự động đồng nghĩa chuyển **ownership sang workspace khác**.

## 7. Tình huống thực tế: tổ chức nhóm phát triển thanh toán

Một nhóm có ba repository: `payment-api`, `payment-worker`, `storefront-web`; hai nhóm kỹ sư Payment và Frontend, thêm một nhóm QA. Mục tiêu là chỉ nhóm Payment được thay đổi dịch vụ thanh toán, nhưng QA có thể đọc cả hai lĩnh vực.

### Thiết kế đề xuất

```text
Workspace: commerce-team
  User groups:
    payments-dev
    frontend-dev
    qa-team

  Project: PAYMENTS (private)
    Repositories:
      payment-api (private)
      payment-worker (private)
    Permissions:
      payments-dev → Write
      qa-team      → Read
    Project branch restrictions:
      main → review qua PR, hạn chế push trực tiếp
    Project default reviewers:
      payments-maintainers

  Project: STOREFRONT (private)
    Repository:
      storefront-web (private)
    Permissions:
      frontend-dev → Write
      qa-team      → Read
```

**Bước triển khai ở cấp quản trị** (trên workspace thử nghiệm, bởi người có quyền):

1. Workspace admin chuẩn bị user groups/nhóm thành viên và tạo hai project.
2. Đưa các repository về đúng project, bảo đảm trạng thái private phù hợp.
3. Tại **Project permissions**, cấp Read/Write/Create/Admin theo nhu cầu thực tế, hạn chế cấp Admin đại trà.
4. Đặt **project branch restrictions** và các **default reviewers** phục vụ code review.
5. Tại từng repository, xem **repository-specific settings** và cấu hình `bitbucket-pipelines.yml`, repo variables, webhook hoặc runner khi cần.
6. Mở PR thử trong repository được phép; kiểm tra reviewer, build và merge checks; không merge khi chưa hoàn thành quy trình đã thống nhất.

**Kết quả dự kiến:** một kỹ sư Payment có thể push nhánh tính năng vào `payment-api` nếu được cấp Write và không có branch restriction cấm thao tác đó; không vì thế có quyền ghi vào `storefront-web`. Nhóm QA có quyền Read thì có thể kiểm tra mã trong phạm vi được cấp, nhưng không mặc nhiên được push.

Từ đây nhóm có thể mở rộng project `PAYMENTS` thêm `payment-gateway` mà không cần lần lượt cấp lại **project permissions** cho từng repository mới.

## 8. Chẩn đoán các nhầm lẫn thường gặp

| Hiện tượng | Điều cần kiểm tra | Hướng xử lý đúng |
| --- | --- | --- |
| “Tôi là thành viên workspace nhưng không thấy repo X” | Workspace hiện tại, quyền project, quyền repo, privacy | Đề nghị cấp quyền tối thiểu tại project/repo thích hợp |
| “Tôi có Write nhưng không tạo được repo mới” | Project permission có mức **Create** hoặc Admin không? | Hỏi project admin cấp đúng mức, tránh cấp Admin khi chỉ cần Create |
| “Tôi có Write nhưng không push thẳng vào main” | Branch restrictions ở project và repo | Dùng branch + PR theo chính sách; không tự gỡ hạn chế |
| “PR có approval mà chưa được merge” | Merge checks, build, tasks, nhánh đích, quyền merge | Giải quyết điều kiện chưa đạt, kiểm tra tính bắt buộc của merge check |
| “Xóa quyền user ở project mà user vẫn thấy repo” | Quyền riêng ở repository hoặc từ group/nguồn khác | Kiểm tra mọi đường cấp quyền |
| “Reviewer mặc định không xuất hiện trong PR” | Project default reviewers và thiết lập ở repository | Xem repo có cấu hình ghi đè hay không |
| “Chuyển repository sang project mà chiến lược merge không như mong đợi” | Thiết lập Merge strategies và cơ chế kế thừa ở repo đã chuyển | Xem có cần bật kế thừa project settings ở repo |
| “Dùng workspace variable mà CI nhận giá trị khác” | Repository/deployment/pipeline variable cùng tên | Kiểm tra ưu tiên `Pipeline > Deployment > Repository > Workspace` |
| “Project public nên ai cũng xem được mã?” | Privacy của **repository** | Xác nhận repo public/private; private repo vẫn yêu cầu quyền |
| “Không tạo được project mới dù có Create” | Người dùng có phải workspace admin? | Phân biệt tạo **project** với tạo **repository trong project** |

## 9. Bài thực hành và câu hỏi tự kiểm tra

### Thực hành A: quan sát, không thay đổi cấu hình

Chọn một workspace và project mà bạn có quyền xem. Ghi lại:

1. **Workspace ID**, tên project, **project key** và tên/slug của một repository.
2. Sơ đồ `workspace → project → repository` với tối thiểu một đường đi đúng.
3. Một nhóm người dùng có quyền đọc/ghi repository (nếu giao diện cho phép xem).
4. Các mục **Project permissions**, **Branch restrictions**, **Default reviewers** (nếu bạn đủ quyền thấy).
5. Khu vực có **Repository settings**, **Source**, **Pull requests** và **Pipelines**.

Với menu bạn không có quyền mở, ghi rõ “chưa có quyền truy cập”, không suy đoán cấu hình và không xin mật khẩu hoặc token của người khác.

### Thực hành B: thiết kế quyền cho một nhóm mới

Giả sử workspace `commerce-team` tạo project `INVENTORY` với hai repository `inventory-api` và `inventory-sync`. Nhu cầu:

- Nhóm `inventory-dev` cần sửa code và tạo branch, nhưng không cần quản trị project.
- Một maintainer cần **tạo repository mới** trong project.
- QA chỉ cần đọc và review.
- Mọi repository trong `INVENTORY` cần hạn chế push trực tiếp vào `main` và áp dụng quy trình kiểm tra PR.
- Hai repository có lệnh build khác nhau, nhưng cùng dùng tên registry nội bộ.

**Đáp án gợi ý:**

- Cấp `inventory-dev → Write`, `QA → Read`, maintainer có thể dùng **Create** nếu chỉ cần tạo repo và đóng góp mã.
- Đặt branch restrictions/merge checks ở **Project settings** theo yêu cầu và khả năng gói dịch vụ.
- Giữ cấu hình lệnh build trong **`bitbucket-pipelines.yml` của từng repository**; giá trị registry có thể dùng **Workspace variables** nếu dùng chung cả workspace, hoặc repo variables nếu cần tách phạm vi.
- Chỉ cấp Admin cho người thực sự chịu trách nhiệm quản trị, không nâng quyền để giải quyết tạm thời vấn đề workflow.

### Tự đánh giá

Thử trả lời không nhìn bảng:

1. Project có giữ lịch sử commit chung cho mọi repository không?
2. Mức quyền nào cho phép tạo **repository trong một project**, và mức quyền nào cần để tạo **project mới**?
3. Quyền project có áp dụng cho repository được tạo sau này không?
4. Khi một người còn xem được repo dù bị xóa quyền project, bạn kiểm tra gì tiếp?
5. Vì sao chuyển một repo sang project khác cần kiểm tra branch restrictions và merge strategy?
6. Public project có khiến tất cả repository bên trong công khai không?

**Tiêu chí đạt:** Bạn chọn được đúng cấp cấu hình, giải thích được quyền project so với quyền repo, và dự đoán được các tác động lên repository cũ/mới mà không khẳng định mọi thiết lập đều tự động kế thừa.

## 10. Tài liệu chính thức để tra cứu

Các liên kết bên dưới thuộc **Bitbucket Cloud**; không áp dụng mặc định hướng dẫn dành cho Bitbucket Data Center/Server.

- [Join or create a workspace — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/)
- [Organize workspace members into groups — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/)
- [Create a project — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/)
- [Configure project permissions for users and groups — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [Configure project settings — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-settings/)
- [Configure a project's branch restrictions — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Add default reviewers to a project — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/add-default-reviewers-to-a-project/)
- [Set up a merge strategy for a project — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/set-up-a-merge-strategy-for-a-project/)
- [Add repositories to a project — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/add-repositories-to-a-project/)
- [Grant repository access to users and groups — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Variables and secrets — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
