# Đo giao nhận, tương tác và điều tra thông báo không xuất hiện

> **Chương:** Thông báo  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng khi phù hợp.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **sự kiện nghiệp vụ**, **quyết định tạo thông báo**, **đưa vào hàng đợi gửi**, **nhà cung cấp push chấp nhận**, **thiết bị/SDK nhận**, **OS đưa lên giao diện**, **người dùng mở**, **đi đúng deep link** và **người dùng hoàn tất thao tác**.
2. Thiết kế event schema có `notificationId`, `campaignId`, `attemptId`, `installationId`, `accountId` (được bảo vệ), `providerMessageId`, timestamp và trạng thái cho việc tra cứu từng chặng, không ghi token hoặc nội dung nhạy cảm vào log thường.
3. Định nghĩa tỷ lệ gửi được, nhận được, hiển thị và tương tác **với đúng mẫu số**, mô tả tập sự kiện không quan sát được và tránh kết luận rằng thiếu callback đồng nghĩa thất bại.
4. Kiểm tra Android 13+ `POST_NOTIFICATIONS`, Android 8+ notification channel/importance, app/group block, foreground routing, FCM callback, TTL, collapse, priority và quyền kiểm soát của người dùng.
5. Kiểm tra iOS `UNNotificationSettings`, authorization `authorized/provisional/ephemeral/denied`, Focus, Scheduled Summary, `UNUserNotificationCenterDelegate`, APNs token/environment và thông báo hiển thị ở foreground/background.
6. Giải thích phản hồi **FCM message ID/APNs HTTP 200** chỉ chứng minh provider chấp nhận yêu cầu theo contract, **không chứng minh** người dùng đã thấy thông báo.
7. Đọc dashboard FCM và APNs Push Notifications Console một cách có điều kiện; hiểu dữ liệu tổng hợp/ước lượng, cửa sổ báo cáo, việc lấy mẫu và giới hạn quan sát.
8. Điều tra có hệ thống các nguyên nhân “không xuất hiện”: không phát sinh sự kiện, backend lọc, token sai/hết hạn, lỗi provider, expiry/collapse, offline, background restrictions, permission/channel, Focus, presentation policy, mã UI/deep link.
9. Thiết kế notification tap/deep link an toàn, xử lý cold start, duplicate tap, account switch và idempotency; không để callback cũ làm lộ thông tin.
10. Viết kế hoạch QA đa thiết bị, bài thực hành tính chỉ số theo cohort và báo cáo sự cố không vượt quá bằng chứng.

## 1. Bối cảnh: thông báo phiếu bảo trì #42 không xuất hiện

Người phụ trách nhận một phản ánh: **“Phiếu #42 đã được giao mà điện thoại của tôi không báo gì.”** Backend có log `send accepted` từ FCM; nhân viên sử dụng Android 14 nói không thấy banner. Trên iPhone, một nhân viên khác nhận được thông báo trong Notification Center nhưng không thấy banner khi đang bật Focus.

Các cách giải thích dễ bị sai:

- “FCM trả 200, vậy máy đã hiện thông báo.”
- “Không có callback `onMessageReceived`, chắc push thất bại.”
- “Người dùng chưa bấm, chắc chưa được giao.”
- “Chắc iOS chặn vì Focus” dù chưa đọc permission/presentation evidence.
- “Thử gửi lại 10 lần để chắc chắn xuất hiện.”

**Đây là một bài toán truy vết nhiều chặng, không phải chỉ kiểm tra HTTP response.** App nên giữ bản ghi sự kiện quan trọng trong hộp thư/thông báo bên trong ứng dụng, để người dùng vẫn thấy công việc dù push bị trì hoãn hoặc tắt.

## 2. Notification không phải nguồn sự thật nghiệp vụ

Một phiếu được giao trên backend và một push báo về việc đó là **hai đối tượng khác nhau**:

~~~text
Backend ticket #42:
  assignee = worker-A
  revision = 6
  assignmentCommittedAt = 08:00:00

Notification:
  notificationId = "n-42-r6"
  account = worker-A
  purpose = ASSIGNED_TICKET
  referencedRevision = 6
  createdAt = 08:00:01
  providerStatus = ACCEPTED
  devicePresentation = UNKNOWN
~~~

Backend commit tạo thay đổi thật; notification là **tín hiệu** khuyến khích người dùng mở ứng dụng để xem. Không được coi notification là chứng cứ duy nhất để xác nhận người dùng được giao nhiệm vụ hoặc đã đọc nó. Khi user mở danh sách công việc, app phải lấy trạng thái đúng từ repository/server, không phụ thuộc notification có đến hay không.

### Những loại tín hiệu khác nhau

| Tín hiệu | Có thể chứng minh | Không thể tự chứng minh |
|---|---|---|
| Backend đã commit phiếu | Assignment thực sự tồn tại trên server | Push đã được gửi |
| Outbox notification đã tạo | Có ý định thông báo, còn chờ dispatch | FCM/APNs đã chấp nhận |
| FCM HTTP 200 + message name | FCM nhận yêu cầu hợp lệ | Thiết bị đã nhận, banner hiển thị |
| APNs HTTP 200 + apns-id | APNs chấp nhận request | Người dùng thấy/đọc thông báo |
| Delivery metric của provider | Có bằng chứng theo định nghĩa metric/provider | Mọi người dùng thật đã nhìn thấy |
| Callback foreground của app | App nhận sự kiện trong điều kiện callback áp dụng | Thông báo system tray hiển thị |
| Android `notify()` được gọi | App đã yêu cầu OS đăng thông báo | User đã nhìn, heads-up đã xuất hiện |
| iOS notification scheduled | OS nhận yêu cầu đặt lịch local | Banner sẽ xuất hiện bất kể Focus/settings |
| Notification tap callback | Có tương tác theo đường callback đo được | User đã đọc hết nội dung phiếu |
| Backend mark-read | Hệ thống ghi nhận thao tác đọc theo contract | OS notification đã xuất hiện trước đó |

**Kết luận:** luôn lưu event gốc trong backend/in-app inbox, rồi dùng push như kênh phân phối best effort.

## 3. Chuỗi giao nhận end-to-end và các điểm mất quan sát

~~~mermaid
flowchart LR
    A["Backend event đã commit"] --> B["Notification decision + audience"]
    B --> C["Dispatch queue"]
    C --> D["Provider API FCM/APNs"]
    D --> E["Provider accepts/stores/drops"]
    E --> F["Device transport"]
    F --> G["App SDK / OS nhận"]
    G --> H["OS presentation policy"]
    H --> I["Notification Center / tray / banner"]
    I --> J["User tap/action"]
    J --> K["Deep link + authenticated content"]
    K --> L["Business action/receipt"]
~~~

Những nhánh có thể xảy ra:

- Backend event có nhưng user đã **tắt loại thông báo** → không tạo send attempt.
- Token đã đổi hoặc account logout → target không hợp lệ, phải bỏ.
- Provider nhận request rồi giữ vì thiết bị offline/tiết kiệm pin → chưa tới thiết bị.
- Device nhận nhưng quyền thông báo bị tắt → không có cảnh báo hiển thị.
- OS nhận thông báo nhưng đưa vào Scheduled Summary/Focus/Notification Center → không xuất hiện banner tức thì.
- Foreground app tự chọn không show banner mà chỉ refresh màn hình → user không thấy banner nhưng dữ liệu vẫn cập nhật.
- Người dùng tap nhưng app bị cold start/lỗi auth/deep link → có open event nhưng không đến đúng phiếu.
- User dismiss hoặc không chú ý → không có tap; không thể kết luận chắc người dùng chưa từng nhìn thấy.

### Điều quan trọng với việc gán sự cố

**“Không xuất hiện”** là lời kể về trải nghiệm người dùng. Chưa có bằng chứng cho phép kết luận chặng nào hỏng. Bắt đầu bằng việc thu thập `notificationId`, app state, OS, settings và provider outcome rồi thu hẹp khả năng.

## 4. Từ vựng trạng thái nên dùng trong logs

~~~text
DOMAIN_EVENT_COMMITTED
DECISION_ELIGIBLE / DECISION_SUPPRESSED
OUTBOX_QUEUED
SEND_ATTEMPT_STARTED
PROVIDER_ACCEPTED
PROVIDER_REJECTED
PROVIDER_PENDING / PROVIDER_DROPPED (nếu provider báo)
CLIENT_RECEIVED_OBSERVED (chỉ đường callback quan sát được)
LOCAL_POST_REQUESTED
DELIVERED_BY_OS_OBSERVED (chỉ nếu SDK thật sự có evidence)
PRESENTATION_ELIGIBLE / PRESENTATION_SUPPRESSED
OPEN_ACTION_RECEIVED
TARGET_CONTENT_OPENED
BUSINESS_ACTION_COMPLETED
UNKNOWN
~~~

Các tên này là **domain event taxonomy ví dụ**, không phải các enum có sẵn đồng thời trên FCM và APNs. Một pipeline có thể không quan sát được `CLIENT_RECEIVED` cho notification messages ở Android background hoặc một iOS alert được OS trình bày khi app không chạy. Khi đó giữ **UNKNOWN** thay vì ép thành FAILED.

### Bảng phân biệt lỗi

| Loại | Mô tả | Ví dụ |
|---|---|---|
| **Not generated** | Backend không tạo notification | User không thuộc audience |
| **Suppressed by policy** | Backend/app chủ động không gửi | Quiet hours, opt-out, duplicate |
| **Not accepted** | Provider từ chối request | Bad token, invalid APNs topic |
| **Not delivered** | Provider biết request không đến device/expired | TTL hết, token invalid |
| **Presentation suppressed** | Có tín hiệu nhận nhưng OS/app không hiện alert | Permission denied, channel blocked, Focus |
| **Delivered but not opened** | Hệ thống/metric ghi nhận giao, không có tap event | Người dùng bỏ qua/dismiss/đã xem qua app |
| **Opened but target failed** | Có tap mà không tới nội dung | Deep link sai, account khác, deleted ticket |
| **Unknown** | Thiếu telemetry đủ tin cậy | Không có app callback trong background |

## 5. Local notification, remote push và silent/background message

| Loại | Nguồn | Đặc điểm đo |
|---|---|---|
| **Local notification** | App đăng yêu cầu trực tiếp tới OS | Không có FCM/APNs send receipt; vẫn chịu quyền và presentation policy |
| **Remote visible notification** | Backend → FCM/APNs → OS | Có provider acceptance; client observation không đầy đủ |
| **Data-only message** | Thông điệp dữ liệu để app xử lý | Không tự chắc hiển thị notification; phụ thuộc app/OS và payload type |
| **Silent/background push** | Gợi ý background refresh, không nhằm alert | Delivery và background execution không được bảo đảm; không tính là banner impression |
| **Foreground in-app banner** | UI do app vẽ khi đang mở | Có thể track riêng view/impression nhưng không đồng nghĩa OS notification |
| **Live Activities/ongoing notifications** | API chuyên biệt theo platform | Lifecycle/metrics khác alert push thông thường |
| **Notification digest/batch** | Server/OS gộp nhiều sự kiện | Một notification có thể đại diện nhiều domain events |

**Không cộng tất cả message types vào cùng mẫu số “tỷ lệ xuất hiện banner”.** Silent push không được thiết kế để hiển thị banner; data-only chưa đi qua presentation logic thì không phải visible notification.

## 6. Message identity, attempt identity và installation identity

Đề xuất key:

~~~text
NotificationEnvelope:
  notificationId       : "n-42-r6"
  eventId              : "ticket-42-assigned-r6"
  accountKey           : pseudonymous account scope
  installationId       : pseudonymous app installation
  targetPlatform       : ANDROID / IOS
  notificationCategory : ASSIGNMENT
  collapseKey          : "ticket-42" (nếu được phép thay thế)
  createdAtUtc         : timestamp
  expireAtUtc          : timestamp
  payloadVersion       : 2

SendAttempt:
  attemptId            : "try-3"
  notificationId       : "n-42-r6"
  provider             : FCM / APNS
  providerMessageId    : returned id, nếu có
  providerStatus       : accepted / rejected / unknown
  providerErrorCode    : code? (redacted)
  startedAtUtc         : timestamp
  completedAtUtc       : timestamp
~~~

**Notification ID** định danh một ý định thông báo logic. **Attempt ID** định danh một lần gửi tới provider. **Provider ID** do FCM/APNs trả về có semantics riêng. **Installation ID** định danh một bản cài app và có thể đổi khi cài lại/reset. Không mặc định các ID này là cùng một chuỗi hoặc đại diện duy nhất cho một con người.

### Khi một notification gửi nhiều thiết bị

Worker-A đăng nhập hai thiết bị → cùng một event có thể tạo **hai deliveries** cho hai installation tokens. Dashboard dùng mẫu số **notification-device targets** khác với mẫu số **unique users**. Không gọi “100 thông báo” nếu thực chất là 100 attempts gồm retry trùng một message.

## 7. Mốc thời gian và thứ tự event

Các timestamp gợi ý:

| Trường | Nghĩa |
|---|---|
| `domainCommittedAt` | Backend đã lưu mutation |
| `decisionAt` | Tầng policy quyết định gửi/không gửi |
| `queuedAt` | Notification được đưa vào dispatch queue |
| `sendStartedAt` | HTTP provider attempt bắt đầu |
| `providerAcceptedAt` | Provider trả accepted |
| `deliveryObservedAt` | Tín hiệu deliver đến device theo metric/app callback hợp lệ |
| `postRequestedAt` | App gọi API đăng local notification |
| `openedAt` | App nhận notification tap/action callback |
| `targetViewedAt` | View nội dung theo route được mở thành công |
| `businessAcknowledgedAt` | User thực sự xác nhận nghiệp vụ |

**Đừng lấy một timestamp server để giả timestamp client.** Thiết bị có thể sai giờ; gửi metric từ client nên có local wall-clock và server receipt time riêng, đo latency bằng monotonic clock trong một phiên xử lý khi phù hợp.

### Out-of-order là bình thường

Analytics upload có thể chậm do offline. Một `OPEN_ACTION_RECEIVED` đến analytics server trước `CLIENT_RECEIVED_OBSERVED` không có nghĩa user mở trước khi thiết bị nhận thông báo. Cần join theo ID và xử lý event-time, ingest-time, clock skew, late data.

## 8. Thiết kế analytics event có khả năng đối chiếu

Một schema tối thiểu **không chứa nội dung phiếu**:

~~~json
{
  "eventName": "notification_open",
  "eventVersion": 1,
  "notificationId": "n-42-r6",
  "installationKey": "inst-pseudo-07",
  "accountScope": "acct-pseudo-A",
  "platform": "android",
  "surface": "system_notification",
  "appStateAtOpen": "cold_start",
  "eventAtUtc": "2026-12-15T01:15:04Z"
}
~~~

Đây là **fixture học tập**, không phải sự kiện thu thập thật. `installationKey` và `accountScope` phải được pseudonymize/thỏa privacy policy; việc pseudonymize không tự loại hết nguy cơ tái định danh.

### Bộ event gợi ý

