# Thay đổi workspace ID và đánh giá ảnh hưởng đến liên kết

## Mục tiêu bài học

Trong chương **Workspace và project** của mô-đun **COLLABORATION_BITBUCKET**, một workspace chứa nhiều repository Git và là điểm kết nối giữa các thành viên, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và hệ thống triển khai của nhóm. Đổi **workspace ID** trên Bitbucket Cloud là thay đổi danh tính trong đường dẫn của nhiều tài nguyên dùng chung, vì vậy cần được quản lý như một thay đổi hệ thống có kế hoạch.

Sau bài học, bạn có thể:

1. Phân biệt **workspace name**, **workspace ID**, **workspace UUID**, **repository slug** và **Bitbucket username**.
2. Phân tích các URL bị ảnh hưởng khi đổi workspace ID, bao gồm URL Git HTTPS/SSH và liên kết phụ thuộc bên ngoài.
3. Kiểm kê tác động tới Git remote của lập trình viên, tài liệu, REST API, Pipelines, webhook, package và website tĩnh.
4. Lập kế hoạch thay đổi, kiểm tra quyền quản trị, thực hiện đổi ID qua giao diện và cập nhật cấu hình liên quan.
5. Xác minh kết quả và chuẩn bị phương án xử lý khi liên kết cũ không còn sử dụng được.

> **Phạm vi:** Hướng dẫn áp dụng cho **Bitbucket Cloud** tại https://bitbucket.org. Bitbucket Data Center tự quản lý có cơ chế URL/quản trị khác. Các tên workspace, repository và đường dẫn trong ví dụ đều giả lập; không thực hiện đổi ID trên workspace đang vận hành nếu chưa thống nhất với quản trị viên và các bên tích hợp.

## 1. Workspace ID là gì và khác workspace name ra sao?

Bitbucket Cloud tổ chức mã nguồn theo **workspace → project → repository**. Một repository được truy cập qua đường dẫn chứa **workspace ID** và **repository slug**, ví dụ:

~~~text
https://bitbucket.org/teamlegacy/serviceapi
              └────┬────┘ └───┬───┘
               workspace ID  repo slug
~~~

Hãy phân biệt các khái niệm:

| Thuộc tính | Dùng để làm gì? | Đổi thuộc tính này ảnh hưởng gì? |
| --- | --- | --- |
| **Workspace name** | Tên hiển thị cho người dùng, ví dụ "Platform Engineering" | Đổi tên hiển thị **không tự đổi URL repository**. |
| **Workspace ID / slug** | Chuỗi định danh workspace trong URL, ví dụ `teamlegacy` | Đổi ID làm thay đổi đường dẫn tới repository và các tài nguyên gắn với workspace. |
| **Workspace UUID** | Mã định danh khác với slug, thể hiện trong Bitbucket REST API | Tích hợp có thể lưu UUID; phải kiểm tra tài liệu endpoint và dữ liệu trả về, không mặc định thay UUID bằng slug. |
| **Project key** | Nhãn logic nhóm repository, ví dụ `PLATFORM` | Không phải phần `workspace ID` trong Git clone URL. |
| **Repository slug** | Thành phần định danh repository trong URL, ví dụ `serviceapi` | Đổi repository slug là một thay đổi URL riêng. |
| **Bitbucket username** | Danh tính đăng nhập của cá nhân | Không đồng nghĩa với workspace ID; thay đổi username có quy trình và tác động khác. |

Theo tài liệu Atlassian, **chỉ quản trị viên workspace** mới đổi được workspace ID. ID mới phải hợp lệ và chưa được sử dụng; giao diện đặt giới hạn ký tự (tài liệu đổi ID mô tả chữ thường, không dấu cách/ký tự đặc biệt). Trong bài này dùng `teamlegacy` và `teamplatform` để tránh ràng buộc tên phức tạp.

**Quy tắc quyết định:** Nếu mục tiêu chỉ là đổi tên thương hiệu/tên nhóm hiển thị, hãy cân nhắc **đổi workspace name** vì không cần thay hàng loạt URL. Chỉ đổi workspace ID khi thực sự cần thay slug, chẳng hạn chuẩn hóa định danh công ty hoặc loại bỏ slug cũ.

### Một ví dụ trước và sau

Giả sử workspace có tên hiển thị "Platform Engineering", workspace ID `teamlegacy` và repository `serviceapi`. Sau khi đổi ID sang `teamplatform`:

