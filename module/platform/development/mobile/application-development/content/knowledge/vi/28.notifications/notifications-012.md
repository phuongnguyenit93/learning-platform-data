# Kiểm thử token hết hạn, chuyển tài khoản và cài lại ứng dụng

## 1. Vì sao một mã đích push không đồng nghĩa một người dùng?

Một ứng dụng di động có thể đăng ký nhận thông báo trên cùng điện thoại qua nhiều phiên đăng nhập. Hôm nay người A dùng máy, sau đó đăng xuất và người B đăng nhập. Một tuần sau, ứng dụng bị gỡ rồi cài lại. Trong thời gian đó, dịch vụ thông báo có thể đổi mã đích, từ chối một mã cũ hoặc vẫn chấp nhận gửi tới một đích chưa được máy chủ cập nhật.

Nếu backend gắn cố định **push token = tài khoản A**, thông báo nhạy cảm của A có thể xuất hiện khi B đang sử dụng thiết bị, kể cả khi ứng dụng đã đổi giao diện sang B. Nếu backend tin **cài lại chắc chắn sinh mã khác**, nó có thể giữ một liên kết tài khoản cũ không còn phù hợp. Nếu app tin **provider trả HTTP 200 là người dùng đã nhìn thấy thông báo**, báo cáo giao nhận sẽ sai.

Bài thuộc chương **Thông báo** của học phần **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, dùng SDK native, hiểu vòng đời, quyền truy cập, dữ liệu ngoại tuyến, tác vụ nền và đánh đổi khi dùng giải pháp đa nền tảng. Tên bài tập trung vào **ba họ biến cố: mã đích hết hạn/không hợp lệ, chuyển tài khoản và cài lại ứng dụng**. Không có SPECIAL_NOTE hoặc PRACTICE_CONTEXT bổ sung.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **APNs device token**, **FCM registration token cũ**, **Firebase Installation ID (FID) của luồng FCM mới**, **app installation**, **user account**, **OS permission** và **app session**.
2. Mô hình hóa liên kết đích nhận thông báo với **tài khoản, ứng dụng, môi trường, phiên sở hữu và trạng thái hợp lệ**.
3. Phân loại đúng lỗi **FCM UNREGISTERED/INVALID_ARGUMENT**, **APNs 410/BadDeviceToken** và **lỗi xác thực của nhà cung cấp**.
4. Xóa liên kết gửi của A **trên backend trước khi** liên kết B, không phụ thuộc SDK có đổi token hay FID không.
5. Kiểm thử cài mới, gỡ/cài lại, xóa dữ liệu, restore backup, nhiều thiết bị và callback tới muộn mà **không giả token luôn đổi**.
6. Thiết kế đường tiếp nhận/nhấn thông báo an toàn khi app foreground, background, bị kill hoặc đã chuyển account.
7. Sử dụng fake clock, fake provider, request sequencing và transaction để kiểm các race condition xác định.
8. Lập ma trận nghiệm thu Android/iOS và đánh giá phần nào cần thiết bị thật.

**Quy ước:** các mã như A, B, INST-1, TOK-OLD, FID-1, APNS-1 chỉ là **giá trị giả lập để học**. Không ghi một token hoặc FID thật vào tài liệu, log hay ảnh chụp kiểm thử. Các API FCM đang trong giai đoạn chuyển đổi; ví dụ sẽ nêu cả luồng legacy và luồng FID theo tài liệu Firebase hiện hành, thay vì mặc định mọi SDK dùng cùng một API.

## 2. Phân biệt sáu danh tính và trạng thái

| Đối tượng | Do ai quản lý? | Ý nghĩa thực tế | Điều không được suy ra |
|---|---|---|---|
| **User account ID** | Backend xác thực của sản phẩm | Người có quyền xem biên bản/thông báo | Không đồng nghĩa một điện thoại hay một token. |
| **App installation/session ID nội bộ** | Ứng dụng và backend | Một vòng đời cài đặt hoặc phiên xác định do sản phẩm quản lý | Không dùng làm bằng chứng sở hữu tài khoản nếu chưa xác thực. |
| **APNs device token** | Apple Push Notification service | Đích đẩy đến tổ hợp app/thiết bị/môi trường APNs | Không phải access token, không chứng minh ai đăng nhập. |
| **FCM registration token (legacy)** | Firebase Cloud Messaging | Đích FCM của hệ SDK cũ, có thể thay đổi/hết hạn | Không phải session ID hoặc user ID. |
| **Firebase Installation ID (FID)** | Firebase Installations/FCM mới | Định danh app instance để đăng ký/nhắm đích FCM theo API mới | Không phải authentication credential và có thể tồn tại qua đăng xuất/đăng ký lại. |
| **Notification permission/preference** | OS và lựa chọn user/backend | Cho phép hiện alert/badge/sound, hoặc quyết định thông báo nào muốn nhận | Permission bị từ chối không luôn có nghĩa registration không tồn tại. |

### 2.1. Token push khác token đăng nhập

- **Push destination/registration identifier:** server dùng để chọn đích giao thông báo; không được dùng như bằng chứng rằng yêu cầu API đến từ A.
- **Access/refresh token đăng nhập:** dùng để xác thực và ủy quyền thao tác người dùng, có expiry/revocation riêng; không đưa vào push payload.
- **APNs provider authentication token:** credential JWT dùng bởi server để nói chuyện với APNs, khác hoàn toàn với APNs device token.

Lỗi **APNs ExpiredProviderToken (403)** đòi làm mới hoặc sửa credential phía server; **không phải bằng chứng điện thoại user đã gỡ app**. Ngược lại, **APNs Unregistered/ExpiredToken (410)** mô tả một đích thiết bị không còn hợp lệ theo topic; cần retire đúng registration, không logout người dùng khỏi toàn bộ thiết bị.

### 2.2. Installation ID có thể không đổi khi chuyển account

Trường hợp A logout và B login trên **cùng lần cài đặt**, APNs token hoặc FID **có thể vẫn là một giá trị**. Thay đổi bắt buộc nằm ở **server binding**: xóa quyền gửi nội dung của A tới đích này và chỉ liên kết B sau khi phiên B đã được xác thực. Không chờ một callback token-changed vốn có thể không xảy ra.

### 2.3. OS permission không thay backend authorization

Android 13+ có runtime permission **POST_NOTIFICATIONS** cho những notification không thuộc ngoại lệ; iOS có **UNUserNotificationCenter** authorization. Hai cơ chế chỉ nói ứng dụng có thể hiện thông báo theo OS hay không, **không bảo đảm backend được phép gửi dữ liệu của A tới B**. Khi user từ chối alert, server vẫn cần quản lý liên kết đích theo chính sách và app vẫn phải xác thực dữ liệu lúc mở.

## 3. Điểm cập nhật quan trọng: FCM token legacy và FID trên SDK mới