- `notification_decision` — eligible/suppressed + category.
- `notification_provider_attempt` — accepted/rejected và error class.
- `notification_client_observed` — chỉ khi callback thực sự được chạy.
- `notification_local_post_requested` — lời gọi OS thành công về mặt API.
- `notification_open` — tap/action được app xử lý.
- `notification_target_opened` — đã điều hướng tới dữ liệu hợp lệ.
- `notification_action_done` — user thực hiện hành động.
- `notification_dismissed` — **chỉ** nếu platform/cơ chế quan sát hợp lệ; không suy từ không mở.
- `notification_token_refreshed` — installation token đổi, không log raw token.
- `notification_settings_snapshot` — lấy khi debug/được phép, không lạm dụng telemetry.

**Các sự kiện vắng mặt không được tự suy thành trạng thái âm.** Một user tắt analytics hoặc OS không gọi callback có thể khiến event bị thiếu dù push có xuất hiện.

## 9. Định nghĩa các mẫu số trước khi tính tỷ lệ

Giả sử một đợt gửi có:

~~~text
Eligible targets: 1.000 installation recipients
Suppressed by business policy: 100
Send intents actually created: 900
Provider accepted: 870
Provider rejected: 30
Device deliveries observed (subset with telemetry): 640
System impressions reported (source supported): 500
Open events attributed: 125
Target content opened: 118
Business action completed: 60
~~~

Bảng này chỉ là **dữ liệu giả định học tập** và chỉ hợp lệ nếu các nhóm đo trên cùng cohort/window và theo identity/analytics policy nhất quán.

| Chỉ số | Công thức | Kết quả ví dụ |
|---|---|---|
| **Dispatch coverage** | 900 / 1.000 | 90% |
| **Provider acceptance rate** | 870 / 900 | 96,67% |
| **Provider reject rate** | 30 / 900 | 3,33% |
| **Observed device delivery per accepted** | 640 / 870 | 73,56% (quan sát được, không phải chân lý tổng thể) |
| **Reported impression per accepted** | 500 / 870 | 57,47% (chỉ khi source hỗ trợ impression đo đúng) |
| **Observed open per accepted** | 125 / 870 | 14,37% |
| **Open-to-target rate** | 118 / 125 | 94,4% |
| **Target-to-action rate** | 60 / 118 | 50,85% |

**Không gọi 640/870 là “tỷ lệ tất cả điện thoại nhận thật” nếu thiếu telemetry và permission/SDK coverage.** Nếu 640 chỉ đến từ subset Android opt-in, mẫu số thực tế phải là những acceptance trong **cùng tập đo**, không tự dùng tổng 870 hỗn hợp Android+iOS. Bảng trên minh họa phép chia; trong dashboard sản phẩm phải phân nhóm đúng hoặc ghi rõ “crude observed rate, thiên lệch do mất quan sát”.

## 10. Open rate, impression rate, click-through và conversion không tương đương

- **Open event** là một callback hoặc event do app/backend xác nhận. Có thể không phát nếu user mở app bằng icon và tự xem phiếu.
- **Impression** phụ thuộc nguồn: Android FCM reports có impression metric theo hỗ trợ; iOS không có chung một metric “banner đã được mắt người nhìn”.
- **Click-through rate** cần xác định mẫu số (provider accepted? delivered? impressions?), không dùng cùng tên CTR với công thức khác mà không giải thích.
- **Target view** là nội dung đúng được mở thành công, khác tap raw.
- **Business completion** là thao tác trên phiếu được backend xác nhận, có thể xảy ra không qua notification.

### Ví dụ hai chiến dịch

~~~text
Campaign A: 100 accepted, 20 open → 20% open/accepted.
Campaign B: 1.000 accepted, 100 open → 10% open/accepted.

Không thể kết luận A tốt hơn B chỉ từ rate này:
  - Nội dung và độ quan trọng có thể khác.
  - A/B có thể target người dùng có mức hoạt động khác.
  - Analytics coverage và delivery windows khác.
  - User có thể hành động qua in-app inbox mà không tap.
~~~

**Mọi chỉ số phải kèm tử số, mẫu số, cohort, thời gian quan sát, loại message, nguồn và hạn chế thu thập.**

## 11. Đo latency và độ tin cậy theo chặng

| Metric | Từ mốc → mốc | Giới hạn |
|---|---|---|
| Event-to-enqueue | Backend commit → dispatch queue | Đo server-side được |
| Enqueue-to-provider | Outbox enqueue → provider accepted | Đo server-side được |
| Provider-to-client observation | Accepted → client receive event | Không phải mọi nền tảng/payload có receive callback |
| Provider-to-delivery metric | Accepted → delivered status | Tùy provider reporting, tổng hợp/rounding |
| Delivery-to-open | Delivery metric → open event | Cần join được cùng notification và time base |
| Open-to-target | Tap callback → màn hình mục tiêu loaded | Đo app trong phiên sử dụng |
| End-to-end acknowledged | Backend event → business action | Không phải tác động thuần của notification |
| Pending age | Enqueue → hiện tại chưa có outcome | Unknown khác dropped |

### SLO thay vì tuyên bố tuyệt đối

Một mục tiêu nội bộ có thể là **P95 accepted-to-observed-delivery theo cohort đo được trong 2 phút**, nhưng không thể giới thiệu thành cam kết mà FCM/APNs bảo đảm. Nếu yêu cầu an toàn/khẩn cấp cần chắc chắn có người nhận, xây **quy trình xác nhận hai chiều và fallback đa kênh được cho phép**, không dựa độc nhất vào banner push.

## 12. Một chỉ số đẹp có thể che mất nhóm không nhận được

Báo cáo 98% provider acceptance có thể đồng thời có:

- 15% installation tokens đã cũ/không còn gắn đúng account.
- Phần lớn Android user tắt notification channel có liên quan.
- iOS users đang trong Focus hoặc Scheduled Summary.
- App foreground và tự chọn không trình bày system banner.
- Đa số open events chỉ đến từ nhóm user bật analytics.
- Push TTL thấp hơn thời gian thiết bị offline.
- Collapse key thay thế những thông báo quan trọng hơn.
- Deep link mở sai tài khoản nên engagement thấp dù provider accepted.

Không gom mọi trường hợp vào “FCM không gửi”. Cần tách **routing**, **provider**, **device**, **presentation**, **interaction** và **business outcome**.

## 13. Backend: truy vết quyết định gửi trước khi trách nhà cung cấp

Một sự kiện có thể bị lọc đúng theo policy:

- User chưa bật opt-in cho loại nhắc việc tùy chọn.
- Ticket đã được xử lý hoặc bị xóa trước thời điểm dispatch.
- Người nhận không còn thuộc nhóm/tenant.
- Quiet hours, rate limit, digest hoặc dedup policy chủ động hạn chế.
- Không có installation token hợp lệ cho user.
- Event bị bỏ trong transaction vì lỗi outbox.
- Backend chưa xử lý message queue do backlog.
- User đã đọc nội dung trước khi push được gửi, hệ thống chủ động suppress thông báo đã lỗi thời.

**Bước điều tra đầu tiên không phải mở Firebase/APNs Console** mà là xác nhận backend thật sự có notification decision, target installation và send attempt.

### Audit record giả định

~~~json
{
  "notificationId": "n-42-r6",
  "domainEventId": "ticket-42-assigned-r6",
  "category": "ticket_assignment",
  "targetInstallation": "inst-pseudo-07",
  "decision": "eligible",
  "decisionReason": "assigned_to_account",
  "outboxState": "dispatched",
  "sendAttemptId": "try-1",
  "provider": "FCM",
  "providerState": "accepted",
  "providerMessageId": "projects/example/messages/123"
}
~~~

Không ghi plain `accountEmail`, device token, location GPS, body phiếu hoặc secret vào audit chung. Cho phép truy vết qua ID đã được phân quyền; raw token nên ở kho có giới hạn quyền/khả năng lưu.

## 14. Provider API: accepted, rejected và outcome chưa biết

### FCM HTTP v1

Một response thành công có thể chứa message name:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "name": "projects/example-project/messages/987654321"
}
~~~

**Ý nghĩa:** FCM đã chấp nhận message để xử lý theo contract. **Không có bằng chứng** từ response này rằng Android/iOS đã nhận, OS đã dựng notification hoặc người dùng đã mở.

Đối với một send bị network timeout **trước khi backend thấy response**, outcome có thể là **unknown provider acceptance**. Không tạo một logical notification mới để retry một cách mù quáng; cần policy dedup/TTL/notification identity, bởi push delivery không hỗ trợ exactly-once người dùng thấy.

### APNs HTTP/2

~~~text
POST /3/device/<redacted-device-token>
apns-topic: com.example.maintenance
apns-push-type: alert
apns-priority: 10

Response:
  :status: 200
  apns-id: <provider-request-uuid>
~~~

**Ý nghĩa:** APNs chấp nhận request. **Không đồng nghĩa APNs đã deliver**, device đã alert hoặc app đã mở.

### Lỗi phải phân loại

| Nguồn | Nhóm | Hành động |
|---|---|---|
| FCM invalid/unregistered token | Target không còn hợp lệ | Đánh dấu token stale, chờ client register mới |
| FCM sender/project mismatch | Sai project/credentials/environment | Sửa server config, không retry ngay cùng token |
| FCM transient unavailable/429 | Server/quota tạm thời | Retry có backoff và TTL |
| APNs 400 BadDeviceToken | Sai token/environment/payload | Sửa nguyên nhân; không retry vô hạn |
| APNs 403 provider auth | Token/certificate/key/topic không hợp lệ | Điều tra authentication |
| APNs 410 Unregistered/ExpiredToken | Token không còn active cho topic | Ngừng gửi token này theo guidance |
| APNs 413 PayloadTooLarge | Payload vượt giới hạn | Giảm payload, không tăng retry |
| APNs 429 | Quá nhiều requests | Backoff/rate limits theo hướng dẫn |
| APNs 500/503 | Tạm lỗi provider | Retry theo khuyến nghị và expiration |
| Bất kỳ provider accepted | Chỉ chấp nhận yêu cầu | Chuyển sang chặng delivery, chưa gán displayed |

**APNs `apns-id` và `apns-unique-id` không giống nhau.** `apns-id` là request identifier phục vụ đối chiếu, còn `apns-unique-id` được trả trong những điều kiện phát triển hỗ trợ delivery log; không tự giả tất cả production responses đều có `apns-unique-id`.

## 15. FCM reports: đọc được gì, không đọc được gì?

Firebase Console và báo cáo FCM có các thông tin như:

- **Sent/accepted** theo nguồn thống kê và loại chiến dịch.
- **Opened** theo những sự kiện tương tác có thể được ghi nhận.
- **Impressions** được báo cáo đối với Android trong điều kiện hỗ trợ.
- **Message delivery data** cho Android qua FCM Data API, bao gồm accepted, delayed, dropped, delivered theo định nghĩa provider.
- **BigQuery export** cho những event/delivery data đủ điều kiện, theo phiên bản SDK, cấu hình và opt-in.

### Không nhầm chênh lệch thống kê với packet loss

Theo hướng dẫn FCM, delivery data API có thể:

- Dùng dữ liệu **tổng hợp** thay vì trace từng notification.
- Làm tròn/ẩn số liệu do giới hạn privacy hoặc volume.
- Không thu đủ dữ liệu từ thiết bị không gửi diagnostics/telemetry.
- Có thể có nhiều outcome categories và không phải tổng phần trăm luôn bằng 100.
- Có độ trễ giữa lúc gửi và lúc dashboard/export cập nhật.
- Chỉ hỗ trợ một số nền tảng/message path.
- Có giới hạn riêng cho impression và open tracking.

**Một tỷ lệ “delivered” từ FCM không chứng minh 100% notifications được mắt người đọc**. Phải đọc denominator/exclusions/cửa sổ metric trước khi so với server send attempts.

### BigQuery có thể hỗ trợ nhưng không tự toàn diện

Nếu bật FCM export đúng SDK/configuration, có thể join các event theo message ID và cohort. Việc liên kết dự án, export, SDK callbacks và quyền phân tích có requirements riêng. Không tuyên một thiết bị thiếu analytics là đã không nhận message. Nếu sản phẩm thu thập thêm dữ liệu nhạy cảm, phải tuân privacy/consent/retention.

## 16. Apple Push Notifications Console: Metrics và Delivery Logs

Apple Push Notifications Console cung cấp:

- **Metrics** cho accepted, delivered, stored, discarded và một số nguyên nhân ở mức tổng hợp/đã làm tròn.
- **Delivery Logs trong development** hỗ trợ điều tra trạng thái từng message gửi tới thiết bị test, khi có identifier phù hợp.
- Công cụ gửi thử, kiểm tra cấu hình token và APNs headers trong giới hạn quyền developer account.

### Điểm phân biệt quan trọng

- Metrics có thể cho thấy **Stored — Device Offline**, **Discarded** hoặc trạng thái khác do policy/connection.
- Một message có thể **stored trước, delivered sau**, nên snapshot tại một thời điểm không phải kết luận cuối cùng.
- **Delivery Log per-message chỉ có trong môi trường development**, với điều kiện identifier, retention và tool phù hợp; không hứa điều tra được mọi push production đến từng giây qua log này.
- Aggregated delivery được APNs mô tả theo network/energy/push priority; không đồng nghĩa người dùng thấy banner.

### Ví dụ cách báo cáo đúng

~~~text
"APNs đã chấp nhận 900 yêu cầu trong cohort A.
Metrics ghi nhận 700 delivered, 100 stored,
phần còn lại thuộc những nhóm đo được khác
hoặc chưa đủ dữ liệu ở thời điểm truy vấn.
Không thể kết luận có 700 người đã đọc thông báo."
~~~

Số liệu trên là **ví dụ minh họa**, không phải Apple production metrics.

## 17. Phép đo nào app tự instrument được?

| Chặng | Android | iOS |
|---|---|---|
| Backend event/queue/provider response | Server logs độc lập | Server logs độc lập |
| SDK foreground receipt | Có callback theo loại FCM SDK/payload | UNUserNotificationCenterDelegate khi foreground với alert theo điều kiện |
| Background visible push system presentation | Nhiều notification payload được OS/FCM tự đăng, app service không luôn được gọi | APNs/OS thường trình bày alert, app không được đánh thức chỉ để chứng minh hiển thị |
| Local post requested | Log sau khi app gọi NotificationManager.notify | Log sau `UNUserNotificationCenter.add` completion |
| OS settings | NotificationManager + channel + permission | UNNotificationSettings |
| OS currently active/delivered list | API query có giới hạn, không là lịch sử đã nhìn | getDeliveredNotifications chỉ snapshot còn trong center |
| Notification tap | PendingIntent/Activity intent | didReceive UNNotificationResponse |
| Deep link success | ViewModel/router event | Scene/navigation event |
| Business action complete | Backend receipt | Backend receipt |

**Cả hai nền tảng đều không cung cấp cho app thông thường một API công khai chứng minh “người dùng đã nhìn thấy và đọc hết” một notification cụ thể.** Open event có thể là bằng chứng tương tác, còn đọc/thấy cần được diễn đạt theo các chỉ số proxy có giới hạn.

## 18. Android 13+: quyền POST_NOTIFICATIONS và trạng thái permission

Với Android 13 (API 33)+, app muốn đăng đa số thông báo không thuộc ngoại lệ cần runtime permission `POST_NOTIFICATIONS`. Nếu user từ chối, FCM provider có thể vẫn chấp nhận message nhưng app **không có quyền hiển thị thông báo thông thường**.

~~~xml
<uses-permission
    android:name="android.permission.POST_NOTIFICATIONS" />
