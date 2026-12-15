# Lựa chọn repository, project hoặc workspace access token

Trong Bitbucket Cloud, các tác vụ tự động như kiểm thử pull request (PR), xuất báo cáo commit, tạo webhook hoặc triển khai phần mềm thường cần truy cập Git và REST API mà không có người đăng nhập trực tiếp. Dùng mật khẩu cá nhân hoặc cấp một credential quá rộng cho mọi hệ thống sẽ làm tăng mức độ ảnh hưởng nếu credential bị lộ. **Access token gắn với repository, project hoặc workspace** giúp cấp quyền cho một ứng dụng theo đúng phạm vi công việc.

Bài học thuộc chương **Xác thực** của mô-đun **COLLABORATION_BITBUCKET**. Nội dung tập trung vào cách chọn đúng token trong quy trình cộng tác qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook và runner, từ đó bảo vệ thay đổi mã và quy trình phát hành theo nhóm.

> **Nguyên tắc lựa chọn:** Dùng **token ở cấp thấp nhất đủ bao phủ tài nguyên** và **scope nhỏ nhất đủ thực hiện thao tác**. Một token đọc một repository không cần được tạo ở cấp workspace; một bot chỉ clone mã không cần quyền ghi, admin hoặc xóa repository.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt repository, project và workspace access token của **Bitbucket Cloud** với **API token cá nhân**, OAuth token và SSH access key.
2. Đánh giá phạm vi tài nguyên, quyền thao tác, giới hạn gói dịch vụ và mức độ ảnh hưởng khi token bị lộ.
3. Tạo token theo đúng cấp tài nguyên, đặt tên/expiry và lựa chọn scope cần thiết.
4. Dùng token với **Git qua HTTPS** và **Bitbucket Cloud REST API**, kiểm tra quyền bằng thao tác ít rủi ro.
5. Bảo quản, xoay vòng (rotate), thu hồi (revoke) và điều tra sự cố xác thực trong CI/CD.
6. Chọn token cho tình huống cụ thể có Jenkins, Bitbucket Pipelines, webhook, runner hoặc bot review PR.

## 2. Access token trong Bitbucket Cloud là gì?

**Repository/project/workspace access token** là credential được gắn với **tài nguyên Bitbucket**, dùng cho ứng dụng hoặc script, thay vì gắn với tài khoản người dùng cá nhân. Khi tạo token, quản trị viên chọn các quyền (**scopes**) tương ứng với thao tác mà ứng dụng cần thực hiện. Token có thể xác thực yêu cầu REST API và các thao tác Git qua HTTPS theo phạm vi được cấp.

Một token như vậy có những đặc tính quan trọng:

- Có thể tạo cho **một repository**, **một project** hoặc **một workspace**; token không truy cập tài nguyên ngoài cấp chứa nó.
- Có tập **scope** tại thời điểm tạo; quyền thực tế chịu giới hạn đồng thời bởi cấp tài nguyên, scope và các quy tắc dịch vụ tương ứng.
- Không phải phiên đăng nhập vào giao diện Bitbucket và không thay cho danh tính người dùng khi đăng nhập `bitbucket.org`.
- Được thiết kế cho **một mục đích/ứng dụng**, không chia sẻ cùng một secret giữa nhiều job không liên quan.
- Giá trị bí mật chỉ hiển thị **khi tạo hoặc rotate**, không thể truy xuất lại từ danh sách token.
- Có thể đặt ngày hết hạn; quản trị viên workspace có thể áp dụng yêu cầu expiry lên token trong workspace và các project/repository của nó.
- Có thể bị **revoke** để ngừng hoạt động; khi cần thay đổi scope phải tạo token mới với quyền phù hợp.

**Phân biệt hai lớp quyền:** *cấp token* quyết định **token có thể chạm đến tài nguyên nào**; *scope token* quyết định **token được phép làm việc gì** với tài nguyên đó. Ví dụ, workspace token chỉ có scope đọc repository vẫn có phạm vi đọc rộng (nhiều repository), nhưng không tự có quyền push. Ngược lại, repository token có quyền ghi vẫn chỉ được phép ghi vào repository tương ứng và phải tuân theo các giới hạn do Bitbucket áp dụng.

## 3. Bảng so sánh ba cấp token

