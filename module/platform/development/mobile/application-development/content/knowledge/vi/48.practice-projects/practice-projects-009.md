# Tích hợp push notification và điều hướng an toàn đến nội dung

## Mục tiêu dự án

Một notification có thể đưa người dùng tới đúng phiếu công việc chỉ bằng một lần chạm.
Nó cũng có thể mở nhầm tài khoản, đẩy hai màn hình giống nhau lên back stack hoặc hiển thị nội dung đã bị thu hồi quyền nếu app tin payload quá mức.
Dự án này xây toàn bộ đường **đăng ký nhận push → tiếp nhận thông báo → người dùng tương tác → xác nhận phiên và quyền → mở nội dung** trên Android và iOS.

Bài thuộc chương **Dự án thực hành** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, dữ liệu offline, tác vụ nền và cân nhắc chia sẻ mã.
Đề bài trực tiếp là **“Tích hợp push notification và điều hướng an toàn đến nội dung”**.
Bài tập trung vào push registration, payload contract, notification response và navigation coordinator; không triển khai lại database migration hay toàn bộ cơ chế phục hồi bản nháp.

Sau dự án, người học có thể:

1. Phân biệt provider accepted, device received, notification displayed, user tapped và content opened.
2. Cấu hình nhận push trong app native, xin quyền đúng ngữ cảnh và xử lý từ chối.
3. Quản lý registration/token cùng installation, môi trường và tài khoản bằng backend có xác thực.
4. Thiết kế payload nhỏ, có schema, expiry, event identity và đích điều hướng được allowlist.
5. Không coi payload hoặc device registration là quyền đọc nội dung.
6. Gom cold launch, warm intent và notification response vào một ingress có validation.
7. Chờ bootstrap/session/navigation host sẵn sàng trước khi mở route.
8. Dedupe tương tác mà không làm mất các intent người dùng hợp lệ.
9. Xử lý logout, account switch, stale response, nội dung bị xóa và offline.
10. Kiểm thử với fake backend, callback harness và push thật trên thiết bị phù hợp.
11. Ghi metrics theo đúng mốc, bảo vệ token và dữ liệu trên lock screen.
12. Nộp evidence, runbook và quyết định release có giới hạn rõ.

Tên app **FieldDesk**, tài khoản A/B, phiếu, event IDs và mọi số liệu trong bài là fixture giả định.
Code là skeleton hoặc pseudocode có ghi phạm vi, chưa được build/chạy hay gửi notification thật trong bước soạn tài liệu.
Không có ghi chú đặc biệt bổ sung.
Khi áp dụng, pin SDK/toolchain và đối chiếu docs đúng phiên bản; đặc biệt không trộn API legacy và API mới của cùng dịch vụ push.

## 1. Project brief: FieldDesk Push-to-Content

### 1.1. Luồng người dùng bắt buộc

Nhân viên được phân công một phiếu và nhận notification chung “Có cập nhật công việc”.
Khi chạm, app mở phiếu nếu session hiện tại được backend cho phép đọc.
Nếu chưa đăng nhập, app đưa người dùng qua login rồi tiếp tục intent còn hợp lệ.
Nếu hủy login, app ở màn công khai và không mở nội dung riêng.

Nếu notification thuộc tài khoản A nhưng thiết bị đang dùng B, app không tự đổi account hoặc dùng cache A để mở dưới B.
Nó hiển thị lựa chọn phù hợp chính sách sản phẩm, ví dụ yêu cầu đăng nhập đúng tài khoản hoặc quay về inbox của B.
Payload không chứa đủ nội dung để bỏ qua fetch/authorization.
Mở route là một hành động điều hướng, không tự đánh dấu phiếu đã duyệt hay thực hiện mutation nghiệp vụ.

### 1.2. Dữ liệu giả định độc lập

| Thành phần | Fixture | Meaning |
|---|---|---|
| Account A | `ACCOUNT-A` | Có quyền đọc phiếu FD-101 |
| Account B | `ACCOUNT-B` | Có quyền đọc FD-202, không có quyền FD-101 |
| Phiếu A | `FD-101`, revision 7 | Nội dung được fetch sau auth |
| Phiếu B | `FD-202`, revision 3 | Dùng negative isolation test |
| Event cho A | `EV-101` | Một notification event nghiệp vụ |
| Interaction | `OPEN-101` | Identity tương tác nội bộ nếu cần |
| Installation | `INSTALL-01` | App installation giả, không là user identity |
| Session generation | `G12`, sau logout là mới | Chặn callback của phiên cũ |
| Schema payload | 1 | Schema do dự án lab định nghĩa |
| Route allowlist | `work_item` | Chỉ mở màn detail đọc nội dung |
| Expiry ví dụ | 30 phút | Policy lab, không phải ngưỡng platform |

Các ca test reset fixture, trừ timeline trong một ca nói rõ tiếp tục.
Không dùng token, ảnh, tên khách hàng hay nội dung người dùng thật.
Account string trong payload là audience hint, không phải chứng cứ backend đã cấp quyền cho session hiện tại.

### 1.3. Chức năng trong scope

- Bật/tắt tùy chọn nhận cập nhật theo người dùng.
- Đăng ký app instance với dịch vụ push và đồng bộ registration lên backend.
- Nhận notification ở các trạng thái app được platform/SDK hỗ trợ.
- Hiển thị foreground theo policy không gây notification trùng.
- Chạm notification và mở route sau auth/authorization.
- Dedupe callback/tap delivery trong scope được định nghĩa.
- Đổi account, thu hồi quyền, registration rotation và lỗi gửi.
- Inbox trong app hoặc refresh khi mở app là fallback khi push không tới.

Không triển khai chat realtime, marketing segmentation, critical alerts, VoIP/PushKit, rich media extension hay action mutation trực tiếp trong notification ở bản lab đầu.
Những khả năng đó có semantics, policy và test riêng.
Hoàn thành đường mở nội dung đọc an toàn trước khi thêm “Duyệt ngay” hoặc “Xóa” từ notification.

### 1.4. Invariants không được đánh đổi

```text
Notification data is an untrusted navigation hint.
Backend authorization decides whether current session may read content.
No account A content is rendered under account B.
One accepted open intent does not push duplicate detail screens.
Receiving a notification never performs a destructive business action.
Permission denial does not block ordinary app/inbox use.
Registration tokens and provider credentials are not logged or exposed in UI.
No push delivery or background wake deadline is promised to the user.
```

Một demo chạm mở đúng phiếu chưa chứng minh những invariant này.
Negative cases về B, stale callback, expired payload và duplicate cần evidence riêng.
Điểm rubric hoặc tỷ lệ test pass không bù một lỗi đọc chéo tài khoản.

## 2. Kiến trúc và các mốc cần phân biệt

### 2.1. Hai đường dữ liệu

Push delivery và content authorization là hai đường khác nhau.
Provider gửi hint tới installation; app dùng session hiện tại gọi backend để lấy nội dung.
Registration biết một điểm nhận tin, không thay quyền đọc một phiếu.

```mermaid
flowchart TD
    Event["Business event"] --> Sender["Trusted server sender"]
    Sender --> Provider["FCM / APNs"]
    Provider --> OS["OS notification delivery"]
    OS --> Tap["User response / app ingress"]
    Tap --> Validate["Validate payload + action"]
    Validate --> Coordinator["Pending open coordinator"]
    Coordinator --> Session["Restore / authenticate session"]
    Session --> API["Authorized content API"]
    API --> Gate["Check owner generation and route intent"]
    Gate --> UI["Native detail navigation"]
    API --> Fallback["Denied / removed / offline fallback"]
```

Trusted sender nằm ở backend hoặc môi trường gửi thử được phép.
Mobile app không chứa APNs provider private key, cloud service-account secret hay credential có quyền gửi tùy ý tới mọi thiết bị.
Client chỉ gửi registration của chính installation tới API đã xác thực theo contract.
Tách sender credential khỏi user/device credential ngay từ bản lab.

### 2.2. Năm milestone không thay thế nhau

| Milestone | Bằng chứng có thể có | Không được suy |
|---|---|---|
| Provider accepted | Response từ FCM/APNs | Device đã nhận |
| Client received | Callback/SDK metric phù hợp | OS đã hiển thị banner |
| Displayed | Platform metric hoặc quan sát thiết bị | Người dùng đã thấy/đọc |
| User interacted | Notification response callback | Content đã được authorize/open |
| Content opened | Coordinator xác nhận route và data hợp lệ | Người dùng đã hoàn tất công việc |

Không gọi HTTP success từ sender là “đã gửi tới người dùng thành công” nếu report muốn nói opened.
Không dùng notification display như ACK nghiệp vụ.
Một notification có thể bị người dùng tắt channel, bị delay, bị thay thế hoặc hết hạn mà backend data vẫn tồn tại.
Inbox/normal navigation phải cho phép người dùng tìm nội dung mà không phụ thuộc push.

### 2.3. Các thành phần trong app

| Thành phần | Trách nhiệm |
|---|---|
| Permission controller | Xin/đọc settings theo native platform |
| Registration adapter | Nhận token/registration mới từ SDK |
| Registration synchronizer | Bind/unbind với backend theo session/installation |
| Notification ingress | Chuyển native callback thành typed event |
| Payload decoder | Validate schema, route, IDs, expiry và limits |
| Open coordinator | Chờ readiness, auth, dedupe và điều khiển intent lifecycle |
| Content gateway | Fetch bằng session hiện tại; map denied/not found/offline |
| Native navigator | Thực hiện route trên UI owner/scene phù hợp |
| Diagnostics | Ghi milestones/codes an toàn, không raw payload |

Không để service nhận push trực tiếp gọi NavController hoặc tìm global UIViewController.
Service/delegate có thể chạy trước UI host hoặc ở background.
Nó nên enqueue một intent value đã kiểm sơ bộ; coordinator quyết định khi nào có thể điều hướng.
Điều này cũng làm cold/warm paths dùng cùng contract.

