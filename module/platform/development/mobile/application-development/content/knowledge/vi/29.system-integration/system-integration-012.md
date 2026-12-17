# Cập nhật tiến độ giao hàng bằng Live Activities trên iOS và thông báo tiến trình trên Android

> **Chương:** Tích hợp hệ điều hành  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc khi nào giải pháp đa nền tảng phù hợp.  
> **Phạm vi:** Ứng dụng giao hàng hiện trạng thái một đơn đã được xác nhận từ backend trên màn hình khóa, trong ứng dụng và các bề mặt OS được hỗ trợ. Các ID, thời gian, tỷ lệ, payload và ca kiểm thử trong bài là dữ liệu giả định phục vụ học tập, không phải số liệu sản phẩm thật.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xây dựng **máy trạng thái giao hàng** chung có version, timestamp và terminal states, tách khỏi cơ chế render trên iOS/Android.
2. Phân biệt **tiến độ nghiệp vụ theo chặng**, **% công việc đo thực**, **ETA dự báo**, **vị trí tài xế** và **xác nhận đã giao**; không biến chặng thứ ba trong bốn chặng thành tuyên bố “đã hoàn thành 75% thời gian”.
3. Tạo một Live Activity bằng `ActivityKit`/`ActivityAttributes`, hiển thị bằng `ActivityConfiguration` của `WidgetKit`, xử lý **Lock Screen**, **Dynamic Island** (thiết bị hỗ trợ), `staleDate`, cập nhật và kết thúc đúng lúc.
4. Phân biệt cập nhật Live Activity **tại chỗ từ ứng dụng** và cập nhật **remote qua APNs**, quản lý push token thay đổi, headers, JSON `content-state`, phiên bản và tần suất.
5. Trên Android, xây dựng notification tiến trình có **channel**, `POST_NOTIFICATIONS`, `NotificationCompat.Builder.setProgress`, `setOnlyAlertOnce` và update cùng notification ID.
6. Biết khi nào nên dùng **Android 16 / API 36 `Notification.ProgressStyle`**, segments/points và **Live Updates promotion**; áp điều kiện `POST_PROMOTED_NOTIFICATIONS`, quyền của người dùng và các ràng buộc hệ thống mà không ép bề mặt nổi bật.
7. Tổ chức đường đồng bộ khi app **foreground/background/process-dead/offline**, phân biệt remote provider accepted với nội dung OS đã thực sự cập nhật.
8. Xử lý sự kiện **trùng**, **đến sai thứ tự**, **hủy đơn**, **giao thất bại**, **đổi địa chỉ**, **ETA thay đổi**, **đăng xuất/đổi tài khoản**, **stale UI** và **thu hồi quyền xem**.
9. Thiết kế UI ngắn gọn, đa ngôn ngữ, khả năng tiếp cận và quyền riêng tư trên lockscreen; bảo vệ Deep Link khỏi mở đơn của người khác.
10. Lập kế hoạch kiểm thử thiết bị, ma trận hành vi Android/iOS và bài thực hành có lời giải, xác định đúng loại bằng chứng cần ghi nhận cho từng bước.

## 1. Tình huống: đơn GH-204 đang được giao

Người mua có đơn **GH-204**; ứng dụng nhận bản cập nhật từ backend:

~~~text
08:00  CONFIRMED       Đơn đã xác nhận
08:05  PREPARING       Đang chuẩn bị
08:25  PICKED_UP       Đã giao cho đối tác vận chuyển
08:35  OUT_FOR_DELIVERY Đang trên đường giao
08:50  DELIVERED       Đã giao thành công
~~~

Người dùng muốn thấy trạng thái mà không cần mở app liên tục:

- **iOS:** Live Activity trên Lock Screen; Dynamic Island chỉ trên phần cứng hỗ trợ. Nếu người dùng tắt Live Activities, app vẫn có màn hình chi tiết đơn.
- **Android:** thông báo tiến trình đang hoạt động với nút **Xem đơn**; trên Android 16+ có thể xét `Notification.ProgressStyle`/Live Updates khi thực sự phù hợp.
- **Backend:** trạng thái và revision của đơn là nguồn sự thật. Hai bề mặt OS chỉ là **bản tóm tắt có thể cập nhật chậm**.

Không thể nói “đã giao” chỉ vì thời gian ETA trôi hết hoặc một progress bar đạt 100% theo animation.

## 2. Kiến trúc end-to-end

~~~mermaid
flowchart LR
  B["Backend: order GH-204, revision"] --> E["Order event/outbox"]
  E --> R["Delivery tracking API + stream"]
  E --> P["APNs Live Activity push / FCM update"]
  R --> DB["Ứng dụng: local order snapshot"]
  P --> I["iOS ActivityKit"]
  P --> A["Android receiver / app workflow"]
  DB --> I
  DB --> A
  I --> W["Lock Screen / Dynamic Island"]
  A --> N["NotificationManager / ProgressStyle"]
  DB --> V["Màn hình đơn: revalidate"]
  N --> V
  W --> V
~~~

**Phân định trách nhiệm:**

- Backend lưu thứ tự sự kiện, trạng thái nghiệp vụ, quyền xem, ETA/timestamp và server receipt.
- API có thể cung cấp **snapshot đầy đủ** khi app mở lại. Push có thể chỉ truyền state đã tối giản hoặc tín hiệu buộc client refresh.
- iOS Live Activity có thể được OS cập nhật trực tiếp từ **APNs ActivityKit push** ngay cả khi app không chạy, khi token/capability hợp lệ.
- Android notification bình thường thường do **app** tạo/cập nhật qua `NotificationManager`; FCM được giao tới thiết bị không đồng nghĩa mã app chắc được gọi hoặc notification đã hiển thị.
- Một thông báo “đã gửi tới APNs/FCM” chưa chứng minh người dùng nhìn thấy trạng thái mới.

**Không gộp cơ chế giao vận với nghiệp vụ:** app local đã nhận `DELIVERED`, provider chấp nhận push và người dùng nhìn thấy giao diện mới là ba sự kiện riêng.

## 3. Chọn cơ chế theo mục đích

| Nhu cầu | iOS | Android |
|---|---|---|
| Một hành trình giao hàng đang diễn ra, cần nhìn thoáng | Live Activity + Lock Screen; Dynamic Island khi hỗ trợ | Ongoing progress notification; Android 16+ ProgressStyle |
| Đơn đã đặt nhưng chưa bắt đầu xử lý trong nhiều ngày | Màn hình đơn, tùy chọn notification khi có mốc đáng kể | Notification thông thường khi có mốc, không ghim Live Update từ nhiều ngày trước |
| Giao hàng có đổi trạng thái khi app background | ActivityKit remote push (APNs) theo token | FCM đến app/OS và đường cập nhật notification phù hợp |
| App đang mở, vừa nhận snapshot mới | `activity.update(...)` + UI app | `notify(id, updatedNotification)` + UI app |
| Cần xác nhận đã nhận hàng hoặc phê duyệt | Backend business action có authorization | Backend business action có authorization |
| Người dùng không cho thông báo/Live Activity | In-app order detail/inbox | In-app order detail/inbox |
| Cần theo dõi tài xế từng giây | Không dùng Live Activity như một map engine chạy ngầm | Không dùng notification như location tracker; có chính sách vị trí riêng |

**Android 16 Live Updates có điều kiện:** tài liệu Android phân biệt **giao đồ ăn hoặc xe đang đến** với **theo dõi kiện hàng nhiều ngày**, loại sau thường không cần một bề mặt live liên tục. Không ghim notification cho một đơn chỉ vừa tạo và có thể chưa hoạt động đến nhiều ngày nữa.

## 4. Máy trạng thái giao hàng chuẩn

~~~mermaid
stateDiagram-v2
    [*] --> CONFIRMED
    CONFIRMED --> PREPARING
    PREPARING --> PICKED_UP
    PICKED_UP --> OUT_FOR_DELIVERY
    OUT_FOR_DELIVERY --> DELIVERED
    CONFIRMED --> CANCELLED
    PREPARING --> CANCELLED
    PICKED_UP --> RETURNING
    OUT_FOR_DELIVERY --> DELIVERY_FAILED
    DELIVERY_FAILED --> RESCHEDULED
    RESCHEDULED --> OUT_FOR_DELIVERY
    RETURNING --> RETURNED
    DELIVERED --> [*]
    CANCELLED --> [*]
    RETURNED --> [*]
~~~

Đây là **domain state machine giả định của bài**, không phải enum do iOS/Android cung cấp. Một sản phẩm thật có thể có các nhánh yêu cầu xác minh, trả một phần, giao nhiều kiện, giao thất bại nhiều lần, thu hồi và khiếu nại.

### Bản cập nhật nào là terminal?

- `DELIVERED`: có backend confirmation hợp lệ, kết thúc theo dõi hành trình này.
- `CANCELLED`: đã hủy theo backend, không tiếp tục báo “đang giao”.
- `RETURNED`: đã trả hàng; kết thúc hành trình giao đến người mua.
- `DELIVERY_FAILED`: **có thể chưa terminal** nếu sản phẩm có lịch giao lại. Cần trạng thái `RESCHEDULED`/chờ liên hệ thay vì tự xóa ngay.

**Không suy `OUT_FOR_DELIVERY` → `DELIVERED` khi progress đạt 100%.** User phải được đọc đúng event từ backend.

## 5. Snapshot dữ liệu chung, có revision để chống cập nhật cũ

~~~json
{
  "deliveryId": "GH-204",
  "accountScope": "buyer-pseudo-A",
  "revision": 17,
  "status": "OUT_FOR_DELIVERY",
  "publicReference": "Đơn GH-204",
  "stageIndex": 3,
  "stageCount": 4,
  "etaWindowStart": "2026-12-15T01:40:00Z",
  "etaWindowEnd": "2026-12-15T02:00:00Z",
  "estimatedAt": "2026-12-15T01:35:00Z",
  "updatedAt": "2026-12-15T01:35:00Z",
  "staleAfter": "2026-12-15T01:45:00Z",
  "isTerminal": false
}
~~~

Đây là **schema minh họa**; `stageIndex` mô tả thứ tự chặng, `stageCount=4` không phải thời lượng/khối lượng công việc còn lại. `etaWindow` do backend đưa ra trong ví dụ, không là cam kết thời gian đến. Timestamps UTC, hiển thị theo locale/time zone người dùng.

### Quy tắc cập nhật

~~~text
if incoming.deliveryId != current.deliveryId:
    route tới session/record khác
else if incoming.accountScope != signedInAccountScope:
    không trình bày dữ liệu private
else if incoming.revision <= current.revision:
    loại duplicate/out-of-order trong domain reducer
else:
    validate allowed transition + timestamp/ETA
    persist snapshot
    update corresponding OS surface if allowed
~~~

**Ngoại lệ:** khi backend cần sửa lỗi/reconciliation, nó phải phát hành một **revision mới** và trạng thái đúng, không khiến client tự “lùi” chỉ vì nhận event cũ. `revision` là số phiên bản backend, không so với APNs `timestamp` như thể cùng một metric.

## 6. Tiến độ theo chặng khác phần trăm đã hoàn thành

Giả sử đơn có bốn chặng:

| Chặng | `stageIndex` | Văn bản | Có thể quy thành tỷ lệ thời gian? |
|---|---:|---|---|
| Xác nhận | 1/4 | Đã xác nhận | Không |
| Chuẩn bị | 2/4 | Đang chuẩn bị | Không |
| Đang giao | 3/4 | Đang trên đường giao | Không |
| Hoàn tất | 4/4 | Đã giao | Chỉ terminal sau backend ack |

**“Bước 3 trên 4” không đồng nghĩa “75% quãng đường, ETA hay khả năng thành công”.** Giai đoạn cuối có thể dài hơn ba giai đoạn trước cộng lại; một tuyến đường có thể tắc, bị trả hàng hoặc đổi điểm giao.

- Nếu có **quãng đường đã đi thật và toàn tuyến ổn định**, có thể hiển thị tỷ lệ **quãng đường ước tính** với nguồn/dộ tin cậy và không gọi đó là % đơn hàng hoàn thành.
- Nếu có **kích thước tệp upload 80/100 MB**, `80%` là progress bytes đo được, không đại diện cho delivery order.
- Nếu chỉ có milestones, dùng **timeline/points/step labels** hoặc thanh stage mang tính minh họa, không ghi `%` kiểu chắc chắn.

## 7. ETA là dự báo, không phải lời hứa của hệ điều hành

ETA đến từ routing/dispatch/backend và có thể thay đổi; **iOS ActivityKit lẫn Android NotificationManager không tự đảm bảo đơn giao lúc đó**.

| Dữ kiện | Nên hiển thị | Không nên hiển thị |
|---|---|---|
| Backend có ETA 08:40–09:00, còn mới | “Dự kiến 08:40–09:00” | “Chắc chắn giao lúc 08:40” |
| ETA quá cũ, mất kết nối | “Chưa có cập nhật mới” | Countdown vẫn chạy như cam kết |
| Không có ETA | “Đang cập nhật thời gian dự kiến” | Giờ giả định do app tự tạo |
| Đơn bị hoãn | “Giao chậm hơn dự kiến” và mốc mới nếu có | Giữ countdown cũ |
| `DELIVERED` có server ack | “Đã giao” | Tiếp tục “Đang đến trong 5 phút” |

Nếu cần nhắc người dùng có mặt để nhận hàng, dùng thông điệp dự báo có nguồn, **không kết luận người dùng phải có mặt đúng mốc OS hiển thị**.

## 8. Giữ đồng nhất giữa màn hình đơn và bề mặt OS

Một ứng dụng nên dùng cùng **domain projection** làm nguồn render:

~~~text
OrderProjection:
  orderId
  ownerAccountKey
  serverRevision
  state
  shortTitle
  secondaryLabel
  etaWindow?
  updatedAt
  staleAfter?
  terminalOutcome?
  privacyClass
~~~

- **In-app screen** lấy toàn bộ dữ liệu, quyền hiện hành và các thao tác giao hàng.
- **iOS Live Activity state** chỉ chứa dữ liệu nhỏ, ổn định, cần nhìn lướt và đủ an toàn trên Lock Screen.
- **Android notification** tương tự, có stable notification ID/channel, không chứa dữ liệu nhạy cảm nếu user chưa unlock.
- **Push payload** có metadata/giai đoạn cần thiết, không gửi raw location/bearer tokens.

### Nguyên tắc “mất hiển thị nhưng không mất nghiệp vụ”

Người dùng có thể tắt Live Activities hoặc notification, hoặc OS không hiển thị bề mặt do giới hạn thiết bị. Điều đó **không hủy đơn hàng**; khi người dùng mở app, repository revalidate với backend và hiển thị revision mới nhất.

## 9. Độ mới của thông tin và trách nhiệm khi stale

Có ba thứ phải phân biệt:

1. **Backend snapshot freshness:** trạng thái đơn mới đến đâu, đo bằng `updatedAt`/revision.
2. **Transport freshness:** APNs/FCM hoặc client local có nhận đúng update mới không.
3. **Presentation freshness:** Live Activity/notification đã được cập nhật theo snapshot mới nhất chưa.

UI có thể hiện `revision 17` trong lúc backend đã ở 18 vì điện thoại offline. Nếu có deadline stale, **đừng để bề mặt tiếp tục gọi “đang đến ngay” khi dữ liệu có thể đã cũ**.

