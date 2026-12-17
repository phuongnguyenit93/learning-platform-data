# Quản lý device token, cập nhật token và liên kết với tài khoản

## 1. Vì sao push đến đúng điện thoại vẫn có thể sai người?

Một ứng dụng di động có thể nhận thông báo đẩy (push notification) từ Apple Push Notification service (APNs) hoặc Firebase Cloud Messaging (FCM). Để nhà cung cấp gửi đến **đúng bản cài đặt ứng dụng**, client phải đăng ký với hệ thống push và chuyển một **định danh nhận thông báo** đến backend. Nhưng hệ thống push **không tự biết người dùng doanh nghiệp nào đang đăng nhập** trong ứng dụng.

Ví dụ giả định xuyên suốt của **Delivery**: nhân viên **A** thuộc `org-1` được xử lý đơn **73** trên điện thoại chung; sau ca làm, A đăng xuất và **B** đăng nhập, chỉ có quyền đơn **91**. Nếu backend vẫn giữ quan hệ “định danh push của bản cài đặt này → A”, màn hình khóa của B có thể hiện “Đơn 73 đã được giao”, dù B không được xem đơn đó. Ngược lại, khi APNs/FCM đổi định danh, backend tiếp tục gửi đến định danh cũ thì A không nhận được cập nhật hợp lệ.

Bài học **“Quản lý device token, cập nhật token và liên kết với tài khoản”**, thuộc chương **“Thông báo”**, module **MOBILE_APPLICATION_DEVELOPMENT**, tập trung vào cách thiết kế Android/iOS bằng SDK gốc, lifecycle ứng dụng, quyền thông báo, bảo mật account, dữ liệu offline và tác vụ nền. Trọng tâm không phải “lấy token một lần rồi lưu vĩnh viễn” mà là **đăng ký, cập nhật, gắn quyền, hủy liên kết, dọn dữ liệu cũ và chống các callback sai thứ tự**.

> **Mốc phiên bản kỹ thuật:** theo tài liệu Firebase hiện hành vào **tháng 12/2026**, FCM đang chuyển từ **legacy registration token** sang cơ chế đăng ký dựa trên **Firebase Installation ID (FID)**. Các API lấy token đời cũ đã được đánh dấu **deprecated**, nhưng Firebase vẫn hỗ trợ cả hai trong giai đoạn chuyển đổi. Khi triển khai, phải kiểm tra phiên bản SDK, cấu hình Firebase project và hướng dẫn migration đang áp dụng; không dùng một code path cũ cho mọi ứng dụng.

A, B, `org-1`, đơn 73/91, `install-01`, `bind-7`, `fid-old`, `fid-new`, `BB-73` và các mốc thời gian bên dưới chỉ là **fixture học tập**, không phải thông tin người dùng hay định danh push thật.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **APNs device token**, **FCM legacy registration token**, **FCM FID**, installation identity, user account và access token.
2. Xây vòng đời đăng ký mới, refresh/rotation, retry, offline recovery, unregister/unlink và stale cleanup.
3. Gắn định danh push với **account/tenant được server xác thực**, không để client tự khai một `userId` bất kỳ.
4. Xử lý Android FCM `onRegistered` và mô hình FID mới, đồng thời nhận diện `onNewToken` của API legacy.
5. Xử lý iOS `registerForRemoteNotifications`/APNs callbacks, chuyển APNs token vào FCM khi cần, nhận `didReceiveRegistration` cho FID.
6. Phân biệt **quyền hiển thị thông báo** với **khả năng đăng ký push/định danh gửi**.
7. Thiết kế REST/DB có idempotency, version/epoch guard và thao tác unlink an toàn khi A chuyển sang B.
8. Xử lý FCM `UNREGISTERED`, `INVALID_ARGUMENT` có điều kiện, APNs `410 Unregistered` và nhiều loại lỗi transient.
9. Giảm rủi ro thông báo nhạy cảm xuất hiện trên màn hình khóa hoặc đến sai account.
10. Kiểm thử các race callback cũ, logout offline, reinstall, nhiều thiết bị, token/FID rotation và acknowledgement từ backend.

## 2. Không phải mọi “device token” đều là cùng một thứ

| Định danh hoặc credential | Do ai cấp? | Nhận dạng điều gì? | Có dùng làm authentication không? |
| --- | --- | --- | --- |
| **APNs device token** | Apple APNs | **Ứng dụng trên một thiết bị**, cho môi trường/topic tương ứng | **Không** |
| **FCM registration token (legacy)** | Firebase Cloud Messaging | Mục tiêu push của một app instance theo mô hình legacy | **Không** |
| **Firebase Installation ID (FID) dùng để nhắm đích FCM** | Firebase Installations/FCM registration | Bản cài đặt ứng dụng đã đăng ký FCM, mô hình mới | **Không** |
| **App-defined installationId** | Ứng dụng tự tạo nếu có | Khoá nội bộ mô tả bản cài đặt/record | **Không**; khác FID |
| **Account ID / tenant ID** | Backend định danh người dùng/tổ chức | Ai có quyền xem nghiệp vụ | Không thay bằng token |
| **Session/access token** | Hệ thống đăng nhập (OIDC/backend) | Quyền gọi API trong một phiên | **Có, khi xác thực hợp lệ** |
| **APNs provider authentication token (JWT)** | Backend ký bằng APNs signing key | Chứng thực nhà cung cấp **gửi** tới APNs | **Có, ở phía server**; khác device token |
| **FCM OAuth2/service account credentials** | Backend/server | Quyền gọi FCM API | **Có, ở server**, không đưa vào client |

**APNs device token, FCM registration token và FID là địa chỉ/định danh định tuyến**, không phải bằng chứng thiết bị thuộc A, không phải mật khẩu, không phải permission xem đơn 73. Một người dùng có **nhiều thiết bị**, một thiết bị có thể có **nhiều account đăng nhập theo thời gian**, và một app có thể thay đổi định danh push trong quá trình sử dụng.

### 2.1. Điều kiện đặt tên trong backend

Không nên đặt trường duy nhất `deviceToken` rồi đưa vào đó APNs token, FCM legacy token hoặc FID mà không phân biệt. Nên có:

~~~text
pushProvider: APNS | FCM
targetKind: APNS_DEVICE_TOKEN |
            FCM_LEGACY_TOKEN |
            FCM_INSTALLATION_ID
targetValue: opaque string (hoặc encrypted binary)
appId / bundleId / packageName
environment: production | sandbox | ...
firebaseProjectId: chỉ với FCM khi phù hợp
lastRegisteredAt / lastSeenAt
ownerAccountId: nullable, từ authenticated session
bindingGeneration / activeState
~~~

Backend phải biết `targetKind` để gửi FID bằng trường `fid` và legacy token bằng `token` trong FCM HTTP v1/Admin SDK tương thích. **Không đoán bằng độ dài/tiền tố chuỗi**: các định danh là opaque và định dạng có thể đổi.

## 3. Thiết bị, bản cài đặt, account và push registration là bốn khái niệm khác nhau

~~~mermaid
flowchart TD
    PH["Thiết bị vật lý (có thể dùng chung)"]
    INST["App installation / Firebase FID"]
    APNS["APNs token nếu là iOS"]
    FCM["FCM target: FID hoặc legacy token"]
    BIND["Server binding: installation → account"]
    A["Account A / tenant org-1 / đơn 73"]
    B["Account B / chỉ đơn 91"]
    PH --> INST
    INST --> APNS
    INST --> FCM
    INST --> BIND
    BIND -. "Chỉ một active owner theo shared-device policy" .-> A
    BIND -. "Sau account switch, chuyển quyền hợp lệ" .-> B
~~~

Một mô hình mặc định thận trọng cho **thiết bị dùng chung**:

- Mỗi bản cài đặt hiện có **một account nhận thông báo riêng tư đang active**, trừ khi sản phẩm có chức năng multi-account được đồng ý và thiết kế rõ.
- Backend ghi quan hệ **installation/target → account/tenant hiện hành**, với generation/version.
- Khi A logout và B login: phải **hủy binding A** và tạo **binding B** thông qua API có xác thực, không để hai active bindings cùng nhận thông báo đơn hàng cá nhân trên cùng app installation.
- Nếu người dùng chủ động đăng nhập A trên **hai thiết bị khác nhau**, backend có thể có **hai registrations active** cho A.
- Nếu A đăng nhập lại sau khi định danh push rotate, backend phải chấp nhận registration mới; không giả token cũ vẫn hoạt động.
- Nếu app xoá/reinstall, hệ thống có thể nhận FID/APNs token mới; record cũ được xử lý theo staleness/provider errors, không thể chắc chắn backend lập tức được thông báo uninstall.

### 3.1. “Đúng điện thoại” không đồng nghĩa “đúng tài khoản”

APNs/FCM chỉ biết phải thử đưa payload tới một mục tiêu push; nó **không gọi backend Delivery kiểm tra lại quyền xem đơn 73 trước khi hệ thống hiển thị notification text**. Nếu backend gửi một **visible notification payload chứa PII** sau khi B active, client có thể không còn cơ hội chặn trước lúc OS đưa nó ra màn hình khóa. **Chặn ở server bằng active binding**, cùng payload ít nhạy cảm, là rào chắn cốt lõi.

## 4. Quyền hiển thị thông báo khác việc đăng ký mục tiêu push

| Câu hỏi | Android | iOS/iPadOS |
| --- | --- | --- |
| User có cho phép alert/badge/sound không? | Android 13+ `POST_NOTIFICATIONS` (với ngoại lệ/system UI riêng), channel/settings | `UNUserNotificationCenter.requestAuthorization` và `UNNotificationSettings` |
| App có thể đăng ký định danh push không? | FCM/Firebase registration theo SDK, auto-init hoặc manual | `UIApplication.registerForRemoteNotifications` nhận APNs device token nếu đủ entitlements/network |
| User denied notification thì có thể kết luận token không tồn tại? | **Không** | **Không** |
| Có target push nghĩa notification chắc hiển thị? | **Không**: permission, channel, Doze, data-only, OS | **Không**: permission, Focus, Summary, APNs/OS delivery |
| Có target push nghĩa user đã đăng nhập? | **Không** | **Không** |
| Push đã được provider chấp nhận nghĩa đã mở app? | **Không** | **Không** |

**Permission cho alert** và **đăng ký push** là hai flow khác nhau. Android `POST_NOTIFICATIONS` bị denied **không tự làm FCM registration/FID biến mất**. Trên iOS, API hỏi quyền alert/badge/sound không phải API cấp APNs device token; có trường hợp app đăng ký APNs để xử lý thông báo mà không được quyền hiện alert thông thường, tùy entitlement, payload và chính sách OS. Tuy vậy, user từ chối hiển thị thông báo phải được tôn trọng: không cố biến data-only/silent push thành cơ chế lách lựa chọn riêng tư.

### 4.1. Nên xin notification permission khi nào?

- Giải thích giá trị đúng use case (chứng từ được xác nhận, thay đổi ca làm).
- Chọn thời điểm người dùng hiểu và chủ động bật, tránh prompt ngay splash screen nếu không cần.
- Cho phép từ chối và vẫn dùng inbox/poll-on-open khi tính năng cho phép.
- Không buộc cấp thông báo chỉ để đăng nhập, trừ khi có nghĩa vụ nghiệp vụ đặc biệt được giải thích minh bạch.
- Khi user bật/tắt quyền, cập nhật **delivery preference/display capability** trên backend nếu cần, nhưng không coi điều đó là thay đổi ownership account.
- Không bỏ qua notification channel settings/Focus của OS.

## 5. Vòng đời định danh: tạo, refresh, thay đổi, vô hiệu và bị bỏ quên

Có nhiều nguyên nhân khiến mục tiêu push phải được đăng ký lại:

| Tình huống | APNs | FCM legacy token/FID | Ứng dụng cần làm |
| --- | --- | --- | --- |
| App vừa cài/chạy lần đầu | `registerForRemoteNotifications` cấp token nếu đăng ký thành công | FCM đăng ký app instance và báo ID/token | Gửi lên server khi đủ auth/policy |
| App khởi chạy lại | Đăng ký lại, nhận giá trị hiện hành | SDK auto sync/callback hoặc manual register | Idempotent upsert/refresh timestamp |
| Reinstall/clear data/restore | Có thể nhận token mới | FID/token có thể đổi | Không tin record cũ; upsert target mới |
| Firebase registration đổi do backend invalidation | Không nhất thiết APNs đổi | FCM target có thể đổi | Thay target, vô hiệu legacy mapping |
| User A logout | APNs token thường **không liên quan** | FID thường **không liên quan** | Unlink A ở backend, không nhất thiết rotate target |
| User B login | APNs token có thể không đổi | FID có thể không đổi | Bind target sang B với auth mới |
| User tắt thông báo | APNs registration/target có thể vẫn tồn tại | FCM registration có thể vẫn tồn tại | Tôn trọng preference/display state |
| Provider báo invalid | 410/BadDeviceToken tùy nguyên nhân | UNREGISTERED/INVALID_ARGUMENT có điều kiện | Đánh dấu target invalid, chờ app re-register |
| App nằm im lâu | APNs không có TTL 270 ngày chung | FCM Android registrations có expiration riêng | Dọn stale theo policy không áp mù |
| User xóa app | Client không đảm bảo có callback lên server | Provider errors/staleness theo thời gian | Không hứa uninstall event tức thì |

