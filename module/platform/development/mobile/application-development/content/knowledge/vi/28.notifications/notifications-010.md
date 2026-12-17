# Hiểu giới hạn của silent push và cơ chế cập nhật nền

Một máy chủ có thể gửi tín hiệu **“có dữ liệu mới”** tới điện thoại mà không yêu cầu hiện banner, phát âm thanh hay chờ người dùng chạm vào thông báo. Tín hiệu đó thường được gọi là **silent push**, **background push** hoặc **data message**, tùy hệ sinh thái. Nhưng không có nghĩa điện thoại bắt buộc phải đánh thức ứng dụng ngay, dành CPU/mạng trong một thời lượng cố định hoặc đồng bộ thành công dữ liệu. Android và iOS chủ động kiểm soát cơ hội chạy nền để bảo vệ pin, hiệu năng, quyền riêng tư và lựa chọn người dùng.

Đây là bài trong chương **Thông báo** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, tập trung vào thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cách đánh giá giải pháp đa nền tảng. Chủ đề trực tiếp là **giới hạn silent push và các cơ chế cập nhật nền**, không phải hướng dẫn cố làm ứng dụng chạy liên tục hoặc lách giới hạn hệ điều hành.

> **Nguyên tắc toàn bài:** Silent push là *gợi ý có sự kiện để đối soát*, **không phải lịch chạy có SLA**, không phải thông báo bảo đảm xuất hiện và không phải xác nhận dữ liệu đã đồng bộ. Một hệ thống đáng tin phải đúng ngay cả khi **không có một silent push nào được giao hoặc xử lý**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt silent/background push, push hiển thị, Android FCM data message, iOS APNs `content-available`, local notification và yêu cầu cập nhật nền do app chủ động đăng ký.
2. Mô tả những ranh giới **backend commit → push request accepted → thiết bị nhận → OS cho callback → app fetch → DB commit → UI refresh**; giải thích tại sao không được đánh đồng.
3. Phân tích giới hạn iOS: APNs background push headers/priority, Background Modes, `application(_:didReceiveRemoteNotification:fetchCompletionHandler:)`, throttling, Low Power Mode, Background App Refresh, user force-quit và thời gian chạy ngắn.
4. Phân tích giới hạn Android: FCM data message với normal/high priority, `FirebaseMessagingService.onMessageReceived`, Doze/App Standby/quotas, notification permission, WorkManager, retry và foreground restrictions.
5. Chọn đúng giữa **push như hint**, **BGTaskScheduler**, **WorkManager/JobScheduler**, **background URLSession**, **foreground refresh** và server-side scheduling.
6. Xây cơ chế **server event log + revision/cursor + client repository/outbox + idempotent reconciliation**, chịu được push mất, trùng, tới sai thứ tự hoặc bị trì hoãn.
7. Kiểm tra account/tenant, event IDs, authorization, token rotation, payload tối thiểu, logs an toàn và không phát hiện thông tin nhạy cảm qua silent payload.
8. Thiết kế UX hiển thị “lần cập nhật được xác nhận”, độ cũ dữ liệu và đường làm mới thủ công khi app mở; không coi không nhận push là dữ liệu đã mới.
9. Lập kế hoạch kiểm thử unit/integration/device, đo độ trễ và tần suất callback thực tế mà không biến kết quả của một máy thành cam kết OS.

## 2. Tình huống xuyên suốt: báo cáo hiện trường đổi trạng thái khi app đang ngủ

Ứng dụng **Nhật ký hiện trường** lưu các báo cáo offline và cho kỹ thuật viên theo dõi trạng thái duyệt. Trên backend, người quản lý đã thay đổi báo cáo `CV-081` nhưng điện thoại của kỹ thuật viên đang khóa màn hình, không có mạng hoặc ứng dụng không chạy. Backend muốn gửi một silent push chỉ gồm **“hãy kiểm tra xem có dữ liệu mới”**, không đưa nội dung báo cáo lên màn hình khóa.

### 2.1. Dữ kiện fixture

Các mã và thời điểm bên dưới là **giả định cho học tập**, không phải số đo thực tế từ FCM/APNs.

| Trường | Giá trị giả định | Vai trò |
|---|---|---|
| Tài khoản | `accountScope = test-A` | Cách ly dữ liệu và token subscription |
| Báo cáo | `reportId = CV-081` | Đối tượng cần đối soát |
| Client đang có | `serverRevision = 20` | Phiên bản được xác nhận gần nhất |
| Backend cập nhật | `revision 21` lúc **08:00** | Domain state mới đã commit |
| Server event | `EV-CV081-R21` | Định danh ổn định của một sự kiện |
| Token installation | `installation-081` | Thiết bị có subscription được xác thực |
| Mất mạng ở máy | **08:00–08:35** | Không có đường lấy server state trong khoảng này |
| Server nhận kết quả gửi push | **08:00:04** accepted giả định | Chỉ chứng minh provider nhận request |
| Thiết bị mở mạng | **08:35** | Mạng có lại, không bảo đảm callback tức thì |
| Lượt callback giả định | **08:42** | Một khả năng xảy ra, không phải OS contract |
| User mở app | **09:00** | Cơ hội foreground reconciliation |

Backend có thể cập nhật thêm revision 22 khi điện thoại chưa nhận R21. Vì vậy, client **không được áp payload R21 lên local store như trạng thái hiện hành**; cần fetch dữ liệu có authorization và xử lý revision/cursor.

### 2.2. Ba nhánh thử độc lập

1. **Nhánh A — Callback có cơ hội chạy:** OS chuyển một data/background message tới app lúc 08:42; app được phép chạy một xử lý ngắn, fetch revision mới và commit local DB.
2. **Nhánh B — Silent push không đến:** cho tới 09:00, không có callback nào; khi user mở app, app phát hiện dữ liệu cũ và chủ động đồng bộ.
3. **Nhánh C — Callback chạy nhưng bị ngắt:** OS gọi callback, app đang HTTP fetch thì timeout, Low Power Mode, quota hoặc system termination khiến chưa có server receipt; DB vẫn giữ revision đã xác nhận trước đó, lần sau tiếp tục.

**Không cộng các nhánh** như thể chúng xảy ra đồng thời. Không lấy **7 phút từ 08:35 đến 08:42** làm độ trễ mà Android/iOS bắt buộc tuân theo.

### 2.3. Trạng thái hiển thị đúng

| Trạng thái có bằng chứng | UI/logic được phép nói | Không được nói |
|---|---|---|
| Backend có R21 nhưng client còn R20 | “Dữ liệu trên thiết bị cập nhật lần cuối ở R20”, nếu UI biết | “Bạn đã xem R21” |
| Push request accepted | Server lưu status DISPATCH_ACCEPTED | “Thiết bị đã đồng bộ” |
| OS gọi callback | Ghi received/callback event nếu quan sát được | “Đã fetch và lưu R21” |
| HTTP trả R21 nhưng DB chưa commit | Retry/transaction lại đúng owner | “Local state chắc chắn đã cập nhật” |
| DB commit R21 hợp lệ | Client có thể hiển thị R21 với timestamp | “Tất cả dữ liệu khác cũng mới” |
| User mở app, không có silent push | Reconcile theo server cursor/freshness | “Không có cập nhật mới vì không có push” |

## 3. Silent push, visible push và background task khác nhau thế nào?

### 3.1. Silent/background push

Một **silent push** mang tín hiệu dữ liệu hoặc nội dung yêu cầu cập nhật nhưng **không chủ đích trình bày alert/sound**. Trên iOS, một background notification đi qua APNs, thường dùng `aps.content-available = 1` với headers dành cho background push. Trên Android, **FCM data message** là đường phù hợp để app nhận dữ liệu, nhưng không phải mọi FCM data message đều là một “lệnh nền chắc chắn chạy”.

- Nguồn: backend hoặc hệ thống được phép gửi.
- Mục đích: đánh dấu dữ liệu có thể cũ, yêu cầu fetch/reconcile khi app được cấp cơ hội.
- Giới hạn: provider/OS có thể hoãn, gộp, bỏ, throttle; thiết bị có thể offline; app có thể không được chạy.
- Cách dùng: payload ngắn gồm event ID/entity ID/revision/cursor; xử lý nhanh, có giới hạn.

### 3.2. Push hiển thị

**Visible notification push** có alert/body/sound/badge theo cấu hình và permission, nhằm cho người dùng biết một sự kiện. Nó có thể được OS hiển thị mà **không chạy code ứng dụng**. Một notification được hiện lên không tự bảo đảm background fetch callback, và silent push không được hứa hiện banner.

### 3.3. Local notification

**Local notification** được app trên thiết bị đăng ký dựa trên dữ liệu hoặc lịch đã biết tại chỗ. Nó không cần FCM/APNs gửi một thông điệp mới. Một lời nhắc **TASK-081** theo lịch đã lưu local khác với **server vừa đổi trạng thái CV-081**; muốn biết state mới cần cơ chế mạng đối soát, không thể chỉ thay bằng local alarm.

### 3.4. Deferred background work

**WorkManager/JobScheduler** (Android), **BGTaskScheduler** (iOS) hoặc cơ chế truyền file nền là các API **xin cơ hội thực thi** theo chính sách hệ điều hành. Chúng không đồng nhất với silent push và không có quyền tự động làm app chạy vào phút mong muốn.

| Nhu cầu | Cách tiếp cận chính | Có cần silent push? |
|---|---|---|
| Backend có revision mới, app cần biết sớm nếu thuận tiện | Silent/data push như hint + repository reconciliation | Có thể giúp, nhưng **không bắt buộc** cho tính đúng |
| User mở màn hình báo cáo và muốn dữ liệu mới | Foreground API fetch | **Không** |
| App cần thử đẩy outbox đã lưu offline | WorkManager/URLSession/BGTask phù hợp | Không bắt buộc, có thể dùng như một trigger bổ sung |
| Định kỳ đồng bộ thông tin không quá khẩn | Deferred scheduler + freshness policy | Không nên dựa duy nhất vào silent push |
| Server cần xử lý báo cáo đúng 02:00 UTC | Server-side scheduler | Không |
| User cần nhắc đúng một mốc thời gian cho việc cá nhân | Local notification/alarm theo OS permission/policy | Không |
| File upload lớn sau user action | Foreground user-visible transfer hoặc API background transfer hợp lệ | Push không phải upload worker |

## 4. Bảy mốc trong vòng đời một silent push

```mermaid
flowchart TD
    A["Backend commit revision 21"] --> E["Domain event EV-CV081-R21 persisted"]
    E --> S["Server submits background/data message"]
    S --> P{"FCM/APNs accepts request?"}
    P -->|"No"| R["Retry dispatch under policy; event remains"]
    P -->|"Yes"| Q["Provider/OS controls delivery"]
    Q -->|"Delayed/dropped/expired"| F["No device callback: foreground/scheduled reconciliation"]
    Q -->|"Message arrives"| O{"OS grants app execution?"}
    O -->|"No"| F
    O -->|"Yes"| C["Short background callback"]
    C --> D{"Authenticated fetch + local transaction succeeds?"}
    D -->|"No/terminated"| T["Keep previous revision; retry later"]
    D -->|"Yes"| U["Client records authoritative revision 21+"]
    F --> X["When user opens app: fetch latest"]
    T --> X
```

### 4.1. Những mốc **không** được đánh đồng

| Mốc | Bằng chứng tương ứng | Không chứng minh |
|---|---|---|
| Backend transaction committed | Backend DB version/receipt | App đã biết thay đổi |
| Push message queued/sent | Dispatcher state | FCM/APNs đã nhận |
| Provider accepted | HTTP/API response/message ID | Thiết bị đã nhận |
| Device message delivered (nếu đo được) | Provider/device telemetry theo khả năng | App đã được cấp CPU |
| OS invoked handler | Client callback log | Fetch/DB commit thành công |
| Data fetched | Authenticated API response | DB transaction được commit |
| Local revision committed | Repository persisted version/updatedAt | Người dùng đã mở/đọc báo cáo |

Đây là **ít nhất bảy mốc độc lập**, và không phải mốc nào cũng có metric đáng tin ở mọi phiên bản iOS/Android. Khi một nguồn timestamp không quan sát được, ghi **NOT_OBSERVED**, không điền bằng giờ provider accepted.

### 4.2. Thất lạc message không làm mất nghiệp vụ

Server thay CV-081 từ R20 thành R21 **trong một transaction**; thông báo chỉ là “doorbell”. Doorbell có thể không reo, nhưng nội dung trên server vẫn tồn tại. Hệ thống không được dùng silent push làm nơi chứa bản ghi phê duyệt duy nhất hoặc coi “client không nhận push” như “server đã không cập nhật”.

### 4.3. Không có bảo đảm exactly-once

Tín hiệu có thể **trùng, tới sai thứ tự, bị gộp, hết TTL hoặc không đến**. Một push message ID cũng không tương đương domain event ID. Hãy dùng:

- `eventId` ổn định cho sự kiện.
- `entityId`, `revision`/server cursor để gợi ý có dữ liệu mới.
- Backend API fetch trạng thái hiện hành.
- Local DB transaction và account/tenant fencing.
- Idempotent reconciliation; không tăng unread/badge theo mỗi callback.

## 5. iOS: APNs background push là cơ hội cập nhật, không phải lệnh chạy

### 5.1. Những điều kiện cần nhưng chưa đủ

Để nhận và xử lý remote background notifications trên iOS trong phạm vi ứng dụng hỗ trợ:

1. App có cấu hình **Push Notifications capability/APNs entitlements**, provisioning và môi trường development/production phù hợp.
2. App bật **Background Modes → Remote notifications** khi use case cần xử lý silent/background notifications; không dùng background modes ngoài mục đích.
3. App đăng ký remote notifications qua `UIApplication.registerForRemoteNotifications()` và chuyển APNs device token/mapping tới backend sau xác thực.
4. Backend dùng provider credentials hợp lệ, đúng APNs topic/environment/token, khai báo push type/header/priority đúng loại **background**.
5. Payload chỉ báo “có dữ liệu có thể cần cập nhật”, không lạm dụng alert/sound/badge để ép user thấy.
6. App có callback phù hợp để xử lý cơ hội cập nhật, giữ code ngắn và gọi completion handler đúng contract.
7. Khi không có callback, app vẫn có đường **foreground refresh** và cơ chế scheduler phù hợp cho dữ liệu stale.

**Điều kiện cần không phải bảo đảm:** ngay cả cấu hình đúng, iOS có thể không cấp lượt chạy nền do power budget, pattern sử dụng, Background App Refresh settings, Low Power Mode, tình trạng mạng, system load hoặc user force-quit. Không có API nào cho app hỏi “APNs bắt buộc đánh thức tôi trong N giây”.

### 5.2. Cấu trúc APNs background payload

Một payload **chỉ mang tín hiệu nền**, cố ý **không có alert/sound/badge**:

```json
{
  "aps": {
    "content-available": 1
  },
  "kind": "report_data_changed",
  "eventId": "EV-CV081-R21",
  "reportId": "CV-081",
  "cursorHint": "reports-rev-21"
}
```

Ví dụ APNs HTTP/2 request phía **backend**, minh họa ý nghĩa headers (không có secret):

```http
POST /3/device/REDACTED_TEST_APNS_TOKEN HTTP/2
Host: api.push.apple.com
apns-topic: com.example.fieldnotes
apns-push-type: background
apns-priority: 5
apns-expiration: 0
authorization: bearer REDACTED_SERVER_JWT
content-type: application/json

{"aps":{"content-available":1},"kind":"report_data_changed","eventId":"EV-CV081-R21","reportId":"CV-081","cursorHint":"reports-rev-21"}
```