| Tiêu chí | Repository access token | Project access token | Workspace access token |
| --- | --- | --- | --- |
| Gắn với | Một repository cụ thể | Một project | Một workspace |
| Repository có thể truy cập | Chỉ repository đó | Các repository thuộc project đó | Các repository thuộc workspace đó |
| Gói Bitbucket Cloud | Không có yêu cầu Premium như hai cấp còn lại trong tài liệu Atlassian | **Premium** | **Premium** |
| Người quản trị | Người có quyền quản trị repository phù hợp | Người có quyền quản trị project phù hợp | Người có quyền quản trị workspace phù hợp |
| Mục đích thường gặp | CI chỉ clone/test một ứng dụng; bot PR một repo | Build/release nhiều repo cùng project | Automation được phê duyệt trên nhiều project cùng workspace |
| Phạm vi ảnh hưởng nếu lộ | Một repo theo scopes | Nhiều repo của project theo scopes | Nhiều project/repo của workspace theo scopes |
| Khi cần truy cập ngoài phạm vi | Tạo token khác hoặc thay đổi thiết kế tích hợp | Tạo token khác ngoài project | Tạo token riêng cho workspace khác |
| Khuyến nghị | **Mặc định ưu tiên** khi chỉ cần một repo | Dùng khi công cụ thực sự cần nhiều repo của một project | Chỉ dùng nếu đã chứng minh cần phạm vi nhiều project |

Theo tài liệu Atlassian, **mỗi repository có tối đa 25 repository access token, mỗi project tối đa 25 project access token và mỗi workspace tối đa 25 workspace access token**. Đây là giới hạn **theo từng tài nguyên và cấp**, không phải 25 token chung cho cả workspace; giới hạn không thể tăng theo hướng dẫn hiện hành. Kiểm tra lại điều kiện gói và tính năng trước khi tạo.

Một workspace token không thể vượt sang workspace khác. Nếu pipeline cần đọc repo thuộc **hai workspace**, hãy thiết kế **credential riêng theo từng workspace/tài nguyên** hoặc cơ chế tích hợp khác phù hợp; không mở rộng scope của một workspace token rồi giả định truy cập đa workspace.

### Minh họa ranh giới quyền

~~~mermaid
flowchart TD
    W["Workspace: commerce"] --> PA["Project: CHECKOUT"]
    W --> PB["Project: PLATFORM"]
    PA --> R1["Repo: checkout-api"]
    PA --> R2["Repo: checkout-ui"]
    PB --> R3["Repo: infra-config"]
    T1["Repository token"] -. "Chỉ R1" .-> R1
    T2["Project token"] -. "R1 và R2" .-> PA
    T3["Workspace token"] -. "R1, R2, R3" .-> W
~~~

Nếu automation chỉ cần clone `checkout-api` thì cấp **repository Read**. Nếu cần đọc cả `checkout-api` và `checkout-ui`, có thể xem xét **project Read** (Premium) sau khi so sánh với hai repository token riêng biệt. Tất cả tên minh họa đều giả định repository private.

## 4. Quy trình quyết định chọn token

### 4.1. Năm câu hỏi trước khi cấp credential

1. **Ứng dụng cần tài nguyên nào?** Một repository, tất cả repo trong một project hay nhiều project trong cùng workspace?
2. **Ứng dụng cần thao tác gì?** Chỉ `git clone`/`fetch`, push nhánh, đọc/viết PR, tạo webhook, gọi API Pipelines hay quản lý runner?
3. **Token dùng cho ai?** Một Jenkins job, một service deploy, bot review hay runner? Có đang chia sẻ giữa các ứng dụng không?
4. **Gói Cloud cho phép cấp đó không?** Project/workspace token cần **Premium**; kiểm tra quyền tạo và chính sách expiry.
5. **Nếu bị lộ, hệ quả là gì?** Một repo bị đọc, nhiều repo bị sửa, thay đổi branch restrictions hay thao tác admin? Có thể tách token?

### 4.2. Cây quyết định

~~~mermaid
flowchart TD
    S["Xác định các repo cần dùng"] --> A{"Chỉ một repository?"}
    A -->|Có| R["Repository access token"]
    A -->|Không| B{"Cùng một project?"}
    B -->|Có| P{"Có Premium và cần token chung?"}
    P -->|Có| PT["Project access token"]
    P -->|Không| RT["Các repository token riêng"]
    B -->|Không| C{"Cùng một workspace?"}
    C -->|Có| WP{"Có Premium và được duyệt phạm vi rộng?"}
    WP -->|Có| WT["Workspace access token"]
    WP -->|Không| TP["Tách token theo project/repository"]
    C -->|Không| MT["Tách token theo workspace hoặc đánh giá OAuth"]
~~~

**Không mặc định dùng token lớn để giảm số lượng secret.** Một token cho nhiều repository giảm khối lượng quản trị, nhưng một lần lộ có thể ảnh hưởng toàn bộ phạm vi đó. Ngược lại, quá nhiều token cho cùng một job cũng khiến rotate khó khăn. Chọn dựa trên **ranh giới trách nhiệm ứng dụng** và năng lực quản lý secret.

