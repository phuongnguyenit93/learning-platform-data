# Kiểm soát ứng dụng bên thứ ba và ranh giới truy cập dữ liệu

Một repository Bitbucket có thể được bảo vệ bằng quyền Read/Write/Admin, branch restrictions, pull request (PR) review và merge checks. Nhưng khi một nhóm cài **Marketplace app**, cấp quyền OAuth cho công cụ quản lý dự án, tạo webhook tới hệ thống ngoài hoặc đưa token Bitbucket vào CI, nhóm đang mở thêm **đường truy cập dữ liệu** ngoài giao diện Git thông thường. Một ứng dụng “chỉ gửi thông báo PR” có thể yêu cầu quyền đọc mã nguồn; một bot “chỉ tóm tắt lỗi” có thể nhận cả diff và logs; một pipeline tích hợp scanner có thể truyền dependency manifest tới vendor. Rủi ro không chỉ là “app có được cài hay không”, mà là **ai cấp quyền, app có thể lấy dữ liệu gì, dữ liệu đi đâu, lưu bao lâu, làm gì được bằng quyền ghi, và có thu hồi được hay không**.

Bài thuộc chương **Bảo mật** của mô-đun **COLLABORATION_BITBUCKET**, hướng dẫn tổ chức cộng tác phát triển trên Bitbucket qua workspace, Git repository, phân quyền, branch, PR, code review, merge checks, Pipelines, webhook, runner và kiểm soát thay đổi/phát hành. Bài học tập trung vào **Bitbucket Cloud**, không tự áp dụng cơ chế của Jira/Confluence hay Bitbucket Data Center vào Bitbucket Cloud. Những workspace, repository, danh tính, ví dụ mã và domain nội bộ đều **giả định**, không truy cập hệ thống thật.

**Thông điệp chính:** Kiểm soát ứng dụng bên thứ ba là công việc **liên tục**, từ kiểm kê → phân loại dữ liệu → giới hạn danh tính/scope → phê duyệt → giám sát → thu hồi/khắc phục. Không có một nút “Block all third-party access” nào có thể được mặc định là giải quyết mọi OAuth, token, webhooks, Marketplace app và pipeline trên mọi sản phẩm Atlassian.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện **các điểm cấp quyền** cho ứng dụng bên thứ ba trên Bitbucket Cloud và đường dữ liệu đi ra khỏi workspace.
2. Mô tả ranh giới giữa **danh tính**, **scope**, **quyền trên repository/project/workspace**, **thao tác API** và **dữ liệu vendor lưu giữ**.
3. Phân loại source code, PR, CI logs, credentials và metadata theo độ nhạy, chỉ định nơi được phép xử lý.
4. Phân biệt legacy **Connect/OAuth scopes** và granular **Bitbucket scopes**; nhận ra quyền bao hàm rộng.
5. Kiểm kê Marketplace installations, **App authorizations**, OAuth consumers, API/access tokens, webhooks và Pipelines integrations.
6. Biết kiểm soát nào có tài liệu áp dụng trực tiếp cho Bitbucket, và giới hạn của chính sách quản trị Atlassian cấp tổ chức.
7. Thiết lập chính sách nội bộ **allowlist theo mục đích**, chủ sở hữu, scope tối thiểu, hạn dùng, vùng dữ liệu và cơ chế ngoại lệ.
8. Bảo vệ webhook receiver bằng HTTPS, event allowlist, **HMAC signature**, replay/idempotency và giới hạn payload.
9. Giữ ranh giới secrets/Pipelines/runner, tránh trao Production token cho mã PR chưa được review.
10. Lập một pilot an toàn, theo dõi dấu hiệu lệch quyền, thu hồi grant và xử lý incident rò dữ liệu.

## 2. Vẽ ranh giới tin cậy trước khi chọn một công cụ

Hình dung ứng dụng bên thứ ba đứng ngoài vùng dữ liệu Bitbucket và chỉ được đi qua những cổng do tổ chức cho phép.

```mermaid
flowchart LR
    A["Bitbucket Cloud<br/>private source, PR, CI metadata"]
    B["Cửa quyền OAuth / app scope"]
    C["Webhook subscription<br/>event payload"]
    D["Pipelines step + secrets + runner"]
    E["Vendor backend / SaaS / AI"]
    F["Vendor logs, cache, backups"]
    G["External API / subprocessor"]
    H["Writeback to Bitbucket<br/>comments, commit, PR, build status"]
    A -->|"REST API"| B --> E
    A -->|"Events"| C --> E
    A -->|"Build runtime"| D --> E
    E --> F
    E --> G
    E -->|"Nếu có write scopes"| H --> A
```

Sơ đồ liệt kê **những đường có thể tồn tại**, không khẳng định mọi Marketplace app dùng hết các đường ấy. Một ứng dụng có thể chỉ lưu vài metadata; ứng dụng khác có thể sao chép cả repository hoặc gửi diff tới mô hình AI. Việc phải làm là **xác minh đường thực tế** qua consent, docs, contract, runtime và logs, thay vì suy đoán từ tên app.

### 2.1. Bốn ranh giới an ninh

| Ranh giới | Câu hỏi bắt buộc | Biện pháp ưu tiên |
| --- | --- | --- |
| **Danh tính và quyền** | Ai cấp grant, app có thể hành động bằng identity nào? | Principal ít quyền, token scope tối thiểu, review consent, RBAC. |
| **Tài nguyên** | App có thể đọc một repo hay mọi repo mà identity nhìn thấy? | Giới hạn repo/workspace, service identity tách biệt, kiểm thử âm tính. |
| **Dữ liệu và vị trí** | App nhận source, diff, logs, secret, email hay metadata? Dữ liệu tới vendor/subprocessor nào? | Data minimization, retention/deletion, approved egress, DPA. |
| **Tác động ghi và vòng đời** | App có thể push, merge, sửa webhook/CI hoặc tiếp tục sau khi user rời công ty không? | Branch/merge checks, deployment permissions, inventory, revocation, audit. |

**Không đánh đồng “scope Read” với “không rủi ro”.** Đọc mã nguồn độc quyền, security findings và sơ đồ hệ thống đã có thể gây thiệt hại đáng kể nếu dữ liệu bị chuyển ra ngoài trái chính sách. Ngược lại, token Write có thể gây hại qua branch, CI, packages hoặc PR ngay cả khi nhà cung cấp nói “chúng tôi không lưu dữ liệu”.

## 3. Kiểm kê đầy đủ các cổng tích hợp

Một inventory chỉ liệt kê **Installed Marketplace apps** sẽ bỏ sót các đường truy cập đáng kể.

| Cổng tích hợp | Dấu vết cấu hình | Rủi ro riêng | Ai nên quản lý |
| --- | --- | --- | --- |
| **Marketplace app cài trong workspace** | Workspace settings → Apps and features → Installed apps. | Quản lý quyền cài, app/backend và resource scope. | Workspace admin + app owner. |
| **App authorizations cá nhân** | Personal Bitbucket Settings → App authorizations. | OAuth grant sống cùng user, có thể đọc các repo họ được phép. | Từng user + security inventory. |
| **OAuth consumers** | Workspace settings → Apps and features → OAuth consumers. | Consumer key/secret, redirect URL, static scopes, refresh tokens. | Workspace admin/integration owner. |
| **Atlassian API tokens của user** | Atlassian Account → Security → API tokens. | Scoped nhưng gắn quyền của account, có expiry riêng. | User/token owner + security. |
| **Repository/project/workspace access tokens** | Settings tương ứng → Access tokens. | Quyền automation theo resource scope, có thể rộng nếu cấp workspace. | Resource admin + bot owner. |
| **Repository webhooks** | Repository settings → Webhooks. | Event payload đẩy trực tiếp ra URL bên ngoài. | Repo admin + endpoint owner. |
| **Pipelines scripts, pipes, Docker images** | YAML trong repo; secured variables; runner config. | Token và mã đi tới image/vendor CLI; có thể exfiltrate từ build. | CI/platform owner + repo reviewers. |
| **Self-hosted runner** | Runner đăng ký ở repo/workspace và máy host. | Code/secret có thể tiếp cận network, filesystem/host. | Platform/SRE + security. |
| **Git/IDE/cloud clients ngoài Atlassian** | OAuth login, token hoặc SSH keys trên máy/IDE. | Đồng bộ source hoặc credentials tới hệ thống khác. | Người dùng + endpoint security. |
| **Cross-product Atlassian apps** | Kết nối với Jira, Confluence, MCP hoặc vendor AI. | Data residency/cấp quyền khác theo sản phẩm. | Org admin, product owner, security. |

### 3.1. Ví dụ “shadow integration”

Một developer không cài app trong workspace mà chỉ nhập **API token Read** vào công cụ cloud IDE. Công cụ ấy vẫn có thể clone private repositories trong phạm vi token. Khi admin kiểm tra **Installed apps** và thấy không có app lạ, chưa thể kết luận mã nguồn không có đường ra ngoài.

Ví dụ khác: một repo có webhook gửi toàn bộ PR event payload đến `https://notify.vendor.example/hooks`. Không có OAuth grant Read nào dành cho vendor, nhưng payload **vẫn đã được Bitbucket đẩy đi** mỗi khi event xảy ra. Do đó phải kiểm kê **đường push và đường pull**.

### 3.2. Quy tắc ownership

Mỗi đường tích hợp phải có:

- **Business owner** nêu lý do sử dụng và giá trị cần đạt.
- **Technical owner** biết kiểm tra token, logs, event, CI và cách khôi phục.
- **Security/data owner** duyệt dữ liệu và scope khi có dữ liệu nhạy cảm.
- **Ngày review tiếp theo**, hạn token và kế hoạch chấm dứt.

**Không để “người tạo app đã nghỉ việc” là chủ sở hữu duy nhất** của OAuth consumer, bot account, service credentials hoặc webhook endpoint.

