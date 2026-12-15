# Rà soát token, access key, webhook và ứng dụng tích hợp

## 1. Mục tiêu bài học và bối cảnh quản trị

Một workspace **Bitbucket Cloud** thường có nhiều đường truy cập hơn tài khoản của developer: CI/CD dùng token để clone/push code, một máy build có SSH access key để đọc repository, webhook chuyển sự kiện pull request (PR) đến dịch vụ ngoài, ứng dụng OAuth hoặc Marketplace đọc source và tạo bình luận. Sau vài tháng, chủ sở hữu tích hợp có thể nghỉ việc, pipeline đổi runner, dịch vụ cũ không còn chạy nhưng token hoặc webhook vẫn tồn tại. Khi đó, quyền truy cập thực tế có thể **rộng hơn danh sách thành viên nhìn thấy trong trang phân quyền repository**.

Trong chương **Quản trị Cloud**, bài này hướng dẫn một vòng **inventory → đánh giá quyền và dữ liệu → quyết định giữ/thu hẹp/xoay vòng/thu hồi → xác minh → ghi bằng chứng**. Bài thuộc module **COLLABORATION_BITBUCKET**: học cộng tác qua workspace, Git repositories, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và biện pháp bảo mật để quản lý thay đổi mã, phát hành theo nhóm.

Sau bài, bạn có thể:

1. Phân biệt **Atlassian API token của người dùng**, **repository/project/workspace access token**, **SSH personal/access key**, **OAuth consumer/app** và **webhook secret**.
2. Biết **app passwords đã ngừng hoạt động vào ngày 09/06/2026**; rà soát và thay tích hợp cũ bằng cơ chế hiện hành.
3. Kiểm kê đúng **đối tượng sở hữu, phạm vi repo/project/workspace, quyền API, hạn dùng, lần sử dụng và người chịu trách nhiệm**, không thu thập giá trị token/private key.
4. Phân biệt **repository/project SSH access keys đọc mã** với **workspace SSH access keys có thể đọc và ghi**; không xem mọi SSH key là “read-only”.
5. Rà soát webhooks theo **URL đích, sự kiện, secret HMAC, người quản lý, retry và dữ liệu bị gửi**.
6. Rà soát **OAuth consumers, consent, Marketplace/Forge/Connect/3LO apps** và các đường truy cập của AI/MCP/công cụ bên ngoài.
7. Hiểu cơ chế **rotate access token** mới và khoảng thời gian token cũ có thể còn hiệu lực; xác minh thu hồi trên hệ thống sử dụng thực tế.
8. Dùng audit logs và bằng chứng CI/PR/receiver logs để điều tra, nhận ra giới hạn về gói và độ bao phủ của từng nguồn log.
9. Thiết kế quy trình **offboarding, incident response, quyền tối thiểu, đánh giá định kỳ** và báo cáo bằng chứng.
10. Hoàn thành bài lab **chỉ kiểm kê thông tin không nhạy cảm**, lập risk register và phương án xử lý có chủ sở hữu.

> **Phạm vi:** Bitbucket **Cloud**, không áp dụng nguyên xi cho Bitbucket Data Center/Server. Các tên workspace, repositories, bot, webhook và email đều giả định. Bài tập mặc định **chỉ đọc**; không tự tạo, rotate, revoke token, đổi webhook hoặc gỡ app trên môi trường công ty khi chưa có change approval. Không chép JWT, API token, access token, webhook secret hoặc SSH private key vào tài liệu học.

## 2. Sơ đồ tài sản: ngoài người dùng còn những quyền nào?

### 2.1. Một repository có nhiều đường vào/ra

~~~mermaid
flowchart TD
    DEV["Nhân viên / user Bitbucket"] --> API["Atlassian API token / personal SSH"]
    BOT["CI bot / external service"] --> AT["Repository / Project / Workspace access token"]
    HOST["Build host / runner"] --> SSH["SSH access keys / service keys"]
    APP["OAuth / Marketplace / MCP / AI app"] --> OAUTH["Consent, consumer, scopes, app policies"]
    BB["Bitbucket Cloud workspace + repositories"] --> WH["Outbound webhook với payload + HMAC"]
    API --> BB
    AT --> BB
    SSH --> BB
    OAUTH --> BB
    WH --> EXT["Endpoint bên thứ ba"]
    BB --> PIPE["Bitbucket Pipelines / deployment variables"]
    PIPE --> CLOUD["Cloud roles, registry, deployment service"]
    EXT --> CALL["Có thể gọi lại REST API nếu có token riêng"]
    CALL --> BB
~~~

**Hai hướng cần kiểm kê**:

- **Inbound authentication/authorization:** Tài khoản, API token, access token, personal/workspace SSH key, OAuth app dùng để **gọi vào Bitbucket**.
- **Outbound delivery/data sharing:** Webhook, notification, Marketplace/AI connector hoặc Pipelines gửi **dữ liệu từ Bitbucket ra hệ thống khác**, có thể kèm secret/credential độc lập của hệ thống đích.

Webhook **không tự là credential REST API**: nó gửi payload ra endpoint, còn secret của webhook dùng để **xác minh chữ ký payload**. Nếu receiver còn lưu access token để comment/merge PR, phải đánh giá **hai credential và hai hướng luồng dữ liệu riêng**.

### 2.2. Bảng phân biệt loại tài sản

| Tài sản | Gắn với ai/cái gì? | Có thể làm gì? | Nơi quản lý chính |
| --- | --- | --- | --- |
| **Atlassian API token** | Tài khoản user Atlassian, có scopes và có thể giới hạn workspace. | REST API/Git theo scopes **và** quyền user. | Trang bảo mật/tokens của Atlassian account; tùy org có visibility bổ sung. |
| **Repository access token** | Một Bitbucket repository. | Git/API theo scope trong **một repo**. | Repository settings → Security → Access tokens. |
| **Project access token** | Một Bitbucket project (Premium). | Theo scope trong project và các repos liên quan. | Project settings → Security → Access tokens. |
| **Workspace access token** | Một workspace (Premium). | Theo scope trong workspace và repos/projects của nó. | Workspace settings → Security → Access tokens. |
| **Personal SSH key** | User account. | Xác thực Git SSH theo quyền user; có thể push nếu được phép. | Personal Bitbucket settings → SSH keys. |
| **Repository SSH access key** | Repository. | **Read-only clone/fetch/pull** repo đã gắn key. | Repository settings → Access keys. |
| **Project SSH access key** | Project. | **Read-only** các repos thuộc project. | Project settings → Access keys. |
| **Workspace SSH access key** | Workspace chia sẻ. | **Read và write** trên các repos workspace theo tài liệu Atlassian. | Workspace settings → SSH keys. |
| **Webhook + signing secret** | Repository/workspace configuration. | Gửi event payload tới URL đích; HMAC chứng minh nguồn delivery nếu receiver xác minh. | Webhooks UI và secret manager của receiver. |
| **OAuth consumer / app** | Workspace consumer và consent của người dùng/app. | Các API actions theo grant, scopes, permissions và policy. | Workspace settings → OAuth consumers; connected apps/Atlassian admin tùy loại. |
| **Pipelines variables / OIDC** | Pipeline step, deployment/repo/workspace. | Cấp secrets ngoài Bitbucket hoặc token ngắn hạn tới cloud. | Pipelines settings, deployments, cloud IAM. |

**Quan trọng:** Không gom **access token** (chuỗi bí mật cho REST/Git) và **access key** (SSH public/private key pair) vào một loại chỉ vì cùng có chữ “access”. Càng không nhầm webhook signing secret với OAuth client secret hoặc OIDC ID token.

### 2.3. Phân tầng trách nhiệm

| Vai trò | Chịu trách nhiệm chính |
| --- | --- |
| **Workspace admin** | Chính sách expiry, workspace tokens/keys, app settings, governance tổng thể. |
| **Project/repository admin** | Token/SSH keys/webhooks thuộc phạm vi mình, quyền repo và tích hợp phụ thuộc. |
| **IAM/security owner** | Quy tắc secret storage, risk assessment, incident response, kiểm tra log. |
| **CI/platform owner** | Runner, Pipelines variables, scripts, deploy keys, rotation và availability. |
| **App/vendor owner** | OAuth grant, dữ liệu gửi nhà cung cấp, retention, contract và offboarding. |
| **Auditor/reviewer** | Đối chiếu evidence, kiểm tra mức quyền và theo dõi khắc phục, không đòi xem secret. |

Một token không có **owner cá nhân/nhóm rõ ràng** phải được coi là **rủi ro vận hành**, ngay cả khi scope chỉ-read: không ai biết dependency nào sẽ hỏng nếu thu hồi, hoặc ai chịu trách nhiệm khi bị lộ.

Nguồn: [Atlassian — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/), [API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens), [Repository/project/workspace SSH access key differences](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-repository-project-and-workspace-access-keys/).

## 3. Lập inventory không thu thập giá trị bí mật

### 3.1. Inventory là metadata, không phải kho chứa token

**Mẫu record khuyến nghị**:

| Trường | Ví dụ giả | Công dụng |
| --- | --- | --- |
| `asset_id` | `bb-ci-token-027` | Định danh trong risk register, không phải secret value. |
| `type` | `repository_access_token` | Chọn đúng quy tắc quyền và cách revoke. |
| `workspace/project/repo` | `training-team/checkout-api` | Phạm vi thực tế. |
| `display_name / fingerprint` | `ci-release-2026` hoặc public SSH fingerprint | Không lưu private key/token string. |
| `owner` | `platform-ci` | Người quyết định giữ hay hủy. |
| `purpose` | `publish release status` | Giải thích nhu cầu cấp quyền. |
| `integration/service` | `release-bot` | Tìm consumer cần cập nhật khi rotate. |
| `scope/permissions` | `repository:read`, `pullrequest:write` | Đối chiếu quyền tối thiểu theo **loại credential**. |
| `created/expiry/last accessed` | Metadata nếu UI/API cung cấp. | Phát hiện stale/near-expiry, không tự coi last-used là tuyệt đối. |
| `secret location` | `approved secret manager path ID` | Chỉ lưu **tham chiếu quản trị**, không giá trị. |
| `data destinations` | `https://hooks.example.invalid/bb` | Rà soát egress của webhook/app. |
| `risk score & decision` | `High / rotate` | Theo dõi biện pháp xử lý. |
| `approval / due date / evidence` | `CHG-1234`, ngày, link UI nội bộ | Truy vết người duyệt và xác minh. |

Nếu giao diện không hiển thị **last accessed** đối với loại credential nào, ghi `UNKNOWN` và tìm logs/owner evidence phù hợp. Không đoán “chắc không dùng vì tạo lâu rồi”.

### 3.2. Bảng tình trạng ban đầu mẫu

| ID | Loại | Phạm vi | Quyền/tác động | Tình trạng | Khuyến nghị |
| --- | --- | --- | --- | --- | --- |
| `T-01` | Repository access token | `checkout-api` | Đọc repo cho CI | Có owner, sắp hết hạn | Lập lịch rotate và thử clone. |
| `T-02` | Workspace access token | Toàn workspace | Write PR/code | Không rõ owner | **High**: điều tra trước khi revoke. |
| `K-01` | Repository SSH key | `checkout-contracts` | Clone read-only | Build server cũ đã nghỉ | Kiểm tra usage, lên kế hoạch gỡ. |
| `K-02` | Workspace SSH key | Toàn workspace | Git read/write | Máy dùng chung | **Critical candidate**: đánh giá và thay bằng key nhỏ hơn. |
| `W-01` | Webhook | Repo thanh toán | Gửi PR payload ra ngoài | URL không rõ người quản lý | **High**: tìm receiver và data contract. |
| `A-01` | OAuth consumer/app | Nhiều repos | Read+Write | Vendor chưa được review | Review contract/scopes, xem lại grant. |

Đây là dữ liệu **giả lập để học**, không phải phát hiện trên workspace của người dùng. Quyết định cuối cùng phụ thuộc **scope thực, dữ liệu nhạy cảm, logs, owner và khả năng phục hồi**.

### 3.3. Nguồn thông tin cần đối chiếu

