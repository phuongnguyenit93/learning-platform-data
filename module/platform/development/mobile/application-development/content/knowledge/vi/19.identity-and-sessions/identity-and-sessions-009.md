# Quản lý nhiều tài khoản và tách dữ liệu theo người dùng

## 1. Bài toán: hai người dùng, một bản cài ứng dụng

Ứng dụng di động thường hỗ trợ nhiều tài khoản: tài khoản cá nhân và công việc, nhân viên thay ca, người quản lý nhiều chi nhánh hoặc một người tham gia nhiều tổ chức. Nút chuyển avatar chỉ là giao diện. Vấn đề thực sự là **không để dữ liệu, credential, request đang chạy, file, công việc nền hoặc thông báo của tài khoản A bị lộ/sử dụng dưới quyền tài khoản B**.

Ví dụ xuyên suốt: ứng dụng **Delivery** có nhân viên **A** được xem đơn **73** và nhân viên **B** chỉ được xem đơn **91**. A đang offline, đã lưu biên bản `proof-73` vào outbox với operation ID `op-73`, server chưa ACK. Sau đó B được chọn làm tài khoản đang hoạt động. App phải bảo đảm:

- B **không nhìn thấy** đơn 73, ảnh, bản nháp, lịch sử tìm kiếm hay thông báo nhạy cảm của A.
- Upload `op-73` không được đọc access token của **B** chỉ vì B hiện là tài khoản active.
- Response đơn 73 đến muộn không được ghi đè màn hình đơn 91.
- Khi quay lại A, bản nháp chỉ xuất hiện nếu policy lưu offline và quyền/phiên A cho phép.
- Khi A **đăng xuất** (khác với chỉ chuyển sang B), credential và job A được xử lý theo logout/revocation policy.

Bài **“Quản lý nhiều tài khoản và tách dữ liệu theo người dùng”** thuộc chương **Danh tính và phiên**, module **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, SDK gốc, vòng đời, quyền, lưu trữ ngoại tuyến, công việc nền và lựa chọn đa nền tảng. Các tên, mã đơn và ID trong bài là **dữ liệu minh họa**, không phải thông tin sản phẩm thật.

**Sau bài, người học có thể:**

1. Phân biệt OS profile, app sandbox, identity, account, tenant, active session và authorization.
2. Chọn khóa phân vùng ổn định, không lấy email/username làm định danh duy nhất.
3. Tách token, DB, file, cache, outbox và notification theo account.
4. Chuyển account an toàn khi request cũ đến muộn, app vào nền hoặc process death.
5. Thiết kế logout/revoke/refresh, bảo vệ privacy và server authorization.
6. Lập kiểm thử đa tài khoản trên Android/Kotlin và iOS/Swift.

## 2. Các ranh giới bảo mật không giống nhau

| Khái niệm | Ví dụ | Có tự tách account A/B trong cùng app? |
| --- | --- | --- |
| **OS user/profile** | Android personal/work profile | Tách theo OS profile khi được cấu hình; không tương đương bộ chọn account trong app |
| **App sandbox** | Android UID/app-private files; iOS app container | **Không**: A/B trong cùng bản cài thường dùng chung container |
| **Identity/principal** | OIDC `iss + sub` | Là định danh đã xác thực, không tự phân vùng DB |
| **Tenant/workspace** | Công ty/chi nhánh/organization | Phải đưa vào scope dữ liệu và kiểm tra quyền |
| **Account record** | A, B trong danh sách đăng nhập | App cần tự thiết kế namespace và quyền |
| **Active account** | Account đang hiện trên màn hình | Chỉ định UI, không cấp quyền cho mọi background job |
| **Session** | Credential có hạn dùng và scope | Phải ràng buộc với đúng principal/tenant |
| **Authorization** | A xem đơn 73, B bị từ chối | Backend phải enforce với từng request/resource |

Android Linux UID bảo vệ tài nguyên app khỏi app khác; iOS có app container và Keychain entitlement. **Hệ điều hành không tự biết** khi user chuyển giữa hai account trong chính app đó. Nếu app dùng chung một file `proof.jpg` hoặc Keychain lookup không chọn account, vẫn có thể rò dữ liệu.

**Chuyển A → B** có thể giữ A đăng nhập nếu sản phẩm hỗ trợ nhiều phiên; **logout A** phải chấm dứt quyền dùng credential A theo policy. Chỉ cùng email hoặc cùng subject không có nghĩa cùng quyền ở hai tenant.

## 3. Threat model: dữ liệu có thể chảy nhầm ở đâu?

~~~mermaid
flowchart TD
    PICK["Chọn account"] --> S["Session coordinator: account + epoch"]
    S --> UI["UI / Navigation"]
    S --> API["API / Token store"]
    S --> DB["Room/Core Data / File / Cache"]
    S --> BG["Outbox / Background work"]
    S --> PUSH["Push / Notification"]
    API --> SERVER["Backend authorization"]
    DB --> UI
    BG --> SERVER
    PUSH --> UI
    LATE["Response cũ của A"] -.-> DROP["Bỏ nếu scope/epoch khác"]
    WRONG["Worker A lấy token B"] -.-> BLOCK["Chặn account mismatch"]
~~~

| Bề mặt | Rủi ro | Kiểm soát |
| --- | --- | --- |
| UI/route | B thấy ảnh/đơn A trong một frame khi switch | Privacy shell, scoped state và stale-response guard |
| Network | Request A trả kết quả sau khi B active | Snapshot account + generation + request ID |
| Token storage | Ghi chung key `refresh_token` | Secure token record riêng từng account |
| Database | Query `WHERE orderId=73` không lọc account | Account scope ở DAO/join và test |
| File | `proofs/73.jpg` dùng chung cho mọi user | Thư mục/account mapping kiểm soát |
| Image cache | URL avatar giống nhau qua hai bearer token | Cache key theo principal/tenant hoặc không cache |
| Worker | Chạy item A bằng `currentAccessToken` của B | Job bind account; kiểm tra token đúng owner |
| Push | Thông báo A hiện khi B đang dùng thiết bị | Đăng ký/hủy mapping per account, privacy payload |
| Analytics | Log email, token, file path hoặc ID nhạy cảm | Allowlist telemetry, bỏ secrets |
| Backup | DB cũ còn nhưng token không giải mã được | Reauth, restore/migration và cleanup |

**Client partition không phải quyền truy cập tuyệt đối.** Nếu kẻ tấn công tự gửi HTTP request hoặc sửa local accountKey, backend vẫn phải xác minh token, tenant, đối tượng và vai trò. UI filter chỉ là một lớp phòng vệ.

## 4. Khóa account ổn định: tránh email làm primary key

Email, số điện thoại, username và display name có thể đổi, được tái cấp hoặc trùng giữa identity provider. Trong **OpenID Connect**, chuẩn xác định cặp `iss + sub` là định danh ổn định của người dùng trong phạm vi issuer; `sub` đơn độc không duy nhất giữa các issuer, còn email không bảo đảm duy nhất/bất biến.

Có thể dùng **serverAccountId opaque** do backend cấp sau khi identity đã được kiểm tra. Với multi-tenant, phân biệt principal và ngữ cảnh quyền:

~~~text
issuer       = https://login.example.invalid/oidc
subject      = idp-subject-A          (verified)
serverUserId = user-A                 (backend mapping)
tenantId     = delivery-org-1
environment  = production

localAccountKey = opaque-key-A-org1
  -> mapping tới issuer, subject, serverUserId, tenantId, environment
~~~

Tất cả là dữ liệu giả định. Nếu phải tự tạo account key từ nhiều field, mã hóa canonical có phân định rõ (hoặc sinh opaque key kèm mapping bền vững), không nối chuỗi mơ hồ. **Không dùng access token hoặc password làm key/file name**.

### 4.1. Không tin claim chưa được xác minh