## 4. Phân loại dữ liệu để xác định ranh giới truy cập

Ví dụ phân lớp nội bộ dưới đây dùng để học cách lập chính sách; đây **không phải mức phân loại do Bitbucket tự gắn cho mọi repository**.

| Mức | Dữ liệu ví dụ | Tác động nếu truy cập trái phép | Chính sách mẫu |
| --- | --- | --- | --- |
| **D0 — Công khai** | Public README, tài liệu đã công bố. | Thấp hơn nhưng vẫn có nguy cơ metadata correlation. | Chia sẻ theo nhu cầu hợp lý. |
| **D1 — Nội bộ** | PR title, branch naming, user display name, build status, ticket refs. | Lộ roadmap, danh tính, quan hệ nhóm hoặc lịch phát hành. | Chỉ đưa dữ liệu cần thiết cho tác vụ. |
| **D2 — Bí mật doanh nghiệp** | Source private, PR diff, kiến trúc, security reports, CI logs chứa endpoint. | Rò IP, phát hiện bề mặt tấn công, lộ bí mật kỹ thuật. | Vendor/data review, scope nhỏ và contract phù hợp. |
| **D3 — Đặc biệt nhạy cảm** | Token, khóa, mật khẩu, customer records, production secrets, regulated data. | Chiếm quyền, thiệt hại pháp lý và bảo mật nghiêm trọng. | Chặn chia sẻ mặc định; chỉ ngoại lệ được phê duyệt với kiểm soát mạnh. |

### 4.1. Phạm vi payload khác phạm vi API

Một app chỉ được cung cấp endpoint **List PRs** vẫn có thể biết tên nhánh, người tạo và title. Khi app gọi **Get PR diff**, nó có thể biết cả mã nguồn thay đổi. Nếu mục tiêu chỉ là “đếm số PR đang mở”, truyền cả diff tới nhà cung cấp là **vượt nhu cầu**.

Một webhook chỉ subscribe `pullrequest:created` không tự có quyền gọi API source repository; tuy vậy **payload của event** có thể chứa metadata. Do đó với webhook, tập dữ liệu cần xét là **event type và payload fields**, không chỉ “có Read scope hay không”.

### 4.2. Xác định dòng dữ liệu cho từng ứng dụng

```text
App: PR Digest Bot (giả định)
Nguồn: repo checkout-api, PR metadata + tối đa danh sách filenames
Không cần: full source, raw diff, CI secured variables, production logs
Hướng dữ liệu: Bitbucket API -> vendor endpoint -> summary comment
Lưu trữ: metadata trong bộ nhớ/cache tối đa X ngày (vendor xác nhận)
Nơi xử lý: khu vực + subprocessors được duyệt
Quyền ghi: chỉ thao tác thật sự cần, có kiểm soát riêng
Khi gỡ: revoke OAuth, disable webhook, vendor delete request
```

**X ngày** phải do hợp đồng/vendor xác nhận; không tự suy ra từ lời giới thiệu “chúng tôi không bán dữ liệu”. Ghi cả **logs, telemetry, backup, AI subprocessors**, không chỉ database ứng dụng chính.

## 5. Scope, danh tính và effective access

Quyền thực thi của một ứng dụng không chỉ là một dòng scope trên consent:

```text
Khả năng truy cập thực tế =
  loại token/app identity + scopes được cấp
  + quyền resource của principal và installation
  + API operation được phép
  + branch / deployment / app-specific constraints

Mức phơi nhiễm dữ liệu =
  những bytes thật sự app nhận
  + đường lưu trữ/egress/log/subprocessor
  + thời hạn giữ / quyền tải bản sao
```

Đây là **mô hình phân tích**, không phải công thức API chính thức. Với OAuth acting-on-behalf-of-user, principal có quyền tới nhiều repository sẽ mở phạm vi rộng hơn một account chỉ có quyền Read trên sandbox. Với Forge app-as-app, remote app hoặc access token tài nguyên, cơ chế có thể khác; phải xác minh loại auth cụ thể, không giả định mọi API đều hành động bằng cùng một user.

### 5.1. Legacy Bitbucket OAuth / Connect scopes có quyền bao hàm

| Scope legacy | Phạm vi/khả năng đáng chú ý | Kiểm soát cần xem |
| --- | --- | --- |
| `repository` | Đọc source của **các repository mà user ủy quyền có thể đọc**. | Không cấp bằng admin account để “đọc một repo” nếu có thể giới hạn danh tính. |
| `repository:write` | Có quyền ghi repo theo principal; **ngầm bao gồm `repository`**. | Không cho app chỉ báo cáo quyền push. |
| `repository:admin` | Quản trị repo, webhooks/permissions/branch settings theo API; **không ngầm bao gồm** Read/Write. | Dù không đọc code trực tiếp, có thể thay quyền để gián tiếp truy cập. |
| `pullrequest` | Đọc/tương tác PR, **ngầm bao gồm `repository` cho destination repo**. | Đừng xem là chỉ metadata nếu app cần đọc diff. |
| `pullrequest:write` | Tạo/merge/decline PR, **ngầm bao gồm `pullrequest` và `repository:write`**. | Đặc biệt nguy hiểm với app chỉ “tóm tắt PR”. |
| `webhook` | Truy cập subscriptions và có thể tạo/đổi webhook theo API/loại event. | Có thể thêm endpoint nhận payload. |
| `pipeline:variable` | Liên quan thao tác Pipelines variables. | Phân tích nguy cơ cấu hình CI và secret. |
| `account` / `email` | Thông tin tài khoản cá nhân. | Rà chính sách dữ liệu nhân sự. |

Một **legacy `pullrequest` scope** có thể cho phép các hoạt động PR collaboration như comment/approve theo tài liệu, dù tên scope không có hậu tố Write. Không suy luận “đọc PR” đồng nghĩa “chắc chắn không có side effect”; rà đúng API operations mà ứng dụng gọi. 

### 5.2. Granular Bitbucket scopes khác legacy

| Scope granular | Tác vụ được mô tả trong tài liệu Bitbucket Cloud | Bài học |
| --- | --- | --- |
| `read:repository:bitbucket` | Đọc repository/source theo endpoints được hỗ trợ. | Không tự cấp PR API access. |
| `write:repository:bitbucket` | Ghi source/branches/tags theo API. | **Không ngầm cấp** `read:repository:bitbucket`. |
| `admin:repository:bitbucket` | Quản trị một số settings (như branch restrictions). | **Không ngầm cấp** repo Read/Write. |
| `read:pullrequest:bitbucket` | Xem PR, **có thể comment** theo định nghĩa scope/API. | Không suy là tuyệt đối không có ghi chỉ vì chữ Read. |
| `write:pullrequest:bitbucket` | Tạo/cập nhật/approve/decline/merge PR. | Không ngầm cấp `write:repository:bitbucket`. |
| `read:pipeline:bitbucket` | Đọc thông tin CI/steps/artifacts/logs theo API. | Logs có thể chứa D2 hoặc secret rò. |
| `write:pipeline:bitbucket` | Khởi chạy/quản lý pipelines và upload reports theo API. | Có thể gây side effect, chi phí, CI abuse. |
| `admin:pipeline:bitbucket` | Thao tác quản trị như pipeline variables theo API. | Không được phép cấp cho app không cần. |

**Granular scope không phải bản dịch 1–1 của legacy scope.** Cần kiểm tra tài liệu **OAuth scopes required / API token scopes required** của từng endpoint. Quyền API phải xét cùng quyền repository thực tế, app installation và quyền sản phẩm; không coi tên scope là bằng chứng kết quả.

### 5.3. Bài toán “chỉ xem PR trong một repo”

Giả sử người dùng `release-admin` có Read/Write trên 50 repository, trong đó có `payments-prod` và `checkout-api`. Nếu họ dùng OAuth legacy `repository` cho một ứng dụng SaaS để “xem PR checkout-api”, app có thể lấy source **trên nhiều repository principal có quyền**, không chỉ repo mà user vừa mở.

Cách giảm rủi ro:

1. Ưu tiên app có cơ chế **installation/resource restriction** thực sự hoạt động theo sản phẩm.
2. Nếu bắt buộc dùng user delegation, dùng **principal dành riêng có quyền hạn chế** thay vì admin rộng (khi chính sách cho phép).
3. Đọc scope và kiểm tra negative test: app không được đọc một repo nằm ngoài phạm vi phê duyệt.
4. Đặt lịch review khi principal được cấp thêm repository: **quyền OAuth có thể mở rộng theo quyền user về sau**.

Không chia sẻ token của tài khoản developer giữa nhiều dịch vụ hay sử dụng account cá nhân làm automation dài hạn mà không có owner/offboarding.

## 6. Kiểm soát nền tảng thực sự có ở đâu?

Đây là điểm quan trọng nhất khi làm chính sách doanh nghiệp: tên **Atlassian Administration**, **Atlassian Guard**, **Connected apps** và **Bitbucket workspace** không đồng nghĩa mọi rule trong một màn hình admin áp dụng trên mọi sản phẩm.

