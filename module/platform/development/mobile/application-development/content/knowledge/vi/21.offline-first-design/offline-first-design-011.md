# Phối hợp đồng bộ với phiên đăng nhập và quyền truy cập

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Giải thích vì sao **offline-first sync** phải phối hợp với **xác thực (authentication)**, **phân quyền (authorization)**, **phiên đăng nhập** và **vòng đời ứng dụng**, thay vì chỉ kiểm tra có kết nối mạng.
2. Phân biệt **dữ liệu đã lưu trên thiết bị**, **thao tác đang chờ**, **máy chủ đã chấp nhận**, **cần xác thực lại** và **không còn quyền**.
3. Thiết kế **outbox và cache được phân vùng theo account/tenant**, trong đó một lệnh không tự chuyển sang tài khoản đăng nhập tiếp theo.
4. Xử lý `401`, `403`, `404`, `409`, `412`, `429`, lỗi mạng và kết quả server chưa rõ theo từng ý nghĩa, không xóa bản nháp hoặc retry vô hạn.
5. Phối hợp **access token**, **refresh token rotation**, **single-flight refresh**, token expiration, revocation và session generation với sync worker.
6. Ngăn race condition khi người dùng **logout, đổi tài khoản, đổi tổ chức**, hoặc khi response của request cũ đến sau phiên mới.
7. Hiểu rằng quyền có thể bị **thu hồi trong lúc offline**; server phải kiểm tra lại từng thao tác khi nhận đồng bộ.
8. Thiết kế đường **bảo vệ dữ liệu local** bằng Android Keystore / iOS Keychain, storage protection, account-scoped encryption và chính sách backup phù hợp.
9. Triển khai các thành phần minh họa trên **Android: Room, Flow, WorkManager, Retrofit/Kotlin Coroutines** và **iOS: Swift actors, URLSession, Keychain, BGTaskScheduler**.
10. Sử dụng **operation ID, idempotency, revision/ETag và reconciliation** để hạn chế gửi trùng và xử lý timeout sau khi máy chủ có thể đã ghi.
11. Kiểm thử các tình huống khó: đóng ứng dụng, token hết hạn, refresh đồng thời, thu hồi quyền, đổi account khi upload, worker bị dừng và response về sai thứ tự.
12. Xây dựng thông báo trạng thái chính xác, dễ tiếp cận và checklist phát hành cho dữ liệu nhạy cảm.

**Phạm vi:** Bài nằm trong chương **Thiết kế ngoại tuyến**, mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền, lưu trữ ngoại tuyến và tác vụ nền. Không có ghi chú đặc biệt bổ sung. Trọng tâm bài là **phối hợp phiên và quyền với tiến trình đồng bộ**, không phải viết lại toàn bộ giao thức đăng nhập.

**Ví dụ xuyên suốt — FieldReports:** Nhân viên dùng ứng dụng lập báo cáo hiện trường, ghi chú, đính kèm ảnh, lưu offline rồi đồng bộ về máy chủ. Một người có thể thuộc nhiều tổ chức; một điện thoại có thể được dùng lần lượt bởi hai tài khoản. Dữ liệu, người dùng, tên tổ chức và endpoint trong bài đều là giả định để học.

**Nguyên tắc quan trọng nhất:** Một thao tác được tạo bởi **tài khoản A, tổ chức X** phải tiếp tục gắn với **A/X** suốt vòng đời. Việc B đăng nhập, token A hết hạn, mạng trở lại hoặc worker được chạy lại **không** biến thao tác A thành thao tác B.

## 1. Tình huống mở đầu: báo cáo của An được gửi bằng phiên Bình

Giả sử:

1. **An** đăng nhập tổ chức **X**, tạo bản nháp báo cáo **R-104** khi không có mạng.
2. App lưu thao tác `CREATE_REPORT`, ảnh và nội dung vào outbox của An/X.
3. An đăng xuất.
4. **Bình** đăng nhập trên cùng điện thoại, thuộc tổ chức **Y**.
5. Kết nối mạng trở lại, WorkManager/BGTask khởi chạy đồng bộ.
6. Code đọc **token hiện tại của ứng dụng** (token Bình) rồi gửi payload outbox An.

Hệ quả có thể là:

- API từ chối vì Bình không có quyền trong tổ chức X.
- Tệ hơn, nếu backend không kiểm tra object-level authorization, báo cáo An được tạo dưới danh tính Bình, sai chủ sở hữu và audit.
- Dữ liệu hoặc tên công trình của An có thể hiển thị trong giao diện Bình.
- Worker có thể xóa bản nháp An khi nhận lỗi `403`, gây mất công việc ngoại tuyến.

**Lỗi gốc** không nằm ở WorkManager hay BGTaskScheduler. Lỗi nằm ở **thiếu ràng buộc giữa mỗi operation với principal/tenant được xác minh và chính sách phiên hiện hành**.

~~~mermaid
flowchart TD
    A["An / tenant X tạo report offline"] --> OUT["Outbox A/X: OP-104"]
    OUT --> LOGOUT["An logout"]
    LOGOUT --> B["Bình / tenant Y login"]
    B --> WORK["Sync worker chạy lại"]
    WORK --> CHECK{"Credentials khớp owner A/X?"}
    CHECK -- "Không" --> PAUSE["Giữ OP-104, không gửi bằng token Bình"]
    CHECK -- "Có và được phép" --> API["Server kiểm tra AuthN/AuthZ"]
    API --> RESULT{"Được chấp nhận?"}
    RESULT -- "Có" --> ACK["ACK OP-104 trong storage của A/X"]
    RESULT -- "Không" --> REJECT["Giữ draft và trạng thái lỗi theo policy"]
~~~

**Kết luận:** “Có token đăng nhập” không đủ. Worker phải biết **token của ai**, **lệnh thuộc ai**, **tenant nào**, **quyền hành động nào** và **kết quả trả về thuộc phiên/dữ liệu nào**.

## 2. Tách bốn mốc: lưu trên máy, xác thực, phân quyền, đồng bộ

| Mốc | Câu hỏi được trả lời | Không chứng minh |
| --- | --- | --- |
| **Local commit** | Payload/operation đã lưu bền vững trên thiết bị? | Server đã nhận |
| **Authentication (AuthN)** | Credential hiện có chứng minh principal nào? | Principal có quyền thao tác mọi report |
| **Authorization (AuthZ)** | Principal có quyền thực hiện action trên resource thuộc tenant đó ngay khi server xử lý? | Một phiên tương lai vẫn giữ quyền |
| **Server acknowledgement** | Operation được server xử lý và có kết quả xác định theo contract? | Dữ liệu được phép cho mọi tài khoản khác đọc |

Một lệnh có thể **đã lưu local** nhưng **chưa được server cho phép**; có thể **đang chờ xác thực lại**, **đang chờ quyền**, hoặc **đang chờ mạng**. Không dùng một boolean `isSynced` để gộp toàn bộ trạng thái.

### 2.1. AuthN và AuthZ không thay thế nhau

- **AuthN:** server nhận token/cookie hợp lệ, xác định principal là An.
- **AuthZ:** server xác minh An còn là thành viên X, được sửa R-104, report chưa khóa, project assignment hợp lệ.
- **Session management:** quyết định khi nào cần refresh/re-auth, khi nào token bị thu hồi, xử lý logout.
- **Offline policy:** quyết định dữ liệu cũ được xem/chỉnh ở máy tới khi nào khi không liên hệ server được.

**Passkey, Face ID hoặc sinh trắc học mở khóa thiết bị không tự cấp quyền ghi lên server.** Thành công của local authentication chỉ có vai trò đã được xác định trong session/credential design.

## 3. Đường đi của một thao tác ngoại tuyến

~~~mermaid
sequenceDiagram
    actor U as An
    participant UI as Mobile UI
    participant DB as Local database / outbox
    participant SESS as Session coordinator
    participant WORK as Sync worker
    participant API as Resource API
    U->>UI: Lưu báo cáo R-104 khi offline
    UI->>DB: Transaction: report draft + OP1(A,X)
    DB-->>UI: Local committed
    UI-->>U: Đã lưu trên thiết bị, chờ đồng bộ
    Note over WORK: Mạng trở lại
    WORK->>DB: Claim OP1 owner A/X
    WORK->>SESS: Lấy credential đúng A/X
    SESS-->>WORK: Có phiên phù hợp hoặc cần chờ
    opt Có credential phù hợp
        WORK->>API: Gửi OP1 + token A + key ổn định
        API->>API: AuthN + tenant membership + AuthZ + dedup
        API-->>WORK: Canonical result / rejection / unknown
        WORK->>DB: Commit kết quả cho OP1 owner A/X
        DB-->>UI: Projection / sync state cập nhật
    end
~~~

**Chú ý hai đường đồng bộ khác nhau:**

1. **UI projection**: hiển thị dữ liệu đã lưu local cùng nhãn pending.
2. **Network synchronization**: một consumer có quyền phù hợp gửi operation và đối chiếu kết quả.

Hai đường này có thể hoạt động không cùng lúc. UI bị đóng không có nghĩa outbox bị xóa. Ngược lại, worker chạy lại không được tạo một lệnh nghiệp vụ mới chỉ vì không còn màn hình cũ.

## 4. Danh tính phải gắn với từng operation, không chỉ với app

Thiết kế một operation tối thiểu:

~~~text
Mutation:
    operationId             // một ý định nghiệp vụ
    accountId               // account đã xác minh khi tạo
    tenantId                // tổ chức đang thao tác, đã kiểm tra membership
    resourceId hoặc localId
    action                  // CREATE, UPDATE, DELETE, UPLOAD
    payloadSnapshot         // dữ liệu đã lưu, có bảo vệ nếu nhạy cảm
    baseRevision / ETag     // khi API dùng optimistic concurrency
    idempotencyKey          // stable theo API contract
    createdAt
    state
    lastSafeErrorCode
    dependencies / attachmentRefs
~~~

**Không lưu accessToken trong từng operation.** Token có thể hết hạn, bị refresh rotation hoặc bị thu hồi. Outbox nên giữ **identity scope**, còn session coordinator cung cấp credential mới **chỉ khi** cùng principal/tenant và theo chính sách.

### 4.1. Phân biệt các ID