~~~

**Xin đúng lúc:** sau khi người dùng thực sự hiểu tính năng cần thông báo, ví dụ bật **“Nhận thông báo khi phiếu được giao”**, không bắt họ cấp phép ngay splash screen khi chưa có ngữ cảnh.

### Những trạng thái cần tách

1. API level của OS.
2. Permission runtime nếu áp dụng.
3. Notification app-wide enable/disable trong Settings.
4. Channel importance và block riêng.
5. Group block hoặc user settings khác.
6. Do Not Disturb và policy presentation/lockscreen.
7. App foreground/background khi nhận.
8. Message payload type và FCM SDK behavior.

**`POST_NOTIFICATIONS` granted không bảo đảm banner**, vì channel có thể ở LOW/MIN/NONE, DND có thể hạn chế alert và notification có thể chỉ ở drawer. Ngược lại, không thấy banner chưa chứng minh permission denied.

## 19. Kotlin: lấy snapshot quyền và cấu hình channel

~~~kotlin
import android.Manifest
import android.app.NotificationManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

data class AndroidNotificationDiagnostic(
    val runtimePermissionGranted: Boolean,
    val appNotificationsEnabled: Boolean,
    val channelExists: Boolean?,
    val channelImportance: Int?,
    val channelBlocked: Boolean?
)

fun notificationDiagnostic(
    context: Context,
    channelId: String
): AndroidNotificationDiagnostic {
    val runtimeGranted =
        Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU ||
            ContextCompat.checkSelfPermission(
                context, Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED

    val appEnabled =
        NotificationManagerCompat.from(context)
            .areNotificationsEnabled()

    val manager = context.getSystemService(
        Context.NOTIFICATION_SERVICE
    ) as NotificationManager

    val channel = if (Build.VERSION.SDK_INT >= 26) {
        manager.getNotificationChannel(channelId)
    } else null

    val importance = if (Build.VERSION.SDK_INT >= 26) {
        channel?.importance
    } else null

    return AndroidNotificationDiagnostic(
        runtimePermissionGranted = runtimeGranted,
        appNotificationsEnabled = appEnabled,
        channelExists =
            if (Build.VERSION.SDK_INT >= 26) channel != null else null,
        channelImportance = importance,
        channelBlocked =
            if (Build.VERSION.SDK_INT >= 26) {
                importance == NotificationManager.IMPORTANCE_NONE
            } else null
    )
}
~~~

**Giới hạn:** snapshot này không thể xác định toàn bộ DND/OEM/presentation policy, group blocked hoặc người dùng thực sự nhìn thấy banner. Ngoài ra, callback có thể đến sau khi user đổi Settings; phải đọc lại khi cần. `channelExists=false` cũng có thể do app chưa tạo channel trong flow hiện tại, không tự kết luận FCM đã lỗi.

### Đánh giá UI

~~~text
if !runtimePermissionGranted:
    "Thông báo đang tắt ở quyền ứng dụng."
else if !appNotificationsEnabled:
    "Thông báo ứng dụng bị tắt trong cài đặt."
else if channelImportance == IMPORTANCE_NONE:
    "Loại thông báo này đang bị tắt."
else:
    "Ứng dụng được phép đăng thông báo;
     cách hiển thị còn phụ thuộc cài đặt hệ thống."
~~~

Không tự bật lại channel user đã chỉnh. Android 8+ tạo channel lần đầu với importance mặc định hợp lý, nhưng sau khi người dùng thay đổi, app không có quyền ép tăng importance chỉ bằng gọi `createNotificationChannel` lần nữa.

## 20. Android notification channels: importance khác visibility

Từ Android 8.0 (API 26), notification cần channel ID phù hợp. Nếu gửi notification tới channel không tồn tại, việc hiển thị có thể thất bại, tùy SDK/helper.

| Importance | Kỳ vọng chung | Không hứa |
|---|---|---|
| `IMPORTANCE_NONE` | Channel bị block | Sẽ có alert |
| `IMPORTANCE_MIN` | Mức rất thấp | Sẽ có banner/sound |
| `IMPORTANCE_LOW` | Ít gây gián đoạn | Sẽ heads-up |
| `IMPORTANCE_DEFAULT` | Mức thông thường | Luôn có sound/banner |
| `IMPORTANCE_HIGH` | Có thể gây chú ý mạnh hơn | Luôn heads-up dù DND/user policy |
| Importance của app/channel group | Có thể chặn thêm | Chỉ kiểm channel là đủ |

**Người dùng có quyền kiểm soát channel**, nên chẩn đoán phải dùng giá trị hiện tại, không lấy giá trị mặc định trong code.

### Thiết kế channel theo ý nghĩa

~~~text
ticket_assignments:
  Phiếu mới được giao → default/high theo chính sách và consent.

ticket_updates:
  Cập nhật phiếu → default.

background_sync:
  Đồng bộ/tiến độ → low, trừ foreground-service policy cụ thể.

marketing:
  Tin giới thiệu tùy chọn → low/default và opt-out.
~~~

Không dùng **một channel HIGH duy nhất** cho mọi thông báo, vì user có thể tắt tất cả để giảm phiền. Cũng đừng âm thầm tạo channel ID mới để vượt cài đặt người dùng đã tắt channel cũ.

## 21. Android: FirebaseMessagingService không phải bằng chứng chung cho mọi push

Với **đường FCM legacy AndroidConfig v1**, cách route thường thấy:

| App state | Notification payload | Data payload |
|---|---|---|
| Foreground | `onMessageReceived` được gọi, app quyết định hiển thị | `onMessageReceived` |
| Background | System tray được OS/FCM xử lý, **không bắt buộc gọi** `onMessageReceived` | Thường gọi `onMessageReceived` theo giới hạn delivery/background |

Message có cả notification + data khi background có thể đi vào system tray; data thường được chuyển qua Intent khi user tap, không thể suy `onMessageReceived` luôn chạy.

**Cập nhật SDK quan trọng:** tài liệu FCM hiện có **AndroidConfigV2** với callback `onNotificationReceived`/`onBackgroundSyncReceived` và contract khác. Cần đối chiếu chính xác payload/version đang dùng trước khi áp bảng legacy ở trên. Đừng viết telemetry `CLIENT_RECEIVED=false` vì thiếu một callback mà message path không bao giờ hứa gọi.

### Android service skeleton cho đường legacy

~~~kotlin
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

class MaintenanceMessagingService : FirebaseMessagingService() {
    override fun onMessageReceived(message: RemoteMessage) {
        super.onMessageReceived(message)

        val messageId = message.messageId ?: return
        val category = message.data["category"] ?: "unknown"

        // Không log body, raw token hoặc toàn bộ message.data.
        // Lưu/submit telemetry pseudonymous và consent-aware
        // nếu có evidence callback thật sự được gọi.
        recordObservedLegacyCallback(messageId, category)

        // Notification data-only/foreground có thể được render
        // nếu policy cho phép và POST_NOTIFICATIONS/channel OK.
        // Không dùng callback này để khẳng định OS đã hiển thị.
    }

    private fun recordObservedLegacyCallback(
        messageId: String, category: String
    ) {
        // Inject analytics service/DAO ở code production.
        // Không làm network/blocking lâu trong callback.
    }
}
~~~

**Đây là skeleton có chủ ý**, không tự gửi notification. Với AndroidConfigV2, code cần dùng callbacks đúng phiên bản và không copy nguyên ví dụ legacy mà không kiểm tra. Callback FCM có khoảng thời gian xử lý ngắn; tải ảnh nặng/sync dài cần mechanism nền phù hợp (như WorkManager), không giữ thread callback vô hạn.

## 22. Android: đăng notification và đánh giá kết quả đúng nghĩa

Một local notification thường dùng `NotificationCompat.Builder` và `NotificationManagerCompat.notify()`. Nếu app gọi API thành công, chỉ nói **đã yêu cầu hệ điều hành đăng**, không báo “người dùng đã nhận”.

~~~kotlin
import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

enum class NotifyAttempt {
    REQUESTED, NO_PERMISSION, APP_DISABLED, CHANNEL_BLOCKED
}

fun postTicketAssigned(
    context: Context,
    notificationIntId: Int,
    ticketId: String,
    traceId: String
): NotifyAttempt {
    val channelId = "ticket_assignments"
    val manager = context.getSystemService(
        Context.NOTIFICATION_SERVICE
    ) as NotificationManager

    if (Build.VERSION.SDK_INT >= 26) {
        manager.createNotificationChannel(
            NotificationChannel(
                channelId, "Phiếu được giao",
                NotificationManager.IMPORTANCE_DEFAULT
            )
        )
    }

    if (Build.VERSION.SDK_INT >= 33 &&
        ContextCompat.checkSelfPermission(
            context, Manifest.permission.POST_NOTIFICATIONS
        ) != PackageManager.PERMISSION_GRANTED
    ) return NotifyAttempt.NO_PERMISSION

    val compat = NotificationManagerCompat.from(context)
    if (!compat.areNotificationsEnabled()) {
        return NotifyAttempt.APP_DISABLED
    }

    if (Build.VERSION.SDK_INT >= 26 &&
        manager.getNotificationChannel(channelId)?.importance ==
            NotificationManager.IMPORTANCE_NONE
    ) return NotifyAttempt.CHANNEL_BLOCKED

    val intent = Intent(context, MainActivity::class.java).apply {
        action = "com.example.maintenance.OPEN_TICKET"
        putExtra("ticket_id", ticketId)
        putExtra("notification_trace_id", traceId)
        flags = Intent.FLAG_ACTIVITY_CLEAR_TOP or
            Intent.FLAG_ACTIVITY_SINGLE_TOP
    }

    val pending = PendingIntent.getActivity(
        context,
        notificationIntId,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )

    val notification = NotificationCompat.Builder(
        context, channelId
    )
        .setSmallIcon(android.R.drawable.ic_dialog_info)
        .setContentTitle("Bạn có phiếu mới")
        .setContentText("Mở ứng dụng để xem công việc.")
        .setContentIntent(pending)
        .setAutoCancel(true)
        .build()

    compat.notify(notificationIntId, notification)
    return NotifyAttempt.REQUESTED
}
~~~

**Giới hạn:** `MainActivity` là class giả định thuộc dự án. Cần AndroidX dependencies, icon đơn sắc production, quyền runtime/Manifest và handling `SecurityException`. Chưa kiểm tra group blocked, DND, OEM policy hoặc heads-up. `REQUESTED` chỉ là evidence của lệnh đăng, không phải delivery/impression.

**Định danh:** `notificationIntId` phải ổn định/đủ phân biệt; dùng cùng ID để update có thể làm một notification mới thay thế bản cũ. Với `PendingIntent`, extras đơn thuần không tham gia mọi phép so khớp identity; thiết kế requestCode/action/URI phù hợp để tránh sự kiện A mở vào nội dung B.

## 23. Android: tap attribution, cold start và deep link

Khi người dùng nhấn thông báo, Activity có thể khởi động lần đầu bằng `onCreate(intent)` hoặc nhận Intent mới bằng `onNewIntent(intent)` tùy cấu hình launch/task. App phải điều phối route một lần và kiểm tra quyền với ticket hiện hành.

~~~kotlin
import android.content.Intent

fun ticketIdFromNotification(intent: Intent?): String? {
    if (intent?.action !=
        "com.example.maintenance.OPEN_TICKET"
    ) return null

    return intent.getStringExtra("ticket_id")
        ?.takeIf { it.isNotBlank() }
}
~~~

Sau khi đọc `ticketId`:
1. Lấy `notification_trace_id` để đo tap nếu được phép.
2. Chặn event trùng do Activity restoration/handler kép.
3. Kiểm tra tài khoản hiện hành, quyền truy cập và session trước khi mở nội dung.
4. Với người dùng chưa đăng nhập, giữ **ID tối thiểu** trong pending route; không lưu access token.
5. Sau khi màn hình thực sự load đúng ticket mới ghi event `notification_target_opened`.
6. Nếu phiếu đã bị xóa/thu hồi quyền, hiển thị fallback chứ không trả nội dung account cũ.

**Tap khác target view:** người dùng có thể nhấn nhưng app bị lỗi, đang đăng nhập sai account hoặc deep link không còn hợp lệ. Không tính tất cả taps thành “đã đọc phiếu”.

## 24. Android active notifications và ranh giới của quan sát

`NotificationManager.getActiveNotifications()` có thể liệt kê thông báo ứng dụng đang active tại thời điểm truy vấn trong điều kiện API cho phép. **Một entry còn active không chứng minh banner đã xuất hiện hoặc user đã nhìn thấy**; vắng entry không chứng minh chưa từng giao, vì có thể bị swipe, auto-cancel, update, hết hạn hoặc OS loại bỏ.

Không đòi người dùng cấp **Notification Listener** đặc quyền đọc notifications của mọi ứng dụng chỉ để đo thông báo chính ứng dụng, trừ một use case hợp lệ đã đánh giá riêng tư rất kỹ.

### Log tối thiểu

~~~text
local_post_requested:
  notificationId
  channelId
  postAt
  appVisible?
  permissionSnapshot
  errorCode? (nếu API lỗi)
~~~

Không log nội dung nhạy cảm, raw device token hoặc cố đo “người dùng đã nhìn thấy” bằng việc notification còn trên tray.

## 25. Android FCM: priority, TTL và collapse có thể giải thích mất bản cũ

- **Priority** là một tín hiệu khẩn cấp được provider/OS diễn giải; không là bảo đảm tức thì.
- **TTL** quy định message có còn cần giao khi người dùng online lại không.
- **Collapse key** có thể thay thế các pending messages liên quan, do đó một bản cũ có thể bị mất đúng ý đồ.
- **Doze/App Standby/Battery Saver** có thể trì hoãn quá trình.
- **Data-only background** chịu window và cơ chế xử lý khác visible notification; không hứa callback luôn chạy.
- **FCM notification delegation** và SDK version có thể thay đổi routing/proxy/measurement.

Ví dụ:

~~~text
08:00 n-42-r6 = Phiếu #42 được giao.
08:01 n-42-r7 = Phiếu #42 đổi thời hạn.
08:02 n-42-r8 = Phiếu #42 bị thu hồi.
Thiết bị offline đến 08:10.

Nếu cùng collapse key "ticket-42" và điều kiện
provider cho phép: có thể chỉ giao r8.
Không tự kết luận r6 mất do lỗi mạng.
~~~

Không collapse nếu từng event phải giữ riêng để người dùng thấy/audit. **In-app inbox** lưu đúng lịch sử cần thiết; push có thể chỉ là lời mời mở inbox.

### High priority không phải cách vượt permission

FCM high-priority không được dùng bừa cho mọi cập nhật marketing hoặc để chống Do Not Disturb, user block, channel importance thấp. Các cơ chế Android có thể giảm priority/throttle hoặc giới hạn execution khi pattern không phù hợp. Với việc cần xác nhận khẩn cấp, dùng business acknowledgment/fallback, không dựa một push.

## 26. Android: background processing và nhóm notification

Khi callback FCM được gọi, cửa sổ xử lý tương đối ngắn; không fetch ảnh/hàng MB hoặc chạy network dài trực tiếp trước khi hiển thị. Dùng WorkManager khi cần công việc bền vững. Tuy nhiên WorkManager cũng là deferrable scheduler, **không hứa** nội dung notification sẽ tải xong đúng giây.

Notification grouping và replacement cần đo riêng:

- Nhiều provider messages có thể hiển thị thành một group summary.
- `notify(sameId, ...)` thay notification hiện có.
- Channel LOW/MIN/NONE hoặc DND/OS policy có thể ngăn heads-up.
- User đã xem nội dung trong app nên app chủ động cancel thông báo đã lỗi thời.
- Foreground-service/ongoing notifications có quy tắc đặc biệt; không tính như alert thông thường.

### Cách điều tra

Kiểm tra payload type, app state, SDK path (legacy vs AndroidConfigV2), priority, TTL, collapse key, `POST_NOTIFICATIONS`, app/channel importance, group, DND và khả năng callback thực sự được gọi; **đừng quy tất cả cho Doze chỉ vì thiếu onMessageReceived**.

## 27. iOS: authorization có nhiều mức, không chỉ allow/deny

| UNAuthorizationStatus | Ý nghĩa | Không suy |
|---|---|---|
| `.notDetermined` | Chưa hỏi | User đã chặn |
| `.denied` | Từ chối thông báo thông thường | APNs token chắc sai |
| `.authorized` | Được cho phép loại tương tác tương ứng | Banner/sound chắc xuất hiện |
| `.provisional` | Có thể gửi quietly theo policy | Full visible alert đã được cấp |
| `.ephemeral` | Quyền tạm trong App Clip khi áp dụng | Full permission vĩnh viễn |

Ngoài authorization, `UNNotificationSettings` có cấu hình alert/sound/badge và loại presentation. User có thể thay đổi sau lần xin đầu; app phải đọc snapshot hiện tại khi troubleshoot.

### Swift: đọc quyền hiện hành

~~~swift
import UserNotifications

struct IOSNotificationDiagnostic {
    let authorization: UNAuthorizationStatus
    let alerts: UNNotificationSetting
    let sounds: UNNotificationSetting
    let badges: UNNotificationSetting
}

func readNotificationDiagnostic() async
    -> IOSNotificationDiagnostic {

    let settings = await UNUserNotificationCenter
        .current()
        .notificationSettings()

    return IOSNotificationDiagnostic(
        authorization: settings.authorizationStatus,
        alerts: settings.alertSetting,
        sounds: settings.soundSetting,
        badges: settings.badgeSetting
    )
}
~~~

**Điều code không cho biết:** Focus đang bật hay tắt, notification cụ thể đã hiện banner chưa, người dùng có nhìn thấy không. Authorization authorized cũng không loại trừ Scheduled Summary hoặc lock-screen privacy.

### Xin quyền theo nhu cầu

~~~swift
import UserNotifications

func requestVisibleNotifications() async -> Bool {
    do {
        return try await UNUserNotificationCenter
            .current()
            .requestAuthorization(
                options: [.alert, .sound, .badge]
            )
    } catch {
        return false
    }
}
~~~

Xin permission khi user đã hiểu lợi ích, ví dụ lúc bật theo dõi phiếu. Nếu user denied, mở luồng giải thích Settings theo lựa chọn, không spam dialog bất khả dụng. Provisional là flow có semantics riêng, không coi là full alert consent.

## 28. iOS: `UNUserNotificationCenterDelegate` và tap

Đối với alert trong **foreground**, app có thể quyết định presentation trong `willPresent`. Khi user nhấn notification, `didReceive` cho biết action/tap đã được xử lý.

~~~swift
import Foundation
import UserNotifications

final class MaintenanceNotificationDelegate:
    NSObject, UNUserNotificationCenterDelegate {

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        willPresent notification: UNNotification
    ) async -> UNNotificationPresentationOptions {
        let traceId = notification.request.identifier
        recordForegroundCallback(traceId)
        return [.banner, .list]
    }

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        didReceive response: UNNotificationResponse
    ) async {
        let userInfo = response.notification
            .request.content.userInfo

        guard let ticketId = userInfo["ticket_id"] as? String
        else { return }

        // Production: dispatch to MainActor router, check
        // account/session/authorization before opening.
        await safelyHandleTicketRoute(ticketId)
    }

    private func recordForegroundCallback(_ traceId: String) {
        // Consent-aware analytics; no raw userInfo logging.
    }

    private func safelyHandleTicketRoute(
        _ ticketId: String
    ) async {
        // Inject real router/repository; demo placeholder.
    }
}
~~~

