# Kết thúc impersonation: Chấm dứt quyền truy cập thay người dùng một cách an toàn

## 1. Vì sao kết thúc impersonation là một điểm kiểm soát bảo mật?

Trong hệ thống SaaS, **impersonation** là cơ chế có kiểm soát cho phép một người có thẩm quyền, chẳng hạn nhân viên hỗ trợ, **thao tác trong ngữ cảnh của một người dùng khác** để điều tra hoặc giải quyết vấn đề. Impersonation không biến người hỗ trợ thành người dùng thật: hệ thống vẫn phải biết **actor thực sự** và **người dùng được impersonate**.

Khi nhân viên hỗ trợ nhấn **“Kết thúc impersonation”**, ứng dụng không được chỉ đổi nhãn giao diện từ “Đang xem với tư cách khách hàng” sang “Tài khoản của tôi”. Quyền sử dụng ngữ cảnh của khách hàng phải **chấm dứt ở phía server**, các credential và request liên quan phải được xử lý, và chỉ danh tính gốc hợp lệ mới được tiếp tục sử dụng.

Ví dụ:

```text
Actor thật:        support-17
Người được giả lập: customer-42
Tenant mục tiêu:   T1
Impersonation:     IMP-91 (ACTIVE)

10:00  Bắt đầu impersonation có lý do/ticket.
10:07  Support xem trang khách hàng theo policy.
10:10  Support nhấn "Kết thúc".
10:10+ Không request mới nào được dùng quyền IMP-91.
       Quay về ngữ cảnh support-17, nếu phiên gốc còn hợp lệ.
```

Nếu frontend đã hiện tài khoản hỗ trợ nhưng cookie/token cũ vẫn có thể gọi API bằng `customer-42`, việc kết thúc **chưa có hiệu lực bảo mật**. Nếu backend xóa hẳn danh tính gốc rồi đặt `userId=support-17` theo dữ liệu từ trình duyệt, nó lại tạo rủi ro **session fixation, giả mạo actor và phục hồi quyền sai**.

Bài học thuộc chương **Impersonation** trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**: hiểu chủ thể–hành động–tài nguyên–ngữ cảnh; phân biệt authentication với authorization; phối hợp RBAC, ABAC, quyền object và tenant; thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử các lỗ hổng truy cập.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **dừng tự nguyện**, **hết hạn**, **bị thu hồi**, **logout** và **phiên gốc hết hiệu lực**.
2. Thiết kế state machine để một impersonation đã kết thúc **không thể sống lại** qua refresh, tab cũ hoặc retry.
3. Khôi phục chính xác **actor gốc**, không kế thừa role, tenant, ACL hoặc token của target.
4. Kiểm soát session, cookie, access/refresh token, CSRF, cache, WebSocket, job nền và các request đang chạy.
5. Xử lý cạnh tranh giữa thao tác **stop** và action sử dụng quyền impersonation, đặc biệt tại lúc commit.
6. Thiết kế audit event, cảnh báo và quy trình kiểm tra/retest khi quyền bị lạm dụng sau khi kết thúc.
7. Viết triển khai mẫu TypeScript/SQL cùng ma trận kiểm thử những đường bypass.

## 2. Từ ngữ cần phân biệt

| Thuật ngữ | Nghĩa | Khi kết thúc cần làm gì? |
| --- | --- | --- |
| **Real actor / operator** | Người thực sự điều khiển phiên | Tiếp tục ghi nhận identity gốc, không đổi theo client |
| **Target / effective user** | Người có ngữ cảnh được impersonate | Ngừng dùng quyền target sau khi phiên kết thúc |
| **Base session** | Phiên đăng nhập của actor thật | Có thể được giữ và khôi phục nếu còn hợp lệ |
| **Impersonation session** | Phạm vi impersonation cụ thể có ID, tenant, thời hạn | Đánh dấu kết thúc hoặc vô hiệu, không tái kích hoạt |
| **Delegated/impersonation credential** | Credential biểu diễn quyền hoạt động trong impersonation | Hủy/khóa sử dụng theo revocation model |
| **Session version / security epoch** | Phiên bản dùng để phát hiện trạng thái cũ | Thay đổi khi stop và yêu cầu downstream kiểm tra |
| **PEP** | Điểm bắt buộc thực thi quyết định | Không cho thao tác dùng context đã kết thúc |
| **PDP/PIP** | Đánh giá policy và cung cấp thông tin đáng tin | Dùng status, role, tenant và thời điểm hiện hành |
| **Audit trail** | Bằng chứng ai đã bắt đầu/dừng/làm gì | Giữ actor thật, target, tenant, lý do và kết quả |

**Kết thúc impersonation không phải “logout target”.** Người được impersonate có thể đang dùng session riêng hợp lệ của chính họ; nhấn stop ở phiên support **không được đăng xuất toàn bộ thiết bị của khách hàng** trừ khi có một workflow bảo mật khác được phê duyệt.

### Phân biệt quyền trong phiên

```text
Base context:
  authenticatedActorId = support-17
  effectiveSubjectId   = support-17
  activeTenant         = tenant-support / scope được xác minh

Active impersonation:
  authenticatedActorId = support-17   (bất biến)
  effectiveSubjectId   = customer-42
  activeTenant         = T1           (đã kiểm tra)
  impersonationId      = IMP-91

Sau STOP:
  authenticatedActorId = support-17
  effectiveSubjectId   = support-17
  impersonationId      = null
  quyền/tenant         = tải và kiểm tra lại từ phiên gốc
```

Không dùng `effectiveSubjectId` để ghi đè `authenticatedActorId`. Mọi audit cho action khi impersonation hoạt động phải lưu được **cả hai**.

## 3. Những nguyên nhân làm impersonation chấm dứt

| Nguyên nhân | Tình huống | Định hướng xử lý |
| --- | --- | --- |
| **STOPPED** | Operator chọn “Kết thúc” | Thu hồi ngữ cảnh impersonation, quay về base session nếu còn hợp lệ |
| **EXPIRED** | Đến hạn giới hạn thời gian | Không tiếp tục quyền target, có thể yêu cầu khởi tạo mới |
| **REVOKED** | Admin/security thu hồi do rủi ro hoặc ticket đóng | Chặn ngay theo cam kết revocation và ghi nguồn lệnh |
| **BASE_SESSION_ENDED** | Phiên operator logout, bị revoke hoặc hết hạn | Không cho dùng quyền impersonation độc lập ngoài hợp đồng |
| **TARGET_STATE_CHANGED** | Target khóa tài khoản, chuyển tenant, mất eligibility | Kết thúc/không cho thực thi theo policy |
| **POLICY_CHANGED** | Điều kiện impersonation bị thắt chặt | Hủy/đánh giá lại theo policy và hiệu lực công bố |
| **INCIDENT_RESPONSE** | Phát hiện hành vi bất thường | Security có thể revoke và vô hiệu credential liên quan |

Trong database có thể chỉ cần các trạng thái `active`, `stopped`, `expired`, `revoked`; các nguyên nhân như `BASE_SESSION_ENDED` có thể lưu thành **reason code**. Quan trọng là **ngữ nghĩa được định nghĩa thống nhất**, không phải tên enum cụ thể.

Một kết thúc do timeout **không mặc định** giống operator chủ động stop: cần ghi đúng lý do để điều tra. Tuy nhiên, **cả hai không được tiếp tục cho phép thao tác** bằng ngữ cảnh target sau khi hết hiệu lực.

## 4. Những bất biến bắt buộc

```text
I1. Real actor identity:
    actorId phải được xác thực và lưu nguyên vẹn, không đến từ client.

I2. No use after stop:
    impersonation.status != active => không có PERMIT dựa trên impersonation.

I3. Target scope:
    impersonation chỉ cho target/tenant/action/resource được phê duyệt.

I4. No privilege carryover:
    sau stop, role/ACL/MFA/tenant của target không được tồn tại trong base context.

I5. No silent resume:
    refresh, back/forward, tab cũ, retry và token cũ không tái kích hoạt IMP đã kết thúc.

I6. Revocation authority:
    người stop/revoke phải có thẩm quyền theo action đó.

I7. In-flight operations:
    thao tác ghi nhạy cảm có precondition tại lúc thực thi/commit theo policy.

I8. Evidence:
    cả quyết định stop và kết quả revoke/cleanup được audit, không ghi bí mật.
```