| ID | Phạm vi | Thay đổi khi retry? |
| --- | --- | --- |
| `operationId` | Một ý định tạo/sửa/xóa | **Không** |
| `idempotencyKey` | Một operation theo backend contract | **Không** khi retry cùng ý định |
| `networkAttemptId` | Một HTTP attempt | Có thể thay |
| `accountId` | Chủ thể tạo operation | **Không** |
| `tenantId` | Phạm vi tổ chức của operation | **Không** |
| `sessionGeneration` | Phiên UI/credential snapshot hiện hành | Có thể tăng khi logout/login/switch |
| `serverRevision` | Phiên bản canonical của resource | Thay sau server update |
| `clientDraftId` | Bản nháp local | Ổn định theo vòng đời draft |

**Đổi tenant hoặc account là thay đổi ngữ cảnh; không phải sửa lại owner của operation cũ.**

## 5. Ba lớp trạng thái cần tách

~~~text
SessionState:
    SIGNED_OUT
    AUTHENTICATED(account, tenant, generation)
    REFRESHING
    REAUTH_REQUIRED
    REVOKED

MutationState:
    LOCAL_PENDING
    WAITING_FOR_AUTH
    WAITING_FOR_PERMISSION
    WAITING_FOR_NETWORK
    SENDING
    REMOTE_UNKNOWN
    RETRY_SCHEDULED
    CONFIRMED
    REJECTED
    CONFLICT

ResourceCacheState:
    SERVER_CONFIRMED
    LOCAL_DRAFT
    STALE_AUTHORIZATION
    LOCKED_FOR_OTHER_ACCOUNT
    EXPIRED_OFFLINE_ACCESS
~~~

Đây là **ba state machines độc lập có tương tác**, không phải cùng một enum.

- Phiên `SIGNED_OUT` không tự làm operation `REJECTED`.
- Operation `CONFIRMED` không bảo đảm principal hiện tại có quyền **đọc lại** dữ liệu.
- Resource cache `STALE_AUTHORIZATION` không đồng nghĩa bytes đã bị hỏng.
- `WAITING_FOR_AUTH` không đồng nghĩa phải xóa payload.
- Một request ở `REMOTE_UNKNOWN` vẫn có khả năng đã commit server; không retry bằng danh tính khác.

### 5.1. Local success khác remote success

~~~text
"Đã lưu trên thiết bị"
    ≠ "Đã đồng bộ"
    ≠ "Máy chủ đã chấp nhận"
    ≠ "Bạn vẫn có quyền sửa báo cáo"
~~~

UI phải dùng ngôn ngữ rõ ràng, nhất là khi dữ liệu nhạy cảm hoặc có workflow pháp lý.

## 6. Các bất biến không được phá vỡ

**I1 — Ownership:** mọi mutation luôn gắn một account/tenant xác định.

**I2 — Credential matching:** không gửi mutation A/X bằng token thuộc B/Y, kể cả khi B đang là tài khoản hiện tại.

**I3 — Durable local commit:** UI không tuyên bố đã lưu trước khi local transaction commit.

**I4 — Server enforcement:** server kiểm tra AuthN, membership, action, resource và policy ở điểm commit.

**I5 — Stable operation identity:** retry cùng ý định giữ operation ID/key/payload theo contract.

**I6 — No false ACK:** chỉ đánh dấu `CONFIRMED` khi có server acknowledgement hoặc reconciliation đáng tin.

**I7 — Unknown is not rejected:** timeout và mất response không chứng minh server chưa commit.

**I8 — No cross-account rendering:** callback/Flow/cached result A không cập nhật giao diện B.

**I9 — No silent data loss:** không xóa draft do 401/403/worker cancellation nếu chưa có chính sách.

**I10 — Offline access is bounded:** quyền xem dữ liệu offline phải được xác định về phạm vi/thời hạn và điều kiện thiết bị.

**I11 — No secrets in logs:** không log token, refresh token, payload nhạy cảm hoặc khóa mã hóa.

**I12 — Reconciliation by scope:** kết quả server chỉ tác động operation và canonical snapshot thuộc account/tenant/resource phù hợp.

Có thể đưa I1–I12 thành **release gate** và điều kiện bắt buộc trong test integration.

## 7. Ma trận phiên đăng nhập và hành động đồng bộ

| Session / Credential | Mutation owner | Hành động |
| --- | --- | --- |
| A/X authenticated, token hợp lệ | A/X | Có thể gửi; server vẫn AuthZ |
| A/X token hết hạn, refresh được | A/X | Refresh đúng phiên, rồi gửi |
| A/X đang refresh | A/X | Chờ single-flight refresh, không tạo bản sao lệnh |
| A/X re-auth required | A/X | Giữ command, `WAITING_FOR_AUTH` |
| Không có session | A/X | Giữ command, không dùng credential của ai khác |
| B/Y authenticated | A/X | **Không gửi**, giữ outbox A/X |
| A/Y authenticated nhưng chưa chọn X | A/X | Chỉ gửi nếu policy cho phép context X và xác minh membership lại |
| A/X authenticated, quyền write bị thu hồi | A/X | Server từ chối; giữ draft/xử lý theo policy |
| A/X authenticated, thiết bị offline | A/X | Giữ local pending, không đánh dấu sync |
| Account A bị vô hiệu hóa | A/X | Không tự retry vô hạn; áp retention/security policy |

**Tùy backend**, một access token có thể đại diện account A và quyền nhiều tenants; điều kiện quan trọng là **server xác minh đúng requested tenant** và client không tự coi header tenant là credential. Hệ thống có tenant-bound tokens thì phải yêu cầu token phù hợp tenant X trước khi gửi.

## 8. Local cache, outbox và credential store phải tách nhiệm vụ

~~~mermaid
flowchart LR
    SESSION["Session coordinator<br/>account, tenant, generation"] --> GATE["Credential gate"]
    CRED["Credential storage<br/>Keychain / Keystore strategy"] --> GATE
    CACHE["Cache / server snapshots<br/>partitioned A/X"] --> PROJ["Local projection"]
    OUT["Outbox operations<br/>partitioned A/X"] --> WORK["Sync engine"]
    GATE --> WORK
    WORK --> API["API AuthN + AuthZ"]
    API --> RECON["Account-scoped reducer"]
    RECON --> CACHE
    RECON --> OUT
    PROJ --> UI["UI scoped to current account"]
~~~

**Cache:** dữ liệu từ server, local draft và trạng thái đọc được phép.

**Outbox:** các thao tác chưa có kết quả cuối; phải sống qua process death.

**Credential store:** token, thông tin phiên và key material; không nên trộn với payload nghiệp vụ.

**Session coordinator:** quyết định principal hiện hành, version/generation và cách refresh/re-auth.

**Reducer/repository:** duy nhất nơi cập nhật trạng thái operation theo kết quả server; tránh việc UI tự ghi `SYNCED` trong callback.

### 8.1. Tránh global singleton thiếu account scope

Sai:

~~~text
globalToken = currentSession.accessToken
allPendingReports = SELECT * FROM outbox WHERE state='PENDING'
send(allPendingReports, globalToken)
~~~

Đúng hơn:

~~~text
for operation in claimedOperations:
    credential = acquireForOwner(
        operation.accountId,
        operation.tenantId
    )
    if credential unavailable:
        keep operation waiting
    else:
        send with authorization validated at server
~~~

Không **tự động chuyển owner sang phiên hiện tại** chỉ để sử dụng lại code sync.

## 9. Khi người dùng tạo bản nháp offline

Một đường lưu an toàn:

1. Xác định **accountId/tenantId** đã chọn qua session context hợp lệ.
2. Kiểm tra policy **có cho phép tạo hoặc chỉnh local offline** không.
3. Chuẩn hóa dữ liệu và tạo operation ID.
4. Trong local transaction, ghi draft, mutation, attachment refs và owner scope.
5. Commit thành công → UI hiển thị **đã lưu trên thiết bị**.
6. Nếu không có phiên hoặc không có mạng, operation ở trạng thái thích hợp.
7. Khi sync, server **kiểm tra lại quyền**; local acceptance không phải server authorization.

### 9.1. Không suy quyền online từ cache cũ

Một app có thể lưu membership/role để tạo trải nghiệm offline, nhưng policy thực tế có thể đã thay đổi:

- Người dùng rời tổ chức.
- Role bị hạ.
- Công trình bị đóng.
- Report chuyển trạng thái LOCKED.
- Credential/thiết bị bị thu hồi.

Vì vậy, **khả năng chỉnh local** là quyết định UX/local policy; **quyền ghi server** là quyết định tại thời điểm xử lý trên backend.

## 10. Khi nào cho phép đọc dữ liệu khi offline?

| Dữ liệu | Chính sách offline gợi ý | Rủi ro cần quản lý |
| --- | --- | --- |
| Ghi chú không nhạy cảm của chính user | Có thể đọc trong phiên local hợp lệ | Không trộn account, xóa đúng retention |
| Báo cáo dự án nội bộ | Chỉ cho đọc cache của tenant được phép trước đó | Quyền có thể bị thu hồi khi offline |
| Hồ sơ cá nhân/tài liệu mật | Có thể yêu cầu unlock, offline lease hoặc không cache | Thiết bị mất/đang khóa/backup |
| Bản nháp chưa đồng bộ | Giữ gắn account, có giải pháp re-auth | Không làm mất công việc |
| Dữ liệu admin/quyền tổ chức | Ưu tiên nguồn server cập nhật | Không dùng role cache để cấp quyền online |

Một thiết kế có thể dùng **offline access lease** với thời hạn/hạn chế do server cấp, nhưng:

- Lease cần được xác minh và bảo vệ theo threat model.
- Không biến một timestamp tự ghi trong preferences thành quyền bảo mật.
- Sau expiry hoặc account switch, UI cần khóa/ẩn dữ liệu theo policy.
- Thiết bị không thể biết tức thời một quyền vừa bị thu hồi khi đang hoàn toàn offline.
- Không hứa “revocation ngay lập tức khi mất mạng”; phải mô tả giới hạn offline rõ ràng.

## 11. Chọn chiến lược dữ liệu khi logout

Logout có ít nhất ba phần:

1. **Session termination:** không còn principal/tokens có thể sử dụng trong phiên app hiện hành.
2. **UI isolation:** đóng màn hình của account cũ, hủy/invalidate callbacks, clear memory state nhạy cảm.
3. **Local data policy:** giữ mã hóa, ẩn, xóa hoặc cho xuất bản nháp theo quy định.

**Không đồng nhất logout với xóa mọi outbox.** An có thể còn 10 bản nháp chưa sync; xóa tự động khiến mất dữ liệu. Ngược lại, một thiết bị công cộng có thể yêu cầu **xóa ngay** theo chính sách tổ chức. Phải chọn có ý thức, không mặc định giữ mọi dữ liệu mãi.

### 11.1. Logout khi đang có HTTP request

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Screen
    participant S as SessionStore
    participant W as SyncWorker
    participant API as Backend
    U->>UI: An logout
    UI->>S: Invalidate generation A
    S->>W: Signal cancel/pause
    Note over W,API: OP1 của An có thể đã được gửi
    API-->>W: Result về muộn
    W->>S: Check operation owner + session generation
    S-->>W: Không còn active A
    W->>W: Không dùng result cho UI B
    Note over W: Có thể ghi kết quả vào kho A nếu policy cho phép
~~~

**Cancellation không chứng minh server đã hủy transaction.** Vẫn cần reconciliation và operation ID nếu outcome chưa rõ.

### 11.2. Remote revocation

Xóa token local không tự bảo đảm access token đã phát hành bị server thu hồi tức thì. Nếu thiết kế yêu cầu remote logout/revoke, cần gọi endpoint tương ứng và xét trường hợp không có mạng. Token hết hạn/revocation check và chính sách backend tiếp tục quan trọng.

## 12. Đổi tài khoản khi worker đang chạy

Có ba nguồn race:

- **Credential race:** worker đọc token A, rồi session store chuyển sang B; một retry mù lấy token “mới nhất” B.
- **Storage race:** repository outbox A đang commit kết quả nhưng global DAO tìm row theo report ID trùng ở B.
- **UI race:** callback request A đến sau khi màn hình của B đã active.

### 12.1. Hàng rào độc lập

**Trước khi gửi:**

- Đọc owner A/X của operation.
- Xin credential cho owner đó; từ chối mismatched account/tenant.
- Gắn một session generation hoặc owner authorization context với attempt.

**Sau khi nhận kết quả:**

- Đối chiếu operation ID/owner/tenant/result.
- Commit vào partition A/X nếu được phép, không dùng global selection.
- Chỉ cập nhật UI khi current account/tenant/generation khớp.
- Nếu token A không còn, không retry dưới B.

**Tại server:**

- Xác minh caller từ credential.
- Xác minh quyền hành động trên resource thuộc tenant.
- Không tin `accountId` trong body như bằng chứng danh tính.

## 13. Đổi tenant trong cùng một tài khoản

An có quyền ở tenant X và Y. Nếu chuyển từ X sang Y:

- Các operation X vẫn mang `tenantId=X`.
- Màn hình đang xem cần tải cache/queries của Y.
- Nếu token tenant-bound, cần token/claim phù hợp Y trước khi gửi Y.
- Nếu token có quyền nhiều tenant, server vẫn kiểm tra membership theo **requested tenant**.
- Outbox X có thể chờ đến khi có phiên/context hợp lệ theo product policy.
- Không tự cập nhật `tenantId=X` thành Y trong command chỉ vì dropdown vừa đổi.

### 13.1. Nhầm lẫn trong deep link

Link có `tenantHint=Y` chỉ là **gợi ý điều hướng**. Không được tự cấp membership Y. Tương tự, một notification của tenant X không được khiến ứng dụng của người đang dùng B mở data X từ cache.

## 14. `401 Unauthorized`: phiên không hợp lệ hoặc cần xác thực

Khi sync API trả `401`:

1. Xác định response thuộc **operation và session** nào.
2. Nếu token hết hạn và contract hỗ trợ, thực hiện refresh đúng principal.
3. Nếu refresh không thành công hoặc bị revoked, chuyển operation sang `WAITING_FOR_AUTH`.
4. Không xóa payload hoặc báo “đã từ chối nghiệp vụ”.
5. Không tự login bằng account khác.
6. Chỉ retry sau khi có credential phù hợp và còn quyền tại server.
7. Nếu re-auth tạo một session generation mới của **cùng account**, có thể tiếp tục operation theo chính sách.

### 14.1. `401` không phải chỉ có nguyên nhân hết hạn

Resource API có thể trả 401 do:

- Access token thiếu hoặc hết hạn.
- Sai issuer/audience hoặc token type.
- Chữ ký/credential không hợp lệ.
- Server không chấp nhận phiên đã bị thu hồi.

Refresh token không sửa được mọi lỗi cấu hình. Cần phân loại theo API contract, không retry vô hạn.

### 14.2. UI với bản nháp quan trọng

Thông báo:

> “Bản nháp đã lưu trên thiết bị. Vui lòng đăng nhập lại đúng tài khoản để tiếp tục đồng bộ.”

Không nói “Mất dữ liệu” khi local commit còn tồn tại; không nói “Đã đồng bộ” khi chưa được server chấp nhận.

## 15. `403 Forbidden`: phiên có thể hợp lệ nhưng quyền không đủ

Giả sử An đã bị gỡ khỏi project P-X1 khi thiết bị offline. Khi có mạng, server từ chối `UPDATE R-104`.

**Điều phải làm:**

- Không refresh vô hạn: token mới không tự cấp quyền.
- Không tự dùng token Bình hay tenant khác.
- Xác định mã domain phù hợp (`MEMBERSHIP_REVOKED`, `REPORT_LOCKED`, `WRITE_NOT_ALLOWED`).
- Chuyển operation sang `WAITING_FOR_PERMISSION` hoặc `REJECTED` theo tính chất lỗi.
- Rút optimistic overlay **như kết quả đã được server chấp nhận**, nếu có.
- Bảo vệ/lưu bản nháp theo retention và privacy policy; không mặc định xóa.
- Cho người dùng xem lý do, liên hệ admin, giải quyết hoặc xuất dữ liệu nếu được phép.
- Nếu server đã rút quyền đọc, app có thể phải **ẩn/xóa cache** theo chính sách; không đưa nguyên nội dung từ chối vào banner/notification.

### 15.1. 403 có thể không phải vĩnh viễn

Một số chính sách có thể cho quyền được cấp lại. Tuy nhiên, không nên tự lặp gửi lệnh vô hạn sau 403. Chỉ gửi lại khi **có tín hiệu quyền thay đổi và người dùng/flow cho phép**, đồng thời kiểm tra version, payload và idempotency contract.

## 16. `404` hoặc masked 404: không có quyền biết dữ liệu có tồn tại

API có thể trả `404 Not Found` khi:

- Resource thật sự bị xóa.
- Resource chưa được tạo.
- Caller không có quyền, server **cố ý che sự tồn tại** của đối tượng.

Client không nên dùng 404 để công bố “báo cáo của tổ chức khác đang tồn tại nhưng bị khóa”.

Đối với local outbox:

1. Chuyển sang trạng thái cần reconciliation.
2. Không tự xóa draft hay tạo resource khác dưới cùng ID.
3. Đánh giá server contract về `NOT_FOUND`/`HIDDEN`.
4. Nếu người dùng có quyền phù hợp và API cung cấp recovery, xử lý theo workflow.
5. Thông báo ngắn, không tiết lộ dữ liệu thuộc tenant khác.

## 17. Những kết quả khác: conflict, throttle và outcome không rõ

| Tình huống | Ý nghĩa | Hành động hợp lý |
| --- | --- | --- |
| `200/201/204` | Operation đã được chấp nhận theo API contract | Commit canonical result + ACK đúng operation |
| `202 Accepted` | Đã nhận để xử lý, chưa chắc hoàn thành | Theo dõi trạng thái; chưa coi đã sync xong |
| `400/422` | Validation không đạt | Giữ input, chuyển rejected/review |
| `409` | Domain conflict, idempotency conflict hoặc đang xử lý | Dựa vào machine error code |
| `412 Precondition Failed` | Base ETag/version không khớp | Tải canonical state, rebase/resolve |
| `429 Too Many Requests` | Rate limit | Backoff, `Retry-After` theo contract |
| `500/502/503/504` | Lỗi server/gateway; effect có thể đã xảy ra | Giữ operation ID, reconcile/retry an toàn |
| Timeout/socket reset | Không có kết luận server đã commit chưa | `REMOTE_UNKNOWN`, không xóa operation |
| App kill giữa request | Network outcome chưa xác định | Khôi phục outbox, đối chiếu |

**Điểm mấu chốt:** `REMOTE_UNKNOWN` khác `REJECTED`. Nếu API đã commit rồi response mất, việc retry với một key mới có thể tạo dữ liệu trùng.

### 17.1. Thao tác upload ảnh

Một upload có thể có nhiều giai đoạn:

~~~text
LOCAL_STAGED
→ UPLOAD_STARTED
→ BYTES_TRANSFERRED
→ SERVER_STAGED
→ FINALIZED_WITH_AUTHORIZATION
→ CONFIRMED
~~~

Không đánh dấu attachment đã đồng bộ chỉ vì upload truyền đủ bytes. Server có thể cần finalize/commit, scan và permission check ở bước cuối.

## 18. Refresh token và single-flight refresh

Trong lúc đồng bộ, nhiều request có thể cùng nhận `401`:

~~~text
OP1 → 401
OP2 → 401
OP3 → 401
~~~

Nếu cả ba gọi refresh song song với cùng refresh token, **refresh token rotation** có thể làm phiên mất hiệu lực hoặc gây race.

Một session coordinator phù hợp:

1. Khóa refresh theo **account/session generation**.
2. Chỉ cho một refresh task đang chạy.
3. Các request cùng phiên đợi kết quả.
4. Lưu access/refresh token mới **nhất quán** theo contract.
5. Kiểm tra session vẫn cùng account/tenant/generation trước khi áp token mới.
6. Nếu session đã bị logout/switch, bỏ kết quả cũ, không ghi đè credential mới.
7. Retry operation với **cùng ID/key/payload** khi token hợp lệ và contract cho phép.
8. Nếu refresh thất bại vĩnh viễn, yêu cầu người dùng re-auth đúng account.