| Nhiệm vụ | Cấp đề xuất | Scope khởi điểm |
| --- | --- | --- |
| Jenkins clone riêng `checkout-api` | **Repository** | Repository Read |
| Bot đọc PR của `checkout-api` | **Repository** | Repository Read + Pull requests Read (tùy API) |
| Job đồng bộ hai repo trong project RELEASE | **Project** (Premium) hoặc 2 repo token | Repository Read/Write theo việc thật sự cần |
| Bot tổng hợp metadata nhiều project | **Workspace** (Premium) | Các scope đọc cụ thể |
| Công cụ làm việc trên hai workspace | **Hai token ở đúng phạm vi** | Theo từng công việc |
| Kỹ sư Git hằng ngày trên máy cá nhân | **SSH key / Git Credential Manager với API token cá nhân** | Theo quyền người dùng |

## 5. Chọn scope: cấp token không đủ để quyết định quyền

Trong Bitbucket Cloud, resource access token có thể có các nhóm scope như **Repositories**, **Pull requests**, **Webhooks**, **Pipelines**, **Runners**; cấp project còn có nhóm **Projects**, và cấp workspace có các scopes khác được Atlassian liệt kê. Quyền thực tế tùy **endpoint API** và **cấp tài nguyên**.

| Tác vụ | Scope liên quan | Không cấp thêm mặc định |
| --- | --- | --- |
| `git clone` / `git fetch` qua HTTPS | Repository Read (`repository`) | Write, Admin, Delete |
| `git push` bằng bot | Repository Read + Repository Write (`repository:write`) | Admin, Delete |
| Đọc PR/reviewer | Pull requests Read, có thể cần Repository Read | Pull requests Write |
| Tạo/cập nhật PR qua API | Pull requests Write và quyền liên quan endpoint | Repository Admin |
| Quản lý webhook | Webhooks với mức quyền cần cho endpoint | Xóa repository |
| Gọi API về Pipelines/runner | Pipelines/Runners với mức cần thiết | Quyền cao không liên quan |
| Đọc/ghi nhiều repo của project | Project token + Repository Read/Write | Workspace token nếu chỉ một project |

**Hai điểm dễ sai:**

- **Repository Read không bao gồm quyền Pull requests**. Nếu bot clone được mã nhưng GET PR trả `403`, hãy kiểm tra scope Pull requests và điều kiện của endpoint.
- **Repository Write không đồng nghĩa Repository Admin**. Scope admin có thể quản trị quyền, branch restrictions và webhook; quyền xóa có rủi ro lớn. Chỉ cấp khi nghiệp vụ quản trị thực sự cần.

Ví dụ tên `repository` và `repository:write` ở trên áp dụng cho **resource access token**. **API token cá nhân** trên Atlassian dùng mô hình scope khác, ví dụ `read:repository:bitbucket` và `write:repository:bitbucket`. Không chép nguyên scope của loại token này sang loại kia.

Một số endpoint yêu cầu nhiều scope hoặc có hạn chế về loại credential; luôn đọc mục **Scopes/Authentication** trong tài liệu API trước khi tạo token mới hay tăng quyền.

## 6. Phân biệt với API token, OAuth, SSH và App password

| Cơ chế | Gắn với | Dùng cho | Chú ý |
| --- | --- | --- | --- |
| Repository/project/workspace **access token** | Tài nguyên Bitbucket Cloud | Automation với phạm vi cố định | Không thể đăng nhập giao diện; không vượt phạm vi cấp |
| **API token cá nhân** | Atlassian account | Script làm việc theo danh tính/quyền người dùng | Vòng đời phụ thuộc tài khoản; hạn chế chia sẻ cho bot |
| **OAuth access token** | Ứng dụng và luồng ủy quyền | Tích hợp cần người dùng đồng ý cấp quyền | Có OAuth flow, token expiry/refresh và scopes |
| **SSH key tài khoản** | Tài khoản người dùng | Git CLI hằng ngày | Phân quyền theo user; quản lý vòng đời khóa |
| **SSH access key** của repository/project | Khóa được gắn cho tài nguyên | Clone/fetch qua SSH | Không đồng nhất với token HTTPS; quyền ghi phụ thuộc loại access key |
| **App password cũ** | Tài khoản Bitbucket Cloud | Cơ chế xác thực đời trước | **Đã bị loại bỏ trong năm 2026**, thay bằng API token |
| Credential của **Bitbucket Data Center** | Server/instance tự quản trị | Git/API của instance nội bộ | Không dùng token Cloud để thay token Data Center |

Ba cấp token được nói trong bài là **resource access token của Bitbucket Cloud**. Bitbucket Data Center có cơ chế personal/HTTP access token và cấu hình riêng theo phiên bản. Không áp dụng nguyên đường dẫn menu hoặc định dạng scope Cloud cho Data Center.