| Loại địa chỉ | Trước | Sau |
| --- | --- | --- |
| Trang repository | `https://bitbucket.org/teamlegacy/serviceapi` | `https://bitbucket.org/teamplatform/serviceapi` |
| Git HTTPS | `https://bitbucket.org/teamlegacy/serviceapi.git` | `https://bitbucket.org/teamplatform/serviceapi.git` |
| Git SSH | `git@bitbucket.org:teamlegacy/serviceapi.git` | `git@bitbucket.org:teamplatform/serviceapi.git` |
| REST API theo slug | `https://api.bitbucket.org/2.0/repositories/teamlegacy/serviceapi` | `https://api.bitbucket.org/2.0/repositories/teamplatform/serviceapi` |
| Website tĩnh theo workspace (nếu có) | `https://teamlegacy.bitbucket.io` | `https://teamplatform.bitbucket.io` |

Đây là **thay đổi địa chỉ tham chiếu**, không phải thao tác `git mv`, đổi tên nhánh hay tự tạo một repository mới. Việc đổi workspace ID cũng **khác** với chuyển quyền sở hữu repository sang workspace khác; chuyển repository có thể kéo theo các bước di chuyển quyền, biến triển khai và thiết lập khác.

## 2. Vì sao các liên kết có thể hỏng sau khi đổi ID?

Một URL là một chuỗi địa chỉ cụ thể. Khi người dùng, Git CLI hoặc công cụ CI/CD lưu `teamlegacy` trong cấu hình, hệ thống đó **không tự biết** workspace đang dùng slug `teamplatform`.

~~~mermaid
flowchart TD
    A["Workspace ID: teamlegacy"] -->|Đổi ID| B["Workspace ID: teamplatform"]
    A --> C["Liên kết trong tài liệu, Git remotes,<br/>API và automation đang dùng ID cũ"]
    B --> D["URL đích mới của repo, snippet,<br/>package, website"]
    C --> E["Cập nhật cấu hình / URL tham chiếu"]
    E --> F["Xác minh quyền + chức năng với URL mới"]
    D --> F
~~~

Atlassian nêu rõ việc đổi ID thay đổi URL của **repository, snippet, package và website tĩnh** liên quan. Các liên kết tới wiki, pull request, commit, nhánh hoặc bản build cũng cần được kiểm tra vì đường dẫn giao diện có thể chứa workspace ID.

> **Không giả định Bitbucket duy trì chuyển hướng vĩnh viễn từ ID cũ sang ID mới.** Tài liệu Atlassian hướng dẫn chủ động cập nhật các URL cũ trong Git remote, bản build và cấu hình. Kể cả một liên kết cũ tạm thời chuyển hướng được trên trình duyệt, Git client, API và công cụ tích hợp có thể xử lý chuyển hướng khác nhau.

### 2.1. Bản đồ tác động theo hệ thống

| Đối tượng phụ thuộc | Điều có thể bị ảnh hưởng | Việc cần làm | Mức ưu tiên |
| --- | --- | --- | --- |
| **Git trên máy thành viên** | `origin` hoặc remote khác vẫn trỏ `teamlegacy`; lệnh fetch/push có thể lỗi | Cập nhật URL remote theo nút **Clone** trên Bitbucket; kiểm tra cả fetch và push URL | **Cao** |
| **CI/CD bên ngoài** (Jenkins, hệ thống build riêng, máy deploy) | Job lấy mã bằng URL cũ; trigger hoặc bước release có thể thất bại | Sửa source repository URL, credentials liên quan, webhook/filter và chạy build thử | **Cao** |
| **Bitbucket Pipelines** | Lệnh/script, variable do nhóm tự đặt, template hoặc image/package URL có slug cứng | Tìm chuỗi ID cũ, cập nhật nơi cần; chạy thử build, test, deploy được cho phép | **Cao** |
| **REST API / bot / IaC** | Endpoint `/2.0/.../teamlegacy/...` hoặc `repository.full_name` lưu sẵn bị sai | Thay path/đầu vào slug, kiểm tra quyền API và dữ liệu trả về | **Cao** |
| **Webhook và integration** | Bên nhận lọc theo tên workspace/repository cũ; link do payload cung cấp thay đổi | Xem cấu hình bên gửi/bên nhận, gửi event thử và kiểm tra xử lý | **Cao** |
| **Package/registry** | URL namespace, đường dẫn publish/install hoặc thông số cấu hình package thay đổi | Kiểm tra URL mới cho từng package/registry; xác minh cả publish và install | **Cao nếu đang phát hành** |
| **Website tĩnh Bitbucket** | Hostname theo workspace ID đổi; link, DNS tùy chỉnh hoặc tài liệu tham chiếu có thể sai | Xác minh URL website mới; cập nhật DNS/link phù hợp nếu đang dùng | **Cao nếu website công khai** |
| **Wiki, PR, issue, commit, badge, README, tài liệu kỹ thuật** | Link được chia sẻ/bookmark/cấu hình thông báo chứa ID cũ | Tạo/cập nhật link theo URL mới, kiểm tra các đường dẫn quan trọng | Trung bình–cao |
| **Jira, chat, công cụ review** | Thẻ liên kết, automation rule, OAuth app hoặc cấu hình kết nối có thể lưu slug cũ | Kiểm tra từng tích hợp và thử các hành trình nghiệp vụ quan trọng | Trung bình–cao |
| **Runner, merge checks, branch restrictions, quyền** | Không nhất thiết thay đổi chỉ vì đổi ID nhưng tích hợp có thể tham chiếu slug | Xác minh runner/job, merge checks và quyền sau thay đổi; không tự suy diễn bị mất hay được giữ nguyên | Theo độ quan trọng |