**Không có `PERMIT` cuối hợp lệ từ subject–action–resource–context thì PEP không thực thi**, kể cả request mang một impersonation ID từng hợp lệ.

### Bất biến về khôi phục

```text
STOP(IMP-91) thành công
  => IMP-91 không còn là nguồn quyền
  => phiên gốc support-17 chỉ được sử dụng nếu authentication còn hợp lệ
  => nếu phiên gốc đã hết hiệu lực, yêu cầu đăng nhập lại
  => không bao giờ tự lấy role/identity từ body để "quay về"
```

Trong một mô hình có **nhiều tầng impersonation**, phải định nghĩa rõ “stop một tầng” hay “stop tất cả”. Đối với ứng dụng thông thường, một thiết kế đơn giản và dễ audit là **không cho nested impersonation** và stop luôn trở lại actor gốc; nếu thực sự hỗ trợ nested, mỗi tầng cần identity, scope, expiry và revocation độc lập.

## 5. State machine: không được chuyển từ STOPPED trở lại ACTIVE

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Bắt đầu đã được phê duyệt
    ACTIVE --> STOPPED: Operator stop
    ACTIVE --> EXPIRED: Hết thời hạn
    ACTIVE --> REVOKED: Admin/security revoke
    ACTIVE --> REVOKED: Base session không còn hợp lệ
    STOPPED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
```

Các trạng thái cuối **không được** có chuyển tiếp về `ACTIVE`. Nếu operator cần impersonate cùng target lần nữa, hệ thống phải tạo **một impersonation mới với ID mới, authorization mới và audit mới**.

| Trạng thái trước | Sự kiện | Trạng thái sau | Được dùng quyền target? |
| --- | --- | --- | --- |
| `ACTIVE` | Action đã được PDP cho phép và chưa stop | `ACTIVE` | Có thể, nếu đủ mọi điều kiện |
| `ACTIVE` | `STOP` hợp lệ | `STOPPED` | Không sau điểm hiệu lực được xác định |
| `ACTIVE` | Đến expiry | `EXPIRED` hoặc nhận diện hết hạn | Không |
| `ACTIVE` | Security revoke | `REVOKED` | Không |
| `STOPPED` | Retry `STOP` | `STOPPED` | Không; xử lý idempotent |
| `STOPPED` | Refresh/retry action | `STOPPED` | Không |
| `REVOKED` | Request chứa token cũ | `REVOKED` | Không |
| `EXPIRED` | Chỉnh đồng hồ client | `EXPIRED` | Không |

Ở các hệ thống dùng token tự chứa, một record `STOPPED` trong database **chỉ có tác dụng** nếu service thực sự kiểm tra trạng thái/revocation hoặc một cơ chế epoch đã được đồng bộ. Không thể chỉ đổi trạng thái trong DB rồi mặc nhiên khẳng định mọi service đã từ chối JWT cũ.

## 6. Stop khác logout, switch-user và refresh

| Hành động | Đối tượng tác động | Hành vi mong muốn |
| --- | --- | --- |
| **Stop impersonation** | Ngữ cảnh target đang được sử dụng | Vô hiệu quyền target, trở về actor gốc hợp lệ |
| **Logout base account** | Phiên đăng nhập operator | Đăng xuất operator; mọi impersonation con phụ thuộc phải vô hiệu |
| **Switch target** | Chuyển từ target A sang B | Stop/revoke A rồi cấp một IMP mới cho B theo policy |
| **Refresh session** | Làm mới credential hiện hành | Không được làm sống lại IMP đã stop |
| **Security revoke** | Thu hồi từ bên có thẩm quyền | Chặn quyền target dù operator chưa nhấn nút |
| **Target logout** | Phiên đăng nhập riêng của target | Tùy policy có ảnh hưởng đến IMP hay không; không tự đồng nhất |

**Sai lầm thường gặp:** API `POST /stop-impersonation` chỉ gán `session.userId = originalUserId` lấy từ request body. Cách này cho client quyết định identity của phiên và có thể tạo lỗ hổng nâng quyền. Actor gốc phải được gắn bất biến trong session/giao dịch bắt đầu impersonation và được xác minh bởi server.

### Khi base session đã hết hạn

Không được “khôi phục đăng nhập” bằng cách đặt cookie mới cho `actorId` cũ mà không có bằng chứng authentication. Stop cần ngừng quyền target; sau đó ứng dụng **chuyển operator về luồng đăng nhập lại** nếu phiên gốc không còn hợp lệ.

Không bắt người dùng làm MFA mới **chỉ để được dừng một phiên rủi ro**, trừ khi policy có lý do rõ; song có thể yêu cầu **step-up** trước khi operator quay lại sử dụng chức năng quản trị nhạy cảm.

## 7. Hai kiến trúc phiên thông dụng và cách kết thúc

### A. Một base session với impersonation overlay ở server

```text
Opaque cookie SID-BASE-7
  -> auth_sessions.actorId = support-17
  -> auth_sessions.activeImpersonationId = IMP-91
  -> impersonation_sessions[IMP-91] = ACTIVE, target=customer-42, tenant=T1
```

**Stop:** transaction kiểm tra actor, session và IMP; ghi `STOPPED`; xóa pointer `activeImpersonationId`; tăng `sessionVersion`; invalidation cache; lập audit/outbox. Cookie phiên gốc có thể được giữ hoặc rotate theo thiết kế, nhưng mọi middleware phải đọc trạng thái server đáng tin.

**Ưu điểm:** không cần chuyển token mang identity gốc sang frontend, dễ giữ actor gốc. **Rủi ro:** nếu một service tự tin dữ liệu cũ trong cache hoặc chỉ dựa cookie lúc request đến, có thể còn chặng sử dụng quyền target sau stop.

### B. Base session và một impersonation child session/credential

```text
Base session:  SID-BASE-7 (actor=support-17)
Child session: SID-IMP-91  (actor=support-17, effective=customer-42)
```

**Stop:** thu hồi child session/refresh credential, đánh dấu IMP terminal; dùng base session hợp lệ để tạo/tiếp tục ngữ cảnh actor thật, có thể rotate browser cookie và CSRF token. Tránh xuất **refresh token của base session** vào client để làm “vé quay về” không kiểm soát.

**Ưu điểm:** có thể hạn chế rõ vòng đời token target. **Rủi ro:** quản lý nhiều cookie, tab, credential và revocation khó hơn; cần ngăn việc cookie child còn được nhận bởi API sau stop.

Hai mô hình đều có thể an toàn nếu giữ đúng **identity provenance, hiệu lực quyền và revocation semantics**. Không thể kết luận kiểu nào tự an toàn hơn mà không xét hệ thống downstream.

## 8. UX khi kết thúc và thứ tự thao tác an toàn

Giao diện thường có banner rõ ràng:

> Đang thao tác với tư cách customer-42 (tenant T1). Người thực hiện: support-17. [Kết thúc impersonation]

Banner chỉ là tín hiệu UX, **không phải PEP**. Luồng stop:

```mermaid
flowchart TD
    A["Operator nhấn Kết thúc"] --> B["POST stop + CSRF nếu dùng cookie"]
    B --> C["Server xác thực actor và scope phiên"]
    C --> D["Lock/CAS: IMP ACTIVE thành STOPPED"]
    D --> E["Xóa active IMP pointer / đổi session epoch"]
    E --> F["Audit + outbox/invalidation"]
    F --> G{"Base session còn hợp lệ?"}
    G -->|Có| H["Trả trạng thái actor gốc, quyền tải lại"]
    G -->|Không| I["Yêu cầu đăng nhập lại"]
    H --> J["Client xóa state/cache target, reload"]
    I --> J
```

Thứ tự thiết yếu: **server xác nhận stop trước**, sau đó giao diện mới báo “đã thoát”. Nếu gọi stop thất bại, UI không nên giả vờ ngữ cảnh đã kết thúc; có thể khóa thao tác nhạy cảm và yêu cầu thử lại hoặc đăng xuất hoàn toàn. Trường hợp mất mạng, client không thể kết luận server đã commit hay chưa: dùng retry idempotent và trạng thái từ server.

### Không làm nhầm lẫn button “Đóng”

Đóng popup, tab hoặc browser **không phải bằng chứng stop** trừ khi hệ thống có cơ chế khác đáng tin. Không dựa vào `beforeunload` hay beacon client để bảo đảm thu hồi. **Expiry ở server** phải giới hạn vòng đời ngay cả khi người dùng rời trang đột ngột.

## 9. API stop cần authorization riêng

Endpoint minh họa:

```http
POST /api/impersonations/current/stop
Cookie: session=<opaque_session>
X-CSRF-Token: <validated_value>