Theo thông báo Atlassian cập nhật trong năm 2026, **App passwords** của Bitbucket Cloud đã bị chấm dứt để chuyển sang **API tokens**. API token cá nhân là lựa chọn thay cho App password trong tích hợp gắn với user, còn repository/project/workspace access token là credential **gắn với tài nguyên** và thường phù hợp với tự động hóa không cần user lâu dài.

## 7. Tạo repository access token

Giả sử dịch vụ **jenkins-checkout-tests** chỉ cần clone mã từ repository private `commerce/checkout-api` để chạy kiểm thử.

### Chuẩn bị

- Xác định đúng **workspace ID** và **repository slug** (đều là tên minh họa).
- Jenkins chỉ cần **đọc**, không đẩy commit, sửa PR hay quản lý webhook.
- Có quyền quản trị repo và quyền tạo token theo chính sách workspace.
- Xác định thời hạn và owner, ví dụ 90 ngày theo yêu cầu nội bộ.
- Có kho lưu bí mật của Jenkins hoặc secret manager trước khi nhấn tạo.

### Các bước

1. Mở repository trên `bitbucket.org`.
2. Vào **More actions (…) → Settings** hoặc **Repository settings** tùy giao diện.
3. Trong **Security**, chọn **Access tokens → Create access token**.
4. Đặt tên `jenkins-checkout-tests-ro`, phản ánh ứng dụng và mức quyền.
5. Chọn ngày hết hạn, tuân thủ chính sách expiry của workspace.
6. Chỉ cấp **Repository → Read**; không cấp Write/Admin/Delete.
7. Nhấn **Create**; sao chép giá trị token **một lần** vào secret store.
8. Ghi inventory nội bộ: tên token, phạm vi, scopes, owner, ngày hết hạn, job sử dụng (**không ghi secret**).
9. Kiểm tra Git/API và xác nhận token không đọc được repo private ngoài phạm vi.

Nếu phát hiện thiếu quyền, không thể sửa danh sách scopes cũ như một cấu hình chỉnh tùy ý. Hãy tạo token đúng scopes và thay thế theo quy trình cấp mới/rotate.

## 8. Tạo project access token

**Yêu cầu:** Bitbucket Cloud **Premium**, quyền quản trị project và chính sách quản trị cho phép tạo token.

Ví dụ project `CHECKOUT` có ba repo `checkout-api`, `checkout-ui`, `checkout-contract-tests`. Một job kiểm thử tích hợp cần clone cả ba:

1. Mở **project CHECKOUT** trong Bitbucket Cloud.
2. Vào **Project settings → Security → Access tokens** (hoặc **More actions (…) → Settings** tương đương).
3. Nhấn **Create access token**, đặt tên `checkout-integration-tests-ro`.
4. Chọn expiry và **Repository Read** hoặc các quyền đọc khác theo API thực tế.
5. Tạo token, lưu secret trong CI và kiểm tra cả ba repo đều clone được.
6. Thử đọc một repo private **ngoài project** bằng môi trường kiểm thử: phải bị từ chối.

**Đánh đổi:** Project token giúp một job dùng chung credential cho nhiều repo, nhưng nếu bị lộ thì mọi repo trong project được token cho phép đều có nguy cơ bị đọc. Nếu chỉ dùng hai repo trong project gồm nhiều repo nhạy cảm, hai repository token riêng có thể an toàn hơn.

## 9. Tạo workspace access token

**Yêu cầu:** Bitbucket Cloud **Premium** và quyền quản trị workspace phù hợp. Token gắn với **một workspace**, không đại diện mọi workspace của tổ chức Atlassian.

Ví dụ bot `workspace-activity-report` cần tổng hợp dữ liệu repository/PR từ nhiều project của workspace `commerce`:

1. Mở đúng workspace Bitbucket Cloud.
2. Vào **Settings → Workspace settings → Security → Access tokens**.
3. Chọn **Create access token**, đặt tên `commerce-activity-report-ro`.
4. Chọn expiry và chỉ các scope **đọc repository/PR** (thêm scope khác nếu API thật sự cần).
5. Tạo token và lưu secret trong secret manager.
6. Thử đọc dữ liệu theo phạm vi; xác minh bot không thể ghi hoặc quản trị ngoài nhu cầu.
7. Kiểm tra script không giả định token có quyền trên workspace khác hoặc mọi thao tác quản trị workspace.

Workspace token là **phạm vi lớn nhất** trong ba loại nên cần phê duyệt, quản trị expiry và kiểm tra ứng dụng sử dụng. Nếu hai project tokens đủ đáp ứng, nên cân nhắc ranh giới tác động khi một token bị lộ.

## 10. Dùng access token với Git qua HTTPS