Link `?account=A` hoặc JSON từ client chứa `tenantId=org1` không cấp quyền. OIDC token phải được kiểm tra signature, issuer, audience, thời hạn và nonce/state theo flow ở nơi phù hợp. Với đăng nhập native, thường dùng **system browser/authorization session + Authorization Code với PKCE**. Backend mới có thẩm quyền đánh giá token và quyền đối với đơn hàng.

Một người thuộc cả `org1` và `org2` cần hai ngữ cảnh dữ liệu nếu ACL khác nhau. Môi trường staging/production cũng cần tách namespace để không dùng dữ liệu hoặc token kiểm thử trong production.

### 4.2. Liên kết/hợp nhất tài khoản

**Không tự gộp account vì trùng email.** Linking đòi hỏi workflow ở backend xác minh quyền sở hữu danh tính và policy chuyển dữ liệu; chỉ sau xác nhận mới migrate local với kiểm tra owner. Khi IdP dùng pairwise subject khác nhau giữa ứng dụng, backend identity mapping càng quan trọng.

## 5. Danh sách account khác với active session

| Thành phần | Có thể lưu dài hạn? | Quy tắc |
| --- | --- | --- |
| Account catalog | Có, theo privacy policy | Opaque ID/label có kiểm soát, không token/password |
| Active account key | Có thể theo UX | Chỉ là lựa chọn UI, không chứng minh session hợp lệ |
| Access token | Thường ngắn hạn, có thể chỉ trong RAM | Không ghi vào log/URL hoặc state restoration |
| Refresh token | Chỉ persist khi policy yêu cầu | Secure storage, namespace từng account |
| In-flight request | Tạm thời | Request generation/epoch, không tự restore |
| Outbox/manifest | Persist để không mất bản nháp | Kèm owner/account và operation ID |
| Password/OTP | Không lưu để tự đăng nhập lại | Dùng password manager/credential provider |

Sau app restart, active key lưu trước đó có thể trỏ đến session đã revoke/hết hạn. Không tự hiển thị cache nhạy cảm trước khi phiên/quyền được kiểm tra phù hợp; một trạng thái **NeedsAuthentication** hoặc **LimitedOffline** rõ nghĩa sẽ an toàn hơn Boolean `isLoggedIn` toàn cục.

### 5.1. Deep link đến một account không active

Link đơn 73 đến khi B đang active không có nghĩa app được mở thẳng dữ liệu A. Router nên parse route, kiểm tra account/tenant phù hợp, cho chọn hoặc đăng nhập A khi cần, rồi **authorize lại** trước khi hiển thị. Pending destination chỉ tiêu thụ một lần, không được cất token trong link và không bị state của B ghi đè.

## 6. Lifecycle account: thêm, chọn, khóa, logout, xóa

~~~mermaid
stateDiagram-v2
    [*] --> NotAdded
    NotAdded --> Authenticating: Add
    Authenticating --> Available: Auth OK
    Authenticating --> NotAdded: Cancel
    Available --> Active: Select + validate
    Active --> Available: Switch away
    Active --> NeedsAuth: Token revoked/expired
    Available --> NeedsAuth: Cannot revalidate
    NeedsAuth --> Authenticating: Reauth
    Active --> SigningOut: Logout
    Available --> SigningOut: Logout this account
    SigningOut --> Removed: Revoke + cleanup policy
~~~

**Switch khác Logout và Remove:**

- Switch chỉ thay account **đang hiển thị**; nếu policy giữ A đăng nhập thì A vẫn có thể có session riêng.
- Logout A ngăn A tiếp tục sử dụng credential local và cố revoke/terminate phía server theo policy; không đăng xuất B nếu không có yêu cầu.
- Remove A khỏi thiết bị còn cần dọn account catalog, file/cache và xử lý retention/outbox theo chính sách.
- Khi logout offline, có thể không liên lạc được server; client vẫn phải **chặn credential A ở máy**, bảo vệ revoke pending nếu sản phẩm hỗ trợ và không nói server đã revoke nếu chưa có phản hồi.
- Nếu có biên bản A chưa sync, cảnh báo nguy cơ mất dữ liệu và đưa ra lựa chọn phù hợp; **không chuyển bản ghi A cho B**.

## 7. Credential store phải phân biệt account khi lookup

Một lỗi phổ biến là lưu duy nhất chuỗi `refresh_token` ở DataStore/UserDefaults. B login ghi đè A, worker A sau đó đọc token B. Cần kho phiên theo account:

~~~text
SessionStore
  opaque-key-A -> credential reference A + expiry + tenant
  opaque-key-B -> credential reference B + expiry + tenant

ActiveAccountSelection -> opaque-key-B
BackgroundJob(op-73)   -> opaque-key-A, không đọc active token
~~~

Token/credential phải nằm trong storage bảo vệ phù hợp; sơ đồ **không** đề xuất ghi raw token vào JSON catalog.

### 7.1. Android Keystore và phiên per-account

Android Keystore giúp quản lý/bảo vệ **khóa**, không phải map string lưu token tùy ý. Nếu app cần persist refresh token, dùng thiết kế storage bảo vệ phù hợp và namespace theo account, key invalidation/backup/restore policy; không lưu mật khẩu gốc để tự đăng nhập. Token có expiry, refresh rotation, revoke và scope. **Refresh lock phải là per-account** để tránh hai request đồng thời tạo refresh storm hoặc dùng token sai owner.

Android `AccountManager` có thể tham gia khi tích hợp OS authenticator, nhưng **không thay** việc phân vùng Room, file, cache và worker theo account app.

### 7.2. iOS Keychain theo service + account

Ví dụ Swift lưu refresh token **cho đúng account**, không phải mật khẩu gốc:

~~~swift
import Foundation
import Security

func addRefreshToken(
    _ token: Data,
    for accountKey: String
) -> OSStatus {
    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String:
            "com.example.delivery.refresh-session",
        kSecAttrAccount as String: accountKey,
        kSecAttrAccessible as String:
            kSecAttrAccessibleWhenUnlockedThisDeviceOnly,
        kSecValueData as String: token
    ]
    return SecItemAdd(query as CFDictionary, nil)
}
~~~

- `SecItemAdd` có thể trả `errSecDuplicateItem`: production cần update/rotation đúng item và kiểm tra OSStatus.
- Lookup/delete phải có **service + accountKey**; query xóa quá rộng có thể mất token B.
- `WhenUnlockedThisDeviceOnly` chỉ truy cập được khi device unlocked và không migrate sang thiết bị khác. Background task cần token khi máy khóa phải được đánh giá access class khác theo threat model.
- Keychain access group cho phép chia sẻ giữa app/extension có entitlement phù hợp, **không tự tách tenant**.
- Secret trong Keychain không thay thế expiry/revocation phía server.

## 8. Chuyển account là transaction logic ở cấp UI

Nếu UI đổi avatar B trước nhưng Flow của đơn A vẫn emit, B có thể thấy ảnh A trong một frame. Trình tự gợi ý:

1. User chọn B, UI chuyển ngay sang **privacy shell/đang chuyển tài khoản**, ẩn dữ liệu A.
2. Tăng **epoch/generation** của active selection; các callback cũ của A trở thành stale.
3. Hủy UI jobs A và reset dialog, search, navigation, preview. **Cancel ở client không chứng minh server chưa xử lý request**.
4. Kiểm tra session/tenant B; nếu cần reauth, vẫn chỉ render màn trung gian an toàn.
5. Bind lại repository/DB/Flow/cache/API theo B; authorize và render dữ liệu B.
6. Outbox A được xử lý **độc lập** theo policy: nếu A vẫn login hợp lệ có thể dùng token A; nếu logout/revoke phải pause/cancel theo yêu cầu.

~~~mermaid
flowchart TD
    A["Active A, order 73"] --> SWITCH["Select B"]
    SWITCH --> HIDE["Privacy shell, hide A"]
    HIDE --> EPOCH["Increment epoch; cancel UI scope"]
    EPOCH --> AUTH{"B authenticated?"}
    AUTH -->|No| LOGIN["Reauthenticate B"]
    AUTH -->|Yes| LOAD["Bind B-scoped DB/API"]
    LOGIN --> LOAD
    LOAD --> CHECK{"Backend authorizes?"}
    CHECK -->|Yes| B["Render order 91 of B"]
    CHECK -->|No| SAFE["Denied / safe fallback"]
    LATE["Response A tới muộn"] -.-> DROP["Reject by key + epoch + request ID"]