{}
```

`POST` là lựa chọn phù hợp cho thay đổi trạng thái; không dùng `GET` làm thao tác stop có side effect. Body thường không cần `actorId`, `originalUserId`, `targetUserId`, `tenantId` hay `newRole`: tất cả được lấy từ session và grant có thẩm quyền.

### Ai được dừng?

| Người gọi | Có thể dừng không? | Điều kiện |
| --- | --- | --- |
| Actor thật của IMP | Có | Phiên gốc hoặc cơ chế stop đã xác minh |
| Security admin | Có thể revoke | Action quản trị riêng, phạm vi và audit |
| Target đang được impersonate | Không mặc nhiên dùng endpoint stop của operator | Có thể có workflow yêu cầu chấm dứt hoặc cảnh báo riêng |
| User ở tenant khác | Không | Không được đổi session/IMP người khác |
| Caller nắm ID IMP nhưng không có credential | Không | ID không phải credential |
| Job/service account | Chỉ theo chính sách riêng | Workload identity có quyền revoke/stop cụ thể |

Stop nên **idempotent**: retry hợp lệ sau khi IMP đã terminal không kích hoạt lại, không tạo session target mới, và có thể trả trạng thái cuối đã biết. Một caller không có quyền **không được dùng cơ chế idempotent để đọc trạng thái IMP của người khác**.

## 10. CSRF, session fixation và bảo vệ cookie

Nếu API dùng browser cookie tự động gửi credential, thao tác stop hoặc các thao tác trong impersonation cần kiểm soát **CSRF** theo kiến trúc ứng dụng: token anti-CSRF, SameSite, Origin/Referer validation khi phù hợp và chính sách cookie.

Các thuộc tính cookie có ích khi phù hợp môi trường:

```text
Secure      -- chỉ truyền qua HTTPS
HttpOnly    -- JavaScript không đọc session cookie
SameSite    -- bổ trợ hạn chế gửi cookie cross-site
Path/Domain -- phạm vi cookie tối thiểu cần thiết
```

**SameSite không phải giải pháp CSRF duy nhất** và **CORS không phải authorization**. Ngoài ra:

- Không đưa `baseSessionToken` hoặc `originalActorToken` vào URL/localStorage chỉ để tiện quay về.
- Khi đổi mode, cần chống **session fixation** và kiểm tra session binding; có thể rotate session ID/token nếu threat model yêu cầu.
- Không cho frontend thay `actorId` trong JWT/custom header và xem đó là stop.
- Không để cookie/path của impersonation và base session lẫn nhau rồi route chọn sai identity.
- Với token dài hạn, phải có refresh token rotation/revocation và chính sách giới hạn đối tượng.

**Quay lại actor thật không đồng nghĩa “cấp mới các quyền quản trị”**: role và MFA freshness của actor phải được kiểm tra lại theo thời điểm hiện hành.

## 11. Stop, expiry và revocation trong môi trường token

| Credential hoặc trạng thái | Khi stop cần xử lý |
| --- | --- |
| Opaque server session | Đánh dấu terminal/clear pointer trong store có thẩm quyền |
| JWT access token tự chứa | Dùng check session status/epoch, introspection hoặc TTL rất ngắn với giới hạn đã chấp thuận |
| Refresh token của impersonation | Thu hồi để không phát access token mới |
| Token exchange downstream | Thu hồi/scope theo grant hoặc session gốc, ngăn refresh ngoài hiệu lực |
| Decision cache | Invalidate theo impersonation ID/epoch/actor/tenant |
| Object/response cache | Không trả dữ liệu target cho base actor sau stop |
| WebSocket/SSE session | Đóng hoặc reauthorize subscription và quyền gửi event |
| Worker/job đã enqueue | Theo policy, tái kiểm tra quyền khi chạy hoặc dùng capability đã được duyệt |

**Lưu ý về JWT:** Một JWT đã ký và chưa hết `exp` có thể tiếp tục được verifier chấp nhận nếu verifier chỉ xem signature/expiry. Muốn bảo đảm “stop có hiệu lực ngay”, cần cơ chế **revocation được downstream thực thi**, chẳng hạn kiểm tra server-side session/epoch ở mỗi request nhạy cảm. Nếu chỉ dùng short-lived token, phải **công bố giới hạn độ trễ thu hồi**, không hứa immediate revocation.

### Thu hồi theo scope, không xóa phiên khách hàng

Vô hiệu credential do phiên `IMP-91` phát sinh; **không** thu hồi token đăng nhập độc lập của `customer-42`. Nếu một credential có audience phục vụ nhiều tenant hoặc được cấp sai scope, đó có thể là vấn đề kiến trúc cần điều tra và xử lý rộng hơn, không phải quyền stop tùy tiện của operator.

## 12. Race condition: stop và một action đang chạy

Một request có thể đã được phép lúc impersonation còn active nhưng chưa hoàn tất khi operator stop:

```mermaid
sequenceDiagram
    actor O as Support operator
    participant API as API / PEP
    participant PDP as PDP / Session store
    participant DB as Database
    O->>API: PATCH customer-42/profile (IMP-91)
    API->>PDP: Kiểm tra IMP-91 ACTIVE
    PDP-->>API: PERMIT tại version 8
    O->>API: POST /impersonations/current/stop
    API->>PDP: STOP và tăng phiên bản
    PDP-->>API: IMP-91 STOPPED, version 9
    API->>DB: PATCH cũ với precondition session version
    DB-->>API: Không khớp / bị từ chối theo policy
```

**Không có giải pháp tổng quát đảm bảo hủy mọi thao tác đã hoàn thành trước stop.** Phải định nghĩa **điểm tuyến tính hóa** (*linearization point*) của stop và điều gì xảy ra với request đang chạy:

1. **Chính sách strict:** tác vụ ghi/nhạy cảm phải kiểm tra trạng thái IMP và phiên bản ngay tại lúc commit; nếu stop đã thắng, không được ghi.
2. **Chính sách request snapshot:** request đã được phép trước stop có thể hoàn tất; phải ghi rõ độ trễ, loại thao tác và chấp thuận rủi ro. Không tự gọi đây là thu hồi tức thời.
3. **Tác vụ phân tán:** cần cơ chế consistency qua service và worker; transaction tại API **không tự khóa** một service khác.

Nếu muốn stop và write không thể cùng vượt ranh giới, cả hai cần dùng **chung điểm serialization/fencing đáng tin**. Việc chỉ gửi tín hiệu “cancel” tới client không ngăn một request đã tới server thay đổi dữ liệu.

## 13. Dữ liệu cần lưu để stop được kiểm chứng

Không nên cất duy nhất hai trường `isImpersonating=true` và `originalUserId` trong cookie mà client có thể sửa. Một mô hình server-side có thể là:

```ts
type BaseSession = {
  id: string;
  actorId: string;                // Không bao giờ đổi thành targetId.
  activeImpersonationId: string | null;
  status: "active" | "revoked";
  expiresAtUtc: string;
  sessionVersion: number;
};