**Phân loại chính xác:** URL repository/snippet/package/website thay đổi là tác động được **Atlassian xác nhận trực tiếp**; các mục CI/CD, webhook, Jira, runner, badge, automation là **phụ thuộc cần kiểm tra theo cấu hình thực tế**. Không khẳng định tất cả tích hợp mặc định sẽ hỏng.

### 2.2. Đường dẫn trong Bitbucket và liên kết bên ngoài

Một tổ chức có thể dùng nhiều liên kết cho cùng repository:

- Trang **Source** và nút **Clone**: cung cấp URL Git và đường dẫn repository.
- Link **pull request**, **commit**, **branch**, **wiki**, **snippet** gắn trong ticket Jira, tài liệu onboarding, README, dashboard, email.
- Endpoint **REST API** dùng workspace slug để liệt kê repository, đọc PR hoặc kích hoạt pipeline.
- URL **package registry**, Docker image, lệnh cài thư viện hoặc domain **`<workspace>.bitbucket.io`** đối với website tĩnh.
- Các pipeline variable mặc định như `BITBUCKET_WORKSPACE` và `BITBUCKET_REPO_FULL_NAME` có thể mang giá trị workspace/repository hiện hành. Script dùng biến động sẽ khác script chứa hẳn chuỗi ID cũ trong source code.

Không cần sửa lịch sử commit chỉ để thay URL được chèn ở README hiện tại. Với liên kết nằm trong commit cũ, bản ghi lịch sử vẫn tồn tại; hãy cập nhật tài liệu/ticket đang được sử dụng thay vì rewrite lịch sử Git.

## 3. Đánh giá trước thay đổi: có thật sự cần đổi ID?

Đổi workspace ID nên là quyết định được chủ workspace và các bên liên quan thống nhất. Hãy trả lời:

1. **Mục tiêu là đổi tên hiển thị hay đổi địa chỉ?** Nếu chỉ cần tên hiển thị, đổi workspace name là đủ.
2. **Có bao nhiêu repository và nhóm sử dụng?** Cần lập danh sách ít nhất các repository đang hoạt động, owner và nhánh phát hành.
3. **Có website, package, pipeline hoặc tool bên ngoài phụ thuộc URL không?** Các hệ thống build/deploy và package đang phục vụ sản phẩm cần kiểm tra trước.
4. **Quyền quản trị và tên ID mới đã sẵn sàng chưa?** Chỉ workspace admin có thể thực hiện; ID mới phải hợp lệ và chưa bị chiếm.
5. **Ai quyết định hoàn tất hoặc dừng thay đổi?** Chọn thời điểm ít có commit/deploy, phân công người xác minh và kênh thông báo.

Gợi ý phiếu kiểm kê trước thay đổi:

| Hệ thống | Tài nguyên/đường dẫn cũ | Người phụ trách | Điều kiện nghiệm thu |
| --- | --- | --- | --- |
| Git repository | `teamlegacy/serviceapi` | Nhóm Backend | Clone/fetch qua URL mới |
| Jenkins | Job `build-serviceapi` | DevOps | Checkout và test thành công |
| Bitbucket Pipelines | `bitbucket-pipelines.yml` | DevOps | Build/test chạy bình thường |
| Webhook | Receiver `ci.example.invalid/hooks` | Nhóm tích hợp | Nhận, nhận diện repository và xử lý event |
| Package | Package thuộc workspace cũ | Nhóm phát hành | Publisher/consumer truy cập namespace mới |
| Website tĩnh | `teamlegacy.bitbucket.io` | Nhóm tài liệu | Trang mới truy cập được, link công khai đã cập nhật |

Các tên và domain trong bảng chỉ phục vụ luyện tập. Số lượng thực tế cần lấy từ công cụ quản trị và người sở hữu từng hệ thống, không suy ra từ một repository đơn lẻ.

### 3.1. Tìm chuỗi ID cũ trong các vị trí do nhóm quản lý

Với một repository bạn **được phép** kiểm tra, có thể dùng tìm kiếm nội dung để phát hiện URL cố định:

~~~bash
# Chạy trong bản sao repository được cấp quyền.
git grep -n "teamlegacy"
~~~

Nếu dùng `rg` (ripgrep), có thể tìm trong tài liệu/cấu hình không được Git theo dõi:

~~~bash
rg -n "teamlegacy" .
~~~

Trước khi thay hàng loạt, hãy **đọc ý nghĩa từng kết quả**. Tên ID cũ có thể xuất hiện trong nội dung lịch sử, ví dụ đào tạo, bài kiểm thử hoặc dữ liệu cần giữ. Các chỗ ngoài repository như Jenkins job, biến môi trường được đặt trong giao diện, máy của developer, webhook receiver, DNS, wiki và Jira cần kiểm kê riêng; `git grep` không thể tìm hết.

Ghi nhận cả trường hợp chuỗi ID cũ được mã hóa trong URL, tạo bằng nhiều biến hoặc được lưu ở secret manager. Khi cập nhật secret, không in giá trị bí mật ra log.

### 3.2. Chuẩn bị truyền thông và thời điểm thay đổi

- Thông báo **ID cũ → ID mới**, thời gian đổi, repository/tích hợp chịu ảnh hưởng và người liên hệ khi lỗi.
- Yêu cầu nhóm tạm hạn chế merge/deploy ở khoảng chuyển đổi đã thống nhất để tránh kết quả không nhất quán.
- Chuẩn bị bảng kiểm và chứng cứ trước/sau: URL hiện hành, Git remote, build gần nhất, một event webhook mẫu, website/package nếu có.
- Chuẩn bị đường xử lý sự cố: ưu tiên **sửa URL/cấu hình phụ thuộc**; không giả định đổi ID ngược lại luôn khả thi vì slug cũ có thể không còn sẵn hoặc chính sách tổ chức thay đổi.

## 4. Thực hiện đổi workspace ID trong Bitbucket Cloud

**Điều kiện:** Bạn là workspace administrator, đã kiểm kê tác động và có quyền tiến hành thay đổi. Chỉ thực hiện các bước này trên workspace được phê duyệt. Nếu đang học, nên dừng ở bước xem giao diện hoặc dùng workspace thử nghiệm của riêng bạn.

Theo tài liệu Atlassian **Change a workspace ID**:

1. Đăng nhập https://bitbucket.org bằng đúng Atlassian account có quyền quản trị.
2. Chọn avatar, chuyển đến workspace cần đổi, hoặc chọn **All workspaces** rồi chọn workspace.
3. Chọn biểu tượng **Settings** → **Workspace settings**.
4. Tìm trường **Workspace ID** và chọn **Change** (hoặc chức năng tương ứng).
5. Nhập ID mới, ví dụ `teamplatform`. Kiểm tra quy tắc ký tự và tên chưa bị dùng.
6. Đọc danh sách repository bị ảnh hưởng do Bitbucket hiển thị, xác nhận đúng workspace.
7. Làm theo các bước xác nhận đổi ID.
8. Mở lại workspace bằng ID mới, kiểm tra repository và sao chép URL mới từ nút **Clone**.

Nếu không thấy tùy chọn **Change**, hãy kiểm tra vai trò và cách workspace được quản lý; workspace có thể nằm trong Atlassian Administration, trong khi quyền truy cập/thiết lập thay đổi theo mô hình quản trị. Không tự chuyển tài nguyên sang workspace khác để thay thế việc đổi ID.

