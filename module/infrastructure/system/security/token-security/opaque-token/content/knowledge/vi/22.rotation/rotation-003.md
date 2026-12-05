# Client secret rotation trong OAuth 2.0 và hệ thống opaque access token

## Mục tiêu học tập

Sau bài **“Client secret rotation”** thuộc chương **Rotation**, bạn có thể:

- Giải thích **client secret** là thông tin xác thực của confidential OAuth Client với Authorization Server (AS), khác với **opaque access token**, refresh token và khóa ký JWT.
- Phân biệt xoay secret định kỳ (**planned rotation**) với **thu hồi khẩn cấp** khi secret bị lộ, và lý do hai tình huống có quy trình chuyển tiếp khác nhau.
- Thiết kế vòng đời secret: **tạo secret mới → kích hoạt ở AS → phân phối an toàn → chuyển Client sang secret mới → kiểm chứng → ngừng secret cũ → giám sát và dọn dẹp**.
- Hiểu điều kiện để triển khai **zero-downtime rotation**, giới hạn của giai đoạn overlap hai secret và phương án khi AS không hỗ trợ nhiều secret hoạt động cho cùng một client_id.
- Áp dụng secret manager, versioning, phân quyền tối thiểu, audit, triển khai nhiều instance và quy trình rollback mà không làm lộ credential.
- Chẩn đoán lỗi **invalid_client** tại token endpoint; phân biệt với **invalid_grant**, **invalid_token**, **insufficient_scope** và lỗi xác minh opaque token qua **RFC 7662 introspection**.
- Phân tích tác động của client secret rotation tới **access token đã cấp, refresh token, grant, scope, audience, thu hồi và cache**: những yếu tố nào tự thay đổi và những yếu tố nào không.
- Phân biệt secret của OAuth Client xin token với **credential của Resource Server để gọi introspection**, và lên kế hoạch xoay vòng cho cả hai trong kiến trúc phù hợp.
- Viết runbook, ma trận kiểm thử, cảnh báo và phương án ứng phó sự cố cho việc xoay secret an toàn.

## 1. Client secret là gì và tại sao phải xoay vòng?

Trong OAuth 2.0, một **confidential Client** có khả năng giữ bí mật credential có thể được Authorization Server cấp một **client_id** cùng phương thức xác thực Client, ví dụ **client_secret_basic** hoặc **client_secret_post**.

Ví dụ hệ thống:

- **Authorization Server:** auth.example.test.
- **Confidential Client:** billing-worker, chạy trên backend.
- **Resource Server:** payments-api.
- **Access token:** opaque Bearer token do AS phát hành.
- **Client authentication:** billing-worker dùng client_id và client secret khi gọi token endpoint.

**client_id** là định danh; **client secret** là thông tin bí mật dùng để AS kiểm tra bên đang gọi token endpoint có quyền đại diện cho Client đó không. Nếu secret bị lộ, kẻ tấn công có thể thử tự nhận mình là billing-worker và xin access token trong phạm vi Client được phép, tùy grant và các kiểm soát bổ sung.

**Client secret rotation** là quy trình thay thế credential cũ bằng credential mới, triển khai nó đến đúng Client, rồi vô hiệu credential cũ. Mục đích là **giảm thời gian tồn tại của bí mật bị lộ**, cho phép thay đổi khi có sự cố, và duy trì khả năng cấp token ổn định.

> **Nguyên tắc cốt lõi:** Đổi secret **không tự động đổi quyền OAuth của Client**, cũng **không mặc nhiên thu hồi access token hoặc refresh token đã cấp**. Đây là những vòng đời khác nhau và phải được xử lý theo chính sách của AS.

### 1.1. Bốn loại credential/dữ liệu thường bị nhầm

| Thành phần | Ai sở hữu/dùng? | Công dụng | Khi xoay client secret, tự thay đổi không? |
|---|---|---|---|
| **client_id** | AS đăng ký, Client dùng để định danh. | Chọn bản ghi và chính sách Client. | **Thông thường không**, nếu vẫn cùng client registration. |
| **client_secret** | Confidential Client và AS. | Xác thực Client tại token endpoint hoặc endpoint yêu cầu tương ứng. | **Có**, đây là đối tượng được thay thế. |
| **Opaque access token** | AS phát hành, Client giữ và RS nhận. | Credential gọi API; RS xác minh active/scope/audience. | **Không mặc định**; còn hiệu lực theo trạng thái và policy của AS. |
| **Refresh token** | AS phát hành, Client được cấp và giữ. | Xin access token mới theo refresh grant khi được phép. | **Không mặc định bị rotate/revoke**, nhưng refresh grant có thể cần client authentication bằng secret mới. |
| **AS signing key/JWKS** | AS dùng ký token/response, RS có thể xác minh JWT. | Chứng minh chữ ký của dữ liệu được ký. | **Không**; đây là vòng đời khóa riêng. |
| **RS introspection credential** | RS dùng để tự xác thực với AS khi introspect. | Cho phép truy vấn trạng thái token theo RFC 7662. | **Chỉ thay nếu chính credential đó được xoay**, không liên quan tất yếu tới secret của billing-worker. |

Nếu Client dùng **private_key_jwt** hoặc **mTLS** thay client secret, phương pháp xoay vòng là xoay **khóa/chứng chỉ** tương ứng, không nên áp dụng máy móc quy trình thay chuỗi client_secret cho mọi phương thức xác thực.

### 1.2. Opaque token không chứa client secret

Opaque access token có thể giống một chuỗi ngẫu nhiên:

~~~text
access_token = opq_h4S9pX2rD8wQ6vN1kY3zM7tB5fL0cP
~~~

Đây là giá trị minh họa, không có tiền tố opaque token chuẩn bắt buộc. Resource Server **không dùng client secret của billing-worker để giải mã hay xác minh token**. Trong kiến trúc introspection, RS trao đổi với AS để nhận metadata tin cậy.

Vì vậy:

- Xoay secret **không làm thay đổi cấu trúc** opaque access token.
- Token đã cấp trước rotation **có thể vẫn active** nếu AS chưa thu hồi hoặc token chưa hết hạn.
- Nếu mục tiêu là vô hiệu hóa token do kẻ tấn công đã xin, cần **thu hồi token/grant/phiên** hoặc áp dụng cơ chế trạng thái khác, không chỉ đổi secret.
- RS vẫn phải kiểm tra **active, audience, scope, thời hạn, ràng buộc bên gửi (nếu có) và quyền đối tượng**.

## 2. Vì sao confidential client cần kế hoạch rotation?

Một client secret có thể lộ qua những đường phổ biến:

| Nguyên nhân | Ví dụ | Hậu quả |
|---|---|---|
| Source repository | Secret hardcode rồi bị commit vào Git. | Người có quyền đọc code/history có thể lấy credential. |
| Pipeline/CI-CD | Secret xuất hiện trong build logs hoặc artifacts. | Một môi trường vận hành phụ có thể tiết lộ secret. |
| Container/runtime | Secret nằm trong environment/debug dump bị thu thập sai phạm vi. | Kẻ có quyền đọc tiến trình/container có thể lấy secret. |
| Logging/tracing | Authorization header hoặc token endpoint request body bị ghi lại. | Credential có thể bị phát tán qua hệ thống quan sát. |
| Người vận hành | Secret được gửi qua email/chat hoặc lưu trong tài liệu dùng chung. | Mất khả năng kiểm soát nơi credential được sao chép. |
| Third-party compromise | Dịch vụ, agent hoặc thư viện có quyền đọc secret bị xâm phạm. | Attacker có thể dùng secret từ môi trường ngoài. |
| Credential tồn tại quá lâu | Không có lịch thay, owner hoặc runbook. | Nếu đã bị lộ mà không phát hiện, cửa sổ rủi ro kéo dài. |

**Rotation định kỳ giảm thời gian dùng được của một secret cũ**, nhưng không tự ngăn mọi hành vi lạm dụng nếu attacker đã dùng secret xin token còn hạn. Không thay thế phòng thủ tại nguồn: giảm quyền đọc secret, không hardcode, chống lộ log, giám sát và giới hạn scope/audience.

### 2.1. Hai loại rotation cần chính sách khác nhau

