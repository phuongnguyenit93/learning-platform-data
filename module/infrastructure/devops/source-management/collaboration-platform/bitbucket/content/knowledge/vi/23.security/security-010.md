# Xây dựng quy trình ứng phó khi tài khoản hoặc token bị xâm phạm

> **Mô-đun:** `COLLABORATION_BITBUCKET` — tổ chức cộng tác phát triển trên Bitbucket thông qua workspace, repository Git, quyền truy cập, branch, pull request và code review; vận dụng merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã/phát hành theo nhóm.  
> **Chương:** Bảo mật.  
> **Phạm vi:** **Bitbucket Cloud** và tài khoản **Atlassian** liên quan, không sao chép nguyên xi vào Bitbucket Data Center. Ví dụ workspace, IP, repo, token name, sự kiện và lịch thực hành đều là **giả định**. Không thao tác trên production khi chưa được ủy quyền.  
> **Lưu ý:** Đây là **playbook học tập**, không thay incident-response policy của tổ chức; khi sự cố thật đang diễn ra, ưu tiên quy trình on-call/security/incident commander đã được phê duyệt. Menu và khả năng quản trị thay đổi theo gói Bitbucket, Atlassian Guard, loại managed account và quyền admin. Thông tin tài liệu Atlassian được kiểm tra tại mốc **12/2026**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tài khoản Atlassian bị chiếm quyền** với **API token/access token/OAuth/SSH key/Pipelines secret bị lộ**, và đánh giá quyền có thể bị lợi dụng.
2. Xây dựng playbook **phát hiện → khai báo sự cố → cô lập → bảo toàn chứng cứ → thu hồi → điều tra → cấp lại → kiểm chứng → cải tiến**.
3. Đặt các việc ưu tiên ở giai đoạn đầu: liên hệ kênh an toàn, xác định chủ thể, **revoke credentials bị nghi lộ**, khóa đường triển khai nhạy cảm theo quyền, không xóa chứng cứ bừa bãi.
4. Thao tác đúng nơi để thu hồi **Atlassian API token**, **repository/project/workspace access token**, **OAuth app authorization/consumer**, **personal SSH key**, **repository access key** và **webhook signing secret**.
5. Giải thích tại sao **đổi mật khẩu/đăng xuất phiên không tự thu hồi toàn bộ token**, và tại sao **Rotate** không luôn thay cho **Revoke** khẩn cấp.
6. Tìm và thay giá trị **Secured variables** trong Pipelines, đồng thời thu hồi secret ở **nhà phát hành bên ngoài**; rà soát build logs, artifacts và runners.
7. Thu thập chứng cứ từ **recent devices, Bitbucket workspace audit, Git history, PR activity, Pipelines/deployments, webhooks, cloud IAM và vendor logs** mà không in credentials.
8. Phân loại mức độ ảnh hưởng tới **source code, PR/branch rules, packages, CI/CD, hạ tầng triển khai và thông tin nhạy cảm**.
9. Xây dựng ma trận trách nhiệm incident commander/security/identity/workspace admin/repo owner/release owner, bao gồm người phê duyệt phục hồi độc lập.
10. Kiểm tra việc khóa truy cập **thành công** bằng thao tác kiểm thử an toàn, rồi phục hồi **từng tích hợp** với token mới ít quyền hơn.
11. Viết báo cáo sự cố có timeline UTC, danh sách credential **theo tên định danh chứ không ghi giá trị**, hành động, bằng chứng và tiêu chí đóng sự cố.
12. Thực hành tabletop/lab với token **giả**, không vô hiệu hóa thật pipeline hoặc khóa tài khoản của đồng nghiệp.

## 1. Xác định đúng sự cố: tài khoản, token hay hạ tầng?

Một dấu hiệu “có người lạ chạy Pipelines” có thể đến từ nhiều đường truy cập:

- Kẻ xấu **đăng nhập tài khoản Atlassian** qua mật khẩu/SSO/session bị chiếm.
- Một **Atlassian user API token** lộ trong laptop, source, logs hoặc hệ thống CI.
- Một **Repository/Project/Workspace Access Token** bị lộ trong biến CI, hệ thống tích hợp hoặc thông báo lỗi.
- **OAuth consumer/client secret** hoặc **third-party app authorization** bị lợi dụng.
- Một **SSH private key** cá nhân hoặc **read-only repository access key** bị sao chép.
- **Pipelines secured variable** chứa credential cloud, registry, package manager, webhook.
- **Self-hosted runner** hoặc máy build bị kiểm soát, có khả năng đọc secrets và truy cập mạng nội bộ.
- Mã độc được merge vào `bitbucket-pipelines.yml` hoặc script triển khai nên chạy dưới identity hợp lệ của hệ thống.

Các trường hợp có thể **đồng thời** xảy ra. Ví dụ token repo chỉ có Read bị lộ, nhưng bản source tải được chứa một config khác dẫn tới cloud credential bị lộ. Vì vậy **phải điều tra chuỗi quyền và các secrets phụ thuộc**, không chỉ thu hồi token đầu tiên.

```mermaid
flowchart TD
    DETECT["Phát hiện bất thường"] --> REPORT["Báo incident qua kênh tin cậy"]
    REPORT --> SCOPE["Nhận diện identity/secret/scope"]
    SCOPE --> CONTAIN["Cô lập và thu hồi quyền nghi lộ"]
    CONTAIN --> EVIDENCE["Bảo toàn log/metadata trước khi hết retention"]
    EVIDENCE --> INVESTIGATE["Điều tra truy cập, thay đổi Git/CI/deploy"]
    INVESTIGATE --> REMEDIATE["Vá nguyên nhân, dọn môi trường, cấp mới"]
    REMEDIATE --> VERIFY["Xác minh deny old / allow new / integrity"]
    VERIFY --> REOPEN{"Còn dấu hiệu compromise?"}
    REOPEN -- "Có" --> CONTAIN
    REOPEN -- "Không" --> CLOSE["Đóng có phê duyệt và retrospective"]
```

**Thứ tự không phải chuỗi cứng:** bằng chứng tối thiểu (tên token, sự kiện, thời gian, người liên quan) có thể ghi ngay khi nhận diện; **không kéo dài quyền của kẻ xấu chỉ để thu thêm logs**. Thu hồi và bảo toàn có thể diễn ra song song theo điều phối incident commander.

### 1.1. Phân biệt thông tin xác thực và dấu vết

| Loại | Ví dụ | Có phải bí mật phải giữ kín? | Điều cần làm khi nghi lộ |
| --- | --- | --- | --- |
| Atlassian account password/session | Password, session cookie | **Có** | Khóa/đổi mật khẩu, quản lý sessions, xử lý IdP/email |
| User API token | Token dùng REST API/Git HTTPS | **Có** | Revoke tại Atlassian Account, tìm nơi sử dụng |
| Repository access token | Token chỉ thuộc repo | **Có** | Repo Admin revoke, kiểm tra jobs bị gián đoạn |
| Project/workspace access token | Token có phạm vi nhiều repo | **Có**, mức tác động có thể rộng | Project/Workspace Admin revoke, mở rộng điều tra |
| OAuth client secret/refresh token | Consumer và integration | **Có** | Thu hồi/grant/consumer theo nguồn và phạm vi |
| SSH private key | `id_ed25519` hoặc service key | **Có** | Gỡ public key được ủy quyền và thay key pair |
| SSH public key/fingerprint | `SHA256:...` | **Không phải private secret**, nhưng là định danh | Dùng để truy vết key cần gỡ |
| Pipelines Secured variable | `PROD_DEPLOY_TOKEN` | **Giá trị là bí mật** | Thay trong Bitbucket **và** thu hồi ở cloud/vendor |
| Webhook signing secret | Chuỗi HMAC | **Có** | Đổi ở Bitbucket và webhook receiver, xác minh ký |
| Commit SHA/PR ID/Build number | `COM-142`, SHA, run ID | Không phải credential; vẫn có thể là metadata nội bộ | Dùng trong incident timeline, kiểm soát quyền xem |
| Audit event | Ai đổi permissions và khi nào | Không là token, nhưng có dữ liệu nhạy cảm | Bảo toàn có phân quyền và timestamp |

### 1.2. Dấu hiệu phát hiện thường gặp

- Email cảnh báo **new device/login, password reset hoặc thay 2SV** không do chủ tài khoản thực hiện.
- Bitbucket audit ghi **group membership, repository permissions, branch restrictions, webhook, SSH key** bị thay đổi ngoài lịch.
- Có **API 401/403 tăng đột ngột**, token bị invalid hoặc automation hoạt động ngoài giờ.
- Git có **commit/force push/branch deletion** lạ, tags phát hành đổi digest.
- PR được merged/declined ngoài quy trình; approval/checks bị thay đổi.
- Pipelines có **custom/manual run** bất thường, script `curl` đến domain chưa phê duyệt, runner lạ được đăng ký.
- Secured variable bị thay/removed, registry/cloud logs ghi hoạt động khác bình thường.
- Một secret xuất hiện trong **Git history, logs, artifact, screenshot, support ticket**, kể cả đã bị xóa khỏi màn hình hiện tại.
- Vendor CI hoặc cloud provider gửi thông báo lạm dụng, vượt quota hoặc role mới.

**Không dựa vào một dấu hiệu để chắc chắn có xâm nhập.** Lỗi quyền, user thay laptop, bot legitimate hoặc sửa policy theo kế hoạch có thể trông giống bất thường. Nhưng **nếu một credential có khả năng bị tiết lộ, hãy xử lý như đã lộ cho đến khi bằng chứng chứng minh an toàn**, nhất là credential production/admin.

## 2. Mức độ ưu tiên và phạm vi ảnh hưởng (blast radius)

### 2.1. Triage nhanh

| Tình huống | Độ ưu tiên gợi ý | Vì sao |
| --- | --- | --- |
| Workspace Admin account có đăng nhập lạ hoặc 2SV bị đổi | **Critical** | Có thể thay toàn workspace/project/repository |
| Project/workspace access token có Write/Admin bị lộ | **Critical/High** | Ảnh hưởng nhiều repository |
| Repo token có Write/Admin bị đăng công khai | **High** | Có thể sửa code, branch, webhooks/Pipelines tùy scope |
| Production cloud token bị lộ qua Pipelines | **Critical** | Có thể ảnh hưởng dịch vụ/dữ liệu ngoài Bitbucket |
| User API token có broad scopes dùng qua nhiều services | **High/Critical** | Tác động phụ thuộc scopes và user permissions |
| Repository read-only access key bị lộ | **High nếu source nhạy cảm** | Có thể đọc toàn repo liên quan, IP và secrets lịch sử |
| Webhook HMAC secret bị lộ | **High** | Có thể làm giả payload gửi đến webhook receiver nếu không có kiểm soát bổ sung |
| Token chỉ cho repo lab, đã hết hạn trước thời điểm nghi lộ | **Lower/Verify** | Cần chứng minh không có phiên còn hiệu lực và không có access khác |
| Nghi có comment/PR lạ, chưa xác định owner | **Investigate** | Cần so audit và identity, không tự kết luận |

Đây là **phân loại minh họa**, không phải tiêu chuẩn severity bắt buộc của Atlassian. Nâng mức ngay nếu liên quan khách hàng, dữ liệu có bảo vệ, truy cập admin, production, public leak hoặc attacker đang hoạt động.

### 2.2. Năm câu hỏi xác định blast radius