**Giới hạn của ví dụ:** backend cần kết nối HTTP/2/TLS, APNs token signing key và JWT đúng, bundle/topic/environment khớp và error handling thực. `apns-expiration: 0` là ví dụ yêu cầu **không lưu trữ để giao lại sau** theo semantics APNs; như vậy thiết bị offline có thể **không nhận message**. Nếu app muốn provider được phép giữ trong một khoảng hữu hạn, cấu hình expiration khác theo product contract và Apple rules. Không lấy status APNs 200 làm device callback receipt.

Một request `background` đúng loại dùng `apns-push-type: background` và ưu tiên thấp `apns-priority: 5`; không gắn `alert/sound/badge` vào một payload rồi vẫn coi là silent thuần. Các chi tiết header/giới hạn cần đối chiếu SDK/APNs documentation tại thời điểm tích hợp.

### 5.3. Tại sao không dùng priority 10 để “ép” silent push chạy ngay?

**Priority** là một thành phần chính sách của push provider, không phải quyền đánh thức tùy ý. Với APNs background push, dùng priority/header phù hợp loại thông điệp; cấu hình sai có thể bị từ chối hoặc xử lý không như mong muốn. Dù provider nhận, iOS vẫn có thể:

- Gộp những cơ hội background update.
- Trì hoãn khi app ít được dùng hoặc pin yếu.
- Hạn chế khi Background App Refresh bị tắt.
- Không launch app sau user force-quit trong những trường hợp thông thường.
- Dừng công việc quá lâu sau khi callback bắt đầu.

Không quảng bá “silent push đảm bảo đồng bộ theo thời gian thực”. Hãy đặt expectation **best-effort refresh hint**, cộng với fetch khi foreground.

### 5.4. Background fetch callback trên iOS

Trong ứng dụng dùng UIKit lifecycle hoặc SwiftUI với AppDelegate adapter phù hợp, có thể triển khai:

```swift
import UIKit
import Foundation

protocol ReportReconciliation: Sendable {
    // Repository must enforce account scope, bounded work,
    // server revision and local transaction semantics.
    func reconcileFromHint(
        eventId: String,
        reportId: String
    ) async throws -> Bool
}

final class BackgroundPushAppDelegate:
    NSObject, UIApplicationDelegate {

    // Supplied by dependency injection / App startup in production.
    var reconciler: (any ReportReconciliation)?

    func application(
        _ application: UIApplication,
        didReceiveRemoteNotification userInfo: [AnyHashable: Any],
        fetchCompletionHandler completionHandler:
            @escaping (UIBackgroundFetchResult) -> Void
    ) {
        guard let kind = userInfo["kind"] as? String,
              kind == "report_data_changed",
              let eventId = userInfo["eventId"] as? String,
              let reportId = userInfo["reportId"] as? String,
              let reconciler else {
            completionHandler(.noData)
            return
        }

        Task {
            do {
                let hasNewData = try await reconciler
                    .reconcileFromHint(
                        eventId: eventId,
                        reportId: reportId
                    )
                completionHandler(hasNewData ? .newData : .noData)
            } catch {
                completionHandler(.failed)
            }
        }
    }
}
```

**Cần hiểu đúng:** đây là **skeleton minh họa** callback truyền thống, chưa có dependency injection, account fencing, time budget, cancellation propagation, kiểm tra APNs payload/headers, error classification, xử lý expiration cạnh tranh, telemetry hay `@UIApplicationDelegateAdaptor`. Với Swift 6 strict concurrency và SDK cụ thể, cần điều chỉnh actor isolation/Sendable/capture closure để compile và chạy đúng; code **chưa được build/test**. Production cần giới hạn công việc và bảo đảm completion handler **đúng một lần** qua coordinator khi nhiều completion/cancellation paths cạnh tranh.

**Không coi callback chắc chắn được gọi:** backend đã gửi và provider accepted không bắt iOS gọi phương thức này. Một alert notification đã hiển thị trên lock screen cũng không có nghĩa background fetch delegate được gọi. User có thể mở app và đi thẳng vào foreground reconciliation không qua silent path.

### 5.5. Handler chỉ làm lượng công việc vừa đủ

Trong silent push callback, lý tưởng là:

```text
onRemoteBackgroundNotification(payload):
  parse and validate minimal hint
  check current account/tenant/session generation
  if stale/duplicate hint and local state sufficiently recent:
      complete NO_DATA quickly
  else:
      request authenticated delta fetch with bounded payload/time
      validate server revision and current owner
      commit local transaction if newer
      complete NEW_DATA or FAILED/NO_DATA according to result
  stop when OS budget/cancellation requires
```

Không tải nhiều video lớn, cập nhật toàn bộ database hàng nghìn bản ghi, dùng vòng polling dài, chờ user login dialog hoặc giữ một task vô hạn. Nếu cần chuyển file, xem **background URLSession** theo contract; nếu cần housekeeping có thể trì hoãn, xem **BGTaskScheduler**.

### 5.6. Completion result không phải server receipt toàn cục

| `UIBackgroundFetchResult` | Ý nghĩa sử dụng hợp lý | Không có nghĩa |
|---|---|---|
| `.newData` | App đã thực sự cập nhật được dữ liệu mới theo policy | Tất cả dữ liệu đồng bộ, user đã đọc |
| `.noData` | Không thấy thay đổi cần commit hoặc hint không liên quan | Chắc chắn server không có update khác |
| `.failed` | Xử lý nền gặp lỗi trong lượt này | Sự kiện backend bị rollback |

Đừng luôn trả `.newData` để “tăng cơ hội được iOS chạy lần sau”; đó là telemetry sai và hệ thống vẫn tự quyết định. Nếu app không thể fetch vì offline, trả status phản ánh lần xử lý và giữ last successful revision trong repository.

## 6. iOS: những giới hạn rất dễ hiểu sai

### 6.1. Background App Refresh bị tắt hoặc hạn chế

Khi người dùng tắt Background App Refresh, bật Low Power Mode hoặc OS điều tiết tài nguyên, khả năng xử lý background notification có thể bị giảm hoặc ngừng trong các tình huống tương ứng. Không được biến lựa chọn OS của user thành một lỗi cố khắc phục bằng tự bật background audio/location. App vẫn:

- Cho xem cache local đã xác nhận lần cuối, với nhãn độ cũ.
- Đọc server state khi người dùng chủ động mở màn hình và có mạng.
- Lưu trạng thái pending/outbox thay vì xóa vì không có background callback.
- Không tự xin thêm quyền không liên quan để bypass chính sách.

### 6.2. User force-quit khác OS termination

Phân biệt:

| Tình huống | Điểm quan trọng |
|---|---|
| App **suspended** bình thường | OS có thể cấp một số cơ hội background được phép |
| App process bị OS terminate do tài nguyên | Một số cơ chế OS có thể mở lại app theo policy; không chắc |
| User chủ động **force-quit** app | Background launch/silent push bị hạn chế đáng kể; không hứa tự chạy |
| Device reboot | Token/relaunch/pending behavior phụ thuộc cơ chế và OS |
| Uninstall/clear app data | Local DB/request state có thể mất; không hứa khôi phục |
| User mở app bằng tay | Có cơ hội rõ ràng để refresh bằng foreground flow |

Khi test, ghi rõ **hành động user swipe force-quit** hay lệnh/system memory pressure đã terminate process; chúng không tương đương. Không dùng một đường kiểm thử duy nhất làm bằng chứng cho mọi kiểu chấm dứt ứng dụng.

### 6.3. Không có bảo đảm callback mỗi khi APNs accepted

APNs provider có thể nhận request rồi hệ thống:

- Không chuyển kịp vì thiết bị offline hoặc expiration.
- Gộp/giới hạn những thông điệp background liên tiếp.
- Không cấp lượt chạy cho app ở thời điểm đo.
- Cấp một callback nhưng gián đoạn network khi app fetch.
- Cấp callback, app hoàn tất đúng nhưng không có dữ liệu mới.

Vì thế KPI **“silent pushes sent”** không đo được **“reports synchronized”**. KPI cần dựa vào server revision/last sync receipt và quan sát của client.

### 6.4. Không “fix” bằng silent push định kỳ liên tục

Nếu backend gửi `content-available` mỗi 30 giây chỉ để ép iOS thức dậy, app có thể bị throttling, tốn pin và tăng tải máy chủ; hệ thống vẫn không cho điều khiển lịch. Hãy gửi khi có **domain event có ý nghĩa** hoặc khi product sync policy thực sự cần, có batching/collapse hợp lý. **Server-side scheduler** xử lý các việc phải chạy đúng giờ; iPhone không phải worker server.

## 7. iOS: BGTaskScheduler bổ sung cho silent push, không bảo đảm lịch

Một thiết kế bền vững không chỉ chờ silent push. Nếu user ít mở app hoặc APNs không gửi được, hệ thống vẫn có thể cấp cơ hội **background app refresh/processing** theo chính sách iOS. Nhưng đó là **hai cơ chế với nguồn kích hoạt khác nhau**:

| Cơ chế | Ai đưa ra tín hiệu đầu tiên? | Thời điểm thực tế |
|---|---|---|
| APNs background push | Backend gửi sự kiện mới | APNs/iOS quyết định delivery và có/không chạy app |
| `BGAppRefreshTask` | App gửi request về nhu cầu làm mới | iOS quyết định có/bao giờ cấp lượt |
| `BGProcessingTask` | App khai báo công việc trì hoãn có thể cần nhiều tài nguyên hơn | iOS quyết định theo điều kiện mạng, nguồn và chính sách |
| Foreground fetch | User đang mở app hoặc chủ động kéo để làm mới | App chủ động bắt đầu khi có tài nguyên, nhưng network/backend vẫn có thể lỗi |
| Background URLSession | App chuẩn bị file upload/download và tạo task transfer | OS điều phối truyền dữ liệu, không cho app chạy arbitrary code liên tục |

### 7.1. Đăng ký BGAppRefreshTask đúng cách

Trong app thực, phải khai báo identifier/modes phù hợp, register launch handler theo lifecycle khởi động và xử lý expiration. Ví dụ request (không bao gồm handler):

```swift
import BackgroundTasks
import Foundation

enum BackgroundRequestIDs {
    static let reportRefresh =
        "com.example.fieldnotes.refresh-reports"
}

func submitReportRefreshOpportunity() {
    let request = BGAppRefreshTaskRequest(
        identifier: BackgroundRequestIDs.reportRefresh
    )
    request.earliestBeginDate =
        Date(timeIntervalSinceNow: 30 * 60)

    do {
        try BGTaskScheduler.shared.submit(request)
    } catch {
        // A failed submission does not invalidate server events
        // or previously committed local data.
    }
}
```

**`earliestBeginDate` = 30 phút sau lúc gửi không phải “chạy sau đúng 30 phút”**. OS có thể cấp lượt muộn nhiều lần hoặc không cấp lượt trong khoảng sản phẩm mong muốn. Tương tự, nếu app gửi silent push lúc 08:00, **không thể kết hợp earliestBeginDate 08:30 và silent push để tạo SLA chắc chắn trong 30 phút**.

### 7.2. Expiration phải đưa app về trạng thái bền vững

Một `BGAppRefreshTask`/`BGProcessingTask` có `expirationHandler` để báo app nên dừng; implementation phải:

1. Giữ coordinator/task owner để có thể cancel công việc.
2. Không tạo thêm HTTP requests sau khi bị yêu cầu dừng.
3. Commit những thay đổi đã validate theo từng transaction nhỏ.
4. Không ghi revision 21 khi response chưa xác thực/DB chưa commit.
5. Hoàn thành task đúng một lần theo kết quả thực, kể cả expiration và async completion đua nhau.
6. Giữ pending/backoff state để thử lại khi foreground hoặc có lượt scheduler khác.

**Một công việc bị expiration không chứng minh server chưa xử lý request.** Với upload/mutation, có thể đã commit server nhưng response chưa về; cần operation ID và reconciliation, không tạo tác dụng trùng.

### 7.3. Không chạy cùng một expensive fetch vô hạn từ cả ba nguồn

Nếu silent push, BGTaskScheduler và foreground resume gần như đồng thời khởi tạo cùng một report refresh:

- Repository nên có **single-flight theo owner + resource/scope**, hoặc serialized reconciliation.
- Mỗi nguồn chỉ gửi **intent** “cần fetch revision mới”, không tự ghi database song song không có kiểm soát.
- Kết quả cũ hơn không được overwrite kết quả mới hơn; so revision/server cursor trong transaction.
- Nếu một owner bị logout, cancel/fence các request cũ theo session generation.
- Nếu một HTTP response mất, logic retry phải phân loại read-only GET và mutation/upload khác nhau.

### 7.4. Background URLSession cho transfer, không phải bản thay thế fetch tùy ý

Với **file lớn** được app user cho phép chuyển nền:

- iOS background URLSession có thể phù hợp cho upload/download qua file-based transfer theo contract.
- Một `URLSession.shared.data(for:)` async task thông thường **không** nên được coi là bền qua process termination.
- Background session identifier/delegate và lifecycle callback cần cấu hình đúng; file nguồn phải có quyền và tồn tại đủ lâu.
- Hoàn tất network transfer không tự chứng minh **business receipt**, checksum, authorization hoặc note đã SYNCED.
- User force-quit, network unavailable, quotas/OS policy vẫn ảnh hưởng.

**Không mở một video 300 MB trong silent push callback để tải thẳng**: xử lý nền ngắn phù hợp với hint/delta metadata, còn transfer cần một cơ chế được nền tảng hỗ trợ và có lưu trữ bền vững.

### 7.5. Silent push không thay thế push hiển thị hay local reminder

Khi user cần biết **“CV-081 bị từ chối, cần sửa ngay”**, server có thể cân nhắc alert push theo preference và mức độ quan trọng thực; silent push chỉ nhằm giúp dữ liệu trong app có cơ hội cập nhật. Khi user đặt **lời nhắc 15:00 theo lịch**, hệ điều hành có local notifications/calendar triggers riêng; không gửi silent push mỗi phút để hỏi server đã 15:00 chưa.

## 8. Android: FCM data message có thể mở cơ hội, nhưng app không kiểm soát OS

Trên Android có Google Play services/FCM phù hợp, ứng dụng có thể nhận **data messages** trong `FirebaseMessagingService.onMessageReceived` khi hệ thống thực sự chuyển message và cấp callback. Đây thường là cách đưa hint server đến client mà không tự hiển thị banner.

### 8.1. Phân biệt message shape

| Message | Ví dụ payload | Điều cần chú ý |
|---|---|---|
| **Data-only** | `data: {kind, eventId, cursorHint}` | Callback có thể được cấp; vẫn chịu priority, quota, Doze và process state |
| **Notification** | Title/body/Android notification config | Có thể do SDK/OS tự hiển thị khi background; không bảo đảm `onMessageReceived` luôn chạy |
| **Mixed** | Data + notification | App state có thể làm hành vi khác; tránh double banners |
| **High-priority data** | Hint đủ điều kiện khẩn theo policy | Cơ hội được ưu tiên hơn, **không bảo đảm ngay**, có quota/behavior restrictions |

**Không nhầm Android data-only FCM với một cron job.** Nếu không có message, app vẫn phải có foreground reconciliation và deferred sync policy. Nếu có message nhưng không đủ điều kiện thực hiện network, giữ hint/backlog phù hợp thay vì đánh dấu đã đồng bộ.

### 8.2. FCM HTTP v1 data-only request mẫu

Backend gửi FCM HTTP v1 request tới một token test (không chứa secret):

```json
{
  "message": {
    "token": "REDACTED_TEST_FCM_TOKEN",
    "data": {
      "kind": "report_data_changed",
      "eventId": "EV-CV081-R21",
      "reportId": "CV-081",
      "cursorHint": "reports-rev-21"
    },
    "android": {
      "priority": "NORMAL",
      "ttl": "1800s",
      "collapse_key": "reports-refresh"
    }
  }
}
```