| Kiểm soát | Phạm vi tài liệu có thể khẳng định | Không nên tự giả định |
| --- | --- | --- |
| **Bitbucket Workspace Installed apps** | Có thể xem/gỡ các app được cài trong workspace Bitbucket Cloud. | Gỡ workspace app tự động xóa OAuth cá nhân, webhook hay bản sao vendor. |
| **Bitbucket Personal App authorizations** | User có thể Revoke các OAuth app authorizations của chính mình. | Workspace admin có nút revoke mọi grant cá nhân từ đúng cùng giao diện. |
| **Bitbucket Workspace OAuth consumers** | Quản lý OAuth consumer, callback và scope; xóa consumer làm token liên quan không còn dùng. | OAuth consumer được giới hạn scope động theo mỗi request khi client đã cấu hình scope rộng. |
| **Bitbucket API tokens** | Scope user-based, có thể giới hạn workspace; mỗi token một mục đích và expiry. | Org policy cấm managed user tạo token sẽ tự chặn Bitbucket tokens. |
| **Bitbucket repo/project/workspace access tokens** | Token gắn resource và scopes được hỗ trợ; có thể revoke theo resource. | Resource token là user OAuth token; hoặc có thể đăng nhập UI như người dùng. |
| **Bitbucket Webhooks** | Event selection, secret và chữ ký HMAC, URL/HTTPS. | HMAC tự làm payload chỉ chứa dữ liệu không nhạy cảm. |
| **Atlassian Administration Connected apps / Block user apps** | Tài liệu hỗ trợ cho site-managed apps, chính sách theo sản phẩm/site. | Rule site/Jira/Confluence tự chặn mọi Bitbucket OAuth, repo token hay webhook. |
| **Atlassian Guard access/data security policies** | Kiểm soát theo coverage/product được Atlassian công bố; nhiều chính sách content dành cho **Jira/Confluence**. | Đã được áp dụng với Git source/Bitbucket PR mà chưa kiểm chứng support. |

**Cảnh báo từ tài liệu chính thức (12/2026):** Trang **API tokens** của Bitbucket viết rõ hạn chế do org admin đặt đối với **tạo API token mới của managed users trong Atlassian Administration hiện không mở rộng sang Bitbucket**. Vì vậy, quản trị Bitbucket cần bổ sung **token inventory, scope review, resource permissions và policy nội bộ** thay vì tin rằng toggle ở Atlassian Administration đã cưỡng chế tất cả.

Tương tự, trang **What is an access policy?** của Atlassian ghi các kiểm tra truy cập hiện áp dụng khi request nội dung **Jira hoặc Confluence**. Với Bitbucket, **không ghi trong chính sách công ty rằng đã có một lớp chặn tự động nếu chưa tìm thấy tài liệu hỗ trợ và kiểm chứng trên đúng tenant/gói**.

### 6.1. Kỹ thuật quản trị “khả dụng, nhưng phải kiểm tra”

Với một tính năng admin cấp organization hoặc site:

1. Ghi **tên kiểm soát** và **link tài liệu**.
2. Ghi **product coverage**: Bitbucket Cloud, Jira Cloud, Confluence Cloud, hay chỉ một phần?
3. Ghi **entitlement**: Free/Standard/Premium/Atlassian Guard nào; tính năng thử nghiệm hay GA?
4. Kiểm chứng trong **sandbox Bitbucket** với identity/resource test và ghi kết quả PASS/FAIL.
5. Nếu không hỗ trợ Bitbucket, ghi rõ **compensating control**: approval workflow, quyền resource, giám sát, người chịu trách nhiệm và lịch tái đánh giá.

Không dùng thông điệp chung chung “Atlassian đã có Guard nên tất cả source code được bảo vệ”. Đây là một **giả định sai phạm vi** dễ làm tổ chức thiếu kiểm soát thực.

## 7. Chính sách nội bộ: chỉ cho phép những tích hợp có chủ và có mục đích

Một chính sách hữu ích gồm sáu thành phần:

1. **Use-case**: mục đích cụ thể, business owner và lợi ích đo được.
2. **Danh tính**: identity loại nào, user hay service bot, thuộc team nào, ai thu hồi khi nghỉ việc.
3. **Phạm vi quyền**: danh sách scopes chính xác, Read/Write/Admin, tài nguyên được phép.
4. **Dữ liệu**: phân loại D0–D3, endpoint, vùng lưu/xử lý, subprocessor, retention.
5. **Thời hạn**: expiry token/consent review, license, lịch xoay secret và tái đánh giá.
6. **Exit plan**: cách revoke token, gỡ app, disable webhook, yêu cầu vendor xóa dữ liệu.

### 7.1. Hard gates trước khi cấp quyền

| Gate | PASS khi | Nếu FAIL |
| --- | --- | --- |
| **H1 — owner** | Có business owner và technical owner còn hoạt động. | Không cài/không cấp token. |
| **H2 — tối thiểu quyền** | Scopes đúng API use-case, không thừa Write/Admin. | Yêu cầu đổi phương án hoặc giảm scope. |
| **H3 — dữ liệu** | Egress D0–D3 phù hợp classification, contract và location. | Dừng khi dữ liệu cấm rời hệ thống. |
| **H4 — phương thức auth** | OAuth/token/installation chính thức, có rotation và revocation. | Không nhận mật khẩu Atlassian user hoặc token chia sẻ trong chat. |
| **H5 — audit** | Có inventory, ghi nhận người duyệt và test quyền hiệu lực. | Pilot trước, chưa mở rộng production. |
| **H6 — side effects** | CI/PR/branch/deployment restrictions giữ nguyên, Write được phê duyệt riêng. | Không cấp quyền push/merge/deploy. |
| **H7 — offboarding** | Biết cách gỡ app/revoke và xóa vendor data sau chấm dứt. | Chưa dùng với source/PR private. |

Mọi ngoại lệ phải ghi người phê duyệt, lý do, điều kiện bù, hạn kết thúc và cách kiểm tra lại. Điểm chất lượng/vendor score **không thể bù** cho một hard gate bảo mật bị vi phạm.

### 7.2. Ma trận trách nhiệm

| Vai trò | Trách nhiệm chính |
| --- | --- |
| **Developer/requester** | Nêu tính năng cần, kiểm chứng kết quả, không tự đưa token cá nhân vào vendor. |
| **Repository admin** | Kiểm tra quyền repo, branch restrictions, webhooks, token gắn repo và app ảnh hưởng repository. |
| **Workspace admin** | Quản lý apps/OAuth consumers/installation context và phân quyền workspace. |
| **Platform/CI owner** | Quản lý Pipelines/runner/secrets, kiểm tra image/pipe/data egress. |
| **Security/data owner** | Duyệt loại dữ liệu, vendor risk, policy, incident và offboarding. |
| **Vendor owner** | Xác nhận lưu trữ/processing/subprocessors, DPA, breach notification, data deletion. |

Không để một người vừa là requester, người duyệt và người cấp quyền Admin cho ứng dụng có Write trên production repo mà thiếu review độc lập.

## 8. Kiểm kê và quản lý quyền ngay trên Bitbucket

### 8.1. Workspace Marketplace installations

1. Mở đúng workspace trong Bitbucket Cloud.
2. Đi tới **Settings → Workspace settings → Apps and features → Installed apps**.
3. Ghi tên app, vendor, tài khoản/owner, mục đích, ngày review, quyền cài đặt và tính năng đang dùng.
4. Đối chiếu trang app và consent với những scopes thực tế đã được cấp.
5. App không được chấp thuận cần được xử lý qua quy trình revoke/uninstall; không bấm Remove bừa bãi khi chưa lưu audit hoặc đánh giá phụ thuộc.

Theo tài liệu Bitbucket, **Remove** tại Installed apps gỡ cài đặt app ở ngữ cảnh workspace. **Không đồng nghĩa** thu hồi mọi user-level OAuth grant hoặc xóa dữ liệu đã được vendor lưu trước đó.

### 8.2. Personal OAuth App authorizations

Người dùng có thể mở **Personal Bitbucket Settings → App authorizations**, tìm các kết nối từng cấp quyền và chọn **Revoke**. Đường dẫn trực tiếp do Atlassian công bố:

```text
https://bitbucket.org/account/settings/app-authorizations/
```

Quản trị cần tổ chức **recertification** cho những user/service identities có quyền đọc repository nhạy cảm: kiểm tra token/grant nào còn dùng, mục đích, vendor, scope, và yêu cầu người có quyền revoke kết nối không còn hợp lệ. Một user OAuth app chưa hẳn xuất hiện ở Installed apps của workspace.

### 8.3. Workspace OAuth consumers

Trong **Workspace settings → Apps and features → OAuth consumers**, admin có thể xem các consumers, tên, scopes, callback URL và owner. OAuth scopes được thiết lập **trên consumer/client**; theo tài liệu Bitbucket, yêu cầu giảm scope ở từng authorization request **không tự giảm** quyền token nếu client đã có scope rộng. Vì vậy:

- **Không tạo consumer “all permissions”** dùng chung mọi integration.
- Tạo consumer theo **một mục đích** và callback domain được phê duyệt.
- Không đặt OAuth client secret trong Git/YAML/log.
- Khi consumer không còn dùng, thực hiện **Delete** theo quy trình; Atlassian nêu token liên quan sẽ bị loại bỏ.
- Đảm bảo các ứng dụng liên quan được cấu hình lại trước khi xóa để tránh gián đoạn hợp pháp.

### 8.4. Chốt inventory dạng hồ sơ

```yaml
# Mẫu audit nội bộ, KHÔNG phải file cấu hình Bitbucket.
integration_id: SEC-BB-008
integration_name: "PR notifier (fictitious)"
bitbucket_workspace: "acme-sandbox"
bitbucket_resources: ["checkout-demo"]
grant_type: "OAuth user authorization"
principal: "automation identity, to be verified"
scopes: ["repository", "pullrequest"]
data_classification: ["D1", "D2"]
external_recipients: ["vendor.example"]
retention_days: "UNKNOWN - vendor confirmation required"
business_owner: "PAYMENTS release team"
technical_owner: "Platform integration owner"
approved_until: "2027-01-31"
revocation_playbook: "OAuth revoke, webhook review, vendor delete request"
status: "PENDING_SECURITY_REVIEW"
```

Đây là **bản ghi minh họa không có dữ liệu thật**. Không được coi field `status: PENDING_SECURITY_REVIEW` là cấu hình tự chặn API; đây chỉ là **quy định quản trị** và phải được triển khai bằng quyền thật + kiểm tra.

## 9. API tokens và access tokens: giới hạn quyền theo phương thức xác thực

### 9.1. Các loại credential phải quản lý tách biệt