~~~

**Không có một Mutex bao trùm HTTP, file, notification và UI thành transaction DB.** Cần phối hợp bằng policy, scope bất biến, privacy shell và kiểm tra ở điểm nhận kết quả. Nếu user đổi A → B → A nhanh, **chỉ so accountKey không đủ** vì response từ lượt A cũ có thể về ở lượt A mới; phải so epoch/request ID nữa.

## 9. State machine của active selection

~~~kotlin
data class AccountScope(
    val accountKey: String,  // Opaque key, không phải email
    val tenantKey: String,
    val epoch: Long
)

sealed interface ActiveAccountState {
    data object NoAccount : ActiveAccountState

    data class Switching(
        val previousKey: String?,
        val nextKey: String
    ) : ActiveAccountState

    data class NeedsAuthentication(
        val accountKey: String
    ) : ActiveAccountState

    data class Ready(val scope: AccountScope) :
        ActiveAccountState
}
~~~

`Ready` có nghĩa app biết đúng account + tenant và có session theo policy. Nếu cho phép offline, nên có state **LimitedOffline** riêng, chỉ hiển thị dữ liệu theo quyền cache/retention đã được thiết kế; không hứa quyền server vẫn còn sau khi offline dài ngày.

`AccountScope` **không là authorization token**. Chỉ tạo từ trusted session catalog đã xác minh, không nhận thẳng `?account=B` từ deep link. API backend vẫn phải kiểm tra token/tenant/ACL cho mỗi resource.

## 10. Android Room: composite key và query có account scope

Phân vùng dữ liệu cần cả **khóa lưu trữ** và **truy vấn đúng scope**:

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(
    tableName = "orders",
    primaryKeys = ["accountKey", "orderId"]
)
data class OrderEntity(
    val accountKey: String,
    val orderId: String,
    val title: String,
    val updatedAtMillis: Long
)

@Dao
interface OrderDao {
    @Query(
        "SELECT * FROM orders WHERE accountKey = :accountKey " +
        "ORDER BY updatedAtMillis DESC"
    )
    fun observeForAccount(
        accountKey: String
    ): Flow<List<OrderEntity>>

    @Query(
        "SELECT * FROM orders " +
        "WHERE accountKey = :accountKey AND orderId = :orderId LIMIT 1"
    )
    suspend fun findForAccount(
        accountKey: String,
        orderId: String
    ): OrderEntity?

    @Query("DELETE FROM orders WHERE accountKey = :accountKey")
    suspend fun deleteForAccount(accountKey: String)
}
~~~

- `accountKey` ánh xạ identity + tenant + environment; khóa composite tránh orderId trùng qua tenant.
- `proofs, attachments, drafts, outbox, search_history` cũng phải có account scope. Chỉ bảng orders có accountKey **chưa đủ**.
- Join/foreign key phải bao gồm account context; join chỉ bằng orderId có thể ghép ảnh A với đơn B.
- Không dùng một DAO `SELECT * FROM orders` không filter rồi trông cậy UI tự lọc đúng.
- Room/SQLite mặc định không cung cấp row-level security theo user hoặc encryption đặc thù. Server authorization và bảo vệ storage là lớp khác.
- Khi migration từ DB cũ, chỉ gán owner nếu chứng minh được; **không gán toàn bộ records mồ côi cho account đang active**.

### 10.1. Outbox cũng cần khóa composite

~~~kotlin
@Entity(
    tableName = "outbox",
    primaryKeys = ["accountKey", "operationId"]
)
data class OutboxEntity(
    val accountKey: String,
    val operationId: String,
    val orderId: String,
    val payloadFileId: String,
    val syncState: String
)
~~~

Composite local key chống nhầm data, **không tự làm backend idempotent**. Server cần định nghĩa scope của idempotency key và đối chiếu duplicate request.

## 11. Một DB chung hay DB riêng cho mỗi account?

| Tiêu chí | **DB chung, mọi bảng có accountKey** | **DB riêng từng account** |
| --- | --- | --- |
| Khởi tạo/connection | Ít file, dễ quản lý | Phải mở/đóng và migrate nhiều DB |
| Sai query | Có thể thiếu `WHERE accountKey` | Giảm lỗi query chéo nhưng vẫn mở nhầm DB được |
| Migration | Một đường migration | Cần lặp trên DB của mỗi account |
| Xóa dữ liệu A | Xóa rows và file liên quan theo scope | Đóng DB, dọn đúng file/backup |
| Data encryption | Thiết kế key/schema cho toàn hoặc từng phần | Có thể dùng key riêng theo account nếu công cụ hỗ trợ |
| Tìm kiếm giữa tenant | Có thể phát sinh rủi ro nếu API query quá rộng | Phải tổng hợp rõ policy, thường không nên |
| Backup/restore | Phải giữ mapping owner ổn định | Phải giữ manifest và khả năng mở lại từng DB |
| Test | Test tất cả DAO/join đều scope | Test mọi đường chọn DB và lifecycle |

**Không có đáp án đúng cho mọi sản phẩm.** DB riêng có thể giảm rủi ro từ một lớp query sai; DB chung có thể dễ bảo trì với schema, DAO và test có kỷ luật. Cả hai vẫn phải cô lập file/cache/outbox và xác thực quyền ở backend.

Khi migration từ bản app một tài khoản sang nhiều tài khoản:

1. Dừng luồng đọc/ghi trong lúc xác định owner của dữ liệu cũ.
2. Dựa vào identifier **đã được xác minh**, không tự gán mọi record cho account đang active.
3. Nếu không thể chứng minh ownership của dữ liệu cũ, cách an toàn là **quarantine/reauth** hoặc workflow khôi phục được phép.
4. Thêm composite keys, foreign keys, index và test join chéo tenant.
5. Test crash giữa chừng migration; có cách rollback hoặc tiếp tục idempotent.
6. Giữ nguyên operation ID outbox khi di chuyển; không tạo thêm giao dịch nghiệp vụ ngoài ý định.

### 11.1. Xóa account không luôn đồng nghĩa xóa mọi dữ liệu ngay

Ứng dụng phải định nghĩa retention: bản nháp offline của A có thể chưa gửi; logout có thể cần cảnh báo, hoãn, xóa theo lựa chọn hoặc theo chính sách tổ chức. Nếu không được giữ, xóa đúng account và các bản sao/backup theo policy. Đừng gọi `clearAllTables()` nếu B vẫn có dữ liệu trong DB. “Crypto-erase” bằng cách xóa khóa mã hóa riêng có thể hỗ trợ nhưng không tự chứng minh backup/log đã mất.

## 12. File, URI, ảnh, search và cache cũng phải có owner

Nếu đơn A và B có cùng `orderId`, tên file `proofs/73.jpg` dùng chung có thể làm nội dung của A bị thay bằng B. Tách theo một **opaque safe directory key** do app sinh/validate:

~~~text
app-private/
  accounts/
    opaque-key-A/
      proofs/proof-73.jpg
      staged-uploads/
      downloads/
    opaque-key-B/
      proofs/proof-91.jpg
      staged-uploads/
      downloads/
~~~

Đây là mô hình thư mục logic, không dùng trực tiếp email hoặc subject do người dùng gửi làm path; tránh path traversal và không lộ thông tin định danh trong filename. Khi lưu đường dẫn vào DB, lưu file ID tương đối và resolve lại từ thư mục được app quản lý; đừng hard-code absolute sandbox path có thể thay qua reinstall/restore.

### 12.1. Android Photo Picker/SAF grant không là “quyền tài khoản A”