Đây là **dạng request minh họa**; để gọi thật cần server-side FCM OAuth credentials/project endpoint, token hợp lệ, token registry và error handling. Các `data` values trong FCM là **string**. Ví dụ `ttl = 1800s` tương đương **30 phút**, không cam kết message luôn được lưu đúng 30 phút hay callback chắc chắn diễn ra trước TTL. Khi thiết bị offline hơn TTL, message có thể hết hạn; app phải tự fetch khi foreground.

`collapse_key` chỉ có ý nghĩa trong phạm vi transport/provider: các hints “có cập nhật mới” có thể được gộp khi chưa giao để giảm tải, **không phải xóa các domain events trên server**. Không collapse những nghiệp vụ bắt buộc phải xác nhận riêng từng sự kiện nếu người dùng cần audit.

### 8.3. Priority NORMAL và HIGH

**Normal-priority data messages** có thể bị trì hoãn trong Doze/idle và batch cùng cơ hội hệ thống khác. **High-priority FCM** có thể được cấp cơ hội xử lý sớm hơn trong những điều kiện nhất định và có các ngoại lệ/cơ chế hỗ trợ cụ thể theo Android/FCM SDK. Nhưng:

- Không có **guarantee exact delivery time**.
- Có **quota/deprioritization** và chính sách quản lý priority; sử dụng high priority liên tục cho các hint không làm notification hữu ích có thể bị hạ ưu tiên theo behavior của FCM.
- App vẫn phải hoàn thành callback nhanh; không được coi high priority là unlimited execution budget.
- Các hạn chế Android về background service starts, notification permissions và foreground service types vẫn áp dụng.
- High priority không tạo mạng khi thiết bị offline, không thay quyền backend.

Với cập nhật báo cáo có thể chờ tới khi user mở app, **NORMAL** thường là điểm khởi đầu hợp lý. Với use case thực sự user-visible/urgent theo chính sách platform, cần đánh giá HIGH dựa trên điều kiện và test device, không gán mọi sync như khẩn cấp.

### 8.4. Doze, App Standby, restricted battery và force-stop

| Trạng thái Android | Ảnh hưởng có thể gặp | Phương án bền vững |
|---|---|---|
| Device offline | Không thể fetch server state | Local cache/stale marker, foreground retry |
| Doze/idle | Normal data messages/network/background work có thể chậm | Không hardcode thời hạn, constraints/retry |
| App Standby restricted | Ít cơ hội nền, quota hạn chế | Giảm tần suất, batch, hiển thị freshness |
| Battery Saver/OEM restrictions | Callback/job có thể trì hoãn | Không ép bằng wake locks/FGS giả |
| Process bị OS kill | Có thể nhận lại cơ hội theo policy, không phải guarantee | Persist cursor/intent, tránh RAM-only |
| User force-stop | OS giới hạn app launch/jobs/messages | Không hứa silent callback tới trước khi user tương tác |
| Google Play services/FCM không có | FCM path không hoạt động như mong đợi | Ghi giới hạn distribution và alternative nếu sản phẩm hỗ trợ |
| Notification permission denied | Có thể chặn hiển thị notification; semantics data delivery khác | Không coi permission này là quyền chạy network nền |

**Không hứa FCM sẽ “tự đánh thức” mọi Android trên thị trường**. Thiết bị không có Google Play services cần được xem là **capability/distribution case**, không thể suy từ một emulator chuẩn có FCM.

## 9. Android: xử lý FCM callback ngắn và chuyển công việc cần retry sang repository

### 9.1. FirebaseMessagingService là entry point, không là long-running service

Một service xử lý **hints nhỏ**:

```kotlin
import android.content.Context
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

data class ReportChangeHint(
    val eventId: String,
    val reportId: String,
    val cursorHint: String?
)

interface HintInbox {
    // Must be owner-scoped, idempotent and durable.
    // Production implementation is supplied by DI.
    fun insertIfNew(hint: ReportChangeHint)
}

interface BackgroundNotificationDependencies {
    val hintInbox: HintInbox
    fun requestReportSync(context: Context)
    fun registerTokenWhenAuthorized(token: String)
}

class ReportMessagingService : FirebaseMessagingService() {
    override fun onMessageReceived(message: RemoteMessage) {
        super.onMessageReceived(message)
        val data = message.data
        if (data["kind"] != "report_data_changed") return
        val eventId = data["eventId"]
            ?.takeIf { it.length in 1..128 } ?: return
        val reportId = data["reportId"]
            ?.takeIf { it.length in 1..128 } ?: return

        val dependencies =
            applicationContext as? BackgroundNotificationDependencies
                ?: return

        try {
            dependencies.hintInbox.insertIfNew(
                ReportChangeHint(
                    eventId = eventId,
                    reportId = reportId,
                    cursorHint = data["cursorHint"]
                )
            )
            dependencies.requestReportSync(applicationContext)
        } catch (_: Exception) {
            // Record sanitized diagnostics where available.
            // Never mark the server data synchronized here.
        }
    }

    override fun onNewToken(token: String) {
        super.onNewToken(token)
        val dependencies =
            applicationContext as? BackgroundNotificationDependencies
                ?: return
        // Do not log raw token or bind to a stale account.
        dependencies.registerTokenWhenAuthorized(token)
    }
}
```

**Đây là ví dụ kiến trúc, không phải một class chạy ngay khi copy.** App phải khai báo Firebase dependencies/config/Manifest service, đăng ký account/installation, cung cấp `BackgroundNotificationDependencies`, thực hiện repository thật và xử lý exceptions. Nếu `insertIfNew` được định nghĩa synchronous như trên, nó phải thực hiện thao tác **rất nhỏ**, không chặn service lâu; trong production nên dùng storage async/queue phù hợp và lifecycle-safe để không làm mất hoặc khóa app. Payload cần kiểm schema, owner/tenant, độ dài/cursor/format, không chỉ length. 

**Rủi ro cần xử lý ở bản thật:** Nếu process chết giữa lưu hint và enqueue, lần foreground/app startup phải phát hiện hints/pending cursor và đặt lịch lại. Nếu process chết *trước khi lưu hint*, cũng không được mất state: client reconcile server revision **kể cả không có hint**.

### 9.2. Chuyển sang WorkManager: chỉ xin lịch, không tự có SLA

```kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun enqueueReportReconciliation(context: Context) {
    val request = OneTimeWorkRequestBuilder<ReportReconcileWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .addTag("report-reconcile")
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "report-reconcile",
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

**`KEEP` chống tạo nhiều work chains cùng tên** khi chain chưa hoàn tất, nhưng không giải quyết hết race: push mới đến khi worker sắp xong có thể bị `KEEP` bỏ qua và worker đã đọc snapshot cũ. Để không kẹt cập nhật, cần **cursor/pending flag trong DB** cộng cơ chế re-schedule/foreground reconciliation. Không gọi `WorkInfo.State.SUCCEEDED` là dữ liệu đã đồng bộ nếu repository chưa commit revision mới.

### 9.3. CoroutineWorker làm việc dựa trên server state

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException

enum class ReconcileOutcome {
    UPDATED_LOCAL,
    ALREADY_UP_TO_DATE,
    NEEDS_RETRY,
    NEEDS_LOGIN,
    CONFLICT_RECORDED
}

interface ReportReconciliationGateway {
    suspend fun reconcileCurrentAccount(): ReconcileOutcome
}

interface ReportReconcileDependencies {
    val reportGateway: ReportReconciliationGateway
}

class ReportReconcileWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val dependency =
            applicationContext as? ReportReconcileDependencies
                ?: return Result.failure()

        return try {
            when (dependency.reportGateway.reconcileCurrentAccount()) {
                ReconcileOutcome.UPDATED_LOCAL,
                ReconcileOutcome.ALREADY_UP_TO_DATE ->
                    Result.success()
                ReconcileOutcome.NEEDS_RETRY ->
                    Result.retry()
                ReconcileOutcome.NEEDS_LOGIN,
                ReconcileOutcome.CONFLICT_RECORDED ->
                    // State is persisted for UI/reauth workflows.
                    Result.success()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        }
    }
}
```

**Tách domain result khỏi work result:** `Result.success()` chỉ báo không cần OS retry tự động cho *lượt hiện tại*. Nếu `NEEDS_LOGIN` thì phải có dữ liệu bền lưu trạng thái cần auth; không được biến thành “mọi báo cáo đã sync”. Gateway cần xác minh account scope và auth trước/ sau request, dùng cursor và atomic DB commit, xử lý lỗi HTTP, bounded batch và response cũ; interface này chưa tự làm điều đó.

Một worker đang đọc `currentAccount` có nguy cơ thay đổi A→B trong lúc network chạy. Bản production nên **chốt owner/tenant + session generation tại đầu mỗi attempt**, giữ credentials cùng owner, validate ngay trước DB commit. Nếu user logout, không dùng token B để fetch dữ liệu A, không commit response A vào store B.

### 9.4. Ranh giới thực thi của FCM callback

Một notification/data callback thường chỉ có **thời gian ngắn** để hoàn thành; không thiết kế network operations dài hoặc upload video lớn trong `onMessageReceived`. Android/Firebase có các cơ chế hỗ trợ chuyển công việc liên quan high-priority messages sang expedited scheduling trong một số điều kiện/chính sách; chi tiết miễn quota tạm thời có thể thay theo SDK/OS và **không áp dụng vô điều kiện cho mọi message**.

- Đối với hint nhỏ: lưu dấu vết tối thiểu, enqueue worker phù hợp, exit.
- Đối với update muốn thấy ngay khi app foreground: repository fetch foreground song song với UI.
- Đối với file transfer dài: dùng cơ chế user-visible/transfer thích hợp, không abuse FCM high priority.
- Đối với app offline: giữ stale marker/cache, không retry nóng liên tục.
- Đối với app process bị dừng ngay sau callback: DB/outbox và next foreground vẫn đủ để reconcile.

### 9.5. Notification permission không phải quyền background CPU

Trên Android 13+ `POST_NOTIFICATIONS` điều tiết phần lớn notification hiển thị, với ngoại lệ theo hệ thống. Một **data-only FCM** không phải banner, nhưng điều đó không có nghĩa nếu permission denied thì app được phép chạy code nền vô hạn hoặc có ưu tiên cao mọi lúc. Ngược lại, user denied notifications **không được chặn việc lưu/fetch dữ liệu khi app foreground**. Hệ thống cần tôn trọng cả **notification preference** và **background execution policy** như hai tầng riêng.

## 10. Android: không phụ thuộc FCM để giữ đồng bộ offline-first

### 10.1. Cửa sổ thực thi Android nên là một lời đề nghị

```mermaid
flowchart TD
    P["FCM data hint received (maybe)"] --> H["Persist small hint/cursor"]
    H --> E["Request WorkManager network-constrained work"]
    E --> OS{"Android scheduler grants run?"}
    OS -->|"No/delayed"| WAIT["Keep pending; retry later or foreground"]
    OS -->|"Yes"| W["CoroutineWorker bounded reconcile"]
    W --> HTTP{"Authenticated server fetch succeeds?"}
    HTTP -->|"No"| WAIT
    HTTP -->|"Yes"| DB["Validate owner+revision, commit local DB"]
    DB --> UI["UI reads repository"]
    START["App launched foreground without push"] --> W
```

**Mũi tên foreground → worker trong sơ đồ là ý định nghiệp vụ**, không bắt buộc gọi trực tiếp `doWork()` trên main thread. Khi app đang mở, một foreground repository task riêng có thể fetch ngay; nó cùng dùng cơ chế transaction/idempotency để không chạy đua làm hỏng revision.

### 10.2. App Standby và quota không phải lỗi mạng

Nếu app không được OS cấp lượt chạy khi đang idle, không có HTTP request nào được gửi; backend không thể trả 500 trong khoảng đó. Phân biệt:

| Trạng thái quan sát | Lớp nguyên nhân | Cách báo |
|---|---|---|
| Không có FCM callback | Provider/OS/network/policy, không xác định nếu thiếu telemetry | `NO_CALLBACK_OBSERVED`, không tự gán FCM_ERROR |
| Callback có nhưng WorkManager chưa start | Scheduler constraints/quota | `WAITING_FOR_RUN` |
| Worker đã start, HTTP timeout | Network/backend/intermediate | `FETCH_RETRYABLE_FAILURE` |
| Worker fetch R21, DB commit thất bại | Local storage/transaction | `LOCAL_COMMIT_FAILED` |
| Worker commit R21 | Business sync xác nhận | `LOCAL_REVISION_21` |

### 10.3. Khi user mở app

Người dùng mở báo cáo lúc 09:00, client local R20:

1. UI hiển thị R20 với “Cập nhật lần cuối …” nếu sản phẩm cho offline view.
2. Repository kiểm auth/account/mạng/freshness.
3. Nếu stale, fetch từ backend và xử lý revision R21/R22 theo scope.
4. Atomically commit version mới nếu đáp ứng chính sách merge/conflict.
5. UI update và ghi timestamp **server-confirmed**; không dựa vào số push callbacks.

Một màn hình phải hoạt động cả khi **app chưa từng có FCM token** hoặc FCM không khả dụng trên thiết bị. Notification là **tối ưu độ tươi dữ liệu**, không là dependency của core navigation/fetch.

## 11. iOS và Android: các trường hợp cấu hình sai điển hình

| Vấn đề | iOS/APNs | Android/FCM |
|---|---|---|
| Cấu hình provider sai | Topic/bundle/environment/auth headers/entitlements không khớp | Firebase project/service/config/token/credentials sai |
| App chưa có quyền xử lý nền | Background Modes không khai báo đúng | Service/Manifest/SDK chưa đúng hoặc OS restrict |
| Push bị gửi sai loại | Background push nhưng có alert/priority sai | Notification-only nhưng kỳ vọng data callback chắc chắn chạy |
| Background work quá lâu | iOS kết thúc/giới hạn lượt cập nhật nền | Firebase callback timeout, Doze/WorkManager quota |
| User force-quit/force-stop | Không hứa silent callback tự khởi động app | Không hứa FCM callback khi force-stopped |
| Network available ≠ backend reachable | TLS/DNS/auth vẫn có thể lỗi | Tương tự |
| Notification alerts denied | Silent handling có rules riêng, vẫn không có CPU guarantee | Data-only khác display permission, không bypass restrictions |
| Provider accepted | Không đồng nghĩa app fetched | Không đồng nghĩa `onMessageReceived` đã gọi |
| Token rotated | App/backend phải cập nhật APNs/FCM mapping đúng | FCM `onNewToken` và owner registration |

## 12. Kiến trúc đồng bộ đúng: server revision, cursor và reconciliation

Một silent push không được mang toàn bộ sự thật của báo cáo. **Sự thật phải tồn tại tại server ngay cả khi thiết bị không nhận push.** Để phục hồi sau nhiều ngày không có callback, backend cần có API xác định phiên bản/cursor hoặc lấy snapshot hiện hành.

### 12.1. Backend commit trước, push sau

```text
Backend transaction for CV-081:
  UPDATE Report SET status=APPROVED, revision=21
  INSERT DomainEvent {
      eventId: EV-CV081-R21,
      reportId: CV-081,
      revision: 21,
      tenantScope: test-A
  }
  INSERT PushDispatchOutbox(eventId=EV-CV081-R21, ...)
COMMIT

Push dispatcher:
  claim event and eligible installation subscriptions
  submit data/background hint to FCM/APNs
  record provider ACCEPTED or error separately
  retry transient errors with backoff / TTL policy
```

**Không** commit trạng thái server sau khi FCM/APNs trả OK. Nếu provider đang down, báo cáo đã APPROVED vẫn là nghiệp vụ thật; retry push không làm rollback domain event. Nếu backend dispatcher crash sau provider accepted nhưng trước khi lưu receipt, có thể gửi lại hint cùng event ID; client phải chịu duplicate.

### 12.2. Client lưu dữ liệu theo owner + server cursor