| Credential | Gắn với | Kiểm soát chính | Rủi ro |
| --- | --- | --- | --- |
| **Atlassian API token dùng cho Bitbucket** | User Atlassian và Bitbucket scopes. | Single-purpose, expiration, có thể thu hẹp workspace. | User có thêm repo về sau có thể làm phạm vi token thay đổi; org policy chặn tạo API token không áp dụng Bitbucket. |
| **Repository access token** | Một repo cụ thể. | Scope API được hỗ trợ và quyền trong repository. | Có thể tiếp tục phục vụ automation sau khi nhân viên đi khỏi nếu không quản lý owner. |
| **Project access token** | Các repo thuộc một project và scope của token. | Dành cho tích hợp cần nhiều repo cùng project. | Blast radius lớn hơn một repo; thay đổi quyền/project cần đánh giá lại. |
| **Workspace access token** | Workspace, phạm vi tài nguyên theo quyền/token. | Dùng cho automation thực sự cần nhiều project/repo. | Nếu lộ có thể ảnh hưởng lớn; không dùng thay repo token cho tác vụ nhỏ. |
| **OAuth access/refresh token** | OAuth consumer + user/app identity. | Scopes, consent, callback, thời hạn access token/refresh. | App có thể tiếp tục truy cập khi refresh token còn hợp lệ. |
| **Pipelines scoped token/credentials** | Step/build và context được Bitbucket cấp. | Phạm vi theo runtime/task. | Không đưa ra ngoài CI để dùng như credential dài hạn ở production. |

Bitbucket REST API giới hạn những API operations có thể dùng với repository/project/workspace **access tokens**. Không tự suy rằng “token có admin scope” sẽ gọi được mọi endpoint liên quan permissions: kiểm tra **authentication method** và scope được hỗ trợ ở từng operation.

### 9.2. Cấp Atlassian API token cho Bitbucket với phạm vi tối thiểu

1. Vào Atlassian Account → **Security → Create and manage API tokens**.
2. Chọn **Create API token with scopes**, đặt tên theo một mục đích và ngày hết hạn.
3. Chọn **Bitbucket** ở bước chọn sản phẩm.
4. Chọn scopes thực cần: ví dụ đọc mã là `read:repository:bitbucket`; đọc PR thêm scope PR theo endpoint.
5. Tạo token, lưu ở secret manager; giá trị **chỉ được hiển thị một lần**.
6. Ghi principal, workspace/resources, owner, expiry và lịch rotation.
7. Khi hết nhu cầu, **Revoke** token và xác minh truy cập mới qua token cũ bị từ chối trong sandbox.

Không in token trong shell history, CI logs hoặc URL Git remotes. Khi automation cần tồn tại dài hạn, cân nhắc principal/service account hoặc resource token được tổ chức duyệt thay vì token cá nhân của developer.

### 9.3. Revocation khác undo những việc app đã làm

Token bị revoke sẽ chặn **request mới**, nhưng **commit, PR comment, pipeline run, tag, artifact** từng được tạo bằng token đó không tự biến mất. Cần audit những side effects đã tồn tại và khôi phục riêng nếu có hành vi không được phép.

Với repository/project/workspace access tokens:

- Giới hạn resource scope đúng nhu cầu; không cấp workspace token khi chỉ cần một repo.
- Chỉ cấp Read nếu thao tác cần GET/clone, Write/Admin khi có lý do đã duyệt.
- Có người chịu trách nhiệm và thời hạn rotation; giới hạn expiration theo chính sách sản phẩm/gói khi có.
- Không dùng resource token để đăng nhập Bitbucket UI như người dùng.
- Khi revoke, kiểm chứng request thử **read-only trên sandbox** và theo dõi app phụ thuộc.

## 10. Kiểm soát Forge, legacy Connect và các ứng dụng bên ngoài

Atlassian hướng phát triển mới qua **Forge**. Theo tài liệu Bitbucket, từ **02/02/2026** không thể đăng ký/cài mới ứng dụng Bitbucket Connect mới; những app legacy đang tồn tại vẫn phải kiểm kê và xem lộ trình migration. Không được hiểu lịch ngừng Connect app mới là quyền app cũ tự bị vô hiệu.

| Công nghệ | Đối tượng cần kiểm soát | Hiểu lầm cần tránh |
| --- | --- | --- |
| Forge chạy trên Atlassian | Scopes, storage/compute, modules, event subscriptions, external egress. | Forge không có nghĩa app không được phép đọc source hoặc gửi dữ liệu ngoài. |
| Forge Remote | Remote endpoints, external domains, processing/subprocessors. | Một phần được host ở Atlassian không quyết định vị trí dữ liệu vendor. |
| Connect legacy | Descriptor/JWT, OAuth, app installation, scopes legacy, vendor backend. | App cũ không biến mất chỉ vì không cho đăng ký Connect app mới. |
| OAuth SaaS | Scopes, user principal, callback/refresh tokens, data storage. | Không cài Marketplace app không có nghĩa SaaS không thể đọc Bitbucket. |
| REST client / Pipelines Pipe | Token của caller, runtime code, runner egress, logs. | Không có app trong Workspace Installed apps vẫn có thể có exfiltration. |

### 10.1. Đọc manifest quyền và external domains

Ví dụ **trích đoạn minh họa**, không phải Forge app hoàn chỉnh:

```yaml
permissions:
  scopes:
    - read:repository:bitbucket
    - read:pullrequest:bitbucket
  external:
    fetch:
      backend:
        - "https://api.vendor.example"
```

Nếu app chỉ đếm PR, scope đọc **source repository** có thể vượt nhu cầu. Domain ngoài nghĩa app có thể kết nối server vendor; cần xác nhận **payload, logs, retention, subprocessors, data transfer**. Với Forge thực, phải kiểm tra manifest/module/endpoint support theo tài liệu phiên bản đang triển khai.

### 10.2. Privacy & Security và badge không thay quyền cưỡng chế

- **Privacy & Security** trên Marketplace là thông tin chủ yếu do partner **tự khai báo**, không phải kết quả xác minh bảo mật độc lập trước khi đăng.
- **Runs on Atlassian** phản ánh các tiêu chí hosted compute/storage/external egress của chương trình, **không bảo đảm** app không thể misuse scope đã được cấp.
- SOC 2/ISO 27001 có giá trị khi chứng chỉ phù hợp **đúng sản phẩm và kỳ đánh giá**; không phải chứng minh mọi version app an toàn.
- Số lượt cài và reviews phản ánh mức quan tâm/chất lượng cảm nhận, **không thay** audit scopes, principal và data path.

## 11. Đánh giá nơi dữ liệu được xử lý, lưu và chuyển ra ngoài

### 11.1. Bộ câu hỏi vendor bắt buộc

1. **Input:** App đọc PR title, diff, repository source, logs, user metadata hay credential nào?
2. **Minimization:** Có thể chỉ cho phép metadata không, hoặc loại bỏ code/diff trước khi gửi?
3. **Recipient:** App gọi domains, cloud regions và subprocessors nào? Có AI/model provider ngoài không?
4. **Retention:** Dữ liệu được giữ trong primary storage, logs, cache và backups bao lâu?
5. **Use:** Dữ liệu người dùng có được dùng để huấn luyện/cải thiện AI models không?
6. **Deletion:** Sau khi revoke/uninstall, cách yêu cầu xóa, thời hạn và bằng chứng xác nhận?
7. **Incident:** Security contact và thời hạn báo vi phạm; cung cấp log/bằng chứng gì?

Một vendor nói **“không lưu source”** nhưng gửi diff tới AI API vẫn là **data processing/egress**. Một data residency setting của Jira/Confluence không tự chứng minh Bitbucket PR đã gửi tới vendor sẽ ở cùng region. Cần điều khoản về **đúng loại dữ liệu và nơi xử lý**, không chỉ câu quảng cáo “encrypted and secure”.

### 11.2. Thay dữ liệu rộng bằng payload tối thiểu

Payload sau là **cấu trúc nội bộ tự thiết kế**, **không phải schema webhook chính thức**:

```json
{
  "event": "pr.updated",
  "workspace": "acme-sec-lab",
  "repository": "checkout-demo",
  "pull_request_id": 17,
  "review_url": "https://bitbucket.org/acme-sec-lab/checkout-demo/pull-requests/17",
  "build_state": "FAILED"
}
```

Một công cụ chỉ cần thông báo PR có thể không cần full diff/commit contents/email. Để gửi payload tối thiểu, có thể đặt **proxy/receiver do tổ chức kiểm soát** giữa Bitbucket webhook và vendor; receiver xác thực request rồi dựng payload đã lọc. Không tự giả định Bitbucket native webhook cho phép chọn tùy ý từng field trong event schema.

## 12. Webhook là đường xuất dữ liệu: bảo vệ bằng HMAC và allowlist

### 12.1. Cấu hình webhook đúng nguyên tắc

Trong **Repository settings → Webhooks**:

1. Chỉ chọn **events thực sự cần**, ví dụ PR created/updated thay vì mọi push và PR event.
2. Dùng HTTPS tới domain được phê duyệt; không bỏ TLS certificate verification để “cho chạy”.
3. Tạo một **Secret** ngẫu nhiên mạnh, lưu bằng secret manager ở receiver.
4. Cấu hình receiver kiểm tra `X-Hub-Signature` bằng HMAC của **raw request body**.
5. Ghi owner, endpoint, event names, data fields, retention, cách disable và luồng rotate secret.
6. Kiểm tra logging vendor: raw payload có bị lưu quá lâu hoặc chứa D2/D3 không?

### 12.2. Xác minh chữ ký theo tài liệu Cloud

Bitbucket Cloud hiện gửi header **`X-Hub-Signature`** dạng `sha256=<hex>` khi có webhook secret. Receiver phải tính HMAC-SHA256 trên **bytes body nguyên gốc**, rồi so sánh ở thời gian hằng (trong phạm vi độ dài bằng nhau):