## 3. Payload contract nhỏ và có allowlist

### 3.1. Payload logic độc lập envelope provider

Dự án định nghĩa phần data riêng:

```json
{
  "schema": "1",
  "event_id": "EV-101",
  "route_type": "work_item",
  "resource_id": "FD-101",
  "audience_hint": "ACCOUNT-A",
  "issued_at": "2030-06-01T08:00:00Z",
  "expires_at": "2030-06-01T08:30:00Z"
}
```

Đây là logical payload fixture, không phải một request hoàn chỉnh dùng chung nguyên dạng cho FCM/APNs.
Mỗi provider có envelope, reserved keys, data type và delivery settings riêng.
Adapter server map logical fields vào envelope đúng SDK/version, còn client decoder đọc schema của app.
Không nhét bearer token, signed URL dài hạn, full phiếu hoặc quyền `can_read=true` vào data.

### 3.2. Tránh arbitrary URL

Payload không được yêu cầu app mở bất kỳ URL hoặc class name do sender truyền.
Route allowlist map `work_item` tới một destination nội bộ cố định.
`resource_id` được validate theo grammar và encode đúng khi dùng làm path segment của API.
Không ghép trực tiếp URL rồi đưa vào WebView với session token.

Nếu sản phẩm cần web route, thiết kế riêng host/scheme/path allowlist, external browser policy và authorization.
Một URL bắt đầu bằng tên miền hợp lệ nhưng có userinfo, redirect hoặc encoding lắt léo vẫn có thể khác origin dự kiến.
Bản lab tránh complexity đó bằng typed route và opaque ID.
Payload chỉ nói “người dùng có thể muốn mở FD-101”, không nói FD-101 an toàn để render ngay.

### 3.3. Decoder Kotlin khái niệm

```kotlin
data class PushOpenTarget(
    val eventId: String,
    val resourceId: String,
    val audienceHint: String?,
    val expiresAtEpochMillis: Long
)

sealed interface TargetDecodeResult {
    data class Valid(val target: PushOpenTarget) : TargetDecodeResult
    data class Rejected(val code: String) : TargetDecodeResult
}

fun decodeTarget(
    data: Map<String, String>,
    nowEpochMillis: Long,
    parseInstant: (String) -> Long?
): TargetDecodeResult {
    if (data["schema"] != "1") {
        return TargetDecodeResult.Rejected("UNSUPPORTED_SCHEMA")
    }
    if (data["route_type"] != "work_item") {
        return TargetDecodeResult.Rejected("UNSUPPORTED_ROUTE")
    }
    val eventId = data["event_id"]
    val resourceId = data["resource_id"]
    if (eventId == null || !eventId.matches(Regex("[A-Z0-9-]{1,80}"))) {
        return TargetDecodeResult.Rejected("INVALID_EVENT_ID")
    }
    if (resourceId == null ||
        !resourceId.matches(Regex("FD-[0-9]{1,12}"))) {
        return TargetDecodeResult.Rejected("INVALID_RESOURCE_ID")
    }
    val expires = data["expires_at"]?.let(parseInstant)
        ?: return TargetDecodeResult.Rejected("INVALID_EXPIRY")
    if (expires <= nowEpochMillis) {
        return TargetDecodeResult.Rejected("EXPIRED")
    }
    return TargetDecodeResult.Valid(
        PushOpenTarget(eventId, resourceId, data["audience_hint"], expires)
    )
}
```

Code tập trung schema/route/ID/expiry; production cần kiểm tổng payload size, field lengths, audience grammar, issued/expiry relation, clock policy và parser strict theo contract.
`parseInstant` inject để test không phụ thuộc wall clock thực.
Không tự dùng local clock làm authority cho quyền truy cập; expiry client chỉ là UX/replay policy, backend vẫn authorize.
Nếu clock lệch đáng kể, có thể cần server resolution/fallback thay vì kết luận dữ liệu riêng được phép mở.

### 3.4. Action identifier cũng là input

Tap mặc định, dismiss và custom action khác nhau.
Chỉ action được allowlist mới tạo open intent.
Dismiss không tự được coi là “đã đọc”; một custom destructive action không được map mặc định sang open hoặc execute.

```text
default tap -> validate target -> open coordinator
in-app banner tap -> same coordinator
dismiss -> optional aggregate metric, no navigation
unknown custom action -> reject/ignore safely with code
```

Nếu sau này thêm “Mark complete”, cần authenticated mutation, confirmation/policy, idempotency và account isolation riêng.
Không thực thi từ raw action string bằng reflection hoặc một map arbitrary command.
Giữ bản lab đọc nội dung để giảm side effect và làm security boundary rõ.

### 3.5. TTL provider và expiry app khác nhau

TTL/collapse của provider điều khiển delivery theo cơ chế dịch vụ.
`expires_at` trong payload là policy app khi xử lý hint đã đến hoặc notification còn trong tray lâu.
Dùng cả hai đúng mục đích, không coi provider đã hết TTL nghĩa mọi notification đã hiển thị tự biến mất theo đúng thời điểm app muốn.

Một notification cũ có thể vẫn được tap sau khi nội dung đổi hoặc bị xóa.
Coordinator fetch canonical content và xử lý missing/denied.
Không render snapshot nhạy cảm từ payload chỉ vì nó từng được server tạo khi user còn quyền.
Quyền là trạng thái cần kiểm tại thời điểm truy cập.
## 4. Registration, token và tài khoản

### 4.1. Chốt đường SDK trước khi triển khai