Theo [hướng dẫn chuyển đổi chính thức của Firebase](https://firebase.google.com/docs/cloud-messaging/migrate/tokens-to-fids), FCM đang chuyển từ **registration token** sang **Firebase Installation ID (FID)** để nhắm đích từng app instance. Những ứng dụng cũ vẫn cần được kiểm thử token expiration; ứng dụng mới phải kiểm đường FID và giai đoạn hỗn hợp.

| Khía cạnh | FCM legacy | FCM sử dụng FID |
|---|---|---|
| Đích gửi | Registration token | Firebase Installation ID |
| Android callback | onNewToken(token) — **deprecated** ở SDK mới | onRegistered(installationId) |
| Android gọi đăng ký | getToken() — **deprecated** | register() → callback bất đồng bộ |
| Apple callback | messaging(_:didReceiveRegistrationToken:) — deprecated | messaging(_:didReceiveRegistration:) |
| Hủy đăng ký FCM | deleteToken() — deprecated | unregister() |
| Gửi HTTP v1 | message.token | message.fid |
| Trên server khi nâng cấp | Token cũ vẫn còn ở một số client | Lưu kind=FCM_FID và thay đích cũ theo migration |

**Điều kiện version ở thời điểm biên soạn:** tài liệu migration khuyến nghị Firebase Messaging Android **25.1.2+**, Apple **12.19.0+**, kèm tối thiểu tương ứng **25.1.0/12.16.0** cho FID APIs. Ứng dụng dùng SDK cũ phải kiểm khả năng API trước khi gọi; không copy nguyên mẫu FID sang một dependency vẫn chỉ hỗ trợ token cũ.

### 3.1. FID không phải “token không bao giờ hết hạn”

FID có thể bị thay khi cài lại, xóa app data, restore/new device và các thay đổi installation. FCM có thể loại một registration không còn hoạt động. **Backend phải lắng nghe registration callback và cập nhật lastSeen**, không coi FID bất biến suốt đời thiết bị.

### 3.2. Đổi sang FID không thay bài toán account ownership

Gọi **unregister()** ngăn app instance nhận FCM theo registration hiện tại, nhưng **không nhất thiết xóa FID**; khi auto-init bật, SDK có thể tự đăng ký lại. **Điều kiện an toàn chính vẫn là backend unbind(A)**, transaction thay owner và kiểm send-time authorization; không yêu cầu user A phải cài lại app mới bảo vệ được thông báo.

### 3.3. Đừng trộn FCM token, FID và APNs token vào một cột không có kind

Khi một app iOS đi qua FCM, thiết bị vẫn có **APNs token** riêng, FCM còn có đích riêng (legacy token hoặc FID). Nếu backend gửi **qua FCM**, dùng FCM target đúng loại; nếu backend **gửi trực tiếp APNs**, dùng APNs device token cùng **topic/environment**. Không gửi FID vào endpoint APNs hay đưa APNs token vào field FCM fid.

## 4. Bộ dữ liệu giả lập chuẩn cho toàn bài

Ứng dụng **FieldNotes** có hai người dùng **USER-A** và **USER-B** dùng chung một thiết bị thử. Cùng một gói ứng dụng **com.example.fieldnotes** có các lần cài đặt/phiên đăng nhập giả lập:

| Mốc | Sự kiện | Đích provider giả định | Owner ở backend | Session generation |
|---|---|---|---|---:|
| **S0** | Cài app lần đầu, chưa login | FID-1 / APNS-1 (tùy nền tảng) | None | 0 |
| **S1** | USER-A login và đăng ký thông báo | FID-1 / APNS-1 | USER-A | 1 |
| **S2** | USER-A logout | Đích **có thể không đổi** | None (A unbound) | 2 |
| **S3** | USER-B login | Vẫn có thể FID-1 / APNS-1 | USER-B | 3 |
| **S4** | Token legacy cũ TOK-OLD bị provider từ chối | TOK-OLD | Retired | Không đổi owner của đích mới |
| **S5** | User gỡ rồi cài lại app | FID-2 / APNS-2 **trong nhánh mô phỏng** | None đến khi auth/rebind | Cài đặt mới |
| **S6** | USER-B login trong bản cài mới | FID-2 / APNS-2 | USER-B | 1 ở phiên cài mới |

**Ba nhánh kiểm thử chính độc lập, không cộng trạng thái lẫn nhau:** nhánh T xét mã cũ hết hạn; nhánh A/B xét chuyển tài khoản trên cùng app instance; nhánh R xét gỡ/cài lại. Riêng bảng S0–S6 cho thấy một **timeline minh họa**, còn các kịch bản riêng sẽ reset fixture để tránh giả S4 luôn xảy ra trước S5. Trong thực tế **không được khẳng định cài lại luôn tạo một APNs token khác ngay lập tức**; cả ca **đích thay đổi** và **đích có cùng giá trị được báo lại** đều phải được kiểm an toàn.

### 4.1. Cần tách provider identity và owner version

Một đích như FID-1 có thể được gắn lần lượt **A → None → B**, nhưng không bao giờ được có **A và B active đồng thời** nếu sản phẩm dùng mô hình một account/instance. Generation tăng ở server giúp phát hiện request cũ đến muộn. FID-2 là một installation mới trong nhánh test, không mang lại authentication của A/B một cách tự động.

### 4.2. Dữ liệu chỉ để test

Không dùng **email, số điện thoại thật, APNs token/FID thật hoặc access token** trong fixture. Với integration test cần thiết bị thật, lưu token/đích đã được băm hoặc mã hóa theo policy; log chỉ nên chứa một mã correlation không thể dùng để gửi push.

## 5. Bộ bất biến bảo mật và toàn vẹn

1. **Đích push không tạo quyền:** token/FID/APNs ID chỉ là địa chỉ gửi, không phải authentication của user.
2. **Mỗi binding active thuộc đúng owner và app/environment:** một thiết bị chia sẻ không cùng lúc active cho A và B nếu policy chỉ cho một account.
3. **Logout(A) phải unbind phía backend trước khi coi logout an toàn cho push**, ngay cả nếu SDK không đổi identifier.
4. **Login(B) phải được backend xác thực** và tạo binding mới; callback của phiên A đến muộn không được ghi A đè lên B.
5. **Một response provider invalid chỉ được retire registration tương ứng**, không xóa mọi thiết bị/tài khoản của user.
6. **Đích cũ bị retire không được sống lại** bởi response/send result cũ; chỉ một registration event đã được auth và phiên hiện hành mới được đăng ký lại.
7. **Reinstall không mang theo owner tự động**; nếu app thấy thông tin auth được restore phải kiểm xác thực lại theo policy.
8. **Thông báo đã xếp hàng hoặc đang bay có thể đến muộn**; client kiểm session/owner khi xử lý và không hiện nội dung riêng tư trong notification payload không thể thu hồi.
9. **Send accepted ≠ delivered ≠ displayed ≠ opened ≠ authorized**; mỗi chỉ số có bằng chứng riêng.
10. **Permission/opt-in và topic subscriptions** luôn được đánh giá khi send và khi owner thay đổi.

### 5.1. Mức bảo đảm thực tế

Không thể hứa “sau khi logout không bao giờ có bất kỳ notification nào trên màn hình” nếu **một thông báo cá nhân đã được provider hoặc OS nhận và dựng sẵn từ trước**. Có thể bảo vệ bằng **payload trung tính**, TTL ngắn, kiểm send-time owner, cancellation khi có thể, local filtering và **bắt buộc fetch nội dung qua API đã xác thực** lúc user mở app. Các quy tắc này giảm rủi ro chứ không hồi tố xóa mọi thông báo đã hiển thị.

### 5.2. Điểm kiểm soát quan trọng nhất là backend

Nếu app offline tại thời điểm logout, yêu cầu unbind có thể chưa đến server. Sản phẩm cần chọn rõ chính sách: **không cho hoàn tất account switch nhạy cảm khi chưa có ACK unbind**, hoặc có server-side session revocation/expiry theo khả năng và vẫn dùng payload an toàn. Chỉ gọi deleteToken/unregister trên client rồi nói “đã gỡ liên kết A” là chưa đủ.

## 6. Mô hình dữ liệu backend để test được mọi trạng thái

~~~sql
CREATE TABLE push_registrations (
    registration_id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    target_kind TEXT NOT NULL,
    target_value_protected TEXT NOT NULL,
    app_id TEXT NOT NULL,
    environment TEXT NOT NULL,
    installation_record_id TEXT NOT NULL,
    owner_user_id TEXT,
    binding_generation INTEGER NOT NULL,
    status TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    invalidated_at TEXT,
    invalid_reason TEXT,
    CHECK (provider IN ('FCM','APNS')),
    CHECK (target_kind IN ('FCM_LEGACY_TOKEN','FCM_FID','APNS_DEVICE_TOKEN')),
    CHECK (status IN ('ACTIVE','UNBOUND','STALE','RETIRED','NEEDS_REVIEW'))
);

CREATE TABLE push_binding_events (
    event_id TEXT PRIMARY KEY,
    registration_id TEXT NOT NULL,
    owner_user_id TEXT,
    session_generation INTEGER NOT NULL,
    action TEXT NOT NULL,
    recorded_at TEXT NOT NULL
);
~~~

**Schema minh họa, không phải migration SQL hoàn chỉnh.** Production cần ràng buộc unique có scope **provider/project/app/topic/environment**, tạo chỉ mục truy vấn active, bảo vệ target bằng encryption/secret storage, audit giới hạn retention và giao dịch chống race. Với sản phẩm hỗ trợ nhiều account cùng lúc trên thiết bị, thay mô hình một owner bằng một bảng subscription có quyền riêng; **không tự mở rộng sang multi-owner nếu chưa định nghĩa cách hiển thị an toàn**.

### 6.1. Không hash đích rồi mong gửi được

Backend phải giữ **giá trị đích có thể phục hồi/giải mã có kiểm soát** để gửi qua provider; hash chỉ phù hợp cho lookup/log fingerprint. Nếu lưu mỗi SHA-256 của APNs token và xóa bản gốc, server không còn biết địa chỉ gửi. Bảo vệ bằng encryption-at-rest, phân quyền sender service và không xuất target qua API public.

### 6.2. Gắn application/environment vào khóa

APNs sandbox và production không được giả dùng cùng kết quả. Một APNs token không được dùng với bundle topic khác. FCM FID còn gắn Firebase project đăng ký; khi gửi phải đúng project/credential. Lỗi configuration mismatch **không được phân loại thành user uninstall**.

### 6.3. Một account có thể có nhiều installation

USER-A có thể đăng nhập trên điện thoại, máy tính bảng và một điện thoại dự phòng. Logout trên **thiết bị thứ nhất** chỉ unbind registration/session của thiết bị đó, không xóa toàn bộ đích đang hợp lệ của A. Backend gửi tới nhiều installations active, loại trùng theo provider ID và chính sách.

## 7. Luồng tổng thể: registration, binding, sending và invalidation

~~~mermaid
sequenceDiagram
    autonumber
    participant OS as APNs / FCM SDK
    participant App as Mobile app
    participant API as Backend
    participant DB as Push registry
    participant Send as Push provider
    OS->>App: APNs token / FID / legacy token
    App->>API: Register target + auth owner/session
    API->>API: Verify auth, app, environment, generation
    API->>DB: Upsert target + owner binding atomically
    DB-->>App: ACK registration version
    API->>DB: Resolve ACTIVE targets authorized for event
    API->>Send: Send minimal payload to selected targets
    Send-->>API: Accepted / Invalid / Retryable
    API->>DB: Retire only matching invalid registration
    Note over DB: A stale send result must not remove newer binding
    App->>API: Logout, revoke current binding
    API->>DB: Unbind owner + advance generation
    DB-->>App: ACK unbind
    App->>App: Clear session-scoped notification state
~~~

### 7.1. Đừng đăng ký token trực tiếp từ callback chưa có user

FCM callback có thể xảy ra **trước login** hoặc **sau logout**. Ứng dụng có thể nhận đích và lưu trạng thái **UNBOUND** theo chính sách, nhưng chỉ gửi association **owner=USER-A** khi phiên A đang được auth hợp lệ. Callback provider không có quyền quyết định owner.

### 7.2. Kiểm quyền gửi tại lúc xuất bản thông báo

Không dựa vào danh sách đích đã trích ra từ queue hàng giờ trước. Khi xây job gửi thông báo của A, **resolve active target với owner A ở thời điểm send**; nếu unbind/rebind đã diễn ra, bỏ send. Với push nhạy cảm, message không nhúng dữ liệu của A ở payload mà chỉ chứa event ID vô hại; khi nhấn, app fetch qua auth hiện hành.

## 8. Backend API: đăng ký không phải đăng nhập

Đề xuất một API do sản phẩm sở hữu để app cập nhật đích nhận thông báo. Đích có thể là APNs device token, FCM legacy token hoặc FCM FID; **target_kind** bắt buộc được khai báo theo SDK đang dùng.

~~~http
POST /v1/me/push-bindings
Authorization: Bearer <AUTH_SESSION>
Content-Type: application/json

{
  "installationRecordId": "INST-1",
  "provider": "FCM",
  "targetKind": "FCM_FID",
  "target": "FID-1",
  "appId": "com.example.fieldnotes",
  "environment": "production",
  "sessionGeneration": 1,
  "requestId": "REQ-BIND-1"
}
~~~

**AUTH_SESSION ở đây là placeholder**, không đưa access token thật vào test fixture. Backend phải xác thực session, suy **owner từ credential server-side**, không tin một trường owner_user_id do client tự gửi. Trả registration ID/accepted binding generation để client có thể revoke chính liên kết đã tạo.

~~~json
{
  "registrationId": "REG-1",
  "ownerUserId": "USER-A",
  "bindingGeneration": 1,
  "status": "ACTIVE"
}
~~~

### 8.1. Không cho callback cũ ghi đè một chủ sở hữu mới

Ví dụ request REQ-A đã gửi từ phiên A nhưng response mạng về **sau khi USER-B login**. Client bỏ response vì **sessionGeneration không còn khớp**. Backend cũng phải kiểm **auth session của A có còn hiệu lực** và ràng buộc ownership/version tại lúc xử lý. Một đối chiếu generation chỉ ở UI **không đủ** nếu request A cũ vẫn có thể ghi DB sau khi B đã bind.

### 8.2. RequestId cho retry chứ không phải quyền

**requestId** giúp idempotency khi app mất response rồi gửi lại cùng binding, nhưng không chứng minh user A có quyền. Nếu requestId cũ được dùng với target hoặc owner khác, server phải từ chối conflict. Không sử dụng một ID ngẫu nhiên như authentication.

### 8.3. Registration callback có thể lặp với cùng giá trị

FCM mới có thể gọi onRegistered nhiều lần với **cùng FID**; app nên đồng bộ lại lastSeen và bảo đảm backend có binding hợp lệ thay vì bỏ qua vĩnh viễn vì “giá trị không đổi”. API upsert idempotent cùng owner/target có thể cập nhật lastSeen mà không tạo nhiều active rows.

## 9. Backend API: đăng xuất phải gỡ liên kết ở phía server

Đăng xuất có ý nghĩa **chấm dứt quyền gửi nội dung của người dùng đó tới installation hiện tại**. Một luồng an toàn:

~~~text
1. User bấm Đăng xuất A.
2. Chuyển local notification session sang trạng thái TRANSITIONING.
3. POST revoke binding/session của A lên backend bằng credential A.
4. Backend transaction:
      - revoke session/authorization A;
      - UNBIND các push associations thuộc session A trên install này;
      - tăng server binding generation;
      - vô hiệu hóa pending send jobs còn ở hàng đợi theo owner/version.
5. Nhận ACK và xóa dữ liệu UI/cache/notification pending của A.
6. Cho phép USER-B xác thực, sau đó bind B bằng generation mới.
~~~

### 9.1. Ví dụ endpoint

~~~http
POST /v1/me/push-bindings/REG-1:unbind
Authorization: Bearer <SESSION_OF_USER_A>
Content-Type: application/json

{
  "expectedBindingGeneration": 1,
  "requestId": "REQ-UNBIND-1"
}
~~~

Phản hồi giả định là **UNBOUND, generation=2**. Nếu request được gửi lại sau khi ACK mất, endpoint phải idempotent; không được xóa binding B nếu B đã được tạo sau đó. Transaction đối chiếu **registrationId + owner A + expectedGeneration** trước khi hủy, không dùng câu lệnh **DELETE WHERE target_value=FID-1** vô điều kiện.

### 9.2. Khi thiết bị offline giữa logout và login

Có hai chính sách hợp lý theo mức nhạy cảm: **(a)** chặn hoàn tất account switch đến khi backend xác nhận unbind A, hoặc **(b)** revoke phiên A bằng hạ tầng được thiết kế cho offline/expiry, luôn gửi payload trung tính và chặn mọi nội dung A qua auth lúc mở. Dù chọn (b), backend chưa nhận request vẫn có thể gửi một push đã được phép trước đó. **Không hứa an toàn tuyệt đối trong khoảng mất kết nối** nếu kiến trúc không cung cấp được điều đó.

### 9.3. Có cần unregister khỏi FCM khi logout?

Không bắt buộc mọi app đều hủy toàn bộ registration provider khi user logout: có thể vẫn muốn gửi **thông báo công khai/unbound** theo opt-in. Nhưng nếu sản phẩm chọn **unregister FCM**, với SDK FID mới dùng **unregister()**, và nếu cần giữ unregistered qua restart thì cấu hình auto-init phù hợp. **Dù có unregister, vẫn phải unbind backend**; SDK tự đăng ký lại sau đó không được tự gắn A nếu user chưa login.

### 9.4. Xóa notification đang hiển thị là xử lý bổ sung

Android NotificationManager.cancelAll hoặc iOS UNUserNotificationCenter.removeDeliveredNotifications/removeAllDeliveredNotifications có thể xóa các mục do app quản lý theo policy, nhưng **không thu hồi một thông báo đã từng hiện trên lock screen**. Cân nhắc mục nào phải giữ vì audit, mục nào nên xóa khi logout; tránh xóa thông báo của B chỉ vì callback logout A đến muộn.

## 10. Backend resolve đích theo owner tại thời điểm gửi

Không lấy một list target từ hàng đợi lâu trước đó rồi cứ thế bắn. Mỗi event có:

~~~text
NotificationIntent:
  eventID
  ownerUserID
  contentSensitivity
  category
  createdAt
  expirationAt
  safeDisplayText
~~~

Khi worker gửi:

1. Kiểm event còn hợp lệ, owner chưa bị xóa/cấm nhận.
2. Truy vấn **ACTIVE** registrations của **đúng owner**, provider/app/environment.
3. Đọc chính sách notification category, topic, user opt-in và TTL.
4. Trước mỗi send, kiểm binding generation/version và trạng thái account nếu cần.
5. Gửi **chỉ định danh sự kiện và chuỗi trung tính**; nội dung riêng tư lấy qua API đã xác thực sau khi app mở.
6. Ghi provider result; khi invalid thì retire **đúng registration/version**, khi transient thì retry với backoff.

### 10.1. Send-time check vẫn có cửa sổ race

Giữa lúc query ACTIVE và lúc APNs/FCM nhận request, một lệnh logout có thể xảy ra. Không thể thu hồi byte đã đẩy vào đường truyền bằng một UPDATE SQL. Với payload nhạy cảm, **không gửi nội dung riêng tư trong push** và dùng expiry/TTL phù hợp; đây là lớp bảo vệ bắt buộc trước race khó tránh.

### 10.2. De-duplicate theo event và đích

Nếu backend resolve cùng một FID qua hai row active do lỗi migration, user có thể nhận cùng một event hai lần. Dùng unique constraint, hợp nhất các đích hợp lệ theo **(provider, kind, project, app, environment, target)** và **eventID**, nhưng không làm biến mất event khác hợp lệ chỉ vì chúng cùng đi tới một account.

## 11. Mã đích hết hạn: định nghĩa đúng trước khi test

Một registration có thể:

- **FRESH:** app vừa đăng ký/cập nhật lastSeen, provider chưa báo invalid.
- **STALE:** lâu không có hoạt động hoặc không còn dữ liệu refresh gần đây; cần chính sách làm sạch.
- **EXPIRED/UNREGISTERED:** provider xác nhận đích không còn hợp lệ theo API và topic/project.
- **REPLACED:** app báo đích mới cho cùng installation; đích cũ cần được thay và có lịch sử.
- **UNBOUND:** đích vẫn có thể hoạt động ở provider nhưng **không được gắn tài khoản**.
- **RETIRED:** backend không gửi nữa vì invalid/đã thay hoặc theo chính sách.

**STALE không đồng nghĩa chắc chắn UNREGISTERED.** Theo [Firebase best practices](https://firebase.google.com/docs/cloud-messaging/manage-tokens), registration không hoạt động trên một tháng thường được coi stale để giảm gửi lãng phí; đối với Android registration token cũ, FCM có quy tắc hết hạn sau **270 ngày không hoạt động**. Đó là thông tin cho cách quản lý **legacy token** và freshness, không phải một deadline cố định áp lên mọi FID/APNs token.

### 11.1. Không dự đoán “token hết hạn ngày mai”

APNs device token không cung cấp cho ứng dụng một **expiresAt chuẩn** để đếm ngược như OAuth access token. Backend phải lắng nghe **APNs response**, register lại trên app launch và dùng chính sách stale của sản phẩm; không chế một timestamp hết hạn APNs rồi coi là hệ thống bảo đảm.

### 11.2. Stale cleanup không phải Logout

Nếu backend retire một registration không còn hoạt động, account USER-A vẫn còn hợp lệ trên các thiết bị khác. Không revoke toàn bộ user sessions chỉ vì một push target bị UNREGISTERED. Ngược lại, logout A không đợi provider báo UNREGISTERED vì mã đó có thể vẫn hoạt động cho B.

## 12. FCM provider errors: phân loại đúng đích lỗi

| FCM HTTP v1 / Admin SDK | Ý nghĩa | Xử lý backend |
|---|---|---|
| **404 UNREGISTERED** / registration-token-not-registered | Đích không còn được FCM đăng ký | Retire đúng target record, không gửi tiếp cho đích cũ. |
| **400 INVALID_ARGUMENT** | Payload sai, target sai hoặc tham số không hợp lệ | **Chỉ coi target invalid khi đã xác minh payload hoàn toàn hợp lệ**; kiểm chi tiết lỗi. |
| **SENDER_ID_MISMATCH** | Credential/project không khớp registration | Sửa cấu hình; không kết luận user uninstall. |
| **THIRD_PARTY_AUTH_ERROR** | Cấu hình APNs/Web Push auth không hợp lệ | Khắc phục credential phía server. |
| **UNAVAILABLE/INTERNAL/5xx** | Nhà cung cấp tạm không sẵn sàng | Exponential backoff + jitter, tôn trọng Retry-After nếu áp dụng. |
| **QUOTA_EXCEEDED/429** | Vượt hạn mức | Rate limit/backoff theo hướng dẫn, không retire target. |

Theo [Firebase error codes](https://firebase.google.com/docs/cloud-messaging/error-codes), **INVALID_ARGUMENT** có thể mô tả cả một notification payload không hợp lệ, nên xóa mọi token chỉ vì HTTP 400 sẽ làm mất gửi hợp lệ trên nhiều thiết bị.

### 12.1. Hai ca 400 độc lập

~~~text
Case X: valid target FID-1, malformed payload key
  FCM -> 400 INVALID_ARGUMENT / BadRequest detail
  Expected: fix payload, DO NOT retire FID-1.

Case Y: proven valid payload, invalid legacy target TOK-OLD
  FCM -> 400 INVALID_ARGUMENT / target-related detail
  Expected: retire only TOK-OLD registration.
~~~

### 12.2. Registration mới đến sau lỗi cũ

Giả sử một send tới FID-1 bắt đầu lúc 09:00, rồi client báo registration hợp lệ lại lúc 09:01; provider error của request 09:00 về lúc 09:02. Backend **không nên retire phiên bản registration 09:01 chỉ vì error cũ**. Cần compare-and-set dựa trên **registration ID, target kind, target value, binding version và mốc registration/send** theo chính sách dữ liệu; chỉ xóa bản ghi gắn với send đã lỗi nếu vẫn là record phù hợp.

## 13. APNs provider errors: không lẫn device token với provider JWT

| APNs status/reason | Ý nghĩa | Chính sách |
|---|---|---|
| **410 Unregistered / ExpiredToken** | Device token không còn hợp lệ cho topic theo APNs | Ngừng gửi đích đó, kiểm timestamp; chờ registration mới. |
| **400 BadDeviceToken** | Đích token không hợp lệ | Kiểm token format/environment/topic; retire hoặc sửa cấu hình đúng nguyên nhân. |
| **400 DeviceTokenNotForTopic** | Token không hợp với topic | Kiểm bundle topic và cấu hình sender; không xóa account. |
| **403 ExpiredProviderToken** | JWT của provider đã cũ | Làm mới server provider token, **không retire APNs device token**. |
| **403 InvalidProviderToken / BadCertificate** | Auth credential sai | Sửa signing key/cert/config. |
| **429 TooManyRequests** | Quá nhiều requests liên tục | Backoff/rate limit, không giả uninstall. |
| **500/503** | APNs không sẵn sàng | Retry theo chính sách APNs, backoff. |

[Apple: Handling notification responses from APNs](https://developer.apple.com/documentation/usernotifications/handling-notification-responses-from-apns) mô tả **410** có timestamp tại thời điểm APNs xác nhận token không còn hợp lệ đối với topic. Server cần lưu mốc này và chỉ retire registration phù hợp; nếu app đã đăng ký lại sau timestamp bằng đích mới hoặc một version mới, response cũ không được xóa binding mới.

### 13.1. Ví dụ xử lý 410 với mốc thời gian

~~~json
{
  "status": 410,
  "reason": "Unregistered",
  "timestamp": 1796000000000
}
~~~

**Timestamp này là số giả lập** minh họa milliseconds since Unix epoch, không cần suy ra ngày thực. Backend đối chiếu với **received registration time** và **APNs topic/environment**; không xóa tất cả APNs tokens chỉ vì một response 410.

### 13.2. Unregistered không phải chỉ báo user gỡ ứng dụng

Apple nêu rõ APNs 410 **không được hiểu là tín hiệu chắc chắn app bị gỡ**; mã có thể thay do restore, nâng cấp hệ thống, chuyển dữ liệu hoặc các sự kiện khác. Sau một token invalid, app có thể vẫn được cài và nhận token khác khi được mở. Vì vậy **đừng tạo analytics “uninstall event” từ mọi 410**.

### 13.3. APNs response 200 cũng không chứng minh user thấy thông báo

Provider chấp nhận request không bảo đảm thiết bị đang online, thông báo được hiển thị, user đã đọc, hoặc nội dung được phép mở dưới session hiện tại. Tách metric **accepted**, **observed by app** (nếu có callback hợp lệ) và **opened** để không biến một lần send thành sự kiện người dùng.

## 14. Android: đăng ký FCM FID theo SDK mới

Với Android dùng **Firebase Messaging 25.1.x+** và đã bật migration sang FID, cấu hình:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET" />

    <application>
        <meta-data
            android:name="firebase_messaging_installation_id_enabled"
            android:value="true" />
        <service
            android:name=".FieldNotesMessagingService"
            android:exported="false">
            <intent-filter>
                <action android:name="com.google.firebase.MESSAGING_EVENT" />
            </intent-filter>
        </service>
    </application>
</manifest>
~~~

**Không thêm cờ này vào một SDK chưa hỗ trợ FID mode.** Phiên bản app cũ vẫn dùng token registration theo contract cũ; kế hoạch migration phải cập nhật cả app, backend sender và lưu trữ target_kind. Android 13+ còn cần cấu hình/xin POST_NOTIFICATIONS để hiển thị notification không thuộc ngoại lệ; cờ FID không thay permission.

### 14.1. Callback onRegistered và onUnregistered

~~~kotlin
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

data class PushIdentifierEvent(
    val kind: String,
    val value: String,
    val event: String
)

interface PushRegistrationEventSink {
    fun enqueue(event: PushIdentifierEvent)
}

interface PushNotificationRouteSink {
    fun enqueueMessage(data: Map<String, String>)
}

// Ứng dụng thực phải cung cấp các dependencies qua App/DI.
interface FieldNotesPushDependencies {
    val registrationEvents: PushRegistrationEventSink
    val messageEvents: PushNotificationRouteSink
}

class FieldNotesMessagingService : FirebaseMessagingService() {
    private val dependencies: FieldNotesPushDependencies
        get() = application as FieldNotesPushDependencies

    override fun onRegistered(installationId: String) {
        // Callback có thể xảy ra trước login và lặp cùng FID.
        dependencies.registrationEvents.enqueue(
            PushIdentifierEvent("FCM_FID", installationId, "REGISTERED")
        )
    }

    override fun onUnregistered(installationId: String) {
        dependencies.registrationEvents.enqueue(
            PushIdentifierEvent("FCM_FID", installationId, "UNREGISTERED")
        )
    }

    override fun onMessageReceived(message: RemoteMessage) {
        // Không tin dữ liệu push đã được user ủy quyền.
        dependencies.messageEvents.enqueueMessage(message.data)
    }
}
~~~

**Điều kiện snippet:** Android app Application phải triển khai **FieldNotesPushDependencies** hoặc dùng DI hợp lệ; sink phải ghi một event/outbox nhỏ, an toàn khi callback chạy trên background thread. Không gọi network chậm hay xử lý nội dung riêng tư trực tiếp trong callback FCM. Các phương thức **onRegistered/onUnregistered** thuộc SDK FID mới; legacy SDK có thể chỉ cung cấp onNewToken.

### 14.2. Khi auto-init không bật

~~~kotlin
import com.google.firebase.messaging.FirebaseMessaging

fun triggerFidRegistration(onError: (Throwable?) -> Unit) {
    FirebaseMessaging.getInstance().register()
        .addOnCompleteListener { result ->
            if (!result.isSuccessful) {
                onError(result.exception)
            }
            // Không lấy FID từ result.result:
            // onRegistered(installationId) là đường nhận FID.
        }
}
~~~

Khi auto-init bật theo cấu hình, SDK tự đăng ký và đồng bộ theo contract; gọi register thủ công chỉ khi thực cần. **register() không trả FID trực tiếp**, vì vậy không viết logic “result.success -> bind USER-A với chuỗi result.toString()”. Callback onRegistered phải đi qua coordinator kiểm **sessionGeneration** trước khi bind.

### 14.3. Đăng ký lại cùng FID có giá trị

Mỗi onRegistered là cơ hội cập nhật **lastSeenAt** hoặc phục hồi một binding bị backend xóa do stale. Không cần gọi network ở mọi callback nếu có dedupe ngắn hạn/outbox, nhưng không được bỏ qua mãi mãi chỉ vì FID không đổi. Firebase khuyến nghị cập nhật registration định kỳ và đánh dấu hoạt động ở backend.

## 15. Android: phần legacy và lộ trình migration

Ứng dụng đang chạy Firebase Messaging bản cũ có thể vẫn sử dụng:

~~~kotlin
// LEGACY ONLY: onNewToken được đánh dấu deprecated ở SDK mới.
class LegacyMessagingService : FirebaseMessagingService() {
    override fun onNewToken(token: String) {
        // Gửi theo kind FCM_LEGACY_TOKEN, không gắn owner ở đây.
        // Handoff vào push-registration coordinator hiện hành.
    }
}
~~~

Trong code legacy, **getToken()** (nay deprecated) có thể lấy registration token hiện hành. Khi chuyển lên FID:

1. Client bật FID mode đúng version và nhận **onRegistered**.
2. Backend lưu **FCM_FID**, không đoán FID từ hình dạng chuỗi token.
3. Backend gửi bằng **message.fid** thay vì message.token cho FID.
4. Old legacy tokens của cùng app instance được đánh dấu superseded/retired theo registration migration hoặc sau **UNREGISTERED**.
5. Kênh notification vẫn được server **unbind khi account logout**, bất kể đã migrate hay chưa.

### 15.1. Không giữ cả token và FID như hai subscription active để gửi cùng sự kiện

Khi một installation chuyển sang FID, gửi cùng một event đến **cả token cũ lẫn FID mới** có thể gây duplicate hoặc lỗi 404 lãng phí. Bộ resolved targets phải chọn một channel chính hợp lệ cho cùng app installation theo migration version, có khả năng roll back kiểm soát nếu cần.

### 15.2. Không sinh “mã định danh thiết bị cố định” làm đường tắt

Không lấy Android ID, serial, IMEI hay advertising ID để đoán hai lần cài đặt là một user. Những mã này có giới hạn/quyền riêng tư và **không chứng minh account ownership**. Sử dụng registration/FID đúng contract, cộng authentication/session và các khóa nghiệp vụ có phạm vi cụ thể.

## 16. Android: quyền hiển thị notification là một lớp tách biệt

Android 13/API 33+ yêu cầu runtime **POST_NOTIFICATIONS** cho phần lớn non-exempt notification. App có thể có FCM registration hợp lệ trong khi user từ chối hiển thị; tình huống này **không phải UNREGISTERED**.

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat

fun canShowNormalNotifications(context: Context): Boolean {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
        return androidx.core.app.NotificationManagerCompat
            .from(context).areNotificationsEnabled()
    }
    val granted = ContextCompat.checkSelfPermission(
        context, Manifest.permission.POST_NOTIFICATIONS
    ) == PackageManager.PERMISSION_GRANTED
    return granted && androidx.core.app.NotificationManagerCompat
        .from(context).areNotificationsEnabled()
}
~~~

**Giới hạn:** snippet kiểm quyền/setting tổng quát, không kiểm từng **NotificationChannel** đã bị user tắt, priority/DND, OEM behavior hoặc ngoại lệ platform. Test cần phân biệt **FCM accepted** với **OS có thể hiển thị**; nếu channel bị tắt, đừng retire registration như thể không còn đích.

### 16.1. Vì sao foreground/background ảnh hưởng test?

FCM có thể tự hiển thị **notification payload** khi Android app background; **onMessageReceived không phải nơi luôn được gọi trước khi OS hiển thị nội dung**. Vì vậy chỉ kiểm owner trong onMessageReceived là **không đủ bảo mật** cho thông báo nhạy cảm. Với các event cần auth, server nên gửi notification trung tính, và app chỉ lấy nội dung chi tiết khi phiên hiện hành đã xác thực.

### 16.2. Notification channel và logout

Khi logout A, app có thể xóa delivered notifications của A và clear pending navigation/cache theo policy. Nếu B đang hoạt động khi một callback A cũ tới, không được gọi **cancelAll** một cách mù quáng sau khi B đã nhận thông báo của mình. Dùng **notification ID/tag và session generation** để xóa đúng phạm vi.

## 17. iOS native APNs: lấy token mới từ hệ điều hành

Nếu ứng dụng gửi trực tiếp qua APNs, sử dụng **UIApplication.registerForRemoteNotifications()** rồi xử lý callback **didRegisterForRemoteNotificationsWithDeviceToken**. Apple khuyến nghị **đăng ký lại khi app launch**, không dựa vào cache device token local vì token có thể thay.

~~~swift
import UIKit
import UserNotifications

final class FieldNotesAppDelegate: NSObject, UIApplicationDelegate {
    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions:
            [UIApplication.LaunchOptionsKey: Any]? = nil
    ) -> Bool {
        // Lúc thích hợp theo UX, app riêng xin alert/badge/sound.
        application.registerForRemoteNotifications()
        return true
    }

    func application(
        _ application: UIApplication,
        didRegisterForRemoteNotificationsWithDeviceToken deviceToken: Data
    ) {
        let hexValue = deviceToken.map {
            String(format: "%02x", $0)
        }.joined()
        // Đây là APNS_DEVICE_TOKEN, không phải FCM_FID.
        Task {
            await PushRegistrationActor.shared.acceptAPNsToken(hexValue)
        }
    }

    func application(
        _ application: UIApplication,
        didFailToRegisterForRemoteNotificationsWithError error: Error
    ) {
        Task {
            await PushRegistrationActor.shared.recordRegistrationFailure()
        }
    }
}

actor PushRegistrationActor {
    static let shared = PushRegistrationActor()

    func acceptAPNsToken(_ value: String) {
        // Đưa token tới coordinator có auth/session generation.
        // KHÔNG gắn mặc định cho user đã logout.
        // Lớp networking/repository được inject ở production.
    }

    func acceptFCMInstallationID(_ value: String) {
        // Lưu event kind FCM_FID, không suy owner từ callback.
        // Khi login mới bind sau khi backend xác thực phiên.
    }

    func recordRegistrationFailure() {
        // Retry policy và state; không gán token giả.
    }
}
~~~

**Ví dụ minh họa callback và định dạng**, chưa kết nối backend/DI và chưa hiện alert. Dùng **@UIApplicationDelegateAdaptor** nếu tích hợp AppDelegate với SwiftUI App. Khi xin **UNUserNotificationCenter.requestAuthorization**, tôn trọng lựa chọn user; quyền hiển thị và registration APNs là hai câu hỏi khác nhau. Không ghi token hex ra NSLog/Crashlytics.

### 17.1. Không so kích thước token với một hằng số

Apple yêu cầu **không giả kích thước device token cố định**. Encode Data theo byte như ví dụ, lưu đúng giá trị trên server với môi trường **sandbox/production** và topic chính xác. Không ghép thêm khoảng trắng/chuỗi làm thay đổi token.

### 17.2. Khi iOS app cài lại hoặc restore

App phải lấy đích từ APNs khi chạy lại thay vì đọc một token cũ trong Keychain. Việc cài lại, restore, chuyển thiết bị và một số thay đổi OS có thể gây đổi APNs token, nhưng **backend không nhận một sự kiện uninstall đáng tin ngay tức thời**. Trong lúc chưa có registration mới, account binding cũ cần được quản lý bằng response 410/stale policy và payload an toàn.

## 18. iOS dùng Firebase FID: APNs vẫn là lớp vận chuyển

Nếu iOS app dùng **FCM trên Apple platform**, cần hiểu hai lớp:

~~~text
Firebase / app backend:
    Target = FCM_FID (hoặc legacy FCM token)
    FCM maps registration to APNs token
                  |
                  v
Apple Push Notification service:
    APNs device token + topic + environment
                  |
                  v
    App installation / iOS notification system
~~~

Trên SDK Firebase mới, **FirebaseMessagingInstallationIdEnabled = YES** trong Info.plist, **MessagingDelegate.messaging(_:didReceiveRegistration:)** để nhận FID, **Messaging.messaging().register(...)** nếu manual registration. Nếu tắt Firebase AppDelegate method swizzling, phải **gán APNs device token cho Messaging** theo hướng dẫn Firebase để FCM ánh xạ tới APNs đúng cách.

~~~xml
<key>FirebaseMessagingInstallationIdEnabled</key>
<true/>
~~~

### 18.1. Swift delegate ở SDK hỗ trợ FID

~~~swift
import FirebaseCore
import FirebaseMessaging
import UIKit

final class FieldNotesFirebaseDelegate: NSObject,
    UIApplicationDelegate, MessagingDelegate {

    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions:
            [UIApplication.LaunchOptionsKey: Any]? = nil
    ) -> Bool {
        FirebaseApp.configure()
        Messaging.messaging().delegate = self
        application.registerForRemoteNotifications()
        return true
    }

    // FID registration callback trên Firebase Messaging SDK mới.
    func messaging(
        _ messaging: Messaging,
        didReceiveRegistration installationId: String?
    ) {
        guard let installationId else { return }
        Task {
            await PushRegistrationActor.shared
                .acceptFCMInstallationID(installationId)
        }
    }

    func application(
        _ application: UIApplication,
        didRegisterForRemoteNotificationsWithDeviceToken deviceToken: Data
    ) {
        // Cần gán thủ công khi swizzling bị tắt.
        Messaging.messaging().apnsToken = deviceToken
    }
}
~~~

Phương thức **acceptFCMInstallationID** là API của coordinator do sản phẩm tự thiết kế, **không phải Firebase API**; cần bổ sung cho PushRegistrationActor trong module thực. Snippet không ghép với AppDelegate trực tiếp APNs ở mục 17 trong cùng target mà không có coordinator thống nhất: **chọn routing architecture nhất quán** và bảo đảm không tự gửi cùng event hai lần qua APNs trực tiếp lẫn FCM.

### 18.2. Hai callback không đồng nghĩa hai account bindings

APNs callback cung cấp thông tin vận chuyển; FCM callback cung cấp đích FCM. Backend đăng ký **loại target dùng để gửi**, không tự tạo hai subscriptions nhận cùng thông báo cho cùng account/installation nếu không có lý do rõ.

### 18.3. Không giả logout làm iOS cấp token mới

Khi USER-A logout, **APNs token và FID vẫn có thể là giá trị cũ**. Unbind A tại backend và kiểm session khi xử lý push. Nếu chọn FCM unregister, dùng API phù hợp version, nhưng **unregister không đồng nghĩa xóa FID**; nếu auto-init bật, app có thể tự re-register khi mở lại.

## 19. Kiểm lý do không nhận thông báo theo từng lớp

~~~mermaid
flowchart TD
    A["Có gửi thông báo dự kiến?"] --> B{"Backend có ACTIVE binding hợp lệ?"}
    B -- "Không" --> B1["Login/registration/rebind/consent state"]
    B -- "Có" --> C{"Provider trả kết quả gì?"}
    C -- "404 FCM / 410 APNs" --> C1["Retire target có version guard"]
    C -- "400/403 config" --> C2["Kiểm payload/topic/project/credential"]
    C -- "429/5xx" --> C3["Retry/backoff, không retire nhầm"]
    C -- "Accepted" --> D{"OS có quyền/channels/Focus?"}
    D -- "Không" --> D1["Không suy target invalid; sửa permission/UX"]
    D -- "Có" --> E{"App đang foreground/background?"}
    E -- "Background" --> F["OS/provider có thể auto display payload"]
    E -- "Foreground" --> G["App decides presentation theo session"]
    F --> H["User nhấn: kiểm owner/auth rồi fetch"]
    G --> H
~~~

### 19.1. Provider success chỉ là một lớp của pipeline

Khi debug “không có thông báo”, phân biệt **không có event**, **không có binding**, **provider invalid**, **app không có quyền hiển thị**, **channel bị tắt**, **Focus/DND**, **app nền**, **TTL expired** và **payload bị drop**. Chỉ kiểm FID có tồn tại rồi gửi lại mãi không giải thích được lỗi.

### 19.2. User đã nhận thông báo nhưng không nên mở nội dung cũ

Một thông báo của A được gửi lúc A còn login; B nhấn nó sau khi đổi account. App phải mở **màn phù hợp với B hoặc màn “Không có quyền xem”**, không tự dùng session của A hay tải nội dung A từ cache. Notification tap chỉ truyền **event ID/deep link chưa được tin cậy**, API kiểm quyền ở thời điểm mở.

## 20. Cài lại ứng dụng: điều gì mất, điều gì có thể còn?

Gỡ và cài lại là **biến cố của vòng đời app**, không phải một sự kiện logout chắc chắn được backend nghe thấy. Hệ điều hành không cung cấp một callback đáng tin từ app đã bị xóa để app tự gửi unbind. Do đó:

- **Bản cài cũ:** backend có thể vẫn giữ một registration ACTIVE cho tới khi provider báo invalid, tới thời hạn stale cleanup, hoặc có thao tác unbind từ một phiên hợp lệ.
- **Bản cài mới:** cần đăng ký lại với APNs/FCM và **chỉ bind account sau khi xác thực**; không dùng lại A từ dữ liệu cũ mà không xác minh.
- **Đích provider:** FID/APNs token có thể thay vì reinstall/restore hoặc được trả lại với giá trị nhất định trong điều kiện cụ thể; **test phải bao gồm cả đổi đích và cùng đích**.
- **Dữ liệu local:** phần lớn app sandbox bị xóa khi uninstall, nhưng dữ liệu sao lưu/Keychain có semantics riêng; không giả local session/installation marker luôn mới hoặc luôn được xóa.
- **Notification permission:** trải nghiệm permission sau cài lại có thể khác theo OS/version/backup. Trạng thái push không được suy từ một boolean lưu lần trước.

### 20.1. Nhánh R1 — Provider cấp đích mới

~~~text
Before uninstall:
    old install INST-1, USER-A, FCM_FID=FID-1, binding ACTIVE
Uninstall:
    app cannot call logout/unbind; server may still have FID-1
Reinstall:
    new install INST-2, provider registers FID-2
    binding for FID-2 = UNBOUND until valid login
USER-B logs in:
    bind FID-2 -> USER-B
Cleanup:
    FID-1 retired when provider invalidates it or stale policy applies
~~~

Không xóa **mọi installation của USER-A** chỉ vì FID-1 biến mất; A có thể còn một máy tính bảng đang hoạt động. Không gửi nội dung riêng tư tới các đích không được xác thực lại gần đây theo chính sách nhạy cảm.

### 20.2. Nhánh R2 — Giá trị đích trùng với bản cài cũ

Fixture cố ý cho **APNS-1 hoặc FID-1 được báo lại** sau cài mới. Backend không được suy “cùng chuỗi = USER-A vẫn đang login”; phải xem login hiện tại, installation context, phiên binding và quy tắc chuyển chủ sở hữu. Nếu đang active cho A, app B cần một **đường handover được xác thực** (hoặc explicit unbind A trước đó), không đơn giản viết B đè lên row A bằng request thiếu điều kiện.

### 20.3. Android Auto Backup và iOS Keychain

Android Auto Backup có thể phục hồi một số preferences/files tùy manifest và policy. iOS Keychain có phạm vi sống riêng so với app sandbox. **Không dùng restored local installation ID hay credential chưa được kiểm tra như chứng cứ account vẫn hiện hành.** Nên exclude dữ liệu chỉ dùng cho phiên cài đặt khỏi backup khi đúng mục đích, đánh giá Keychain migration và luôn xác minh session/server state trước bind hoặc mở notification riêng tư.

### 20.4. Không thể đo chính xác số lần uninstall từ error codes

FCM UNREGISTERED, APNs 410 hoặc stale interval có thể phát sinh vì nhiều lý do. Chúng là dữ liệu về **khả năng gửi tới đích**, không phải xác nhận pháp lý/chính xác rằng người dùng đã gỡ app. Analytics có thể phân loại **suspected inactive**, không đánh dấu confirmed uninstall nếu thiếu bằng chứng khác.

## 21. Một state machine quản lý đích và owner

~~~mermaid
stateDiagram-v2
    [*] --> Unknown
    Unknown --> Unbound: Provider registered, no auth
    Unbound --> BoundA: Login USER-A + verified bind
    BoundA --> Unbound: Logout A + backend ACK
    Unbound --> BoundB: Login USER-B + verified bind
    BoundA --> Stale: No recent registration, policy threshold
    BoundB --> Stale: No recent registration, policy threshold
    Stale --> BoundA: Fresh register + valid A session
    Stale --> BoundB: Fresh register + valid B session
    BoundA --> Retired: Provider invalid for matching version
    BoundB --> Retired: Provider invalid for matching version
    Retired --> Unbound: New provider registration, no auth
    Retired --> BoundB: Fresh provider register + valid B auth
    BoundA --> NeedsReview: Conflicting owner or payload
    BoundB --> NeedsReview: Conflicting owner or payload
~~~

**Sơ đồ mô tả chuyển trạng thái có kiểm tra**, không tự tạo quyền bind khi Retired → BoundB. Mọi mũi tên gắn owner phải có phiên **authenticated, authorized, version-checked**. Sản phẩm có thể giữ Stale và owner hiện tại nhưng tạm dừng gửi, hoặc retire theo tuổi riêng; quan trọng là **không biến lỗi ở một đích thành hủy account**.

### 21.1. Một token có thể mang cả hai thay đổi không đồng thời

Nhiều hệ thống đặt **status=ACTIVE** và **owner=USER-A** rồi chỉ cập nhật owner trên logout. Một mô hình tốt tách **provider registration validity** khỏi **business binding**; một đích vẫn đăng ký ở FCM/APNs sau logout nhưng **owner=NULL**. Không cần giả provider invalid mỗi khi account đổi.

### 21.2. Trạng thái của client không phải trạng thái server

Client biết “đã nhận FID” nhưng chưa chắc upload binding thành công; server biết “ACTIVE binding” nhưng có thể chưa phát hiện app uninstall. UI phải phân biệt **RegistrationKnown / BindingPending / BindingACKED / Unbound / ProviderInvalid / RetryWaiting**, thay vì một boolean isPushEnabled.

## 22. Tin nhắn push an toàn khi chuyển tài khoản

Payload hiển thị riêng tư như **“Biên bản tại địa chỉ X của A đã bị từ chối”** có thể được OS tự hiển thị trước khi app có cơ hội kiểm session. Thay bằng thông báo không tiết lộ nội dung:

~~~json
{
  "notification": {
    "title": "FieldNotes",
    "body": "Có cập nhật mới trong ứng dụng."
  },
  "data": {
    "event_id": "EVT-42",
    "kind": "INBOX_UPDATE",
    "schema_version": "1"
  }
}
~~~

**Đây là payload minh họa**; cấu trúc envelop cụ thể cần tương thích FCM/APNs và nền tảng, không copy cùng JSON trực tiếp vào mọi endpoint. Không nhúng **token đăng nhập, tên người dùng, địa chỉ, bệnh án, tọa độ, nội dung tài liệu**. Sau khi user nhấn, app gọi backend bằng **phiên đang active** để lấy event thật; nếu event thuộc USER-A mà hiện tại là USER-B, trả **403/NotFound theo policy** và không hiện nội dung A.

### 22.1. Chặn ở client khi data message đến

Với **data-only message được app xử lý**, app có thể kiểm eventID/ownerHint/session generation trước khi tạo local notification. Tuy nhiên, khi một **notification payload được OS hiển thị tự động trong background**, app không phải lúc nào có cơ hội chạy code trước khi hiện. Vì vậy **bảo mật phải bắt đầu ở nội dung payload do server gửi**.

### 22.2. Không tin ownerHint trong payload là authentication

Một data field owner_id hoặc session_generation chỉ giúp định tuyến/loại sớm dữ liệu có dấu hiệu cũ; **không phải bằng chứng quyền truy cập** vì notification có thể đến muộn, bị replay và không thay session server hiện tại. Dữ liệu chi tiết luôn do API xác thực cung cấp.

### 22.3. Collapse, TTL và pending notifications

Với các thông báo trạng thái có thể thay thế, sử dụng **collapse identifier / collapse_key** và TTL hợp lý theo provider giúp giảm thông báo lỗi thời. Nhưng collapse/TTL **không thu hồi những gì người dùng đã thấy**; không dùng chúng thay backend unbind. Khi logout, app có thể xóa delivered notifications thuộc A nếu có identity hợp lệ và OS cho phép.

## 23. Topic subscriptions không dùng như phân quyền tài khoản

FCM topics thích hợp cho **nhóm broadcast** được phép, không phải ACL bảo mật của nội dung cá nhân. Một app có thể còn subscription topic cũ sau khi A logout, hoặc subscribe/unsubscribe không đến provider ngay do mất mạng.

| Thiết kế | Nguy cơ | Giải pháp |
|---|---|---|
| Topic “all-users” chứa thông tin công khai | Thường ít nhạy cảm hơn | Vẫn tôn trọng opt-in và preference. |
| Topic “USER-A-private” chứa nội dung A | B cùng thiết bị có thể nhận push A sau logout | Không dùng topic đơn thuần để truyền private content. |
| Client unsubscribe ở logout | Request có thể lỗi/offline | Backend không gửi sensitive payload, có version/consent guard. |
| FID được thay sau reinstall | Topic mapping cần cập nhật | Resubscribe đúng categories khi app instance active và user auth. |

### 23.1. Một subscription stale có thể là lỗi logic riêng

Ngay cả khi direct-send binding của A đã bị gỡ, backend có thể vẫn gửi tới một topic cũ mà installation đã subscribe. Kiểm thử phải bao gồm **direct-send và topic broadcast**, không chỉ kiểm registry API trả “UNBOUND”.

### 23.2. Unsubscribe không phải dữ liệu nghiệp vụ đã bị xóa

Unsubscribe khỏi topic không xóa bản ghi notification trong inbox server hoặc cache local. Với nội dung nhạy cảm, logout cần **dọn cache theo profile và kiểm quyền khi mở**; subscription là một lớp vận chuyển, không phải kho dữ liệu.

## 24. Race condition: không thể chỉ kiểm trường hợp thông thường

| Race | Thứ tự sự kiện | Lỗi nếu thiếu guard |
|---|---|---|
| **R-A** | onRegistered FID-1 lúc A login → A logout → callback upload tới backend | A bị bind lại sau logout. |
| **R-B** | A logout → B bind FID-1 → response unbind A đến muộn | Backend xóa binding B. |
| **R-C** | Send tới A/FID-1 → B bind FID-1 → provider trả UNREGISTERED của send cũ | Registration mới bị retire. |
| **R-D** | App uninstall → old target còn ACTIVE → new install đăng ký | Server gửi nhầm nội dung riêng tư nếu không kiểm owner/freshness. |
| **R-E** | A notification đang ở OS tray → B login → B nhấn notification | B xem nội dung A khi deep-link không reauthorize. |
| **R-F** | FID callback trùng → hai requests bind cùng owner | DB tạo hai rows/nhân đôi notifications. |
| **R-G** | Mất mạng lúc logout → local xóa session A → B login | Server chưa unbind A, tiếp tục gửi nội dung A. |

### 24.1. Quy tắc giải quyết

**Mọi request mutate binding phải kiểm owner + expected generation ở backend**; sender chỉ resolve đích active tại lúc gửi; response lỗi provider chỉ retire phiên bản tương ứng; client chỉ cập nhật state nếu session chưa thay; deep link luôn fetch bằng auth hiện hành. Các hàng rào này giải quyết các race khác nhau, không thể thay nhau bằng một cờ Boolean.

### 24.2. Cố ý đảo thứ tự để kiểm test có bắt lỗi

Đừng chỉ test “logout hoàn tất rồi mới login”. Fake backend nên cho phép **giữ một callback A**, login B xong mới thả callback; cũng thử giữ provider error cũ sau registration mới. Nếu test vẫn xanh khi bỏ compare generation, test chưa đủ nhạy.

## 25. Máy chủ: compare-and-set cho binding và lỗi provider

Ví dụ pseudo-code server cho một registration thuộc đúng provider/app/environment. **Version bên dưới là version do server cấp**, không phải số caller tự tuyên bố rồi được tin.

~~~text
bind(registrationKey, authenticatedSession, expectedVersion):
    validateAuthenticatedSessionAndApp()
    BEGIN TRANSACTION
      row = SELECT ... FOR UPDATE
      require row.version == expectedVersion
      require previous owner is NULL or a verified handover is authorized
      row.owner = authenticatedSession.userID
      row.version += 1
      row.bindingSessionID = authenticatedSession.id
      row.status = ACTIVE
    COMMIT
    return new version

unbind(registrationId, authenticatedSession, expectedVersion):
    BEGIN TRANSACTION
      row = SELECT ... FOR UPDATE
      if row.owner != session.userID: no-op or reject
      if row.version != expectedVersion: reject STALE_COMMAND
      row.owner = NULL
      row.version += 1
      row.status = UNBOUND
    COMMIT

retireOnProviderInvalid(sendAttempt):
    BEGIN TRANSACTION
      row = SELECT ... FOR UPDATE
      if row.id != sendAttempt.registrationId: discard stale result
      if row.version != sendAttempt.bindingVersion: discard stale result
      if row.targetKind/value/project/topic != sendAttempt.target: discard
      row.status = RETIRED
    COMMIT
~~~

### 25.1. Bảo vệ handover khi hai account dùng một cài đặt

Khi USER-A logout thành công, binding ở **UNBOUND version=2**. USER-B bind với expectedVersion=2 được chuyển sang **ACTIVE B version=3**. Một lệnh unbind cũ của A với expectedVersion=1 không thể xóa B do version mismatch. Trường hợp B nhận đúng mã target của một bản cài mới có row A stale cần **verified handover**, không cho bất kỳ account nào có một FID chuỗi bất kỳ “cướp” binding của A.

### 25.2. Mục đích của optimistic locking

Version guard giúp bảo vệ khi các callback HTTP đến **khác thứ tự thực tế**. Nó không thay authentication, chứng minh app instance thuộc thiết bị, rate limits hoặc quyền truy cập. Một attacker biết chuỗi FID/token không được quyền bind tùy ý; app có thể dùng các lớp attestation như **Firebase App Check** cùng session authorization phù hợp rủi ro, nhưng attestation cũng không phải user identity.

### 25.3. Provider error không xóa lại một registration đã được refresh

Một response UNREGISTERED cũ không được gọi lệnh DELETE toàn bộ hàng **WHERE target=FID-1** khi row đã được client re-register với version mới. Dùng điều kiện **registrationId + observed send attempt/version + target details**. Đặc biệt khi APNs 410 có timestamp, nên so mốc token invalid với lần đăng ký mới trước khi quyết định retire.

## 26. Kotlin: mô hình server binding thuần để kiểm thử

Một lớp in-memory dưới đây **chỉ dùng để kiểm thuật toán**, không thay database transaction, authorization hoặc attestation production. Để dễ test, key đã được canonical hóa từ **provider + kind + project/app + environment + target**, không dùng FID đơn lẻ làm khóa toàn cục.

~~~kotlin
data class PushBinding(
    val key: String,
    val owner: String?,
    val generation: Long,
    val active: Boolean
)

class FakePushBindingStore {
    private val registrations = mutableMapOf<String, PushBinding>()

    fun newUnbound(key: String): PushBinding {
        val current = registrations[key]
        check(current == null || !current.active) {
            "VERIFIED_UNBIND_OR_HANDOVER_REQUIRED"
        }
        val row = PushBinding(
            key = key,
            owner = null,
            generation = (current?.generation ?: 0L) + 1L,
            active = false
        )
        registrations[key] = row
        return row
    }

    fun bind(
        key: String,
        authenticatedOwner: String,
        expectedGeneration: Long,
        sessionVerified: Boolean
    ): PushBinding {
        require(sessionVerified) { "AUTH_REQUIRED" }
        val current = requireNotNull(registrations[key])
        check(current.generation == expectedGeneration) {
            "STALE_BIND_REQUEST"
        }
        check(current.owner == null ||
            current.owner == authenticatedOwner) {
            "EXPLICIT_UNBIND_OR_HANDOVER_REQUIRED"
        }
        val updated = current.copy(
            owner = authenticatedOwner,
            generation = current.generation + 1,
            active = true
        )
        registrations[key] = updated
        return updated
    }

    fun unbind(
        key: String,
        authenticatedOwner: String,
        expectedGeneration: Long
    ): Boolean {
        val current = registrations[key] ?: return false
        if (current.owner != authenticatedOwner ||
            current.generation != expectedGeneration
        ) return false
        registrations[key] = current.copy(
            owner = null,
            generation = current.generation + 1,
            active = false
        )
        return true
    }

    fun retireFromSend(
        key: String,
        sentBindingGeneration: Long
    ): Boolean {
        val current = registrations[key] ?: return false
        if (current.generation != sentBindingGeneration) return false
        registrations[key] = current.copy(
            active = false,
            generation = current.generation + 1
        )
        return true
    }

    fun lookup(key: String): PushBinding? = registrations[key]

    fun activeTargets(owner: String): List<String> =
        registrations.values
            .filter { it.active && it.owner == owner }
            .map { it.key }
}
~~~

**Giới hạn rõ ràng:** FakePushBindingStore không thể chứng minh ownership của một FID, không hỗ trợ đa thiết bị/đa process, và **newUnbound là event đã được server xác thực app instance**, không phải API công khai cho một client bất kỳ xóa owner cũ. Fake từ chối newUnbound khi row hiện tại vẫn active; chuyển từ A sang B phải qua unbind/verified handover riêng. Trong production cần DB transaction/optimistic locking và authorization riêng. **active=false** trong fake gộp Unbound/Retired để ngắn gọn; schema mục 6 phân biệt đầy đủ.

### 26.1. Vì sao newUnbound không được gọi tùy tiện?

Một người biết FID-1 của A không được quyền tạo request newUnbound để vô hiệu hóa A. Endpoint nhận registration mới phải kiểm **ứng dụng/project, session hoặc proof of installation**, bảo vệ khỏi replay/rate abuse và áp chính sách handover. Fake bỏ qua authentication của bước này để tập trung kiểm generation; không được đưa thẳng vào backend sản xuất.

### 26.2. Fake cho phép kiểm response đến muộn

Sau khi generation từ 1 tăng lên 3, một lệnh unbind/retire mang **expectedGeneration=1** trả false và không đổi B. Đây là hành vi cần chứng minh bằng test; không được coi false là network failure rồi retry vô hạn một lệnh cũ.

## 27. JUnit: A logout rồi B login trên cùng FID

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PushAccountSwitchTest {
    private val key = "FCM|FCM_FID|prod|app|FID-1"

    @Test
    fun logoutAThenLoginBKeepsOneOwner() {
        val store = FakePushBindingStore()
        val newInstall = store.newUnbound(key)
        val a = store.bind(key, "USER-A",
            newInstall.generation, sessionVerified = true)
        assertEquals(2L, a.generation)
        assertEquals(listOf(key), store.activeTargets("USER-A"))

        assertTrue(store.unbind(key, "USER-A", a.generation))
        val afterLogout = requireNotNull(store.lookup(key))
        assertEquals(null, afterLogout.owner)
        assertEquals(3L, afterLogout.generation)
        assertTrue(store.activeTargets("USER-A").isEmpty())

        val b = store.bind(key, "USER-B",
            afterLogout.generation, sessionVerified = true)
        assertEquals(4L, b.generation)
        assertEquals("USER-B", b.owner)
        assertEquals(listOf(key), store.activeTargets("USER-B"))
        assertTrue(store.activeTargets("USER-A").isEmpty())
    }

    @Test
    fun staleLogoutAAfterBLoginCannotUnbindB() {
        val store = FakePushBindingStore()
        val initial = store.newUnbound(key)
        val a = store.bind(key, "USER-A",
            initial.generation, sessionVerified = true)
        store.unbind(key, "USER-A", a.generation)
        val unbound = requireNotNull(store.lookup(key))
        val b = store.bind(key, "USER-B",
            unbound.generation, sessionVerified = true)

        assertFalse(store.unbind(key, "USER-A", a.generation))
        assertEquals(b, store.lookup(key))
    }

    @Test
    fun staleProviderErrorCannotRetireNewBVersion() {
        val store = FakePushBindingStore()
        val initial = store.newUnbound(key)
        val a = store.bind(key, "USER-A",
            initial.generation, sessionVerified = true)
        store.unbind(key, "USER-A", a.generation)
        val unbound = requireNotNull(store.lookup(key))
        val b = store.bind(key, "USER-B",
            unbound.generation, sessionVerified = true)

        // Result của send phiên A về sau khi B đã bind.
        assertFalse(store.retireFromSend(key, a.generation))
        assertEquals(b, store.lookup(key))
        assertEquals(listOf(key), store.activeTargets("USER-B"))
    }
}
~~~

### 27.1. Các mốc generation trong fake khác timeline S0–S6

**Trong các unit test**, newUnbound tạo version=1, bind A tạo 2, unbind A tạo 3, bind B tạo 4. Bảng S0–S6 ở mục 4 dùng **session generation** minh họa riêng. Không so 1:1 hai bộ đếm khác domain hoặc kết luận fake “sai” vì version khác timeline S0–S6; ở production nên tách **sessionGeneration** khỏi **serverBindingVersion** bằng tên trường rõ.

### 27.2. Negative control

Nếu bỏ kiểm owner/generation trong unbind hoặc retireFromSend, **staleLogoutAAfterBLoginCannotUnbindB** hoặc **staleProviderErrorCannotRetireNewBVersion** phải trượt. Test có ý nghĩa khi sửa sai logic làm assertion đổi, không chỉ kiểm từng hàm được gọi.

## 28. Unit test lỗi provider: giữ đúng record, không retire nhầm

Đưa phản hồi provider vào một lớp thuần có **reason** rõ thay vì xử lý “mọi exception là token hết hạn”.

~~~kotlin
enum class PushProvider {
    FCM, APNS
}

enum class ProviderAction {
    RETIRE_MATCHING_TARGET,
    FIX_REQUEST_OR_CONFIGURATION,
    RETRY_WITH_BACKOFF,
    NO_INVALIDATION
}

fun classifyProviderResult(
    provider: PushProvider,
    code: Int,
    reason: String,
    payloadIsKnownValid: Boolean,
    targetErrorConfirmed: Boolean = false
): ProviderAction {
    if (code in 200..299) {
        return ProviderAction.NO_INVALIDATION
    }
    if (provider == PushProvider.FCM) {
        if (code == 404 && reason == "UNREGISTERED") {
            return ProviderAction.RETIRE_MATCHING_TARGET
        }
        if (code == 400 && reason == "INVALID_ARGUMENT") {
            return if (payloadIsKnownValid && targetErrorConfirmed) {
                ProviderAction.RETIRE_MATCHING_TARGET
            } else {
                ProviderAction.FIX_REQUEST_OR_CONFIGURATION
            }
        }
        if (code == 429 || code >= 500) {
            return ProviderAction.RETRY_WITH_BACKOFF
        }
        return ProviderAction.FIX_REQUEST_OR_CONFIGURATION
    }
    if (code == 410 &&
        (reason == "Unregistered" || reason == "ExpiredToken")) {
        return ProviderAction.RETIRE_MATCHING_TARGET
    }
    if (code == 400 && reason == "BadDeviceToken") {
        return ProviderAction.FIX_REQUEST_OR_CONFIGURATION
    }
    if (code == 403 && reason == "ExpiredProviderToken") {
        return ProviderAction.FIX_REQUEST_OR_CONFIGURATION
    }
    if (code == 429 || code >= 500) {
        return ProviderAction.RETRY_WITH_BACKOFF
    }
    return ProviderAction.NO_INVALIDATION
}
~~~

**Phạm vi minh họa:** 400 FCM **không tự động xác định** mã đích sai chỉ từ payloadIsKnownValid; implementation thật phải xem **FCM error details** để chứng minh target error, rồi mới đặt targetErrorConfirmed=true. APNs BadDeviceToken cần kiểm topic/environment/cấu hình, sau đó mới quyết định retire chính xác nếu token thực sự invalid. Trạng thái NO_INVALIDATION không có nghĩa “thành công và đã mở”; nó chỉ bảo rằng **không tự xóa target**. Đoạn code là taxonomy khái quát, không thay parser provider.

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ProviderErrorTest {
    @Test
    fun expiredFcmTargetIsRetired() {
        assertEquals(
            ProviderAction.RETIRE_MATCHING_TARGET,
            classifyProviderResult(
                PushProvider.FCM, 404, "UNREGISTERED", true
            )
        )
    }

    @Test
    fun malformedFcmPayloadMustNotDeleteTarget() {
        assertEquals(
            ProviderAction.FIX_REQUEST_OR_CONFIGURATION,
            classifyProviderResult(
                PushProvider.FCM, 400, "INVALID_ARGUMENT", false
            )
        )
    }

    @Test
    fun apnsProviderJwtExpiryIsNotDeviceTokenExpiry() {
        assertEquals(
            ProviderAction.FIX_REQUEST_OR_CONFIGURATION,
            classifyProviderResult(
                PushProvider.APNS, 403, "ExpiredProviderToken", true
            )
        )
    }

    @Test
    fun apnsUnregisteredIsTargetInvalidity() {
        assertEquals(
            ProviderAction.RETIRE_MATCHING_TARGET,
            classifyProviderResult(
                PushProvider.APNS, 410, "Unregistered", true
            )
        )
    }

    @Test
    fun fcm400OnlyRetiresIfTargetErrorIsConfirmed() {
        assertEquals(
            ProviderAction.RETIRE_MATCHING_TARGET,
            classifyProviderResult(
                PushProvider.FCM, 400, "INVALID_ARGUMENT",
                payloadIsKnownValid = true,
                targetErrorConfirmed = true
            )
        )
    }
}
~~~

### 28.1. Test status/reason cùng nhau

Chỉ assert **HTTP 400** là đủ sẽ gây lỗi. Cùng 400 nhưng FCM có thể báo payload sai và APNs có thể báo token/topic không hợp. Test parser phải kiểm **provider, status, reason, error detail, send attempt target và tính hợp lệ payload**, không lấy một nhãn tổng quát “INVALID_TOKEN” cho mọi 4xx.

### 28.2. Provider 404 không có nghĩa một user đã logout

Backend retire registration không hợp lệ, nhưng **không cập nhật authentication session của user** từ lỗi gửi push. USER-A có thể login trên nhiều thiết bị; chỉ một target bị invalid. Identity lifecycle và provider lifecycle là hai mô hình khác nhau.

## 29. Swift: kiểm tra thông báo cũ tại thời điểm user mở

Notification do hệ điều hành giao có thể tới khi app không chạy hoặc đã thay user. Không định tuyến trực tiếp từ **event_id** thành màn chứa nội dung. Một bước **authorization qua API với current session** bắt buộc diễn ra trước khi hiển thị dữ liệu.

~~~swift
import Foundation

struct PendingPushTap: Sendable {
    let eventID: String
    let receivedAt: Date
}

enum PushTapDecision: Equatable {
    case showLogin
    case openAuthorizedEvent(String)
    case deny
}

func decidePushTap(
    currentUserID: String?,
    serverConfirmedOwnerID: String?,
    eventID: String
) -> PushTapDecision {
    guard let currentUserID else {
        return .showLogin
    }
    guard serverConfirmedOwnerID == currentUserID else {
        return .deny
    }
    return .openAuthorizedEvent(eventID)
}
~~~

**serverConfirmedOwnerID phải đến từ một API có xác thực**, không phải trường owner_id trong push payload. Trong production, sau khi request API kết thúc, coordinator phải **kiểm lại sessionGeneration một lần nữa trước khi navigate**; trong lúc fetch, USER-B có thể đã logout và USER-C login. Đừng cache quyết định authorization của A rồi dùng lại cho người khác.

### 29.1. XCTest: thông báo của A không mở được dưới phiên B

~~~swift
import XCTest

final class PushTapGuardTests: XCTestCase {
    func testOldAccountEventIsDeniedAfterSwitch() {
        XCTAssertEqual(
            decidePushTap(
                currentUserID: "USER-B",
                serverConfirmedOwnerID: "USER-A",
                eventID: "EVT-A-1"
            ),
            .deny
        )
    }

    func testEventFromCurrentOwnerIsAllowed() {
        XCTAssertEqual(
            decidePushTap(
                currentUserID: "USER-B",
                serverConfirmedOwnerID: "USER-B",
                eventID: "EVT-B-1"
            ),
            .openAuthorizedEvent("EVT-B-1")
        )
    }

    func testNoSessionRequiresLogin() {
        XCTAssertEqual(
            decidePushTap(
                currentUserID: nil,
                serverConfirmedOwnerID: "USER-A",
                eventID: "EVT-A-1"
            ),
            .showLogin
        )
    }
}
~~~

### 29.2. AppDelegate/UNUserNotificationCenterDelegate

Khi triển khai **userNotificationCenter(_:didReceive:withCompletionHandler:)**, callback chỉ ghi **eventID** vào một hàng chờ navigation và phát tín hiệu tới coordinator. Gọi completionHandler đúng thời hạn; không chờ vô hạn một request có thể lỗi/offline. Khi UI sẵn sàng, lấy session hiện hành và fetch event qua backend; không mang access token cũ trong notification response.

### 29.3. Test app bị kill rồi mở từ notification

Một event được tạo khi A đăng nhập, app bị kill, B login sau khi mở từ một nơi khác, rồi user nhấn notification cũ của A. **Current session B** vẫn là nguồn sự thật. Không dùng payload deep link có đường dẫn cũ để tự mở dữ liệu A khi app khởi tạo lại.

## 30. Cài lại ứng dụng: bộ thử nghiệm hai nhánh không giả kết quả OS

| Nhánh | Trước cài lại | Sau cài lại | Điều cần assert |
|---|---|---|---|
| **R1: FID đổi** | INST-1/FID-1 của A còn trên backend | INST-2/FID-2, chưa login | FID-2 **UNBOUND**; chỉ bind sau auth; FID-1 được cleanup riêng. |
| **R2: APNs token đổi** | APNS-1 của A | APNS-2 mới | Gửi APNS-2 chỉ khi có owner hợp lệ, retire APNS-1 khi provider phản hồi/sự kiện có căn cứ. |
| **R3: cùng chuỗi provider** | Target-1 còn gắn A | Bản mới báo lại Target-1 | Không tự coi A đã login; phải verified handover hoặc unbind. |
| **R4: restore từ backup** | Một số state local được phục hồi | Token/installation có thể thay, session stale | Revalidate auth và registration, không tin backup marker. |
| **R5: reinstall khi offline** | Server chưa biết uninstall | App mới chưa liên hệ backend được | Không gắn A/B tự động, không hứa backend đã xóa stale target. |
| **R6: cùng user có hai thiết bị** | A ở INST-1 và INST-TABLET | INST-1 bị gỡ | Cleanup INST-1 không xóa INST-TABLET hợp lệ. |

### 30.1. Test provider trả cùng giá trị là negative control

Nếu logic chỉ hoạt động khi **oldTarget != newTarget**, bản R3 sẽ phơi bày lỗi: account A còn active hoặc B bị chặn vĩnh viễn. Đích provider phải được xem là **định danh kênh vận chuyển**, còn xác thực/handover là sự kiện backend độc lập.

### 30.2. Không mô phỏng reinstall bằng cách chỉ clear SharedPreferences

Trên Android, clear app data, uninstall, reinstall, restore backup và một lần FID rotate là những sự kiện có phần giao nhau nhưng **không đồng nghĩa hoàn toàn**. Trên iOS, simulator reset, uninstall, Keychain preservation và actual APNs production/sandbox cũng khác nhau. Dùng unit fake để kiểm logic, sau đó device tests để quan sát token/APNs callbacks thực; đừng suy một thiết bị thử đại diện mọi model/OS.

### 30.3. Khi uninstall không gửi callback, backend làm gì?

Dựa vào **provider invalid responses, lastSeen freshness, TTL policy và hoạt động đăng ký lại**; với dữ liệu riêng tư, áp chính sách giới hạn gửi tới installation đã không được xác nhận gần đây. Không phát minh một endpoint “client onUninstall” mà app chắc chắn gọi được sau khi hệ điều hành đã xóa nó.

## 31. Thử end-to-end cả foreground, background và app terminated

Các điều kiện này tác động cách OS hiển thị:

| App state | FCM/APNs hoặc OS có thể làm gì? | Mục tiêu kiểm |
|---|---|---|
| **Foreground** | Callback xử lý dữ liệu hoặc delegate quyết định presentation | Không hiện nội dung A sau khi session đổi; app kiểm event authorization. |
| **Background** | OS có thể tự hiển thị payload notification | Payload phải trung tính, backend đã kiểm owner khi gửi. |
| **Process terminated (system)** | Notification có thể được OS giao và app mở lại khi user nhấn | Khôi phục session, không route bằng auth cũ trong RAM. |
| **User force quit** | Push/background delivery có giới hạn theo platform | Không hứa mọi callback chạy; lúc mở lại đối soát backend. |
| **Permission denied** | Hệ thống không hiện non-exempt alert như mong muốn | Không coi registration invalid; UI in-app phải vẫn hoạt động. |
| **Uninstalled** | App không thể xử lý callback | Backend tự retire theo provider/freshness; không gửi private preview. |

### 31.1. Notification permission và direct data delivery

Không khẳng định “Android đã denied POST_NOTIFICATIONS thì mọi FCM callback đều mất” hoặc “iOS denied alert thì APNs token chắc chắn không tồn tại”. Notification registration và quyền presentation khác nhau; ứng dụng vẫn cần test trạng thái backend, payload, channel và background restrictions.

### 31.2. TTL và message backlog

Để tránh thông báo dành cho phiên A xuất hiện lâu sau khi B đăng nhập, đặt **TTL phù hợp** với tính chất event, dùng collapse khi hợp lệ và payload trung tính. Với event bắt buộc phải đến, một **in-app inbox** truy vấn bằng auth hiện hành thường đáng tin hơn việc coi push là cơ chế lưu trạng thái duy nhất.

## 32. Khi nào cần test thiết bị thật thay vì fake?

| Test thuần | Fake đủ kiểm | Cần thiết bị thực |
|---|---|---|
| Version guard A/B | Có | Không cần để chứng minh logic backend. |
| 404/410 classifier | Có với fixture response | API/provider staging để kiểm parser thực. |
| Uninstall không callback | Có thể giả thiếu event | Có nếu muốn quan sát hành vi APNs/FCM thực. |
| FID callback khi register() | Test fake coordinator | Android có Firebase SDK đúng phiên bản. |
| APNs token sau restore | Không thể bảo đảm bằng fake | iOS physical device + sandbox/production config. |
| Auto display khi app background | Fake không mô phỏng hoàn chỉnh | Android/iOS device test với payload cụ thể. |
| POST_NOTIFICATIONS/channel/DND | Unit kiểm quyết định logic | Android OS API 33+ và cài đặt thực. |
| Mở notification sau process kill | Fake test routing | Instrumentation/XCTest/device theo OS. |
| Logout khi offline | Fake network/scheduler là đủ kiểm chính sách | Device test để xem UX và queue thực. |

### 32.1. Không dùng live production tokens trong test log

Nếu cần gửi push staging, dùng Firebase project/APNs sandbox riêng, account giả, event vô hại; giữ IDs trong secret store. Khi báo kết quả, dùng registrationId do backend cấp hoặc fingerprint an toàn, **không dán token thật** vào issue tracker.

### 32.2. Thử nhiều nền tảng nhưng không giả callback giống nhau

Android dùng **FirebaseMessagingService**, iOS dùng **UIApplicationDelegate/UNUserNotificationCenterDelegate** và có thể thêm Firebase Messaging delegate. Một abstraction đa nền tảng nên có event **RegistrationObserved, BindingACKED, ProviderInvalid, LogoutRequested, ReinstallDetectedOnLaunch**; adapter native đảm bảo callback thực được ánh xạ đúng. Không hứa framework cross-platform bỏ mọi khác biệt OS.

## 33. Ma trận 60 ca nghiệm thu token, tài khoản và cài lại

Mỗi case là **fixture độc lập**, trừ khi cột mô tả nêu một chuỗi sự kiện trong cùng case. Dùng **USER-A, USER-B, INST-1, FID-1, FID-2, APNS-1, APNS-2, TOK-OLD** làm mã giả lập; không cộng state của hai case với nhau. Với FCM cần ghi rõ **legacy token hay FID mode**, với APNs cần ghi rõ topic/environment.

| Mã | Đầu vào/sự kiện | Kết quả phải assert |
|---|---|---|
| **N01 — App chưa login** | Provider cấp FID-1/APNS-1 | Có registration UNBOUND, không tự owner A. |
| **N02 — Login A** | A auth hợp lệ, bind FID-1 | Một active binding cho A, lưu generation. |
| **N03 — Duplicate register** | Callback cùng FID-1 lặp | Upsert/lastSeen, không tạo hai subscriptions active. |
| **N04 — Legacy token refresh** | TOK-OLD → TOK-NEW | Supersede đúng token cũ, không gửi hai lần cùng event. |
| **N05 — FID register** | Android register() thành công | Chờ onRegistered(FID), không đọc ID từ Task result. |
| **N06 — Legacy callback** | Android SDK cũ onNewToken | Đăng ký kind FCM_LEGACY_TOKEN, không tự dùng field fid. |
| **N07 — Apple FID** | messaging didReceiveRegistration | Đăng ký kind FCM_FID, không gộp APNs token. |
| **N08 — APNs native** | didRegisterWithDeviceToken | Lấy Data token được OS trả, đúng topic/environment. |
| **N09 — APNs token refresh** | Callback báo token khác | Backend cập nhật đúng registration; không dùng cache cũ. |
| **N10 — Android 13 permission denied** | POST_NOTIFICATIONS từ chối | Không coi FCM registration invalid. |
| **N11 — Notification channel off** | Channel Android bị tắt | Phân biệt hiển thị bị hạn chế với target expired. |
| **N12 — iOS alert denied** | UNUserNotificationCenter authorization denied | Không tuyên bố APNs token bị revoke tự động. |
| **N13 — FCM 404 legacy** | UNREGISTERED của TOK-OLD | Retire đúng TOK-OLD, không xoá FID/thiết bị khác. |
| **N14 — FCM 400 payload** | INVALID_ARGUMENT do payload sai | Fix payload, không retire FID-1. |
| **N15 — FCM 400 proven token** | Payload hợp lệ, target invalid | Retire đúng target có version guard. |
| **N16 — FCM 429** | Quota exceeded | Backoff, không retire registration. |
| **N17 — FCM 503** | Service unavailable | Retry theo quota/backoff, không đánh dấu uninstall. |
| **N18 — FCM sender mismatch** | SENDER_ID_MISMATCH | Sửa project/credential, không logout user. |
| **N19 — FCM third-party auth** | APNs credential cấu hình FCM lỗi | Sửa sender credentials, không xóa đích. |
| **N20 — APNs 410** | Unregistered APNS-1 theo topic | Retire APNS-1 phù hợp timestamp, không xoá APNS-2. |
| **N21 — APNs BadDeviceToken** | 400 | Kiểm environment/format rồi xử lý target đúng. |
| **N22 — APNs wrong topic** | DeviceTokenNotForTopic | Sửa topic/config, không suy user uninstall. |
| **N23 — APNs ExpiredProviderToken** | 403 | Làm mới provider JWT, không retire device token. |
| **N24 — APNs 503** | Provider tạm lỗi | Retry/backoff, không retire. |
| **N25 — Logout A** | A ở FID-1 version1 | Backend unbind A, tăng version, không chờ token đổi. |
| **N26 — Login B same FID** | A đã unbind, B auth | FID-1 active cho B, không active cho A. |
| **N27 — Delayed A bind callback** | A logout/B login rồi callback A tới | Không ghi A đè B; reject stale generation/session. |
| **N28 — Delayed A unbind response** | B đã active rồi response A tới | Client không xóa state B; backend không unbind B. |
| **N29 — Delayed invalid send result** | A gửi FID-1, B bind, A result 404 tới | Không retire version của B. |
| **N30 — Two logged-in accounts** | A ở tablet, B ở phone | Mỗi binding đúng owner, không gộp theo account toàn cục. |
| **N31 — A multi-device logout** | A logout INST-1, A vẫn ở INST-TABLET | Chỉ unbind INST-1, tablet còn ACTIVE. |
| **N32 — Offline logout** | A bấm logout, network unavailable | UX/policy xử lý PendingUnbind hoặc fail closed, không báo ACK giả. |
| **N33 — Client unregister FCM** | unregister() trên FID mode | Không coi là backend unbind đã thành công. |
| **N34 — FCM auto-init** | Unregister rồi app khởi động lại | Có thể re-register cùng FID; không tự gắn owner A. |
| **N35 — Topic stale** | Còn topic A sau B login | Không gửi private content qua topic, dọn subscription. |
| **N36 — Pending A notification** | Provider đã accept trước logout | Payload trung tính; lúc nhấn phải kiểm auth hiện hành. |
| **N37 — A event tapped under B** | Deep link EVT-A-1, current B | Không mở dữ liệu A, API từ chối. |
| **N38 — B event tapped under B** | Backend xác nhận event thuộc B | Cho mở sau auth hiện hành. |
| **N39 — Event tap without login** | Current session nil | Hiển thị login/không fetch nội dung riêng tư. |
| **N40 — Foreground data message** | Callback cũ A tới lúc B | App loại hoặc fetch chỉ với auth B, không hiện A. |
| **N41 — Background auto display** | OS hiện notification payload | Không có nội dung A nhạy cảm ngay trong payload. |
| **N42 — App process killed** | User mở từ old notification | Khôi phục auth, không tin session cũ trong RAM. |
| **N43 — Reinstall new FID** | INST-1/FID-1 → INST-2/FID-2 | FID-2 UNBOUND tới khi login; old cleanup riêng. |
| **N44 — Reinstall new APNs** | APNS-1 → APNS-2 | Gửi tới APNS-2 chỉ sau bind hợp lệ. |
| **N45 — Reinstall same target** | Đích được báo lại cùng chuỗi | Không tự nhận owner A; cần verified handover/bind. |
| **N46 — Reinstall offline** | App mới chưa liên hệ backend | Không khẳng định server đã unbind old target. |
| **N47 — Restored backup** | Local marker/cache được phục hồi | Revalidate session/registration, không trust marker. |
| **N48 — Keychain persists** | iOS app sandbox mới, Keychain có entry cũ | Không tự login/bind nếu auth chưa hợp lệ theo policy. |
| **N49 — Android restored prefs** | Auto Backup khôi phục local ID | Không coi ID đó là installation auth mới. |
| **N50 — Uninstall event absent** | Không có callback client | Backend dựa provider errors/lastSeen, không hứa biết ngay. |
| **N51 — 410 not uninstall proof** | APNs 410 vì token thay | Analytics không xác nhận user đã uninstall. |
| **N52 — Same target duplicate sends** | Hai active rows do migration | Deduplicate event + target hoặc sửa schema uniqueness. |
| **N53 — Send accepted** | FCM/APNs trả thành công | Metric accepted, không suy delivered/opened. |
| **N54 — TTL expires** | Notification hết hạn trước delivery | Không coi user đã đọc, inbox backend vẫn theo policy. |
| **N55 — App Check/attestation** | Client cung cấp một target lạ | Không cấp quyền chỉ từ chuỗi target, kiểm app/auth. |
| **N56 — Account deletion** | User yêu cầu xóa tài khoản | Dọn binding/retention đúng scope, không chỉ SDK unregister. |
| **N57 — Privacy logs** | Registration failed | Log reason + fingerprint giảm nhạy cảm, không dump target. |
| **N58 — Sandbox vs production** | APNs token từ sandbox | Không gửi production endpoint/topic sai. |
| **N59 — Platform parity** | Cùng A → B → reinstall | Android/iOS khác token API nhưng owner state nhất quán. |
| **N60 — FID migration** | Một số app clients còn legacy | Backend gửi đúng token/fid field và cleanup migration an toàn. |

### 33.1. Tập nghiệm thu tối thiểu

Ưu tiên **N01–N09, N13–N15, N20, N23, N25–N29, N32–N37, N41–N50, N53 và N60**. Đây là nhóm bắt được ba lỗi trong tiêu đề: đích đã invalid, account switch và reinstall. Các ca permission/topic/credential/privacy không nên loại khỏi kiểm thử phát hành dù không nằm trong bộ tối thiểu.

### 33.2. Phải có ít nhất ba lần cố ý đổi thứ tự

1. **Bind A** bị giữ, **logout A → login B** hoàn tất rồi mới thả bind A.
2. **Provider invalid result** bị giữ, **registration B** tạo version mới rồi mới thả invalid result.
3. **Uninstall trước khi backend biết**, **new installation register** rồi backend mới xử lý response invalid cũ.

Nếu bỏ version guard mà test vẫn xanh trong cả ba thứ tự, bộ test không chứng minh được tính an toàn khi event đến muộn.

### 33.3. Một test provider không được gọi là test permission

Fake FCM trả 404/200 chứng minh classifier, không chứng minh Android POST_NOTIFICATIONS, iOS user authorization hay OS notification presentation. Phân lớp rõ để tránh kết luận sai.

## 34. Kịch bản Gherkin: thông báo an toàn theo vòng đời

~~~gherkin
Feature: Quản lý đích push khi token hết hạn, chuyển tài khoản và cài lại

  Scenario: Đăng ký trước khi có tài khoản
    Given app vừa cài và chưa login
    When provider trả FID-1
    Then backend không gán owner USER-A hoặc USER-B
    And trạng thái là UNBOUND theo policy

  Scenario: Người A liên kết đích sau xác thực
    Given USER-A có phiên đăng nhập hợp lệ
    And app có đích FID-1 chưa gắn tài khoản
    When backend xác minh yêu cầu bind A
    Then FID-1 có đúng một ACTIVE binding cho USER-A
    And server trả binding generation

  Scenario: Token cũ hết hiệu lực
    Given backend từng gửi đến TOK-OLD legacy
    When FCM trả 404 UNREGISTERED cho chính TOK-OLD
    Then backend retire TOK-OLD
    And không xóa các installations khác của cùng user

  Scenario: Lỗi payload không được hiểu nhầm là token sai
    Given FCM target FID-1 được đăng ký hợp lệ
    When server gửi payload không hợp lệ và nhận 400 INVALID_ARGUMENT
    Then server sửa payload
    And không retire FID-1 chỉ vì HTTP 400

  Scenario: APNs provider token hết hạn
    Given device token APNS-1 còn registration active
    When APNs trả 403 ExpiredProviderToken
    Then server xử lý credential provider
    And không xóa APNS-1 vì nhầm là device token hết hạn

  Scenario: APNs xác nhận token không hợp lệ
    Given backend có APNS-1 và APNS-2
    When APNs trả 410 Unregistered cho APNS-1 cùng topic
    Then chỉ APNS-1 matching version được retire
    And APNS-2 không bị thay đổi

  Scenario: USER-A đăng xuất nhưng FID không đổi
    Given FID-1 đang active cho USER-A
    When backend xác nhận unbind USER-A
    Then binding A không còn quyền gửi nội dung riêng tư
    And không cần chờ Firebase phát một FID mới

  Scenario: USER-B đăng nhập trên cùng installation
    Given A đã unbind khỏi FID-1 với version 2
    When B xác thực và bind bằng version hiện hành
    Then FID-1 active cho USER-B
    And USER-A không có active binding trên FID-1

  Scenario: Lệnh logout cũ không xóa binding mới
    Given USER-B đã bind FID-1 tại version 3
    When một lệnh unbind cũ của A với expectedVersion 1 tới muộn
    Then backend từ chối lệnh stale
    And FID-1 tiếp tục active cho B

  Scenario: Lỗi provider từ send cũ đến sau bind mới
    Given request gửi tới FID-1 được tạo khi A còn owner
    And USER-B đã bind một version mới
    When provider trả UNREGISTERED của request cũ
    Then backend không retire binding version mới của B

  Scenario: Callback token A đến sau khi B login
    Given A đã logout và B đã đăng nhập
    When callback đăng ký từ session A được phát muộn
    Then client bỏ response A
    And backend không ghi A đè B

  Scenario: Đăng xuất lúc offline
    Given thiết bị đang mất mạng khi USER-A yêu cầu logout
    When backend chưa xác nhận unbind
    Then app không báo unbind hoàn tất một cách sai lệch
    And thực hiện chính sách fail-closed hoặc an toàn payload

  Scenario: Thông báo A được nhấn dưới phiên B
    Given OS đã có notification EVT-A-1 từ trước
    And người dùng hiện tại là USER-B
    When B nhấn notification cũ của A
    Then app kiểm API với auth USER-B
    And không hiển thị nội dung thuộc USER-A

  Scenario: Android từ chối quyền hiển thị
    Given FCM registration còn hợp lệ
    And user từ chối POST_NOTIFICATIONS trên Android 13 trở lên
    When server thử gửi một thông báo
    Then backend không kết luận FID đã hết hạn chỉ vì không thấy alert
    And UX phân biệt quyền OS với provider registration

  Scenario: Cài lại tạo FID mới
    Given bản cài cũ dùng FID-1
    When ứng dụng cài mới được callback FID-2
    Then FID-2 chưa gắn owner nếu chưa xác thực
    And backend cleanup FID-1 riêng theo policy

  Scenario: Cài lại nhưng provider báo cùng một đích
    Given đích Target-1 từng liên kết USER-A
    When bản cài mới báo lại Target-1
    Then backend không tự xem USER-A đang login
    And yêu cầu verified handover hoặc unbind trước khi bind account mới

  Scenario: User gỡ app mà server không nhận callback
    Given app bị gỡ khi không có mạng
    When backend chưa nhận registration mới hoặc invalid response
    Then server không tuyên bố đã nhận event uninstall từ app
    And dữ liệu nhạy cảm không nằm trong payload push có thể tới muộn

  Scenario: Restore backup có thể đổi token
    Given app được phục hồi trên một thiết bị khác
    When hệ thống cấp lại APNs token hoặc Firebase FID
    Then app đăng ký lại và kiểm auth hiện hành
    And không bind dựa vào token cache cũ

  Scenario: Hai callbacks cùng FID không tạo hai subscriptions
    Given FID-1 đang active cho B
    When onRegistered báo FID-1 thêm lần nữa
    Then backend cập nhật lastSeen hợp lệ
    And không gửi hai bản của cùng event tới FID-1

  Scenario: Không tin response success là thông báo được đọc
    Given APNs hoặc FCM chấp nhận request gửi
    When server ghi thống kê delivery
    Then trạng thái mới chỉ là provider accepted
    And không đánh dấu user đã mở thông báo nếu không có event mở
~~~

### 34.1. Gherkin phải điều khiển được event thứ tự ngược

Các scenario stale request cần fake network/provider có **hold/release**. Không dựa vào random delay hoặc Internet chậm tình cờ để tạo race. Một test có thể đưa callback A vào queue, hoàn tất bind B, rồi cố ý release A; assertion phải kiểm backend owner **và** local navigation/cache.

### 34.2. Không dùng Gherkin để thay test APNs/FCM thật

Scenario về provider error có thể chạy hoàn toàn với fake response; scenario về APNs callback, iOS restore và Android permission cần integration/device tests. Mọi báo cáo phải ghi rõ **đã chạy fake** hay **đã quan sát OS thật**, không tự đánh dấu cả hai đạt chỉ vì step logic xanh.

## 35. Bài thực hành: FieldNotes kiểm vòng đời đích thông báo

### 35.1. Quy ước chung

Bài sử dụng ứng dụng **FieldNotes**, các account giả **USER-A** và **USER-B**, một thiết bị dùng chung và một thiết bị dự phòng. **Provider target FID-1, FID-2, TOK-OLD, APNS-1, APNS-2** đều là chuỗi kiểm thử, không thể gửi thông báo thật.

**Các bài P1–P9 độc lập**. Mỗi bài bắt đầu với trạng thái được mô tả riêng, không cộng dồn owner/version từ bài trước. Nếu bài có nhiều event, chúng chỉ nối tiếp **trong chính bài đó**. Biến **server binding generation** dùng trong bài là số do server quản lý; không dùng session generation của client làm tương đương tuyệt đối.

### 35.2. P1 — Một FID dùng lần lượt cho hai tài khoản

**Trạng thái ban đầu:** FakePushBindingStore có FID-1 **UNBOUND, generation=1**.

~~~text
T0  USER-A login: bind FID-1, expected generation 1
T1  USER-A logout: unbind FID-1, expected generation từ T0
T2  USER-B login: bind FID-1, expected generation từ T1
T3  Callback unbind A cũ, mang generation của T0, đến muộn
~~~

Yêu cầu tính **generation và owner tại T0, T1, T2, T3**; quyết định callback T3 có được đổi owner hay không, và viết một unit test kiểm **activeTargets("USER-A")** cùng **activeTargets("USER-B")**.

### 35.3. P2 — Phân loại provider errors

Năm ca nhỏ **độc lập**, với payload đúng định dạng trừ nơi nêu riêng:

| Ca | Provider | Status/reason | Phụ kiện |
|---|---|---|---|
| E1 | FCM legacy | 404 UNREGISTERED | Đích TOK-OLD |
| E2 | FCM | 400 INVALID_ARGUMENT | Lỗi payload key, đích FID-1 còn hợp lệ |
| E3 | FCM | 503 UNAVAILABLE | FID-1 |
| E4 | APNs | 410 Unregistered | APNS-1 + đúng topic |
| E5 | APNs | 403 ExpiredProviderToken | APNS-1, server JWT quá cũ |

Yêu cầu đánh dấu ca nào **retire target**, ca nào **retry**, ca nào **fix payload/credential**. Giải thích tại sao E5 **không** chứng minh APNS-1 hết hạn và E4 **không** chứng minh user đã uninstall.

### 35.4. P3 — Response của lần gửi cũ đến sau binding mới

**Trạng thái độc lập:** target FID-1 ban đầu active cho A ở **version=2**.

~~~text
09:00  Backend gửi EVT-A-1 tới FID-1, ghi sentGeneration=2
09:01  A logout, row chuyển UNBOUND version=3
09:02  B login, row chuyển ACTIVE B version=4
09:03  FCM trả UNREGISTERED cho send ở 09:00
~~~

Yêu cầu:

1. Nếu chạy **DELETE WHERE target=FID-1** ở 09:03, lỗi gì xảy ra?
2. Với **retireFromSend(FID-1, sentGeneration=2)**, expected Boolean?
3. Owner/version/status cuối là gì?
4. Điều gì phải làm nếu FID-1 thực sự invalid ngay cả với B? Đưa ra phương án re-registration/reconciliation, không tin kết quả 09:00 có thể xóa mù phiên B.

### 35.5. P4 — Cài lại: đích mới và đích giữ nguyên

**Hai nhánh độc lập**:

- **P4-A:** trước khi gỡ app, INST-1/FID-1 active cho A. Khi cài lại, SDK báo **FID-2**, bản mới chưa đăng nhập.
- **P4-B:** trước khi gỡ app, APNS-1 từng active cho A. Khi cài lại, SDK vẫn báo chuỗi **APNS-1**, USER-B muốn login.

Yêu cầu:

1. FID-2 ở P4-A phải có owner nào trước login?
2. Có được tự xóa tất cả đích A trên mọi thiết bị chỉ vì FID-1 chưa nhận push không?
3. Có được tự bind B vào APNS-1 mà không xác thực/hand-over không?
4. Backend có biết chắc app bị gỡ vào đúng thời điểm không?
5. Nếu Auto Backup/Keychain giữ một dấu vết login cũ, hành động an toàn tiếp theo là gì?

### 35.6. P5 — Thông báo cũ bị nhấn sau khi chuyển account

**Ca độc lập:** EVT-A-1 được provider accept lúc A còn login. App đã gửi payload trung tính. Sau đó A logout và B login; B nhấn thông báo trong OS tray.

Yêu cầu:

1. Có được mở thẳng màn chi tiết A từ eventID không?
2. API nên xác thực bằng phiên nào?
3. Nếu API trả event owner=A nhưng current user=B, expected decision?
4. Vì sao user có thể đã thấy notification trung tính dù backend đã unbind A?
5. Nếu notification payload chứa nội dung A trước đó, app có thể hồi tố xóa điều user đã thấy không?

### 35.7. P6 — Hai thiết bị của cùng người A

**Trạng thái độc lập:** USER-A có:

~~~text
INST-PHONE  -> FID-P -> ACTIVE USER-A
INST-TABLET -> FID-T -> ACTIVE USER-A
~~~

Khi A logout chỉ trên INST-PHONE, hãy mô tả các binding sau logout, số đích active của A và hành vi gửi event mới. Vì sao query **DELETE FROM registrations WHERE owner='USER-A'** cho một logout trên phone là sai?

### 35.8. P7 — Dùng fake gate để phát callback theo thứ tự xấu

**Ca nối tiếp trong P7:**

~~~text
S0: A login, bind FID-1 at version 2
S1: Hold server response for A registration refresh
S2: A logout: server unbind -> version 3
S3: B login and bind -> version 4
S4: Release A registration callback / stale bind request
S5: Release an old provider invalid response from send at version 2
~~~

Yêu cầu viết test không dùng sleep: giữ callback ở **DeferredFakeTransport**, kiểm owner B trước và sau S4/S5. Nếu stale response A đến client, UI cũng không được reset session B.

### 35.9. P8 — Hỗn hợp FCM legacy và FID

**Ba installations giả định độc lập trong P8:**

| Installation | Trước nâng cấp | Sau nâng cấp |
|---|---|---|
| L1 | Legacy token TOK-L1 | Migrate FID-L1 |
| L2 | Legacy token TOK-L2 | Chưa nâng cấp |
| N1 | FID-N1 | Không đổi |

Backend cần gửi một event có cùng chính sách tới mỗi installation đang active đúng account. Hỏi:

1. Cuối quá trình có bao nhiêu **target chính** hợp lệ nếu cả ba installation đều active?
2. Dùng field nào để gửi cho L1, L2, N1?
3. Nếu backend giữ cả TOK-L1 và FID-L1 trong danh sách gửi, có rủi ro gì?
4. Khi TOK-L1 trả 404 sau migration, có được retire FID-L1 không?
5. Những SDK/callback mới nào cần kiểm tra trước khi rollout?

### 35.10. P9 — Lập kế hoạch nghiệm thu

Chọn tối thiểu **15 mã** trong N01–N60, bắt buộc có **N01, N05, N13, N14, N20, N23, N25, N26, N27, N29, N36, N37, N43, N45, N60**. Phân loại:

- **Pure unit:** decision/registry/reason classifier/route authorization.
- **Backend integration:** transaction owner/version, idempotency, send-time lookup và migration.
- **Platform/device:** FCM/APNs callback, permission, reinstall, backup/restore, auto display.

Mỗi case cần **đầu vào, thao tác giả lập, state backend trước/sau, kết quả UI và cách chứng minh**. Đề xuất metric không nhạy cảm như **active-bind count, invalid-target count, stale-target age, duplicate event rate và rejected stale-command count**, không ghi target thật.

## 36. Đáp án tự đối chiếu P1–P9

### 36.1. P1 — Generation tăng, owner chỉ có một

| Bước | Owner | Server generation | Ghi chú |
|---|---|---:|---|
| Trước T0 | NULL | 1 | Registration chưa gắn user. |
| T0 bind A | **USER-A** | **2** | Có đúng một binding của A. |
| T1 unbind A | NULL | **3** | A không còn nhận private push tại đích. |
| T2 bind B | **USER-B** | **4** | B nhận quyền theo auth hiện hành. |
| T3 stale unbind A | **USER-B** | **4** | Lệnh A version=2 bị từ chối; không đổi B. |

**Active targets cuối:** USER-A = **0**, USER-B = **1** (chỉ FID-1). Điều này không có nghĩa A bị logout khỏi mọi thiết bị khác; fixture P1 chỉ có một installation.

### 36.2. P2 — Các lỗi không đồng nghĩa

| Ca | Kết quả |
|---|---|
| **E1** FCM 404 | Retire đúng TOK-OLD; không xóa account. |
| **E2** FCM 400 payload sai | Fix payload; giữ FID-1. |
| **E3** FCM 503 | Backoff/retry, giữ FID-1. |
| **E4** APNs 410 | Retire APNS-1 matching topic/version/timestamp; không kết luận chắc uninstall. |
| **E5** APNs 403 ExpiredProviderToken | Làm mới provider JWT/cấu hình; giữ APNS-1. |

### 36.3. P3 — Lỗi provider cũ không được xóa B

DELETE WHERE target vô điều kiện sẽ xóa **binding B version=4**. **retireFromSend(FID-1,2) trả false** vì row hiện có version 4; kết quả cuối vẫn **ACTIVE USER-B, version=4**. Nếu provider tiếp tục trả invalid cho send **phiên bản B** hoặc B re-register cho thấy target mới, xử lý riêng với send attempt/registration mới; không “cố giữ FID-1 vĩnh viễn”.

### 36.4. P4 — Reinstall không tạo quyền user

P4-A: **FID-2 UNBOUND trước login**, FID-1 cleanup riêng theo invalid/stale/verified handover; không xóa tablet khác của A. P4-B: **cùng APNS-1 không chứng minh A hay B là owner**, cần auth và chuyển binding an toàn. Backend **không biết ngay chính xác thời điểm uninstall**. Khi dữ liệu backup/Keychain tồn tại, **revalidate auth và đăng ký provider mới**, không tin marker local.

### 36.5. P5 — Quyền mở nội dung là quyền hiện hành

Không mở thẳng chi tiết A. Dùng **current auth USER-B** gọi API, nếu event thuộc USER-A thì **deny/NotFound/403 theo policy**. Push trung tính đã được provider accept trước logout có thể vẫn hiện sau đó, vì không thu hồi hoàn hảo các thông báo đã đến OS. Không thể xóa thông tin A mà user đã nhìn thấy từ payload cũ; vì thế **giảm dữ liệu nhạy cảm trước khi gửi** là bảo vệ quan trọng.

### 36.6. P6 — Logout một thiết bị không phải toàn bộ user

Sau logout phone: **FID-P UNBOUND**, **FID-T vẫn ACTIVE USER-A**, nên số active targets A còn **1**. Lệnh DELETE toàn bộ owner A sẽ làm tablet mất thông báo dù người dùng vẫn đăng nhập ở đó.

### 36.7. P7 — Callback đến muộn

Khi B đã bind version=4, **bind A cũ và provider invalid result mang version=2 phải bị reject**. Backend owner B không đổi, client session B không bị reset. Fake gate phát events theo thứ tự rõ, không cần ngủ để tạo race. Test phải **trượt** nếu bỏ generation check.

### 36.8. P8 — Ba installations, ba target chính

Kết quả cuối: **3 active primary targets**, gồm **FID-L1 qua message.fid**, **TOK-L2 qua message.token (legacy)** và **FID-N1 qua message.fid**. Không gửi cả TOK-L1 và FID-L1 cho cùng installation vì có nguy cơ duplicate/thất bại cũ. TOK-L1 404 **chỉ retire TOK-L1**, không FID-L1. Migration cần SDK, callback onRegistered/didReceiveRegistration, backend fid field, các thông số Firebase/Apple phù hợp và kiểm rollback theo tài liệu chính thức.

### 36.9. P9 — Kế hoạch test

Bảng nộp có ít nhất 15 ca bắt buộc được phân lớp rõ, mỗi case có evidence. Một bộ test thuần chỉ chứng minh **logic binding**, không chứng minh APNs/FCM token trên máy thật. Monitoring chỉ giữ số lượng/tỷ lệ/lý do an toàn; không thu thập raw token hoặc dữ liệu thông báo riêng tư.

### 36.10. Sản phẩm học viên cần nộp

1. **Sơ đồ owner binding** cho A logout, B login trên cùng FID.
2. **Schema push registry** tách provider, targetKind, app/environment, owner và bindingGeneration.
3. **Fake server** có bind/unbind/retire version guard.
4. **Test provider classifier** cho FCM 404/400 và APNs 410/403.
5. **Test stale callbacks** sau B login và sau registration mới.
6. **Hai reinstall scenarios**: target đổi và target không đổi.
7. **Notification tap authorization** không mở event A dưới session B.
8. **Bảng migration FCM legacy → FID** và APNs token routing.
9. **15+ acceptance cases** có tầng kiểm thử, expected behavior và bằng chứng.

### 36.11. Rubric gợi ý

| Trọng số | Tiêu chí | Dấu hiệu đạt |
|---:|---|---|
| **20%** | Account isolation | Unbind A + bind B có version, stale A không ghi đè B. |
| **20%** | Provider error semantics | FCM 400/404 và APNs 403/410 được phân loại đúng. |
| **15%** | Reinstall/restore | Không giả token luôn đổi, không tự khôi phục owner. |
| **15%** | Safe notification content | Không leak nội dung A qua OS auto display/tap. |
| **10%** | Android/iOS APIs | FCM FID migration, APNs callback và permission đúng. |
| **10%** | Backend integrity | Scoped registry, send-time checks, stale result CAS. |
| **10%** | QA evidence | Unit/backend/device tách biệt, logs không nhạy cảm. |

**Rubric chỉ phục vụ học tập**, không phải cấu hình chấm điểm tự động.

## 37. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Sửa thế nào |
|---|---|---|
| Coi FCM/APNs target là user identity | Token cũ của A được dùng khi B đăng nhập | Binding riêng, xác thực user/session. |
| Gắn owner trong callback không kiểm login | Callback sau logout hồi sinh A | Chỉ bind sau auth, guard generation. |
| Cho rằng logout làm token/FID luôn đổi | A và B có thể dùng cùng đích | Unbind phía server dù mã không đổi. |
| Chỉ gọi FCM unregister ở logout | Backend vẫn giữ binding A | Revoke/unbind backend, rồi SDK cleanup theo policy. |
| Coi FCM unregister xóa FID | Re-register có thể dùng cùng FID | Hiểu FID lifecycle và auto-init. |
| Dùng deleteToken ở FID SDK mới như bắt buộc | API deprecated/sai mode | Dùng unregister và callback của SDK tương thích. |
| Gọi FCM register rồi đọc FID từ Task result | Không có đích gửi đúng | Lắng nghe onRegistered/registration delegate. |
| Không xử lý repeated onRegistered | Server mất registration nếu cleanup trước đó | Upsert/refresh lastSeen định kỳ. |
| Lưu APNs token cố định ở local mãi | Token đổi và backend gửi đích sai | Gọi registerForRemoteNotifications khi launch. |
| Cho rằng APNs token dài cố định | Token bị cắt hoặc encode sai | Xử lý Data nguyên vẹn, không hard-code size. |
| Gửi APNs token vào field FCM fid | Provider từ chối đích | Target kind và project/topic rõ. |
| Gửi FID vào APNs endpoint | Không phải APNs device token | Chọn đúng provider. |
| Gửi cả legacy token và FID mới | Duplicate/event không cần thiết | Một primary target trên installation/version. |
| Không tách sandbox và production APNs | BadDeviceToken/topic mismatch | Đúng environment, topic và credential. |
| Coi FCM 404 là user logout | Xóa account/thiết bị khác sai | Retire đúng registration, không revoke account. |
| Coi FCM 400 luôn là token invalid | Xóa hàng loạt đích tốt vì payload sai | Kiểm FCM error details và payload. |
| Coi APNs 403 ExpiredProviderToken là user uninstall | Retire toàn bộ APNs targets | Làm mới JWT credential phía server. |
| Coi APNs 410 là sự kiện uninstall chắc chắn | Analytics và cleanup sai | Đánh dấu target invalid theo topic/time, không suy nguyên nhân. |
| Coi tất cả HTTP 5xx/429 là invalid | Mất khả năng gửi tới user | Retry/backoff/rate-limit. |
| Không lưu provider reason/time | Không biết phải sửa backend hay target | Lưu reason code và send attempt metadata. |
| Provider error cũ xóa B mới | Mất binding B | Compare registration/version/send attempt. |
| Lệnh unbind A đến muộn xóa B | Account isolation bị phá | Expected generation + owner guard. |
| Client gửi ownerUserID tùy ý được server tin | Chiếm nhận thông báo user khác | Owner suy từ authenticated session. |
| Biết FID chuỗi là được quyền bind | Người khác có thể hijack/DoS registration | Auth/session + app proof + anti-abuse. |
| Chỉ kiểm generation ở client | Request A có thể tới backend sau logout | Server transaction CAS và session revocation. |
| Gỡ app thì mong có onUninstall callback | Server không biết ngay | Stale policy và provider invalid responses. |
| Reinstall luôn tạo token mới | Same-value branch bị bỏ sót | Test cả new target và same target. |
| Reinstall luôn giữ token cũ | Mất registration mới | Re-register từ OS/provider. |
| Tin restored local login là hợp lệ | Đăng nhập sai người/đích | Revalidate auth và installation context. |
| Xóa tất cả đích của A khi logout một máy | Tablet A mất push | Scoped per-installation unbind. |
| Coi POST_NOTIFICATIONS denied là FCM expired | Retire target đang còn dùng được | Tách quyền hiển thị và provider target. |
| Gửi private content trong notification payload | OS có thể hiện trước khi app check owner | Nội dung trung tính, fetch bằng auth. |
| Tin ownerHint trong data payload | Bị replay và không chứng minh quyền | API kiểm current auth. |
| Deep link mở thẳng cache A dưới phiên B | Lộ dữ liệu sau chuyển tài khoản | Reauthorize khi mở, partition cache theo user. |
| Dùng FCM topics làm private ACL | Subscription trễ/unsubscribe thất bại | Direct send có auth, topic chỉ cho nội dung phù hợp. |
| Không xóa delivered notification theo scope | Thông báo A còn khi B login | Cleanup theo owner/tag và policy. |
| Gọi cancelAll muộn sau B login | Xóa luôn thông báo mới của B | Session generation guard. |
| Coi provider 200 là user đã đọc | Analytics sai | Tách accepted/delivered/opened. |
| Không giới hạn TTL cho event stale | Tin cũ xuất hiện lâu sau đổi user | TTL/collapse có chính sách, inbox authoritative. |
| Log raw token, FID, payload hoặc auth | Lộ kênh vận chuyển/dữ liệu | Fingerprint, encryption, log retention. |
| Chỉ chạy fake rồi nhận là test APNs thực | Không biết OS behavior/entitlement | Device tests đúng môi trường. |
| Không đối chiếu phiên bản SDK FCM mới | Gọi API deprecated/sai signature | Kiểm SDK, FID migration và backend field. |

## 38. Checklist triển khai và phát hành

### 38.1. Vòng đời đích và account

- [ ] Định nghĩa provider, target_kind, app/project/topic/environment riêng.
- [ ] User owner **không** được suy trực tiếp từ FCM/APNs target.
- [ ] Callback registration trước login được lưu UNBOUND/tiếp nhận theo policy.
- [ ] Repeated registration cùng FID cập nhật lastSeen, không sinh duplicate.
- [ ] Logout A thực hiện backend unbind/revoke có ACK; có chính sách offline rõ.
- [ ] Login B trên cùng installation có authenticated bind và version guard.
- [ ] Late bind/unbind/result của A không thể thay owner B.
- [ ] Multi-device logout chỉ tác động đúng installation/session.
- [ ] Retry/callback mới từ provider không vượt server authorization.

### 38.2. FCM/Android

- [ ] Kiểm Firebase SDK version và chế độ FID hoặc legacy.
- [ ] Với FID mode, Android flag đúng và onRegistered/onUnregistered được xử lý.
- [ ] register() không được dùng như phương thức trả FID trực tiếp.
- [ ] Khi migration, backend dùng **fid** cho FID và **token** cho legacy theo hướng dẫn.
- [ ] Old token được retire đúng installation, không làm mất FID mới.
- [ ] Xử lý 404 UNREGISTERED, 400 INVALID_ARGUMENT có detail, 429/5xx và project mismatch riêng.
- [ ] Android 13+ POST_NOTIFICATIONS và channel policy được test nhưng không coi là token validity.
- [ ] App background notification payload không chứa nội dung user nhạy cảm.
- [ ] Topics của account cũ không trở thành đường gửi private content sau logout.
- [ ] Auto-init/unregister semantics được kiểm với SDK đang cài.

### 38.3. APNs/iOS

- [ ] registerForRemoteNotifications gọi ở thời điểm phù hợp mỗi lần launch.
- [ ] didRegisterForRemoteNotificationsWithDeviceToken đọc Data nguyên vẹn, không dùng token cache.
- [ ] Sender dùng đúng APNs topic/environment, credential.
- [ ] APNs 410 xử lý token/timestamp, không suy chắc uninstall.
- [ ] APNs 403 ExpiredProviderToken được xử lý như lỗi server JWT.
- [ ] Nếu iOS dùng FCM, APNs token được map đúng sang Firebase Messaging.
- [ ] Firebase Messaging FID callback dùng SDK mới/flag đúng, không nhân đôi đích FCM và APNs.
- [ ] Permission từ UNUserNotificationCenter, Focus/OS settings được kiểm riêng.
- [ ] Notification tap dưới session mới luôn reauthorize event.
- [ ] Restore backup, reinstall và Keychain được test không giả auth tự đúng.

### 38.4. Backend, UX và quyền riêng tư

- [ ] Upsert/bind/unbind/retire có transaction, expected generation và owner guard.
- [ ] Registration target được bảo vệ ở storage và log; request phải xác thực.
- [ ] Resolve targets ở send-time, filter active/opt-in/TTL đúng owner.
- [ ] Nếu provider error cũ về muộn, không retire bản ghi vừa refresh/rebind.
- [ ] Reinstall chưa báo lên server không được coi đã xóa binding cũ.
- [ ] Payload push hiển thị trên OS là trung tính, nội dung thật fetch qua auth.
- [ ] Cache/inbox local được partition theo profile và cleanup theo policy.
- [ ] Delivered notifications của account cũ được dọn theo tag/owner, không xóa nhầm B.
- [ ] 200 accepted không được ghi nhầm user opened.
- [ ] Logs/telemetry không chứa PII, raw tokens, auth credentials hay nội dung nhạy cảm.
- [ ] Fake tests cover đảo callback order; device tests cover UI/permission/APNs/FCM và reinstall thật.
- [ ] Có runbook quản lý sự cố credential, token invalid flood và migration rollout.

## 39. Tài liệu chính thức và lưu ý phiên bản

### 39.1. Firebase/FCM

- [Firebase — Migrate from Registration Tokens to Firebase Installation IDs](https://firebase.google.com/docs/cloud-messaging/migrate/tokens-to-fids): migration mới, callbacks **onRegistered**, FID, register/unregister và backend fid field.
- [Firebase — Best practices for FCM registration management](https://firebase.google.com/docs/cloud-messaging/manage-tokens): stale registrations, lastSeen, invalid responses và refresh.
- [Firebase — FCM error codes](https://firebase.google.com/docs/cloud-messaging/error-codes): UNREGISTERED, INVALID_ARGUMENT, quotas, auth/project errors.
- [Firebase — Android FCM setup and FID registration](https://firebase.google.com/docs/cloud-messaging/android/get-started): FirebaseMessagingService, FID mode, onRegistered, Android permission.
- [Firebase — Android FirebaseMessagingService API](https://firebase.google.com/docs/reference/kotlin/com/google/firebase/messaging/FirebaseMessagingService): onRegistered/onUnregistered và legacy onNewToken.
- [Firebase — Android FirebaseMessaging API](https://firebase.google.com/docs/reference/kotlin/com/google/firebase/messaging/FirebaseMessaging): register/unregister và auto-init.
- [Firebase — Apple FCM setup](https://firebase.google.com/docs/cloud-messaging/ios/get-started): APNs mapping, delegate và FID setup.
- [Firebase — Swift MessagingDelegate](https://firebase.google.com/docs/reference/swift/firebasemessaging/api/reference/Protocols/MessagingDelegate): didReceiveRegistration callback.
- [Firebase — Firebase Installations](https://firebase.google.com/docs/projects/manage-installations): FID lifecycle.

### 39.2. Apple APNs và notification presentation

- [Apple — Registering your app with APNs](https://developer.apple.com/documentation/usernotifications/registering-your-app-with-apns): registerForRemoteNotifications, token delivery và không cache token local.
- [Apple — didRegisterForRemoteNotificationsWithDeviceToken](https://developer.apple.com/documentation/uikit/uiapplicationdelegate/application(_:didregisterforremotenotificationswithdevicetoken:)): nhận device token khi đăng ký.
- [Apple — Handling notification responses from APNs](https://developer.apple.com/documentation/usernotifications/handling-notification-responses-from-apns): 410/timestamp, BadDeviceToken, provider errors.
- [Apple — UserNotifications](https://developer.apple.com/documentation/usernotifications): authorization, delivered notifications và xử lý response.
- [Apple — Registering for remote notifications](https://developer.apple.com/documentation/uikit/uiapplication/registerforremotenotifications()): đăng ký remote notifications.

### 39.3. Android notifications và bảo mật

- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/compose/notifications/notification-permission): API 33+ POST_NOTIFICATIONS.
- [Android Developers — Notifications overview](https://developer.android.com/develop/ui/views/notifications): channels, hiển thị và quản lý notification.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): xác thực, dữ liệu nhạy cảm, storage và riêng tư.

**Chú ý về phiên bản 2026:** Firebase đang chuyển FCM registration tokens sang FIDs. Những callback như **onNewToken/getToken/deleteToken** có thể vẫn hiện trong app legacy nhưng **đã bị đánh dấu deprecated** trong SDK mới; code production phải chọn API theo phiên bản và lộ trình migration. APNs device token của Apple vẫn là một lớp riêng. Tài liệu ở bước này tập trung thiết kế và bài kiểm thử; **chưa chạy build Gradle/Xcode, thiết bị thật hoặc Content QA chuyên môn**.

## 40. Kết luận

**Token hết hạn, chuyển tài khoản và cài lại ứng dụng là ba loại biến cố khác nhau.** Mã đích FCM/APNs có thể đổi hoặc mất hiệu lực mà tài khoản không đổi; USER-A có thể logout rồi USER-B login trên cùng installation mà FID/APNs token **không đổi**; và cài lại app **không cung cấp một uninstall callback đáng tin cho backend**, cũng không tự cấp quyền gắn target cho tài khoản cũ hay mới.

Thiết kế an toàn đặt **server-verified ownership, binding generation, scoped registration, provider error classification và stale response guards** ở trung tâm. Với FCM, phân biệt **legacy token** và **FID** theo SDK hiện hành; với APNs, phân biệt **device token 410** và **provider JWT 403**. Khi thông báo đã được đưa vào hệ điều hành, không giả app có thể thu hồi mọi nội dung từng hiển thị: **payload trung tính, TTL phù hợp, logout/unbind và API authorization khi người dùng mở** là các lớp bảo vệ bổ sung cho nhau.

Một bộ kiểm thử tốt phải chứng minh **404/410 chỉ retire đúng đích**, **logout A không xóa B**, **callback A cũ không hồi sinh owner A**, **reinstall với target mới hoặc giống cũ đều không tự bind tài khoản**, và **notification của A không mở được dưới session B**. Khi các bất biến đó được giữ trên Android, iOS và backend, hệ thống thông báo vừa đáng tin hơn trước thay đổi provider, vừa bảo vệ dữ liệu người dùng trong những thời điểm vòng đời dễ xảy ra race nhất.
