# Phân biệt API token cá nhân và access token theo tài nguyên

## Mục tiêu bài học

Trong chương **Xác thực** của mô-đun **COLLABORATION_BITBUCKET**, đội phát triển cần cấp quyền cho thành viên và các thành phần tự động hóa tương tác với Bitbucket Cloud: clone/push mã nguồn, mở pull request, truy vấn REST API, chạy Pipelines, webhook, runner và triển khai bản phát hành. Mỗi tác vụ cần thông tin xác thực phù hợp để có thể quản lý quyền, theo dõi và thu hồi an toàn.

Hai tên gọi dễ gây nhầm lẫn nhất là **Atlassian API token cá nhân** (*user-based API token*) và **Bitbucket access token theo tài nguyên** (*repository/project/workspace access token*). Cả hai đều là chuỗi bí mật có thể dùng khi làm việc với Git qua HTTPS hoặc REST API, nhưng khác nhau về **danh tính sở hữu, phạm vi truy cập, cách quản lý và vòng đời**.

Sau bài học, người học có thể:

1. Phân biệt API token gắn với **người dùng** và access token gắn với **repository, project hoặc workspace**.
2. Chọn loại token phù hợp cho công việc của cá nhân và các tác vụ CI/CD dùng chung.
3. Phân biệt tên quyền (*scope*) của API token cá nhân với access token theo tài nguyên; cấp quyền tối thiểu để đọc mã, ghi mã hoặc làm việc với pull request.
4. Xác định cách tạo, sử dụng, luân chuyển (*rotate*) và thu hồi token an toàn.
5. Chẩn đoán các lỗi xác thực, phân quyền hoặc giới hạn tài nguyên mà không làm lộ token.

> **Phạm vi:** Nội dung áp dụng cho **Bitbucket Cloud** tại https://bitbucket.org, không đồng nhất với Bitbucket Data Center tự quản lý. Các đường dẫn giao diện Atlassian có thể được điều chỉnh theo thời gian hoặc gói dịch vụ. Các tài khoản, tên workspace, repository và token placeholder trong ví dụ đều là dữ liệu giả lập; không dán token thật vào tài liệu, bài tập hoặc log.

## 1. Hai khái niệm cần phân biệt

### 1.1. API token cá nhân là gì?

**API token cá nhân** do một người tạo trong **Atlassian account settings** và được gắn với danh tính Atlassian của chính người đó. Token cho phép công cụ thay mặt người dùng truy cập các tài nguyên mà **người dùng được cấp quyền**, với các **scope đã chọn khi tạo token**.

Ví dụ: Lan có quyền đọc repository `team-platform/orders-api` và tạo token cá nhân với `read:repository:bitbucket`. Một script dùng token này có thể đọc repository đó; token **không tự cấp quyền truy cập** vào repository private khác mà Lan chưa được cấp.

API token cá nhân phù hợp cho những tác vụ có người chịu trách nhiệm rõ ràng, chẳng hạn thử nghiệm truy vấn REST API, một công cụ cá nhân hoặc Git HTTPS khi công cụ yêu cầu token. Nếu công việc thực sự thuộc về dịch vụ chạy liên tục và nhiều người cùng duy trì, cần cân nhắc loại thông tin xác thực gắn với tài nguyên thay vì đưa token cá nhân của một lập trình viên vào pipeline dùng chung.

API token không phải **mật khẩu tài khoản Atlassian**: token không đăng nhập được vào giao diện Bitbucket trên trình duyệt và không dùng thay cho mã MFA/SSO.

### 1.2. Access token theo tài nguyên là gì?

**Access token theo tài nguyên** được tạo và quản lý tại một thực thể Bitbucket Cloud:

- **Repository access token:** chỉ dùng cho **một repository**.
- **Project access token:** dùng cho **một project** và các repository nằm trong project đó; là **tính năng Premium**.
- **Workspace access token:** dùng trong **một workspace** và các project/repository thuộc workspace đó; là **tính năng Premium**.

Token thuộc về **tài nguyên**, không phải tài khoản cá nhân của một developer. Người có quyền quản trị phù hợp tạo và quản lý chúng cho một ứng dụng hoặc tác vụ cụ thể. Một repository access token không thể tự truy cập repository thứ hai chỉ vì người tạo token có quyền admin ở đó.

Những token này thích hợp với hệ thống build, tác vụ phát hành, bot hoặc dịch vụ tích hợp cần làm việc trong phạm vi tài nguyên đã xác định. Chúng không đăng nhập được vào trang web Bitbucket và không cho phép truy cập ra ngoài tài nguyên đã gắn.

### 1.3. Bảng so sánh nhanh