Android cấp URI grant cho **ứng dụng** theo điều kiện, không cấp tự động quyền account nội bộ. Nếu A chọn ảnh từ Photo Picker rồi user switch sang B, app vẫn có thể còn quyền đọc URI. Code phải check **owner record, account scope và quyền nghiệp vụ** trước khi hiển thị hoặc upload. Với background operation, cân nhắc persist grant khi nguồn cho phép hoặc stage file vào app-private storage; không giả định mọi content URI có thể đọc lại.

### 12.2. iOS document picker và background URLSession

iOS cũng không tự chia app container theo user app. File được chọn qua Files có thể cần security-scoped resource hoặc copy vào sandbox. Background URLSession task của A có thể trả callback khi B active: mapping task → operation → account phải được **persist**, không được hỏi `activeAccount` rồi áp dụng token/DB của B. Khi file protection/access class không cho đọc lúc máy khóa, xử lý trạng thái chờ mở khóa thay vì tự nới quyền cho tất cả account.

### 12.3. Memory cache, image cache và search

Cache key chỉ là `https://api.example.invalid/avatar` có thể giống nhau dù response khác theo bearer token. Nếu ảnh nhạy cảm, cache key cần account/tenant/resource-version, hoặc không cache theo policy. Khi switch, clear preview và hủy subscription UI cũ; image loader callback đến muộn cũng phải qua epoch guard.

Tương tự: recent searches, form drafts, list filters, scroll/history, push previews, query suggestions và analytics user context **đều là dữ liệu có khả năng gắn account**. Không chỉ kiểm tra bảng orders.

## 13. Kotlin: chống kết quả bất đồng bộ của account cũ ghi đè UI mới

Một state owner có thể khởi động request lấy đơn A, sau đó user switch B rồi response A đến muộn. `job.cancel()` giúp giảm công việc nhưng **không đủ** nếu HTTP callback/SDK không hủy được hoặc response đã commit. Kiểm tra snapshot ở **thời điểm render/commit**.

~~~kotlin
data class AccountSnapshot(
    val accountKey: String,
    val tenantKey: String,
    val epoch: Long
)

fun canApplyResult(
    request: AccountSnapshot,
    active: AccountSnapshot?,
    requestId: Long,
    latestRequestId: Long
): Boolean {
    return active != null &&
        active.accountKey == request.accountKey &&
        active.tenantKey == request.tenantKey &&
        active.epoch == request.epoch &&
        requestId == latestRequestId
}
~~~

Sử dụng trong ViewModel (phác thảo phụ thuộc interface thật của dự án):

~~~kotlin
// 1. Lấy snapshot từ SessionCoordinator đã xác minh.
// 2. Tăng requestId, phát trạng thái Loading đúng account.
// 3. Gọi repository.fetchOrder(scope, orderId) trong coroutine.
// 4. Khi có kết quả (kể cả lỗi), gọi canApplyResult(...).
// 5. Chỉ khi TRUE mới phát Content/Error cho UI.
// 6. Khi switch, chuyển privacy shell, tăng epoch và hủy UI job.
// 7. Không dùng canApplyResult như authorization trên server.
~~~

### 13.1. Unit test guard ở ba lớp

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AccountResultGuardTest {
    private val aOld = AccountSnapshot("A", "org-1", 7L)
    private val b = AccountSnapshot("B", "org-1", 8L)
    private val aNew = AccountSnapshot("A", "org-1", 9L)

    @Test fun rejectsResultFromDifferentAccount() {
        assertFalse(canApplyResult(aOld, b, 1L, 1L))
    }

    @Test fun rejectsOlderEpochEvenIfAccountReturns() {
        assertFalse(canApplyResult(aOld, aNew, 1L, 1L))
    }

    @Test fun rejectsOlderRequestInSameAccount() {
        assertFalse(canApplyResult(aNew, aNew, 1L, 2L))
    }

    @Test fun allowsCurrentResult() {
        assertTrue(canApplyResult(aNew, aNew, 2L, 2L))
    }
}
~~~

Test thuần này chứng minh **quy tắc stale-result**, không chứng minh wiring Android thật đã tăng epoch đúng. Cần integration test của SessionCoordinator/ViewModel và stress test đổi A → B → A nhanh.

### 13.2. Cancellation phải đi kèm scope rõ

- Android `viewModelScope`/lifecycle-aware collection chỉ quản lý phần UI; background outbox phải ở repository và OS scheduler khi cần.
- Nếu dùng `flatMapLatest` cho orders của active account, collection cũ được hủy theo Flow semantics, nhưng callback ngoài coroutine và disk writes vẫn cần guard/transaction.
- Không giữ singleton `MutableStateFlow<OrderDetail>` chung cho mọi account khi item chứa dữ liệu nhạy cảm. Dùng state theo account hoặc reset/bind lại có privacy shell.
- Khi catch exception trong coroutine, **không nuốt `CancellationException`** để retry/hiển thị lỗi của account cũ.
- Hãy test kết quả đến theo nhiều thứ tự, không chỉ trên máy chạy nhanh.

## 14. Swift Concurrency: kiểm tra account/epoch sau mỗi await quan trọng

SwiftUI/UIKit cũng đối mặt race tương tự. `Task.cancel()` là cooperative; một callback có thể đã về hoặc code ngoài Task vẫn chạy. Trên `@MainActor`, có thể quản lý state hiển thị và kiểm tra snapshot sau await.

~~~swift
import Foundation
import Combine

struct AccountSnapshot: Equatable {
    let key: String
    let tenant: String
    let epoch: UInt64
}

@MainActor
protocol OrderFetching {
    func title(
        orderId: String,
        account: AccountSnapshot
    ) async throws -> String
}

@MainActor
final class AccountBoundOrderModel: ObservableObject {
    @Published private(set) var title = ""
    private(set) var active: AccountSnapshot?
    private var latestRequest = UUID()

    private let api: any OrderFetching

    init(api: any OrderFetching) {
        self.api = api
    }

    func selectAccount(_ newScope: AccountSnapshot?) {
        active = newScope
        latestRequest = UUID() // Vô hiệu kết quả cũ
        title = ""             // Privacy shell / no old content
    }

    func load(orderId: String) async {
        guard let snapshot = active else { return }
        let requestId = UUID()
        latestRequest = requestId
        title = "Đang tải..."

        do {
            let value = try await api.title(
                orderId: orderId,
                account: snapshot
            )
            guard active == snapshot &&
                  latestRequest == requestId else { return }
            title = value
        } catch {
            guard active == snapshot &&
                  latestRequest == requestId else { return }
            title = "Không thể tải đơn hàng"
        }
    }
}
~~~

Ví dụ tập trung vào **render guard**, chưa gồm session reauth, kiểm tra quyền backend hay retry. `selectAccount` chỉ được nhận snapshot do session coordinator cấp; trong production, tăng epoch và xác minh session bên ngoài trước khi đưa UI sang Ready. Với nhiều request **cùng ID**, request UUID giúp bỏ response của lượt tải cũ. Actor isolation giảm data race trên model nhưng **không tự bảo đảm thứ tự kết quả network**.

### 14.1. Nhiều scene/window

iPadOS/iOS có thể có nhiều scene; chọn active account **per scene** hay **toàn app** là quyết định sản phẩm. Nếu per scene, mỗi scene cần scope riêng và credential/caches vẫn owner-aware; nếu toàn app, khi account đổi phải gửi privacy shell tới tất cả scene để không còn cửa sổ A hiển thị nhạy cảm. Tương tự, Android có nhiều task/window trong những tình huống hỗ trợ; không mặc định một singleton UI scope bao phủ mọi cửa sổ.

## 15. Network client: không lấy “token của user hiện tại” cho mọi request

Một API repository tốt hơn sẽ nhận `AccountScope` được xác minh thay vì tự đọc mutable singleton `CurrentUser.token` lúc request sắp gửi.

~~~kotlin
interface ScopedTokenStore {
    suspend fun accessTokenFor(accountKey: String): String?
}

interface DeliveryApi {
    suspend fun getOrder(
        bearerToken: String,
        tenant: String,
        orderId: String
    ): String
}