`staleDate` của ActivityKit đưa nội dung vào trạng thái stale để widget hiển thị cảnh báo; nó **không tự fetch server**. Android không có trường chung tương đương để tự chuyển mọi notification sang “stale” theo cùng semantics; app phải xây timer/OS update cơ hội và copy chứa `lastUpdatedAt` hợp lệ.

## 10. Kế hoạch hành vi khi kết nối và process gián đoạn

| Sự kiện | iOS | Android | Fallback |
|---|---|---|---|
| App foreground nhận update | `Activity.update` + in-app refresh | `notify(sameId,...)` + in-app refresh | Repo snapshot |
| App background, server có event | APNs ActivityKit push có thể cập nhật surface | FCM/đường app xử lý và notification update khi được OS cho phép | Khi app mở, fetch latest |
| App bị OS terminate | Remote ActivityKit updates có cơ chế riêng | Không hứa app code sống; FCM/OS pathway theo loại payload | Reconcile khi relaunch |
| User tắt permission/Live Activity | Không ép bật | Không vượt channel/POST_NOTIFICATIONS | Màn hình chi tiết đơn |
| User logout/đổi account | Ngừng/clear hoạt động account cũ theo policy | Cancel/redact notification cũ, gỡ target mapping | Backend authorization |
| Đơn đã delivered | End Activity với final state | Update terminal rồi cancel/auto-cancel theo policy | Lưu lịch sử đơn |

**Không giữ app chạy nền liên tục chỉ để vẽ lại một dòng tiến độ.** Dựa vào remote push, cập nhật có cơ hội, thời gian tự hiển thị của OS và fetch khi user mở ứng dụng.

## 11. iOS Live Activities gồm những thành phần nào?

**Live Activity** dùng:

- **ActivityKit** ở app để request, cập nhật, quản lý active activities, nhận token và kết thúc.
- **`ActivityAttributes`** mô tả dữ liệu tương đối tĩnh (ví dụ delivery/session ID) cùng nested `ContentState` `Codable & Hashable` mô tả trạng thái thay đổi.
- **WidgetKit** và **`ActivityConfiguration`** trong widget extension vẽ Lock Screen và Dynamic Island, không phải một SwiftUI screen tùy ý có lifetime như app.
- **APNs ActivityKit push** để server cập nhật/kết thúc từ xa trong điều kiện phù hợp; dùng token riêng cho **mỗi Live Activity** thay vì nhầm với APNs device token notification thông thường.
- **`ActivityAuthorizationInfo`** để kiểm tra người dùng/OS có cho Live Activities hoạt động.
- **`staleDate`**, `ActivityState` và `context.isStale` để thể hiện dữ liệu cũ.

Live Activities được hệ thống giới hạn kích thước/lifetime và cách render; **không phải background service, không phải WebSocket luôn mở, không phải vùng vẽ bản đồ/tài xế từng frame**.

## 12. Availability và cấu hình Xcode

Với tính năng ActivityKit cơ bản, dự án cần:

1. Target iOS tương thích ActivityKit/Live Activities; ví dụ code `ActivityContent` dưới đây nhắm **iOS 16.2+**.
2. Thêm **Widget Extension** có Live Activity configuration.
3. Đặt **`NSSupportsLiveActivities` = YES** trong Info.plist/custom iOS target properties.
4. Nếu cập nhật từ backend qua push, bật **Push Notifications capability**, entitlement/topic/APNs authorization phù hợp; ActivityKit cung cấp token cập nhật riêng.
5. Dùng `ActivityAuthorizationInfo().areActivitiesEnabled` khi bắt đầu.
6. Xử lý lỗi vì người dùng tắt tính năng, thiết bị không hỗ trợ, số lượng activities tối đa hoặc content invalid.

~~~xml
<key>NSSupportsLiveActivities</key>
<true/>
~~~

**Không giả mọi iPhone có Dynamic Island.** Lock Screen view vẫn phải dùng được trên thiết bị không có Dynamic Island. Dùng API availability và testing theo deployment target; tính năng mới hơn như push-to-start, channel broadcasts, controls và các biến thể layout có OS requirements riêng.

## 13. Swift: Attributes và ContentState chung với backend

Đặt model này trong **module/source shared cho app target và Widget Extension target**:

~~~swift
import ActivityKit
import Foundation

struct DeliveryAttributes: ActivityAttributes {
    struct ContentState: Codable, Hashable {
        var phase: String
        var stageIndex: Int
        var revision: Int
        var shortStatus: String
        var etaLabel: String?
    }

    let deliveryId: String
    let publicReference: String
}
~~~

**Phân tách static/dynamic:**

- `deliveryId`, `publicReference` không đổi trong lifetime của một Live Activity.
- `phase`, `stageIndex`, `revision`, `shortStatus`, `etaLabel` đổi theo backend.
- Nếu có địa chỉ/tên người nhận nhạy cảm, không nhét vào attributes vì xuất hiện ở các bề mặt có thể xem khi khóa máy.
- State APNs phải dùng **đúng tên trường, kiểu JSON và default Codable encoding** mà ActivityKit chấp nhận.
- Không truyền toàn bộ lịch sử, danh sách ảnh hoặc token vào state. Apple giới hạn **nội dung update mã hóa khoảng 4 KB** theo API.

### Ví dụ state cho revision 17

~~~json
{
  "phase": "OUT_FOR_DELIVERY",
  "stageIndex": 3,
  "revision": 17,
  "shortStatus": "Đang trên đường giao",
  "etaLabel": "Dự kiến 08:40–09:00"
}
~~~

`etaLabel` là chuỗi đã được render từ logic backend/localization của ví dụ; một sản phẩm đa ngôn ngữ nên cân nhắc **structured ETA** và localize trong Widget. Trong payload production, đừng nhét URL có token hoặc dữ liệu khách hàng vào trường này.

## 14. SwiftUI WidgetKit: Lock Screen và Dynamic Island

Một Live Activity widget có thể được biểu diễn như sau:

~~~swift
import ActivityKit
import SwiftUI
import WidgetKit

struct DeliveryLiveWidget: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(
            for: DeliveryAttributes.self
        ) { context in
            VStack(alignment: .leading, spacing: 6) {
                Text(context.attributes.publicReference)
                    .font(.headline)

                Text(
                    context.isStale
                        ? "Thông tin giao hàng có thể đã cũ"
                        : context.state.shortStatus
                )

                Text(
                    "Chặng \(context.state.stageIndex) / 4"
                )
                .font(.caption)

                if let eta = context.state.etaLabel,
                   !context.isStale {
                    Text(eta)
                        .font(.caption)
                }
            }
            .padding()
            .activityBackgroundTint(
                Color.blue.opacity(0.12)
            )
            .accessibilityElement(children: .combine)

        } dynamicIsland: { context in
            DynamicIsland {
                DynamicIslandExpandedRegion(.leading) {
                    Text("Giao hàng")
                }

                DynamicIslandExpandedRegion(.trailing) {
                    Text(
                        "\(context.state.stageIndex)/4"
                    )
                }

                DynamicIslandExpandedRegion(.bottom) {
                    Text(
                        context.isStale
                            ? "Cần cập nhật lại trạng thái"
                            : context.state.shortStatus
                    )
                    .lineLimit(2)
                }
            } compactLeading: {
                Image(systemName: "shippingbox")
                    .accessibilityLabel("Giao hàng")
            } compactTrailing: {
                Text("\(context.state.stageIndex)/4")
                    .accessibilityLabel(
                        "Chặng \(context.state.stageIndex) trên 4"
                    )
            } minimal: {
                Image(systemName: "shippingbox")
                    .accessibilityLabel("Đơn đang giao")
            }
        }
    }
}
~~~

**Ý nghĩa:** `context.state` đọc ContentState hiện tại; `context.isStale` giúp đổi văn bản khi quá thời gian cho phép. Một app thực phải bổ sung widget bundle/preview/branding, dynamic type, localized strings, layout cho vùng nhỏ, iPad/StandBy theo OS hỗ trợ và các cảnh báo riêng tư trên màn hình khóa.

Không cập nhật widget bằng `Timer` chạy trong extension mỗi giây. Những giá trị thay đổi theo thời gian có thể dùng các SwiftUI date/timer styles được hệ thống hỗ trợ, nhưng không được tạo countdown ETA như một lời hứa chắc chắn giao đúng giờ.

### Tương tác

Người dùng có thể mở ứng dụng/điểm đến liên quan qua deep link/widget URL hoặc `Link` theo khả năng nền tảng. **Widget không tự sở hữu phiên xác thực của app**; khi mở chi tiết GH-204, app revalidate account và quyền backend. Đừng đưa bearer token vào URL.

## 15. iOS: bắt đầu Live Activity trong ứng dụng

~~~swift
import ActivityKit
import Foundation

@available(iOS 16.2, *)
func startDeliveryLiveActivity(
    deliveryId: String,
    reference: String,
    snapshotRevision: Int
) throws -> Activity<DeliveryAttributes>? {

    guard ActivityAuthorizationInfo().areActivitiesEnabled
    else { return nil }

    let attributes = DeliveryAttributes(
        deliveryId: deliveryId,
        publicReference: reference
    )

    let state = DeliveryAttributes.ContentState(
        phase: "PREPARING",
        stageIndex: 2,
        revision: snapshotRevision,
        shortStatus: "Đang chuẩn bị",
        etaLabel: nil
    )

    let content = ActivityContent(
        state: state,
        staleDate: Date().addingTimeInterval(10 * 60)
    )

    return try Activity.request(
        attributes: attributes,
        content: content,
        pushType: .token
    )
}
~~~

**Caveats:**

- Đây là ví dụ **khi người dùng đang theo dõi một đơn thực sự hợp lệ**, không tự start cho mọi đơn/người dùng.
- `pushType: .token` yêu cầu token push update riêng cho Live Activity; nếu chỉ update local, có thể chọn `pushType: nil`.
- Snapshot có `phase=PREPARING` phải đến từ domain repository, không gán cố định như snippet demo.
- `staleDate` 10 phút là chính sách giả định trong bài, **không phải timeout mặc định của ActivityKit**.
- Sau `Activity.request`, không chắc đã có push token. Cần lắng nghe asynchronous updates.
- Trước start, tìm active activity cùng delivery ID để tránh duplicates, và kiểm tra app account/session generation.

## 16. iOS: cập nhật tại chỗ và đóng phiên

~~~swift
import ActivityKit
import Foundation

@available(iOS 16.2, *)
func updateDeliveryActivityLocally(
    activity: Activity<DeliveryAttributes>,
    state: DeliveryAttributes.ContentState
) async {
    await activity.update(
        ActivityContent(
            state: state,
            staleDate: Date().addingTimeInterval(10 * 60)
        )
    )
}

@available(iOS 16.2, *)
func finishDeliveryActivity(
    activity: Activity<DeliveryAttributes>,
    state: DeliveryAttributes.ContentState
) async {
    // state phải phản ánh terminal ack backend.
    await activity.end(
        ActivityContent(
            state: state,
            staleDate: nil
        ),
        dismissalPolicy: .default
    )
}
~~~

**`Activity.update` không tự mang nội dung đi từ backend tới app.** Mã này chỉ hoạt động khi app đang có thời gian chạy và được gọi với snapshot hợp lệ. Với app suspended/không chạy, thiết kế remote ActivityKit push hoặc đợi foreground revalidation.

### Vì sao end phải kèm final ContentState?

Sau khi kết thúc, Live Activity có thể **còn trên Lock Screen một khoảng theo dismissal policy**, nên nội dung cuối phải là “Đã giao” hoặc “Đã hủy”, không giữ “Đang đến”. `.immediate` ẩn sớm, `.default` cho xem tóm tắt một thời gian theo hệ thống. Người dùng vẫn có thể tự loại activity khỏi bề mặt.

**Không coi `end()` đã được gọi là xác nhận giao hàng.** Chỉ gọi sau khi backend phát hành trạng thái terminal hợp lệ hoặc người dùng chủ động dừng theo dõi (trường hợp đó không thay đổi trạng thái đơn).

## 17. iOS: `staleDate`, `ActivityState` và trạng thái không còn cập nhật

Ví dụ:

~~~text
09:00: Activity hiển thị "Đang đến" từ revision 17.
09:00: App/server cấu hình staleDate = 09:10.
09:10: Không có update mới vì mạng tạm mất.
09:10+: Hệ thống có thể đánh dấu Activity stale;
        Widget dựa context.isStale để hiện
        "Thông tin có thể đã cũ".
09:15: Nếu nhận revision 18, content và staleDate
        mới có thể được cập nhật lại.
~~~

`staleDate` cho phép **đổi presentation khi thông tin đã quá cũ**; nó **không** gọi API, không bảo đảm server hay app được đánh thức và không tự kết thúc đơn. Khi app mở, repo cần fetch snapshot và có thể update/resume/end.

### Các trạng thái OS và ý nghĩa

| Activity state | Ý nghĩa | Không được suy |
|---|---|---|
| `.active` | Activity đang hoạt động và có thể nhận updates | Nội dung đang là backend latest |
| `.stale` | Stale date đã tới, nội dung có thể cũ | Đơn hàng bị thất bại |
| `.ended` | Activity đã được kết thúc | User đã nhấn xác nhận nhận hàng |
| `.dismissed` | OS/user đã loại khỏi bề mặt | Đơn đã hủy |
| Các state mới trên OS sau này | Theo API/deployment target | Không tự áp semantics không được kiểm chứng |

App nên monitor `Activity.activityUpdates` / activity state updates theo SDK phù hợp và re-check active sessions khi start lại, không dựa vào singleton trong memory.

## 18. iOS: nhận push token update cho mỗi Activity

`Activity.pushTokenUpdates` là một asynchronous sequence; token có thể được cấp muộn và **thay đổi trong lifetime**. Bên dưới là skeleton có dependency gửi token do app inject:

~~~swift
import ActivityKit
import Foundation

@available(iOS 16.2, *)
func observeDeliveryPushTokens(
    activity: Activity<DeliveryAttributes>,
    uploadToken: @escaping (
        _ deliveryId: String,
        _ token: Data
    ) async throws -> Void
) async {
    for await token in activity.pushTokenUpdates {
        if Task.isCancelled { return }

        do {
            try await uploadToken(
                activity.attributes.deliveryId,
                token
            )
        } catch {
            // Ghi trạng thái pending registration, thử lại
            // theo policy. Không log raw push token.
        }
    }
}
~~~

### Vận hành token

- Map server: **`deliveryId + activityId + account/installation → token hiện hành`**.
- App cần xác thực khi đăng ký token; backend kiểm tra ownership.
- Khi token thay đổi, thay thế token cũ và xử lý retry/hủy subscription.
- Không gửi token của đơn A khi user B đăng nhập trên cùng thiết bị.
- Không log raw token/đính kèm token vào analytics hoặc deep link.
- Push token của ActivityKit **khác** APNs device token cho notification thông thường và khác FCM registration token.

**Chỉ lắng nghe token trong một Task có owner/lifecycle hợp lý**, đồng thời bảo đảm registration được khôi phục khi app có cơ hội; không giữ một network loop luôn chạy trong Widget extension.

## 19. iOS: gửi cập nhật ActivityKit từ backend qua APNs

Backend cần:

- Push Notifications capability/APNs credentials, đúng môi trường và **Live Activity token**.
- HTTP/2 request với `apns-push-type: liveactivity`.
- `apns-topic: <bundleID>.push-type.liveactivity` cho **device-token route**.
- `apns-priority: 5` hoặc `10` theo mức độ quan trọng và budget.
- `aps.timestamp` là Unix seconds của event để hệ thống giúp chọn update mới nhất.
- `aps.event = update` hoặc `end`.
- `aps.content-state` có tên/key/giá trị tương ứng nested `ContentState`.
- Tùy chọn `stale-date`, `dismissal-date`/`alert` theo contract.

~~~http
POST /3/device/<live-activity-push-token>
apns-topic: com.example.delivery.push-type.liveactivity
apns-push-type: liveactivity
apns-priority: 5
authorization: bearer <redacted-provider-jwt>
content-type: application/json
~~~

~~~json
{
  "aps": {
    "timestamp": 1797298500,
    "event": "update",
    "content-state": {
      "phase": "OUT_FOR_DELIVERY",
      "stageIndex": 3,
      "revision": 17,
      "shortStatus": "Đang trên đường giao",
      "etaLabel": "Dự kiến 08:40–09:00"
    },
    "stale-date": 1797299100
  }
}
~~~

**Thời gian JSON là minh họa cú pháp Unix seconds, không khẳng định chúng khớp các mốc bài tập bên dưới.** Khi thực hiện thật, backend phải **tính timestamp/stale-date đúng UTC**, không copy các số ở đây vào hệ thống. `content-state` phải dùng **default JSON decoding** mà ActivityKit mong đợi; custom encoding strategies có thể khiến update thất bại.

### Điều cần phân biệt

APNs **HTTP 200 accepted** không chứng minh Live Activity đã vẽ update trên màn hình. Nếu có nhiều pushes, OS có thể delay/throttle/drop, budget có hạn và user có quyền tắt Live Activities. Cần revalidate khi app mở và instrument end-to-end theo khả năng đo thật.

## 20. iOS: `end` từ backend phải mang final state

Khi backend đã xác nhận giao thành công, push kết thúc:

~~~json
{
  "aps": {
    "timestamp": 1797299700,
    "event": "end",
    "content-state": {
      "phase": "DELIVERED",
      "stageIndex": 4,
      "revision": 18,
      "shortStatus": "Đã giao thành công",
      "etaLabel": null
    },
    "dismissal-date": 1797300300
  }
}
~~~

`dismissal-date` là **mốc Unix seconds backend lựa chọn** theo API, không phải thời gian giao hàng và không phải bảo đảm user sẽ nhìn thấy final state đủ lâu. Trong production, khi gửi state qua APNs, hãy cân nhắc **không dùng `null` nếu cấu trúc Codable/encoder của ứng dụng không xử lý đúng**; có thể bỏ key optional `etaLabel` tùy contract. Hãy giữ final state rõ ngay cả khi Live Activity còn xuất hiện một lúc sau khi kết thúc.

### Kết thúc do user không còn muốn theo dõi

Nếu user bấm **Dừng theo dõi trên màn hình khóa**, app có thể `end` Activity/stop push subscription. Điều này **không hủy đơn**. Cần một business API riêng nếu người dùng thực sự muốn hủy đơn và phải kiểm tra quyền/điều kiện hủy.

## 21. iOS phiên bản mới: push-to-start, channel broadcasts và transient

Không có một đường thực thi cho mọi OS:

| Tính năng | Cơ chế | Lưu ý |
|---|---|---|
| App chủ động start, remote updates | `Activity.request(... pushType: .token)` | Cần app có cơ hội chạy để start |
| Push-to-start | `Activity.pushToStartTokenUpdates` + APNs `start` | Khả dụng trên OS hỗ trợ (từ iOS 17.2); không áp với bản iOS cũ |
| Live Activity channel/broadcast updates | APNs channel + `PushType.channel` | Khả dụng từ iOS 18 trên các mục tiêu thích hợp; không phải giải pháp mặc định cho từng đơn riêng tư |
| Transient Live Activities | `ActivityStyle.transient` trên OS hỗ trợ | Kết thúc khi user rời app theo contract; không thích hợp thay phiên giao hàng dài |
| Cập nhật tần suất cao | Capability/key và permission frequent updates | Có ngân sách và user có thể tắt frequent |

**Broadcast không phải cách gửi trạng thái đơn hàng riêng tư:** channel phù hợp với nhiều người đăng ký cùng một sự kiện công khai, chẳng hạn cùng một trận đấu. Delivery GH-204 là per-user/per-order private data, thường dùng activity-specific push token và backend account isolation.

Tính năng mới thay đổi theo OS/SDK, vì vậy **check availability từng API tại build và runtime**; không copy đoạn code iOS mới vào deployment target cũ rồi khẳng định chạy được.

## 22. iOS: tần suất push, ngân sách và hiệu suất

Một đơn giao hàng có thể phát event nội bộ mỗi 2 giây nhưng không nên gửi push Live Activity mỗi 2 giây cho toàn bộ thời lượng:

1. Đẩy **milestone đổi trạng thái** (prepared/picked up/out for delivery/delivered).
2. Đẩy **ETA thay đổi đáng kể** khi độ tin cậy đủ và người dùng hưởng lợi.
3. Gộp các thay đổi nhỏ, đặt **debounce/coalesce** và cập nhật ít hơn khi đơn không còn gần người dùng.
4. Dùng priority theo mức quan trọng; `apns-priority: 10` không phải vé vượt hạn mức.
5. Tôn trọng `ActivityAuthorizationInfo().frequentPushesEnabled`, dùng frequent updates capability/key chỉ khi thật cần và OS hỗ trợ.
6. Không dùng APNs push như nguồn GPS live continuous theo frame, không hiển thị tọa độ chính xác trên Lock Screen.
7. Khi terminal, gửi **end** với final state và cleanup token, không tiếp tục update.

**Android và iOS có thể nhận cùng domain event nhưng áp cadence khác nhau**. Tần suất nhận được, OS rendering và mức pin không được giả định 1:1.

## 23. Android: ba lớp cơ chế không nên dùng thay nhau

Trên Android cần phân biệt:

1. **Thông báo tiến trình thông thường**: dùng `NotificationCompat.Builder.setProgress(max, progress, indeterminate)` và gọi lại `NotificationManagerCompat.notify` với **cùng ID**, hoạt động rộng trên nhiều API level.
2. **`Notification.ProgressStyle` (Android 16, API 36+)**: style chuyên hiển thị một hành trình với tracker, **segments** và **points**; thiết kế cho giao đồ ăn, chuyến xe, navigation.
3. **Android 16+ Live Updates**: một **cơ chế promoted presentation** của notification đủ điều kiện. `ProgressStyle` là một style được hỗ trợ, nhưng dùng style **không tự động bảo đảm promoted**. OS, người dùng, permission/cấu trúc và chính sách OEM quyết định.

| Ý nghĩa | Progress thường | ProgressStyle API36 | Promoted Live Update |
|---|---|---|---|
| Bề mặt | Notification drawer/Lock Screen theo OS | Thanh tiến độ tùy biến/mốc | Có thể nổi bật hơn, chip/status bar |
| API | AndroidX NotificationCompat | Framework `Notification.ProgressStyle` | Permission + request promotion + đủ tiêu chí |
| Segments/points | Không có structured API riêng | Có | Có thể dùng ProgressStyle |
| Tính bắt buộc | Không | Không | Không |
| Dữ liệu/nguồn | App update notification | App update notification | Vẫn là notification; không tự tạo backend stream |
| Khi user tắt | Fallback in-app | Fallback in-app/compat | Hạ thành standard notification hoặc in-app |

Một ứng dụng có thể dùng Compat trên Android 13–15 và ProgressStyle trên Android 16+ nếu thực sự thích hợp. **Không đòi Android 16 chỉ để hiển thị dòng “Đang giao”.**

## 24. Android: Manifest, permission và channel

Android 8+ yêu cầu một notification channel với ID ổn định; Android 13+ (API 33) yêu cầu `POST_NOTIFICATIONS` cho đa số thông báo thông thường.

~~~xml
<uses-permission
    android:name="android.permission.POST_NOTIFICATIONS" />

<!-- Chỉ khi sản phẩm thực sự đăng ký Live Updates
     promoted trên Android 16+ -->
<uses-permission
    android:name="android.permission.POST_PROMOTED_NOTIFICATIONS" />
~~~

**Lưu ý:** `POST_PROMOTED_NOTIFICATIONS` là **non-runtime permission** cho đường promoted Live Updates trên API hỗ trợ; không thay thế `POST_NOTIFICATIONS`, channel settings hay user promotion settings.

### Channel hợp lý

~~~kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

const val DELIVERY_CHANNEL_ID = "active_delivery"

fun createDeliveryChannel(context: Context) {
    if (Build.VERSION.SDK_INT < 26) return

    val manager = context.getSystemService(
        Context.NOTIFICATION_SERVICE
    ) as NotificationManager

    val channel = NotificationChannel(
        DELIVERY_CHANNEL_ID,
        "Theo dõi đơn đang giao",
        NotificationManager.IMPORTANCE_LOW
    ).apply {
        description = "Tiến độ giao hàng đang diễn ra"
    }

    manager.createNotificationChannel(channel)
}
~~~

- Chọn `IMPORTANCE_LOW` nếu chủ yếu hiển thị tiến độ không cần âm thanh lặp lại.
- Với cập nhật quan trọng “Đang đến”, cân nhắc notification alert riêng theo policy, không ép mọi progress update thành heads-up.
- Không đổi channel ID ngầm để vượt quyền người dùng đã tắt.
- Một channel đã được tạo không đồng nghĩa app có thể thay đổi importance do user đã đặt.

**Đối với Live Updates promotion:** channel không được là `IMPORTANCE_MIN`. Đây chỉ là **một** trong nhiều tiêu chí; dùng `IMPORTANCE_LOW` cũng không bảo đảm promoted.

## 25. Android: kiểm tra quyền trước khi đăng

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

fun canPostNormalDeliveryNotification(
    context: Context
): Boolean {
    val runtimeGranted =
        Build.VERSION.SDK_INT < 33 ||
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) == PackageManager.PERMISSION_GRANTED

    return runtimeGranted &&
        NotificationManagerCompat.from(context)
            .areNotificationsEnabled()
}
~~~

**Giới hạn:** chưa bao gồm channel block/group block, DND, lockscreen visibility, user promotional settings hoặc OEM restrictions. Đối với foreground service notifications có một số exception/requirements khác; không dùng exception đó để bỏ qua nhu cầu xin permission khi thiết kế normal delivery alert.

### UX khi permission bị từ chối

- Giữ trạng thái GH-204 trong app/inbox.
- Cho người dùng bật lại trong Settings nếu họ muốn.
- Không lặp request permission vô hạn.
- Không nói đơn không được giao chỉ vì thông báo không hiển thị.
- Không tự tạo overlay/toast liên tục để vượt user opt-out.

## 26. Kotlin: Domain projection cho Android notification

~~~kotlin
enum class DeliveryPhase {
    CONFIRMED, PREPARING, PICKED_UP,
    OUT_FOR_DELIVERY, DELIVERED,
    DELIVERY_FAILED, RESCHEDULED,
    CANCELLED, RETURNED
}

data class DeliveryPresentation(
    val deliveryId: String,
    val revision: Long,
    val phase: DeliveryPhase,
    val stageIndex: Int,
    val stageCount: Int,
    val shortStatus: String,
    val etaText: String?,
    val updatedAtMillis: Long,
    val staleAfterMillis: Long?,
    val belongsToCurrentAccount: Boolean
)

fun isTerminalDelivery(phase: DeliveryPhase): Boolean =
    phase == DeliveryPhase.DELIVERED ||
    phase == DeliveryPhase.CANCELLED ||
    phase == DeliveryPhase.RETURNED

fun displayStatus(
    delivery: DeliveryPresentation,
    nowMillis: Long
): String {
    val stale = delivery.staleAfterMillis
        ?.let { nowMillis >= it } ?: false

    return if (stale && !isTerminalDelivery(delivery.phase)) {
        "Thông tin giao hàng có thể đã cũ"
    } else {
        delivery.shortStatus
    }
}
~~~

**Nguồn dữ liệu:** `DeliveryPresentation` phải do repository giảm/sàng lọc từ backend event, không tự sinh trong notification receiver dựa theo `when` cộng thêm thời gian. `belongsToCurrentAccount` cần được kiểm tra từ auth/session scope, **không** lấy một field có thể bị client tùy ý sửa làm nguồn phân quyền duy nhất.

## 27. Android: notification tiến trình tương thích API cũ

Đoạn Kotlin minh họa có dùng `MainActivity` và icon resources của dự án giả định:

~~~kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat

fun postCompatDeliveryProgress(
    context: Context,
    notificationId: Int,
    delivery: DeliveryPresentation,
    nowMillis: Long
) {
    if (!canPostNormalDeliveryNotification(context)) {
        return
    }
    if (!delivery.belongsToCurrentAccount) return

    createDeliveryChannel(context)

    val tapIntent = Intent(
        context, MainActivity::class.java
    ).apply {
        action = "com.example.delivery.OPEN_DELIVERY"
        putExtra("delivery_id", delivery.deliveryId)
        flags = Intent.FLAG_ACTIVITY_CLEAR_TOP or
            Intent.FLAG_ACTIVITY_SINGLE_TOP
    }

    val pending = PendingIntent.getActivity(
        context,
        notificationId,
        tapIntent,
        PendingIntent.FLAG_IMMUTABLE or
            PendingIntent.FLAG_UPDATE_CURRENT
    )

    val builder = NotificationCompat.Builder(
        context, DELIVERY_CHANNEL_ID
    )
        .setSmallIcon(R.drawable.ic_delivery)
        .setContentTitle("Đơn đang giao")
        .setContentText(displayStatus(delivery, nowMillis))
        .setOnlyAlertOnce(true)
        .setContentIntent(pending)
        .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
        .setOngoing(!isTerminalDelivery(delivery.phase))
        .setAutoCancel(isTerminalDelivery(delivery.phase))

    if (!isTerminalDelivery(delivery.phase)) {
        // Stage count chỉ là số chặng, KHÔNG phải
        // phần trăm thời gian/khả năng giao thành công.
        builder.setProgress(
            delivery.stageCount,
            delivery.stageIndex.coerceIn(
                0, delivery.stageCount
            ),
            false
        )
    } else {
        builder.setProgress(0, 0, false)
    }

    NotificationManagerCompat.from(context)
        .notify(notificationId, builder.build())
}
~~~

**Cần tích hợp thực:** runtime permission flow, Manifest, MainActivity, `R.drawable.ic_delivery`, AndroidX Core, xử lý `SecurityException`, blocked channel và test PendingIntent IDs trên nhiều đơn. `setOngoing(true)` dành cho hành trình **đang thực sự hoạt động**, không cho đơn hàng đang nằm ở kho nhiều ngày.

### Vì sao dùng cùng `notificationId`?

~~~text
GH-204: system ID = 204
T1: notify(204, "Đang chuẩn bị")
T2: notify(204, "Đang vận chuyển")
T3: notify(204, "Đang giao")
T4: notify(204, "Đã giao")
~~~

Với cùng ID, Android update entry thay vì tạo bốn thông báo mới. Nếu user đã tự dismiss, lần `notify` sau có thể tạo entry mới; tránh tự động repost liên tục khi user đã chọn tắt theo dõi, đặc biệt với promoted Live Updates.