| Tiêu chí | **API token cá nhân** | **Access token theo tài nguyên** |
| --- | --- | --- |
| **Gắn với** | Một **Atlassian account** | Một **repository**, **project** hoặc **workspace** |
| **Ai tạo/quản lý** | Chủ tài khoản trong Atlassian account settings | Quản trị viên có quyền ở tài nguyên tương ứng |
| **Phạm vi** | Những gì tài khoản người dùng được phép, giới hạn thêm bởi scope và có thể giới hạn theo workspace khi tạo | Chỉ tài nguyên được chọn và cấp con phù hợp, giới hạn bởi permission/scope |
| **Tên scope** | Dạng `read:repository:bitbucket`, `write:repository:bitbucket` | Dạng `repository`, `repository:write` |
| **Ứng dụng phù hợp** | Tác vụ cá nhân, thử nghiệm tích hợp hoặc Git HTTPS theo danh tính người dùng | CI/CD, bot, job quản lý một repo/project/workspace |
| **Quản lý khi đổi nhân sự** | Phụ thuộc vào quyền và vòng đời danh tính chủ token | Do quản trị tài nguyên kiểm soát độc lập với người tạo |
| **Gói dịch vụ** | Tính năng API token tài khoản, với scope Bitbucket cần chọn đúng | Repository token có sẵn; **project/workspace token yêu cầu Premium** |
| **Giới hạn số lượng** | Tuân theo giới hạn token tài khoản và chính sách Atlassian tương ứng | Tối đa **25 token cho mỗi repository**, **25 cho mỗi project**, **25 cho mỗi workspace** |
| **Đăng nhập Bitbucket UI** | Không | Không |
| **Xác thực API / Git HTTPS** | Có, với quyền/scope phù hợp | Có, với quyền/scope phù hợp |
| **Thu hồi** | Tại tài khoản Atlassian | Tại trang **Access tokens** của tài nguyên |
| **Mức độ chia sẻ** | Không chia sẻ token cá nhân cho nhóm | Một token cho một ứng dụng; quản lý bí mật qua secret manager, không chia sẻ tùy tiện |

> **Điểm quan trọng:** Token “gắn với tài nguyên” không có nghĩa mọi thao tác quản trị tài nguyên đều được phép. Quyền được chọn khi tạo token và giới hạn API vẫn áp dụng; chẳng hạn các access token không dùng để quản lý các thao tác cấp workspace ngoài khả năng được Bitbucket cho phép.

## 2. Mô hình quyết định quyền thực tế

Dù một token được tạo thành công, yêu cầu vẫn có thể trả về `401` hoặc `403`.

Với **API token cá nhân**, quyền hiệu lực phụ thuộc vào cả quyền của **người dùng** và **scope của token**:

~~~text
Người dùng được phép truy cập repository?
              AND
Token có scope cho thao tác đó?
              AND
Chính sách repository/branch cho phép?
              ↓
        Thao tác mới được phép
~~~

Với **access token theo tài nguyên**, quyền hiệu lực phụ thuộc vào **ranh giới tài nguyên** và **permission của chính token**:

~~~text
Đích nằm trong repository/project/workspace
mà token được tạo cho?
              AND
Token có permission cho thao tác đó?
              AND
Chính sách API/repository/branch cho phép?
              ↓
        Thao tác mới được phép
~~~

~~~mermaid
flowchart LR
    U["Lan<br/>Atlassian account"] --> A["API token cá nhân<br/>scope Bitbucket"]
    A --> R1["Repo Lan có quyền"]
    A -. "Không tự cấp quyền" .-> R2["Repo Lan không có quyền"]

    X["Repo orders-api"] --> T["Repository access token<br/>permission read"]
    T --> X
    T -. "Ngoài phạm vi" .-> Y["Repo billing-api"]
~~~

**Ví dụ:** Token cá nhân có scope ghi repository nhưng chủ tài khoản chỉ được cấp **Read** ở `orders-api` thì **không thể push**. Repository access token có permission ghi `orders-api` vẫn không thể đọc `billing-api`, trừ khi đó là token ở cấp bao phủ tài nguyên thích hợp và có permission tương ứng.

**Lưu ý về nhánh:** Scope ghi không thay thế branch restrictions, merge checks, yêu cầu pull request hoặc chính sách phát hành. Đừng cấp scope `Admin` chỉ để khắc phục lỗi push vào một nhánh được bảo vệ.

## 3. So sánh scope: tên giống nghĩa nhưng không giống cú pháp

Một nguyên nhân phổ biến gây lỗi là sao chép tên scope của API token cá nhân sang danh sách permission của access token theo tài nguyên (hoặc ngược lại).

