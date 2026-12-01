# Cấp quyền truy cập tạm mà không phát tán bí mật dùng chung

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **mật khẩu, API key và token dùng chung lâu dài** tạo ra rủi ro trong môi trường phát triển, đặc biệt khi nhiều người hoặc workspace cùng sử dụng.
2. Phân biệt **danh tính (identity), quyền (authorization/grant), phiên (session), credential tạm thời, lease, thời hạn hết hiệu lực và hành động thu hồi**.
3. Thiết kế luồng **đăng nhập SSO, liên kết danh tính (federation), Just-in-Time (JIT) access, least privilege** và **cấp credential ngắn hạn** cho developer, remote workspace, CI và ứng dụng chạy trong sandbox.
4. Lựa chọn cơ chế phù hợp: OIDC/OAuth federation, cloud STS, workload identity, secret broker, database dynamic credentials hoặc SSH certificates; hiểu điều kiện và giới hạn từng cơ chế.
5. Xây **self-service access workflow** có policy, phạm vi tài nguyên, TTL, approval khi cần, audit, kiểm tra quyền và thông báo lỗi có thể xử lý.
6. Bảo vệ credential trong IDE, Dev Container, CI, terminal, logs và đường mạng; thiết kế xử lý **hết hạn, refresh, revoke, sự cố và break-glass**.
7. Đo độ an toàn và Developer Experience qua chỉ số như **time-to-access, tỷ lệ cấp quyền thành công, quyền quá hạn, tài khoản dùng chung còn tồn tại và mức độ tuân thủ thời gian thu hồi**.

## 1. Bối cảnh: developer cần quyền để làm việc, không cần sở hữu bí mật dùng chung

Một developer mới mở dự án **checkout-api** trong Internal Developer Platform (IDP). Họ cần đọc một repository, cài dependency từ private package registry, tạo database thử nghiệm, kết nối queue sandbox và kiểm thử một API nội bộ. Ở một số tổ chức, cách giải quyết cũ là gửi một file .env qua chat hoặc wiki chứa cùng một database password và cloud access key mà cả đội đã dùng nhiều năm.

Cách làm đó có thể nhanh trong ngày đầu nhưng gây nhiều vấn đề:

- Không biết **ai** đã dùng key để truy cập database, vì audit chỉ thấy một tài khoản chung.
- Khi một người rời nhóm, phải thay secret ở mọi laptop, CI runner và container nơi key đã được sao chép.
- Một token có quyền **production** vô tình được dùng để chạy test local.
- Secret bị đưa vào log, terminal history, image layer, screenshot, issue hoặc artifact.
- Một máy cá nhân bị xâm nhập có thể làm lộ credential vẫn còn hiệu lực trong nhiều tháng.
- Workspace đã bị xóa nhưng credential của nó vẫn hoạt động.
- Developer phải đợi người giữ mật khẩu gửi thông tin, dù họ vốn có quyền theo chính sách.

**Giải pháp nền tảng** không phải tạo thêm một kho lưu password chung cho toàn đội. Đó là cung cấp **quyền được chứng minh bởi danh tính**, chỉ trong **phạm vi nhiệm vụ và thời hạn cần thiết**, với cơ chế cấp phát và thu hồi có thể quan sát.

Bài thuộc chương **Môi trường lập trình** của mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**: thiết kế Internal Developer Platform như **một sản phẩm nội bộ** giúp developer tự tạo service, cấp tài nguyên và triển khai qua **golden path**; kết hợp **service catalog, template, self-service API, guardrail, vận hành nền tảng và đo trải nghiệm developer**. Một hành trình onboarding thành công nên giúp người dùng kết nối sandbox trong vài thao tác có chính sách rõ, không cần xin mật khẩu qua tin nhắn riêng.

> **Nguyên tắc xuyên suốt:** chia sẻ **quy trình và quyền có điều kiện**, không chia sẻ **credential tĩnh có hiệu lực rộng**.

## 2. Từ khóa quan trọng: không đánh đồng quyền và token

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Identity / principal** | Danh tính của người hoặc workload có thể xác thực | user trong IdP, CI job identity, workspace service identity |
| **Authentication (AuthN)** | Xác minh principal là ai | SSO, MFA, OIDC token validation |
| **Authorization (AuthZ)** | Xác định principal được phép hành động gì trên tài nguyên nào | Đọc repo, truy vấn DB dev, xem logs |
| **Grant / entitlement** | Quyền hoặc khả năng được gán theo policy | Nhóm checkout-developers có quyền đọc registry |
| **Session** | Phiên sử dụng sau khi đăng nhập hoặc kết nối | Phiên browser IDE, CLI SSO session |
| **Credential** | Vật liệu chứng minh hoặc đại diện danh tính trong một ngữ cảnh | Access token, DB password, SSH certificate |
| **Access token** | Credential được service tin tưởng để ủy quyền theo scope/audience | Token gọi API dev |
| **Lease** | Hợp đồng hiệu lực có thời gian/điều kiện và cơ chế quản lý | DB credential 30 phút, sandbox binding một ngày |
| **TTL / expiresAt** | Khoảng sống hoặc thời điểm credential hết hiệu lực | 15 phút, 1 giờ |
| **Revocation** | Vô hiệu hóa quyền/credential/session theo cơ chế của issuer hoặc resource | Hủy credential DB, thu hồi SSO session |
| **Rotation** | Thay credential bằng credential mới, vô hiệu hóa cũ theo kế hoạch | Đổi DB password dùng cho hệ thống legacy |
| **Federation** | Dùng xác thực của một identity provider để được hệ thống khác tin, theo cấu hình trust | CI OIDC identity đổi lấy cloud role session |
| **JIT access** | Cấp quyền gần thời điểm cần, có phạm vi và thời hạn | Nâng quyền đọc logs trong 30 phút |
| **Workload identity** | Danh tính gắn với ứng dụng/job/workspace thay vì password chia sẻ | Kubernetes service account được liên kết identity cloud |

**Một quyền đã được phê duyệt** và **một token đang còn hiệu lực** là hai thứ khác nhau. Quyền có thể hết hạn nhưng token đã phát hành còn sống tới khi resource từ chối nó theo cơ chế hỗ trợ. Ngược lại, session đăng nhập hết hạn không nhất thiết xóa toàn bộ entitlement được cấp cho người dùng.

### 2.1. Ngắn hạn không đồng nghĩa vô hại

Một token có thời hạn 15 phút vẫn nguy hiểm nếu:

- Nó có quyền xóa production database.
- Token bị đánh cắp ngay sau khi phát hành.
- Audience quá rộng, nhiều hệ thống chấp nhận cùng token.
- Issuer hoặc service không kiểm tra chữ ký, expiration, issuer/audience đúng cách.
- Token bị log hoặc gửi vào endpoint không được tin tưởng.

Vì vậy phải kết hợp **TTL ngắn + least privilege + ràng buộc danh tính/audience + bảo vệ đường truyền/lưu trữ + quan sát và thu hồi**. Không dùng TTL như biện pháp thay thế authorization.

### 2.2. “Không chia sẻ secret” không đồng nghĩa “không còn secret”

OIDC token, private key của workload, session cookie, certificate và credential DB tạm thời đều có thể là **thông tin nhạy cảm**. Kiến trúc tốt cố gắng **không phát tán secret cố định**, giảm nơi lưu, hạn quyền và hạn sống của secret; không hứa loại bỏ hoàn toàn mọi credential trong mọi hệ thống.

## 3. Mô hình rủi ro: tại sao mật khẩu chung lâu dài nên được thay thế?

Giả sử 12 developer dùng một credential **checkout-db-dev-admin**. Khi xảy ra một lệnh xóa bảng nhầm, audit DB chỉ nhìn thấy user này. Ngay cả khi đây là môi trường dev, dữ liệu thử nghiệm, schema và tính ổn định của cả team cũng có thể bị ảnh hưởng.

| Đặc tính | Credential dùng chung lâu dài | Quyền/cấp credential theo identity và lease |
|---|---|---|
| **Truy vết** | Nhiều người cùng một principal | Có thể gắn người/workload/operation ID |
| **Quyền** | Thường rộng cho mọi tình huống | Role/scope theo hành động và resource |
| **Hết hạn** | Thường không có hoặc rất dài | TTL rõ, gia hạn có policy |
| **Offboarding** | Phải tìm và rotate mọi bản sao | Revoke entitlement/session; credential tự hết hạn hoặc bị revoke |
| **Rò rỉ** | Cửa sổ khai thác kéo dài | Cửa sổ ngắn hơn, vẫn cần giám sát |
| **Vận hành** | Phát tán qua chat/wiki/CI variables | Self-service token exchange/secret broker |
| **Trải nghiệm developer** | “Hỏi ai giữ mật khẩu?” | “Đăng nhập, yêu cầu scope, thấy kết quả/quyền” |
| **Bảo mật dữ liệu** | Dễ dùng nhầm giữa dev/staging/prod | Binding theo môi trường, resource và data classification |

**Một cảnh báo quan trọng:** “per-user account” cũng không đủ nếu tài khoản được gán quyền admin rộng, credential lưu mãi trên laptop hoặc không bị thu hồi khi đổi nhóm. Mục tiêu thực là **đúng danh tính, đúng ngữ cảnh, đúng phạm vi, đúng thời điểm**.

### 3.1. Các bề mặt rò rỉ phổ biến

1. File .env chứa mật khẩu thật được commit hoặc đồng bộ cloud.
2. Script dùng cú pháp truyền token trực tiếp qua command-line argument; token xuất hiện trong process listing, shell history hoặc log.
3. CI job in nguyên environment, debug traces, artifact hoặc cache có credential.
4. Dockerfile ARG/ENV hoặc layer chứa private token; image được push lên registry.
5. Dev Container mount host home hoặc cloud credential directory ngoài nhu cầu.
6. Browser extension, IDE plugin hoặc terminal integration đọc credential vượt phạm vi.
7. Remote workspace dùng một service account có quyền rộng cho tất cả tenant.
8. Link callback, query parameter hoặc screenshot mang access token.
9. Ticket sự cố ghi đầy đủ connection string có password.
10. Workspace đã expire nhưng cloud key hoặc database principal vẫn còn dùng được.

Guardrail cần bảo vệ **toàn bộ vòng đời**, không chỉ lúc cấp secret.

## 4. Bản đồ danh tính: ai được xác thực trong các hành trình phát triển?

IDP phục vụ nhiều principal với vòng đời khác nhau.