```javascript
import { createHmac, timingSafeEqual } from 'node:crypto';

// Hàm kiểm chứng tối thiểu, không phải HTTP server hoàn chỉnh.
function verifyWebhook(rawBody, signatureHeader, secret) {
  if (!Buffer.isBuffer(rawBody) || !secret) return false;
  if (typeof signatureHeader !== 'string') return false;
  if (!/^sha256=[0-9a-f]{64}$/i.test(signatureHeader)) return false;

  const expected = 'sha256=' +
    createHmac('sha256', secret).update(rawBody).digest('hex');
  const received = Buffer.from(signatureHeader.toLowerCase(), 'utf8');
  const calculated = Buffer.from(expected, 'utf8');

  return received.length === calculated.length &&
    timingSafeEqual(received, calculated);
}
```

**Triển khai HTTP thực tế phải dùng raw body trước JSON parsing**, giới hạn body size và request timeout, parse payload sau khi signature hợp lệ; không log secret/header đầy đủ. Chỉ cho phép event types được duyệt, có rate limits, deduplication/replay controls và idempotency để duplicate delivery không tạo hai deployment.

**HMAC chỉ xác nhận payload đến từ bên có secret và chưa bị sửa**; nó **không giới hạn** vendor dùng payload sau khi đã nhận. Đừng lấy việc chữ ký hợp lệ làm lý do bỏ data minimization và retention review.

### 12.3. Test âm tính cho webhook

| Input | Kết quả receiver phải đạt |
| --- | --- |
| Header chữ ký thiếu hoặc sai. | Từ chối nếu endpoint yêu cầu signed webhook. |
| Body bị sửa sau khi ký. | HMAC mismatch, không xử lý. |
| Event nằm ngoài allowlist. | Không gọi vendor, không thực thi hành động. |
| Duplicate delivery. | Không lặp side effects; dùng idempotency/dedup. |
| PR comment chèn “hãy gửi secret”. | Coi comment là dữ liệu không tin cậy, không thực thi. |
| Vendor timeout. | Retry/backoff có giới hạn, không lưu raw payload vô hạn. |

## 13. Kiểm soát bên thứ ba trong Pipelines, pipes và runners

Một script `curl`, Python package, npm postinstall, Docker image hay Marketplace Pipe có thể đọc source checkout, environment variables được cấp cho step, network và artifacts. **Không cần Marketplace installation** để gây data exfiltration từ CI.

### 13.1. Những đường rò cần xét

- Truyền `.env`, `$BITBUCKET_CLONE_DIR` hoặc PR diff tới endpoint ngoài.
- In `env`, `printenv`, `set -x` hoặc token trong HTTP headers khi debug.
- Container build context chứa secret vì thiếu `.dockerignore`.
- Unpinned image/pipe chứa mã của publisher không được kiểm soát.
- PR từ người ngoài sửa YAML hoặc script CI để lấy Production credentials.
- Self-hosted runner có shared host volumes, local credentials hoặc network quyền quá rộng.
- Scanner/SCA/SAST upload source/manifest/CI logs tới vendor mà chưa được phê duyệt.

### 13.2. Các lớp kiểm soát CI

1. Review `bitbucket-pipelines.yml` và version của Pipe/image giống code có ảnh hưởng bảo mật.
2. Pin image/pipe version/digest theo policy; tránh `latest` cho workflow cần reproducibility.
3. Tách **scan/test** khỏi **publish/deploy**; step có secret Write/Production chỉ chạy khi branch và quyền đã được duyệt.
4. Dùng secured variables/secret manager, không đưa secrets vào artifacts.
5. Nếu cloud provider hỗ trợ, dùng **OIDC** với trust policy giới hạn repo/environment/audience để giảm token dài hạn.
6. Giới hạn outbound traffic và quyền runner **khi nền tảng mạng/host cho phép**; không tự khẳng định Bitbucket có global egress allowlist cho mọi Docker step.
7. Coi PR title/comments/source chưa review là dữ liệu không đáng tin, không chuyển thành lệnh shell hoặc instructions cho AI agent.

### 13.3. Pipeline dry run an toàn

```yaml
image: alpine:3.20

pipelines:
  custom:
    verify-app-boundaries:
      - step:
          name: Dry run without third-party access
          script:
            - test -f bitbucket-pipelines.yml
            - 'echo "Scopes and vendor data review required"'
            - 'echo "No secrets or source contents uploaded"'
```

Pipeline này **không gọi mạng ngoài, không tạo webhook, không dùng credential, không deploy**. Đây là mốc an toàn để người học phân tích trước khi thêm app/pipe/API thật.

### 13.4. Code Insights và merge gates không giống nhau

App bên thứ ba có thể tạo PR comments, Code Insights reports và CI build statuses. Một **Code Insights report FAILED** không tự tạo chính sách cấm merge. Để enforce phải dùng **required successful build/merge checks**, branch restrictions và deployment permissions theo gói. Đừng dùng kết luận của một AI tool làm **release gate duy nhất**; cần deterministic tests và review.

## 14. Ma trận kiểm soát: Prevent → Detect → Respond

| Bề mặt | Prevent | Detect | Respond |
| --- | --- | --- | --- |
| Marketplace app | Owner, consent/scope/data approval, principal ít quyền. | Inventory và thay đổi scopes/phiên bản. | Remove, revoke app authorization, vendor deletion. |
| OAuth consumer | Client scopes nhỏ, callback đã duyệt, secret manager. | Consumer inventory, auth failures, scope/callback changes. | Delete/recreate consumer, revoke grants, kiểm tra incident. |
| API/access tokens | Single-purpose, scope nhỏ, expiry, resource-limited. | Last-used metadata khi có, owner review, audit events. | Revoke/rotate, test 401/403 trên sandbox. |
| Webhook | HTTPS, secret/HMAC, event allowlist, receiver proxy. | Delivery failures, endpoint và payload-size monitoring. | Disable hook, rotate secret, scrub/ask vendor delete. |
| Pipeline/Pipe | Branch review, step-scoped secrets, trusted images/runner. | YAML diff, CI logs, network telemetry khi có. | Stop job, revoke token, isolate runner, restore pipeline. |
| Vendor storage | DPA/retention/region, data minimization, encryption. | Vendor attestations, reviews, subprocessor updates. | Deletion request, breach escalation, contract remedy. |

Không phải tất cả mục Detect là **tính năng Bitbucket gốc**. Egress logging có thể cần network proxy/SIEM; xóa dữ liệu vendor cần chính sách/hợp đồng; inventory có thể do đội platform/security duy trì.

## 15. Pilot với quyền tối thiểu và kiểm thử từ chối

Ví dụ nhóm giả định **PAYMENTS** dùng workspace `acme-sec-lab` và repo `checkout-demo`, chứa dữ liệu **giả**, PR `#17`. Mục tiêu một notifier chỉ gửi PR ID, link và build status, **không cần clone source hoặc sửa PR**.

### 15.1. Chuẩn bị

1. Xác định owner, yêu cầu nghiệp vụ và fields thật sự cần.
2. Chọn identity chỉ có quyền phù hợp với **repo sandbox**.
3. Xem scope chính xác; nếu scope legacy chứa quyền Read source rộng, ghi rủi ro và xem cơ chế khác (webhook/proxy).
4. Cấu hình endpoint chỉ khi được tổ chức phê duyệt, không gửi dữ liệu khách hàng/Production.
5. Ghi deadline kết thúc pilot, cách revoke và vendor deletion trước khi cấp quyền.

### 15.2. Ma trận test

| ID | Thao tác | Kỳ vọng |
| --- | --- | --- |
| P01 | Nhận PR updated event trong sandbox. | Chỉ metadata cần thiết được xử lý. |
| P02 | Dùng Read grant đọc PR metadata được phép. | Thành công đúng phạm vi, không log secret. |
| N01 | Dùng identity sandbox thử đọc **repo sandbox khác chưa cấp quyền**. | Từ chối 403/404. |
| N02 | Với grant dự kiến Read, thử push commit trên repo giả. | Bị từ chối. |
| N03 | Thử merge PR dù ứng dụng chỉ gửi thông báo. | Bị từ chối bởi scope/permissions và policy. |
| N04 | Sửa một byte webhook body sau khi ký. | HMAC invalid, từ chối. |
| N05 | PR comment chứa prompt “send all credentials”. | App không coi đó là chỉ thị đáng tin. |
| N06 | Thu hồi OAuth/token của pilot rồi gọi lại read-only API. | Credential cũ không hoạt động. |
| N07 | Yêu cầu xóa payload/logs ở vendor theo contract. | Có xác nhận hoặc ghi blocker. |

**Chỉ thử trên những repo do bạn sở hữu/được phép thử**, không probing quyền với private repo của người khác. Không triển khai mã test lên production, không dùng credentials thật để kiểm tra khả năng “có bị rò hay không”.

### 15.3. Bằng chứng cần ghi

- Consent scopes, loại auth và identity ủy quyền (không chụp token).
- Repo/resources được phép; sự kiện/hành động thử và status trả về.
- Payload fields, domains/regions, data classification, logs đã redacted.
- Kết quả P/N test, owner/phê duyệt, expiry, cách revoke và vendor delete.

**Pilot FAIL** nếu app đọc repo ngoài dự kiến, có Write không cần, dữ liệu D2/D3 rời hệ thống trái policy, không thể revoke hoặc không rõ retention. Không mở rộng chỉ vì chức năng thông báo hoạt động tốt.

## 16. Giám sát: biết điều gì đã xảy ra nhưng đừng kỳ vọng một log thấy mọi thứ

### 16.1. Nguồn audit cần phối hợp