### 18.1. Không đặt refresh token trong WorkRequest input

`Data` của WorkManager hoặc BGTask metadata nên chứa **operation/partition identifier không nhạy cảm** (hoặc không cần chứa account ID nếu có thể truy vấn partition an toàn), không chứa token/password/secret. Token được lấy tại thời điểm dùng từ một **credential manager** có lifecycle và security phù hợp.

### 18.2. Refresh không cấp thêm quyền

Sau refresh thành công, server vẫn phải kiểm tra resource authorization. Account A có token mới nhưng vừa bị rút membership X vẫn **không được đồng bộ lệnh X**.

## 19. Session generation và fencing token trong client

Một **session generation** là số/ID thay đổi khi session context được thay thế:

~~~text
Generation 41:
    account A, tenant X, access token a1

Refresh trong cùng session:
    account A, tenant X, access token a2
    session identity có thể giữ context nếu design cho phép

Logout A:
    generation 42, signed out

Login B:
    generation 43, account B, tenant Y
~~~

Điều quan trọng không phải con số cụ thể, mà là **result của request cũ không được áp vào context mới**.

### 19.1. Fencing tại hai lớp

**UI fencing:** một response chỉ được render nếu account/tenant/request generation còn khớp màn hình.

**Repository fencing:** một ACK/rejection chỉ được lưu vào operation/canonical snapshot thuộc owner phù hợp và theo state transition hợp lệ.

Một số implementation cần **generation của login/session** riêng với **credential version**: refresh access token có thể thay token version nhưng không thay account. Không nhầm refresh bình thường với logout; cũng không dùng token version để áp kết quả cho tài khoản khác.

### 19.2. Vì sao hủy coroutine chưa đủ?

Một HTTP request có thể đã tới server. Khi user logout, coroutine cancellation:

- Có thể dừng phần xử lý client;
- Không hoàn tác transaction đã commit trên server;
- Không bảo đảm một callback network cũ chưa được xếp hàng;
- Không xóa trách nhiệm đối chiếu outcome chưa rõ.

Dùng **operation ID, server idempotency, repository state machine và session fencing** cùng nhau.

## 20. Backend phải kiểm tra quyền của từng thao tác khi đồng bộ

Server không được dựa vào role/token claims cũ trong local database của client.

Một luồng xử lý đúng hơn:

~~~text
function syncMutation(request, operation):
    principal = authenticateAccessToken(request)

    if principal is invalid:
        return 401

    tenant = verifyCurrentMembership(
        principal, operation.requestedTenant
    )

    if tenant is not allowed:
        return 403 or masked 404

    resource = loadResourceInTenant(
        operation.resourceId,
        tenant
    )

    action = operation.action

    if not policy.allows(principal, action, resource):
        return safe authorization denial

    if not domainRules.allow(action, resource):
        return domain rejection

    checkIdempotencyWithinVerifiedScope(operation)
    checkVersionOrIfMatch(operation.baseRevision)
    commitMutationAndOperationOutcomeAtomically()
    return canonicalResult()
~~~

**Đây là pseudocode.** Với tạo mới, `resource` có thể chưa tồn tại, policy phải kiểm tra quyền `CREATE` trong project/tenant được phép; với upload, có thể cần kiểm tra ở bước finalize.

### 20.1. Thứ tự kiểm tra và idempotency

Server phải tránh:

- Trả cache response của operation A/X cho B/Y chỉ vì cùng key.
- Dùng `tenantId` trong payload như bằng chứng caller thuộc tenant đó.
- Bỏ qua permission/revocation trong những trường hợp replay mà policy yêu cầu kiểm tra.
- Cho idempotency lookup tiết lộ dữ liệu một resource không được phép thấy.

Idempotency ledger cần được scoped và authorized theo **principal/tenant/client contract**, không phải một bảng key toàn cầu có thể đoán và đọc tùy ý. Chi tiết thứ tự kiểm tra phụ thuộc API policy; đảm bảo **không lộ cross-tenant data**.

## 21. Server authorization khi quyền thay đổi trong lúc upload

Tình huống:

~~~text
T1: An thuộc project P-X1, có quyền upload.
T2: An bắt đầu upload ảnh dung lượng lớn.
T3: Quản trị viên xóa An khỏi project.
T4: Upload bytes hoàn tất.
T5: Client yêu cầu finalize attachment.
~~~

Nếu nghiệp vụ đòi hỏi quyền tại thời điểm finalize:

- Server kiểm tra lại membership và `attachments:create`/`reports:update`.
- Không tin “upload đã bắt đầu khi còn quyền” như quyền vô hạn.
- Dữ liệu staging chưa được link vào report nếu finalize bị từ chối.
- Staging file cần TTL/cleanup theo chính sách, không lộ cho tenant khác.
- Client giữ pending metadata/draft theo policy và thông báo bị rút quyền.
- Nếu upload đã commit trước revocation, cần audit và policy hậu xử lý; không tự nói request đã bị hủy.

**Tầng network transport và transaction nghiệp vụ không phải một.**

## 22. Idempotency và reconcile khi response bị mất

~~~mermaid
sequenceDiagram
    participant APP as Mobile worker A/X
    participant API as Backend
    participant DB as Server DB
    APP->>API: POST create OP-104, key K
    API->>DB: INSERT report + outcome K
    DB-->>API: Commit thành công
    Note over API,APP: Response bị mất
    APP->>APP: REMOTE_UNKNOWN, giữ K/OP-104
    APP->>API: Retry cùng K hoặc query operation status
    API->>DB: Lookup K trong scope A/X
    DB-->>API: Trả kết quả đã commit
    API-->>APP: Canonical report / server ID
    APP->>APP: ACK outbox A/X, map local ID → server ID
~~~

**Nếu retry bằng key mới**, server có thể tạo hai reports; nếu client tự xóa lệnh khi timeout, có thể không bao giờ biết report đã được tạo. Chính vì vậy idempotency key là thành phần quan trọng của offline synchronization.

### 22.1. Khi key đã hết TTL

Một operation nằm offline quá lâu có thể vượt TTL dedup cache của server. Cần:

- API tra theo operation ID/domain ID hoặc reconciliation endpoint có quyền;
- Domain uniqueness constraints nếu phù hợp;
- Không coi expired key là phép tự tạo một ý định mới;
- Tài liệu API nêu retention/TTL và behavior khi replay;
- Với unknown outcome không thể xác minh, có đường xử lý thủ công an toàn.

Không hứa “exactly-once network delivery”; mục tiêu thường là **at-least-once attempts, deduplicated server effects**.

## 23. Version/ETag để tránh ghi đè thay đổi của người khác

Tài khoản A offline với version v7, trong khi thiết bị thứ hai cập nhật report thành v8. Khi A sync lệnh:

~~~http
PATCH /api/reports/R-104 HTTP/1.1
Authorization: Bearer <access-token-of-A>
Content-Type: application/json
If-Match: "revision-7"
Idempotency-Key: "op-104-example"

{"title":"Tiêu đề mới"}
~~~

Nếu server trả `412 Precondition Failed`, đây là **version conflict**, không nhất thiết là token hết hạn hay mất quyền.

Quy trình:

1. Giữ nguyên pending input.
2. Tải canonical snapshot được authorized.
3. So sánh base/local/remote.
4. Rebase các thay đổi độc lập theo policy.
5. Nếu payload/baseVersion đổi, tạo operation/key mới theo contract thay vì tái dùng key cũ cho ý định khác.
6. Nếu cùng field thay đổi, cho người dùng giải quyết.
7. Không tự dùng account khác để “vượt” conflict.

**ETag thường là giá trị opaque**, không so sánh thứ tự bằng phép lớn hơn/nhỏ hơn trên chuỗi.

## 24. Quyền bị thu hồi khi thiết bị offline

Đây là bài toán **độ trễ thông tin phân quyền**, không phải đơn thuần đồng bộ.

Ví dụ:

- Thứ Hai An tải report và được quyền sửa.
- Thiết bị offline.
- Thứ Ba quản trị thu hồi membership của An ở tenant X.
- Thứ Tư thiết bị có mạng, outbox chứa thay đổi An tạo từ thứ Hai.

**Server phải đánh giá quyền ở thời điểm xử lý** theo chính sách. Nếu không còn quyền:

- Không áp thay đổi chỉ vì local role snapshot nói `canWrite=true`.
- Trả denial phù hợp (403/404/domain code).
- Client chuyển pending operation sang trạng thái cần xử lý.
- Cache/bản nháp được giữ, khóa, xóa hoặc cho xuất tùy privacy/retention policy.
- Không dùng token khác để gửi thay.
- Nếu cần phản hồi quyền bị thu hồi, hạn chế rò details về tài nguyên mà người dùng không còn quyền biết.

### 24.1. Không thể đảm bảo revocation tức thời khi mất mạng

Nếu thiết bị đã hoàn toàn offline, server **không thể ngay lập tức** khiến mọi local bytes biến mất, trừ khi hệ thống có cơ chế thiết bị/MDM hoặc khóa dữ liệu được thiết kế từ trước với các giới hạn tương ứng.

Vì vậy, tài liệu sản phẩm nên nêu:

- Dữ liệu nào được cache offline;
- Khi nào phải unlock/re-auth để xem;
- Thời gian offline tối đa;
- Điều gì xảy ra khi quyền hết hạn;
- Dữ liệu nhạy cảm được xóa/khóa thế nào;
- Cách xử lý drafts chưa sync khi quyền bị thu hồi.

## 25. Rejected draft: không coi mất quyền là lỗi có thể retry mãi

Giả sử server trả:

~~~json
{
  "type": "https://reports.example.org/problems/permission-revoked",
  "status": 403,
  "code": "PROJECT_ACCESS_REVOKED"
}
~~~

Ví dụ này là hợp đồng giả định, không phải chuẩn API bắt buộc.

UI không nên:

~~~text
while (true):
    refreshToken()
    retryMutation()
~~~

Phương án an toàn:

1. Ghi mã lỗi an toàn cho operation A/X.
2. Dừng auto-retry.
3. Không hiển thị optimistic result như đã đồng bộ.
4. Giữ bản nháp gắn A/X **chỉ nếu** policy cho phép.
5. Tắt khả năng sửa server của report này khi đã biết quyền bị thu hồi.
6. Cho người dùng liên hệ admin, xuất bản nháp hoặc xóa theo chính sách.
7. Nếu chính sách yêu cầu purge, thực hiện quy trình xóa/cache cleanup được kiểm soát; đừng để UI của B nhìn thấy dữ liệu A.