**Quy tắc an toàn:** app phải xử lý **callback lặp lại**, ID không đổi nhưng cần cập nhật freshness, ID mới đến trước khi user login, ID cũ báo về muộn và server gửi thông báo khi account switch. Không dùng “đã đăng ký một lần” như Boolean vĩnh viễn trong `SharedPreferences`/`UserDefaults`.

### 5.1. Mốc 2026 của FCM

Firebase thông báo chuyển các ứng dụng từ registration token sang **Firebase Installation IDs để nhắm đích gửi**; API cũ bị deprecated và cần migration trước khi bị gỡ. Theo hướng dẫn Firebase:

- Android: `onRegistered(installationId)` thay `onNewToken(token)`, `register()` thay `getToken()` để đăng ký.
- Apple với FCM: `messaging(_:didReceiveRegistration:)` thay `didReceiveRegistrationToken`, `register` thay `token`.
- Backend: `fid`/`fids` thay `token`/`tokens` cho FID; **legacy token vẫn dùng `token`** trong quá trình chuyển.
- Bật mode FID qua flag cấu hình SDK phù hợp; không giả mọi app cũ đã bật.
- Một FID đăng ký dưới **một primary Firebase project** cho app instance; mô hình nhiều sender cần IAM/project routing đúng, không tạo một token riêng cho mỗi sender như legacy.

**Đây là thay đổi API quan trọng nhất của bài:** tên chung “device token” trên UI/DB nội bộ vẫn có thể dùng, nhưng implementation phải phân biệt `APNS_DEVICE_TOKEN`, `FCM_LEGACY_TOKEN` và `FCM_INSTALLATION_ID`.

## 6. Kiến trúc end-to-end: push là tín hiệu, server là nguồn sự thật

~~~mermaid
sequenceDiagram
    participant OS as APNs / Firebase SDK
    participant APP as Mobile app installation
    participant AUTH as Auth/session manager
    participant API as Backend registration API
    participant DB as Push registration DB
    participant PUSH as FCM/APNs provider

    OS-->>APP: APNs token / FID / legacy token changed
    APP->>APP: Validate opaque target and generation
    APP->>AUTH: Current authenticated account?
    alt No session
        APP->>APP: Pending registration; no account binding
    else Session A valid
        APP->>API: Authenticated bind target for A, epoch=7
        API->>DB: Transaction upsert + revoke old bindings
        API-->>APP: bindingId=bind-7, generation=7
    end
    Note over APP,API: A logs out; B logs in
    APP->>API: Revoke A binding via authenticated logout
    API->>DB: Deactivate A / current generation
    APP->>API: Bind same target to B via B auth
    API->>DB: Atomic transition or reject stale request
    API-->>APP: New binding active for B
    PUSH-->>APP: Possible previously queued push
    APP->>API: Fetch authorized data after open
    API-->>APP: Data for current principal only
~~~

**Định danh target không phải danh tính user:** client **không** được POST `accountId=A` như một sự thật, còn backend dựa vào chuỗi đó để tạo quyền. Backend lấy A từ **access token/session đã xác thực**, tenant/role được server kiểm tra. Khi không đăng nhập, có thể đăng ký installation chưa liên kết account, nhưng **không gửi nội dung cá nhân** tới registration chưa có binding hợp lệ.

### 6.1. Các thành phần chịu trách nhiệm

- **PlatformPushAdapter:** nhận APNs token/FCM FID hoặc legacy token, report refresh, không nắm quyền nghiệp vụ.
- **RegistrationCoordinator:** kết hợp target mới, authenticated session, app instance epoch và network; đảm bảo retry/dedup có kiểm soát.
- **Backend Registration API:** xác thực principal, bind/unbind atomic, cấp binding generation, lưu freshness.
- **Push Send Service:** chọn active target theo **account/tenant/notification preference**, không lấy token từ bảng cache thiếu scope.
- **Inbox/Repository:** lưu event nghiệp vụ bền vững để app tải lại khi mở; push không phải delivery guarantee.
- **Notification UI:** hiển thị payload tối thiểu, xử lý tap/deep link bằng auth recheck, không tự tin nội dung của OS đã được cập nhật quyền.

## 7. Android FCM đời mới: đăng ký bằng Firebase Installation ID

Với SDK FCM hỗ trợ mô hình FID và app đã bật, Android mở rộng `FirebaseMessagingService` và override **`onRegistered(installationId: String)`**. Callback có thể đến khi app khởi chạy, khi FID đổi hoặc sau manual `register()`, không nhất thiết trùng thời điểm user login.

### 7.1. AndroidManifest.xml — FID registration

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application>
        <meta-data
            android:name="firebase_messaging_installation_id_enabled"
            android:value="true" />

        <service
            android:name=".DeliveryMessagingService"
            android:exported="false">
            <intent-filter>
                <action
                    android:name="com.google.firebase.MESSAGING_EVENT" />
            </intent-filter>
        </service>
    </application>
</manifest>
~~~

Đây là **phần trích manifest**, không phải cấu hình Firebase đầy đủ; project còn phải có `google-services.json`, plugin, Firebase BOM/dependencies và Firebase project phù hợp. Không ghi `fid` ra logcat/Crashlytics.

### 7.2. Kotlin: nhận FID, chuyển về coordinator theo app

~~~kotlin
import com.google.firebase.messaging.FirebaseMessagingService

class DeliveryMessagingService : FirebaseMessagingService() {
    override fun onRegistered(installationId: String) {
        // Đây là Firebase Installation ID đã đăng ký FCM,
        // KHÔNG phải account ID, access token hay APNs token.
        RegistrationSyncCoordinator.onFidAvailable(
            applicationContext,
            installationId
        )
    }
}

// PSEUDOCODE boundary: RegistrationSyncCoordinator
// là thành phần do ứng dụng phải cài đặt; có nhiệm vụ
// stage target hiện hành, dedup, wake sync và kiểm tra
// session/account khi tạo authenticated binding.
~~~

**Không gọi HTTP đồng bộ chờ thành công vô hạn trong callback**. Coordinator cần xử lý network offline và account chưa login, nhưng **không tự gắn FID vào tài khoản cuối cùng được lưu trong Preferences** nếu session đã logout. Nếu FID thay đổi, cập nhật target/binding và revoke mapping cũ theo server-side transaction.

### 7.3. Đăng ký thủ công khi tắt auto-init

~~~kotlin
import com.google.firebase.messaging.FirebaseMessaging

fun triggerFcmRegistration(
    onFailure: (Throwable?) -> Unit
) {
    FirebaseMessaging.getInstance().register()
        .addOnCompleteListener { task ->
            if (!task.isSuccessful) {
                onFailure(task.exception)
            }
            // FID KHÔNG nằm trong task.result.
            // Nhận qua DeliveryMessagingService.onRegistered().
        }
}
~~~

Nếu auto-init bị tắt vì chính sách opt-in, chỉ gọi `register()` sau điều kiện opt-in thích hợp. Cần xử lý exponential backoff, **không** liên tục register trên mỗi recomposition/Activity resume. Với SDK mới, thành công của `register()` nghĩa registration request thành công; **FID được giao qua callback**. Không đoán `FirebaseInstallations.getId()` có nghĩa app đã đăng ký FCM nếu chưa hoàn tất FCM registration.

## 8. Android FCM legacy: nhận diện code cũ để migrate an toàn

Dự án đã tích hợp FCM nhiều năm có thể dùng:

~~~kotlin
import com.google.firebase.messaging.FirebaseMessagingService

class LegacyDeliveryMessagingService : FirebaseMessagingService() {
    @Suppress("DEPRECATION")
    override fun onNewToken(token: String) {
        // Legacy FCM registration token, khác FID.
        // Chỉ dùng trong build chưa migrate.
        LegacyRegistrationCoordinator.onTokenAvailable(
            applicationContext,
            token
        )
    }
}
~~~

`LegacyRegistrationCoordinator` là adapter giả định của app. `onNewToken` và `FirebaseMessaging.getInstance().token`/`getToken()` được tài liệu FCM hiện hành đánh dấu **deprecated** trong migration FID. **Không cài đồng thời hai service cho cùng callback chỉ để “chắc chắn nhận cả hai”**; tổ chức migration ở source/build strategy, cấu hình FCM mode và routing server nhất quán.

### 8.1. Kịch bản migration cùng backend

Giả sử server trước đây có:

~~~text
targetKind = FCM_LEGACY_TOKEN
targetValue = <legacy-registration-token>
owner = A
project = delivery-primary
active = true
~~~

Sau khi client lên phiên bản dùng FID, `onRegistered` báo FID và backend nhận authenticated bind:

~~~text
targetKind = FCM_INSTALLATION_ID
targetValue = <fid>
owner = A
project = delivery-primary
active = true
old legacy target -> superseded / inactive
~~~

Backend phải chuyển request gửi sang `message.fid` trong FCM HTTP v1 hoặc `fid` của Firebase Admin SDK hỗ trợ. Trong giai đoạn migration, client cũ vẫn dùng `message.token`. **Một app instance đăng ký FID mới có thể làm các legacy targets cũ trả `UNREGISTERED`**; không đánh giá lỗi đó như Android chặn permission notification.

### 8.2. Không dựa vào format đoán FID

Đừng viết `if (target.length < 100) targetKind=FID`. Luôn gửi **trường `targetKind` explicit**, app version/migration version, Firebase project, platform và target. Backend phải validate target kind theo **source SDK/config** và chỉ chấp nhận một loại định danh target tương ứng với send API.

## 9. Android notification permission và việc nhận push

Trên Android 13 (API 33)+, quyền `POST_NOTIFICATIONS` thường là runtime permission cho notification không thuộc ngoại lệ. Nhưng **FCM registration/FID là việc khác** với user cho phép hệ điều hành hiện alert.

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat

fun mayShowStandardNotifications(context: Context): Boolean {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
        // API < 33 không có runtime POST_NOTIFICATIONS,
        // nhưng user/channel có thể tắt hiển thị ở Settings.
        return true
    }
    return ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.POST_NOTIFICATIONS
    ) == PackageManager.PERMISSION_GRANTED
}
~~~

Hàm chỉ kiểm tra **runtime permission**, chưa xét `NotificationManagerCompat.areNotificationsEnabled()`, channel importance, Do Not Disturb, block theo conversation hoặc policy OS. **Không dùng giá trị hàm để suy ra FCM onRegistered có/không được gọi**. Với thông báo nhạy cảm của đơn giao, nếu user tắt notification, backend không được tìm “đường tắt” hiển thị PII bằng data-only push.

### 9.1. `onMessageReceived` và callback token không đồng nhất

- `onRegistered` / `onNewToken`: **vòng đời mục tiêu gửi**, cần sync backend.
- `onMessageReceived`: nhận **một message** trong các trường hợp SDK/app state cho phép, phải kiểm tra payload và auth.
- Android với notification payload khi app background có thể để OS/SDK hiển thị notification mà **không đi qua code xử lý tùy ý trước lúc hiển thị**.
- Data-only message có delivery/scheduling/priority limits; **không** là đường bảo đảm bypass permission.
- App mở từ notification phải query backend dưới **current authenticated account**, không mở thẳng đơn 73 khi B active.

## 10. iOS APNs: đăng ký device token qua UIApplicationDelegate

Đối với push trực tiếp qua APNs, app có **Push Notifications capability** và entitlement `aps-environment` đúng build/environment. Apple hướng dẫn gọi `registerForRemoteNotifications()` khi khởi chạy hoặc tại thời điểm phù hợp, xử lý callback trả `Data` và **không cache APNs device token vào lưu trữ cục bộ lâu dài** vì nó có thể thay đổi.

### 10.1. Swift: đường đăng ký APNs

~~~swift
import UIKit
import UserNotifications