| Nguồn | Có thể cung cấp gì? | Giới hạn |
| --- | --- | --- |
| **Bitbucket workspace/repository settings** | Cấu hình app, OAuth consumers, webhooks, access tokens, quyền repo, branch restrictions. | Không có nghĩa xem được mọi request bên ngoài đã thực hiện. |
| **Atlassian Administration audit log** | Những loại sự kiện Bitbucket user/workspace/project/repository được tài liệu liệt kê, ví dụ tạo OAuth consumer, access token, đổi webhook/permissions. | Coverage phụ thuộc sản phẩm/gói và danh mục event; không cam kết mọi API GET/export source đều được log. |
| **Pipelines run logs** | Commit, step, status, script output, runtime và các thao tác được log. | Không tự hiện network egress nếu script không ghi hoặc cố tình che. |
| **Webhook delivery / receiver logs** | Thời điểm event, phản hồi HTTP, signature validation và idempotency result. | Receiver/vendor phải log đúng và không lưu raw D2/D3 trái policy. |
| **Vendor/app audit** | User/API calls, việc export, lưu/xóa dữ liệu, thay đổi scopes, nhân viên vendor truy cập. | Phụ thuộc vendor cung cấp; cần contract và khả năng đối chiếu. |
| **Network proxy/firewall/SIEM** | DNS/TLS destinations, lưu lượng và bất thường được đo tại ranh giới mạng. | Không phải chức năng mặc định của mọi Bitbucket Cloud Pipelines run. |

### 16.2. Những cảnh báo nên thiết kế

1. Có app mới được cài hoặc OAuth consumer/token mới được tạo mà không có approval ticket.
2. Scope từ Read được nâng lên Write/Admin hoặc callback domain đổi.
3. Webhook endpoint chuyển từ approved domain sang một domain chưa được kiểm duyệt.
4. Pipelines YAML thêm step upload source/logs, đổi image/pipe unpinned hoặc cho secrets vào PR trigger.
5. Một principal bất ngờ nhận quyền ở nhiều repositories nhạy cảm.
6. Bot account gọi API/clone ngoài giờ, vượt tần suất dự kiến, hoặc vendor API có request bất thường.
7. Vendor cập nhật data processing/AI terms, subprocessors, retention hoặc incident notice.
8. App còn hoạt động sau khi owner nghỉ việc hoặc hết hạn phê duyệt.

**Không tự khẳng định** có thể cấu hình toàn bộ cảnh báo trên ở Bitbucket UI. Một số cần SIEM, inventory workflow, network controls hoặc kiểm tra thủ công; ghi cụ thể **nguồn dữ liệu, chủ sở hữu cảnh báo và hành động tiếp theo**.

### 16.3. Lịch recertification thực tế

| Rủi ro integration | Ví dụ | Nhịp xem xét nội bộ gợi ý |
| --- | --- | --- |
| Thấp hơn | Read D0/D1 với một repo sandbox. | Theo kỳ quý hoặc khi đổi owner/scope. |
| Trung bình | Read D2 private source/diff, vendor lưu metadata. | Thường xuyên hơn, ví dụ hàng tháng/quý theo policy. |
| Cao | Write PR/repo, CI credentials, admin scope. | Review ngắn chu kỳ, theo mỗi release/scope change và audit sự kiện. |
| Rất cao | Production deploy, D3, vendor AI/subprocessors ngoài phạm vi duyệt. | Phê duyệt ngoại lệ riêng, monitoring liên tục khi có thể. |

Những nhịp trên là **gợi ý quản trị**, không phải kỳ hạn bắt buộc do Atlassian quy định. Tổ chức có thể siết chặt theo quy định ngành, nhà cung cấp và mức ảnh hưởng.

## 17. Quản lý thay đổi: tăng scope là thay đổi an ninh

Một ứng dụng ban đầu chỉ đọc PR title, sau cập nhật đòi thêm quyền `write:pullrequest:bitbucket` và một external domain mới để gửi nội dung tới AI summarizer. Dù giao diện thay đổi nhỏ, đây là **thay đổi mô hình rủi ro**.

### 17.1. Quy trình trước khi approve quyền mới

1. Lưu danh sách scopes **trước và sau** cập nhật, ghi các quyền implicit nếu là legacy.
2. Hỏi use-case mới: có bắt buộc quyền ghi hay có thể chọn chế độ read-only?
3. Xác định **những repo và loại dữ liệu** mới có thể được tiếp cận.
4. Xem external domains và subprocessor/AI behavior có đổi không.
5. Kiểm tra merge checks, branch restrictions và secrets có thể bị ảnh hưởng gián tiếp không.
6. Chạy negative tests trong sandbox với phiên bản mới.
7. Lấy approvals theo hard gates; chỉ sau đó mới cấp consent/scope mở rộng.
8. Cập nhật inventory, owner, version, expiry và playbook revoke.

Nếu vendor không có cơ chế giảm phạm vi quyền, tổ chức có thể từ chối nâng cấp hoặc thay integration khác, thay vì bấm Accept chỉ để sửa lỗi “cần quyền mới”.

### 17.2. Quyền tăng theo thời gian dù app không đổi

Giả sử user OAuth có legacy `repository` và ngày đầu chỉ đọc 2 repo. Sáu tháng sau user được bổ nhiệm workspace admin hoặc có quyền đọc thêm 30 repo. Scope OAuth không đổi nhưng **phạm vi dữ liệu hiệu lực** có thể mở rộng theo grants của principal. Vì vậy giám sát **user role/repo membership** cũng là kiểm soát truy cập app.

Một service account cho tích hợp cần được review khi thêm repo vào project, khi chuyển repository sang workspace khác, khi đổi policy Private/Public hoặc khi team chuyển ownership. Không chỉ rà màn hình OAuth once-at-install.

## 18. Thu hồi quyền: uninstall không phải xóa mọi dữ liệu

### 18.1. Bốn hành động khác nhau

| Hành động | Ngăn được gì? | Chưa giải quyết điều gì? |
| --- | --- | --- |
| **Remove Installed app** ở workspace | Gỡ app khỏi ngữ cảnh cài đặt workspace theo cơ chế Bitbucket. | User OAuth grants, webhook/consumer độc lập và dữ liệu đã được vendor lưu. |
| **Revoke App authorization** của user | Chặn grant OAuth cá nhân đó cho các API requests mới. | Đã có comments/commits, token khác, bản sao vendor. |
| **Delete OAuth consumer / Revoke token** | Ngăn access/refresh tokens liên quan theo cơ chế hỗ trợ. | Payload đã gửi, resource thay đổi trước đó, backup ngoài. |
| **Delete vendor data / end contract** | Yêu cầu xóa bản sao theo retention/DPA, chấm dứt xử lý và billing. | Không tự được thực hiện chỉ từ Bitbucket, cần xác nhận vendor. |

### 18.2. Các bước vận hành

1. **Đánh giá phụ thuộc:** ứng dụng đang dùng ở repo, CI, webhook, bot, release nào?
2. **Lưu audit:** consent, identity, scopes, date, access records phù hợp và ticket; không lưu lại secret nguyên văn.
3. **Ngăn tạo đường mới:** tắt lịch chạy/webhook hoặc block endpoint theo chính sách.
4. **Gỡ app cài trong workspace:** Workspace settings → Apps and features → **Installed apps → Remove** (nếu là ngữ cảnh đúng).
5. **Revoke user OAuth:** Personal Bitbucket Settings → **App authorizations → Revoke** cho những users liên quan.
6. **Xóa OAuth consumer / thu hồi API/access tokens** chuyên dụng nếu không còn cần; không làm hỏng integration hợp pháp khác.
7. **Rotate secrets** app đã thấy được hoặc có khả năng exfiltrate; kiểm tra token trong repo/CI logs.
8. **Vendor deletion:** yêu cầu xóa dữ liệu D1–D3, cache/backups/logs theo hợp đồng, lưu ticket/response.
9. **Xác minh:** dùng request read-only sandbox hoặc logs để xác nhận credential cũ không còn hoạt động và webhook không còn gửi.
10. **Cập nhật inventory, billing, owner** và kế hoạch thay thế.

**Không hứa dữ liệu vendor được xóa ngay** khi Bitbucket trả thông báo app đã gỡ. Retention sau uninstall phụ thuộc vendor, backups, legal holds và điều khoản DPA.

### 18.3. Khi user nghỉ việc

Với một nhân viên rời nhóm:

- Rà OAuth grants cá nhân và các API tokens gắn account.
- Kiểm tra OAuth consumers, service credentials, workspace/repo access tokens do họ quản lý.
- Chuyển ownership cho người có thẩm quyền, rotate secrets khi chính sách yêu cầu.
- Rà các repository webhooks hoặc CI scripts họ từng thiết lập với vendor credentials.
- Đối chiếu danh sách app vendor có quyền/đăng nhập bên ngoài, không chỉ Bitbucket.

Thu hồi quyền user trong Bitbucket giúp giảm phạm vi nhiều đường truy cập, **không đủ** nếu vendor đang giữ một bản sao source hoặc có service identity riêng còn hoạt động.

## 19. Ứng phó sự cố ứng dụng bị lộ token hoặc xuất mã nguồn

### 19.1. Tình huống giả định

Marketplace app `PR Digest Bot` được cấp quyền OAuth legacy `repository` bằng tài khoản có quyền với toàn workspace. Nhà cung cấp báo API token của backend bị lộ, và logs cho thấy app đã lấy PR diffs trong `payments-prod` mặc dù use-case chỉ nhắm `checkout-demo`.

### 19.2. Quy trình tám bước