| Principal | Cơ chế xác thực phù hợp | Quyền điển hình | Không nên làm |
|---|---|---|---|
| **Developer trên laptop** | SSO/MFA, CLI login hoặc device authorization theo provider | Repo, registry, sandbox trong scope team | Chia sẻ token giữa đồng nghiệp |
| **Dev Container local** | Kế thừa identity user có kiểm soát, credential broker | Chạy app/dev tests, truy cập resources dev | Mount toàn bộ host credentials hoặc production key |
| **Remote workspace** | SSO để kết nối, per-workspace workload identity để gọi dịch vụ | Resource/bucket/DB dev gắn workspace | Dùng một admin principal cho mọi workspace |
| **CI job** | Federation/OIDC theo repo, branch, event và environment | Đọc artifacts, build, test, deploy có policy riêng | Dùng long-lived cloud key dùng chung nhiều pipeline |
| **Ephemeral preview/test job** | Workload identity theo PR/run | Sandbox test scope và resource TTL | Truy cập production vì job đến từ repo |
| **Provisioner/control plane** | Service identity được bảo vệ, quyền quản trị tối thiểu | Tạo resource dev, cấp lease/role | Truyền quyền admin sang code trong workspace |
| **Application chạy trong sandbox** | Workload identity hoặc credential tạm riêng | Query DB/queue/object storage dev | Dùng token SSO của developer như service credential lâu dài |

### 4.1. Người dùng, workspace và ứng dụng là ba principal khác nhau

Một developer có thể được phép **tạo workspace** cho checkout-api. Workspace được phép **clone một repository**. Ứng dụng chạy trong workspace lại cần quyền **đọc/ghi một database sandbox cụ thể**. Ba quyền này không nên suy ra từ nhau.

Ví dụ:

- Người dùng có quyền xem Component trong service catalog, nhưng không được truy cập repository private của một team khác.
- Người dùng có quyền tạo sandbox PostgreSQL, nhưng chỉ application role trong sandbox được chạy query.
- Workspace có thể đọc package registry, nhưng không có quyền tạo registry access policy.
- CI có quyền build artifact, nhưng chỉ release workflow được duyệt mới có quyền deploy production.

**Nguyên tắc tách vai trò** giảm khả năng một lỗi trong code của dự án leo thang thành quyền quản trị nền tảng.

### 4.2. Trust boundary quan trọng

~~~mermaid
flowchart LR
    U["Developer + SSO / MFA"] --> Portal["IDP Portal / Access Request"]
    CI["CI Job identity / OIDC"] --> P["Policy Engine / AuthZ"]
    Portal --> P
    P --> Broker["Credential Broker / Token Exchange"]
    Broker --> Grant["Scoped, short-lived credential / grant"]
    Grant --> W["Local / Remote Workspace / CI"]
    W --> R["Sandbox DB / Registry / Queue / API"]
    P --> Audit["Decision + Lease + Audit"]
    Broker --> Audit
    R --> Audit
~~~

Sơ đồ là **kiến trúc tham khảo**, không phải yêu cầu mọi tổ chức phải có một broker riêng. Ở một số provider, IdP và cloud STS đã cung cấp nhiều chức năng cấp token. Điều cốt lõi là **policy kiểm tra quyền**, issuer phát credential hợp lệ, resource xác minh credential, và audit nối được hành động với principal gốc.

### 4.3. Authentication không thay thế authorization

SSO thành công chỉ nói principal đã được xác thực. Việc xin quyền tới:

- **Database:** cần biết database ID, environment, role SQL, phân loại dữ liệu.
- **Registry:** cần biết repository/package scope và quyền read/publish.
- **Git:** cần biết repo/team/branch permissions.
- **Cloud sandbox:** cần biết account/project, resource tags, quota, region.
- **Logs/traces:** cần xét dữ liệu nhạy cảm và phạm vi service.

Backend phải kiểm tra từng yêu cầu theo **resource cụ thể** và policy đang hiệu lực, không chỉ kiểm tra “đã đăng nhập”.

## 5. Nguyên tắc thiết kế cấp quyền tạm

Một phương án được xem là tốt khi trả lời được các câu hỏi:

1. **Ai?** Human principal hay workload identity nào? Có liên hệ với user/team/job/commit không?
2. **Để làm gì?** Lệnh/tác vụ rõ ràng: đọc registry, query DB dev, xem logs, chạy integration test.
3. **Ở đâu?** Environment, tenant, namespace, database, bucket, repository, region.
4. **Được làm gì?** Read-only, write dữ liệu dev, publish package hay quyền khác; nên là tập quyền nhỏ nhất khả thi.
5. **Trong bao lâu?** TTL phù hợp công việc và thời gian hoạt động; có quy tắc refresh/extension.
6. **Ai phê duyệt?** Policy tự động cho low-risk; approval có thẩm quyền cho rủi ro cao.
7. **Thu hồi thế nào?** Revoke grant, credential, session hoặc đợi TTL; cơ chế phụ thuộc loại token.
8. **Kiểm chứng ở đâu?** Resource thực thi quyền, không phải chỉ hiện trạng thái “approved” trên portal.
9. **Audit gì?** Principal, policy version, operation ID, resource, scope, thời gian, kết quả; không log raw token.
10. **Khi lỗi?** Mã lỗi và hướng xử lý cụ thể; không khuyến khích mượn secret.

### 5.1. Mô hình quyền theo rủi ro

| Tác vụ | Scope/TTL minh họa | Chính sách cấp |
|---|---|---|
| Clone repo của team | Read một repo, session được quản lý | SSO/group policy |
| Cài package private | Read một registry namespace, token ngắn hạn | Tự cấp theo quyền repo/team |
| Tạo database sandbox | Tạo profile dev nhỏ, region được phép, quota | Self-service với policy |
| Query database dev | Read/write riêng sandbox database | Credential ngắn hạn theo binding |
| Xem logs dev | Read-only theo service/workspace | JIT theo team và phân loại dữ liệu |
| Thay cấu hình staging | Quyền change cụ thể, TTL ngắn | Review theo rủi ro |
| Deploy production | Role có điều kiện theo pipeline/environment | Quy trình release tách biệt, approval khi cần |
| Xem dữ liệu production nhạy cảm | Mục đích và quyền được xác minh chặt | Quy trình đặc biệt, có thể không được phép |

Mốc thời gian trong chính sách nên dựa trên **risk, task duration và khả năng refresh**, không sao chép một con số cố định cho mọi loại credential. Đôi khi chính sách **không cho phép** một quyền, kể cả trong 5 phút.

### 5.2. Quyền tối thiểu không nhất thiết có nghĩa liên tục bị hỏi phê duyệt

Với các thao tác lặp lại, ít rủi ro và đã được team policy chấp thuận, một broker có thể cấp tự động sau SSO. JIT không nên trở thành một chuỗi ticket kéo dài làm developer bỏ qua platform. Có thể dùng:

- **Standing eligibility:** team được phép yêu cầu một role trong phạm vi rõ.
- **Activation:** mỗi lần dùng, principal nhận credential/role session ngắn hạn.
- **Step-up authentication:** yêu cầu MFA mới cho scope nhạy cảm.
- **Time-bound approval:** chỉ khi risk vượt ngưỡng hoặc liên quan hệ thống quan trọng.
- **Continuous checks:** kiểm tra lại khi identity/team/resource classification thay đổi.

Standing eligibility là **quyền được yêu cầu**, không phải credential admin đang hoạt động thường trực.

## 6. Các phương thức cấp credential thay cho secret dùng chung

### 6.1. OIDC/OAuth cho developer và ứng dụng

Trong một tổ chức, developer có thể đăng nhập SSO qua identity provider, được phát **token đúng client, audience, scope và thời hạn**. Với CLI, có thể sử dụng luồng hỗ trợ cho public client (như authorization code + PKCE hoặc device authorization khi thích hợp). Không nên nhúng client secret vào desktop CLI như thể nó có thể được giữ kín.

Khi ứng dụng kiểm tra token cần xác minh ít nhất **issuer, chữ ký, audience, expiration và các điều kiện authorization phù hợp**. OIDC phục vụ authentication, còn quyền truy cập resource phụ thuộc access-token và policy của resource server; **ID token không nên được dùng tùy tiện như access token**.

Điểm cần lưu ý:

- Token gửi tới đúng service, không sao chép token của API A để gọi API B.
- Client/redirect URI phải được khai báo và bảo vệ.
- Scope là giới hạn quyền dự kiến, chưa thay resource-level access checks.
- Refresh token (nếu phát hành) cũng là secret nhạy cảm, cần lưu trữ và thu hồi phù hợp.
- Một token JWT đã phát hành có thể không bị vô hiệu hóa ngay nếu resource chỉ xác minh chữ ký/exp offline; cần thiết kế short TTL, introspection/revocation hoặc cơ chế tương đương theo mức rủi ro.

### 6.2. Cloud short-lived role sessions / STS

Cloud STS hoặc cơ chế token exchange tương ứng có thể phát **session credentials** sau khi nhận bằng chứng danh tính hợp lệ. Ví dụ, một CI job sử dụng OIDC identity để **assume role** có quyền upload artifact vào một bucket thuộc môi trường test, thay vì lưu cloud access key cố định trong CI variables.

Điều kiện quan trọng:

1. Trust policy xác minh **issuer** đáng tin.
2. Ràng buộc **audience** được mong đợi.
3. Xác minh claims mô tả đúng repository, branch/tag, workflow, environment hoặc job context theo provider.
4. Role policy chỉ cho hành động và tài nguyên được phép.
5. Session có TTL tối thiểu phù hợp job và audit.
6. CI job từ pull request không đáng tin không tự nhận quyền production chỉ vì có OIDC token.

Federation giúp **tránh lưu cloud key lâu dài**, nhưng một trust policy quá rộng vẫn có thể bị lạm dụng; không thể chỉ bật OIDC rồi coi mọi pipeline an toàn.

### 6.3. Workload identity trong Kubernetes hoặc remote workspace

Khi một workload có identity gắn với namespace/service account và cơ chế federation đáng tin, nó có thể nhận token ngắn hạn để gọi secret broker hoặc cloud API. Đối với Kubernetes, **projected service-account tokens** có audience và expiration phù hợp thường là cơ sở tốt hơn việc copy một service-account token tĩnh vào image.

Phải kiểm soát:

- Service account nào được workload sử dụng, có tách theo workspace/project không.
- Quyền RBAC/Kubernetes và role cloud liên kết có phạm vi đúng.
- Issuer, audience, token projection, rotation và thời điểm mount.
- Khả năng truy cập Kubernetes API hoặc cloud metadata service từ code chưa đáng tin.
- Một workspace có chạy code từ PR hoặc dependency có thể thực thi mã bất kỳ hay không.

**Không mount token điều khiển cluster hoặc secret broker admin vào Dev Container** chỉ vì workspace cần tải dependency.

### 6.4. Database dynamic credentials

Một secret broker hỗ trợ dynamic DB credentials có thể phát user/password **duy nhất theo lease** với role hạn chế. Khi hết hạn, broker có thể thu hồi principal hoặc rotate theo cơ chế provider. Ví dụ:

- Developer được cấp quyền **read/write** trong database sandbox riêng.
- Broker tạo một database role cho binding được phép, TTL 30 phút.
- Client nhận credential qua kênh an toàn và kết nối DB bằng TLS khi policy yêu cầu.
- Khi lease hết hạn, broker revoke role/credential; ứng dụng xử lý reconnect và refresh nếu được cho phép.