| Tiêu chí | **Planned rotation** | **Emergency rotation** |
|---|---|---|
| Kích hoạt | Theo lịch, thay môi trường, tuân thủ chính sách nội bộ. | Secret nghi bị lộ, lộ trong log/repo, phát hiện truy cập trái phép. |
| Mục tiêu chính | Thay secret **không gián đoạn** cấp token. | **Dừng khả năng dùng credential bị lộ càng sớm càng an toàn**. |
| Overlap secret cũ và mới | Có thể cho phép **ngắn hạn** để rolling deployment. | Thường phải **ngắt secret cũ sớm**, không duy trì overlap chỉ vì uptime. |
| Rollback về secret cũ | Có thể có điều kiện nếu chưa nghi bị lộ và policy cho phép. | **Không** quay lại secret bị nghi compromised. |
| Tác động tới token đã cấp | Không tự vô hiệu, trừ policy AS. | Phải đánh giá/thu hồi token hoặc grant đã có thể bị attacker sử dụng. |
| Điều phối | Runbook, lịch triển khai, audit/cảnh báo. | Incident response, khoanh vùng, revoke, điều tra log/issuer và kiểm chứng hậu quả. |

**Không có một chu kỳ bắt buộc** như 30/60/90 ngày trong bản thân OAuth 2.0. Tổ chức cần chọn theo nguy cơ, khả năng hệ thống, loại Client, thời hạn credential do AS cấp và chính sách tuân thủ.

## 3. Client authentication ở token endpoint

### 3.1. client_secret_basic

Trong cơ chế **client_secret_basic**, confidential Client trình credential bằng HTTP Basic Authentication tới **token endpoint** qua TLS. Ví dụ rút gọn:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <gia-tri-Base64-cua-client-id-va-client-secret-duoc-encode-dung>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=payments%3Aread
~~~

HTTP Basic **Base64 không phải mã hóa bảo mật**; bắt buộc dùng TLS và bảo vệ header khỏi log/trace. RFC 6749 mục 2.3.1 yêu cầu xử lý encoding client_id và client_secret theo quy tắc **application/x-www-form-urlencoded** trước khi tạo chuỗi Basic; không đơn giản ghép tùy ý khi credential chứa ký tự đặc biệt.

**Ví dụ trên không chứa secret thật.** Trong production nên để thư viện OAuth/HTTP đã được kiểm chứng thực hiện encoding thay vì tự thao tác Base64 bằng logic rời rạc.

### 3.2. client_secret_post

Một AS có thể hỗ trợ gửi credential trong body form:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=billing-worker&client_secret=<secret-form-encoded>
~~~

Cách này cũng yêu cầu TLS, nhưng dễ bị lộ nếu hệ thống ghi **request body**. RFC 6749 cho phép cơ chế này nhưng không khuyến khích so với HTTP Basic khi khả dụng. Ưu tiên một phương thức được AS hỗ trợ và được tổ chức phê duyệt, không tự suy rằng secret trong body là không nhạy cảm.

**Không gửi client secret trong query string**. URL có thể lọt vào access log, history, monitoring, proxy và telemetry.

### 3.3. AS từ chối credential cũ sau rotation

Khi Client vẫn dùng secret đã bị vô hiệu, token endpoint có thể trả lỗi OAuth:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store
WWW-Authenticate: Basic realm="oauth2-token"

{"error":"invalid_client"}
~~~

Đây là phản hồi **minh họa** khi Client dùng HTTP Basic; mã HTTP/chi tiết challenge theo quy tắc RFC 6749 và AS thực tế. Một số request có phương thức xác thực khác có thể nhận mã phù hợp khác.

**invalid_client không đồng nghĩa access token của người dùng đang inactive.** Nó nói về **xác thực bên xin token**, không phải trạng thái của một Bearer token tại Resource Server.

### 3.4. Không phải mọi OAuth Client đều giữ được secret

**Public client** như SPA JavaScript hoặc ứng dụng mobile phân phối rộng rãi **không thể bảo vệ một client secret cố định như confidential backend**. Nếu nhúng secret vào browser bundle/mobile binary, người sử dụng có thể trích xuất nó; rotation chỉ thay một giá trị công khai bằng giá trị công khai khác.

Public client thường dùng **Authorization Code + PKCE** và các kiểm soát tương ứng, không được “nâng lên confidential” chỉ bằng client_secret hardcode. Đối với SPA có nhu cầu giữ token/credential server-side, cân nhắc mô hình **Backend-for-Frontend (BFF)**.

## 4. Điều kiện để xoay client secret không gián đoạn

Zero-downtime rotation nghĩa là **các request cấp token hợp lệ tiếp tục thành công** trong lúc các instance Client chuyển từ secret cũ sang secret mới. Để làm được điều này, AS và Client cần cơ chế rõ ràng.

### 4.1. AS có hỗ trợ nhiều secret đang hoạt động không?

Một số Authorization Server cho phép cùng một **client_id** tạm có:

~~~text
Client registration: billing-worker

Secret S1: active (old, cần ngừng sau cutover)
Secret S2: active (new, đang rollout)
~~~

AS chấp nhận **S1 hoặc S2** trong cửa sổ chuyển tiếp, giúp instance Client cũ và mới cùng xin token thành công. Sau khi mọi instance dùng S2, AS vô hiệu S1.

**OAuth 2.0 không bắt buộc mọi AS hỗ trợ hai client secret đồng thời**. Đây là tính năng implementation/product-specific, có thể được quản lý qua admin console, API quản trị hoặc secret-rotation endpoint của nhà cung cấp.

Nếu AS chỉ cho **một secret cho mỗi client_id**, việc thay ngay S1 bằng S2 có thể gây lỗi **invalid_client** cho instance chưa được cập nhật. Cần xác nhận khả năng AS trước khi hứa zero downtime.

### 4.2. Những điều kiện khác

1. **Secret manager** có khả năng phân phối phiên bản mới an toàn mà không cần hardcode.
2. **Inventory** biết tất cả Client instances, worker jobs, tenants/environments, cron tasks và integrations đang dùng S1.
3. **AS registration** cho phép kích hoạt S2 trước cutover, hoặc có kế hoạch rollout khác được phê duyệt.
4. **Ứng dụng có cơ chế reload** secret hoặc rolling restart mà không làm mất session/tác vụ đang chạy.
5. **Đường quan sát** phân biệt token request bằng phiên bản credential hoặc cấu hình deployment, **không log secret thô**.
6. **Rollback policy** minh bạch: khi nào được quay lại S1, khi nào tuyệt đối cấm.
7. **Timebound overlap** và tự động hết hạn S1 để secret cũ không còn sống vô thời hạn.
8. **Giới hạn quyền cùng secret**: không chia sẻ cùng credential giữa dev/staging/prod hoặc nhiều Client không cần thiết.

### 4.3. Sơ đồ hai secret trong cửa sổ chuyển tiếp

~~~mermaid
sequenceDiagram
    autonumber
    participant Ops as Nhóm vận hành
    participant SM as Secret Manager
    participant AS as Authorization Server
    participant Old as Client instance cũ
    participant New as Client instance mới
    Ops->>AS: Tạo và kích hoạt S2, tạm giữ S1
    AS-->>Ops: Hai secret được chấp nhận theo policy
    Ops->>SM: Phân phối S2 vào secret version mới
    SM-->>New: Instance mới tải S2
    Old->>AS: Xin token bằng S1
    AS-->>Old: Token response thành công
    New->>AS: Xin token bằng S2
    AS-->>New: Token response thành công
    Ops->>Ops: Kiểm tra toàn bộ instance đã dùng S2
    Ops->>AS: Vô hiệu hóa S1
    New->>AS: Xin token bằng S2
    AS-->>New: Thành công
    Old->>AS: Một instance sót vẫn dùng S1
    AS-->>Old: invalid_client
~~~

**Sơ đồ có chủ đích thể hiện lỗi ở instance sót lại**. Ngay cả trong planned rotation, không thể coi công việc hoàn thành chỉ vì một instance đã xin được token bằng secret mới.

## 5. Runbook planned rotation theo từng giai đoạn

### Giai đoạn 0 — Inventory và chuẩn bị thay đổi

Trước khi tạo S2, cần lập danh sách:

- **client_id/issuer/AS environment** chính xác của Client sẽ xoay.
- **Token endpoints, grant types** và phương thức Client authentication đang dùng.
- **Các runtime** dùng secret: API instances, workers, scheduled jobs, BFF, deployment pipelines và external integrations.
- **Owner** có quyền thay credential ở AS, secret manager và deployment.
- **Scope/audience** Client được cấp để kiểm thử post-rotation, không vô tình mở rộng quyền.
- **Refresh token state** và các session/grant đang hoạt động nếu Client dùng refresh grant.
- **SLO/rollback plan** và mức độ ảnh hưởng nếu xảy ra invalid_client.