```text
ClientSyncCheckpoint {
  accountScope: test-A
  resourceScope: reports
  lastConfirmedServerCursor: reports-rev-20
  lastSuccessfulSyncAtUtc: timestamp or null
  refreshRequested: true/false
  lastHintEventId: optional opaque reference
  lastAttemptAtUtc: optional timestamp
  lastErrorClass: optional sanitized reason
}

ReportLocal {
  reportId: CV-081
  ownerScope: test-A
  confirmedServerRevision: 20
  status: PENDING_REVIEW
  pendingLocalEdits: optional independent outbox
}
```

Mã cursor không nhất thiết là một số nguyên tuyến tính, vì backend có thể phân trang/partition/tenant hoặc dùng opaque cursor. **Không tự tăng cursor +1** để suy server không có event bị bỏ. Khi API fetch trả cursor/next token và dữ liệu theo hợp đồng, commit **data + checkpoint** atomically để sau crash không làm mất khoảng delta.

### 12.3. GET delta không được phụ thuộc push đến đủ

Một API minh họa:

```http
GET /v1/reports/changes?cursor=reports-rev-20 HTTP/1.1
Host: api.example.invalid
Authorization: Bearer REDACTED_TEST_ACCESS_TOKEN
Accept: application/json
```

Response minh họa:

```json
{
  "cursor": "reports-rev-21",
  "hasMore": false,
  "changes": [
    {
      "reportId": "CV-081",
      "revision": 21,
      "status": "APPROVED",
      "ownerScope": "test-A"
    }
  ]
}
```

Nếu server đã lên R22, endpoint có thể trả R22 hoặc nhiều changes có cursor. Client cập nhật theo contract **đúng owner, đúng revision, đúng transaction**, không tin vào R21 trong silent payload. Mọi URL/credentials trong ví dụ là giả, không gọi network thật.

### 12.4. Quy trình commit cursor chống crash

Sai:

```text
fetch changes from cursor20
save cursor21 to DB
process changes later
```

Nếu app bị kill sau khi lưu cursor21 nhưng trước khi áp data R21, lần sau fetch từ cursor21 sẽ **bỏ qua thay đổi**. Cách đúng:

```text
fetch changes from cursor20
validate server response, account and resource scope
local DB transaction:
    apply each authorized change idempotently
    update checkpoint to returned cursor21
commit
```

Nếu crash **trước transaction commit**, cursor20 vẫn còn; lần sau fetch R21 và áp lại an toàn. Nếu crash **sau commit**, data/cursor khớp. Các attachment files và network side effects nằm ngoài DB transaction cần journal/operation IDs riêng.

### 12.5. Đừng áp mọi message làm database mutation

Một silent push có thể chứa `cursorHint = reports-rev-21` nhưng:

- Payload có thể giả/malformed hoặc thuộc owner cũ.
- Server đã lên R22.
- Local app đang có optimistic local edits.
- User đã mất quyền đọc CV-081.
- Payload có thể đến sai thứ tự hoặc bị collapse.

Vì vậy hint có tác dụng **đánh dấu cần fetch**. Mọi domain mutation đi qua repository API đã auth, đối chiếu version và conflict policy. Với dữ liệu hai chiều, **client outbox chưa ACK** phải được merge đúng, không bị server snapshot ghi đè không điều kiện.

### 12.6. Một server snapshot đầy đủ là đường khôi phục

Nếu cursor quá cũ/hết retention và backend trả lỗi như `CURSOR_EXPIRED`, client cần tải một snapshot được phân trang có authorization, không tự đánh dấu “đã đồng bộ” rồi bỏ lịch sử. Đảm bảo:

- Giữ local pending edits/outbox đang chờ, không xóa bản nháp.
- Cập nhật server snapshot theo transaction/merge policy.
- Reset checkpoint chỉ khi snapshot đầy đủ được commit.
- Có error state khi network/auth/DB thất bại.
- Không lặp một full resync đắt đỏ mỗi khi nhận một hint trùng.

## 13. Xử lý duplicate, out-of-order và collapsed hints

### 13.1. Bốn message không có nghĩa bốn lần fetch

Giả sử backend phát R21, R22, R23, R24 trong một khoảng ngắn. App có thể:

- Nhận cả bốn hints và **gộp thành một delta fetch** tới cursor mới.
- Nhận chỉ R24 do collapse và vẫn fetch toàn bộ changes bị thiếu.
- Nhận R22 sau R24 và bỏ qua hint cũ nếu local already current.
- Không nhận hint nào và fetch đầy đủ khi foreground.

**Cơ sở là cursor**, không phải số lần callback. Nếu domain cần hiển thị từng sự kiện đặc biệt, backend lưu durable inbox/event log và app fetch các sự kiện đó; collapse chỉ áp dụng cho **refresh hints có thể gộp**.

### 13.2. Stable event ID và recent hints

Một mẫu local dedupe:

```text
IncomingHintStore:
  accountScope / eventId / receivedAt / optional cursorHint

on hint:
  reject invalid schema/unknown type
  if owner invalid: discard (no cross-account access)
  if eventId already seen: avoid duplicate UI work
  else persist small hint or increment refresh-needed generation

on reconcile:
  fetch backend current state
  commit cursor+data
  mark hints up to confirmed state resolved when safe
```

Không giữ events trong RAM hoặc một global singleton không phân owner. Không dùng recent hints cache làm nguồn sự thật; nếu OS xóa cache, app vẫn fetch được từ backend.

### 13.3. Công thức “khi nào hint có ích?”

Nếu local checkpoint đã ở R22 và hint báo R21, có thể bỏ lần fetch **chỉ do hint đó** khi server revision đơn điệu và scope đáng tin. Nhưng:

- Nếu user mở app và dữ liệu đã stale, vẫn fetch theo foreground freshness policy.
- Nếu server dùng opaque cursor không có phép so thứ tự, không so chuỗi lexicographic để quyết định R22 > R21.
- Nếu local chưa có report vì quyền không cho, không tự tạo bản ghi từ hint.
- Nếu backend revoke quyền, fetch có thể trả 403/404; đó là authoritative outcome cần phản ánh.

### 13.4. Single-flight theo account và scope

Silent push, WorkManager/BGTaskScheduler và foreground resume có thể tới gần nhau:

```text
08:42 silent hint arrives -> request reports refresh
08:42:01 Android scheduled worker starts
08:42:02 user opens app -> foreground requests refresh
```

Không nhất thiết gửi 3 GET trùng. Repository có thể **serialize/single-flight** cùng một scope, nhưng phải xử lý:

- Một pending hint mới tới **sau khi worker đã chụp snapshot** mà trước khi đánh dấu idle.
- Account đổi A→B khi request A đang bay.
- Response R21 về sau response R22: reject stale commit.
- Cancellation foreground không làm mất intent nền đang chờ.
- Server 429/503: dùng backoff thống nhất, không nhân ba lượng request.

Một chiến lược: lưu `refreshGeneration` tăng monotonic theo local transaction; mỗi reconciliation snapshot generation và sau commit kiểm xem có generation mới chưa xử lý. Khi vẫn còn cần fetch, schedule lại theo policy/next foreground; **không giữ thread nền sống vĩnh viễn** chỉ để đợi generation.

## 14. Account isolation, token rotation và quyền truy cập

### 14.1. Token đích không phải tài khoản

FCM registration token/APNs device token định tuyến tới một app installation/device context; nó **không chứng minh user hiện tại** có quyền đọc CV-081. Một thiết bị có thể lần lượt đăng nhập A rồi B; token có thể còn nguyên trong khi account đã đổi.

Backend cần một registry scope đúng:

```text
PushInstallation {
  installationId: opaque
  provider: APNS | FCM
  providerToken: protected
  linkedAccountScope: test-A (while authenticated)
  tokenUpdatedAt
  active/consent state
  environment / app topic
}
```

Mọi đăng ký/unregister/rebind token phải dùng auth và kiểm soát quyền installation. Không cho app A chỉ gửi chuỗi “userId=B” để gắn token tùy ý sang B.

### 14.2. Race A logout/B login

Giả sử R21 silent push của A đến **sau** lúc người dùng B đăng nhập:

1. Handler nhìn thấy một hint opaque, không tin payload account/role.
2. Check account scope/session generation, **không dùng token B fetch CV-081 thuộc A**.
3. Nếu không thể xử lý cho A trong phiên hiện tại, bỏ hoặc lưu hint A trong partition được bảo vệ theo policy; không tự mở A data cho B.
4. Local query/DB commit kết quả từ network A phải fence theo owner ở cả đầu và **ngay trước commit**.
5. Khi A đăng nhập lại, foreground reconciliation fetch current server state theo auth A; **không cần message cũ còn tồn tại**.

Một silent push **không có banner** vẫn là đường xử lý dữ liệu có thể rò rỉ nếu backend/token mapping hoặc local store bị chia sẻ sai. Không nhầm “không hiển thị” với “không có rủi ro bảo mật”.

### 14.3. Không gửi credential trong payload

**Không** đặt access token, refresh token, APNs signing key, FCM service account credential, signed download URL, toàn bộ báo cáo, tên khách hàng hoặc thông tin định vị nhạy cảm vào silent push. Payload/metadata có thể đi qua provider và device diagnostics. Gửi:

```json
{
  "kind": "report_data_changed",
  "eventId": "EV-CV081-R21",
  "cursorHint": "reports-rev-21"
}
```

Khi app thực sự có CPU/mạng, dùng HTTPS authenticated API fetch theo session hiện hành. Token provider **không** dùng thay JWT/session access token để truy cập report.

### 14.4. Xử lý token invalid/reinstall

Provider có thể trả token invalid/unregistered; backend xóa hoặc deactivate **mapping installation đó**, không xóa report/event. Client có thể nhận token mới qua callback đăng ký và rebind qua authenticated API. Reinstall/restore có thể làm thay đổi token và local data; app cần initial foreground sync khi login, không phụ thuộc “push từ trước sẽ tự gửi bù toàn bộ”.

### 14.5. Notification permission và đồng ý nhận cập nhật

User chọn tắt notification hiển thị không tự đồng nghĩa tắt tất cả foreground sync. Còn việc user đã cấp quyền push alert cũng không có nghĩa họ cho phép upload mọi dữ liệu nhạy cảm trong nền. Tách:

- OS notification display permission.
- Preference nhận loại alert/promotional messages.
- Background execution capability/power constraints.
- Backend authentication và access control.
- Local offline data retention/privacy policy.

## 15. Những lỗi nền có thể xảy ra và kết quả phải bảo toàn

### 15.1. Bảng phân loại sự cố theo lớp

| Tình huống | Dữ liệu thực tế | Cách ứng dụng xử lý |
|---|---|---|
| Backend commit R21, dispatcher chưa gửi | R21 có trên server | Event server outbox retry, client fetch khi foreground |
| FCM/APNs trả lỗi cấu hình | Server R21 vẫn có | Sửa topic/project/credentials, không rollback domain |
| Provider accepted, device offline | Message có thể chờ/hết TTL theo policy | Không hiển thị synced; tiếp tục local stale, fetch khi có mạng |
| Device nhận, OS không gọi callback | Server R21 vẫn có | BGTask/WorkManager/foreground path độc lập |
| OS gọi callback, app đang logout | Không có auth cho owner cũ | Dừng, không dùng token account khác |
| Callback bắt đầu fetch, network timeout | Không có response xác thực | Giữ cursor R20, retry với backoff |
| HTTP trả R21, DB commit fail | Chưa có R21 bền local | Không cập nhật checkpoint, báo local error |
| DB commit R21, app crash trước callback completion | R21 đã local confirmed | Lần sau read R21, idempotent; không apply R21 lần hai gây side effect |
| R22 tới trước R21 | R22 là mới hơn theo backend version | Không hạ local về R21 |
| Server revoke quyền báo cáo | Client có thể còn cache R20 | Xử lý auth/retention policy, không show bí mật qua payload |
| User force-stop/force-quit | OS có thể không cấp execution | Chỉ cập nhật foreground khi user quay lại |
| 100 hints tới cùng lúc | 100 network wakeups có thể hao pin | Coalesce/batch/throttle, cursor-based reconcile |

### 15.2. Backoff không phải lịch chạy chắc chắn

Ví dụ ứng dụng áp retry policy nominal: 30 giây, 60 giây, 120 giây, 240 giây sau lỗi tạm; điều này chỉ nói **không muốn thử sớm hơn** theo chính sách, **không** nói OS bắt đầu lại đúng 30/60/120/240 giây. Server có thể trả HTTP 429/`Retry-After`, thiết bị không có mạng, iOS BGTask chưa được cấp lượt hoặc WorkManager chờ constraints. Nếu retry trong FCM callback và sau đó WorkManager cũng retry, số request có thể nhân lên ngoài dự kiến.

### 15.3. Canceled HTTP request chưa chắc chưa tới server

Với **GET delta** theo backend contract, retry nhiều lần thường không tạo mutation nhưng vẫn tốn quota. Với **mutation/upload** kích hoạt gián tiếp từ silent push, app không thể suy rằng cancellation/timeout tương đương backend rollback. Nếu server đã commit nhưng ACK mất, dùng stable operation ID/reconciliation; không tạo bản ghi mới chỉ để “thử lại”.

### 15.4. Không vô tình xóa outbox chưa ACK khi cập nhật server state

Ví dụ user sửa một ghi chú offline trong khi backend cập nhật status của cùng báo cáo:

```text
Server: CV-081 revision 21, status=APPROVED
Client: local draft comment still PENDING_UPLOAD
Silent push hint: reports-rev-21
```

Nếu app tải lại toàn bộ object rồi replace bảng local mà không merge policy, có thể **mất bình luận offline**. Thiết kế tách **server-confirmed projection** khỏi **pending local mutations**, dùng revision/field-level conflict và transaction. Background refresh không được xóa dữ liệu người dùng mới nhập.

### 15.5. Hạn chót nghiệp vụ thật sự

Nếu sản phẩm cam kết gửi cảnh báo sự cố trong vòng 60 giây tới người trực, **silent push thuần không đủ bảo đảm**. Xây:

- Domain event bền trên server, server-side deadlines và escalation.
- Notification/alert thích hợp với permission và quy tắc platform.
- ACK trực tiếp của người trực hoặc kênh thay thế theo mức độ nghiêm trọng.
- Monitoring end-to-end, on-call khi provider errors, retry/circuit breaker.
- UI/inbox cho người dùng kiểm tra khi không nhận push.

Không ghi SLA 60 giây rồi đưa việc chấp hành SLA cho APNs/FCM/iOS/Android theo kiểu best-effort. Một yêu cầu safety-critical cần đánh giá kiến trúc và quy định chuyên ngành riêng.

## 16. Quan sát đúng: gửi được, chạy được và cập nhật được là ba chỉ số khác nhau

### 16.1. Hệ thống telemetry tối thiểu

```text
Server (per event/installation attempt):
  domainEventId, accountScope (opaque)
  serverRevision, commitAtUTC
  pushSubmitAtUTC
  providerAcceptedAtUTC or errorClass
  providerMessageId if available
  tokenInvalidatedAtUTC if relevant

Client (when observed):
  installationId (privacy-scoped)
  appBuild, OS version, current power/network category
  callbackReceivedAtUTC (optional/null)
  callbackStarted/Ended + result
  fetchStartedAtUTC, fetchEndedAtUTC
  priorCursor, confirmedNewCursor
  localDBCommitAtUTC
  foregroundRefreshStartedAtUTC
  lastSuccessfulSyncAtUTC
  sanitized errorClass, not private payload
```

**Không dùng các trường null làm bằng chứng không có sự kiện.** Callback có thể không được gọi, app có thể bị killed trước khi log flush, clock có thể sai. Thống kê phải nói rõ phạm vi quan sát. Không log push token, access token, nội dung báo cáo, GPS hay payload nhạy cảm.

### 16.2. Những metric nên tách