| Nhu cầu | API token **cá nhân** | Access token **theo tài nguyên** |
| --- | --- | --- |
| Đọc mã / clone | `read:repository:bitbucket` | Repository Read: `repository` |
| Ghi mã / push | `read:repository:bitbucket` **và** `write:repository:bitbucket` | Repository Read `repository` **và** Repository Write `repository:write` |
| Đọc pull request qua API | `read:pullrequest:bitbucket` | Pull requests Read: `pullrequest` |
| Tạo/sửa/merge PR qua API | `write:pullrequest:bitbucket` và scope đọc/tài nguyên liên quan nếu endpoint yêu cầu | Pull requests Write: `pullrequest:write` và permission liên quan nếu endpoint yêu cầu |
| Truy cập thao tác Pipelines | Scope riêng, ví dụ `read:pipeline:bitbucket`, `write:pipeline:bitbucket` | Permission riêng, ví dụ `pipeline`, `pipeline:write` khi cấp token hỗ trợ |
| Gọi webhook API | Scope riêng theo endpoint, ví dụ `read:webhook:bitbucket` | Permission webhook phù hợp với loại token và endpoint |

**Không ngầm suy ra scope:** Trong hệ thống scope mới của API token, `write:repository:bitbucket` **không tự bao gồm** `read:repository:bitbucket`. Tương tự, có quyền đọc repository chưa có nghĩa đọc được nội dung pull request qua endpoint riêng. Khi xây dựng bot hỗ trợ code review, merge checks, runner hoặc webhook, cần đọc danh sách scope của **đúng endpoint** trước khi cấp quyền.

Ví dụ phân tích:

- Job **chỉ clone source để chạy kiểm thử**: repository access token chỉ cần **Repository Read** `repository`, không cần permission PR, Pipelines Admin hoặc Delete.
- Job **đẩy tag/commit release**: thường cần Read và Write repository, nhưng phải kiểm tra branch restrictions và chính sách ký commit của nhóm.
- Bot **bình luận, duyệt hoặc merge PR**: cần scope/permission PR theo endpoint; chỉ cấp Repository Write chưa đủ.
- Bot **kích hoạt pipeline hoặc đọc thông tin runner**: cân nhắc các scope Pipelines/Runners độc lập, không thêm Admin hoặc Delete khi không cần.

Với thao tác thay đổi quyền, phân quyền repository hoặc webhook, kiểm tra cả quyền admin của tài nguyên và các permission API bắt buộc. Một token có scope đúng cú pháp vẫn có thể không thực hiện được hành động mà loại token hoặc API không hỗ trợ.

## 4. Tạo API token cá nhân với Bitbucket scopes

Tài liệu hiện hành của Atlassian hướng dẫn:

1. Đăng nhập Atlassian account của chính bạn.
2. Mở avatar/profile → **Account settings** → tab **Security**.
3. Chọn **Create and manage API tokens** → **Create API token with scopes**.
4. Đặt tên thể hiện mục đích (ví dụ `lan-local-git-read`), chọn ngày hết hạn phù hợp rồi chọn **Next**.
5. Chọn **Bitbucket** làm ứng dụng và chọn scope cần dùng (ví dụ `read:repository:bitbucket`).
6. Kiểm tra lại quyền, ngày hết hạn, phạm vi workspace được chọn nếu giao diện cung cấp và tạo token.
7. **Sao chép bí mật ngay lúc tạo** và lưu vào công cụ quản lý bí mật phù hợp; token không hiển thị lại sau khi đóng màn hình.

Một API token cá nhân có thể được **giới hạn thêm vào một workspace** nếu bạn chọn cấu hình phạm vi tương ứng. Nhưng kể cả khi không giới hạn theo workspace, token vẫn chỉ dùng được với những tài nguyên mà **chủ tài khoản có quyền truy cập**.

**Không lưu token trong:** mã nguồn, README, shell history, Git remote URL, ticket/chat, ảnh chụp màn hình, file `.env` được commit, log CI/CD hoặc tệp cấu hình chia sẻ. Với hoạt động Git hằng ngày, Atlassian khuyên dùng **SSH key** hoặc **Git Credential Manager** để giảm thao tác xử lý bí mật thủ công.

### Ví dụ Git HTTPS dùng API token cá nhân

Trong terminal, sao chép URL clone đúng của repository mà bạn được phép truy cập:

~~~bash
# Chỉ nhập đúng Bitbucket username của bạn, không nhập token vào URL.
git ls-remote https://BITBUCKET_USERNAME@bitbucket.org/team-platform/orders-api.git HEAD
~~~

Khi Git hỏi **Password**, nhập API token có scope đọc repository. Bitbucket username dùng với Git có phân biệt chữ hoa/chữ thường. Theo tài liệu Atlassian, bạn cũng có thể dùng username cố định `x-bitbucket-api-token-auth`:

~~~bash
git ls-remote https://x-bitbucket-api-token-auth@bitbucket.org/team-platform/orders-api.git HEAD
~~~

`git ls-remote` chỉ đọc tham chiếu từ remote và không tạo commit hoặc push mã. Đây là ví dụ để hiểu cách xác thực; URL `team-platform/orders-api` chỉ là placeholder. Nếu Git Credential Manager đã cấu hình, cách hiện prompt và lưu credential có thể khác tùy máy.