class AccountBoundOrderRepository(
    private val tokens: ScopedTokenStore,
    private val api: DeliveryApi
) {
    suspend fun title(
        scope: AccountScope,
        orderId: String
    ): String {
        val token = tokens.accessTokenFor(scope.accountKey)
            ?: throw IllegalStateException("Account cần xác thực lại")
        return api.getOrder(
            bearerToken = token,
            tenant = scope.tenantKey,
            orderId = orderId
        )
    }
}
~~~

**Giới hạn:** đây là interface minh họa, không phải HTTP client đầy đủ. Repository phải lấy scope từ phiên đã được xác minh, dùng TLS, không log token, refresh và kiểm tra expiry đúng; backend tự xác định user/tenant qua credential và enforce authorization. `tenant` từ client **chỉ là request context**, server phải đối chiếu với quyền của token.

### 15.1. Refresh token per account, không tạo refresh storm

Nếu ba request của A cùng nhận `401`, không nên tạo ba refresh operation độc lập rồi ghi đè token A bằng thứ tự ngẫu nhiên. Dùng **per-account single-flight/mutex**, so token version, xử lý rotation atomic và chỉ retry request theo policy. Mutex của A **không tự khóa B**.

Các tình huống test quan trọng:

- A refresh xong trong khi B đang active → token mới ghi vào **slot A**, không làm B đổi session.
- A logout khi refresh đang chạy → refresh result cũ không được hồi sinh A nếu session generation đã bị revoke.
- Token B hết hạn → không retry request B bằng refresh token A.
- Refresh fail do revoked/invalid_grant → đánh dấu A NeedsAuth, không xóa B.
- Server trả 403 đơn 73 cho B → không dùng token A để “thử hộ”.

### 15.2. Chặn rò quyền qua redirect

Không để bearer token/signed URL sang host ngoài allowlist hoặc đưa vào analytics/log. Nếu API client dùng interceptor toàn cục với một header Authorization mutable, khi nhiều account đồng thời dễ gắn token sai request. Ưu tiên request/client context bất biến theo account và test redirect/retry.

## 16. Offline outbox: job luôn phải mang chủ sở hữu

A tạo biên bản `proof-73`, file và outbox operation ID `op-73`. Sau đó B active. **Không có lý do nào để worker tìm token của account B chỉ vì nó đang active**.

| Thành phần outbox | Ví dụ | Có cần persist? |
| --- | --- | --- |
| `accountKey` | opaque-key-A | **Có**, owner immutable |
| `tenantKey` | org-1 | Có nếu dữ liệu theo tenant |
| `operationId` | op-73 | **Có**, giữ ổn định khi retry |
| `orderId` | 73 | Có, validate cùng tenant |
| `payloadFileId` | proof-73-photo | Có; file dưới namespace A |
| `status` | Pending/Syncing/Confirmed | Có |
| `lastServerReceipt` | BB-73 hoặc null | Có sau ACK |
| `accessToken` | Không lưu trong outbox | **Không** |
| `currentActiveAccount` | Có thể đổi | **Không dùng làm owner** |

Một chính sách hợp lệ có thể cho worker A tiếp tục trong nền khi B đang active **nếu** A vẫn có phiên hợp lệ và user/organization cho phép. Chính sách khác có thể pause mọi transfer của account inactive. **Cả hai đều phải dùng credential A khi làm việc của A**, và dừng khi A thực sự logout/revoke.

### 16.1. Android WorkManager

~~~kotlin
import androidx.work.Data

fun syncInput(
    accountKey: String,
    operationId: String
): Data = Data.Builder()
    .putString("accountKey", accountKey)    // Opaque, không token
    .putString("operationId", operationId)
    .build()
~~~

Worker phải load record theo **cả accountKey và operationId**, kiểm tra session policy của chính account đó và trạng thái logout. Tên **unique work** nên scope theo account/operation theo một dạng opaque an toàn, tránh dùng email/token thô trong tag/log. `cancelUniqueWork` khi logout là **best effort**: work đang chạy có thể chưa dừng tức thì và server có thể đã nhận request. Vì vậy worker và repository còn cần guard generation/credential authorization/idempotency.

Nếu credential A thiếu hoặc đã revoke, không `Result.retry()` vô hạn bằng token B. Đưa item vào **WaitingForReauthentication** hoặc trạng thái policy quy định, cập nhật UI khi A quay lại; không đánh dấu server ACK giả.

### 16.2. iOS BGTaskScheduler và URLSession

Background tasks được OS lập lịch theo điều kiện, không phải task đang active sẽ luôn chạy đúng thời điểm. Với background URLSession, upload/download có thể tiếp tục khi app process bị kết thúc trong những điều kiện hỗ trợ. Session identifier/task mapping phải đưa về **account A**, kể cả khi app relaunch và B đang active. Token có thể không đọc được lúc thiết bị khóa do Keychain access class; phải xử lý chờ/unlock/reauth thay vì lấy credential B.

Với file upload lớn, iOS background URLSession thường cần **file-based upload** được staged trong sandbox; không truyền URL/file path từ account A cho scene B chỉ vì background delegate gọi về.

### 16.3. Local commit không bằng server ACK

Nếu DB đã ghi `proof-73` + `op-73`, UI của A có thể báo “Đã lưu trên máy, chờ đồng bộ”. Chỉ khi backend xác nhận/đối chiếu và repository lưu receipt `BB-73` mới được báo “Đã gửi”. Khi timeout sau server đã nhận, retry cùng ID và reconcile: không phát sinh `op-74` tự động vì app restart hoặc account switch.

## 17. Thông báo đẩy, email link và account switching

Push token (FCM/APNs) thường liên quan đến **app instance/device registration**, có thể thay đổi theo thời gian; không được mặc định một push token = một user duy nhất vĩnh viễn. Backend cần quản lý mapping **device/app installation ↔ accounts được phép nhận** theo chính sách đăng nhập/đăng xuất, và kiểm tra quyền trước khi phát.

Ví dụ thiết bị đã từng đăng nhập A và B:

1. Push “Có cập nhật đơn 73” đến khi B đang active.
2. Nếu policy không cho thông báo của account inactive, backend nên tránh phát hoặc app dùng notification chung không chứa chi tiết A.
3. Nếu user nhấn notification, router nhận `orderId=73` và account hint nhưng **không tin hint là credential**.
4. Nếu B không có quyền, đưa user qua account selector/reauth A phù hợp, không hiện ảnh/thông tin A ngay trong notification hoặc màn nền.
5. Sau khi A được xác thực, backend authorize đơn 73 và UI mới render.
6. Khi A logout, hủy mapping subscription A và xử lý notification còn tồn tại trên thiết bị theo privacy policy. Server unregister có thể fail do offline; client vẫn phải chặn nội dung nhạy cảm.

**Không đặt access token, signed URL hoặc biên bản nhạy cảm trực tiếp trong push payload**. Notification preview trên màn hình khóa có thể bị người khác nhìn thấy; ưu tiên tiêu đề chung khi cần. Android PendingIntent identity không coi mọi extras là khóa phân biệt, nên cần thiết kế request identity/flags đúng; iOS notification response handling cũng cần kiểm tra active account.

### 17.1. Deep link không tạo quyền truy cập

Một URL như `https://mobile.example.invalid/orders/73` chỉ là **yêu cầu mở route**. Khi app cold start, saved active B không được ghi đè pending target A tùy tiện; nhưng incoming target cũng **không được bỏ qua auth**. Tách route parser, account selection, token validation, authorization và navigation. Không lưu toàn URL chứa token trong saved state.

## 18. Logout, remove account, revoke và dữ liệu chưa đồng bộ

