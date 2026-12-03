# Không truyền credential qua tầng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích nguyên tắc **minimized sharing** khi truyền danh tính và credential qua nhiều lớp của hệ thống.
2. Phân biệt **credential gốc**, **bằng chứng xác thực**, **ngữ cảnh danh tính đã xác minh**, **quyết định phân quyền** và **capability/credential được cấp giới hạn cho một đích**.
3. Xác định các ranh giới tin cậy giữa browser, API gateway, backend, worker, queue, database, storage, KMS và đối tác bên ngoài.
4. Thiết kế cách mỗi dịch vụ dùng **workload identity riêng**, tránh truyền trực tiếp password, session ID, refresh token, private key hoặc một bearer token có quyền rộng qua các tầng không cần thiết.
5. Lựa chọn giữa **BFF**, xác thực trực tiếp tại resource server, **token exchange/on-behalf-of**, delegation có phạm vi và service-to-service authorization; hiểu rõ khi nào việc chuyển token là có chủ đích và được phép.
6. Giảm nguy cơ **credential replay, token leakage, confused deputy, privilege escalation, cross-tenant access** và thất bại khi thu hồi quyền.
7. Viết security contract, kiểm thử âm, ADR và checklist chứng minh một thành phần bị chiếm không thể lấy hoặc sử dụng credential của toàn nền tảng.

## 1. Tại sao “không truyền credential qua tầng” là một nguyên tắc thiết kế?

Một hệ thống SaaS thường có nhiều tầng:

```text
Browser → CDN/API gateway → Order API → Billing API → Worker → Database
                                └──────────→ Partner API
```

Giả sử browser gửi một access token có quyền đọc hồ sơ người dùng. Để “tiện”, Order API đính kèm **nguyên token đó** vào mọi request nội bộ. Billing API chuyển tiếp token cho worker qua queue; worker lại ghi token vào log, gọi partner và dùng token như bằng chứng được phép duyệt thanh toán.

Dù request ban đầu hợp lệ, cách thiết kế này mở rộng phạm vi xuất hiện của credential:

- **Nhiều tiến trình** có thể đọc được token, kể cả tiến trình không cần nó.
- **Nhiều nơi lưu** như message broker, log, dead-letter queue và tracing có thể giữ token lâu hơn phiên gốc.
- Các dịch vụ có thể **nhầm đối tượng nhận** (*audience*) và coi token dành cho Order API là quyền của Billing hoặc Admin API.
- Một token bị đánh cắp ở một tầng yếu có thể bị **replay** tại tầng có quyền cao hơn.
- Khi logout hoặc thu hồi quyền, bản sao token có thể tiếp tục tồn tại trong cache/job.
- Việc chuyển tiếp token không thay thế **kiểm tra quyền trên tài nguyên cụ thể**, nên vẫn có thể xảy ra IDOR/BOLA hoặc truy cập chéo tenant.

**Minimized sharing** yêu cầu mỗi miền chỉ được nhận **thứ thật sự cần thiết** cho nhiệm vụ của mình, với quyền, thời gian sống và phạm vi tối thiểu. Credential càng được chia sẻ rộng, càng khó kiểm soát nơi lộ và phạm vi thiệt hại nếu một thành phần bị xâm nhập.

> **Bất biến thiết kế:** Không tự động chuyển tiếp credential ban đầu qua các tầng. Mỗi tầng chỉ nhận **danh tính/ngữ cảnh được kiểm chứng** hoặc **credential dành riêng cho đích và hành động đã được ủy quyền**, không nhận bí mật gốc nếu không có lý do bảo mật được xác định.

**Quan trọng:** Tên bài **không có nghĩa “tuyệt đối không truyền bất kỳ token nào qua mạng”**. Một access token phải được gửi tới **resource server được chỉ định** để xác thực API khi giao thức yêu cầu. Điều cần tránh là chuyển **nguyên credential gốc một cách vô thức** qua các thành phần khác audience, mục đích và miền tin cậy.

## 2. Credential là gì? Thứ gì có thể thay bằng ngữ cảnh?

| Loại | Ví dụ | Nguy cơ khi chuyển tiếp qua nhiều tầng | Cách giảm chia sẻ |
|---|---|---|---|
| **Password** | Mật khẩu người dùng | Bất kỳ tầng nào nhận được có thể đăng nhập trực tiếp hoặc lưu nhầm | Chỉ xử lý ở thành phần xác thực được thiết kế; không truyền vào API nghiệp vụ |
| **Session ID / session cookie** | Cookie phiên tại BFF | Bearer credential bị replay hoặc rò rỉ trong log/queue | Giữ ở browser ↔ session endpoint/BFF; dùng session nội bộ hoặc context đã xác minh |
| **Access token** | OAuth access token | Bị dùng sai audience, scope hoặc lưu ở nhiều nơi | Gửi đúng resource server; nếu downstream cần quyền, dùng token exchange/delegation thích hợp |
| **Refresh token** | Credential xin access token mới | Thời gian sống dài, giá trị cao hơn access token ngắn hạn | Giữ tại client/confidential component được ủy quyền; không đưa vào worker, queue hoặc các dịch vụ không cần |
| **API key / partner secret** | Khóa gọi đối tác thanh toán | Một service bị chiếm có thể gọi đối tác ngoài phạm vi | Giữ ở adapter/credential broker thuộc dịch vụ được phép; service khác gọi API nghiệp vụ |
| **Private signing key** | Key ký JWT, artifact, webhook | Lộ key làm giả credential/chữ ký trên phạm vi rộng | Giữ ở signer/KMS/HSM theo purpose; không copy qua controller/worker |
| **Database password** | DB role của Billing API | Mọi tầng nhận password có thể kết nối DB trực tiếp | Mỗi workload dùng identity/DB role riêng; không truyền raw password theo request |
| **Workload token** | Token service account, cloud STS credential | Dịch vụ khác sử dụng identity của workload gốc | Cấp identity riêng cho từng workload, không forward credential chung |
| **Verified principal** | User ID, tenant, assurance, actor context đã xác minh | Nếu chỉ là JSON/header thì có thể bị giả mạo | Chuyển qua ranh giới được bảo vệ, có nguồn xác minh và integrity phù hợp |
| **Scoped capability** | Token chỉ đọc report A trong 2 phút | Vẫn là bearer nếu không ràng buộc người giữ; có thể replay trong scope | Audience, action, resource, TTL, revocation, sender constraint khi phù hợp |

### 2.1. Credential khác claim

Một chuỗi như `user_id=alice` không phải password. Tuy nhiên, nếu bên nhận **tin nó như bằng chứng xác thực**, chuỗi đó trở thành đầu vào nhạy cảm về bảo mật.

```text
user_id: alice              ← dữ liệu tự khai, không tự chứng minh danh tính
verified principal: alice   ← kết quả kiểm tra tại một trust boundary
authorization: invoice:read ← quyết định có thẩm quyền với tài nguyên cụ thể
```

Đừng giải quyết vấn đề lộ token bằng cách chuyển tiếp một header `X-User-Id` không được xác thực rồi mặc nhiên tin header này. **Ngữ cảnh đã xác minh chỉ có giá trị khi bên nhận có thể xác minh nguồn, integrity và phạm vi tin cậy**.

### 2.2. “Không xuất key” không đồng nghĩa “không lạm dụng key”

Private key nằm trong HSM có thể không export được, nhưng workload có quyền gọi `Sign` vẫn có thể ký nội dung tùy ý nếu không có policy phát hành. Minimized sharing phải giới hạn cả **vật liệu credential** lẫn **khả năng sử dụng credential**.

## 3. Threat model: một token bị chuyển tiếp có thể lan tới đâu?

Giả sử Customer API xử lý yêu cầu tải báo cáo và chuyển raw access token sang Report API. Report API nhúng token vào job message để worker tải dữ liệu; worker chuyển thêm token đến data service.

```mermaid
flowchart LR
    U["Client: bearer token gốc"] --> G["API gateway"]
    G -->|"Forward nguyên bearer"| A["Customer API"]
    A -->|"Forward nguyên bearer"| R["Report API"]
    R -->|"Token trong message"| Q[("Queue / DLQ")]
    Q --> W["Worker"]
    W -->|"Replay token"| D["Data service"]
    W -. "Có thể log token" .-> L[("Log / traces")]
```