Nếu DB engine hoặc broker không hỗ trợ cấp credential động, một phương án chuyển tiếp có thể dùng **per-user/per-workspace account với rotation và TTL ở tầng quản lý**. Nó vẫn tốt hơn một tài khoản admin dùng chung, nhưng phải công bố giới hạn và kế hoạch nâng cấp.

### 6.5. SSH certificates hoặc short-lived access tới môi trường

Với remote workspace/host cần SSH, tổ chức có thể dùng **certificate có thời hạn** ký cho danh tính được phép thay vì chia sẻ private key chung cho toàn nhóm. Host xác minh CA, principal và validity period theo cấu hình.

Điểm cần quản lý: host identity, CA trust, user principals, cổng/gateway, audit, nguồn cấp certificate và cách xử lý khóa bị mất. Certificate hết hạn không tự xóa quyền khác của người dùng hoặc revoke mọi session đã mở theo cách giống nhau.

### 6.6. Chọn phương thức theo loại resource

| Resource | Ưu tiên thiết kế có thể cân nhắc | Khi cần phương án chuyển tiếp |
|---|---|---|
| Git/SCM | SSO, OAuth/credential helper, token scope hạn chế | Personal access token có hạn và theo người |
| Package registry | Workload/human federation, short-lived registry token | Per-user token lưu an toàn, rotate |
| Cloud API | Federation và STS role session | Role/sandbox account riêng, key rotation trong khi migration |
| Database | Dynamic DB credentials hoặc IAM DB authentication khi hỗ trợ | Per-workspace DB account + TTL/rotation |
| Kubernetes | OIDC user auth hoặc workload identity, RBAC tối thiểu | Credential ngắn hạn qua gateway |
| Remote IDE | SSO gateway, short-lived session và per-workspace access | SSH cert theo user/workspace |
| Queue/storage | Workload identity/short-lived scoped credential | Per-tenant account/ACL có kiểm tra |
| API nội bộ | OAuth access token với audience/scope đúng | Test API token riêng theo tenant và hạn sống |

Đây là **lựa chọn kiến trúc**, không phải khẳng định mọi provider đều cung cấp các cơ chế như nhau. Khi triển khai, cần xác minh khả năng thực tế và yêu cầu bảo mật của từng hệ thống.

## 7. Hành trình JIT access từ Developer Portal

### 7.1. Luồng chức năng cần có

Một người dùng muốn xem logs của một database sandbox và chạy integration test:

1. **Xác định mục tiêu:** Component checkout-api, sandbox DB thuộc workspace A, hành động read logs hoặc DB query.
2. **Đăng nhập:** người dùng xác thực qua SSO/MFA theo ngữ cảnh; backend kiểm tra user active.
3. **Kiểm tra eligibility:** user/team được phép xin loại quyền này không, resource có đúng environment và data classification không?
4. **Áp policy:** scope, thời hạn tối đa, quota, tần suất request, approval nếu rủi ro cao.
5. **Cấp grant/lease:** token broker, DB role hoặc cloud STS session có audience và resource binding rõ.
6. **Giao credential an toàn:** đưa vào ứng dụng/CLI qua kênh được bảo vệ, không hiển thị raw secret công khai trên trang catalog.
7. **Kiểm tra sử dụng:** thực hiện thao tác read-only hoặc capability check thích hợp bằng identity thực tế.
8. **Hiển thị trạng thái:** ACTIVE, expiresAt, scope và nơi quản lý, cùng hướng refresh hoặc kết thúc quyền.
9. **Ghi audit:** ai yêu cầu, điều kiện policy, ai duyệt, resource, scope, thời gian, kết quả và operation ID.
10. **Kết thúc:** hết TTL, thu hồi theo yêu cầu, chuyển team, offboarding hoặc workspace delete; xác minh resource từ chối truy cập như thiết kế.

Không nên coi HTTP response “credential issued” là bằng chứng rằng developer đã dùng được service. Nếu network policy chặn endpoint, role SQL thiếu quyền hoặc token có sai audience, hành trình vẫn **chưa hoàn tất**.

### 7.2. Sơ đồ tương tác

~~~mermaid
sequenceDiagram
    participant Dev as Developer / CLI
    participant IDP as IDP Access API
    participant IdP as SSO / Identity
    participant Policy as Policy / Approval
    participant Broker as Token / Secret Broker
    participant Res as Dev Resource
    participant Audit as Audit
    Dev->>IdP: Đăng nhập / step-up nếu cần
    IdP-->>Dev: Phiên xác thực được bảo vệ
    Dev->>IDP: Yêu cầu quyền + target + TTL
    IDP->>Policy: Xác minh identity, group, scope, risk
    Policy-->>IDP: Allow, deny hoặc chờ approval
    IDP->>Broker: Cấp credential/role có hạn theo policy
    Broker-->>IDP: Lease ID, scope, expiration, delivery handle
    IDP-->>Dev: Access handle hoặc đường lấy credential an toàn
    Dev->>Broker: Lấy/đổi credential qua kênh xác thực
    Broker-->>Dev: Credential ngắn hạn
    Dev->>Res: Gọi bằng identity + scope tương ứng
    Res-->>Dev: Kết quả thao tác
    IDP->>Audit: Quyết định, lease, operation, không log raw token
    Res->>Audit: Resource access event theo khả năng nguồn
~~~

Một số hệ thống không cần IDP nằm trên đường phát token: CLI có thể nhận trực tiếp từ cloud STS sau identity federation. **Mục đích sơ đồ là phân định trust boundary và audit**, không quy định thiết kế triển khai duy nhất.

### 7.3. Tự phục vụ có guardrail

Với database sandbox nhỏ, developer đã thuộc team có thể được cấp read/write qua policy tự động. Nếu request muốn xem dữ liệu nhạy cảm hoặc thay đổi staging, policy có thể yêu cầu **step-up MFA**, người phê duyệt hoặc time box. Nếu request không phù hợp, UI phải giải thích “quyền nào không được phép, vì lý do loại chính sách nào, cần làm gì tiếp”, không khuyến khích dùng token đồng nghiệp.

## 8. Hợp đồng API tự phục vụ: yêu cầu quyền, không yêu cầu mật khẩu

Platform team có thể định nghĩa **Access Request API** riêng. Những endpoint và JSON trong mục này là **ví dụ thiết kế**, không phải API chuẩn của Backstage, Vault, cloud provider hoặc một sản phẩm cụ thể.

### 8.1. Yêu cầu quyền tạm

~~~http
POST /platform/v1/temporary-access-requests
Authorization: Bearer <authenticated-user-access-token>
Idempotency-Key: request-checkout-db-write-unique-id
Content-Type: application/json

{
  "principal": "current-user",
  "consumer": {
    "catalogRef": "component:default/checkout-api",
    "workspaceId": "workspace-174"
  },
  "target": {
    "environment": "development",
    "resourceType": "postgresql",
    "resourceId": "sandbox-db-273"
  },
  "permission": "checkout-db-data-write",
  "requestedTtlMinutes": 30,
  "reason": "Chạy integration tests cho thay đổi giỏ hàng"
}
~~~

**Không tin field principal do client cung cấp**: server phải lấy identity từ phiên đã được xác minh. Nếu API cho phép on-behalf-of, cần một cơ chế delegation rõ, người thực hiện và người được đại diện đều được kiểm tra. Workspace/resource ID cũng phải resolve qua mapping có thẩm quyền, không cho người dùng tự gán resource production bằng cách thay một chuỗi.

### 8.2. Phản hồi khi đang xử lý

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operationId": "access-op-501",
  "requestId": "access-request-305",
  "state": "VALIDATING",
  "statusUrl": "/platform/v1/temporary-access-requests/access-request-305"
}
~~~

HTTP 202 nghĩa là request được chấp nhận xử lý, **chưa có nghĩa quyền đã active**. Hệ thống cần phân biệt WAITING_FOR_APPROVAL, DENIED, ISSUING, ACTIVE, EXPIRED, REVOKING, REVOKED và FAILED, tùy cơ chế cấp quyền.

### 8.3. Bản ghi quyền active không chứa raw secret

~~~json
{
  "requestId": "access-request-305",
  "state": "ACTIVE",
  "principalRef": "user:default/example-developer",
  "target": {
    "environment": "development",
    "resourceId": "sandbox-db-273"
  },
  "role": "checkout-db-data-write",
  "leaseId": "lease-884",
  "issuedAt": "2026-12-01T08:00:00Z",
  "expiresAt": "2026-12-01T08:30:00Z",
  "delivery": {
    "type": "credential-broker-exchange",
    "brokerAudience": "sandbox-db-273",
    "handle": "access-handle-without-secret"
  },
  "auditOperationId": "access-op-501"
}
~~~

Đây là record minh họa cho **người có quyền xem**. Một handle cũng có thể nhạy cảm nếu ai sở hữu nó có thể lấy credential mà không kiểm tra thêm. Trong thiết kế thật, handle phải **không có giá trị sử dụng độc lập**, gắn identity, TTL, scope và được đổi qua một kênh được xác thực; hoặc dùng SDK/CLI nhận credential trực tiếp từ nguồn chuyên trách mà không cần handle.

### 8.4. Mô hình lỗi có ích cho developer

~~~json
{
  "error": {
    "code": "ACCESS_SCOPE_NOT_ALLOWED",
    "message": "Profile hiện tại không cho phép quyền production trên database",
    "retryable": false,
    "remediation": "Chọn resource development được phép hoặc sử dụng quy trình phê duyệt riêng"
  }
}
~~~

Một lỗi quota/TTL khác lỗi thiếu group, lỗi step-up authentication, lỗi issuer không sẵn sàng, lỗi network hoặc DB role provisioning. Mã lỗi và thông báo cần chính xác mà **không tiết lộ tên tài nguyên, tenant hay chính sách bí mật** cho người không có quyền.

### 8.5. Gia hạn và thu hồi

Gia hạn không nên là “kéo dài vô hạn một credential”. Một policy có thể yêu cầu **lấy credential mới** sau khi xác thực lại và kiểm tra group/resource classification ở thời điểm mới. Nếu người dùng nghỉ việc, đổi team hoặc workspace đã xóa, extension phải bị từ chối.

Ví dụ các hành động logic:

| Hành động | Điều kiện |
|---|---|
| **Get status** | Người dùng có quyền xem request; dữ liệu được lọc |
| **Renew/request again** | Identity còn hợp lệ, quyền/scope/quota vẫn được phép |
| **Release** | Chủ lease, owner resource hoặc automation được ủy quyền |
| **Revoke** | Policy/security/owner có quyền; ghi audit và xử lý resource |
| **List active grants** | Cho đúng principal hoặc admin được ủy quyền, không lộ raw credential |
| **Inspect audit** | Theo quyền xem và retention, không có token/secret |

Không giả định mọi provider đều có API revoke ngay lập tức. Nếu một token tự chứa được resource xác minh offline, hệ thống cần có **revocation design cụ thể** hoặc giảm cửa sổ rủi ro bằng short TTL và cơ chế session/gateway bổ sung.