**Không đưa secret vào URL Git được lưu trong `.git/config` hoặc lịch sử lệnh.** Với người thao tác tương tác, dùng URL không chứa giá trị token, để Git hỏi password qua credential prompt hoặc credential helper được tổ chức chấp thuận.

~~~bash
# URL chỉ chứa username kỹ thuật, KHÔNG chứa giá trị token
git clone https://x-token-auth@bitbucket.org/commerce/checkout-api.git

# Khi Git hỏi password, nhập access token trong credential prompt.
# Hãy dùng credential helper đáng tin cậy theo chính sách tổ chức.
~~~

Trong ví dụ:

- `x-token-auth` là username kỹ thuật cố định Atlassian hướng dẫn cho **resource access token** khi dùng Git over HTTPS.
- `commerce/checkout-api.git` gồm workspace ID và repository slug, **không** phải project key.
- Git dùng **HTTPS Basic authentication**, access token là password; đây không phải Git qua SSH.
- Clone thành công chứng minh quyền **Read**, không chứng minh quyền push.

Với bản clone đã tồn tại:

~~~bash
git remote set-url origin https://x-token-auth@bitbucket.org/commerce/checkout-api.git
git remote -v
git ls-remote --heads origin
git fetch origin
~~~

Atlassian có ví dụ URL chứa `x-token-auth:TOKEN_VALUE` dành cho automation, nhưng không lưu nguyên URL này vào Git config, tài liệu, chat, log hoặc dòng lệnh có thể bị ghi lịch sử. Với pipeline không tương tác, dùng **secret injection/credential helper** được CI hỗ trợ và hạn chế hiển thị process arguments/log.

### Quyền Git Read/Write

Khi chỉ clone/fetch, dùng **Repository Read**. Nếu bot phải push, theo hướng dẫn resource token cần **Repository Read + Repository Write**. Không cấp Admin chỉ để push. **Branch restrictions và merge checks** vẫn kiểm soát quy trình; có Git Write không mặc nhiên được push trực tiếp lên `main`. Kiểm tra push trên nhánh thử cho phép, không dùng `--force` để “kiểm tra quyền”.

### Bot email và tác giả commit

Atlassian cấp **bot email** dạng `<id>@bots.bitbucket.org` cho resource token. Địa chỉ này không nhận/gửi email và không phải tên token. Nếu job tạo commit, có thể đặt Git identity theo bot email mà hệ thống quản trị hiển thị:

~~~bash
# Địa chỉ bên dưới chỉ là minh họa, không phải địa chỉ bot có thật
git config user.name "CI Checkout Bot"
git config user.email "bot-id-from-bitbucket@bots.bitbucket.org"
~~~

**Git commit author metadata** là dữ liệu cấu hình cục bộ; **xác thực push** do credential thực hiện. Không dùng trường `user.email` làm bằng chứng đã xác thực thành công.

## 11. Dùng access token với REST API

Resource access token có thể được đưa vào header **`Authorization: Bearer`** để gọi Bitbucket Cloud REST API. Ví dụ một yêu cầu GET đọc metadata:

~~~bash
# BITBUCKET_ACCESS_TOKEN được nạp từ secret manager của CI.
# Tắt shell tracing và không in biến chứa secret.
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BITBUCKET_ACCESS_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/commerce/checkout-api"
~~~

Trong ví dụ, `BITBUCKET_ACCESS_TOKEN` là biến môi trường bí mật, **không phải** giá trị token thực trong tài liệu. Header Bearer dành cho REST API; Git over HTTPS thường dùng username/password như mục 10. Không lưu token vào code, ảnh, log hoặc file config và tránh lộ giá trị qua shell tracing/process arguments. Nếu tool CI có cơ chế che biến, dùng nó theo quy định.

Đọc metadata là bước thử ít rủi ro; **không cấp thêm Write/Admin chỉ để chạy GET**. Một endpoint API có thể đòi hỏi các scope khác nhau; ví dụ API lấy PR có thể cần **Pull requests Read** trong khi clone chỉ cần **Repository Read**. Tham chiếu danh sách scope cụ thể ở trang REST API.

Ví dụ endpoint đọc PR:

~~~text
GET https://api.bitbucket.org/2.0/repositories/commerce/checkout-api/pullrequests
~~~

Nếu script clone được mã nhưng gọi PR trả `403`, hãy kiểm tra **scope Pull requests** chứ không lập tức tạo workspace token hoặc cấp Admin.

**API token cá nhân** cũng có thể dùng Bearer nhưng gắn với tài khoản Atlassian và có scopes khác. Khi phần mềm nói “token”, cần xác minh **loại token mà phần mềm hỗ trợ** trước khi chọn credential.

## 12. Liên hệ Bitbucket Pipelines, runner và webhook

### Bitbucket Pipelines