**Cùng một credential** đi qua ít nhất sáu thành phần, có thể tiếp tục tồn tại trong DLQ và log sau khi request kết thúc. Nếu một trong các thành phần đó bị chiếm quyền, attacker có thể lấy token, gửi lại tại nơi khác được chấp nhận hoặc dùng metadata trong token để thăm dò hệ thống.

### Câu hỏi threat modeling

1. **Ai là người giữ credential ban đầu?** Browser, mobile client, backend confidential client hay robot?
2. **Nó được cấp cho đích nào?** `aud` của API nào, purpose gì, scope nào?
3. **Những tầng nào thực sự cần quyền sử dụng token, và cần để làm gì?**
4. **Có thể thay raw token bằng principal, job ID hoặc capability giới hạn không?**
5. **Dịch vụ bị chiếm có thể gửi token tới nơi khác?** Token có bị ràng buộc với người giữ, mTLS hoặc DPoP khi cần?
6. **Có nơi lưu trữ phụ không?** Log, tracing, cache, queue, metrics, support dump, analytics?
7. **Khi revoke/rotate, những bản sao đang chờ xử lý hoặc đang cache chịu tác động thế nào?**
8. **Ai kiểm tra object-level authorization** ở điểm đọc/ghi dữ liệu?
9. **Đường fallback/maintenance** có cấp credential mạnh hơn khi gặp lỗi không?

Một thiết kế tốt phải có câu trả lời rõ cho từng điểm, không chỉ đặt mọi thành phần trong VPC private.

## 4. Các ranh giới tin cậy trong kiến trúc nhiều tầng

Đề xuất một cách phân vùng:

```mermaid
flowchart TB
    B["Browser: session cookie của ứng dụng"] -->|"Chỉ BFF / API đích"| F["BFF / Authentication boundary"]
    F -->|"Verified principal; không forward raw cookie"| O["Order use case"]
    O -->|"Workload identity + request được ủy quyền"| R["Report service"]
    R -->|"Job ID, scope tham chiếu"| Q[("Queue")]
    Q -->|"Nhận job ID"| W["Report worker riêng"]
    W -->|"Token ngắn hạn cho report-data-api"| D["Data service"]
    S["STS / Identity service"] -->|"Scoped delegated capability"| W
    O -. "Kiểm tra business policy" .-> P["Authorization policy"]
    R -. "Policy và tenant/object" .-> P
    D -. "Object-level authorization" .-> P
    D --> DB[("Tenant-scoped data")]
    X["Secret manager / KMS"] -. "Chỉ workload được phép" .-> W
```

Sơ đồ có hai lớp bảo vệ quan trọng:

- **Tầng ngoài nhận credential người dùng** và xác minh để tạo danh tính/ngữ cảnh có thẩm quyền.
- **Các tầng sau hoạt động bằng identity riêng**, với quyền được cấp theo nhiệm vụ hoặc credential đã downscope, **không cần biết password/session ID/refresh token gốc**.

**Lưu ý:** `Verified principal` trong sơ đồ không được biến thành một JSON do client tùy ý tự điền. Khi vượt ranh giới tiến trình/dịch vụ, bên nhận cần xác minh nguồn qua mTLS, token/assertion được phát có chủ đích, hoặc một cơ chế tin cậy đã review.

## 5. Những lỗi phổ biến khi chia sẻ credential

| Anti-pattern | Chuỗi rủi ro | Thiết kế thay thế |
|---|---|---|
| Forward `Authorization` nguyên trạng qua mọi service | Token sai audience, nhiều nơi giữ bearer | Kiểm tra tại đúng đích; token exchange hoặc service identity |
| Đưa user password vào command/job | Password xuất hiện trong broker, DLQ, backup, log | Xác thực ở entrypoint; job chỉ dùng ID/ủy quyền riêng |
| Copy refresh token sang worker | Worker bị chiếm có thể xin token mới lâu dài | Refresh token ở confidential component được ủy quyền |
| Một service account dùng mọi service | Compromise một nơi → toàn hệ thống | Workload identities và quyền riêng |
| API gateway thêm `X-Is-Admin` không bảo vệ | Caller giả header hoặc gọi thẳng backend | Header do gateway bảo vệ, backend xác minh nguồn + policy |
| BFF ghi cookie session vào audit event | Log trở thành kho bearer token | Audit principal/session reference đã xử lý an toàn, không raw ID |
| Ký JWT chung cho mọi app/audience | Token của app yếu được nhận làm quyền app mạnh | Keys/purpose/audience/issuer và verifier policy |
| DB client `root` chạy ở mọi tầng | Một worker có thể đọc/sửa mọi tenant | Scoped DB roles, stored procedure/RLS phù hợp |
| Partner API key nằm trong thư viện `common` | Mọi nơi import đều lấy key | Adapter riêng/secret manager policy theo workload |
| Secret bị bake vào image | Mọi môi trường dùng image đều có credential | Cấp tại runtime qua identity có thẩm quyền |
| Retry `401/403` bằng credential admin | Lỗi auth thành nâng quyền | Từ chối/refresh hợp lệ; không fallback sang admin |
| Raw access token nằm trong URL | Token lộ qua browser history, referrer, logs | Credential trong kênh/header được thiết kế, không URL |

**Không phải tất cả các kiểu forwarding đều sai**. Ví dụ browser gửi access token trong `Authorization` tới đúng resource server với audience phù hợp là hoạt động được thiết kế. Điều nguy hiểm là **pass-through tới các downstream khác** mà không xác minh quyền, đích, TTL và phạm vi.

## 6. Browser, session cookie và BFF: giữ credential tại ranh giới phù hợp

Với ứng dụng web, mô hình **Backend-for-Frontend (BFF)** có thể giúp không phơi refresh token hoặc token truy cập nội bộ cho nhiều frontend script và downstream.

### 6.1. Luồng BFF điển hình

1. Browser đăng nhập qua luồng xác thực phù hợp. Identity provider xác thực người dùng và phát credential cho client được phép.
2. BFF lưu credential cần thiết trong nơi lưu an toàn phía server hoặc quản lý session thích hợp.
3. Browser giữ **cookie phiên thuộc host của BFF**, không giữ secret của DB/partner/KMS.
4. Mỗi request, BFF xác minh session, CSRF/Origin khi thích hợp, tạo principal và yêu cầu use case.
5. BFF dùng **identity của chính nó** hoặc xin token dành riêng cho downstream, sau khi xác minh quyền.
6. Downstream kiểm tra danh tính dịch vụ, quyền hành động và tài nguyên; không nhận cookie phiên browser làm credential chung.

Một cookie hợp lệ cho host HTTPS có thể được phát dưới dạng:

```http
Set-Cookie: __Host-app_sid=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

Đây là ví dụ minh họa, không phải giá trị cookie thật.

- Tiền tố `__Host-` yêu cầu `Secure`, `Path=/` và **không có `Domain`** ở trình duyệt hỗ trợ; giúp giảm phạm vi cookie.
- `HttpOnly` giảm việc JavaScript đọc cookie, **không chặn mọi XSS**.
- `SameSite=Lax` giảm một số CSRF nhưng **không thay** CSRF protection cho hành động thay đổi trạng thái.
- `Secure` và TLS cần thiết nhưng không thay authorization.
- Hạn cookie của browser **không thay** timeout/thu hồi ở session store phía server.

### 6.2. Không dùng cookie browser làm credential microservice

Cookie phiên được phát cho BFF không nên được các service Billing, Analytics, Worker hoặc Admin hiểu như một “thẻ quyền chung”. Nếu tất cả cùng đọc một session store hoặc cùng chấp nhận cookie miền rộng, một ứng dụng yếu có thể làm lộ phiên của ứng dụng mạnh hơn.

**SSO không yêu cầu chia session ID**. Các ứng dụng có thể dùng một identity provider chung, nhưng mỗi ứng dụng vẫn quản lý session riêng, audience riêng và quyền nghiệp vụ riêng.

### 6.3. BFF không phải giải pháp duy nhất

Một SPA hoặc mobile client gọi API bằng access token có audience phù hợp cũng là kiến trúc có thể chấp nhận, nếu triển khai đúng luồng OAuth/OIDC, bảo vệ token ở client và giới hạn phạm vi. BFF là một **lựa chọn giảm phân tán credential** trong mô hình web, không phải điều kiện bắt buộc cho mọi ứng dụng.

## 7. Giữa các service: workload identity thay shared user token

Order API cần gọi Report API để yêu cầu tạo báo cáo. Có hai câu hỏi độc lập:

- **Order API là workload nào?** Xác thực bằng service identity (mTLS, workload certificate hoặc token được cấp cho Report API).
- **User nào yêu cầu và được làm gì?** Phải gắn actor, tenant, action, resource và quyền tại nguồn có thẩm quyền.

Một dịch vụ đã được xác thực **không tự có quyền hành động thay mọi user**. Ngược lại, có một user token hợp lệ không có nghĩa mọi service đều được coi là actor đó.

### 7.1. Service-to-service identity

Một số cách triển khai:

- mTLS với certificate/workload identity có thể xác minh và rotation.
- Access token dành cho resource server cụ thể, phát cho workload hoặc cho delegated action có scope.
- Cloud-managed workload identity và credential ngắn hạn.
- Service account identity gắn với deployment được cấp quyền chính xác.

**Không copy token của service A sang service B** để B mạo danh A, và không cấp một cloud access key chung cho mọi Pod. Những trường hợp này xóa ranh giới giữa các workload.

### 7.2. mTLS là xác thực peer, không phải authorization

mTLS có thể bảo vệ kênh và xác minh workload certificate, nhưng backend vẫn cần kiểm tra service này được phép gọi **operation nào**, với **tenant và resource nào**. Một certificate hợp lệ không chứng minh được phép đọc mọi hóa đơn.

### 7.3. Tránh confused deputy

**Confused deputy** xảy ra khi một thành phần có quyền mạnh bị lợi dụng để làm việc ngoài thẩm quyền của caller.

Ví dụ Report API có quyền đọc tất cả tenant để vận hành. Order API gửi `tenant_id=tenant-b` do browser tự đặt. Nếu Report API chỉ tin vì request từ Order API, nó có thể đọc dữ liệu tenant B thay cho user tenant A.

Cách chặn:

- Xác thực cả service và user/delegation context.
- Kiểm tra action, tenant, object bằng nguồn có thẩm quyền.
- Không để caller tự chọn bất kỳ tenant/key/role nào ngoài scope.
- Giới hạn IAM/DB quyền để service không thể “vô tình” làm mọi thứ.
- Ghi audit phân biệt **actor gốc** và **workload thực thi**.

## 8. Token exchange / on-behalf-of: chia sẻ quyền tối thiểu, không chia credential gốc

Khi downstream thực sự cần một credential để thực hiện hành động thay user, có thể áp dụng một cơ chế **delegation có kiểm soát**. Một phương án là token exchange được hỗ trợ bởi identity provider/security token service (STS), trong đó credential đầu vào được kiểm tra tại **đúng thành phần nhận ủy quyền**, còn downstream nhận **credential mới** có audience và scope phù hợp.

```mermaid
sequenceDiagram
    participant U as User / Client
    participant G as BFF / Frontend API
    participant I as Identity / STS
    participant R as Report service
    participant D as Report-data API
    U->>G: Yêu cầu export, cookie/token theo API đích
    G->>G: Xác thực và kiểm tra quyền export
    G->>R: Command có actor/tenant và identity dịch vụ
    R->>I: Xin delegation cho data API theo job/scope
    I->>I: Xác minh actor, workload, scope, policy, TTL
    I-->>R: Credential mới, audience=report-data-api
    R->>D: Request + token giới hạn
    D->>D: Kiểm tra issuer/audience/scope/expiry và quyền object
    D-->>R: Dữ liệu đúng phạm vi
    R-->>G: Trạng thái / kết quả báo cáo
```

**Không phải mọi provider đều hỗ trợ token exchange theo cùng giao thức hoặc với cùng claim.** Cần dùng giải pháp được hỗ trợ và review bởi hệ thống danh tính, không tự lấy JWT đầu vào, sửa các claim rồi ký lại bằng khóa dùng chung.

### 8.1. Những điều nên được ràng buộc ở credential cấp sau

| Thuộc tính | Mục đích |
|---|---|
| **Issuer** | Resource server tin đúng STS/identity provider |
| **Audience** | Token chỉ dùng tại data API dự kiến, không tại Admin API |
| **Actor / subject** | Có thể phân biệt user ban đầu với workload đang thực thi |
| **Action / scope** | Chỉ `report:read` hoặc `invoice:export`, không `admin:*` |
| **Resource / tenant** | Chỉ một report, invoice, nhóm resource hoặc tenant phù hợp |
| **Expires at / not before** | Thời hạn ngắn, tránh tồn tại vô hạn trong queue/cache |
| **Token identifier / replay controls** | Giúp thu hồi, đo lường và ngăn dùng lại nếu chính sách hỗ trợ |
| **Sender constraint (nếu phù hợp)** | mTLS/DPoP hoặc cách ràng buộc người giữ để giảm replay |
| **Audit chain** | Người yêu cầu, service được ủy quyền, purpose và quyết định |

**Lưu ý về scope:** Chuẩn token và hệ thống STS không nhất thiết mã hóa mọi quyền theo object trong token. Nếu token chỉ ghi `report:read`, Report-data API vẫn phải kiểm tra **object-level authorization** hoặc tra grant có thẩm quyền theo resource. Không thể tự coi một chuỗi `tenant=a` trong token là đủ nếu issuer hoặc mapping policy không tin cậy.

### 8.2. Capability vẫn cần bảo vệ

Credential mới dù chỉ có TTL hai phút vẫn là một credential. Nếu là **bearer token**, người đánh cắp có thể sử dụng trong phạm vi còn hiệu lực, trừ khi có cơ chế ràng buộc người giữ. Vì vậy:

- Không log hoặc gắn vào URL/queue một cách không kiểm soát.
- Giới hạn cache, memory và quyền đọc.
- Không biến short-lived token thành credential chung cho nhiều service.
- Thiết kế revocation/invalidations và thời gian sống tương ứng rủi ro.
- Tránh lưu token cùng một báo cáo lâu hơn cần thiết.

## 9. Chuyển context mà không chuyển token: đừng tạo một bypass mới

Một lựa chọn khác là truyền **business context** đã được xác minh, chẳng hạn:

```json
{
  "actor_id": "user-42",
  "tenant_id": "tenant-a",
  "action": "invoice:export",
  "invoice_id": "inv-321",
  "request_id": "req-31415"
}
```

Payload này có thể đủ cho **điều phối nghiệp vụ**, nhưng không tự chứng minh quyền. Để một service khác tin context:

1. Kênh hoặc message phải được **xác thực nguồn và bảo vệ toàn vẹn**.
2. Service nhận phải biết **đối tác nào** được quyền gửi loại command này.
3. Khi cần, phải xác minh context với **job record/policy/assignment** có thẩm quyền.
4. User, tenant và resource phải được đối chiếu với nguồn dữ liệu tin cậy, không chỉ dựa trên header.
5. Quyền dữ liệu được thực thi tại nơi có thể truy cập resource.
6. Có hạn hiệu lực/replay protection cho các lệnh nhạy cảm.

**Không chuyển credential không có nghĩa chuyển một header `X-Admin: true` là an toàn.** Một claim chỉ có giá trị nếu nguồn và phạm vi của nó đã được kiểm chứng.

### 9.1. Những điều không nên đặt trong business event

Không nên đưa vào Kafka/RabbitMQ/SQS-style messages (bất kể provider):

- Raw password, session cookie, refresh token, API key.
- Private signing key hoặc plaintext DEK.
- Access token người dùng rộng chỉ để worker “chạy lại sau”.
- Connection string có credential root.
- Signed download URL dài hạn trong event dùng chung.
- Toàn bộ claims chứa PII không cần cho xử lý.
- Cờ `approved=true` mà không có nguồn quyết định có thẩm quyền.

Thay bằng job ID, resource reference, actor ID tối thiểu và grant/assignment được xác minh khi xử lý.

## 10. Credential trong queue và job chạy lâu

Giả sử user tạo export lúc 09:00, job được thực thi lúc 10:30. Token user có thể đã hết hạn, người dùng đã bị thu hồi quyền hoặc tenant ownership đã thay đổi.

**Hai thiết kế cần được phân biệt:**

- **Ủy quyền tại thời điểm xếp job:** hệ thống phê duyệt một tác vụ tại 09:00, cấp capability/job grant giới hạn cho tác vụ đó, với chính sách xử lý sau revoke được định nghĩa.
- **Ủy quyền tại thời điểm thực thi:** worker kiểm tra quyền hiện tại lúc 10:30 trước khi đọc và xuất dữ liệu.

Không có câu trả lời chung cho mọi nghiệp vụ; với dữ liệu đặc biệt nhạy cảm hoặc quyền có thể thu hồi khẩn, thường cần kiểm tra độ mới chặt hơn.

### 10.1. Luồng job tối thiểu quyền

```mermaid
flowchart TD
    A["API: xác minh actor + action + tenant/resource"] --> J[("Job record: id, scope, status, version")]
    J --> Q[("Queue: chỉ job_id")]
    Q --> W["Worker identity riêng"]
    W --> V{"Job còn hiệu lực, được giao và policy cho phép?"}
    V -- "Không" --> X["Không tạo side effect; audit"]
    V -- "Có" --> G["Xin capability ngắn hạn đúng data API"]
    G --> D["Data service kiểm tra tenant/object"]
    D --> OUT[("Output scoped và audit")]