| Metric | Cách tính khi có bằng chứng | Đừng nhầm với |
|---|---|---|
| Server event-to-provider acceptance | ProviderAccepted – DomainCommit | Delivery đến thiết bị |
| Provider acceptance-to-callback | ClientCallback – ProviderAccepted, với clock synchronized/offset đủ tin | Guaranteed transport latency |
| Callback-to-DB commit | DBCommit – CallbackStart (same-device monotonic nếu đo runtime) | Thời gian người dùng nhìn thấy |
| Foreground catch-up latency | ForegroundEnter – LastServerConfirmedSync (định nghĩa rõ freshness/clock) | “Push delay” |
| Missed hint resilience | % backend updates recovered when push absent | Push provider delivery rate |
| Checkpoint lag | Latest server cursor vs client confirmed cursor | Số push đã gửi |
| Stale-data duration | Thời gian tính từ server state được xác nhận tới lúc local mới | WorkManager job count |
| Battery/network cost | Bytes, wakeups, CPU, energy diagnostics theo công cụ | Tỷ lệ mAh suy từ request count |

Với các timestamp giữa **server và client**, cần xem xét đồng hồ lệch (NTP, timezone, chỉnh giờ), không đơn giản trừ hai wall clocks rồi gọi chính xác tới millisecond. Đối với runtime một lần chạy, dùng monotonic duration trên **cùng thiết bị/boot** khi có thể.

### 16.3. Tính toán theo fixture CV-081

Cho:

\[
t_\text{commit}=08{:}00{:}00,\qquad
t_\text{accepted}=08{:}00{:}04,
\]
\[
t_\text{network}=08{:}35{:}00,\qquad
t_\text{callback}=08{:}42{:}00.
\]

Suy ra:

\[
\Delta_{\text{commit→accepted}}=\boxed{4\ \text{giây}},
\]
\[
\Delta_{\text{accepted→callback}}=\boxed{41\ \text{phút}\ 56\ \text{giây}},
\]
\[
\Delta_{\text{network→callback}}=\boxed{7\ \text{phút}}.
\]

**Đây là các phép tính từ giả định, không phải performance của APNs hay FCM.** Không có thông tin riêng về provider delivery time/OS eligibility: không thể nói toàn bộ 41 phút 56 giây là lỗi nhà cung cấp push, vì thiết bị offline 35 phút. Nếu callback không hề đến (nhánh B), các metric có `callbackAt` phải là **NOT_OBSERVED**, không điền 08:42.

### 16.4. Dữ liệu bị kéo trễ có thể vẫn hợp lệ nhưng cần nhãn

Một app offline có thể cho user đọc báo cáo R20 trong khi server đã R21. Cách thể hiện:

- “Đang offline — dữ liệu hiển thị đã lưu lúc …”.
- “Lần cập nhật thành công: …”.
- “Có thể có thay đổi chưa tải”, nếu độ mới chưa xác minh.
- “Thử lại” khi người dùng chủ động mở app và có mạng.
- Nếu đang làm việc với nội dung có quyền thay đổi, hạn chế action nguy hiểm trên stale data hoặc xác minh online trước khi gửi mutation.

**Không** hiển thị “Đã cập nhật lúc 08:42” chỉ vì nhận hint; timestamp phải dựa trên fetch/DB commit hợp lệ.

### 16.5. Alert push, silent push và app inbox có KPI khác nhau

| Kênh | KPI chính | Điều không suy ra |
|---|---|---|
| Alert push | Provider acceptance, observed display/open nếu có consent | User đã đọc nội dung khi chỉ có server accepted |
| Silent push | Số callbacks có cơ hội, tỉ lệ fetch thành công, freshness improvement | Mọi device luôn được chạy |
| App inbox | Server event/read state theo auth | Người dùng đã thấy OS banner |
| Foreground sync | Server checkpoint mới nhất và UI state | Bắt buộc có silent push trước |

Đặt **read acknowledgment** bằng hành động nghiệp vụ rõ ràng khi sản phẩm cần; không ghi “user đã đọc” vì silent push callback đã fetch dữ liệu trong nền.

## 17. UX không phụ thuộc vào việc OS có phát silent push

### 17.1. Mô hình trạng thái giao diện

```text
UP_TO_DATE_CONFIRMED:
  last fetch succeeded, checkpoint matches confirmed server state

STALE_OR_UNKNOWN:
  last successful fetch is old or not recently verified

REFRESHING:
  foreground or background attempt actually underway

OFFLINE:
  network unavailable; local view still usable when allowed

AUTH_REQUIRED:
  current account cannot fetch protected report

CONFLICT:
  local pending edits require merge/decision

ERROR_RETRYABLE:
  transient failure; keep last confirmed checkpoint
```

**Không dùng `PUSH_RECEIVED` là một trạng thái tương đương `UP_TO_DATE_CONFIRMED`**. Push hint là một event của hệ thống, còn UI state phản ánh repository/server data.

### 17.2. Copywriting phù hợp

| Thực tế | Nội dung phù hợp | Tránh |
|---|---|---|
| App lưu R20, offline | “Đang offline, hiển thị bản đã lưu” | “Đã đồng bộ mới nhất” |
| Backend push accepted, app chưa nhận | Không cần UI giả định đã có dữ liệu | “Đã cập nhật nền thành công” |
| OS đã gọi callback nhưng fetch chưa xong | “Đang kiểm tra cập nhật” nếu UI foreground quan sát | “Đã nhận tất cả thay đổi” |
| Client commit R21 | “Đã cập nhật lúc …” theo timestamp thực | Timestamp của APNs accepted |
| User mở app sau nhiều ngày | “Đang cập nhật dữ liệu…” và cho xem cache nếu hợp lệ | Spinner chặn mọi chức năng vô hạn |
| User cần đăng nhập lại | “Đăng nhập để kiểm tra cập nhật” | Vòng silent push retry bằng token account khác |

### 17.3. Accessibility và pin

- Trạng thái freshness có **text label** cho TalkBack/VoiceOver, không chỉ biểu tượng chấm xanh.
- Nút **Làm mới** đủ vùng chạm, có tiến độ và thông báo lỗi không chặn nhập liệu.
- Không chiếm focus từ form đang gõ mỗi khi background fetch hoàn tất.
- Không lặp toast/banner cho mỗi hint trùng.
- Không tạo quá nhiều poll/network wakes chỉ để spinner luôn chuyển động.
- User opt-out/background refresh settings phải được tôn trọng; app vẫn có cách dùng dữ liệu offline và manual refresh.

### 17.4. Người dùng cần thông báo thì sao?

Nếu cần **báo tin** có sự kiện mới, dùng alert push **theo OS notification permission và user preferences**; silent push chỉ giúp cập nhật dữ liệu. Không biến một silent push thành hệ thống thông báo ẩn mà người dùng không thể kiểm soát, và không đảm bảo alert push cũng sẽ hiện nếu OS DND/Focus, offline hoặc hết TTL.

## 18. Threat model: silent không đồng nghĩa vô hại

### 18.1. Tài nguyên và dữ liệu nhạy cảm

| Bề mặt | Rủi ro | Kiểm soát |
|---|---|---|
| APNs/FCM payload | ID/PII/token bị lộ trong provider/logs | Payload tối thiểu, không secret, TTL phù hợp |
| Push endpoint backend | Client yêu cầu gửi tới token tùy ý | Auth, authorization, rate limits, token registry |
| App callback | Payload bị sai/giả/old owner | Parse whitelist, validation, auth fetch, no auto mutation |
| Local DB/cache | Response A ghi sang B | Tenant scope, session generation, DB transaction fence |
| Data refresh | Server R20 ghi đè R21 | Revision/CAS, monotonic checkpoint |
| Fetch network | Silent push spam gây pin/data exhaustion | Debounce, batching, rate limits, backoff |
| User privacy | Theo dõi installation qua event timestamps | Minimize telemetry/retention, consent |
| Authorization revocation | App giữ bản cache report không còn quyền | Server denies, local access/retention policy |
| Critical event | Silent push không đến nên không ai phản hồi | Escalation/ack channels khác, không chỉ silent push |

### 18.2. Payload là dữ liệu không đáng tin cậy

Ngay cả khi provider transport được xác thực ở server, client vẫn nên xem payload là **hint không đủ để cấp quyền**. Một event ID có thể tới muộn sau khi account logout hoặc sau khi backend đổi quyền. Endpoint fetch và local data access phải kiểm:

1. Schema/version/kind hợp lệ và các ID trong giới hạn.
2. Current account/tenant và auth token phù hợp.
3. Backend trả resource với owner/right ở thời điểm fetch.
4. Server revision/cursor hợp lệ, không áp dữ liệu cũ hơn.
5. Local transaction thành công; khi không, checkpoint giữ nguyên.
6. Không log raw payload chứa dữ liệu nhạy cảm.

### 18.3. Tấn công bằng notification storm

Một actor gửi nhiều request push tới endpoint không được bảo vệ có thể gây:

- Phí provider/server và network request tăng.
- CPU/radio wakeups trên thiết bị.
- App liên tục fetch cùng cursor.
- Tăng khả năng mất pin/dữ liệu và ảnh hưởng trải nghiệm.

Phòng vệ ở backend (auth, dedupe, event semantics, rate limit) và client (bounded handler, cache cursor, coalescing, backoff). Không tin mỗi callback đều phải mở một HTTP connection mới.

### 18.4. Mã hóa và tính toàn vẹn

HTTPS/API auth cần kiểm khi fetch, bảo đảm resource scope. Không đặt private file/signed URL tồn tại lâu trong data message. Nếu cần end-to-end encryption cho một loại dữ liệu nhạy cảm, phải thiết kế key management và device capabilities riêng; **silent push không tự giải quyết bảo mật dữ liệu** chỉ vì không hiện nội dung trên lock screen.

## 19. Mô hình quyết định sync thuần logic, không phụ thuộc callback OS

Một cách kiểm thử dễ tái lập là tách **quyết định có cần fetch** ra khỏi FCM/APNs handlers. Handler chỉ truyền hint đến coordinator; coordinator nhìn vào account, checkpoint, độ cũ dữ liệu và work đang chạy để quyết định.

### 19.1. Các kết quả policy

| Kết quả | Ý nghĩa | Điều không hứa |
|---|---|---|
| `IGNORE_UNAUTHORIZED` | Không có quyền/owner phù hợp | Đã xóa toàn bộ event backend |
| `ALREADY_CURRENT` | Hint với revision cũ hơn/không cần fetch theo snapshot đáng tin | Server không bao giờ còn update khác |
| `COALESCE_EXISTING` | Đã có reconciliation cho scope này; ghi nhận tín hiệu mới | Worker chắc chắn chạy đúng giờ |
| `REQUEST_DEFERRED` | Có việc cần làm nhưng app không foreground/không đủ điều kiện ngay | BGTask/WorkManager sẽ được OS cấp lượt tức thì |
| `REFRESH_FOREGROUND` | User đang xem cần dữ liệu và có auth/network | API/backend/DB sẽ chắc chắn thành công |

Các kết quả trên là **domain policy**, không phải enum do Android/iOS cung cấp. Một app có thể chọn policy cụ thể khác theo mục tiêu sản phẩm; điều quan trọng là không dùng trực tiếp callback như ACK đã đồng bộ.

### 19.2. Kotlin policy độc lập

```kotlin
enum class RefreshDecision {
    IGNORE_UNAUTHORIZED,
    ALREADY_CURRENT,
    COALESCE_EXISTING,
    REQUEST_DEFERRED,
    REFRESH_FOREGROUND
}

data class ReportHintContext(
    val currentlyAuthenticated: Boolean,
    val accountScopeMatches: Boolean,
    val localConfirmedRevision: Long,
    val hintedRevision: Long?,
    val refreshAlreadyRequestedOrRunning: Boolean,
    val isForegroundAndOnline: Boolean
)

fun chooseReportRefreshDecision(
    value: ReportHintContext
): RefreshDecision {
    if (!value.currentlyAuthenticated ||
        !value.accountScopeMatches) {
        return RefreshDecision.IGNORE_UNAUTHORIZED
    }

    val hinted = value.hintedRevision
    if (hinted != null &&
        hinted >= 0L &&
        hinted <= value.localConfirmedRevision) {
        return RefreshDecision.ALREADY_CURRENT
    }

    if (value.refreshAlreadyRequestedOrRunning) {
        return RefreshDecision.COALESCE_EXISTING
    }

    return if (value.isForegroundAndOnline) {
        RefreshDecision.REFRESH_FOREGROUND
    } else {
        RefreshDecision.REQUEST_DEFERRED
    }
}
```

**Phạm vi:** đây là policy cho **hint có numeric revision** trong một scope đơn điệu đã được xác định; với opaque cursor hoặc nhiều report IDs, không so revision như số toàn cục. Vì hinted revision là dữ liệu chưa tin, giá trị `hinted = -1` trong ví dụ sẽ không kích hoạt `ALREADY_CURRENT`; production nên **reject** malformed payload tại parser hoặc chọn safe fetch. `ALREADY_CURRENT` chỉ có nghĩa **không fetch do hint cụ thể này**, không thay periodic/foreground freshness policy.

### 19.3. Unit tests Kotlin

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class RefreshDecisionTest {
    @Test
    fun oldHintDoesNotOverwriteNewState() {
        val result = chooseReportRefreshDecision(
            ReportHintContext(
                currentlyAuthenticated = true,
                accountScopeMatches = true,
                localConfirmedRevision = 22,
                hintedRevision = 21,
                refreshAlreadyRequestedOrRunning = false,
                isForegroundAndOnline = false
            )
        )
        assertEquals(RefreshDecision.ALREADY_CURRENT, result)
    }

    @Test
    fun noAuthDoesNotUseAnotherAccount() {
        val result = chooseReportRefreshDecision(
            ReportHintContext(
                currentlyAuthenticated = true,
                accountScopeMatches = false,
                localConfirmedRevision = 20,
                hintedRevision = 21,
                refreshAlreadyRequestedOrRunning = false,
                isForegroundAndOnline = true
            )
        )
        assertEquals(RefreshDecision.IGNORE_UNAUTHORIZED, result)
    }

    @Test
    fun duplicateHintCoalescesWithExistingWork() {
        val result = chooseReportRefreshDecision(
            ReportHintContext(
                currentlyAuthenticated = true,
                accountScopeMatches = true,
                localConfirmedRevision = 20,
                hintedRevision = 21,
                refreshAlreadyRequestedOrRunning = true,
                isForegroundAndOnline = false
            )
        )
        assertEquals(RefreshDecision.COALESCE_EXISTING, result)
    }

    @Test
    fun missingCallbackNotRequiredForForegroundRefresh() {
        val result = chooseReportRefreshDecision(
            ReportHintContext(
                currentlyAuthenticated = true,
                accountScopeMatches = true,
                localConfirmedRevision = 20,
                hintedRevision = null,
                refreshAlreadyRequestedOrRunning = false,
                isForegroundAndOnline = true
            )
        )
        assertEquals(RefreshDecision.REFRESH_FOREGROUND, result)
    }

    @Test
    fun backgroundEligibleIntentStillDeferred() {
        val result = chooseReportRefreshDecision(
            ReportHintContext(
                currentlyAuthenticated = true,
                accountScopeMatches = true,
                localConfirmedRevision = 20,
                hintedRevision = 21,
                refreshAlreadyRequestedOrRunning = false,
                isForegroundAndOnline = false
            )
        )
        assertEquals(RefreshDecision.REQUEST_DEFERRED, result)
    }
}
```

Đây là **unit tests mẫu chưa chạy**. Chúng không chứng minh FCM sẽ gọi `onMessageReceived` hoặc WorkManager được start đúng giờ; chúng chỉ xác minh policy không tin event cũ và không dùng token khác account.

### 19.4. Swift policy tương ứng

```swift
import Foundation

enum ReportRefreshDecision: Equatable {
    case ignoreUnauthorized
    case alreadyCurrent
    case coalesceExisting
    case requestDeferred
    case refreshForeground
}