1. **Identity:** tài khoản/token/SSH key nào? Là user, bot hay service principal? Có đủ tin tưởng đây là identity thật không?
2. **Scopes:** chỉ Read hay Write/Admin? Tại repository, project, workspace hay tổ chức? Có quyền PR, Pipelines, webhooks, runners, registry?
3. **Thời gian:** credential được tạo, xuất hiện trong logs, sử dụng cuối, thời điểm phát hiện và **thời điểm revoke**?
4. **Bề mặt truy cập:** source (kể cả Git history), artifacts, packages, deployments, secrets, webhooks, cloud IAM, internal network?
5. **Hậu quả:** đã có hành động ghi/xóa/exfiltration chưa? Cần khôi phục repository, image/tag, release hoặc liên hệ nhóm pháp lý/bảo mật dữ liệu không?

**Không có bằng chứng ghi code không đồng nghĩa không có exfiltration:** token Read có thể đọc source mà Bitbucket workspace audit không ghi chi tiết tất cả lần clone. Ghi trạng thái **Confirmed / Suspected / Unknown** thay vì tự khẳng định không có truy cập.

## 3. Playbook giai đoạn đầu: phát hiện, báo động và cô lập

> Mốc “0–15 phút” chỉ là **mục tiêu phản ứng minh họa** cho tabletop. Không hứa SLA sản phẩm hay dùng nó thay kế hoạch incident chính thức.

### 3.1. Phút đầu tiên: khai báo qua kênh đáng tin cậy

- Báo **Security/Incident Commander/on-call** theo đường khẩn cấp của tổ chức.
- Dùng kênh **không phụ thuộc tài khoản đang nghi bị chiếm**. Nếu email/SSO bị ảnh hưởng, dùng phone hoặc kênh contingency đã định nghĩa.
- Ghi **thời điểm phát hiện (UTC + timezone)**, tên asset/identity, một mô tả bằng chứng tối thiểu, người báo và severity tạm.
- Chỉ gửi **token name/ID/fingerprint/redacted prefix**, **không gửi token value**, private key, cookie, recovery codes hoặc raw `Authorization` header.
- Assign một incident owner quyết định ưu tiên khóa nào, một người ghi timeline, các admin chuyên trách thao tác.
- Nếu nghi web session bị chiếm, dùng **thiết bị tin cậy** để điều khiển tài khoản; không tiếp tục nhập mật khẩu/token trên laptop nghi nhiễm mã độc.

### 3.2. Ưu tiên containment

1. **Xác định credential nghi lộ** cùng issuer và scope (API token, access token, session, key, runner, cloud secret).
2. **Ghi lại metadata tối thiểu** như tên, owner, created/last used, repo và timestamp nếu xem được; không xuất secret.
3. **Revoke trực tiếp** credential bị lộ và vô hiệu hóa integration/actor có quyền nghi bị chiếm theo quyền phù hợp.
4. Nếu có tài khoản đăng nhập trái phép, **đổi/khóa password hoặc IdP account** và **log out recent devices/sessions**.
5. Nếu có khả năng production impact, **tạm dừng deploy/release** hoặc tắt jobs liên quan theo quy trình, không tự xóa toàn pipeline.
6. Xác minh token cũ không còn thực hiện được request **tới resource lab/được phép**; xác minh truy cập hợp lệ còn hay bị gián đoạn.
7. **Bảo toàn logs, commit SHA, PR IDs, build IDs, audit events**; chú ý các log có retention ngắn.
8. Tổ chức forensic triage, kiểm tra các quyền và credentials thứ cấp từng được token đó đọc/tạo.
9. Phát thông tin nội bộ đúng nhóm; nếu có data breach thì escalation tới pháp lý/privacy theo policy.

### 3.3. Những việc không nên làm vội

- **Không** công khai token “để mọi người kiểm tra”.
- **Không** xóa toàn bộ Git history, Pipelines logs hoặc runner disk trước khi thu thập chứng cứ.
- **Không** dùng `git push --force` sửa commit production khi chưa xác định nguồn gốc và kế hoạch phục hồi.
- **Không** thay mọi credential cùng lúc mà không ghi mapping, gây outage khó chẩn đoán.
- **Không** chỉ đổi mật khẩu user rồi kết luận API/OAuth/access tokens đã bị thu hồi.
- **Không** dùng **Rotate** có grace period như biện pháp thu hồi ngay lập tức khi secret **đã lộ**.
- **Không** tắt 2SV/branch restrictions/merge checks để lấy quyền khôi phục nhanh.
- **Không** gỡ sự cố bằng cách cấp Workspace Admin cho service bot hoặc người không liên quan.
- **Không** mở rộng dữ liệu sự cố sang ticket/channel công khai có người không cần biết.

### 3.4. RACI rút gọn

| Hành động | Incident Commander | Security/IR | Identity/Org Admin | Workspace/Repo Admin | DevOps/Cloud | Legal/Privacy |
| --- | --- | --- | --- | --- | --- | --- |
| Xác nhận mức ưu tiên và phạm vi | **A** | R | C | C | C | I |
| Thu hồi session/API token managed account | A | C | **R** | I | I | I |
| Revoke repository/project/workspace tokens | A | C | I | **R** | C | I |
| Cô lập CI/runners/secrets | A | C | I | C | **R** | I |
| Thu thập logs, timeline | A | **R** | C | C | C | I |
| Phân tích dữ liệu có thể bị lộ | A | **R** | C | C | C | C |
| Phê duyệt phục hồi production | **A** | C | I | C | **R** | C |
| Quyết định thông báo pháp lý | A | C | I | I | I | **R** |
| Báo cáo và lessons learned | **A** | **R** | C | C | C | C |

**R** = thực hiện, **A** = chịu trách nhiệm, **C** = tham vấn, **I** = được thông báo. Đây là **thiết kế quy trình**, không phải roles được Bitbucket tạo tự động; điều chỉnh phù hợp tổ chức.

## 4. Hướng xử lý 1: tài khoản Atlassian đăng nhập trái phép

Phân biệt tài khoản Atlassian do cá nhân quản lý với **managed account** thuộc organization có IdP/SSO. Nếu email đăng nhập hoặc máy tính cá nhân cũng bị chiếm, đổi mật khẩu Atlassian trên **thiết bị sạch** là chưa đủ; phải khôi phục email/IdP và endpoint trước.

### 4.1. Với chủ tài khoản còn đăng nhập được

1. Truy cập **`https://id.atlassian.com/manage-profile/security`** từ máy tin cậy.
2. Chọn **View and manage recent devices**.
3. Xem device, OS/browser, last login/last activity và IP (nếu hiện).
4. Ghi bằng chứng **metadata đã redact**, sau đó chọn **Log out** trên thiết bị khả nghi.
5. Nếu nghi nhiều phiên, chọn **Log out of all devices**; Atlassian nêu thao tác này **giữ lại phiên đang dùng**. Sau đó **log out chính phiên hiện tại** nếu muốn đăng xuất toàn bộ.
6. Thay password độc lập và mạnh nếu tài khoản dùng password; nếu SSO, phối hợp org/IdP admin theo quy trình.
7. Bật hoặc khôi phục **2SV/MFA**, kiểm tra security keys/recovery methods có thiết bị lạ hay không.
8. Truy cập phần **API tokens**, revoke các token nghi lộ/không nhận diện; sau đó xét app authorizations, SSH keys và authorized apps tại Bitbucket.
9. Kiểm tra email/forwarding rules, thiết bị và password manager; không đăng nhập lại trên máy chưa được làm sạch.
10. Xem lại repo permissions, PR, audit và Pipelines actions trong thời gian nghi xâm nhập.