> **Thao tác đổi trên giao diện mới là phần đầu.** Atlassian hướng dẫn tiếp tục cập nhật configuration files, builds và mọi tham chiếu tới URL cũ. Không đánh dấu xong chỉ vì trên màn hình đã thấy tên mới.

## 5. Sửa Git remote của từng thành viên

### 5.1. Đối với HTTPS

Tại **mỗi local clone** đang dùng repository `serviceapi`, chạy:

~~~bash
# Kiểm tra remote hiện tại.
git remote -v
git remote get-url origin
git remote get-url --push origin

# Ví dụ chuyển từ ID cũ sang ID mới, vẫn dùng HTTPS.
git remote set-url origin https://bitbucket.org/teamplatform/serviceapi.git

# Kiểm tra remote vừa cập nhật.
git remote -v
git ls-remote origin HEAD
~~~

`git remote set-url` chỉ thay địa chỉ remote **trên máy hiện tại**; nó không đổi tên workspace trên máy chủ, không xóa lịch sử commit và không tự đẩy bất cứ thay đổi nào. `git ls-remote origin HEAD` kiểm tra kết nối và quyền đọc đến remote, **không push**.

Nếu repository có **push URL riêng** (thiết lập `remote.origin.pushurl`), kiểm tra bằng `git remote get-url --push origin` rồi cập nhật phần cấu hình push theo URL mới nếu cần. Cũng kiểm tra các remote khác như `upstream`, `fork` hoặc remote của submodule nếu chúng chứa ID cũ.

### 5.2. Đối với SSH

~~~bash
git remote -v
git remote set-url origin git@bitbucket.org:teamplatform/serviceapi.git
git remote -v
git ls-remote origin HEAD
~~~

Lệnh `git remote set-url` **không sửa SSH key** của bạn. Khóa SSH và quyền truy cập vẫn do cấu hình tài khoản/repository quyết định. Nếu `git ls-remote` báo `Permission denied (publickey)`, hãy kiểm tra khóa đã đăng ký và SSH agent; nếu báo `Repository not found`, kiểm tra workspace ID/repository slug và quyền.

**Khuyến cáo:** Sao chép URL từ **Clone → HTTPS/SSH** của repository vừa đổi. Đừng suy đoán URL khi repository đã được đổi slug hoặc dùng thiết lập riêng. Không nhúng mật khẩu/API token vào URL.

### 5.3. Các trường hợp dễ bị bỏ sót

- **Git submodules:** tìm và cập nhật URL có ID cũ trong `.gitmodules` nếu có; sau đó đồng bộ cấu hình local bằng `git submodule sync --recursive` và kiểm tra các submodule.
- **Nhiều working tree:** mỗi Git repository cần kiểm tra cấu hình remote tương ứng.
- **Source URL trong IDE:** một số IDE lưu repository remote theo Git, nhưng tiện ích đồng bộ hoặc kết nối tài khoản có thể lưu URL riêng.
- **Bản sao read-only của CI:** agent build hoặc máy triển khai có thể dùng cache clone/checkout với URL cũ; kiểm tra lại job đã sửa trước khi xóa cache.

## 6. Cập nhật REST API, Pipelines và tích hợp

### 6.1. REST API và automation

Với REST API Bitbucket Cloud, nhiều endpoint nhận workspace trong đường dẫn. Ví dụ giả lập:

~~~text
GET https://api.bitbucket.org/2.0/workspaces/teamlegacy
GET https://api.bitbucket.org/2.0/repositories/teamlegacy/serviceapi

→ sau khi đổi ID:

GET https://api.bitbucket.org/2.0/workspaces/teamplatform
GET https://api.bitbucket.org/2.0/repositories/teamplatform/serviceapi
~~~

Rà soát bot, webhook receiver, Terraform/provider, tool báo cáo, script triển khai và bất kỳ biến nào ghép URL bằng slug. Nếu một hệ thống dùng **workspace UUID**, hãy đối chiếu API chính thức và kiểm tra response; Bitbucket API công bố cả trường `slug` và `uuid`, nhưng không phải mọi endpoint hoặc thư viện đều chấp nhận cùng dạng tham số. Không chuyển đổi định dạng hàng loạt khi chưa xác minh.