final class PushAppDelegate: NSObject, UIApplicationDelegate {
    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions:
            [UIApplication.LaunchOptionsKey: Any]? = nil
    ) -> Bool {
        application.registerForRemoteNotifications()
        return true
    }

    func application(
        _ application: UIApplication,
        didRegisterForRemoteNotificationsWithDeviceToken
            deviceToken: Data
    ) {
        // Data opaque. Không dùng String(describing: deviceToken)
        // để tạo "token" giả rồi gửi lên backend.
        // Với direct APNs: encode định dạng backend quy định,
        // truyền qua HTTPS sau khi có authenticated session.
        ApnsRegistrationSink.received(deviceToken)
    }

    func application(
        _ application: UIApplication,
        didFailToRegisterForRemoteNotificationsWithError
            error: Error
    ) {
        // Registration có thể fail do entitlement/network/APNs.
        // Chỉ log loại lỗi đã sanitize, không log token.
        ApnsRegistrationSink.failed(error)
    }
}

// ApnsRegistrationSink là adapter do app cài đặt;
// đoạn này chưa chứa API/backend implementation.
~~~

SwiftUI dùng `@UIApplicationDelegateAdaptor(PushAppDelegate.self)` để kết nối AppDelegate khi cần; tránh đăng ký delegate hai lần. Khi dùng FCM trên Apple, ngoài APNs registration còn phải kết nối **APNs token ↔ FCM target** theo Firebase mode và method swizzling.

### 10.2. Không tự suy token là chuỗi

APNs trả `Data` có độ dài/format **opaque**, không hard-code số byte. Nếu backend direct APNs yêu cầu chuỗi hex:

~~~swift
import Foundation

func apnsTokenHex(_ token: Data) -> String {
    token.map { String(format: "%02x", $0) }.joined()
}
~~~

Đây là encoding của bytes cho HTTP/DB, **không** nên lưu vào `UserDefaults`/log. Dùng nguyên `Data` tới boundary HTTPS hoặc mã hóa theo contract được duyệt; APNs token không phải token đăng nhập. Apple khuyên **lấy token hiện hành qua APNs registration khi app launch**, không tin token lấy từ lần cài đặt trước.

### 10.3. APNs environment và topic

- APNs sandbox và production có endpoint/entitlement khác; **không trộn target** của dev build với prod sender.
- `apns-topic` phải tương ứng bundle identifier/topic hợp lệ; extension có topic/permission khác theo loại push.
- APNs token của app A trên cùng điện thoại không dùng để gửi cho app B khác bundle ID.
- Push provider JWT ký bằng key của Apple Developer **chỉ ở backend**, không embed vào ứng dụng.
- Entitlement/config sai có thể làm registration fail; không “sửa” bằng cách gửi APNs token cũ đã cache.

## 11. iOS dùng FCM hiện hành: FID và ánh xạ APNs token

Nếu Delivery chọn **FCM làm gateway** tới Android và iOS, trên iOS vẫn phải có APNs capabilities/registration. App cấu hình Firebase Messaging và nhận **FID** qua `MessagingDelegate.messaging(_:didReceiveRegistration:)` trong mode FID.

### 11.1. Info.plist và AppDelegate dạng tích hợp minh họa

Trong `Info.plist` (không phải `GoogleService-Info.plist`), bật:

~~~xml
<key>FirebaseMessagingInstallationIdEnabled</key>
<true/>
~~~

Swift:

~~~swift
import UIKit
import FirebaseCore
import FirebaseMessaging

final class DeliveryFirebaseDelegate:
    NSObject, UIApplicationDelegate, MessagingDelegate {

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

    func application(
        _ application: UIApplication,
        didRegisterForRemoteNotificationsWithDeviceToken
            deviceToken: Data
    ) {
        // Cần nếu swizzling bị tắt hoặc integration SwiftUI
        // cần ánh xạ thủ công; kiểm tra cấu hình Firebase.
        Messaging.messaging().apnsToken = deviceToken
    }

    func application(
        _ application: UIApplication,
        didFailToRegisterForRemoteNotificationsWithError
            error: Error
    ) {
        // Reporter lỗi cấu hình/APNs, retry có giới hạn.
    }

    func messaging(
        _ messaging: Messaging,
        didReceiveRegistration installationId: String?
    ) {
        guard let installationId,
              !installationId.isEmpty else { return }

        // FID đăng ký với FCM, KHÔNG phải APNs token.
        FcmRegistrationSink.onFid(installationId)
    }
}

// FcmRegistrationSink do ứng dụng cài đặt;
// mọi HTTP bind dùng authenticated session, epoch guard.
~~~

Nếu SwiftUI, dùng `@UIApplicationDelegateAdaptor(DeliveryFirebaseDelegate.self)` để giữ instance đúng lifecycle; chỉ gọi `FirebaseApp.configure()` **một lần** theo cấu hình dự án. Không vừa bật swizzling tự động vừa gắn nhiều delegate riêng gây double registration/analytics; chọn rõ strategy theo Firebase documentation.

### 11.2. Khi tắt auto-init

~~~swift
import FirebaseMessaging

func requestFcmRegistration() {
    Messaging.messaging().register { error in
        if let error {
            // Retry có backoff khi có mạng, theo app policy.
            return
        }
        // FID được trả qua didReceiveRegistration,
        // không suy từ callback success này.
    }
}
~~~

Nếu auto-init bị tắt vì opt-in/privacy, chỉ bật/manual register khi đáp ứng chính sách. `register` không phải lệnh cấp notification permission và không tự bind đến account đang active tại thời điểm callback quay lại.

### 11.3. Swizzling và bridge APNs

Firebase có cơ chế method swizzling để liên kết APNs token với FCM ID. Với build tắt `FirebaseAppDelegateProxyEnabled` hoặc integration cần manual bridge, cần gán `Messaging.messaging().apnsToken = deviceToken` theo hướng dẫn. **Thiếu mapping APNs ↔ FCM** có thể gây đăng ký FID/FCM thành công nhưng push tới Apple không đến; không nhầm lỗi này với backend 403.

## 12. iOS FCM legacy và đường migration

Dự án dùng FCM SDK/cấu hình đời cũ có thể gặp:

~~~swift
import FirebaseMessaging

extension DeliveryFirebaseDelegate {
    func messaging(
        _ messaging: Messaging,
        didReceiveRegistrationToken fcmToken: String?
    ) {
        guard let fcmToken else { return }
        // Legacy FCM registration token; không là FID.
        LegacyFcmSink.onToken(fcmToken)
    }
}

// LegacyFcmSink là adapter app cần cung cấp.
// Trong mode FID mới dùng didReceiveRegistration: thay vì
// didReceiveRegistrationToken: và API register thay token().
~~~

Đây là ví dụ nhận diện API **deprecated** trong dự án cũ, **không** khuyên triển khai mới. Cần migration cả client và backend. Không dựa vào “đã có Messaging delegate nên mọi build sẽ nhận cả callback cũ và mới”. Với client FID mới, backend chuyển sang `fid`/`fids`; client cũ tiếp tục `token`/`tokens` cho đến khi ngừng hỗ trợ. Sử dụng explicit `targetKind` để tránh phân loại sai.

### 12.1. Direct APNs và FCM gateway không phải hai token thay thế tùy ý

| Kiến trúc | Client gửi gì cho backend? | Server gửi qua đâu? |
| --- | --- | --- |
| iOS direct APNs | APNs token + app topic + environment | HTTP/2 tới APNs đúng environment |
| iOS qua FCM mới | FID do FCM đăng ký; SDK còn ánh xạ APNs token | FCM API với `fid` |
| iOS qua FCM legacy | FCM registration token, mapping APNs hợp lệ | FCM API với `token` |
| Android qua FCM mới | FID đăng ký FCM | FCM API `fid` |
| Android qua FCM legacy | FCM registration token | FCM API `token` |

Backend có thể dùng direct APNs cho iOS và FCM cho Android; khi đó không được gửi **APNs token vào trường FCM `fid`** hoặc gửi **FID vào APNs device-token path**. Nếu có cả FCM gateway và direct APNs, phải có dedup policy tránh thông báo cùng sự kiện được gửi **hai lần**.

## 13. API backend: authenticated bind, heartbeat và unlink riêng biệt

Một API đơn giản và rõ ràng là:

~~~text
POST /v1/push/registrations:bind
Authorization: Bearer <access-token>
Body:
  installationKey: "install-01"
  provider: "FCM"
  targetKind: "FCM_INSTALLATION_ID"
  targetValue: "<opaque FID>"
  firebaseProjectId: "delivery-primary"
  appId: "com.example.delivery"
  sessionEpoch: 7
  clientRequestId: "bind-7"

Response:
  bindingId: "binding-7"
  serverGeneration: 42
  accountKey: derived from authorization, never client claim
  state: ACTIVE

POST /v1/push/registrations:unbind
Authorization: Bearer <access-token>
Body:
  bindingId: "binding-7"
  expectedServerGeneration: 42
  installationKey: "install-01"

POST /v1/push/registrations:touch
Authorization: Bearer <access-token>
Body:
  bindingId: "binding-7"
  expectedServerGeneration: 42
  targetKind: "FCM_INSTALLATION_ID"
  targetValue: "<current opaque target>"
~~~

**Đây là API thiết kế minh họa, không phải Firebase/Apple API có sẵn**. `installationKey` do ứng dụng tạo/duy trì và có thể bị reset; nếu dùng FID làm stable installation key thì vẫn phải nêu target type/project/rotation. Server không được tin `sessionEpoch` do client khai để quyết định quyền sở hữu; nó là **tín hiệu chống callback cũ**, còn phiên, account, role và tenant được server xác thực qua Bearer/session hiện hành.

### 13.1. Bất biến server phải thực thi

1. **Auth bắt buộc** cho bind account; anonymous registration nếu có không được nhận thông báo riêng tư.
2. Backend lấy `accountKey`/`tenantKey` từ authenticated principal, không tin body `userId`/`accountId`.
3. Verify appId/platform/environment/project/targetKind theo allowlist.
4. Upsert idempotent theo (installation, provider, target kind, app, environment) và binding policy, tránh record trùng khi callback repeated.
5. Atomic revoke/move previous binding khi shared device chuyển A→B.
6. `unbind` phải **có điều kiện theo bindingId + serverGeneration + authenticated owner**; logout callback cũ không được xóa binding B mới.
7. Sau bind success mới đưa registration vào active send index; nếu DB transaction fail, báo retry và không gửi payload cá nhân.
8. Khi target rotate, vô hiệu target trước trong cùng registry/transaction theo contract.
9. Backend không cho user tự bind một target của account khác nếu không kiểm tra quyền chuyển ownership; có rate limits/audit.
10. Lưu `registeredAt`, `lastSeenAt`, `invalidatedAt`, `clientVersion` để dọn stale và điều tra deliverability.

### 13.2. Idempotency không thay đối chiếu thời điểm

Cùng `clientRequestId=bind-7` gửi lại vì mất mạng nên có cùng kết quả, nhưng một request cũ `bind-6` đến muộn sau request B mới vẫn có thể gây hại nếu backend chỉ “last write wins theo arrival”. Cần **server-authoritative generation**, **session owner** và điều kiện swap. Không cho client tùy ý gửi `sessionEpoch=999999` để chiếm binding.

## 14. Lược đồ dữ liệu: tách target, bản cài đặt và quan hệ tài khoản

Một mẫu schema quan hệ:

~~~sql
-- SQL minh họa; các trường ID và kiểu DB tùy dự án.
CREATE TABLE push_installations (
    installation_key TEXT PRIMARY KEY,
    app_id TEXT NOT NULL,
    platform TEXT NOT NULL,
    last_seen_at TIMESTAMP NOT NULL
);

CREATE TABLE push_targets (
    target_id TEXT PRIMARY KEY,
    installation_key TEXT NOT NULL,
    provider TEXT NOT NULL,
    target_kind TEXT NOT NULL,
    environment TEXT NOT NULL,
    firebase_project_id TEXT,
    target_value_encrypted BLOB NOT NULL,
    target_digest TEXT NOT NULL,
    status TEXT NOT NULL,
    last_registered_at TIMESTAMP NOT NULL,
    last_send_at TIMESTAMP,
    invalidated_at TIMESTAMP,
    FOREIGN KEY (installation_key)
        REFERENCES push_installations(installation_key)
);

CREATE TABLE push_account_bindings (
    binding_id TEXT PRIMARY KEY,
    installation_key TEXT NOT NULL,
    account_key TEXT NOT NULL,
    tenant_key TEXT NOT NULL,
    server_generation BIGINT NOT NULL,
    status TEXT NOT NULL,
    bound_at TIMESTAMP NOT NULL,
    unbound_at TIMESTAMP,
    FOREIGN KEY (installation_key)
        REFERENCES push_installations(installation_key)
);
~~~