## 5. Tạo access token gắn với repository, project hoặc workspace

### 5.1. Repository access token

Một người có quyền quản trị repository được phép thực hiện:

1. Mở repository đích trên Bitbucket Cloud.
2. Chọn **More actions (…) → Settings**.
3. Dưới nhóm **Security**, chọn **Access tokens** → **Create access token**.
4. Đặt tên theo **mục đích + công cụ**, ví dụ `jenkins-orders-clone`; chọn ngày hết hạn theo chính sách.
5. Chọn **chỉ các permission thật sự cần**; ví dụ Repository Read cho job chỉ clone source.
6. Xác nhận tạo và sao chép token **một lần** vào secret store của CI/CD; lưu metadata (owner, ứng dụng, ngày hết hạn) ở nơi quản trị, nhưng **không lưu giá trị token** vào tài liệu chung.

Token này chỉ có tác dụng trong **repository đích**. Nếu một job phải clone cả `orders-api` và `billing-sdk` trong hai repository khác nhau, repository access token của `orders-api` không đương nhiên truy cập được `billing-sdk`. Cần thiết kế quyền khác, chẳng hạn token riêng cho mỗi repo hoặc token cấp project nếu cả hai nằm trong cùng project và tính năng Premium phù hợp.

### 5.2. Project access token (Premium)

Được tạo từ **Project settings → Security → Access tokens** bởi người có quyền phù hợp. Quyền token có thể áp dụng cho **các repository của đúng project đó**, không mở rộng ra project khác trong workspace.

Ví dụ: một job đóng gói SDK dùng hai repository thuộc project `SHARED`. Project token có scope đọc repository của project này có thể đơn giản hóa quản lý so với việc cấp riêng hai repository token, nhưng phạm vi của nó rộng hơn. Chỉ chọn khi thực sự cần; giới hạn permission và hạn dùng.

### 5.3. Workspace access token (Premium)

Được tạo trong **Workspace settings → Security → Access tokens** bởi workspace admin. Token thuộc **một workspace** và có thể áp dụng cho các project/repository trong đó theo quyền đã cấp, vì thế phạm vi thường rộng nhất trong ba loại token theo tài nguyên.

Ví dụ: một ứng dụng nội bộ cần báo cáo chỉ đọc các repository trong toàn workspace. Workspace token có quyền đọc phù hợp có thể hợp lý, nhưng cần chấp nhận phạm vi truy cập lớn và quản lý chặt chẽ. Nếu chỉ một repository, hãy ưu tiên repository token.

### 5.4. So sánh mức độ bao phủ

~~~mermaid
flowchart TD
    W["Workspace team-platform"] --> P["Project BACKEND"]
    W --> Q["Project SHARED"]
    P --> A["Repo orders-api"]
    P --> B["Repo payments-api"]
    Q --> C["Repo client-sdk"]

    RT["Repository token"] -. "Đúng repo" .-> A
    PT["Project token (Premium)"] -. "Một project" .-> P
    WT["Workspace token (Premium)"] -. "Một workspace" .-> W
~~~

Tài liệu Atlassian giới hạn tối đa **25 repository tokens trên mỗi repository**, **25 project tokens trên mỗi project** và **25 workspace tokens trên mỗi workspace**. Không nên dùng chung một token cho nhiều ứng dụng chỉ để giảm số lượng token, vì như vậy khó khoanh vùng thu hồi và kiểm tra nguồn truy cập.

Quản trị viên workspace có thể yêu cầu **ngày hết hạn tối đa** cho các access token cấp workspace, project và repository; Atlassian đề xuất giới hạn tối đa khoảng **365 ngày**. Khi chính sách yêu cầu ngày hết hạn, trang tạo token sẽ không cho chọn `No expiry`.

## 6. Sử dụng access token theo tài nguyên với Git và REST API

### 6.1. Git qua HTTPS với repository access token

Đối với Git CLI, tài liệu Atlassian hướng dẫn dùng username cố định `x-token-auth`. Ví dụ kiểm tra kết nối read-only:

~~~bash
# Không dán token vào URL; Git sẽ yêu cầu password.
git ls-remote https://x-token-auth@bitbucket.org/team-platform/orders-api.git HEAD
~~~

Khi được hỏi **Password**, nhập **repository access token** có Repository Read (`repository`). Nếu công cụ cần push, token phải có permission ghi phù hợp (`repository:write` cùng Repository Read), nhưng nhánh đích và chính sách Git vẫn có thể chặn thao tác push.

Trong automation, nên cấp token cho job thông qua **secret manager hoặc secret variable** của hệ thống chạy và đảm bảo token không bị in vào terminal, log hoặc artifact. Không đặt token vĩnh viễn vào remote URL theo dạng:

~~~text
KHÔNG SỬ DỤNG TRONG CẤU HÌNH THẬT:
https://x-token-auth:<TOKEN_SECRET>@bitbucket.org/team-platform/orders-api.git
~~~

URL chứa token có thể lọt vào `.git/config`, lịch sử shell, log Git, stack trace hoặc bản sao cấu hình khi debug.

### 6.2. REST API: gửi Bearer token

Cả API token cá nhân và access token theo tài nguyên đều có thể xác thực yêu cầu Bitbucket Cloud REST API qua header **Authorization: Bearer** khi có scope thích hợp:

~~~http
GET /2.0/repositories/team-platform/orders-api HTTP/1.1
Host: api.bitbucket.org
Accept: application/json
Authorization: Bearer <TOKEN_DO_SECRET_MANAGER_CUNG_CAP>
~~~

Đây là **mẫu HTTP**, không chứa token thật và không phải lệnh terminal. Ứng dụng phải đưa bí mật vào header tại runtime bằng cơ chế an toàn, không log header hoặc hardcode vào source code.

Nếu dùng **HTTP Basic** với API token **cá nhân** cho REST API, Atlassian hướng dẫn sử dụng **email Atlassian account + API token**. Với **Git HTTPS**, sử dụng **Bitbucket username + API token** (hoặc username cố định được hỗ trợ).

Với **resource access token** trên Git, username cố định thường là **`x-token-auth`**; với REST API nên ưu tiên Bearer header. Không nhầm username Git, email tài khoản và tên token: chúng là những giá trị khác nhau.

### 6.3. Danh tính ghi commit khi dùng token theo tài nguyên

Repository access token sử dụng danh tính bot do Bitbucket tạo. Nếu job tự tạo **Git commit** hoặc tag, cần đặt thông tin tác giả commit một cách có chủ đích:

~~~bash
# Chỉ thực hiện trong repository của job được phép ghi mã.
git config user.name "Release Automation"
git config user.email "BOT_ID@bots.bitbucket.org"
~~~

`BOT_ID@bots.bitbucket.org` là **placeholder**. Địa chỉ email bot thực tế được hiển thị trong thông tin access token của repository và dùng để liên kết thao tác Git với token; không tự suy ra từ tên hiển thị token. Việc đặt `git config user.email` **không thay thế** bước xác thực và không cấp quyền push.

Đối với API token cá nhân, lịch sử commit vẫn lấy `user.name` và `user.email` từ cấu hình Git; token cá nhân chỉ xác thực truy cập remote. Phân biệt **ai xác thực thao tác** với **tác giả khai báo trong Git commit** là quan trọng khi đánh giá audit và code review.

## 7. Token, SSH key, OAuth và app password: không nên nhầm

| Cơ chế | Vai trò | Ghi nhớ |
| --- | --- | --- |
| **API token cá nhân** | Thao tác REST/Git dưới danh tính tài khoản người dùng, theo scope | Không dùng làm mật khẩu đăng nhập website |
| **Repository/project/workspace access token** | Thao tác máy-máy theo quyền của tài nguyên | Phù hợp bot/CI/CD; scope và phạm vi được xác định khi tạo |
| **SSH key cá nhân** | Git qua SSH của developer | Không tương đương token REST API |
| **Repository/project/workspace access key (SSH)** | Khóa SSH cấp quyền Git cho hệ thống/tài nguyên theo loại key | Khác **access token** dạng chuỗi dùng với HTTPS/Bearer |
| **OAuth** | Luồng ủy quyền cho ứng dụng thay mặt người dùng | Ưu tiên cho tích hợp có nhiều người dùng hoặc cần quy trình đồng ý/cấp quyền động |
| **App password (cũ)** | Cơ chế token người dùng trước đây của Bitbucket Cloud | Không tạo mới từ **09/09/2025**; các app password còn lại đã bị vô hiệu từ **09/06/2026** |

Không phát triển tính năng mới dựa trên app password cũ; chuyển sang **API token có scopes**, **resource access token**, OAuth hoặc SSH phù hợp. Atlassian account password thông thường cũng không dùng để xác thực Git HTTPS.

**Lưu ý MFA:** Tài liệu Atlassian cho biết token được thiết kế phục vụ automation mà không yêu cầu thực hiện 2SV tại mỗi API call. Điều đó **không** có nghĩa nên tắt MFA trên Atlassian account hoặc giảm kiểm soát quyền truy cập của người tạo token.

## 8. Quy tắc lựa chọn loại token trong thực tế