Kiểm tra ít nhất một lời gọi API có xác thực hợp lệ và **quyền tối thiểu**, ghi nhận mã phản hồi. `404` có thể do URL cũ, slug sai hoặc thiếu quyền; `401/403` thường yêu cầu kiểm tra authentication/authorization. Không đưa token ra terminal log/tài liệu chia sẻ.

### 6.2. Bitbucket Pipelines

Bitbucket Pipelines có các biến mặc định, ví dụ:

- `BITBUCKET_WORKSPACE`: giá trị workspace ở ngữ cảnh build.
- `BITBUCKET_WORKSPACE_UUID`: UUID của workspace.
- `BITBUCKET_REPO_FULL_NAME`: tên đầy đủ ở dạng workspace/repository.
- `BITBUCKET_REPO_SLUG`: slug của repository.

Một đoạn pipeline dùng tên cũ cố định cần được sửa:

~~~yaml
# Minh họa: trước đây script chứa URL cố định.
pipelines:
  custom:
    verify-workspace-url:
      - step:
          name: Print repository context
          script:
            - echo "Workspace hiện hành $BITBUCKET_WORKSPACE"
            - echo "Repository $BITBUCKET_REPO_FULL_NAME"
~~~

Ví dụ trên chỉ **in thông tin không bí mật** để kiểm chứng giá trị, không triển khai hay gọi API. Ưu tiên dùng biến hệ thống phù hợp thay vì ghép chuỗi `teamlegacy` trong script; song vẫn phải kiểm tra nơi consumer trông đợi một giá trị cố định. Rà soát thêm:

- `bitbucket-pipelines.yml`, pipeline import, custom variables cấp workspace/repository/deployment.
- Source URL của bước clone thêm repository hoặc tải dependency/package ngoài repo hiện hành.
- Lệnh publish image/package, badge/link báo build, URL gọi pipeline qua REST API.
- Runner và máy build được cấu hình sẵn: xác minh chạy job thành công, kiểm tra integration dùng ID cũ nếu có.

Biến mặc định không thay thế việc sửa các URL được đặt cố định trong script hoặc trong công cụ bên ngoài.

### 6.3. Webhook, code review và merge checks

Đổi workspace ID **không có nghĩa webhook receiver URL ngoài Bitbucket phải đổi**. Nhưng hệ thống nhận webhook có thể lọc event theo `repository.full_name`, so sánh clone URL hoặc tạo link đến commit/PR từ giá trị cũ.

Quy trình kiểm tra phù hợp:

1. Xem cấu hình webhook của repository và danh sách receiver; kiểm tra bên nhận có tham chiếu `teamlegacy/serviceapi` không.
2. Sau đổi ID, gửi sự kiện thử nghiệm trong môi trường được phép, xem log nhận event và trạng thái xử lý.
3. Mở một PR hiện có qua đường dẫn mới, kiểm tra review/merge checks còn hiển thị và xử lý theo quy định.
4. Nếu có Jira, chat, status page hoặc bot tạo link tự động, kiểm tra liên kết vừa sinh có chứa workspace ID mới.

Không suy luận rằng **phân quyền, branch restrictions, merge checks hoặc runner tự bị xóa** do đổi slug của cùng một workspace; hãy **xác minh thực tế** các cơ chế bảo vệ quan trọng sau thay đổi.

## 7. Nghiệm thu sau đổi ID

Nên đánh dấu kết quả theo thứ tự từ truy cập Git đến luồng phát hành.

| Nhóm kiểm thử | Cách thực hiện | Đạt khi |
| --- | --- | --- |
| **Workspace/repository** | Mở URL mới trong trình duyệt; xem Source/PR | Đúng workspace, đúng repo, đủ quyền |
| **Git** | `git remote -v`, `git ls-remote origin HEAD` | URL mới, đọc remote thành công |
| **Write flow** | Trên branch thử nghiệm được phép, push rồi mở PR theo quy trình nhóm | Push/PR hoạt động, branch restrictions vẫn áp dụng |
| **Pipelines** | Chạy build/test thích hợp và kiểm tra biến/URL | Các bước checkout, build và tích hợp thành công |
| **Webhooks/API** | Gửi test event hoặc API request có quyền | Receiver nhận đúng repo, xử lý bình thường |
| **Package/website** | Thử cài hoặc đọc package, mở website mới | Đường dẫn mới và consumer dùng được |
| **Liên kết tài liệu** | Mở README/badge/ticket/docs quan trọng | Liên kết đang sử dụng dẫn đến tài nguyên đúng |
| **Quyền và bảo vệ** | Kiểm tra group, branch policy, merge checks, runner | Chính sách nhóm được áp dụng như kỳ vọng |