**Tích hợp:** gắn `UNUserNotificationCenter.current().delegate` sớm trong app launch, giữ owner sống và xử lý Swift concurrency đúng deployment target. `willPresent` chỉ là **foreground callback**, không thể dùng sự vắng mặt của callback này trong background để kết luận push thất bại. Returning `[.banner, .list]` là ý định presentation, không chứng minh người dùng đã nhìn thấy.

`didReceive` là bằng chứng tương tác theo callback, không phải business completion. Tap có thể mở sai tài khoản nếu app không kiểm tra `ticketId` với quyền backend, nên **không tin payload userInfo như authorization**.

## 29. iOS APNs device token, topic và environment

APNs routing cần tương thích:

- Push Notifications capability/provisioning entitlement.
- App bundle identifier/topic.
- Device token đúng môi trường sandbox/production.
- Server API endpoint tương ứng.
- Authentication key/certificate/Team ID/Key ID.
- Headers `apns-push-type`, `apns-topic` và priority hợp lệ.
- Token rotation/uninstall/reinstall và mapping installation ↔ account.
- Nếu dùng Firebase bridge iOS, FCM registration token phải liên kết APNs token đúng config SDK.

**APNs token/FCM token không phải identity user.** Backend phải quản lý mapping nhiều thiết bị/một tài khoản, logout/reassign và loại bỏ token stale. Không ghi raw tokens vào analytics/logs; nếu cần gửi thì lưu trong kho server đã phân quyền.

## 30. APNs headers, expiration và collapse

| Header | Nghĩa | Vấn đề thường gặp |
|---|---|---|
| `apns-topic` | Bundle/topic tương ứng token | Provider reject nếu không khớp |
| `apns-push-type` | Alert, background hoặc type khác | Sai type gây reject/xử lý khác kỳ vọng |
| `apns-priority` | Mức ưu tiên theo loại push | Không vượt Focus/user policy |
| `apns-expiration` | Thời hạn giữ message | Offline lâu làm message hết hạn |
| `apns-collapse-id` | Có thể thay thế pending cùng group | Bản cũ không được giao |
| `apns-id` | Request correlation | Không phải proof người dùng thấy |

Với visible alert dùng `alert` theo contract; với silent background dùng `background` và priority hợp lệ. **Không tăng priority sai để đánh thức app tùy ý.** Một reminder hết hạn lúc 08:30 và thiết bị offline qua 08:30 có thể được drop đúng nghiệp vụ, không là lỗi delivery.

## 31. iOS Focus, Scheduled Summary, foreground presentation

iOS có nhiều cơ chế không tạo banner tức thì dù provider đã chấp nhận và thiết bị đã nhận:

- **Focus** lọc/cắt giảm gián đoạn trong một khoảng.
- **Scheduled Summary** trì hoãn các thông báo phù hợp đến kỳ tổng hợp.
- Người dùng tắt banner/sound, chỉ để Notification Center.
- Lock-screen privacy ẩn nội dung hoặc tắt hiển thị.
- Thread grouping làm nhiều notification trông thành một cụm.
- App foreground tự chọn hiển thị in-app state thay vì system banner.
- Một số loại **Time Sensitive** có behavior riêng khi được quyền; **Critical Alerts** cần entitlement đặc biệt.

**Không đề xuất vượt Focus/DND bằng cách đổi mọi thông báo thành critical.** Thiết kế tôn trọng lựa chọn của người dùng và có hộp thư trong ứng dụng.

## 32. iOS local notifications: scheduled khác displayed

~~~swift
import UserNotifications

func scheduleTicketReminder(
    notificationId: String,
    ticketId: String
) async throws {
    let content = UNMutableNotificationContent()
    content.title = "Nhắc kiểm tra phiếu"
    content.body = "Mở ứng dụng để xem công việc."
    content.userInfo = ["ticket_id": ticketId]

    let request = UNNotificationRequest(
        identifier: notificationId,
        content: content,
        trigger: UNTimeIntervalNotificationTrigger(
            timeInterval: 30, repeats: false
        )
    )

    try await UNUserNotificationCenter.current()
        .add(request)
}
~~~

`add()` thành công xác nhận **yêu cầu đã được OS nhận để lập lịch**; không chứng minh banner sẽ hiện chính xác sau 30 giây. `getPendingNotificationRequests` và `getDeliveredNotifications` là các snapshot; delivered list rỗng **không** chứng minh thông báo chưa từng xuất hiện (có thể đã được mở/xóa). Một delivered entry **không chứng minh** user đã nhìn thấy nội dung.

## 33. iOS silent/background push và Service Extension

Silent/background pushes chỉ gợi ý app làm mới; Apple không bảo đảm delivery/wake-up. Không tính chúng vào tỷ lệ **visible banner impressions**. Nếu nhiệm vụ quan trọng cần server xác nhận, giữ domain state và sync khi app được thực thi thay vì dựa vào silent push.

Notification Service Extension có thể chỉnh visible alert khi payload `mutable-content` được hỗ trợ. Extension không được gọi cho mọi notification, có execution limit và có thể bị OS bỏ qua; vắng callback của extension **không tự chứng minh APNs không giao**. Một số SDK dùng extension để export delivery analytics, nên cần nêu coverage rõ.

## 34. Đối chiếu một notification qua FCM/APNs và app

~~~mermaid
sequenceDiagram
    participant S as Backend
    participant P as FCM/APNs
    participant O as Device OS
    participant A as Ứng dụng
    participant U as Người dùng
    S->>S: Commit event + notification decision
    S->>P: Send attempt
    P-->>S: Accepted ID (không phải displayed)
    alt Device reachable + provider giao
        P->>O: Push notification
        Note over O: Permission/channel/Focus/Summary
        opt OS tự trình bày visible alert
            O-->>U: Banner/tray/center theo policy
        end
        opt Có app callback theo message path
            O->>A: Receive observation
        end
        U->>O: Tap notification nếu có
        O->>A: Launch/action callback
        A->>S: Fetch authorized ticket
        S-->>A: Nội dung hợp lệ hoặc 403/404
        A-->>U: Đúng màn hình hoặc fallback
    else Dropped/expired/offline
        Note over P,O: Không có guarantee callback
    end
~~~

**Điểm đo tối thiểu:** backend send/response, device/app callback khi thực sự có, notification settings khi debug, open callback và server/domain screen viewed/ack. Đừng tạo một synthetic “delivered” event từ sự vắng mặt hoặc giả định.

## 35. Dashboard theo cohort: không so iOS với Android thiếu điều kiện

Một dashboard thông báo có ích nên cho lọc theo:

- App version và SDK FCM/APNs integration path.
- OS version/target SDK và model/OEM/device class.
- Android notification permission, channel và app state (khi có evidence).
- iOS authorized/provisional/denied, Focus-related symptoms do user khai báo chứ không tự đoán.
- Foreground, background, terminated, offline/online tại thời điểm có thể quan sát.
- Notification type: alert, data-only, silent, local, campaign, transactional.
- Push priority, TTL, collapse key và category/thread.
- Provider/environment: FCM AndroidConfig v1/v2, FCM-to-APNs, direct APNs sandbox/production.
- Lượng người dùng đã bật measurement/analytics consent.
- Target installations, unique recipients, logical notification IDs và attempts (các mẫu số tách riêng).

### Chọn cửa sổ quan sát

Một sự kiện gửi lúc 23:59 có thể được giao lúc 00:05 ngày hôm sau. Nếu dashboard phân chia ngày theo `sendAt` còn open theo `openAt`, so số thô cùng ngày sẽ tạo tỷ lệ sai. Chọn **send cohort** rồi join outcomes trong cửa sổ đủ dài, công bố grace period và trễ ingest.

**Không so observed Android delivery trong một SDK callback path với iOS aggregated APNs delivered rồi nói nền tảng nào tốt hơn**, vì định nghĩa, phạm vi quan sát và cách đếm khác nhau.

## 36. Quy trình điều tra "không xuất hiện": truy vết từ trái sang phải

~~~mermaid
flowchart TD
    A["User báo không thấy notification"] --> B{"Backend event đã commit?"}
    B -->|"Không"| C["Không phải push failure: điều tra domain event"]
    B -->|"Có"| D{"Có notification decision + target?"}
    D -->|"Không"| E["Eligibility, opt-out, audience, quiet hours"]
    D -->|"Có"| F{"Có provider send attempt?"}
    F -->|"Không"| G["Outbox, worker, auth, queue backlog"]
    F -->|"Có"| H{"Provider accepted?"}
    H -->|"Không"| I["Token/topic/credentials/payload/quotas"]
    H -->|"Có"| J{"Provider delivery evidence?"}
    J -->|"Stored/delayed/dropped"| K["TTL, device offline, priority, power"]
    J -->|"Yes/unknown"| L{"Permission/presentation policy?"}
    L -->|"Blocked/quiet"| M["Settings, channel, Focus, Summary, foreground"]
    L -->|"Allowed/unknown"| N{"Notification active/visible per evidence?"}
    N -->|"No/unknown"| O["SDK path, OS, collapse, grouping, telemetry gaps"]
    N -->|"Yes"| P{"User tap arrived?"}
    P -->|"Không"| Q["Không suy chưa đọc; UX/copy/timing/opt-out"]
    P -->|"Có"| R{"Deep link thành công?"}
    R -->|"Không"| S["Cold start, auth, owner, route/deleted ticket"]
    R -->|"Có"| T["Đo target view/business conversion"]
~~~

**Tại mỗi nút: nếu chưa có evidence, gắn UNKNOWN và điều tra thêm.** Không nhảy từ “FCM accepted” sang “do điện thoại tắt pin tối ưu” nếu chưa có dữ liệu.

## 37. Incident runbook: hỏi thông tin người dùng ít nhưng đủ

Khi nhận phản ánh, nên xin/đọc các thông tin **không nhạy cảm**:

1. **Loại notification:** phiếu mới, cập nhật, tin nhắc hoặc sync status.
2. **Khoảng thời gian:** user kỳ vọng nhận khi nào, có thể cộng trừ vài phút.
3. **App và OS version**, model nếu liên quan.
4. **Thiết bị chính**: đang foreground/background, đang mở màn hình nào.
5. **Tình trạng thông báo:** banner không hiện, tray/center trống, không có sound hay tap mở sai — đây là các lỗi khác nhau.
6. **OS permission/channel/summary**, ưu tiên đọc snapshot tại thời điểm kiểm tra; không yêu cầu user chia sẻ toàn bộ notifications của điện thoại.
7. **Mạng và pin** khi sự cố xảy ra nếu user nhớ (không bắt buộc).
8. **Notification ID từ hệ thống nội bộ** hoặc phiếu #42 theo quyền truy cập, không yêu cầu gửi token APNs/FCM.

### Những câu hỏi gợi ý

~~~text
"Bạn không thấy banner hay cũng không có thông báo
trong Trung tâm thông báo/khay thông báo?"

"Lúc đó ứng dụng đang mở trên màn hình hay ở nền?"

"Hiện tại loại thông báo Phiếu mới có đang bật
trong cài đặt của ứng dụng và thiết bị không?"
~~~