| Tình huống | Loại xác thực gợi ý | Vì sao? |
| --- | --- | --- |
| Lập trình viên dùng Git hằng ngày | **SSH key cá nhân** hoặc **Git Credential Manager**; API token nếu cần | Tránh xử lý token thô trong terminal, gắn hoạt động với cá nhân |
| Script do một thành viên chạy để đọc repository người đó có quyền | **API token cá nhân** với Read và scope cần thiết | Gắn trách nhiệm cá nhân; giới hạn quyền theo tài khoản |
| Jenkins chỉ clone **một repository** | **Repository access token** Read | Phạm vi nhỏ, dễ thu hồi riêng job |
| Bot release chỉ ghi vào **một repository** | **Repository access token** Read + Write, kết hợp branch policy | Hạn chế phạm vi ảnh hưởng; không cần user token của nhân viên |
| Ứng dụng CI truy cập nhiều repository cùng **một project** | **Project access token (Premium)** với permission tối thiểu | Một secret theo ranh giới project, cần đánh giá phạm vi rộng hơn |
| Báo cáo tổng hợp repository trên **một workspace** | **Workspace access token (Premium)**, chỉ quyền đọc cần thiết | Phù hợp khi cần dữ liệu toàn workspace |
| Dịch vụ cho nhiều người dùng cấp quyền riêng | **OAuth / tích hợp phù hợp** | Không thu gom và dùng chung token cá nhân của nhiều người |
| Bot chỉ dùng một endpoint webhook nhận event | Thường **không cần token Git** chỉ để nhận sự kiện | Xác thực webhook và quyền gọi API tiếp theo là các vấn đề khác nhau |

**Nguyên tắc ít quyền nhất:** Chọn ranh giới tài nguyên **nhỏ nhất**, permission **ít nhất**, hạn dùng **phù hợp** và tách token cho từng ứng dụng. Trước khi cấp quyền Pipelines, Runners, Pull requests hoặc Webhooks, hãy xác minh endpoint thật sự cần loại scope nào.

## 9. Quản lý vòng đời token: tạo, giám sát, rotate, revoke

### 9.1. Ghi nhận metadata, giữ kín giá trị token

Một bản ghi quản trị nên có các trường:

| Trường | Giá trị minh họa |
| --- | --- |
| Tên | `jenkins-orders-clone` |
| Loại token | Repository access token |
| Tài nguyên | `team-platform/orders-api` |
| Mục đích | Jenkins chỉ clone mã |
| Permission | Repository Read (`repository`) |
| Chủ quản/đơn vị | Nhóm DevOps |
| Nơi lưu bí mật | Credential store của Jenkins |
| Ngày hết hạn | Theo chính sách tổ chức |
| Ngày kiểm tra lại | Theo chu kỳ vận hành |
| Quy trình thu hồi | Repository Settings → Security → Access tokens |

**Không** lưu chuỗi token vào bảng quản trị; chỉ lưu metadata và tham chiếu tới vault/secret manager. Khi pipeline cần dùng token, cấp ở runtime, giới hạn người được xem/sửa secret và đảm bảo job fork hoặc mã chưa tin cậy không được truy cập bí mật đó.

### 9.2. Rotate và revoke

**API token cá nhân:**

1. Chủ tài khoản vào **Atlassian account → Security → Create and manage API tokens**.
2. Khi thay bí mật, tạo token mới cùng mục đích với phạm vi quyền được rà soát.
3. Cập nhật công cụ/credential store dùng token; chạy thử thao tác cần thiết.
4. **Revoke** token cũ sau khi chuyển xong, hoặc thu hồi ngay nếu nghi bị lộ.

**Resource access token:**

1. Quản trị viên vào trang **Access tokens** của repository/project/workspace có token.
2. Chọn **Rotate** để tạo bí mật mới theo quy trình mà Bitbucket hỗ trợ, hoặc tạo token thay thế.
3. Cập nhật secret store của ứng dụng và xác minh CI/CD hoặc API call đang dùng token mới.
4. Kiểm tra token cũ đã hết hiệu lực hoặc revoke nếu không còn cần thiết.

Với tính năng **Rotate**, Atlassian mô tả thời gian chồng lấn ngắn: token cũ đã hết hạn vẫn không còn hiệu lực; token còn hạn có thể được giữ tối đa khoảng **30 phút** để cập nhật cấu hình trước khi ngừng hoạt động. Không coi khoảng này là bảo đảm cho mọi job dài hoặc dùng nó để trì hoãn khi token bị lộ. **Revoke** sẽ khiến những ứng dụng còn dùng token cũ lỗi ngay.

Khi một nhân viên rời nhóm, quản trị viên phải kiểm tra cả API token cá nhân gắn với người đó và các resource token mà người đó từng tạo/quản lý. Việc chuyển ownership vận hành cho người khác phải có kiểm kê, không để token “mồ côi”.

### 9.3. Phản ứng khi token bị lộ