type ImpersonationSession = {
  id: string;
  baseSessionId: string;
  actorId: string;
  targetId: string;
  tenantId: string;
  status: "active" | "stopped" | "expired" | "revoked";
  reasonCode: string | null;
  startedAtUtc: string;
  expiresAtUtc: string;
  endedAtUtc: string | null;
  version: number;
  approvalId: string;
  supportTicketId: string;
  policyVersion: string;
};
```

Mã kiểu dữ liệu chỉ để minh họa; trong thực tế cần **schema validation tại runtime**, index, unique constraint, kiểm tra parent session, retention và quản trị phiên. Một `ImpersonationSession` đã `stopped` không được đổi lại `active` dù server đang retry.

### Những khóa quan trọng

| Khóa/thuộc tính | Mục tiêu |
| --- | --- |
| `baseSessionId` | Chỉ rõ IMP thuộc phiên actor gốc nào |
| `actorId` ở cả hai record | Phát hiện ghép nhầm phiên của người khác |
| `targetId` | Nhận biết người được mô phỏng, phục vụ policy/audit |
| `tenantId` | Giới hạn không gian dữ liệu và quyền |
| `activeImpersonationId` ở base | Không cho một base session âm thầm đồng thời ở nhiều target |
| `version`/`sessionVersion` | Fencing request cũ và phát hiện thay đổi cạnh tranh |
| `status`, `endedAtUtc`, `reasonCode` | Kết quả terminal không thể hồi sinh |
| `expiresAtUtc` | Hết hạn theo clock của server |
| `supportTicketId`, `approvalId` | Truy nguyên lý do nghiệp vụ, không phải chứng cứ duy nhất cho permission |

### Quản lý bản ghi lịch sử

Không nên xóa toàn bộ bản ghi IMP ngay khi stop nếu audit cần chứng minh ai đã làm gì. Thay vào đó có thể giữ **bản ghi terminal được phân quyền truy cập**, với chính sách retention. Việc xóa/ẩn thông tin sau thời hạn lưu trữ phải tuân theo quy định nội bộ; không để “lưu audit” trở thành lý do ghi vĩnh viễn token hoặc dữ liệu khách hàng.

## 14. TypeScript: stop trong một transaction ở server

Đoạn sau là **pseudocode TypeScript** cho kiến trúc *base session + server-side overlay*. Nó giả định framework có cookie phiên opaque, chống CSRF và repository giao dịch. Những hàm như `lockById`, `appendOutbox` là adapter cần triển khai, không phải API thư viện dựng sẵn.

```ts
type StopResult = {
  mode: "base";
  actorId: string;
  sessionVersion: number;
  stopOutcome: "stopped" | "already-in-base";
};

async function stopCurrentImpersonation(
  request: Request,
): Promise<StopResult> {
  // Lấy actor và session từ authentication; không nhận actor từ body.
  const principal = await requireAuthenticatedBaseSession(request);
  await verifyCsrfForCookieWrite(request, principal.sessionId);
  // Chuỗi ISO UTC canonical cùng độ chính xác, từ clock server đáng tin.
  // Production nên dùng kiểu instant/timestamp và validate định dạng.
  const now = trustedServerNowUtcIso();

  const result = await db.transaction(async tx => {
    // Mọi thao tác thay đổi mode của một base session dùng cùng row lock.
    const base = await tx.authSessions.lockById(principal.sessionId);
    if (!base || base.actorId !== principal.actorId ||
        base.status !== "active" ||
        base.expiresAtUtc <= now) {
      throw new SessionInvalidError();
    }

    if (base.activeImpersonationId === null) {
      return {
        mode: "base" as const,
        actorId: base.actorId,
        sessionVersion: base.sessionVersion,
        stopOutcome: "already-in-base" as const,
      };
    }

    const imp = await tx.impersonations.lockById(
      base.activeImpersonationId
    );
    if (!imp || imp.baseSessionId !== base.id ||
        imp.actorId !== base.actorId) {
      throw new SecurityIntegrityError("impersonation-session-mismatch");
    }

    if (imp.status === "active") {
      await tx.impersonations.markStopped({
        impersonationId: imp.id,
        expectedVersion: imp.version,
        endedAtUtc: now,
        reasonCode: "operator-stop",
      });
    } else if (!["stopped", "expired", "revoked"].includes(imp.status)) {
      throw new SecurityIntegrityError("invalid-impersonation-state");
    }

    const nextVersion = base.sessionVersion + 1;
    await tx.authSessions.clearActiveImpersonation({
      sessionId: base.id,
      expectedImpersonationId: imp.id,
      nextSessionVersion: nextVersion,
    });

    // Nếu audit/outbox là yêu cầu bền vững, ghi trong CÙNG transaction.
    await tx.auditOutbox.append({
      type: "impersonation.ended",
      actorId: base.actorId,
      targetId: imp.targetId,
      tenantId: imp.tenantId,
      impersonationId: imp.id,
      reasonCode: imp.status === "active"
        ? "operator-stop"
        : "terminal-session-cleanup",
      sessionVersion: nextVersion,
      occurredAtUtc: now,
    });

    return {
      mode: "base" as const,
      actorId: base.actorId,
      sessionVersion: nextVersion,
      stopOutcome: "stopped" as const,
    };
  });

  // Outbox consumer xử lý cache invalidation, socket disconnect, telemetry.
  // Nếu cleanup bất đồng bộ chưa xong, KHÔNG được ngầm coi nó đã hoàn tất.
  try {
    await tryPublishSessionInvalidationBestEffort({
      sessionId: principal.sessionId,
      sessionVersion: result.sessionVersion,
    });
  } catch {
    // Stop đã commit: outbox bền vững sẽ retry invalidation.
    // Không hồi sinh IMP hay tuyên bố downstream đã áp dụng xong.
  }
  return result;
}
```

**Điều kiện để ví dụ an toàn:**

1. `requireAuthenticatedBaseSession` phải chứng minh actor gốc từ **credential đáng tin cậy**. Trong overlay model, session cookie vẫn trỏ đến base record nhưng middleware xử lý mode theo pointer có thẩm quyền.
2. `markStopped` và `clearActiveImpersonation` phải **kiểm tra số hàng cập nhật**, không được báo thành công khi CAS thất bại.
3. Lock base session và IMP phải được dùng thống nhất với các transaction start/stop/revoke, tránh tranh chấp hoặc deadlock.
4. Database commit phải đi trước việc báo “stop thành công”; outbox cần xử lý retry/idempotency.
5. `tryPublishSessionInvalidationBestEffort` chỉ là **đẩy tín hiệu nhanh**. Nếu service downstream không kiểm tra session epoch, tín hiệu có thể trễ và không đạt yêu cầu thu hồi ngay.
6. `now` là giờ server; ví dụ giả định cả `expiresAtUtc` và `now` đều là **chuỗi ISO UTC canonical có cùng độ chính xác**, đã được validate nên phép so sánh từ điển phản ánh thứ tự thời gian. Trong production nên dùng kiểu instant/timestamp hoặc so sánh trong database để tránh khác biệt định dạng/clock.
7. Không nên cấp tự động `admin` hoặc `mfaVerified=true` khi quay lại base; mọi quyền của actor gốc phải được tải/xác minh lại.

### Tại sao stop không nên phụ thuộc target user còn đăng nhập?

Stop là hành động **rút quyền impersonation** của operator. Nó phải được thực hiện dựa trên quan hệ base–IMP và thẩm quyền thực của actor, không cần “login thay target” còn hoạt động. Nếu target đã bị khóa, đó càng là lý do để không tiếp tục quyền target; không lấy việc target authentication thất bại làm cớ giữ IMP active.

## 15. SQL: ghi trạng thái terminal và xóa pointer nguyên tử

Với PostgreSQL, có thể thiết kế một schema tối thiểu:

```sql
CREATE TABLE auth_sessions (
  id TEXT PRIMARY KEY,
  actor_id TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('active', 'revoked')),
  expires_at TIMESTAMPTZ NOT NULL,
  active_impersonation_id TEXT,
  session_version BIGINT NOT NULL DEFAULT 1
);

CREATE TABLE impersonation_sessions (
  id TEXT PRIMARY KEY,
  base_session_id TEXT NOT NULL REFERENCES auth_sessions(id),
  actor_id TEXT NOT NULL,
  target_id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  status TEXT NOT NULL CHECK (
    status IN ('active', 'stopped', 'expired', 'revoked')
  ),
  started_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  ended_at TIMESTAMPTZ,
  version BIGINT NOT NULL DEFAULT 1,
  CHECK (started_at < expires_at),
  CHECK (
    (status = 'active' AND ended_at IS NULL)
    OR (status <> 'active' AND ended_at IS NOT NULL)
  )
);

-- Với sản phẩm chỉ cho mỗi base session một IMP active, có thể cần
-- constraint/transaction logic chặn hai IMP cùng active trên một base.
```

DDL **rút gọn**, chưa gồm unique/index đầy đủ, foreign key ghép actor, constraint tránh pointer tới IMP khác session, policy RLS, audit table hay trigger. App phải bảo vệ những bất biến này bằng constraints/transaction và kiểm thử.

### Transaction stop

```sql
BEGIN;

-- 1. Lock base session; actor_id từ authentication đáng tin.
SELECT id, actor_id, active_impersonation_id, session_version
FROM auth_sessions
WHERE id = :verified_base_session_id
  AND actor_id = :verified_actor_id
  AND status = 'active'
  AND expires_at > CURRENT_TIMESTAMP