Tài liệu FCM được đối chiếu khi soạn đang mô tả cả đường legacy registration token và hướng registration theo Firebase Installation ID, cùng thay đổi AndroidConfig/callback mới.
Các pattern cũ và mới có thể cùng được hỗ trợ trong thời gian chuyển tiếp, nhưng project phải chọn đúng SDK/server API và ghi rõ trong integration record.
Không ghép callback legacy với envelope mới theo suy đoán.
[FCM — Registration management](https://firebase.google.com/docs/cloud-messaging/manage-tokens)

Các snippet Android dưới đây dùng **shape legacy token callback** để minh họa boundary, không là hướng dẫn chọn API mới nhất.
Nếu project dùng registration/FID hoặc AndroidConfigV2, thay adapter theo docs đúng version và giữ các contract app về bind/unbind/auth/dedupe.
Những invariant đó không phụ thuộc tên callback của provider.
Đây là lý do architecture dùng `PushRegistration` trung lập thay vì để mọi layer phụ thuộc raw token API.

### 4.2. Model registration tối thiểu

```text
PushRegistration:
  provider
  providerRegistrationValue
  installationId owned by app/backend contract
  appId / environment
  platform
  registrationRevision or update generation

Server binding:
  authenticated account
  installation
  current registration
  opted-in preferences
  last refreshed timestamp
  active/revoked state
```

Provider registration value có thể là token hoặc identifier theo cơ chế đang dùng.
Nó là địa chỉ/handle nhận push của app instance, không là user ID hay bằng chứng user đăng nhập.
Một user có nhiều devices; một device có thể lần lượt dùng nhiều accounts.
Backend phải lưu quan hệ này có policy, không chỉ một field `user.pushToken` bị ghi đè mỗi lần login thiết bị mới.

### 4.3. Endpoint bind lấy actor từ credential

Ví dụ contract API của lab:

```text
PUT /me/push-installations/{installationId}
Authorization: user session credential
Body:
  provider, registrationValue, appEnvironment,
  registrationRevision, notificationPreferences

DELETE /me/push-installations/{installationId}/binding
Authorization: session being unbound or a scoped revocation mechanism
```

Server derive account từ credential đã xác minh, không tin body `accountId` để bind một registration cho user tùy ý.
Validate app/environment và installation ownership theo design của hệ thống.
RegistrationValue phải được bảo vệ trong storage/logs vì nó liên quan khả năng nhắm tới app instance.
Provider sender keys ở server, không đưa vào app để client tự gửi thử production.

### 4.4. Rotation và thứ tự cập nhật

Registration có thể đổi, app reinstall/restore có thể tạo installation mới và callbacks có thể tới khi chưa login.
Registration synchronizer nên giữ latest observation trong scope thích hợp và bind khi session hợp lệ.
Không gắn token mới vào account đang current tại một callback trễ nếu callback thuộc request/session cũ mà không kiểm generation.

```text
T0: A/G12 begins bind registration V1.
T1: SDK produces V2; local registration revision becomes 2.
T2: A logs out; binding A is invalidated/revoked by policy.
T3: B/G13 logs in.
T4: delayed completion of A/V1 arrives.
Expected:
  no overwrite of B/V2 state; A binding is not resurrected.
```

Server có thể dùng revision/updated-at/conditional write theo contract để tránh old registration update ghi đè new.
Client rechecks generation tại apply point.
Không chỉ thay raw token field global rồi để mọi in-flight request đọc current account khi trả về.

### 4.5. Logout cần nhiều lớp, không chỉ xóa token local

Logout nên dừng account-scoped subscriptions, xóa pending navigation của phiên cũ và yêu cầu backend unbind/revoke binding theo policy.
Notification đã ở tray có thể vẫn còn, và push đang bay có thể tới sau revoke.
Vì vậy tap path vẫn cần account/authorization checks; unbind không thay chúng.

Nếu offline logout, app có thể cần revocation intent bền hoặc server binding expiry/reconciliation tùy thiết kế.
Không dùng session B để thực hiện một request “của A” mà server hiểu nhầm actor.
Có thể thiết kế installation-scoped revocation credential giới hạn, nhưng phải được server quy định rõ.
Lab không coi delete local token là đã chắc mọi provider/server ngừng gửi ngay.

### 4.6. APNs token và môi trường

Apple yêu cầu app đăng ký với APNs và chuyển token hiện tại tới provider server; token gắn với app/device và có thể thay đổi.
Tài liệu khuyên lấy token từ hệ thống khi launch thay vì dùng một token cache như nguồn sự thật.
Cấu hình Push Notifications capability/entitlement và môi trường gửi phải khớp artifact.
[Apple — Registering your app with APNs](https://developer.apple.com/documentation/usernotifications/registering-your-app-with-apns)

Không trộn sandbox token với production sender environment trong test record.
Nếu dùng FCM làm trung gian trên iOS, phân biệt APNs token và registration của FCM theo adapter/version; không gửi nhầm loại vào endpoint backend.
Ghi providerKind và environment để server không phải đoán từ độ dài string.
Không log raw token để phân biệt hai loại; dùng diagnostic fingerprint phù hợp policy trong môi trường test.

### 4.7. Token cleanup không là authorization cleanup đầy đủ

Provider có thể báo registration không còn hợp lệ; backend cần xử lý kết quả gửi và loại binding cũ theo contract.
Không retry vô hạn cùng registration đã bị xác định invalid.
Đối với transient sender failure, retry policy khác invalid destination; phân loại response theo provider docs đúng version.

Dù binding còn active, content API vẫn kiểm ACL.
Dù binding đã bị xóa, app vẫn xử lý notification đã hiển thị bằng gate hiện tại.
Mô hình nhiều lớp này giảm tác động của race mà không giả hệ phân tán có thể thu hồi mọi message đang bay.

## 5. Quyền hiển thị và trải nghiệm khi từ chối

### 5.1. Permission không đồng nghĩa registration

Có registration không có nghĩa user cho phép banner/sound/badge.
User cho phép hiển thị cũng không chứng minh provider đã có destination mới nhất.
Backend binding, OS settings và in-app preferences là các state riêng.

| State | Owner |
|---|---|
| User muốn nhận cập nhật loại công việc | App preference/backend policy |
| OS cho phép notification interaction nào | Hệ điều hành/user settings |
| Registration hiện tại | Provider SDK/native registration |
| Binding account-installation | Backend đã xác thực |
| Notification có thể gửi cho event này | Server business/recipient policy |

UI nên thể hiện đúng những state cần thiết mà không ép user cấp quyền để dùng chức năng thường.
Nếu từ chối, inbox và mở nội dung từ app vẫn hoạt động.
Không mở prompt liên tục sau mỗi app launch hoặc mỗi lần provider callback.

### 5.2. Android permission và channel

Android 13/API 33 trở lên có runtime permission POST_NOTIFICATIONS cho notification không thuộc miễn trừ.
Thời điểm và một số hành vi prompt phụ thuộc target SDK; kiểm đúng target/build của project.
Manifest declaration không tự là user grant.
[Android — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission)

Với API có notification channels, tạo channel có meaning ổn định như “Cập nhật công việc”, importance theo UX thật.
User có thể tắt riêng channel hoặc toàn app; app không tự đổi channel ID mỗi lần bị tắt để vượt lựa chọn của user.
Permission controller kiểm trạng thái và hướng dẫn Settings khi phù hợp, không tự gọi prompt từ background service.
Một channel tồn tại không chứng minh notification đã hiển thị.

### 5.3. iOS authorization theo ngữ cảnh

UNUserNotificationCenter cho phép hỏi authorization cho alert/sound/badge và đọc notification settings.
Nên xin khi người dùng hiểu lợi ích, ví dụ sau khi bật “Nhận cập nhật công việc”.
User có thể thay settings sau đó, nên không coi lần grant ban đầu là chân lý vĩnh viễn.
[Apple — Asking permission to use notifications](https://developer.apple.com/documentation/usernotifications/asking-permission-to-use-notifications)

```swift
// Shape minh họa trong native UI flow, cần deployment/toolchain phù hợp.
func requestWorkUpdateNotifications() async throws -> Bool {
    let center = UNUserNotificationCenter.current()
    return try await center.requestAuthorization(
        options: [.alert, .sound, .badge]
    )
}
```

Snippet không register APNs hoặc bind backend; đó là các bước khác.
Nếu app chọn provisional authorization, phải thiết kế quiet-delivery UX và settings states riêng theo docs, không gộp nó với full alerts.
Lab cơ sở dùng explicit consent để acceptance rõ, không dùng provisional để né giải thích cho user.

### 5.4. Lock-screen privacy là product requirement

Payload alert mặc định của lab là chung: “Có cập nhật công việc”, không kèm title nhạy cảm, tên khách hàng hoặc chi tiết phiếu.
OS preview settings có thể thay cách hiển thị, nhưng app vẫn phải giảm dữ liệu ngay từ payload.
Không dựa vào việc user chắc chắn đã tắt preview để gửi nội dung riêng tư đầy đủ.

Nếu sản phẩm cần richer text, phân loại dữ liệu và policy rõ, test lock screen/shared device/account switch.
Notification cũ của A có thể còn trên thiết bị B đang dùng; generic text giảm rò rỉ trước khi tap gate chạy.
Khi logout, app có thể dọn notification đã biết thuộc phiên theo API/policy, nhưng không coi việc dọn đó là bảo đảm tuyệt đối với message đang bay.

## 6. Android: ingress từ service và notification tap

### 6.1. Chọn semantics nhận message theo version

Với legacy AndroidConfig v1, notification messages ở background có thể do hệ thống hiển thị; notification+data tap đưa data vào launcher intent, còn foreground/data paths có callback khác.
Tài liệu FCM hiện cũng mô tả AndroidConfigV2 với callback/delivery behavior khác.
Project phải ghi rõ đường dùng và test theo matrix của version đó.
[FCM — Receive messages in Android apps](https://firebase.google.com/docs/cloud-messaging/android/receive-messages)

Không ghi một bảng foreground/background chung cho mọi SDK rồi copy service code cũ vào API mới.
Các snippet sau chỉ minh họa legacy callback và app-owned tap ingress.
Architecture app không phụ thuộc chính xác tên callback: adapter nhận data, decoder tạo typed target và coordinator xử lý interaction.

### 6.2. Service legacy không trực tiếp navigate

```kotlin
// Shape legacy FCM token/message callbacks; adapt to pinned SDK/API.
class FieldDeskMessagingService : FirebaseMessagingService() {
    override fun onNewToken(token: String) {
        registrationIngress.onObserved(
            provider = "FCM_LEGACY_TOKEN",
            registrationValue = token
        )
    }

    override fun onMessageReceived(message: RemoteMessage) {
        notificationIngress.onMessageData(message.data)
    }
}
```

`registrationIngress` và `notificationIngress` là dependencies do app cung cấp, không phải globals bắt buộc của Firebase.
Code chưa có DI/manifest/imports và không phải project build-ready.
Message ingress có thể update inbox/schedule fetch hoặc tạo notification theo selected delivery path; nó không push route khi user chưa tương tác.
Không log `message.data` hoặc token raw trong callback.

### 6.3. Callback time budget và work dài

Service callback không phải nơi làm mọi network fetch, decode ảnh hoặc chờ login.
Giữ xử lý ngắn: validate sơ bộ, ghi một hint/intent cần thiết và chuyển công việc dài sang cơ chế hợp lệ của platform khi requirement cần.
Background work có thể bị defer; app không hứa notification data đã sync chỉ vì callback được gọi.

Nếu app tự hiển thị notification từ data path, cần kiểm permission/channel và tránh cạnh tranh với auto-display của provider path khác.
Không để cùng event vừa system tray auto-display vừa local notify tạo hai card.
Chọn một presentation owner theo loại message/version và ghi vào test plan.

### 6.4. Explicit PendingIntent cho app-owned notification

```kotlin
// Skeleton Android notification tap. resourceId is validated before this.
fun openIntent(context: Context, eventId: String): Intent =
    Intent(context, MainActivity::class.java).apply {
        action = "com.example.fielddesk.OPEN_NOTIFICATION"
        data = Uri.parse("fielddesk-internal://notification/$eventId")
        putExtra("event_id", eventId)
    }

fun contentPendingIntent(
    context: Context,
    eventId: String
): PendingIntent = PendingIntent.getActivity(
    context,
    0,
    openIntent(context, eventId),
    PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
)
```

Ví dụ đưa event ID vào identity data URI để các PendingIntent khác event không chỉ khác extras.
Extras không phải toàn bộ tiêu chí matching PendingIntent; chỉ dùng requestCode 0 và thay extras có thể khiến tap card cũ mở event mới nếu identity bị trùng.
Dùng explicit component, immutable khi không cần mutable capability, validate event ID và không để untrusted payload tùy ý đổi Intent target/flags.
Event record/target có thể được resolve từ inbox registry hoặc data đã validate theo design; example không bảo đảm record còn sau process death nếu chưa có lưu trữ phù hợp.

### 6.5. Back stack theo kiến trúc app

Notification mở detail cần back behavior hợp lý: Back về danh sách/inbox hoặc stack đã được xác định, không thoát bất ngờ hay tạo nhiều Home.
Android docs phân biệt regular activity và notification-only special activity, và mô tả TaskStackBuilder cho activity hierarchy.
Single-activity navigation cần policy tương đương trong navigator của app thay vì sao chép task flags tùy tiện.
[Android — Start an Activity from a Notification](https://developer.android.com/develop/ui/views/notifications/navigation)

Không thêm CLEAR_TASK cho mọi notification chỉ để tránh duplicate; nó có thể phá công việc người dùng đang làm.
Không chọn singleTask/singleTop theo thử mò mà chưa test cold/warm/multiple notifications.
Navigator/coordinator dedupe logical open; launch mode chỉ là một phần native behavior.

### 6.6. Cold và warm intent cùng ingress

```kotlin
// Pseudocode in the Activity; exact lifecycle/navigation setup is app-owned.
fun handleNotificationIntent(intent: Intent?) {
    val parsed = activityIntentDecoder.decode(intent)
    if (parsed != null) {
        openIngress.accept(parsed)
    }
}

// onCreate -> handleNotificationIntent(intent)
// onNewIntent -> setIntent(newIntent), then handleNotificationIntent(newIntent)
```

Decoder không tin exported entry point chỉ vì route trông internal.
Nếu Activity có thể nhận external intents, validate action/data/extras như input ngoài app.
Cold path có thể chạy trước session restore/nav host; ingress enqueue, không navigate ngay.
Warm path phải đi cùng coordinator để không tạo branch thiếu auth hoặc dedupe.
## 7. iOS: APNs registration và notification response

### 7.1. Cấu hình artifact và delegate sớm

App cần Push Notifications capability/entitlement đúng App ID và môi trường.
UNUserNotificationCenter delegate phải được thiết lập đủ sớm trong bootstrap để nhận response theo cấu hình app.
SwiftUI app có thể dùng app delegate adaptor hoặc composition phù hợp; không tạo delegate mới mỗi lần view render.

Không dùng một singleton view model để thay native notification delegate nếu lifecycle của nó chưa sẵn lúc launch.
Delegate chuyển input thành value cho ingress; scene coordinator thực hiện UI sau readiness.
Nếu app hỗ trợ nhiều scenes, policy chọn scene phải rõ thay vì lấy “window đầu tiên” ngẫu nhiên.

### 7.2. APNs registration callback

```swift
// Skeleton AppDelegate; dependencies/bootstrap are omitted.
func application(
    _ application: UIApplication,
    didRegisterForRemoteNotificationsWithDeviceToken deviceToken: Data
) {
    registrationIngress.observedAPNsToken(deviceToken)
}

func application(
    _ application: UIApplication,
    didFailToRegisterForRemoteNotificationsWithError error: Error
) {
    registrationIngress.registrationFailed(
        safeCode: classifyRegistrationError(error)
    )
}
```

`registrationIngress` convert token representation theo contract backend và không log raw Data.
Nếu dùng provider intermediary, adapter xử lý mapping SDK cần thiết theo docs phiên bản đó.
Registration failure không có nghĩa user denied alert permission; có thể do network, APNs hoặc entitlement.
UI/settings và diagnostics phải giữ distinction này.

### 7.3. Response delegate chỉ enqueue intent

```swift
// Skeleton; decodeAndEnqueue is bounded and does not await full content fetch.
func userNotificationCenter(
    _ center: UNUserNotificationCenter,
    didReceive response: UNNotificationResponse,
    withCompletionHandler completionHandler: @escaping () -> Void
) {
    defer { completionHandler() }
    guard response.actionIdentifier ==
            UNNotificationDefaultActionIdentifier else { return }
    let userInfo = response.notification.request.content.userInfo
    notificationIngress.decodeAndEnqueue(userInfo: userInfo)
}
```

Delegate phải gọi completion handler đúng theo contract; không giữ nó chờ user login hoặc network fetch dài.
Sau enqueue, coordinator có owner rõ tiếp tục khi scene/nav host sẵn sàng.
Nếu enqueue cần persistence, thiết kế bounded operation/ownership phù hợp, không fire-and-forget mất input rồi completion.
Không force-cast mọi field như dữ liệu chắc chắn đúng.
[Apple — Handling notifications and related actions](https://developer.apple.com/documentation/usernotifications/handling-notifications-and-notification-related-actions)

### 7.4. Foreground presentation không tự navigate

Khi notification đến foreground, delegate có thể chọn banner/sound hoặc in-app update theo policy.
Nếu người dùng đang xem đúng FD-101, app có thể refresh canonical state hoặc hiện “Có cập nhật” nhẹ, không tự đẩy detail mới.
Nếu đang soạn nội dung khác, không cướp navigation chỉ vì push tới.

```text
Foreground receipt:
  validate event -> update inbox/hint
  choose one presentation owner
  do not treat receipt as user open intent

User taps banner/in-app item:
  feed same open coordinator
```

`willPresent` completion xác định presentation options theo SDK/OS, không chứng minh user đã thấy thông báo.
Focus, Summary, user settings và platform behavior có thể ảnh hưởng trải nghiệm.
Test presentation và tap separately, ghi exact settings cần cho test.

### 7.5. Scene selection và route readiness

Một notification tap có thể làm app active hoặc tạo context UI mới tùy cấu hình.
Dự án lab chọn policy: dùng foreground scene phù hợp nếu có; nếu không, chờ scene bootstrap rồi giao intent một lần.
Không broadcast cùng open intent tới mọi scene.

Scene coordinator giữ selection/navigation path của riêng nó.
App-level ingress giữ pending intent chưa được assign; khi assign cần ownership transfer rõ để hai scenes không cùng claim.
Nếu scene đóng trước mở thành công, policy có thể trả intent về pending hoặc kết thúc với user-visible fallback, nhưng không tự tạo hai route.
State machine ở phần sau giúp ghi các transition này.

## 8. Open coordinator: readiness, auth và authorization

### 8.1. Một hàng đợi có policy rõ

Cold launch có thể chưa restore session, chưa mở database inbox và chưa có nav host.
Coordinator cần chờ những prerequisite thật sự cần, có timeout/fallback và không giữ toàn bộ payload tùy ý.
Lab chọn pending queue bounded cho open intents, với policy thay intent mới nhất nếu user chủ động tap một notification khác trước khi route cũ mở.

Policy này phải được công bố và test.
Một sản phẩm khác có thể muốn FIFO nhiều taps, nhưng phải xử lý UX để không đẩy hàng loạt màn sau login.
Không dùng unbounded queue chỉ vì callback có thể đến nhiều lần.
Dedupe cùng event/action khác với bỏ intent mới cho resource khác.

### 8.2. State machine cho một open intent

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Rejected: schema/action/expiry invalid
    Received --> PendingReady: valid target
    PendingReady --> PendingLogin: no session
    PendingReady --> Resolving: session and UI ready
    PendingLogin --> Resolving: login accepted, generation captured
    PendingLogin --> Cancelled: user cancels login
    Resolving --> Opened: authorized resource + current intent
    Resolving --> Denied: backend denies
    Resolving --> Missing: removed/not found per API policy
    Resolving --> PendingRetry: offline/transient, user intent kept by policy
    Resolving --> Cancelled: owner/account/scene changes
    PendingRetry --> Resolving: user retries while still valid
```

State Opened chỉ được ghi sau navigator nhận route hợp lệ theo contract, không ngay khi tap callback tới.
Một denied/missing fallback không render payload content như thay thế.
Cancelled vì login hủy khác với rejected malformed payload; diagnostics nên giữ reason code mà không lộ nội dung.
PendingRetry có expiry và owner, không là một link chờ vô thời hạn tới account khác.

### 8.3. Session ticket và open generation

```kotlin
data class SessionTicket(
    val accountId: String,
    val generation: Long
)

data class OpenAttempt(
    val eventId: String,
    val resourceId: String,
    val session: SessionTicket,
    val openGeneration: Long,
    val sceneId: String
)
```

Attempt capture identity tại thời điểm resolve.
Sau fetch, compare-and-apply ở UI state owner kiểm session generation, active openGeneration và scene assignment còn current.
Một check trước await không đủ vì account/intent có thể đổi trong lúc network chờ hoặc UI delivery queued.
Không dùng `currentAccount` mutable lúc callback để quyết định owner của response cũ.

### 8.4. Authorization fetch là gate thực

```text
User taps EV-101 -> target FD-101.
Current authenticated session A:
  GET authorized content endpoint -> server returns FD-101 rev7.
  coordinator verifies response belongs to requested resource.
  current session/open generation still match -> navigate.

Current authenticated session B:
  server denies FD-101 or returns hidden-not-found per contract.
  no A cache/body is rendered under B.
```

Server xác minh credential và ACL cho mỗi request; body account/audience hint không thay actor.
Nếu API dùng 404 để không tiết lộ existence, UI hiển thị fallback thống nhất theo contract.
Không gọi một endpoint public chỉ vì payload đã gửi đúng registration trước đó.
Push có thể cũ hoặc bị replay; quyền có thể thay đổi sau lúc event tạo.

### 8.5. Account mismatch UX không tự đổi phiên

Audience hint A có thể giúp phát hiện message có vẻ dành cho account khác.
Nó không đủ để authorize hoặc buộc switch.
App có thể nói “Thông báo này cần tài khoản phù hợp” và cho user chọn đăng nhập theo policy, nhưng không mở dữ liệu A sau khi user đã login B.

Khi account đổi, xóa pending target của phiên cũ hoặc yêu cầu user tạo intent mới có xác nhận rõ.
Không giữ một pending EV-101 vô thời hạn rồi mở bất ngờ khi A login nhiều ngày sau.
Nếu policy cho giữ qua login trong cùng intent, bound expiry và generation transition phải được định nghĩa.
Hủy login giữ màn công khai, không coi đó là lỗi network cần retry.

### 8.6. Offline và cache có authorization context

Nếu offline sau tap, app có thể giữ pending retry hoặc mở cache chỉ khi policy cho phép và cache thuộc đúng account, còn phù hợp quyền/độ mới đã xác định.
Lab cơ sở chọn hiển thị màn “Chưa tải được nội dung” với Retry và Inbox, không render payload body.
Điều đó giúp kiểm gate rõ khi chưa có online authorization.

Sản phẩm offline-first có thể có entitlement/cache policy khác, nhưng phải được thiết kế riêng.
Không dùng cache FD-101 của A dưới B chỉ vì resource ID giống.
Không báo “không có quyền” nếu thực ra chỉ không có mạng; hai trạng thái có hành động khác.
Khi reconnect, retry cùng intent còn hợp lệ, kiểm session lại và không tự mở nếu user đã rời flow.

## 9. Dedupe và replay: đúng identity, đúng thời điểm

### 9.1. Dedupe ở nhiều lớp có meaning khác

| Lớp | Key ví dụ | Mục tiêu |
|---|---|---|
| Sender event | Business event/recipient | Không tạo nhiều event vô ý |
| Provider collapse | Collapse key/topic theo provider | Giảm delivery thừa theo semantics dịch vụ |
| Notification card | Notification ID/tag/thread | Thay/update card đúng mục đích |
| Tap ingress | Event ID + action + interaction scope | Không enqueue cùng response hai lần |
| Navigation | Account + resource + active route | Không push detail trùng |
| Business mutation | Operation idempotency key | Ngăn side effect trùng, ngoài scope open-only lab |

Không dùng một global set eventId để giải tất cả.
Nếu mark event consumed lúc receive, user tap sau đó có thể bị bỏ mất.
Nếu mark opened trước auth rồi login bị hủy, user tap lại có thể không còn đường mở.
Dedupe state phải gắn milestone và retry policy.

### 9.2. Pending, resolving và opened

Một ledger nhỏ trong coordinator có thể ghi:

```text
pending(event, action): queued or waiting readiness/login
resolving(event, attempt): content fetch in progress
opened(event, account, resource): navigation accepted
terminal-rejected(event, reason): schema/expiry/action invalid
```

Duplicate khi pending/resolving có thể coalesce vào cùng intent.
Duplicate khi opened có thể focus/refresh route đang mở thay vì push route mới.
Một retry sau transient failure không nhất thiết bị cấm như duplicate; nó cần owner/expiry check và một attempt mới của cùng intent.
Không lưu raw payload không giới hạn chỉ để dedupe lâu dài.

### 9.3. Hai notification khác nhau cùng resource

EV-101 và EV-102 có thể cùng trỏ FD-101 vì hai cập nhật khác nhau.
Không nên bỏ EV-102 ở sender chỉ vì resource giống nếu event semantics khác.
Ở navigation, nếu FD-101 đang mở, app có thể refresh/focus thay vì push detail thứ hai.

Dedupe event và route reuse là hai quyết định khác nhau.
Nếu user đang chỉnh draft, refresh không được ghi đè phần chưa lưu; UI cần banner/conflict policy phù hợp.
Bản lab chỉ mở read detail nên tránh side effect edit, nhưng vẫn ghi source revision khi fetch để thấy cập nhật.
Không coi open notification là xác nhận user đã đọc mọi revision về sau.

### 9.4. Notification cũ và replay

Một payload đúng schema có thể bị tap lại sau nhiều giờ.
Expiry app, canonical content fetch và session gate cùng giảm rủi ro.
Nếu expired, app có thể dẫn tới inbox hiện tại với thông báo nhẹ, không mở target cũ tự động.

Dedupe ledger có retention giới hạn theo product needs.
Không giữ mọi event ID vĩnh viễn trong memory/database.
Nếu app restart mất ledger in-memory, route coordinator vẫn phải tránh duplicate trong launch delivery hiện tại và authorize lại.
Nếu cần dedupe qua process restart, lưu marker nhỏ có scope/expiry và migration policy phù hợp; không dạy lại whole database trong bài này.

### 9.5. Đồng bộ không dựa vào push như event log bền

Push có thể bị delay, collapse hoặc không tới.
Dùng nó như hint để refresh inbox/content, không là nguồn sự thật duy nhất của mọi thay đổi.
Khi app foreground hoặc user refresh, query backend bằng protocol phù hợp để lấy trạng thái canonical.

Không advance sync cursor chỉ từ event ID của push nếu backend không định nghĩa đó là cursor.
Không xóa pending business operation vì nhận một notification “updated”.
Open intent và offline outbox có lifecycle khác nhau.
Dự án push cần giữ invariant dữ liệu hiện hữu, không làm notification trở thành một đường ghi ngầm.
## 10. Triển khai coordinator ở mức có thể kiểm thử

### 10.1. Tách reducer thuần và effects

Một reducer thuần nhận state/event rồi tạo state mới và effect cần thực hiện.
Native shell thực hiện login/fetch/navigation, sau đó gửi result lại cùng attempt identity.
Cách này giúp tạo cold-launch và race tests mà không cần gửi push thật cho mỗi lần chạy.

```kotlin
sealed interface OpenEvent {
    data class TargetAccepted(val target: PushOpenTarget) : OpenEvent
    data object UiReady : OpenEvent
    data class SessionReady(val ticket: SessionTicket?) : OpenEvent
    data object LoginCancelled : OpenEvent
    data class ContentResolved(
        val attempt: OpenAttempt,
        val outcome: ContentOutcome
    ) : OpenEvent
    data object OwnerInvalidated : OpenEvent
}

sealed interface ContentOutcome {
    data class Allowed(val resourceId: String, val revision: Long) : ContentOutcome
    data object Denied : ContentOutcome
    data object Missing : ContentOutcome
    data object TemporarilyUnavailable : ContentOutcome
}
```

Đây là model sketch, không bao trọn mọi field hoặc implementation reducer.
Không đưa Context, UIViewController, token hay HTTP response vào event common.
Nếu dùng native Kotlin và Swift riêng, cùng contract/test vectors có thể được triển khai hai lần và so business outputs.
Nếu chọn KMP, reducer có thể common còn native callbacks/navigation vẫn native.

### 10.2. Effect contract

```text
EnsureLogin(intentId)
ResolveContent(attempt)
NavigateToDetail(attempt, authorizedSnapshot)
ShowFallback(intentId, safeReason)
CancelResolve(attemptId)
RecordMilestone(eventId, code)
```

Effect không tự có quyền mutate state sau khi await.
Kết quả resolve mang attempt trở lại reducer/UI owner để so generation.
Navigator nhận typed destination và data đã xác minh, không raw URL tùy ý.
Milestone logging không chứa full payload/token.

### 10.3. Compare-and-apply sketch

```kotlin
// Pseudocode: execute in the coordinator's serialized state owner.
fun applyResolved(
    active: OpenAttempt?,
    currentSession: SessionTicket?,
    resultAttempt: OpenAttempt,
    outcome: ContentOutcome
): ResolutionDecision {
    if (active != resultAttempt || currentSession != resultAttempt.session) {
        return ResolutionDecision.DropStale
    }
    return when (outcome) {
        is ContentOutcome.Allowed -> {
            if (outcome.resourceId != resultAttempt.resourceId) {
                ResolutionDecision.ProtocolFailure
            } else {
                ResolutionDecision.Open(
                    resultAttempt.resourceId,
                    outcome.revision
                )
            }
        }
        ContentOutcome.Denied -> ResolutionDecision.ShowDenied
        ContentOutcome.Missing -> ResolutionDecision.ShowMissing
        ContentOutcome.TemporarilyUnavailable -> ResolutionDecision.ShowRetry
    }
}
```

`ResolutionDecision` là domain result cần định nghĩa trong project.
So equality active/resultAttempt ở đây minh họa identity; production có thể so explicit attempt ID/generation để tránh object identity nhầm.
Nếu UI delivery được dispatch thêm sau quyết định, state owner cuối vẫn cần kiểm intent còn current tại apply point.
Không giữ lock qua navigator hoặc callback ngoại lai có thể reenter coordinator.

### 10.4. Latest-intent policy phải xử lý cancel cũ

Lab chọn tap mới thay open intent chưa mở.
Khi EV-202 tới trong lúc EV-101 resolving, coordinator tăng openGeneration và yêu cầu cancel attempt cũ best-effort.
Response EV-101 trễ bị drop dù network cancel không ngừng server response.

Nếu EV-101 đã mở, tap EV-202 là intent mới hợp lệ, không bị ledger “đã mở một lần” chặn mọi navigation.
Nếu hai taps cùng EV-101 tới trong lúc resolving, coalesce để chỉ một fetch/open.
Nếu cùng resource đang ở detail, navigator focus/update theo policy thay vì push duplicate.
Những quy tắc này cần được viết thành assertions, không chỉ dựa launchMode.

### 10.5. Pending intent persistence có giới hạn

Nếu muốn tiếp tục tap sau app bị kill trong login, có thể lưu target nhỏ gồm schema, event/resource IDs, expiry và intent state phù hợp.
Không persist raw credential hoặc full notification body.
Khi restore, revalidate expiry/session và hỏi lại user theo UX nếu context không còn phù hợp.

Không coi saved UI state là authorization evidence.
Không để pending target account A được restore rồi tự gán B.
Nếu lab cơ sở chỉ giữ pending in-memory, ghi giới hạn: process death trong login sẽ quay inbox và user có thể tap lại notification còn hợp lệ.
Lựa chọn đó có thể chấp nhận cho scope lab nếu không mất dữ liệu nghiệp vụ và UX được ghi rõ.

## 11. Test harness và môi trường gửi thử

### 11.1. Bắt đầu bằng local ingress tests

Không cần gửi push thật để test parser, auth wait, dedupe hoặc stale response.
Harness gọi cùng ingress bằng payload fixture và điều khiển readiness/session/fetch completion.
Không đưa endpoint test bypass authorization vào release để dễ demo.

Harness cần khả năng:

- Emit valid/malformed/expired payload.
- Emit default tap, dismiss và unknown action.
- Giữ UI/session ở loading rồi cho ready.
- Hoàn tất fetch theo thứ tự tùy chọn.
- Đổi account/scene trước response.
- Đếm fetch, route pushes, fallback và milestone theo event/attempt.

Các fake phải phản ánh contract: B bị denied không phải fake luôn trả Allowed.
Unit fake chỉ chứng minh coordinator xử lý denial, không chứng minh backend thật enforce ACL.
Cần staging integration A/B riêng cho claim authorization.

### 11.2. Staging sender có phạm vi nhỏ

Tạo sender ở backend/test environment được phép, chỉ gửi tới installation giả/lab allowlist.
Server credentials được giữ trong secret store của môi trường đó và không commit vào app hoặc report.
Ghi request ID/provider response code, không raw destination token.

Người học có thể dùng console/provider tool được quyền cho test, nhưng report phải chỉ ra envelope/version/environment.
Một console gửi được notification không chứng minh production sender chọn đúng recipient hoặc cleanup invalid registrations.
Thêm test server recipient selection và bind/unbind API.
Không dùng “gửi tới mọi user” để kiểm một ca lab.

### 11.3. Ma trận trạng thái app

| Trạng thái | Điều cần kiểm |
|---|---|
| Foreground, đúng detail | Không push màn trùng; presentation theo policy |
| Foreground, màn khác | Receipt không cướp navigation; tap mới tạo intent |
| Background, process còn | Tap vào warm ingress, auth/generation vẫn kiểm |
| Cold launch | Input được giữ tới session/UI ready |
| Chưa login | Một login flow, tiếp tục intent hợp lệ sau auth |
| User hủy login | Màn công khai, không open content |
| Account đổi | Pending/response cũ không áp vào account mới |
| Notification permission denied | Không ép prompt; inbox fallback hoạt động |
| User force-stop/force-quit | Ghi đúng loại test, không hứa background relaunch |

Delivery behavior khi app bị user dừng phụ thuộc OS/provider/version.
Không dùng force-stop/force-quit thay mọi kịch bản system process death.
Report exact action và quan sát; parser/coordinator vẫn có thể test deterministic bằng harness trong khi delivery thật cần platform evidence.

### 11.4. Simulator/emulator và physical device

Môi trường giả lập hữu ích cho UI, parser, scene/navigation và một số notification simulation.
Khả năng nhận remote push thật tùy OS/tooling/runtime; không suy mọi simulator hỗ trợ giống device.
Một payload inject bằng công cụ simulation kiểm ingress/display trong môi trường đó, không kiểm sender→provider→device toàn tuyến.

Pre-release nên có signed artifact trên thiết bị đại diện cho remote delivery, permission settings, registration environment và tap cold/warm.
Ghi loại evidence: SIMULATED_INGRESS, PROVIDER_TEST, PHYSICAL_DEVICE hoặc STAGING_AUTHZ.
Không gộp các loại thành một cột PASS không giải thích.

### 11.5. Ca end-to-end cơ sở

```text
1. Cài artifact test đúng environment trên device lab.
2. Đăng nhập A và bật tùy chọn nhận cập nhật theo UX.
3. Cấp notification permission; nhận registration và bind qua API A.
4. Staging sender tạo EV-101 tới installation lab.
5. Xác nhận provider accepted bằng response tương ứng.
6. Quan sát notification trên device theo trạng thái app đã ghi.
7. Tap default action.
8. App fetch FD-101 bằng session A, server cho phép rev7.
9. Coordinator mở đúng detail một lần, Back về nơi hợp lý.
10. Đối chiếu milestones, route count, resource/account và không có secrets trong logs.
```

Đây là test procedure chưa thực thi.
Nếu bước 6 không xảy ra, không đánh route step FAIL khi chưa có tap; ghi delivery result và dùng simulated ingress để cô lập coordinator riêng.
Nếu route open nhưng backend authz chưa được test bằng B, chưa đủ security evidence.
Mỗi claim phải giữ phạm vi của dữ kiện thật đã quan sát.

## 12. Ma trận 36 ca PUSH-01 đến PUSH-36

Các ca là thiết kế kiểm thử, chưa mang trạng thái PASS.
Mỗi ca dùng fixture độc lập và ghi Android/iOS riêng khi áp dụng.
Status dùng PASS/FAIL/NOT_RUN/BLOCKED/N/A có lý do; exploratory delivery không xảy ra không tự thành PASS.

| ID | Tình huống | Oracle chính |
|---|---|---|
| PUSH-01 | User bật nhận cập nhật | Permission xin đúng ngữ cảnh |
| PUSH-02 | User denied permission | App/inbox vẫn dùng được, không prompt loop |
| PUSH-03 | Channel/settings bị tắt sau grant | State được đọc lại, không tạo channel mới để vượt lựa chọn |
| PUSH-04 | Registration trước login | Không bind tùy tiện vào account cũ |
| PUSH-05 | Registration rotation V1→V2 | Backend giữ latest binding theo contract |
| PUSH-06 | Bind A trả trễ sau B login | Không resurrect/overwrite binding sai owner |
| PUSH-07 | Logout online | Unbind/revoke theo API, pending route cũ bị xóa |
| PUSH-08 | Logout offline | Revocation/reconciliation policy rõ, tap gate vẫn bảo vệ |
| PUSH-09 | Provider báo invalid registration | Cleanup destination đúng, không retry vô hạn |
| PUSH-10 | Sai environment/token kind | Fail diagnostic rõ, không claim device delivered |
| PUSH-11 | Payload schema không hỗ trợ | Reject, không navigate |
| PUSH-12 | Route arbitrary URL/class | Reject allowlist |
| PUSH-13 | ID malformed/oversized | Reject trước API/navigation |
| PUSH-14 | Expired payload | Inbox/fallback theo policy, không open target tự động |
| PUSH-15 | Dismiss action | Không navigate hoặc mark read sai |
| PUSH-16 | Unknown custom action | Không thực thi side effect |
| PUSH-17 | Foreground receipt | Không cướp navigation, một presentation owner |
| PUSH-18 | Tap khi đúng detail đang mở | Focus/refresh theo policy, không push trùng |
| PUSH-19 | Cold launch chưa session/UI ready | Queue bounded, mở sau readiness đúng một lần |
| PUSH-20 | Warm intent/response | Cùng validation/auth/dedupe path |
| PUSH-21 | Duplicate EV-101 response | Một resolving/open intent |
| PUSH-22 | EV-101 và EV-102 cùng resource | Event semantics giữ, route không nhân đôi |
| PUSH-23 | Chưa login rồi login A | Authorize FD-101, mở một lần |
| PUSH-24 | Hủy login | Ở màn công khai, pending kết thúc đúng policy |
| PUSH-25 | B tap target FD-101 | Backend deny/hidden missing, không render A cache |
| PUSH-26 | Account đổi lúc fetch chờ | Stale response bị drop tại apply |
| PUSH-27 | Tap mới EV-202 trước EV-101 result | Latest-intent policy, result cũ không override |
| PUSH-28 | Nội dung đã bị xóa | Fallback missing, không crash/blank private detail |
| PUSH-29 | Quyền bị thu hồi sau lúc push gửi | Fetch hiện tại deny, không tin payload cũ |
| PUSH-30 | Offline sau tap | Retry/inbox state đúng, không false denied/success |
| PUSH-31 | Hai scenes cùng ready | Một scene claim intent theo policy |
| PUSH-32 | Android PendingIntent identity | Hai card khác event không mở nhầm do extras collision |
| PUSH-33 | Android Back/Recents | Stack đúng kiến trúc app, không xóa draft không liên quan |
| PUSH-34 | iOS completion handler | Gọi đúng, không chờ login/network dài |
| PUSH-35 | Signed device remote push | Environment, registration, display/tap evidence thực |
| PUSH-36 | Privacy/metrics audit | Không token/PII, milestone labels và denominators đúng |

### 12.1. Ca chi tiết PUSH-26

```text
Precondition:
  A/G12 active; EV-101 -> FD-101 valid; UI scene S1 ready.
Action:
  tap EV-101; hold content response;
  logout A; login B/G13; then return A response FD-101 rev7.
Expected:
  response belongs to A attempt and is stale for current owner;
  B UI never renders FD-101 or A snapshot;
  pending intent is cleared/cancelled by policy;
  no request for A content is resent using B credentials.
Evidence:
  sanitized attempt/session generations, API authz result,
  UI route state, cache partition assertion, exact build.
Status:
  NOT_RUN until executed.
```

Fake test kiểm compare-and-apply; staging test kiểm credential/ACL; device UI test kiểm native delivery/scene behavior.
Không copy một kết quả unit vào cả ba lớp.
Nếu logs dùng account ID giả trong lab, production telemetry vẫn cần pseudonymization/minimization theo policy.

## 13. Bài tập độc lập A–H

### 13.1. Quy ước

Tất cả số liệu và timelines là synthetic.
Mỗi nhánh reset dữ liệu riêng; không cộng events/tokens/accounts giữa các nhánh.
Làm đề trước khi đọc tự đối chiếu ở mục 14.
Nộp decision, invariant và evidence cần thêm, không chỉ tên API.

### 13.2. A — Payload và quyền đọc

Một payload đúng schema trỏ FD-101 và có `audience_hint=ACCOUNT-A`.
Thiết bị đang dùng B, backend B không có quyền FD-101.
Developer muốn đọc nội dung title/body có trong notification payload rồi mở detail để giảm latency.

Yêu cầu:

1. Audience hint có cấp quyền cho B không?
2. Vì sao payload body không thay authorized fetch?
3. UI fallback và cache policy nào phù hợp lab?
4. Những log nào cần và dữ liệu nào không nên log?

### 13.3. B — Duplicate và thời điểm consumed

EV-101 được nhận lúc app background; ingress đánh event consumed ngay tại receive.
Sau đó user tap card, callback tap bị bỏ vì consumed.
Một implementation khác chỉ mark consumed trước login, rồi user hủy login.

Yêu cầu:

1. Hai lỗi milestone/dedupe là gì?
2. Phân biệt received, pending/resolving và opened.
3. Duplicate tap khi resolving nên xử lý thế nào?
4. Tap lại sau hủy login có được policy cho một intent mới không?

### 13.4. C — Hai card Android cùng PendingIntent identity

App tạo card EV-101/FD-101 và EV-202/FD-202.
Cả hai PendingIntent dùng cùng explicit component, action, data null và requestCode 0; chỉ extras khác, với FLAG_UPDATE_CURRENT.
User tap card EV-101 nhưng app nhận extras EV-202.

Yêu cầu:

1. Vì sao extras khác chưa đủ tạo identity khác?
2. Đề xuất stable data URI/request identity phù hợp.
3. Vì sao không giải quyết bằng bỏ validation hoặc dùng mutable tùy tiện?
4. Native test nào phải thêm?

### 13.5. D — Registration race

A/G12 bind V1 ở revision1.
SDK đổi sang V2 revision2; sau đó A logout và B/G13 login.
Request bind A/V1 hoàn tất trễ, local code dùng current account B để ghi trạng thái “B bound V1”.

Yêu cầu:

1. Identity nào cần capture lúc request bắt đầu?
2. Server/client cần chống overwrite/resurrect thế nào?
3. Logout unbind có thay tap authorization gate không?
4. Có nên log V1/V2 raw để debug không?

### 13.6. E — Cold launch và scene ownership

Notification response tới trước session restore và trước hai scenes ready.
App broadcast cùng target tới cả hai scene models.
Sau login A, cả hai push FD-101 lên navigation path.

Yêu cầu:

1. Owner nào nên giữ intent trước scene assignment?
2. Policy claim một scene cần state gì?
3. Vì sao completion handler iOS không nên chờ toàn bộ login?
4. Nếu scene được chọn đóng trước mở, cần quyết định gì?

### 13.7. F — Offline, missing và denied

Ba ca độc lập: F1 offline sau tap; F2 backend xác nhận FD-101 đã bị xóa; F3 backend deny session hiện tại.
Wrapper hiện map cả ba thành “Phiếu không tồn tại” rồi mark opened.

Yêu cầu:

1. Mapping/state đúng cho từng ca?
2. Case nào có Retry, case nào không retry mù?
3. Có case nào được mark content opened không?
4. Vì sao không dùng payload cũ để lấp màn trống?

### 13.8. G — Đọc funnel đúng mẫu số

Một pilot giả định có 1.000 sender requests tới app installations.
Provider accepted 960; device receipt evidence có 800; displayed evidence có 720; user interactions có 180.
Trong 180 interactions, 150 mở content được authorize, 10 user hủy login, 8 denied/missing và 12 chưa đủ evidence cuối.
Các nhóm tương ứng là không chồng lấn theo đề.

Yêu cầu:

1. Provider accepted/request rate?
2. Interaction/displayed rate?
3. Authorized-open/interaction rate?
4. Có được gọi 960 người dùng đã đọc không?
5. 12 thiếu evidence có được chuyển PASS để tổng bằng 180 không?

### 13.9. H — Gate và kế hoạch phát hành

Suite có 36 planned cases: 32 PASS, 1 FAIL, 3 NOT_RUN.
FAIL là response A trễ render FD-101 dưới B.
NOT_RUN gồm signed iOS device remote delivery, registration environment check và Android PendingIntent collision test.
Team muốn release vì 32/36 gần 90%.

Yêu cầu:

1. Tính pass rate trên planned.
2. Gate nào bị vi phạm?
3. Quyết định và thứ tự công việc trước xem lại?
4. Một feature flag có thể giảm phạm vi nào, không thay được điều gì?
## 14. Tự đối chiếu A–H

### 14.1. A — Payload là hint, B không có quyền

Audience hint không cấp quyền và không làm B trở thành A.
Title/body trong payload có thể cũ, đã bị lộ qua tray hoặc không còn phù hợp ACL hiện tại; không dùng nó làm canonical private detail.
Backend fetch bằng credential hiện tại mới quyết định quyền đọc.

Lab chọn fallback account phù hợp/denied hoặc inbox, không render cache A dưới B.
Nếu offline, giữ state retry riêng chứ không nói chắc denied.
Diagnostics giữ event/attempt, schema, safe reason và generation; không raw body, token, full registration hay tên khách hàng.
Một notification đã tới đúng installation trước đó không thay current-session authorization.

### 14.2. B — Consumed không phải received

Mark consumed tại receive làm mất intent tap sau đó.
Mark opened/consumed trước login có thể chặn user thử lại sau cancel dù content chưa bao giờ mở.
Cần states pending/resolving/opened hoặc ledger tương đương có meaning theo milestone.

Duplicate khi resolving coalesce vào một attempt hoặc focus cùng flow, không thêm login/fetch/navigation trùng.
Sau login cancel, pending kết thúc theo policy; tap lại có thể tạo intent mới nếu payload còn valid và product cho phép.
Không dùng global forever-consumed set khiến một event không bao giờ có đường mở lại.
Dedupe window/retention và route reuse phải được đặc tả.

### 14.3. C — PendingIntent matching không dựa riêng extras

Hai PendingIntent có cùng matching identity có thể được cập nhật extras bởi FLAG_UPDATE_CURRENT.
Vì extras không tự phân biệt identity, card cũ có thể nhận extras mới.
Dùng explicit component và stable unique action/data/request identity theo event phù hợp, đồng thời kiểm format trước tạo intent.

Ví dụ data URI nội bộ chứa event ID đã validate giúp phân biệt EV-101/EV-202 trong skeleton bài.
Không cần mutable PendingIntent nếu chỉ open app; mutability không sửa logical identity và có thể mở thêm quyền không cần.
Thêm native test tạo hai cards, tap từng card theo cả thứ tự, cold/warm và kiểm đúng event/resource.
Back stack/dedupe vẫn cần test riêng vì identity đúng chưa bảo đảm navigation đúng.

### 14.4. D — Capture owner và registration revision

Request A/V1 phải giữ account A, G12, installation/environment và registration revision1 từ lúc bắt đầu.
Khi completion tới, client không được đọc current B rồi đổi meaning của request.
Compare-and-apply chặn stale update; server conditional/revision/revocation contract chặn old bind ghi đè V2 hoặc resurrect A.

Logout unbind chỉ giảm gửi tương lai theo khả năng hệ thống, không thu hồi chắc mọi notification đang bay/đã hiển thị.
Tap gate vẫn bắt buộc.
Không log V1/V2 raw; dùng opaque diagnostic references hoặc fingerprint đã được policy cho phép trong môi trường test.
Registration là dữ liệu nhắm tới installation, cần bảo vệ dù không phải user password.

### 14.5. E — Một owner trước khi giao scene

App-level ingress/coordinator giữ pending target nhỏ trước khi scene được chọn.
Scene assignment cần claim nguyên tử/serialized từ pending sang assigned(sceneId, intentGeneration).
Không broadcast cùng intent tới mọi scene như state chung không có owner.

iOS completion handler kết thúc bounded callback handling, không chờ người dùng login hoặc fetch vô thời hạn.
Coordinator có owner riêng tiếp tục sau callback.
Nếu scene đóng trước mở, policy phải chọn requeue có expiry/readiness hoặc cancel/fallback; không để cả scene cũ và mới cùng mở khi callback trả trễ.
Scene-specific navigation state vẫn độc lập dù ingress app-level chung.

### 14.6. F — Ba kết quả khác nhau, chưa có content opened

| Case | State đúng trong lab | Hành động |
|---|---|---|
| F1 offline | PendingRetry/temporarily unavailable | Retry khi intent còn valid và owner còn current |
| F2 deleted | Missing terminal/fallback | Inbox hoặc thông báo nội dung không còn |
| F3 denied | Denied/account flow theo API | Không retry mù bằng cùng session |

Cả ba không được mark authorized content opened.
Có thể ghi fallback_shown milestone riêng, không trộn nó vào content_opened.
Payload cũ không thay backend data/ACL hiện tại và có thể khiến UI lộ nội dung không còn quyền.
Nếu product dùng offline cache, đó là policy riêng phải kiểm account và quyền/độ mới; không tự tạo trong wrapper lỗi.

### 14.7. G — Tỷ lệ phải ghi milestone và denominator

```text
Provider accepted / requests:
  960 / 1000 × 100 = 96%.

Interactions / displayed evidence:
  180 / 720 × 100 = 25%.

Authorized opens / interactions:
  150 / 180 × 100 ≈ 83.33%.

Interaction outcomes:
  150 + 10 + 8 + 12 = 180.
```

960 là requests được provider accepted, không phải 960 người đọc.
Ngay 150 content opens cũng không chứng minh người dùng hoàn tất đọc/công việc nếu app không có milestone đó.
12 thiếu evidence giữ UNKNOWN/INCOMPLETE theo report, không chuyển PASS.
Receipt/display coverage có thể không đầy đủ; không lấy các tỷ lệ này làm đo delivery toàn dân số nếu instrumentation không bao phủ tương ứng.

### 14.8. H — Cross-account leak chặn phát hành

```text
Pass rate / planned = 32 / 36 × 100 ≈ 88.89%.
```

FAIL vi phạm invariant không render A dưới B, là blocker của affected push-to-content flow.
Ba NOT_RUN liên quan artifact/environment/intent identity cũng không tự PASS.
Quyết định HOLD/NO-GO trong scope yêu cầu; sửa compare-and-apply/cache partition, thêm regression A→B rồi hoàn thành missing native evidence.

Feature flag có thể tắt entry point push-to-content bị ảnh hưởng hoặc dừng rollout nếu binary hỗ trợ, trong khi giữ inbox/normal navigation an toàn.
Nó không cấp quyền, không sửa leak trong code vẫn có đường gọi và không thay signed device/env tests.
Containment phải kiểm các entry points cold/warm/in-app cùng dùng coordinator, tránh tắt một đường nhưng đường khác còn bypass gate.

## 15. Milestones, deliverables và rubric dự án

### 15.1. Lộ trình triển khai

| Mốc | Công việc | Đầu ra nghiệm thu |
|---|---|---|
| M0 | Brief, payload, milestone và security invariants | Contract + fixtures A/B |
| M1 | Permission và native registration | Android/iOS settings + registration evidence |
| M2 | Backend bind/unbind và sender test | Authenticated API, environment/rotation cases |
| M3 | Decoder và typed ingress | Malformed/expired/action vectors |
| M4 | Coordinator readiness/auth/dedupe | Deterministic state/race tests |
| M5 | Android/iOS navigation integration | Cold/warm, Back/scene, PendingIntent/delegate cases |
| M6 | Remote device + authz negative tests | Signed artifact, provider path, A/B evidence |
| M7 | Observability/runbook/release decision | Evidence bundle và unresolved limits |

Không cần hoàn thiện toàn bộ server notification platform để qua M0–M4.
Nhưng không được gọi dự án end-to-end hoàn tất nếu chỉ có simulated ingress.
Mỗi mốc có loại evidence riêng; giữ scope để reviewer thấy rõ phần đã chạy và phần còn thiếu.

### 15.2. Deliverables bắt buộc

1. Payload schema, allowlist, expiry và malformed-input vectors.
2. Registration/account/installation lifecycle diagram, rotation và logout policy.
3. Native permission/registration adapters theo SDK/version đã pin.
4. Open coordinator state machine và intent/scene ownership.
5. Authenticated content gateway cùng A/B negative test.
6. Android tap ingress/PendingIntent identity/back stack implementation.
7. iOS response delegate/foreground presentation/scene assignment implementation.
8. 36-case matrix với status thực và report theo từng platform.
9. Staging sender evidence được lọc credential/token.
10. Metrics dictionary, incident runbook và release decision.

Code, console screenshot và video demo bổ sung cho nhau.
Video thấy một lần mở đúng không thay negative authorization assertions.
Một report tốt trỏ artifact/build/environment rõ để người khác chạy lại mà không cần credentials nằm trong tài liệu.

### 15.3. Rubric tham khảo

| Tiêu chí | Trọng số | Evidence |
|---|---:|---|
| Payload và input validation | 15% | Schema, allowlist, expiry/actions tests |
| Registration lifecycle | 15% | Bind/unbind/rotation/account race |
| Coordinator và navigation | 25% | Readiness, dedupe, cold/warm/scene/Back |
| Authorization và privacy | 25% | B denied, stale A response, lock-screen/log audit |
| Native integration và testing | 15% | Android/iOS signed-device và harness reports |
| Bàn giao vận hành | 5% | Metrics, runbook, limitations, owner |

Hard gates: không cross-account content, không arbitrary route execution, không provider secret trong app, không mutation ngoài user intent và không claim opened/delivered thiếu evidence.
Điểm tổng không bù hard gate fail.
Nếu chỉ một platform có evidence, report quyết định giới hạn platform rõ thay vì tuyên bố Android+iOS hoàn tất.

## 16. Observability và runbook

### 16.1. Event names và dữ liệu tối thiểu

```text
push_registration_observed
push_binding_updated / push_binding_rejected_stale
push_provider_accepted
push_client_received (only where observable)
push_interaction_received
push_target_rejected
push_open_waiting_login
push_open_resolve_started
push_open_stale_dropped
push_content_opened
push_open_fallback_shown
```

Mỗi event có app/build, platform, contract version, safe reason, opaque event/attempt ID và duration phù hợp.
Không log full payload, title/body, token, APNs registration, signed URL hoặc auth headers.
Nếu cần liên hệ provider message ID với event ID, lưu mapping trong hệ thống diagnostics có quyền và retention phù hợp.
Không dùng push registration làm analytics user identity.

### 16.2. Runbook: provider accepted nhưng không thấy notification

1. Kiểm đúng app/environment/registration kind và artifact signing/capability.
2. Kiểm server binding còn active và registration latest không.
3. Kiểm permission, channel/settings, app state và delivery path SDK/version.
4. Kiểm payload/envelope, TTL/collapse và response code từ provider.
5. Phân biệt không có receipt evidence với không hiển thị; đừng suy hai điều là một.
6. Dùng local/simulated ingress để cô lập presentation/coordinator khỏi provider path.
7. Ghi exact device/OS/action; không tăng priority hoặc gửi lặp hàng loạt để thử mò.

Nếu chỉ có provider accepted, report giữ milestone đó.
Không đánh content navigation FAIL nếu user chưa có notification để tap, nhưng vẫn có thể chạy coordinator tests riêng.
Không cho app lấy sender secret để tự “bypass server” trong quá trình debug.

### 16.3. Runbook: tap mở sai hoặc hai màn

1. Ghi event/action/attempt, cold hay warm và active scene/account generation.
2. Android kiểm PendingIntent identity; iOS kiểm duplicate delegate/scene fanout.
3. Kiểm mọi ingress có đi cùng decoder/coordinator không.
4. Kiểm ledger mark ở received/pending/opened đúng milestone.
5. Kiểm navigator reuse route và back-stack policy.
6. Tái hiện bằng hai event khác resource và duplicate cùng event.
7. Thêm regression trước khi đổi launch flags hoặc scene policy.

Không chỉ thêm global debounce 500 ms để che duplicate.
Hai intent hợp lệ có thể tới gần nhau; debounce theo thời gian có thể bỏ hành động user thật.
Dedupe cần identity/state và retention, không dựa một khoảng delay tùy ý.

### 16.4. Runbook: dữ liệu A xuất hiện dưới B

Dừng affected entry point/rollout theo containment có thể kiểm.
Giữ evidence đã lọc, không copy nội dung A vào ticket công khai.
Trace owner generation, cache partition, request credential và compare-and-apply tại UI.

Sửa mọi ingress bypass, hủy pending target phiên cũ và thêm A→B tests ở unit, staging authz và native UI.
Server deny phải được kiểm độc lập với client guard.
Chỉ mở lại scope khi regression cho cold/warm/scene và late response có Actual đúng.
Không hạ lỗi thành cosmetic vì nội dung chỉ xuất hiện thoáng qua.

### 16.5. Mẫu evidence một ca

```text
Case / platform / device or simulator / OS:
App/shared/native SDK version and build:
Provider API path and environment:
Registration kind and diagnostic reference (no raw value):
Payload fixture ID / action:
App state before receipt/tap:
Account/session generation / scene:
Readiness/login/fetch timeline:
Expected vs actual route/resource/account:
Provider accepted / receipt / display / interaction / opened evidence:
Duplicate navigation count:
Privacy/log findings:
Status and limitations:
Owner / defect / retest:
```

Ghi NOT_RUN khi chưa thực thi, BLOCKED khi thiếu artifact/device/environment và UNKNOWN khi instrumentation không đủ kết luận.
Simulation ghi nhãn riêng.
Một screenshot cuối không chứng minh server ACL hoặc registration rotation; giữ đúng loại evidence cho từng claim.

## 17. Checklist và tài liệu đối chiếu

### 17.1. Trước khi xem xét phát hành

- [ ] SDK/provider API path đã pin, không trộn legacy/new callbacks và envelopes.
- [ ] User hiểu lợi ích trước permission; deny/settings/channel cases có fallback.
- [ ] Registration bind derive account từ credential, có rotation/unbind/race policy.
- [ ] Sender secrets chỉ ở trusted server/test environment được phép.
- [ ] Payload nhỏ, allowlisted route/action, bounded IDs và expiry rõ.
- [ ] Notification lock-screen text không lộ nội dung riêng trong scope lab.
- [ ] Receive không tự navigate hay thực hiện business mutation.
- [ ] Cold/warm/iOS response/in-app tap cùng coordinator.
- [ ] Coordinator chờ session/UI readiness và assign một scene.
- [ ] Authorized content fetch dùng current credential, response đúng resource.
- [ ] Account/open generation được kiểm tại apply point.
- [ ] Dedupe theo milestone, event identity và route policy, không global forever set.
- [ ] Android PendingIntent identity và Back behavior có native evidence.
- [ ] iOS completion handler và delegate/scene lifecycle đúng.
- [ ] Missing/denied/offline khác nhau, không lấp bằng payload body cũ.
- [ ] Push không là nguồn sự thật duy nhất; inbox/normal fetch vẫn hoạt động.
- [ ] Matrix có Actual/evidence Android/iOS, signed-device path khi cần.
- [ ] Logs không raw token/payload/secret, metrics dùng đúng mẫu số.
- [ ] Hard gate fail đã được sửa hoặc affected scope được giữ lại rõ.
- [ ] Runbook, owner và trigger dừng rollout đã được ghi.

### 17.2. Nguồn chính thức

Các trang sau được mở khi soạn ngày 15/12/2026.
Tài liệu FCM đang mô tả các đường chuyển tiếp; khi triển khai phải chọn SDK/server API cụ thể và đọc migration guide tương ứng.
Các snippets trong bài chưa là project build-ready, ma trận/bài tập chưa phải test đã chạy.
Content QA chuyên môn thuộc bước độc lập tiếp theo.

| Chủ đề | Nguồn |
|---|---|
| Android nhận FCM theo message/API path | [Receive messages in Android apps](https://firebase.google.com/docs/cloud-messaging/android/receive-messages) |
| Registration freshness và transition | [FCM registration management](https://firebase.google.com/docs/cloud-messaging/manage-tokens) |
| Android permission | [Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission) |
| Android notification navigation | [Start an Activity from a Notification](https://developer.android.com/develop/ui/views/notifications/navigation) |
| Apple authorization/settings | [Asking permission to use notifications](https://developer.apple.com/documentation/usernotifications/asking-permission-to-use-notifications) |
| APNs token/capability | [Registering your app with APNs](https://developer.apple.com/documentation/usernotifications/registering-your-app-with-apns) |
| Apple foreground/action response | [Handling notifications and notification-related actions](https://developer.apple.com/documentation/usernotifications/handling-notifications-and-notification-related-actions) |

Push tạo một lời mời quay lại ứng dụng; app vẫn phải xác nhận người đang dùng, quyền hiện tại và đích điều hướng hợp lệ.
Một integration đạt yêu cầu giữ rõ ownership của registration, pending intent, scene và content response; dedupe đúng milestone và không biến payload thành quyền truy cập.
Bằng chứng hoàn chỉnh phải nối được provider path, native response, authorized fetch và route cuối trên Android/iOS, đồng thời ghi trung thực những mốc chưa quan sát được.