Không hỏi người dùng tắt toàn bộ Focus/DND hoặc chia sẻ ảnh màn hình chứa thông tin cá nhân nếu không cần. Với thông báo chứa thông tin bảo mật, cố gắng tái hiện bằng dữ liệu thử thay vì dữ liệu thật.

## 38. Bước 1–4: xác định lỗi trước khi message tới provider

### Bước 1 — Backend event

Kiểm tra bản ghi phiếu và revision, người được giao, thời điểm commit. Một UI đã cập nhật không có nghĩa event push được tạo nếu hệ thống chỉ hỗ trợ polling.

### Bước 2 — Eligibility và policy

Kiểm tra opt-in/opt-out, categories, quiet hours, dedup, digest, rate limit, quyền nhận theo tenant và user status. Nếu policy chặn có chủ ý, đây là **suppressed**, không là delivery failure. Người dùng nên có tùy chọn xem notification settings và in-app inbox.

### Bước 3 — Recipient mapping

Một account có thể có 0, 1 hoặc nhiều installations. Verify `installationId` thuộc đúng user/tenant, token còn mới, session logout xử lý đúng. Không nhầm user ID với FCM/APNs token.

### Bước 4 — Provider request/response

Kiểm tra HTTP response, provider ID, TTL, collapse, priority, topic, environment và error code. Provider accepted là tín hiệu dừng điều tra **server send path**, nhưng chưa thể kết luận device/user-visible path.

### Điểm bàn giao

Khi provider rejects, giải quyết lỗi backend/target trước. Không đề nghị user khởi động lại máy để sửa APNs `BadDeviceToken` hay FCM project credential mismatch.

## 39. Bước 5–7: device nhận chưa chắc OS hiển thị

### Bước 5 — Transport/delivery

- Với FCM: xem Data API/BigQuery nếu SDK/config/corpus đủ điều kiện.
- Với APNs: xem Metrics; trong development có thể tra Delivery Log qua identifier phù hợp.
- Xác định pending, delayed, dropped, expired, stored, delivered **theo định nghĩa nguồn**.
- Nếu không có dữ liệu per message ở production, ghi **UNKNOWN** thay vì invent trạng thái delivered/failed.

### Bước 6 — Permission và presentation

**Android:** POST_NOTIFICATIONS, areNotificationsEnabled, channel existence/importance, group, DND, foreground presentation, app notifications disabled, notification delegation.

**iOS:** authorization status, alert/sound settings, provisional, Scheduled Summary, Focus, foreground delegate, lockscreen privacy, grouping. App không nên tự khẳng định có thể đọc chính xác mọi Focus/OS decision.

### Bước 7 — Payload và local rendering

Đọc `notification` vs `data-only`, SDK path, missing channel/icon, conversion logic, UI suppressed do app foreground, crash hoặc lỗi xử lý callback. Nếu code server gửi silent push, không mong system alert.

**Cùng một thiết bị:** gửi một local notification do user chủ động yêu cầu trong môi trường test và một remote notification test theo đường provider có thể giúp phân biệt permission/presentation với transport. Không dùng thao tác test này để bypass opt-out production.

## 40. Bước 8–10: người dùng nhận nhưng không có tương tác

### Bước 8 — Có notification trong center/tray?

Một ảnh chụp hợp lệ ở thời điểm test có thể cung cấp bằng chứng hiển thị, nhưng không là telemetry lịch sử mọi lần. Nếu chỉ có user report “không banner”, phải hỏi thêm có trong Notification Center không; hai trường hợp khác nhau.

### Bước 9 — Có tap event?

- Không có tap không chứng minh không được giao.
- Tap event từ analytics có thể đến muộn/thiếu do offline hoặc opt-out.
- Tap có thể là action button (mark done, snooze) thay vì mở app.
- Một user nhận nhiều thông báo về cùng ticket có thể tap một cái; đếm unique per ID/category rõ ràng.

### Bước 10 — Route và business outcome

Sau tap, router có thể không mở đúng ticket vì auth, account switch, phiên hết hạn, deleted/renamed resource, race giữa revision và navigation. Tách metrics **open callback**, **target view** và **business action** để không đổ lỗi delivery cho navigation bug.

### Phân loại nguyên nhân gốc

~~~text
NOT_GENERATED
TARGET_NOT_ELIGIBLE
TOKEN_STALE_OR_WRONG_OWNER
PROVIDER_REJECTED
PROVIDER_DELAYED_OR_EXPIRED
CLIENT_CALLBACK_NOT_APPLICABLE
APP_PERMISSION_BLOCKED
CHANNEL_OR_PRESENTATION_SILENCED
OS_POLICY_QUIET_OR_GROUPED
APP_POSTING_BUG
TAP_NOT_OBSERVED
DEEP_LINK_AUTH_OR_ROUTING
METRICS_COVERAGE_UNKNOWN
~~~

Mỗi incident có thể có nhiều nguyên nhân; đừng ép thành một code duy nhất nếu evidence chưa đủ.

## 41. Điều tra "FCM accepted nhưng Android không thấy banner"

Một flow chuẩn:

~~~text
1. FCM request accepted? Có → provider send path hoạt động.
2. Android API 33+ POST_NOTIFICATIONS? Denied?
   → Có thể giải thích vì sao alert thông thường không hiển thị.
3. App notifications enabled? Channel importance?
   → Channel NONE/LOW có thể không hiện heads-up.
4. Message notification/background legacy?
   → Không mong onMessageReceived luôn chạy.
5. App đang foreground?
   → App có thể không đăng system notification.
6. TTL/collapse/grouping?
   → Có thể đã hết hạn hoặc bị replace.
7. Doze/network/OEM?
   → Chỉ khẳng định khi có evidence.
8. In-app inbox còn item?
   → Giữ nhiệm vụ trong app bất kể push.
~~~

Nếu user vừa bật POST_NOTIFICATIONS **sau khi thông báo cũ đã bị drop/suppressed**, không được hứa OS sẽ hiện lại toàn bộ các notification trước đó. Backend có thể gửi **một thông báo mới** khi có event/ý định hợp lệ, không spam bù các sự kiện đã đọc.

## 42. Điều tra "APNs accepted nhưng iPhone không hiện banner"

~~~text
1. APNs HTTP 200? Chỉ accepted.
2. Topic/token đúng sandbox/production?
3. APNs Metrics/Development Delivery Log có stored/delivered?
4. iOS authorization: denied/provisional/authorized?
5. Alert/sound settings, Focus, Scheduled Summary?
6. App foreground: willPresent options có được chọn?
7. App background: không bắt buộc có willPresent callback.
8. Có nằm trong Notification Center không?
9. User tap action và deep link hoạt động không?
10. Nếu chưa có evidence rõ: UNKNOWN, không đổ lỗi Focus.
~~~

Nếu iOS đã cho phép nhưng người dùng chỉ muốn quiet delivery, điều chỉnh UI/feature phù hợp thay vì tìm cách bypass. **APNs delivered không chứng minh banner được nhìn thấy.**

## 43. Token rotation, logout, account switch và stale targets

Một installation có thể đổi account hoặc token:

~~~text
T0: Android installation D đăng nhập worker-A.
T1: Backend lưu token D → account A.
T2: A logout, worker-B login trên D.
T3: Backend chưa gỡ mapping cũ, gửi thông báo A tới D.
T4: Push accepted/delivered, nhưng B không có quyền đọc phiếu A.
~~~

**Hành vi đúng:**
- Backend xóa/thu hồi subscription A gắn với D khi logout theo policy.
- Trong giai đoạn đua, payload notification không chứa tên/địa chỉ/nội dung private của A.
- Client deep link phải check account + backend auth, từ chối route hoặc yêu cầu đổi đúng account.
- Nếu ứng dụng đăng nhập lại A, token mapping mới được đồng bộ theo contract.
- Dedupe và telemetry phân biệt bản tin gửi nhầm target với lỗi provider.
- Không dùng FCM/APNs token làm session credential hoặc chứng cứ sở hữu tài khoản.

**Một push tới nhầm thiết bị dù đã provider-delivered vẫn là sự cố riêng tư**, không được tính thành thành công nghiệp vụ.

## 44. Retry, duplicate, collapse và expired message

Số lần gửi provider có thể lớn hơn số logical notifications do retry. Cần tránh tự nhân đôi nội dung:

- Notification ID giữ ổn định qua retries cùng logical event.
- Attempt ID thay đổi mỗi lần gửi để phân tích.
- Backend dedupe theo event/target/policy; provider collapse theo semantics từng platform.
- Android `notify` stable system ID có thể update entry; iOS `threadIdentifier`/collapse khác nhau, không giả một API chung.
- Khi user đã xử lý ticket, app có thể cancel/gỡ reminder cũ hoặc server ngừng gửi.
- Message hết TTL hợp lý được coi expired theo business policy, không gửi lại như tin mới.
- Push không bảo đảm exactly-once delivery hoặc exactly-once viewing.
- Một item inbox có thể giữ trạng thái đã xem, trong khi notification push bị trì hoãn rồi mới đến. App phải có guard để không hiện thông báo lỗi thời nếu có cơ chế phù hợp.

### Vì sao gửi lại vô hạn gây hại?

Spam tạo mỏi mệt, người dùng tắt cả channel/app, giảm engagement, tăng quota/load và có thể làm hệ thống điều chỉnh priority. Cần incident triage, chứ không chỉ tăng số lần gửi.

## 45. Quyền riêng tư, consent và tính minh bạch của đo lường

Telemetry notification có thể tiết lộ lịch làm việc, thói quen online, thời điểm về nhà, tình trạng công việc hoặc thiết bị. Hãy thiết kế:

- Chỉ thu message/campaign/installation keys cần cho diagnostics, giảm khả năng liên kết tới người thật.
- Không log raw APNs/FCM device token, access token, body phiếu, ảnh, tọa độ hoặc nội dung khách hàng.
- Giới hạn retention và số người có quyền tra per-message diagnostics.
- Tôn trọng lựa chọn analytics consent và các hạn chế thu thập của Firebase/Apple; missing analytics không được ép thành failed.
- Không theo dõi hành vi người dùng bằng notification listener của toàn hệ thống nếu không có mục đích và quyền chính đáng.
- Giữ nhóm production và sandbox riêng để tránh vô tình gửi thông báo nhạy cảm tới thiết bị test.
- Kiểm tra quyền tài khoản trước khi hiển thị nội dung private ở notification body và sau khi tap.
- Không dùng banner push làm nguồn duy nhất cho cảnh báo an toàn/sức khỏe/sự cố đòi acknowledgment.
- Với trường hợp cần thông báo đã đọc chính thức, xây **user acknowledgement** có backend receipt, không dựa vào impression/tap như bằng chứng đã đọc.
- Tránh tự động yêu cầu screenshot chứa tất cả notifications, số điện thoại, tên người dùng hoặc token để debug.

### Câu trả lời trung thực cho support

~~~text
"Chúng tôi xác nhận hệ thống gửi đã được nhà cung cấp
tiếp nhận. Tuy nhiên thông tin này chưa chứng minh
thông báo đã hiển thị trên điện thoại. Tôi sẽ kiểm tra
quyền thông báo, cài đặt loại thông báo và trạng thái
phân phối còn quan sát được."
~~~

Không chia sẻ `notificationId`/provider IDs chi tiết với người không được quyền xem nếu chúng có thể dùng để suy tài nguyên riêng tư.

## 46. Accessibility và thiết kế chống bỏ lỡ thông tin

- Notification text phải rõ **hành động**: “Phiếu mới được giao — xem trong ứng dụng”, không chỉ “Bạn có thông báo”.
- Channel/topic naming ngắn gọn; giải thích người dùng có thể tắt riêng từng loại.
- Tránh dùng chỉ icon/màu/sound để phân biệt mức quan trọng.
- Khi app foreground, có in-app snackbar/banner accessible và một inbox trong app nếu OS banner không xuất hiện.
- Screen reader đọc title/body/action có ý nghĩa; không spam thông báo với cùng ticket.
- Deep link focus đúng heading, không chuyển liên tục khi người dùng đang nhập dữ liệu.
- Font scale/Dynamic Type lớn không cắt nội dung và nút; hỗ trợ VoiceOver/TalkBack khi action button/cold start.
- DND/Focus là lựa chọn người dùng; không ép tắt nếu có lựa chọn xem trong app.
- Với notification có âm thanh/visual khác nhau, không suy thiết bị im lặng = không giao.
- Những thay đổi nghiệp vụ quan trọng vẫn nằm trong danh sách công việc/in-app inbox.

### Microcopy khi user bật thông báo

~~~text
"Nhận cập nhật phiếu quan trọng"
Ứng dụng sẽ gửi thông báo khi phiếu được giao hoặc
thay đổi. Cách hiển thị có thể khác nhau theo cài
đặt thiết bị, Focus và quyền của bạn.
[Bật thông báo] [Để sau]
~~~

Đừng hứa “bật lên sẽ không bao giờ bỏ lỡ” vì push luôn có giới hạn giao nhận.

## 47. Ma trận kiểm thử 80 ca giao nhận, tương tác và điều tra