Nếu S1 đang được dùng bởi nhiều ứng dụng không quản lý được, đó là **nợ kiến trúc**: nên tách client registration hoặc quyền truy cập theo hệ thống để giảm phạm vi blast radius, thay vì duy trì một shared secret vĩnh viễn.

### Giai đoạn 1 — Tạo S2 với entropy và nguồn tin cậy

Tạo **secret mới độc lập bằng CSPRNG** hoặc để AS sinh qua cơ chế quản trị an toàn. Ví dụ yêu cầu chung:

~~~text
S1 = OLD_SECRET_VERSION_1 (giá trị đã được bảo vệ)
S2 = NEW_RANDOM_SECRET_VERSION_2 (tạo độc lập)

Không tạo S2 bằng:
    S1 + "-2026"
    SHA256(S1)
    timestamp()
    Math.random()
~~~

Các phép biến đổi dự đoán được từ S1 không phải chiến lược rotation tốt. Nếu S1 bị lộ, S2 cần là **bí mật độc lập**. Tùy AS, độ dài, tập ký tự hoặc cách sinh secret có thể được hệ thống giới hạn; dùng mức entropy mạnh phù hợp chuẩn bảo mật và implementation.

### Giai đoạn 2 — Kích hoạt S2 tại AS

Nếu AS hỗ trợ multiple active secrets:

1. Tạo S2 trong bản ghi của **đúng client_id**.
2. Giữ S1 trong giai đoạn overlap **có thời hạn** nếu không có bằng chứng compromise.
3. Kiểm tra AS nhận S2 mà không thay đổi scope, audience, redirect URI hay grant policy.
4. Đảm bảo secret/credential của **staging không được chấp nhận ở production**.
5. Ghi audit event: người thực hiện, thời điểm, ticket/change ID, phiên bản secret; **không ghi giá trị secret**.