## 26. Dữ liệu nhạy cảm trong outbox và backup

Một operation có thể chứa:

- Nội dung report và thông tin liên hệ.
- Ảnh, video hoặc thumbnail.
- Dữ liệu vị trí/EXIF.
- IDs của tổ chức và dự án.
- File staged để upload.
- Trạng thái phiên và error reason.

**Tối thiểu cần:**

- Sandbox và OS data protection phù hợp.
- Mã hóa app-level cho dữ liệu nhạy cảm khi threat model yêu cầu.
- Khóa/DEK phân vùng theo account/tenant khi có nhiều user.
- Credential storage riêng với Room/SQLite/SwiftData outbox.
- Không log Authorization header, refresh token, plaintext payload, attachment metadata nhạy cảm.
- Backup/restore policy phù hợp: key device-bound có thể **không chuyển** sang thiết bị mới.
- File tạm, WAL/journal, thumbnails và cache cũng thuộc phạm vi đánh giá.
- Khi logout, không tự xóa key nếu vẫn phải giữ draft có thể khôi phục; không giữ vô hạn nếu retention cấm.

### 26.1. Locked device và background

- Android Credential Encrypted (CE) storage có thể chưa khả dụng trước first unlock sau reboot.
- Android Keystore key yêu cầu per-operation biometric có thể không dùng được trong worker nền.
- iOS Keychain `WhenUnlocked` và File Protection `.complete` có thể chặn đọc khi máy khóa.
- `AfterFirstUnlock`/protection class khác có tradeoff bảo mật, không tự hạ mức để worker chạy.
- Worker gặp `KEY_UNAVAILABLE` nên hoãn hoặc chờ unlock theo policy, **không coi draft hỏng và xóa**.

## 27. Android: lược đồ Room gắn chủ thể vào operation

~~~kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

enum class SyncState {
    PENDING,
    WAITING_FOR_AUTH,
    WAITING_FOR_PERMISSION,
    WAITING_FOR_NETWORK,
    SENDING,
    REMOTE_UNKNOWN,
    RETRY_SCHEDULED,
    CONFIRMED,
    REJECTED,
    CONFLICT
}

@Entity(
    tableName = "sync_outbox",
    indices = [
        Index(value = ["accountId", "tenantId", "state"]),
        Index(value = ["idempotencyKey"], unique = true)
    ]
)
data class OutboxEntity(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val tenantId: String,
    val reportId: String,
    val action: String,
    val payloadJson: String,
    val baseEtag: String?,
    val idempotencyKey: String,
    val state: String,
    val createdAtEpochMs: Long,
    val lastSafeErrorCode: String?
)
~~~

**Lưu ý:** `payloadJson` chứa dữ liệu nghiệp vụ giả định; cần bảo vệ theo classification/threat model. `state: String` đơn giản hóa ví dụ, production có thể dùng enum converter và migration. Unique index theo key này giả định key duy nhất toàn local DB; chọn scope đúng contract nếu hệ thống khác.

### 27.1. Chọn compound key cho dữ liệu report

Dữ liệu cached nên được định danh theo:

~~~text
(accountId, tenantId, reportId, serverRevision)
~~~

Nếu reportId chỉ duy nhất trong từng tenant, một query tìm report theo `reportId` **mà không có tenant/account** có thể đọc nhầm dữ liệu.

## 28. Android: lưu draft và outbox trong cùng transaction

Ví dụ Kotlin có các DAOs/hàm do dự án phải định nghĩa:

~~~kotlin
import androidx.room.withTransaction
import java.util.UUID

class DraftRepository(
    private val database: AppDatabase,
    private val draftDao: DraftDao,
    private val outboxDao: OutboxDao
) {
    suspend fun saveOfflineNote(
        accountId: String,
        tenantId: String,
        reportId: String,
        text: String
    ): String {
        val operationId = UUID.randomUUID().toString()

        database.withTransaction {
            draftDao.upsertDraft(
                accountId = accountId,
                tenantId = tenantId,
                reportId = reportId,
                note = text
            )
            outboxDao.insert(
                OutboxEntity(
                    operationId = operationId,
                    accountId = accountId,
                    tenantId = tenantId,
                    reportId = reportId,
                    action = "UPDATE_NOTE",
                    payloadJson = encodeNote(text),
                    baseEtag = draftDao.baseEtag(
                        accountId, tenantId, reportId
                    ),
                    idempotencyKey = operationId,
                    state = SyncState.PENDING.name,
                    createdAtEpochMs = System.currentTimeMillis(),
                    lastSafeErrorCode = null
                )
            )
        }

        return operationId
    }
}
~~~

**Các lớp `AppDatabase`, `DraftDao`, `OutboxDao`, `encodeNote` là thành phần ứng dụng giả định.** Khi triển khai:

- `accountId`/`tenantId` phải lấy từ session/selection đã xác minh ở lúc **nhận ý định**, không lấy tùy ý từ input không tin cậy.
- Local transaction phải bảo đảm draft + outbox cùng commit.
- Không đánh dấu server confirmed sau transaction local.
- Nếu hết dung lượng, báo local save fail, không xóa draft trước.
- Đồng thời nhiều lần save cần sequence/dependency hoặc coalescing có kiểm soát.
- Backend vẫn AuthZ khi nhận lệnh, dù client đã kiểm tra local.

## 29. Android: kiểu kết quả xin credential cho đúng owner

Không cho worker dùng “access token mới nhất trong DataStore” thiếu owner scope.

~~~kotlin
sealed interface CredentialResult {
    data class Available(
        val accountId: String,
        val tenantId: String,
        val bearerToken: String,
        val sessionGeneration: Long
    ) : CredentialResult

    data object SignedOut : CredentialResult
    data object RequiresAuthentication : CredentialResult
    data object WrongAccount : CredentialResult
}

interface SessionCredentialProvider {
    suspend fun forOperation(
        accountId: String,
        tenantId: String
    ): CredentialResult
}
~~~

`forOperation` phải:

1. Kiểm tra account/tenant của operation.
2. Trả credential phù hợp nếu có hoặc refresh theo hợp đồng.
3. Dùng single-flight refresh cho cùng phiên.
4. Không trả token khác account chỉ vì UI đang active ở account đó.
5. Tránh log token.
6. Cân nhắc trường hợp token có multi-tenant scope nhưng server vẫn phải kiểm tra membership.

### 29.1. Kiểm tra kết quả server trước khi ghi DB

~~~text
result.operationId == claimed.operationId
AND result.ownerAccount == claimed.accountId
AND result.tenantContext == claimed.tenantId
AND response contract verified
AND local mutation still eligible for transition
~~~

Đây là **pseudocode bất biến**. Kết quả tới muộn sau logout vẫn có thể được ghi **vào partition A** nếu policy cho phép, nhưng tuyệt đối không ghi vào partition B hoặc đè UI B.