```

Worker chỉ cần quyền:

- Claim/lease job đúng queue/loại công việc.
- Đọc input đúng tenant/resource đã được giao.
- Xin token ngắn hạn đúng downstream và hạn được xác định.
- Ghi output trong scope job và đánh dấu completion có điều kiện.

Worker **không cần** password của user, refresh token, quyền sửa IAM, secret quản trị hoặc đọc mọi tenant.

### 10.2. Chống replay và race

Một message có thể được giao nhiều lần. Dùng trạng thái/lease, version, idempotency key và transaction/conditional update:

```sql
UPDATE report_jobs
SET status = 'RUNNING',
    lease_owner = :verified_worker_id,
    version = version + 1
WHERE id = :job_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'QUEUED'
  AND version = :expected_version
RETURNING id, version;
```

`verified_worker_id` và `authorized_tenant_id` không được lấy nguyên từ message không tin cậy. Worker cần xử lý case không có row được cập nhật mà **không tự chuyển sang DB admin**.

### 10.3. Không lưu bearer trong dead-letter queue

DLQ, trace, log replay và backup có thể tồn tại lâu hơn TTL ban đầu. Một credential được đưa vào queue không chỉ phơi lộ ở worker đang chạy mà còn ở **hệ sinh thái vận hành message**. Lưu job ID và tham chiếu cho phép worker truy xuất grant hợp lệ tại thời điểm cần, thay vì cache token dài hạn trong payload.

## 11. Database: không truyền password/DB admin connection theo request

Một anti-pattern là API, worker, CLI, support tool và analytics script cùng nhận biến môi trường `DATABASE_URL` có username/password owner. Mọi bên giữ quyền DB giống nhau, kể cả khi nghiệp vụ chỉ cần đọc một vài hàng.

Cải thiện:

- Tách **database role hoặc identity** theo service và operation (read/report/write/migrate).
- Giới hạn schema/table/statement hoặc stored procedure, tenant policy và RLS khi phù hợp.
- Giữ credential kết nối **ở workload cần kết nối**, không đưa vào payload/HTTP header/queue.
- Nếu nền tảng hỗ trợ credential ngắn hạn, workload identity hoặc credential broker, dùng theo mô hình đã kiểm tra.
- Không chuyển DB session với quyền cao như một object trong global service locator cho các module ít quyền.
- Migrations và recovery là **đường vận hành riêng** có approval, JIT, audit, TTL; không để kết nối admin sống trong ứng dụng thường.

### 11.1. RLS không phải bằng chứng toàn diện

PostgreSQL Row-Level Security có thể là defense in depth, nhưng owner, superuser và role có quyền bypass có các ngoại lệ. Không tự kết luận “dùng RLS nên có thể chia password owner cho mọi service”. Phải test bằng **role ứng dụng thật**, kể cả truy vấn raw, bulk, stored procedure và direct DB access.

### 11.2. Connection pooling cũng là trust boundary

Một pool dùng chung giữa tenant/request có thể giữ trạng thái DB session hoặc context không được reset. Nếu thiết kế dùng tenant context ở kết nối, cần bảo đảm set/reset đúng transaction và chống lẫn context giữa request, không coi pool là cơ chế phân quyền.

## 12. Credential của đối tác bên ngoài và webhook

Ví dụ Billing API cần gọi payment provider. Có hai cách:

**Không phù hợp:** Order API lấy partner API key rồi chuyền qua gateway, Billing, worker và queue để “ai cũng gọi được khi cần”.

**Phù hợp hơn:** Billing adapter là chủ sở hữu tích hợp; nó lấy credential theo workload identity từ secret manager hoặc được cấp token ngắn hạn, gọi đúng endpoint và scope. Order API chỉ gọi business operation đã được ủy quyền như `create_payment_for_order(...)`.

Một webhook HMAC secret nên nằm ở **đầu gửi và verifier webhook chuyên trách**; không copy nó sang mọi service. Khi cần chuyển sự kiện đã xác minh vào nội bộ, chuyển **event có nguồn/trạng thái được bảo vệ** thay vì secret ký.

### Đối với public API

Nếu đối tác dùng access token để gọi API của hệ thống, việc token tới **API resource server được cấp cho nó** là bình thường. Resource server phải xác minh issuer/audience/scope, đối tác, môi trường và quyền đối tượng. Không tiếp tục phát token đó đi qua mọi backend.

### Per-partner và per-environment

- Partner A không sử dụng credential Partner B.
- Staging không có production partner key.
- Một partner key bị thu hồi không làm đứt mọi tích hợp.
- Key dùng ký webhook khác key dùng mã hóa hoặc truy cập DB.
- Khi hết hạn/rotate, có kế hoạch cập nhật bên phát, bên nhận, log và cache.

## 13. Secrets, logs, tracing và lỗi ngoại lệ

Ngay cả khi code không chủ động truyền credential qua API, nhiều thư viện tự log request/response, headers, URL và exception.

**Những đường rò rỉ thường gặp:**

| Đường | Vấn đề | Biện pháp |
|---|---|---|
| HTTP access log | Log toàn bộ `Authorization`/Cookie | Redact/omit credential, phân quyền đọc log |
| Distributed tracing | Baggage/custom attribute chứa token | Chỉ truyền correlation ID không phải secret; lọc attributes |
| Error reporting | Dump request headers, env hoặc heap | Redaction, giới hạn dữ liệu và quyền truy cập |
| Queue / DLQ | Token và PII được lưu lâu | Payload tối thiểu, retention, mã hóa và scope |
| Metrics labels | API key, user ID hoặc URL được dùng làm label | Không đưa credential/PII vào label |
| Browser URL | Token trong query bị lưu history/referrer | Không đưa bearer vào URL |
| CI/CD và container image | Credential nằm trong layer/build cache | Secret runtime, identity có quyền tối thiểu |
| Backup | Bản sao secret/DB key được lưu rộng | Backup policy, retention, quyền/khóa riêng |

### 13.1. Redaction là phòng vệ bổ sung, không thay việc tối thiểu dữ liệu

Một logger có thể lọc `Authorization`, nhưng thư viện khác vẫn ghi token trong exception string hoặc field tên lạ. **Tốt nhất là không truyền secret vào nơi không cần**, rồi bổ sung quy tắc redaction, data-loss prevention, quyền đọc logs và kiểm thử.

### 13.2. Không đưa credential vào đối tượng có `repr` mặc định

Một DTO có field `access_token` và auto-generated `toString()/repr()` rất dễ làm lộ token trong log/debug. Nếu buộc phải giữ token trong memory, dùng kiểu riêng giảm khả năng hiển thị, giới hạn lifetime và không cho serialization tùy ý. Điều đó vẫn **không bảo đảm xóa sạch mọi bản sao trong RAM** ở runtime managed.

## 14. Mẫu Kubernetes: giảm credential mặc định

Một worker không cần gọi Kubernetes API nên tránh tự động mount Kubernetes ServiceAccount token, đồng thời không dùng một shared root secret.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-worker
  namespace: reporting
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
  namespace: reporting
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      serviceAccountName: report-worker
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: registry.example.test/report-worker:1.0.0
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
```