| Hành động | Local credential | Dữ liệu offline | Background jobs | Server |
| --- | --- | --- | --- | --- |
| **Switch A → B** | Có thể giữ A hợp lệ | Giữ A nhưng ẩn khỏi B | Theo policy inactive A | Không mặc định revoke A |
| **Lock A / cần reauth** | Không được dùng credential A không hợp lệ | Có thể giữ encrypted theo policy | Pause/WaitingForAuth | Kiểm tra/revalidate |
| **Logout A** | Ngăn sử dụng, xóa/đánh dấu revoke | Cảnh báo và xử lý retention | Cancel/pause A, không thay token B | Revoke/terminate khi có thể |
| **Remove A from device** | Xóa record A/Keychain item A | Xóa/giữ có policy rõ | Hủy mapping A, cleanup | Không mặc định xóa account trên server |
| **Logout all** | Mọi credential | Quy tắc giữ/xóa từng owner | Hủy/pause toàn app | Revoke theo flow |
| **Delete account (server)** | Xóa local phiên tương ứng | Chính sách xóa dữ liệu/retention pháp lý | Không sync dữ liệu đã bị xóa | Workflow xóa account riêng |

### 18.1. Xóa Keychain/Keystore theo đúng record

Không thực thi một query Keychain không có `kSecAttrAccount` rồi xóa toàn bộ secret của ứng dụng khi user chỉ logout A. Tương tự, Android token map và file key phải target chính xác A. Nếu dùng encryption key chung cho tất cả account, xóa key đó có thể làm B mất dữ liệu; cần thiết kế key ownership rõ từ đầu.

### 18.2. Pending offline data cần quyết định có chủ đích

Trong app Delivery, proof offline là công việc của A. Trước logout, có thể cho A lựa chọn **đồng bộ ngay khi có mạng**, **giữ tạm dữ liệu được bảo vệ đến khi đăng nhập lại**, hoặc **xóa nháp** theo quyền và chính sách của tổ chức. Đừng âm thầm xóa biên bản quan trọng; cũng đừng để bản nháp A tự xuất hiện dưới B.

**Cảnh báo:** client cancel không chứng minh backend chưa nhận dữ liệu. Khi request đang bay, xử lý timeout/reconcile bằng `op-73`; logout có thể revoke token nhưng job gửi trước đó vẫn đã có hiệu lực ở server.

## 19. App restart, process death, backup và restore

Sau OS process death, mọi ViewModel/Task trong RAM có thể mất; account catalog, active key, DB/outbox và các token persisted (nếu policy cho phép) được dựng lại. Cần trình tự:

1. Khởi tạo app ở **privacy shell**; đừng render nội dung cache của A trước khi biết account scope hợp lệ.
2. Đọc account catalog và active selection, validate mapping identity/tenant/environment.
3. Kiểm tra credential/session availability, key invalidation, server policy và offline mode.
4. Mở đúng DB/file namespace; từ chối/quarantine record không có owner hợp lệ.
5. Khôi phục pending route/notification nếu có, kiểm tra quyền lại sau reauth.
6. Khôi phục outbox theo **owner** và policy, không tạo operation ID mới vì app vừa launch.
7. Chỉ hiển thị dữ liệu đã được kiểm soát theo account, không khôi phục secret qua Bundle/SceneStorage.

**Đừng nhầm Android `ActivityScenario.recreate()` với process death; iOS scene recreation cũng khác OS termination.** Force-stop/force-quit còn có chính sách riêng với công việc nền.

### 19.1. Backup và chuyển thiết bị

DB có thể được restore từ backup trong khi Android Keystore key hoặc iOS `ThisDeviceOnly` Keychain item **không di chuyển** sang thiết bị mới. App phải xử lý token không giải mã được, bắt reauth và bảo vệ dữ liệu offline cũ, không bỏ qua kiểm tra bằng cách đọc dữ liệu của account đang active bất kỳ. Kiểm tra backup/data extraction rule, file protection và trường hợp app bị gỡ/cài lại riêng.

Một account được **xóa khỏi app** không nên “tự tái xuất” chỉ vì backup restore hoặc cache còn; retention/restore policy cần đồng nhất với account server và lựa chọn của user.

## 20. Privacy, accessibility và UI đa tài khoản

Màn chọn account nên giúp người dùng phân biệt rõ tài khoản **mà không tiết lộ quá mức**:

- Tên hiển thị/tenant label có sự đồng ý và theo chính sách; tránh lộ email đầy đủ trên màn hình khóa, notification hoặc ảnh chụp gửi hỗ trợ.
- Highlight account active; trạng thái “Cần đăng nhập lại”, “Đang có nháp chưa gửi”, “Chưa có mạng” rõ ràng, không dùng chỉ màu.
- Khi switch, một màn trung gian có nhãn “Đang chuyển tài khoản” tốt hơn hiển thị thoáng qua danh sách A.
- Với TalkBack/VoiceOver, account selector có label, trạng thái selected và nút switch/logout riêng, tránh thao tác vô tình xóa dữ liệu.
- Khi app vào nền, đánh giá app switcher snapshot/multitasking preview và nội dung account nhạy cảm; không giả định secure password field bảo vệ toàn màn.
- Khi cỡ chữ tăng, nhiều account cùng tên, localization/RTL, phải có cách nhận diện tenant/role phù hợp mà không hiển thị secret.
- Khi account bị locked, không để UI vẫn hiển thị dữ liệu A rồi mới phát overlay xác thực muộn.

### 20.1. Permission thiết bị khác authorization người dùng

Android camera permission hoặc iOS Photos/Camera permission được cấp theo app theo cơ chế OS, không tự có “quyền camera account A” và “quyền camera account B”. Nếu A được cấp camera rồi B active, app vẫn phải áp dụng policy nội bộ cho workflow của B. Tương tự, biometric/PIN chỉ có thể giúp mở khóa credential/device; **không cấp quyền backend cho đơn 73**.

## 21. Đa nền tảng: nên chia sẻ gì, để native làm gì?

| Trách nhiệm | Có thể chia sẻ (Flutter/React Native/KMP) | Cần adapter/kiểm thử native |
| --- | --- | --- |
| AccountScope, state machine, epoch | Có, theo ngôn ngữ/framework | Vòng đời Activity/Scene và multiwindow |
| Account/tenant routing và policy | Có, nếu backend giống nhau | App Links, Universal Links, navigation |
| Authorization request contract | Có | Token provider SDK/OS và browser auth session |
| DB schema/DAO query guard | Có thể chia sẻ logic | Room/SQLite/Core Data, migration/backup |
| Token namespace và security policy | Có | Android Keystore, Apple Keychain/accessibility class |
| File/outbox ownership | Có | Content URI grants, security-scoped resources, file protection |
| Retry/idempotency | Có | WorkManager, URLSession/BGTaskScheduler, OS quotas |
| Push mapping policy | Có | FCM/APNs token lifecycle, notification UI |
| UI test scenarios | Có dữ kiện/expected results chung | Compose/Espresso và XCTest/XCUITest thực |

Đừng chọn framework đa nền tảng chỉ vì có plugin “secure storage” hoặc “multi-user”. Kiểm tra cách plugin chọn Keychain service/account, namespace backup, token accessibility khi khóa máy, URI grant, OS background restrictions và cập nhật SDK. **Một policy đúng ở shared code vẫn có thể rò qua native image cache hoặc notification adapter**.

## 22. Chiến lược kiểm thử: từ pure logic đến OS và backend

### 22.1. Unit test logic

- Hàm phân vùng cache/DB luôn nhận `AccountScope` hợp lệ; không dùng active account toàn cục cho item A.
- `canApplyResult` từ chối A-old khi B active và khi A trở lại với epoch mới.
- Account catalog phân biệt email trùng ở issuer khác, tenant khác và môi trường khác.
- Token refresh của A không overwrite B, logout A chặn refresh result đến muộn.
- Logout đúng một account không xóa DB, token hoặc bản nháp B.
- App switch/reauth chuyển state rõ, không render dữ liệu trước Ready.
- Outbox `op-73` giữ owner A và operation ID qua retry.
- Pending deep link tiêu thụ một lần, vẫn authorize sau login.

### 22.2. DB/filesystem integration