## 9. Giao credential cho ứng dụng mà không phát tán

### 9.1. Các phương thức giao thông tin

| Phương thức | Khi phù hợp | Lưu ý |
|---|---|---|
| **SDK/CLI token exchange** | Developer gọi resource API với SSO/STS | Credential ở memory/credential store, không in stdout |
| **Workload identity** | Remote workspace/CI/service chạy có identity | Hạn chế mount token và service account permissions |
| **Secret broker agent / sidecar** | Ứng dụng cần file/token/DB credential tạm | Bảo vệ file permissions, rotation và process ownership |
| **Projected token/volume** | Môi trường orchestration hỗ trợ | Scoped audience/TTL; file mount không tự bảo đảm không bị đọc trộm |
| **Environment variable được inject** | Runtime/CLI chỉ hỗ trợ ENV | Có thể bị lộ qua debug/process dump; tránh xuất ra log |
| **Encrypted local credential store** | CLI trên laptop cần dùng lại một session hợp lệ | Quyền OS, timeout, logout và device policy |

**Không có một phương thức giao luôn an toàn tuyệt đối.** Environment variables có thể bị lộ qua crash dump/log hoặc công cụ debug; file mount cần quyền truy cập và cleanup; local credential store có thể bị truy cập khi endpoint compromised. Chọn theo threat model và mức độ hỗ trợ của client.

### 9.2. Không để portal trở thành nơi hiển thị password

Một thiết kế kém là portal có nút **Copy team database password**. Nó tạo lại một bí mật chung, chỉ thay kênh phát tán từ chat sang portal.

Thiết kế tốt hơn:

- Portal hiển thị **resource, scope, thời hạn, trạng thái, cách kết nối và nơi hỗ trợ**.
- Developer đăng nhập bằng SSO; CLI/app đổi identity thành credential cá nhân/workspace có hạn.
- Credential được cấp qua kênh bảo vệ, không hiển thị trong bảng metadata hoặc audit.
- Khi request bị từ chối, portal giải thích cách xin đúng quyền.
- Workspace bị xóa hoặc developer logout có cơ chế revoke/expire phù hợp.

### 9.3. Local development với CLI credential broker

Ví dụ workflow **mang tính mô tả**, không phải lệnh có sẵn của một sản phẩm:

~~~text
developer mở repository checkout-api
  -> chạy: dev auth login
  -> browser/CLI thực hiện SSO theo provider, xác minh MFA khi cần
  -> chạy: dev access request --resource sandbox-db-273 --role db-writer
  -> policy chấp nhận quyền theo developer và workspace
  -> CLI nhận credential/lease qua broker, lưu an toàn theo runtime
  -> chạy: dev test-integration
  -> ứng dụng kết nối tới đúng sandbox DB
  -> credential hết hạn/được refresh theo policy hoặc bị revoke
~~~

Các lệnh **dev auth** và **dev access** ở đây là **CLI giả định của IDP**. Khi hiện thực, tránh in token; không truyền password như một CLI argument sẽ nằm trong history; kiểm tra cấu hình proxy/TLS và lộ trình logout.

### 9.4. Với Dev Container local

Dev Container có thể sử dụng identity của developer qua credential helper đã được cấp phép, nhưng phải tránh:

1. Mount toàn bộ thư mục home hoặc credential store của host chỉ để tiện tải package.
2. Chép access token vào Dockerfile ARG/ENV hoặc image layer.
3. Dùng credential của tài khoản có quyền production cho scripts post-create.
4. Để mã trong repository không tin cậy tự thực thi với quyền user token có scope rộng.
5. Giữ token cũ sau khi container/workspace đã bị hủy.

Nếu provider hỗ trợ, token exchange có audience/TTL cụ thể thường phù hợp hơn việc cho container truy cập mọi credential trên host. Một Dev Container vẫn chạy code được checkout từ repo và các dependency; cần coi những nguồn code này có thể không đáng tin.

### 9.5. Với remote workspace

Một remote workspace nên có:

- User authentication qua SSO/gateway để mở IDE.
- Workload identity **riêng cho workspace/tenant**, có binding tới repo/project/sandbox.
- Lease theo resource và quyền, được cấp khi tác vụ cần.
- Network policy private-by-default, chỉ cho đường tới broker/resource được phép.
- Secret delivery qua channel được bảo vệ hoặc volume/token projection an toàn.
- Rotation/revocation, cleanup khi suspend/delete và trên offboarding.
- Audit gắn user, workspace ID, resource ID và operation ID.

**Một workspace tồn tại không đồng nghĩa mọi credential luôn còn valid**. Khi resume sau nhiều giờ, người dùng có thể cần reauthenticate, app cần refresh credential hoặc rerun doctor. Điều này là hành vi bảo mật hợp lý nếu được giải thích tốt trong UX.

## 10. CI/CD: dùng identity của job thay cho cloud key cố định

CI job thường chạy không có người tương tác, nên không thể dựa vào một nhân viên đăng nhập thủ công mỗi lần. Một mẫu phổ biến là **CI OIDC federation → token exchange → scoped cloud role session**.

### 10.1. Điều kiện để job được cấp quyền

Giả sử một workflow cần upload build artifact vào **bucket dev**:

- Trusted issuer: identity provider của CI platform được tổ chức xác nhận.
- Subject claim: repository, workflow hoặc environment được phép.
- Audience: service token exchange mục tiêu.
- Branch/event: ví dụ chỉ release branch được bảo vệ; không tự trao quyền rộng cho pull request không tin cậy.
- Role policy: chỉ ghi vào bucket/prefix dev có ID được chỉ định.
- TTL: phù hợp thời gian upload và có giới hạn.
- Audit: ghi job run ID, commit/repo, cloud role, resource, kết quả.

### 10.2. Workflow minh họa không chứa static key

~~~yaml
# Minh họa ý tưởng GitHub Actions OIDC; không phải workflow deploy đầy đủ.
name: test-artifact
on:
  workflow_dispatch:

permissions:
  id-token: write
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Build and test
        run: |
          echo "Chạy build/test ở đây theo project profile"
      - name: Exchange OIDC for scoped dev role
        run: |
          echo "Thực hiện token exchange bằng action/CLI được kiểm duyệt"
      - name: Upload non-sensitive test artifact
        run: |
          echo "Tải artifact tới bucket dev sau khi đã cấp session"
~~~

**Ví dụ chỉ là khung học thuật**: không có token exchange thật và không upload artifact. Trong triển khai thật, sử dụng action/CLI đáng tin và **pin phiên bản/commit SHA khi policy yêu cầu**, cấu hình cloud trust policy, role ARN/resource và workflow conditions chính xác. Quyền **id-token: write** cho phép job xin OIDC token, **không tự cấp quyền cloud**; quyền cloud phụ thuộc trust policy và role session.

### 10.3. Nguy cơ đặc thù pull request

Không để mã PR chưa review chạy trong job có secret/deploy privilege rộng. Dù dùng OIDC thay key tĩnh, nếu cloud trust policy chấp nhận mọi branch/PR hoặc cho phép job assume admin role, code độc hại vẫn có thể dùng quyền trong cửa sổ session.

Các biện pháp:

1. Phân biệt **untrusted validation** và **trusted release** workflow.
2. Ràng buộc trust theo repository, ref, event, environment và claims đáng tin có thể xác minh.
3. Protected branches/environments và approval cho thao tác ảnh hưởng môi trường nhạy cảm.
4. Chỉ cấp scope nhỏ cho job có nhu cầu thật.
5. Tránh ghi token vào artifact/cache và build output.
6. Không cho untrusted job sửa workflow hoặc artifact được tin dùng mà không có kiểm tra provenance.

### 10.4. Hết thời gian job chưa chắc mọi thứ tự được dọn

Cloud role session hết hạn giúp giới hạn quyền, nhưng sandbox instance, generated files, logs, artifact, network policy hoặc temporary database role có thể tồn tại riêng. Mỗi resource cần **lifecycle/TTL và cleanup** của chính nó, không được suy rằng job exit bằng 0 là mọi quyền và dữ liệu đã biến mất.

## 11. Database, queue và object storage: giao quyền đúng phạm vi

### 11.1. Database dev

Thay vì một user **db_admin_shared** cho cả team:

- Mỗi sandbox DB có owner/resource ID, môi trường và phân loại dữ liệu.
- Developer hoặc app được cấp role read-only/read-write theo mục tiêu test.
- Dynamic DB credentials có lease riêng khi engine/broker hỗ trợ.
- Migration/schema ownership được tách khỏi quyền query thường ngày nếu cần.
- Kết nối có network/TLS theo policy và database name/schema cụ thể.
- Khi principal đổi nhóm, workspace delete hoặc lease hết hạn, grant/role được revoke theo cơ chế được kiểm chứng.

**Không tự chạy schema-changing migration production** từ một CLI phát triển chỉ vì người dùng có quyền sửa code của service.

### 11.2. Queue và stream

Một developer sửa worker chỉ cần quyền trên **queue/vhost/topic của sandbox**, không cần broker admin. Role có thể tách publish, consume và quản lý topology. Consumer ID, correlation ID, message schema và DLQ phải được phân lập theo workspace/tenant khi cần.

Khi lease hết hạn, client có thể cần reconnect bằng credential mới; test harness phải xử lý rõ, không cố gắng retry vô hạn bằng credential đã bị thu hồi.

### 11.3. Object storage

Quyền tối thiểu có thể là **read/write theo bucket hoặc prefix sandbox**, có hạn, gắn đúng region và data classification. Đừng cho workspace quyền list toàn bộ bucket production hoặc tạo policy IAM mới.

Pre-signed URL cũng là **bearer capability** trong thời gian còn hiệu lực; không ghi vào log, issue hoặc kênh không an toàn. TTL ngắn không thay thế yêu cầu kiểm tra upload content, kích thước, file type hoặc quyền của người nhận theo use case.

### 11.4. Private package registry

Một build task đọc package private cần **read-only package scope**; publish package thường phải qua workflow được phép, khác với quyền cài. CI có thể nhận token registry ngắn hạn sau federation thay vì lưu một publishing token dùng chung cho mọi repo.

Chú ý lệnh package manager có thể ghi credential vào configuration file hoặc log nếu triển khai không cẩn thận. Chọn credential helper, ephemeral config với file permissions, cleanup và redaction phù hợp.

## 12. Quản lý TTL, gia hạn và thu hồi: vòng đời credential khác vòng đời resource

### 12.1. Bốn chiếc đồng hồ khác nhau

Trong một hành trình remote development, có thể đồng thời tồn tại:

| Đối tượng | Ví dụ thời hạn giả định | Sau khi hết hạn |
|---|---|---|
| **SSO browser session** | 8 giờ | Người dùng phải reauthenticate theo policy |
| **Access token** | 15 phút | Resource từ chối token mới quá hạn |
| **Dynamic DB credential** | 30 phút | Broker/DB vô hiệu hóa role/credential tùy cơ chế |
| **Sandbox DB resource** | 24 giờ | Đến hạn review/cleanup theo retention và lease |
| **Remote workspace** | 7 ngày tối đa | Suspend hoặc delete theo workspace policy |