1. **Workspace settings:** Access tokens, SSH keys, OAuth consumers, apps, audit settings, membership/groups.
2. **Project settings:** Access tokens và SSH access keys ở project, quyền repo thừa hưởng.
3. **Repository settings:** Access tokens, Access keys, Webhooks, Pipelines variables, permissions, branch restrictions.
4. **Personal accounts của những user liên quan:** API tokens, personal SSH keys, authorized apps/consent — chỉ kiểm kê qua người sở hữu hoặc kênh admin hợp lệ.
5. **Pipelines/runner/cloud systems:** Jobs cần credential, deployment variables, secret manager owner, runner host và cloud roles.
6. **External receivers/Marketplace vendor:** Endpoint, webhook handlers, account owner, OAuth app scopes, data retention, uninstall plan.
7. **Audit logs / change tickets / CI runs:** Ngày dùng gần nhất, người tạo/thay đổi, flow đang còn hoạt động.

**Không tồn tại bảo đảm rằng một trang “Settings” duy nhất liệt kê mọi loại credential trên tất cả cấp và mọi tài khoản.** Cần phối hợp workspace/project/repo owners và người dùng. Đặc biệt, **access tokens không xuất hiện như một user trong API liệt kê permission của repository** dù có thể thực hiện API actions theo scope; xem riêng token inventory.

### 3.4. Xác định nguồn sự thật và độ mới

Ghi `observed_at`, `observer`, `source_url` và `evidence_scope` cho mỗi dòng. Ví dụ một screenshot Access tokens từ tuần trước không đủ để khẳng định token vẫn tồn tại hôm nay; khi làm thay đổi nhạy cảm phải **xác minh lại ngay trước hành động**.

Nếu workspace có hàng trăm repositories, có thể dùng automation theo **đúng endpoint được Atlassian hỗ trợ và scope của người kiểm kê** để lấy metadata, nhưng không chạy một bot “quét mọi repo” với workspace write/admin token chỉ để tạo bảng. Những mục không có endpoint liệt kê hợp lệ cần kiểm kê thủ công, không bịa quyền/API.

## 4. Atlassian API tokens và app passwords cũ

### 4.1. Mốc thay đổi phải dùng đúng năm

Theo Atlassian:

| Mốc | Ý nghĩa |
| --- | --- |
| **09/09/2025** | Không thể tạo app passwords mới trong Bitbucket Cloud. |
| **09/06/2026** | Tất cả app passwords cũ bị vô hiệu hóa. |
| **Hiện tại (12/2026)** | Dùng **Atlassian API tokens có scopes** thay cho app passwords ở tích hợp tương ứng. |

Vì ngày bài học là **tháng 12/2026**, không hướng dẫn học viên “tạo app password mới” để tích hợp Git hoặc REST. Nếu ứng dụng cũ chưa migrate, nó có thể đang lỗi xác thực chứ không phải đang hoạt động với app password hợp lệ. Rà soát logs, cập nhật credential scheme và **thu hồi/loại tham chiếu bí mật cũ** theo policy.

Nguồn: [Atlassian — Revoke an app password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/) và [API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens).

### 4.2. API token gắn **user**, không gắn repository

Atlassian API token:

- Là credential **gắn với tài khoản Atlassian cá nhân** và scopes.
- Có thể giới hạn token theo một **Bitbucket workspace** khi tạo theo tính năng được hỗ trợ, nhưng vẫn phải tính quyền thực của user.
- Được thiết kế cho **một mục đích**, không chia sẻ giữa nhóm/ứng dụng.
- Không dùng để đăng nhập UI Bitbucket; không thay 2SV/SSO của tài khoản.
- Không thể xem lại giá trị hoặc tùy ý sửa scopes sau khi tạo; cần tạo token mới khi đổi quyền hoặc không còn secret cũ.
- Tài liệu REST Atlassian mô tả **API token có expiry**, tối đa **một năm**, khi tạo theo cơ chế hiện hành.
- Với **Basic authentication Bitbucket REST API**, username là **email Atlassian** của người tạo token, password là **API token**; không dùng Bitbucket username hoặc token label làm username.

**Không coi API token là quyền độc lập với user:** Khi user bị mất quyền repo hoặc tài khoản offboard, những integrations phụ thuộc quyền user cần được đánh giá và chuyển sang **service identity/resource-scoped access token** thích hợp; không giữ credential cá nhân người đã rời công ty làm bot token lâu dài.

### 4.3. Ví dụ xác minh cấu hình mà không tiết lộ token

Nhật ký review an toàn:

~~~text
Type: Atlassian API token
Owner account: cicd-operator@example.invalid
Workspace restriction: training-team (if configured)
Required scopes: exact list from API endpoint docs
Actual scopes: reviewed in account UI by owner
Expiry: YYYY-MM-DD
Last observed use: build #... / tool logs (no secret)
Secret storage: approved secret manager reference only
Rotation decision: keep / narrow / replace / revoke
~~~

Không dán API token vào dòng lệnh có shell history và không in `Authorization` header trong CI log. Nếu cần kiểm thử REST bằng `curl`, dùng cơ chế secret injection được tổ chức phê duyệt; trong bài lab chỉ cần so **scope và endpoint** trên giấy.

### 4.4. Quyền sử dụng thật có thể rộng hơn tên scope

Đối chiếu **API token scopes** với đúng endpoint và loại token. Một token có khả năng xem repository có thể còn quyền đọc source, PR metadata hoặc thông tin nhạy cảm theo API được cấp. Không tự suy “read” nghĩa dữ liệu công khai; read access vào repo private vẫn có thể làm rò mã nguồn.

Các nhóm rủi ro cần kiểm:

- `read:repository:bitbucket` hoặc quyền tương ứng: có cần đọc **toàn repo**, hay chỉ một file?
- PR comments/tasks: tài liệu scopes có thể có các hiệu ứng side-effect khác nhau theo token category.
- SSH key administration, webhook/runner/pipeline variable permissions nếu token được cấp quyền viết.
- Workspace-wide visibility hoặc API search: có làm lộ repo khác ngoài yêu cầu không?

**Không cấp scope admin/write/delete để giải quyết lỗi 401/403 khi chưa xác định nguyên nhân.** Một lỗi có thể do credential đã hết hạn, user mất quyền, account email sai, URL/path sai hoặc gói không hỗ trợ chức năng.

## 5. Repository, project và workspace access tokens

### 5.1. Ba cấp access token — ba mức blast radius

| Cấp | Phạm vi | Tình huống phù hợp | Rủi ro |
| --- | --- | --- | --- |
| **Repository access token** | Một repository cụ thể. | Bot xem PR, CI chỉ cần clone/push tại một repo. | Ít rủi ro lan rộng hơn nếu scope đúng. |
| **Project access token** | Một project và các repositories thuộc project. **Premium**. | Automation thật sự phục vụ một nhóm repos. | Một secret bị lộ ảnh hưởng nhiều repos. |
| **Workspace access token** | Một workspace và các projects/repos bên dưới. **Premium**. | Tích hợp quản lý tập trung đã được security review. | Mức độ lan rộng lớn nhất trong phạm vi workspace. |

**Access token khác API token:** Resource access token gắn với **repo/project/workspace**, không phải mật khẩu của nhân viên. Khi dùng access token gọi REST hoặc comment PR, Atlassian có thể hiển thị token như một **actor riêng** trong UI/audit; bản ghi author Git commit vẫn chịu metadata Git và quy trình ký riêng.

**Hạn chế nền tảng:** Resource access token không dùng đăng nhập website, không quản trị workspace actions, không truy cập tài nguyên **ngoài phạm vi** đã tạo. API liệt kê repository users/permissions cũng **không** phải inventory đầy đủ của access token actors.

### 5.2. Metadata cần rà soát ở mỗi cấp

1. **Display name** và mục đích: ví dụ `jira-sync-pr-comment`, không phải `test-token-42` vô chủ.
2. **Owner/application**: repo/project/workspace admin và người vận hành service.
3. **Scopes** đúng endpoint/actions; không cho `repository:write` nếu bot chỉ đọc.
4. **Expiry date** và tổ chức đã áp dụng maximum expiry chưa.
5. **Created / last accessed** khi UI cung cấp; không lấy “last accessed” làm bằng chứng tuyệt đối không sử dụng vì có thể thiếu log.
6. **Secret manager reference**, consumer CI/scheduled jobs và hệ thống cần cập nhật nếu rotate.
7. **Phạm vi nhánh/PR** được kiểm soát bằng branch restrictions/merge checks; token write không được tự có quyền bypass mọi policy.
8. **Dữ liệu** có thể truy cập: repo private source, PR discussions, pipelines metadata.
9. **Cách revoke/rotate và kiểm thử**: owner, maintenance window, rollback.

Theo tài liệu Atlassian, có **giới hạn 25 access tokens** ở mỗi cấp workspace/project/repository. Giới hạn số lượng **không thay cho chính sách giảm quyền**; không dùng một workspace token quyền rộng để thay 20 repo tokens nhỏ chỉ để tránh inventory phức tạp.

### 5.3. Giao diện kiểm kê resource tokens

| Loại | Đường dẫn điều hướng thông thường |
| --- | --- |
| Repository token | **Repository settings → Security → Access tokens**. |
| Project token | **Project settings → Security → Access tokens**. |
| Workspace token | **Workspace settings → Security → Access tokens**. |

Chỉ người có quyền quản trị tương ứng mới thấy đầy đủ các thao tác. **Không khẳng định có thể xem lại token secret**: giá trị bí mật được hiển thị khi tạo/rotate rồi không thể đọc lại; UI cung cấp metadata quản trị.

### 5.4. Chính sách expiry và hạn dùng

Workspace admin có thể đặt **Access token expiry date range** tại **Workspace settings → Security → Access tokens**; tài liệu Atlassian mô tả mặc định **365 ngày** và khuyến nghị giới hạn tối đa một năm. Policy có thể cho phép `No expiry` nếu được cấu hình, nhưng điều đó không biến credential không có expiry thành lựa chọn an toàn.

**Cách đánh giá:** Token dùng deploy production không nhất thiết phải quay vòng cùng nhịp token chỉ đọc. Nhưng mọi token cần owner, TTL/rotation plan, giám sát và khả năng thu hồi; chọn chu kỳ dựa vào dữ liệu/quyền/khả năng ngắt dịch vụ của hệ thống.

### 5.5. Rotate access token — điểm khác với tạo mới

Atlassian đã hỗ trợ **Rotate** ở trang Access tokens cấp repository/project/workspace. Cơ chế này tạo **giá trị secret mới và thời hạn mới**, vẫn giữ tên/scopes của token. Sau đó phải **cập nhật tất cả consumers**; nếu muốn thu hẹp scope, có thể cần **tạo token thay thế với scopes mới** rồi revoke token cũ theo kế hoạch.

**Khoảng hiệu lực token cũ theo tài liệu Rotate:**

| Trạng thái token trước Rotate | Hành vi old token |
| --- | --- |
| Token đã hết hạn | Vẫn không hợp lệ. |
| Token sắp hết hạn trong ≤30 phút | Có thể còn dùng đến thời điểm hết hạn hiện có. |
| Token còn hiệu lực >30 phút | Thời hạn còn lại của old token rút về tối đa **30 phút**. |

**Không hiểu nhầm:** Bấm Rotate **không luôn vô hiệu hóa secret cũ ngay lập tức**. Khoảng chuyển tiếp được thiết kế để cập nhật jobs; khi **sự cố lộ secret nghiêm trọng**, cần ưu tiên **Revoke/deny ngay theo quy trình**, không dùng phương án rotation có grace period mà không đánh giá rủi ro.

### 5.6. Runbook rotation có kiểm chứng

1. **Xác minh owner và dependency:** Liệt kê jobs, host, environments, secret-manager path và rollback owner.
2. **Đánh giá rủi ro & change approval:** Quyền ghi có tác động production? Có thể tạm dừng job?
3. **Tạo secret mới:** Rotate hoặc tạo token thay thế theo scope/expiry policy và GUI được phép.
4. **Cập nhật secret store** tại consumer, không dán vào Git/ticket/chats.
5. **Thử các luồng hợp lệ:** clone/read PR/build status trên sandbox/current SHA, theo đúng scope.
6. **Xác minh token cũ:** Sau grace period hoặc sau explicit revoke, old credential phải bị từ chối — chỉ test trên môi trường được phép.
7. **Kiểm tra logs:** Không có 401/403 bất ngờ, không lộ token trong CI outputs, jobs chạy đúng actor.
8. **Cập nhật inventory:** Ngày rotate, expiry mới, owner, scopes, các consumers đã đổi, evidence.