**Quan trọng:** không nên dùng `deliveryId.hashCode()` một cách mù quáng nếu collision có thể khiến đơn A cập nhật nhầm notification đơn B. Dùng mapping persisted `deliveryId → stable notificationIntId` và bảo đảm uniqueness.

## 28. Khi nào dùng determinate, indeterminate hoặc chỉ milestones?

| Dữ liệu thật | UI phù hợp | Tránh |
|---|---|---|
| File upload 42/100 MB | Determinate `setProgress(100,42,false)` | Gọi là 42% giao hàng |
| Đang kiểm tra/không biết tổng | Indeterminate `setProgress(0,0,true)` | Hiển thị 99% giả |
| Giao hàng có 4 chặng | Stage indicator/points | Hứa 75% thời gian vì chặng 3 |
| ETA dự báo có cửa sổ | Text “Dự kiến …” | Countdown được hiểu là cam kết |
| Đơn hoàn tất có server ack | Tắt progress, label terminal | Giữ notification ongoing vô hạn |
| Đơn không có cập nhật mới | Label stale/lastUpdated | Dựng progress tự chạy theo clock |

Dùng `setProgress(stageCount,stageIndex,false)` chỉ nếu UI được giải thích rõ là **bước N/M**; nếu người dùng dễ hiểu nhầm đây là % công việc, ưu tiên **text milestones** hoặc Android 16 ProgressStyle points.

## 29. Android 16: `Notification.ProgressStyle` (API 36+)

**Android 16 (API 36)** giới thiệu style trình bày hành trình với:

- `ProgressStyle.setProgress(...)` ở một vị trí trên tổng độ dài segments.
- `ProgressStyle.Segment(length)` biểu diễn quãng/giai đoạn của thanh theo đơn vị riêng của style.
- `ProgressStyle.Point(position)` biểu diễn milestone.
- `setProgressTrackerIcon(...)` tùy chọn icon di chuyển.
- `setProgressIndeterminate(true)` khi chưa xác định vị trí trong tiến trình.

**Khác với `Notification.Builder.setProgress(max,progress,...)`:** nếu dùng `ProgressStyle`, progress của builder có thể bị **override bởi style**. Đừng thiết lập cả hai rồi suy thanh sẽ luôn tuân builder.

### Ví dụ riêng cho API 36

~~~kotlin
import android.app.Notification
import android.content.Context
import android.os.Build
import androidx.annotation.RequiresApi

@RequiresApi(Build.VERSION_CODES.BAKLAVA)
fun createProgressStyleNotification(
    context: Context,
    delivery: DeliveryPresentation
): Notification {
    // Giả định channel đã được tạo, permission được cấp
    // và deep link contentIntent được tích hợp phía caller.

    val stage = delivery.stageIndex.coerceIn(0, 4)

    val style = Notification.ProgressStyle()
        .setStyledByProgress(true)
        .setProgressSegments(
            listOf(
                Notification.ProgressStyle.Segment(25),
                Notification.ProgressStyle.Segment(25),
                Notification.ProgressStyle.Segment(25),
                Notification.ProgressStyle.Segment(25)
            )
        )
        .setProgressPoints(
            listOf(
                Notification.ProgressStyle.Point(25),
                Notification.ProgressStyle.Point(50),
                Notification.ProgressStyle.Point(75)
            )
        )
        .setProgress(stage * 25)

    return Notification.Builder(
        context, DELIVERY_CHANNEL_ID
    )
        .setSmallIcon(R.drawable.ic_delivery)
        .setContentTitle("Đơn đang giao")
        .setContentText(delivery.shortStatus)
        .setStyle(style)
        .setOnlyAlertOnce(true)
        .setOngoing(!isTerminalDelivery(delivery.phase))
        .build()
}
~~~

**Ghi chú:** `BAKLAVA` là hằng API 36. Segments 4 × 25 chỉ mã hóa **4 vị trí chặng**, không chứng minh đoạn nào dài 25% thời gian giao hàng. Android framework API được dùng trực tiếp; `NotificationCompat` style cho API cũ là code khác.

### Phạm vi tương thích

- Kiểm tra **runtime `Build.VERSION.SDK_INT >= 36`** trước khi gọi.
- Dùng fallback `NotificationCompat.Builder.setProgress` hoặc status text trên thiết bị cũ.
- `Notification.ProgressStyle` không tự tạo network subscription hay backend state.
- Tự xác thực user/account trước khi quyết định render một đơn cụ thể.

## 30. Android 16: Promoted Live Updates là một yêu cầu riêng

Android Live Updates có thể hiển thị nổi bật trên notification shade, Lock Screen và **status-bar chip** khi đủ điều kiện. Theo Android Developers, các điều kiện quan trọng gồm:

1. Notification dùng style đủ điều kiện (Standard, BigText, Call, Progress, Metric theo API).
2. Khai báo `android.permission.POST_PROMOTED_NOTIFICATIONS` trong Manifest.
3. **Yêu cầu promotion** qua `NotificationCompat.Builder.setRequestPromotedOngoing(true)` của AndroidX Core hỗ trợ hoặc `EXTRA_REQUEST_PROMOTED_ONGOING`.
4. Notification phải là **ongoing** và có `contentTitle`.
5. **Không** dùng custom `RemoteViews` content; **không** là group summary.
6. **Không** `setColorized(true)`.
7. Channel **không** là `IMPORTANCE_MIN`.
8. Sử dụng cho hoạt động đang diễn ra, do người dùng khởi tạo/quan tâm, cần theo dõi sát thời gian thực — **không phải quảng cáo hoặc shortcut app**.
9. **OS và user vẫn quyết định** có promoted hay không; OEM có thể bổ sung điều kiện.

### Kiểm tra trạng thái promotion

Trên API36 có `NotificationManager.canPostPromotedNotifications()` để xem app có được phép promotion theo settings/permission không; một notification có thể đạt điều kiện cấu trúc nhưng user vẫn tắt Live Updates. `Notification.hasPromotableCharacteristics()` là kiểm tra về cấu trúc, **không** tự xác nhận user đã cho phép promotion.

**Nếu không được promotion:** UI phải **hạ về standard notification/in-app tracking**, không hứa status chip luôn hiển thị.

### Người dùng dismiss/demote

- Người dùng có thể điều chỉnh promotion, tạm dismiss/demote Live Update về notification thông thường.
- Không tự đăng lại Live Update liên tục sau khi người dùng đã dismiss.
- Có thể dùng `setDeleteIntent` để nhận tương tác dismiss theo điều kiện OS, nhưng **không suy rằng người dùng đã hủy đơn**.
- Duy trì màn hình đơn như nguồn truy cập chuẩn.

## 31. Android promoted notification: lựa chọn và tài nguyên

**Khi nên xin promotion:**

- Khách hàng **đang chờ tài xế giao đồ ăn** trong một khoảng ngắn.
- Chuyến xe/tài xế đang đến điểm đón do user chủ động đặt.
- Điều hướng hành trình đang chạy.
- Người dùng đã chọn bật theo dõi live một sự kiện thực sự time-sensitive.

**Khi không nên:**

- Trạng thái kiện hàng đã đóng gói nhưng dự kiến giao sau 3 ngày.
- Mọi cập nhật marketing “sắp có ưu đãi”.
- Mở nhanh app từ status bar khi không có quá trình đang diễn ra.
- Push thay đổi trạng thái thường không cần user theo dõi liên tục.

### Điều kiện promotion không thay thế quyền notifications

Android 13+ permission bị từ chối hoặc channel bị block vẫn là rào cản presentation. `POST_PROMOTED_NOTIFICATIONS` không phải giấy phép bypass `POST_NOTIFICATIONS`, DND hoặc opt-out.

### UI status chip

Android Live Updates hỗ trợ `setShortCriticalText` hoặc thời gian `setWhen` để biểu diễn trạng thái quan trọng trên chip. **Không hiển thị countdown ETA nếu backend không đưa ra dự báo có kiểm chứng**, và không dùng `when` như mốc “chắc chắn tài xế tới” do OS tự xác nhận.

## 32. FCM, app lifecycle và việc notification có được cập nhật không

Với Android:

- FCM `notification` payload khi app background có thể được hệ thống/SDK tự đưa vào tray, không bắt buộc gọi `FirebaseMessagingService.onMessageReceived` theo **legacy AndroidConfig path**.
- `data-only` thường cho app callback khi đủ điều kiện; có giới hạn background, Doze, priority và thời gian callback.
- Một số SDK có **AndroidConfigV2** với callback khác; phải đối chiếu phiên bản thực tế.
- `onMessageReceived` **không** là cơ chế giữ app sống và stream GPS/HTTP mãi.
- `NotificationManager.notify(id,...)` cần code app thật sự được thực thi; FCM provider accepted không có nghĩa bản cập nhật do app render đã xảy ra.
- Khi app foreground hoặc mở lại, fetch revision/latest snapshot và cập nhật notification một lần có kiểm soát.

**Thiết kế bền vững:** backend giữ trạng thái đơn; FCM gửi milestone hoặc gợi ý update; app repository kiểm revision, chỉ render khi có quyền/OS opportunity. Đơn đang hoạt động không có nghĩa WorkManager periodic sẽ chạy đúng mỗi phút.

## 33. Android: có cần Foreground Service cho notification tiến trình?

**Không bắt buộc.** Một ongoing notification chỉ là bề mặt hiển thị, không phải lý do hợp lệ để chạy một Foreground Service vô thời hạn.

- Nếu app đang thực thi **một công việc foreground hợp lệ** (ví dụ navigation do user khởi động, có permission/location service type và OS restrictions), có thể dùng FGS theo policy.
- Nếu app chỉ **nhận trạng thái đơn từ backend rồi cập nhật một dòng**, nên dùng FCM/notification cập nhật khi có cơ hội, không giữ service chạy suốt nhiều giờ.
- FGS Android 12+/14+/15+/16+ có restrictions, service types, permissions, notification và lifecycle riêng; phải đánh giá theo target SDK.
- WorkManager deferred work không bảo đảm cập nhật tiến độ đúng giây.
- Một app giao đồ ăn có backend real-time không được tuyên “Android luôn cập nhật liên tục dù bị force-stop/uninstall”.

### Một nhầm lẫn thường gặp

~~~text
setOngoing(true)                  ≠ chạy app mãi
setProgress(4, 3, false)           ≠ 75% thời gian
POST_PROMOTED_NOTIFICATIONS       ≠ permission foreground service
Notification.ProgressStyle        ≠ OS push subscription
FCM HTTP 200 accepted             ≠ user đã thấy progress
~~~

## 34. Giới hạn cập nhật và khả năng thay thế notification

Android documentation lưu ý **rate limiting** khi gọi `notify()` quá thường xuyên; nhiều updates trong chưa đến một giây có thể bị OS bỏ qua. Hơn nữa:

- Throttle UI progress updates thay vì cập nhật liên tục theo mọi tọa độ tài xế.
- `setOnlyAlertOnce(true)` tránh rung/âm thanh lại cho mỗi revision.
- Khi user dismissed, không repost loop tạo thêm disturbance.
- Dùng **stable ID**, cố định channel hợp lệ, quản lý nhiều đơn/song song.
- Khi terminal, xóa progress; hiển thị final text ngắn rồi cancel/auto-cancel theo policy.
- Không xóa notification của account A chỉ vì account B có cùng hash ID; mapping và account cleanup phải rõ.

Một ứng dụng tốt **cập nhật ít nhưng đúng** có giá trị hơn một spinner 60 fps trên Lock Screen.

## 35. Reducer chung: bảo vệ thứ tự revision và terminal state

Một đường cập nhật đúng phải xử lý:

- **Duplicate**: cùng `revision` được gửi bởi WebSocket và FCM.
- **Out of order**: r16 đến trước r15 vì network queue.
- **Unknown gap**: client đang r14 nhưng bất ngờ nhận r17.
- **Conflicting same revision**: hai payload r17 khác nhau do lỗi backend.
- **Terminal monotonicity**: `DELIVERED` r18 không bị một push r16 đến trễ ghi đè.
- **Account switch**: notification/activity của A không hiển thị thông tin khi B đăng nhập.
- **Retry after crash**: app load DB trước khi quyết định update bề mặt OS.

### Kotlin reducer minh họa

~~~kotlin
data class DeliveryEvent(
    val deliveryId: String,
    val revision: Long,
    val phase: DeliveryPhase,
    val updatedAtMillis: Long
)

enum class ApplyResult {
    APPLIED, DUPLICATE_OR_OLD, WRONG_DELIVERY, NEEDS_RECONCILIATION
}

fun shouldApply(
    current: DeliveryEvent,
    incoming: DeliveryEvent
): ApplyResult {
    if (current.deliveryId != incoming.deliveryId) {
        return ApplyResult.WRONG_DELIVERY
    }

    if (incoming.revision <= current.revision) {
        return ApplyResult.DUPLICATE_OR_OLD
    }

    if (isTerminalDelivery(current.phase)) {
        // Chỉ backend snapshot/reconciliation có version
        // và nghiệp vụ hợp lệ mới được phép đổi terminal.
        return ApplyResult.NEEDS_RECONCILIATION
    }

    if (incoming.revision > current.revision + 1) {
        return ApplyResult.NEEDS_RECONCILIATION
    }

    return ApplyResult.APPLIED
}
~~~

**Giới hạn:** đây là hàm minh họa kiểm revision, không phải transition validator đầy đủ. Với event r14 → r17, app nên fetch **snapshot đầy đủ** thay vì tự cộng 3 chặng. Với trạng thái terminal bị backend sửa/khôi phục hợp lệ, một **server-authoritative revision mới** phải được xử lý qua reconciliation riêng.

### Atomicity

Khi nhận event mới:
1. Kiểm owner/permission.
2. Bảo vệ duplicate/version trong DB transaction.
3. Persist revision/snapshot.
4. Tính `OrderProjection`.
5. Render iOS/Android với revision đã chấp nhận.
6. Ghi telemetry/thử lại OS update nếu còn cần.

**Không để hai callbacks khác nhau cập nhật notification trực tiếp mà bỏ qua DB/serial reducer**; nếu không r16 có thể đè r18.

## 36. APNs `timestamp` không thay thế server revision

ActivityKit APNs có `aps.timestamp` để OS chọn thứ tự nội dung nhận được. Tuy vậy:

- `timestamp` phải lấy từ **thời điểm state/event được tạo** hoặc nguồn monotonic trong phạm vi backend đã định nghĩa, không tự đặt `Date.now()` mỗi lần retry một revision cũ.
- Cùng revision phải có cùng nội dung và strategy timestamp ổn định.
- Nếu producer clocks khác nhau, chuẩn hóa bằng một server event sequence/timestamp được quản lý tập trung.
- User có thể mất mạng nên state trong ActivityKit không nhất thiết phản ánh mọi revision trung gian.
- Khi app mở lại, lấy **latest backend revision** và reconcile với Activity hiện còn.
- Thêm `revision` vào `ContentState` để app/widget có thể hiển thị/tổ chức diagnostics, nhưng **OS không tự hiểu revision nghiệp vụ** nếu bạn không tự dùng nó đúng trong app/backend.

### Ví dụ đảo thứ tự

~~~text
Backend phát:
  revision 17 lúc 08:12 → Đang giao
  revision 18 lúc 08:50 → Đã giao

Transport:
  r18 đến OS trước.
  r17 bị trễ và tới sau.

Đúng: final state r18 không bị khôi phục thành
       "Đang giao" từ push cũ.
Sai:  r17 được retry với timestamp mới hơn r18
       và ghi đè final display.