Khi Pipelines chạy trên chính repository, job thường có cơ chế checkout mã tích hợp. **Không tạo token mới chỉ để checkout repo hiện tại** khi quyền sẵn có đã đáp ứng. Token hữu ích khi job phải:

- Clone một repository private **khác**, có thể cùng project hoặc workspace.
- Gọi REST API để lấy/ghi PR, build status hoặc metadata repo.
- Kích hoạt automation khác mà quyền checkout mặc định không đủ.

Sử dụng **secured repository/workspace/deployment variables** hoặc secret manager. Không commit token vào `bitbucket-pipelines.yml`. Tách credential Read của kiểm thử khỏi credential Write của phát hành, và không cấp Write cho job chạy mã PR chưa tin cậy.

### Self-hosted runner

Runner thực thi job trên hạ tầng doanh nghiệp, nhưng Bitbucket Cloud vẫn lưu repository. Resource access token cấp quyền **cho tác vụ Git/API trong job**, không phải credential đăng ký runner. Bảo vệ filesystem, log, process environment và network của runner; tránh cấp credential có quyền quá lớn cho mọi pipeline step hoặc cho mã từ nguồn không tin cậy.

### Webhook và bot review

**Webhook** là việc Bitbucket **gửi sự kiện ra** một endpoint; bot thường cần credential riêng khi **gọi ngược lại** REST API. Receiver chỉ nhận sự kiện push/PR **không nhất thiết cần access token** để đọc HTTP webhook. Bot đọc diff hoặc viết bình luận PR mới cần scope phù hợp.

~~~mermaid
sequenceDiagram
    participant B as Bitbucket Cloud
    participant H as Webhook receiver
    participant A as Review bot
    B->>H: Sự kiện pullrequest:created
    H->>A: Yêu cầu kiểm tra
    A->>B: GET /pullrequests/... (Bearer token)
    B-->>A: Dữ liệu PR nếu được cấp quyền
    A->>B: POST comment nếu có scope Write
~~~

Đừng dùng một token có quyền tạo webhook, ghi PR và xóa repo cho bot chỉ cần đọc PR. Phân tách nhiệm vụ theo API và cấp token đúng phạm vi.

## 13. Quản lý vòng đời: tạo, rotate và revoke

~~~mermaid
flowchart LR
    I["Yêu cầu và phê duyệt"] --> C["Tạo token cấp nhỏ nhất"]
    C --> S["Lưu secret an toàn"]
    S --> T["Kiểm thử quyền"]
    T --> M["Theo dõi expiry"]
    M --> R["Rotate / cấp mới"]
    R --> V["Kiểm thử job mới"]
    V --> X["Revoke credential cũ"]
~~~

### Khi tạo

- Đặt tên theo ứng dụng và phạm vi, ví dụ `jenkins-checkout-ro`.
- Đặt expiry và owner. Atlassian cho phép workspace admin quy định **khoảng hết hạn tối đa** với token ở các cấp; tài liệu nêu mặc định 365 ngày và khuyến nghị tối đa một năm.
- Sao chép secret một lần vào kho secrets, bật masking; không dán secret vào ticket, chat, log hoặc code.
- Tạo inventory **không chứa secret**: tên token, cấp, scopes, ngày tạo/hết hạn, chủ sở hữu, job sử dụng và lịch review.

### Khi rotate

1. Kiểm kê job và các secret references dùng token cũ.
2. Vào trang **Access tokens** tương ứng, dùng menu hành động **Rotate**, chọn expiry mới.
3. Sao chép **secret mới** vào secret manager, cập nhật mọi job liên quan.
4. Chạy lại Git/API smoke test và các pipeline/runner tiêu biểu.
5. Xác nhận token cũ hết hiệu lực và dọn các tham chiếu cũ.

Theo hướng dẫn rotate mới của Atlassian: token chưa hết hạn và còn thời gian sống **trên 30 phút** sẽ được rút xuống khoảng **30 phút** sau khi rotate; token chỉ còn tối đa 30 phút giữ phần thời gian còn lại; token đã hết hạn không sống lại. Cần thay secret trong khoảng chuyển tiếp thực tế và sẵn sàng xử lý job lỗi. **Rotate giữ scopes cũ**; nếu cần đổi scopes, hãy tạo token mới.

### Khi revoke

Nếu token bị lộ, không còn cần hoặc đã thay thế:

1. Xác định token ở đúng cấp repository/project/workspace.
2. Chọn **Revoke** tại trang **Access tokens** tương ứng.
3. Thử lại trên tài nguyên private: token cũ không còn truy cập được; token mới (nếu có) vẫn hoạt động.
4. Dọn credential trong CI/secret store và cập nhật inventory.