struct ReportHintContext {
    let authenticated: Bool
    let accountMatches: Bool
    let confirmedRevision: Int64
    let hintedRevision: Int64?
    let refreshRunning: Bool
    let foregroundAndOnline: Bool
}

func chooseReportRefresh(
    _ ctx: ReportHintContext
) -> ReportRefreshDecision {
    guard ctx.authenticated, ctx.accountMatches else {
        return .ignoreUnauthorized
    }

    if let hinted = ctx.hintedRevision,
       hinted >= 0 && hinted <= ctx.confirmedRevision {
        return .alreadyCurrent
    }

    if ctx.refreshRunning { return .coalesceExisting }
    return ctx.foregroundAndOnline
        ? .refreshForeground
        : .requestDeferred
}
```

```swift
import XCTest

final class ReportRefreshPolicyTests: XCTestCase {
    func testOldRevisionDoesNotTriggerStaleCommit() {
        let result = chooseReportRefresh(
            ReportHintContext(
                authenticated: true,
                accountMatches: true,
                confirmedRevision: 22,
                hintedRevision: 21,
                refreshRunning: false,
                foregroundAndOnline: false
            )
        )
        XCTAssertEqual(result, .alreadyCurrent)
    }

    func testWrongAccountIsRejected() {
        let result = chooseReportRefresh(
            ReportHintContext(
                authenticated: true,
                accountMatches: false,
                confirmedRevision: 20,
                hintedRevision: 21,
                refreshRunning: false,
                foregroundAndOnline: true
            )
        )
        XCTAssertEqual(result, .ignoreUnauthorized)
    }

    func testForegroundFetchEvenWithoutPushHint() {
        let result = chooseReportRefresh(
            ReportHintContext(
                authenticated: true,
                accountMatches: true,
                confirmedRevision: 20,
                hintedRevision: nil,
                refreshRunning: false,
                foregroundAndOnline: true
            )
        )
        XCTAssertEqual(result, .refreshForeground)
    }
}
```

**Mã Swift/Kotlin độc lập OS chưa cần build ở bước viết bài**. Chức năng thật cần parser, timeouts, proper account session validation, dependency injection và DB state. Không dùng hàm trả `alreadyCurrent` làm bằng chứng backend không có revision mới hơn; đây chỉ là đánh giá một hint trong phạm vi checkpoint đã xác minh.

## 20. Transactional cursor: kiểm thử tính nguyên tử khi crash

### 20.1. Mô hình DB

```text
TABLE report_projection (
  account_scope,
  report_id,
  server_revision,
  status,
  content_reference,
  PRIMARY KEY(account_scope, report_id)
)

TABLE sync_checkpoint (
  account_scope,
  resource_scope,
  cursor,
  last_successful_sync_at,
  refresh_generation,
  PRIMARY KEY(account_scope, resource_scope)
)

TABLE local_outbox (
  account_scope,
  operation_id,
  payload_reference,
  state,
  PRIMARY KEY(account_scope, operation_id)
)
```

**Không dùng numeric cursor nếu backend chỉ cấp opaque cursor**; DB giữ token nguyên vẹn như API định nghĩa. Trong ví dụ, một dự án thực tế có thể dùng Room (Android) hoặc Core Data/SQLite/SwiftData (iOS), nhưng vẫn cần transaction cho projection/checkpoint.

### 20.2. Quy tắc update version

```text
on authenticated delta(response, account=A):
  begin transaction
    verify activeOwnerOrAuthorizedPartition == A
    for each item:
      if item.serverRevision > local.serverRevision:
          apply server projection for item
      else:
          ignore older/equal update
    update checkpoint cursor from validated response
  commit

on crash/transaction rollback:
  old data+old cursor remain
```

Nếu response có cursor mới nhưng không đủ trang hoặc có thứ tự dependency, không advance checkpoint trước khi xử lý xong phạm vi dữ liệu tương ứng. Nếu app đã có local outbox edits, merge theo conflict policy; không dùng replace database để xóa pending user changes.

### 20.3. Crash window matrix

| Điểm crash | Kết quả có thể còn | Cách phục hồi |
|---|---|---|
| Push server accepted, device chưa nhận | Server R21, client R20 | Foreground fetch hoặc next OS opportunity |
| Callback đã bắt đầu, chưa HTTP | Hint trong RAM có thể mất | App không phụ thuộc hint để fetch |
| Hint persisted, chưa enqueue work | DB refreshRequested=true | Schedule khi app mở lại |
| HTTP response về, chưa DB transaction | Client vẫn R20 | Fetch lại delta, idempotent apply |
| DB transaction đang chạy | Atomic rollback/commit theo DB contract | Không có cursor vượt data |
| DB commit thành công, callback bị terminate | Client R21 | Lần sau đọc R21, không tạo side effects trùng |
| Account đổi trước DB commit | Network response A vẫn có thể đến | Fencing không ghi A response vào B |
| Server R22 rồi R21 response đến muộn | Client có R22 | Không downgrade revision |

### 20.4. Dữ liệu tải về cần theo dõi độ mới nào?

Một client có thể chỉ tải metadata nhanh trong silent callback, chưa tải media lớn; nó không được nói “đã tải đủ file offline” khi mới có report status. Tách:

- Report metadata revision confirmed.
- Media preview/attachment download status.
- Local pending edits outbox state.
- Last successful server sync time.
- User-visible unread/read state.

Mỗi lớp có nguồn sự thật và thời điểm riêng. Notification và background update không tự chứng minh file 200 MB đã sẵn sàng offline.

## 21. Chiến lược kiểm thử: không kiểm soát OS nhưng vẫn kiểm soát tính đúng

### 21.1. Bốn tầng bằng chứng

| Tầng | Công cụ/fixture | Kiểm chứng được | Không kiểm chứng được |
|---|---|---|---|
| Unit | Policy pure function, fake clock, parser, repo reducer | Chọn sync intent, owner check, stale revision | OS thực sự giao push |
| Integration | Fake provider/server, test DB, fault injection, fake scheduler | Transactional cursor, retry/crash windows, idempotency | Doze/Low Power Mode ngoài đời |
| Instrumented/device | Android thật + FCM, iPhone thật + APNs, network/power conditions | Callback có/không, permission/OS state, handling | Tương lai mọi lần delivery đều đúng giờ |
| Field observation | Telemetry có consent, theo model/OS/SDK/version | Phân phối độ trễ, user impact, regressions | Hard guarantee từng thiết bị |

**Bài học trọng tâm:** không chạy được callback trên một iPhone test **không tự là lỗi app**, nếu APNs/OS được phép trì hoãn. Ngược lại, **callback chạy nhưng repository mất dữ liệu hoặc mở nhầm owner** là lỗi app có thể kiểm chứng và phải sửa.

### 21.2. Test iOS trên thiết bị thật

Nên chuẩn bị:

- APNs development/production environment nhất quán với provisioning và token.
- Thiết bị iPhone thật ở ít nhất hai phiên bản iOS được hỗ trợ (khi có).
- Background Modes remote notifications và cấu hình entitlement đúng.
- User bật/tắt Background App Refresh/Low Power Mode theo từng lượt.
- App foreground/background, OS termination và user force-quit **ghi riêng**.
- Server test fixture có thể gửi một payload background hợp lệ và ghi accepted/errors.
- App logs giảm nhạy cảm ghi actual callback, duration, fetch, DB commit, không ghi APNs token.

Mô phỏng callback qua debugging facilities kiểm được **handler logic**, **không chứng minh iOS production sẽ cấp lượt**. Nếu không có APNs credentials/thiết bị thật, ghi `BLOCKED` cho delivery test.

### 21.3. Test Android trên thiết bị thật

Cần:

- Android phone/OS/API/target và môi trường có FCM thực sự hoạt động.
- Data-only normal priority và một trường hợp high priority **đúng policy**.
- Doze, App Standby, Battery Saver, OEM background restriction, offline/captive portal và user force-stop trong lab được phép.
- WorkManager/JobScheduler instrumentation, actual worker start/cancel, DB checkpoint/owner.
- Server test provider response và token invalid/rotation.
- Test full data-only vs notification-only/mixed để biết callback khác nhau thế nào.

Không dùng việc emulator nhận data message trong foreground làm bằng chứng app sẽ chạy background trên mọi OEM. Tránh lệnh cưỡng ép Doze/quota trên máy cá nhân hoặc máy người khác ngoài phòng test có phục hồi cấu hình.

### 21.4. Thử nghiệm tình huống “không có callback”

Một test rất quan trọng:

1. Backend commit R21 và cố ý **không gửi** push, hoặc server test hook drop hint trước provider.
2. User mở app sau một khoảng, client vẫn R20.
3. Foreground repository fetch từ checkpoint R20, nhận R21/R22.
4. Data + cursor commit atomically, UI hiển thị đúng server version.
5. Kiểm domain event server không bị mất, không có duplicate notification, outbox local không bị xóa.

Nếu test này PASS, hệ thống đã chứng minh **không cần push đến để vẫn đúng sau khi app mở**. Nó không chứng minh user được cập nhật trong background — phải báo rõ hai yêu cầu khác nhau.

### 21.5. Thử nghiệm lỗi sau khi callback có cơ hội

Hãy fake:

```text
Case 1: callback -> HTTP timeout -> no DB commit -> retry later
Case 2: callback -> HTTP 200 R21 -> DB transaction failure
Case 3: callback -> HTTP 200 R21 -> DB committed -> process killed
Case 4: callback -> server R22 -> late R21 response -> no downgrade
Case 5: callback for account A -> B logged in -> A write fenced
Case 6: callback -> 100 duplicate hints -> bounded one/few GETs
Case 7: OS expiration -> cancellation -> checkpoint remains valid
Case 8: old opaque cursor expired -> full snapshot recovery
```

Không đòi test trên thiết bị thật cho mọi failure injection DB/backend; unit/integration đáng tin và **được ghi đúng tầng**. Riêng behavior OS/FCM/APNs thực phải kiểm trên thiết bị hỗ trợ khi release.

## 22. Ma trận kiểm thử silent push và cập nhật nền

Danh sách `SNP-01..SNP-80` là **kế hoạch**, không phải kết quả đã chạy. Ghi `PASS` khi có actual/evidence; `FAIL` khi invariant sai; `BLOCKED` nếu thiếu tool/device/credential/permission; `N/A` khi không hỗ trợ API hoặc không có tính năng đó và nêu lý do. Với test cần OS callback, việc **NOT_OBSERVED** khác với lỗi implementation.

### 22.1. Khái niệm và server/provider boundary

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **SNP-01** | Backend commit CV-081 revision 21 | R21 persist độc lập với delivery | Backend DB |
| **SNP-02** | Backend tạo EV-CV081-R21 | Event ID ổn định và tenant scoped | Backend event |
| **SNP-03** | Dispatcher chết sau domain commit, trước provider send | Server event/outbox còn cho retry | Reliability |
| **SNP-04** | Provider FCM/APNs accepted hint | Ghi provider accepted, không báo client updated | Observability |
| **SNP-05** | Provider send trả invalid credentials/topic | Phân loại config failure, domain không rollback | Server config |
| **SNP-06** | Server cố gửi khi token invalid | Chỉ deactivate installation token liên quan | Token lifecycle |
| **SNP-07** | Một account có hai installations | Gửi/registry đúng scope, các attempts độc lập | Multi-device |
| **SNP-08** | A logout/B login cùng installation | Token rebind/fence, không có data A gửi cho B trái policy | Owner |
| **SNP-09** | Client gửi yêu cầu push tới arbitrary token | Backend auth/rate limit ngăn abuse | Security |
| **SNP-10** | Push chứa raw token/private report text | Validation/redaction reject payload không cần thiết | Privacy |
| **SNP-11** | Event chưa được commit nhưng push bị gửi trước | Test phát hiện kiến trúc sai; dispatch sau commit | Transaction |
| **SNP-12** | Dispatcher retry cùng event sau mất receipt | Event không nhân đôi, client chịu duplicate hint | Idempotency |
| **SNP-13** | Nhiều event có thể collapse | Vẫn giữ đầy đủ domain event log/cursor | Transport |
| **SNP-14** | TTL hết khi thiết bị offline | Không có callback có thể hợp lệ; foreground fetch phục hồi | Provider TTL |
| **SNP-15** | Provider accepted nhưng callback chưa xảy ra | Không tự ghi synced hoặc user seen | Semantics |
| **SNP-16** | Server gửi 100 hints liên tục | Batching/rate limit, không ép 100 wakes | Performance |

### 22.2. iOS APNs và BackgroundTasks

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **SNP-17** | APNs payload chỉ có `content-available=1` | Có schema background hợp lệ, không alert/sound giả | iOS payload |
| **SNP-18** | APNs `apns-push-type=background`/priority 5 | Headers theo loại và APNs contract | iOS headers |
| **SNP-19** | APNs topic/environment khác app | Provider trả lỗi cấu hình; backend phân loại | APNs config |
| **SNP-20** | iOS thiếu Background Modes remote notifications | Setup fail/behavior không như dự kiến được ghi đúng | iOS setup |
| **SNP-21** | APNs token rotation | Backend cập nhật token theo installation và auth | iOS registration |
| **SNP-22** | APNs accepted nhưng user chưa mở app | Không hứa didReceive callback ngay | iOS OS control |
| **SNP-23** | iOS được cấp background callback | Bounded fetch + completion theo kết quả thật | iOS callback |
| **SNP-24** | Callback không có hint schema hợp lệ | Trả noData/failure phù hợp, không commit giả | iOS parser |
| **SNP-25** | HTTP timeout trong callback | Không advance checkpoint, completion phản ánh lỗi | iOS network |
| **SNP-26** | Callback và cancellation/expiration cạnh tranh | Không double-complete, không tạo task sống vô hạn | iOS race |
| **SNP-27** | iOS Low Power Mode bật | Không hứa callback; foreground path vẫn đúng | iOS battery |
| **SNP-28** | Background App Refresh bị tắt | Không ép background fetch; data vẫn lấy khi foreground | iOS settings |
| **SNP-29** | User force-quit app, gửi silent push | Không hứa callback nền được gọi | iOS force-quit |
| **SNP-30** | OS terminate process do memory | Checkpoint bền, lần sau resume/reconcile | iOS recovery |
| **SNP-31** | BGAppRefreshTask earliest +30 phút | Không biến earliestBeginDate thành SLA | iOS scheduler |
| **SNP-32** | BGTask expiration giữa delta fetch | Cancel/retain checkpoint và retry khi có cơ hội | iOS expiration |
| **SNP-33** | BGProcessingTask yêu cầu network/power | Constraints không ép OS cấp lượt | iOS processing |
| **SNP-34** | Background URLSession file upload | Dùng file persistent/receipt, không chạy arbitrary code | iOS transfer |
| **SNP-35** | Silent push đến khi user đang mở report | Có thể coalesce với foreground fetch | iOS foreground |
| **SNP-36** | iOS chỉ có simulator, không có APNs device evidence | Đánh dấu BLOCKED cho real delivery, unit test riêng | Evidence |

### 22.3. Android FCM, WorkManager và hạn chế nền

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **SNP-37** | FCM data-only NORMAL, app foreground | Parse hint bounded, không show banner giả | Android FCM |
| **SNP-38** | FCM data-only NORMAL, app background | Callback có thể delay, không hứa exact run | Android FCM |
| **SNP-39** | FCM notification-only khi background | Không assume onMessageReceived luôn được gọi | Android message type |
| **SNP-40** | FCM mixed message | Test tránh double notification/missing data path | Android message type |
| **SNP-41** | FCM HIGH cho sự kiện đủ điều kiện | Có policy/quotas, không coi là bảo đảm ngay | Android priority |
| **SNP-42** | HIGH bị deprioritized hoặc quota hết | Fallback/diagnostics đúng, không bypass policy | Android quota |
| **SNP-43** | Android Doze/idle đang bật | Data message/WorkManager có thể hoãn, DB không mất | Android device |
| **SNP-44** | Android App Standby restricted | Không hứa callback/worker đúng phút | Android standby |
| **SNP-45** | Android Battery Saver/OEM restrictions | App vẫn foreground-refresh và hiển thị cache | Android battery |
| **SNP-46** | Android user force-stop | Không hứa FCM tự khởi chạy app trong force-stop | Android force-stop |
| **SNP-47** | Android không có GMS/FCM support | Ghi capability/fallback; không báo FCM pass | Distribution |
| **SNP-48** | `onMessageReceived` được cấp lượt ngắn | Không HTTP loop/media upload dài trong callback | Android runtime |
| **SNP-49** | Callback lưu hint rồi app kill trước enqueue | Foreground đọc pending flag và reschedule | Crash window |
| **SNP-50** | Enqueue WorkManager NETWORK constraint | App chưa đánh synced cho tới DB commit | Android work |
| **SNP-51** | ExistingWorkPolicy.KEEP gần worker finish | Operation/hint mới không bị kẹt vĩnh viễn | Work race |
| **SNP-52** | WorkManager chưa start dù mạng trở lại | UI stale/pending, không gán server lỗi | Scheduling |
| **SNP-53** | Worker bị OS cancel giữa HTTP | Cancellation hợp tác, checkpoint không advance giả | Coroutine |
| **SNP-54** | Worker trả success nhưng auth blocked | UI vẫn AUTH_REQUIRED, không toàn bộ synced | Domain semantics |
| **SNP-55** | POST_NOTIFICATIONS denied trên OS tương ứng | Data core không phụ thuộc display; không bypass CPU limits | Permissions |
| **SNP-56** | Android service nhận token mới | Registry cập nhật theo auth, không log token | Token refresh |

### 22.4. Đồng bộ phiên bản, khôi phục và chủ sở hữu

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **SNP-57** | Không có push nào, user mở app | Foreground fetch R21/R22 thành công theo auth | Core reliability |
| **SNP-58** | R21 bị collapse, chỉ R22 tới | Delta cursor không bỏ R21-required side effects | Server cursor |
| **SNP-59** | R22 đến trước R21 | DB không bị hạ revision từ 22 về 21 | Ordering |
| **SNP-60** | Cùng EV-CV081-R21 tới 5 lần | Dedupe/coalesce fetch, không tăng unread 5 lần | Idempotency |
| **SNP-61** | Cursor snapshot quá cũ/hết hạn | Snapshot recovery có paging và không mất local outbox | Recovery |
| **SNP-62** | Process chết sau HTTP response, trước DB commit | Cursor R20 còn, retry fetch không bỏ dữ liệu | Atomicity |
| **SNP-63** | Data R21 commit, cursor chưa ghi trong transaction | Test phát hiện crash window; sửa atomic commit | DB integration |
| **SNP-64** | Data+cursor R21 atomic commit thành công | Sau restart vẫn nhất quán | Persistence |
| **SNP-65** | Backend R22 response về rồi R21 response về muộn | DB compare revision/CAS, không downgrade | Concurrency |
| **SNP-66** | User A logout/B login khi request A đang bay | Không dùng token B cho A, không commit A vào B | Security |
| **SNP-67** | Notification hint mang eventId không rõ chủ | Không cấp quyền đọc bằng payload, fetch qua auth | Authorization |
| **SNP-68** | User đã mất quyền đọc CV-081 | Server deny và local retention/access policy áp dụng | Access revocation |
| **SNP-69** | Local draft chưa ACK trong lúc delta update | Preserve outbox, merge/conflict không mất draft | Offline |
| **SNP-70** | User mở app khi online ngay sau silent callback | Single-flight/batch tránh ba GET trùng | Performance |
| **SNP-71** | Server 429/Retry-After | Backoff theo server, không retry storm | Rate limit |
| **SNP-72** | Mutation request timeout sau commit | Reconcile stable op ID, không tạo bản trùng | Idempotency |

### 22.5. UX, dữ liệu vận hành và quyền riêng tư

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **SNP-73** | Provider accepted không có client callback log | Metric callback NOT_OBSERVED, không điền accepted time | Telemetry |
| **SNP-74** | Client nhận hint nhưng fetch timeout | LastSuccessfulSync không được tự cập nhật | UI truth |
| **SNP-75** | Client đã có report R21 nhưng media chưa tải | UI phân biệt metadata synced và attachment offline pending | Product |
| **SNP-76** | TalkBack/VoiceOver/large text khi cache stale | Cảnh báo độ cũ và Refresh action truy cập được | Accessibility |
| **SNP-77** | Silent payload chứa secret/PII | Reject/redact logs và payload; security review | Privacy |
| **SNP-78** | So sánh 100 notifications với 1 coalesced fetch | Đo bytes/wakeups thật, không giả giảm pin tuyến tính | Energy |
| **SNP-79** | App cập nhật target SDK/iOS version/FCM SDK | Regression test headers/permission/callback/background | Release |
| **SNP-80** | Backend R21 vẫn có khi push mất, user mở lúc 09:00 | App cập nhật đúng revision không phụ thuộc push | End-to-end |

### 22.6. Thứ tự ưu tiên khi nguồn lực hạn chế

Nhóm ưu tiên đầu gồm **SNP-01..15**, **SNP-17..29**, **SNP-37..39**, **SNP-43..54**, **SNP-57..70**, **SNP-73..80** — các ca này kiểm tra khả năng **không mất dữ liệu và không tuyên bố đã sync khi chưa thực sự fetch/commit**. Nhóm phát hành có thiết bị/khả năng cụ thể cần bổ sung tất cả các ca liên quan token, power, Android OEM, APNs/FCM provider và media transfer.

**Không gán PASS cho một OS production callback chưa từng quan sát.** Nếu backend accepted và client không thấy callback trong test window, có thể kết luận backend/provider submit pass (nếu response xác minh được), còn device callback **NOT_OBSERVED**; cần phân biệt test case nào chỉ đòi local-data invariant với case cần device actual delivery.

### 22.7. Mẫu báo cáo thiết bị Android

```text
Case: SNP-43
Run ID: silent-device-android-01
App build / target SDK / Firebase Messaging version: [actual]
Device model / OEM / API / GMS capability: [actual]
Power state: Doze/standby/battery saver [observed]
Network: Wi-Fi/cellular/offline [observed]
Owner: test-A, report CV-081
Local checkpoint before: reports-rev-20
Push eventId: EV-CV081-R21