Các thời hạn là **ví dụ để hiểu sự độc lập giữa các vòng đời**, không phải ngưỡng tiêu chuẩn. Token hết hạn **không tự deprovision database**. Workspace delete **không chắc khiến token tự hết hạn ngay**, trừ khi control plane gắn cleanup với identity broker/resource và xác minh kết quả. SSO logout **không nhất thiết thu hồi mọi credential đang hoạt động** ở hệ thống downstream nếu thiếu tích hợp revoke.

### 12.2. Quy trình cấp lease có kiểm soát

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Denied: Policy không cho phép
    Validating --> AwaitingApproval: Cần phê duyệt
    AwaitingApproval --> Validating: Đã phê duyệt còn hiệu lực
    Validating --> Issuing: Được phép
    Issuing --> Active: Credential đã phát và được xác minh
    Issuing --> Failed: Broker/issuer lỗi
    Active --> Expiring: Gần hết TTL
    Expiring --> Validating: Xin credential mới theo policy
    Expiring --> Expired: Hết hạn
    Active --> Revoking: Owner, Security hoặc policy yêu cầu
    Expiring --> Revoking: Thu hồi trước hạn
    Revoking --> Revoked: Xác minh resource không còn chấp nhận
    Revoking --> RevokeFailed: Phần việc chưa hoàn tất
    RevokeFailed --> Revoking: Retry hoặc incident
    Denied --> [*]
    Expired --> [*]
    Revoked --> [*]
~~~

Đây là **state machine quản trị được đề xuất**, không phải một giao thức chuẩn hoặc khẳng định credential nào cũng hỗ trợ trạng thái như nhau. Một số credential tự hết hạn mà không có thao tác revoke; một số role database cần broker thu hồi chủ động; một số phiên cần hủy ở gateway. **Trạng thái Active nên chỉ được tuyên bố sau khi điều kiện acceptance tương ứng đạt**, không phải chỉ vì đã tạo row trong database quản trị.

### 12.3. Gia hạn không phải kéo dài quyền vô điều kiện

Khi client sắp hết hạn:

1. Kiểm tra identity/session và trạng thái group còn hợp lệ.
2. Đối chiếu resource ID, classification và môi trường hiện hành.
3. Kiểm tra permission scope, quota và chính sách phiên bản mới.
4. Nếu yêu cầu vẫn được phép, phát **credential mới** hoặc gia hạn theo cơ chế chính thức của issuer.
5. Chuyển client sang credential mới an toàn, đóng kết nối cũ khi phù hợp.
6. Ghi audit về việc cấp/đổi và thất bại nếu có.

Không nên tự động refresh credential mãi mãi khi không còn tác vụ đang diễn ra. Với quyền nhạy cảm, có thể yêu cầu tương tác lại hoặc phê duyệt mới sau một giới hạn tổng thời gian.

### 12.4. Revocation có giới hạn kỹ thuật

Các loại credential có thể có hành vi revoke khác nhau:

- **Dynamic database role:** broker có thể revoke role hoặc password trên DB; kết nối đang mở có thể cần bị chấm dứt/kiểm chứng riêng tùy DB và phương pháp revoke.
- **Opaque token có introspection:** resource có thể kiểm tra trạng thái token ở một nguồn có thẩm quyền hoặc cache có hạn.
- **Self-contained JWT:** resource xác minh offline thường chỉ biết chữ ký và exp, có thể vẫn chấp nhận token đã phát nếu không có denylist/introspection/khóa khác.
- **Cloud role session:** quyền có hiệu lực trong thời gian session, cách chặn trước hạn tùy provider và policy/resource restrictions.
- **SSH cert:** có validity period, revocation/denylist nếu hệ thống hỗ trợ; phiên đang mở có thể cần xử lý riêng.
- **IAM grant lâu dài:** thu hồi assignment không tự làm mất mọi session credential đã phát nếu provider không hỗ trợ invalidation tương ứng.

Do đó, **nút “Revoke” không nên tuyên bố thành công khi chỉ ghi một cờ trong IDP**. Hệ thống cần ghi rõ mức bảo đảm: đã chặn cấp mới, credential đã bị vô hiệu hóa, gateway đã chặn phiên, hay chỉ còn chờ TTL. Với rủi ro cao, có thể phải **thu hồi network access, đổi policy/role hoặc kết thúc phiên đang chạy** theo cơ chế đã kiểm chứng.

### 12.5. Xử lý thất bại từng phần

Giả sử quyền database đã được revoke nhưng network route tới một sandbox khác vẫn mở. Hoặc broker đã revoke token nhưng client chưa xóa file credential local. Workflow cần:

- Operation ID và checkpoint cho mỗi nguồn.
- Phân biệt **revoke requested**, **revoke enforced** và **cleanup verified**.
- Retry/backoff cho lỗi tạm thời, không cấp lại quyền do retry tạo nhầm.
- Có trạng thái **REVOKE_FAILED / MANUAL_ACTION_REQUIRED** với người sở hữu.
- Alert cho trường hợp credential còn hiệu lực vượt SLA thu hồi.
- Audit và test truy cập âm tính từ góc nhìn resource, khi kỹ thuật cho phép.

Không dừng ở việc “portal không còn hiện nút truy cập”.

## 13. Policy-as-code và phân quyền theo ngữ cảnh

Không nên để từng template tự hardcode danh sách người dùng hoặc cấp một role chung. Một **policy decision point** có thể đưa ra quyết định dựa trên:

| Thuộc tính | Ví dụ | Câu hỏi chính sách |
|---|---|---|
| Principal | user, group, service account, CI job | Ai đang yêu cầu? |
| Group/entitlement | checkout-developers, platform-oncall | Vai trò còn active không? |
| Action | registry.read, db.query, queue.publish | Chính xác muốn làm gì? |
| Resource | sandbox-db-273, registry namespace | Đối tượng có thuộc phạm vi cho phép? |
| Environment | development, staging, production | Chính sách theo rủi ro nào? |
| Data classification | synthetic, internal, restricted | Có cho phép đưa dữ liệu tới workspace này không? |
| Workspace/job context | workspace ID, repo ID, protected ref | Có phù hợp với dự án và trust level không? |
| Session context | MFA assurance, thời gian từ lần xác thực | Có cần step-up authentication không? |
| Time/TTL | 15, 30 hoặc 60 phút theo policy | Hạn tối đa là bao lâu? |
| Approval status | Người có thẩm quyền và thời điểm | Có phải chờ review không? |
| Network/region | Vùng được cho phép, private access | Endpoint có thuộc vùng chính sách không? |

### 13.1. Pseudocode quyết định quyền

~~~text
function evaluate(request, verifiedPrincipal, resource, policy):
    require verifiedPrincipal.isActive
    require resource.existsAndIsAuthorizedForVisibility
    require request.action in policy.allowedActionsFor(verifiedPrincipal)
    require resource.environment == "development"
    require request.workspaceId belongsTo verifiedPrincipal
    require resource.bindingScope includes request.workspaceId
    require request.ttl <= policy.maxTtlFor(request.action, resource)
    require resource.region in policy.allowedRegions
    require dataClassificationPermits(request.consumer, resource)

    if request.action requires stepUpMfa:
        require verifiedPrincipal.hasRecentMfa

    if request.riskLevel requires approval:
        return WAITING_FOR_APPROVAL

    return ALLOW with smallest role/scope and bounded TTL
~~~

Đây là **pseudocode minh họa, không phải chính sách chạy được trong mọi engine**. Policy thực tế cần kiểm tra attribute nguồn, phiên bản policy, khả năng mất kết nối tới IdP/directory, cache và cách fail-closed trong các hành động quan trọng.

### 13.2. Deny-by-default và resource-level enforcement

Portal có thể lọc những lựa chọn mà người dùng không được phép, nhưng **backend/API/resource vẫn phải kiểm tra quyền**. Một request tự tạo bằng HTTP không được vượt policy chỉ vì UI không hiển thị lựa chọn “production database admin”.

Nếu policy engine lỗi hoặc không lấy được group mới nhất, tránh tự chuyển sang allow-all. Với quyền rủi ro cao, một trạng thái **INDETERMINATE** cần từ chối hoặc chờ xác minh theo policy đã định; không nhầm lỗi nguồn với “không có quyền” nếu cần hỗ trợ người dùng đúng cách.

### 13.3. Quản trị phiên bản policy

Mỗi quyết định nên lưu:

- Policy ID/version đang được áp dụng.
- Principal và resource IDs đã xác minh.
- Action/scope/TTL được cấp hoặc từ chối.
- Thời điểm đánh giá, nguồn group/entitlement nếu có.
- Lý do theo mã rule đủ để audit và hỗ trợ.
- Approver và giới hạn approval nếu liên quan.

Không nên ghi raw access token, password hoặc nội dung dữ liệu nhạy cảm trong quyết định. Khi policy đổi, **các lease còn active** có thể cần được re-evaluate hoặc revoke theo mức độ khẩn cấp; không tự cho phép mọi lease giữ quyền cũ tới lúc expire nếu có yêu cầu cắt quyền ngay.

## 14. Approval, break-glass và quyền khẩn cấp

Không phải mọi yêu cầu đều cần approval bằng tay. Một trải nghiệm developer tốt có thể tự cấp quyền read registry hoặc DB sandbox dựa trên group/role; chỉ một số quyền có tác động lớn mới cần phê duyệt có thẩm quyền.

### 14.1. Cấu trúc phê duyệt có ích

| Cấp rủi ro | Ví dụ | Luồng gợi ý |
|---|---|---|
| **Thấp** | Read package registry dev | SSO + policy tự động |
| **Thấp/vừa** | Write DB sandbox riêng | Policy + TTL và quota |
| **Vừa** | Xem logs dev có dữ liệu nội bộ | Policy + data classification; step-up nếu cần |
| **Cao** | Sửa quyền staging, truy cập tài nguyên chia sẻ | Approval có thẩm quyền, time-box, audit |
| **Rất cao** | Production destructive action | Quy trình riêng, separation of duties và điều kiện khẩn cấp rõ |

Các cấp chỉ minh họa. Tổ chức phải đánh giá rủi ro theo dữ liệu, môi trường và khả năng phá hủy thật; quyền read cũng có thể nhạy cảm nếu dữ liệu bị giới hạn.

### 14.2. Break-glass không phải “mật khẩu admin chung trong wiki”

Khi incident nghiêm trọng khiến luồng thường không sử dụng được, có thể cần **break-glass access**. Một thiết kế an toàn nên:

1. Gắn hành động với **danh tính người sử dụng**, xác thực mạnh và mục đích sự cố.
2. Cấp **role tối thiểu cần cho tác vụ khẩn cấp** trong thời hạn ngắn.
3. Ghi incident ID, lý do, phạm vi, người có thẩm quyền và thời gian.
4. Cảnh báo giám sát theo thời gian gần thực; kiểm tra session và hành động.
5. Có cơ chế thu hồi, post-incident review và khắc phục nguồn gốc sự cố.
6. Kiểm thử định kỳ để biết cơ chế thực sự dùng được khi IdP hoặc broker chính gặp sự cố, đồng thời tránh tạo kênh bypass không được quản lý.

Nếu một cơ chế khẩn cấp bắt buộc dùng credential được niêm phong vì hạn chế nhà cung cấp, nó cần kiểm soát truy cập, lưu giữ, rotation và audit đặc biệt; **không phát tán bí mật dùng chung không kiểm soát** dưới danh nghĩa break-glass.

### 14.3. Step-up xác thực khác approval

**Step-up MFA** xác minh người đang thực hiện có mức tin cậy cao hơn; **approval** là quyết định tổ chức cho phép tác vụ. Có MFA mới không tự làm người dùng được phép xóa database; người quản lý phê duyệt cũng không thay AuthN/authorization ở resource.

## 15. Bảo mật chuỗi công cụ phát triển và remote workspace

### 15.1. Đường phát tán credential thường nằm ngoài broker

Ngay cả khi broker phát token đúng, các thao tác sau vẫn có thể làm rò:

- Script bật shell tracing rồi in lệnh chứa credential.
- Package manager ghi auth token vào config file có quyền đọc quá rộng.
- Ứng dụng đưa toàn bộ environment variables vào crash report.
- IDE extension đọc file credential trong workspace.
- CI lưu workspace hoặc Docker build cache chứa secret.
- Logs ghi SQL connection string đầy đủ.
- Một container privileged đọc token hoặc socket của host.
- Shared remote workspace cho nhiều người nhưng không tách quyền secret.

Cần kiểm soát những nơi **credential đi qua, được lưu và xuất hiện trong debugging**, không chỉ việc phát hành ban đầu.

### 15.2. Bảo vệ trong container/image

- **Không chép secret vào Dockerfile** hoặc build argument có thể xuất hiện trong metadata/layer.
- Nếu build cần credential private registry, dùng cơ chế **build secret/credential mount** do công cụ hỗ trợ, có scope nhỏ và không ghi vào artifact.
- Tránh mount host cloud credential directory, Kubernetes admin config hoặc SSH private key vào mọi Dev Container.
- Dùng identity riêng theo workload khi có thể; hạn chế privilege, network egress và quyền filesystem.
- Chạy secret scanning trước commit và trên CI, có quy trình revoke nếu phát hiện lộ.
- Không chia sẻ cache chứa credential giữa tenant/CI jobs thiếu isolation.

Một base image đã được scan không chứng minh script được checkout từ repo luôn an toàn. Post-create hooks, package install scripts và editor extensions có thể chạy code sau khi image được tạo.

### 15.3. Bảo vệ trong remote workspace

| Nguy cơ | Kiểm soát |
|---|---|
| Một workspace đọc dữ liệu workspace khác | Per-workspace identity, volume/network/secret isolation |
| User mất quyền nhưng session vẫn còn | Revoke gateway session, broker grants và resource access |
| Workspace idle giữ credential dài hạn | Short TTL, rotate/revoke khi suspend, reauth khi resume |
| Browser IDE/port forwarding public | Private-by-default, ACL theo user và TTL |
| Repository từ PR không tin cậy | Trust level riêng, không cấp production/privileged tokens |
| Workspace gắn cloud admin role | Least privilege, không truyền control-plane identity |
| Logs/traces chứa bearer token | Redaction, ACL, retention, incident response |
| Workspace đã delete nhưng còn access | Cleanup verified theo workspace/lease/resource ID |

**Suspend** có thể ngừng compute nhưng không tự hủy mọi credential đã phát. **Delete** phải gọi các bước revoke/cleanup theo hợp đồng và xác minh; nếu nguồn không hỗ trợ revoke tức thời, cần báo mức độ bảo đảm thực tế.

### 15.4. Data residency và kết nối tới sandbox

Với dữ liệu hạn chế, region của workspace và endpoint được cấp quyền phải cùng đáp ứng policy. SSO hợp lệ không cho phép chuyển data qua region không được chấp thuận. Khi local development không được phép chạm dataset, IDP nên đề xuất remote workspace/sandbox đúng vùng, có egress policy; không khuyến khích dùng tunnel cá nhân để vòng qua giới hạn.

## 16. Observability, audit và trách nhiệm của platform team

### 16.1. Cần quan sát điều gì?

| Tín hiệu | Dữ liệu có thể ghi | Không được ghi |
|---|---|---|
| **Access request** | Request ID, principal, action, resource, time | Password và raw token |
| **Policy decision** | Allow/deny, policy version, rule code, approval | Data payload bí mật |
| **Credential issuance** | Issuer, lease ID, role, issued/expires times | Credential value |
| **Token exchange errors** | Invalid audience, expired assertion, issuer unavailable | Assertion/token nguyên vẹn |
| **Resource activity** | Resource ID, action, principal/session ID, status | Query body chứa dữ liệu nhạy cảm nếu không cần |
| **Revocation** | Requested/enforced time, source, outcome | Raw credential |
| **Offboarding** | Principal disabled, grants revoked, exceptions còn lại | Dữ liệu cá nhân ngoài phạm vi |
| **Support incidents** | Correlation ID, environment, reason, sanitized logs | Secret pasted từ máy người dùng |

Một access-request ID cần có thể liên kết tới **policy decision → credential lease → resource access event → revoke** trong phạm vi nguồn hỗ trợ. Không nên dùng raw token làm correlation ID; ngay cả token hash cũng cần cân nhắc quyền và mục đích lưu trữ.

### 16.2. Phân chia trách nhiệm

| Nhóm | Trách nhiệm |
|---|---|
| **Platform Developer Experience** | Self-service UX, CLI, workspace bindings, documentation, task metrics |
| **Identity/IAM** | IdP, SSO/MFA, group lifecycle, authentication assurance |
| **Security** | Policy baseline, privileged access, break-glass, incident response |
| **Secret/credential platform** | Token exchange, lease, rotation, revocation, broker reliability |
| **Resource owner** | Database/registry/cloud roles, resource-level ACL, logs và dữ liệu |
| **Service owner** | Chỉ định service dependency/scope, vận hành app và test scripts |
| **SRE/platform operations** | Observability, SLO, source availability, cleanup/reconciliation |
| **Developer** | Không chia sẻ secret, yêu cầu đúng scope, báo lỗi có correlation ID |

Khi một request thất bại, người dùng cần biết **hệ thống nào chịu trách nhiệm**: thiếu group entitlement là vấn đề identity/policy; DB endpoint không truy cập được là network/provisioning; token hợp lệ nhưng SQL permission denied là quyền tại resource.

### 16.3. Báo lỗi không được đẩy rủi ro cho developer

Thông báo tốt: “Credential DB dev đã hết hạn; đăng nhập lại hoặc làm mới lease theo policy” hay “Bạn không thuộc group được phép truy cập sandbox này; mở yêu cầu access với owner”. Thông báo xấu: “Hãy dùng mật khẩu trong wiki” hoặc “tạm tắt TLS/authorization để debug”.

Một **doctor command** có thể kiểm tra read-only:

~~~text
IDP Access Doctor — checkout-api / development
SSO session active                      PASS
Group entitlement available            PASS
Resource scope matches workspace       PASS
Temporary DB lease validity            EXPIRED
Private DNS / network connectivity     PASS
TLS / certificate trust                PASS
Application DB role authorization      NOT_CHECKED

Next action:
  Request a new short-lived DB lease using your own identity.
  Never paste token or database password into support tickets.
~~~

Đây là **output mô phỏng**, không phải CLI hiện hữu. Doctor không nên âm thầm refresh credential hoặc cấp quyền mới khi người dùng nghĩ lệnh chỉ kiểm tra. Cơ chế sửa/cấp quyền cần tách rõ và áp chính sách.

## 17. Runbook xử lý lỗi và sự cố thường gặp

### 17.1. Developer đăng nhập thành công nhưng không có quyền registry

**Triệu chứng:** SSO PASS, lệnh cài private package trả 401/403.

**Điều tra:**

1. Xác minh username/principal và group membership tại identity provider.
2. Kiểm tra repository/package namespace được phép, phân biệt read và publish.
3. Kiểm tra token audience/scope, thời gian hết hạn và credential helper đang chọn đúng identity.
4. Kiểm tra kết nối DNS/TLS tới registry, proxy và chính sách network.
5. Nếu user thuộc nhóm được phép nhưng policy không cấp, báo rule/reason code và owner quản lý quyền.
6. Sau khi sửa quyền, xin credential mới qua broker; không dùng token của đồng nghiệp.

**Không làm:** cấp quyền publish/admin cho toàn registry để khắc phục lỗi đọc package.

### 17.2. Database credential hết hạn giữa integration test

**Triệu chứng:** test bắt đầu bình thường, sau một thời gian client không kết nối được hoặc query trả authentication error.

**Điều tra:**

1. Xác minh lease ID, expiresAt và role gắn đúng sandbox database.
2. Kiểm tra client connection pool, số kết nối còn sống và thời điểm auth failure.
3. Nếu test cần lâu hơn TTL mặc định, dùng cơ chế refresh/renew có policy hoặc chia nhỏ test; không đổi sang một admin password cố định.
4. Đảm bảo credential mới được trao cho client qua kênh an toàn; kết nối cũ bị đóng/thu hồi theo engine.
5. Chạy test lại và xác minh audit phản ánh credential issuance mới đúng principal.

**Lưu ý:** một kết nối đã mở có thể chịu tác động khác với kết nối mới khi credential bị revoke; phải test theo cơ chế database thực tế, không tự suy từ một lỗi login.

### 17.3. CI federation lỗi sai audience hoặc subject

**Triệu chứng:** CI nhận OIDC assertion nhưng cloud token exchange báo không đủ điều kiện trust.

**Điều tra:**

1. Kiểm tra issuer và audience được cấu hình đúng cho token exchange.
2. So trust policy với repo/ref/environment/job claims thực tế **sau khi đã lọc dữ liệu nhạy cảm**.
3. Xác minh workflow có đúng quyền xin OIDC token, phiên bản action/CLI và environment protection.
4. Nếu request đến từ PR chưa tin cậy, xem việc từ chối là **kết quả policy đúng** thay vì lỗi cần bypass.
5. Không nới trust thành “mọi repository/mọi branch” để cho build qua.
6. Tạo test trust policy trong sandbox và review thay đổi trước khi áp dụng rộng.

### 17.4. Workspace bị xóa nhưng token còn dùng được

**Triệu chứng:** control plane báo workspace Deleted, resource audit vẫn ghi request từ lease có liên hệ workspace trước.

**Điều tra:**