Khi nghi ngờ lộ secret, ưu tiên rotate/revoke theo quy trình ứng phó sự cố và rà soát log/audit nếu có. Xóa secret khỏi commit mới **không xóa nó khỏi Git history**; token đã xuất hiện trong Git phải xem là bị lộ.

## 14. Bảng chẩn đoán lỗi

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| REST API trả `401 Unauthorized` | Token thiếu, hết hạn/revoked, header sai | Kiểm tra secret nạp vào job, expiry, loại token, Bearer header; không in giá trị |
| REST API trả `403 Forbidden` | Thiếu scope hoặc sai phạm vi token | Đối chiếu endpoint và cấp tài nguyên, đừng cấp Admin ngay |
| Repository private trả `404` | Sai workspace/slug hoặc không đủ quyền xem | Sao chép URL từ nút Clone, kiểm tra Repository Read |
| HTTPS Git authentication failed | Dùng password cũ, sai credential helper hoặc sai loại token | Dùng `x-token-auth` với resource token theo hướng dẫn |
| Clone được nhưng push lỗi | Read-only, push URL khác hoặc branch restrictions | Kiểm tra Write, `git remote -v` và chính sách branch |
| Clone được nhưng API PR lỗi `403` | Repository Read không kèm Pull requests Read | Tạo token đủ scope ở đúng repo |
| Pipeline tự nhiên thất bại | Token hết hạn, rotate hoặc secret sai | Kiểm tra expiry, tình trạng rotate/revoke và CI variables |
| Không thấy project/workspace token | Chưa Premium hoặc thiếu quyền quản trị | Kiểm tra gói/quyền; cân nhắc repository tokens |
| Token repo A không đọc repo B cùng project | Token giới hạn một repository | Dùng token B hoặc project token nếu phù hợp |
| Runner có credential nhưng không chạy | Runner offline, sai nhãn hoặc mạng | Kiểm tra cấu hình runner độc lập với token |
| Webhook tới nhưng bot không đọc được PR | Receiver hoạt động, API token thiếu quyền | Kiểm tra riêng webhook và yêu cầu REST API |

**Không chữa lỗi bằng cách mở repo thành public, in secret ra log, bỏ branch restrictions hoặc cấp workspace Admin.** Chẩn đoán phạm vi và scope trước khi đổi quyền.

## 15. Tình huống tổng hợp

Nhóm thương mại điện tử có một workspace `commerce` gồm:

~~~text
Workspace commerce
├── Project CHECKOUT
│   ├── checkout-api
│   └── checkout-ui
└── Project PLATFORM
    └── infra-config

Automation:
1. jenkins-checkout: clone checkout-api và chạy unit test
2. integration-checkout: clone checkout-api và checkout-ui
3. quality-report: đọc PR của nhiều project trong workspace
4. infra-deployer: push nhánh release vào infra-config
5. vendor-audit: đọc checkout-api trong hai tuần
~~~

Giả sử workspace dùng **Bitbucket Cloud Premium**, các repository đều private và cần hạn chế hậu quả khi token lộ:

| Automation | Token nên chọn | Scope/vòng đời |
| --- | --- | --- |
| `jenkins-checkout` | Repository token của `checkout-api` | Repository Read, lưu trong Jenkins |
| `integration-checkout` | Project token của `CHECKOUT` hoặc 2 repository token | Read; hai token riêng nếu cần giảm phạm vi |
| `quality-report` | Workspace token của `commerce` | Repository/Pull requests Read, không Write |
| `infra-deployer` | Repository token của `infra-config` | Repository Read + Write, giữ branch protections |
| `vendor-audit` | Repository token của `checkout-api` | Read, hạn ngắn (ví dụ 14 ngày), revoke khi xong |

Nếu dùng **một workspace token Write** cho cả năm dịch vụ, sự cố ở một job test có thể ảnh hưởng nhiều repository. Tách token theo chức năng giúp revoke/rotate một integration mà không cắt quyền các hệ thống khác.

### Kiểm thử quyền

1. Token `jenkins-checkout` dùng `git ls-remote` với `checkout-api`: **thành công**.
2. Cùng token thử đọc repository private `infra-config`: **bị từ chối**.
3. Token `infra-deployer` thử đọc `checkout-api`: **bị từ chối** nếu không có quyền khác.
4. Bot `quality-report` gọi GET PR theo endpoint/scope: **thành công**.
5. Khi hết hạn kiểm toán, **revoke** token `vendor-audit` và xác minh token cũ không còn truy cập nội dung private.

Chỉ ghi tên token không bí mật, phạm vi, kết quả và thời điểm vào biên bản; không ghi giá trị secret.

## 16. Câu hỏi tự kiểm tra và đáp án