~~~

Để đảm bảo, backend gửi end update terminal có timestamp phù hợp, không phát bản trạng thái cũ như bản mới, và app không tạo lại Activity sau terminal khi không có business operation mới.

## 37. Nhiều đơn cùng lúc và session identity

Một user có thể có GH-204, GH-205 và GH-206 đang giao. Không thể dùng một biến singleton `currentDeliveryId` cho tất cả.

| Khóa | Mục đích |
|---|---|
| `deliveryId` | Nhận dạng đơn/hành trình |
| `accountId/tenantId` | Ràng buộc quyền truy cập |
| `serverRevision` | Loại updates cũ |
| `activityId` (iOS) | Mỗi Live Activity OS session |
| `activityPushToken` | Mục tiêu remote ActivityKit update |
| `notificationIntId` (Android) | Stable notification entry trên Android |
| `installationId` | Một bản cài ứng dụng |
| `sessionGeneration` | Chặn callbacks sau logout/user change |
| `trackingPreference` | User còn muốn live tracking không? |

### iOS relevance, limits và multiple activities

ActivityKit cho phép nhiều Live Activities nhưng có giới hạn theo OS và cách người dùng nhìn thấy phụ thuộc số lượng, không bảo đảm cả ba hiện đồng thời trong Dynamic Island. Có thể dùng `relevanceScore` theo API để sắp xếp ưu tiên, nhưng không được gán score cao cho marketing để giành bề mặt hệ thống.

### Android notification ID uniqueness

Lưu mapping `accountScope + deliveryId → systemNotificationId`. Nếu GH-204 và GH-205 dùng cùng số ID, notification mới sẽ overwrite cái cũ. Không lấy hash rồi khẳng định không collision; đăng ký cấp phát ID có persistent mapping.

## 38. Logout, đổi tài khoản và ngăn rò rỉ trên Lock Screen

Ví dụ:

~~~text
08:00: Người dùng A theo dõi GH-204.
08:30: A logout, B login trên cùng điện thoại.
08:31: Push GH-204 của A đến muộn.
~~~

**Không làm:** dùng token session B để render/tra cứu đơn của A, hoặc để lockscreen hiển thị địa chỉ/tên khách hàng A khi B đang dùng máy.

**Phải làm:**

- Khi logout A, vô hiệu hóa mapping push/live subscription A với installation theo business policy.
- iOS: end/redact Live Activities thuộc A hoặc dừng nhận updates liên quan; kiểm tra behavior các hoạt động remote vẫn đang sống theo OS.
- Android: cancel/redact notification A theo stable ID và ngừng tạo lại sau callback cũ.
- Mọi callback có `accountScope + sessionGeneration` và quyền đọc content từ backend.
- Không để raw APNs Live Activity token, delivery address, phone, door code, GPS hoặc bearer token trong Lock Screen content/logs.
- Nếu backend không thể revoke push đã queued, dùng **neutral payload** và guard khi app mở route.
- Hủy theo dõi khác hủy đơn: bề mặt OS có thể ngừng nhưng bản ghi backend vẫn nguyên.

### Device token/Activity token không chứng minh identity

Push token là **địa chỉ gửi**; không chứng minh một account có quyền xem một delivery ID. Backend phải kiểm auth khi liên kết token với đơn và khi user tap vào màn hình chi tiết.

## 39. Deep link từ Live Activity/notification

Tap từ Lock Screen, Dynamic Island, notification drawer hoặc status bar chip cần mở đúng đơn:

~~~text
deliveryapp://orders/GH-204
~~~

**URL chỉ chứa ID hoặc opaque key**, không chứa token, số điện thoại, mã cửa, địa chỉ riêng tư hay server session.

Router:

1. Nhận `deliveryId` theo đúng scheme/host/route.
2. Dedupe tap nếu OS lặp callback/lifecycle restoration.
3. Kiểm tra account login; nếu chưa auth, điều hướng login.
4. Fetch backend/repository theo account.
5. Nếu 403/404/đơn chuyển quyền, hiển thị fallback, không show cached private data.
6. Track **tap** riêng với **target screen opened** và **delivery acknowledged**.
7. Không đánh dấu `DELIVERED` khi người dùng chỉ mở màn hình.
8. Khi người dùng trở lại app, reconcile latest revision rồi update OS surface nếu cần.

**`PendingIntent` extras và widget URL là input routing, không phải chứng cứ được phép đọc.** Đặc biệt với nhiều account/tenant, phải reauthorize theo backend.

## 40. Privacy và dữ liệu hiển thị khi máy khóa

Live Activity và notification có thể được xem trên Lock Screen bởi người đứng gần thiết bị. Dữ liệu giao hàng nhạy cảm:

- Tên người nhận, số điện thoại, địa chỉ chi tiết, mã cổng/cửa, ghi chú giao hàng.
- Ảnh bưu kiện, camera doorbell, vị trí tài xế thời gian thực.
- Thời gian người dùng có/không ở nhà.
- Sản phẩm có tính riêng tư/sức khỏe/tài chính.
- Trạng thái giao hàng của tài khoản A sau khi B đăng nhập.

### Nguyên tắc dữ liệu tối thiểu

| Thành phần | Có thể phù hợp | Không nên xuất hiện |
|---|---|---|
| Lock Screen title | “Đơn đang giao” | Tên đầy đủ/địa chỉ đường phố người nhận |
| Short status | “Đang trên đường giao” | Số điện thoại tài xế hoặc mã OTP |
| ETA | “Dự kiến 09:05–09:25” nếu còn mới | Mốc chắc chắn không được xác minh |
| Progress | Chặng 3/4 hoặc milestone | Lat/lon chính xác từng giây |
| Deep link | Opaque order ID | Access token hoặc signed URL |
| Telemetry | Pseudonymous activityId/revision/status outcome | Full payload có PII hoặc raw APNs token |

Trên Android dùng `VISIBILITY_PRIVATE`/public version theo yêu cầu bảo mật; trên iOS áp thiết kế ContentState/Widget an toàn, tránh hiển thị secret kể cả OS cho phép. **Privacy settings của OS không thay thế data minimization.**

## 41. Accessibility và hiển thị đa bề mặt

### iOS

- Thiết kế đủ nội dung cho Lock Screen, Dynamic Island compact/trailing/minimal và expanded.
- Gắn `accessibilityLabel`, `accessibilityValue` cho status và stage; VoiceOver không chỉ đọc “3/4” không có nghĩa.
- Dùng `context.isStale` và nhãn “Cần cập nhật” thay vì màu vàng đơn thuần.
- Dynamic Type có thể khiến text bị rút ngắn, hạn chế chèn tên dài.
- Khi không có Dynamic Island, đảm bảo Lock Screen summary vẫn hữu ích.
- Dùng SwiftUI localized strings/formatters phù hợp ngôn ngữ và giờ địa phương.

### Android

- Notification title/status phải có chữ; không truyền đạt milestone chỉ bằng icon/màu của segments.
- TalkBack có thể đọc “Bước 3 trong 4 — Đang giao” rõ hơn “75%”.
- Không cập nhật nội dung hàng giây làm thiết bị rung hoặc screen reader đọc lặp.
- Trên Android 16 status bar chip có giới hạn độ rộng; status text ngắn, rõ, có fallback trong drawer.
- Thông báo có actions đáng dùng (“Xem đơn”), không đặt tác vụ hủy đơn nhạy cảm mà không xác nhận/ủy quyền.
- Người dùng có thể demote/dismiss; **tôn trọng ý định**.

### Chữ ngắn không đồng nghĩa thông tin sai

~~~text
Đúng: "Đang giao · Dự kiến 09:05–09:25"
Đúng khi stale: "Chưa có cập nhật mới"
Đúng khi failed: "Chưa giao được · Xem chi tiết"
Sai: "Còn 00:30" khi ETA đã hết hạn
Sai: "Đã nhận hàng" khi backend chỉ biết xe đến gần
~~~

## 42. Bảng so sánh từng trách nhiệm giữa Android và iOS

| Hành động | iOS | Android |
|---|---|---|
| Khởi tạo surface | `Activity.request(...)` | `NotificationManagerCompat.notify(id,...)` |
| Render | WidgetKit `ActivityConfiguration` | NotificationCompat / framework `ProgressStyle` |
| Lock Screen | Live Activity theo OS | Notification theo permission/channel |
| Dynamic Island / promoted chip | Dynamic Island trên thiết bị hỗ trợ | Android 16+ Live Update khi promotion eligible |
| Update local | `Activity.update(ActivityContent...)` | `notify(id, updatedNotification)` |
| Update remote | APNs `liveactivity` update token | FCM → app/OS pathway; app update notification khi chạy |
| Expiry/stale | `staleDate`, `context.isStale` | App logic/updatedAt, notification refresh |
| End | `Activity.end(finalContent,...)`, APNs `event=end` | Update final text + cancel/auto-cancel |
| Device settings | `ActivityAuthorizationInfo` | POST_NOTIFICATIONS, channel, promotion settings |
| Delivery proof | APNs accepted không là displayed | FCM accepted không là displayed |
| Multiple sessions | Activity ID + account/delivery map | Stable notification int ID + account/delivery map |
| Fallback | In-app order detail/inbox | In-app order detail/inbox |

Không map một API iOS thành một API Android với cùng guarantees. **UX contract chung** là trạng thái đơn mới nhất mà backend đã xác nhận và các dấu hiệu stale/unknown, không phải sự giống nhau của OS surface.

## 43. Instrumentation và telemetry tối thiểu

Đo nhưng không giả định app biết mọi lần OS render:

~~~text
backend_order_committed
backend_delivery_state_emitted
live_activity_start_requested
live_activity_start_success / failed
live_activity_push_token_registered
apns_liveactivity_update_accepted / rejected
android_notification_post_requested
android_progress_update_requested
surface_update_observed_if_available
surface_stale_detected_if_available
surface_end_requested
notification_or_live_activity_tapped
order_detail_opened
order_business_action_acked
~~~

Các event names là **định nghĩa nội bộ minh họa**, không phải callbacks chuẩn OS. Một số chặng (ví dụ người dùng có thật sự nhìn vào Dynamic Island hay không) **không thể được app chứng minh** bằng API công khai thông thường.

### Correlation keys

- `deliveryId`, `serverRevision`, `accountScope` đã pseudonymize.
- `activityId`/`notificationIntId` (owner có kiểm soát).
- `pushAttemptId` và provider request ID, không raw token.
- `devicePlatform`, OS version, app/SDK version.
- `createdAt`, `acceptedAt`, `clientAppliedAt`, `renderRequestAt`, `tapAt`, `detailOpenedAt`.
- `staleReason` chỉ khi có evidence.
- Consent/measurement coverage để tránh metric bias.

**Không gọi provider accepted là “Live Activity delivered/displayed”.** Một APNs/Firebase response là bằng chứng của provider path, không bảo đảm OS đã cập nhật surface.

## 44. Latency, rate và tỷ lệ cần mẫu số chính xác

| KPI | Công thức/thời gian | Ghi chú |
|---|---|---|
| Server processing delay | event commit → outbox enqueue | Server đo được |
| APNs acceptance latency | dispatch → APNs HTTP response | Provider accepted, không display |
| Android notify lag | client valid snapshot → notify called | Không chứng minh user thấy |
| Activity start success | successful requests / eligible start intents | OS/authorization may deny |
| Push-token registration | sessions token mapped / sessions started | Token được cấp async |
| Stale session rate | observed stale / measurable active sessions | Không bằng toàn bộ users |
| Terminal cleanup lag | backend terminal → local end/cancel request | App còn cần opportunity |
| Tap-to-detail latency | tap callback → authorized detail screen | Routing metric |
| Live Update promotion rate | promoted observed / eligible requests | Cần API/OS/permission subset |
| Battery/network overhead | radio/CPU/traffic per delivery session | Device tests, không suy từ số pushes |

### Lưu ý về thống kê

Nếu một Android notification bị user tắt, event vẫn có thể lưu trong DB nhưng không có `notify` success, không tự gọi đó là lỗi giao hàng. Nếu iOS activity token chưa được cấp, remote push mapping thiếu và app vẫn có thể hiển thị local snapshot. So hai nền tảng chỉ khi **cohort, time window, availability và kiểu evidence tương thích**.

## 45. Điều tra khi tiến độ không cập nhật

~~~mermaid
flowchart TD
  A["User báo progress không đổi"] --> B{"Backend có revision mới?"}
  B -->|"Không"| C["Dữ liệu nghiệp vụ chưa đổi / ETA bị stale"]
  B -->|"Có"| D{"Target account/session đúng?"}
  D -->|"Không"| E["Sửa mapping và cô lập dữ liệu"]
  D -->|"Có"| F{"Thông điệp tới provider?"}
  F -->|"Không"| G["Outbox/dispatcher/callback"]
  F -->|"Có"| H{"Provider accepted?"}
  H -->|"Không"| I["Token/topic/credentials/rate/TTL"]
  H -->|"Có"| J{"OS surface khả dụng?"}
  J -->|"Không"| K["Permission/settings/capability/feature"]
  J -->|"Có"| L{"Client/Activity state mới?"}
  L -->|"Không/Unknown"| M["Background, stale, out-of-order, telemetry gap"]
  L -->|"Có"| N["Kiểm version, UI và tap route"]
~~~

**Phản hồi support trung thực:**

> “Hệ thống đã ghi nhận đơn ở trạng thái mới. Chúng tôi đang kiểm tra việc cập nhật trên màn hình khóa/thông báo; phản hồi từ nhà cung cấp push chưa xác nhận rằng điện thoại đã hiển thị bản mới. Bạn có thể mở ứng dụng để xem trạng thái đơn mới nhất.”

Không yêu cầu user bật mọi permission hoặc tắt Battery Saver/Focus nếu chưa biết chặng bị lỗi.

## 46. Chọn phương án khi thiết bị/hệ điều hành không hỗ trợ

| Hạn chế | Fallback |
|---|---|
| iOS cũ không có ActivityKit | App order screen + notification thường khi phù hợp |
| iOS user disabled Live Activities | In-app tracking, không cố bật lại |
| iPhone không có Dynamic Island | Lock Screen view và app detail |
| Activity limit đạt | Không start, thông báo thường/in-app |
| iOS APNs update token chưa cấp | Local update khi app có runtime, retry registration |
| Android < API36 | `NotificationCompat` progress/milestones |
| Android permission denied/channel blocked | Order status trong app |
| Android Live Update promotion bị từ chối | Standard notification nếu user cho phép hoặc in-app |
| Android user dismiss Live Update | Không tự repost lại để ép |
| App bị force-stop/uninstall | Không bảo đảm background delivery, in-app revalidate khi mở lại |
| Offline dài hạn | Hiện last known + stale, không tự dự báo |
| Backend terminal nhưng push trễ | Reconcile latest rồi end/cancel phù hợp |

**Điểm chung:** người dùng không được mất khả năng xem đơn chỉ vì thiếu một bề mặt OS.

## 47. Ma trận kiểm thử 80 ca tích hợp tiến độ giao hàng

Đây là **kế hoạch kiểm thử**, chưa phải kết quả đã chạy. Mỗi ca cần ghi **NOT RUN / PASS / FAIL / BLOCKED**, OS/SDK, device, current account, backend revision, expected/actual và ảnh/chứng cứ đã loại PII.