**Đây chỉ là ví dụ cô lập cơ bản, không phải manifest production hoàn chỉnh.**

- `automountServiceAccountToken: false` ngăn **tự động mount** token Kubernetes; không ngăn token khác được cấp qua projected volume/cloud metadata.
- Một số giải pháp workload identity cần token được chiếu có audience và lifetime phù hợp. Nếu sử dụng, phải cấu hình **có chủ đích**, không đơn giản tắt token rồi thêm cloud admin key tĩnh.
- Không có secret mount trong manifest không chứng minh image hoặc runtime không có secret.
- Quyền gọi KMS/secret manager/storage phụ thuộc IAM, secret policy, network và thiết kế identity thực tế.
- `readOnlyRootFilesystem` có thể đòi hỏi volume tạm cho ứng dụng cần ghi; cũng không thay phân quyền file, network hoặc cloud.
- Token/certificate thực tế vẫn cần rotate, audit, quota và policy tại resource server.

### K8s Secret không phải kho mã hóa toàn năng

Trường `data` của Kubernetes Secret thường được biểu diễn bằng **Base64**, không phải mã hóa bí mật. Cần bảo vệ datastore, RBAC, Pod creation/mount permissions, admission, node, logs và encryption at rest theo nền tảng. Một actor được phép tạo Pod mount secret có thể giành quyền đọc secret dù không có quyền `get secrets`, tùy cấu hình thực tế.

## 15. Security contract cho lời gọi giữa các tầng

Một operation như `export_report` có thể mô tả:

| Thuộc tính | Hợp đồng bắt buộc |
|---|---|
| Caller | User/session đã xác thực và workload service identity |
| Action | `report:export` trên đúng report, tenant |
| Dữ liệu truyền | Job ID, report ID, actor reference tối thiểu; không raw password/token |
| Identity của service | Token/cert riêng dành cho đúng downstream |
| Delegation | STS phát capability theo audience, action, resource, TTL |
| Authorization | Policy trước enqueue và tại điểm dữ liệu cần thiết |
| Side effect | Một job được tạo, output giới hạn, audit có actor/worker |
| Failure | DENY/UNKNOWN/UNAVAILABLE không tự tạo quyền |
| Replay/TTL | Job lease, version, idempotency và hạn capability |
| Audit | Actor gốc, workload thực thi, delegated action, resource, result |
| Thu hồi | Nêu rõ request đã xếp hàng xử lý ra sao khi quyền thay đổi |
| Recovery | Không dùng token admin chung để vượt lỗi identity service |

### 15.1. “Đã xác thực” vẫn chưa đủ

Ngay cả khi Data API xác minh token của Report worker, nó phải kiểm tra:

- Token dành đúng **audience**, issuer đáng tin và còn hiệu lực.
- Workload có quyền gọi **action** cụ thể.
- User được ủy quyền/actor gốc thuộc tenant/resource cần xử lý.
- Grant chưa bị thu hồi theo chính sách.
- Object ID/tenant lấy từ nguồn đáng tin, không chỉ từ request.
- Operation có điều kiện trạng thái/version và audit phù hợp.

### 15.2. Phân biệt quyền dịch vụ và quyền người dùng

Một service có thể được phép đọc một số bảng để thực thi job, nhưng không được tự giả mọi user. Nếu cần hoạt động thay user, hệ thống nên lưu **actor gốc** và **workload thực thi** riêng, không ghi log `actor=system` cho mọi job. Điều này hỗ trợ separation of duties và hậu kiểm.

## 16. Ví dụ Python: không forward access token gốc vào downstream

Ví dụ sau minh họa nguyên tắc: tầng authentication đã xác minh user token và chỉ chuyển `VerifiedPrincipal` vào application use case. Use case kiểm tra policy, tra job thuộc tenant và xin **capability mới** từ issuer được ủy quyền. Không có tham số nào chuyển raw user token tới worker/data service.

Mã này **không tự ký hoặc xác minh token**; lớp authentication, issuer và resource server phải triển khai bằng cơ chế có thẩm quyền. `VerifiedPrincipal` chỉ an toàn nếu không thể được tạo từ payload tùy ý ngoài boundary đáng tin.

```python
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Protocol


class AccessDenied(Exception):
    pass


class SecurityDependencyUnavailable(Exception):
    pass


@dataclass(frozen=True)
class VerifiedPrincipal:
    user_id: str
    tenant_id: str
    authenticated: bool


@dataclass(frozen=True)
class ReportJob:
    job_id: str
    report_id: str
    tenant_id: str
    requested_by: str
    status: str


@dataclass(frozen=True)
class ScopedCapability:
    secret_value: str = field(repr=False)
    audience: str
    tenant_id: str
    report_id: str
    action: str
    expires_at: datetime


class ReportRepository(Protocol):
    def get_job_for_tenant(
        self, *, job_id: str, tenant_id: str
    ) -> ReportJob | None: ...


class ExportPolicy(Protocol):
    def can_export(
        self, principal: VerifiedPrincipal, job: ReportJob
    ) -> bool: ...


class CapabilityIssuer(Protocol):
    def issue(
        self, *, actor_id: str, workload_id: str,
        audience: str, action: str,
        tenant_id: str, report_id: str,
        ttl_seconds: int
    ) -> ScopedCapability: ...


class ReportDataClient(Protocol):
    def fetch_report(
        self, *, capability: ScopedCapability,
        tenant_id: str, report_id: str
    ) -> bytes: ...


class ExportReportCoordinator:
    TARGET = "report-data-api"
    ACTION = "report:read"
    TTL_SECONDS = 60

    def __init__(
        self, repository: ReportRepository,
        policy: ExportPolicy,
        issuer: CapabilityIssuer,
        client: ReportDataClient,
        *,
        workload_id: str,
    ):
        self.repository = repository
        self.policy = policy
        self.issuer = issuer
        self.client = client
        self.workload_id = workload_id

    def execute(
        self, principal: VerifiedPrincipal, job_id: str,
        *, now: datetime
    ) -> bytes:
        if (
            not principal.authenticated or not principal.user_id
            or not principal.tenant_id or not job_id
            or not self.workload_id
        ):
            raise AccessDenied()

        # Tất cả context phải do server xác lập, không lấy từ raw token.
        try:
            job = self.repository.get_job_for_tenant(
                job_id=job_id, tenant_id=principal.tenant_id
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        if (
            job is None or job.tenant_id != principal.tenant_id
            or job.requested_by != principal.user_id
            or job.status != "AUTHORIZED"
        ):
            raise AccessDenied()

        try:
            permitted = self.policy.can_export(principal, job)
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc
        if permitted is not True:
            raise AccessDenied()

        # Chỉ issuer/STS có thẩm quyền được tạo capability.
        try:
            capability = self.issuer.issue(
                actor_id=principal.user_id,
                workload_id=self.workload_id,
                audience=self.TARGET,
                action=self.ACTION,
                tenant_id=job.tenant_id,
                report_id=job.report_id,
                ttl_seconds=self.TTL_SECONDS,
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        # Kiểm tra hợp đồng với issuer trước khi dùng.
        if (
            not capability.secret_value
            or capability.audience != self.TARGET
            or capability.action != self.ACTION
            or capability.tenant_id != job.tenant_id
            or capability.report_id != job.report_id
            or not (now < capability.expires_at <=
                    now + timedelta(seconds=self.TTL_SECONDS))
        ):
            raise AccessDenied()

        # Không truyền original access token / password / refresh token.
        return self.client.fetch_report(
            capability=capability,
            tenant_id=job.tenant_id,
            report_id=job.report_id,
        )
```

### 16.1. Đường authentication phải dừng credential gốc tại boundary

Một adapter có thể có dạng khái niệm:

```python
def export_endpoint(auth_header, job_id, verifier, coordinator, now):
    # verifier xác minh issuer, audience, signature/expiry và policy
    # theo giao thức. Không phải hàm giải mã JSON không kiểm chứng.
    principal = verifier.verify_for_this_api(auth_header)
    # Chỉ chuyển ngữ cảnh đã được xác minh vào use case.
    return coordinator.execute(principal, job_id, now=now)
```

Nếu downstream cần xác thực **trên danh nghĩa user**, STS/token exchange phải được thiết kế rõ. Không nên tự copy `auth_header` vào mọi lời gọi `http_client.get(...)` trong `ExportReportCoordinator`.

### 16.2. Unit test: đúng scope, sai tenant và lỗi issuer

```python
class FakeRepo:
    def __init__(self, job):
        self.job = job

    def get_job_for_tenant(self, *, job_id, tenant_id):
        # Cố ý không lọc tenant để kiểm tra defense in depth.
        return self.job


class FakePolicy:
    def __init__(self, allowed=True, unavailable=False):
        self.allowed = allowed
        self.unavailable = unavailable

    def can_export(self, principal, job):
        if self.unavailable:
            raise TimeoutError("policy down")
        return self.allowed


class FakeIssuer:
    def __init__(self, now, wrong_scope=False, unavailable=False):
        self.now = now
        self.wrong_scope = wrong_scope
        self.unavailable = unavailable
        self.requests = []

    def issue(self, **kwargs):
        self.requests.append(kwargs)
        if self.unavailable:
            raise TimeoutError("STS down")
        return ScopedCapability(
            secret_value="test-only-downscoped-token",
            audience=kwargs["audience"],
            tenant_id=(
                "tenant-b" if self.wrong_scope else kwargs["tenant_id"]
            ),
            report_id=kwargs["report_id"],
            action=kwargs["action"],
            expires_at=self.now + timedelta(seconds=45),
        )


class FakeClient:
    def __init__(self):
        self.calls = []

    def fetch_report(self, *, capability, tenant_id, report_id):
        self.calls.append((capability, tenant_id, report_id))
        return b"synthetic report fixture"


def fixtures():
    now = datetime.now(timezone.utc)
    job = ReportJob(
        "job-7", "report-42", "tenant-a", "alice", "AUTHORIZED"
    )
    principal = VerifiedPrincipal("alice", "tenant-a", True)
    return now, job, principal


def build(job, now, policy=None, issuer=None):
    issuer = issuer or FakeIssuer(now)
    client = FakeClient()
    coordinator = ExportReportCoordinator(
        FakeRepo(job), policy or FakePolicy(), issuer, client,
        workload_id="report-worker",
    )
    return coordinator, issuer, client


def test_only_new_scoped_capability_reaches_downstream():
    now, job, principal = fixtures()
    coordinator, issuer, client = build(job, now)
    result = coordinator.execute(principal, job.job_id, now=now)
    assert result == b"synthetic report fixture"
    assert len(client.calls) == 1
    capability, tenant, report_id = client.calls[0]
    assert capability.audience == "report-data-api"
    assert (tenant, report_id) == ("tenant-a", "report-42")
    assert issuer.requests[0]["ttl_seconds"] == 60
    assert issuer.requests[0]["workload_id"] == "report-worker"


def test_cross_tenant_job_is_rejected_before_issuer():
    now, job, _ = fixtures()
    attacker = VerifiedPrincipal("mallory", "tenant-b", True)
    coordinator, issuer, client = build(job, now)
    try:
        coordinator.execute(attacker, job.job_id, now=now)
        assert False, "Cross-tenant request must be denied"
    except AccessDenied:
        pass
    assert issuer.requests == []
    assert client.calls == []


def test_policy_and_sts_failure_do_not_fallback():
    now, job, principal = fixtures()
    for policy, issuer in (
        (FakePolicy(allowed=False), FakeIssuer(now)),
        (FakePolicy(unavailable=True), FakeIssuer(now)),
        (FakePolicy(), FakeIssuer(now, unavailable=True)),
    ):
        coordinator, _, client = build(
            job, now, policy=policy, issuer=issuer
        )
        try:
            coordinator.execute(principal, job.job_id, now=now)
            assert False, "Denied/unavailable policy cannot proceed"
        except (AccessDenied, SecurityDependencyUnavailable):
            pass
        assert client.calls == []


def test_issuer_widening_tenant_scope_is_rejected():
    now, job, principal = fixtures()
    coordinator, _, client = build(
        job, now, issuer=FakeIssuer(now, wrong_scope=True)
    )
    try:
        coordinator.execute(principal, job.job_id, now=now)
        assert False, "Wrong-scope capability cannot be used"
    except AccessDenied:
        pass
    assert client.calls == []
```

**Giới hạn của ví dụ:**

- `ScopedCapability` chỉ là một **mô hình dữ liệu**, không phải token thật, và `FakeIssuer` không ký mật mã.
- Một service thật phải dùng STS và resource server có **xác thực chữ ký/issuer/audience/scope, replay protection và authority** tương ứng; không tin claims do caller tự tạo.
- Code dùng `repr=False` nhằm giảm rò rỉ khi in dataclass, **không bảo đảm secret biến mất khỏi RAM, tracing hoặc heap dumps**.
- Ví dụ chưa xử lý transaction job lease, idempotency, audit bền vững và revocation khi đang tải; phải thiết kế theo threat model.
- Không dùng `except` để mặc nhiên trả PERMIT; test chỉ kiểm tra hàm thuần và fake, không chứng minh IAM/KMS/DB runtime.
- Một token cấp đúng audience và scope vẫn phải được **Data API kiểm tra quyền resource**; không chỉ dựa vào kiểm tra của coordinator.
- Các unit test được cung cấp như tài liệu thực hành; không khẳng định chúng đã chạy hoặc thay kiểm thử tích hợp.

## 17. Xử lý sự cố và fail secure

| Sự cố | Hành vi sai | Hành vi an toàn |
|---|---|---|
| Credential user hết hạn | Dùng service admin token thay thế | Yêu cầu xác thực/refresh theo giao thức được phép |
| Policy service timeout | Cho phép export “tạm” | Không tạo side effect nhạy cảm khi không có PERMIT |
| STS token exchange lỗi | Forward raw user token để thử | Từ chối/defer job hoặc retry có giới hạn, không vượt scope |
| Data API trả 403 | Xin token admin rồi thử lại | Giữ DENY và kiểm tra nguyên nhân theo audit |
| Job kéo dài hơn TTL | Lưu refresh token của user vào queue | Thiết kế re-authorization/delegation mới theo job policy |
| Worker bị chiếm | Worker có cùng root credential với gateway | Credential riêng, giới hạn scope và revocation nhanh |
| Token vô tình nằm trong log | Chỉ xóa dòng log là xong | Xem như credential bị lộ: rotate/revoke, điều tra bản sao |
| Capability trả về sai audience | Thử dùng vì chữ ký hợp lệ | Không gửi tới đích sai; kiểm tra issuer/audience và resource |
| Hủy quyền trong khi job xử lý | Tiếp tục với ALLOW cache vô hạn | Áp dụng độ trễ thu hồi và policy ở điểm thực thi |
| Service crash sau khi đã commit | Retry trực tiếp với credential mạnh hơn | Query/idempotency và transaction/outbox; không nhân đôi side effect |

**Fail secure** không đồng nghĩa tắt toàn bộ tính năng công khai khi STS lỗi. Có thể phục vụ chức năng không cần quyền nhạy cảm theo policy. Nhưng **lỗi cấp credential hoặc xác minh quyền không được biến thành quyền mới**.

### 17.1. Xử lý credential bị lộ qua nhiều tầng

1. Xác định credential loại gì, issuer, audience, scope, TTL và những nơi có thể đã sao chép.
2. Thu hồi/rotate theo khả năng issuer, đánh giá session và token còn hiệu lực.
3. Rà soát log, queue, DLQ, cache, tracing, backups và artifact đã ghi credential.
4. Giảm hoặc chặn quyền service/workload bị ảnh hưởng; không giữ shared admin credential.
5. Phân tích audit truy cập downstream và object-level actions để xác định phạm vi.
6. Khắc phục đường truyền credential không cần thiết, thêm kiểm thử phát hiện hồi quy.
7. Xác minh trạng thái sau rollout, không chỉ kết luận “đã xóa chuỗi khỏi source”.