Ma trận là **kế hoạch**, không phải kết quả đã chạy. Mỗi ca cần ghi **NOT RUN** cho đến khi thật sự thực thi và có bằng chứng. Với kết quả không thể quan sát do OS/provider, ghi **UNKNOWN/NOT OBSERVABLE**, không tự gán FAIL.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| NT-01 | Backend chưa commit assignment | Không phát sinh notification từ event chưa tồn tại |
| NT-02 | Assignment commit, outbox chưa tạo | Tìm lỗi event-to-outbox, không đổ provider |
| NT-03 | User opt-out loại marketing | Suppressed đúng policy, không gọi delivery failure |
| NT-04 | User thuộc nhiều installations | Một logical event có nhiều target deliveries |
| NT-05 | Không có registration token hợp lệ | Không tạo send request vô ích |
| NT-06 | Outbox queued nhưng dispatcher chưa chạy | Không báo provider accepted |
| NT-07 | Backend retry một provider request | Attempt ID khác logical notification ID |
| NT-08 | FCM trả message name/HTTP success | Chỉ provider accepted, chưa displayed |
| NT-09 | APNs trả HTTP 200/apns-id | Chỉ provider accepted, chưa delivered |
| NT-10 | APNs trả apns-unique-id ở development | Query Delivery Log khi môi trường hỗ trợ |
| NT-11 | APNs development log không tồn tại ở production | Không giả có trace per-message production |
| NT-12 | FCM invalid/unregistered token | Token stale, không retry mù |
| NT-13 | APNs 410 Unregistered | Stop sending old token theo guidance |
| NT-14 | APNs BadDeviceToken | Check environment/topic, không restart máy để sửa |
| NT-15 | APNs 403 provider auth | Sửa key/certificate, không hỏi quyền thiết bị |
| NT-16 | APNs 429/5xx transient | Retry/backoff có giới hạn |
| NT-17 | Token/campaign mapping vào sai account | Chặn giao dữ liệu riêng tư, sửa subscription |
| NT-18 | Người dùng cài lại app | Installation/token mapping được cập nhật |
| NT-19 | Token refresh callback | Backend đồng bộ mapping, không log raw token |
| NT-20 | FCM dashboard rounding/missing data | Không ép các phần trăm cộng 100 |
| NT-21 | FCM BigQuery export không bật | Không giả có delivery rows |
| NT-22 | Device tắt analytics consent | Missing event không được coi failed delivery |
| NT-23 | Android 13+ POST_NOTIFICATIONS denied | Không hứa system alert bình thường hiển thị |
| NT-24 | Android permission được cấp sau notification cũ | Không hứa cũ sẽ tự hiện lại |
| NT-25 | Android app notifications disabled | Báo cài đặt ứng dụng, không lỗi transport |
| NT-26 | Android 8+ chưa tạo channel ID | Phát hiện posting/config lỗi |
| NT-27 | Android channel importance NONE | Không mong banner |
| NT-28 | Android channel LOW | Không mong heads-up chắc chắn |
| NT-29 | Android channel HIGH nhưng DND | Không hứa heads-up vượt DND |
| NT-30 | Android channel group blocked | Không bỏ qua block cấp group |
| NT-31 | User sửa channel settings | App không âm thầm nâng importance |
| NT-32 | Android foreground + legacy FCM notification | onMessageReceived có thể chạy theo path |
| NT-33 | Android background + legacy notification | System tray path, onMessageReceived không bắt buộc |
| NT-34 | Android background + legacy mixed payload | Data qua tap Intent, không gán receive callback tự động |
| NT-35 | AndroidConfigV2 callback path | Test đúng API/version, không áp legacy mặc định |
| NT-36 | Android FCM data-only, app bị hạn chế nền | Không bảo đảm callback và notification |
| NT-37 | Android FCM onMessageReceived xử lý quá lâu | WorkManager/bounded processing, tránh crash |
| NT-38 | Android Doze/App Standby trì hoãn | Không quy thành permanent loss khi chưa có evidence |
| NT-39 | Android FCM high priority bị misuse | Không hứa luôn immediate |
| NT-40 | TTL hết khi thiết bị offline | Message không phải lúc nào cũng giao sau reconnect |
| NT-41 | Collapse key cùng ticket | Có thể chỉ nhận phiên bản cuối, không báo lost bất thường |
| NT-42 | Android notify cùng system ID | Entry được update/replace theo policy |
| NT-43 | Android notification grouping | Group summary khác số logical messages |
| NT-44 | `getActiveNotifications()` rỗng | Không kết luận chưa từng hiện |
| NT-45 | Android tap từ cold start | Intent được xử lý một lần, route đúng |
| NT-46 | Android tap khi Activity đang sống | onNewIntent/launch mode được handle |
| NT-47 | Android duplicate tap/restoration | Không double-count unique opener |
| NT-48 | Android pendingIntent requestCode trùng | Không mở nhầm ticket A thành B |
| NT-49 | Android POST_NOTIFICATIONS granted nhưng channel NONE | Không báo notification xuất hiện |
| NT-50 | iOS `.notDetermined` | Hỏi đúng ngữ cảnh, không coi denied |
| NT-51 | iOS `.denied` | Giải thích Settings, giữ in-app inbox |
| NT-52 | iOS `.provisional` | Quiet delivery, không giả full banner |
| NT-53 | iOS `.authorized` + sound disabled | Không hứa nghe tiếng |
| NT-54 | iOS Focus bật | Có thể không có banner tức thì |
| NT-55 | iOS Scheduled Summary | Notification có thể bị trì hoãn |
| NT-56 | iOS lockscreen privacy | Không lộ dữ liệu nhạy cảm |
| NT-57 | iOS foreground willPresent trả [] | App chọn không trình bày banner |
| NT-58 | iOS foreground willPresent `.banner` | Chỉ yêu cầu presentation, không proof seen |
| NT-59 | iOS background alert, willPresent không gọi | Không coi push failure |
| NT-60 | iOS didReceive response từ notification tap | Track interaction, kiểm tra route |
| NT-61 | iOS tap action button thay vì default | Ghi đúng action, không gán tất cả thành target view |
| NT-62 | iOS `getDeliveredNotifications()` rỗng | Không khẳng định chưa từng delivered |
| NT-63 | iOS local notification add thành công | Scheduled, chưa chắc displayed |
| NT-64 | iOS silent/background push | Không tính visible impression |
| NT-65 | iOS Service Extension không gọi | Kiểm tra payload/path, không suy APNs failed |
| NT-66 | iOS APNs sandbox vs production mismatch | Provider error/target đúng môi trường |
| NT-67 | iOS topic mismatch | Phân loại provider reject |
| NT-68 | iOS expiration trước device online | Không gửi notification đã lỗi thời |
| NT-69 | iOS collapse-id thay thông báo cũ | Không suy mất do crash |
| NT-70 | iOS Time Sensitive/critical misuse | Không bypass Focus hoặc entitlement |
| NT-71 | User tap notification, session expired | Login flow an toàn, không phát nội dung private |
| NT-72 | User tap, ticket đã bị xóa | Fallback hữu ích, không gán route success |
| NT-73 | Android A logout, B login, push A đến trễ | Không lộ phiếu A cho B |
| NT-74 | Analytics event open upload trễ sau offline | Join theo event time/ID, không suy sai thứ tự |
| NT-75 | Có 3 send retries nhưng một logical notification | Không tăng denominator logical sends thành 3 |
| NT-76 | Open qua app icon thay vì notification | Không gán notification_open |
| NT-77 | User view ticket sau notification open | Tách tap vs target_view vs business_action |
| NT-78 | TalkBack/VoiceOver kiểm tra notification actions | Labels/route hợp lý, không spam |
| NT-79 | Incident có provider accepted nhưng presentation UNKNOWN | Kết luận “chưa đủ bằng chứng”, không bịa root cause |
| NT-80 | Test metrics theo SDK/consent/OS mix | Có denominator đúng; chưa chạy thì NOT RUN |

### Test nhiều lớp

- **Unit:** KPI/denominator, dedup, time window, deep link authorization guard, settings-to-UX text.
- **Backend integration:** event/outbox/target mapping, provider fakes 200/400/410/429/5xx, retry/TTL/collapse.
- **Android device:** API 26/33+, permission/channel/DND, foreground/background/cold start/Doze, legacy và AndroidConfigV2 paths theo SDK.
- **iOS device:** authorized/provisional/Focus/Summary, APNs dev/sandbox & production config, foreground delegate/background presentation, token rotation.
- **Privacy/accessibility:** logout A → B, payload contents, notifications on lock screen, VoiceOver/TalkBack và disabled analytics.

Không yêu cầu test trên tài khoản thật chứa dữ liệu khách hàng nếu có thể tạo test user/ticket. Một provider dashboard screenshot là evidence của những metrics provider, **không đủ** chứng minh user thật đã thấy tất cả.

## 48. Bài thực hành: theo dõi notification phiếu #42 trên hai thiết bị

### 48.1. Dữ kiện cố định

Người dùng **worker-A** có hai bản cài ứng dụng độc lập:

- **Android D:** Android 14, FCM dùng **legacy notification message path**, ban đầu app ở background và người dùng **đã từ chối POST_NOTIFICATIONS**. Channel `ticket_assignments` đã tồn tại, `IMPORTANCE_DEFAULT`.
- **iPhone I:** iOS 17, notification authorization **authorized**, Focus đang bật, ban đầu offline. Bài mô phỏng có **APNs Development Delivery Log** cho iPhone I; đây là dữ liệu fixture, không suy mọi production push có per-message log.
- Backend quản lý account/installation subscriptions. Ticket #42 revision 6 được giao worker-A, và một in-app inbox luôn lưu event nghiệp vụ theo contract.
- Ticket #43 và #44 chỉ xuất hiện nếu timeline có nêu. Không có notification hay network attempt ngầm nào khác.
- Mọi notification visible dùng nội dung **trung tính** trên lockscreen; deep link phải fetch với quyền account hiện tại.
- Không có analytics event bị thiếu **trong phạm vi các event được liệt kê**, nhưng vẫn không tự biến thiếu callback OS thành non-delivery.
- Tất cả thời điểm ngày **15/12/2026, UTC+7**.

### 48.2. Timeline T0–T18

| Mốc | Giờ | Sự kiện |
|---|---|---|
| T0 | 08:00 | Backend commit assignment ticket **#42 revision 6** cho worker-A; tạo logical notification `n-42-r6`. |
| T1 | 08:01 | Backend target hai installations D và I, tạo hai send attempts. FCM nhận bản cho D, trả **accepted** `fcm-d42`. APNs nhận bản cho I, trả **HTTP 200** `apns-i42`. |
| T2 | 08:02 | Android D vẫn ở background, permission POST_NOTIFICATIONS **denied**. Không có alert/tray entry từ `n-42-r6`. Không có callback `onMessageReceived` theo legacy notification path; **chưa có evidence provider delivery** cho D. |
| T3 | 08:03 | Development APNs log của iPhone I báo `n-42-r6` **Stored — Device Offline**. |
| T4 | 08:05 | Worker-A mở Android bằng **app icon**, tự xem ticket #42 qua in-app inbox; backend trả ticket hợp lệ. **Không có notification tap event** cho n-42-r6. |
| T5 | 08:12 | iPhone I reconnect. |
| T6 | 08:13 | APNs Development Delivery Log báo `n-42-r6` **delivered** tới iPhone I. Vì Focus vẫn bật, user **không thấy banner tức thì**, nhưng notification có trong Notification Center theo fixture. |
| T7 | 08:16 | Worker-A nhấn iPhone notification trong Notification Center; iOS `didReceive` nhận action. Deep link fetch #42 thành công, `notification_target_opened` ghi lúc **08:16:05**. |
| T8 | 08:20 | Worker-A bật POST_NOTIFICATIONS cho Android D trong Settings. **Không có sự kiện phát lại n-42-r6 cũ.** |
| T9 | 08:21 | Backend commit ticket **#43 revision 1** cho worker-A, tạo `n-43-r1`, FCM accepted cho Android D. |
| T10 | 08:22 | Android D (background, permission granted, channel DEFAULT) có system-tray entry `n-43-r1` theo fixture. **Không có dữ kiện heads-up banner**. |
| T11 | 08:23 | Worker-A tap notification #43; Activity nhận Intent, router fetch #43 đúng account, `target_opened` lúc **08:23:03**. |
| T12 | 08:25 | Worker-A **logout Android D**, worker-B login. Backend vẫn còn mapping sai `installation D → worker-A`; đây là lỗi subscription cần xử lý. |
| T13 | 08:26 | Backend commit assignment ticket **#44 revision 1** cho worker-A. Vì mapping sai, FCM vẫn **accepted** notification `n-44-r1` gửi tới D. |
| T14 | 08:27 | Android D hiển thị một notification **chung chung, không chứa dữ liệu riêng của A** theo fixture. Worker-B tap; router kiểm tra account và **không cho B đọc ticket #44**, backend trả 403. |
| T15 | 08:30 | Backend loại mapping worker-A với installation D, ngừng gửi target A tới D theo chính sách. |
| T16 | 08:40 | iPhone I offline lần nữa. Backend tạo reminder `n-42-reminder`, APNs accepted lúc **08:41**, expiration đặt **08:45**. |
| T17 | 08:50 | iPhone reconnect; Development Delivery Log xác nhận reminder đã **discarded — expired**. Không có alert reminder, đúng chính sách hết hạn. |
| T18 | 09:00 | Backend #42 vẫn revision 6. `n-42-r6` được iPhone mở, Android D không có alert vì permission bị từ chối lúc gửi; `n-43-r1` mở thành công trên Android, còn `n-44-r1` là sự cố **gửi sai account target**, không phải business read của B. |

### 48.3. Một cohort metrics *độc lập* với timeline

Để luyện công thức, có một đợt giả định **Campaign M** gồm các counts theo cùng send cohort/window. **Không cộng những số này với T0–T18.**

| Metric | Android | iOS |
|---|---:|---:|
| Eligible installation targets | 120 | 80 |
| Suppressed by policy | 20 | 20 |
| Provider attempts (mỗi target đúng 1 attempt) | 100 | 60 |
| Provider accepted | 92 | 57 |
| Provider rejected | 8 | 3 |
| Accepted thuộc subset có measurement phù hợp | 70 | Không cung cấp |
| Observed receive callbacks trong subset Android | 56 | Không cung cấp |
| Attributed open events (dedup theo notification target) | 18 | 8 |
| Target views successful từ các opens | 15 | 7 |

**Các giả định phép tính:**

- Android subset 70/92 chỉ gồm message path có callback receive đo được và analytics enabled; 56 là số **quan sát được trong subset**, không phải số thiết bị toàn bộ nhận push.
- iOS không được cấp dữ kiện số thiết bị delivered/impressions để tính tỷ lệ tương ứng.
- Các open events được dedup, cùng attribution window và đã được ghi nhận với consent trong fixture; có thể tính **open per provider accepted**, nhưng không kết luận nguyên nhân khác biệt hai nền tảng.
- Không có retry attempts trong cohort, nên attempts bằng số notification-device targets đã gửi. Không mặc định đây là điều đúng trong sản phẩm.
- Không có sự kiện business acknowledgement trong cohort. Không tự suy có phiếu nào đã hoàn tất.

## 49. Câu hỏi thực hành và yêu cầu nộp

### Phần A — Timeline T0–T18

1. T0 backend đã xác nhận điều gì? Tại sao vẫn chưa thể nói thông báo đã đến máy?
2. T1 FCM accepted và APNs HTTP 200 khác với device delivery và impression ở điểm nào?
3. T2 thiếu `onMessageReceived` trên Android background. Với legacy notification message, có được kết luận FCM failed không?
4. Vì sao T2 có bằng chứng cho việc **không hiển thị alert**, nhưng vẫn không biết chắc kết quả delivery ở transport?
5. T3 APNs ghi Stored — Device Offline có phải provider rejected không?
6. T4 user xem phiếu từ **app icon**. Có tính `notification_open` cho n-42-r6 không? Có thể ghi một ticket view event khác không?
7. T6 APNs đã delivered và entry có trong Notification Center nhưng không có banner. Đây là lỗi delivery, silent push hay presentation policy?
8. T7 tap lúc 08:16, target mở lúc 08:16:05: phải ghi những event nào? Có bằng chứng user hoàn tất phiếu không?
9. T8 bật quyền POST_NOTIFICATIONS: những notification cũ bị chặn có chắc hiện lại không?
10. T9–T11 n-43-r1 có bằng chứng gì về accepted, OS tray, tap và target? Có bằng chứng heads-up không?
11. T12–T14 lý do gì khiến n-44-r1 là **sự cố sai mapping tài khoản**, dù provider accepted?
12. Ở T14, worker-B có quyền đọc phiếu #44 của worker-A không? Vì sao notification body nên chung chung?
13. T15 backend cần xử lý subscription/registration token thế nào?
14. T16–T17 reminder APNs accepted rồi discarded expired có phải lỗi provider không, nếu expiration là yêu cầu nghiệp vụ?
15. T18 revision của ticket #42 là gì? Vì sao không tự tăng sau các tap?
16. Trong timeline, điện thoại nào có bằng chứng user tap notification n-42-r6? Có được khẳng định Android D đã nhận message không?

### Phần B — Campaign M (độc lập với timeline)