1. Đánh giá loại token và phạm vi ảnh hưởng: token cá nhân có thể truy cập những gì? Resource token nằm tại repository/project/workspace nào?
2. **Revoke token bị lộ** tại đúng nơi quản lý. Nếu là token đang chạy trong hệ thống quan trọng, cấp secret thay thế theo quy trình khẩn cấp.
3. Kiểm tra log API, Git, CI/CD, artifact và các thao tác bất thường nếu tổ chức có dữ liệu audit tương ứng.
4. Xóa token khỏi code/config/log có thể kiểm soát, thu hồi mọi bản copy không an toàn. Nếu đã commit, chỉ xóa ở commit mới **không xóa khỏi lịch sử Git**.
5. Chạy lại tác vụ với token mới và giảm scope/rủi ro theo kết quả điều tra.

Không gửi token thật cho người hỗ trợ để “kiểm thử hộ”; chia sẻ tên token, tài nguyên, phạm vi, thời điểm và mã lỗi đã loại bỏ bí mật là đủ cho phần lớn việc chẩn đoán.

## 10. Xử lý lỗi và nhầm lẫn thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Git HTTPS báo `Invalid username or password` | Dùng mật khẩu Atlassian, app password cũ, nhập sai Bitbucket username hoặc token sai/hết hạn | Dùng token mới đúng loại; xác nhận username Git hoặc `x-token-auth`; làm sạch credential cache lỗi bằng công cụ quản lý đăng nhập của hệ điều hành |
| API trả `401 Unauthorized` | Không gửi token, token hết hạn/bị thu hồi hoặc header sai | Kiểm tra dạng Bearer/Basic, nơi cấp token và secret store, không in token ra log |
| API trả `403 Forbidden` | Thiếu quyền của user/token, thiếu scope hoặc không đáp ứng chính sách | So sánh permission với tài liệu endpoint, quyền thực tế và loại token |
| API trả `404 Not Found` | Sai workspace/repo slug hoặc API che thông tin tài nguyên không có quyền đọc | Xác minh đường dẫn và quyền đọc bằng account có quyền |
| Clone được nhưng push không được | Chỉ có Read; thiếu Write; branch restrictions/merge checks | Kiểm tra scope và branch policy, không tăng lên Admin tùy tiện |
| API token cá nhân đọc được repo A nhưng không đọc repo B | Chủ token không có quyền repo B hoặc token giới hạn workspace | Kiểm tra quyền chủ tài khoản và phạm vi tạo token |
| Repository token không đọc được repo khác | Token chỉ gắn với một repository | Dùng token khác hoặc loại token có phạm vi phù hợp nếu được phép |
| Không thấy project/workspace token | Workspace chưa có gói **Premium** hoặc tài khoản thiếu quyền admin phù hợp | Kiểm tra gói Bitbucket và quyền quản trị |
| Token có Write repository nhưng API PR báo 403 | Scope **Pull requests** riêng chưa được cấp | Đối chiếu danh sách quyền PR của loại token và endpoint |
| Job ngừng hoạt động sau rotate | Secret store chưa cập nhật hoặc token cũ đã hết hạn trong thời gian chuyển đổi | Cập nhật giá trị token, chạy lại job, xác minh kế hoạch rotate |
| Không thể tạo thêm resource token | Đã đạt giới hạn **25 token** cho thực thể tương ứng | Rà soát token không dùng nữa, revoke theo quy trình quản trị |
| Lỗi danh tính commit từ bot | Git `user.email` chưa đặt đúng hoặc nhầm tên token với bot email | Kiểm tra thông tin bot email trong trang access token và cấu hình Git local |

**Cần tách ba câu hỏi khi debug:** Token **còn hợp lệ không** (authentication)? Token/user **có đúng quyền không** (authorization)? Đích **có nằm trong phạm vi tài nguyên không** (resource boundary)? Sau đó mới kiểm tra branch restriction và yêu cầu của tác vụ.

## 11. Bài tập thực hành an toàn

### Bài 1 — Lựa chọn đúng loại token

Nhóm sở hữu ba repository: `orders-api` và `billing-sdk` cùng project `BACKEND`; `docs-site` thuộc project `DOCS`. Hãy chọn giải pháp xác thực theo từng yêu cầu:

| Yêu cầu | Đề xuất | Lý do |
| --- | --- | --- |
| An dùng CLI để kiểm tra repository An có Read | API token cá nhân chỉ đọc; hoặc SSH/GCM cho Git hằng ngày | Danh tính cá nhân, không cần token của nhóm |
| Jenkins clone riêng `orders-api` | Repository access token + Repository Read | Giới hạn một repository |
| Job đọc `orders-api` và `billing-sdk` | Project access token Read nếu có Premium; hoặc hai repository token riêng | Hai repo cùng project `BACKEND` |
| Bot báo cáo tất cả repo trong workspace | Workspace token Read nếu Premium, hoặc OAuth/phương án phù hợp | Cần phạm vi workspace, nên rà soát rủi ro |
| Bot tạo PR cho `docs-site` | Token có permission repository và PR phù hợp; giới hạn vào repo hoặc dịch vụ cụ thể | Quyền PR tách khỏi quyền chỉ đọc/ghi Git |