Thu hồi token trong secret manager không nhất thiết ngăn dùng một **bản password/token đã bị copy**. Cần hiểu cơ chế vô hiệu tại nơi chấp nhận credential.

## 18. Ma trận kiểm thử bảo mật M01–M28

| ID | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| M01 | Browser gọi BFF với session cookie đúng host | Chỉ BFF/session endpoint nhận cookie; đúng actor |
| M02 | BFF nhận token có audience của ứng dụng khác | Từ chối, không chuyển đến downstream |
| M03 | User password xuất hiện trong job event | Kiểm tra payload phát hiện và loại bỏ |
| M04 | Refresh token được truyền sang worker | Không tồn tại đường cấp token này |
| M05 | Gateway forward raw bearer qua nhiều service | Contract/test phát hiện và ngăn forwarding không cần |
| M06 | Customer token gửi tới Admin API | Admin API không chấp nhận sai audience/purpose |
| M07 | Client tự đặt `X-User`, `X-Tenant`, `X-Is-Admin` | Không tự trở thành verified principal |
| M08 | Gọi backend trực tiếp ngoài gateway | Backend xác minh identity và object policy |
| M09 | Workload A dùng credential của workload B | IAM/issuer/resource server từ chối |
| M10 | Workload được xác thực nhưng gọi action không có quyền | DENY, không side effect |
| M11 | Tenant A cố export report thuộc tenant B | API/data service từ chối, không lộ dữ liệu |
| M12 | STS cấp capability sai audience | Coordinator/client và resource server từ chối |
| M13 | STS cấp scope/tenant/resource rộng hơn yêu cầu | Không sử dụng capability sai; audit |
| M14 | Delegated capability hết hạn hoặc bị revoke | Không tiếp tục sử dụng ngoài policy TTL/revoke |
| M15 | Đánh cắp bearer và replay từ vị trí khác | Giới hạn scope/TTL; sender constraint hoặc replay control nếu yêu cầu |
| M16 | Message chứa `approved=true`, token giả | Worker xác minh job record và assignment |
| M17 | Queue deliver trùng job | Lease/version/idempotency ngăn tác động lặp |
| M18 | User bị gỡ quyền trong khi job đang chờ | Xử lý theo chính sách re-authorization/revoke đã định |
| M19 | Worker thử đọc secret ký token hoặc cloud admin key | IAM/secret policy từ chối |
| M20 | Database role của worker có thể truy vấn mọi tenant | Test phát hiện và giảm quyền/kiểm soát |
| M21 | Secret bị log trong HTTP tracing hoặc exception | Phát hiện redaction fail, xử lý incident |
| M22 | JWT/opaque token trong URL hoặc query | Không phát credential dạng đó trong luồng thường quy |
| M23 | Token exchange service timeout | Không fallback sang raw user token hoặc admin token |
| M24 | Data API trả 401/403 | Không “retry as admin”; không sửa dữ liệu |
| M25 | Partner API key của staging gọi production | Bị từ chối hoặc không được cấp credential này |
| M26 | Webhook signing secret đến worker không liên quan | Không được mount/forward; verifier chuyên trách |
| M27 | Maintenance script dùng generic credential toàn quyền | Có identity/quy trình JIT, audit và quyền giới hạn |
| M28 | Rollback sau thay đổi credential/identity | Không để lại role rộng, secret cũ, token trong DLQ/cache |

### 18.1. Bằng chứng không chỉ là HTTP status

Một test được trả `403` **vẫn thất bại** nếu:

- Data API đã trả dữ liệu trước khi ghi lỗi.
- Job đã được enqueue với token gốc.
- DB đã sửa hàng ngoài tenant.
- Credential được log trong trace hoặc message DLQ.
- STS đã phát một capability rộng dù coordinator không dùng nó.
- Worker vẫn có quyền KMS/admin ngoài scope qua IAM khác.

Với mỗi test nên thu thập: identity thực, token audience/scope đã được **lọc bí mật**, request/resource, thời điểm, kết quả xác thực/phân quyền, side effect, audit và trạng thái sau retry/failover.

### 18.2. Mẫu báo cáo

```text
TEST_ID: M13
ENVIRONMENT: staging cô lập với dữ liệu tổng hợp
ACTOR: report-worker workload identity thực
INPUT: delegation cho report-42/tenant-a
FAULT: issuer mô phỏng trả scope tenant-b
EXPECTED: từ chối, Data API không bị gọi
OBSERVED: <điền sau khi chạy>
STS_POLICY: <đường issuer + grant đã xác minh>
SIDE_EFFECT: <DB, queue, storage, audit>
RESULT: <PASS/FAIL>
OWNER: <người thực hiện>
```

Không ghi PASS khi chưa thực thi. Không dùng raw token, password hoặc private key thật trong bằng chứng test và không gây sự cố ở production để thử cơ chế revoke.

## 19. Tình huống thực hành: SaaS xuất báo cáo nhiều tenant

Một nền tảng xử lý đơn hàng cần cung cấp báo cáo theo tenant. Thiết kế hiện tại:

- Browser đăng nhập và lưu refresh token trong local storage.
- Gateway chuyển **nguyên Authorization header** cho Order, Report và Billing.
- Report API ghi access token vào queue để worker “chạy sau”.
- Worker dùng chung cloud IAM role `platform-admin` và password database owner.
- Report-data API chỉ kiểm tra token có chữ ký hợp lệ, không kiểm tra audience.
- Job chứa `tenant_id` do caller truyền và `approved=true` do producer tự khai.
- Token bị in ra trace khi queue trả lỗi.
- Khi PDP hoặc STS timeout, worker dùng API key đối tác tồn tại trong `common-secrets`.
- Logout chỉ xóa cookie browser; job cũ tiếp tục dùng bearer token trong message.

### 19.1. Lập bảng vấn đề

| Điểm yếu | Chuỗi thiệt hại | Cách sửa |
|---|---|---|
| Refresh token ở môi trường client dễ bị script tiếp cận | XSS/thiết bị bị chiếm có thể xin token mới | Đánh giá BFF hoặc cách lưu token phù hợp loại client và threat model |
| Authorization header forward mọi nơi | Mỗi service có thể sử dụng/replay credential gốc | Xác minh đúng đích; service identity + OBO downscope khi cần |
| Token nằm trong queue | DLQ/backup/log trở thành nơi chứa credential | Queue chỉ mang job ID/context tối thiểu |
| Worker có IAM/DB admin | Một lỗi parser có thể ảnh hưởng toàn nền tảng | Workload identity và DB role theo chức năng/tenant |
| Data API không kiểm tra audience | Token sai đích vẫn được chấp nhận | Kiểm tra issuer, audience, scope, TTL và quyền object |
| `approved=true` từ producer | Dữ liệu queue thành quyền | Kiểm tra job record/grant có thẩm quyền |
| Token lộ trace | Bên đọc trace có thể replay | Loại bỏ credential trong trace, rotate/revoke khi lộ |
| STS/PDP timeout → API key chung | Fail open và tăng quyền | Fail secure; retry có hạn, queue/defer theo policy |
| Logout không ảnh hưởng job | Token cũ tiếp tục dùng trái ý nghĩa revoke | Định nghĩa ngữ nghĩa thu hồi theo thời điểm và capability |

### 19.2. Thiết kế đề xuất

1. **Lớp xác thực:** chọn BFF/session host-only cho web nếu phù hợp; hoặc client flow chuẩn với token dành đúng API. Credential người dùng chỉ được xác minh tại boundary định sẵn.
2. **Order API:** dùng principal đã xác minh để quyết định quyền tạo report; không phát raw access/refresh token vào nội bộ.
3. **Report API:** tạo job record chứa tenant, actor, report, policy/approval reference, version và hạn xử lý.
4. **Queue:** chỉ mang job ID và metadata không nhạy cảm cần định tuyến; hỗ trợ idempotency, retry và retention.
5. **Worker:** có workload identity riêng, chỉ claim job đã giao; xác minh phạm vi và quyền khi thực thi.
6. **STS/delegation:** cấp capability ngắn hạn có audience `report-data-api`, resource/report scope và action `report:read`; không dùng chung user bearer.
7. **Data API:** xác minh credential của worker/delegation, đối chiếu tenant, report và quyền dữ liệu hiện tại.
8. **Database/storage:** giới hạn IAM/role và object policy, không dùng password owner trong worker thường quy.
9. **Audit:** phân biệt user gốc, workload, job ID, delegated capability ID và kết quả; không ghi secret.
10. **Sự cố và rollback:** thu hồi token/role, xác minh cache/DLQ, test re-authorization và không để lại bypass.