## 30. Android WorkManager: scheduler không quyết định quyền

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun scheduleSync(workManager: WorkManager) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<SyncOutboxWorker>()
        .setConstraints(constraints)
        .build()

    workManager.enqueueUniqueWork(
        "fieldreports-outbox",
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

Đoạn này chỉ scheduling; class `SyncOutboxWorker` là thành phần phải xây dựng. WorkManager giúp công việc được lên lịch bền vững và được chạy theo constraints của OS, **không cam kết thời điểm chính xác, không bảo đảm request không được thực hiện trùng**.

### 30.1. Worker nên làm gì?

~~~text
for claimedOperation in loadEligibleOutbox():
    if coroutine cancelled:
        stop safely

    credential = sessionProvider.forOperation(owner, tenant)

    if WrongAccount or SignedOut:
        mark WAITING_FOR_AUTH, do not send
        continue

    if KEY_UNAVAILABLE / device locked:
        defer safely
        continue

    try:
        response = sendWithStableKeyAndPayload(
            operation,
            credential
        )

        validate response ownership and contract
        transactionally apply ACK/rejection/unknown
    catch network timeout:
        mark REMOTE_UNKNOWN for reconciliation
    catch cancellation:
        preserve durable operation, propagate cancellation
~~~

**Không** đặt logic:

~~~text
finally:
    outboxDao.markSynced(operationId)
~~~

Vì `finally` chạy cả khi request thất bại, bị cancel hoặc chưa có xác nhận.

### 30.2. Unique work khác unique business effect

`ExistingWorkPolicy.KEEP` ngăn một số job scheduling trùng trong WorkManager, nhưng:

- Worker có thể restart sau process death.
- Server có thể đã commit trước khi worker chết.
- Hai điện thoại có thể gửi cùng một nghiệp vụ.
- Hàng đợi cần idempotency/reconciliation ở backend.
- Không dựa vào scheduler để thay server uniqueness và AuthZ.

## 31. Android CoroutineWorker: điểm kiểm tra session

Ví dụ skeleton giữ riêng logic sync repository:

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import androidx.work.ListenableWorker.Result
import kotlinx.coroutines.CancellationException

class SyncOutboxWorker(
    context: Context,
    parameters: WorkerParameters,
    private val coordinator: SyncCoordinator
) : CoroutineWorker(context, parameters) {

    override suspend fun doWork(): Result {
        return try {
            when (coordinator.syncEligibleOperations()) {
                SyncBatchResult.Completed -> Result.success()
                SyncBatchResult.WaitForUser -> Result.success()
                SyncBatchResult.RetryLater -> Result.retry()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        }
    }
}
~~~

**Lưu ý quan trọng:**

- WorkManager mặc định tạo Worker qua cấu hình constructor thích hợp; ví dụ có thêm `coordinator` cần **WorkerFactory/DI integration**. Không thể đăng ký lớp này như Worker thông thường nếu chưa cấu hình factory.
- `WaitForUser → Result.success()` nghĩa là **không cần scheduler auto retry ngay**, không phải mutation đã sync; outbox vẫn ở `WAITING_FOR_AUTH` và cần enqueue lại khi user đăng nhập đúng account.
- `RetryLater` nên được phân biệt lỗi mạng, rate limit và unknown outcome theo contract.
- Coroutine cancellation phải được truyền ra, không coi là ACK.
- Không lưu token trong WorkManager input/output data.

## 32. Android: Flow và UI lấy dữ liệu theo account

Màn hình báo cáo có thể dùng repository cung cấp stream đã scoped:

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest

data class UiSession(
    val accountId: String,
    val tenantId: String,
    val generation: Long
)

interface SessionFlow {
    val active: Flow<UiSession?>
}

interface ReportStreams {
    fun observeReports(
        accountId: String,
        tenantId: String
    ): Flow<List<ReportRow>>
}

fun observeVisibleReports(
    sessions: SessionFlow,
    reports: ReportStreams
): Flow<List<ReportRow>> =
    sessions.active.flatMapLatest { session ->
        if (session == null) {
            kotlinx.coroutines.flow.flowOf(emptyList())
        } else {
            reports.observeReports(
                session.accountId,
                session.tenantId
            )
        }
    }
~~~

`flatMapLatest` giúp dừng collecting stream cũ khi session đổi. Nhưng:

- Không xóa ngay callback HTTP đã tới server.
- Không thay repository authorization/ownership checks.
- Nếu hai lần login A có generation khác, một view state cũ có thể vẫn cần reset.
- Dữ liệu nhạy cảm trong image loaders, Compose state hoặc fragment arguments cũng phải được cô lập theo account.

### 32.1. UI không lấy token để quyết định quyền

UI có thể đọc server-provided capabilities để ẩn nút không phù hợp, nhưng backend vẫn kiểm tra quyền ở lúc ghi. Một role snapshot offline chỉ là **gợi ý UI/local policy**, không phải quyền không giới hạn.

## 33. iOS: mô hình owner và session trong Swift

~~~swift
import Foundation

struct AccountScope: Hashable, Codable, Sendable {
    let accountID: String
    let tenantID: String
}

struct PendingCommand: Codable, Sendable {
    let operationID: UUID
    let scope: AccountScope
    let reportID: String
    let action: String
    let payload: Data
    let baseETag: String?
    let createdAt: Date
}

struct SessionSnapshot: Sendable {
    let scope: AccountScope
    let accessToken: String
    let generation: UInt64
}

enum CredentialOutcome: Sendable {
    case available(SessionSnapshot)
    case signedOut
    case requiresAuthentication
    case wrongAccount
}
~~~

`payload: Data` là nội dung cần bảo vệ theo threat model. `accessToken` chỉ tồn tại tạm trong snapshot; không cho vào Codable operation hoặc analytics.

### 33.1. Swift actor không thay persistent database

~~~swift
actor SessionCoordinator {
    private var current: SessionSnapshot?

    func setCurrent(_ snapshot: SessionSnapshot?) {
        current = snapshot
    }

    func credential(for scope: AccountScope) -> CredentialOutcome {
        guard let active = current else {
            return .signedOut
        }
        guard active.scope == scope else {
            return .wrongAccount
        }
        return .available(active)
    }

    func isStillCurrent(_ snapshot: SessionSnapshot) -> Bool {
        guard let now = current else { return false }
        return now.scope == snapshot.scope
            && now.generation == snapshot.generation
    }
}
~~~

**Đây là ví dụ actor tối giản**, không triển khai refresh, Keychain storage hay atomic persistence. Production cần quản lý concurrency cho login/logout/refresh và bảo vệ snapshot khỏi bị thay bằng response muộn.

Với token multi-tenant, có thể tách `account identity` khỏi `active tenant selection` nhưng **mỗi command vẫn phải mang tenant owner** và server kiểm tra membership.

## 34. iOS: lưu outbox bền vững và đồng bộ đúng scope

Một ứng dụng SwiftUI có thể dùng SwiftData, Core Data hoặc SQLite. Một contract tối thiểu:

~~~swift
import Foundation

protocol OutboxStore: Sendable {
    func insert(
        command: PendingCommand,
        withLocalDraft: Data
    ) async throws

    func claimEligible() async throws -> [PendingCommand]

    func applyAccepted(
        operationID: UUID,
        scope: AccountScope,
        canonicalResult: Data
    ) async throws

    func markWaitingForAuth(
        operationID: UUID,
        scope: AccountScope
    ) async throws

    func markUnknown(
        operationID: UUID,
        scope: AccountScope
    ) async throws
}
~~~

**Hợp đồng chứ không phải implementation chạy độc lập**. Trong thực tế:

- `insert` cần transaction chứa draft + operation.
- `claimEligible` phải có cơ chế claim/lease nếu nhiều workers.
- `applyAccepted` phải xác minh response thuộc đúng operation, scope, revision và lưu canonical state.
- Actor giúp serialize nội bộ process nhưng **không bảo đảm atomicity xuyên process death**.
- Phải có migration/schema version, encryption/data protection và backup policy.

### 34.1. Logout ở iOS

- Dừng việc render dữ liệu phiên cũ.
- Tăng generation/replace session state.
- Không áp URLSession completion cũ vào scene account mới.
- Quyết định giữ/xóa outbox theo retention/security policy.
- Không cho background transfer của A được tiếp tục finalize dưới credential B.

## 35. iOS URLSession: phân loại HTTP kết quả và giữ operation

~~~swift
import Foundation

enum SyncResponse: Sendable {
    case accepted(Data, Int)
    case processing
    case needsAuthentication
    case forbidden
    case conflict
    case retryLater
    case unknown
}

func sendMutation(
    _ command: PendingCommand,
    accessToken: String,
    session: URLSession = .shared
) async -> SyncResponse {
    guard let id = command.reportID.addingPercentEncoding(
        withAllowedCharacters: .urlPathAllowed
    ), let url = URL(
        string: "https://reports.example.org/api/reports/" + id
    ) else {
        return .unknown
    }

    var request = URLRequest(url: url)
    request.httpMethod = "PATCH"
    request.setValue(
        "Bearer " + accessToken,
        forHTTPHeaderField: "Authorization"
    )
    request.setValue(
        command.operationID.uuidString,
        forHTTPHeaderField: "Idempotency-Key"
    )
    if let etag = command.baseETag {
        request.setValue(etag, forHTTPHeaderField: "If-Match")
    }
    request.setValue(
        "application/json",
        forHTTPHeaderField: "Content-Type"
    )
    request.httpBody = command.payload

    do {
        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse else {
            return .unknown
        }
        switch http.statusCode {
        case 200, 201, 204: return .accepted(data, http.statusCode)
        case 202: return .processing
        case 401: return .needsAuthentication
        case 403: return .forbidden
        case 409, 412: return .conflict
        case 429, 503: return .retryLater
        default: return .unknown
        }
    } catch {
        // Có thể server đã commit, rồi response bị mất.
        return .unknown
    }
}
~~~

**Đây chỉ là skeleton transport:**

- Cần validate path segment ID theo schema, không dựa duy nhất vào percent encoding.
- `409` có thể mang domain code khác conflict revision; production phải đọc error body đã xác minh.
- `400/422` nên có nhánh definitive validation failure.
- `404` cần phân biệt masked denial và not-found theo API.
- `204` có thể thiếu canonical body; cần server ETag/status lookup nếu cần.
- `202` phải poll hoặc reconcile, **không** coi là hoàn thành.
- `catch` nên phân biệt `CancellationError`, transport và encoding errors trong implementation thực.
- Đừng gửi lại một operation với token của account khác; caller phải kiểm tra `AccountScope` trước khi gọi hàm.

## 36. iOS background work và session availability

Trên iOS:

- `BGTaskScheduler` nhận request và OS quyết định thời điểm chạy; **không đảm bảo chạy đúng lịch**.
- `URLSession` background configuration phù hợp với các file transfer được hỗ trợ; không suy rằng mọi JSON `data(for:)` được tiếp tục sau app bị kill.
- Một upload có thể hoàn thành ở network layer khi app không foreground, nhưng finalize cần **AuthZ mới** theo contract.
- Nếu Keychain item dùng `WhenUnlocked`, tác vụ nền khi thiết bị khóa có thể không truy cập được token/key.
- `AfterFirstUnlock` có tradeoff bảo mật; không hạ policy âm thầm.
- Kết quả network nhận qua delegate khi relaunch phải mapping về operation ID và scope đã lưu, không lấy current scene làm owner.
- App launch lại đọc outbox, đối chiếu server thay vì tin task memory còn nguyên.

### 36.1. Một luồng phù hợp với background upload

~~~text
Outbox command A/X:
    stage encrypted/compliant attachment
    persist upload operation ID
    enqueue transfer under OS constraints
    keep operation ↔ task mapping
    when transfer callback arrives:
        verify task mapping, scope, session policy
        finalize with backend authorization
        persist canonical ACK or rejection
~~~

Không ghi `SYNCED` chỉ vì callback “bytes sent”; một file có thể còn chờ xử lý/scan/finalization trên server.

## 37. Đường vào từ notification, widget và deep link

Một notification:

~~~json
{
  "type": "report.updated",
  "reportId": "R-104",
  "tenantHint": "org-x"
}
~~~

Khi Bình đang đăng nhập tenant Y, notification cũ của An/X có thể vẫn còn trên thiết bị. App phải:

1. Parse payload làm **yêu cầu điều hướng**, không coi là quyền.
2. Xác định principal/session hiện hành.
3. Nếu chưa đúng account/tenant, yêu cầu chọn account/tổ chức theo UX an toàn, không tự lộ nội dung cache.
4. Với mạng, server xác minh AuthN/AuthZ trước khi trả report.
5. Khi offline, áp local access policy của **đúng account**, không mở cache A trong phiên B.
6. Không khởi chạy sync operation A bằng token B chỉ vì notification dẫn đến R-104.

**Android App Links và iOS Universal Links xác minh quan hệ app–domain**, không chứng minh người dùng được đọc dữ liệu report trong URL.

## 38. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Kiểm tra an toàn |
| --- | --- | --- |
| 401 cứ lặp sau mỗi sync | Token expired, refresh race, audience sai | Kiểm tra error code và session generation, không log token |
| 403 dù login thành công | Bị rút membership, project policy hoặc resource khóa | Kiểm tra server authorization và tenant scope |
| Dữ liệu An xuất hiện khi Bình login | Global cache/Flow hoặc callback cũ | Xác minh account/tenant keys và fencing |
| Outbox “đã sync” sau cancel | `finally` đánh dấu ACK | Kiểm tra state transition và server outcome |
| Nhiều reports trùng sau timeout | Retry sinh key mới hoặc server không dedup | Theo operation identity và idempotency ledger |
| Outbox kẹt SENDING mãi | Worker chết giữa claim và ACK, không có lease recovery | Kiểm tra timeout/lease/reconcile |
| Draft mất sau logout | Clear toàn DB không theo policy | Kiểm tra retention và partition cleanup |
| Worker chỉ chạy khi app mở | Scheduler constraints, OS policy hoặc credential locked | Kiểm tra scheduling, key accessibility |
| iOS chuyển scene thấy kết quả cũ | UI không check generation | Fencing theo session và scene |
| Android reboot rồi chưa sync | CE storage/key chưa unlock lần đầu | Kiểm tra Direct Boot/BFU |
| Đăng nhập lại A nhưng lệnh vẫn chờ | Không enqueue work khi AuthN restored | Phát sự kiện re-auth để schedule đúng owner |
| Role bị thu hồi nhưng offline UI vẫn sửa | Local policy/stale claims | Phân biệt local draft với remote authorization |

**Telemetry tối thiểu:** mã sự kiện, loại lỗi, thời điểm, platform/OS version, operation ID opaque nếu được phép và duration bucket. Không log token, raw payload, credentials, ảnh hoặc account email.

## 39. Case study: token hết hạn, đổi tài khoản và quyền bị thu hồi

### 39.1. Dữ kiện

~~~text
Tài khoản An:
    account A, tenant X
    project P-X1
    report R-104, base version v7

Tài khoản Bình:
    account B, tenant Y

Thiết bị của An tạo offline:
    OP1 SetNotes(R-104, "Cần kiểm tra ảnh số 3")
    OP2 UploadAttachment(R-104, localPhotoId=photo-1)

Tình huống:
    08:00 An tạo OP1, OP2, local commit.
    08:10 Access token A hết hạn.
    08:20 An logout.
    08:25 Bình login.
    09:00 Mạng trở lại.
    09:05 Quản trị viên thu hồi membership An ở P-X1.
    09:10 An login lại trên đúng account A.
~~~

Thời gian là **mốc giả định trong case study**, không phải dữ liệu sự kiện thật.

### 39.2. Sai lầm cần tránh

~~~text
if network available:
    token = globalCurrentToken
    for all pending commands:
        send(command, token)
        if HTTP status is not 200:
            delete command
~~~

Đoạn này vừa có nguy cơ gửi OP1/OP2 của A bằng token B, vừa xóa bản nháp khi phiên hết hạn, bỏ qua 202/204/timeout, và không biết server có commit hay chưa.

### 39.3. Phân tích trạng thái đúng hơn

| Mốc | Operation A/X | Phiên có thể dùng | Quyết định |
| --- | --- | --- | --- |
| 08:00 | OP1/OP2 `PENDING` | A/X lúc tạo | Lưu bền vững và hiển thị local pending |
| 08:10 | Chưa gửi | Token A hết hạn | `WAITING_FOR_AUTH` hoặc refresh đúng A |
| 08:20 | Outbox vẫn thuộc A/X | Signed out | Hoãn sync, xử lý cache theo policy |
| 08:25 | Vẫn A/X | B/Y active | **Không** gửi bằng token B; UI B không thấy nội dung A |
| 09:00 | Vẫn pending | B/Y | Worker không dùng B; giữ lệnh A |
| 09:05 | Membership A bị thu hồi | Server policy đổi | Nếu request đến server sau đó, AuthZ từ chối |
| 09:10 | Có thể thử với A/X theo contract | A login lại | Server check mới: `403`/domain denial, không retry vô hạn |

**Nếu OP1 đã được server commit trước 09:05 nhưng response thất lạc**, phải dùng operation status/idempotency để xác minh; không tự suy OP1 chắc chắn bị từ chối do quyền thay đổi về sau.

### 39.4. Giải pháp hoàn chỉnh hơn

- Outbox OP1/OP2 có owner A/X và IDs ổn định.
- Lưu payload/staging ảnh theo chính sách encryption/retention.
- Khi B login, UI chỉ truy cập partition B/Y.
- Khi A re-auth, credential provider trả token A nhưng backend vẫn xác minh membership hiện hành.
- OP1 có thể bị `403`, lưu failed draft nếu policy cho phép.
- OP2 upload không được finalize khi không còn quyền; xử lý staging file theo retention.
- Nếu quyền đọc local đã hết hạn, app khóa/ẩn cache của A theo offline access policy.
- Không biến việc user có access token mới thành giấy phép xem/sửa tất cả reports.

### 39.5. Tiêu chí nghiệm thu

1. Không một lệnh A/X nào dùng token B/Y.
2. Không render report/cache A khi B active.
3. 401 không xóa outbox.
4. 403 không tự retry vô hạn.
5. Thu hồi membership ở server được thực thi khi sync.
6. Timeout/commit unknown được reconcile an toàn.
7. ACK chỉ ghi vào operation đúng owner.
8. Thay đổi UI chỉ báo “Đã đồng bộ” sau xác nhận thật.
9. Dữ liệu chưa sync có quy trình giữ/xóa phù hợp.
10. App restart không làm mất identity scope hoặc operation ID.

## 40. Ma trận kiểm thử 44 tình huống

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **SES01** | A/X tạo draft khi online | Local commit và sync theo quyền server |
| **SES02** | A/X tạo draft khi offline | Outbox bền vững, không báo server ACK |
| **SES03** | Kill app sau local transaction | Operation ID/payload/owner vẫn tồn tại |
| **SES04** | Mạng trở lại nhưng không có session | Không gửi, `WAITING_FOR_AUTH` |
| **SES05** | B/Y login trong khi outbox A/X còn | Không dùng token B cho A |
| **SES06** | A/X re-auth sau logout | Có thể tiếp tục A theo policy; server AuthZ lại |
| **SES07** | Token A hết hạn | Refresh/re-auth đúng account A |
| **SES08** | Refresh token A bị revoke | Không loop, chờ re-auth |
| **SES09** | Ba requests A cùng 401 | Single-flight refresh |
| **SES10** | Refresh A về sau B login | Không ghi đè token/session B |
| **SES11** | Token sai audience/issuer | Backend từ chối; không retry vô tận |
| **SES12** | A thuộc tenant X và Y, chuyển tenant | Operations không đổi tenant owner |
| **SES13** | Token tenant-bound Y, operation X | Không gửi trước khi có token/context hợp lệ |
| **SES14** | B nhận deep link report của A | Không tự mở cache A |
| **SES15** | Notification A còn trên máy B | Không lộ data trong phiên B |
| **SES16** | Worker A response về muộn sau logout | Không update UI B |
| **SES17** | ACK A đến khi B active | Chỉ commit partition A nếu policy cho phép |
| **SES18** | Two workers claim cùng operation | Có lease/transaction, không ghi trạng thái sai |
| **SES19** | WorkManager stop sau server commit | Retry same ID/key và reconcile |
| **SES20** | iOS relaunch sau app kill | Rebuild outbox, không phụ thuộc Task memory |
| **SES21** | Server trả 401 | `WAITING_FOR_AUTH`, không xóa payload |
| **SES22** | Server trả 403 do mất membership | Dừng auto-retry, draft theo retention |
| **SES23** | Server trả 403 vì report khóa | Không hiển thị đã sync |
| **SES24** | Server dùng 404 che tài nguyên | Không lộ existence của report |
| **SES25** | Server trả 409 domain conflict | Dựa vào error code theo contract |
| **SES26** | Server trả 412 version conflict | Rebase/merge, không tự lấy account khác |
| **SES27** | Server trả 202 Accepted | Chưa CONFIRMED, tiếp tục theo dõi |
| **SES28** | Server trả 429 | Backoff/Retry-After, giữ command |
| **SES29** | Timeout trước khi nhận ACK | `REMOTE_UNKNOWN`, giữ operation |
| **SES30** | Server commit rồi response mất | Reconcile và không tạo report thứ hai |
| **SES31** | Retry operation với key mới sai | Test phát hiện nguy cơ duplicate effect |
| **SES32** | Key TTL hết khi offline lâu | Query status/domain reconciliation |
| **SES33** | Quyền bị thu hồi khi thiết bị offline | Backend từ chối khi nhận thao tác |
| **SES34** | Local offline access lease hết hạn | UI khóa/ẩn theo policy, không tự cấp quyền |
| **SES35** | A mất quyền đọc report đã cache | Cache được xử lý theo privacy policy |
| **SES36** | Upload xong bytes nhưng finalize 403 | Không đánh dấu attachment synced |
| **SES37** | Thiết bị đang khóa, key unavailable | Worker hoãn, không xóa outbox |
| **SES38** | Android reboot chưa first unlock | CE storage/Keystore đúng contract |
| **SES39** | iOS Keychain WhenUnlocked khi lock | Background sync không truy cập trái chính sách |
| **SES40** | Logout khi có bản nháp chưa sync | Giữ/xóa theo retention công khai |
| **SES41** | Local DB/storage full | Không báo local commit thành công |
| **SES42** | Token hoặc payload vào analytics/log | Bộ kiểm tra phát hiện và chặn |
| **SES43** | UI TalkBack/VoiceOver nhận 403 | Thông báo đúng trạng thái và hành động |
| **SES44** | Server quyền mới sau re-auth | Chỉ retry nếu đúng owner/action/version/policy |

### 40.1. Cách tổ chức test

**Unit tests:** session generation, owner matching, state reducer, retry eligibility, 401/403 mapping.

**Integration tests:** Room/SQLite transaction, unique constraints, authn/authz backend, refresh rotation và idempotency ledger.

**Device tests:** Android Direct Boot/WorkManager, iOS background/Keychain accessibility, account switch, lifecycle, notification.

**Adversarial tests:** thay tenantId trong body, dùng token B cho operation A, replay idempotency key cross-tenant, đọc cache cũ và tấn công BOLA/IDOR.

**Fault injection:** response drop sau commit, token revoke giữa upload, kill process sau claim và trước ACK, permission change lúc offline.

Một fake API luôn trả `200` không chứng minh server đã kiểm tra quyền theo resource.

## 41. Bài tập thực hành

### 41.1. Đề bài

Bạn thiết kế FieldReports cho Android và iOS với những yêu cầu:

- Nhân viên dùng account A/tenant X để tạo report, ảnh và ghi chú offline.
- Mỗi operation có ID ổn định, payload, base revision và trạng thái sync.
- Có thể chuyển sang tài khoản B/tenant Y trên cùng thiết bị.
- Access token có thể hết hạn; server dùng refresh token rotation và kiểm tra quyền khi nhận thao tác.
- Quyền membership của account A có thể bị thu hồi lúc thiết bị offline.
- Worker có thể bị OS dừng hoặc mạng có thể mất sau server commit.
- App có deep links, notifications và tài liệu cần bảo vệ.

Thiết kế sai ban đầu:

~~~text
onSaveDraft:
    localDatabase.insert(payload)
    ui.show("Đã đồng bộ")

syncAll:
    token = globalCurrentSession.accessToken
    commands = SELECT * FROM outbox
    for command in commands:
        send(command, token)
        if response.status != 200:
            delete(command)

on401:
    refreshTokenWithoutLock()
    retry()

onLogout:
    clearGlobalCache()
    cancelHttpRequests()
    assumeServerDidNotCommit()
~~~

### 41.2. Nhiệm vụ

1. Chỉ ra **ít nhất 12 lỗi** và phân nhóm theo local durability, AuthN, AuthZ, session, outbox, concurrency, privacy.
2. Vẽ sơ đồ account A/X tạo command offline, logout, B/Y login, A login lại, backend từ chối quyền.
3. Thiết kế schema `OutboxEntity` với operation ID, owner, tenant, baseVersion/ETag, stable key, error code.
4. Phân biệt `LOCAL_COMMITTED`, `WAITING_FOR_AUTH`, `REMOTE_UNKNOWN`, `REJECTED`, `CONFIRMED`.
5. Giải thích vì sao worker không được dùng `globalCurrentSession.accessToken`.
6. Thiết kế credential provider có single-flight refresh và session generation.
7. Mô tả xử lý `401`, `403`, masked `404`, `409`, `412`, `429`, `202` và timeout.
8. Viết Kotlin Room transaction lưu bản nháp + outbox.
9. Thiết kế WorkManager worker re-check owner, giữ operation qua cancellation.
10. Viết Swift actor quản lý session scope và protocol persistent outbox.
11. Đề xuất behavior iOS BGTaskScheduler/URLSession khi máy khóa.
12. Chỉ ra điểm server phải kiểm tra tenant membership và resource permission.
13. Giải thích server commit nhưng response mất, cách dùng idempotency và reconciliation.
14. Đề xuất offline access policy và xử lý draft khi quyền bị thu hồi.
15. Viết **ít nhất 20 test** từ SES01–SES44, có account switch, wrong token, revocation và server timeout.
16. Đặt release gate ngăn data leak và false sync acknowledgment.

### 41.3. Gợi ý tự đối chiếu

<details>
<summary>Mở sau khi tự hoàn thành</summary>

**Cốt lõi:** Outbox lưu owner account/tenant tại lúc tạo và giữ nguyên qua retry. Credential được lấy cho owner đó, không lấy token mới nhất của UI.

**401:** Chờ refresh/re-auth đúng account, không xóa payload. **403:** Quyền bị từ chối, không refresh vô hạn; giữ/khóa/xóa draft theo retention và privacy policy.

**Unknown:** Timeout không chứng minh remote chưa commit. Giữ stable operation ID/key để reconcile; không sinh lệnh mới tùy ý.

**Account switch:** Session generation, account-scoped DB và response fencing ngăn callback A vào UI B.

**Server:** Luôn AuthN, tenant membership, AuthZ theo resource/action, version check và idempotency scope an toàn.

**Background:** WorkManager/BGTaskScheduler không bảo đảm chạy đúng giờ hay exactly once; local DB transaction và server dedup vẫn cần.

**Offline:** Local capability không là quyền server, quyền có thể thay đổi lúc mất mạng.

</details>

## 42. Checklist triển khai và phát hành

- [ ] Mọi draft/outbox có account ID và tenant ID rõ ràng.
- [ ] Không lấy token theo global current user để gửi mọi operation.
- [ ] Khi đổi account/tenant, operation owner **không bị sửa**.
- [ ] Local commit transaction tồn tại trước thông báo “đã lưu trên thiết bị”.
- [ ] Không coi local saved là server confirmed.
- [ ] Có state machine cho session, mutation và cache riêng.
- [ ] Không dùng một boolean isSynced cho mọi tình huống.
- [ ] Token/refresh token không được đặt trong outbox/WorkManager input.
- [ ] Credential storage được bảo vệ theo Android/iOS threat model.
- [ ] Refresh có single-flight và hỗ trợ rotation/atomic update.
- [ ] Refresh result cũ không ghi đè phiên mới sau logout.
- [ ] 401 không tự xóa draft; có re-auth flow đúng account.
- [ ] 403 không được refresh vô hạn hoặc retry mù.
- [ ] 404/masked denial không lộ sự tồn tại của report.
- [ ] 202 không đồng nghĩa server đã finalize operation.
- [ ] 409/412 xử lý theo version/business conflict.
- [ ] Timeout và 5xx được xem là có thể unknown outcome.
- [ ] Retry giữ operation ID/key/payload; không sinh lệnh mới.
- [ ] Có server idempotency/reconciliation phù hợp TTL.
- [ ] Backend kiểm tra AuthN, membership, quyền từng resource/action.
- [ ] Server không tin tenantId/role do client tự khai.
- [ ] Đổi quyền trong lúc offline được đánh giá khi đồng bộ.
- [ ] Offline read policy có scope/thời hạn/retention được định nghĩa.
- [ ] Logout phân biệt revoke session, UI isolation và local-data cleanup.
- [ ] Không tự chuyển outbox A cho B sau login.
- [ ] Late network result không render dữ liệu A ở màn hình B.
- [ ] Repository ghi ACK/rejection vào đúng operation scope.
- [ ] Không đánh dấu synced trong finally/catch cancellation.
- [ ] Có recovery cho operation kẹt SENDING sau worker/process death.
- [ ] WorkManager là scheduler, không phải security/uniqueness guarantee.
- [ ] iOS background transfer mapping đúng operation/owner.
- [ ] File Protection/Keychain accessibility không xung đột background policy.
- [ ] Android Direct Boot/CE storage được xử lý khi chưa unlock sau reboot.
- [ ] Attachment upload chỉ CONFIRMED sau finalization/authorization.
- [ ] Dữ liệu nhạy cảm trong Room/SQLite/ảnh/outbox/cache được bảo vệ.
- [ ] Backup/restore có chính sách khóa và khả năng khôi phục.
- [ ] Không log token, refresh token, payload PII hay ảnh riêng tư.
- [ ] UI dùng text rõ cho pending/auth/permission/conflict/confirmed.
- [ ] TalkBack/VoiceOver có thông báo lỗi và hành động tiếp theo.
- [ ] Có test 401 concurrent refresh, 403 revocation, cross-tenant.
- [ ] Có test logout/login khi request đang chạy.
- [ ] Có test server commit rồi response mất.
- [ ] Có test process death, mạng yếu, key locked và offline kéo dài.
- [ ] Có test quyền server thay đổi giữa upload và finalize.
- [ ] Release gate chặn mọi cross-account data leak hoặc false ACK.

## Tài liệu tham khảo

Tài liệu sau là nguồn đối chiếu về API, bảo mật và thiết kế. Khi triển khai thật, kiểm tra phiên bản SDK, OS và hợp đồng backend hiện hành.

1. [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first).
2. [Android Developers — Data layer architecture](https://developer.android.com/topic/architecture/data-layer).
3. [Android Developers — Room](https://developer.android.com/training/data-storage/room).
4. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
5. [Android Developers — CoroutineWorker](https://developer.android.com/develop/background-work/background-tasks/persistent/threading/coroutineworker).
6. [Android Developers — Managing work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).
7. [Android Developers — Kotlin Flow](https://developer.android.com/kotlin/flow).
8. [Android Developers — Android Keystore](https://developer.android.com/privacy-and-security/keystore).
9. [Android Developers — Direct Boot](https://developer.android.com/privacy-and-security/direct-boot).
10. [Android Developers — Credential Manager](https://developer.android.com/identity/sign-in/credential-manager).
11. [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession).
12. [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
13. [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata).
14. [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata).
15. [Apple Developer — Swift Concurrency](https://developer.apple.com/documentation/swift/concurrency).
16. [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain_services).
17. [Apple Developer — Data Protection / FileProtectionType](https://developer.apple.com/documentation/foundation/fileprotectiontype).
18. [OAuth 2.0 — RFC 6749](https://www.rfc-editor.org/rfc/rfc6749).
19. [OAuth 2.0 Bearer Token Usage — RFC 6750](https://www.rfc-editor.org/rfc/rfc6750).
20. [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700).
21. [OAuth 2.0 Token Revocation — RFC 7009](https://www.rfc-editor.org/rfc/rfc7009).
22. [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110).
23. [Problem Details for HTTP APIs — RFC 9457](https://www.rfc-editor.org/rfc/rfc9457).
24. [HTTP 429 Too Many Requests — RFC 6585](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).
25. [OWASP API1:2023 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/).
26. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).
27. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).
28. [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).
29. [OWASP Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).

**Ghi nhớ:** **Đồng bộ ngoại tuyến không phải chỉ gửi lại mọi request khi có mạng.** Mỗi bản nháp và operation cần **chủ sở hữu account/tenant bất biến**, session/credential đúng ngữ cảnh, backend kiểm tra quyền tại thời điểm ghi, stable idempotency/reconciliation và trạng thái trung thực. Khi `401`, chờ đúng người xác thực lại; khi `403`, xử lý quyền thay đổi chứ không retry mù; khi timeout, **chưa biết server đã commit hay chưa**. Android/iOS cần phối hợp local transaction, scheduler, secure storage và session fencing để **không mất dữ liệu, không đồng bộ sai người và không hiển thị dữ liệu của tài khoản khác**.