1. Tra workspace ID → lease IDs → issuer/principal → resource IDs.
2. Phân biệt token thực sự còn được resource chấp nhận với log sự kiện đến trễ.
3. Kiểm tra workflow delete đã gọi revoke và có nhận xác minh từ nguồn chưa.
4. Nếu token tự chứa chưa hỗ trợ revoke ngay, áp biện pháp policy/network phù hợp và ghi cửa sổ hiệu lực còn lại.
5. Nếu resource cần dừng ngay, sử dụng cơ chế revoke/terminate session của resource provider theo quyền được ủy quyền.
6. Sửa reconciliation để một lần lỗi cleanup không tạo quyền mồ côi; ghi incident và postmortem nếu có tác động.

**Không làm:** xem “đã xóa row lease trong database của portal” là bằng chứng credential không còn được chấp nhận.

### 17.5. Phát hiện credential chung trong repository

**Triệu chứng:** scanner phát hiện cloud access key hoặc DB password trong Git.

**Hành động ưu tiên:**

1. Xác định phạm vi lộ, loại secret và môi trường; hạn chế chia sẻ thêm nội dung credential.
2. **Revoke/rotate credential** tại nguồn có thẩm quyền và kiểm tra việc sử dụng bất thường.
3. Xem xét Git history, CI artifacts, caches, logs, forks và các bản sao khác theo quy trình sự cố; chỉ xóa khỏi commit hiện tại không đủ.
4. Cấp lại quyền qua per-user/workload identity hoặc broker thay cho bí mật dùng chung.
5. Cập nhật secret scanning, review và tài liệu bootstrap để ngăn tái diễn.
6. Ghi incident, người xử lý, thời gian revoke và kết quả xác minh; không đưa raw secret vào biên bản.

**Không nên** yêu cầu mọi developer copy lại một mật khẩu mới vào file chung. Việc thay một bí mật dùng chung bằng bí mật dùng chung khác chỉ tạm giảm rủi ro của bản đã lộ, không sửa kiến trúc.

### 17.6. User chuyển team nhưng vẫn có quyền sandbox cũ

**Triệu chứng:** directory đã thay group, nhưng người dùng có thể query sandbox thuộc team trước.

**Điều tra:**

1. Đối chiếu entitlement và group claims hiện tại, policy cache TTL và thông tin identity.
2. Liệt kê lease/role/session còn active của principal trong phạm vi được phép.
3. Chặn cấp mới theo group mới; revoke các grant không còn phù hợp.
4. Kiểm tra tài nguyên thực sự từ chối các thao tác theo quyền cũ.
5. Rà soát workload/job identity hoặc SSH cert được phát theo team cũ nếu có.
6. Theo dõi cửa sổ tồn tại do token offline hoặc resource cache; nâng mức xử lý nếu vượt SLA.

**Không làm:** chỉ xóa người dùng khỏi danh sách trên portal mà bỏ qua database/cloud roles.

### 17.7. Hệ thống cấp quyền/broker đang outage

**Triệu chứng:** request mới timeout, CLI không lấy được credential dù SSO hợp lệ.

**Điều tra:**

1. Phân biệt IdP outage, policy engine, broker, issuer trust, registry/network và resource chính.
2. Công bố incident và trạng thái; chỉ retry lỗi tạm thời với backoff có giới hạn.
3. Không tự động chuyển sang mật khẩu admin dùng chung hoặc allow-all policy.
4. Các credential đã phát có thể tiếp tục hoạt động tới khi hết hạn; giải thích giới hạn này và đánh giá rủi ro.
5. Nếu có cơ chế break-glass được duyệt, sử dụng đúng phạm vi và audit, không phổ biến secret chung.
6. Khôi phục, reconcile yêu cầu đang chờ và kiểm tra các lease cấp trùng/mồ côi.

## 18. Chỉ số bảo mật và Developer Experience

Một mô hình JIT có thể giảm thời gian credential lộ, nhưng nếu developer mất hàng giờ chờ quyền đọc registry, họ có thể tìm đường vòng. Phải đo **an toàn, chất lượng vận hành và giá trị cho người dùng** cùng lúc.

| KPI | Định nghĩa gợi ý | Câu hỏi |
|---|---|---|
| **Time-to-access P50/P95** | Từ request hợp lệ tới khi resource-level capability test đạt | Developer chờ bao lâu để bắt đầu làm việc? |
| **Self-service grant rate** | Request low-risk đạt ACTIVE không cần platform intervention / request low-risk hợp lệ | JIT có thực sự self-service? |
| **Grant issuance success** | Số issuance đạt policy + resource acceptance / request hợp lệ được cho phép | Broker và integration có đáng tin? |
| **Access request denial correctness** | Deny hợp lệ theo kiểm thử policy / các trường hợp deny được kiểm tra | Policy có chặn đúng quyền không? |
| **Credential exposure incidents** | Sự cố rò secret theo nguồn/loại trong kỳ | Rủi ro có giảm? |
| **Long-lived shared secret inventory** | Số credential chung không có owner/TTL hoặc quá hạn migration | Nợ kiến trúc còn bao nhiêu? |
| **Least-privilege coverage** | Grants được đánh giá và đáp ứng scope nhỏ / tổng grants thuộc diện đo | Có đang cấp quyền quá rộng? |
| **Revocation enforcement latency** | Từ sự kiện revoke tới khi resource xác nhận từ chối quyền | Có cắt quyền đúng thời hạn? |
| **Orphaned active grants** | Lease/role không còn principal/workspace/resource owner hợp lệ | Cleanup có tin cậy? |
| **Failed refresh/expiry UX** | Tỷ lệ tác vụ bị gián đoạn bởi lỗi TTL/refresh không chủ ý | TTL có phù hợp tác vụ? |
| **Policy exception backlog** | Ngoại lệ quá hạn, theo mức rủi ro và team | Có tích tụ quyền đặc biệt? |
| **Access support tickets** | Ticket xin quyền trên số developer hoặc request hợp lệ | Người dùng có bị phụ thuộc hỗ trợ thủ công? |
| **Developer task success** | Tác vụ “đăng nhập → xin quyền → test → trả quyền” hoàn tất / tác vụ thử | Nền tảng có tạo năng suất? |

### 18.1. Ví dụ định lượng

Trong một thử nghiệm giả định có **80 request quyền database development hợp lệ**, trong đó:

- **64 request** đạt ACTIVE và hoàn thành capability test mà không cần platform engineer can thiệp.
- **10 request** thành công nhưng cần hỗ trợ.
- **6 request** chưa hoàn tất hoặc thất bại.

~~~text
Self-service grant completion = 64 / 80 × 100% = 80%
Total successful grants       = 74 / 80 × 100% = 92.5%
Failed/pending grants         =  6 / 80 × 100% = 7.5%
~~~

Hai tỷ lệ đầu trả lời các câu hỏi khác nhau. Một response từ broker chỉ cho biết credential đã phát không đủ để tính là grant thành công nếu endpoint/TLS/permission của resource vẫn lỗi. Mẫu số phải được công bố rõ; request bị từ chối **đúng policy** không nên gộp chung vào lỗi hệ thống mà vẫn cần theo dõi trải nghiệm người dùng.

### 18.2. Đánh giá việc thu hồi

Ví dụ chính sách đòi quyền nhạy cảm phải bị vô hiệu hóa tại resource trong khoảng thời gian giới hạn sau khi có yêu cầu revoke. Cần đo:

1. Thời điểm request revoke.
2. Thời điểm issuer/broker hoàn thành thay đổi.
3. Thời điểm hệ thống đích thực sự không chấp nhận credential/grant.
4. Các phiên đã mở có được xử lý theo policy không.
5. Tỷ lệ vượt ngưỡng, các nguồn không hỗ trợ revoke trước hạn và trạng thái manual review.

Không chỉ đo thời gian cập nhật UI. **Revocation correctness** quan trọng hơn việc hiển thị nút “Revoke succeeded” thật nhanh.

### 18.3. Đo theo phân khúc

Phân nhóm theo:

- **Human vs workload identity**.
- **Resource type**: repo, registry, database, queue, cloud, logs.
- **Environment**: dev, staging, production.
- **Local vs Dev Container vs remote workspace vs CI**.
- **Policy/risk class** và cần approval hay tự cấp.
- **Issuer/provider** và loại credential.
- **Token/lease TTL** và thời lượng tác vụ.
- **Project type/team/region** trong phạm vi được phép phân tích.

Một median time-to-access tốt có thể che khuất P95 rất cao cho remote developer vì lỗi SSO hoặc private DNS. Dữ liệu telemetry cần giới hạn theo bảo mật và quyền riêng tư, không theo dõi nội dung công việc cá nhân ngoài mục đích vận hành nền tảng.

## 19. Lộ trình triển khai JIT access trong IDP

### Giai đoạn 1: kiểm kê secret dùng chung và nhiệm vụ thực tế

1. Tìm tài khoản, token, cloud keys hoặc password có phạm vi rộng và tồn tại lâu trong các workflow phát triển (không sao chép raw secret vào báo cáo).
2. Gắn owner, resource, loại quyền, nơi đang dùng, mức rủi ro và kế hoạch migration.
3. Khảo sát thời gian xin quyền thực tế, lỗi onboarding và các hành vi workaround.
4. Ưu tiên những đường dùng nhiều: private package registry, dev database, remote workspace, CI artifact upload.

### Giai đoạn 2: chọn một use case JIT đầu tiên

Ví dụ **database sandbox read/write**:

1. Developer đăng nhập SSO và chọn sandbox resource theo workspace.
2. Backend xác minh group, owner, data classification và quota.
3. Broker cấp DB credential động hoặc per-workspace role theo TTL.
4. CLI/app nhận credential qua kênh bảo vệ, không hiển thị trên catalog.
5. Doctor xác nhận DNS, TLS, AuthN, AuthZ và capability.
6. Release/revoke/expiry có audit và kiểm tra ở database.

Đây là một **đường dọc hoàn chỉnh** có thể dùng thực tế, tốt hơn triển khai UI xin quyền cho 15 loại resource nhưng chưa xác minh cách revoke.

### Giai đoạn 3: mở rộng sang CI và remote workspace

- Federation/OIDC cho CI jobs với trust policy ràng buộc chính xác.
- Workload identity riêng cho remote workspace, không dùng cluster admin token.
- Token exchange/secret agent cho private registry hoặc dev API.
- TTL, refresh và revoke phù hợp với test job dài, workspace suspend/resume và offboarding.
- Runbook và observability từ request tới resource.

### Giai đoạn 4: quản trị và tối ưu

- Policy-as-code, approval có rủi ro, exceptions có owner và hạn.
- Inventory và alert cho shared long-lived credentials còn tồn tại.
- Kiểm thử isolation, revoke behavior và failure injection.
- Dashboard DX + security, đo time-to-access, grant success và revoke latency.
- Quy trình break-glass được diễn tập có audit.
- Migration từ shared key theo từng hệ thống, không xóa bất ngờ một secret khi ứng dụng legacy chưa có đường thay thế.