Đây là **mẫu cấu trúc**, chưa có indexes/unique partial index/constraints tenant isolation của một DB cụ thể. Production cần:
- Uniqueness cho `(provider, targetKind, appId/environment/project, targetDigest)` theo policy; digest từ **HMAC keyed** có thể dùng để lookup/dedup không lộ raw target qua log/index, với encrypted value cho send.
- Unique active binding theo installation nếu policy **một account tại một thời điểm**; cần partial unique index/transaction theo DB.
- CAS/optimistic locking `serverGeneration` khi bind/unbind; transaction serializable hoặc locking phù hợp để ngăn A/B race.
- Retention cho target inactive, account deletion và logout; không giữ raw token không cần.
- Encryption at rest và controlled access; Firebase/APNs server credentials được lưu **tách biệt**, không nằm trong bảng target.
- Partition theo environment/project để staging builds không gửi prod messages.

### 14.1. Tại sao không đặt target là primary key của users?

Nếu bảng `users(accountId, deviceToken)` chỉ có một cột token, A đăng nhập trên iPhone và Android sẽ ghi đè nhau; token rotate làm mất lịch sử và A→B có thể để lại quan hệ cũ. Cần **nhiều registrations cho một user** và **liên kết có vòng đời** cho một installation.

## 15. Thời điểm gửi push: backend phải lọc active binding khi quyết định gửi

Dù backend đã lưu liên kết chính xác, một job gửi push được enqueue trước lúc logout có thể giữ sẵn danh sách target **cũ**. Nếu worker gửi sau khi B đã active, đó là lỗi TOCTOU (*time of check to time of use*).

~~~text
Outbox nghiệp vụ:
  event: Order73Updated
  recipient: account A
  createdAt: t0

Push dispatch:
  t1: query active bindings for recipient A/tenant org-1
  t2: filter notification prefs + target valid/fresh
  t3: build minimal payload for account A
  t4: send to provider

Nếu t1/t3 xảy ra trước khi A logout và t4 sau khi B login:
  server vẫn có thể gửi payload cũ đã xếp hàng.
  KHÔNG có guaranteed revoke cho provider-queued notifications.
  Vì vậy visible payload không chứa PII nhạy,
  server revoke và client auth guard cùng cần thiết.
~~~

Đối với dữ liệu nhạy, có thể thiết kế một **last-moment binding generation check** trước dispatch và không materialize full private content trong push job tồn tại lâu. Nhưng **vẫn còn race** sau khi provider đã chấp nhận message; không được hứa hệ thống sẽ thu hồi được notification đã gửi tới OS. Thiết kế đúng là **payload tối thiểu**, account-scoped tap và fetch dữ liệu thật qua API có auth.

## 16. Đổi tài khoản A → B: hủy liên kết không phải xóa app installation

Trên điện thoại dùng chung, quá trình chuyển tài khoản có thể xảy ra **trước khi** callback registration hoặc HTTP response của A quay lại. Đây là race nguy hiểm hơn việc Firebase/APNs đổi token đơn thuần.

### 16.1. Timeline callback và unlink đến sai thứ tự

| Thời điểm giả định | Tác động | Trạng thái đúng |
| --- | --- | --- |
| **T0** | A login, `fid-old` bind cho A, generation server **41** | A active, nhận sự kiện đơn 73 |
| **T1** | SDK báo `fid-new`; app bắt đầu request bind A, chưa có ACK | Không suy là đã thành công |
| **T2** | A logout, B login; `sessionEpoch` tăng từ **7** lên **8** | Session không còn là A |
| **T3** | B bind `fid-new` bằng credentials của B; server generation **42** | B active, binding A bị vô hiệu |
| **T4** | Response request A từ T1 quay lại | Client bỏ qua vì epoch=7, B đang epoch=8 |
| **T5** | Request unlink A cũ retry tới backend | Chỉ được unlink **binding A/generation 41**, không xóa B/generation 42 |
| **T6** | Push đơn 73 đã được provider nhận trước T2 đến thiết bị | Không thể thu hồi chắc chắn; payload tối thiểu, B không xem được dữ liệu A |

Không phải mọi đường truyền bảo đảm thứ tự T1/T3/T5. Nếu callback chỉ lấy `latestAccount`, nó có thể gửi định danh mới dưới credential sai. Phải **đóng gói account/epoch lúc tạo request**, và backend phải có transaction bảo vệ generation.

### 16.2. Ba rào chắn riêng

1. **Client session epoch:** response/callback của phiên cũ không thay UI/state của phiên mới.
2. **Server authoritative binding generation:** unlink/bind cũ không được xóa owner mới hay hồi sinh owner cũ.
3. **Minimal payload + authenticated fetch:** nếu push đã nằm trong hàng đợi OS, B vẫn không được xem đơn 73 chỉ bằng việc mở notification.

Một Boolean `isLoggedIn=true` không đủ vì có thể đúng cho cả A và B. Cần xét **account identity, tenant, epoch và quyền server**.

## 17. Compare-and-swap cho bind/unbind

Một server operation cho **installation** có thể được mô tả:

~~~text
BEGIN TRANSACTION (lock installation row)
  authenticate requester -> principal P, tenant T
  validate provider/targetKind/environment/appId/project
  if same idempotency key already committed:
      return previous outcome

  if UNBIND:
      require bindingId matches recorded binding
      require expectedServerGeneration == current generation
      require principal authorized for this binding
      deactivate only matching binding

  if BIND:
      verify session, ownership of app installation
      if shared-device account switch is authorized:
          deactivate old active binding
      insert/update active binding owner=P, tenant=T
      advance serverGeneration
      record target revision; supersede old target
COMMIT
~~~

Đây là **mô hình transaction**, không phải SQL có thể đưa vào production ngay. Với triển khai thật, cần chứng minh request được phép **điều khiển binding của installation đó**; bất kỳ account nào biết `fid` không được phép chiếm một thiết bị của người khác. Có thể dùng installation-scoped secret do server cấp, attestation theo threat model, session authentication và quy tắc chuyển account; **APNs token/FID một mình không phải chứng thực quyền sở hữu**.

### 17.1. Logout online/offline

- **Online:** logout endpoint nên revoke binding A cùng session theo contract server hoặc xử lý cleanup có trách nhiệm ở backend. Chỉ xóa token trên client chưa đủ.
- **Offline:** app không thể đảm bảo backend biết A đã logout tức thời. App phải ẩn cache A/khóa navigation và lưu intent unlink để reconcile nếu policy cho phép, đồng thời chấp nhận push đang được provider xử lý có thể đến. Payload không nhạy là yếu tố bắt buộc.
- Nếu token đăng nhập A đã bị xóa, request unlink cần auth A không còn gửi được. Cần thiết kế **server-side revocation từ session/logout** hoặc API installation-scoped an toàn, **không dùng token B để revoke account A**.
- B đăng nhập offline (nếu app hỗ trợ local mode) không có nghĩa backend đã xác thực/bind B để nhận notification cá nhân.
- Uninstall không kích hoạt callback logout đáng tin; cần provider invalidation và stale cleanup.

### 17.2. Unregister FCM khác unlink account

FCM FID mới có `unregister()` cho app instance. APNs/FCM target thường **không phụ thuộc account A/B**; A logout không nhất thiết phải unregister toàn bộ instance, nhất là B sẽ login ngay hoặc app cần notifications chung. Đúng thao tác thường là **unlink A trong backend**. Nếu sản phẩm cần tắt hoàn toàn FCM registration vì consent/privacy, dùng API unregister theo version SDK, kiểm tra auto-init có thể đăng ký lại. **Đừng rotate token như cách làm logout session**.

## 18. Token/FID refresh và hai callback khác generation

~~~text
Fixture:
  oldTarget = fid-old
  newTarget = fid-new
  account = A
  sessionEpoch = 7
  serverGeneration = 41

T0: SDK onRegistered(fid-new)
T1: app enqueue authenticated registration sync for A
T2: offline; request is pending
T3: A logs out and B logs in (sessionEpoch becomes 8)
T4: old callback from T1 returns

Required:
  old A response does not overwrite B UI
  old A request cannot bind fid-new to B
  server unlink of A generation 41 cannot erase B generation 42
  old fid-old target becomes superseded when valid new one binds
  duplicate same FID is idempotent freshness refresh
  server failure remains pending, never reported as active
~~~

FID mới **không có nghĩa user mới**, và user mới **không đòi FID mới**. Token/FID mang ý nghĩa app instance/provider, không chứng minh account.

### 18.1. Các mốc version và vai trò

| Version/epoch | Phạm vi | Tác dụng |
| --- | --- | --- |
| `sessionEpoch` (client) | Lần login/logout/account switch | Bỏ callback UI/HTTP cũ |
| `targetRevision` (client) | Lần nhận target/FID mới | Không coi response target cũ là hiện hành |
| `serverGeneration` (server) | Bản active binding authoritative | CAS chống unlink/overwrite sai |
| `clientRequestId` | HTTP idempotency key | Retry cùng request không nhân bản |
| `registeredAt/lastSeenAt` | Freshness target | Dọn stale, không chứng minh quyền |
| `notification eventId` | Event nghiệp vụ | Dedup khi tải inbox |

Client không được chọn người thắng bằng cách tự gửi `sessionEpoch=99999`, vì client không đáng tin. Backend phải xem auth session, server generation và installation authorization.

### 18.2. Có nên cache mục tiêu gửi?

- **APNs:** Apple hướng dẫn **không cache device token trong local storage**. Đăng ký để lấy giá trị hiện hành và forward tới server. Có thể giữ tạm `Data` trong memory để hoàn tất callback, nhưng không coi persisted token là authoritative.
- **FCM FID:** Firebase quản lý installation ID. App có thể giữ pending synchronization metadata theo privacy policy, nhưng phải đối chiếu với SDK/callback hiện hành, không tự tạo FID.
- **FCM legacy:** chuyển token hiện hành trong thời gian migration; tránh nhân bản bản raw trong logs/cache.
- **Server:** encrypted target/digest lookup, timestamps, binding owner/version; quản lý retention và access controls.

## 19. Nhiều thiết bị, nhiều tài khoản và thiết bị dùng chung

| Mô hình | Ví dụ | Chính sách |
| --- | --- | --- |
| **Một người nhiều thiết bị** | A dùng Android và iPhone | Nhiều registrations active cho A |
| **Một thiết bị lần lượt nhiều người** | A logout rồi B login | Một active account binding tại một thời điểm (mặc định an toàn) |
| **Nhiều tài khoản đồng thời** | App chuyển nhanh giữa A/B | Phải định nghĩa riêng privacy, scope và delivery policy |
| **Khách chưa đăng nhập** | Nhận tin maintenance không nhạy nếu consent | Anonymous registration không bind A |
| **Thu hồi/mất thiết bị** | A remote logout | Backend revoke binding/session; không chờ app online |

### 19.1. Multi-account không chỉ là thêm một dòng dữ liệu

Notification OS hiển thị trên **một bản cài đặt**, không có lớp bảo mật riêng theo account. Nếu A/B signed in đồng thời, cần trả lời:

- Có gửi cho tất cả account hay chỉ account active?
- Màn hình khóa có thể hiển thị tên khách/địa chỉ không? (thường không).
- Khi tap, có yêu cầu chọn account và xác thực lại không?
- Remote revoke A có gỡ subscriptions và target relation đúng scope không?
- Có sự kiện nào chỉ xem trong app sau khi đăng nhập không?

Với thiết bị dùng chung, lựa chọn thận trọng là **chỉ bind account active** và lưu inbox server để người dùng khác thấy cập nhật khi đăng nhập.

## 20. Topics/fan-out không phải backend authorization

Firebase topics giúp gửi đến nhiều app instances, nhưng **subscribe topic không cấp quyền xem dữ liệu**. Topic `order-73` dễ đoán kèm payload có PII là mô hình rủi ro.

- Gửi notification riêng tư theo **account/tenant authorized active targets**, do backend tính.
- Topics chỉ phù hợp broadcast không nhạy hoặc use case có authorization/consent rõ.
- Khi FID đổi hoặc migration diễn ra, subscriptions có thể cần phục hồi theo docs.
- Khi A logout, unsubscribe topics riêng của A **không thay** backend revoke; offline unsubscribe có thể chưa tới provider.
- Với nhiều sender/project, IAM/project routing FCM mode FID khác legacy: kiểm tra primary Firebase project.
- Một event `Order73Changed` gửi đến ba thiết bị A vẫn là **một business event**, không ba lần giao hàng.

### 20.1. Delivery receipt khác fan-out

Backend lưu `eventId=evt-73-17` trong inbox A. Sender có thể gửi cùng hint tới ba registrations hợp lệ của A, nhưng mỗi client phải **deduplicate eventId** và fetch data theo authenticated session. Không nâng business state `Confirmed` chỉ vì ba push attempts được provider chấp nhận.