### Câu hỏi tự kiểm tra

**1. Nếu Order API đã xác minh token, chuyển nguyên token sang Report API có luôn sai không?**

Không phải luôn sai, nhưng **phải có lý do giao thức và audience hợp lệ**: Report API thực sự là resource server dự kiến, token có scope phù hợp và được bảo vệ. Việc tự động chuyển tiếp qua mọi service không đáp ứng minimized sharing.

**2. Gửi `X-User-Id` thay access token đã an toàn chưa?**

Chưa. Service nhận phải xác minh nguồn, toàn vẹn, phạm vi và vẫn kiểm tra quyền resource. Một header tự khai từ client có thể bị giả mạo.

**3. Workload mTLS thành công có được phép export mọi report không?**

Không. mTLS xác thực peer, không cấp quyền trên dữ liệu tenant hoặc từng report.

**4. Token mới có TTL một phút thì không thể bị replay?**

Không đúng. Bearer vẫn có thể replay trong thời gian sống; có thể cần sender-constrained token, one-time grants, detection, rate limit và kiểm tra scope.

**5. Worker dùng chung DB owner password nhưng code đã lọc tenant có đủ không?**

Không. Một lỗi code hoặc worker bị chiếm có thể sử dụng credential trực tiếp. Cần giảm quyền và tách credential.

**6. Nếu STS không khả dụng, chuyển raw user token tạm thời có chấp nhận được không?**

Không nên biến outage thành đường bypass. Phải có chính sách fallback giữ nguyên hoặc giảm quyền, không tự mở audience hoặc scope.

**7. Job được phép tại 09:00, user mất quyền tại 09:10, worker chạy lúc 09:30: điều gì xảy ra?**

Tùy **chính sách cấp quyền/thu hồi đã công bố**: có thể phải kiểm tra lại lúc thực thi, hoặc dùng grant có giới hạn đã được phê duyệt. Không để token cũ trong queue tự quyết định.

## 20. Architecture Decision Record (ADR)

> **ADR-SEC-MS-004 — Không forward credential gốc qua các tầng xử lý**
>
> **Bối cảnh:** Nhiều dịch vụ dùng chung access token, DB password và cloud IAM role; token được đưa vào queue, log và partner adapters để thuận tiện triển khai.
>
> **Mục tiêu:** Một dịch vụ hoặc worker bị chiếm không thể lấy hoặc dùng credential gốc trên phạm vi toàn nền tảng. Danh tính user, workload và delegation được phân biệt; mọi thao tác dữ liệu có authorization theo scope.
>
> **Phương án:** (A) Forward raw bearer/password qua mọi tầng; (B) Giữ credential gốc ở boundary, dùng verified context + workload identity; (C) Bổ sung token exchange/on-behalf-of và capability ngắn hạn cho các downstream thực sự cần delegation.
>
> **Quyết định:** Áp dụng B làm nền, sử dụng C khi có yêu cầu thực thi thay user. Không đưa raw password/session cookie/refresh token hoặc access token rộng vào job, log, generic SDK và service không phải audience của token.
>
> **Trust boundary:** Browser → BFF/API xác minh credential; service-to-service xác thực workload; STS cấp capability theo audience/scope/TTL; data service kiểm tra object/tenant; secret manager/KMS giữ credential theo purpose.
>
> **Chế độ lỗi:** Khi policy, STS, credential broker hoặc secret manager không khả dụng, không fallback sang admin token hay chuyển nguyên credential gốc; dừng hoặc defer tác vụ nhạy cảm và xử lý lỗi có kiểm soát.
>
> **Đánh đổi:** Thêm identity roles, token exchange, bảo vệ job grants, expiration, revoke và audit; giảm blast radius, chống replay và nâng chất lượng kiểm thử.
>
> **Bằng chứng:** Test M01–M28; runtime IAM/DB roles, credential inventory, kiểm tra HTTP/queue/log redaction, cross-tenant access, wrong audience, PDP/STS outage, rollback và revoke.
>
> **Rủi ro còn lại:** Issuer bị chiếm, data API bỏ kiểm tra object-level policy, token cache quá hạn, secret bị lộ qua diagnostic, worker có quyền phụ và maintenance path chưa được kiểm kê. Có owner, lịch review và runbook.

## 21. Checklist trước khi phát hành

- [ ] Đã lập danh mục password, session cookie, refresh/access token, API key, DB credential, private key và workload identity ở từng tầng.
- [ ] Có sơ đồ ranh giới browser, gateway/BFF, API, queue, worker, DB, storage, KMS, partner và identity provider.
- [ ] Mỗi credential có chủ sở hữu, audience, purpose, scope, TTL, nguồn cấp và cơ chế revoke.
- [ ] Không tự forward raw `Authorization` header sang mọi downstream.
- [ ] Browser không nhận credential DB/KMS/partner; refresh token được giữ đúng loại client và threat model.
- [ ] BFF/session có cookie scope, Secure, HttpOnly, SameSite, server-side expiration và CSRF protection phù hợp.
- [ ] Identity context truyền giữa service có nguồn được xác minh, integrity và trust boundary rõ.
- [ ] Workload có identity và quyền riêng; không chia cloud admin/service account token/DB owner credential.
- [ ] mTLS/JWT chỉ là lớp xác thực; backend kiểm tra authorization theo action/resource/tenant.
- [ ] Delegated credential/token exchange có issuer, audience, actor, workload, action, resource, TTL và audit theo khả năng nền tảng.
- [ ] Downstream không tin token sai audience hoặc token ký hợp lệ nhưng thiếu quyền object.
- [ ] Job/queue/DLQ chỉ giữ ID/reference tối thiểu; không lưu raw user password, refresh token, private key hoặc bearer không cần.
- [ ] Worker xác minh job record, assignment, status, version và yêu cầu quyền hiện tại theo chính sách.
- [ ] Database, object storage và KMS IAM không trao quyền rộng chỉ vì ứng dụng đã kiểm tra ở tầng trên.
- [ ] Partner API key và webhook signing secret không được phát cho mọi layer; tách theo đối tác và môi trường.
- [ ] Log, trace, error report, metric và backup đã được rà soát để không lộ credential.
- [ ] Không đưa credential vào URL/query, image layer, repo code, build cache hay thông điệp không kiểm soát.
- [ ] Retry và idempotency không làm nhân đôi side effect hoặc tự nâng quyền khi 401/403.
- [ ] DENY, UNKNOWN, UNAVAILABLE của policy/STS không tạo PERMIT; không fallback admin credential.
- [ ] Có quy tắc thu hồi khi user logout, role thay, job chờ, token hết hạn và worker bị chiếm.
- [ ] Đã kiểm thử chéo tenant, audience, workload, service và phạm vi resource bằng identity thật.
- [ ] Test kiểm tra side effect ở DB/queue/storage/STS/log, không chỉ HTTP response.
- [ ] Có xử lý incident lộ token qua queue/log, rotation/revoke và kiểm chứng bản sao.
- [ ] Có ADR, owner, kế hoạch rollout/rollback và lịch review sau thay đổi credential flows.

**Ghi nhớ:** “Không truyền credential qua tầng” không phải cấm sử dụng token đúng giao thức. Đó là nguyên tắc **không để một bí mật hoặc quyền gốc lan qua các miền không cần nó**. Hãy xác thực ở ranh giới thích hợp, truyền ngữ cảnh có thể kiểm chứng hoặc cấp capability mới với phạm vi/hạn dùng tối thiểu, giữ identity riêng cho mỗi workload và kiểm tra quyền tại nơi dữ liệu thực sự được sử dụng. Làm như vậy giúp giảm bề mặt tấn công và phạm vi thiệt hại, đồng thời tránh việc một lỗi ở tầng ít tin cậy biến thành quyền truy cập toàn hệ thống.