17. Tính tổng eligible, suppressed và provider attempts.
18. Tính tổng accepted, rejected và tỷ lệ provider acceptance.
19. Tính tỷ lệ provider acceptance riêng Android và iOS; có thể dùng nó để khẳng định nền tảng nào **hiển thị** tốt hơn không?
20. Tính tỷ lệ Android **observed receive trong tập có measurement** và giải thích tại sao không lấy 56/92 làm delivery rate toàn bộ.
21. Tính `open per provider accepted` cho Android/iOS.
22. Tính `target view per notification open` cho Android/iOS.
23. Có đủ dữ kiện tính iOS impression/device delivery không? Có đủ dữ kiện tính banner impressions Android không?
24. Vì sao không cộng thêm attempts của timeline vào Campaign M?
25. Nếu analytics thiếu do user opt-out hoặc SDK callback không áp dụng, ta được phân loại thành provider failure không?
26. Nếu retry cùng notification 3 lần, `logicalNotificationCount`, `providerAttemptCount` và `uniqueOpenCount` nên khác nhau thế nào?

### Phần C — Điều tra và QA

27. Viết lại câu sai: “FCM báo đã gửi, chắc chắn điện thoại đã hiện thông báo.”
28. Android 13+ permission granted nhưng channel NONE: bạn sẽ tìm bằng chứng gì và đưa action nào?
29. iOS `.provisional` và Focus có thể làm thay đổi cách hiển thị ra sao? Có nên tự gắn bug APNs?
30. Thiết kế quy trình điều tra 10 bước, rồi chọn tối thiểu 12 ca NT-xx để test, gồm denied permission, Android background callback, iOS Focus, TTL expired, stale mapping và analytics subset.

### Bài cần nộp

Lập hai bảng **độc lập**: một bảng T0–T18 theo notification/device/account/provider/delivery/presentation/open/deep link/root cause; một bảng Campaign M theo số đếm/mẫu số/tỷ lệ và những ô **NOT OBSERVABLE**. Thêm incident report với **điều đã xác minh, điều chưa biết, nguyên nhân có bằng chứng, cách khắc phục, cách xác minh lại**. Các ca chưa chạy ghi **NOT RUN**, không tự gán PASS.

## 50. Đáp án tự đối chiếu

<details>
<summary>Mở đáp án sau khi đã tự giải timeline và tính các chỉ số</summary>

### A. Timeline

**1.** T0 chỉ chứng minh backend commit assignment #42 revision 6 và tạo logical notification n-42-r6. Chưa có provider acceptance hoặc device/user observation.

**2.** Provider acceptance chỉ cho biết FCM/APNs nhận request, không chứng minh device delivery, notification center entry, banner, tap hoặc business acknowledgement.

**3.** Không. Legacy Android FCM notification message khi app background thường đi qua system tray; `onMessageReceived` không phải callback được bảo đảm cho path này. Không có callback không tự đồng nghĩa FCM dropped.

**4.** T2 có fixture không có alert/tray và `POST_NOTIFICATIONS` denied, đủ bằng chứng presentation bị chặn. Nhưng không có provider delivery evidence cho Android D nên **device delivery vẫn unknown**.

**5.** Không. APNs đã chấp nhận và lưu vì thiết bị offline. Nó có thể được thử giao tiếp khi online trước khi expiration.

**6.** Không tính `notification_open` vì user mở bằng **app icon**. Có thể ghi `ticket_viewed` hoặc `inbox_opened` theo policy và consent, nhưng không gán attribution tap.

**7.** Đây là **presentation behavior**: APNs Development Delivery Log xác nhận delivered, OS có entry trong Notification Center và Focus làm không có banner tức thì. Visible alert, không phải silent push.

**8.** Ghi `notification_open` lúc 08:16 và `notification_target_opened` lúc 08:16:05; latency open-to-target khoảng 5 giây theo fixture. Không suy user đã hoàn tất xử lý ticket.

**9.** Không. Bật permission lúc 08:20 không bắt buộc khôi phục notification cũ đã bị chặn. In-app inbox vẫn là nguồn thông tin.

**10.** Có FCM accepted ở T9, tray entry theo fixture T10, tap và target success T11. **Không có** dữ kiện heads-up banner.

**11.** Installation D đã chuyển từ A sang B, nhưng backend vẫn gửi event của A vào D vì mapping lỗi. Provider accepted lúc T13 không biến mục tiêu sai thành đúng.

**12.** B không được xem ticket của A. Router/backend 403 phải chặn. Nội dung trung tính hạn chế rò rỉ trên lockscreen khi subscription đã stale.

**13.** Gỡ mapping A → installation D, đăng ký lại đúng account B nếu được phép, đồng bộ token rotation và dữ liệu session. Không coi token là danh tính account.

**14.** Không tự coi là provider bug. Expiration đặt 08:45 và device online 08:50, nên discard vì hết hạn là outcome phù hợp theo policy của fixture.

**15.** Ticket #42 vẫn **revision 6**; việc push accepted/delivered/tapped không tự là mutation nghiệp vụ.

**16.** iPhone I có tap n-42-r6 ở T7. Android D chỉ có ticket view qua icon T4, không có tap event và không đủ evidence xác nhận message đến device.

### B. Campaign M

| Chỉ số | Công thức | Kết quả |
|---|---|---|
| Eligible tổng | 120 + 80 | **200** |
| Suppressed tổng | 20 + 20 | **40** |
| Attempts tổng | 100 + 60 | **160** |
| Accepted tổng | 92 + 57 | **149** |
| Rejected tổng | 8 + 3 | **11** |
| Provider acceptance tổng | 149 / 160 | **93,125%** |
| Acceptance Android | 92 / 100 | **92%** |
| Acceptance iOS | 57 / 60 | **95%** |
| Android observed receive trong subset | 56 / 70 | **80%** |
| Android opens / accepted | 18 / 92 | **≈19,57%** |
| iOS opens / accepted | 8 / 57 | **≈14,04%** |
| Android target views / opens | 15 / 18 | **≈83,33%** |
| iOS target views / opens | 7 / 8 | **87,5%** |

**17–18.** Eligible 200, suppressed 40, attempts 160, accepted 149, rejected 11; tổng provider acceptance **93,125%**.

**19.** Android 92%, iOS 95% nhưng **chỉ ở lớp provider acceptance**; không thể nói iOS delivered/banner tốt hơn khi không có cùng định nghĩa đo và có audience/SDK/OS khác.

**20.** `56/70 = 80%` của tập Android đủ điều kiện callback. `56/92 ≈ 60,87%` là số chia không phù hợp để làm delivery rate của toàn cohort, vì 22 accepted còn lại không được instrument để ghi callback.

**21.** Android `18/92 ≈ 19,57%`, iOS `8/57 ≈ 14,04%`. Mẫu số là **provider-accepted notification-device targets**, không phải impressions, delivered hay unique users. Các tỷ lệ này là observed attributable opens, không đo toàn bộ người đã xem nội dung.

**22.** Android `15/18 ≈ 83,33%`; iOS `7/8 = 87,5%`. Tỷ lệ có nghĩa **open callback → target view thành công**.

**23.** Không. Không có dữ kiện iOS device-delivered/impressions hoặc Android banner impressions trong Campaign M. Không được bịa metric từ provider accepted.

**24.** Campaign M được định nghĩa độc lập T0–T18; cộng hai fixture làm sai mẫu số/time window.

**25.** Không. Khi callback không áp dụng, user opt-out analytics hoặc data chưa upload, giữ **UNKNOWN/NOT OBSERVABLE** thay vì failed delivery.

**26.** Một logical notification có thể có 3 provider attempts do retry; logical count vẫn 1, unique opens theo notification-target có thể là 0 hoặc 1 trong kỳ nếu đã dedup, dù raw taps có thể nhiều.

### C. Điều tra và QA

**27.** “Chúng tôi xác nhận FCM đã chấp nhận yêu cầu gửi. Trạng thái này chưa chứng minh thông báo đã xuất hiện trên điện thoại. Chúng tôi sẽ kiểm tra thêm dữ liệu phân phối và quyền hiển thị.”

**28.** Đọc `NotificationManager.getNotificationChannel(channelId).importance`, kiểm tra app/group settings; thông báo cho user cách bật loại notification trong Settings nếu họ muốn. App không tạo channel mới ngầm để bypass opt-out.

**29.** Provisional có thể cho quiet delivery; Focus và Scheduled Summary có thể thay đổi banner timing. Không báo APNs failure chỉ vì không thấy banner.

**30.** Quy trình: (1) commit event, (2) eligibility, (3) target mapping, (4) dispatch/provider response, (5) delivery metrics có điều kiện, (6) OS permission/channel/Focus, (7) payload type/foreground/background, (8) tray/center/grouping, (9) tap/deep link, (10) báo cáo known/unknown và kiểm thử lại. Ví dụ chọn NT-08, NT-09, NT-17, NT-23, NT-27, NT-33, NT-42, NT-54, NT-58, NT-68, NT-73, NT-77, NT-79, NT-80; chưa chạy thì **NOT RUN**.

### Bảng kết luận từng notification

| Notification/Device | Provider | Delivery/presentation | Interaction | Phân loại |
|---|---|---|---|---|
| n-42-r6 / Android D | FCM accepted | Device delivery unknown, no alert; POST denied | View qua app icon, **không tap** | Presentation blocked có bằng chứng |
| n-42-r6 / iPhone I | APNs accepted → stored → delivered (dev fixture) | Center entry, Focus không banner | T7 tap và target opened | Delivered, user interacted |
| n-43-r1 / Android D | FCM accepted | Tray entry, banner unknown | T11 tap, target opened | UI interaction thành công |
| n-44-r1 / Android D | FCM accepted tới account mapping sai | Generic notification | B tap nhưng backend 403 | Subscription/privacy issue |
| n-42-reminder / iPhone I | APNs accepted | Discarded expired (dev fixture) | Không tap | TTL/expiration policy |

APNs Development Delivery Log trong bài là fixture điều tra test, **không phải cam kết có per-message production log**.

## 51. Unit test cho phép đo và suy luận có bằng chứng

### Kotlin: không chia thiếu mẫu số và không suy success từ accepted

~~~kotlin
data class MetricRatio(
    val numerator: Long,
    val denominator: Long
) {
    fun percentOrNull(): Double? {
        if (denominator <= 0L ||
            numerator < 0L ||
            numerator > denominator
        ) return null

        return 100.0 * numerator.toDouble() /
            denominator.toDouble()
    }
}

enum class NotificationObservation {
    PROVIDER_ACCEPTED_ONLY,
    DELIVERY_OBSERVED,
    PERMISSION_BLOCKED,
    USER_OPENED,
    UNKNOWN
}

fun mayClaimUserOpened(
    observation: NotificationObservation
): Boolean = observation ==
    NotificationObservation.USER_OPENED
~~~

Đơn giản nhưng quan trọng: nếu thiếu denominator phù hợp, **trả null thay vì hiển thị 0%**. Khi provider accepted mà không có client evidence, không được tự gán delivery hay user opened.

### JUnit 4 ví dụ

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Test

class NotificationMetricsTest {

    @Test
    fun providerAcceptanceUsesAttemptsAsDenominator() {
        assertEquals(
            93.125,
            MetricRatio(149, 160).percentOrNull()!!,
            0.0001
        )
    }

    @Test
    fun androidObservedReceiveUsesMeasuredSubset() {
        assertEquals(
            80.0,
            MetricRatio(56, 70).percentOrNull()!!,
            0.0001
        )
    }

    @Test
    fun noObservedPopulationIsNotZeroPercent() {
        assertNull(
            MetricRatio(0, 0).percentOrNull()
        )
    }

    @Test
    fun impossibleCountsAreRejected() {
        assertNull(
            MetricRatio(110, 100).percentOrNull()
        )
        assertNull(
            MetricRatio(-1, 20).percentOrNull()
        )
    }

    @Test
    fun providerAcceptedDoesNotProveUserOpened() {
        assertFalse(
            mayClaimUserOpened(
                NotificationObservation.PROVIDER_ACCEPTED_ONLY
            )
        )
    }

    @Test
    fun permissionBlockedDoesNotProveNoDelivery() {
        assertFalse(
            mayClaimUserOpened(
                NotificationObservation.PERMISSION_BLOCKED
            )
        )
    }
}
~~~

**Điều kiện:** class và tests nằm trong package/module phù hợp, có JUnit dependency. `MetricRatio` chỉ tính một tỷ lệ với denominator người gọi đã chọn; **nó không kiểm tra cohort/consent/path có tương đương hay không**. Tầng repository/analytics cần bảo đảm đúng điều đó.

### Swift test tương ứng

~~~swift
import Foundation

func percentage(
    numerator: Int,
    denominator: Int
) -> Double? {
    guard denominator > 0,
          numerator >= 0,
          numerator <= denominator
    else { return nil }

    return 100 * Double(numerator) / Double(denominator)
}

// XCTest ví dụ trong test target:
//
// XCTAssertEqual(percentage(numerator: 57,
//                           denominator: 60)!, 95.0,
//                accuracy: 0.0001)
// XCTAssertNil(percentage(numerator: 0,
//                         denominator: 0))
~~~

Không có XCTest run thật trong phần tài liệu này. Đo iOS metrics cũng phải phân biệt provider accepted vs OS delivered vs user tapped.

### Event ordering và duplicate tests

~~~text
Test A:
  Provider accepted n-42-r6.
  Không có client callback, app background.
  Expected: providerAccepted=true,
            delivered=UNKNOWN,
            opened=UNKNOWN (không gán false chắc chắn).

Test B:
  onCreate và onNewIntent xử lý cùng traceId.
  Expected: uniqueOpenCount=1 theo dedup policy.

Test C:
  Account A logout, B login, push A đến installation D.
  Expected: B không xem dữ liệu A; log privacy incident.

Test D:
  iOS authorized + Focus, APNs dev log delivered.
  Expected: không hứa banner; Notification Center hợp lệ.

Test E:
  TTL hết trước device reconnect.
  Expected: expired/dropped theo provider policy,
            không tự resend outdated message.
~~~

Các test fake không chứng minh FCM/APNs sẽ giao trong một khoảng cố định. Device tests phải chạy riêng khi môi trường và quyền developer phù hợp.