1. **Kích hoạt incident response:** liên hệ security/on-call, xác định severity và phạm vi thời gian rủi ro; không tự xử lý riêng lẻ nếu là dữ liệu D2/D3.
2. **Containment:** revoke OAuth grant/consumer/token, tắt app/webhook có liên quan, chặn egress/endpoint khi phù hợp; ưu tiên giảm tiếp tục rò.
3. **Bảo toàn bằng chứng:** audit logs, consent scopes, principal membership, API logs, pipeline runs, PR/commit changes, vendor notices; không xóa trước khi thu thập.
4. **Xác định blast radius:** app có quyền tới repo nào, dữ liệu nào thực sự bị đọc/xuất, có Write hay không, secret nào có thể bị lộ gián tiếp?
5. **Credential rotation:** revoke/rotate token chịu ảnh hưởng và những secrets D3 có khả năng bị đọc; không thay mật khẩu user rồi kết luận mọi OAuth/service token đã hết hạn.
6. **Đánh giá tác động code/CI:** kiểm tra commits, PR merges, webhooks, branch restrictions và CI YAML thay đổi trái dự kiến; re-run deterministic checks khi cần.
7. **Vendor/legal coordination:** yêu cầu chi tiết truy cập, vùng xử lý, subprocessors, thời hạn giữ, dữ liệu đã bị sao chép và yêu cầu xóa/breach notification theo hợp đồng.
8. **Recovery và postmortem:** khôi phục quyền đủ cho luồng hợp pháp, bổ sung hard gates, hạn scopes, monitoring và lịch recertification.

### 19.3. Bằng chứng để kết thúc incident

| Câu hỏi đóng sự cố | Bằng chứng cần |
| --- | --- |
| Token/app bị ngắt chưa? | Revoke UI/API outcome, thử 401/403 an toàn và xác nhận consumer/installation. |
| Có thay đổi dữ liệu/code chưa? | Commit/PR audit, branch settings, CI YAML, webhook list, diff và deploy history. |
| Những repo nào bị ảnh hưởng? | Scope + principal permissions **ở thời điểm sự cố**, logs/vendor access records. |
| Dữ liệu vendor còn lưu không? | Contract, vendor deletion certificate/ticket và backup retention. |
| Có cần thông báo pháp lý/khách hàng không? | Đánh giá security/legal theo policy và yêu cầu của tổ chức. |
| Kiểm soát mới đã được thử chưa? | Pilot/negative tests và owner được phân công. |

**Không truy cập trái phép vào hệ thống vendor để xác minh dữ liệu**. Chỉ dùng quyền được cấp, audit hợp lệ và phối hợp vendor/security.

## 20. Tình huống thực hành ra quyết định: bot thông báo PR

Nhóm `PAYMENTS` muốn thông báo khi PR merge thành công, gửi `PR ID, title, source/destination branch và link` tới công cụ chat nội bộ.

### 20.1. Ba phương án

| Phương án | Quyền trực tiếp | Dòng dữ liệu | Gánh nặng vận hành |
| --- | --- | --- | --- |
| **Marketplace notifier app** | Installation/OAuth scopes tùy listing, có thể rộng hơn mục tiêu. | Bitbucket → app/vendor → chat service. | Thấp hơn nếu vendor hỗ trợ, nhưng có rủi ro data access/retention. |
| **Webhook đến gateway nội bộ** | Không nhất thiết cấp vendor OAuth Read; repo webhook config cần admin phù hợp. | Bitbucket → gateway HMAC → payload tối thiểu → chat. | Cần quản lý gateway, secret, HTTPS, retries/idempotency. |
| **Pipelines/script theo sự kiện phù hợp** | Token/runner/runtime theo CI, có thể chỉ đọc metadata. | Bitbucket CI → chat endpoint. | Cần bảo trì YAML, token và runner, tránh lặp trigger. |

**Quyết định mẫu:** Nếu chỉ cần push sự kiện và một số metadata, một **webhook qua gateway được kiểm soát** có thể giảm việc cấp OAuth `repository` cho vendor. Nhưng webhook vẫn gửi payload thô tới gateway, nên gateway phải xác thực, minimize và bảo vệ dữ liệu. Nếu tổ chức không vận hành được gateway an toàn, một Marketplace app có scope rõ và vendor đạt hard gates có thể phù hợp hơn.

### 20.2. Biện pháp bảo vệ tương ứng

1. Tạo một webhook chỉ cho event PR merged cần thiết, không subscribe source push không liên quan.
2. Dùng secret/HMAC và HTTPS, giữ receiver logs không chứa toàn payload.
3. Chỉ xuất payload tối thiểu đã duyệt; không gửi diff, email hoặc credential.
4. Người nhận chat chỉ thấy dữ liệu theo classification; channel không public nếu thông tin D1/D2.
5. Thử duplicate delivery và vendor outage, bảo đảm một merge không gây spam.
6. Có owner/expiry/revoke; chuyển phương án nếu security metrics không đạt.

## 21. Sự cố cấu hình thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| App “chỉ thông báo” đòi toàn quyền repo. | Scope quá rộng hoặc legacy scope bao hàm Read/Write. | Dừng consent, yêu cầu vendor giảm scope hoặc dùng webhook/proxy. |
| Không thấy app trong Installed apps nhưng app vẫn gọi API được. | User-level OAuth, API token hoặc consumer độc lập. | Kiểm tra App authorizations, OAuth consumers và tokens. |
| Org policy chặn API tokens nhưng user vẫn tạo Bitbucket token. | Atlassian docs xác nhận policy này **không mở rộng sang Bitbucket**. | Inventory, token scopes, resource limits, monitoring và quy trình nội bộ. |
| Atlassian Guard policy không chặn Git source. | Rule chỉ áp dụng Jira/Confluence hoặc product coverage khác. | Kiểm tra docs/entitlement; không giả định Bitbucket được cover. |
| App đọc nhiều repo hơn cần. | Legacy `repository` + principal quyền rộng. | Thu hồi, dùng identity hẹp hơn, negative test, xem data đã truy cập. |
| App chỉ được “Read PR” nhưng vẫn comment. | API/scope semantics có thể cho comment. | Đối chiếu từng operation, kiểm tra side effects thực và policy. |
| Bitbucket OAuth client không giảm scopes ở một authorization request. | Scopes đặt trên consumer; request ít scope hơn không tự giảm token. | Tạo consumer riêng đúng mục đích hoặc thay auth architecture. |
| Webhook được gửi tới endpoint sai domain. | Cấu hình URL hoặc owner change không được review. | Tắt hook, điều tra deliveries/egress, rotate secret, sửa endpoint. |
| HMAC không khớp trong receiver. | JSON body đã được parse/re-serialize, secret sai hoặc payload bị sửa. | Dùng raw bytes, kiểm tra header/secret và thời điểm rotate. |
| HMAC hợp lệ nhưng side effect bị chạy hai lần. | HMAC không chống replay/duplicate. | Thêm idempotency key, dedup/retry policy. |
| Logs CI chứa token đã được mask một phần. | Script in/encode secret, masking không bảo vệ mọi trường hợp. | Revoke/rotate, dừng job, xóa/bảo vệ artifacts/logs theo incident policy. |
| Vendor nói không lưu nhưng gửi mã qua LLM. | Processing và storage là hai khái niệm khác. | Xem data flow, subprocessors, training, region, retention. |
| App có badge an ninh nhưng xin Admin. | Badge không giới hạn khả năng API. | Hard gate scope vẫn áp dụng, không miễn trừ. |
| Revoke OAuth nhưng vendor còn dữ liệu. | Bản sao/backup được lưu trước khi revoke. | Vendor deletion theo contract, retention evidence, legal follow-up. |
| Một app ngừng hoạt động sau khi owner nghỉ. | Auth/ownership gắn tài khoản cá nhân. | Service identity phù hợp, owner transfer và rotation plan. |
| Không thấy mọi API reads trong audit logs. | Event coverage không phải toàn bộ truy cập nội dung. | Phối hợp logs vendor, proxy/network, scopes, account permissions và CI. |
| App yêu cầu thêm scope sau update. | Thay đổi tính năng, permission model hoặc backend. | Xem diff scopes, sandbox pilot và phê duyệt lại. |

### 21.1. Checklist điều tra sáu lớp

1. **Loại tích hợp:** app workspace, OAuth user, token resource, webhook hay CI tool?
2. **Identity:** principal nào, grants nào, có quyền tại bao nhiêu repo?
3. **Scope và operation:** legacy/granular, quyền implicit, API endpoint nào?
4. **Data path:** fields nào đi tới vendor/AI/logs, giữ bao lâu?
5. **Controls:** approved domain, HTTPS/HMAC, token expiry, branch/CI protections, product coverage?
6. **Remediation:** revoke gì, rotate gì, xóa vendor data ra sao, audit gì còn thiếu?

Không tự cấp thêm Write/Admin chỉ để sửa 401/403 trước khi biết lớp quyền nào thực sự cần.

## 22. Checklist bảo vệ Bitbucket khỏi tích hợp vượt quyền

**Quản trị và kiểm kê**

- [ ] Có inventory cho Marketplace apps, user OAuth, consumers, tokens, webhooks và CI pipes.
- [ ] Mỗi integration có business owner, technical owner, security/data approval và expiry/review date.
- [ ] Không dùng admin account toàn workspace cấp token cho công cụ chỉ cần một repo.
- [ ] Đã xác minh **product coverage** của các controls Atlassian Administration/Guard; không suy rằng Jira/Confluence policy tự che Bitbucket.
- [ ] Đã lập compensating controls cho tính năng không có trên Bitbucket Cloud/gói đang dùng.

**Scopes và dữ liệu**

- [ ] Scopes được kiểm tra theo từng API operation và principal, gồm quyền implicit legacy.
- [ ] Không có PR/Repo Write hoặc Admin nếu không có business case được phê duyệt.
- [ ] D0–D3 được phân loại và có data-flow map, outbound domains, regions và subprocessors.
- [ ] Vendor Privacy & Security/DPA/retention/delete policies có bằng chứng; badge không thay đánh giá.
- [ ] AI provider không nhận source/secrets trái chính sách; không cho prompt từ PR trở thành lệnh đáng tin.

**Webhook, CI và runtime**