Server domain commit: [UTC evidence]
FCM submit/accept: [UTC, sanitized provider status]
Callback observed at: [UTC or NOT_OBSERVED]
Worker actual start/finish: [UTC or NOT_OBSERVED]
Fetch result: [server revision/error class]
DB checkpoint after: [actual]
Foreground recovery: [actual]

Expected:
  no false synced, no cross-account write,
  R21 recovered when foreground and authenticated,
  scheduler delay does not erase local state.
Actual: [...]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [sanitized server receipt, WorkInfo, DB snapshot]
```

### 22.8. Mẫu báo cáo iOS APNs background

```text
Case: SNP-23
Run ID: silent-device-ios-01
iPhone model / iOS / app build / APNs environment: [actual]
Push capability + Background Mode: [verified]
Background App Refresh / Low Power Mode: [observed]
App state: background / system terminated / force-quit
Account: test-A, CV-081 R20
APNs event: EV-CV081-R21

Backend APNs request:
  push-type=background, priority=5, topic=[redacted test app id]
  response: [accepted/error, sanitized]
Device:
  callback invoked?: YES / NO / NOT_OBSERVED
  fetchCompletion result?: NEW_DATA / NO_DATA / FAILED / N/A
  DB checkpoint committed?: [revision or unchanged]
  user foreground recovery?: [result]

Expected:
  accepted != callback;
  callback may be absent, app still recovers on foreground;
  no stale/unauthorized commit.
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [server log, on-device traces, DB state]
```

**Đo trong test thật nhưng báo đúng giới hạn**: không tự thêm một timestamp delivery từ server vào biên bản nếu telemetry chỉ có provider accepted. Không nhập APNs signing key, FCM service account, raw device token hoặc private report payload vào test artifacts.

## 23. Bài thực hành tổng hợp: một sự kiện server, ba đường thực thi độc lập

### 23.1. Đề bài

Nhóm phát triển tính năng **cập nhật trạng thái báo cáo khi ứng dụng không mở** cho **Nhật ký hiện trường**. Có một báo cáo `CV-081` và tài khoản thử `test-A`. Client đã lưu R20; backend commit R21 vào **08:00:00** và gửi một silent/data push, provider accepted vào **08:00:04**. Điện thoại mất mạng **08:00–08:35**, người dùng mở app **09:00**.

Thực hiện **ba lượt test độc lập**:

**Lượt A — Có callback:** sau mạng trở lại, OS gọi background callback lúc **08:42** trong fixture; app fetch delta, commit R21 và ghi cursor. Kiểm tra status/cursor trước và sau, thời lượng thực callback, không hiện banner bí mật.

**Lượt B — Không nhận silent push:** app không có callback trước 09:00; user mở app, foreground repo thấy R20 stale và fetch R21 hoặc R22. Đảm bảo app không phụ thuộc vào push để biết trạng thái mới.

**Lượt C — Bị ngắt giữa chừng:** OS gọi callback nhưng network timeout/expiration xảy ra sau request; DB vẫn R20 (trừ khi transaction đã commit toàn bộ), next opportunity tiếp tục. Nếu backend đã có R22 trước lần sau, client không bắt buộc áp từng payload R21 riêng lẻ nếu delta/snapshot trả current state theo contract.

**Không tính trung bình ba lượt** như ba samples cùng một môi trường OS thực: B không có callback timestamp, C có cancellation, A có đủ điều kiện. Một phép tính trung bình với các giá trị “ngầm suy” sẽ tạo metric giả.

### 23.2. Phần 1 — Thiết kế backend

Yêu cầu:

1. Transaction commit status CV-081 R21 và domain event `EV-CV081-R21`.
2. Push dispatch outbox có provider delivery attempts; retry transient nhưng domain event không rollback.
3. Không đặt toàn bộ báo cáo hoặc credential vào APNs/FCM payload.
4. Server API `GET /reports/changes?cursor=...` hoặc API snapshot current state có authorization và stable cursor.
5. Token registration/rotation theo installation, tenant/account, environment/provider và opt-in policy.
6. API versioning để event R22 có thể tới trước R21 mà client vẫn nhận final state đúng.
7. Lưu server accepted và app ACK/sync receipt ở **hai lớp riêng**; provider không xác nhận client DB commit.

### 23.3. Phần 2 — Triển khai Android

Yêu cầu:

1. FirebaseMessagingService nhận FCM **data-only** hint `kind=report_data_changed`, `eventId`, `cursorHint`.
2. Validate schema và owner context; không xử lý payload như bằng chứng authorization.
3. Handler chỉ ghi hint/refresh flag nhỏ và xin lịch WorkManager phù hợp, không upload file lớn.
4. WorkManager constraints/unique work không bỏ vĩnh viễn generation mới khi worker sắp kết thúc.
5. Repository fetch delta theo current auth, commit server projection + cursor atomically.
6. Khi user mở app mà không nhận FCM, foreground repository có đường refresh tương đương.
7. Test Doze, Battery Saver, normal/high priority đúng policy, force-stop trên thiết bị Android thật trong lab.
8. Không dùng `POST_NOTIFICATIONS` làm quyền “bắt buộc có” cho mọi data synchronization và không dùng high priority để vượt giới hạn nền.

### 23.4. Phần 3 — Triển khai iOS

Yêu cầu:

1. Cấu hình APNs entitlements/topic/environment và Background Modes remote notifications đúng.
2. Server gửi background push có `aps.content-available=1` và headers phù hợp, không thêm alert/sound/badge cho nhánh silent.
3. AppDelegate callback parse hint, chạy bounded delta fetch khi được OS cấp lượt và call completion đúng một lần.
4. Không dựa vào handler chắc chắn được gọi, nhất là khi user force-quit/Low Power Mode/Background App Refresh off.
5. BGAppRefreshTask/BGProcessingTask có thể là opportunity bổ sung, không gắn earliestBeginDate thành lời hứa.
6. Nếu cần chuyển file lớn, dùng background URLSession theo contract, không dùng silent callback để kéo toàn bộ video.
7. Foreground app launch luôn có đường kiểm tra dữ liệu stale/reconcile.
8. Test APNs accepted vs actual callback trên iPhone thật; nếu không có thiết bị/credential thì đánh dấu `BLOCKED` ở tầng device.

### 23.5. Phần 4 — Đáp án tự đối chiếu số học

Các mốc của **lượt A**:

| Mốc | Thời điểm giả định |
|---|---|
| Backend commit | 08:00:00 |
| Provider accepted | 08:00:04 |
| Device network trở lại | 08:35:00 |
| OS gọi callback | 08:42:00 |
| User mở app | 09:00:00 |

Suy ra:

\[
08{:}00{:}04 - 08{:}00{:}00 = \boxed{4\ \text{giây}}.
\]

\[
08{:}42{:}00 - 08{:}00{:}04
= \boxed{41\ \text{phút}\ 56\ \text{giây}}.
\]

\[
08{:}42{:}00 - 08{:}35{:}00
= \boxed{7\ \text{phút}}.
\]

\[
09{:}00{:}00 - 08{:}42{:}00
= \boxed{18\ \text{phút}}.
\]

Giá trị 18 phút chỉ là thời gian giữa callback **giả định** và thời điểm user mở app, **không tự là freshness lag**. Nếu callback commit R21 lúc 08:42:05, local data đã được cập nhật trước user 18 phút xấp xỉ; nếu callback fail, user vẫn cần foreground fetch. Để tính data freshness, phải dùng **actual local commit timestamp và server state** theo contract, không chỉ số mốc callback.

**Lượt B:** không có callback, vì vậy không có `callbackAt=08:42` và không có `callbackLatency=41m56s`. Hãy dùng `NOT_OBSERVED`; kiểm chứng user mở app R20 → fetch current R21/R22 khi có auth/network.

**Lượt C:** có callback nhưng bị ngắt. Nếu DB transaction chưa commit, checkpoint giữ R20; nếu transaction đã commit đầy đủ, checkpoint có thể R21. Không đoán outcome bằng việc callback đã gọi completion hay process chết, mà đọc DB và server response/receipt.

### 23.6. Phần 5 — Cập nhật sai thứ tự

Thêm một lượt **độc lập**:

```text
08:00 server R21 APPROVED
08:15 server R22 REVOKED
08:35 network returns
08:42 device receives late R21 hint
08:42 authenticated GET returns current R22
08:42 DB commits R22 and corresponding cursor
09:00 user opens CV-081 and sees REVOKED
```

**Sai:** app dùng event R21 payload để ghi `APPROVED` rồi sau đó, khi không có R22 push, giữ mãi APPROVED.

**Đúng:** data from server authoritative API có R22; lưu revision/cursor tương ứng. Nếu một response R21 còn đang bay và về sau R22 commit, transaction so version để không hạ R22 thành R21. Nếu không có mạng lúc 08:42, app giữ R20 với nhãn stale; không tin hint R21 để hiện APPROVED như truth.

### 23.7. Phần 6 — Chính sách account A/B

User A logout, B login khi hint của A đang chờ:

- Backend token registry rebind/unsubscribe theo auth, nhưng message cũ có thể tồn tại trong provider.
- Callback không fetch CV-081 của A bằng token B.
- Nếu network response của A tới sau B login, reject/fence trước DB commit.
- Không để các pending hints/data của A hiện trong báo cáo B.
- Khi A login lại, foreground reconcile current server data theo auth A, không cần đợi lại silent push cũ.
- Diagnostics chỉ ghi owner scope opaque và kết quả authorization đã giảm nhạy cảm.

### 23.8. Biên bản nghiệm thu

```text
SILENT PUSH RESILIENCE REPORT — CV-081
Run ID: [opaque]
Platform: Android/FCM or iOS/APNs
Device/OS/app build: [actual]
Backend event/revision: EV-CV081-R21 / R21
Account/installation scope: test-A / installation-081
Scenario: A CALLBACK / B NO CALLBACK / C INTERRUPTED
Network and power state: [observed]