Dùng Room/SQLite/Core Data test với record cố ý có **cùng orderId** ở A/B hoặc hai tenant. Assert query và join chỉ trả đúng account; migration không gán nhầm data; logout xóa đúng scope. Dùng fixture file `proof-73.jpg` cùng tên nhưng nội dung khác ở hai account để phát hiện path cache collision. Với log/backup, kiểm tra artifacts không chứa raw token hoặc ảnh của account khác.

### 22.3. Fake network và race có kiểm soát

Sử dụng fake response barriers hoặc `CompletableDeferred`/Swift actor continuations:

1. Mở đơn 73 ở A, cho request A chờ.
2. Switch B, privacy shell; mở đơn 91, cho response B hoàn tất trước.
3. Cho response A đến sau, assert màn vẫn là 91.
4. Switch về A với **epoch mới**, cho một response A cũ nữa đến; assert vẫn bỏ.
5. Làm tương tự với `401`, refresh token, UI error callback và ảnh từ image loader.
6. Thử callback sau logout và server nhận request ghi trước khi client cancel; không tự coi request chưa chạy.

Dùng fake có thể điều khiển hoàn tất thay vì `Thread.sleep(500)` hoặc `Task.sleep` ngoài đời thật. **Cancellation giúp tiết kiệm nhưng không là chứng cứ bảo mật duy nhất**.

### 22.4. Instrumentation/XCUITest và thiết bị thật

- Android: Room + account selector Compose/Views, app foreground/background, WorkManager worker, Photo Picker grant, FCM notification, process death.
- iOS: SwiftUI/UIKit switching, Keychain per-service/account, app switcher snapshot, background URLSession, APNs notification, multi-scene nếu hỗ trợ.
- Cả hai: token hết hạn, Keychain/Keystore key invalidated, backup restore, internet offline, account A/B cùng thiết bị, permissions thay đổi, accessibility/screen recording.
- Backend contract: token B **không thể** đọc đơn A kể cả khi client gọi API trực tiếp với ID; server enforce tenant và quyền mọi thời điểm.

**Ghi bằng chứng** gồm OS/API, app build, tenant/account fixture, route, request count, backend principal, DB rows/files, worker owner, token scope, FCM/APNs mapping và bước xác nhận process death. Không dùng token thật trong test log.

## 23. Ma trận 30 tình huống kiểm thử nhiều tài khoản

Các case là **độc lập**, trừ khi một hàng ghi rõ chuỗi bước; không cộng dồn các request/số biên bản giữa những case khác nhau.

| ID | Điều kiện / thao tác | Kết quả cần chứng minh |
| --- | --- | --- |
| AC-01 | Đăng nhập A và B cùng thiết bị | Catalog có hai record đúng, credential riêng |
| AC-02 | Email A và B giống nhưng issuer khác | Không nhập làm một account |
| AC-03 | Một identity có hai tenant org1/org2 | Data/ACL theo tenant độc lập |
| AC-04 | Chọn B khi A đang hiện đơn 73 | Ẩn A ngay, không flash dữ liệu A |
| AC-05 | Request A trả kết quả sau khi B đã mở đơn 91 | Không ghi đè UI B |
| AC-06 | Switch A → B → A rất nhanh | Epoch cũ bị bỏ dù key A giống |
| AC-07 | Hai request cùng account cùng order ID | Request ID/generation bỏ kết quả cũ |
| AC-08 | A và B có cùng orderId local | Composite key và queries không trộn dữ liệu |
| AC-09 | Query join orders/proofs | Join có account scope, không ghép proof A vào B |
| AC-10 | Hai account có avatar URL giống nhau | Image cache không hiển thị ảnh chéo |
| AC-11 | File `proof-73.jpg` cùng tên ở hai account | File directory mapping đúng owner |
| AC-12 | B mở content URI A từng chọn | Không vượt policy owner dù app còn URI grant |
| AC-13 | B login trong lúc worker A chạy | Không dùng token B cho `op-73` |
| AC-14 | Worker A retry sau timeout | Cùng operation ID, server idempotency |
| AC-15 | A logout khi còn pending outbox | Pause/cleanup theo policy, không gửi bằng B |
| AC-16 | A switch away nhưng vẫn login | Job A chỉ tiếp tục nếu policy cho phép và dùng token A |
| AC-17 | Refresh A về sau khi A logout | Không hồi sinh credential/session A |
| AC-18 | Refresh A và B cùng lúc | Rotation riêng; không overwrite chéo |
| AC-19 | Access token B gọi API đơn 73 của A | Backend từ chối, không chỉ filter UI |
| AC-20 | Push đơn 73 đến khi B active | Không lộ dữ liệu A trong notification/route |
| AC-21 | B nhấn deep link đơn 73 | Chọn/reauth A rồi authorize hoặc Denied |
| AC-22 | Bấm link 73 hai lần khi login | Pending route không lặp điều hướng |
| AC-23 | App process death khi B active | Khôi phục scope hợp lệ, không render A |
| AC-24 | Token A không giải mã sau backup sang máy mới | Reauth an toàn, không đọc dữ liệu A như B |
| AC-25 | Keychain item A bị xóa khi logout | Item B vẫn truy xuất được |
| AC-26 | Remove account A với drafts offline | Cảnh báo/retention đúng, không mất B |
| AC-27 | Android WorkManager cancel A | Best effort + worker guard, không tuyên bố server chưa nhận |
| AC-28 | iOS background URLSession callback của A sau khi B active | Event được map về A, không chạm UI B |
| AC-29 | Nhiều scene/window khi switching | Policy active per-scene/app nhất quán, không lộ A |
| AC-30 | TalkBack/VoiceOver + app switcher snapshot | Account label và dữ liệu nhạy cảm theo privacy policy |

Một test unit không chứng minh API backend đã enforce permission; một test backend không chứng minh image cache client an toàn. Đạt chuẩn cần kết hợp cả hai với test device và thao tác mạng/OS.

## 24. Bài thực hành: A và B dùng chung app Delivery

### 24.1. Dữ kiện đầu bài (giả định)

Ứng dụng Delivery chạy trên Android (Kotlin/Room/WorkManager) và iOS (SwiftUI/Keychain/background URLSession). Hai nhân viên cùng dùng một bản cài trên thiết bị công việc:

- **A:** accountKey `acct-A`, tenant `org-1`, có quyền xem đơn **73** và ảnh biên bản `proof-73`.
- **B:** accountKey `acct-B`, tenant `org-1`, có quyền xem đơn **91**, **không có quyền đơn 73**.
- A đã lưu offline `proof-73` với outbox operation ID **`op-73`**. Server chưa ACK ở thời điểm **T1**.
- Khi backend xử lý xong, server trả receipt **`BB-73`** ở thời điểm **T2**. Không hứa T2 xảy ra nếu chưa thực hiện upload.
- Token A và B là hai credential riêng, không được in vào log hoặc ghi vào Worker Data.
- **Chính sách bài tập:** khi **chỉ chuyển A → B**, tài khoản A vẫn đăng nhập, nhưng **job đồng bộ của account không active bị tạm hoãn**. Khi quay lại A và revalidate, job A có thể chạy lại với token A. Khi **logout A**, job A dừng theo best-effort; outbox A được giữ bảo vệ ở trạng thái WaitingForReauthentication cho đến khi user chọn xóa/reauth theo chính sách.
- Các nhánh “A logout”, “process death”, “push A khi B active” và “đổi tenant” là **case độc lập**, không mặc định cộng dồn cùng một timeline.

### 24.2. Nhiệm vụ