## 52. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| FCM accepted = delivered | Báo thành công sai | Tách provider vs device |
| APNs 200 = user thấy | Sai chứng cứ | APNs Metrics/Device settings và không suy user perception |
| `onMessageReceived` không gọi = thất bại | False negative ở Android background notification | Phân biệt payload/SDK path |
| `willPresent` không gọi khi app background = lỗi | False negative trên iOS | Callback chỉ áp dụng foreground |
| Dùng một Boolean `sent` | Trộn queue/provider/device/user | Event taxonomy nhiều chặng |
| Gộp retries thành số notifications | Thổi phồng send count | Logical ID vs attempt ID |
| Lấy denominator eligible cho acceptance | Tỷ lệ sai | Attempts là denominator acceptance |
| Lấy subset callback chia toàn bộ accepted | Bias do thiếu quan sát | Cohort measurement coverage |
| Không xử lý số 0 denominator | UI NaN/0% giả | Trả NOT OBSERVABLE |
| Gộp local/silent/data-only vào banner rate | Sai định nghĩa | Chia message types |
| Đếm tap như business acknowledgement | Đánh giá completion sai | Thêm target view/receipt |
| Không dedup cold-start tap | Open rate tăng giả | Dedup event ID/route |
| Xem APNs Metrics aggregate như per-message logs | Chẩn đoán sai production | Chỉ dùng dev log ở môi trường hỗ trợ |
| Không chờ BigQuery export ingest | Báo drop sớm | Cửa sổ trễ/consent |
| Coi getActiveNotifications rỗng là not delivered | Notification có thể đã bị swipe | Snapshot không là lịch sử |
| Coi getDeliveredNotifications rỗng là chưa xuất hiện | iOS notification có thể được mở/xóa | Không suy chắc chắn |
| Permission denied nhưng chỉ debug mạng | Bỏ qua presentation layer | Check runtime permission |
| Android channel IMPORTANCE_NONE | Không thấy alert | Kiểm channel và user settings |
| Android channel HIGH nên hứa heads-up | DND/OS vẫn có quyền quyết định | Không bảo đảm banner |
| Tạo channel mới để vượt user block | Vi phạm ý định người dùng | Giải thích settings, tôn trọng opt-out |
| Không kiểm group/summary | User tưởng thiếu message | Ghi rõ grouping |
| iOS provisional bị coi full authorized | Quiet delivery bị báo lỗi | Check authorization + presentation |
| Focus/Summary bị coi provider failure | Sai layer | Phân loại presentation policy |
| APNs sandbox/prod sai | Token mismatch | Đối chiếu environment/topic |
| Push TTL quá thấp | Offline missed đúng policy | Chọn TTL theo business value |
| Collapse key quá rộng | Mất các event quan trọng | Collapse theo logical topic phù hợp |
| Ưu tiên high mọi message | Spam/quota và giảm tin cậy | High priority có lý do |
| Token cũ sau logout | Gửi dữ liệu A tới B | Subscription lifecycle isolation |
| Payload chứa tên/địa chỉ riêng tư | Lộ lockscreen | Nội dung trung tính, auth fetch |
| Tap mở URL không kiểm quyền | Rò dữ liệu backend | Auth/authorization recheck |
| Gửi 10 push test production cho một user | Alert fatigue | Test account/dev environment |
| Yêu cầu NotificationListenerService chỉ để đo | Quyền quá rộng | App-specific metrics |
| Tự nhận user đã đọc vì banner reported | Đo sai | Ack domain có server receipt |
| Báo mọi unknown là failed | Hạ quality metrics sai | UNKNOWN và triage |
| So Android/iOS metric path khác nhau | Kết luận nền tảng sai | Chuẩn hóa cohort/coverage |
| Tối ưu open rate bằng spam | User tắt notification | Relevance và opt-in |
| Không có in-app inbox | Người dùng bỏ lỡ nghiệp vụ khi push fail | Inbox + app sync |

## 53. Checklist trước khi phát hành và giám sát production

### Nghiệp vụ, event và dữ liệu

- [ ] Backend event/phiếu là nguồn sự thật, notification chỉ báo hiệu.
- [ ] Mỗi logical notification có ID và target installation scope rõ.
- [ ] Attempt ID khác notification ID; retry không tạo event mới vô cớ.
- [ ] Server log decision eligibility/suppression, queued, provider accepted/rejected.
- [ ] Provider IDs được lưu an toàn để tra cứu ở nơi có quyền.
- [ ] Mỗi metric có numerator, denominator, cohort, timestamp/window, SDK path và nguồn.
- [ ] Không gán missing callback thành dropped.
- [ ] Có trường UNKNOWN/NOT OBSERVABLE riêng.
- [ ] BigQuery/provider exports cấu hình đúng, giải thích độ trễ và privacy coverage.
- [ ] In-app inbox giữ các sự kiện quan trọng kể cả khi push không xuất hiện.

### Android

- [ ] Manifest và runtime POST_NOTIFICATIONS đúng API 33+.
- [ ] Permission prompt đúng ngữ cảnh, không ép người dùng bật.
- [ ] App-wide notifications và channel/group importance kiểm được.
- [ ] Notification channel tạo đúng trước khi post; không đổi lén importance.
- [ ] Kiểm legacy notification/data/mixed routing hoặc AndroidConfigV2 theo version.
- [ ] Không suy onMessageReceived background luôn chạy.
- [ ] Local notify chỉ log POST_REQUESTED, không DISPLAYED.
- [ ] FCM priority, TTL, collapse key hợp đồng đúng loại alert.
- [ ] PendingIntent requestCode/route ID không va chạm.
- [ ] Cold start/onNewIntent tap được xử lý idempotent.
- [ ] Grouping, ongoing/foreground service và notification delegation được test.
- [ ] DND/Doze/App Standby/battery saver cùng OEM được kiểm thử.
- [ ] Android push token rotation, reinstall/logout mapping được làm sạch.

### iOS

- [ ] APNs capability/topic/auth/environment phù hợp production/sandbox.
- [ ] UNNotificationCenter delegate được set sớm và giữ owner sống.
- [ ] authorization denied/provisional/ephemeral/authorized được phân biệt.
- [ ] Alert/sound/badge settings và Focus/Summary được tôn trọng.
- [ ] Không đòi willPresent background như một receive receipt.
- [ ] didReceive response phân loại tap/action đúng.
- [ ] Deep link fetch lại với quyền tài khoản hiện tại.
- [ ] APNs 200 được hiểu accepted, không phải delivered.
- [ ] APNs Metrics là aggregate; dev Delivery Log không dùng để hứa per-message production trace.
- [ ] Headers push-type, priority, topic, expiration, collapse đúng.
- [ ] Silent/background push không bị tính thành visible impressions.
- [ ] Notification Service Extension chỉ instrument khi payload/path thực hỗ trợ.
- [ ] APNs token rotation và Firebase APNs bridge được kiểm tra theo SDK.

### Bảo mật, privacy, accessibility

- [ ] Không log raw token, payload có PII, ảnh, GPS hoặc signed URL.
- [ ] Tenant/account authorization được kiểm lại sau tap.
- [ ] Logout/switch account hủy subscription cũ và chặn late deep link.
- [ ] Lock-screen notification text ít nhạy cảm và tôn trọng user privacy settings.
- [ ] Analytics opt-out được tôn trọng; không dùng missing data để suy user behavior.
- [ ] Retention/permission diagnostics theo consent và policy.
- [ ] TalkBack/VoiceOver và Dynamic Type/font scale hoạt động.
- [ ] Thông báo có nội dung/hành động rõ, không spam và có inbox fallback.
- [ ] Không dùng push là cách duy nhất xác nhận một hành động critical.

### QA và phản ứng sự cố

- [ ] Test provider errors và logs với fake/dev tokens.
- [ ] Test Android denied permission/channel NONE/foreground/background/cold start.
- [ ] Test iOS provisional/Focus/Summary và Notification Center.
- [ ] Test offline TTL expiration, collapse, grouping, retries.
- [ ] Test APNs dev Delivery Log theo môi trường hỗ trợ.
- [ ] Test provider accepted nhưng thiếu client callback đúng semantics.
- [ ] Test tap success nhưng target 403/404, account switch.
- [ ] Có dashboard theo cohort, token health, delivery-observed subset và outcome unknown.
- [ ] Có runbook từ event→decision→provider→device→presentation→tap→target.
- [ ] Ca chưa thực thi ghi **NOT RUN**, không tự nhận số liệu trong bài là production metrics.

## 54. Tài liệu chính thức và nguồn kiểm chứng

Các API, SDK, analytics/reporting và chính sách thiết bị có thể thay đổi theo phiên bản. Code Kotlin/Swift trong bài là **mẫu học thuật chưa chạy build/integration test ở dự án này**; phải đối chiếu SDK/OS hiện tại trước khi dùng trong production.

### Firebase Cloud Messaging

- [Firebase — Understanding message delivery](https://firebase.google.com/docs/cloud-messaging/understand-delivery): Dashboard, Android delivery metrics, Data API, BigQuery export, giới hạn thống kê.
- [Firebase — Receive messages in Android apps](https://firebase.google.com/docs/cloud-messaging/android/receive-messages): legacy AndroidConfig v1 vs AndroidConfigV2 callbacks, foreground/background routing.
- [Firebase — Receive messages in Apple apps](https://firebase.google.com/docs/cloud-messaging/ios/receive-messages): FCM↔APNs routing, foreground/background, analytics/swizzling.
- [Firebase — FCM troubleshooting](https://firebase.google.com/docs/cloud-messaging/troubleshooting): missing callbacks, tokens, provider errors.
- [Firebase — Android message priority](https://firebase.google.com/docs/cloud-messaging/android-message-priority): high/normal, processing limits, deprioritization.
- [Firebase — Message types](https://firebase.google.com/docs/cloud-messaging/customize-messages/set-message-type): notification vs data messages và đường hiển thị.
- [Firebase — Manage registration tokens](https://firebase.google.com/docs/cloud-messaging/manage-tokens): rotation, stale targets và cleanup.
- [Firebase — Reporting metrics](https://firebase.google.com/docs/cloud-messaging/understand-delivery): phương pháp đọc cohort/caveats.

### Android

- [Android Developers — Notification permission](https://developer.android.com/develop/ui/views/notifications/notification-permission): Android 13 POST_NOTIFICATIONS và trạng thái default/grant/deny.
- [Android Developers — Notification channels](https://developer.android.com/develop/ui/views/notifications/channels): channels, importance và user control.
- [Android — NotificationManager](https://developer.android.com/reference/android/app/NotificationManager): getNotificationChannel, getActiveNotifications, areNotificationsEnabled.
- [Android — NotificationChannel](https://developer.android.com/reference/android/app/NotificationChannel): getImportance, channel group và blocking.
- [Android — NotificationCompat](https://developer.android.com/reference/androidx/core/app/NotificationCompat): xây notification.
- [Android — PendingIntent](https://developer.android.com/reference/android/app/PendingIntent): immutable/mutable flags và identity.
- [Android Developers — Notification overview](https://developer.android.com/develop/ui/views/notifications): presentation/channel/design.
- [Android Developers — Doze and App Standby](https://developer.android.com/training/monitoring-device-state/doze-standby): các giới hạn nền.

### Apple / APNs / User Notifications

- [Apple — Setting up a remote notification server](https://developer.apple.com/documentation/usernotifications/setting-up-a-remote-notification-server): provider server, APNs, device, app và routing.
- [Apple — Handling notification responses from APNs](https://developer.apple.com/documentation/usernotifications/handling-notification-responses-from-apns): HTTP 200/4xx/5xx, apns-id và reason codes.
- [Apple — APNs Metrics and delivery states](https://developer.apple.com/documentation/usernotifications/viewing-the-status-of-push-notifications-using-metrics-and-apns): aggregate delivered/stored/discarded và lý do.
- [Apple — Push Notifications Console](https://developer.apple.com/notifications/push-notifications-console/): metrics, gửi test và delivery logs.
- [Apple — Testing with Push Notification Console](https://developer.apple.com/documentation/usernotifications/testing-notifications-using-the-push-notification-console): development delivery log/identifier và limitations.
- [Apple — User Notifications](https://developer.apple.com/documentation/usernotifications): framework overview.
- [Apple — Asking permission to use notifications](https://developer.apple.com/documentation/usernotifications/asking-permission-to-use-notifications): authorized/provisional và permission prompts.
- [Apple — UNNotificationSettings](https://developer.apple.com/documentation/usernotifications/unnotificationsettings): authorization/alert/sound/badge.
- [Apple — UNUserNotificationCenterDelegate](https://developer.apple.com/documentation/usernotifications/unusernotificationcenterdelegate): willPresent, didReceive.
- [Apple — Sending notification requests to APNs](https://developer.apple.com/documentation/usernotifications/sending-notification-requests-to-apns): APNs headers/topic/priority/expiration/collapse.
- [Apple — Managing notifications (HIG)](https://developer.apple.com/design/human-interface-guidelines/managing-notifications): Focus, Scheduled Summary và hành vi không gây phiền.
- [Apple — Pushing background updates](https://developer.apple.com/documentation/usernotifications/pushing-background-updates-to-your-app): silent/background limitations.

### Bảo mật và quy tắc triển khai

- [OWASP MASVS](https://mas.owasp.org/MASVS/): bảo vệ dữ liệu, quyền truy cập và privacy ứng dụng mobile.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): kiểm thử thông báo, backend authorization, deep links và dữ liệu nhạy cảm theo scope.
- [Android — Accessibility](https://developer.android.com/guide/topics/ui/accessibility): TalkBack, notification actions và UI.
- [Apple — Accessibility](https://developer.apple.com/accessibility/): VoiceOver, Dynamic Type và interaction.

### Khi nâng SDK hoặc triển khai sang production

1. Xác nhận target Android SDK, FCM message path và notification delegation/analytics behavior hiện dùng.
2. Xác nhận iOS deployment target, APNs topic/env, permission/provisional/Focus và capability.
3. Kiểm tra dashboard/provider metrics là tổng hợp hay từng message, retention và consent.
4. Kiểm tra identity/correlation schema khi nhiều device, nhiều retries và account switching.
5. Chạy lại device QA trước khi tuyên một notification sẽ được giao/hiển thị với thời gian cụ thể.

## 55. Kết luận

**Không xuất hiện thông báo là một hiện tượng, không tự nó chỉ ra chặng hỏng.** Một thông báo có thể chưa từng được backend tạo, chưa được provider nhận, đang chờ do offline/TTL, đã tới thiết bị nhưng OS/permission/Focus làm nó không nổi banner, hoặc đã được mở nhưng deep link không hiển thị đúng nội dung.

Các nguyên tắc cần nhớ:

1. **Provider accepted không phải device delivered, device delivered không phải banner hiển thị, banner không phải đã đọc.**
2. **Mỗi mốc cần bằng chứng riêng**: event/decision/attempt/provider ID, device observation nếu có, presentation settings, tap, target view và backend receipt.
3. **Mẫu số quyết định ý nghĩa KPI**: attempts, accepted, measurable subset, impressions, opens, targets và unique users không được dùng lẫn.
4. **Thiếu callback không nhất thiết thất bại**: Android FCM background legacy và iOS OS-managed alert có đường xử lý không gọi app callback tương ứng.
5. **Tôn trọng quyền OS và lựa chọn người dùng**: Android POST_NOTIFICATIONS/channel, iOS Provisional/Focus/Summary, DND và lockscreen settings.
6. **TTL, collapse, grouping và retries có thể làm số push khác số sự kiện nghiệp vụ**; giữ logical notification identity và in-app inbox.
7. **Đo tương tác tới nội dung thật**: tap được ghi nhận không chứng minh người dùng mở được phiếu hoặc đã hoàn tất công việc.
8. **Giữ an toàn đa tài khoản**: token installation không chứng minh user identity; deep link phải kiểm tra quyền mới.
9. **Báo cáo UNKNOWN khi thiếu bằng chứng**, thay vì ép mọi trường hợp thành delivered/failed hoặc đổ lỗi một nền tảng.
10. **Test trên thiết bị thật và theo phiên bản SDK**: dashboard thống kê không thay thế kiểm tra permission, presentation, routing và trải nghiệm người dùng.

Trên Android, kết hợp **FCM, NotificationManager/NotificationCompat, permission và channel diagnostics**; trên iOS, kết hợp **APNs, UNUserNotificationCenter và Push Notifications Console**. Khi telemetry, business event, quyền riêng tư và UX cùng được thiết kế nhất quán, nhóm phát triển sẽ **xác định được thông báo đang dừng ở chặng nào, giải thích được điều thực sự biết và khắc phục đúng nguyên nhân mà không tự hứa người dùng đã nhìn thấy điều hệ thống chưa chứng minh**.

</details>