FOR UPDATE;

-- Nếu không có row -> không được phục hồi login, dừng với lỗi.
-- Nếu active_impersonation_id IS NULL -> idempotent no-op.
-- Nếu có IMP, lock IMP theo pointer đã đọc từ DB:
SELECT id, base_session_id, actor_id, status, version
FROM impersonation_sessions
WHERE id = :active_impersonation_id
  AND base_session_id = :verified_base_session_id
  AND actor_id = :verified_actor_id
FOR UPDATE;

-- 2. Khi status='active', thực hiện và bắt buộc ROW_COUNT = 1.
UPDATE impersonation_sessions
SET status = 'stopped',
    ended_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :active_impersonation_id
  AND base_session_id = :verified_base_session_id
  AND actor_id = :verified_actor_id
  AND status = 'active'
  AND version = :expected_impersonation_version;

-- 3. Chỉ khi cập nhật hợp lệ (hoặc record đã terminal theo policy),
--    xóa pointer và tăng epoch; ROW_COUNT phải = 1.
UPDATE auth_sessions
SET active_impersonation_id = NULL,
    session_version = session_version + 1
WHERE id = :verified_base_session_id
  AND actor_id = :verified_actor_id
  AND active_impersonation_id = :active_impersonation_id
  AND session_version = :expected_base_version;

-- 4. Ghi audit/outbox trong transaction theo yêu cầu của tổ chức.
-- Nếu bất kỳ bước nào sai -> ROLLBACK, không commit nửa vời.
COMMIT;
```

Các comment `ROW_COUNT` là **nghĩa vụ kiểm tra trong application transaction** chứ không phải mệnh đề SQL tự động assert; đoạn script không nên chạy nguyên xi mà bỏ phần kiểm tra. Không thực hiện bước `UPDATE` stop nếu IMP đã terminal; cần nhánh idempotent riêng. Nếu base pointer sai hoặc record IMP không khớp actor, phải coi là **integrity failure**, không tự chọn target khác.

### Database transaction bảo vệ được gì?

Nếu start/stop và các action ghi đều dùng cùng base-session lock trong cùng database, có thể xác định thứ tự hiệu lực. Nhưng **một UPDATE session ở DB A không thể tức thì chặn write đã được service B thực thi ở DB B**. Để đáp ứng cam kết revocation mạnh xuyên dịch vụ, cần thiết kế thêm fencing token, introspection hay một nguồn cấp phép đồng bộ có thẩm quyền.

## 16. Chặn request cũ ở lúc sử dụng quyền

Một API cập nhật dữ liệu trong lúc impersonation cần bảo đảm **kết quả PDP còn phù hợp tại điểm ghi**:

```text
BEGIN transaction
  -> lock/read base session với sessionVersion dự kiến
  -> lock/read IMP; xác minh status=ACTIVE, chưa expiry
  -> xác minh actor/target/tenant/action/object/context
  -> lock object và kiểm state/version/field policy
  -> update object + audit/outbox
COMMIT
```

Ví dụ một lớp bảo vệ ở cùng database:

```sql
BEGIN;

-- Stop dùng FOR UPDATE lên base; write dùng FOR SHARE
-- để hai thao tác không vượt nhau trong cùng transaction.
SELECT s.id, i.id
FROM auth_sessions AS s
JOIN impersonation_sessions AS i
  ON i.id = s.active_impersonation_id
 AND i.base_session_id = s.id
 AND i.actor_id = s.actor_id
WHERE s.id = :verified_base_session_id
  AND s.actor_id = :verified_actor_id
  AND s.status = 'active'
  AND s.expires_at > CURRENT_TIMESTAMP
  AND s.session_version = :seen_session_version
  AND i.id = :impersonation_id
  AND i.status = 'active'
  AND i.expires_at > CURRENT_TIMESTAMP
  AND i.tenant_id = :verified_target_tenant_id
  AND i.target_id = :target_user_id
FOR SHARE OF s, i;

-- Nếu không có row -> ROLLBACK, không thực thi.
-- Sau đó vẫn phải đánh giá permission + owner/tenant/field/object state.
UPDATE customer_profiles
SET display_name = :validated_name,
    version = version + 1
WHERE tenant_id = :verified_target_tenant_id
  AND id = :target_user_id
  AND version = :expected_profile_version
RETURNING id, version;