**Giới hạn cực quan trọng:** trang **Recent devices** chỉ phản ánh **các phiên đăng nhập tương tác**, **không hiển thị các lần gọi API qua API tokens**. Không thấy thiết bị lạ **không chứng minh** token không bị lạm dụng. (Atlassian: [Manage recently used devices](https://support.atlassian.com/atlassian-account/docs/manage-recently-used-devices-for-your-atlassian-account/).)

### 4.2. Với managed account (organization admin)

Theo [Make changes to a managed account](https://support.atlassian.com/user-management/docs/make-changes-to-a-managed-user-account/):

1. Organization admin mở **`admin.atlassian.com`**, chọn đúng organization.
2. Vào **Directory → Users**, lọc **Managed accounts**.
3. Mở đúng user → **Security**.
4. Trong **Recent devices**, chọn **Log out** trên thiết bị nghi vấn.
5. Trong **API tokens**, chọn **Revoke** các token cần thu hồi.
6. Nếu password được quản lý tại Atlassian, admin có thể **Reset password** qua menu user; theo tài liệu, các phiên liên quan bị đăng xuất **trong vòng khoảng 10 phút**, không nên giả định tức thì.
7. Nếu dùng IdP/SSO, phối hợp reset/disable access tại IdP và kiểm tra token/session ở cả hai hệ thống.
8. Kiểm tra 2SV, methods và grants; khi cần, tạm **deactivate/suspend account** qua quy trình nhân sự/security phù hợp.
9. Thu hồi grants từ repository/project/workspace và app authorizations khi cần; **disable user chưa chắc đã thay cho revoke mọi token bên ngoài**.
10. Ghi bằng chứng thao tác, giờ và người thực hiện.

**Không dùng** chức năng **Reset 2SV** để tắt bảo vệ cho kẻ tấn công; chỉ dùng theo recovery procedure đã xác minh danh tính. Với incident liên quan email/SSO compromise, phải xử lý **nguồn nhận recovery email và IdP policy** trước.

### 4.3. Session reset diện rộng

Atlassian Admin có **Authentication policies** và tùy chọn **Reset sessions** ở cấp chính sách, có thể đăng xuất các members thuộc policy **trong khoảng 10 phút**. Đây là thao tác tác động nhiều người; chỉ làm nếu incident commander chấp thuận, thông báo ảnh hưởng và plan hỗ trợ. Không reset toàn organization chỉ vì một token repo bị lộ.

### 4.4. Đổi mật khẩu có đủ không?

**Không.** Phải kiểm tra riêng:

- API tokens còn hoạt động?
- OAuth apps/refresh tokens còn được ủy quyền?
- SSH personal keys hoặc repository access keys còn được cho phép?
- Device sessions đã log out?
- Token của project/workspace/repo được tạo qua identity/admin bị chiếm?
- Cloud credentials, Pipelines secrets hoặc webhook tokens từng bị đọc?
- SSO/email/2SV recovery methods còn tin cậy?

Đặt trạng thái ứng phó là **in progress** cho tới khi các đường truy cập liên quan đã được rà soát và kiểm chứng.

## 5. Hướng xử lý 2: Atlassian API token của người dùng bị lộ

**Atlassian API token** gắn với tài khoản người dùng, có thể được dùng cho REST API, Git HTTPS và các tích hợp theo scopes. Đây **không phải** Repository/Project/Workspace **Access Token** độc lập được quản trị tại resource settings.

### 5.1. Revoke user API token ngay tại nguồn

Người sở hữu token (hoặc tổ chức admin có quyền quản trị managed account):

1. Mở **`https://id.atlassian.com/manage-profile/security/api-tokens`**.
2. Kiểm tra danh sách **token names**, thời gian tạo/expiry và ứng dụng sử dụng (nếu có).
3. Đánh dấu chính xác token nghi lộ bằng **tên/ID**, không copy giá trị token ra tài liệu.
4. Chọn **Revoke** bên cạnh token bị lộ, xác nhận thao tác.
5. Nếu chưa thể phân biệt token nào bị lộ và tài khoản bị compromise rộng, cân nhắc **Revoke all API tokens** theo thẩm quyền và kế hoạch phục hồi.
6. Ghi thời gian revoke và hệ thống CI/bot có thể bị ảnh hưởng.
7. Tạo **token mới** với scopes tối thiểu, hạn dùng phù hợp, lưu secret manager, cập nhật từng integration sau khi môi trường sạch.
8. Xác minh token cũ không hoạt động và token mới chỉ làm được các thao tác được phép.

Atlassian xác nhận revoked API token **không còn hoạt động và bị xóa khỏi tài khoản**. Một API token đã tạo không thể xem lại nguyên văn sau bước tạo. [Nguồn: Manage API tokens](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/).

### 5.2. Organization admin có thể revoke token người dùng khi nào?

Với **managed account** thuộc tổ chức, admin có thể mở **Directory → Users → Managed accounts → user → Security → API tokens**, rồi revoke theo tài liệu quản trị. Với tài khoản **không được tổ chức quản lý**, không giả định workspace admin có thể xóa mọi API token cá nhân; chủ tài khoản và Atlassian Support/organization identity team cần phối hợp đúng phạm vi.

### 5.3. Tại sao reset mật khẩu không thay thế revoke API token?

Các cơ chế **web session, Atlassian password, personal SSH keys và API tokens** là những phương tiện truy cập khác nhau. Kẻ nắm token API có thể không cần mở browser session, và lời gọi API token **không hiển thị trong Recent devices**. Vì vậy xử lý password mà **không truy hồi API token inventory** có thể để sót quyền.

### 5.4. Ngày 09/06/2026 và app passwords

Atlassian thông báo:

- Từ **09/09/2025**, không tạo **app passwords** mới.
- Từ **09/06/2026**, app passwords còn lại **bị vô hiệu hóa**.
- Vào **12/2026**, không xây recovery/runbook bằng cách tạo app password thay thế; dùng **API token có scopes** hoặc access token/OAuth đúng bối cảnh.

Nếu gặp legacy integration còn lưu app password, coi đó là **technical debt**, xóa tham chiếu cũ và cấp identity hiện hành có least privilege. Không suy 401 legacy app password nghĩa là có attacker; có thể là kết quả của migration bắt buộc. [Nguồn: Revoke an app password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/).

## 6. Hướng xử lý 3: Repository, Project và Workspace Access Tokens

Ba loại **resource access tokens** này có quyền theo phạm vi resource, không phải “user token toàn cục”.

| Loại token | Phạm vi | Người thu hồi | Vị trí quản lý |
| --- | --- | --- | --- |
| **Repository Access Token** | Một repository | Repository Admin | Repository settings → **Security → Access tokens** |
| **Project Access Token** | Project và repositories thuộc project | Project Admin | Project settings → **Security → Access tokens** |
| **Workspace Access Token** | Workspace và tài nguyên được cấp trong workspace | Workspace Admin | Workspace settings → **Security → Access tokens** |

**Project và Workspace Access Tokens** là các tính năng **Premium**. Token có scope và quyền khác nhau; khi phát hiện token bị lộ, phải biết chính xác **scope, owner và hệ thống tiêu thụ**, không chỉ thấy chuỗi ký tự bắt đầu giống nhau.

### 6.1. Revoke Repository Access Token

Theo [Revoke a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-repository-access-token/):

1. Người có Repository Admin mở **đúng repository**.
2. Chọn **Repository settings → Security → Access tokens**.
3. Tìm token bằng **label/name**, xác nhận repo, expiry và integrations dùng nó.
4. Bảo toàn metadata/timestamp cần cho điều tra.
5. Chọn **Revoke** và xác nhận.
6. Ghi sự kiện, kiểm tra access hiện tại và thông báo cho chủ integration bị gián đoạn.
7. Cấp token mới với scope tối thiểu **sau khi** xử lý nguồn lộ và xác định cần khôi phục.

Atlassian nêu việc revoke **tước toàn bộ quyền** của token; ứng dụng đang dùng token sẽ không còn truy cập repo theo credential cũ.

### 6.2. Revoke Project/Workspace Access Tokens

- Project Admin: **Project settings → Security → Access tokens → Revoke**. Tác động có thể tới **nhiều repositories** thuộc project.
- Workspace Admin: **Workspace settings → Security → Access tokens → Revoke**. Tác động có thể tới **workspace, projects và repositories**.
- Ghi rõ danh sách consumers, deployment/CI integrations và blast radius trước khi phục hồi.
- Không cố “giảm scopes” trực tiếp trên token bị lộ rồi giữ nguyên secret; **thu hồi secret bị compromise và cấp secret mới**.
- Không lấy việc disabled một repo làm bằng chứng workspace token không còn truy cập các repo khác.

Nguồn: [Revoke a project access token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-project-access-token/), [Revoke a workspace access token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-workspace-access-token/).

### 6.3. Cạm bẫy quan trọng: Rotate có thể giữ token cũ còn hoạt động

Atlassian hỗ trợ **Rotate an access token** nhằm đổi secret/expiry mà không cần định nghĩa lại scopes. Tuy nhiên tài liệu hiện hành nêu **thời gian chuyển tiếp**:

| Trạng thái token cũ lúc rotate | Hành vi được Atlassian mô tả |
| --- | --- |
| Token đã hết hạn | Token cũ vốn không hợp lệ; rotation tạo secret mới |
| Token còn **không quá 30 phút** đến expiry | Token cũ **có thể tiếp tục dùng** đến hết thời gian còn lại |
| Token còn **trên 30 phút** | Sau rotate, hạn dùng token cũ giảm còn **30 phút** |

**Trong incident đã xác nhận hoặc nghi secret bị lộ: ưu tiên `Revoke` ngay**, không chỉ `Rotate`, nếu mục tiêu là **ngắt quyền lập tức**. Sau revoke, tạo credential mới, update consumers từ nguồn tin cậy.

Rotate **có chủ đích với grace period** hợp lý cho **maintenance định kỳ khi secret cũ chưa bị lộ**, để tránh downtime. Nó **không đáp ứng** mục tiêu containment lập tức khi attacker có token cũ.

Nguồn: [Rotate a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/), các tài liệu rotate project/workspace tương ứng.

### 6.4. Kiểm tra các hệ thống tiêu thụ

Một token có thể được dùng trong:

```text
Jenkins / Bamboo / GitOps agent
Bitbucket Pipelines secured variable
Local credential manager on laptops
Deployment tool / infra scripts
Package registry client
Webhook receiver service
External security scanner / code quality tool
CI bot credential store
```

Bảng theo dõi **không chứa giá trị bí mật**:

| Token name / scope | Consumer | Owner | Revoke time UTC | New secret deployed? | Check |
| --- | --- | --- | --- | --- | --- |
| `checkout-read-ci` / repo Read | Jenkins checkout | CI owner | [UTC] | YES/NO | Old denied; new clone succeeds |
| `workspace-automation` / workspace Write | Legacy bot | Platform owner | [UTC] | NO, disabled | All dependent repositories reviewed |
| `deploy-release` / resource scope | Release tool | Release owner | [UTC] | YES/NO | Deploy only in authorized environment |

**Không log access token vào bảng**, kể cả “đã revoke”. Nếu cần inventory, dùng name, resource, scopes, creation/expiry, owner, last usage metadata và nơi chứa secret; không ghi raw value hoặc token-bearing URL.

## 7. Hướng xử lý 4: OAuth consumers và App authorizations

Bitbucket Cloud hỗ trợ **OAuth 2.0 consumers** và **app authorizations** cho công cụ bên ngoài. Đây không phải repository access token, và **đổi mật khẩu người dùng không nên được coi là biện pháp đủ để vô hiệu mọi OAuth grants**.

### 7.1. Thu hồi quyền ứng dụng đã cấp cho user

Theo [Revoke App Authorization from a Bitbucket Account](https://support.atlassian.com/bitbucket-cloud/kb/revoke-app-authorization-from-a-bitbucket-account/):

1. Mở `https://bitbucket.org/account/settings/app-authorizations/` bằng tài khoản có quyền.
2. Xem danh sách ứng dụng đã được cấp quyền.
3. Xác định app lạ, app không còn được phê duyệt hoặc grant đã bị compromise.
4. Chọn **Revoke** cho app authorization tương ứng.
5. Ghi app name, scopes/phạm vi, ngày revoke và liên hệ chủ integration nếu cần.
6. Kiểm tra apps khác trong workspace/Atlassian organization nếu bị ảnh hưởng.

Không xóa mọi app grant một cách mù quáng nếu phải duy trì dịch vụ thiết yếu, nhưng **không trì hoãn revoke grant đang bị sử dụng trái phép** chỉ vì integration sẽ gián đoạn.

### 7.2. OAuth consumer secret bị lộ

Trong **Workspace settings → Apps and features → OAuth consumers**, người quản trị có thể kiểm tra consumers thuộc workspace. Theo [Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/), khi **Delete consumer**, Atlassian nêu **tất cả tokens gắn với consumer đó bị loại bỏ**.

Quy trình:

1. Bảo toàn ID/name, owner, callback, scopes, thời điểm và danh sách integrations.
2. Cân nhắc tình trạng compromise của client secret/refresh tokens.
3. **Delete consumer** khi cần loại bỏ toàn bộ grants và tokens của consumer; hiểu rằng tất cả consumers của app có thể gián đoạn.
4. Tạo lại consumer với callback chính xác, scopes tối thiểu, secret mới trong secret manager.
5. Mỗi tích hợp cần thực hiện ủy quyền lại theo luồng được hỗ trợ.
6. Kiểm tra không còn requests từ consumer cũ và audit changes.

**Không** gửi OAuth client secret/refresh token qua chat/ticket. Khi một Marketplace/Connect app thuộc vendor bị compromise, phối hợp **vendor security response** cùng Atlassian Support; việc bạn xóa một grant riêng **không nhất thiết** giải quyết lỗ hổng tại nhà cung cấp.

### 7.3. OAuth access token hết hạn chưa chắc xong

Một **access token** có thể ngắn hạn nhưng **refresh token/client secret** hoặc app authorization vẫn cho phép xin token mới nếu chưa bị thu hồi đúng cấp. Khi điều tra, không chỉ hỏi “access token này đã expired chưa?” mà phải xác định **issuer, refresh flow, app grant và khả năng tiếp tục cấp token**.

## 8. Hướng xử lý 5: SSH private key và Repository Access Key

### 8.1. Personal SSH key bị lộ

Nếu attacker đã sao chép private key từ laptop hay CI:

1. Nhận diện key theo **public-key fingerprint/label** từ thiết bị tin cậy, không copy private key.
2. Tại **Personal Bitbucket settings → Security → SSH keys**, gỡ public key tương ứng.
3. Kiểm tra **các repository/host khác** cũng tin cậy cùng public key, vì chỉ gỡ khỏi Bitbucket **không vô hiệu hóa key trên Git server hoặc cloud VM khác**.
4. Tạo **key pair mới** trên thiết bị đã được kiểm tra sạch; dùng passphrase/ssh-agent theo policy.
5. Đăng ký public key mới với hạn dùng hợp lý, kiểm tra quyền Git thực tế.
6. Xóa private key cũ khỏi credential stores đã biết và điều tra bản sao/cache; **không coi xóa file tại một máy là bảo đảm mọi bản sao đã bị xóa**.
7. Nếu máy bị mất/compromised, phối hợp endpoint security để cô lập và khôi phục.

Một personal key có thể có quyền Git **theo account**. Xem account đó có Write/Admin trên repositories nào, không chỉ repo đầu tiên phát hiện sự cố.

### 8.2. Repository Access Key bị lộ

Theo Atlassian, Repository Access Key thường cung cấp **read-only SSH clone/pull** với một repository, và **một public key có thể được đăng ký ở nhiều repo**.

- Repo Admin: **Repository settings → Security → Access keys**.
- Gỡ public key nghi lộ ở **mọi repository/project** mà key đã được đăng ký nếu có.
- Đối chiếu fingerprints; đừng gỡ key không liên quan chỉ vì cùng tên label.
- Tạo key mới **riêng cho CI purpose**, đăng ký với scope/expiry phù hợp.
- Kiểm tra source code đã có thể bị đọc/exfiltrated; read-only **không đồng nghĩa không có tác động**.
- Không tái sử dụng personal SSH key làm secret cho Pipelines.

Nguồn: [Set up personal SSH keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-linux/), [Set up Repository Access keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/).

### 8.3. Kiểm chứng bằng SSH không in secret

Có thể kiểm tra identity SSH mới trên **máy lab được phép**:

```bash
# Chạy tại máy/CI lab đã đăng ký key mới; không in private key.
ssh -T git@bitbucket.org
```

Bitbucket có thể trả thông báo đã **authenticated via ssh key** nhưng shell access disabled; đây là hành vi bình thường. **Đừng dùng `ssh -v` logs hoặc `ssh-add -L` công khai** khi chúng có thể tiết lộ metadata SSH không cần thiết. Việc một lệnh xác thực **thành công** chưa chứng minh quyền trên **mọi repo** đã được thiết kế đúng.

## 9. Hướng xử lý 6: Pipelines, deployment secrets và self-hosted runners

Một token trong Pipelines có thể là:

- **Repository variable**: dùng được bởi các builds phù hợp trong repo.
- **Workspace variable**: có khả năng ảnh hưởng nhiều repo.
- **Deployment variable**: có trong step/stage gắn đúng environment như `deployment: production`.
- **Default token/credential** được Bitbucket cung cấp cho một tích hợp nội bộ.
- Token của **cloud provider/registry** đặt vào `Secured variable`.
- **SSH private key** hoặc runner-registration OAuth credential phục vụ CI.

### 9.1. Secured variable che logs nhưng không vô hiệu secret bên ngoài

Tài liệu [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) nêu Secured variables được mã hóa/che hiển thị trong build logs; nhưng **script có quyền chạy trong step vẫn nhận giá trị**. Attacker kiểm soát code/script có thể chuyển đổi hoặc exfiltrate secret.

**Khi nghi `AWS_PROD_ACCESS_KEY` đã lộ:**

1. Phối hợp cloud security **disable/revoke IAM key tại AWS** (hoặc hệ thống phát hành tương ứng) ngay theo quyền.
2. Dừng các deployment/jobs có thể tiếp tục dùng key cũ, ghi build IDs và tác động dự kiến.
3. Kiểm tra **Repository settings → Pipelines → Repository variables** hoặc **Deployments → production → variables** đã đặt secret ở đâu.
4. **Replace hoặc delete Secured variable**: Bitbucket không cho xem/edit nguyên văn giá trị Secured cũ; thay giá trị mới khi issuer đã cấp lại.
5. Cấp cloud identity mới **least privilege** hoặc ưu tiên OIDC/workload federation nếu hỗ trợ.
6. Kiểm tra các steps đã chạy, artifacts/caches, external logs và nguồn code có từng ghi token không.
7. Chạy **canary deployment/health check được phê duyệt** với credential mới, không in value.
8. Reconcile cloud IAM activity trong khoảng nghi lộ, rồi thu hẹp đường CI có thể dùng production role.

**Chỉ thay Secured variable trong Bitbucket không thu hồi token cũ ở cloud provider.** Tài khoản attacker có thể đã sao chép token và tiếp tục dùng trực tiếp với hệ thống bên ngoài.

### 9.2. Runner bị nghi chiếm quyền

Runner có thể có:

- Machine access tới corporate LAN/VPN.
- Filesystem/workspace/cache, Docker socket và agent process.
- Runner registration credentials.
- Quá trình build đang mang secrets hoặc cloud temporary credentials.

Runbook cho owner:

1. Ghi runner UUID/name/type/labels, host ID, last jobs/steps và network scope (không ghi OAuth secret).
2. **Tạm cô lập host** theo endpoint/cloud incident policy nếu có nguy cơ ongoing exfiltration. Xem xét tác động jobs đang chạy.
3. **Disable/delete runner trong Bitbucket** theo khả năng UI/quyền và tạo runner mới bằng registration credentials mới khi phục hồi; tránh tái sử dụng secret cũ.
4. Bảo toàn logs/ảnh đĩa/snapshot phù hợp trước khi rebuild, chỉ để người có quyền pháp chứng truy cập.
5. Revoke tokens mà runner có thể đã đọc từ Pipelines, secret manager, registry hoặc cloud IAM.
6. Kiểm tra Docker images/containers, startup scripts, hooks, runner config, network egress và các jobs chưa được review.
7. **Dựng runner mới từ image/host được tin cậy**, patch OS và network ACL; không đơn giản restart host chưa được kiểm chứng sạch.
8. Chuyển workload từng bước, test các labels/permissions và monitoring trước production.

**Không** coi trạng thái runner `Offline` là bằng chứng token đã bị thu hồi, hay rebuild host làm secret đã lộ bỗng hết hiệu lực. Đây là hai vấn đề riêng: **host integrity** và **credential revocation**.

### 9.3. Pipeline code có thể đã bị sửa

Kiểm tra thay đổi:

- `bitbucket-pipelines.yml`, scripts triển khai và image/pipe versions.
- `runs-on` chuyển jobs sang runner nội bộ có mạng nhạy cảm.
- `deployment: production` hoặc `trigger: manual` bị xóa/thay.
- `output-variables` hoặc artifact paths mới có thể chứa secrets.
- Lệnh network egress lạ trong build scripts.
- CI jobs chạy từ commit/branch chưa được review.
- Merge checks hoặc branch restrictions bị nới trong thời gian incident.

**Đừng tái chạy một pipeline nghi độc hại với secrets mới** trước khi code, image và runner được review. Việc replay cùng commit có thể tái kích hoạt exfiltration.

### 9.4. Revoke production quyền bên ngoài trước khi restore CI

Với credential external:

| Nguồn secret | Nơi phải revoke thực sự |
| --- | --- |
| AWS IAM static access key | AWS IAM của account/role liên quan |
| Azure service principal secret | Microsoft Entra / app registration credential |
| GCP service account key | Google Cloud IAM service account keys |
| Kubernetes service account token | Cluster/identity issuer theo loại token |
| Npm/PyPI/NuGet registry token | Registry account/provider phát hành |
| Docker registry credential | Registry identity/config issuer |
| Atlassian API token | Atlassian account Security API tokens |
| Bitbucket resource access token | Repository/Project/Workspace settings |
| Webhook HMAC secret | Bitbucket webhook + receiver shared secret |
| OAuth client secret | OAuth consumer/vendor identity provider |

Cơ chế và tên menu thay đổi theo nhà cung cấp; tổ chức phải dùng **official provider runbook**. Bitbucket **chỉ là nơi lưu/tiêu thụ**, không phải nhà phát hành của mọi credential.

## 10. Hướng xử lý 7: webhook secret và bên nhận sự kiện

Bitbucket Cloud hỗ trợ **webhook secret** dùng HMAC để giúp receiver xác minh payload. Theo [Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/), Bitbucket gửi chữ ký trong `X-Hub-Signature`, hiện mô tả dạng `sha256=...`.

### 10.1. Khi webhook HMAC secret bị lộ

1. Xác định webhook thuộc repo nào, URL receiver nào, event types và business owner.
2. Ghi timestamp/ID, **không copy secret**.
3. Phối hợp receiver owner **chuẩn bị secret mới** và rollout strategy; attacker có thể tạo request giả nếu secret cũ vẫn được receiver chấp nhận.
4. Ở Bitbucket **Repository settings → Webhooks**, sửa webhook và **update secret token** theo UI.
5. Ở receiver, cập nhật secret mới và xác minh **HMAC trên raw request body**, dùng compare constant-time theo ngôn ngữ.
6. Trong thời gian chuyển đổi cần có chiến lược chấp nhận/cắt secret rõ, không kéo dài chấp nhận secret cũ vô thời hạn.
7. Kiểm tra unauthorized trigger jobs/deployments tại receiver và logs bất thường.
8. Nếu một webhook URL đã bị thay để gửi dữ liệu ra endpoint attacker, rollback URL và kiểm tra dữ liệu từng được gửi tới URL đó.

**Không giả định** webhook chỉ được tin cậy vì đến từ một IP trong list hoặc có chuỗi `X-Hub-Signature` bất kỳ. Receiver phải **tự tính HMAC và so** với chữ ký bằng secret do nó quản lý.

### 10.2. Nếu endpoint/receiver bị compromise

Đổi webhook secret **một mình** có thể chưa đủ: receiver đã bị chiếm có thể đọc secret mới hoặc thực thi deployment trái phép. Cần cô lập/rebuild receiver, rotate downstream credentials và giới hạn hành động do webhook trigger.

### 10.3. Kiểm tra thông điệp hợp lệ

- Test event có chữ ký **đúng** được receiver chấp nhận.
- Event với chữ ký **không hợp lệ** phải bị từ chối mà không tạo side effect.
- Log HTTP status, webhook event ID và timestamp, **không log secret**.
- Có idempotency/replay protection theo use case; HMAC xác minh người biết secret chứ **không tự ngăn replay** một payload đã được ký.

## 11. Bảo toàn chứng cứ và dựng timeline điều tra

### 11.1. Tại sao phải bảo toàn trước khi dọn hệ thống?

Nếu xóa token, logs, runner và force-push Git history không có kế hoạch, nhóm có thể mất bằng chứng về:

- Thời điểm token bị lộ, thời gian và vị trí attacker sử dụng.
- Ai thay nhóm quyền, branch restrictions, merge checks hoặc webhooks.
- Commit/tag nào đã bị viết lại, pipeline nào chạy mã lạ.
- Những artifacts, packages hoặc cloud resources từng bị truy cập.
- Bản sao source/secrets đã từng rời khỏi hệ thống.

**Cân bằng:** bảo toàn **metadata tối thiểu ngay lúc nhận diện**, nhưng **không trì hoãn revoke credential** đang bị khai thác. Containment và evidence collection nên được thực hiện song song.

### 11.2. Nguồn chứng cứ

| Nguồn | Có thể cho biết | Giới hạn |
| --- | --- | --- |
| Atlassian Recent devices | Browser/OS/IP/last login tương tác | **Không hiển thị API-token calls** |
| Managed account Security | Phiên, user API tokens, 2SV | Cần quyền organization admin |
| Bitbucket Workspace Audit Log | Group, repo access, branch settings, keys, webhooks theo event rollout | **Không là log đầy đủ mọi clone/commit** |
| Atlassian Guard Audit | Events cấp tổ chức | Gói/linked organization/coverage khác nhau |
| Git commits/refs | SHA, file diff, tags, branch history | Author/committer text không xác thực identity tuyệt đối |
| Pull request activity | Author, approval, merge, comment | Không có mọi hành vi Git ngoài PR |
| Pipelines/deployments | Trigger, commit, job, runner, log, deploy | Log/artifact có retention, có thể chứa secrets |
| Runner/host EDR | Network, filesystem, process, containers | Chỉ IR/Forensics có quyền đọc |
| Cloud IAM/registry | Auth use, artifact push/pull, deployed resources | Do cloud/vendor quản lý |
| Webhook/CI vendor | Deliveries, API requests, permissions | Không phải mọi vendor lưu đủ lịch sử |
| SIEM/secret manager | Alert, token issuance, revocation, access | Phụ thuộc tích hợp |

### 11.3. Giới hạn Bitbucket Workspace Audit Log

Theo [Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/):

- Workspace admin có thể mở **Workspace settings → Security → Audit Log**.
- General workspace audit log được tài liệu mô tả **không bắt buộc Guard** cho các event chung.
- Log mặc định có thời gian lưu **30 ngày gần nhất**.
- Atlassian Guard có **enterprise audit** khi organization/workspace liên kết và subscription phù hợp.
- Một số sự kiện được **rollout tăng dần**; các tenant chưa chắc có mọi event.
- Log **không** bao gồm mọi lần đọc/clone source và toàn bộ Git history.

**Hành động cần làm sớm:** yêu cầu admin lưu các audit records liên quan vào evidence store được duyệt. **Không có audit event** không có nghĩa attacker chưa từng đọc source.

### 11.4. Mẫu timeline UTC (giả định)

```text
INC-LAB-2026-0142 — TRAINING DATA ONLY
2026-12-11T08:13:00Z  CI owner discovers token in unintended build log
2026-12-11T08:15:00Z  Incident commander and security notified
2026-12-11T08:17:00Z  Token resource/scope and exposure timestamp recorded
2026-12-11T08:20:00Z  Repo admin revokes compromised access token
2026-12-11T08:24:00Z  Sensitive deployments paused by approved owner
2026-12-11T08:35:00Z  Audit, PR, Git, CI and runner review begins
2026-12-11T09:10:00Z  Scope investigation continues; impact still UNKNOWN
2026-12-11T10:00:00Z  New read-only scoped identity created in clean store
2026-12-11T10:25:00Z  Legitimate CI restored after negative/positive checks

For each entry: timestamp, actor, action, evidence reference, confidence.
NO REAL TOKEN, KEY, PASSWORD OR AUTHORIZATION HEADER IN RECORDS.
```

### 11.5. Chain of custody và giới hạn chia sẻ

1. Ghi ai thu thập, nguồn, thời gian UTC, cách thu thập, nơi lưu.
2. Giữ **bản gốc không chỉnh sửa**, một **bản đã redact** cho việc cộng tác khi cần.
3. Hash artifacts/log files theo quy trình IR để kiểm chứng integrity.
4. Giới hạn người có quyền xem bằng chứng chứa source, dữ liệu khách hàng hoặc credential.
5. Ghi các lần truy cập và chuyển giao chứng cứ; không đưa bản gốc vào PR/wiki công khai.
6. Nếu bản evidence chứa raw secret, **thu hồi secret ở issuer** và bảo vệ evidence như dữ liệu nhạy cảm.
7. Phân biệt **điều đã xác minh**, **giả thuyết**, **chưa rõ**.

Một tệp sao chép thủ công không tự trở thành forensic image có chain of custody đầy đủ; phải theo quy trình chuyên trách.

## 12. Điều tra tác động tới repo, PR, Pipelines và release

### 12.1. Các câu hỏi mở rộng phạm vi

1. Identity có quyền **Read, Write hay Admin** tại repo/project/workspace nào?
2. Có nhóm/direct grant, bot token, SSH key hoặc OAuth grant mới?
3. Có branch restrictions, default reviewers, merge checks hoặc repo privacy thay đổi?
4. Có commit mới, merge bất thường, force push, branch deletion hoặc tag bị chuyển?
5. Có file `bitbucket-pipelines.yml`, scripts CI, Dockerfile, IaC hoặc runner labels bị sửa?
6. Có webhook URL mới gửi payload ra ngoài, hoặc webhook secret bị thay?
7. Có Pipelines custom/manual runs với secret production, hay deployment ngoài lịch?
8. Có package/image/version/digest bị thay so với bản đã review/scan?
9. Có cloud IAM actions, registry push/pull hoặc data access ở hệ thống đích?
10. Nếu không có log clone/download, **đánh giá quyền đọc source là unknown hay không có bằng chứng**, không khẳng định không bị lộ.
11. Có **credential thứ cấp** đã bị đọc/tạo, cho attacker tiếp tục truy cập sau revoke token đầu?
12. Khoảng thời gian nghi lộ bắt đầu từ khi nào — có cần điều tra trước alert không?

### 12.2. Bảng kiểm thay đổi bất thường

| Bề mặt | Dấu hiệu | Hành động |
| --- | --- | --- |
| Workspace/groups | Unknown Admin, membership mới | Ghi audit, revoke grants trái phép |
| Repo permissions | Read→Write/Admin bất thường | Đối chiếu ticket, thu hồi |
| Branch policies | Protected main bị mở, cho force push | Khôi phục theo baseline đã duyệt |
| PR workflow | Checks bị tắt, approvals lạ | Re-evaluate merges/PRs cùng kỳ |
| Repository privacy | Private→Public | Khôi phục privacy; đánh giá đã công khai dữ liệu gì |
| SSH keys/tokens | Key/token lạ, không rõ owner | Revoke và xác định scope |
| OAuth/apps/webhooks | Grant/URL lạ | Disable, đánh giá payload đã gửi |
| Pipelines/runner | Network egress, secret variable hoặc image lạ | Isolate, kiểm tra code và host |
| Packages/releases | New version, overwritten tag/digest | Tạm dừng deploy, đối chiếu provenance |
| Cloud IAM | Role, key, deployment bất thường | Kích hoạt cloud-IR runbook |

### 12.3. Kiểm tra lịch sử Git theo chế độ chỉ đọc

Dùng clone/worktree **tin cậy** và quyền được cấp; không chạy scripts từ commit nghi nhiễm khi chưa review:

```bash
# Đọc metadata 30 commit gần đây.
git log --all --date=iso-strict \
  --pretty=format:'%H | %ad | %an | %s' -n 30

# Xem refs/tags và đường thay đổi, không sửa repository.
git show-ref --heads --tags

# So tên file đổi giữa hai SHA đã kiểm chứng.
git diff --name-status GOOD_SHA SUSPECT_SHA

# So file pipeline nhưng tuyệt đối không thực thi nội dung nghi độc hại.
git diff GOOD_SHA SUSPECT_SHA -- bitbucket-pipelines.yml
```

`GOOD_SHA` và `SUSPECT_SHA` là placeholders phải thay bằng SHAs được xác minh. Không dùng `git reset --hard`, `git push --force` hoặc `git clean -fdx` trên nguồn evidence.

Git author/committer fields **có thể bị giả**, không tự xác định ai thực sự xác thực với Bitbucket; đối chiếu PR activity, signed commits và logs khi hỗ trợ. Trường hợp Git history đã rewrite có thể cần người có quyền quản trị/Atlassian Support phục hồi refs.

### 12.4. Khi secret bị commit vào Git

1. **Revoke ngay tại issuer**; không chờ dọn Git.
2. Xác định nơi xuất hiện: branch, history, PR diff, fork, builds, artifacts, caches, ticket.
3. Hạn chế tiếp tục lộ thông tin theo quy trình và lưu chứng cứ có phân quyền.
4. Xóa secret khỏi **source hiện hành** bằng PR được review.
5. Nếu cần rewrite Git history, lập **kế hoạch phối hợp** vì ảnh hưởng clones, forks, signed tags, PR links và releases.
6. Kiểm tra các bản sao ở caches/CI và vendor logs; không có cách nào bảo đảm attacker xóa bản đã lấy.
7. Rà soát secret dùng sai mục đích ở cloud/registry.
8. Thêm secret scanning và controls trong CI/pre-commit phù hợp.

**Xóa một dòng khỏi Git không làm secret bị lộ trở lại an toàn.** Không in secret trong issue chỉ để chứng minh finding.

### 12.5. Kiểm chứng release integrity

```text
Reviewed source SHA
  -> Trusted Pipelines run ID and build image
  -> Artifact/package digest and scan report
  -> Approved release request
  -> Deployment environment and run ID
  -> Actual running image + cloud audit
```

Nếu tag container `v1.2.3` bị đổi, một deploy bằng tag đó có thể kéo **digest khác** bản đã ký/scan. Đối chiếu digest bất biến, provenance và release approval. Không triển khai lại package nghi compromise để “xem chạy được không”.

### 12.6. Token chỉ Read không đồng nghĩa ít rủi ro

Một token Read vẫn có thể đọc Git history chứa IP, config, internal hostnames hoặc secret từng commit nhầm. Nếu service không log mọi lần clone, trạng thái exfiltration là **Unknown**. Hỏi Security/Privacy về đánh giá source, downstream secrets và nghĩa vụ báo cáo. Không đồng nhất repository Read với quyền cloud hoặc với “không có tác động”.

## 13. Phục hồi sau containment: không đưa secret mới vào môi trường bẩn

### 13.1. Điều kiện trước khi tái cấp quyền

- Secret đã revoke ở issuer, không chỉ bị ẩn trong Bitbucket.
- Email/IdP/2SV/sessions đã được rà soát nếu account compromise.
- OAuth, SSH keys, webhooks, resource tokens, bots và IAM đã review.
- Runner, laptop, CI logs/code và secret store có khả năng bị kiểm soát đã **được xác minh sạch hoặc dựng lại** theo IR policy.
- Branch rules/merge checks/deployment permissions đã đối chiếu baseline.
- Incident commander cho phép khôi phục theo trình tự rủi ro.
- Có owner chịu trách nhiệm test, audit và rollback.

### 13.2. Reissue credential mới theo least privilege

| Thuộc tính | Thiết kế phục hồi |
| --- | --- |
| Scope | Repo cụ thể hơn project/workspace nếu đủ |
| Permission | Read thay Write/Admin khi không cần ghi |
| Identity | Service identity riêng, tránh dùng human Admin account |
| Expiry | Giới hạn lifetime, review định kỳ |
| Storage | Secret manager hoặc Secured variable đúng environment |
| Network | ACL/egress và runner isolation phù hợp |
| Execution | Branch, reviewed pipeline, deployment approval |
| Traceability | Token label, owner, issuer, expiry, consumer, ticket |
| Emergency | Revoke owner và phương án failover rõ ràng |
| Cloud | OIDC/workload federation nếu hỗ trợ policy hẹp |

Tạo secret mới **trước khi sửa môi trường lộ** sẽ khiến secret mới có thể lại bị đánh cắp ngay. Cần xử lý nguyên nhân gốc trước.

### 13.3. Thứ tự khôi phục khuyến nghị

1. Trên repo lab, khôi phục **read-only** API/Git integration.
2. Mở lại unit tests và build không cần production secrets.
3. Khôi phục scanner/Code Insights status với permissions đúng.
4. Kiểm tra artifact provenance, package read/write identity riêng.
5. Khôi phục staging, smoke tests và monitoring.
6. Production deploy chỉ sau **independent approval**, đúng source SHA/digest và cloud role hẹp.
7. Kích hoạt alert/audit, tiếp tục theo dõi.
8. Không đóng incident chỉ vì một build CI xanh.

### 13.4. Phép kiểm deny-old / allow-new

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Token cũ đã revoke | Yêu cầu được phép thử bị reject 401/403 hoặc issuer báo revoked |
| Token mới Read | GET/clone **repo lab** được |
| Token mới Read | Push/Admin API **bị từ chối** |
| Repo token | Không truy cập được repo ngoài phạm vi |
| OAuth grant bị revoke | App không còn truy cập bằng grant cũ |
| Personal/Repository SSH key đã gỡ | Key cũ không authenticate với resource đó |
| Staging variable mới | Job staging hợp lệ hoạt động |
| Production secret | Không có mặt trong PR build/step thường |
| Production allowlist | User được phép chạy, user test ngoài quyền bị chặn (Premium) |
| Webhook | Chữ ký mới được xác nhận, chữ ký giả bị chặn |

**Chỉ thử với resource/identity có quyền.** Không lưu raw revoked token vào shell script/test log hoặc gửi token cũ trong HTTP request từ máy không tin cậy. Có thể dùng trạng thái `Revoked`/issuer logs; nếu cần negative test thật, nhóm IR quản lý credential an toàn.

### 13.5. Khi nào phải dựng lại runner?

- Chỉ lộ API token trong ticket, endpoint sạch: thường **revoke + audit + fix leak path**.
- Có malware/root access/Docker socket abuse trên runner: cân nhắc **rebuild trusted image/host** sau bảo toàn chứng cứ.
- Attacker tạo OAuth apps/tokens mới: phải gỡ grants và role, không chỉ đổi password.
- Branch bị rewrite: khôi phục từ known-good source theo release process, không tự chạy code nghi nhiễm.

Một runner `Offline` **không tự chứng minh credential đã bị revoked**. Đó là hai kiểm tra khác nhau: host integrity và issuer revocation.

## 14. Truyền thông, escalation và trách nhiệm pháp lý

### 14.1. Ai cần biết điều gì?

| Đối tượng | Khi nào | Nội dung được phép chia sẻ |
| --- | --- | --- |
| Incident Commander/On-call | Ngay khi có nghi vấn đáng tin | Asset, dấu hiệu, mức ưu tiên tạm, hành động cần phê duyệt |
| Atlassian Organization/Identity Admin | User/SSO/session/API token compromise | Account identifier, device/token metadata |
| Workspace/Repo Admin | Resource token, branch, SSH, webhook, permissions | Resource IDs, scopes, thay đổi cần đối soát |
| CI/Platform/Cloud Owner | Pipelines, runner, external secrets, deployments | Affected runners/jobs/roles và tình trạng release |
| Security/Forensics | Mọi incident quan trọng | Evidence refs/timeline trong kênh phân quyền |
| Privacy/Legal/Compliance | Có khả năng ảnh hưởng dữ liệu cần bảo vệ | Bằng chứng, phạm vi, nghĩa vụ thông báo |
| Release/Product Owner | Ảnh hưởng tới việc phát hành/downtime | Những bước đã dừng/được phép làm tiếp |
| Atlassian/Vendor Support | Khóa quyền lỗi, account recovery, provider incident | Ticket đã redact, không raw secret |
| Khách hàng/đối tác | Theo quyết định có thẩm quyền | Thông tin chính xác và được chấp thuận |

Không gửi thông báo công khai rằng “dữ liệu đã bị đánh cắp” khi điều đó mới là giả thuyết. Nhưng cũng không viết “không có xâm nhập” chỉ vì thiếu logs.

### 14.2. Mẫu thông báo ban đầu

```text
Subject: [SECURITY INCIDENT] Suspected Bitbucket account/token compromise
Incident ID:
Detected at UTC:
Reported by:
Provisional severity:
Affected workspace/project/repo/environment:
Credential type:
Credential label / fingerprint (redacted, NEVER value):
Evidence refs (restricted access):
Containment status:
Known / suspected / unknown impact:
Production deployment status:
Incident commander:
Approver and owner for next action:
Next internal update:
```

Kênh truyền thông phải **độc lập với tài khoản đang nghi bị chiếm**. Chỉ đưa link tới evidence store phân quyền, không đính kèm token, recovery codes, raw CI environment hoặc private key.

### 14.3. Liên hệ Atlassian Support/Vendor

- Tài khoản bị lock/không khôi phục được: dùng official **Atlassian Account recovery** và org admin.
- Vendor OAuth App/Marketplace bị compromise: liên hệ vendor security và Atlassian, đồng thời revoke grants/consumer khi cần.
- Cloud secrets ngoài Bitbucket: theo **incident runbook của AWS/Azure/GCP/registry**, không trông chờ Bitbucket thu hồi giúp.
- Khi phải gửi audit export, dùng kênh được phê duyệt và redact theo quyền. Không upload source private ra website scanner/người hỗ trợ không được phép.
- Nếu nghi lỗi bảo mật của Atlassian, dùng kênh báo cáo security/vulnerability theo policy, không đăng payload lên community forum công khai.

## 15. Tiêu chí đóng sự cố, giám sát và phòng ngừa tái diễn

### 15.1. Điều gì chứng minh đã phục hồi?

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| Account identity contained | Password/SSO/sessions/2SV được xử lý nếu bị ảnh hưởng |
| Tất cả secrets đã thu hồi | Revoke đúng issuer; không chỉ xóa biến Bitbucket |
| Secondary paths đã rà soát | OAuth, SSH, bots, webhook, resource tokens, IAM |
| Git integrity | Protected branches, code, tags, default reviewers/merge checks đối soát |
| CI/runner integrity | Scripts, runner hosts, images, build logs/artifacts đã review |
| Release integrity | Commit SHA, digest, pipeline run, deployment records khớp |
| Data impact assessed | Read/exfiltration/PII: Confirmed/Suspected/Unknown có lý do |
| Evidence preserved | Audit/Git/CI/cloud/vendor logs lưu theo policy |
| Negative access tests | Old denied, out-of-scope denied |
| Positive access tests | Legitimate new identity được làm đúng nhiệm vụ |
| Monitoring restored | Alerts/audit log forwarding, owners và retention |
| Communications approved | Security/Legal/Privacy quyết định nếu cần |
| Root cause fixed | Leak source/device/CI permissions thực sự được giải quyết |
| Independent closure | Incident commander và security owner phê duyệt |

**Không đóng incident chỉ vì request cũ trả 401 hoặc một build CI đã xanh.** Mỗi phép thử chỉ xác nhận một đường truy cập cụ thể.

### 15.2. Các tín hiệu tiếp tục theo dõi

- New tokens, SSH keys, OAuth apps và workspace group changes.
- Permission escalations, repo privacy, branch restrictions, default reviewers.
- Force pushes, branch deletes, suspicious PR merges/declines.
- Pipelines custom/manual runs và runner registrations bất thường.
- Webhook URL/signature failures và delivery volume lạ.
- Cloud IAM calls, deploys, registry pushes/tag changes và data reads.
- Secret xuất hiện lại trong Git/log/artifacts/tickets.
- Reports/merge checks/security scans bị disable.
- Requests với credential cũ **nếu issuer cung cấp log tương ứng**; không mặc định có per-token failure feed.

### 15.3. Biện pháp giảm xác suất tái diễn

1. **Token inventory** với owner, issuer, scopes, expiry, consumers và quy trình revoke.
2. **Least privilege**: ưu tiên repo token cho một repo, không dùng workspace token rộng.
3. **MFA/SSO/managed account policies** cùng recovery flow đã kiểm tra.
4. **OIDC hoặc short-lived credentials** để giảm static cloud keys.
5. **Branch restrictions + PR review + merge checks** enforced theo khả năng plan.
6. **Pipelines secured variables** đặt scope phù hợp, không in secrets vào logs/artifacts.
7. **Secret scanning**, artifact hygiene và triage mới/old findings.
8. **Self-hosted runner isolation** với network ACL, endpoint protection, trusted images.
9. **Webhook HMAC** và xử lý replay/duplicate events.
10. **Audit retention** đủ policy, sự kiện quan trọng đưa vào SIEM nếu được phép.
11. **Tabletop exercises**, diễn tập thu hồi credential theo từng loại.
12. Định kỳ kiểm tra **positive/negative authorization** sau đổi nhân sự, scope và repo.

### 15.4. Retrospective không đổ lỗi

Hậu kiểm nên hỏi:

- Vì sao token được cấp scope lớn hơn nhu cầu?
- Vì sao token tồn tại trên máy/log có người không cần xem?
- Phát hiện mất bao lâu? Chỉ số alert nào thiếu?
- Tại sao khó xác định token issuer/owner/consumer?
- Revoke ở đúng hệ thống có diễn ra theo chuẩn không?
- Có lỗi thiết kế khiến rotation để token cũ tiếp tục có hiệu lực?
- Có phụ thuộc một admin duy nhất nên khó xử lý lúc đêm khuya không?
- Evidence bị mất do retention hoặc permission nào?
- CI hoặc runner nào đã nhận secrets khi không thực sự cần?
- Cần sửa playbook, đào tạo, công cụ và quyền gì để giảm thời gian khôi phục?

Gắn action items với **owner, priority, due date, verification method**. Không kết thúc retrospective bằng tuyên bố chung “cẩn thận hơn”.

## 16. Ba case study về account và token compromise

### 16.1. Tình huống A — API token repo Read xuất hiện trong CI log

**Bối cảnh giả định:** token `checkout-read-ci` của repo `acme-lab/checkout-api-training` bị in trong log của một job chạy tuần trước.

Diễn tiến:

1. CI owner báo security và lập ticket có link log **phân quyền**, không quote secret.
2. Repo admin xác nhận token là **Repository Access Token**, Read scope, danh sách consumers.
3. Ghi metadata created/expiry và lần job in secret, **revoke ngay**.
4. Giảm quyền đọc logs, xem logs/artifacts liên quan; không xóa evidence chưa bảo toàn.
5. Điều tra khả năng đọc Git source/history qua token; **không có Git changes là chưa đủ** để kết luận không exfiltrate.
6. Review script vì sao in `Authorization`/credential, tắt verbose logging và sửa code.
7. Từ môi trường sạch, cấp token mới Read chỉ repo cần, có expiry; cập nhật CI secret store.
8. Test token cũ denied, token mới clone lab được nhưng push bị từ chối.
9. Rà soát secret có thể nằm trong source repo; đánh giá impact.
10. Security xác nhận monitoring và release của các jobs cần token hoạt động an toàn.

**Sai lầm dễ mắc:** bấm **Rotate** rồi nghĩ token cũ mất hiệu lực ngay. Với resource access tokens, Atlassian có grace period; khi **đã lộ**, chọn **Revoke**.

### 16.2. Tình huống B — Workspace Admin thấy thiết bị đăng nhập lạ

**Bối cảnh giả định:** một Workspace Admin nhận email đăng nhập từ thiết bị không nhận ra, đồng thời Bitbucket Audit Log có event branch restriction thay đổi.

1. Liên hệ org security qua kênh độc lập, không nhấp link email nghi phishing.
2. Identity admin kiểm tra Recent devices, ghi metadata đã redact, **logout phiên lạ** và bảo vệ password/IdP/2SV.
3. Nếu managed account, admin thu hồi API tokens nghi lộ trong **Directory → Users → Security**; rà soát OAuth authorizations/personal SSH keys.
4. Workspace admin khác kiểm tra groups, direct grants, branch policies, repo visibility, webhooks, token inventory, project permissions.
5. Bảo vệ `main` và tạm dừng release nhạy cảm; rà soát commits/PR merges trong khoảng restrictions bị nới.
6. Kiểm tra có token/SSH key/admin được tạo mới làm persistence không.
7. Khôi phục settings theo baseline và review bởi **người khác**; không cho chính account nghi bị chiếm tự ký duyệt toàn bộ.
8. Kiểm tra auth sessions và token cũ đã bị chặn; restore theo thứ tự rủi ro.
9. Đánh giá source read/data exposure và downstream cloud credentials, không chỉ Git write.
10. Báo cáo xác thực bằng timeline, logs và decisions.

**Sai lầm dễ mắc:** chỉ đổi password, bỏ qua OAuth, SSH, user API token và grants attacker tạo sau khi đăng nhập.

### 16.3. Tình huống C — Production token lộ qua pipeline/runner

**Bối cảnh giả định:** build dùng self-hosted runner vô tình gửi secret từ deployment environment sang log/artifact; cloud provider báo IAM activity bất thường.

1. Incident commander đặt mức ưu tiên cao, yêu cầu cloud owner **revoke production IAM credential ngay tại issuer**.
2. Dừng/cô lập jobs hoặc runner nghi nhiễm theo policy, ghi host/build/deploy IDs.
3. **Không re-run pipeline** đang có script nghi độc hại với token mới.
4. Thu thập logs, CI artifacts, cloud audit, runner EDR và pipeline diff theo quyền.
5. Kiểm tra `deployment: production`, branch restrictions, variable scopes và script thay đổi.
6. Nếu có dấu hiệu host compromise, rebuild runner từ nguồn tin cậy sau forensic preservation.
7. Chuyển sang OIDC/cloud role hẹp nếu có thể, không đưa static token vào repository-level variable.
8. Kiểm tra artifact digest và production deployment integrity; rollback nếu incident commander phê duyệt.
9. Test CI/test không có prod secrets, staging trước, production sau độc lập release approval.
10. Audit các access mới và đóng case khi các điều kiện closure đạt.

**Sai lầm dễ mắc:** xóa `PROD_TOKEN` trong Bitbucket rồi nghĩ kẻ tấn công không thể tiếp tục dùng key đã sao chép tại cloud provider.

## 17. Checklist ứng phó thực tế

Checklist dưới đây là khung để người được ủy quyền dùng cùng quy trình incident của tổ chức, **không phải giấy phép tự revoke credential người khác**.

### 17.1. Ngay khi phát hiện

- [ ] Có incident ID, incident commander, on-call security và kênh liên lạc tin cậy.
- [ ] Xác định loại credential: account/session, user API token, resource token, OAuth, SSH, webhook, cloud IAM hoặc runner.
- [ ] Xác định **issuer**, resource, owner, scopes, expiry và exposure window.
- [ ] Ghi **token label/fingerprint đã redact**, không giữ value trong ticket.
- [ ] Đánh giá production/admin/data-impact và severity tạm.
- [ ] Revoke đúng **issuer** khi nghi lộ, ghi thời điểm và người phê duyệt/thực hiện.
- [ ] Với account: xử lý IdP/password, devices/sessions, API tokens, 2SV.
- [ ] Với CI/runner: cô lập jobs/host theo policy, không chạy code nghi độc hại với secrets mới.
- [ ] Xác định có phải tạm dừng production deployment không.
- [ ] Bảo toàn logs/PR/Git/CI/cloud evidence cần thiết trước khi hết hạn.
- [ ] Thông báo integration owner về tác động khi revoke mà không tiết lộ secret.

### 17.2. Trong quá trình điều tra

- [ ] Rà workspace/project/repository membership, direct grants, group Admin.
- [ ] Rà user/resource tokens, OAuth grants/consumers, SSH/access keys, webhook URL/secret.
- [ ] Rà branch restrictions, merge checks, default reviewers và repository visibility.
- [ ] Rà commits/tags/force pushes/PR merges trong khoảng nghi xâm nhập.
- [ ] Rà Pipelines YAML, runner registrations, scripts, secrets, logs và artifacts.
- [ ] Rà cloud IAM, registry/package, deployments, vendor CI và secret manager access.
- [ ] Đánh giá **read-only source exfiltration**, kể cả khi không có Git write events.
- [ ] Ghi Confirmed/Suspected/Unknown cho dữ liệu và hành động chưa có logs.
- [ ] Kiểm tra các backdoor/secondary access paths sau khi revoke.
- [ ] Escalate tới Privacy/Legal khi dữ liệu bị quản lý theo luật/hợp đồng có thể bị ảnh hưởng.

### 17.3. Trước khi mở lại production

- [ ] Host/runner/pipeline/script/image đã trusted.
- [ ] New credentials có scopes, expiry và owner tối thiểu.
- [ ] Old credentials revoked, unauthorized OAuth/SSH/grants đã được gỡ.
- [ ] Protected branches/merge checks/deployment permissions đã kiểm tra.
- [ ] Artifact digest, source SHA, scan/test run và approvals khớp.
- [ ] **Old denied**, **new allowed**, **out-of-scope denied** được xác minh an toàn.
- [ ] Staging smoke tests đạt; production approval là người có thẩm quyền độc lập.
- [ ] Monitoring/audit/alert/rollback đã khôi phục.
- [ ] Incident commander xác nhận việc release có thể tiếp tục.

### 17.4. Bảng định tuyến thao tác

| Vấn đề | Nơi containment | Nơi khôi phục |
| --- | --- | --- |
| Atlassian login/session | Recent devices, account/IdP admin | Tài khoản sạch và 2SV |
| User API token | Atlassian Account Security → API tokens | Token có scopes/expiry mới |
| Repo token | Repository settings → Security → Access tokens | Repo token Read/Write đúng nhiệm vụ |
| Project token | Project settings → Security → Access tokens | Project token khi thực sự cần |
| Workspace token | Workspace settings → Security → Access tokens | Chia nhỏ scope nếu có thể |
| OAuth app grant | Personal Bitbucket settings → App authorizations | Re-authorize app đủ quyền, đã review |
| OAuth consumer | Workspace settings → OAuth consumers | Consumer/client secret mới |
| Personal SSH key | Personal Bitbucket settings → SSH keys | Key pair mới, gỡ key cũ ở các hosts khác |
| Repository Access Key | Repository settings → Security → Access keys | Read-only service SSH key mới |
| Production cloud key | Revoke tại AWS/Azure/GCP/vendor issuer | IAM role/OIDC và CI đã trusted |
| Runner credential | Disable/delete runner, cô lập host nếu cần | Runner từ host/image sạch |
| Webhook HMAC secret | Bitbucket Webhook settings và receiver | HMAC secret mới, reject chữ ký giả |

## 18. Bảng xử lý lỗi thường gặp

| Triệu chứng | Sai lầm thường gặp | Hướng xử lý |
| --- | --- | --- |
| Recent devices không có login lạ | Kết luận API token không bị dùng | API token calls không hiển thị ở đó; xem token/audit/provider logs |
| Đã đổi password nhưng bot vẫn truy cập | Nghĩ đổi password revoke tokens | Revoke API/resource/OAuth tokens riêng |
| Log out all devices nhưng còn session hiện tại | Không biết UI giữ current session | Log out current session riêng nếu muốn |
| Managed-account password reset chưa sign-out ngay | Nghĩ hành động không có hiệu lực | Theo dõi khoảng thời gian tối đa tài liệu nêu, dùng controls khác nếu đang tấn công |
| Tìm user API token trong repo settings | Nhầm issuer | Atlassian Account API tokens |
| Repo token đã revoke nhưng bot vẫn chạy | Bot có credentials khác | Lập inventory issuer/consumers, kiểm tra secret source |
| Sau Rotate, token cũ còn dùng được | Không hiểu 30-minute grace | Dùng Revoke khi cần ngắt ngay |
| Workspace token revoke làm nhiều CI lỗi | Scope và consumers rất rộng | Contain trước; reissue theo repo/project và staged restore |
| Workspace admin không revoke được token user | User account không managed / thiếu org quyền | Nhờ user/identity admin/Support đúng scope |
| OAuth access token expired nhưng app vẫn có quyền | Refresh token/authorization còn | Revoke grants/consumer theo đúng issuer |
| Gỡ SSH key Bitbucket nhưng máy khác vẫn cho phép | Key reuse nhiều hosts | Rà tất cả nơi public key được trust |
| Repo access key Read bị lộ coi là không đáng kể | Bỏ qua source/IP exfiltration | Kiểm tra Git history/sensitive info và đánh giá read impact |
| Secured variable đã xóa nhưng IAM key còn active | Chưa revoke ở cloud | Disable/revoke tại issuer |
| Runner Offline nhưng attacker vẫn dùng cloud key | Runner status không phải issuer revocation | Revoke cloud secret riêng |
| Webhook secret đổi nhưng receiver nhận chữ ký cũ | Receiver chưa đổi/cắt secret | Đồng bộ cả hai đầu, kiểm thử reject |
| HMAC hợp lệ nhưng event giả được gửi lại | Thiếu replay protection | Idempotency/event IDs và policy TTL |
| Bitbucket audit không có commits | Tưởng audit là full Git history | Kết hợp Git, PR activity, Pipelines, cloud logs |
| Audit thiếu event mong đợi | Rollout/plan/retention khác | Ghi Unknown và tìm evidence khác |
| Git author trông đúng người | Author metadata có thể giả | Đối chiếu signed commits, PR, identity logs |
| PR merged dù checks failed | Direct push hoặc permissions sai | Branch restriction và review controls |
| Secret bị xóa khỏi log UI | Nghĩ mọi bản sao biến mất | Revoke và rà exports/artifacts/caches |
| Xóa Git history rồi token vẫn còn truy cập | Git rewrite không phải revoke | Revoke ở issuer trước |
| Rebuild runner làm mất evidence | Dọn host trước triage | IR capture logs/snapshot theo policy |
| Token mới bị lộ ngay | Môi trường/CI leak path chưa được sửa | Cô lập và remediate trước reissue |
| Legacy app password 401 | Ngỡ attacker đã đổi mật khẩu | Kiểm tra mốc app password bị vô hiệu 09/06/2026 |
| Không thấy data exfil event | Tự khẳng định zero impact | Ghi Confirmed/Suspected/Unknown |
| Revoke xong build/deploy fail | Integration cần token mới | Staged recovery với least privilege |
| Không có người Admin dự phòng | Single-point-of-failure | Escalation/break-glass/Support theo policy |
| CI xanh nên incident được đóng | Chưa rà secondary access | Áp closure checklist và approval |

## 19. Bài thực hành tabletop/lab: token bị lộ trong CI log

### 19.1. Môi trường và giới hạn an toàn

**Chỉ thực hành trên repository lab riêng hoặc mô phỏng trên giấy.** Không thu hồi credential thật của đồng nghiệp, không thử đăng nhập bằng token lạ và không sửa settings production.

```text
Workspace lab: acme-security-lab
Repository lab: checkout-api-training
Incident: INC-LAB-2026-0142
Credential label: checkout-read-ci-training
Credential type: Repository Access Token
Scopes: Repository Read
Suspected leak: FAKE value displayed in a simulated CI log
Communication channel: security-incident-lab
Incident commander: tabletop facilitator

ALL NAMES, EVENTS AND TIMES ARE FICTIONAL.
```

Nếu muốn thử revoke **thật trong lab**, hãy tạo token **mới, riêng cho test**, chỉ Read trên repo không chứa dữ liệu nhạy cảm, có admin phê duyệt và biết rằng thao tác revoke làm job dùng token đó bị gián đoạn. Không lưu value token vào bài nộp hoặc màn hình chia sẻ.

### 19.2. Bài A — Nhận diện và đánh giá

1. Liệt kê sự khác biệt giữa **user API token** và **repository access token** về issuer, phạm vi và nơi revoke.
2. Phân biệt personal SSH key, read-only repository access key, OAuth app grant và webhook secret.
3. Tạo bảng đánh giá blast radius cho token Repo Read so với Workspace Write.
4. Phân tích vì sao source code có thể đã bị đọc dù audit không có Git changes.
5. Liệt kê năm loại secondary credentials mà user admin compromise có thể tạo/đọc.
6. Ghi trạng thái **Confirmed, Suspected, Unknown** cho từng loại dữ liệu có thể bị lộ.
7. Chỉ rõ người nào trong RACI có quyền thực hiện revoke; không tự cấp Admin.

### 19.3. Bài B — Mô phỏng 15 phút đầu

1. Nhận alert giả: “token value xuất hiện trong build log”.
2. Tạo incident ID và chọn kênh liên lạc độc lập với account nghi bị chiếm.
3. Ghi metadata: token label, repo, scope, timestamp, log ref đã redact.
4. Chọn đúng **Revoke** tại Repository settings; giải thích vì sao Rotate có thể chưa dừng old token ngay.
5. Ghi danh sách legitimate consumers sẽ bị gián đoạn.
6. Quyết định có cần dừng production deployment dựa vào scopes/bằng chứng hay không.
7. Bảo toàn audit/build records theo retention và phân quyền.
8. Viết hai dòng incident update: việc đã xác nhận và điều còn chưa rõ.

### 19.4. Bài C — Định vị nơi quản trị

Không cần thực sự bấm revoke nếu không có quyền:

- Xác định trang **Atlassian Recent devices** và cách logout all, lưu ý current session.
- Xác định **Atlassian API tokens** cho user và managed account.
- Xác định **Repo/Project/Workspace Access tokens** trong Settings đúng resource.
- Xác định **Personal Bitbucket app authorizations**, OAuth consumers.
- Xác định **Personal SSH keys** và **Repository Access keys**.
- Xác định trang **Pipelines variables/Deployments**, Runner settings và Webhooks.
- Xác định Workspace Audit Log và giới hạn **30 ngày mặc định**.
- Xác định nguồn Git/PR/Pipelines/Cloud cần kết hợp để điều tra.

### 19.5. Bài D — Kế hoạch phục hồi

1. Mô phỏng issuer xác nhận token cũ `Revoked`.
2. Thiết kế token mới **Read**, một repo, có expiry và owner.
3. Nêu cách xác minh **GET allowed** và **Write/Admin denied** trên repo lab.
4. Giải thích lý do phải review CI scripts/runner **trước** khi chứa secret mới.
5. Giả sử secret xuất hiện trong Git: nêu lý do revoke trước history rewrite.
6. Giả sử webhook secret bị lộ: nêu thao tác ở **Bitbucket và receiver**.
7. Thiết kế restore **test → staging → production**, có release approver độc lập.
8. Đề xuất ba alerts phát hiện tạo token/SSH/grants ngoài kế hoạch.
9. Điền closure checklist với một tiêu chí chưa đạt; giải thích vì sao chưa đóng incident.

### 19.6. Mẫu báo cáo lab

```text
Incident ID:
Detected UTC:
Participants/RACI:
Credential type and issuer:
Token label/fingerprint (NO VALUE):
Affected resource/scope:
Potential blast radius:
Evidence references with restricted access:
Containment action and time:
Business interruption:
Additional access paths investigated:
Git/PR/CI/cloud checks:
Data impact (Confirmed/Suspected/Unknown):
New credential design and owner:
Negative access tests:
Positive access tests:
Restore approval:
Monitoring:
Closure status:
Three action items with owner and due date:
```

### 19.7. Tiêu chí chấm

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| Phân loại đúng | Account/session vs user/resource token vs OAuth/SSH/cloud |
| Triage đúng | Scopes, blast radius, business impact và severity |
| First response | Kênh tin cậy, incident owner, revoke đúng issuer |
| Rotate vs Revoke | Hiểu grace period và lựa chọn containment phù hợp |
| Evidence | UTC, log nguồn, chain of custody, không lộ token |
| Account handling | Sessions/IdP/2SV và API-token revocation tách biệt |
| CI/runner | Revoke external secrets và trust verification |
| Git/integrity | SHA/branch/CI/deployment review không phá evidence |
| Privacy | Confirmed/Suspected/Unknown thay vì đoán |
| Recovery | Least privilege và trusted environment trước reissue |
| Negative tests | Old và out-of-scope denied |
| Positive tests | New identity làm đúng nhiệm vụ |
| Closure | Audit, monitoring, approval và retrospective |

## 20. Câu hỏi tự kiểm tra

1. “Tài khoản bị chiếm” khác “token bị lộ” ở phạm vi điều tra nào?
2. Vì sao không được đưa raw token vào ticket/chat?
3. Khi production cloud token nghi lộ, phải revoke ở đâu?
4. Có nên giữ token active để đợi thu đủ logs không?
5. Recent devices có hiển thị lời gọi bằng API token không?
6. “Log out of all devices” có tự logout current session không?
7. Managed account admin thu hồi user API token ở đâu?
8. Password reset managed account có thể mất khoảng bao lâu để logout sessions?
9. Vì sao đổi password không đủ khi API/OAuth token cũng nghi bị lộ?
10. User API token và repository access token được revoke ở hai nơi nào?
11. Project/Workspace Access Tokens thường phụ thuộc gói nào?
12. Rotation có thể giữ old token active tối đa khoảng bao lâu theo docs?
13. Trong incident đã xác nhận lộ token, nên Rotate hay Revoke?
14. Một OAuth access token đã expired có chứng minh consumer/refresh grant không còn không?
15. Delete OAuth consumer ảnh hưởng gì tới các linked tokens?
16. Personal SSH private key bị lộ phải rà host nào ngoài Bitbucket?
17. Repository Access Key Read-only có nguy cơ lộ thông tin gì?
18. Xóa Pipelines Secured variable có revoke IAM key bên AWS không?
19. Runner Offline có chứng minh credential external đã bị thu hồi không?
20. Khi nào nên rebuild runner thay vì restart?
21. Webhook secret bị lộ cần đổi ở những đầu nào?
22. HMAC chữ ký đúng có tự ngăn replay không?
23. Workspace Audit Log giữ bao nhiêu ngày mặc định theo Atlassian docs?
24. Có log đầy đủ mọi Git commit/clone trong workspace audit không?
25. Vì sao thiếu audit event chưa đủ kết luận “không exfiltration”?
26. Git author field có phải bằng chứng user đăng nhập thực hiện push không?
27. Vì sao phải rà branch restrictions và merge checks sau admin compromise?
28. Tại sao repo Read token vẫn có thể gây incident nghiêm trọng?
29. Khi secret bị commit, hành động quan trọng trước history rewrite là gì?
30. Tag container bị overwrite làm thay đổi integrity evidence như thế nào?
31. “Deny old / allow new / deny out-of-scope” kiểm tra điều gì?
32. Vì sao token mới có thể bị lộ ngay sau khi cấp nếu không sửa nguồn leak?
33. Ai cần phê duyệt mở lại production deploy?
34. Một build CI xanh đã đủ đóng incident chưa? Vì sao?
35. Khi nghi dữ liệu khách hàng bị đọc nhưng log thiếu, nên báo cáo ra sao?
36. Token scopes và repository roles liên quan tới blast radius thế nào?
37. Những nguồn chứng cứ nào nằm ngoài Bitbucket Cloud?
38. Vì sao kênh thông tin khẩn cấp nên tách khỏi account nghi bị chiếm?
39. Thế nào là bằng chứng về **đường truy cập thứ cấp**?
40. Retrospective nên tạo action items với những trường nào?

## 21. Tài liệu tham khảo chính thức

### Atlassian Account, sessions và user API tokens

- [Manage recently used devices for your Atlassian account](https://support.atlassian.com/atlassian-account/docs/manage-recently-used-devices-for-your-atlassian-account/): xem IP/device, logout một/tất cả sessions, API-token calls không hiện.
- [Protect your Atlassian account](https://support.atlassian.com/atlassian-account/docs/protect-your-atlassian-account/): password, 2SV và bảo vệ tài khoản.
- [Make changes to a managed account](https://support.atlassian.com/user-management/docs/make-changes-to-a-managed-user-account/): managed user, force device logout, reset password, revoke user API tokens.
- [Authentication policy settings for organizations](https://support.atlassian.com/security-and-access-policies/docs/authentication-policy-settings-for-your-organizations/): API tokens/session reset/expiration và cấu hình chính sách.
- [Manage API tokens for your Atlassian account](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/): revoke individual/all tokens và expiry.
- [Revoke an API token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-api-token/): cách tới user API tokens từ Bitbucket Cloud.
- [Revoke an app password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/): thời điểm thay bằng API tokens 2025–2026.

### Bitbucket resource access tokens, OAuth và SSH

- [Revoke a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-repository-access-token/): Repo Admin, Security → Access tokens.
- [Revoke a project access token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-project-access-token/): Project Admin, Premium.
- [Revoke a workspace access token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-workspace-access-token/): Workspace Admin, Premium.
- [Rotate a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/): grace period của old token.
- [Rotate a project access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-project/): rotation trên project.
- [Rotate a workspace access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-workspace/): rotation trên workspace.
- [Revoke App Authorization from a Bitbucket Account](https://support.atlassian.com/bitbucket-cloud/kb/revoke-app-authorization-from-a-bitbucket-account/): app authorizations.
- [Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/): OAuth consumers, delete và linked tokens.
- [Personal SSH keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-linux/): account keys.
- [Repository Access keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/): read-only SSH keys.

### Audit, Pipelines, webhook và release governance

- [Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/): default 30-day log, event coverage, Guard.
- [Audit log activities database](https://support.atlassian.com/security-and-access-policies/docs/audit-log-activities-database/): organization event taxonomy.
- [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): secured variables, scope và masking.
- [Recommended practices for managing secret data in Pipelines](https://support.atlassian.com/bitbucket-cloud/kb/recommended-practices-for-managing-secret-data-in-bitbucket-pipelines/): keys, artifacts, external secret providers.
- [Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): webhook secret, HMAC `X-Hub-Signature`.
- [Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/): self-hosted runner management.
- [Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): branch restrictions.
- [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): approvals/build checks và enforcement.
- [Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/): short-lived cloud identity.

### Khung quản lý incident

- [NIST SP 800-61 Revision 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final): Computer Security Incident Handling Guide — incident response trong quản lý rủi ro.
- [NIST SP 800-61 Revision 2 (historical)](https://csrc.nist.gov/pubs/sp/800/61/r2/final): tài liệu lịch sử về các giai đoạn IR, không nên coi là bản hiện hành.

> **Ghi nhớ:** Khi tài khoản hoặc token Bitbucket Cloud bị xâm phạm, hãy **báo cáo qua kênh đáng tin → nhận diện credential/issuer/scopes → revoke quyền bị nghi lộ → bảo toàn chứng cứ → điều tra đường truy cập thứ cấp và tác động Git/CI/cloud → khắc phục nguồn lộ → cấp lại quyền tối thiểu trong môi trường sạch → kiểm tra old denied/new allowed/out-of-scope denied → đóng case có phê duyệt**. **Đổi password, xóa Secured variable, tắt runner hoặc chỉ Rotate token có grace period** đều không tự thay thế việc thu hồi quyền ở issuer.