**Câu hỏi phân tích:** Nếu dùng API token cá nhân của An cho Jenkins, chuyện gì xảy ra khi An đổi quyền, rời tổ chức hoặc thu hồi token? Vì sao repository token do nhóm quản lý có thể đơn giản hơn trong trường hợp này?

### Bài 2 — Điền bộ scope tối thiểu

Ghi quyền cần thiết mà không tạo token thật:

| Tác vụ | API token cá nhân | Resource access token |
| --- | --- | --- |
| Clone repository | `read:repository:bitbucket` | `repository` |
| Clone và push code | `read:repository:bitbucket` + `write:repository:bitbucket` | `repository` + `repository:write` |
| Đọc nội dung PR bằng API | `read:pullrequest:bitbucket` (cộng scope endpoint cần) | `pullrequest` (cộng permission endpoint cần) |
| Tạo PR | `write:pullrequest:bitbucket` và scope liên quan | `pullrequest:write` và permission liên quan |

Giải thích vì sao **Repository Write** không tự bao gồm quyền PR API, và tại sao cần kiểm tra quyền trên chính repo/branch.

### Bài 3 — Mô phỏng xử lý sự cố

CI job nhận `403` khi truy vấn PR. Job dùng **repository access token** có `repository` và `repository:write`, nhưng chưa có permission PR.

1. Kiểm tra endpoint và xem nó yêu cầu `pullrequest` hay `pullrequest:write`.
2. Xác nhận job có thực sự cần thao tác với PR hay chỉ clone source.
3. Nếu cần, người quản trị tạo/điều chỉnh token theo quy trình được hỗ trợ với permission PR tối thiểu; cập nhật secret store và thử lại trên repo được phép.
4. Không thêm quyền `repository:admin` chỉ để “thử xem có hết lỗi không”.

### Checklist hoàn thành

- [ ] Tôi phân biệt được **user-based API token** và **repository/project/workspace access token**.
- [ ] Tôi biết project/workspace access token là tính năng Premium và giới hạn 25 token mỗi thực thể.
- [ ] Tôi biết **API token cá nhân** chỉ hoạt động trong quyền của người tạo và scope đã cấp.
- [ ] Tôi biết **resource token** chỉ hoạt động trong phạm vi tài nguyên đã gắn và permission được cấp.
- [ ] Tôi không nhầm `read:repository:bitbucket` với `repository`.
- [ ] Tôi biết cách dùng HTTPS cho Git với username đúng, hoặc Bearer header cho REST API, mà không hardcode secret.
- [ ] Tôi phân biệt scope repository, pull request, Pipelines, webhook và runner.
- [ ] Tôi biết nơi tạo/revoke token và cách rotate, lưu secret, kiểm tra ngày hết hạn.
- [ ] Tôi hiểu vì sao **read-only**, **ít quyền nhất** và **thu hồi token khi không dùng** giảm rủi ro.

## Tài liệu tham khảo chính thức

- [Atlassian Support — API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens): định nghĩa API token cá nhân, phạm vi và giới hạn.
- [Atlassian Support — Create an API token](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token): tạo API token với Bitbucket scopes.
- [Atlassian Support — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions): các scope `read:repository:bitbucket`, `write:repository:bitbucket`, pull requests, Pipelines và các dịch vụ khác.
- [Atlassian Support — Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/): sử dụng Git HTTPS và REST API với API token.
- [Atlassian Support — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/): phân biệt token repository/project/workspace, phạm vi và giới hạn số lượng.
- [Atlassian Support — Create an access token for a repository](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-access-token/): giao diện tạo, ngày hết hạn và quyền resource token.
- [Atlassian Support — Repository-level access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions): các scope `repository`, `repository:write`, `pullrequest` và `pullrequest:write`.
- [Atlassian Support — Using access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/using-access-tokens/): gửi Bearer header, username Git `x-token-auth` và bot email.
- [Atlassian Support — Access tokens for a project](https://support.atlassian.com/bitbucket-cloud/docs/project-access-tokens/) và [for a workspace](https://support.atlassian.com/bitbucket-cloud/docs/workspace-access-tokens/): phạm vi và điều kiện Premium.
- [Atlassian Support — Require access token expiry](https://support.atlassian.com/bitbucket-cloud/docs/require-access-token-expiry/), [Rotate an access token for a repository](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/) và [Revoke an API token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-api-token/).
- [Atlassian Support — Revoke an App password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/): lộ trình ngừng app password trong năm 2025–2026.

> **Ghi nhớ:** API token cá nhân được đánh giá dựa trên **quyền của người dùng ∩ scope của token**. Access token theo tài nguyên được đánh giá dựa trên **ranh giới tài nguyên ∩ permission của token**. Chọn loại token theo người chịu trách nhiệm, phạm vi công việc và khả năng quản trị vòng đời của secret.