1. Vẽ sơ đồ identity principal, tenant, accountKey, active session, token store, Room/Keychain/File/Outbox.
2. Giải thích vì sao dùng email hoặc chỉ `sub` làm global account key có thể sai; đề xuất mapping ổn định.
3. Thiết kế Room schema cho orders/proofs/outbox; tất cả DAO/join có scope đúng. Test cùng orderId tồn tại ở hai account.
4. Chọn DB chung hay DB per-account; nêu tradeoff migration, cleanup và backup/restore.
5. Viết Kotlin guard kiểm tra `accountKey + tenant + epoch + requestId`, test A → B → A và response đến muộn.
6. Viết Swift model tương đương sau `await`, không cập nhật view B bằng kết quả A.
7. Thiết kế token storage Android Keystore-backed và iOS Keychain service/account, refresh rotation per-account; không lưu raw password.
8. Thiết kế work `op-73` với owner A, file hash/path đúng scope và trạng thái Pending/Confirmed; B active thì job A bị hoãn theo policy bài tập.
9. Khi A logout offline, xử lý `op-73` thế nào để không mất dữ liệu và không dùng token B? Khi A reauth, khi nào được resume?
10. Với notification/deep link đơn 73 đến lúc B active, mô tả màn chuyển account, quyền và nội dung có thể hiển thị trên lock screen.
11. Cho tình huống process death, mô tả cách dựng lại account selector/session/DB/worker và những dữ liệu tuyệt đối không nên đưa vào saved state.
12. Chọn **ít nhất 15 ca AC-01…AC-30**, chia unit, DB, fake network, device và backend authorization test; ghi expected result/bằng chứng.

### 24.3. Hướng tự đối chiếu

| Bước | Kết quả định hướng |
| --- | --- |
| Account A/B | Opaque keys riêng, verified identity và tenant scope |
| Token | Không lưu chung một global token, không dùng token B cho A |
| UI switch | Privacy shell rồi bind B, không có frame hiển thị A |
| Late response | Không apply nếu epoch/requestId khác active |
| Room/cache | Mọi query/file/image theo account, không join chéo |
| T1 outbox | `op-73` vẫn Pending, không có `BB-73` |
| Switch sang B | Job A **tạm hoãn** theo policy bài tập, không dùng token B |
| A reauth/active | Revalidate quyền, tiếp tục `op-73` nếu hợp lệ |
| T2 server ACK | Lưu `BB-73` cho A; chỉ A có quyền thấy theo policy |
| Logout A | Không hồi sinh A bởi refresh callback muộn |
| Notification | Không lộ chi tiết A khi B active/chưa reauth |
| Process death | Khôi phục từ repository đúng owner, không tin ViewModel RAM |
| Backend | B gọi đơn 73 bị 403/404 theo security policy, không đọc dữ liệu A |

**Tiêu chí đạt:** B hoàn tất công việc với đơn 91 mà không nhìn thấy nội dung A; outbox A vẫn thuộc A dù app restart/worker retry; mọi request ghi dùng quyền của đúng account; server chưa ACK thì UI không tự báo Confirmed.

## 25. Lỗi thường gặp, checklist và tài liệu nền tảng

### 25.1. Lỗi và cách khắc phục

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng email làm accountKey duy nhất | Đổi/trùng email gây gắn nhầm data | Verified principal + tenant + server mapping |
| Coi sandbox tách hai user trong app | A/B chung DB/file/cache | Partition ở tầng app |
| Lưu một `currentToken` toàn cục | Worker A lấy token B | Scoped token store/request context |
| Switch chỉ đổi avatar | Một frame A xuất hiện ở B | Privacy shell và bind lại state |
| Hủy coroutine rồi coi mọi response đã biến mất | Callback/server vẫn có thể hoàn tất | Epoch/request guard và idempotency |
| Chỉ lọc orders, quên join/proofs/files | Ảnh và bản nháp lộ chéo | Account-aware DAO/file/cache |
| Dùng ID trong deep link để bỏ qua auth | User B xem đơn A | Parse → select → reauth → backend authorize |
| Logout A xóa toàn bộ Keychain/DB | B mất token và dữ liệu | Query/delete đúng namespace A |
| Coi WorkManager cancel là chưa gửi | Server có thể đã nhận | Reconcile bằng operation ID |
| Dùng active token cho mọi background job | Gửi data sai principal | Job bind owner lúc tạo |
| Server chỉ tin `accountId` do client gửi | Có thể mạo danh | Xác định identity/quyền từ token đã xác minh |
| Push chứa ảnh/địa chỉ nhạy cảm | Lộ qua lock screen | Payload tối thiểu, route kiểm tra quyền |
| Keychain `ThisDeviceOnly` nhưng kỳ vọng migrate token | Backup mới không có credential | Reauth và restore policy |
| Chỉ test switch một chiều A → B | Bỏ sót response A → B → A | Epoch + nhiều thứ tự hoàn thành |
| Gộp identity khi trùng email | Chiếm nhầm tài khoản | Linking có xác minh ở backend |

### 25.2. Checklist trước khi phát hành

- [ ] Account ID ổn định, mapping issuer/subject/tenant/environment được xác minh và migration rõ.
- [ ] Active account và session state riêng; không có global token dùng cho mọi job.
- [ ] Android Keystore-backed credential storage hoặc iOS Keychain theo đúng account/service và backup policy.
- [ ] Refresh rotation, expiry, revoke, logout và reauth xử lý riêng cho từng account.
- [ ] UI switch qua privacy shell; route, dialog, preview, search và navigation không hiện dữ liệu cũ.
- [ ] Callback/request/coroutine/Task cũ có epoch/generation/request guard ở điểm commit.
- [ ] Room/SQLite/Core Data truy vấn/join có account scope; có test ID trùng qua tenant.
- [ ] File, content URI, image cache, search cache, backups và staged uploads có owner rõ.
- [ ] Worker/URLSession background task có account binding bền vững, không đọc token theo active UI.
- [ ] Logout không tự xóa dữ liệu/credential account khác; retention outbox được thông báo rõ.
- [ ] Offline policy phân biệt cached authorization với thẩm quyền server; bảo vệ khi quyền thay đổi.
- [ ] Deep link/push và thông báo lock screen không làm lộ account inactive.
- [ ] Backend enforce tenant/resource permission; client-provided accountKey không là bằng chứng.
- [ ] Đã test app restart, OS process death, key invalidation, backup restore, nhiều window/scene.
- [ ] TalkBack/VoiceOver và account selector hỗ trợ tên trùng, font lớn, ngôn ngữ và privacy.
- [ ] Test unit, DB, fake network race, backend authorization và Android/iOS device đạt yêu cầu.

### 25.3. Tài liệu tham khảo chính thức

- OpenID Foundation — [OpenID Connect Core 1.0, Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability): cặp `iss + sub` là identity key ổn định trong phạm vi issuer.
- IETF — [RFC 8252: OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252) và [RFC 7636: PKCE](https://www.rfc-editor.org/rfc/rfc7636): authorization code, system browser và bảo vệ native auth flow.
- Android — [Application Sandbox](https://source.android.com/docs/security/app-sandbox): cách tách ứng dụng bằng UID/Linux, **không** tự tách user nội bộ.
- Android — [Room persistence library](https://developer.android.com/training/data-storage/room): entity, DAO, migration, testing.
- Android — [Keystore system](https://developer.android.com/privacy-and-security/keystore): quản lý khóa để bảo vệ dữ liệu credential.
- Android — [WorkManager: Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): unique work, cancellation và giới hạn.
- Apple — [Keychain item attributes](https://developer.apple.com/documentation/security/item-attribute-keys-and-values) và [Restricting keychain item accessibility](https://developer.apple.com/documentation/security/restricting-keychain-item-accessibility): service/account, access groups, ThisDeviceOnly.
- Apple — [Background URLSession](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:)): quản lý transfer và callback khi app relaunch.

**Kết luận:** **quản lý nhiều tài khoản an toàn là bài toán phân vùng và quyền**, không chỉ là giao diện chọn avatar. Ứng dụng phải biết **ai sở hữu mỗi token, dữ liệu, file, response, worker và notification**; mỗi lần chuyển account phải loại nguy cơ render/commit nhầm do async; mỗi lần logout phải chặn credential đúng owner; và backend luôn xác minh quyền độc lập với UI. Khi session, repository và background work được ràng buộc account rõ ràng, ứng dụng Android/iOS có thể hỗ trợ nhiều người dùng trên một thiết bị mà không đánh đổi tính riêng tư hay độ tin cậy của dữ liệu offline.