### Chẩn đoán khi kiểm thử thất bại

| Triệu chứng | Hướng điều tra |
| --- | --- |
| `fatal: repository ... not found` | Kiểm tra URL cũ còn lưu, repository slug, tài khoản và quyền đọc |
| HTTPS trả 401/403 | Kiểm tra credential/token có hiệu lực và scope; không kết luận lỗi do đổi ID ngay |
| SSH trả `Permission denied (publickey)` | Kiểm tra key/agent/quyền; URI SSH phải khớp URL clone mới |
| Clone thành công, push lỗi | Xem push URL riêng, quyền ghi, branch restrictions và yêu cầu PR |
| CI checkout lỗi | Tìm URL cũ trong job config, biến, credential store, cache hoặc submodule |
| API 404 | Kiểm tra path theo slug mới, app permissions và endpoint đang sử dụng |
| Webhook đến nhưng bot bỏ qua | Kiểm tra filter cũ dạng `workspace/repo` hoặc URL trong payload |
| Website/package không tìm thấy | Kiểm tra hostname/namespace mới và consumer config |

Khi sự cố xuất hiện, **không khôi phục workspace ID một cách vội vàng**. Trước hết xác định phụ thuộc chưa cập nhật; đổi ID ngược có thể lại gây hỏng những tích hợp đã chuyển sang URL mới. Quản trị viên cần cân nhắc tình trạng tên cũ, quyền truy cập và thay đổi đã thực hiện trước khi chọn hướng phục hồi.

## 8. Bài thực hành an toàn: mô phỏng sửa Git remote

Bài tập này thực hành **đánh giá và cập nhật URL local** mà **không đổi workspace ID thật** và **không cần quyền truy cập Bitbucket**. Dùng Git Bash/macOS/Linux trong thư mục thực hành:

~~~bash
mkdir bitbucket-workspace-rename-lab
cd bitbucket-workspace-rename-lab
git init

# Gắn remote ví dụ, không cần repository này tồn tại thật.
git remote add origin https://bitbucket.org/teamlegacy/serviceapi.git

# Kiểm tra URL trước khi thay đổi.
git remote -v

# Mô phỏng sau khi quản trị viên đổi ID.
git remote set-url origin https://bitbucket.org/teamplatform/serviceapi.git

# Kiểm tra cấu hình local sau thay đổi.
git remote -v
git remote get-url origin
~~~

Kết quả `git remote -v` sau cập nhật được kỳ vọng tương tự:

~~~text
origin  https://bitbucket.org/teamplatform/serviceapi.git (fetch)
origin  https://bitbucket.org/teamplatform/serviceapi.git (push)
~~~

Không chạy `git fetch` hoặc `git push` với địa chỉ giả lập này; chúng không phải repository được cấp quyền. Bài tập cho thấy:

- `git remote add` và `git remote set-url` thao tác trên cấu hình Git **local**.
- Một thao tác đổi ID trên Bitbucket thật cần được thực hiện bởi quản trị viên qua giao diện và kế hoạch tác động.
- Từng máy/tích hợp đang chứa URL cũ phải được rà soát; sửa một máy **không sửa** máy của người khác.

### Tình huống nhóm: workspace của công ty đổi thương hiệu

Nhóm quản lý 12 repository trong workspace `teamlegacy`. Marketing đề xuất thương hiệu "Platform Engineering", trong khi bộ phận bảo mật yêu cầu ID mới `teamplatform`. DevOps phát hiện:

- 12 remote repository đang được các developer sử dụng;
- 3 job Jenkins checkout bằng HTTPS có slug cũ;
- 2 package được hệ thống build khác cài từ registry;
- 1 website tài liệu theo workspace ID;
- 1 webhook receiver nhận diện repository bằng `repository.full_name`;
- 1 Jira automation ghi link PR vào ticket.

**Bài toán:** Nếu chỉ đổi tên hiển thị, hệ thống sẽ giữ nguyên URL; nếu đổi workspace ID, phải lập kế hoạch cập nhật tất cả các tham chiếu. Chủ thay đổi cần định rõ người phụ trách, giờ thực hiện, bước kiểm thử và thời điểm đóng thay đổi. Một kế hoạch tối thiểu hợp lý:

1. Tách yêu cầu thay **workspace name** và **workspace ID**, xác nhận lý do bắt buộc đổi ID.
2. Lập bảng 12 repo và 8 phụ thuộc chính, xác định owner cùng phương án cập nhật.
3. Chọn thời điểm ít build/deploy, thông báo cho developer và người dùng package/website.
4. Workspace admin đổi ID qua **Workspace settings**, xác nhận danh sách repository chịu ảnh hưởng.
5. Từng owner sửa URL trong Git, Jenkins, package, website, receiver và Jira; kiểm tra read/write, API/webhook và pipeline.
6. Công bố đường dẫn chuẩn mới, loại bỏ tham chiếu cũ còn sử dụng trong cấu hình/tài liệu; ghi nhận lỗi và trách nhiệm xử lý.

**Không nên dùng `git push --mirror` hay chuyển repository ownership** để giải quyết bài toán đổi workspace ID: đó là các thao tác khác với rủi ro và mục đích khác.

## 9. Checklist hoàn thành và câu hỏi tự kiểm tra

### Checklist trước khi duyệt thay đổi

- [ ] Đã phân biệt yêu cầu đổi **workspace name** và **workspace ID**.
- [ ] Đã xác nhận workspace administrator và tính hợp lệ/sẵn có của ID mới.
- [ ] Đã liệt kê repository, owner, đường dẫn HTTPS/SSH và các phụ thuộc vào slug cũ.
- [ ] Đã kiểm kê CI/CD, API, webhook, package, static website, Jira, link docs và runner nếu có.
- [ ] Đã thống nhất thời điểm, thông báo, bài kiểm thử và cách xử lý sự cố.

### Checklist sau khi đổi

- [ ] Truy cập được workspace/repository qua URL mới, nút **Clone** cho URL phù hợp.
- [ ] Developer và CI/CD đã cập nhật `origin`/push URL/submodule/job config cần thiết.
- [ ] Pipelines và các phụ thuộc API/webhook/package/website đang sử dụng ID mới.
- [ ] Link PR, wiki, README, badge và tài liệu quan trọng đã được kiểm tra.
- [ ] Quyền, branch restrictions, merge checks, code review và runner được nghiệm thu.
- [ ] Đã thông báo địa chỉ mới và ghi lại trạng thái các tích hợp còn phải xử lý.

### Tự kiểm tra

1. Tại sao đổi **workspace name** thường ít ảnh hưởng hơn đổi **workspace ID**?
2. Nếu `git remote -v` còn hiển thị `teamlegacy` sau khi admin đã đổi sang `teamplatform`, bạn dùng lệnh nào để sửa local Git?
3. Một webhook receiver chỉ chấp nhận `repository.full_name == "teamlegacy/serviceapi"`. Sau đổi ID, điều gì cần kiểm tra?
4. Vì sao cần kiểm thử cả **Git clone/fetch** lẫn **push qua quy trình PR**, thay vì chỉ mở repository trong trình duyệt?
5. Tại sao không nên mặc định các link cũ được chuyển hướng, hoặc chọn đổi ID ngược ngay khi một job CI bị lỗi?

## Tài liệu tham khảo chính thức

- [Atlassian Support — Change a workspace ID](https://support.atlassian.com/bitbucket-cloud/docs/change-a-workspace-id/): Quy trình quản trị và cảnh báo thay đổi URL.
- [Atlassian Support — What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/): Cách workspace ID xuất hiện trong URL; phân biệt ID và tên hiển thị.
- [Atlassian Support — Change the remote URL to your repository](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/): URL Git HTTPS/SSH và lệnh `git remote set-url`.
- [Atlassian Developer — Bitbucket Cloud REST API, Workspaces](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/): Các endpoint, thuộc tính `slug` và `uuid`.
- [Atlassian Support — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): Biến môi trường mặc định của Pipelines.
- [Atlassian Support — Transfer repositories and groups to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/transfer-repositories-and-groups-to-a-workspace/): Quy trình chuyển repository, phân biệt với đổi workspace ID.

> **Ghi nhớ:** Đổi workspace ID làm thay đổi những URL phụ thuộc vào slug. Thao tác trên giao diện chỉ là một phần của công việc; việc kiểm kê, cập nhật tham chiếu và kiểm thử hệ thống liên quan quyết định thay đổi có thành công trong thực tế hay không.