| ID | Điều kiện / thao tác | Kết quả mong đợi |
|---|---|---|
| SI-01 | Backend chưa commit GH-204 | Không tạo state DELIVERED giả |
| SI-02 | Server rev10 CONFIRMED | App hiển thị đã xác nhận, không tự báo đang giao |
| SI-03 | Backend rev11 PREPARING | Domain reducer chấp nhận transition |
| SI-04 | Backend rev12 PICKED_UP | Timeline hiển thị giao cho tài xế |
| SI-05 | Backend rev13 OUT_FOR_DELIVERY | Hiển thị đang giao, stage là milestone |
| SI-06 | 3/4 milestones | Không gọi “75% thời gian/quãng đường” |
| SI-07 | ETA backend 08:40–09:00 | Gắn nhãn “Dự kiến”, không bảo đảm |
| SI-08 | ETA đổi thành 09:05–09:25 | Không giữ countdown cũ |
| SI-09 | ETA không có | Không dựng ngày giờ giả |
| SI-10 | Revision r12 đến sau r13 | Reducer bỏ qua |
| SI-11 | Hai callbacks cùng r13 | Không double-render/đăng duplicate |
| SI-12 | r17 đến khi client đang r14 | Fetch authoritative snapshot/reconcile gap |
| SI-13 | Cùng revision nhưng nội dung khác | Flag conflict, không chọn ngẫu nhiên |
| SI-14 | Server DELIVERED rev18 | End/cancel đúng, không còn đang giao |
| SI-15 | APNs r16 đến sau r18 end | Không resurrect Activity |
| SI-16 | Android r13 tới sau rev18 | Không repost notification đang giao |
| SI-17 | Server CANCELLED | Final state khác DELIVERED |
| SI-18 | Server DELIVERY_FAILED và có retry slot | Không giả terminal, có RESCHEDULED |
| SI-19 | Server RETURNED | Final state returned, không gọi delivered |
| SI-20 | Server sửa terminal hợp lệ bằng revision mới | Reconcile theo API riêng |
| SI-21 | iOS thiếu NSSupportsLiveActivities | Phát hiện cấu hình trước release |
| SI-22 | iOS user disabled Live Activities | Không start, fallback trong app |
| SI-23 | iOS device thiếu Dynamic Island | Lock Screen vẫn có giao diện |
| SI-24 | iOS ActivityAttributes fields lệch push payload | Test giải mã/update failure |
| SI-25 | iOS ContentState >4 KB | Chặn/giảm payload, không gửi PII |
| SI-26 | Activity.request thành công, token chưa có | Không báo token registered |
| SI-27 | `pushTokenUpdates` cấp token lần đầu | Backend map đúng activityId/deliveryId |
| SI-28 | Token bị rotate trong lifetime | Invalidate token cũ, register mới |
| SI-29 | Token của A bị gắn account B | Chặn cross-account update |
| SI-30 | APNs liveactivity topic sai | Provider reject, điều tra config |
| SI-31 | APNs thiếu `apns-push-type: liveactivity` | Không coi payload hợp lệ |
| SI-32 | APNs payload thiếu `timestamp`/`event` | Validate trước gửi |
| SI-33 | `content-state` dùng sai key/type | Activity không cập nhật, báo diagnosis |
| SI-34 | APNs HTTP 200 accepted | Không tự ghi displayed |
| SI-35 | iOS local `activity.update` khi app chạy | Lock Screen phản ánh state mới theo OS |
| SI-36 | iOS staleDate đến | `context.isStale` thể hiện dữ liệu cũ |
| SI-37 | iOS stale nhưng offline | Không tự fetch/retry loop giả |
| SI-38 | iOS nhận update mới sau stale | Đổi state + stale window |
| SI-39 | iOS `end(finalContent, default)` | Final text đúng dù surface còn visible |
| SI-40 | iOS user dismiss activity | Không hủy đơn backend |
| SI-41 | iOS có 2 activities | Mapping + relevance, không hứa cả hai luôn hiện Island |
| SI-42 | iOS frequent updates bị user tắt | Giảm cadence; không ép |
| SI-43 | iOS push-to-start trên bản cũ | Availability guard/fallback |
| SI-44 | iOS broadcast channel dùng cho đơn private | Không triển khai kênh public lộ dữ liệu |
| SI-45 | iOS transient style cho giao hàng dài | Chọn persistent flow phù hợp |
| SI-46 | Android API 26+ channel chưa tạo | Tạo channel trước notify |
| SI-47 | Android 13+ POST_NOTIFICATIONS denied | No normal alert, in-app fallback |
| SI-48 | Android app notifications disabled | Không repost để ép user |
| SI-49 | Android channel IMPORTANCE_NONE | Không mong notification nổi |
| SI-50 | Android channel LOW | Không hứa heads-up |
| SI-51 | Android channel HIGH nhưng DND | Không hứa vượt DND |
| SI-52 | Android notification ID đổi mỗi revision | Phát hiện spam nhiều entries |
| SI-53 | Android dùng stable ID cùng delivery | Update entry bằng `notify` cùng ID |
| SI-54 | Hai đơn bị collision notificationIntId | Không cập nhật nhầm đơn |
| SI-55 | Android setOnlyAlertOnce true | Không rung/âm thanh mỗi state |
| SI-56 | Android stage 3/4 với `setProgress` | UI nói chặng, không nói % thời gian |
| SI-57 | Android unknown bytes/duration | Indeterminate hoặc text, không 99% giả |
| SI-58 | Android terminal rev18 | Clear progress/ongoing, không spinner |
| SI-59 | Android API<36 gọi ProgressStyle | Branch fallback, không crash |
| SI-60 | Android API36 ProgressStyle segments/points | Các milestones đúng thứ tự |
| SI-61 | ProgressStyle + Builder.setProgress cùng lúc | Không phụ thuộc extras builder bị style override |
| SI-62 | Android thiếu POST_PROMOTED_NOTIFICATIONS | Không claim promotion eligible |
| SI-63 | Android không request promotion | Không hứa status chip |
| SI-64 | Android canPostPromotedNotifications false | Fallback standard/in-app |
| SI-65 | Android promoted Live Update user demote/dismiss | Không repost cưỡng bức |
| SI-66 | Android group summary/custom RemoteViews | Không assume đủ promotion criteria |
| SI-67 | Android app dùng FGS chỉ để render status | Phát hiện thiết kế không cần thiết |
| SI-68 | Android Doze/FCM data-only bị trì hoãn | Không tự hứa 1Hz updates |
| SI-69 | Android legacy background notification callback thiếu | Không kết luận transport failure |
| SI-70 | Android notify quá thường xuyên | Throttle/coalesce, không spam |
| SI-71 | A logout, B login trên Android | Cancel/redact notification thuộc A |
| SI-72 | A logout, B login trên iOS | End/redact Activity A theo policy |
| SI-73 | Late push A đến sau B login | Không render dữ liệu A dưới B |
| SI-74 | Tap GH-204 khi B không có quyền | Backend 403, không hiện cached private order |
| SI-75 | Notification body có số nhà/OTP | Privacy test bắt lỗi |
| SI-76 | VoiceOver iOS với stage 3/4 | Đọc mô tả ý nghĩa, không chỉ 75% |
| SI-77 | TalkBack Android với promoted chip | Text/label rõ và action hoạt động |
| SI-78 | Dynamic Type/Font scale lớn | Compact/Lock Screen không cắt thông tin trọng yếu |
| SI-79 | Telemetry APNs/FCM accepted | Không suy displayed hoặc read |
| SI-80 | QA trên simulator mà không có device evidence | Ghi NOT RUN cho battery/promotion/device delivery |

### Test theo tầng

- **Unit:** domain reducer, transition guard, ETA staleness, privacy copy, milestones không là % thời gian.
- **Integration:** fake backend event stream, APNs/FCM accepted/rejected, push-token rotation, ActivityKit lifecycle wrapper, NotificationManager wrapper.
- **Device iOS:** Lock Screen, Dynamic Island availability, staleDate, push update/end, Settings, token rotation và multiple activities.
- **Device Android:** API 26/33/36, channels, user opt-out, compatibility progress, ProgressStyle, promotion/demotion, Doze, notification IDs.
- **Security/accessibility:** account swap, deep link 403, redaction, VoiceOver/TalkBack, dynamic type, lockscreen privacy.

Mọi test chưa chạy phải ghi **NOT RUN**. Một log APNs/FCM `accepted` không thay được thiết bị test để chứng minh surface đã đổi.

## 48. Bài thực hành tổng hợp: đơn GH-204 trên iPhone và Android

### 48.1. Bối cảnh và các giả định cố định

Người dùng **buyer-A** theo dõi đơn giao **GH-204** trên:

- **iPhone I:** iOS 17.2, hỗ trợ ActivityKit, người dùng đã bật Live Activities. Có Lock Screen; **không yêu cầu phải có Dynamic Island**. App start Live Activity từ foreground, cập nhật qua APNs token.
- **Android D:** Android 16 (API 36), đã có channel `active_delivery` với `IMPORTANCE_LOW`, lúc đầu `POST_NOTIFICATIONS` **denied**. User đã tắt **Live Update promotion** riêng trong Settings; app có thể post standard ProgressStyle sau khi user cho permission thường nhưng **không được hứa promoted chip**.
- Backend và tài khoản: GH-204 thuộc **buyer-A**, backend là nguồn sự thật, mỗi revision tăng một số nguyên; user **buyer-B** không có quyền xem.
- iOS token thay đổi từ `act-token-1` sang `act-token-2` theo fixture; backend phải invalid token cũ.
- Khi offline, iOS giữ content cuối nhưng `staleDate` có thể khiến widget hiển thị stale. APNs accepted **không** tự đồng nghĩa device đã thấy update; ở một số mốc đề cho explicit device evidence.
- Backend có ETA **08:40–09:00** ở revision 13, sửa thành **09:05–09:25** ở revision 14. ETA là dự báo.
- `DELIVERY_FAILED` ở revision 15 có thể được giao lại **cùng ngày**, không terminal; sau đó trạng thái `RESCHEDULED` và `OUT_FOR_DELIVERY` được phát hành.
- Không có event hoặc retry ngầm ngoài bảng. Tất cả thời điểm **ngày 15/12/2026, UTC+7**. Timestamp stale/OTA do fixture định nghĩa, không phải mặc định OS.

### 48.2. Timeline T0–T20

| Mốc | Giờ | Sự kiện |
|---|---|---|
| T0 | 08:00 | Backend GH-204 **revision 10, CONFIRMED**; buyer-A đăng nhập trên hai máy. |
| T1 | 08:02 | iPhone I foreground bắt đầu Live Activity `act-204-i` với content rev10, `staleDate=08:12`; push token chưa có. Android D từ chối `POST_NOTIFICATIONS`, **không có notification tiến trình**. |
| T2 | 08:03 | iPhone nhận `act-token-1` từ `pushTokenUpdates`, đăng ký backend gắn GH-204, buyer-A, activity ID. |
| T3 | 08:05 | Backend phát **rev11 PREPARING**. APNs accepts update token-1, iPhone nhận và hiển thị rev11, staleDate **08:15**. Android D vẫn denied permission. |
| T4 | 08:07 | buyer-A bật Android `POST_NOTIFICATIONS`. App foreground fetch rev11, gọi `notify` tạo **standard ProgressStyle**, không promoted vì user tắt promotion. |
| T5 | 08:10 | Backend phát **rev12 PICKED_UP**; cả iPhone I và Android D nhận và hiển thị rev12, Android giữ cùng notification ID. |
| T6 | 08:11 | ActivityKit iPhone rotate token sang **act-token-2**; backend lưu token mới, invalid `act-token-1`. |
| T7 | 08:12 | Backend phát **rev13 OUT_FOR_DELIVERY**, ETA **08:40–09:00**. Cả hai surface hiển thị rev13. iOS đặt staleDate **08:20**. |
| T8 | 08:14 | Android D nhận bản rev12 **đến trễ** từ một đường cập nhật khác. Domain reducer loại vì rev12 cũ hơn rev13. |
| T9 | 08:17 | iPhone I mất mạng; không có update mới. Android D vẫn online. |
| T10 | 08:20 | iOS tới staleDate và hiển thị **“Thông tin giao hàng có thể đã cũ”** qua `context.isStale`. Không tự tuyên đơn trễ. |
| T11 | 08:24 | Backend phát **rev14** giữ OUT_FOR_DELIVERY nhưng đổi ETA thành **09:05–09:25**. APNs accepts update qua token-2 nhưng iPhone đang offline; **chưa có device delivery evidence**. Android D nhận rev14 và thay ETA cũ. |
| T12 | 08:26 | Android D nhận bản **rev13** bị trễ; reducer loại và giữ rev14/ETA mới. |
| T13 | 08:30 | iPhone reconnect; fixture xác nhận APNs rev14 **đến thiết bị và surface đã được cập nhật**, staleDate mới **08:40**. |
| T14 | 08:33 | buyer-A logout Android D, buyer-B login. App hủy/redact notification GH-204 thuộc A và backend ngừng mapping A với D. |
| T15 | 08:35 | Backend phát **rev15 DELIVERY_FAILED** do người nhận không liên lạc được. iPhone (A vẫn đăng nhập) cập nhật **“Chưa giao được”**; đây **chưa phải terminal**. |
| T16 | 08:40 | Backend phát **rev16 RESCHEDULED**, lịch thử giao lại **09:10 cùng ngày**. iPhone hiện “Hẹn giao lại”, không báo đã hủy đơn; staleDate **09:00**. |
| T17 | 09:10 | Backend phát **rev17 OUT_FOR_DELIVERY**, ETA mới **09:20–09:40**. iPhone nhận và cập nhật; Android đang ở account B **không** được hiện notification của A. |
| T18 | 09:26 | Backend phát **rev18 DELIVERED**, có receipt hợp lệ. APNs `event=end` kèm final content rev18 đến iPhone, Activity kết thúc và thể hiện **“Đã giao”** theo dismissal policy. |
| T19 | 09:28 | Một update APNs **rev16 cũ** tới trễ theo fixture; không được tái tạo Activity hoặc đổi lại thành RESCHEDULED sau final rev18. |
| T20 | 09:30 | buyer-B trên Android thử mở deep link cũ GH-204; backend trả **403**, UI không lộ bản nháp/tên/địa chỉ của buyer-A. Backend vẫn **rev18 DELIVERED**. |

### 48.3. Những dữ kiện không được tự suy

- Không có bằng chứng Dynamic Island hiển thị trên iPhone I, vì đề **không bảo đảm thiết bị có Dynamic Island**.
- Android D dùng ProgressStyle khi có permission thường nhưng **không** có promoted chip vì `canPostPromotedNotifications` false theo fixture.
- T11 APNs accepted không chứng minh iPhone đã đổi ETA trong lúc offline; T13 mới có explicit device evidence.
- Stale lúc T10 **không** có nghĩa đơn đã hủy hoặc chắc chắn trễ.
- Revision 14 đổi ETA **không** đổi `stageIndex`, không phải một mốc giao hàng mới.
- `DELIVERY_FAILED` có retry workflow, không phải terminal của sản phẩm giả định.
- T18 là backend-delivered có receipt; không do app tự đoán giờ dự kiến.
- Sự kiện r16 trễ sau T18 không được hồi sinh UI/đơn đã hoàn tất.

## 49. Câu hỏi thực hành