## 21. Phát hiện và dọn registration stale/expired

Backend cần `lastRegisteredAt`, `lastSeenAt`, `lastSendAt` và lỗi provider để không gửi mãi đến thiết bị không còn hoạt động.

Theo hướng dẫn Firebase **đang áp dụng năm 2026**:

- Một registration không liên lạc trong **khoảng một tháng** thường được xem là **stale** theo ví dụ vận hành của FCM. Đây là **ngưỡng gợi ý**, không phải quy tắc mọi token chắc chắn hết hạn đúng ngày 30.
- **FCM Android:** registration không hoạt động trong **270 ngày** có thể bị FCM coi expired/garbage collected; provider báo invalid. Không áp mốc 270 ngày cho **APNs/iOS**.
- Với iOS qua FCM, Firebase dựa trên underlying APNs, không có expiration 270 ngày chung.
- FID có thể được rotate/invalidate vì reinstall, clear data, restore, provider reset hoặc thay đổi Firebase installation lifecycle.
- Backend chỉ chọn **ACTIVE + đúng app/project/environment + đủ mới** cho fan-out theo policy.
- Callback registration lặp lại với **cùng identifier** nên cập nhật freshness, **không tạo thêm binding**.
- Prune target của một thiết bị không có nghĩa xóa account A hoặc toàn bộ inbox của A.

### 21.1. Pseudocode dọn target

~~~text
Daily maintenance:
  for each registration:
    if provider confirmed permanent invalid for exact
       target + topic/project + generation:
       mark INVALID; stop sends; audit
    else if lastSeenAt exceeds business staleWindow:
       mark STALE; exclude or reduce sends by policy
    else:
       keep current active state

When SDK reports current FID/APNs token:
  authenticate owner
  validate installation
  refresh timestamp and target
  reactivate only if account/session/generation eligible
  never resurrect A binding after B account switch
~~~

**Không dọn cả nhóm registrations từ một lỗi HTTP transient.** DNS failure, FCM `429` hoặc `503` không chứng minh target invalid. Khi lỗi `UNREGISTERED` đến sau lần đăng ký mới, **chỉ thay đổi record của target/generation bị lỗi**, không làm mất binding mới.

### 21.2. Legacy token → FID

Khi client migrate và đăng ký FID, các legacy targets cũ của app instance đó có thể trả `UNREGISTERED`. Backend nên đánh dấu chúng là **superseded**, chuyển request mới sang `fid`; không gửi đồng thời cho FID và legacy token như hai thiết bị khác nhau trừ khi có chiến lược migration/dedup được kiểm soát.

## 22. Phân loại lỗi FCM/APNs thay vì xóa token tùy tiện

### 22.1. Firebase Cloud Messaging

| Lỗi | Diễn giải | Cách xử lý |
| --- | --- | --- |
| `UNREGISTERED` (HTTP **404**) | Target không còn hợp lệ/đã bị xóa/hết hạn | Invalid **đúng target+generation**, chờ re-registration |
| `INVALID_ARGUMENT` (HTTP **400**) | Payload **hoặc** target sai | **Chỉ xóa target nếu chắc chắn payload hợp lệ** |
| `SENDER_ID_MISMATCH` (**403**) | Sender/project không phù hợp | Sửa cấu hình/IAM, không xóa user account |
| `QUOTA_EXCEEDED` (**429**) | Quá hạn mức | Backoff/rate-limit và giảm fan-out |
| `UNAVAILABLE` (**503**) | Dịch vụ tạm lỗi | Retry theo retry-after/backoff |
| Provider OAuth credential lỗi | Backend service account/IAM sai | Sửa server credentials, không ép client lấy token mới |
| Provider trả message ID | Provider **chấp nhận yêu cầu gửi** | Không kết luận thiết bị nhận/hiện/mở |

`INVALID_ARGUMENT` đặc biệt nguy hiểm: nếu payload JSON có một field sai, hàng nghìn attempts có thể trả lỗi này. Nếu mỗi lỗi 400 lập tức xóa target, backend sẽ vô tình cắt notification cho người dùng hợp lệ. Cần validate payload độc lập trước khi kết luận identifier invalid.

### 22.2. Apple APNs trực tiếp

| APNs status/reason | Ý nghĩa | Xử lý |
| --- | --- | --- |
| `200` | APNs nhận request | Không đảm bảo user thấy/open |
| `400 BadDeviceToken` | Token sai hoặc không đúng environment | Kiểm tra topic/sandbox/prod/encoding rồi invalid đúng target |
| `400 DeviceTokenNotForTopic` | Token không phù hợp topic | Sửa bundle/topic config, không spam retry |
| `403` (auth issues) | Provider credential/topic/provisioning sai | Khắc phục server |
| `410 Unregistered` / `ExpiredToken` | Token inactive/expired theo topic, có timestamp | Stop send target cũ, không xóa target mới |
| `429 TooManyRequests` | Quá tốc độ gửi | Backoff |
| `500/503` | APNs tạm lỗi | Retry, không kết luận invalid |
| `413 PayloadTooLarge` | Payload quá lớn | Giảm nội dung |

Với `410`, APNs có thể trả **timestamp (milliseconds since epoch)** khi xác nhận device token không còn hợp lệ cho topic. Nếu app đã đăng ký lại sau mốc đó, không xóa registration mới dựa trên response lỗi cũ. Cần so **target ID/generation, environment/topic và thời điểm**; không dùng APNs JWT provider authentication token như thể đó là device token.

### 22.3. Bốn mức “thành công” khác nhau

~~~text
Business event committed / inbox stored
    ↓
Backend push request sent
    ↓
FCM/APNs accepts request (HTTP 200/message ID)
    ↓
OS attempts delivery / presentation (best effort)
    ↓
User taps or app processes message (not guaranteed)
    ↓
Authenticated fetch + read acknowledgement if needed
~~~

Provider `200` không phải xác nhận “đã đọc” và không phải server receipt của nghiệp vụ giao hàng. Với Delivery, `BB-73` là receipt **nghiệp vụ**; push notification chỉ là tín hiệu cập nhật. Không ghi `Confirmed` vì FCM trả message ID.

## 23. Nội dung push, quyền riêng tư và thông báo đã nằm trong hàng đợi

Nên gửi **payload tối thiểu**:

~~~json
{
  "eventId": "evt-73-17",
  "kind": "order_update",
  "hint": "Có cập nhật cần kiểm tra",
  "requiresAuthFetch": "true"
}
~~~

Đây là **body logic ở tầng ứng dụng**, chưa phải envelope FCM/APNs hoàn chỉnh; giới hạn fields/size khác theo provider. Tránh tên khách, địa chỉ, số điện thoại, vị trí thật, file chứng từ, token đăng nhập hoặc link có credential.

### 23.1. Visible notification, data-only và server fetch

| Kiểu | Lợi ích | Rủi ro/giới hạn |
| --- | --- | --- |
| Visible `notification.title/body` | Người dùng thấy alert khi OS cho phép | OS có thể hiển thị trước khi app tự kiểm tra account |
| Data-only/silent | App có thể xử lý nếu OS cho phép | Delivery không bảo đảm; không dùng để lách user denial |
| Minimal hint + authenticated fetch | Tránh PII trong push; quyền kiểm tra lúc mở | Cần online/auth để xem nội dung mới |
| In-app inbox | Bền vững, người dùng tải lại sau offline | Cần backend/DB và unread state |

**Không thể thu hồi chắc chắn notification OS đã nhận** chỉ bằng client filter. Vì vậy phải giữ payload không nhạy, check binding hiện hành ngay trước dispatch và tránh push chi tiết đơn hàng tới thiết bị dùng chung.

### 23.2. Tap/deep link luôn kiểm tra quyền lại

- Payload chứa `eventId` hoặc route hint, **không chứa** access token.
- App mở lên kiểm tra account/tenant hiện hành.
- B active nhưng event thuộc A → không mở đơn 73; chuyển sang chọn account/auth đúng luồng hoặc thông báo không có quyền.
- Backend GET `/orders/73` vẫn check principal/tenant/role. ID trong notification không tự cấp quyền.
- Không render màn hình cached A sau logout chỉ vì navigation back stack vẫn tồn tại.
- Dismiss notification không có nghĩa xóa event trong inbox server; user có thể mở xem sau.
- Trên lock screen, dùng mức riêng tư phù hợp, có thể chỉ hiển thị “Có cập nhật mới”.

## 24. Độ tin cậy của push: phải có inbox và reconciliation

Push notification là **tín hiệu best-effort**. Thiết bị có thể offline, app bị force-stop, người dùng tắt alert, notification channel bị block, OS áp dụng Focus/Doze, provider rate limit hoặc FID/APNs token đã đổi. Vì vậy một sự kiện quan trọng của Delivery cần được lưu **trong backend/inbox** và có cách tải lại, không chỉ nằm trong payload push.

### 24.1. Phân biệt ba acknowledgement

| Ack hoặc status | Ai sinh? | Chứng minh |
| --- | --- | --- |
| `FCM message ID` / APNs `200` | Push provider | Provider nhận **yêu cầu gửi** |
| `clientReceivedAt`/`notificationOpenedAt` nếu app thực sự gửi về backend | Ứng dụng đang chạy (không luôn có) | Có sự kiện nhận/mở theo telemetry với giới hạn |
| `BB-73` | Backend giao nhận | Đơn 73 được xác nhận theo business contract |

Không dùng provider `200` để ghi trạng thái nghiệp vụ `Delivered/Completed`. Không dùng `notificationOpenedAt` làm bằng chứng người dùng đã đọc kỹ hoặc đồng ý. Một message có thể được giao trễ, theo thứ tự khác, bị collapse, hết TTL hoặc không đến; phải xử lý **eventId/revision** idempotent khi app đồng bộ.

### 24.2. Khi app mở lại

~~~text
App resume / login / pull-to-refresh:
  1. Re-read OS notification permission (display preference).
  2. Ensure APNs/FCM registration current via SDK callbacks.
  3. If authenticated:
       sync current target with backend (idempotent)
       fetch inbox after lastSeenEventCursor
       fetch authorized order state for current account
  4. Reconcile events by eventId/revision.
  5. Render current server truth, not stale push text.
~~~

Đừng dùng `lastOpenedPushAt` như nguồn duy nhất để tìm thông báo chưa đọc: một thiết bị có thể **không nhận push** nhưng backend vẫn có các event mới. Khi A logout/B login, phải reset in-memory inbox cursor/cache scope đúng account.

### 24.3. Retention, TTL, collapse và priority

- **TTL** của một push cần theo loại sự kiện; tin “tài xế sắp tới” quá hạn có thể gây hiểu nhầm nếu hiện nhiều giờ sau.
- **Collapse key** giúp thay một số cập nhật ít quan trọng cùng nhóm, nhưng **không** thích hợp nếu cần lưu từng sự kiện bắt buộc.
- **High priority** không có nghĩa bảo đảm giao tức thời và không nên lạm dụng; tuân theo các chính sách Android/iOS.
- **Marketing vs transactional:** sở thích và sự đồng ý nhận từng loại tin phải được tôn trọng, nhất là trên thiết bị dùng chung.
- **Quiet hours/Focus:** không cố dùng data-only push/critical alert thiếu quyền để vượt lựa chọn OS.
- **App uninstall/force-stop:** backend chưa chắc biết ngay; inbox sẽ vẫn là nguồn dữ liệu khi user quay lại.

## 25. Bảo mật, quyền riêng tư và ranh giới tin cậy

### 25.1. Token định tuyến không phải quyền truy cập

Nếu kẻ tấn công biết FID, APNs token hoặc FCM legacy token, **không** vì thế họ được phép gọi API Delivery như A. Ngược lại, định danh mục tiêu có thể bị lạm dụng để gửi spam hoặc cố gắng chiếm binding nếu server không xác minh. Mọi API `bind/unbind` cần:
- Authentication/session hợp lệ và server-derived principal/tenant.
- Installation ownership proof theo mô hình threat/risk (không chỉ targetValue trong request).
- TLS, request size/rate limits, validation `targetKind`/app/environment/project.
- Server-side CAS/generation, idempotency, audit events.
- Revoke khi logout/remote sign-out/account removal.
- Encryption at rest và hạn chế quyền đọc token, không log raw targets.
- Quyền quản trị provider (APNs signing key, Firebase service account) **chỉ trên backend**, không bao giờ trong mobile app.

### 25.2. Các bề mặt rò rỉ thông tin