1. Một script chỉ đọc `orders-api`. **Chọn loại token nào?** Repository token, scope Repository Read.
2. Bot cần đọc toàn project `ORDERS`, workspace có Premium. **Cấp nào phù hợp?** Project token hẹp hơn workspace; có thể dùng nhiều repo tokens nếu cần tách rủi ro.
3. Jenkins phải push nhánh feature. **Repository Read có đủ không?** Không; cần Read + Write, chưa cần Admin. Tuân thủ branch restrictions.
4. Bot clone được nhưng API PR trả `403`. **Kiểm tra gì?** Scope Pull requests, endpoint, và phạm vi token.
5. Một workspace token truy cập hai workspace khác nhau được không? **Không**, phải tách credentials hoặc dùng cơ chế tích hợp khác.
6. Token mới hoạt động nhưng token cũ chưa revoke. **Làm gì?** Kiểm tra consumer của token mới, revoke token cũ, dọn tham chiếu và inventory.
7. Resource access token và API token cá nhân khác nhau ra sao? **Resource token gắn với tài nguyên; API token cá nhân gắn với tài khoản người dùng**, có cách quản trị/scopes khác.
8. Có self-hosted runner thì tự có quyền mọi repository không? **Không**; runner là nơi chạy job, credential và scope mới xác định quyền Git/API.

## 17. Checklist vận hành

- [ ] Xác định **đúng repo/project/workspace** và ứng dụng cần quyền.
- [ ] Chọn cấp **nhỏ nhất**; kiểm tra Premium khi chọn project/workspace token.
- [ ] Đối chiếu scope của Git và từng endpoint PR/webhook/Pipelines/runner.
- [ ] Không cấp Write/Admin/Delete nếu chỉ cần Read.
- [ ] Đặt tên token theo ứng dụng, chọn owner và expiry.
- [ ] Kiểm tra giới hạn số token đang có và chính sách expiry workspace.
- [ ] Lưu secret trong kho quản lý bí mật; không ghi token vào URL remote/Git/log.
- [ ] Thử thao tác cần thiết và thử một tài nguyên private ngoài phạm vi trong môi trường kiểm thử.
- [ ] Kiểm tra branch restrictions và merge checks khi bot được phép push.
- [ ] Lập lịch rotate/revoke, có phương án xử lý credential bị lộ.
- [ ] Duy trì inventory không chứa secret.

## 18. Tổng kết và tài liệu tham khảo

**Repository token** thích hợp nhất khi ứng dụng chỉ cần một repo. **Project token** phù hợp với nhiều repo trong cùng project và **workspace token** phù hợp khi cần nhiều project trong cùng workspace; hai cấp sau là tính năng **Bitbucket Cloud Premium**. Mọi cấp đều cần scope chính xác, lưu secret an toàn, expiry phù hợp và quy trình rotate/revoke.

Tài liệu Atlassian để đối chiếu khi thực hành:

1. [Access tokens – Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/) — phạm vi, giới hạn 25 token mỗi tài nguyên và yêu cầu Premium.
2. [Access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-tokens/) và [Create a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-access-token/).
3. [Access tokens for a project](https://support.atlassian.com/bitbucket-cloud/docs/project-access-tokens/) và [Create a project access token](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project-access-token/).
4. [Access tokens for a workspace](https://support.atlassian.com/bitbucket-cloud/docs/workspace-access-tokens/) và [Create a workspace access token](https://support.atlassian.com/bitbucket-cloud/docs/create-a-workspace-access-token/).
5. [Repository token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/), [Project token permissions](https://support.atlassian.com/bitbucket-cloud/docs/project-access-token-permissions/) và [Workspace token permissions](https://support.atlassian.com/bitbucket-cloud/docs/workspace-access-token-permissions/).
6. [Using access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/using-access-tokens/), [project](https://support.atlassian.com/bitbucket-cloud/docs/using-project-access-tokens/) và [workspace](https://support.atlassian.com/bitbucket-cloud/docs/using-workspace-access-tokens/).
7. [Require access token expiry](https://support.atlassian.com/bitbucket-cloud/docs/require-access-token-expiry/) và [Rotate a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/).
8. [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/) — phân biệt với API token cá nhân.
9. [Bitbucket Cloud REST API](https://developer.atlassian.com/cloud/bitbucket/rest/intro/) — phạm vi quyền của endpoint.
10. [Atlassian Community – App password deprecation update, 2026](https://community.atlassian.com/forums/discussion/3237429/deprecation-notice-bitbucket-cloud-app-password-brownout-schedule-and-next-steps).

*Lưu ý thời điểm:* Thông tin được đối chiếu với tài liệu Atlassian trong **tháng 12/2026**. Giao diện, gói dịch vụ, scopes và quy định thời hạn token có thể thay đổi; trước khi áp dụng vào production, kiểm tra trực tiếp tài liệu sản phẩm và chính sách của tổ chức.