1. T0 đã có những bằng chứng nào về business state? Đã có Live Activity/notification chưa?
2. T1 Activity start thành công nhưng token chưa có: backend đã có đường remote push update dùng được chưa?
3. T2 token `act-token-1` nên được lưu cùng những khóa định danh nào, và có thể log raw token không?
4. T3 APNs accepted chứng minh gì? Tại sao có thể nói iPhone hiển thị rev11 trong fixture?
5. T4 Android đã grant POST_NOTIFICATIONS, nhưng user không cho promotion: UI nên dùng style gì và không được hứa điều gì?
6. T5 Android update rev12 cần dùng notification ID cũ hay tạo ID mới?
7. T6 `act-token-2` xuất hiện: backend nên xử lý token cũ như thế nào?
8. T7 stage 3/4 có được gọi 75% thời gian giao hàng không? Vì sao?
9. T8 và T12: nêu lý do reducer loại rev12/rev13 tương ứng.
10. T10 iOS stale có nghĩa tài xế bị chậm chắc chắn hoặc server báo DELIVERY_FAILED không?
11. T11 iOS offline nhưng APNs accepted: có được báo iPhone đã hiển thị ETA mới không?
12. T13 update iOS đã được xác nhận theo fixture; stale window mới kéo đến khi nào?
13. T14 buyer-B có được tiếp tục xem GH-204 qua Lock Screen/Android notification không? Cần cleanup gì?
14. T15 DELIVERY_FAILED có bắt buộc end Live Activity luôn không?
15. T16 “Hẹn giao lại 09:10” khác “Chắc chắn giao lúc 09:10” như thế nào?
16. T17 trạng thái thứ tự r17 đã làm Activity quay lại hành trình gì và Android B nên làm gì?
17. T18 Live Activity nên kết thúc với content state nào? Có cần ẩn ngay tuyệt đối không?
18. T19 bản rev16 muộn có được làm Live Activity active lại không?
19. T20 vì sao deep link ID không đủ cho authorization?
20. Tính **từ 08:17 iPhone offline đến 08:30 reconnect**, khoảng **stale 08:20 → update 08:30**, và mức **ETA dịch chuyển** từ revision 13 sang revision 14.
21. Tính thời gian từ **rev10 08:00 đến rev18 09:26**, và số revision snapshots **10 đến 18** nếu mỗi revision được tính một lần.
22. Chọn ít nhất 12 ca SI-xx cho kiểm thử, gồm token rotation, stale, permission, API36 fallback, out-of-order, terminal, logout và deep-link 403.
23. Viết lại ba câu sai: “APNs accepted nên Live Activity chắc đã đổi”, “3/4 = giao xong 75% thời gian” và “Android có ProgressStyle thì luôn có chip”.
24. Đề xuất chiến lược metrics ghi **server revision, provider accepted, OS surface update và tap** mà không log raw token/PII.

### Bài cần nộp

Lập bảng T0–T20 với `account/device`, `serverRevision`, `domain phase`, `iOS Activity state/stale`, `Android notification/promotion status`, `ETA`, `backend evidence` và hành động đúng. Tách **sự kiện nghiệp vụ**, **provider acceptance** và **OS presentation evidence**. Mọi test chưa chạy ghi **NOT RUN**, các bề mặt không quan sát được ghi **UNKNOWN**.

**Không giả một thông báo được OS hiển thị chỉ từ API accepted, và không cộng diễn tiến ETA như revision mới nếu backend không phát hành revision.**

## 50. Đáp án tự đối chiếu

<details>
<summary>Mở đáp án sau khi đã tự lập bảng T0–T20 và tính các mốc thời gian</summary>

### 50.1. Giải thích từng câu

**1. T0:** Backend đã commit GH-204 revision 10, status CONFIRMED, quyền của buyer-A. Chưa có Activity trên iPhone và chưa có Android notification.

**2. T1:** `Activity.request` thành công cho iPhone nhưng push token chưa được cấp nên server **chưa** có Activity-specific token để gửi remote updates. Có thể cập nhật local khi app đang có runtime; không nói remote push setup đã hoàn tất.

**3. T2:** Backend map `accountScope=buyer-A`, `deliveryId=GH-204`, `activityId=act-204-i`, installation ID và token hiện hành. Raw token không đưa vào logs/analytics hoặc deeplink; lưu trong kho send service có quyền hạn.

**4. T3:** APNs accepted chỉ chứng minh provider đã chấp nhận request. Đề **còn cung cấp explicit evidence** iPhone nhận và hiển thị rev11 nên trong bài có thể khẳng định surface updated. Khi production không có evidence, ghi UNKNOWN.

**5. T4:** Android D có POST_NOTIFICATIONS và channel LOW, nhưng promotion bị user tắt. App có thể dùng **standard ProgressStyle** trên API36; không hứa **Live Update promoted chip** hoặc notification luôn nằm trên cùng màn hình.

**6. T5:** Dùng **cùng stable notification ID** cho GH-204 để update rev12. Tạo ID mới mỗi revision gây nhiều entries, alert fatigue và rối loạn thứ tự.

**7. T6:** Backend gắn `act-token-2` với activity/session của A, ngừng sử dụng `act-token-1` đã cũ và xử lý các send attempts đến token cũ theo policy. Token không đại diện cho account identity.

**8. T7:** Không. `stageIndex=3/4` chỉ có nghĩa đang ở chặng thứ ba trong bốn milestone; không đo 75% thời gian, quãng đường hoặc xác suất thành công. ETA 08:40–09:00 là **dự kiến**, không cam kết.

**9. T8/T12:** T8 current Android rev13 > incoming rev12 nên bỏ duplicate/out-of-order. T12 current rev14 > incoming rev13 nên bỏ; giữ ETA **09:05–09:25** thay vì khôi phục 08:40–09:00.

**10. T10:** `context.isStale` nói state đã quá **staleDate** và có thể cũ. Không suy chắc `DELIVERY_FAILED`, không suy tài xế chậm, không tự cancel đơn.

**11. T11:** Không. APNs accepted trên server trong khi iPhone offline không chứng minh Activity đã hiện revision 14. iPhone vẫn rev13 stale đến lúc có device evidence ở T13.

**12. T13:** iPhone nhận/hiển thị rev14 và staleDate được dời tới **08:40** theo fixture. Đây là ngưỡng stale content, không phải ETA.

**13. T14:** B không được xem đơn A. Android cần hủy/redact notification GH-204 của A, dừng subscription A trên installation D, vô hiệu hóa routes/callbacks cũ và kiểm authorization. Nếu còn Activity iOS A, nó thuộc session iPhone A đang hợp lệ theo fixture, không vì Android đổi account mà tự hủy iPhone.

**14. T15:** Không. `DELIVERY_FAILED` là trạng thái có thể được retry/reschedule trong bài, nên Live Activity có thể cập nhật “Chưa giao được”, không phải “Đã hủy”. Nếu workflow hẹn lại lâu ngày, cân nhắc end Activity vì không còn active journey, nhưng bài cho lịch cùng ngày ngắn.

**15. T16:** “Hẹn thử giao lại lúc 09:10” là **kế hoạch/lịch retry backend**; không chứng minh chắc hàng sẽ tới lúc 09:10. App có thể nói “Dự kiến bắt đầu giao lại…” tùy contract và nguồn dữ liệu.

**16. T17:** Backend r17 trở về `OUT_FOR_DELIVERY` với ETA 09:20–09:40; iPhone A hiển thị đúng rev17. Android D đang buyer-B, không được render notification cho GH-204.

**17. T18:** iOS kết thúc Activity với final ContentState `phase=DELIVERED`, `revision=18`, `shortStatus=Đã giao thành công`, `etaLabel=nil`. Không bắt buộc ẩn ngay: dismissal policy có thể giữ final state trên Lock Screen một thời gian; app có thể chọn `.immediate` khi privacy/UX yêu cầu.

**18. T19:** Không. Revision 16 thấp hơn final revision 18; APNs timestamp ordering và backend discipline phải chống stale update. Ended Activity không được khởi tạo lại chỉ vì một event cũ.

**19. T20:** Deep link có `deliveryId` chỉ là input. buyer-B không có quyền đọc GH-204; backend trả 403, app không dùng cached private data A hoặc token B để vượt quyền.

**20. Phép tính:**
- iPhone mất mạng từ **08:17 đến 08:30** = **13 phút**.
- Bề mặt iOS stale từ **08:20 đến 08:30** = **10 phút**.
- ETA window bắt đầu đổi **08:40 → 09:05** = trễ **25 phút**.
- ETA window kết thúc đổi **09:00 → 09:25** = trễ **25 phút**.

Không tự suy **tổng delivery trễ 25 phút so với SLA** vì đề chưa cung cấp deadline cam kết.

**21.** Backend từ rev10 lúc 08:00 đến rev18 lúc 09:26 = **86 phút**. Các snapshots theo số revision 10,11,12,13,14,15,16,17,18 là **9 versions**, không phải 8. Có 8 lần tăng revision.

**22.** Test gợi ý: SI-05, SI-10, SI-14, SI-26, SI-28, SI-34, SI-36, SI-47, SI-59, SI-64, SI-65, SI-71, SI-73, SI-74, SI-80. Tất cả là **NOT RUN** nếu chưa thực hiện thật.

**23. Sửa copy:**

| Câu sai | Câu trung thực |
|---|---|
| “APNs accepted nên Live Activity chắc đã đổi” | “APNs đã chấp nhận bản cập nhật. Trạng thái trên thiết bị cần được xác minh riêng.” |
| “3/4 = giao xong 75% thời gian” | “Đơn đang ở chặng 3 trong 4 chặng theo dõi.” |
| “Android có ProgressStyle thì luôn có chip” | “Android 16 có thể hiển thị ProgressStyle; chip nổi bật còn phụ thuộc điều kiện Live Updates và lựa chọn của bạn.” |

**24.** Ghi `deliveryId` đã pseudonymize, account/session scope, server revision, state commit, APNs/FCM attempt result, update requested/observed theo nguồn có thật, privacy settings (có consent), tap-to-detail và timestamp. Không log raw tokens, số nhà/OTP, GPS hoặc nội dung private. Mẫu số metrics phải theo device/OS capability và telemetry coverage.

### 50.2. Bảng đáp án timeline rút gọn

| Mốc | Backend | iPhone I — buyer-A | Android D | Kết luận |
|---|---|---|---|---|
| T0 | r10 CONFIRMED | Chưa Activity | Permission denied | Chỉ business commit |
| T1 | r10 | Start Activity; token pending | Không có notification | Remote chưa map token |
| T2 | r10 | Token-1 đã đăng ký | Không có notification | Có remote target iOS |
| T3 | r11 PREPARING | Hiển thị r11, stale 08:15 | Denied, không hiển thị | APNs accepted + explicit device evidence |
| T4 | r11 | r11 | POST granted, standard ProgressStyle r11 | Không promoted |
| T5 | r12 PICKED_UP | Hiển thị r12 | Update same ID r12 | Đúng revision |
| T6 | r12 | Token-2 thay token-1 | r12 | Token rotation |
| T7 | r13 OUT_FOR_DELIVERY | r13, stale 08:20 | r13, ETA 08:40–09:00 | ETA dự báo |
| T8 | r13 | r13 | Rev12 đến muộn bị loại | No regression |
| T9 | r13 | Offline, r13 | Online r13 | iOS có thể stale |
| T10 | r13 | `isStale` true | r13 | Không suy delivery failure |
| T11 | r14 ETA new | Offline, r13 stale, APNs accepted | r14, ETA 09:05–09:25 | APNs accepted ≠ displayed |
| T12 | r14 | r13 stale | Rev13 đến muộn bị loại, giữ r14 | Monotonic |
| T13 | r14 | Reconnect, r14, stale 08:40 | r14 | Device evidence iOS |
| T14 | r14 | A vẫn đăng nhập iPhone | A logout/B login, notification A hủy | Identity isolation |
| T15 | r15 DELIVERY_FAILED | r15 Chưa giao được | B không thấy A | Nonterminal |
| T16 | r16 RESCHEDULED | r16 Hẹn giao lại, stale 09:00 | B không thấy A | Không gọi cancelled |
| T17 | r17 OUT_FOR_DELIVERY | r17 ETA 09:20–09:40 | B không thấy A | Hành trình bắt đầu lại |
| T18 | r18 DELIVERED | APNs end, final r18 | B không thấy A | Backend receipt terminal |
| T19 | r18 | Ignore late r16 | Không có A notification | Không resurrection |
| T20 | r18 | A vẫn có quyền theo fixture | B deep link → 403 | Không lộ dữ liệu A |

**Điểm dễ sai:** T10 stale không phải đơn thất bại; T11 APNs accepted không chứng minh iPhone đã render; T14 chỉ đổi account trên Android, không đổi iPhone; T15 không terminal; T18 backend receipt là căn cứ final.

</details>

## 51. Unit tests cho thứ tự, ETA và privacy

### Kotlin/JUnit — reducer và timeline

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class DeliveryReducerTest {

    private fun snapshot(
        revision: Long,
        phase: DeliveryPhase
    ) = DeliveryEvent(
        deliveryId = "GH-204",
        revision = revision,
        phase = phase,
        updatedAtMillis = 0L
    )

    @Test
    fun lateRevisionMustNotOverwriteCurrent() {
        assertEquals(
            ApplyResult.DUPLICATE_OR_OLD,
            shouldApply(
                snapshot(14, DeliveryPhase.OUT_FOR_DELIVERY),
                snapshot(13, DeliveryPhase.OUT_FOR_DELIVERY)
            )
        )
    }

    @Test
    fun duplicateRevisionDoesNotCreateNewState() {
        assertEquals(
            ApplyResult.DUPLICATE_OR_OLD,
            shouldApply(
                snapshot(17, DeliveryPhase.OUT_FOR_DELIVERY),
                snapshot(17, DeliveryPhase.OUT_FOR_DELIVERY)
            )
        )
    }

    @Test
    fun terminalCannotBeReopenedByOlderPayload() {
        assertEquals(
            ApplyResult.DUPLICATE_OR_OLD,
            shouldApply(
                snapshot(18, DeliveryPhase.DELIVERED),
                snapshot(16, DeliveryPhase.RESCHEDULED)
            )
        )
    }

    @Test
    fun nonSequentialRevisionNeedsSnapshotReconciliation() {
        assertEquals(
            ApplyResult.NEEDS_RECONCILIATION,
            shouldApply(
                snapshot(14, DeliveryPhase.OUT_FOR_DELIVERY),
                snapshot(17, DeliveryPhase.OUT_FOR_DELIVERY)
            )
        )
    }

    @Test
    fun validConsecutiveRevisionCanAdvance() {
        assertEquals(
            ApplyResult.APPLIED,
            shouldApply(
                snapshot(13, DeliveryPhase.OUT_FOR_DELIVERY),
                snapshot(14, DeliveryPhase.OUT_FOR_DELIVERY)
            )
        )
    }
}
~~~

**Đây là unit test mẫu chưa chạy.** Trong production reducer còn cần owner/session, transition policy, revision gap snapshot fetch và DB transaction. Các test trên không chứng minh APNs/FCM giao thành công hay OS render đúng.

### Swift: availability và domain gate tách khỏi ActivityKit

~~~swift
struct DeliveryVersion: Equatable {
    let deliveryId: String
    let revision: Int
    let phase: String
}

enum DeliveryDecision: Equatable {
    case apply
    case ignoreOld
    case wrongDelivery
    case reconcile
}