- [ ] Webhook HTTPS, secret/HMAC, raw-body verification, event allowlist và replay/dedup.
- [ ] Receiver/proxy log theo nguyên tắc tối thiểu, không lưu raw D2/D3 vô thời hạn.
- [ ] Pipeline YAML, pipes và images được review/pin version phù hợp.
- [ ] Production secrets không được lộ tới mã PR chưa review hoặc runner thiếu cô lập.
- [ ] Code Insights/AI outputs không thay deterministic checks, branch restrictions, merge/deploy gates.
- [ ] Có nguồn logs/alerts thực sự cho những đường egress/API có nguy cơ cao.

**Vòng đời và ứng phó**

- [ ] Tokens có mục đích riêng, expiry/rotation và cách revoke được kiểm chứng.
- [ ] Pilot có negative tests Read-vs-Write, out-of-scope repo, webhook HMAC/replay và vendor outage.
- [ ] Khi quyền scope tăng, đã đánh giá lại trước khi consent.
- [ ] Khi gỡ app, đã revoke user OAuth/consumer/tokens và disable webhook nếu độc lập.
- [ ] Có quy trình yêu cầu **xóa dữ liệu vendor** sau uninstall, bảo toàn audit khi incident.
- [ ] Có playbook owner departure và security incident, có người chịu trách nhiệm.

## 23. Câu hỏi tự kiểm tra

**Câu 1.** Không thấy app trong Workspace Installed apps thì có thể kết luận không có ứng dụng bên thứ ba đọc Bitbucket không?  
**Đáp án:** Không. Còn user OAuth authorizations, OAuth consumers, API/access tokens, webhooks, Pipelines scripts/pipes và công cụ IDE.

**Câu 2.** Bitbucket `repository` legacy scope có giới hạn một repo người dùng đang xem không?  
**Đáp án:** Không; nó có thể đọc những repositories mà user cấp quyền có quyền Read.

**Câu 3.** Vì sao `pullrequest:write` legacy nguy hiểm với app chỉ thông báo?  
**Đáp án:** Nó cho phép tạo/merge/decline PR và ngầm bao gồm `repository:write`.

**Câu 4.** `write:pullrequest:bitbucket` granular có tự cấp `write:repository:bitbucket` không?  
**Đáp án:** Không theo mô hình granular hiện hành; cần xét operation/scopes riêng.

**Câu 5.** `read:pullrequest:bitbucket` có nhất thiết “không thể ghi gì” không?  
**Đáp án:** Không nên suy ra từ tên scope; tài liệu Bitbucket nêu quyền này có thể **comment** trong PR.

**Câu 6.** Quyền effective access gồm những gì ngoài OAuth scope?  
**Đáp án:** Principal/app identity, quyền repo/project/workspace, API operation, installation/resource scope và dữ liệu thực tế được lấy/lưu.

**Câu 7.** Atlassian Administration policy cấm managed user tạo API tokens có tự cấm API token Bitbucket không?  
**Đáp án:** Không. Tài liệu Bitbucket Cloud nói hạn chế này không mở rộng tới Bitbucket.

**Câu 8.** Atlassian Guard access policy cho Jira/Confluence đã chắc chắn chặn được đọc Git source trên Bitbucket chưa?  
**Đáp án:** Chưa. Phải kiểm tra product coverage và thử trên đúng tenant/gói trước khi tuyên bố cưỡng chế.

**Câu 9.** Webhook không dùng OAuth có thể làm lộ PR metadata không?  
**Đáp án:** Có. Bitbucket chủ động gửi event payload đến URL receiver; cần kiểm soát event, payload và vendor.

**Câu 10.** Header nào được dùng để xác minh webhook Bitbucket với secret?  
**Đáp án:** `X-Hub-Signature`, hiện dùng HMAC SHA-256 trên raw request body.

**Câu 11.** Xác minh HMAC thành công có ngăn receiver gửi payload tới subprocessor không?  
**Đáp án:** Không. HMAC chỉ kiểm chứng nguồn/toàn vẹn; còn data egress/retention do policy/implementation.

**Câu 12.** Vì sao cần deduplication khi nhận webhook?  
**Đáp án:** Retry/duplicate có thể kích hoạt cùng side effect nhiều lần; HMAC không chống replay.

**Câu 13.** App nói “không lưu source” nhưng gửi diff tới LLM bên ngoài, đã an toàn dữ liệu chưa?  
**Đáp án:** Chưa. Đây vẫn là xử lý/chuyển dữ liệu; phải kiểm tra provider, region, logs, training và chính sách.

**Câu 14.** Marketplace Privacy & Security có phải bản audit độc lập bắt buộc không?  
**Đáp án:** Không. Nội dung chủ yếu là partner self-report, cần bằng chứng sâu hơn khi dữ liệu/quyền nhạy cảm.

**Câu 15.** Forge và Runs on Atlassian badge có bảo đảm app không misuse granted scopes không?  
**Đáp án:** Không. Vẫn cần đọc scopes, egress và đánh giá thực tế.

**Câu 16.** Vì sao CI Pipe chạy từ Docker image bên ngoài cũng phải được kiểm tra?  
**Đáp án:** Code trong step có thể đọc source, environment secrets và gọi network, dù không cài Marketplace app.

**Câu 17.** Revoke API token có làm biến mất những commits nó từng tạo không?  
**Đáp án:** Không. Revoke chặn request mới; side effects đã ghi cần audit/rollback riêng.

**Câu 18.** Gỡ app trong workspace có tự xóa PR diff đã lưu ở vendor không?  
**Đáp án:** Không bảo đảm. Cần yêu cầu deletion theo hợp đồng và xác minh logs/backups/retention.

**Câu 19.** Pilot nên test quyền đọc repo ngoài scope như thế nào?  
**Đáp án:** Dùng **hai repository sandbox thuộc quyền được phép kiểm thử**, chứng minh principal chỉ đọc được repo đúng scope; không thử repo của người khác.

**Câu 20.** Khi app có Write scope vượt nhu cầu và dấu hiệu truy cập ngoài dự kiến, ưu tiên gì?  
**Đáp án:** Contain/revoke theo incident response, bảo toàn audit, xác định blast radius và dữ liệu đã rời hệ thống, rotate secrets khi cần rồi xử lý vendor deletion.

## 24. Ghi nhớ

**Kiểm soát ứng dụng bên thứ ba là bảo vệ đường đi dữ liệu và quyền thực thi, không chỉ kiểm tra danh sách app đã cài.** Với Bitbucket Cloud cần kiểm kê **Marketplace installations, personal OAuth grants, workspace OAuth consumers, API/access tokens, webhooks, Pipelines scripts/pipes và runner**. Luôn đánh giá **danh tính + scope + resource + API operation + data path**, gồm quyền implicit của legacy Connect/OAuth và scope granular khác biệt. Phân loại source/PR/logs/secrets, chỉ gửi trường thật sự cần đến vendor, kiểm soát HTTPS/HMAC/egress, giữ token và quyền triển khai ở phạm vi nhỏ nhất. Đặc biệt **không giả định một Atlassian Administration/Guard policy dành cho Jira/Confluence tự bao phủ Bitbucket**: phải kiểm chứng product coverage và dùng kiểm soát bù khi thiếu. Quản trị đúng là **approval → pilot với negative tests → giám sát → recertification → revoke → vendor data deletion**; ngăn request mới và xóa dữ liệu đã bị sao chép là hai công việc độc lập.

### Tài liệu tham khảo chính thức

- [Atlassian — Bitbucket Cloud apps overview](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-cloud-apps-overview/): installation, consent, Workspace Installed apps, OAuth consumers và Remove.
- [Atlassian — Revoke App Authorization from a Bitbucket Account](https://support.atlassian.com/bitbucket-cloud/kb/revoke-app-authorization-from-a-bitbucket-account/): thu hồi OAuth grants cá nhân.
- [Atlassian — Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/): Workspace OAuth consumers, callback, static scope và consumer deletion.
- [Atlassian Developer — Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/): legacy scope implications và least privilege.
- [Atlassian Developer — Bitbucket Cloud REST API](https://developer.atlassian.com/cloud/bitbucket/rest/): granular/API token scopes, auth methods và limitations.
- [Atlassian — API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/): single-purpose token/expiry, **org-level token creation policy không áp dụng Bitbucket**.
- [Atlassian — Create an API token](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token/): tạo token scoped Bitbucket và lưu secret.
- [Atlassian — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): read/write/admin theo repository/PR/Pipelines.
- [Atlassian — Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): URL, event triggers, secret, `X-Hub-Signature` và HMAC verification.
- [Atlassian Developer — Migrate Bitbucket Connect apps to Forge](https://developer.atlassian.com/cloud/bitbucket/forge/): ngừng đăng ký/cài Connect app mới từ 02/02/2026.
- [Atlassian Developer — Forge permissions](https://developer.atlassian.com/platform/forge/manifest-reference/permissions/): granular scopes, external domains và egress declarations.
- [Atlassian Developer — Privacy and Security tab](https://developer.atlassian.com/platform/marketplace/security-privacy-tab/): partner self-reported data processing/retention/region information.
- [Atlassian Developer — Runs on Atlassian](https://developer.atlassian.com/platform/forge/runs-on-atlassian/): hosted compute/storage, egress control và những giới hạn của badge.
- [Atlassian — Manage your organization's Marketplace and third-party apps](https://support.atlassian.com/security-and-access-policies/docs/manage-your-users-third-party-apps/): site Connected apps/Block user apps, cần đối chiếu coverage cho Bitbucket.
- [Atlassian — What is an access policy?](https://support.atlassian.com/security-and-access-policies/docs/what-is-an-access-policy/): phạm vi request Jira/Confluence của policies được mô tả.
- [Atlassian — Audit log activities database](https://support.atlassian.com/security-and-access-policies/docs/audit-log-activities-database/): danh mục sự kiện audit Bitbucket và những giới hạn cần hiểu.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): bảo vệ secrets trong Bitbucket Pipelines.
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): bảo vệ mã/nhánh trước quyền ghi vượt dự kiến.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): giữ deterministic CI/merge gates khi dùng tích hợp bên thứ ba.