**Quan trọng:** Mỗi tầng có thể cache secret hoặc có phiên đăng nhập/token riêng. Revoke access token Bitbucket **không tự xóa** các bản sao của nó trong máy build, vault backup hoặc artifacts; cần xử lý theo quy trình dữ liệu/incident.

Nguồn: [Atlassian — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/), [Rotate a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/), [Require access token expiry](https://support.atlassian.com/bitbucket-cloud/docs/require-access-token-expiry/).

## 6. SSH personal keys, repository/project access keys và workspace SSH keys

### 6.1. Ba vai trò rất dễ nhầm

| SSH key | Dùng bởi | Quyền/cách quản lý |
| --- | --- | --- |
| **Personal SSH key** | Nhân viên dùng `git clone`, `git push` theo quyền account. | Có thể **read/write** do quyền user/branch restrictions, không phải mặc định read-only. |
| **Repository access key** | CI/build machine chỉ clone/fetch một repo. | **Read-only**; có thể thêm cùng public key vào nhiều repos, nhưng cần đánh giá blast radius. |
| **Project access key** | Build server đọc các repos trong project. | **Read-only** trong project, không dùng để push. |
| **Workspace SSH key** | Tự động hóa chia sẻ trong workspace (team workspace). | Theo KB Atlassian, có **read/write trên tất cả repos** trong workspace. |

**Cảnh báo rủi ro cao:** Không suy “SSH access keys luôn chỉ-read”. Hai loại **repository/project** là read-only, trong khi **workspace-level SSH keys** có khả năng **ghi** rất rộng. Với job chỉ cần `git fetch`, nên chọn repository/project read-only key phù hợp thay vì workspace SSH key.

### 6.2. Đánh giá một SSH key mà không lấy private key

Thông tin cần xem:

- **Public key fingerprint**, loại key/thuật toán, label (nếu hiển thị).
- Cấp **personal/repository/project/workspace** và các repos chịu tác động.
- Host/runner/VM giữ **private key**, owner và nơi lưu an toàn.
- Mục đích: clone, mirror, tag/push, dependency fetch, signed commit (khác quyền SSH transport).
- **Expiry** nếu key type/UI hỗ trợ; ngày kiểm tra và usage evidence nếu có.
- Host còn được quản trị, disk encryption, SSH agent, passphrase/kms/hardware token và access control.
- Có ai có thể đọc bản sao private key trên máy cũ, Docker image hoặc backup không?
- Tài khoản/runner bị offboard, key đã thu hồi ở mọi cấp chưa?

Để so fingerprint **của public key trên máy được phép**:

~~~bash
# Chỉ đọc public key; không truyền private key.
ssh-keygen -lf "$HOME/.ssh/id_ed25519_ci_readonly.pub"
~~~

Đây là shell POSIX/Git Bash và đường dẫn **giả định**. Nếu key dùng Windows PowerShell, dùng path tương ứng. Không chạy `cat` trên private key hoặc xuất key vào ticket để so fingerprint; fingerprint/public key metadata là đủ để đối chiếu.

### 6.3. Kiểm tra bằng chứng clone và push đúng quyền

- Với **repository/project access key read-only**, một luồng clone/pull hợp lệ là positive test; **không cần thử push vào protected repo** để chứng minh nó không có quyền ghi.
- Với **workspace SSH key**, xem cấu hình/UI và tài liệu trước; không gắn key này vào host chưa được kiểm soát.
- SSH public key không tự là **chữ ký commit**; `git push` được xác thực bằng SSH vẫn có thể chứa unsigned commits. Commit signing GPG/SSH và branch restrictions là lớp riêng.
- Commit author trong Git là cấu hình `user.name`/`user.email`, không phải bằng chứng ai đã cầm key push; cần audit push/CI identity.

### 6.4. Thu hồi key đúng phạm vi

Nếu private key của một build server đã bị lộ:

1. Xác định **mọi nơi public key đã được đăng ký** (có thể nhiều repositories/projects/workspace/personal accounts).
2. Cô lập host và ngăn jobs còn dùng key theo incident owner.
3. Gỡ public key khỏi các vị trí tương ứng theo kế hoạch/độ khẩn cấp.
4. Tạo cặp key mới trên host được quản trị, đăng ký **public key mới** với phạm vi tối thiểu.
5. Kiểm tra clone/fetch khi không có quyền viết, audit các hoạt động bất thường.
6. Xóa các **bản sao private key** trên host/backup/cache theo policy; không coi gỡ UI là xóa key ở ngoài.

**Không được nhầm SSH key hết hạn/thu hồi với token revoke:** Cách rotate là thay key pair và đăng ký public key mới, không bấm Rotate ở trang HTTP access tokens.

Nguồn: [Atlassian — Set up repository access keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/), [Project access keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-project-access-keys-on-linux/), [Workspace/repository/project access keys differences](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-repository-project-and-workspace-access-keys/).

## 7. Webhook: rà soát URL nhận, sự kiện và chữ ký HMAC

### 7.1. Webhook không chỉ là “thông báo”

Ví dụ repository `checkout-api` có webhook gửi:

~~~text
Event: pullrequest:created / pullrequest:updated
Destination: https://hooks.example.invalid/bitbucket/pr
Receiver owner: quality-gate-team
Transport: HTTPS
Signing secret: stored on sender and receiver (actual value hidden)
Payload: PR metadata, source/destination, actors, links
Receiver downstream action: create Jira issue or AI review comment
~~~

Một webhook không cần access token Bitbucket để **gửi** payload tới endpoint ngoài, nhưng nó có thể:

- Gửi **tên repo, PR metadata, author, commit hashes, file links** ra nơi bên ngoài tổ chức.
- Kích hoạt **bot có token riêng** để gọi ngược API và tạo comment/PR task/build status.
- Gửi vào một endpoint đã đổi chủ hoặc domain từng thuộc vendor không còn hợp đồng.
- Gây **notification/AI/Pipelines loop** nếu receiver cập nhật PR làm phát sinh sự kiện mới.
- Chấp nhận payload giả nếu receiver **không xác minh HMAC**.
- Chuyển dữ liệu sensitive theo nội dung event/linked data mà policy chưa rà soát.

Vì vậy phải kiểm **sender config + receiver + downstream credentials + data flow**, không chỉ xem webhook có trạng thái Active.

### 7.2. Giao diện và thông tin cần kiểm kê

Trong repository có quyền quản trị, vào **Repository settings → Webhooks**. Tùy loại integration, workspace-level hooks hoặc ứng dụng có thể quản lý ở nơi khác; hỏi owner thay vì tự coi repo Webhooks là danh sách đầy đủ.

| Trường | Câu hỏi kiểm tra |
| --- | --- |
| **Description/name** | Có mô tả service/owner, không đặt tên chung `temp-hook`? |
| **URL** | Có HTTPS, hostname/domain do tổ chức/vendor phê duyệt? URL có nhúng token, password, query secret không? |
| **Events** | Chỉ subscribe push/PR/build events thực sự cần? Có event rộng như mọi thay đổi không? |
| **Active state** | Đang bật hay bị tắt? Vì sao? |
| **Secret configured** | Có signing secret đủ mạnh và receiver kiểm tra? Nơi quản lý secret là đâu? |
| **Receiver** | Ai vận hành? Data retention, logs, timeout, failure handling, status endpoint? |
| **Last delivery/status** | Có lịch sử delivery/error không, có ý nghĩa với ngày đánh giá hiện tại không? |
| **Consumer actions** | Receiver chỉ log/notify hay còn comment, modify PR, merge, deploy? Dùng credential nào? |
| **Data governance** | Payload có đi tới bên thứ ba/region không cho phép? Có PII/secrets liên quan? |
| **Change control** | Có ticket phê duyệt khi thay URL/secret/events? Ai có quyền disable/revoke? |

Nếu URL có fragment/query chứa credential thật, xử lý như **secret có thể đã lộ** và báo incident owner; không copy nguyên URL vào risk register hoặc screenshot chia sẻ rộng.

### 7.3. Chữ ký `X-Hub-Signature`

Theo tài liệu Bitbucket Cloud, khi webhook được cấu hình secret, sender dùng **HMAC** trên **raw HTTP request body** và gửi kết quả ở header `X-Hub-Signature`. Hiện tại Atlassian nêu thuật toán gửi là **SHA-256**, định dạng có tiền tố thuật toán (ví dụ `sha256=...`). Receiver cần:

1. Lưu **secret riêng** của webhook trong secret manager.
2. Nhận body **dạng bytes gốc**, trước bước parse JSON/normalize line endings.
3. Đọc header và chấp nhận **thuật toán được policy cho phép**; không tin hoàn toàn nội dung header để chọn thuật toán yếu.
4. Tính HMAC bằng secret trên bytes gốc.
5. So sánh **constant-time** với signature nhận được.
6. **Từ chối** request thiếu/không khớp signature trước khi tạo tác vụ/đọc token API.
7. Áp dụng event/repository allowlist, body-size limits và idempotency.

**Mã Node.js minh họa — chỉ kiểm tra, không tạo webhook server:**

~~~javascript
const { createHmac, timingSafeEqual } = require("node:crypto");

function verifyBitbucketDelivery(rawBody, signatureHeader, secret) {
  if (!Buffer.isBuffer(rawBody) || !secret) return false;
  if (typeof signatureHeader !== "string") return false;
  if (!/^sha256=[a-fA-F0-9]{64}$/.test(signatureHeader)) return false;

  const expected = createHmac("sha256", secret)
    .update(rawBody)
    .digest();
  const received = Buffer.from(signatureHeader.slice(7), "hex");

  return received.length === expected.length &&
    timingSafeEqual(received, expected);
}
~~~

**Giới hạn mẫu:** Hàm không kiểm tra TLS, event type, payload schema, nonce/timestamp/replay, repo scope, URL/IP allowlist hoặc kích thước request; cần middleware/gateway riêng. Không được lấy `JSON.stringify(req.body)` sau parse làm dữ liệu HMAC nếu nó có thể khác raw bytes. Ví dụ cố định SHA-256 theo **thuật toán đang công bố**; nếu nhà cung cấp đổi, phải cập nhật verifier và chính sách, không bỏ HMAC để “chạy được”.

### 7.4. HMAC xác thực nguồn nhưng không giải quyết mọi rủi ro

| Cơ chế | Có tác dụng | Không tự làm được |
| --- | --- | --- |
| **HTTPS/TLS** | Mã hóa trên đường truyền và xác thực endpoint theo PKI. | Không bảo đảm endpoint đích xử lý/giữ dữ liệu an toàn. |
| **HMAC secret** | Giúp receiver xác minh body được ký bởi bên biết secret. | Không ngăn replay nếu cùng payload hợp lệ bị gửi lại và receiver không dedup. |
| **Webhook event filters** | Giảm dữ liệu/số events gửi. | Không bảo vệ downstream REST token của receiver. |
| **Repository allowlist** | Chặn payload giả chỉ định repo ngoài phạm vi. | Không chặn user có quyền thật tạo event độc hại. |
| **Idempotency** | Giảm duplicate job/comment/PR update. | Không thay authentication hoặc policy business. |
| **DLP/redaction ở receiver** | Giảm data exfil sang service/AI downstream. | Không thu hồi payload đã tới endpoint lộ dữ liệu. |

### 7.5. Rà soát secret và URL khi vendor thay đổi

Khi dịch vụ nhận webhook đổi domain hoặc người vận hành:

1. Xác minh **domain ownership, TLS certificate**, hợp đồng dữ liệu và người tiếp nhận mới.
2. Kiểm tra service cũ đã ngừng xử lý/chuyển tiếp và có cần xóa dữ liệu lưu cũ không.
3. Tạo/đổi signing secret theo quy trình được duyệt, cập nhật **sender và receiver** đồng bộ.
4. Thử HMAC hợp lệ và bất hợp lệ **trong lab**, không gửi event production chứa dữ liệu thật tới endpoint test công khai.
5. Đánh giá thời điểm cutover và khả năng lỡ event; nếu webhook bị tắt, xây phương án reconcile **bằng API read-only** khi được cho phép.
6. Ghi old/new endpoint metadata, owner, kết quả và thời điểm vô hiệu hóa receiver cũ.

**Không coi một webhook trả HTTP 2xx là “an toàn”:** Receiver có thể chỉ xác nhận đã nhận request, còn các tác vụ downstream thất bại hoặc gửi dữ liệu đi nơi khác.

Nguồn: [Atlassian — Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks), [Bitbucket Cloud REST API — Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/).

## 8. OAuth consumers, Marketplace apps và các tích hợp bên thứ ba

### 8.1. OAuth consumer không phải người dùng có quyền admin

**OAuth 2.0** cho phép một ứng dụng được ủy quyền theo grant/scopes để truy cập Bitbucket API. Bitbucket Cloud có phần quản lý **OAuth consumers** tại **Workspace settings → Apps and features → OAuth consumers** (tên menu có thể thay theo UI). Khi tạo consumer, các trường cần kiểm như **name, description, callback URL, scopes** và nơi giữ client secret.

Một OAuth consumer có thể tồn tại dù **không còn ai dùng**, hoặc application vẫn có user grants/refresh tokens theo flow. Vì vậy, kiểm kê cả:

- **Consumer registration**: client ID/name, scopes, redirect/callback URLs, app owner.
- **User/admin authorization**: Ai đã consent, tài nguyên nào được ứng dụng truy cập, có org policies hạn chế không?
- **Access/refresh token lifecycle**: Token expiry, rotation/revocation và service stores.
- **App installation/grant**: Marketplace/Forge/Connect/3LO app có thể có installation permissions và dữ liệu lưu riêng.
- **Third-party data handling**: Vendor/subprocessors, retention/training, region, support access, billing, cách xuất/xóa dữ liệu.

**Không suy mọi “app” cùng được gỡ ở một menu.** OAuth consumers, Marketplace connected apps, user-authorized applications, Atlassian MCP và app credentials có thể nằm ở các trang quản trị/điều khoản khác nhau.

### 8.2. Các loại ứng dụng và quyền cần đánh giá

| Loại | Bối cảnh | Kiểm soát đặc biệt |
| --- | --- | --- |
| **OAuth 2.0 consumer tự tạo** | CRM, release bot, custom API client. | Callback URI exact, app scopes, secret owner, token storage/expiry, consent. |
| **Marketplace/Forge/Connect app** | Code quality, automation, notifications. | Installation/grants, vendor permissions, data processing, uninstall/revoke. |
| **Atlassian MCP / AI coding connector** | AI client đọc PR/code/Jira. | Connector permissions, dữ liệu model nhận, tool write ability, external provider. |
| **Webhook receiver** | Service tự động nhận Bitbucket events. | HMAC, event selection, endpoint và downstream credentials. |
| **CI third-party action / Bitbucket Pipe** | Container/code chạy trong Pipelines. | Image digest, maintainer, permissions, injected secrets, code supply chain. |
| **OAuth consent của cá nhân** | Developer cấp access cho IDE/plugin. | Scope ứng dụng, repo user truy cập, offboarding và revoke consent. |

**Các scope có cùng tên không bảo đảm cùng hành vi** trên API token, resource token, OAuth/Connect app. Đối chiếu **token category + API endpoint + actual method GET/POST/PATCH/DELETE**. Một quyền đọc PR không phải quyền truy cập public; đọc mã private có thể là hành động nhạy cảm.

### 8.3. Bộ câu hỏi đánh giá một app

1. **Business purpose:** App làm gì, còn dùng không, có sản phẩm thay thế nội bộ?
2. **Accountability:** Ai sở hữu, ai phê duyệt cài/renew/gỡ?
3. **Scopes:** Có quyền `repository:write`, PR approve/merge, pipeline variables, workspace settings hoặc admin không?
4. **Repo/data selection:** App có đọc **toàn workspace** dù chỉ cần một repo? Dữ liệu có PII, secrets trong logs hoặc private source không?
5. **Credential location:** Client secret/refresh tokens cất ở đâu, ai có quyền đọc, có audit không?
6. **OAuth callback:** URL có HTTPS, domain thuộc vendor được phê duyệt, không trỏ môi trường dev/người cũ?
7. **Vendor security:** DPA, SOC reports/attestation khi cần, incident SLA, data residency, subprocessor/retention, AI training terms.
8. **Runtime access:** App có runner/CI access, có khả năng tự tạo webhook hoặc push PR không?
9. **Evidence:** Có usage logs, installation list, token activity, change tickets, owner response không?
10. **Exit plan:** Disconnect/revoke/uninstall, xóa dữ liệu đã đồng bộ, thông báo ảnh hưởng và xác minh hệ thống không gọi lại.

### 8.4. Đối chiếu “App được cài” với “Ứng dụng thực sự dùng được”

Một app có thể hiển thị installed nhưng **user đã bị revoke**, hoặc user còn OAuth grant nhưng service đã ngừng. Không chỉ dựa vào một trạng thái UI; cần:

- Xem **cài đặt/authorization status** ở đúng site/org/workspace.
- Hỏi owner của integration và xem **usage metadata** trong phạm vi cho phép.
- Kiểm tra token/app scopes; không gọi API write để “test”.
- Xem app đã tạo webhook, Pipelines variable, webhook receiver hay project access token phụ thuộc nào.
- Lập kế hoạch gỡ **đúng thứ tự**: chuyển consumer → revoke/grants → uninstall → verify không còn dữ liệu/credential/delivery.

Theo Atlassian Administration, **Connected apps** của một số loại Marketplace/Forge/3LO app có thể được org/site admin gỡ bằng thao tác **Uninstall**; quyền user/system grants có thể được revoke theo loại app. Cần kiểm tra đúng **product/site** vì không phải mọi Bitbucket OAuth consumer đều xuất hiện như một connected app cùng danh sách.

### 8.5. OAuth scopes và consent không thay branch policy

Nếu một bot OAuth có quyền tạo PR hoặc push, vẫn cần:

- Protected branches và merge checks.
- Người review độc lập (đặc biệt khi bot tạo code/AI-generated changes).
- Giới hạn service account role, actor attribution và audit.
- Không để bot có quyền approve rồi tự merge PR của chính bot.
- Xác minh build status trên **commit SHA hiện hành**; bot comment `PASSED` không phải test evidence.

**Không cấp Admin để bot “đỡ lỗi”:** 401/403 có thể đến từ user permission, OAuth scopes, expired/withdrawn consent hoặc org app policy; phải xác định từng tầng.

Nguồn: [Atlassian — Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud), [Manage organization's Marketplace and third-party apps](https://support.atlassian.com/security-and-access-policies/docs/manage-your-users-third-party-apps), [Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/).

## 9. Pipelines variables, OIDC, runners và secrets ngoài Bitbucket

### 9.1. Kiểm kê không chỉ credential dùng để đăng nhập Bitbucket

Bitbucket Pipelines có thể giữ hoặc đưa vào jobs:

| Nguồn | Ví dụ | Rủi ro nếu quên kiểm kê |
| --- | --- | --- |
| **Workspace variables** | API token/service credential dùng cho nhiều repos. | Quyền/chia sẻ quá rộng, một PR script có thể nhận dữ liệu không cần. |
| **Repository variables** | Registry read token, external webhook auth. | Secrets tồn tại sau khi service nghỉ/đổi owner. |
| **Deployment variables** | Staging/prod cloud credentials. | PR/branch không được duyệt chạy vào step có quyền production. |
| **Bitbucket Packages native credentials** | `BITBUCKET_PACKAGES_USERNAME`, `BITBUCKET_PACKAGES_TOKEN`. | Không phân biệt token native với user token hoặc xem nhầm quyền liên repo. |
| **OIDC identity token** | `BITBUCKET_STEP_OIDC_TOKEN` cho step `oidc: true`. | Cloud trust quá rộng, output log lộ JWT/session credentials. |
| **Runner registration/SSH keys** | Build host kết nối Bitbucket / clone repos. | Host cũ có private key hoặc network access nhạy cảm. |
| **External secrets manager** | AWS Secrets Manager/Vault/Key Vault. | Quên cloud-side role/trust/secret expiry khi chỉ kiểm Bitbucket variables. |

**Secured variable** giảm việc hiển thị/che giá trị trong một số UI/log, nhưng **không ngăn script trong step dùng secret**. Log masking không đảm bảo che được mọi biến thể của token hoặc giá trị được transform. Vì vậy scope/trigger, repo trust, CI code review, runner isolation và cloud IAM vẫn bắt buộc.

### 9.2. Khuyến nghị dùng OIDC khi thích hợp

Với deployment vào cloud hỗ trợ federation, cân nhắc **OIDC + short-lived cloud credentials** thay vì API key cloud dài hạn. Ví dụ Bitbucket step có `oidc: true` phát hành token để cloud xác minh issuer/audience/subject, rồi cấp role session theo trust policy.

**Không nhầm:** OIDC Bitbucket step **không phải công cụ thay thế trực tiếp cho mọi repository access token hoặc SSH access key**; nó chủ yếu hỗ trợ chứng minh danh tính workload với **resource server bên ngoài**. Muốn Git clone/repo API vẫn cần cơ chế auth được Bitbucket hỗ trợ. Đồng thời, OIDC role có quyền rộng hoặc PR script thiếu tin cậy vẫn có thể gây hại trong thời gian session tồn tại.

### 9.3. Runner là một nơi lưu dấu credential

Rà soát self-hosted runner:

- Host nào đang Online/Offline? Ai quản lý và patch?
- Có private SSH key hoặc token bị để lại trên disk/Docker layers/host env không?
- Runner được gắn labels `env.prod`/`network.internal` có nhận PR chưa tin cậy không?
- Nhiều repositories cùng dùng workspace runner có chung filesystem/cache/network?
- Credential cũ có thể tồn tại trong cached images, logs, backups, `~/.m2/settings.xml` hay Docker config?
- Agent software/OS có cập nhật, logs được access control, kill switch và isolation phù hợp không?

**Tên label không phải quyền truy cập:** `runs-on` chỉ chọn runner có đủ labels; không phải deployment permission hoặc secret ACL. Đặc biệt Linux Shell/Windows/macOS Shell steps có thể chạy trực tiếp trên host, cần hiểu ranh giới tin cậy hơn là chỉ xem tên runner.

### 9.4. Không để token lọt vào các kênh phụ

~~~text
KHÔNG ĐƯỢC:
  printenv / env để debug toàn bộ variables trong logs.
  Đưa Authorization headers hoặc token vào PR comments/Jira tickets.
  Commit .env, private SSH keys, cloud credentials, unredacted settings.xml.
  Copy token vào Dockerfile ARG/ENV hoặc image layers.
  Upload token file vào Pipelines artifacts/cache.
  Gửi thông báo Slack/webhook chứa URL đính kèm credential.
  Để bot self-review và auto-merge bằng writer token không được kiểm soát.
~~~

Khi nghi đã lộ token, phải **revoke/rotate tại nguồn, tìm các bản sao và đánh giá hành động đã thực hiện**, không chỉ xóa dòng log. Với static credentials, cần kiểm soát logout/restore hosts; với short-lived credentials, cần xem lại các sessions vẫn hợp lệ theo provider.

Nguồn: [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/), [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/), [Atlassian — Integrate Pipelines with OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/).

## 10. Đánh giá quyền hiệu lực và blast radius

### 10.1. Quyền thật = nhiều điều kiện giao nhau

Để biết một integration thực sự có thể làm gì, cần đối chiếu:

~~~text
Danh tính và tài nguyên được gắn credential
  + Token scopes hoặc SSH key privilege
  + Repository/project/workspace access level
  + Branch restrictions / PR merge checks / deployment permissions
  + OAuth grants / admin app policies
  + Runner/network/cloud roles nếu có
  + Endpoint/tool/API operation cụ thể
  = Tập hành động có thể thực hiện trong ngữ cảnh đó
~~~

Đây là **mô hình phân tích rủi ro**, không phải phép toán chính thức của một API. Không có một bảng duy nhất chứa mọi điều kiện. Một SSH workspace key có write permission nhưng không được đi qua cùng các rule với OAuth app; mỗi loại phải được đánh giá theo tài liệu tương ứng.

### 10.2. So quyền yêu cầu với quyền thực tế

| Nhu cầu | Quyền nên kiểm tra | Quyền không nên cấp mặc định |
| --- | --- | --- |
| CI clone một repo để test | Repository SSH **read-only** key hoặc repository token read. | Workspace SSH write / workspace token write. |
| Bot đọc PR để tạo báo cáo nội bộ | Read repo/PR endpoints thực sự cần. | Repo delete/admin, pipeline variables, automatic merge. |
| Bot đăng comment vào PR | Scope/token cho comment endpoint, audit và idempotency. | Write source/push hoặc approval nếu không cần. |
| Package consumer trong repo khác | Read package theo tài khoản/service identity hợp lệ. | Writer token của publisher. |
| Release bot push Git tag | Repo write có kiểm soát, approved release flow. | Workspace-wide write/admin nếu chỉ một repo. |
| Webhook gửi event PR ra ngoài | Chỉ PR events, HTTPS, HMAC, receiver được duyệt. | Gửi mọi event/source tới vendor chưa thẩm định. |
| AI tóm tắt code nội bộ | Scope read tối thiểu + data owner/provider approval. | Arbitrary filesystem/network tools hoặc cloud deploy token. |
| Prod deployment | OIDC/cloud role đặc thù, deployment permission, approval. | Static credentials workspace-wide trong mọi PR step. |

**Read-only không đồng nghĩa “vô hại”**: Một token chỉ-read trên private repository vẫn có thể làm lộ mã nguồn, hợp đồng dữ liệu hoặc sơ đồ hệ thống. Đánh giá **confidentiality** và **integrity** riêng.

### 10.3. Chia vùng blast radius

| Kiểu kiểm soát | Lợi ích |
| --- | --- |
| **Một repo/token cho một tác vụ** | Giảm tác động khi một consumer bị chiếm. |
| **Tách bot identity khỏi nhân viên** | Dễ audit, rotate, offboard; tránh phụ thuộc account cá nhân. |
| **Tách read-only và writer credentials** | Không phải mọi script đọc code đều có quyền sửa. |
| **Tách staging/prod deployment** | Giảm lạm dụng production từ PR/test. |
| **Per-integration webhook secret** | Một receiver bị lộ không giả mạo được payload của mọi hooks khác. |
| **IP/network egress controls** | Hạn chế đường gửi dữ liệu ngoài ý muốn, nhưng phải biết cloud/provider IP thực. |
| **Short expiry + rotation** | Thu hẹp thời gian lạm dụng token; cần kiểm chứng old token invalid. |
| **Audit + deny controls** | Phát hiện và dừng thay đổi ngoài kế hoạch. |

### 10.4. Phát hiện tài sản “mồ côi”

Một integration được đánh dấu **Orphaned** khi owner nghỉ việc, repo đổi tên/di chuyển, external vendor hủy hợp đồng, runner không còn dùng, secret manager path không ai quản lý, webhook URL hết hạn hoặc OAuth consumer không rõ tác dụng.

**Không tự revoke hàng loạt ngay** nếu chưa biết dependency: token cũ có thể vẫn giúp production release hoạt động. Bước đúng là **đánh giá rủi ro → khoanh vùng/giảm quyền → đổi consumer → revoke có kiểm chứng**, trừ trường hợp sự cố khẩn cấp cần cô lập ngay để giảm thiệt hại.

Nguồn: [Atlassian — Repository-level access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/), [OAuth scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/), [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/).

## 11. Audit log và bằng chứng: sự kiện nào được ghi nhận?

### 11.1. Phân biệt hai nguồn audit

Theo Atlassian, Bitbucket Cloud có **workspace general audit log** trong **Workspace settings → Security → Audit log**, và các khả năng **organization-level audit/Insights** mở rộng qua Atlassian Guard/Enterprise phù hợp, khi workspace liên kết Atlassian organization.

| Nguồn | Đối tượng/quyền | Dùng để làm gì? | Giới hạn cần hiểu |
| --- | --- | --- | --- |
| **Workspace general audit log** | Workspace admin có quyền tương ứng. | Hoạt động quản trị workspace/repo, thay đổi quyền, keys/webhooks... khi event được ghi. | Không chứa **mọi** Git commit, API read, PR action; thời gian/loại event có hạn. |
| **Organization audit / Atlassian Guard** | Organization/site admin theo subscription/role. | Theo dõi sự kiện trên app/managed users, account token/app actions khi được hỗ trợ. | Phụ thuộc Guard/Enterprise, workspace association, retained period, claimed users. |
| **Git and PR history** | Repo UI/Git REST. | Commit SHA/author/pusher thông tin hỗ trợ, PR approvals/merge, branch refs. | Không tự chứng minh token nào còn lưu ở secret manager. |
| **Pipelines runs/logs** | Repo CI UI. | Ai/run nào đã thực thi, source SHA, stage/deployment, tool results. | Logs có thể thiếu identity người thật nếu service token; tránh lộ secret. |
| **Webhook delivery/receiver logs** | Bitbucket hook config và bên nhận. | Events, delivery state, HMAC failures, retries. | Không đảm bảo downstream processing/retention có thể quan sát từ Bitbucket. |
| **External app/cloud audit** | Vendor/IAM/secret manager. | Token usage, app API calls, cloud deployment/secrets. | Nằm ngoài Bitbucket; cần hợp đồng và quyền điều tra riêng. |

Atlassian nêu **workspace audit thường giữ hoạt động khoảng 30 ngày mặc định**, trong khi organization Guard audit có khả năng lưu lịch sử khác (ví dụ tối đa một năm theo chính sách/dịch vụ). **Đừng mặc định hai hệ audit cùng thời hạn hoặc cùng danh sách event.** Hãy kiểm tra UI và gói tại ngày đánh giá, xuất bằng chứng theo chính sách retention khi cần giữ lâu hơn.

### 11.2. Những event nên chú ý

Tùy khả năng rollout, danh sách Bitbucket audit events Atlassian mô tả có thể gồm:

- **Workspace/project/repository membership, permissions, group changes**.
- **Repository/project access key added/removed**.
- **Personal SSH key added/removed** và account security changes.
- **Webhook added/removed**; thay URL/event có thể cần đối chiếu change tickets vì audit list có thể chưa đầy đủ.
- **Branch restrictions, merge settings, default reviewers**.
- **User access granted/revoked to application**, app-related events khi được log.
- **Repository transferred/deleted**; chuyển repo có thể ảnh hưởng access tokens và secrets liên quan.

**Không suy 100% các event liệt kê đã có trong mọi workspace.** Atlassian ghi chú rollout từng phần và log **không chứa lịch sử Git chi tiết**. Nếu không thấy event, cần xem quyền, gói, retention và các nguồn evidence khác trước khi kết luận “không có thay đổi”.

### 11.3. Đọc “last accessed” của access token

Tài liệu Bitbucket REST authentication nêu Access tokens UI có thể hiển thị **name, created date, last accessed date và scopes**. Đây là tín hiệu hữu ích, nhưng cần hỏi:

1. Người audit có quyền xem đúng access token resource không?
2. Ngày giờ trong UI theo múi giờ nào?
3. Có service call không thường xuyên (quarterly release, disaster recovery) bị coi nhầm “unused”?
4. Có cache khác hoặc session do app giữ không?
5. “Last used” có bao phủ **Git SSH, REST, app flows và tất cả token type** không? Không được tự suy như vậy.

Nếu thiếu hoặc không tin cậy, đánh dấu **UNKNOWN — requires owner/receiver evidence**. Không xóa token production chỉ vì một trường UI trống.

### 11.4. Mẫu điều tra một action lạ

~~~text
Observed event: PR comment posted by "release-sync-access-token"
Repository: training-team/checkout-api
PR ID / source SHA: 57 / <full SHA>
Timestamp: 2026-12-15T09:30:00Z (example)
Resource token record: T-02
Token scope: pull request comment/write per exact token category
Expected use: only release note update after approved merge
Actual use: comment posted during unapproved PR
Corroboration: PR activity, bot service log, token last accessed
Owner: platform-ci
Decision: investigate / restrict / revoke after containment
Evidence: change ticket + authorized audit links, no token value
~~~

Một Bitbucket actor tên access token có thể là **resource token**, không phải một nhân viên đang đăng nhập. Muốn biết người/tiến trình nào kích hoạt, cần **CI/job/secret-store/receiver correlation**; không khẳng định audit Bitbucket một mình luôn cho biết “nhân viên A đã bấm nút”.

Nguồn: [Atlassian — Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/), [View audit log activities](https://support.atlassian.com/security-and-access-policies/docs/view-audit-log-activities/), [Bitbucket REST — Authentication](https://developer.atlassian.com/cloud/bitbucket/rest/).

## 12. Xây dựng lịch rà soát và chấm rủi ro

### 12.1. Chọn cadence theo tác động

Không có một lịch bắt buộc duy nhất cho mọi doanh nghiệp. Ví dụ policy nội bộ:

| Nhóm | Gợi ý tần suất **theo rủi ro** | Kích hoạt kiểm tra ngoài lịch |
| --- | --- | --- |
| Workspace write tokens/SSH keys, prod apps | **Hằng tháng**. | Owner nghỉ việc, nghi lộ key, đổi vendor, sau incident. |
| Repo/project writer tokens, PR bot, deployment hooks | **Mỗi quý** (hoặc thường hơn với dữ liệu nhạy cảm). | Token gần hết hạn, thay pipeline, chuyển repository. |
| Read-only keys/tokens trên private repos | **Mỗi quý**. | Build host nghỉ, repo chứa dữ liệu mới nhạy cảm. |
| OAuth/Marketplace apps có dữ liệu khách hàng | **Mỗi quý** và lúc renew hợp đồng. | Thay scopes, vendor/subprocessor/region, breach notice. |
| Webhooks/notification receivers | **Mỗi quý**. | URL đổi, HMAC lỗi, domain hết hạn, service ownership đổi. |
| Personal API/SSH keys | Theo **offboarding, lifecycle và security policy**. | Mất thiết bị, đổi vai trò, credential compromise. |

Tần suất trên là **khuyến nghị quản trị ví dụ**, không phải một yêu cầu cố định được Atlassian áp dụng cho mọi workspace. Tích hợp không thể revoke nhanh hoặc có quyền rộng cần đánh giá thường xuyên và gắn owner.

### 12.2. Risk matrix định tính

Đánh giá hai chiều:

**Khả năng bị lạm dụng:** Credential dài hạn, không có owner, host shared, secret xuất hiện trong logs, app chưa duyệt hoặc webhook URL không tin cậy.

**Tác động:** Đọc source private, ghi protected branches, thay CI variables, xóa repo, deploy production, leak PII hoặc tạo tác động liên workspace.

| Tình trạng | Tác động thấp | Tác động vừa | Tác động cao |
| --- | --- | --- | --- |
| **Khả năng thấp** | Low | Low/Medium | Medium |
| **Khả năng vừa** | Low/Medium | Medium | High |
| **Khả năng cao** | Medium | High | Critical |

**Đây là mô hình học tập**, không phải thang chấm CVSS/SOC2 chính thức. Trong doanh nghiệp, mapping/owner/threshold phải theo policy của tổ chức, và có thể thêm mức ảnh hưởng pháp lý/dữ liệu.

### 12.3. Quy tắc gợi ý cho quyết định

| Kết luận | Điều kiện và hành động |
| --- | --- |
| **KEEP** | Có owner, mục đích còn đúng, scope tối thiểu, expiry/rotation hợp lý, log đầy đủ. |
| **NARROW** | Quyền rộng hơn nhu cầu; tạo credential mới với scopes/role nhỏ hơn, chuyển consumer và revoke bản cũ. |
| **ROTATE** | Token/key đã đến hạn hoặc do policy, vẫn cần quyền cũ nhưng thay secret. |
| **REPLACE** | Loại credential không phù hợp, ví dụ personal API token dùng bot dài hạn; chuyển resource token/automation identity. |
| **REVOKE** | Không còn nhu cầu, owner xác nhận bỏ, hoặc incident cần chặn ngay. |
| **INVESTIGATE/BLOCK** | Không rõ owner/đường dữ liệu/quyền; cần security review trước khi thay đổi hoặc tiếp tục dùng. |

Một record có thể cần **nhiều hành động**: ví dụ trước tiên NARROW OAuth scope, sau đó ROTATE secret và thiết lập expiry; hoặc REPLACE workspace key bằng repository read-only key rồi REVOKE key cũ.

### 12.4. Các chỉ số governance hữu ích

| Chỉ số | Cách hiểu |
| --- | --- |
| % credentials có owner + purpose | Bao nhiêu tài sản có người chịu trách nhiệm và lý do tồn tại. |
| % tokens có expiry phù hợp policy | Không chỉ % token hết hạn; còn cần business continuity plan. |
| Số token write cấp workspace/project không cần thiết | Phản ánh blast radius tiềm năng. |
| Số SSH workspace keys chưa có review | Cần đánh giá cao vì có thể write rộng. |
| Số webhooks không có HMAC validation được xác minh | HMAC receiver controls chưa đầy đủ. |
| Số OAuth apps chưa có vendor/data owner review | Data exfil/integration policy risk. |
| Median time to revoke after offboarding | Khả năng thu hồi kịp thời. |
| % rotations có test cả new credential và old invalid | Khả năng chuyển đổi thực sự, không chỉ bấm Rotate. |
| Số exceptions và ngày hết hạn | Tránh ngoại lệ “tạm thời” trở thành mặc định. |

Không tối ưu bằng cách xóa mọi token cho đẹp KPI: governance tốt là **giảm quyền dư thừa và vẫn giữ dịch vụ hoạt động an toàn**, có bằng chứng sự thay đổi.

## 13. Quy trình offboarding và thay đổi chủ sở hữu integration

### 13.1. Khi nhân viên rời nhóm

Một nhân viên có thể sở hữu **personal SSH key, Atlassian API token**, OAuth consent, local Git credentials, cloud key và session ở bên thứ ba. Việc vô hiệu hóa quyền Bitbucket account là cần thiết nhưng **không thay thế kiểm kê credential và integration dependencies**, nhất là khi bot dùng personal token của người đó.

Runbook gợi ý:

1. **Nhận thông báo offboarding** theo quy trình HR/IT, xác nhận thời điểm cắt quyền.
2. **Liệt kê account resources** qua owner/admin hợp lệ: personal SSH keys, API tokens, OAuth grants, repo/project/workspace admin rights.
3. **Tìm CI/bot sử dụng token cá nhân** qua secret manager references, job configuration và logs metadata, không trích xuất giá trị.
4. **Chuẩn bị thay thế** bằng dedicated service identity hoặc resource-scoped access token trong phạm vi cần thiết.
5. **Chuyển consumers có kiểm thử**, xác nhận vẫn clone/PR notification/deploy đúng policy.
6. **Revoke** token/key/consent cũ và vô hiệu hóa account access theo thời điểm đã duyệt.
7. **Kiểm tra old credentials không còn hoạt động** bằng test được phê duyệt/logs, sau đó rà soát access histories.
8. **Cập nhật owners**, inventory, vendor contacts, documentation và change ticket.

Nếu account có nghi ngờ compromise, **ưu tiên cô lập ngay** thay vì chờ handover hoàn hảo. Khi không có quyền kiểm tra personal tokens của người khác, báo kênh IT/identity admin, không yêu cầu nhân viên gửi cho bạn token bí mật.

### 13.2. Khi chuyển repository/project/workspace

Repository transfer/rename có thể ảnh hưởng:

- Resource access tokens bị revoke hoặc thay hiệu lực theo hành động chuyển, như tài liệu REST nêu với repo tokens chuyển workspace.
- SSH access key scope, workspace SSH key, group/repo permissions.
- Webhook URLs, receiver allowlist và trust danh tính repository trong payload.
- OAuth app scope, linked workspace/org và callback.
- Pipelines variables, cloud OIDC issuer/audience/subject, secret manager references.
- PR statuses, branch restrictions, build/release jobs và artifact storage.

**Không đánh đồng “Git remote đổi URL” với “mọi integration vẫn bình thường”.** Khi chuyển workspace, lập **dependency map** trước, kiểm tra credentials mới và xem cloud-side trust policies có cần cập nhật. Không dùng lại token workspace cũ cho repo đã chuyển khi nó không còn thuộc phạm vi được phép.

### 13.3. Khi kết thúc hợp đồng với vendor

1. Liệt kê **OAuth installations, webhook endpoints, API/access tokens và dữ liệu đã gửi** cho vendor.
2. Chốt thời điểm ngừng đồng bộ và backup/export data hợp lệ theo hợp đồng.
3. Gỡ/disable app/grants theo loại connector, revoke tokens, xóa webhook hoặc đổi URL.
4. Kiểm tra **vendor data retention/deletion commitments** và yêu cầu bằng chứng khi cần.
5. Thử lại các quy trình còn lại để phát hiện dependency ngầm.
6. Ghi trạng thái cuối và owner của dữ liệu chưa thể xóa ngay (legal hold, retention).

**Gỡ app không tự xóa mọi bản sao dữ liệu** mà nó đã xử lý bên ngoài Bitbucket. Điều khoản data retention/erasure của vendor và subprocessors cần được kiểm tra riêng.

## 14. Ứng phó khi token, key hoặc webhook secret bị lộ

### 14.1. Nhận diện tín hiệu nguy hiểm

- CI log hiện nguyên `Authorization: Bearer ...`, Basic credential hoặc secret đã được biến đổi.
- Repo có commit chứa `.env`, SSH private key, access token hoặc webhook secret.
- Access token actor bất ngờ push/comment/merge vào thời điểm không có job hợp lệ.
- Workspace SSH key xuất hiện trên host không do IT quản lý.
- Webhook gửi payload tới URL/domain lạ hoặc receiver bị thay chủ.
- OAuth app tự mở scope mới, truy cập dữ liệu vượt mục đích hoặc vendor báo incident.
- Nhiều token không owner, không expiry, không biết consumers nhưng có quyền repo/write.

**Đừng dán token thật vào ticket/Slack để hỏi “đây có phải token không?”.** Dùng secret scanning/security channel và metadata tối thiểu; nếu cần forensic, có quy trình bảo toàn bằng chứng riêng.

### 14.2. Quy trình tám bước

1. **Kích hoạt incident response:** Xác định severity, owner và channel riêng có kiểm soát; ghi nguồn phát hiện, thời gian, credential type, phạm vi.
2. **Cô lập:** Dừng pipeline/app/webhook receiver bị chiếm, giới hạn bot/host/network khi cần, không chạy thêm scripts với secret.
3. **Thu hồi tại nguồn:** Revoke token/SSH public key registration/OAuth grant hoặc thay webhook secret theo hướng dẫn từng loại. Với sự cố nghiêm trọng, **không chỉ rotate access token với grace period** nếu old token vẫn còn hoạt động.
4. **Đổi credential và khôi phục:** Tạo scoped replacement, cập nhật secret store/consumers, kiểm tra chức năng được phép hoạt động.
5. **Đánh giá ảnh hưởng:** Audit API/Git push/PR/comments/variables/deploy, IP/actor, source SHA, external logs, artifacts, backups và vendor deliveries.
6. **Xử lý bản sao:** Gỡ secrets khỏi logs/artifacts và Git history theo policy, liên hệ downstream owners/provider; nhớ rằng xóa UI không tự thu hồi credential đã lộ.
7. **Khắc phục nguyên nhân:** Thiết kế quyền tối thiểu, expiry/rotation, branch restrictions, webhook HMAC, app data policy, CI/runner isolation.
8. **Hậu kiểm:** Timeline, quyền bị ảnh hưởng, evidence, customer/regulatory notifications nếu phải làm, follow-up owner và deadline.

**Không nhầm cleanup với containment:** Xóa commit chứa token không làm token tự hết hiệu lực. Nếu token cũ dùng được, ưu tiên **revoke/deny** tại nhà cung cấp. Tương tự, thay URL webhook không tự thu hồi access token riêng mà receiver cũ đang giữ.

### 14.3. Chọn hành động theo loại sự cố

| Credential/tài sản | Cô lập/thu hồi chính | Cần kiểm tra thêm |
| --- | --- | --- |
| **Atlassian API token** | Revoke trong account token management, thay bằng token scoped mới. | Apps/scripts/user rights, logs, workspace restriction, account access. |
| **Repo/project/workspace access token** | Revoke hoặc rotate theo độ khẩn; nếu cần giảm scopes, tạo token thay thế. | Các consumers, 30-minute rotation overlap, repo transfer. |
| **SSH personal/access key** | Xóa public key registration ở tất cả nơi đã cấp, thay key pair. | Host có private key, quyền write ở workspace level, Git push events. |
| **Webhook signing secret** | Đổi secret sender/receiver đồng bộ hoặc disable hook ngay khi cần. | HMAC errors, replay/duplicates, receiver credentials và payload leaked. |
| **OAuth consumer/app** | Revoke grants/uninstall/disconnect đúng loại, rotate client secret nếu phù hợp. | Refresh tokens/sessions, vendor data store, app-created webhooks. |
| **Pipelines/cloud credential** | Revoke external secret/role/session theo provider, dừng jobs/runner. | Artifacts/cache/logs, cloud audit và quyền deployment. |

### 14.4. Không tạo “tổn thất thứ hai” khi khắc phục

Một hành động revoke thiếu inventory có thể phá vỡ production release, nhưng **trì hoãn revoke credential đã lộ** cũng tăng thiệt hại. Quyết định phải do incident commander/security owner cân bằng **ưu tiên cô lập** và **phương án thay thế**. Đối với dịch vụ quan trọng, nên chuẩn bị **break-glass procedure được phê duyệt, có audit và TTL**, không giữ một workspace admin token vĩnh viễn trong tài liệu công khai.

## 15. Case study: workspace có 4 đường truy cập bị bỏ quên

### 15.1. Tình huống giả định

Nhóm `training-team` có repository `checkout-api`:

~~~text
T-OLD: Personal Atlassian API token của developer đã chuyển công tác.
K-BUILD: Workspace SSH access key nằm trong VM runner cũ.
W-AI: Webhook PR update tới https://review-vendor.example.invalid/hook.
A-APP: OAuth app "PR Helper Legacy" có quyền đọc + comment trên nhiều repos.
Repo chứa source private, PR discussions và CI metadata.
Owner mới chưa biết cả 4 còn hoạt động hay không.
~~~

**Không đủ bằng chứng để kết luận** T-OLD đã bị lạm dụng, W-AI đã leak data hoặc A-APP là phần mềm độc hại. Đây là các **risk indicators cần điều tra**, không phải cáo buộc đã xảy ra.

### 15.2. Phân tích theo tài sản

| Asset | Câu hỏi xác minh | Quyết định có điều kiện |
| --- | --- | --- |
| **T-OLD** | Scope gì? App/CI nào còn dùng? Account còn quyền? Có expiry/last accessed? | Thay bằng resource-scoped service credential, revoke personal token theo offboarding. |
| **K-BUILD** | Workspace key có write không? VM cũ có còn private key? Repos nào bị ảnh hưởng? | Ưu tiên thay key workspace bằng repository read-only key khi chỉ clone; điều tra trước khi mở network/host. |
| **W-AI** | HMAC có bật? Receiver owner/vendor approved? Payload có PII/secrets? | Đánh giá data owner/contract và delivery; disable hoặc thay receiver/secret nếu không hợp lệ. |
| **A-APP** | Consent/scopes, callback, vendor data retention, permission writes? | Narrow/remove grants, thay bằng app hiện hành hoặc uninstall khi business owner chấp thuận. |

### 15.3. Hai kết quả sai cần tránh

**Sai 1:** “Tất cả thứ có tên access key đều chỉ-read.” Trong case này, **workspace SSH key có thể write**, nên rủi ro cao hơn repo read-only deploy key.

**Sai 2:** “Chỉ cần rotate token thì xong.” Token cũ có thể còn hợp lệ trong **grace window**, VM vẫn giữ SSH private key, webhook vẫn gửi PR metadata, OAuth app vẫn có grant. Một loại credential không giải quyết ba luồng còn lại.

### 15.4. Quy trình phối hợp nhóm

1. Security lead lập incident/risk register và xác nhận owner cho từng asset.
2. Repo owner kiểm tra branch restrictions/merge checks, PR history và CI consumer.
3. Platform lead rà soát access tokens, SSH keys và runner hosts; lập kế hoạch thay có kiểm chứng.
4. Data owner/vendor manager xem webhook/app data flows và retention.
5. IT/identity admin rà soát user offboarding, API token/consent và external access.
6. Nhóm thực hiện thay đổi qua change approval, không ghi secret vào ticket.
7. Auditor đối chiếu **đã thu hồi đúng credential**, không chỉ “nút Rotate đã bấm”.
8. Báo cáo residual risks, exceptions, owner và ngày kiểm lại.

### 15.5. Kết quả đầu ra mong đợi

~~~text
Asset count: 4
Owners verified: 4/4
Scopes and affected repos mapped: 4/4
Secret values copied into inventory: 0
Webhooks with HMAC verified: ... / ...
Public SSH fingerprints recorded: ... / ...
Unauthorized workspace-write credentials remaining: ...
Old-token invalidation evidence: ...
Replaced integrations smoke tests: ...
PR latest-SHA and build checks: ...
Residual risk / exception approvals: ...
~~~

Các số `4/4` là **mục tiêu kiểm kê trong case giả**, không phải kết quả thực tế đã đo. Nếu thông tin thiếu, ghi `UNKNOWN`/`NOT RUN` thay vì điền `PASS` theo giả định.

## 16. Bài thực hành: kiểm kê và đánh giá một repository lab

### 16.1. Mục tiêu và quy tắc an toàn

Giả sử nhóm có quyền xem cấu hình ở:

~~~text
Workspace: training-team
Project: checkout-platform
Repository: checkout-api-governance-lab
Owner: platform-learning
Purpose: học kiểm kê credential, webhook và app
Data: mã và payload giả, không có PII hay secrets thật
Expected changes: NONE — review only
~~~

**Không bắt buộc có quyền Admin** để hiểu bài. Nếu không thể truy cập menu token/key/hook, chỉ điền metadata được phép xem và đánh dấu `NOT RUN — insufficient permissions`. **Không tự tạo** access token, SSH key, OAuth consumer hoặc webhook trên repository thật chỉ để điền bảng, và không yêu cầu người khác gửi token/private key cho mình.

**Tuyệt đối không làm trong lab:** Revoke credential đang chạy production, tắt webhook khách hàng, thay URL nhận sự kiện thật, gửi source private tới một endpoint ngoài, in `Authorization` header hoặc push test commit vào protected branch.

### 16.2. Phần A — Phác họa bề mặt truy cập

1. Xác định workspace, project, repository, người chịu trách nhiệm và mức nhạy cảm của mã/dữ liệu.
2. Liệt kê **các đường inbound**: user API token (chỉ qua owner), resource access token, SSH keys, OAuth app.
3. Liệt kê **các đường outbound**: webhook, Marketplace/AI app, CI notifications, external registries hoặc cloud deploy.
4. Phân biệt điều gì có thể thấy tại repo/project/workspace UI và điều gì ở personal/org/vendor settings.
5. Vẽ một sơ đồ tương tự phần 2, chỉ dùng **asset IDs** không chứa secret.

**Câu hỏi bắt buộc:** Một repository access key và workspace SSH key khác nhau về quyền như thế nào? Một webhook secret và resource access token phục vụ hai vai trò gì?

### 16.3. Phần B — Inventory token theo cấp

Trong đúng menu UI được cấp quyền:

| Asset ID | Type | Scope | Rights | Owner | Expiry | Last used evidence | Action |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `T-LAB-1` | Repo access token | Repo lab | Read | platform-learning | giả định 30 ngày | UI metadata/unknown | KEEP/ROTATE |
| `T-LAB-2` | Workspace token | Workspace | Write | unknown | unknown | unknown | INVESTIGATE |
| `T-LAB-3` | Atlassian API token | User | Read API | developer-owner | theo account | owner review | REPLACE nếu bot |

Các dòng này là **mẫu dự kiến**, không có token thật. Với mỗi token:

1. Kiểm tra source owner và scopes theo loại token.
2. So quyền với use case: clone, comment, push, deployment, API read.
3. Ghi **expiry/last accessed nếu nhìn thấy**; nếu không có, ghi UNKNOWN.
4. Với repository/project/workspace access token, biết nơi UI **Rotate/Revoke** nhưng **không bấm**.
5. Giải thích tại sao xoay token có thể để old credential dùng tới 30 phút; lúc incident nên quyết định khác.
6. Với app passwords, ghi chú **đã disabled 09/06/2026**; không hướng dẫn tạo app password.

**Bài kiểm tra nhận thức:** Một app của team chỉ đọc repo `checkout-api` nhưng đang dùng workspace token có Write trên mọi repo. Đề xuất **repository access token chỉ-read** và lộ trình chuyển đổi, không khẳng định “có sẵn token cấp workspace nên cứ dùng”.

### 16.4. Phần C — Inventory SSH keys bằng public metadata

1. Vào **Repository settings → Access keys** (nếu có quyền).
2. Ghi label/public-key fingerprint và owner/host giả định của từng key.
3. Kiểm tra các keys ở project/workspace/personal account bằng owner tương ứng; không tự đọc private key.
4. Tạo bảng **Read-only? / Write possible?**:

| Loại key | Kỳ vọng | Lý do |
| --- | --- | --- |
| Repository SSH access key | **Read-only.** | Chỉ clone/pull repo gắn key. |
| Project SSH access key | **Read-only.** | Chỉ clone/pull các repos thuộc project. |
| Workspace SSH key | **Read/Write.** | Có thể push vào repos workspace theo quyền/tài liệu Cloud. |
| Personal SSH key | Theo quyền user. | Key dùng xác thực user, quyền phụ thuộc repo/policy. |

5. Nếu có public key **thật nhưng được phép công bố fingerprint**, có thể xác minh bằng `ssh-keygen -lf PATH_TO_PUBLIC_KEY.pub` trên host được quản lý. Không chạy lệnh đọc private key.
6. Đề xuất giải pháp cho một VM CI chỉ cần pull: chuyển từ workspace write key sang repository/project read-only key.

### 16.5. Phần D — Rà soát webhook và HMAC theo cách an toàn

Tạo một record giả:

~~~text
Webhook ID: W-LAB-1
Source event: pullrequest:updated
Destination: https://hooks.example.invalid/bitbucket/pr
Data category: synthetic PR metadata
Receiver owner: quality-gate-team
HMAC secret: configured? YES/NO/UNKNOWN (never record value)
Receiver validates X-Hub-Signature: PASS/FAIL/NOT RUN
Idempotency: repo + PR ID + source SHA + action type
Expected downstream API action: read or approved PR comment only
Decision: KEEP / NARROW EVENTS / REPLACE / DISABLE (approval required)
~~~

1. Kiểm tra URL/owner/event types trong UI nếu có quyền; không copy secret.
2. Đánh giá payload chứa gì, có đi tới vendor/AI/notification channel không.
3. **Trên giấy**, chỉ ra receiver phải verify `X-Hub-Signature` dựa vào raw body trước xử lý.
4. Nếu lab có receiver sandbox được phép, dùng **secret giả** và raw body giả để thử **signature valid / invalid**; không gửi webhook production.
5. Thảo luận **duplicate events** và source SHA đổi; tránh đăng cùng comment nhiều lần.

Một webhook trả `HTTP 200` **không đủ bằng chứng** rằng HMAC được kiểm tra hoặc data policy đúng. Muốn chấm PASS, cần xem receiver code/test logs của **lab**.

### 16.6. Phần E — Rà soát OAuth/Marketplace và dữ liệu đi ra ngoài

Với app giả `PR Summary Helper`:

~~~text
Purpose: summarize pull request changes.
Desired scope: read a single lab repo / selected diff.
Actual scope: OAuth app can see multiple repositories.
Destination: approved provider? UNKNOWN.
Data retention: UNKNOWN.
Write actions: post comments? YES.
Owner: product-quality team.
~~~

Người học thực hiện:

1. Đề xuất **quyền tối thiểu** và cách chọn repo/data scope thay cho toàn workspace.
2. Phân biệt **OAuth consumer registration**, **user grant**, **installed app** và **vendor data storage**.
3. Xác định điểm cần data owner/security review: source private/PII, AI training/retention, callback URI và external MCP endpoints.
4. Nếu yêu cầu **chỉ phân tích**, đề xuất **read-only gateway/tool allowlist** chặn comment/merge thực sự, không tin tên scope.
5. Viết **uninstall/revoke + data deletion plan** nhưng không thực thi trên app thật.

### 16.7. Phần F — Xếp loại, lập kế hoạch thay đổi và bằng chứng

Mỗi nhóm đánh giá:

| Asset | Likelihood | Impact | Risk | Quyết định | Người phê duyệt |
| --- | --- | --- | --- | --- | --- |
| `T-LAB-1` | Low | Low | Low | KEEP, review expiry | Repo owner |
| `T-LAB-2` | Medium | High | High | NARROW/REPLACE, then REVOKE | Workspace/security owner |
| `K-VM-1` | High nếu host cũ unmanaged | High | Critical candidate | Incident/investigate, replace | Security/platform lead |
| `W-LAB-1` | Unknown | Medium | INVESTIGATE | Verify HMAC and vendor | Data owner |
| `A-LAB-1` | Medium | High | High | Narrow app data/scopes | App/security owner |

Không gán mức rủi ro “High” cho hệ thống thật khi chưa có evidence; bảng là **bài tập mô phỏng**. Với `UNKNOWN`, cần deadline/owner để xác minh thay vì mặc định Low.

### 16.8. Phần G — Mô phỏng rotation và offboarding

**Trên giấy hoặc môi trường lab được quản trị**:

1. Vẽ dependency graph: token → secret store → build server/Pipelines → Bitbucket API → external notification.
2. Chọn **token có scopes đúng nhưng sắp hết hạn**: mô tả Rotate, cập nhật consumer, test secret mới và chờ old token invalid.
3. Chọn **token có scopes quá rộng**: mô tả tạo scoped replacement và revoke cũ; Rotate **không tự thu hẹp scopes**.
4. Chọn **SSH private key nghi lộ**: mô tả gỡ public key ở mọi scope, tạo key pair mới, kiểm tra clone và audit.
5. Chọn **người rời nhóm**: đối chiếu API token, personal SSH, OAuth consent và bot jobs liên quan.
6. Xác định cách tiếp tục release an toàn nếu credential bị thu hồi đột xuất.

Không chạy negative test với credential thật bị thu hồi hoặc yêu cầu user cung cấp token để “xác minh”. Có thể trình bày **expected result** và ghi `EXPECTED ONLY`.

### 16.9. Mẫu báo cáo bài thực hành

~~~text
Workspace / project / repository: ...
Assessment date/time and reviewer: ...
Business/data owners: ...
Sensitive data classification: public / internal / restricted
Number of inventory records by type: ...
Atlassian API tokens reviewed with owner: ... / NOT RUN
Legacy app password references found: ... / UNKNOWN
Repo/project/workspace access tokens: ...
Access token scopes/expiry/last-accessed: ... / UNKNOWN
Repo/project/personal/workspace SSH keys: ...
Workspace write-capable SSH keys reviewed: ... / NOT RUN
Webhook URLs/events/HMAC receiver validation: ...
OAuth consumers/authorized apps/Marketplace data review: ...
Pipelines/runner/cloud secret dependencies mapped: ...
Audit sources checked and retention limits: ...
Critical/High/Medium/Low findings: ...
Decisions KEEP/NARROW/ROTATE/REPLACE/REVOKE/INVESTIGATE: ...
Change approval tickets and responsible owners: ...
New credential positive test: PASS / FAIL / EXPECTED ONLY / NOT RUN
Old credential invalid test: PASS / FAIL / EXPECTED ONLY / NOT RUN
Data sent outside approved scope: YES / NO / UNKNOWN
Secrets recorded in report: 0
Outstanding exceptions/expiry and next review date: ...
Final outcome: inventory complete / remediation pending / blocked
~~~

### 16.10. Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Phân loại đúng** | Không nhầm user API token, resource access token, SSH access key, OAuth và webhook secret. |
| **Đúng blast radius** | Nhận ra workspace SSH key có write capability, repo/project keys read-only. |
| **Đúng vòng đời** | Biết Rotate khác Revoke và cơ chế 30-minute overlap. |
| **Quyền hiệu lực** | Đối chiếu scopes, repo/project/workspace scope, actor, CI/branch constraints. |
| **Dữ liệu** | Rà soát webhook/AI/Marketplace destination và vendor retention. |
| **Audit** | Có evidence nguồn và thừa nhận hạn chế sự kiện/retention. |
| **Không tiết lộ secret** | Inventory chỉ có tên, scope, fingerprint/metadata và owner. |
| **Change control** | Có quyết định, approval, rollback, owner và test xác minh. |
| **Trung thực** | Ghi `UNKNOWN`/`NOT RUN`/`EXPECTED ONLY` nếu chưa thực hiện. |

## 17. Xử lý sự cố và hiểu sai thường gặp

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| CI Basic auth thất bại sau 09/06/2026 | Dùng **app password cũ đã vô hiệu hóa**. | Chuyển sang scoped Atlassian API token hoặc resource access token phù hợp. |
| REST API dùng API token bị 401 | Dùng Bitbucket username thay **Atlassian email**, thiếu scope/token expired. | Kiểm tra đúng auth scheme, expiry và endpoint scopes; không in token. |
| Token tồn tại trong UI nhưng bot bị 403 | Scope, resource boundary hoặc repo permissions không phù hợp. | Xem category token và đúng API method; không tăng Admin bừa bãi. |
| Repository access token không đọc repo khác | Token bị giới hạn repository. | Cấp quyền đúng nhu cầu hoặc thiết kế service identity khác có kiểm soát. |
| Không thấy Project/Workspace access tokens | **Premium**, thiếu admin role hoặc chưa có feature. | Kiểm tra entitlement và phạm vi quản trị. |
| Token mới rotate nhưng token cũ vẫn gọi API được | Rotate có **grace period** tối đa khoảng 30 phút. | Xem thời điểm, revoke/deny nếu là compromise, test sau cutoff. |
| Muốn giảm scope bằng Rotate | Rotate giữ scope của token, chỉ làm mới secret/expiry. | Tạo token thay thế scopes nhỏ hơn, cập nhật consumers rồi revoke cũ. |
| Token đã revoked nhưng PR comment còn tồn tại | Revoke chặn các call tương lai, không xóa nội dung đã tạo. | Audit và cleanup PR theo quy trình nếu nội dung sai; không suy revoke xóa history. |
| Repo access key có thể clone nhưng không push | Repository SSH access key **read-only**. | Đây là đúng thiết kế; chỉ dùng writer identity nếu workflow thật cần và được duyệt. |
| Workspace SSH key vẫn push được | Workspace-level key có write capability. | Không xem là deploy key chỉ-read; đánh giá/restrict/chuyển key. |
| SSH key không thấy trong repository Users list | Access key không phải nhân viên có user permission. | Kiểm inventory SSH/access key riêng. |
| Một private key bị lộ nhưng chỉ gỡ ở một repo | Public key có thể đăng ký ở **nhiều repos/projects/workspace**. | Tìm mọi nơi đăng ký, thu hồi tất cả, rotate trên host. |
| Webhook trả 200 nhưng fake event được xử lý | Receiver không verify HMAC hoặc logic allowlist yếu. | Implement raw-body HMAC, event/repo validation, idempotency. |
| Webhook HMAC luôn sai | Sender/receiver secret lệch hoặc parse/serialize body làm đổi bytes. | So raw body và header format, không tắt check. |
| Webhook cùng PR làm bot đăng nhiều comments | Multiple deliveries/retries/duplicate subscriptions. | Dedup theo repo+PR+SHA+action, giới hạn retries. |
| Webhook URL trỏ domain không rõ chủ | Vendor nghỉ, domain đổi owner hoặc không có data review. | Dừng/điều tra theo severity, xác minh ownership và dữ liệu đã gửi. |
| OAuth app có scope Read nhưng vẫn tác động PR | Token category/endpoint có side effects hoặc app dùng credential khác. | Kiểm method/tool list, chặn write server-side và test âm tính. |
| Marketplace app gỡ rồi nhưng vẫn thấy webhook/token | Tích hợp có **nhiều credential/receiver** độc lập. | Inventory và revoke từng loại, kiểm tra vendor data. |
| Không thấy audit event dù thay đổi đã xảy ra | Audit period/gói/event rollout/quyền không đầy đủ. | Xem General vs Guard, Git/CI/receiver logs và change tickets. |
| Last accessed hiển thị lâu trước nhưng job định kỳ vẫn cần | Service chạy hiếm hoặc timestamp không bao phủ đường dùng. | Xác minh owner/schedule trước khi revoke. |
| Repo được chuyển workspace rồi CI clone lỗi | Repo token scope/SSH keys/webhooks/OIDC trust/remote URL bị ảnh hưởng. | Rà soát mọi dependency sau transfer, không chỉ Git remote. |
| Token không lộ trong log nhưng job đáng ngờ vẫn đọc data | Masking che output, không chặn process sử dụng secret. | Kiểm scope, script, egress, runner và audit thực tế. |
| AI app yêu cầu Workspace Admin chỉ để tóm tắt PR | Quyền có thể quá rộng hoặc provider không hỗ trợ scope nhỏ. | Xem alternative read-only gateway/connector; không cấp nếu policy không đạt. |
| Token đã thu hồi nhưng bản sao vẫn trên VM | Revoke API không xóa file/secret backup. | Secret hygiene, xóa bản sao được kiểm soát, audit compromised host. |

### 17.1. Thứ tự phân tích khi một integration ngừng hoạt động

1. **Identity:** Bot dùng user API token, resource access token, SSH key, OAuth hay webhook?
2. **Lifecycle:** Credential có hết hạn/revoke/rotate, actor/user đã offboard không?
3. **Scope:** Repo/project/workspace/branch nào; endpoint/API action nào?
4. **Transport:** HTTPS Basic/Bearer/OAuth, SSH remote, TLS/certificate hoặc webhook HMAC?
5. **Source data:** Repo transfer, PR source SHA, event type, external receiver URL đã đổi?
6. **Logs:** Bitbucket audit, Git/PR, Pipelines, vendor/cloud, receiver metadata nào chứng minh giả thuyết?
7. **Change:** Có thể khắc phục bằng credential nhỏ hơn, config sửa đúng hay cần app/vendor change?
8. **Security:** Tránh “sửa” bằng cách tắt SSL verification, HMAC, branch restrictions hoặc cấp admin vĩnh viễn.

### 17.2. Phân biệt 401/403/404

- **401 Unauthorized:** Credential không được chấp nhận, sai auth scheme, hết hạn hoặc token không hợp lệ.
- **403 Forbidden:** Actor đã xác thực nhưng thiếu quyền/scope/policy, hoặc tài nguyên/đường truy cập bị chặn.
- **404 Not Found:** Path/resource không tồn tại, sai workspace slug/repo ID, hoặc hệ thống **che giấu sự tồn tại** vì không có quyền đọc.

Đó là **hướng chẩn đoán tổng quát**, không phải quy tắc tuyệt đối cho mọi endpoint. Phải đọc mã lỗi/response metadata thực tế, không vội tạo token quyền rộng khi gặp 404.

## 18. Checklist vận hành cho quản trị Bitbucket Cloud

- [ ] Inventory bao phủ **user API tokens, resource access tokens, personal/SSH access keys, webhooks, OAuth/apps và Pipelines secrets**.
- [ ] Mỗi asset có **owner, purpose, repo/project/workspace, effective scopes, expiry, evidence và ngày rà soát**.
- [ ] Không ghi **giá trị** token/private key/webhook secret/OAuth client secret vào bảng hoặc screenshot.
- [ ] Không còn quy trình dựa vào **Bitbucket app passwords đã ngừng hoạt động 09/06/2026**.
- [ ] Với API token, đã xác định user owner, workspace restriction và khả năng offboarding.
- [ ] Với access tokens, đã chọn cấp nhỏ nhất; giới hạn expiry và lên lịch rotation.
- [ ] Biết rotate có **khoảng chuyển tiếp token cũ**, có test old invalid khi phù hợp.
- [ ] Không đánh đồng **repository/project SSH read-only keys** với **workspace SSH write-capable key**.
- [ ] Mọi SSH private key có host/owner, public fingerprint, nguồn đăng ký và khả năng revoke.
- [ ] Webhooks có **URL HTTPS hợp lệ, events tối thiểu, HMAC validation thật ở receiver** và idempotency.
- [ ] Webhook payload/data transfer được data owner phê duyệt; không gửi private code/PII ngoài policy.
- [ ] OAuth consumers/callbacks, user grants và Marketplace/AI connectors đã được rà soát riêng.
- [ ] Third-party app có vendor/security owner, scopes theo API thật, retention/region/contract và exit plan.
- [ ] Pipelines variables, deployments, runner/CI logs, Docker layers và cloud roles đã được đối chiếu.
- [ ] Không dùng token workspace write/admin cho tác vụ đọc một repo hoặc chỉ gửi notification.
- [ ] Protected branches, merge checks và deployment permissions được giữ nguyên; không dùng bot self-approval.
- [ ] Có **General audit/Guard** theo tính năng/gói, biết retention và coverage giới hạn.
- [ ] Mọi thay đổi rotate/revoke/narrow/disable có change approval, rollback, positive/negative verification.
- [ ] Offboarding gồm personal tokens/SSH, OAuth grants, bot consumers và service identity migration.
- [ ] Credential compromise có **incident runbook**, khả năng revoke ngay và đánh giá tác động ngoài Bitbucket.
- [ ] Exceptions được gán owner và expiry rõ, không mặc định “đang dùng nên miễn kiểm”.
- [ ] Đã thử quy trình trên **repo lab** không có secrets thật và ghi `NOT RUN` nơi thiếu quyền.

## 19. Ghi nhớ

- Quản trị Bitbucket Cloud không dừng ở **user/group permissions**; token, SSH key, webhook, OAuth app, CI và vendor đều có thể tạo **đường truy cập hoặc luồng dữ liệu riêng**.
- **Atlassian API token** gắn người dùng; **repository/project/workspace access token** gắn tài nguyên và có scope tương ứng. App passwords Bitbucket cũ đã bị vô hiệu hóa từ **09/06/2026**.
- **Repository/project SSH access keys chỉ-read**, nhưng **workspace SSH keys có thể read/write nhiều repo**. Đây là khác biệt quan trọng trong risk assessment.
- **Webhook là đường gửi dữ liệu ra ngoài**; signing secret/HMAC giúp xác thực delivery nhưng không thay TLS, payload minimization, event allowlist, idempotency hoặc vendor data policy.
- **OAuth consumer/Marketplace/MCP/AI app** phải được đánh giá về scopes, actual tools/side effects, consent, callback, vendor handling, retention, data residency và khả năng gỡ.
- **Access token Rotate** cập nhật giá trị secret/expiry, không tự thu hẹp scopes; old token có thể còn thời gian hiệu lực tối đa **30 phút** theo cơ chế chuyển tiếp. Khi sự cố lộ credential, cần xử lý revoke/deny ngay theo severity.
- **Audit log không có mọi sự kiện**. Đối chiếu Workspace General, org Guard, Git/PR, Pipelines, webhook receiver và vendor/cloud audit, biết giới hạn retention/rollout.
- **Không lưu secret trong inventory**: chỉ metadata, fingerprint, quyền, owner, expiry, nguồn evidence, quyết định và change ticket.
- **Least privilege + rotation + offboarding + incident response** phải được kiểm chứng bằng trạng thái thực, không chỉ bằng screenshot token đã tạo hay nút Revoke đã bấm.
- Bài lab an toàn là **kiểm kê, so quyền, đánh giá data flow và đề xuất thay đổi có owner**, không can thiệp production nếu chưa được phê duyệt.

## Tài liệu tham khảo chính thức

- [Atlassian — API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens)
- [Atlassian — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/)
- [Atlassian — App password retirement and revocation](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/)
- [Atlassian — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/)
- [Atlassian — Repository access tokens](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-tokens/)
- [Atlassian — Project access tokens](https://support.atlassian.com/bitbucket-cloud/docs/project-access-tokens/)
- [Atlassian — Workspace access tokens](https://support.atlassian.com/bitbucket-cloud/docs/workspace-access-tokens/)
- [Atlassian — Create a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-access-token/)
- [Atlassian — Rotate a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/)
- [Atlassian — Rotate a project access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-project/)
- [Atlassian — Rotate a workspace access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-workspace/)
- [Atlassian — Require access token expiry](https://support.atlassian.com/bitbucket-cloud/docs/require-access-token-expiry/)
- [Atlassian — Repository access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/)
- [Atlassian — Set up repository SSH access keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/)
- [Atlassian — Set up project SSH access keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-project-access-keys-on-linux/)
- [Atlassian — Difference between repository, project, and workspace access keys](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-repository-project-and-workspace-access-keys/)
- [Atlassian — Personal SSH keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-linux/)
- [Atlassian — Manage webhooks and validate X-Hub-Signature](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks)
- [Atlassian — Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud)
- [Atlassian — Manage Marketplace and third-party apps](https://support.atlassian.com/security-and-access-policies/docs/manage-your-users-third-party-apps)
- [Atlassian — Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/)
- [Atlassian — View organization audit log activities](https://support.atlassian.com/security-and-access-policies/docs/view-audit-log-activities/)
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Atlassian — OIDC for Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/)
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian Developer — Bitbucket Cloud REST API authentication and resources](https://developer.atlassian.com/cloud/bitbucket/rest/)
- [Atlassian Developer — Bitbucket API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/)