| Bề mặt | Rủi ro | Biện pháp |
| --- | --- | --- |
| Notification lock screen | B xem tên khách/địa chỉ đơn A | Payload hint không chứa PII, OS privacy settings |
| App log/Crashlytics | Lưu FID/APNs token/credential | Redact, hash để correlate nếu thật cần |
| Device share/logout | A binding chưa revoked, B active | Server unlink/bind atomic, default minimal payload |
| Notification deep link | B chạm vào route đơn 73 | Auth check + account-scoped fetch |
| Firebase topic công khai | Người lạ subscribe topic đơn hàng | Không dùng topic làm entitlement |
| Backend send queue dài | Cache target list từ trước logout | Recheck active binding/generation sát lúc send |
| Invalid error cleanup | Xóa nhầm target mới | Match exact target/generation và provider error type |
| Reinstall/restore | Token/FID đổi; record stale | SDK registration lifecycle và cleanup |
| Multi-sender Firebase | Gửi FID vào project sai | Primary project + IAM, explicit kind |
| User denies alert | App cố lách bằng silent push | Tôn trọng user preference/system policy |
| Remote logout thiết bị bị mất | Token tồn tại nhưng session đã revoke | Server-side revoke registration ngay |
| Analytics shared across A/B | Ghi event/target của A dưới B | Immutable account/tenant scope |

### 25.3. Dữ liệu phải tối thiểu đến mức nào?

Nếu mục tiêu push chỉ là nhắc “có bản cập nhật”, thường chỉ cần `eventId` và loại event. Nếu payload cần hiển thị tiêu đề tóm tắt, nên dùng câu chung **không tiết lộ địa chỉ, danh tính khách hoặc nội dung chứng từ**. Với thông báo đòi thông tin mật hoặc hồ sơ bệnh án, tài chính, nên đánh giá việc **chỉ hiển thị trong app sau xác thực**. Cân nhắc chính sách pháp lý/doanh nghiệp cho retention, xóa dữ liệu và consent khi thu thập định danh cài đặt.

## 26. Kotlin: state machine thuần chống response đăng ký sai phiên

SDK callback và network client hoạt động bất đồng bộ. Tách **domain reducer** khỏi Firebase/Android để unit test được việc một response cũ không gắn lại A sau khi B active.

~~~kotlin
data class PushBindingSnapshot(
    val activeAccount: String?,
    val sessionEpoch: Long,
    val targetKind: String?,
    val targetValue: String?,
    val targetRevision: Long,
    val bindingId: String?,
    val serverGeneration: Long?
)

data class PushBindAck(
    val account: String,
    val sessionEpoch: Long,
    val targetKind: String,
    val targetValue: String,
    val targetRevision: Long,
    val bindingId: String,
    val serverGeneration: Long
)

fun switchAccount(
    state: PushBindingSnapshot,
    newAccount: String?
): PushBindingSnapshot = state.copy(
    activeAccount = newAccount,
    sessionEpoch = state.sessionEpoch + 1,
    bindingId = null,
    serverGeneration = null
)

fun observePushTarget(
    state: PushBindingSnapshot,
    kind: String,
    value: String
): PushBindingSnapshot {
    require(value.isNotBlank())
    // Idempotent: cùng kind/target không đổi revision.
    if (state.targetKind == kind &&
        state.targetValue == value
    ) return state

    return state.copy(
        targetKind = kind,
        targetValue = value,
        targetRevision = state.targetRevision + 1,
        bindingId = null,
        serverGeneration = null
    )
}

fun acceptBindAcknowledgement(
    state: PushBindingSnapshot,
    ack: PushBindAck
): PushBindingSnapshot {
    if (state.activeAccount == null ||
        ack.account != state.activeAccount ||
        ack.sessionEpoch != state.sessionEpoch ||
        ack.targetKind != state.targetKind ||
        ack.targetValue != state.targetValue ||
        ack.targetRevision != state.targetRevision ||
        ack.bindingId.isBlank()
    ) return state

    // This only updates LOCAL state. Backend still owns
    // the authoritative binding and CAS generation.
    return state.copy(
        bindingId = ack.bindingId,
        serverGeneration = ack.serverGeneration
    )
}
~~~

### 26.1. Kiểm thử Kotlin/JUnit cho A→B và token rotate

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class PushBindingReducerTest {
    private val initial = PushBindingSnapshot(
        activeAccount = "A",
        sessionEpoch = 7,
        targetKind = "FCM_INSTALLATION_ID",
        targetValue = "fid-old",
        targetRevision = 1,
        bindingId = "binding-41",
        serverGeneration = 41
    )

    @Test
    fun sameTargetCallbackIsIdempotent() {
        val repeated = observePushTarget(
            initial,
            "FCM_INSTALLATION_ID",
            "fid-old"
        )
        assertEquals(initial, repeated)
    }

    @Test
    fun newFidInvalidatesLocalOldBindingUntilServerAck() {
        val newState = observePushTarget(
            initial, "FCM_INSTALLATION_ID", "fid-new"
        )
        assertEquals(2L, newState.targetRevision)
        assertNull(newState.bindingId)
        assertEquals("fid-new", newState.targetValue)
    }

    @Test
    fun ackOfAIsIgnoredAfterBLogsIn() {
        val withNewFid = observePushTarget(
            initial, "FCM_INSTALLATION_ID", "fid-new"
        )
        val b = switchAccount(withNewFid, "B")
        val oldAck = PushBindAck(
            account = "A",
            sessionEpoch = 7,
            targetKind = "FCM_INSTALLATION_ID",
            targetValue = "fid-new",
            targetRevision = 2,
            bindingId = "binding-41-retry",
            serverGeneration = 41
        )
        assertEquals(b, acceptBindAcknowledgement(b, oldAck))
        assertNull(b.bindingId)
    }

    @Test
    fun ackForOldFidCannotReplaceCurrentFid() {
        val newState = observePushTarget(
            initial, "FCM_INSTALLATION_ID", "fid-new"
        )
        val oldAck = PushBindAck(
            "A", 7, "FCM_INSTALLATION_ID",
            "fid-old", 1, "binding-old", 40
        )
        assertEquals(
            newState,
            acceptBindAcknowledgement(newState, oldAck)
        )
    }

    @Test
    fun currentAckForBCanBeAccepted() {
        val newTarget = observePushTarget(
            initial, "FCM_INSTALLATION_ID", "fid-new"
        )
        val b = switchAccount(newTarget, "B")
        val ack = PushBindAck(
            "B", 8, "FCM_INSTALLATION_ID", "fid-new",
            2, "binding-42", 42
        )
        val result = acceptBindAcknowledgement(b, ack)
        assertEquals("binding-42", result.bindingId)
        assertEquals(42L, result.serverGeneration)
    }

    @Test
    fun logoutClearsLocalBindingEvenIfFidIsStable() {
        val loggedOut = switchAccount(initial, null)
        assertNull(loggedOut.activeAccount)
        assertNull(loggedOut.bindingId)
        assertEquals("fid-old", loggedOut.targetValue)
    }
}
~~~

**Đây là reducer thuần**, chưa gửi HTTP thật, chưa kiểm tra Firebase SDK, session signing, server CAS hoặc DB transaction. Khi callback SDK đến, integration layer tạo event chứa target/epoch theo ngữ cảnh hiện tại; không lấy account từ callback như sự thật. Với Android `FirebaseMessagingService` có thể nhận registration khi app chưa login; reducer lưu target nhưng **không tự bind** khi `activeAccount==null`.

### 26.2. Những test integration cần bổ sung

- FCM `onRegistered` đến khi app process khởi chạy lần đầu.
- FID callback về trước/sau login, sau đổi project hoặc reinstall.
- Callback lặp lại `fid-new` chỉ refresh timestamp; không nhân đôi server row.
- Registration HTTP của A mất ACK rồi B login; server không hồi sinh A.
- Logout B nhanh trước khi response bind B tới; không thể hiển thị B như active nếu session đã đổi.
- Backend force revoke A trong khi app offline; app fetch hiện tại và drop cache khi online.
- Provider báo invalid cho target cũ lúc target mới đã active; chỉ invalidate old record.

## 27. Swift: XCTest cho binding generation, APNs callback và session isolation

iOS cũng cần domain reducer độc lập với `UIApplicationDelegate`/`MessagingDelegate`. APNs token có thể được giao dưới dạng `Data` và FCM FID dưới dạng `String`, nhưng trước khi vào domain cần gắn **targetKind** rõ để không nhầm loại.

~~~swift
import Foundation

struct BindingReceipt: Equatable {
    let account: String
    let sessionEpoch: Int
    let target: String
    let targetRevision: Int
    let bindingId: String
    let serverGeneration: Int
}

struct RegistrationState: Equatable {
    var account: String?
    var sessionEpoch: Int
    var target: String?
    var targetRevision: Int
    var bindingId: String?
    var serverGeneration: Int?

    mutating func changeAccount(_ nextAccount: String?) {
        account = nextAccount
        sessionEpoch += 1
        bindingId = nil
        serverGeneration = nil
    }

    mutating func observeTarget(_ nextTarget: String) {
        guard !nextTarget.isEmpty else { return }
        guard target != nextTarget else { return }
        target = nextTarget
        targetRevision += 1
        bindingId = nil
        serverGeneration = nil
    }

    mutating func apply(_ receipt: BindingReceipt) {
        guard account == receipt.account,
              sessionEpoch == receipt.sessionEpoch,
              target == receipt.target,
              targetRevision == receipt.targetRevision,
              !receipt.bindingId.isEmpty
        else { return }

        bindingId = receipt.bindingId
        serverGeneration = receipt.serverGeneration
    }
}
~~~

~~~swift
import XCTest

final class RegistrationStateTests: XCTestCase {
    private func aState() -> RegistrationState {
        RegistrationState(
            account: "A",
            sessionEpoch: 7,
            target: "fid-old",
            targetRevision: 1,
            bindingId: "binding-41",
            serverGeneration: 41
        )
    }

    func testSameFidDoesNotCreateRevision() {
        var state = aState()
        state.observeTarget("fid-old")
        XCTAssertEqual(state.targetRevision, 1)
    }

    func testRotationRequiresNewBindAck() {
        var state = aState()
        state.observeTarget("fid-new")
        XCTAssertEqual(state.targetRevision, 2)
        XCTAssertNil(state.bindingId)
    }

    func testLateAResponseIsIgnoredForB() {
        var state = aState()
        state.observeTarget("fid-new")
        state.changeAccount("B")

        state.apply(
            BindingReceipt(
                account: "A",
                sessionEpoch: 7,
                target: "fid-new",
                targetRevision: 2,
                bindingId: "binding-a",
                serverGeneration: 41
            )
        )
        XCTAssertNil(state.bindingId)
    }

    func testCurrentBResponseCanBeApplied() {
        var state = aState()
        state.observeTarget("fid-new")
        state.changeAccount("B")

        state.apply(
            BindingReceipt(
                account: "B",
                sessionEpoch: 8,
                target: "fid-new",
                targetRevision: 2,
                bindingId: "binding-42",
                serverGeneration: 42
            )
        )
        XCTAssertEqual(state.bindingId, "binding-42")
    }

    func testLogoutClearsBindingNotUnderlyingTarget() {
        var state = aState()
        state.changeAccount(nil)
        XCTAssertNil(state.account)
        XCTAssertNil(state.bindingId)
        XCTAssertEqual(state.target, "fid-old")
    }
}
~~~

**Giới hạn:** ví dụ lưu `target` dạng String chỉ để test **FID**; đừng giả APNs `Data` luôn có thể convert tùy ý sang String. Với APNs direct, encode theo contract và luôn dùng target kind; Apple không khuyến nghị cache token local. Swift reducer không thay server transaction/authorization. Với async Swift/actor isolation, mọi UI state mutation cần chạy trong actor/queue phù hợp, và callback cũ phải được loại trước khi update màn hình.

### 27.1. Mở app từ notification vẫn phải kiểm tra B/A

Khi user B mở notification có route event của A, không dùng `NavigationStack(path=[OrderDetail(73)])` rồi mới kiểm tra quyền. Hãy đi qua gate: **current authenticated account → fetch authorized event/order** → chỉ khi server trả hợp lệ mới mở màn chi tiết. Trong khi chờ, dùng màn loading không rò preview/cached text.

## 28. Ma trận 40 ca kiểm thử quản lý registration và liên kết account

Mọi ca là **độc lập** trừ khi có timeline; không cộng các kết quả từ ca trước. Fixture: app `com.example.delivery`, installation `install-01`, A/`org-1` có quyền đơn 73, B chỉ đơn 91. Server generation A=**41**, B=**42** khi đã chuyển ownership; `fid-old`/`fid-new`, APNs test token và các callback đều giả, **không gửi push thật tới các chuỗi này**.