### 19.1. MVP cần những gì?

Một MVP thực sự hữu ích có thể chỉ gồm:

| Năng lực | Điều kiện hoàn thành |
|---|---|
| **Human SSO** | Developer đăng nhập và được xác minh đúng team |
| **Target selection** | Chỉ chọn resource development được phép |
| **Policy & scope** | Read/write rõ, TTL và quota, không vượt quyền |
| **Credential broker** | Không phát tán shared password, có lease ID |
| **Delivery** | CLI/app dùng được credential mà không in ra UI/log |
| **Verification** | Test kết nối và quyền resource thành công |
| **Revoke/expiry** | Có thời hạn, hành động thu hồi và bằng chứng enforcement |
| **Audit & support** | Request/operation IDs, trạng thái, lỗi và owner rõ |
| **Metrics** | Time-to-access và tỷ lệ tác vụ hoàn thành |

Nếu thiếu một đường thực thi và xác minh quyền, gọi quy trình là self-service chỉ vì có form yêu cầu trên portal sẽ gây kỳ vọng sai cho developer.

## 20. Bài tập tình huống: loại bỏ mật khẩu chung của nhóm Checkout

**Bối cảnh:** công ty có 150 developer. Nhóm Checkout duy trì TypeScript API, PostgreSQL development, Redis/queue sandbox và private package registry. Một số người dùng Dev Container local, số khác dùng remote workspace. CI cần tải package private và ghi build artifact vào cloud bucket dev. Hiện tại nhóm dùng:

- Một tài khoản DB development chung có quyền owner và password nằm trong wiki.
- Một cloud access key chung được thêm vào nhiều CI variable groups.
- Một registry publish token chung dùng cả cho install package.
- Một file .env mẫu chứa token còn hiệu lực.
- Một remote workspace service account được cấp quyền cloud rộng cho mọi project.

Tổ chức đặt mục tiêu giảm phát tán secret mà vẫn giúp developer chạy integration test trong thời gian phù hợp. Một số test mất 40 phút; khi người dùng chuyển nhóm, quyền cũ phải được xử lý có audit.

### Yêu cầu thực hành

1. **Threat model:** phân loại rủi ro cho năm cách dùng credential cũ và mô tả vì sao chỉ rotate tất cả password mỗi tháng chưa giải quyết toàn bộ vấn đề.
2. **Identity matrix:** tách danh tính developer, Dev Container, remote workspace, CI job và provisioning control plane; mỗi principal cần truy cập những resource nào?
3. **Scope:** xác định quyền tối thiểu cho đọc registry, publish package, query DB dev, chạy integration test và upload artifact.
4. **Cơ chế cấp quyền:** chọn OIDC/federation, workload identity, broker hoặc DB dynamic credentials theo từng use case; nêu giới hạn của provider cần kiểm chứng.
5. **TTL/refresh:** chọn nguyên tắc thời hạn phù hợp cho test 40 phút mà không quay lại secret dài hạn; giải thích cách refresh an toàn.
6. **Self-service workflow:** thiết kế request → policy → approval nếu cần → issuance → delivery → verification → revoke, có operation IDs và error states.
7. **CI security:** mô tả trust policy cần ràng buộc những gì để một PR không đáng tin không nhận quyền ghi bucket ngoài phạm vi.
8. **Remote isolation:** nêu cách tránh code trong workspace A lấy credential của workspace B hoặc control plane.
9. **Offboarding:** một developer chuyển team giữa ngày và có các token còn sống. Nêu những hành động cần làm, mức bảo đảm và cách đo thu hồi.
10. **Incident:** scanner phát hiện key chung trong Git history. Lập runbook xử lý trước mắt và kế hoạch migration lâu dài.
11. **DX & security KPIs:** chọn ít nhất ba chỉ số trải nghiệm, ba chỉ số an toàn và một chỉ số tài nguyên/chi phí, định nghĩa mẫu số.
12. **Failure-mode test:** giả lập broker outage, token expiry giữa test, revoke failed và thiếu network; nêu trạng thái portal phải hiển thị.

### Gợi ý lời giải

Tài khoản DB chung cần được thay bằng per-workspace role hoặc dynamic DB credentials có TTL và quyền SQL hạn chế. Registry install chỉ cần read scope; publish token chỉ cấp qua workflow được phép. CI dùng federation/STS khi được hỗ trợ, trust ràng buộc issuer/audience/repo/ref/workflow và role write đúng bucket dev. Remote workspace dùng identity riêng, không nhận cloud admin key.

Với integration test dài 40 phút, không nhất thiết kéo TTL credential lên rất dài: có thể thiết kế refresh/renew theo policy, hoặc cấp thời hạn đủ cho job trong mức rủi ro cho phép và kiểm tra quyền tại mỗi lần gia hạn. Developer chuyển team phải bị chặn cấp mới, revoke grant và kiểm tra resource-level enforcement; JWT offline có thể tồn tại tới expiry nếu không có cơ chế revoke. Key đã lộ phải bị rotate/revoke và điều tra nơi sao chép, không chỉ xóa một dòng trong file mới nhất.

### Tiêu chí đánh giá

| Khía cạnh | Bài làm đạt khi |
|---|---|
| **Trust boundaries** | Phân biệt người, workspace, app, CI và broker; không dùng một admin identity chung |
| **Least privilege** | Scope gắn đúng resource/environment và tác vụ |
| **Hạn sống** | TTL, refresh, revoke và giới hạn thực tế được công bố |
| **Không phát tán** | Không hiển thị/commit secret; delivery an toàn có audit |
| **Resource enforcement** | Không chỉ cấp token mà còn xác minh AuthN/AuthZ ở nguồn |
| **An toàn sự cố** | Có runbook rotate/revoke, offboarding và break-glass phù hợp |
| **Developer Experience** | Có self-service, lỗi rõ, thời gian xin quyền đo được |
| **Khả năng vận hành** | Policy versions, operation IDs, trạng thái lỗi, cleanup và owner |

## 21. Câu hỏi tự kiểm tra

1. Vì sao một tài khoản database dùng chung không phù hợp dù database chỉ ở môi trường development?
2. Identity, authorization, grant, session, credential, lease và TTL khác nhau ở điểm nào?
3. Một token có TTL 15 phút có tự an toàn nếu mang quyền xóa dữ liệu production không?
4. SSO authentication thành công có đủ để một developer truy cập tất cả repository của công ty không?
5. Vì sao cần tách danh tính người dùng, workspace và ứng dụng chạy trong workspace?
6. Standing eligibility trong mô hình JIT khác một admin credential đang hoạt động thường trực thế nào?
7. OIDC ID token và OAuth access token có cùng mục đích không? Nêu cách sử dụng phù hợp.
8. Khi CI dùng OIDC để assume cloud role, thành phần nào thực sự quyết định quyền cloud?
9. Vì sao một PR chưa đáng tin không nên được cấp deployment role chỉ vì nó chạy trong repo hợp lệ?
10. Khi nào dùng database dynamic credential, và cần lưu ý gì về kết nối DB đã mở khi role bị thu hồi?
11. Tại sao secret broker không nên trả raw password ra trang service catalog?
12. Giao credential qua environment variable có hoàn toàn an toàn không?
13. Vì sao không nên mount toàn bộ host cloud credentials vào Dev Container?
14. Hết hạn SSO session có đồng nghĩa mọi JWT/resource session đã bị vô hiệu hóa ngay không?
15. Điều gì quyết định có thể revoke JWT đã phát trước expiration hay không?
16. Khi portal báo Revoke thành công nhưng resource vẫn chấp nhận credential, trạng thái quản trị đúng phải là gì?
17. Quyền xem service trong catalog có cho phép query database resource liên quan không?
18. IAM group bị disable nhưng người dùng vẫn có access token còn hạn: cần xử lý và đo điều gì?
19. Step-up MFA và approval giải quyết hai vấn đề khác nhau như thế nào?
20. Break-glass access cần bảo đảm những yếu tố audit, hạn sống và hậu kiểm nào?
21. Khi broker outage, vì sao chuyển sang shared cloud admin key không phải một giải pháp tự động hợp lý?
22. Đâu là sự khác biệt giữa resource created, credential issued và user task completed?
23. Những KPI nào phát hiện quyền dùng chung tồn tại lâu dài hoặc revoke chậm?
24. Một test 40 phút liên tục cần credential 1 năm không? Giải thích cách chọn TTL/refresh theo policy.

## Thuật ngữ tham khảo

| Thuật ngữ | Diễn giải ngắn |
|---|---|
| **JIT access** | Cấp quyền gần lúc cần, theo scope và thời hạn rõ |
| **Least privilege** | Chỉ cấp hành động/resource tối thiểu cho tác vụ |
| **Federation** | Hệ thống tin bằng chứng identity từ nguồn khác theo trust policy |
| **STS / token exchange** | Cơ chế đổi bằng chứng danh tính lấy credential/session có hạn |
| **Workload identity** | Danh tính của process/job/workspace |
| **Credential broker** | Hệ thống cấp, theo dõi, đổi hoặc thu hồi credential theo policy |
| **Dynamic secret** | Credential được tạo theo lease thay vì mật khẩu tĩnh dùng chung |
| **Audience** | Resource/client dự kiến chấp nhận token |
| **Scope** | Phạm vi quyền mà token/grant đại diện |
| **Lease** | Hợp đồng cấp quyền/credential với thời hạn và vòng đời |
| **Revocation** | Hành động vô hiệu hóa quyền/token/session theo khả năng nguồn |
| **Break-glass** | Quy trình quyền khẩn cấp được quản lý, kiểm toán và kiểm soát |
| **Deny-by-default** | Chỉ cấp hành động khi policy có căn cứ cho phép |
| **Resource-level enforcement** | Hệ thống đích trực tiếp kiểm tra và từ chối thao tác không được phép |

## Kết luận

**Cấp quyền truy cập tạm mà không phát tán bí mật dùng chung** không phải là thay mật khẩu cũ bằng một mật khẩu mới hoặc làm token ngắn hơn một cách hình thức. Giải pháp cần **danh tính rõ ràng, phân quyền đúng resource và environment, credential có hạn sống, cơ chế giao an toàn, refresh/thu hồi có thể kiểm chứng và audit truy vết được**. OIDC federation, workload identity, cloud STS, database dynamic credentials và secret broker là những công cụ có thể giúp đạt mục tiêu đó khi được tích hợp đúng với trust policy và hệ thống đích.

Trong **Internal Developer Platform**, các năng lực này phải xuất hiện như một hành trình developer **tự phục vụ có guardrail**: từ service catalog hoặc template, người dùng chọn đúng sandbox, đăng nhập, nhận quyền cần thiết, chạy test và trả quyền mà không phải xin mật khẩu chung qua chat. Kết quả được đánh giá bằng cả **an toàn truy cập, khả năng thu hồi thật sự và thời gian developer hoàn thành công việc**, để nền tảng vừa giảm rủi ro vừa giảm ma sát trong phát triển.