-- 0 row hoặc policy bổ sung không thỏa -> ROLLBACK.
COMMIT;
```

Ở đây câu `SELECT ... FOR SHARE` chỉ **giữ khóa phiên cho đến commit**; không chứng minh actor có quyền sửa profile. Phải có PEP/PDP đầy đủ và cùng transaction. Mọi đường cập nhật nhạy cảm muốn bảo đảm tính tuyến tính hóa với stop phải dùng **quy tắc khóa/phiên bản tương thích**. Nếu handler chạy ở database khác, không thể dựa vào lock trên để tuyên bố an toàn; cần cơ chế revocation/fencing liên dịch vụ.

### Khi action đã commit trước stop

Không thể đảo ngược hành động đã commit chỉ bằng stop; nếu tác vụ gửi email, cấp role hoặc chuyển tiền, phải có quy trình nghiệp vụ riêng cho hủy/đối soát. Log cần ghi **thời điểm quyết định**, **thời điểm commit** và **thời điểm stop**. Không sửa audit để giả rằng action đã không xảy ra.

## 17. Cache, tenant context và permission contamination

Sau stop, nguy cơ lớn là **quyền target còn sót trong bộ nhớ hoặc cache**:

| Nơi lưu | Sai sót có thể xảy ra | Kiểm soát |
| --- | --- | --- |
| Session middleware | Giữ `effectiveSubject=customer-42` trong cache | Kiểm `sessionVersion`/status ở nguồn phù hợp |
| PDP decision cache | `PERMIT` từ IMP-91 dùng cho base actor | Key theo actor, effective subject, IMP, tenant, action, resource, policy/context |
| User profile cache | Profile target hiển thị như actor gốc | Cache partition theo identity/mode, purge khi stop |
| Tenant resolver | Giữ `T1` của target | Resolve lại tenant actor gốc |
| Feature flags/entitlements | Role target thành role của support | Tải lại permissions, không merge |
| Shared API/CDN cache | Response target trả cho actor gốc | Private/no-store hoặc partition quyền chính xác |
| Object/GraphQL cache | Entity target vẫn được dùng sau đổi mode | Clear/segregate normalized cache theo session context |
| Client local state | Form cũ còn dữ liệu/customer IDs | Reset sensitive state, tránh submit sau stop |

**Xóa cache của frontend là lớp bảo vệ riêng tư/UX, không thay enforcement ở server.** Ngay cả khi UI đã xóa toàn bộ state, một token cũ vẫn có thể bị dùng trực tiếp nếu backend không áp revocation.

### Quy tắc đối với cache permission

```text
DecisionCacheKey = hash(
  actorId,
  effectiveSubjectId,
  impersonationId,
  sessionVersion,
  verifiedTenantId,
  action,
  resourceId,
  resourceVersion,
  policyVersion,
  relevantContext
)
```

Đây là **công thức khái niệm**; key production phụ thuộc policy và data model. Khi stop, session epoch đổi nên `PERMIT` cũ không được reuse. Mọi access không thể xác minh epoch/expiry nếu policy yêu cầu phải **không được sử dụng cache để cấp quyền**.

## 18. Nhiều tab, WebSocket, SSE và phiên thời gian thực

Trong trình duyệt, nhiều tab có thể đang dùng cùng base session:

```text
Tab A: trang khách hàng đang impersonate.
Tab B: trang khác vẫn mở dữ liệu customer.
Tab C: support dashboard hoặc WebSocket subscription.
```

Nếu Tab A stop, Tab B và C phải **ngừng được dùng quyền target**, không chỉ đổi banner ở Tab A.

### Quy tắc đề xuất

1. **Server là nguồn chân lý:** mỗi request/operation nhạy cảm phải phụ thuộc status/epoch có thẩm quyền.
2. **Thông báo cho các tab:** `BroadcastChannel` hoặc sự kiện ứng dụng có thể giúp cập nhật UI, nhưng không phải kênh bảo mật duy nhất.
3. **Đóng/re-authorize WebSocket:** việc đã xác thực lúc mở kết nối không cấp quyền gửi message vĩnh viễn.
4. **SSE/subscriptions:** ngừng stream dữ liệu target khi IMP terminal; xử lý sự kiện đã đệm theo policy.
5. **Tab cũ submit form:** API phải chặn credential/epoch cũ; không nhận `userId` từ hidden input.
6. **Back/forward cache:** điều hướng lại trang cũ không làm IMP active; kiểm tra trạng thái trước khi thao tác.
7. **Nhiều thiết bị:** nếu IMP được ràng buộc một base session thì stop chỉ chấm dứt IMP đó; các phiên khác là phạm vi revoke riêng.

Việc tab khác có thể còn hiển thị **dữ liệu đã tải trước đó** là rủi ro hiển thị/local retention; không thể thu hồi bytes đã gửi đến client. Có thể xóa state, đóng view, `Cache-Control: no-store` khi thích hợp và giới hạn dữ liệu theo mục đích, nhưng không coi chúng là bằng chứng đã “xóa mọi bản sao”.

## 19. Background job và thao tác bất đồng bộ

Một request trong IMP có thể enqueue job; worker chạy **sau khi IMP đã stop**:

```text
10:09:59  IMP-91 ACTIVE, operator tạo job export R42.
10:10:00  Operator STOP; IMP-91 thành STOPPED.
10:10:05  Worker nhận job.
```

Có ít nhất hai mô hình nghiệp vụ cần phân biệt:

| Mô hình | Hành vi sau stop | Điều kiện bảo mật |
| --- | --- | --- |
| **Authorize-at-use** | Job bị chặn nếu cần IMP active lúc chạy | Worker xác minh actor/IMP/tenant/action/resource lúc thực thi |
| **Delegated capability được duyệt** | Job có thể hoàn tất theo quyền độc lập đã cấp | Capability có scope, audience, expiry, approval và revocation policy tường minh |

Không nên giữ một cờ `{authorized:true}` trong payload rồi để worker đọc dữ liệu đa tenant bằng service account rộng. **Impersonation token và quyền nền của worker không tự hợp thành một grant hợp lệ**.

### Job envelope minh họa

```json
{
  "jobId": "JOB-61",
  "jobType": "report.export",
  "requestedByActorId": "support-17",
  "effectiveSubjectId": "customer-42",
  "impersonationId": "IMP-91",
  "verifiedTenantId": "T1",
  "resourceId": "R42",
  "requestedAction": "report:export",
  "requestId": "req-615"
}
```

Payload là **metadata**, không phải quyền. Worker phải xác minh nguồn message và policy; có thể cần capability riêng được phát bởi service có thẩm quyền, hoặc check IMP còn active lúc sử dụng. Nếu file export đã tạo trước stop nhưng chưa gửi, cần xét **thời điểm công bố file** và signed URL theo chính sách, không chỉ thời điểm tạo job.

### Cancel không đồng nghĩa revoke

Queue có thể không xóa được job đã được consumer nhận. Gửi `cancel` là **best-effort operation**; PEP tại worker và resource service vẫn phải áp quy tắc authorization/epoch, hoặc việc dừng impersonation không đạt mục tiêu bảo mật.

## 20. Audit: ghi ai kết thúc, vì sao và những gì thật sự hoàn tất

Một audit event cho **lệnh stop** cần phân biệt với event **xác nhận hết hiệu lực quyền ở downstream**. Ví dụ:

```json
{
  "event": "security.impersonation_ended",
  "requestId": "req-620",
  "impersonationId": "IMP-91",
  "realActorId": "support-17",
  "effectiveSubjectIdBeforeStop": "customer-42",
  "targetTenantId": "T1",
  "terminationReason": "operator-stop",
  "priorState": "active",
  "newState": "stopped",
  "sessionEpochBefore": 8,
  "sessionEpochAfter": 9,
  "policyVersion": "support-impersonation-v5",
  "decision": "PERMIT",
  "commitResult": "SESSION_TERMINATED",
  "downstreamInvalidation": "PENDING"
}
```

Với event khác khi invalidation hoàn thành:

```json
{
  "event": "security.impersonation_invalidation_ack",
  "impersonationId": "IMP-91",
  "sessionEpoch": 9,
  "service": "report-export-api",
  "result": "APPLIED",
  "correlationId": "req-620"
}
```

Đây là **schema minh họa**; hệ thống thực tế phải quyết định mức logging, tránh dữ liệu nhạy cảm và quy tắc bảo vệ bản ghi. **Không tự ghi `downstreamInvalidation=COMPLETED`** ngay khi chỉ commit stop vào database nếu còn service chưa xác nhận áp revocation.

### Các sự kiện cần liên kết

| Sự kiện | Ý nghĩa | Dữ liệu quan trọng |
| --- | --- | --- |
| `impersonation.started` | Phiên được bắt đầu | Actor, target, tenant, purpose, approval, expiry |
| `impersonation.action_decision` | Một action khi đang impersonate | Actor thật, effective subject, action, object, IMP, decision |
| `impersonation.ended` | Stop tự nguyện đã commit | Ai stop, phiên nào, terminal state, epoch |
| `impersonation.expired` | Hết hạn theo clock | IMP, thời điểm, actor, target, policy |
| `impersonation.revoked` | Security/admin thu hồi | Actor thu hồi, lý do, scope, approval |
| `impersonation.invalidation_ack` | Service áp revocation | Service, epoch/version, kết quả |
| `impersonation.post_stop_attempt` | Thử tiếp tục dùng credential cũ | IMP, actor, action, reason code; không log secret |
| `impersonation.job_outcome` | Job hoàn tất/hủy sau stop | Job ID, policy, result, hiệu lực |

Không ghi password, session cookie, refresh token, bearer credential, MFA secret, nội dung khách hàng hoặc signed URL vào log. ID nội bộ có thể cần phân quyền vì cũng có thể tiết lộ thông tin tenant.

### Tiêu chí audit đạt

**Một stop event chỉ chứng minh một thao tác được ghi nhận**, không tự chứng minh mọi đường quyền đã bị đóng. Cần có bằng chứng rằng API/service không cấp `PERMIT` từ IMP terminal, và nếu có yêu cầu về thu hồi tức thời thì các service downstream thực thi epoch hoặc xác nhận invalidation đúng giới hạn.

## 21. Bảng lỗi triển khai thường gặp

| Anti-pattern | Rủi ro | Cách khắc phục |
| --- | --- | --- |
| Chỉ đổi banner từ target sang actor gốc | Token target vẫn được dùng | Stop server-side có trạng thái terminal |
| Dùng `originalUserId` từ client để quay về | Giả mạo principal / session fixation | Actor gốc bất biến trong base session |
| Xóa toàn bộ actor session để stop nhưng lại auto-login | Hồi sinh authentication không hợp lệ | Revalidate base; nếu hết hạn thì login lại |
| Stop target bằng cách logout mọi device target | Ảnh hưởng khách hàng ngoài phạm vi | Revoke đúng impersonation credential |
| Để IMP `active` nhưng UI ẩn mode | Đường API phụ vẫn có quyền | Chuyển terminal + PEP kiểm status |
| Đổi DB status nhưng verifier chỉ kiểm JWT `exp` | Access token cũ vẫn được chấp nhận | Introspection/epoch/TTL được thiết kế rõ |
| `catch` lỗi revocation rồi cho `PERMIT` | Fail-open | Không có chứng cứ hợp lệ thì không dùng IMP |
| `GET /stop` tự thay mode | Side effect qua link/crawler | Dùng POST + CSRF phù hợp |
| Dùng cookie riêng không ràng buộc base session | Lắp ghép phiên sai actor | Kiểm parent, issuer/audience, actor |
| Tái dùng cache PDP của target sau stop | Quyền target dính vào actor gốc | Key theo context và epoch; invalidation |
| Stop ở Tab A nhưng Tab B vẫn gửi request | Bypass do UI chỉ đổi ở một tab | PEP server + reauthorize các tab/kết nối |
| WebSocket chỉ kiểm auth lúc handshake | Subscription target tiếp tục | Recheck mỗi action/scope, close/re-subscribe |
| Job cũ mang cờ `authorized=true` | Export sau stop bằng service quyền rộng | Authorize-at-use hoặc capability có policy riêng |
| Stop và write dùng kiểm tra không đồng bộ | Request cũ commit sau stop | Shared serialization/fencing/transaction |
| Stop thành công nhưng không audit | Không truy cứu được operator | Event terminal có actor thật, target, reason |
| Chỉ log `effectiveUserId` | Hành động bị nhầm là target tự làm | Log real actor và effective subject |
| Cleanup lỗi rồi báo `STOPPED` nhưng downstream vẫn cấp quyền | Cam kết thu hồi không đúng | Định nghĩa điểm hiệu lực và trạng thái invalidation |
| Retry stop tạo IMP mới | Phiên terminal được hồi sinh | Idempotent terminal; khởi tạo mới bằng flow riêng |
| Trả dữ liệu target ở error/debug response | Lộ thông tin sau khi dừng | Error sanitization, field-level filtering |
| Dùng `tenantId` của target làm tenant mặc định cho actor gốc | Chéo tenant/quyền | Resolve lại active tenant và membership gốc |

## 22. Ma trận kiểm thử kết thúc impersonation

Bộ test cần đủ **positive, negative, concurrency, failure-injection và UI/integration**. Mỗi trường hợp nên kiểm tra trạng thái terminal, quyền thực tế, request bytes, database, file và event tương ứng.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| IE01 | Actor support stop IMP active của chính mình | Terminal + clear pointer + actor gốc |
| IE02 | Bấm stop hai lần (retry sau network timeout) | Idempotent, không tái kích hoạt |
| IE03 | User khác biết IMP ID và thử stop | Không được quản lý phiên của người khác |
| IE04 | Client gửi `originalUserId=platform_admin` | Bỏ qua/từ chối field; không đổi actor |
| IE05 | Base session hết hạn khi stop | Không tự phục hồi login; quyền IMP không dùng được |
| IE06 | IMP đã hết hạn, UI chưa cập nhật | Backend không cấp quyền target |
| IE07 | Security admin revoke IMP ở một phiên khác | Tất cả request dùng IMP đó bị chặn theo SLA |
| IE08 | Stop trong khi target account bị khóa | Không làm sống quyền target; kết thúc đúng |
| IE09 | Actor gốc mất role admin trong thời gian impersonate | Quay về actor nhưng không giữ quyền admin cũ |
| IE10 | Actor có MFA cũ quá hạn khi quay về | Chức năng nhạy cảm yêu cầu step-up nếu policy cần |
| IE11 | Target thuộc T1, actor gốc có tenant scope khác | Không giữ T1 như quyền actor gốc |
| IE12 | Actor stop IMP tại T1 rồi thử đọc object T1 bằng quyền target | `DENY` nếu base không có quyền |
| IE13 | Stop không làm logout phiên riêng của target | Target vẫn đăng nhập độc lập |
| IE14 | Cookie IMP cũ được dùng sau stop | Không cấp quyền target |
| IE15 | JWT cũ còn hạn `exp` nhưng IMP stopped | Downstream kiểm epoch/revocation và từ chối theo policy |
| IE16 | Refresh token của IMP dùng sau stop | Không phát access token mới |
| IE17 | Token của base session bị revoke | Không hồi phục bằng ID actor đã lưu |
| IE18 | CSRF giả gọi endpoint stop từ site khác | Chặn theo mô hình browser phù hợp |
| IE19 | Request GET tới stop URL | Không đổi trạng thái |
| IE20 | Session ID/IMP ID sai ghép parent | Không stop nhầm phiên; báo integrity error |
| IE21 | `sessionVersion` stale | Không dùng context cũ sau stop |
| IE22 | Hai request stop đồng thời | Chỉ một state transition, không double-side-effect trái phép |
| IE23 | Stop và thao tác edit cùng chạy, stop lock trước | Edit không commit theo chính sách strict |
| IE24 | Edit commit hoàn tất trước stop | Audit phản ánh đúng thứ tự, không giả rollback |
| IE25 | Stop và start IMP mới xảy ra cạnh tranh | Không có hai pointer/phiên active trái policy |
| IE26 | Tab A stop, Tab B submit form target | Backend từ chối quyền IMP cũ |
| IE27 | Tab cũ mở lại từ browser bfcache | Không tái kích hoạt IMP |
| IE28 | WebSocket đã handshake vẫn gửi mutation sau stop | Message bị từ chối hoặc socket đóng |
| IE29 | SSE subscription cũ gửi thêm event target | Không tiếp tục công bố ngoài cửa sổ đã duyệt |
| IE30 | Cache PDP trả `PERMIT` cũ sau epoch tăng | Không reuse quyết định sai |
| IE31 | Response cache của target dùng lại cho base actor | Không trả dữ liệu target ngoài quyền |
| IE32 | API list/search/GraphQL sử dụng context cũ | Không truy cập object/field của target |
| IE33 | Queue có job tạo trước stop, chạy sau stop | Theo authorize-at-use thì job bị chặn |
| IE34 | Job có capability độc lập được phê duyệt | Chỉ chạy đúng scope/time/audience của capability |
| IE35 | Signed download URL được sinh từ IMP | Thời hạn/revocation theo policy; không cấp mới sau stop |
| IE36 | Export file đã tạo nhưng chưa công bố | Tái kiểm tra lúc công bố nếu policy yêu cầu |
| IE37 | Grant role từ request IMP cũ commit sau stop | Bị chặn nếu action yêu cầu live IMP at-use |
| IE38 | PIP timeout khi kiểm IMP status | Không fallback cho phép |
| IE39 | Session store trả IMP thiếu actor/tenant | Không chấp nhận context không toàn vẹn |
| IE40 | Policy version thay trong lúc impersonate | Áp chính sách hiệu lực đã được định nghĩa |
| IE41 | Outbox invalidation gửi trễ | Ghi trạng thái PENDING; đảm bảo enforcement theo SLA |
| IE42 | Invalidation gửi trùng | Consumer idempotent, không làm sống credential |
| IE43 | Logout actor khi IMP đang active | IMP phụ thuộc bị vô hiệu theo policy |
| IE44 | Target tự logout session riêng | Không tự tạo quyền hoặc stop sai phiên nếu policy không liên quan |
| IE45 | Audit stop chỉ ghi target, không actor gốc | Test phát hiện bằng chứng thiếu |
| IE46 | Audit `STOPPED` nhưng API đã mutate dữ liệu target sau stop | Phát hiện violation và điều tra |
| IE47 | Retry stop khi base đã ở mode bình thường | Không phục hồi IMP/target |
| IE48 | User T2 gọi stop với credential T1 khác actor | Không tác động chéo tenant/phiên |
| IE49 | Session cookie bị đổi/rotate lúc stop | Client dùng đúng cookie, không session fixation |
| IE50 | Stop thất bại do DB rollback | Không báo kết thúc thành công; session được đánh giá lại |

Ở IE03, “người khác” không có quyền stop. Nếu tổ chức cho security admin quyền **revoke** từ control plane, phải dùng action và audit riêng; không dùng đặc quyền admin làm cách vượt tất cả kiểm tra trên endpoint của operator.

### Những bất biến kiểm thử tự động

```text
IMP.status thuộc {STOPPED, EXPIRED, REVOKED}
  => Mọi action dựa vào quyền IMP đều không có PERMIT.