| ID | Điều kiện / hành động | Kỳ vọng |
| --- | --- | --- |
| NT-01 | Cài app mới và FCM FID mode được bật | `onRegistered(FID)` khi registration thành công, chưa tự bind account |
| NT-02 | Android dùng `getToken/onNewToken` trong project FID mới | Migration/deprecation test phát hiện code path cũ |
| NT-03 | Android callback `onRegistered` lặp cùng FID | Server upsert freshness, không tạo binding trùng |
| NT-04 | Android FID rotate `fid-old`→`fid-new` | Supersede old target, giữ owner nếu phiên hợp lệ |
| NT-05 | Android 13 user từ chối POST_NOTIFICATIONS | Không kết luận FCM registration thất bại |
| NT-06 | Android notification channel bị block | Không tuyên bố notification đã hiện chỉ vì provider success |
| NT-07 | Android app background nhận visible notification | OS có thể hiển thị trước auth gate client; payload không PII |
| NT-08 | FCM auto-init tắt, user chưa opt-in | Không tự gọi manual register trái chính sách |
| NT-09 | Manual `FirebaseMessaging.register()` thành công | FID nhận qua `onRegistered`, không từ Task.result |
| NT-10 | iOS `registerForRemoteNotifications` thành công | Delegate nhận APNs Data; không cache local lâu dài |
| NT-11 | iOS APNs đăng ký fail vì entitlement/network | Báo lỗi phù hợp, retry có kiểm soát |
| NT-12 | iOS APNs token đổi sau restore/reinstall | Backend upsert target hiện hành, old target cleanup |
| NT-13 | iOS FCM FID mode + `didReceiveRegistration` | Gửi FID với targetKind đúng, không nhầm APNs token |
| NT-14 | iOS Firebase swizzling disabled | Gán `Messaging.messaging().apnsToken` đúng callback |
| NT-15 | APNs sandbox token gửi tới production endpoint | Không gộp env; phân loại BadDeviceToken |
| NT-16 | APNs topic/bundle ID mismatch | Không spam retry; sửa server/config |
| NT-17 | FCM legacy token gửi trong field `fid` | Provider reject; backend route theo targetKind |
| NT-18 | FCM FID gửi trong `fid`, đúng primary project | Route hợp lệ theo SDK/sender authorization |
| NT-19 | Firebase project secondary sender chưa có IAM | Sender/config error, không xóa user account |
| NT-20 | A login trên hai thiết bị | Hai registrations được bind cho A, không overwrite |
| NT-21 | A logout thiết bị chung, B login | Server chuyển binding A→B theo policy |
| NT-22 | A HTTP bind ACK về muộn sau B active | Client bỏ vì sessionEpoch không khớp |
| NT-23 | Old unlink A generation 41 đến sau B generation 42 | Server CAS từ chối xóa B |
| NT-24 | B biết FID của A cố bind từ thiết bị khác | Installation ownership/authorization chặn takeover |
| NT-25 | A logout offline, backend chưa nhận unlink | UI che PII, pending reconcile; không hứa revoke tức thì |
| NT-26 | A remote logout khi điện thoại bị mất | Server revoke binding/session, không chờ client |
| NT-27 | FID cũ bị FCM trả `UNREGISTERED` | Invalid đúng record cũ, không xóa FID mới |
| NT-28 | FCM `INVALID_ARGUMENT` do payload sai | Không delete toàn bộ targets |
| NT-29 | FCM sender mismatch/quota/503 | Phân loại cấu hình/rate/transient, không coi token invalid |
| NT-30 | APNs `410 Unregistered` có timestamp cũ | Không invalidate registration mới sau timestamp |
| NT-31 | APNs `429` hoặc `503` | Backoff, không xóa target |
| NT-32 | FCM Android inactive 270 ngày | Xem xét expired và đợi registration mới, không suy token iOS |
| NT-33 | Target 35 ngày chưa thấy activity | Đánh giá stale theo policy, không tự xóa account |
| NT-34 | User B tap notification event đơn 73 của A | Không fetch/hiển thị đơn 73 cho B |
| NT-35 | Provider `200` cho push nhưng app chưa mở | Không nói “đã đọc” hoặc server business Confirmed |
| NT-36 | Inbox A có event mới dù push mất | App sync sau login/resume và hiển thị |
| NT-37 | Client cố subscribe topic riêng tư `order-73` | Không coi subscribe là authorization, không đẩy PII |
| NT-38 | Notification visible chứa địa chỉ khách trên lock screen | Privacy test FAIL; dùng generic hint |
| NT-39 | FID callback khi chưa có account session | Pending/anonymous theo policy, không bind A từ cache |
| NT-40 | VoiceOver/TalkBack, notification denied, nhiều account | UX có lựa chọn/nhãn rõ; không lộ dữ liệu giữa account |

### 28.1. Bằng chứng tối thiểu cho mỗi ca

- App version/target SDK, Android/iOS version, Firebase Messaging SDK mode và FID migration flag.
- Platform/targetKind/provider/project/environment/topic; **không ghi raw APNs token/FID** vào test artifact.
- Registration callback time, `sessionEpoch`/`targetRevision`, bindingId và serverGeneration.
- Authenticated principal và tenant (opaque test IDs), không chứa access token thật.
- Request/response status backend bind/unbind, idempotency, CAS outcome.
- Provider send error code/HTTP status và loại target đang lỗi.
- Current active binding sau race, target cũ invalid/superseded.
- Notification payload đã redact, lock screen/foreground/background observations.
- Inbox eventId, tap route authorization và backend receipt nếu có.
- Test PASS/FAIL/BLOCKED/NOT_APPLICABLE, giải thích OS/provider availability và kết quả thực.

**Không coi một emulator nhận FCM demo là đủ** cho iOS APNs entitlements, sandbox/production routing hoặc A/B notification privacy. Ngược lại, việc provider không giao một push đúng thời điểm **không tự chứng minh logic account binding bị sai**; cần tách tầng server routing, provider và OS presentation.

## 29. Bài thực hành: một thiết bị Delivery lần lượt có A và B

### 29.1. Dữ kiện dùng chung (giả định)

Ứng dụng Delivery có:
- App bundle/package `com.example.delivery`, bản cài đặt `install-01`.
- A thuộc `org-1`, chỉ A được phép xử lý đơn **73**; B được phép đơn **91**, không được xem đơn 73.
- Backend lưu account binding authoritative. Khi A active: serverGeneration=**41**, client `sessionEpoch=7`. Khi B được bind thành công: serverGeneration=**42**, client `sessionEpoch=8`.
- Android và iOS qua FCM đang migrate từ legacy registration token sang **FID**. Target hiện tại có thể đổi từ `fid-old` sang `fid-new`; chuỗi là fixture, không phải FID hợp lệ.
- Nếu dùng **direct APNs**, client lấy device token dạng `Data`; sandbox/prod và `apns-topic` phải đúng, không dùng chuỗi `fid-new` như APNs token.
- Backend API **bind/unbind** yêu cầu authentication và server-derived account; client gửi targetKind/appId/environment/project/generation metadata theo contract.
- Một notification về đơn 73 có `eventId=evt-73-17`. Payload nên là hint chung, **không chứa địa chỉ, tên khách hay chứng từ**.
- Biên nhận hoàn tất đơn `BB-73` là **backend business receipt**, không phải FCM/APNs message ID.

### 29.2. Các nhánh độc lập

| Nhánh | Dữ kiện | Câu hỏi cần giải |
| --- | --- | --- |
| **P1 — Fresh Android** | Cài app FID mode, `onRegistered(fid-old)` đến trước login | Bind account nào? |
| **P2 — Login A** | A login và backend active generation 41 | Đồng bộ registration như thế nào? |
| **P3 — Repeat callback** | FID vẫn `fid-old`, SDK callback lần nữa | Có tạo thêm registration row? |
| **P4 — Rotation** | SDK báo `fid-new` khi A active | Supersede/migrate thế nào? |
| **P5 — Switch A/B** | A logout epoch7; B login epoch8; A response quay lại | Loại bỏ response nào? |
| **P6 — Late unlink** | A unlink gen41 đến sau B gen42 | Backend có được xóa B? |
| **P7 — Offline logout** | A offline logout, chưa có mạng để revoke server | Có thể bảo đảm push A không tới nữa? |
| **P8 — Permission** | Android 13 POST_NOTIFICATIONS denied; FCM vẫn registered | Có coi FID vô hiệu không? |
| **P9 — iOS bridge** | APNs token Data đã có, Firebase swizzling disabled | Gán token tới FCM ở đâu? |
| **P10 — FCM migration** | Một client legacy token và một client FID | Field FCM send nào cho từng loại? |
| **P11 — Provider error** | FCM trả `INVALID_ARGUMENT`, payload chưa được validate | Có delete target không? |
| **P12 — APNs expiry** | APNs `410` có timestamp cũ hơn registration mới | Xóa bản ghi nào? |
| **P13 — Wrong account tap** | B active, user tap push event của A | Có mở màn đơn 73 không? |
| **P14 — Provider success** | FCM trả message ID, chưa có app ack | Có đánh dấu “đã đọc”/`BB-73` không? |
| **P15 — Uninstall/stale** | App A không hoạt động hơn một tháng | Có xóa account hay đánh dấu stale? |

**Không cộng các nhánh thành một chuỗi trừ khi có mô tả timeline rõ.** Ví dụ P7 về logout offline không chứng minh P6 đã revoke xong; P11 payload lỗi không có nghĩa P12 APNs token cũng invalid. Các target/generation là fixture để làm bài, không dùng làm thông tin thật trên server.

### 29.3. Nhiệm vụ người học

1. Vẽ mô hình device → installation → APNs/FCM target → binding → account/tenant; phân biệt FID với APNs token và auth token.
2. Giải thích vì sao FID vẫn tồn tại khi A logout và B login, và vì sao token không chứng minh quyền xem đơn.
3. Viết Android manifest FCM FID mode, `FirebaseMessagingService.onRegistered` và coordinator đăng ký chỉ sau authenticated session.
4. Nêu API Android legacy bị deprecated và cách backend phân biệt `FCM_LEGACY_TOKEN`/`FCM_INSTALLATION_ID`.
5. Viết iOS `UIApplicationDelegate` APNs callback, encode token đúng contract nhưng không cache local như một định danh vĩnh viễn.
6. Viết iOS FCM `messaging(_:didReceiveRegistration:)`, `apnsToken` mapping nếu swizzling disabled, phân biệt APNs/FCM.
7. Thiết kế `POST /push/registrations:bind` và `:unbind`, nêu trường nào server phải tự suy từ auth.
8. Viết schema installation/target/binding với unique active account policy và serverGeneration.
9. Với P5/P6, mô tả request/response guard theo sessionEpoch/targetRevision/serverGeneration.
10. Với P7, nêu giới hạn bảo đảm logout offline và biện pháp giảm PII.
11. Với P8, phân biệt runtime notification permission và SDK registration status.
12. Với P10, chọn `fid` hoặc `token` cho FCM HTTP v1, giải thích multi-project theo primary project.
13. Với P11/P12, phân loại lỗi permanent/transient và kiểm tra target record mới/cũ trước cleanup.
14. Thiết kế minimal push payload và đường tap → authenticated fetch → server authorization.
15. Viết Kotlin JUnit và Swift XCTest cho callback stale sau account switch/rotation.
16. Chọn ít nhất **20 ca NT-01…NT-40** để tạo test plan, nêu setup, expected, evidence, cách giữ token/PII khỏi report.
17. Đề xuất chính sách stale/prune: lastSeenAt, provider invalidation, trường hợp 270 ngày Android và không áp cho APNs.
18. Nêu điều kiện thông báo đến **hai thiết bị hợp lệ của A**, nhưng chỉ một event được xử lý nghiệp vụ.

### 29.4. Hướng tự đối chiếu

| Nhánh | Đáp án định hướng |
| --- | --- |
| P1 | Có FID nhưng chưa có authenticated account → giữ unbound/pending, không tự bind A |
| P2 | Backend xác thực A, bind active đúng installation/target/env/project, generation 41 |
| P3 | Idempotent freshness refresh, không tạo duplicate row |
| P4 | Upsert `fid-new`, supersede `fid-old`, giữ owner A nếu phiên còn hợp lệ |
| P5 | Client đang epoch8 bỏ ACK của A epoch7, không cập nhật UI B |
| P6 | Backend CAS không cho unlink A gen41 xóa B gen42 |
| P7 | Không bảo đảm revoke tức thời khi offline; hide PII và pending safe reconciliation |
| P8 | Notification denied không tự hủy registration/FID |
| P9 | `Messaging.messaging().apnsToken = deviceToken` theo config/manual bridge |
| P10 | FID → `fid`, legacy → `token`; không đoán theo độ dài |
| P11 | Chưa được xóa target chỉ từ `INVALID_ARGUMENT` khi payload có thể lỗi |
| P12 | Chỉ invalidate đúng APNs target/generation cũ sau kiểm tra timestamp/topic/env |
| P13 | B không được fetch đơn 73; auth gate trước navigation |
| P14 | FCM message ID chỉ là provider accepted, không phải read/business receipt |
| P15 | Dựa vào lastSeenAt/provider feedback; stale target khác xóa account |