Evidence:
  backend transaction committed at: [...]
  provider accepted at: [...] / not accepted
  device callback observed at: [...] / NOT_OBSERVED
  authenticated API fetch: [...] / NOT_OBSERVED
  DB checkpoint before/after: [...]
  active owner/session generation: [...]
  UI stale/current state: [...]

Required invariants:
  - never mark R21 synced from provider acceptance alone
  - never overwrite R22 with delayed R21
  - no account A data in account B context
  - foreground can recover if silent push never arrives
  - no private payload/token in logs

Result: PASS / FAIL / BLOCKED / N/A
Test layer: UNIT / INTEGRATION / DEVICE / FIELD
Limitations: [device access / permissions / provider metrics]
```

## 24. Chọn cơ chế theo tính chất công việc

| Tình huống thực tế | Đường ưu tiên | Fallback/tính đúng |
|---|---|---|
| Server vừa đổi revision, muốn UI mới sớm | Silent/data push hint | Foreground fetch, optional deferred refresh |
| User đang xem báo cáo | Foreground authenticated fetch | Cache+stale marker nếu offline |
| App cần thỉnh thoảng fetch feed | BGTaskScheduler/WorkManager theo platform | Stale labeling, retry khi user mở |
| Cần đẩy note outbox vừa lưu offline | Persistent outbox + WorkManager/transfer | Foreground user action, idempotent retry |
| Cần upload media lớn | OS-supported file transfer / user-visible work | Local durable file và server ACK |
| Cần thông báo user về approval | Visible push theo preferences và OS permission | Durable in-app inbox khi mở |
| Cần nhắc thời điểm cá nhân | Local notification/alarm APIs phù hợp | Nội dung task luôn có trong app |
| Cần job backend đúng 02:00 | Server scheduler | Server monitoring/escalation |
| Cần bản ghi tuân thủ hạn chót cứng | User-visible confirmation/server transaction | Không dựa silent push như SLA |

**Lựa chọn đa nền tảng:** logic revision/cursor, outbox, privacy và test policy có thể dùng chung giữa Android/iOS. Nhưng APNs Background Modes, `UIApplicationDelegate` callback, FCM `FirebaseMessagingService`, WorkManager, BGTaskScheduler và URLSession background đòi adapter native hoặc plugin có contract được test trên OS thật. Nếu một framework cross-platform che mất sự kiện expiration/power/owner, cần native integration thay vì mặc định “một callback JS luôn chạy”.

## 25. Những lỗi thiết kế dễ gặp khi triển khai silent push

| Triệu chứng/nhận định | Vì sao sai | Cách xử lý |
|---|---|---|
| “APNs accepted nghĩa iPhone đã đồng bộ” | Provider acceptance không có callback/DB receipt | Đo từng mốc, dùng checkpoint |
| “FCM high priority đảm bảo ngay” | OS/FCM quotas, network, power vẫn quyết định | Ưu tiên đúng policy, không xây SLA |
| “Silent push luôn đánh thức app đã force-quit” | OS hạn chế relaunch sau user force-quit | Foreground reconcile, test riêng |
| “Không nhận push nghĩa server không đổi data” | Backend event là nguồn thật; push có thể mất | Fetch delta/cursor khi mở |
| “Notification permission denied nên không thể fetch” | Display rights khác data sync rights | Tách permission/foreground fetch |
| “BGTaskScheduler earliestBeginDate là đồng hồ” | Chỉ là thời điểm sớm nhất được xem xét | Đo actual run, không hứa phút |
| “WorkManager worker success nghĩa đã synced” | Work result khác repository/server receipt | Dựa DB revision/cursor |
| “onMessageReceived dùng để tải video 300 MB” | Callback ngắn, có background limits | Hint + file transfer mechanism |
| “Silent APNs có thể dùng alert và priority 10 cho nhanh” | Header/loại message không phù hợp | Background push type/priority hợp lệ |
| “Cứ gửi silent push 30 giây/lần” | Bị throttle, hao pin/network và spam | Event-driven, batch/collapse |
| “Callback không tới nên ghi lỗi backend 500” | Có thể chưa hề gửi HTTP | Phân loại provider/OS/HTTP riêng |
| “Hint R21 đủ để set status APPROVED” | Hint cũ/unauthorized/out-of-order | Authenticated delta fetch |
| “Lưu cursor R21 trước rồi xử lý data sau” | Crash sẽ bỏ mất R21 | Data + cursor trong cùng DB transaction |
| “R22 đã local nhưng response R21 về sau vẫn apply” | Làm rollback state sang cũ | Compare revision/CAS |
| “Một pending hint mới khi worker sắp finish chắc được KEEP xử lý” | Race work snapshot vs enqueueUniqueWork | Durable refresh generation + reschedule |
| “FCM token là user ID nên gửi token nào cũng được” | Token thuộc installation, có thể đổi user | Owner-scoped registry và auth |
| “A logout thì message A đã queued tự biến mất” | Provider/OS có thể giao muộn | Subscription rebind + handler fencing |
| “Không có banner thì không có rủi ro privacy” | Background fetch có thể đọc/ghi sai owner | Minimal payload, auth, tenant isolation |
| “Silent push nhận được là user đã đọc” | Không có interaction; có thể app fetch tự động | Định nghĩa read receipt riêng |
| “Một emulator PASS chứng minh push production” | Device, battery, provider environment khác | iPhone/Android thật và logging |
| “Backoff 30 giây bắt worker chạy đúng 30 giây” | OS scheduler có thể trì hoãn | Eligibility chứ không phải actual run |
| “HTTP timeout sau mutation nghĩa server chưa commit” | ACK có thể thất lạc sau commit | Stable operation ID, reconcile |
| “Bỏ hết pending draft khi full snapshot refresh” | Xóa local edits chưa ACK | Merge/outbox isolation |
| “Cursor so lexicographic là so thứ tự sự kiện” | Opaque token không bảo đảm thứ tự chuỗi | Dùng backend contract |
| “BGAppRefreshTask cũng là URLSession file upload” | Scheduler opportunity khác transfer service | Chọn theo work type |
| “Có 100 pushes thì badge/unread +100” | Hints có thể trùng, collapse, out of order | Server-authoritative unread state |
| “Push events thay thế server-side lịch 02:00” | Device không có SLA wakeup | Server scheduler |

## 26. Checklist bàn giao trước phát hành

### 26.1. APNs/iOS

- [ ] Push Notifications capability/provisioning/APNs topic/environment đúng build test/production.
- [ ] Background Modes remote notifications chỉ bật khi có use case thực.
- [ ] Background payload có `aps.content-available=1` và header `apns-push-type: background`, priority đúng policy.
- [ ] Silent payload không có alert/sound/badge hoặc nội dung nhạy cảm cần hiển thị.
- [ ] Backend xử lý APNs response/error, không gọi accepted là device callback.
- [ ] UIApplicationDelegate background remote notification callback được tích hợp đúng lifecycle.
- [ ] Handler làm bounded work, completion đúng một lần và không đợi user dialog.
- [ ] Background App Refresh off/Low Power Mode/iOS force-quit được kiểm thử bằng expected hợp lý.
- [ ] BGAppRefreshTask/BGProcessingTask hỗ trợ cập nhật nền theo cơ hội, không được xem là cron.
- [ ] Background URLSession được dùng cho file transfer phù hợp, không tráo với arbitrary code trong silent callback.
- [ ] iPhone thật xác minh behavior với network/power/OS versions mục tiêu.

### 26.2. FCM/Android

- [ ] FCM project/credentials/token registry và distribution availability được xác minh.
- [ ] Data-only vs notification-only vs mixed message được test rõ foreground/background.
- [ ] Normal/high priority dùng đúng mục đích, không quảng bá high priority là guarantee.
- [ ] FirebaseMessagingService callback ngắn, có validation và không xử lý work dài vô hạn.
- [ ] Hints/pending refresh state được persist khi cần, không giữ duy nhất trong RAM.
- [ ] WorkManager network constraints, retries/backoff và unique work/race được xử lý.
- [ ] Android Doze/App Standby/Battery Saver/OEM restrictions và user force-stop được thử trên thiết bị thật.
- [ ] POST_NOTIFICATIONS display permission không bị nhầm với quyền backend fetch.
- [ ] Token rotation/onNewToken được gắn đúng owner và không log raw token.
- [ ] Khi không có FCM callback, foreground refresh vẫn fetch server version.

### 26.3. Backend, dữ liệu, privacy

- [ ] Domain commit + server event/outbox có transaction/recovery độc lập push.
- [ ] APNs/FCM credentials ở backend; không nhúng secret vào app/payload.
- [ ] Provider accepted, client callback, API fetch, local DB commit, user read có metric riêng.
- [ ] Mọi event có stable ID và server revision/cursor; message loss/duplicate/out-of-order an toàn.
- [ ] Collapsing/TTL phù hợp dữ liệu; không xóa domain events quan trọng vì collapse.
- [ ] API delta/snapshot có auth, tenant scope, paging và cursor expiry recovery.
- [ ] Data + checkpoint atomic commit; crash không tạo cursor vượt dữ liệu.
- [ ] Local edits/outbox chưa ACK không bị xóa khi server projection refresh.
- [ ] Client không ghi response R21 sau khi đã commit R22.
- [ ] A logout/B login có fencing ở callback, network request và DB transaction.
- [ ] Device tokens được bảo vệ, rotate/rebind/invalidate đúng quyền và installation.
- [ ] Payload/log/diagnostics không có PII, note contents, access token, signed URL.
- [ ] Foreground reconciliation + stale/offline UI hoạt động khi không có push.
- [ ] Không spam silent push hoặc dùng ưu tiên sai để lách giới hạn pin.
- [ ] Device evidence tách khỏi simulator/mock handler; blocked cases có lý do.
- [ ] 80 ca `SNP-01..SNP-80` có PASS/FAIL/BLOCKED/N/A dựa bằng chứng đúng tầng.

### 26.4. Kiểm tra lại giao diện người dùng

- [ ] App hiển thị **lần đồng bộ thành công** từ DB/server receipt, không phải giờ provider accepted.
- [ ] Không hiện banner vì một silent hint trừ khi sản phẩm có alert policy rõ.
- [ ] Data stale/offline được ghi rõ, không ẩn bản nháp hoặc chặn Save.
- [ ] User có action Refresh khi foreground và mạng hợp lệ.
- [ ] UI không bật spinner mãi chỉ vì OS chưa cấp lượt.
- [ ] TalkBack/VoiceOver đọc được trạng thái và lỗi làm mới.
- [ ] Không tăng badge/unread theo số FCM/APNs callbacks.
- [ ] Không hiển thị dữ liệu A trong phiên B, kể cả sau callbacks đến muộn.

## 27. Câu hỏi tự kiểm tra

1. Silent push khác visible push và local notification ở nguồn kích hoạt và mục đích nào?
2. Vì sao Android FCM data message và iOS APNs `content-available` không phải cron?
3. Những mốc nào nằm giữa backend commit và local DB commit, và vì sao không được gộp?
4. APNs trả accepted có chứng minh iOS đã gọi `didReceiveRemoteNotification` không?
5. Các header quan trọng của APNs background push mẫu là gì, và vì sao priority phải phù hợp loại?
6. `apns-expiration=0` có hàm ý gì nếu thiết bị đang offline?
7. Vì sao không nên đặt `aps.alert` vào một background-only payload rồi gọi đó là silent thuần?
8. Background Modes remote notifications trên iOS có tự bảo đảm app chạy đúng phút không?
9. Background App Refresh off hoặc Low Power Mode có thể ảnh hưởng xử lý nền thế nào?
10. User force-quit trên iOS có đồng nghĩa OS terminate process do thiếu RAM không?
11. Vai trò của `fetchCompletionHandler` là gì và vì sao cần gọi đúng một lần?
12. BGAppRefreshTask khác silent push ở nguồn trigger như thế nào?
13. `earliestBeginDate` khác deadline nghiệp vụ và actual OS start ra sao?
14. Background URLSession phù hợp với loại tác vụ nào mà silent callback không nên làm?
15. FCM data-only NORMAL khác high priority ở ý nghĩa gì và giới hạn nào còn tồn tại?
16. Vì sao FCM high priority có thể bị deprioritized/giới hạn quota khi lạm dụng?
17. Android `POST_NOTIFICATIONS` điều tiết phần nào và vì sao không phải CPU wake-up permission?
18. Vì sao `FirebaseMessagingService.onMessageReceived` không nên dùng để upload video dài?
19. Android WorkManager xử lý network constraints có hứa chạy ngay sau khi mạng trở lại không?
20. `ExistingWorkPolicy.KEEP` có race nào khi hint mới đến lúc worker sắp finish?
21. Nếu R21 push không đến mà user mở app lúc 09:00, app cần làm gì để biết dữ liệu mới?
22. Vì sao không nên lưu state mới từ push payload mà phải fetch authenticated API?
23. Điều gì xảy ra nếu data R21 được fetch nhưng checkpoint R21 ghi trước khi commit data?
24. Khi R22 đã commit local và R21 response đến muộn, repository cần kiểm gì?
25. Nếu backend dùng opaque cursor, tại sao không so chuỗi hoặc cộng +1?
26. Một full snapshot recovery cần xử lý local pending outbox edits thế nào?
27. Khi A logout/B login, vì sao device token không tự chứng minh quyền tài khoản?
28. Silent push không hiện banner thì có những rủi ro riêng tư nào?
29. Khi provider accepted nhưng client callback `NOT_OBSERVED`, nên báo lỗi gì và không được suy gì?
30. Với 08:00:04 accepted và 08:42 callback, độ trễ giả định là bao nhiêu?
31. Với 08:35 mạng trở lại, 08:42 callback, 7 phút có là SLA của iOS/Android không?
32. Trong nhánh B không có callback, tại sao không được điền giả callbackAt=08:42?
33. Vì sao không thể quy toàn bộ 41 phút 56 giây cho FCM/APNs khi thiết bị offline 35 phút?
34. Nếu callback bị ngắt giữa HTTP và DB, điều gì chứng minh local đã cập nhật?
35. Cần test nào để chứng minh backend vẫn giữ R21 khi mọi silent push bị drop?
36. Vì sao không tăng badge/unread theo số callbacks/data messages?
37. Khi nào nên dùng visible push thay silent push?
38. Khi sản phẩm có deadline cứng, nên đưa công việc nào sang backend/foreground?
39. Unit fake handler có thể chứng minh gì và không chứng minh gì về OS production?
40. Một báo cáo kiểm thử Android/iOS phải phân biệt `PASS`, `FAIL`, `BLOCKED`, `N/A` như thế nào?

**Kết luận:** silent push giúp ứng dụng **có cơ hội biết dữ liệu trên server đã thay đổi**, nhưng FCM/APNs accepted không đồng nghĩa thiết bị nhận, OS gọi callback, app được cấp CPU, fetch thành công hoặc dữ liệu đã được commit vào local database. iOS APNs background notification, Android FCM data message, BGTaskScheduler, WorkManager và background URLSession có những hợp đồng khác nhau, đều chịu chính sách hệ điều hành. Với `CV-081`, hãy giữ **server event và cursor bền vững**, xem silent push như hint, xử lý ngắn, bảo vệ đúng account, commit data+checkpoint atomically, và **luôn có foreground reconciliation khi message không đến**. Tính đúng của ứng dụng phải tồn tại kể cả khi hệ điều hành không cấp một lượt cập nhật nền nào.