Stop thành công
  => activeImpersonationId không còn trỏ tới IMP đã stop.

actorId trước / trong / sau IMP
  => Không được biến đổi thành targetId từ client.

sessionVersion tăng
  => Context/cached PERMIT từ epoch cũ không còn hợp lệ.

Trả response từ base mode
  => Không có role, ACL, token hoặc dữ liệu target bị kế thừa trái quyền.

STOP đối đầu với WRITE theo policy strict
  => Thứ tự tại điểm serialization được giữ và có audit nhất quán.
```

### Unit test cho state machine

```ts
// Pseudocode: fixtures và repository giả định chỉ phục vụ test.
test("stop is terminal and idempotent", async () => {
  const env = await fixtures.activeImpersonation({
    actorId: "support-17",
    targetId: "customer-42",
    impersonationId: "IMP-91",
  });

  const first = await env.stopAsActor();
  expect(first.mode).toBe("base");
  expect(first.stopOutcome).toBe("stopped");
  expect(await env.impersonationStatus()).toBe("stopped");

  const second = await env.stopAsActor();
  expect(second.stopOutcome).toBe("already-in-base");
  expect(await env.impersonationStatus()).toBe("stopped");
  expect(await env.actorId()).toBe("support-17");
});

test("stale impersonation credential cannot mutate target", async () => {
  const env = await fixtures.activeImpersonation({
    actorId: "support-17",
    targetId: "customer-42",
    impersonationId: "IMP-91",
  });
  const credential = env.currentImpersonationCredential();
  await env.stopAsActor();

  const before = await env.profileSnapshot("customer-42");
  const response = await env.api.patchProfileWithCredential(
    credential, "customer-42", { displayName: "Không được ghi" }
  );
  expect([401, 403, 409]).toContain(response.status);
  const after = await env.profileSnapshot("customer-42");
  expect(after).toEqual(before);
});
```

Đây là mã **minh họa cấu trúc test**, không phải test runner hoặc helper đã tồn tại. Trường hợp stop thành công nhưng một request đã commit **trước** stop thì không thể mong dữ liệu được tự rollback; test phải dùng barrier/transaction hoặc trace để phân biệt thứ tự chính xác.

## 23. Playbook xử lý sự cố sau khi stop

Giả sử đã có audit `IMP-91 STOPPED` lúc 10:10 nhưng hệ thống phát hiện `report-export-api` vẫn cho tải file target lúc 10:12. Cần:

1. **Khoanh vùng:** loại action, resource, tenant, service, token/grant, session epoch, thời điểm và dữ liệu có thể đã công bố.
2. **Chặn đường lộ:** vô hiệu credential liên quan, cache, signed URL khi có thể; tạm chặn chức năng nhạy cảm theo quy trình incident response.
3. **Truy nguyên quyết định:** PEP có kiểm IMP status/epoch không, PDP có dùng stale cache hay PIP lỗi không?
4. **Xác minh thời điểm:** stop đã commit khi nào, service đồng bộ revocation khi nào, request bắt đầu và commit lúc nào?
5. **Đo blast radius:** chỉ IMP-91 hay nhiều phiên/tenant do cùng code lỗi, có file/sự kiện nào được phát hành?
6. **Sửa nguyên nhân:** bổ sung enforcement, fencing, token revocation hoặc cache partition phù hợp.
7. **Kiểm thử hồi quy:** tái tạo with stale token, websocket, worker, cache và các route khác.
8. **Lưu bằng chứng:** audit/correlation và remediation owner; quyết định thông báo/tuân thủ theo quy trình tổ chức.

Không nên xóa record IMP hoặc log liên quan để “dọn dẹp” trước khi điều tra. Đồng thời, việc bảo toàn bằng chứng phải được thực hiện có kiểm soát quyền riêng tư và retention.

## 24. Bài tập thực hành: Kết thúc phiên support impersonation đa tenant

Một SaaS quản lý hóa đơn có:

```text
Actor: support-17, session SID-BASE-7.
Target: finance-user-42 thuộc tenant T1.
IMP-91: active, target T1, scope invoice:read và invoice:comment.
Actor gốc có quyền support:ticket:read nhưng không có quyền invoice:read tại T1.
Access token của IMP có TTL 10 phút, refresh credential riêng.
Job export có thể được enqueue bằng API phụ.
```

Trong cùng thời điểm:

```text
10:05:00  Support mở invoice INV-42.
10:09:50  Tab A gửi PATCH comment vào INV-42.
10:09:51  Tab B đang mở WebSocket subscribe event invoice.
10:10:00  Tab C gửi POST /impersonations/current/stop.
10:10:01  Background worker nhận job từ queue.
10:10:02  Một request API retry mang access token cũ.
```

**Nhiệm vụ:**

1. Phân biệt `actorId`, `effectiveSubjectId`, `verifiedTenantId`, `baseSessionId` và `impersonationId`.
2. Thiết kế state machine và giải thích vì sao `STOPPED → ACTIVE` không hợp lệ.
3. Chọn kiến trúc base overlay hoặc child session; nêu trade-off khi stop.
4. Viết API stop không nhận `originalUserId`/`actorId` từ client; bảo vệ CSRF nếu dùng cookie.
5. Thiết kế transaction/CAS để cập nhật IMP terminal, clear pointer, tăng session epoch và ghi outbox.
6. Chọn chính sách xử lý PATCH đang chạy: linearization point và điều kiện at-commit.
7. Nêu vì sao JWT cũ còn `exp` có thể vẫn hoạt động nếu downstream không kiểm revocation.
8. Đề xuất cách ngăn refresh credential của IMP tạo token mới sau stop.
9. Mô tả xử lý Tab B WebSocket và Tab A dữ liệu cũ, phân biệt UX với server authorization.
10. Chọn authorize-at-use hay capability độc lập cho job nền; viết rào chắn cho worker.
11. Giải thích vì sao `support-17` không tự được quyền invoice của `finance-user-42` sau stop.
12. Tạo audit event có actor thật, target, IMP, tenant, reason, version và execution outcome.
13. Viết tối thiểu 15 test: double stop, stale JWT, forged body, stale cache, wrong tenant, CSRF, stop/write race, worker và socket.
14. Thiết kế báo cáo incident nếu file INV-42 vẫn được xuất sau stop và cách đo độ trễ thu hồi.

**Gợi ý đối chiếu:** Kết thúc đúng nghĩa là **server không còn cấp quyền dựa vào IMP-91** và quay về actor gốc **chỉ nếu base authentication còn hợp lệ**. Không đủ nếu UI đổi banner. Stop không tự undo request đã commit trước đó, cũng không tự vô hiệu mọi JWT phân tán trừ khi có cơ chế downstream thực thi.

## 25. Checklist triển khai và đánh giá

- [ ] Có định nghĩa rõ STOP, EXPIRE, REVOKE, LOGOUT và policy phục hồi actor gốc.
- [ ] Real actor ID là bất biến, tách khỏi effective subject/target trong mọi context.
- [ ] Impersonation có ID, parent/base session, tenant, target, scope, expiry và version đáng tin.
- [ ] Stop được bảo vệ bởi authentication và authorization đúng actor/phiên; security revoke dùng action riêng.
- [ ] Không tin actor/target/role/tenant do client tự gửi để chuyển identity.
- [ ] Terminal state không được chuyển lại ACTIVE; retry stop idempotent.
- [ ] Dùng POST và bảo vệ CSRF khi cookie browser có thể được gửi tự động.
- [ ] Không cần đăng nhập target để dừng; không logout nhầm phiên độc lập của target.
- [ ] Base session được tái xác minh; hết hạn thì yêu cầu đăng nhập lại, không auto-login.
- [ ] Sau stop không mang theo role, MFA, ACL, tenant, resource hoặc credential của target.
- [ ] Access/refresh token IMP có revocation/introspection/epoch/TTL theo SLA thực tế.
- [ ] API và worker không dùng JWT/credential cũ ngoài giới hạn đã phê duyệt.
- [ ] Stop và write nhạy cảm có consistency model/fencing rõ để tránh TOCTOU.
- [ ] Multi-tab, back/forward, WebSocket/SSE và các API phụ không duy trì quyền target.
- [ ] Cache PDP, resource và client được phân vùng/invalidated theo actor–target–IMP–epoch–tenant.
- [ ] Job nền, file export, signed URL xử lý quyền tại lúc sử dụng/công bố theo policy.
- [ ] Audit phân biệt actor thật, target, tenant, IMP, reason, decision, commit, invalidation.
- [ ] Khi session/PIP/PDP/policy lỗi, không fallback `PERMIT`.
- [ ] Test sau stop kiểm chứng cả response, DB, file, queue, socket, cache và audit.
- [ ] Báo cáo rõ cam kết độ trễ revoke của hệ thống phân tán, không hứa thu hồi tức thời nếu chưa chứng minh.
- [ ] Nếu có ngoại lệ break-glass/support, phạm vi, approval, expiry và review được quy định riêng.

## 26. Ghi nhớ

**Kết thúc impersonation là một thay đổi trạng thái cấp quyền ở server, không phải thao tác đổi giao diện.** Một phiên `STOPPED`, `EXPIRED` hoặc `REVOKED` không còn được tạo `PERMIT` cho ngữ cảnh target; actor gốc được khôi phục **chỉ với authentication và quyền hiện hành còn hợp lệ**. Thiết kế phải giữ nguyên danh tính actor thật, cập nhật trạng thái/epoch nguyên tử, vô hiệu credential và cache đúng scope, xử lý request cạnh tranh và job bất đồng bộ theo chính sách, đồng thời lưu audit rõ quyết định và kết quả. **Không có quyết định `PERMIT` cuối hợp lệ cho subject–action–resource–context thì PEP không được thực thi hành động bảo vệ.**