**Tiêu chí đạt:** người học hiểu registration target và user session là hai lớp, xử lý FCM FID migration đúng phiên bản, không để callback cũ ghi đè B, backend có revoke/CAS chính xác và push payload ít nhạy cảm ngay cả khi A logout offline.

## 30. Sai lầm, checklist và tài liệu chính thức

### 30.1. Sai lầm hay gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Device token là userId” | A/B trộn dữ liệu trên thiết bị chung | Tách target và account binding |
| “FCM token là mật khẩu” | Thiết kế auth sai | Access token/session ở API riêng |
| Cho client POST `userId=A` không kiểm tra | Target takeover/IDOR | Server-derived principal + installation proof |
| Chỉ lưu một `deviceToken` trong bảng users | Mất multi-device, không có lifecycle | Separate installation/target/binding |
| APNs token và FID gửi vào cùng field không khai type | Gửi nhầm provider API | Explicit targetKind |
| FCM 2026 vẫn dùng `onNewToken/getToken` cho project mới | Dùng API deprecated | FID `onRegistered/register`, migration |
| Backend gửi FID qua `token` mãi mãi | Phụ thuộc transitional support | `fid/fids` theo SDK mới |
| Đoán loại token theo độ dài | Sai khi provider đổi format | Explicit kind/version |
| FCM multi-sender cũ tạo token riêng mỗi project | Không đúng FID model | Primary project/IAM routing |
| iOS không map APNs token khi swizzling disabled | FCM Apple delivery lỗi | `Messaging.messaging().apnsToken` |
| Cache APNs token trong UserDefaults rồi không register lại | Token có thể đổi | Register APNs mỗi launch, forward current |
| Android denied POST_NOTIFICATIONS → delete FID | Nhầm permission và registration | Tách hai flow |
| iOS denied alerts → tự bypass bằng silent push | Sai ý định user/privacy | Tôn trọng preferences, inbox |
| Logout A chỉ clear token local | Server vẫn target A | Server revoke binding |
| Logout A luôn unregister toàn FCM dù B sắp login | Không cần thiết/có thể gián đoạn B | Unlink account, giữ installation khi phù hợp |
| A offline logout → hứa “không còn push nào” | Server/provider chưa biết | Minimal payload + pending reconciliation |
| Callback A đến khi B active, lấy currentAccount B | Bind sai owner | Session epoch + immutable request context |
| Unbind A xóa B vì chỉ match FID | Race generation | CAS exact binding+generation |
| Server chỉ “last request wins” | Request cũ hồi sinh A | Server generation/installation ownership |
| APNs 410 cũ xóa registration mới | Bị mất push | Compare timestamp+target generation |
| FCM 400 bất kỳ → xóa token | Payload lỗi làm xóa hàng loạt | Check payload validity |
| Provider 200 = user đã đọc | UX/số liệu giả | Inbox/telemetry và read ack riêng |
| FCM Android 270 ngày áp cho APNs iOS | Cleanup sai policy | Provider-specific expiration |
| Subscribe topic `order-73` cấp quyền | Rò dữ liệu | Server auth, không push PII qua topic |
| Visible push chứa địa chỉ/PII | Lộ ngay trên lock screen | Generic hint+auth fetch |
| Deep link mở màn đơn trước auth | IDOR/cache leak | Check owner/server trước navigation |
| Một lần retry tạo nhiều bindings | Duplicate targets/fan-out | Idempotent upsert |
| Không lưu lastSeenAt | Không biết stale targets | Refresh timestamps và pruning |
| Trộn sandbox/prod APNs tokens | BadDeviceToken | Partition env/topic/app |
| Đưa APNs JWT signing key vào app | Lộ provider credential | Server-side key management |
| Test chỉ có một tài khoản | Bỏ sót account switch | A/B temporal race tests |

### 30.2. Checklist triển khai và phát hành

- [ ] Đã nêu rõ provider và target kind: APNs, FCM legacy, FCM FID.
- [ ] Kiểm tra phiên bản Firebase SDK/migration flag trước khi chọn `onRegistered/didReceiveRegistration` hoặc legacy callbacks.
- [ ] Android FCM FID có manifest mode, callback và registration retry không chặn UI.
- [ ] iOS APNs có entitlement/topic/environment, callback thành công/thất bại và không cache token local như định danh vĩnh viễn.
- [ ] iOS FCM có APNs token mapping đúng swizzling/SwiftUI integration.
- [ ] Phân biệt notification authorization với registration token state trên Android/iOS.
- [ ] Backend target routing dùng `fid` cho FID, `token` cho legacy, direct APNs chỉ nhận APNs token.
- [ ] Target kind/project/environment/appId được validate, không đoán bằng chuỗi.
- [ ] Bind authenticated, owner/tenant suy từ session server chứ không tin client `userId`.
- [ ] Installation ownership được bảo vệ; biết FID không cho chiếm registration.
- [ ] Target/installation/account bindings là các entity riêng, hỗ trợ một người nhiều thiết bị.
- [ ] Shared device account switch dùng atomic transfer/revoke đúng policy.
- [ ] Có client session epoch, target revision, server binding generation và idempotent requests.
- [ ] Unlink A cũ không thể xóa B binding mới, kể cả request đến sai thứ tự.
- [ ] Logout online/remote logout có server-side revoke; offline có privacy fallback rõ.
- [ ] Không lưu raw APNs token/FID trong logs/analytics/crash reports.
- [ ] Backend giữ target encrypted và lookup digest/retention/audit theo threat model.
- [ ] APNs sandbox/prod, topic, signing credential và Firebase primary project đúng.
- [ ] Thử refresh/reinstall/clear data/restore, invalidation, stale cleanup và multi-device.
- [ ] Provider errors phân loại: FCM UNREGISTERED/INVALID_ARGUMENT/429/503, APNs 410/429/503.
- [ ] Không xóa target từ FCM INVALID_ARGUMENT nếu payload chưa được xác nhận hợp lệ.
- [ ] APNs 410 timestamp không xóa registration mới cùng app/topic.
- [ ] Push payload tối thiểu, hạn chế PII/lock-screen exposure.
- [ ] Tap/deep link bắt buộc xác thực current account và server authorization trước khi mở dữ liệu.
- [ ] Có inbox/pull-on-open để phục hồi khi push mất, đến muộn hoặc bị collapse.
- [ ] Provider accepted, device delivered, user opened và business Confirmed có metrics/ACK khác nhau.
- [ ] Có Kotlin/Swift pure tests, backend CAS integration tests và device tests OS permission/delivery.
- [ ] Test A/B account switch, logout offline, callback stale, wrong account notification, multi-sender.
- [ ] Khi QA không có APNs entitlement/hardware, ghi BLOCKED/NOT_APPLICABLE thay vì PASS giả.
- [ ] Không chạy QA học thuật/Gradle/build phát hành ở bước viết tài liệu này; test code minh họa cần tích hợp theo SDK của dự án.

### 30.3. Câu hỏi tự kiểm tra

1. APNs device token, FCM legacy token và FID giống và khác nhau ở đâu?
2. Vì sao một FID có thể còn nguyên khi A logout và B login?
3. `POST_NOTIFICATIONS` bị denied trên Android 13+ có làm FCM onRegistered không được gọi không?
4. iOS `requestAuthorization` và `registerForRemoteNotifications` giải quyết cùng một việc không?
5. Khi Firebase Messaging trên iOS tắt swizzling, cần làm gì với APNs `Data`?
6. `onRegistered` khác `onNewToken` ở mô hình FCM mới như thế nào?
7. FID nên gửi qua `fid` hay `token` trên backend mới?
8. Vì sao không đoán FID từ độ dài chuỗi?
9. Khi B login sau A, vì sao unlink của A cần `bindingId+generation`?
10. Nếu A logout offline, điều gì **không thể bảo đảm** về notification đã xếp hàng?
11. FCM `INVALID_ARGUMENT` có luôn nghĩa target sai không?
12. APNs `410` timestamp cũ nên được so với dữ liệu nào?
13. Provider `200` có chứng minh người dùng đã đọc không?
14. Topic name của đơn 73 có tự cấp quyền xem đơn đó không?
15. Vì sao phải có inbox backend ngay cả khi user thường nhận push đúng lúc?

**Hướng trả lời:** (1) đều là mục tiêu gửi nhưng khác provider/model; (2) target theo app instance, không phải user; (3) không; (4) không, alert permission khác APNs registration; (5) map `Messaging.apnsToken`; (6) FID callback thay legacy token callback; (7) `fid`; (8) identifier opaque; (9) chống xóa binding B mới; (10) server/provider chưa nhận revoke; (11) không, có thể payload lỗi; (12) topic/env/target generation và thời điểm đăng ký mới; (13) không; (14) không; (15) push best-effort, có thể bị mất/đến muộn.

### 30.4. Nguồn chính thức cần đối chiếu theo SDK

- Firebase — [Migrate from Registration Tokens to Firebase Installation IDs](https://firebase.google.com/docs/cloud-messaging/migrate/tokens-to-fids): FID/onRegistered/didReceiveRegistration, `fid/fids`, legacy routing và multi-sender IAM.
- Firebase — [FCM Android get started](https://firebase.google.com/docs/cloud-messaging/android/get-started): enable FID mode, `onRegistered` và manual `register()`.
- Firebase — [FCM Apple get started](https://firebase.google.com/docs/cloud-messaging/ios/get-started): `FirebaseMessagingInstallationIdEnabled`, APNs mapping, Messaging delegate/FID.
- Firebase — [Manage FCM registrations](https://firebase.google.com/docs/cloud-messaging/manage-tokens): freshness, stale/expired, FID updates và cleanup.
- Firebase — [FCM errors](https://firebase.google.com/docs/cloud-messaging/error-codes): `UNREGISTERED`, `INVALID_ARGUMENT`, `SENDER_ID_MISMATCH`, quota.
- Firebase — [FirebaseMessagingService Android API](https://firebase.google.com/docs/reference/android/com/google/firebase/messaging/FirebaseMessagingService): `onRegistered` và legacy callback deprecation.
- Firebase — [FIRMessaging Apple API](https://firebase.google.com/docs/reference/ios/firebasemessaging/api/reference/Classes/FIRMessaging): registration, swizzling, FID/legacy support.
- Firebase — [Manage Firebase installations](https://firebase.google.com/docs/projects/manage-installations): lifecycle của FID và quản lý Firebase Installations.
- Apple — [Registering your app with APNs](https://developer.apple.com/documentation/usernotifications/registering-your-app-with-apns): app/device token, update, entitlement và server forwarding.
- Apple — [UIApplicationDelegate didRegisterForRemoteNotificationsWithDeviceToken](https://developer.apple.com/documentation/uikit/uiapplicationdelegate/application%28_%3Adidregisterforremotenotificationswithdevicetoken%3A%29): `Data` callback và không cache token cục bộ.
- Apple — [Handling notification responses from APNs](https://developer.apple.com/documentation/usernotifications/handling-notification-responses-from-apns): `410` timestamp, BadDeviceToken, rate limits và retry.
- Apple — [Sending notification requests to APNs](https://developer.apple.com/documentation/usernotifications/sending-notification-requests-to-apns): topic, environment, provider API và payload.
- Apple — [UNUserNotificationCenter](https://developer.apple.com/documentation/usernotifications/unusernotificationcenter): quyền alert/badge/sound và handling.
- Android — [Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission): Android 13+ `POST_NOTIFICATIONS`.
- Android — [Notification channels](https://developer.android.com/develop/ui/views/notifications/channels): user settings, hiển thị/priority.

**Kết luận:** quản lý device token không phải việc “lấy một chuỗi rồi lưu theo userId”. Trong Android/iOS hiện đại, cần phân biệt **APNs device token, legacy FCM token và FID**, đăng ký/refresh đúng SDK, liên kết bằng **authenticated server binding có generation và idempotency**, hủy liên kết khi đổi tài khoản và dọn target invalid theo provider. Thông báo đẩy chỉ là **tín hiệu best-effort**; payload phải ít nhạy cảm, mọi deep link phải xác thực lại, và inbox/backend mới là nguồn dữ liệu nghiệp vụ bền vững. Đặc biệt trên thiết bị dùng chung, chính ranh giới **account A/B**, không phải bản thân token, quyết định thông báo có an toàn hay không.