**Không được giả định AS có một API rotation chuẩn chung**. [RFC 7592](https://www.rfc-editor.org/rfc/rfc7592) mô tả cơ chế quản lý đăng ký Client động khi được hỗ trợ, nhưng không bảo đảm AS nào cũng có dual-secret overlap hoặc cùng một endpoint thao tác. Hãy tuân thủ giao diện/quy trình được nhà cung cấp hỗ trợ.

### Giai đoạn 3 — Phân phối secret mới an toàn

Một mô hình secret manager:

~~~yaml
# Pseudoconfiguration minh họa, không phải file triển khai thật
oauthClient:
  clientId: billing-worker
  tokenEndpoint: https://auth.example.test/oauth2/token
  authMethod: client_secret_basic
  secretRef:
    path: secret/prod/oauth/billing-worker
    version: "S2"
~~~

Ứng dụng tải giá trị **S2 từ kho bí mật tại runtime**. Trong source/config chỉ nên chứa **reference và version không nhạy cảm**.

Hạn chế:

- Không đưa S2 vào Git, container image, frontend bundle, file cấu hình được công khai.
- Không truyền S2 qua chat/email/ticket nội dung rõ.
- Không in S2 để “debug” và không lưu credential trong CLI shell history.
- Không dùng chung một secret cho nhiều môi trường.
- Giới hạn quyền đọc S2 cho **đúng runtime/service identity**, audit việc truy cập.
- Tránh dùng environment variable như một lý do để bỏ qua rủi ro crash dump, debug endpoint hoặc process inspection; đánh giá theo threat model.

### Giai đoạn 4 — Rolling deploy và canary

Trước tiên cập nhật một nhóm nhỏ instance Client, kiểm tra:

- Load S2 thành công từ secret manager;
- Token endpoint chấp nhận S2, grant vẫn hợp lệ;
- Token response đúng loại, scope và resource dự kiến;
- Opaque token mới gọi RS thành công sau introspection;
- Không tăng lỗi invalid_client/invalid_grant ngoài dự kiến;
- Các instance chưa chuyển vẫn có thể hoạt động bằng S1 **trong overlap được phê duyệt**.

Nếu ổn, rollout tiếp các instance còn lại. Một hệ thống có cron job chạy hàng tuần dễ bị bỏ quên: job đó có thể chỉ phát hiện S1 bị ngắt khi đến ngày chạy tiếp theo. Inventory và mô phỏng/test các công việc hiếm chạy là yêu cầu quan trọng.

### Giai đoạn 5 — Định lượng quá trình cutover

Không coi “đã cập nhật 90% deployment” là đủ. Cần kiểm tra:

- Tất cả pod/VM/worker/cron đã được triển khai version S2;
- Job đang chạy lâu đã reload secret hoặc được drain/restart theo chính sách;
- Mọi vùng/tenant/environment cần thiết đã chuyển;
- Token requests thành công qua S2 trên các grant thực tế;
- Không còn request dùng S1 trong một cửa sổ quan sát hợp lý;
- Secret manager không còn alias cũ trỏ tới S1 ở những workload chưa được đổi;
- Chủ sở hữu xác nhận điều kiện cutover/rollback đã rõ.

Nếu AS cung cấp chỉ số **version credential được dùng**, cần ghi nhận theo version ID hoặc hash nội bộ an toàn mà không log raw credential. Nếu AS không cho biết secret version, suy luận từ deployment/telemetry phải được đánh giá thận trọng, không khẳng định chính xác một điều chưa đo được.

### Giai đoạn 6 — Vô hiệu S1 và đóng cửa sổ overlap

Khi đạt điều kiện cutover, AS **revoke/disable S1** và giữ S2 hoạt động. Tiếp theo:

1. Kiểm tra S1 **không còn được AS chấp nhận** bằng bài kiểm thử riêng trong môi trường kiểm soát, tuyệt đối không log secret.
2. Kiểm tra S2 vẫn xin token thành công.
3. Quan sát invalid_client trong toàn bộ Client và các lịch chạy còn lại.
4. Thu hồi quyền đọc S1 khỏi secret manager, dọn stale config, phiên bản cũ và backup theo retention policy.
5. Ghi kết quả change/audit và thời điểm ngừng S1.

**Vô hiệu S1 không tự thu hồi token đã được cấp bằng S1**. Nếu mục tiêu chỉ là planned rotation, token hợp lệ trước đó có thể tiếp tục phục vụ API cho tới khi AS cho là inactive.

### Giai đoạn 7 — Hậu kiểm và chuẩn bị lần rotation kế tiếp

Ghi nhận version hiện tại, expiry/chính sách secret, owner, runbook, sự cố phát sinh, các integration bị bỏ sót và kế hoạch diễn tập. Hạn chế giữ tài liệu có giá trị secret; ghi định danh phiên bản và audit reference là đủ.

## 6. Khi AS không hỗ trợ hai secret cùng hoạt động

Không phải mọi AS cho phép S1 và S2 hoạt động song song. Nếu thay credential theo kiểu **single active secret**, quá trình cần điều phối chặt hơn:

~~~text
Trước cutover:
   AS chấp nhận S1.
   Client instances dùng S1.

Tại cutover:
   AS chuyển sang S2.
   Client instances phải dùng S2.

Instance chưa được đổi:
   Gọi token endpoint bằng S1 -> invalid_client.
~~~

Các lựa chọn thiết kế:

| Phương án | Khi phù hợp | Đánh đổi |
|---|---|---|
| **Maintenance window/cutover phối hợp** | Một Client ít instance, có thể tạm gián đoạn cấp token. | Có khoảng lỗi invalid_client nếu không đồng bộ tuyệt đối. |
| **Thay đổi cấu hình runtime đồng bộ với AS** | Nền tảng có cơ chế atomic cutover đủ tin cậy. | Khó làm tuyệt đối trên nhiều node/vùng; cần kiểm thử. |
| **Client registration thứ hai** | AS cho phép thêm client_id mới có cùng quyền được phê duyệt. | Không tương đương xoay secret của một client_id; access/refresh token và grant có thể gắn Client cũ. |
| **Chuyển phương thức Client authentication** | Có khả năng dùng private_key_jwt/mTLS để giải quyết nhu cầu dài hạn. | Cần hỗ trợ của AS, quản trị khóa/chứng chỉ và migration riêng. |

**Không nên giả định refresh token cấp cho client_id cũ có thể dùng bởi client_id mới.** Theo OAuth, refresh token thường ràng buộc với Client được cấp; chuyển Client ID có thể đòi ủy quyền lại hoặc một kế hoạch migration do AS hỗ trợ.

Nếu không đạt zero downtime, hãy thông báo cửa sổ ảnh hưởng và chọn lịch thích hợp; **không giữ S1 mãi mãi chỉ để che giấu thiếu khả năng rollout**.

## 7. Emergency rotation: nghi lộ client secret

**Emergency rotation** có mục tiêu khác planned rotation: phải **ngăn credential bị nghi đã lộ tiếp tục được sử dụng** nhanh nhất có thể, dù cần chấp nhận ảnh hưởng tới availability.

Ví dụ: S1 của billing-worker xuất hiện trong log truy cập rộng hoặc một kho mã nguồn bị công khai. Không thể biết chắc attacker đã sao chép S1 hay chưa, vì vậy cần xử lý như một credential đã bị lộ theo mức độ rủi ro của tổ chức.

### 7.1. Trình tự ứng phó sự cố

1. **Xác nhận phạm vi:** client_id, issuer, môi trường production/staging, các dịch vụ cùng dùng S1, quyền scope, audience, grant types và khoảng thời gian có thể lộ.
2. **Ngăn sử dụng tiếp secret cũ:** vô hiệu S1 tại AS càng sớm càng khả thi; cân nhắc tạm khóa Client nếu chưa có S2 sẵn sàng và rủi ro cao.
3. **Tạo S2 độc lập:** dùng CSPRNG/AS-managed secret generation; không tạo S2 từ S1.
4. **Phân phối S2 qua kênh bảo vệ:** chỉ runtime được phép, audit truy cập; thay thế những bản sao cấu hình đã bị lộ.
5. **Đánh giá các access token đã cấp:** có thể có token attacker xin bằng S1 trước thời điểm vô hiệu.
6. **Đánh giá refresh token/grant:** tùy mức sự cố, thu hồi grant/refresh token có nguy cơ hoặc áp dụng biện pháp AS hỗ trợ.
7. **Kiểm tra RS/AS cache:** nếu token đã bị thu hồi, Resource Server có thể còn kết quả introspection cache active trong TTL; cần tính cửa sổ rủi ro và dùng invalidation nếu được triển khai.
8. **Thu thập bằng chứng an toàn:** log metadata token issuance, client_id, IP/actor risk, scope, audience, thời điểm, request correlation ID; không sao chép secret vào báo cáo.
9. **Khôi phục và hậu kiểm:** xác minh S1 thất bại, S2 thành công, phạm vi lạm dụng được xử lý; chặn nguồn lộ ban đầu.

Không được tuyên bố **“đã xong vì xoay secret”** trước khi đánh giá những token có thể đã được phát hành cho attacker.

### 7.2. Khi nào không được giữ overlap?

Nếu **S1 đã hoặc nghi đã bị lộ**, giai đoạn AS chấp nhận song song S1 và S2 sẽ kéo dài thời gian attacker có thể dùng S1. Do đó:

- Ưu tiên **vô hiệu S1 ngay** theo mức độ sự cố.
- Nếu chưa thể đưa Client sang S2, **chấp nhận lỗi cấp token có kiểm soát** hoặc ngắt dịch vụ rủi ro thay vì duy trì credential bị lộ.
- Không thiết lập fallback tự động từ S2 về S1.
- Không lưu S1 để rollback theo cùng cơ chế với planned rotation.
- Có thể cần **khóa hẳn client registration**, giới hạn grant/scope hoặc cắt tuyến token endpoint theo chính sách bảo mật.

Quyết định giảm tải và khả năng sẵn sàng phải được ghi nhận bởi người chịu trách nhiệm bảo mật, không để một nhánh lỗi ứng dụng tự kích hoạt lại S1.

### 7.3. Trường hợp secret bị lộ trong repository

Xóa dòng secret khỏi commit hiện tại **không đủ** vì secret có thể còn trong lịch sử Git, artifacts, fork hoặc cache CI. Hành động có tính quyết định là **revoke secret tại AS**, sau đó thay và rà soát những nơi có bản sao.

Nếu tiến hành làm sạch lịch sử repository, vẫn phải coi S1 đã bị lộ và đã cần thu hồi; rewrite history không thể bảo đảm người từng tải repository sẽ quên secret.

## 8. Secret rotation ảnh hưởng thế nào tới opaque access token?

Đây là điểm quan trọng nhất trong phạm vi module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: client secret thuộc **quá trình xác thực Client để xin token**, còn opaque access token có **vòng đời cấp/phân quyền/xác minh riêng**.

### 8.1. Luồng OAuth và introspection

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Confidential Client
    participant AS as Authorization Server
    participant TS as AS Token Store
    participant RS as Resource Server
    C->>AS: POST /token + client authentication bằng S1
    AS->>AS: Kiểm tra S1, grant và scope/audience
    AS->>TS: Persist Token A, trạng thái active
    AS-->>C: Opaque Access Token A
    C->>RS: Bearer Token A
    RS->>AS: Introspection Token A, RS authentication riêng
    AS->>TS: Tra cứu Token A
    AS-->>RS: active=true, aud/scope/exp theo quyền RS
    RS-->>C: Kết quả API theo policy
    Note over C,AS: AS xoay S1 thành S2
    C->>AS: POST /token + client authentication bằng S2
    AS->>TS: Persist Token B
    AS-->>C: Opaque Access Token B
    C->>RS: Bearer Token B
    RS->>AS: Introspection Token B
    AS-->>RS: active=true và metadata của Token B
~~~

Sau rotation, **Token A không mặc nhiên inactive**; **Token B không mặc nhiên có scope mới hoặc rộng hơn**. Cả hai cần được AS đánh giá theo trạng thái hiện hành và RS kiểm tra audience/scope.

### 8.2. So sánh các trạng thái

| Đối tượng | Trước xoay | Sau xoay planned | Sau emergency, tùy chính sách |
|---|---|---|---|
| S1 | Được chấp nhận. | Ngừng được chấp nhận sau overlap. | Phải bị vô hiệu càng sớm càng phù hợp rủi ro. |
| S2 | Chưa tồn tại hoặc chưa active. | Được chấp nhận. | Được dùng nếu được phân phối an toàn và không bị cùng nguồn lộ. |
| client_id | billing-worker | Vẫn billing-worker nếu cùng registration. | Có thể vẫn giữ, hoặc khóa/thay registration nếu cần cô lập. |
| Access Token A đã cấp | Có thể active. | Có thể vẫn active đến expiration hoặc revoke. | Có thể cần revoke do nghi attacker sở hữu. |
| Refresh Token R đã cấp | Có thể còn sử dụng được. | Tùy grant và client authentication, không tự rotate. | Có thể cần thu hồi grant/family hoặc reauthorization. |
| AS token store | Có bản ghi Token A. | Thêm Token B; trạng thái A theo policy. | Thay đổi revoked/grant state khi AS thực thi ứng phó. |
| RS introspection cache | Có thể cache active cho A. | Cache không tự mất vì secret S1 bị xóa. | Có thể cần invalidation/TTL ngắn để rút ngắn revocation lag. |

### 8.3. Không dùng client secret để xác minh token ở RS

Một Resource Server không nên viết logic kiểu:

~~~text
if request.headers["X-Client-Secret"] == configuredSecret:
    allowProtectedApiRequest()
~~~

Đây không phải cách xác minh opaque access token và còn tạo thêm nơi làm lộ secret. RS cần nhận access token qua kênh phù hợp, hỏi AS/introspection hoặc dùng nguồn xác minh đáng tin, rồi kiểm tra quyền.

Tương tự, thay S1 **không khiến mọi RS phải cập nhật shared secret để “giải mã token mới”**. Opaque token không bắt buộc có chữ ký hay định dạng mà RS giải mã bằng client secret.

### 8.4. Scope và audience không tăng theo rotation

Giả sử billing-worker trước đó có:

~~~json
{
  "active": true,
  "client_id": "billing-worker",
  "scope": "payments:read",
  "aud": ["payments-api"]
}
~~~

Sau khi S2 được dùng tại token endpoint, AS vẫn cần đánh giá grant/policy. Không có quy tắc nào rằng dùng secret “mới hơn” thì được cấp thêm **payments:refund** hoặc audience khác.

**Rotation của thông tin xác thực Client là thay credential; không phải thủ tục nâng quyền.** Nếu cần thay scope/audience, đó là một thay đổi ủy quyền riêng cần kiểm thử và phê duyệt.

### 8.5. Độ trễ thu hồi ở RS

Ví dụ:

~~~text
10:00:00 RS introspect Token A, cache active trong 30 giây.
10:00:05 AS xác nhận S1 bị lộ, vô hiệu S1.
10:00:06 AS thu hồi Token A.
10:00:10 RS còn cache Token A active theo TTL.
10:00:30 RS cache hết hạn, hỏi AS, nhận active=false.
~~~

Kể cả khi secret S1 bị vô hiệu ở 10:00:05 và AS đã thu hồi A ở 10:00:06, RS **có thể tiếp tục chấp nhận Token A trong một cửa sổ cache đã được phê duyệt**.

Hệ thống cần đo **AS propagation, cache AS, gateway, RS instances, thời gian invalidation và request in-flight**. Thay secret không giải quyết được tức thời tình trạng token vẫn được phép sử dụng từ cache cũ.

## 9. Còn refresh token khi xoay client secret?

Refresh token và client secret là hai credential khác nhau. Confidential Client thường phải **xác thực chính nó** khi dùng refresh token grant. Điều này tạo ra một điểm dễ nhầm:

~~~text
Client có Refresh Token R1 (cấp khi S1 còn dùng).
AS đã chuyển Client authentication sang S2.

POST /token:
    grant_type=refresh_token
    refresh_token=R1
    client_authentication=S2
~~~

Nếu AS vẫn giữ cùng client_id, refresh grant còn hiệu lực và AS chấp nhận S2, việc sử dụng R1 **có thể** tiếp tục hợp lệ theo chính sách. Không phải mọi hệ thống buộc Client phải xin refresh token mới chỉ vì client secret đổi.

### 9.1. Client secret rotation khác refresh token rotation

| Đặc tính | **Client secret rotation** | **Refresh token rotation** |
|---|---|---|
| Đối tượng thay | Credential xác thực confidential Client với AS. | Refresh token của grant/session. |
| Bên quản lý | AS/Client registration và secret manager của Client. | AS/token endpoint và token storage của Client. |
| Điều kiện kích hoạt | Planned hoặc emergency security rotation. | Khi refresh token được sử dụng, nếu AS hỗ trợ rotation. |
| Bảo vệ khỏi | Lạm dụng secret cũ để giả danh Client xin token. | Refresh token replay/reuse theo cơ chế phát hiện của AS. |
| Có làm access token cũ inactive? | Không tự động. | Không tự động, trừ policy AS. |
| Lỗi khi dùng credential cũ | Thường invalid_client. | Thường invalid_grant, có thể thu hồi token family khi reuse. |

**Không được nhầm** sự kiện billing-worker đổi S1 → S2 với việc người dùng refresh token RT1 → RT2.

### 9.2. Sự cố rotation đồng thời ở hai tầng

Nếu tổ chức đồng thời:

- Đổi client secret S1 → S2;
- Xoay refresh token RT1 → RT2;
- Triển khai BFF nhiều instance;

thì có nguy cơ instance A dùng S2 với RT2, instance B dùng S1 với RT1, instance C đã cập nhật S2 nhưng giữ RT1 quá hạn. Cần tách biệt **secret version** và **refresh-token family/generation**, điều phối cutover và lưu token bundle nhất quán.

**Không xử lý invalid_grant bằng cách rollback client secret vô điều kiện.** invalid_grant có thể là refresh token đã bị dùng lại hoặc grant bị thu hồi; rollback secret không phục hồi quyền và có thể mở lại S1 nguy hiểm.

## 10. Credential introspection của Resource Server có cần xoay không?

Có, **nếu RS sử dụng credential để xác thực với AS** tại introspection endpoint. Tuy nhiên, đây là một tài khoản/Client registration **khác hoặc có vai trò khác** so với billing-worker ở ví dụ.

Giả sử:

~~~text
billing-worker:
    client_id = billing-worker
    secret    = S1 / S2
    purpose   = xin access token cho payments-api

payments-api:
    introspection_client_id = payments-rs
    introspection_secret    = R1 / R2
    purpose                 = truy vấn trạng thái opaque token
~~~

Xoay S1/S2 không đòi payments-api đổi R1/R2. Ngược lại, nếu **introspection credential R1 bị thu hồi mà RS chưa dùng R2**, RS có thể không introspect được bất cứ token nào dù các Client đang dùng access token hợp lệ.

### 10.1. HTTP 401 ở hai hướng hoàn toàn khác nhau

| Nguồn trả lỗi | Bên gọi | Nguyên nhân | Điều được phép kết luận |
|---|---|---|---|
| **AS token endpoint** trả 401 invalid_client | billing-worker xin token mới | Secret S1 đã hết hiệu lực hoặc Client auth sai. | **Client authentication thất bại**; không tự kết luận token đã cấp inactive. |
| **AS introspection endpoint** trả 401 | payments-api introspect | Credential R1 của RS sai/hết hạn hoặc AS từ chối caller. | **RS không có kết quả token tin cậy**; không tự suy access token inactive. |
| **RS** trả 401 invalid_token cho billing-worker | Client gọi payments-api | Token không được RS chấp nhận sau validation. | Token sai/hết hạn/thu hồi/sai audience trong ngữ cảnh RS. |
| **RS** trả 403 insufficient_scope | Client gọi endpoint quyền cao | Token active nhưng không đủ scope. | Không phải lỗi client secret, cần chính sách quyền. |

**Khi introspection thất bại vì RS credential bị rotate sai**, RS cần **fail closed** khi không có cache còn hạn, thường trả lỗi phụ thuộc như 503 thay vì gán nhầm invalid_token cho người dùng.

### 10.2. Quy trình xoay introspection credential

- Tạo phiên bản R2 trong cấu hình AS dành cho đúng RS caller.
- Phân phối tới RS/gateway có quyền introspect, không đưa vào browser hoặc Client thông thường.
- Kiểm thử trực tiếp introspection cho một token active và một token inactive.
- Kiểm tra AS trả metadata đúng policy **của caller RS hiện tại**, không tiết lộ dữ liệu token của RS khác.
- Rolling deploy mọi RS instance/region; theo dõi 401/403 tại introspection và 503 ở API.
- Vô hiệu R1 sau cutover (hoặc ngay nếu nghi bị lộ).
- Kiểm thử token inactive vẫn bị chặn và audience/scope vẫn được kiểm tra đầy đủ.

**Không cho RS “tạm bỏ introspection” khi không đổi kịp secret**, vì thao tác đó biến lỗi xác thực hệ thống thành lỗ hổng cấp quyền.

## 11. Quản trị secret version và triển khai nhiều instance

### 11.1. Cấu hình tham khảo

Một mô hình có thể lưu **reference** tới secret trong deployment config:

~~~yaml
oauth:
  issuer: https://auth.example.test
  client_id: billing-worker
  token_endpoint: https://auth.example.test/oauth2/token
  token_endpoint_auth_method: client_secret_basic
  client_secret:
    provider: secret-manager
    path: prod/oauth/billing-worker/client-secret
    version: "2"
  resource: https://api.example.test/payments
  scopes:
    - payments:read
~~~

Đây chỉ là **cấu hình minh họa**. Không đặt trường client_secret thành giá trị secret rõ ngay trong YAML source, không để secret lẫn giữa staging và production.

### 11.2. Version và readiness

Một service có thể báo trạng thái an toàn **không tiết lộ secret**:

~~~json
{
  "service": "billing-worker",
  "deploymentVersion": "2026.12.05-rc3",
  "oauthCredentialVersion": "S2",
  "tokenEndpointProbe": "pass",
  "issuer": "auth-prod",
  "resource": "payments-api"
}
~~~

Đây là ví dụ dữ liệu quan sát, không nên công khai endpoint quản trị hoặc tiết lộ nội bộ ra Internet. **Version ID** không phải secret, nhưng vẫn nên chỉ hiển thị trong monitoring được phân quyền.

Một probe hữu ích là request xin token thật trong phạm vi nhỏ được AS cho phép và kiểm tra token response **không đưa access token vào log**. Nếu không thể probe từng instance, cần telemetry có độ tin cậy và chính sách kiểm tra các job ít chạy.

### 11.3. Kế hoạch rollback cho planned rotation

Nếu rollout S2 gây lỗi nhưng chưa có bằng chứng compromise S1:

1. **Không hủy S1 ngay khi bắt đầu canary.**
2. Tạm dừng rollout, phân loại lỗi (config, credential, token endpoint, scope, network).
3. Nếu policy cho phép, quay instance lỗi về S1 trong overlap ngắn, giữ hệ thống phục vụ.
4. Sửa cấu hình và xác minh S2, rồi tiếp tục cutover.
5. Cập nhật mốc ngừng S1, vẫn có **hạn cuối bắt buộc** để tránh kéo dài mãi.

Nếu S1 **nghi bị lộ**, rollback về S1 **không còn được phép** như biện pháp khôi phục. Phải dùng S2 hoặc giảm dịch vụ an toàn.

### 11.4. Không dùng fallback tự động thiếu kiểm soát

Mã kiểu:

~~~text
try secret S2
if invalid_client:
    retry with S1 forever
~~~

có thể biến secret cũ thành một **backdoor bền vững**, che giấu rollout sai và làm giảm ý nghĩa của rotation.

Nếu thật sự cần fallback trong **planned overlap**, phải giới hạn thời gian, số lần, ngữ cảnh, logs theo version và có cờ vô hiệu vĩnh viễn sau cutover; **không cho phép fallback trong sự cố lộ secret**.

## 12. Ví dụ mã giả token manager khi rotation

Mẫu dưới đây dành cho **confidential backend**. Secret được tải từ kho bí mật an toàn; không bao giờ chuyển nó ra Client/browser.

~~~text
getAccessToken(context):
    cached = tokenCache.get(context)
    if cached exists and cached.hasSafeRemainingLifetime():
        return cached.accessToken

    // Cache miss hoặc token gần hết hạn.
    // Shared lock/single-flight có thể cần trên mỗi client+resource+scope.
    version = approvedCredentialVersionFromDeployment()
    secret = secretManager.getSecret(
        path = configuredClientSecretPath,
        version = version
    )

    response = tokenEndpoint.request(
        grant = permittedGrantForContext(context),
        client_id = configuredClientId,
        client_secret = secret,
        authentication_method = "client_secret_basic",
        resource = context.resource,
        scopes = context.allowedRequestedScopes,
        TLS = verified,
        timeout = finite
    )

    if response.error == "invalid_client":
        emitAlert("oauth_client_auth_failure", version)
        // Không tự fallback sang secret cũ sau cutover/compromise.
        failWithConfigurationOrCredentialError()

    if response.error == "invalid_grant":
        handleGrantOrRefreshTokenFailureSeparately()

    if response.isTemporaryError():
        retryWithBoundedBackoffOnlyWhenSafe()

    validateTokenResponse(response)
    // Không log access_token/refresh_token.
    tokenCache.store(context, response, boundedLifetimePolicy)
    return response.access_token
~~~

**Đây là mã giả**, chưa xử lý đầy đủ các tình huống cạnh tranh refresh token, request retry có kết quả không rõ, chứng chỉ/mTLS, thay đổi session hay bảo mật AS metadata. Trong production phải dùng thư viện OAuth phù hợp và chính sách cụ thể của AS.

**Không coi việc AS trả token là kết luận API cho phép request.** RS vẫn introspect opaque token và thực thi audience/scope/quyền nghiệp vụ.

## 13. Quan sát vận hành và ngưỡng cảnh báo

Một rotation có thể đã “thành công” ở màn hình AS nhưng thất bại ở một workload không hoạt động liên tục. Cần đo ở nhiều lớp.

| Chỉ số | Nguồn | Mục đích |
|---|---|---|
| **Token endpoint invalid_client rate** | AS, Client token manager | Phát hiện instance đang dùng secret cũ/sai. |
| **Token issuance success rate** | AS/client per version | Kiểm chứng S2 hoạt động qua các grant. |
| **Secret version rollout coverage** | Deployment/secret manager | Biết còn runtime nào chưa dùng S2. |
| **Last use of S1 (nếu AS hỗ trợ)** | AS audit theo credential version | Quyết định thời điểm vô hiệu S1. |
| **Refresh token invalid_grant rate** | AS/Client | Phát hiện lỗi grant/rotation riêng, tránh nhầm lỗi secret. |
| **Introspection 401/403** | AS/RS | Phát hiện credential RS bị xoay sai. |
| **API 401/403/503** | RS | Phân biệt token invalid, scope thiếu và phụ thuộc không khả dụng. |
| **AS latency và 429/5xx** | AS/infra | Tránh đổ lỗi AS overload cho secret. |
| **Token revocation visibility lag** | AS/RS test | Đo thời gian RS nhận biết token đã thu hồi sau sự cố. |
| **Unexpected issuance after cutoff** | AS audit | Kiểm chứng không còn cấp token với credential bị vô hiệu. |

### 13.1. Dữ liệu audit cần và không cần

Nên ghi:

- client_id, issuer/environment, credential **version ID**, loại grant và timestamp;
- request correlation ID, kết quả success/invalid_client/5xx;
- deployment ID, runtime/region, thời điểm cutover và vô hiệu S1;
- scope/audience category khi được phép và cần điều tra lạm dụng;
- người phê duyệt, ticket/incident ID, phạm vi thu hồi sau compromise.

**Không ghi giá trị S1/S2, raw access token, refresh token, Authorization header hoặc token endpoint request body có secret**. Hạn chế quyền truy cập audit và thời gian lưu theo chính sách dữ liệu.

### 13.2. Phân biệt ba nhóm nguyên nhân lỗi

1. **Client secret sai:** AS trả invalid_client tại token endpoint; xem secret version, Client auth method, issuer/client_id và thời gian đổi.
2. **Refresh/grant sai:** AS trả invalid_grant, trong đó có thể là refresh token đã dùng lại/hết hạn hoặc grant không hợp lệ.
3. **Opaque token validation thất bại:** RS có thể nhận active:false hoặc gặp lỗi introspection; kiểm tra revocation, expiration, audience, scope, RS caller credential và cache.

Mỗi nhóm đòi hành động khác nhau. **Đổi lại client secret không chữa được một request RS thiếu scope**, cũng không chữa được token hết hạn do AS đã đặt expiry.

## 14. Case study: xoay client secret cho billing-worker không gián đoạn

### Bối cảnh

Một công ty có hệ thống thanh toán:

- **AS:** auth.example.test.
- **Confidential Client:** billing-worker, có 12 instance chạy ở hai vùng.
- **RS:** payments-api, bảo vệ API xem thanh toán.
- **Grant:** client credentials.
- **Scope được cấp:** payments:read.
- **Audience:** payments-api.
- **Access token:** opaque Bearer token sống 10 phút.
- **RS introspection cache:** TTL tối đa 15 giây và không vượt exp.
- **Secret manager:** lưu version S1/S2, chỉ cấp quyền đọc cho service identity của billing-worker.
- **AS:** hỗ trợ hai secret hoạt động cùng lúc trong một khoảng có cấu hình.

**Yêu cầu:** planned rotation không gây tăng lỗi cấp token đáng kể; sau cutover, AS không được chấp nhận S1. Đây là các **giả định của bài tập**, không phải cấu hình chuẩn OAuth.

### Lịch rotation giả định

| Thời điểm | Bước | Kiểm chứng |
|---|---|---|
| **09:00** | Kiểm tra tất cả 12 instances, cron jobs, môi trường và quyền. | Inventory đầy đủ; AS và secret manager sẵn sàng. |
| **09:05** | AS tạo và kích hoạt S2 trong khi S1 còn được chấp nhận. | Probe token endpoint bằng S2 thành công, không lộ secret. |
| **09:10** | Secret manager phát hành version S2, canary 1 instance. | Token mới có audience/scope dự kiến; RS introspect thành công. |
| **09:15** | Rollout 11 instance còn lại theo rolling deployment. | Không tăng invalid_client; từng instance báo version S2. |
| **09:30** | Kiểm tra long-running jobs, các vùng và số lần gọi S1. | Không còn workload dự kiến dùng S1. |
| **09:40** | AS vô hiệu S1. | Controlled negative probe S1 thất bại, S2 thành công. |
| **09:45** | Hậu kiểm, dọn reference S1 và cập nhật audit. | Token issuance bình thường; không còn S1 trong runtime. |

**Có thể vẫn có access token do S1 xin ở 09:39 và còn hạn đến 09:49** nếu AS chưa thu hồi nó. Việc ngừng chấp nhận S1 ở 09:40 chỉ ngăn tạo **access token mới bằng S1**, không mặc định làm token hiện hữu inactive.

### Kiểm thử end-to-end sau cutover

1. billing-worker dùng S2 xin opaque access token bằng client credentials.
2. AS trả token với lifetime và scope đúng policy.
3. billing-worker gọi payments-api với Bearer token.
4. payments-api introspect token bằng **credential riêng của RS**, nhận active:true và audience/scope được phép.
5. payments-api tiếp tục kiểm tra tenant, quyền dữ liệu và hành động; trả 200 nếu đủ.
6. Kiểm thử S1 tại token endpoint trong môi trường kiểm soát: nhận invalid_client.
7. Token đã bị thu hồi hoặc hết hạn vẫn bị từ chối ở RS; rotation không làm giảm kiểm tra bảo mật.

### Nếu phát hiện S1 vẫn được dùng sau 09:40?

Không bật lại S1 ngay. Tìm workload sót bằng deployment version, AS audit và thời điểm token request; sửa secret reference/restart đúng instance. Nếu đây là planned rotation và chưa có dấu hiệu compromise, quyết định rollback hoặc kéo dài overlap (nếu có thể) phải qua change control. Nếu đang emergency rotation, **không bật S1 lại**.

## 15. Case study: secret bị lộ trong log và phạm vi thu hồi

Một tình huống khác: S1 của billing-worker bị ghi vào log debug truy cập rộng. Một bên không được phép có thể đã sử dụng S1 xin token `payments:read`.

### Trình tự quyết định

~~~mermaid
flowchart TD
    A["Phát hiện secret S1 nghi bị lộ"] --> B["Khoanh vùng client_id, issuer, môi trường, scope"]
    B --> C["Ngừng chấp nhận S1 tại AS"]
    C --> D["Tạo/phân phối secret S2 độc lập"]
    D --> E["Khôi phục Client xin token bằng S2"]
    E --> F{"Có nguy cơ attacker đã xin access/refresh token?"}
    F -->|"Có / không loại trừ"| G["Đánh giá revoke token/grant/phiên và sự kiện bất thường"]
    F -->|"Không đủ bằng chứng bị dùng"| H["Đánh giá phạm vi theo incident policy"]
    G --> I["Kiểm tra AS state + RS cache/revocation lag"]
    H --> I
    I --> J["Xác minh S1 thất bại, S2 thành công, API policy còn nguyên"]
    J --> K["Làm sạch nguồn lộ, audit và hậu kiểm"]
~~~

**Điểm đánh đổi:** Nếu không có cách phân biệt access token attacker đã xin với token hợp lệ, AS có thể cần thu hồi **rộng hơn** (ví dụ các grant/token liên quan đến Client trong cửa sổ lộ). Điều này làm ảnh hưởng workload đang hoạt động, nhưng bỏ qua token đã cấp có thể để lại quyền truy cập cho attacker.

### Những gì phải đo sau sự cố

- Khoảng thời gian secret có thể bị lộ;
- Các token requests bất thường của client_id bị ảnh hưởng;
- Scope và audience tối đa có thể bị lạm dụng;
- Access token đã cấp trong thời gian rủi ro và thời hạn tối đa của chúng;
- Refresh token/grant nào còn khả năng bị sử dụng;
- Thời gian từ khi vô hiệu S1 tới khi không còn token bị thu hồi được RS chấp nhận;
- Token/credential có xuất hiện trong log khác, backup hoặc hệ thống phân tích không;
- AS/RS có ghi nhầm secret khi chạy negative probe hay không.

**Không công bố bản báo cáo chứa raw token hoặc secret**. Thay bằng định danh nội bộ, phiên bản và metadata giảm nhạy cảm.

## 16. Checklist vận hành client secret rotation

Một checklist thực tế có thể dùng trước, trong và sau thay đổi:

### Trước rotation

- [ ] Xác định chính xác client_id, issuer, môi trường và các grant/endpoint sử dụng.
- [ ] Xác nhận Client **thật sự confidential**, không phải SPA/mobile nhúng secret.
- [ ] Xác nhận AS hỗ trợ hoặc không hỗ trợ **dual-secret overlap**.
- [ ] Ghi rõ planned hay emergency rotation; đánh giá có thể rollback S1 hay không.
- [ ] Lập inventory tất cả instances, jobs, vùng, integrations và owner.
- [ ] Kiểm tra secret manager, phân quyền đọc, audit và cách reload secret.
- [ ] Chuẩn bị S2 từ nguồn CSPRNG/AS tin cậy, độc lập với S1.
- [ ] Chuẩn bị chỉ số token endpoint invalid_client, success rate và credential version.
- [ ] Chuẩn bị kiểm thử opaque token tại RS với audience/scope thực tế.
- [ ] Lập kế hoạch xử lý refresh token/grant và token đã cấp nếu phát hiện compromise.

### Trong rotation

- [ ] Kích hoạt S2 ở đúng AS và client registration.
- [ ] Phân phối S2 không qua source/repo/ticket chứa secret rõ.
- [ ] Canary trước khi rollout toàn bộ.
- [ ] Kiểm thử token endpoint với phương thức client authentication thực.
- [ ] Phân biệt lỗi invalid_client với invalid_grant, 5xx và lỗi mạng.
- [ ] Xác minh token mới được RS introspect và kiểm tra quyền đầy đủ.
- [ ] Rollout tất cả instances, cron, tenants và vùng.
- [ ] Không tự động fallback mãi sang S1.
- [ ] Với emergency, ngừng S1 sớm theo policy dù có thể phải giảm dịch vụ.

### Sau rotation

- [ ] AS đã vô hiệu S1; negative probe cho kết quả từ chối.
- [ ] S2 tiếp tục thành công ở mọi workload.
- [ ] Không còn cấu hình hoặc secret alias trỏ S1 trong runtime đang hoạt động.
- [ ] Refresh token/grant và access token có nguy cơ đã được đánh giá/thu hồi nếu cần.
- [ ] RS introspection credential không bị đổi nhầm hoặc hỏng vì rotation.
- [ ] Độ trễ nhận biết thu hồi ở RS nằm trong SLO đã phê duyệt.
- [ ] Log, metrics, traces không chứa secret hoặc raw token.
- [ ] Audit có người thực hiện, thời điểm, version, phạm vi và hậu kiểm.
- [ ] Dọn phiên bản S1 cũ/backup theo retention và chính sách xử lý bí mật.

## 17. Ma trận kiểm thử client secret rotation

| Kịch bản | Kỳ vọng |
|---|---|
| **AS chấp nhận S1 trước rotation** | Token endpoint hoạt động theo quyền Client đã đăng ký. |
| **AS chấp nhận S2 trong planned overlap** | Instance mới xin token thành công. |
| **Instance cũ vẫn dùng S1 trong overlap** | Hoạt động cho đến thời điểm AS vô hiệu S1 theo policy. |
| **AS đã vô hiệu S1** | Request dùng S1 bị từ chối, thường invalid_client. |
| **S2 còn active sau cutover** | Request dùng S2 xin token thành công. |
| **Canary dùng sai Client ID dù secret đúng phiên bản khác** | AS từ chối; không dùng secret của registration khác. |
| **Secret manager thiếu quyền đọc S2** | Client báo lỗi cấu hình, không in secret và không tự bỏ xác thực. |
| **Một cron job lâu không chạy vẫn dùng S1** | Phát hiện bằng inventory/test, cập nhật trước cutover hoặc chấp nhận lỗi có kiểm soát. |
| **Secret chứa ký tự đặc biệt** | HTTP Basic/form encoding theo chuẩn; request không bị lỗi do parser. |
| **Token endpoint chậm hoặc 5xx** | Retry giới hạn/backoff phù hợp, không gán nhầm invalid_client. |
| **Token endpoint trả invalid_client** | Phân loại credential/registration/auth method; không đổi scope để “chữa”. |
| **Token endpoint trả invalid_grant khi refresh** | Điều tra RT/grant, không rollback secret vô điều kiện. |
| **Refresh token còn hợp lệ sau đổi S1→S2** | Có thể dùng với S2 theo chính sách AS/cùng client_id; không giả định tự revoke. |
| **AS chỉ hỗ trợ một secret** | Cutover có kế hoạch, không hứa dual-secret zero downtime. |
| **Dùng Client ID mới thay Client ID cũ** | Kiểm tra lại grant, refresh token binding, resource/scope; không coi là đơn thuần thay secret. |
| **Secret S1 nghi bị lộ** | Ngừng S1 sớm, không rollback về S1, đánh giá token đã cấp. |
| **Attacker xin opaque token bằng S1 trước khi S1 bị khóa** | Token đó có thể vẫn active nếu chưa revoke; AS/RS phải xử lý state riêng. |
| **S1 ngừng nhưng Token A đã cấp vẫn active** | RS xử lý theo introspection/policy; không suy inactive chỉ từ secret rotation. |
| **AS thu hồi Token A sau compromise** | Introspection mới trả active:false khi AS có trạng thái mới; đo cache lag RS. |
| **Token active, scope payments:read nhưng endpoint cần payments:refund** | RS từ chối 403 insufficient_scope. |
| **Token active đúng scope nhưng sai audience** | RS từ chối token cho API hiện tại. |
| **Token đúng audience/scope nhưng sai tenant/object** | RS từ chối theo nghiệp vụ. |
| **RS dùng credential introspection R1 bị vô hiệu** | Introspection có thể 401; RS fail closed nếu không có cache hợp lệ. |
| **RS có cache introspection còn hạn lúc AS lỗi** | Dùng cache theo chính sách và TTL, không mở rộng quyền. |
| **RS cache hết hạn, AS trả lỗi 401/5xx vì xác thực RS** | Không cấp quyền và không kết luận token inactive; có thể trả 503. |
| **Public SPA nhúng client secret** | Thiết kế bị xem là sai ranh giới bảo vệ secret; chuyển sang public client flow/BFF. |
| **Secret xuất hiện trong log/trace** | Cảnh báo, redact nguồn lộ và xử lý như credential có nguy cơ compromise. |
| **AS signing key đổi cùng ngày** | Không nhầm với client secret rotation; có quy trình JWT/JWKS riêng. |
| **Rollback planned nhưng S1 đã được đánh dấu compromised** | Không cho rollback về S1. |
| **Secret S2 chỉ được ghi ở một vùng** | Những vùng khác có thể invalid_client; kiểm tra rollout coverage. |

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Hiểu đúng |
|---|---|
| “Đổi client secret đồng nghĩa mọi opaque token cũ hết hạn.” | **Sai.** Token có trạng thái riêng; muốn vô hiệu phải revoke/đổi policy AS. |
| “Client secret là khóa ký opaque token.” | Opaque token thường là handle; Client secret dùng xác thực Client, không phải mặc nhiên để ký token. |
| “RS phải biết secret của mọi Client mới được xác minh token.” | RS nên xác minh qua AS/introspection hoặc nguồn tin cậy; không thu thập secret Client. |
| “Cùng client_id có thể luôn giữ hai secret.” | Chỉ khi AS hỗ trợ; không phải hành vi chuẩn bắt buộc. |
| “Dual-secret overlap càng dài càng an toàn.” | Overlap kéo dài thời gian S1 có thể bị dùng; phải giới hạn. |
| “Khi S1 bị lộ, cứ giữ overlap đến khi deploy xong.” | Trong emergency phải ưu tiên vô hiệu S1 và xử lý rủi ro. |
| “S2 có thể tạo từ SHA256(S1).” | Secret mới nên độc lập, ngẫu nhiên mạnh, không dự đoán từ S1. |
| “Chỉ cần đổi biến môi trường trên một pod.” | Phải cập nhật mọi instance, job, vùng, tenant và secret consumer. |
| “Token endpoint trả invalid_client nghĩa là access token hiện tại invalid.” | invalid_client là lỗi **Client authentication**, không phải introspection state. |
| “invalid_grant nghĩa là client secret sai.” | invalid_grant liên quan grant/refresh/code; lỗi Client auth thường là invalid_client. |
| “Client secret rotation và refresh token rotation là một.” | Hai loại credential, vòng đời và cơ chế phát hiện khác nhau. |
| “Đổi secret tự tăng scope hoặc đổi audience.” | Scope/audience phải được AS phê duyệt theo grant/policy, không do phiên bản secret. |
| “HTTP Basic Base64 làm secret được mã hóa.” | Base64 là encoding; TLS và bảo vệ logs mới là yêu cầu. |
| “Nếu AS chỉ có một secret thì zero downtime vẫn mặc định đạt.” | Có thể cần cutover/maintenance hoặc phương án kiến trúc khác. |
| “Client ID mới chắc dùng được refresh token cũ.” | Refresh token thường bị ràng buộc Client; cần hỗ trợ migration từ AS. |
| “RS introspection bị 401 thì token của người dùng bị thu hồi.” | Có thể RS credential bị rotate sai; trạng thái token chưa xác minh được. |
| “Khi AS introspection lỗi thì RS cứ cho qua.” | **Fail closed** khi không có bằng chứng còn hạn và tin cậy. |
| “Chỉ cần rotate S1 sau leak mà không xử lý token đã cấp.” | Attacker có thể đã xin Bearer token hợp lệ trước lúc vô hiệu S1. |

## 19. Câu hỏi tự kiểm tra

1. Client secret giải quyết vấn đề nào tại token endpoint? Khác gì với access token Bearer?
2. Vì sao client_id không được xem là secret?
3. Public client có thể giữ client secret tĩnh an toàn như confidential backend không? Vì sao?
4. Phân biệt planned rotation và emergency rotation: giai đoạn overlap/rollback thay đổi thế nào?
5. Nếu AS không hỗ trợ hai secret đồng thời, có những phương án cutover nào? Vì sao không nên hứa zero downtime vô điều kiện?
6. Trình bày các bước tạo S2, kích hoạt, phân phối, canary, rollout, kiểm chứng, vô hiệu S1 và audit.
7. Vì sao chỉ cập nhật phiên bản secret trên các pod mới mà bỏ qua cron job có thể gây sự cố sau vài ngày?
8. Token A được cấp bằng S1 còn 5 phút; AS vô hiệu S1. Token A có tự trở thành inactive không?
9. Khi S1 nghi đã bị lộ, tại sao phải đánh giá cả access token/refresh token đã cấp, không chỉ khóa S1?
10. Một RS cache introspection active 30 giây; AS revokes token 5 giây sau lần cache. Rủi ro còn bao nhiêu giây trong tình huống đơn giản?
11. Vì sao việc refresh token RT1 → RT2 không phải thao tác xoay client secret S1 → S2?
12. Phân biệt invalid_client và invalid_grant tại token endpoint.
13. Nếu AS trả HTTP 401 cho credential introspection của RS, RS có thể trả 401 invalid_token cho Client chỉ vì lỗi đó không?
14. Vì sao S2 không nên được tạo bằng cách nối năm hoặc hash không khóa của S1?
15. Vì sao không được tự fallback sang S1 vô hạn khi S2 trả invalid_client?
16. Với multi-instance backend, cần có những bằng chứng nào trước khi vô hiệu S1?
17. Trong trường hợp phải đăng ký client_id mới, những ràng buộc grant, refresh token, scope/audience nào cần xem lại?
18. Client secret nằm trong request body khác Authorization Basic header về rủi ro ghi log như thế nào?
19. Hãy thiết kế một case emergency rotation khi secret của workload có scope payments:refund bị lộ, mô tả cách giới hạn tổn thất.
20. Nêu cơ chế giám sát và kiểm thử xác nhận đã xoay đúng secret của OAuth Client nhưng **chưa làm hỏng xác thực introspection của Resource Server**.

**Ghi nhớ:** **Client secret rotation** là thay **credential xác thực confidential Client với Authorization Server**, không phải kéo dài/thu hồi opaque access token và cũng không phải refresh token rotation. Planned rotation có thể dùng overlap **ngắn, được AS hỗ trợ** để giảm gián đoạn; emergency rotation phải ưu tiên **khóa secret bị lộ** và điều tra access/refresh token đã cấp. Secret mới phải ngẫu nhiên mạnh, được giữ trong secret manager, triển khai qua mọi instance và được xác minh bằng token requests thực tế. **Resource Server tiếp tục kiểm tra opaque token qua introspection, scope, audience, expiry và quyền nghiệp vụ**; lỗi credential introspection của RS và cache thu hồi cần được xử lý độc lập theo nguyên tắc fail closed.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework, mục 2.3 Client Authentication](https://www.rfc-editor.org/rfc/rfc6749#section-2.3)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523)
- [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591)
- [RFC 7592 — OAuth 2.0 Dynamic Client Registration Management Protocol](https://www.rfc-editor.org/rfc/rfc7592)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)