func acceptDelivery(
    current: DeliveryVersion,
    incoming: DeliveryVersion
) -> DeliveryDecision {
    guard current.deliveryId == incoming.deliveryId
    else { return .wrongDelivery }

    guard incoming.revision > current.revision
    else { return .ignoreOld }

    if incoming.revision > current.revision + 1 {
        return .reconcile
    }

    if current.phase == "DELIVERED" {
        return .reconcile
    }

    return .apply
}
~~~

**Ví dụ XCTest ở test target:**

~~~swift
// XCTAssertEqual(
//     acceptDelivery(
//         current: .init(
//             deliveryId: "GH-204",
//             revision: 18,
//             phase: "DELIVERED"
//         ),
//         incoming: .init(
//             deliveryId: "GH-204",
//             revision: 16,
//             phase: "RESCHEDULED"
//         )
//     ),
//     .ignoreOld
// )
~~~

Tầng ActivityKit chỉ nhận state đã qua guard. **Không viết test UI pass dựa trên một unit test không hề chạy Widget Extension trên thiết bị.**

## 52. Phản mẫu thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Lấy số chặng 3/4 làm 75% thời gian | Mốc không có trọng số thời lượng | Gắn label chặng, không % thời gian |
| ETA cũ trôi tới 00:00 rồi nói “Đã giao” | ETA chỉ dự báo | Final từ backend receipt |
| OS nhận push thì coi đã hiển thị | APNs/FCM accepted khác rendered | Trạng thái provider và surface riêng |
| Live Activity là background service | Extension không chạy stream tự do | ActivityKit local/remote update |
| Bật Activity trên mọi đơn mới | Surface bị spam, limits | Chỉ hành trình cần nhìn lướt |
| Không có Dynamic Island thì bỏ hỗ trợ | Nhiều máy không có Island | Thiết kế Lock Screen |
| Lưu toàn bộ address/phone trong ContentState | Lộ lockscreen/push payload | Data minimization |
| Dùng device APNs token thay activity token | Target/update sai | `activity.pushTokenUpdates` |
| Đọc push token ngay sau request | Token được cấp async | Lắng nghe token stream |
| Không xử lý token rotation | Remote updates mất | Replace server mapping |
| Gửi APNs update không có topic liveactivity | Provider reject | APNs headers đúng |
| Dùng custom JSON Date encoding | ActivityKit không giải mã đúng | Default state decoding |
| Push mọi tọa độ GPS từng giây | Tốn pin/quota/riêng tư | Gửi milestone/ETA meaningful |
| Không dùng `staleDate` | UI giữ “đang đến” quá cũ | Stale labeling + fallback |
| End Activity không kèm final content | Lock Screen có thể giữ “đang giao” | End với DELIVERED/CANCELLED |
| Dùng broadcast channel cho đơn riêng tư | Rủi ro lộ dữ liệu | Per-activity token scoped owner |
| Gửi duplicate event với timestamp mới | Old state có thể đè final | Stable revision/event timestamps |
| Render trực tiếp từ FCM callback | Out-of-order, cross-account | Repository reducer/transaction |
| Cấp 1 notificationIntId cho mọi đơn | Đơn ghi đè nhau | Stable per-order mapping |
| Mỗi revision tạo notification ID mới | Spam và grouping sai | notify cùng ID |
| API36 ProgressStyle trên API34 | Crash/không có API | Runtime branch |
| Style ProgressStyle đồng nghĩa promoted | Thực tế promotion có điều kiện | Check permission/settings/criteria |
| Dùng setColorized(true) cho promoted | Vi phạm criteria của Live Updates | Không colorized |
| Tạo custom RemoteViews cho promoted | Không được promotion | Standard supported style |
| Dùng ProgressStyle cho kiện hàng 3 ngày | Không ongoing time-sensitive | Standard notification/in-app |
| User dismiss nhưng tự repost ngay | Phớt lờ user control | Respect dismissal |
| `POST_PROMOTED_NOTIFICATIONS` bỏ qua normal permission | User vẫn có quyền tắt alert | Separate permissions and channels |
| FGS luôn bật để giữ notification | Hao pin/OS restrictions | Chỉ FGS cho tác vụ hợp lệ |
| User B thấy content của A | Lộ dữ liệu private | Logout cleanup + auth guard |
| Deep link chứa token | Rủi ro credential leak | Opaque ID + backend authorization |
| Tỷ lệ APNs accepted gọi là display rate | Sai mẫu số | Telemetry evidence phân tầng |
| Unit test fake được gọi device QA PASS | Chưa kiểm OS/device | Chạy device tests riêng |

## 53. Checklist phát triển và phát hành

### Domain/backend

- [ ] Có `deliveryId`, owner scope, server revision và terminal state rõ ràng.
- [ ] Các transitions/ETA corrections có revision hợp lệ, không tự suy từ clock.
- [ ] Duplicate/out-of-order/gap events có reducer và reconciliation.
- [ ] Backend status được lưu durable trước khi phát events.
- [ ] Đơn DELIVERY_FAILED có retry/terminal semantics cụ thể.
- [ ] APNs/FCM send attempts không bị coi là user-visible acknowledgment.
- [ ] Có in-app order detail/inbox là nguồn truy cập thay thế.
- [ ] Deep link fetch kiểm auth/authorization.

### iOS

- [ ] Deployment target/ActivityKit API availability đúng.
- [ ] `NSSupportsLiveActivities` và Widget Extension cấu hình hợp lệ.
- [ ] Lock Screen UI rõ, Dynamic Island chỉ là tùy chọn thiết bị.
- [ ] `ActivityAttributes` static/dynamic thiết kế và `ContentState` Codable nhất quán.
- [ ] Content nhỏ, không có PII/secrets/địa chỉ chi tiết.
- [ ] Request/Update/End theo server revision và ownership.
- [ ] `staleDate` có thời hạn phù hợp, `context.isStale` có trạng thái fallback.
- [ ] Kết thúc có final content, dismissal policy đúng privacy/UX.
- [ ] Activity-specific push tokens lắng nghe async và quản lý rotation.
- [ ] APNs `liveactivity` topic/type/priority/timestamp/event/content-state đúng.
- [ ] Phân biệt push-to-start/broadcast/frequent theo version và use case.
- [ ] Nhiều activities có owner/relevance/limits rõ.
- [ ] Test ActivityKit bị tắt, token chưa có, app offline/terminated.
- [ ] Check VoiceOver, StandBy/Lock Screen/Dynamic Type.

### Android

- [ ] Android 8+ channel tạo trước post; user settings được tôn trọng.
- [ ] Android 13+ POST_NOTIFICATIONS được xin trong ngữ cảnh hợp lệ.
- [ ] Dùng stable notification ID per order/account.
- [ ] setOnlyAlertOnce và update same ID để giảm alert fatigue.
- [ ] `setProgress` mô tả milestones đúng, không hứa % thời gian.
- [ ] Android <36 có NotificationCompat fallback.
- [ ] Android 16 ProgressStyle dùng segments/points đúng API/units.
- [ ] Live Updates promotion là lựa chọn riêng, có permission và criteria.
- [ ] `canPostPromotedNotifications`/user settings được xét đúng.
- [ ] Không dùng custom RemoteViews/colorized/group summary khi cần promotion.
- [ ] Không ép repost sau user dismiss/demote.
- [ ] Không giữ FGS nếu chỉ cần cập nhật status đơn.
- [ ] Handle FCM legacy/V2, Doze, notification posting constraints.
- [ ] Test TalkBack, notification tap/cold start và privacy lockscreen.

### Security, telemetry và QA

- [ ] Logout/account switch end/cancel/redact surface thuộc account cũ.
- [ ] Push/Activity token bảo vệ và gắn đúng account/delivery/installation.
- [ ] Không log raw tokens, PII, GPS, door code hoặc sensitive push payload.
- [ ] Có phân biệt server event, provider accepted, OS requested update và tap.
- [ ] Test stale, out-of-order, duplicate, terminal end và delivery_failed retry.
- [ ] Test iOS device với Lock Screen và thiết bị có/không Dynamic Island.
- [ ] Test Android API26/33/36 permission, ProgressStyle và promotion.
- [ ] Test offline/online, Doze, process death, logout và 403 deep link.
- [ ] Test consent/a11y/locale/timezone, font size.
- [ ] Kết quả chưa chạy ghi **NOT RUN**, không khẳng định production QA đã pass.

## 54. Tài liệu chính thức và nguồn tra cứu

**Lưu ý:** các snippets Swift/Kotlin trong bài là ví dụ kiến trúc/đào tạo, **chưa build/test trên Xcode, Gradle hoặc thiết bị thật của dự án**. SDK/OS thay đổi; nên kiểm API availability với deployment target và phiên bản thư viện thực đang dùng. Một số tài liệu Apple bao gồm chức năng mới/beta; đánh giá theo bản OS phát hành tương ứng.

### Apple — ActivityKit, WidgetKit và APNs

- [Apple — Displaying live data with Live Activities](https://developer.apple.com/documentation/activitykit/displaying-live-data-with-live-activities): ActivityAttributes, ActivityConfiguration, Dynamic Island, staleDate, start/update/end và dismissal.
- [Apple — Starting and updating Live Activities with push notifications](https://developer.apple.com/documentation/activitykit/starting-and-updating-live-activities-with-activitykit-push-notifications): push tokens, APNs headers, event/update/end, timestamp, high frequency, channels.
- [Apple — ActivityKit](https://developer.apple.com/documentation/activitykit): framework overview, lifecycle và constraints.
- [Apple — ActivityAuthorizationInfo](https://developer.apple.com/documentation/activitykit/activityauthorizationinfo): `areActivitiesEnabled`, frequent pushes settings.
- [Apple — ActivityAttributes](https://developer.apple.com/documentation/activitykit/activityattributes): static attributes và ContentState.
- [Apple — ActivityContent](https://developer.apple.com/documentation/activitykit/activitycontent): state/staleDate/relevance.
- [Apple — Activity.update](https://developer.apple.com/documentation/activitykit/activity/update(_:)): local update.
- [Apple — Activity.end](https://developer.apple.com/documentation/activitykit/activity/end(_:dismissalpolicy:)): final content và dismiss.
- [Apple — WidgetKit ActivityConfiguration](https://developer.apple.com/documentation/widgetkit/activityconfiguration): Lock Screen/Dynamic Island layout.
- [Apple — Human Interface Guidelines, Live Activities](https://developer.apple.com/design/human-interface-guidelines/live-activities): privacy, visibility, glanceable text, interaction và design.
- [Apple — Setting up a remote notification server](https://developer.apple.com/documentation/usernotifications/setting-up-a-remote-notification-server): APNs auth/topic/device token basics.
- [Apple — Push Notifications Console](https://developer.apple.com/notifications/push-notifications-console/): thử push và diagnostics theo môi trường.

### Android — tiến trình, ProgressStyle và Live Updates

- [Android Developers — Create live update notifications](https://developer.android.com/develop/ui/views/notifications/live-update): promoted Live Updates, permission, criteria, user control/demotion; cập nhật 2026-12-09.
- [Android Developers — Progress-centric notifications](https://developer.android.com/about/versions/16/features/progress-centric-notifications): Android 16 use cases và ProgressStyle milestones/segments.
- [Android API — Notification.ProgressStyle](https://developer.android.com/reference/android/app/Notification.ProgressStyle): API36, segments/points, progress tracker và limitations.
- [Android — Create a notification](https://developer.android.com/develop/ui/compose/notifications/create-notification): update same notification ID, rate limits, onlyAlertOnce.
- [AndroidX — NotificationCompat.Builder](https://developer.android.com/reference/androidx/core/app/NotificationCompat.Builder): setProgress, setOngoing, setOnlyAlertOnce, setRequestPromotedOngoing.
- [Android Developers — Notification channels](https://developer.android.com/develop/ui/views/notifications/channels): channel importance/user control.
- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission): Android 13+ POST_NOTIFICATIONS.
- [Android API — NotificationManager](https://developer.android.com/reference/android/app/NotificationManager): getActiveNotifications, channel/settings, promoted checks.
- [Android Developers — Foreground services](https://developer.android.com/develop/background-work/services/fgs): types/permissions/limits.
- [Android Developers — Background tasks](https://developer.android.com/develop/background-work/background-tasks): choosing correct execution API.
- [Firebase — Receive messages in Android apps](https://firebase.google.com/docs/cloud-messaging/android/receive-messages): notification vs data payload and callback paths.
- [Firebase — Understand FCM message delivery](https://firebase.google.com/docs/cloud-messaging/understand-delivery): accepted vs delivered/analytics limitations.

### Bảo mật, UX và kiểm thử

- [OWASP MASVS](https://mas.owasp.org/MASVS/): dữ liệu nhạy cảm, quyền truy cập, privacy.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): mobile test methodology.
- [Apple — Accessibility](https://developer.apple.com/accessibility/): VoiceOver/Dynamic Type.
- [Android — Accessibility](https://developer.android.com/guide/topics/ui/accessibility): TalkBack/status labels.

## 55. Kết luận

**Live Activity và notification tiến trình không phải cơ chế xác nhận giao hàng: chúng là hai cách trình bày ngắn gọn một trạng thái đơn do backend xác nhận.** Một trải nghiệm tốt cập nhật đúng chặng, đúng thời điểm có bằng chứng, đủ mới và được phép hiển thị — không tự tạo phần trăm/quãng đường hoặc ETA chắc chắn.

Những nguyên tắc quan trọng:

1. **Backend có quyền quyết định trạng thái**: `DELIVERED` phải có revision/receipt hợp lệ, không đến từ animation/progress.
2. **Milestones khác thời gian**: chặng 3/4 không đồng nghĩa 75% thời gian hoặc xác suất giao xong.
3. **ETA có nguồn và độ mới**: khi stale/mất mạng, nói rõ thông tin có thể cũ.
4. **iOS ActivityKit**: tách Attributes/ContentState, WidgetKit Lock Screen/Dynamic Island, start/update/end có final content, remote APNs liveactivity push token và staleDate.
5. **Android compatibility**: `NotificationCompat` + channel + POST_NOTIFICATIONS + stable ID + setOnlyAlertOnce.
6. **Android 16 nâng cao**: `ProgressStyle` có points/segments; promoted Live Updates là quyền/policy/cấu trúc riêng, không tự động có status chip.
7. **Cập nhật thứ tự an toàn**: giữ revision, loại duplicates/late events, reconcile gaps và không hồi sinh terminal state.
8. **Quyền riêng tư và ownership**: không để người dùng B nhìn thấy đơn A trên lockscreen hay từ deep link.
9. **Không giữ app chạy nền chỉ để vẽ UI**: thiết kế push, OS opportunity và fallback in-app.
10. **Kiểm chứng đúng loại evidence**: provider accepted không chứng minh OS displayed; test trên thiết bị thật và ghi UNKNOWN/NOT RUN khi thiếu bằng chứng.

Trên iOS, **ActivityKit/WidgetKit** cung cấp trải nghiệm theo dõi đơn được cập nhật từ app hoặc APNs. Trên Android, **NotificationCompat/Notification.ProgressStyle** cho một bề mặt tiến trình cùng tính năng promoted Live Updates theo điều kiện. Khi hai đường hiển thị cùng dựa vào **một mô hình nghiệp vụ có revision, stale deadline, terminal acknowledgement và kiểm soát tài khoản**, người dùng nhận được **tiến độ giao hàng dễ hiểu, đúng trạng thái và đáng tin cậy ngay cả khi nền tảng, quyền và kết nối không giống nhau**.
