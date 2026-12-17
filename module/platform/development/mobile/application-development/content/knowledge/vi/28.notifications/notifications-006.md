# Thiết kế payload tối thiểu và tránh đưa dữ liệu nhạy cảm vào nội dung

## 1. Khi thông báo trở thành một bản sao dữ liệu riêng tư

Một kỹ thuật viên đang sử dụng ứng dụng **Sổ tay hiện trường** trên Android hoặc iPhone. Báo cáo `REPORT-101` vừa được người quản lý phản hồi. Đội phát triển muốn gửi push notification để người dùng biết cần mở ứng dụng. Một cách làm nhanh là gửi thẳng tên khách hàng, địa chỉ, nội dung nhận xét và đường dẫn ảnh vào `title`, `body` hoặc `data` của push. Thông báo có thể xuất hiện **trên màn khóa**, đồng hồ đeo tay, hệ thống hiển thị trên xe, trung tâm thông báo, notification history, ảnh chụp màn hình hoặc trên một máy mà tài khoản đã đăng xuất.

Vấn đề không chỉ là **kẻ nghe lén kết nối mạng**. Dù kênh đến dịch vụ push có TLS, nội dung gửi cho nhà cung cấp vẫn có thể được xử lý ở các tầng trung gian và được hệ điều hành hiển thị **trước khi app xác thực lại người đang xem**. Ngay cả một thông báo không hiện đầy đủ, metadata như loại sự kiện, thời gian, số lần, người gửi hoặc workspace cũng có thể để lộ thông tin.

Thiết kế an toàn hơn:

> **“Có cập nhật trong Sổ tay hiện trường. Mở ứng dụng để xem.”**

Payload gửi kèm **mã sự kiện mờ** và **phiên bản dữ liệu**, không chứa báo cáo hoặc thông tin nhận dạng. Khi người dùng chủ động mở, ứng dụng **xác thực phiên**, đối chiếu tài khoản/workspace và gọi backend qua HTTPS để lấy nội dung **đang được phép xem**. Địa chỉ, hình ảnh, nhận xét và dữ liệu cá nhân không được xem là “dữ liệu cấu hình thông báo”.

Bài này thuộc chương **Thông báo** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS bằng SDK gốc, làm việc với vòng đời ứng dụng, quyền, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá phương án đa nền tảng khi phù hợp. Chủ đề tập trung vào **hợp đồng payload, quyền riêng tư của bề mặt hiển thị, lấy dữ liệu sau xác thực, quản lý registration, xử lý callback và kiểm thử**. `SPECIAL_NOTE` trong đầu vào được giao rỗng; không có bộ tình huống thực hành riêng từ Prime, vì vậy ví dụ dưới đây là giả định độc lập.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Liệt kê các bề mặt có thể lộ nội dung thông báo: lock screen, previews, companion devices, notification center, logs, analytics và clipboard.
2. Phân biệt **nội dung hiển thị**, **custom data keys**, **routing metadata**, **push registration**, **server content** và **tệp nhạy cảm**.
3. Thiết kế **minimal event-hint payload** theo allowlist, không đưa token đăng nhập, dữ liệu tài chính, sức khỏe, vị trí chính xác, số giấy tờ, nhận xét nội bộ hay nội dung riêng tư vào push.
4. Phân biệt hành vi **FCM notification vs data messages** trên Android và **APNs alert vs background push** trên iOS; không coi data-only hoặc silent push là kênh bí mật hay bảo đảm giao hàng.
5. Cấu hình Android `NotificationCompat`/lockscreen visibility/channel và Apple `UNUserNotificationCenter`/preview policy theo hành vi người dùng.
6. Kiểm tra **authorization khi mở thông báo**, ngăn dữ liệu account A xuất hiện ở B sau logout, token rotation hoặc callback đến muộn.
7. Thiết kế idempotency, TTL, collapse/coalescing, inbox đồng bộ và telemetry tối thiểu để không dùng push làm nguồn dữ liệu duy nhất.
8. Kiểm thử tài khoản đổi, thiết bị khóa, notification permission bị từ chối, ứng dụng bị kill, silent push trễ, nội dung bị thu hồi và hành động thông báo.
9. Viết một bảng payload **nguy hiểm → tối thiểu**, giải thích rõ thông tin nào vẫn có thể gây suy đoán.

### 1.2. Ví dụ chung

| Mã | Ý nghĩa | Giới hạn trong bài |
|---|---|---|
| `A` / `B` | Hai tài khoản thử độc lập, dùng chung một thiết bị trong một số ca. | A có quyền xem `REPORT-101`; B không có quyền. |
| `REPORT-101` | Báo cáo hiện trường riêng tư, có nhận xét/ảnh/địa điểm. | **Không** đưa raw content vào push. |
| `EVT-701` | ID sự kiện opaque/unguessable trên backend. | ID chỉ dùng để fetch event sau xác thực, không phải quyền truy cập. |
| `REV-12` | Revision/order marker của sự kiện. | Không chấp nhận bản cũ ghi đè nội dung mới. |
| `DEV-1` | Một installation đã đăng ký nhận push cho A. | Khi logout phải cập nhật binding và xử lý queued notifications. |

Mọi mã chỉ dùng cho học tập. Một số ví dụ sẽ dùng `type="report_updated"`: loại sự kiện này **cũng có thể nhạy cảm** ở những sản phẩm khác, nên phải được review theo phân loại dữ liệu và khả năng suy diễn.

## 2. Lập threat model cho cả đường gửi lẫn đường hiển thị

### 2.1. Một push đi qua nhiều ranh giới

~~~mermaid
flowchart LR
    SOURCE[Backend: report/private data] --> EVENT[Authorized event & routing policy]
    EVENT --> MIN[Payload allowlist + generic copy]
    MIN --> PROVIDER[FCM / APNs delivery]
    PROVIDER --> OS[Android/iOS notification service]
    OS --> LOCK[Màn khóa / banner / notification center]
    OS --> COMP[Watch / xe / companion device]
    OS --> APP[App callback / tap handler]
    APP --> AUTH[Đối chiếu auth + account + event revision]
    AUTH --> API[Authenticated API fetch]
    API --> DETAIL[UI riêng tư trong app]
    MIN -. Không gửi .-> SECRET[Ảnh, địa chỉ, GPS, token, raw nhận xét]
~~~

Một payload **không cần được giải mã bởi app mới gây lộ thông tin**: hệ điều hành có thể hiển thị `title` và `body` trước khi ứng dụng chạy. Đối với Android, cách FCM/SDK tự hiển thị còn phụ thuộc message type và cấu hình API; không được giả định luôn có cơ hội “lọc body trước khi hiện”.

### 2.2. Các tác nhân và bề mặt cần xét

| Tác nhân/bề mặt | Cách dữ liệu có thể lộ | Biện pháp tương ứng |
|---|---|---|
| Người đứng cạnh khi máy khóa | Banner/Lock Screen hiển thị preview. | Generic title/body, visibility/preview policy, không đưa bí mật vào push. |
| Thiết bị dùng chung | User B thấy thông báo gửi cho A trước khi account binding cập nhật. | Account-scoped registration, logout unbind, clear local delivered notifications, fetch auth. |
| Đồng hồ/xe/màn hình chia sẻ | Preview được hệ thống chuyển tiếp. | Tối thiểu nội dung; không phụ thuộc chỉ một cài đặt khóa màn. |
| Dịch vụ push và hạ tầng xử lý | Payload đi qua FCM/APNs, gateway, observability. | Loại nhạy cảm trước khi gửi; E2EE ở tầng ứng dụng nếu thực sự phải truyền ciphertext. |
| Debug/log/analytics | Full request body hoặc device token bị ghi lại. | Structured codes + ID mờ có retention; secrets redaction. |
| Kẻ cố đoán event ID/deeplink | Dùng opaque ID để gọi API của báo cáo khác. | Server authorization; ID không phải bearer capability. |
| Người dùng đã bị thu hồi quyền | Push được enqueue lúc có quyền nhưng mở khi quyền đã mất. | Kiểm tra quyền **tại thời điểm mở/fetch/action**, không dựa vào quyền lúc enqueue. |
| App extension | Notification Service Extension/Content Extension có thể xử lý content. | Giới hạn dữ liệu, entitlement và storage; review extension path. |

### 2.3. Push không phải một kênh bí mật đầu cuối mặc định

**TLS khi truyền tải** bảo vệ các chặng mạng nhưng không tương đương **end-to-end encryption chỉ người gửi và thiết bị nhận giải mã được**. Nếu hệ thống thật sự phải chuyển nội dung nhạy cảm qua push, cần một thiết kế E2EE có khóa vòng đời/rotation/revocation, storage và preview policy rõ. Với đa số nghiệp vụ báo cáo, **an toàn và đơn giản hơn là không gửi nội dung nhạy cảm trong payload**, chỉ gửi event hint rồi lấy từ API sau xác thực.

### 2.4. Có thể suy ra thông tin từ metadata

“Bạn có **7 yêu cầu khiếu nại y tế**” không chứa tên hoặc hồ sơ nhưng vẫn tiết lộ loại sự kiện. “Bác sĩ đã trả lời” hoặc “Đang ở công trường X” cũng có thể nhạy cảm. `count`, `category`, `thread-id`, `channel-id` và thời điểm gửi cần được xem là metadata có **mức rủi ro tùy ngữ cảnh**; không mặc định “không phải body nên vô hại”.

## 3. Phân loại trường của một thông báo

### 3.1. Các phần khác nhau

| Nhóm | Ví dụ | Ai có thể thấy? | Quy tắc mặc định |
|---|---|---|---|
| **Visible content** | `title`, `body`, subtitle, picture, sound/caption. | Người ở gần, lock screen, companion surfaces. | Chỉ generic content hoặc ít thông tin không nhạy cảm. |
| **Routing hint** | `eventId`, `kind`, `revision`. | Provider, app, logs nếu không redact. | Opaque/non-sensitive allowlist, không dùng làm auth. |
| **Delivery metadata** | TTL, collapse key, priority, APNs headers. | Provider/OS/operational logs. | Giảm nhạy cảm, không nhét user/email vào key. |
| **Registration** | FCM registration/FID hoặc APNs device token và binding. | Push provider/backend. | Bảo vệ theo installation/account; không xem là mật khẩu, không công bố bừa bãi. |
| **Server content** | Báo cáo, địa chỉ, nhận xét, tệp ảnh, tài chính. | Chỉ app/API sau auth phù hợp. | **Không gửi trong push**. |
| **Client-local state** | Badge/inbox count, cached event preview. | App, widgets/OS surfaces tùy thiết kế. | Scope account và xóa khi logout/revoke. |

### 3.2. Phân loại theo mức nhạy cảm

**Tuyệt đối tránh trong push thông thường**: access/refresh tokens, session cookies, API keys, one-time recovery codes, mật khẩu, raw GPS/địa chỉ cá nhân, bệnh án, số tài khoản/giấy tờ, toàn bộ nội dung tin nhắn riêng tư hoặc ảnh nhạy cảm. Không truyền token chỉ vì payload bị giới hạn vài KB.

**Cần privacy review**: tên khách hàng/người gửi, tên tổ chức/workspace, tên dự án mật, số tiền, trạng thái hồ sơ khiếu nại, đếm thông báo theo nhóm nhạy cảm, timestamp, unread counts.

**Có thể dùng theo policy**: chuỗi thông báo chung “Có cập nhật mới”, một mã event random, phiên bản/loại event ở mức được phép, TTL/collapse scope không tiết lộ danh tính. Ngay cả event ID cũng phải tránh chứa `accountId`, email hoặc thông tin có cấu trúc dễ đoán.

### 3.3. Dấu hiệu của payload nguy hiểm

~~~json
{
  "notification": {
    "title": "Khách hàng Nguyễn X phản hồi",
    "body": "Hồ sơ sức khỏe tại số nhà 14, đường Y có vấn đề"
  },
  "data": {
    "reportId": "REPORT-101",
    "latitude": "10.xxxxx",
    "longitude": "106.xxxxx",
    "accessToken": "BEARER_SECRET_NOT_REAL",
    "privateComment": "Toàn bộ nội dung nhận xét..."
  }
}
~~~

Đây là **phản ví dụ** với dữ liệu hư cấu và chuỗi token giả, **không** phải request mẫu để gửi. Sai ở cả ba tầng: hiển thị nội dung riêng tư, đưa vị trí/nhận xét vào metadata và biến token thành dữ liệu push. Đừng tự đánh giá an toàn chỉ vì chuỗi GPS đã được đổi thành dạng `x`; ở app thật không nên chứa các key này trong schema payload.

### 3.4. Ví dụ payload tối thiểu

~~~json
{
  "notification": {
    "title": "Sổ tay hiện trường",
    "body": "Có cập nhật mới. Mở ứng dụng để xem."
  },
  "data": {
    "schema": "1",
    "event_id": "EVT-701",
    "kind": "private_update",
    "revision": "12"
  }
}
~~~

Đây là **mẫu logic ở tầng ứng dụng**, chưa phải request FCM HTTP v1/APNs hoàn chỉnh. `event_id` trong hệ thống thực cần opaque/unguessable, độc lập với authorization. `kind` cũng cần một allowlist chung; nếu “private_update” đã làm lộ một loại hoạt động nhạy cảm trong sản phẩm của bạn, hãy bỏ hoặc làm tổng quát hơn. **Cả visible content lẫn data keys phải được review**.

## 4. Quy tắc thiết kế: push là tín hiệu, dữ liệu lấy sau xác thực

### 4.1. Ba lớp thông tin

~~~text
Lớp 1 — Notification:
  appName/generic message + opaque event ID
  không có report content, sender, location, token

Lớp 2 — Authenticated inbox:
  GET /me/events?since=... qua HTTPS với session hiện tại
  server lọc account/workspace/permissions và sự kiện còn hợp lệ

Lớp 3 — Protected detail:
  GET /reports/{id} sau authorization tại thời điểm mở
  hiển thị thông tin riêng tư khi app có ngữ cảnh/UX phù hợp
~~~

Một push bị mất, trễ, thu hồi hoặc hiển thị trước khi người dùng login **không làm mất dữ liệu nguồn** vì inbox của server mới là authoritative. Không dùng push payload làm bản sao duy nhất của báo cáo hoặc lệnh đổi quyền truy cập.

### 4.2. Luồng tương tác

~~~mermaid
sequenceDiagram
    participant BE as Backend
    participant PUSH as FCM / APNs
    participant OS as Hệ điều hành
    participant APP as Mobile app
    participant AUTH as Authenticated API
    BE->>BE: Tạo EVT-701 khi report đổi
    BE->>BE: Kiểm tra owner/installation preferences
    BE->>PUSH: Generic alert + event_id + revision
    PUSH->>OS: Giao best-effort theo platform
    OS-->>APP: Tap hoặc callback nếu được phép
    APP->>APP: Xác định session/account hiện tại
    APP->>AUTH: GET event hoặc inbox bằng auth hiện tại
    AUTH->>AUTH: Verify owner, permission, revision, expiry
    alt Được phép
        AUTH-->>APP: Metadata và nội dung cho phép
        APP->>APP: Mở màn chi tiết phù hợp
    else Chưa login / hết quyền / đã xóa
        AUTH-->>APP: 401/403/404 hoặc trạng thái tương đương
        APP->>APP: Login / thông báo không còn quyền
    end
~~~

### 4.3. Quy tắc chống “push ID là mật khẩu”

Một mã `EVT-701` dù đủ ngẫu nhiên vẫn chỉ là **định danh/selector**, không phải bearer token cho phép fetch. Backend cần lấy user từ auth session, kiểm tra tenant/workspace/report membership, record visibility, revocation và policy. Nếu A gửi event ID cho B, B vẫn phải bị từ chối truy cập.

### 4.4. Khi đã login nhưng dữ liệu vẫn chưa chắc được xem

User có thể đã đổi tài khoản, role bị thu hồi, báo cáo chuyển sang workspace khác hoặc event đã bị xóa. **Không hiển thị snapshot lấy từ push** khi API trả 403/404. Có thể hiện “Nội dung không còn khả dụng hoặc bạn không có quyền xem” thay vì tiết lộ tên/loại hồ sơ.

## 5. Quy định mục đích từng trường bằng allowlist

### 5.1. Schema ở dạng policy

| Key | Kiểu | Bắt buộc? | Validation | Vì sao cần? |
|---|---|---|---|---|
| `schema` | String phiên bản. | Có. | Chỉ hỗ trợ phiên bản xác định. | Xử lý nâng cấp app/payload. |
| `event_id` | Opaque ID. | Có với routing. | Kiểu, độ dài, bảng chữ hợp lệ; không phải URL tự do. | Fetch event sau login. |
| `kind` | Enum an toàn. | Có thể. | Allowlist như `private_update`. | Định hướng màn/inbox mà không lộ business detail. |
| `revision` | String/number có contract. | Có thể. | So sánh phiên bản; không tự tăng từ client. | Không để stale event ghi đè UI. |
| `title_key` / `body_key` | Localized generic key. | Có thể. | Whitelist templates đã review. | Tránh nội dung user-controlled. |
| `sent_at` | Thời gian nếu thật cần. | Có thể. | UTC/cấp tin cậy, không dùng cho auth. | Debug độ trễ hoặc expiry. |

Không có `report_body`, `report_title`, `recipient_email`, `lat_lon`, `patient_name`, `session_token`, `html`, `deep_link_url` hay `download_url` trong allowlist mặc định. `event_id` và `revision` không mang quyền, không được dùng như bằng chứng “server đã xử lý xong”.

### 5.2. Không nhồi nội dung vào key khác

Đôi khi team xóa `body` nhưng lại đặt `thread_id = "Nguyễn X - bệnh án - ... "`, hoặc `collapse_key = user-email`. Đây vẫn là lộ dữ liệu qua metadata. Khi review, kiểm tra **từng key, tên field, giá trị, notification headers, analytics labels và log contexts**, không chỉ hai trường `title`/`body`.

### 5.3. Validation trên server và client

Server có thể tạo payload từ một DTO chỉ cho phép field đã duyệt; client vẫn phải kiểm tra schema/enum/ID và không gọi URL hoặc thao tác quyền từ push tùy ý. Khi client nhận key lạ hoặc loại sự kiện không hỗ trợ, **bỏ qua phần không tin cậy và đồng bộ inbox bằng API** thay vì parse thành deep link tự do.

### 5.4. Một hệ quả không thể bỏ qua

**Payload tối thiểu không tự bảo vệ nội dung sau khi app tải về.** Repository/SQLite cache, widget, screenshot, app switcher preview, media notification và log sau fetch vẫn cần bảo vệ. Bài đang tối ưu ranh giới push và lockscreen, không thay toàn bộ privacy architecture.

## 6. Phía server: từ business event đến thông báo cho đúng installation

### 6.1. Server quyết định đối tượng nhận, không phải client payload

Khi `REPORT-101` có cập nhật, backend nên:

1. Ghi thay đổi và một **event ID ổn định** vào event/inbox store theo transaction/outbox phù hợp.
2. Xác định **những user còn quyền** nhận loại sự kiện này tại thời điểm xử lý.
3. Lấy danh sách **installations đã đăng ký với đúng user/account/workspace**, có trạng thái active/consent và notification preferences phù hợp.
4. Chọn **template đã privacy-review** và tạo minimal payload từ allowlist.
5. Chọn TTL, collapse/group/priority theo mức quan trọng và rủi ro, tránh spam.
6. Gửi qua FCM/APNs bằng credential server có scope phù hợp, ghi event-level outcome **không chứa token hoặc business text** trong log phổ thông.
7. Khi send bị từ chối vì registration invalid/stale, cập nhật registration store và chờ client đăng ký lại; không lấy token của một user khác làm fallback.

Một hệ thống dùng **transactional outbox** giúp tránh trường hợp thay đổi report đã commit nhưng sự kiện push bị mất khi backend crash. Tuy vậy push vẫn **best-effort**, nên authenticated inbox/API có thể sync độc lập.

### 6.2. Registration schema ví dụ

~~~text
PushInstallation:
  installationId: opaque scoped ID
  platform: ANDROID_FCM | IOS_APNS | IOS_FCM_BRIDGE
  providerAddressRef: encrypted/protected token or identifier
  ownerAccountId: A
  accountBindingGeneration: 15
  status: active | disabled | unbound
  preferencesVersion: 3
  lastSeenAt: UTC instant
  lastConfirmedAuthAt: UTC instant
~~~

Đây là **mô hình logic**, không phải một chuẩn FCM/APNs duy nhất. Provider registration/token có thể thay đổi theo SDK và nền tảng; **đừng hardcode account email trong token hoặc dùng push address làm danh tính người dùng**. Việc token bị lộ không trực tiếp chứng minh có quyền gọi API, nhưng vẫn có thể bị dùng để target/đo dấu vết thiết bị nếu các credentials khác bị lạm dụng; bảo vệ truy cập, retention và log.

### 6.3. Tại sao token binding quan trọng?

Ví dụ:

~~~text
t0  Device DEV-1 login account A, registration R thuộc A.
t1  Backend enqueue push cho A.
t2  A logout, B login trên DEV-1.
t3  Push của A tới trễ.
t4  Nếu OS tự hiển thị nội dung riêng tư → B có thể đọc.
t5  Nếu B tap và app tin event_id là quyền → leak sâu hơn.
~~~

Giảm rủi ro bằng **generic copy**, **unbind account A trên server**, clear local delivered/pending notifications trong phạm vi có thể, không cho B fetch event A, và **account/generation guard** khi xử lý callback. Không hứa đã thu hồi được một payload đã được APNs/FCM nhận và OS đang giữ; thiết kế nội dung ban đầu phải an toàn ngay cả khi thu hồi trễ.

### 6.4. Event-driven push khác dữ liệu đồng bộ

Push có thể là “event đã thay đổi”, không chứa toàn bộ state. Mở app phải gọi `GET /me/notifications` hoặc `GET /events/{eventId}` theo API có auth, so sánh revision và sync những gì còn thiếu. Nếu push không đến hoặc bị collapse, authenticated inbox vẫn hiển thị đúng các sự kiện cần xem.

## 7. FCM trên Android: notification messages và data messages

### 7.1. Hai kiểu thông dụng

| Kiểu FCM | Thành phần | Cần hiểu |
|---|---|---|
| **Notification message** | Các trường hiển thị do FCM/OS xử lý, có thể kèm data. | SDK/hệ điều hành có thể hiển thị **trước app** ở background; do đó `title/body` phải safe ngay khi server gửi. |
| **Data message** | Các custom keys app xử lý. | App chủ động decide whether/what to show, nhưng **không bảo đảm được giao chạy đúng lúc**, và data vẫn đi qua push provider. |

**Lưu ý phiên bản:** tài liệu Firebase đã mô tả thêm **`AndroidConfigV2`/`RemoteNotification`**, với điều khiển hiển thị khác mô hình legacy `AndroidConfig`. Vì vậy không lập một bảng routing “FCM lúc foreground luôn callback và không bao giờ tự hiện” áp cho mọi cấu hình. Kiểm tra **API send/SDK đang dùng**, foreground/background behavior và khả năng app silencing trên phiên bản thực; điểm bất biến là **server không gửi dữ liệu nhạy cảm vào payload hiển thị hoặc data**.

### 7.2. Ví dụ FCM HTTP v1 mang generic notification

~~~json
{
  "message": {
    "token": "DEVICE_REGISTRATION_TOKEN_PLACEHOLDER",
    "notification": {
      "title": "Sổ tay hiện trường",
      "body": "Có cập nhật mới. Mở ứng dụng để xem."
    },
    "data": {
      "schema": "1",
      "event_id": "EVT-701",
      "kind": "private_update",
      "revision": "12"
    },
    "android": {
      "ttl": "3600s"
    }
  }
}
~~~

Đây là mẫu minh họa **FCM HTTP v1** truyền thống: token placeholder không gửi thật, credentials phải do backend quản lý. Kiểm tra SDK/API hiện hành trước khi copy vì Firebase có các phiên bản cấu hình khác nhau, như `AndroidConfigV2`. TTL 3600 giây là **giả định một giờ** cho một lời nhắc không khẩn cấp, không mặc định hợp với mọi loại sự kiện. TTL quyết định khoảng thời gian nhà cung cấp có thể cố giao, **không** phải TTL bảo mật cho nội dung đã hiển thị hoặc đã lưu ở app.

### 7.3. Data-only có thật sự riêng tư hơn?

~~~json
{
  "message": {
    "token": "DEVICE_REGISTRATION_TOKEN_PLACEHOLDER",
    "data": {
      "schema": "1",
      "event_id": "EVT-701",
      "kind": "private_update",
      "revision": "12"
    },
    "android": {
      "ttl": "3600s"
    }
  }
}
~~~

Vì không có `notification.title/body`, app có thể chủ động render generic local notification sau khi nhận. Nhưng **data-only không mã hóa đầu cuối tự động**, không bảo đảm callback luôn chạy ở mọi state và không thích hợp làm nguồn dữ liệu duy nhất. Một số trường hợp Doze/standby, thông báo bị trì hoãn, throttling hoặc process state không có cơ hội xử lý. Không gửi secret qua `data` chỉ vì người dùng không thấy nó ngay.

### 7.4. Tránh reserved keys và giá trị lớn

FCM giới hạn kích thước payload và có các từ khóa hệ thống/keys dành riêng; không đưa full JSON report, file, ảnh Base64 hoặc signed URL vào push. Với FCM hiện đại, các ví dụ thường có giới hạn khoảng **4096 bytes** cho payload thông thường; giới hạn thực tế và cách tính cần đối chiếu đúng API/send path. **Kích thước nhỏ không phải tiêu chí đủ của bảo mật:** dù 20 bytes chứa OTP, token hoặc địa chỉ chính xác vẫn là dữ liệu nhạy cảm.

### 7.5. Auto-render ở background là lý do phải giảm content trước khi gửi

Với mô hình FCM legacy Android notification message, khi app ở background, FCM thường chuyển phần notification vào system tray. Nếu message có cả `notification` và `data`, phần data có thể được chuyển đến app lúc người dùng tap. Không thể dựa vào `FirebaseMessagingService.onMessageReceived` để sửa một body nhạy cảm **trước khi OS hiển thị** trong mọi cấu hình. **Privacy phải bắt đầu ở server template.**

## 8. APNs trên iOS: alert payload và background update khác nhau

### 8.1. Mẫu APNs alert tối thiểu

~~~json
{
  "aps": {
    "alert": {
      "title": "Sổ tay hiện trường",
      "body": "Có cập nhật mới. Mở ứng dụng để xem."
    },
    "sound": "default",
    "thread-id": "generic-updates"
  },
  "schema": "1",
  "event_id": "EVT-701",
  "kind": "private_update",
  "revision": "12"
}
~~~

Đây là **body payload APNs**; request HTTP/2 gửi tới APNs còn có topic/device token và headers phù hợp, ví dụ `apns-push-type: alert`; priority/expiration/collapse theo chính sách. `aps` chỉ chứa các key Apple định nghĩa, custom data đặt **ngang hàng `aps`**. Giá trị `thread-id = generic-updates` không tiết lộ tên khách hàng; với một workspace mật, đừng dùng tên workspace làm thread-id.

### 8.2. Background push không hiển thị

~~~json
{
  "aps": {
    "content-available": 1
  },
  "schema": "1",
  "event_id": "EVT-701"
}
~~~

Với silent/background update chuẩn, request dùng header như `apns-push-type: background` và `apns-priority: 5` theo APNs contract phù hợp. **Không kèm `alert`, `badge` hoặc `sound` nếu mục đích là silent background update**. iOS có thể trì hoãn, gộp hoặc bỏ background pushes; chúng **không bảo đảm đánh thức app** hoặc được giao đúng giây, nên không dùng làm cơ chế duy nhất để hoàn thành nghiệp vụ.

### 8.3. Giới hạn kích thước và bảo mật

APNs có giới hạn payload (ví dụ tài liệu Apple mô tả **4 KB** với remote notifications thông thường). Dù được phép thêm custom data, tránh thông tin khách hàng/chi tiết cá nhân trong payload. Apple khuyến nghị nội dung nhạy cảm nếu bắt buộc phải truyền thì phải **được mã hóa phù hợp**, có thể xử lý qua Notification Service Extension ở thiết bị; trong bài này, mặc định vẫn là **gửi ID sự kiện và fetch sau auth**.

### 8.4. `badge` và `category` cũng có thể có thông tin

Badge `13` có thể suy ra lượng công việc; `category = "MEDICAL_RESULT_READY"` có thể tiết lộ loại nghiệp vụ. Nếu nhạy cảm, dùng badge chung/giảm chi tiết hoặc không badge, và category IDs generic đã privacy-review. `thread-id`/collapse-id không chứa email hoặc patient/report name. Không giả định hệ điều hành sẽ luôn ẩn badge khi người dùng khóa máy.

### 8.5. Không nâng priority để vượt OS policy

Alert và background pushes có mức priority khác nhau; đừng gắn high-priority/critical-alert semantics cho mọi sự kiện chỉ để thử đánh thức app. Critical alerts có yêu cầu capability/entitlement và use case riêng. Không dùng push như một cron hẹn đúng giờ; backend inbox và background scheduling phải chịu được push bị mất.

## 9. Backend payload builder theo allowlist

### 9.1. Pseudocode TypeScript không nhận raw text vào template

~~~typescript
type SafeNotificationEvent = {
  eventId: string;
  revision: number;
  kind: "private_update" | "sync_completed";
};

type SafePushData = {
  schema: "1";
  event_id: string;
  kind: SafeNotificationEvent["kind"];
  revision: string;
};

const OPAQUE_ID = /^[A-Za-z0-9_-]{6,64}$/;

function buildSafePushData(
  event: SafeNotificationEvent
): SafePushData {
  if (!OPAQUE_ID.test(event.eventId)) {
    throw new Error("Invalid opaque event ID");
  }
  if (!Number.isSafeInteger(event.revision) ||
      event.revision < 0) {
    throw new Error("Invalid revision");
  }

  return {
    schema: "1",
    event_id: event.eventId,
    kind: event.kind,
    revision: String(event.revision)
  };
}

const GENERIC_TITLE = "Sổ tay hiện trường";
const GENERIC_BODY =
  "Có cập nhật mới. Mở ứng dụng để xem.";
~~~

**Giới hạn ví dụ:** `OPAQUE_ID` chỉ kiểm tra cú pháp, không chứng minh ID khó đoán; backend phải **tạo ID bằng nguồn ngẫu nhiên/định danh thích hợp**. `kind` là union type ở compile time nhưng dữ liệu ngoài vẫn cần runtime validation. Không dùng chuỗi `report.title`, `customer.name`, `comment.text` hay `location.address` để format body của push. Trong production cần FCM/APNs provider adapter, auth/role filter, registration, locale, error handling, logging và rate limit.

### 9.2. Không nhận template tự do từ client

Một endpoint kiểu `POST /send-push {title, body, token}` cho mọi user là nguy hiểm: có thể cho phép chèn nội dung nhạy cảm, gửi spam hoặc target token không được phép. Server nên nhận **business command đã xác thực**, tạo event từ dữ liệu đã được phép, rồi sử dụng **template đã review** và **recipient lookup** theo account. Chỉ service backend có quyền gửi tới APNs/FCM.

### 9.3. Vòng đời event và nội dung

| Bản thể | Vòng đời | Không nên nhầm |
|---|---|---|
| Report revision | Theo chính sách dữ liệu nghiệp vụ. | Không bị push TTL tự xóa. |
| Server notification event | Theo inbox retention/dedupe policy. | Không là snapshot luôn còn quyền. |
| Push provider message | TTL / expiration / collapse theo delivery policy. | Không thay xóa notification đã hiển thị. |
| OS-delivered notification | User settings/OS retention/clear. | App không kiểm soát mọi bản sao/screenshot. |
| Local cached detail | Theo account/auth/privacy retention. | Không tự còn hợp lệ sau logout. |

Một event có thể đã được gửi trước lúc người dùng mất quyền. Khi mở, server vẫn phải kiểm tra **quyền hiện tại** và chỉ trả thông tin đang được phép.

## 10. Android: NotificationChannel, permission và lockscreen visibility

### 10.1. Tên channel cũng không nên tiết lộ bí mật

Android 8.0+ sử dụng notification channels; Android 13+ có runtime permission `POST_NOTIFICATIONS` cho nhiều notification thông thường, với ngoại lệ/quy tắc riêng theo loại. Channel name/description có thể xuất hiện trong Settings, vì vậy dùng “Cập nhật công việc” thay vì “Hồ sơ nhạy cảm của khách hàng X”.

### 10.2. Các mức visibility

| Mức | Ý nghĩa khái quát | Cách chọn |
|---|---|---|
| `VISIBILITY_PUBLIC` | Cho phép nội dung hiển thị cả trên secure lockscreen/screen sharing theo hành vi OS. | Chỉ khi nội dung **thực sự public**, không dùng cho cập nhật riêng tư. |
| `VISIBILITY_PRIVATE` | Ẩn nội dung nhạy cảm trên secure lockscreen, có thể hiển thị phiên bản công khai/generic. | Mức phù hợp với nhiều thông báo riêng tư, cùng public redacted version. |
| `VISIBILITY_SECRET` | Ẩn cả thông báo trên secure lockscreen theo mức OS này. | Với loại sự kiện có mức rủi ro cao, cân nhắc theo UX/policy. |

**Giới hạn:** người dùng và OS có thể có settings riêng cho lockscreen, thiết bị đeo, screen sharing, notification mirroring; app không thể bảo đảm mọi bề mặt đều tuân đúng mong muốn chỉ nhờ một flag. Biện pháp mạnh nhất là **không đặt bí mật vào nội dung ngay từ đầu**.

### 10.3. Public version là bản tóm tắt an toàn

Android `NotificationCompat.Builder.setPublicVersion(...)` có thể dùng một thông báo generic khi nội dung private được ẩn ở màn khóa. Tuy nhiên nếu cả notification chính và public version đều generic, bạn càng tránh được rủi ro do custom OS behavior. Không cho `ticker`, `subText`, `BigTextStyle`, `Person`, messaging style, large icon hoặc image URL chứa dữ liệu nhạy cảm trong khi chỉ redacted `setContentText`.

### 10.4. Người dùng tắt notification permission không làm mất sự kiện

Nếu app không được phép hiển thị thông báo, **server inbox vẫn là nguồn sự thật**. Không dùng thông báo đã hiển thị làm dấu xác nhận nghiệp vụ. Khi user mở app, sync events theo cursor/revision và hiển thị inbox trong app. Không ép user bật notifications mới cho phép xem hoặc xóa báo cáo họ có quyền.

## 11. Android: xử lý minimal event và dựng thông báo generic

### 11.1. Ví dụ Kotlin nhận FCM data message

~~~kotlin
import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

private const val PRIVATE_UPDATES_CHANNEL = "private_updates"
private val SAFE_EVENT_ID = Regex("^[A-Za-z0-9_-]{6,64}$")

class SafeEventMessagingService : FirebaseMessagingService() {
    override fun onMessageReceived(message: RemoteMessage) {
        val data = message.data
        if (data["schema"] != "1") return
        val eventId = data["event_id"] ?: return
        if (!SAFE_EVENT_ID.matches(eventId)) return
        if (data["kind"] != "private_update") return

        // Tuyệt đối không fetch detail/hiển thị raw payload ở đây.
        showGenericNotification(eventId)
        // Nếu cần sync inbox bền: enqueue WorkManager
        // bằng opaque event ID và kiểm tra auth trong Worker.
    }

    private fun showGenericNotification(eventId: String) {
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.POST_NOTIFICATIONS
            ) != PackageManager.PERMISSION_GRANTED
        ) return

        if (Build.VERSION.SDK_INT >= 26) {
            val channel = NotificationChannel(
                PRIVATE_UPDATES_CHANNEL,
                "Cập nhật công việc",
                NotificationManager.IMPORTANCE_DEFAULT
            )
            getSystemService(NotificationManager::class.java)
                .createNotificationChannel(channel)
        }

        val intent = Intent(this, MainActivity::class.java).apply {
            putExtra("push_event_id", eventId)
            addFlags(
                Intent.FLAG_ACTIVITY_CLEAR_TOP or
                Intent.FLAG_ACTIVITY_SINGLE_TOP
            )
        }
        val openIntent = PendingIntent.getActivity(
            this,
            eventId.hashCode(), // Demo: production nên quản lý ID tránh collision.
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or
                PendingIntent.FLAG_IMMUTABLE
        )

        val publicVersion = NotificationCompat.Builder(
            this,
            PRIVATE_UPDATES_CHANNEL
        )
            .setSmallIcon(R.drawable.ic_stat_update)
            .setContentTitle("Sổ tay hiện trường")
            .setContentText("Có cập nhật mới.")
            .build()

        val notification = NotificationCompat.Builder(
            this,
            PRIVATE_UPDATES_CHANNEL
        )
            .setSmallIcon(R.drawable.ic_stat_update)
            .setContentTitle("Sổ tay hiện trường")
            .setContentText("Có cập nhật mới. Mở ứng dụng để xem.")
            .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
            .setPublicVersion(publicVersion)
            .setContentIntent(openIntent)
            .setAutoCancel(true)
            .build()

        NotificationManagerCompat.from(this).notify(
            eventId.hashCode(),
            notification
        )
    }
}
~~~

**Ví dụ này chưa phải project biên dịch hoàn chỉnh:** `MainActivity`, `R.drawable.ic_stat_update`, FCM dependencies/manifest, channel policy và runtime permission request flow phải được tích hợp trong app. `eventId.hashCode()` có thể **collision**, nên production nên quản lý mapping/request code và notification ID ổn định theo operation hoặc dùng scheme phù hợp. `PendingIntent.FLAG_IMMUTABLE` giúp hạn chế sửa intent bởi bên ngoài; nó **không biến ID thành quyền**. Đừng gọi API lấy nội dung riêng tư ngay trong `onMessageReceived` rồi đặt vào notification trước login.

### 11.2. Khi người dùng tap

`MainActivity` đọc `push_event_id`, kiểm tra cú pháp, định tuyến tới một **AuthGate** và repository `getEvent(eventId, currentAccount)`; nếu chưa đăng nhập, lưu pending navigation dưới dạng ID mờ rồi login, sau đó **fetch theo tài khoản vừa được xác thực**. Nếu server trả 403/404, hiển thị trạng thái không khả dụng, không đưa content cũ từ notification extras lên UI.

**Đừng xử lý mã event như URL tuỳ ý hoặc tự tin chỉ vì intent đến từ launcher.** Android deep links/intents có thể đến từ các nguồn khác; server authorization vẫn là nguồn quyết định.

### 11.3. Dùng đúng thời gian thực thi callback

`FirebaseMessagingService.onMessageReceived` có thời gian xử lý hữu hạn, chịu hạn chế nền tảng. Không tải cả báo cáo/ảnh lớn hoặc mở công việc lâu trong callback; dùng **repository và WorkManager** cho tác vụ cần bền, với điều kiện pin/mạng phù hợp. Khi cần hiển thị ngay thông báo generic, tránh network dependency gây chậm hoặc lỗi. Với FCM notification auto-render, toàn bộ copy phải được xử lý an toàn từ server như phần trước.

## 12. Android: những trường hiển thị và quyền riêng tư thường bị bỏ sót

### 12.1. Notification style có thể làm lộ nội dung thứ hai

Thông báo Android có thể có `BigTextStyle`, `InboxStyle`, `MessagingStyle`, `Person`, `subText`, progress, large icon, shortcut, bubble và action. Đội phát triển đôi khi đã redacted `contentText` nhưng lại đưa nội dung báo cáo vào `bigText` hoặc đặt tên khách hàng vào `Person`. Quy tắc **tất cả trường của notification phải qua allowlist**; trường không dùng nên **không đặt**, thay vì điền raw text rồi hy vọng OS ẩn.

### 12.2. NotificationChannel và quyền người dùng

- Channel ID thường có vòng đời dài; không tạo một channel mới cho từng khách hàng hoặc báo cáo riêng tư.
- Tên/description của channel không chứa nội dung nhạy cảm vì người dùng có thể xem trong hệ thống Settings.
- Mức importance do app đề xuất nhưng user/OS có thể điều chỉnh sau khi tạo. Không spam bằng cách tạo channel mới để “vượt” lựa chọn của user.
- Android 13+ cần xem trạng thái `POST_NOTIFICATIONS` với những thông báo áp dụng; FGS/exception behavior khác theo OS, không suy chung.
- Cho user chỉnh loại thông báo ở app settings mà vẫn xem được inbox khi tắt push.

### 12.3. Notification history, Quick Settings và companion devices

Một thông báo có thể lưu lại trên thiết bị/lịch sử hoặc được mirror tới đồng hồ. `setAutoCancel(true)` chỉ nói notification được hủy khi người dùng tap theo cơ chế tương ứng, **không bảo đảm mọi bản đã mirror/screenshot/log đều biến mất**. Việc app gọi cancel sau logout giúp giảm rủi ro tiếp tục hiển thị, nhưng không thể thay việc **không gửi chi tiết nhạy cảm từ đầu**.

### 12.4. Notification public version và screen sharing

Ở nhiều Android release, visibility quyết định nội dung khi secure lockscreen hoặc screen sharing; mức PRIVATE có thể dùng public version, SECRET hạn chế hiển thị. Tuy nhiên behavior còn chịu user settings, OEM, wearable và OS releases. Test phải quan sát **nội dung thực trên màn** thay vì chỉ assert `notification.visibility == PRIVATE`.

### 12.5. Không chuyển thông báo thành foreground service không có lý do

Một báo cáo có cập nhật không cần tự động mở foreground service. Nếu user có transfer hoặc media session ongoing, foreground service notification có contract riêng, vẫn phải generic nếu chứa dữ liệu nhạy cảm. **FCM high priority** không phải giấy phép chạy tác vụ dài, tự mở camera/mic hoặc vượt background restrictions.

## 13. iOS: UNUserNotificationCenter và lựa chọn hiển thị

### 13.1. Hệ thống kiểm soát quyền hiển thị

Trên iOS, ứng dụng dùng `UNUserNotificationCenter` yêu cầu authorization cho alert/sound/badge khi cần, đọc `getNotificationSettings` và tôn trọng người dùng đã tắt notifications, thay đổi preview hoặc Focus. Có trạng thái **provisional authorization** trong những trường hợp API hỗ trợ, với cơ chế hiển thị ít gây gián đoạn hơn. Không tự suy từ một Boolean `notificationsEnabled` rằng banner, lockscreen, badges và sounds đều được phép.

### 13.2. Show Previews và Notification Center

Người dùng có thể chọn **Show Previews: Always / When Unlocked / Never**, phụ thuộc phiên bản/thiết bị và cài đặt. Đây là **lớp lựa chọn người dùng**, không phải lý do gửi raw body. Một preview có thể xuất hiện trên Apple Watch hoặc bề mặt khác với quyền/thói quen hiển thị riêng. **Đừng đặt nội dung chỉ được phép xem trong app vào `aps.alert.body`**, kể cả khi QA device thử đang bật “When Unlocked”.

### 13.3. Tạo local notification generic bằng Swift

~~~swift
import Foundation
import UserNotifications

func scheduleGenericLocalNotice(
    eventId: String
) async throws {
    let pattern = "^[A-Za-z0-9_-]{6,64}$"
    guard eventId.range(
        of: pattern,
        options: .regularExpression
    ) != nil else { return }

    let content = UNMutableNotificationContent()
    content.title = "Sổ tay hiện trường"
    content.body = "Có cập nhật mới. Mở ứng dụng để xem."
    content.userInfo = [
        "schema": "1",
        "event_id": eventId,
        "kind": "private_update"
    ]

    let request = UNNotificationRequest(
        identifier: "event-" + eventId,
        content: content,
        trigger: nil
    )
    try await UNUserNotificationCenter.current().add(request)
}
~~~

Ví dụ tạo **local notification từ app**, không phải APNs sender và không tự thay thế remote push. Việc notification được phép hiển thị phụ thuộc authorization/settings. `eventId` phải là ID đã validated, không phải PII hoặc token; sự kiện có thể đã hết hạn khi người dùng mở. Có thể cần quy tắc dedup/update pending requests và cleanup theo account/feature. Trước khi gọi, app phải quyết định đây có thật là **user-visible notification** được người dùng mong đợi hay chỉ là state refresh.

### 13.4. Xử lý khi tap thông báo

~~~swift
import Foundation
import UserNotifications

@MainActor
protocol EventOpenRouter: AnyObject {
    func openAfterAuthentication(eventId: String) async
}

final class GenericNotificationDelegate: NSObject,
    UNUserNotificationCenterDelegate {

    weak var router: (any EventOpenRouter)?

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        didReceive response: UNNotificationResponse,
        withCompletionHandler completionHandler: @escaping () -> Void
    ) {
        let data = response.notification.request.content.userInfo
        guard let schema = data["schema"] as? String,
              schema == "1",
              let eventId = data["event_id"] as? String,
              eventId.range(
                  of: "^[A-Za-z0-9_-]{6,64}$",
                  options: .regularExpression
              ) != nil else {
            completionHandler()
            return
        }

        Task { @MainActor in
            await router?.openAfterAuthentication(eventId: eventId)
            completionHandler()
        }
    }
}
~~~

Đây là **khung callback học thuật**, cần kiểm tra actor isolation/conformance với Swift concurrency/Xcode/deployment target thực, đăng ký delegate đúng vòng đời, xử lý multiple scenes, router lifetime, timeout và completion handler trong giới hạn OS. Quan trọng: `openAfterAuthentication` **phải** xác thực account và fetch từ backend có quyền trước khi render, **không** hiển thị dữ liệu chỉ dựa vào `userInfo`. Không giữ completion vô hạn nếu có login flow tương tác kéo dài; production cần tách **ghi pending navigation intent (ID mờ) và hoàn thành callback kịp thời**, rồi tiếp tục UX khi app active.

### 13.5. Foreground presentation cũng cần chính sách

App có thể chọn hiển thị banner khi foreground qua `userNotificationCenter(_:willPresent:withCompletionHandler:)` hoặc async delegate equivalents tùy SDK. Nếu user đang xem đúng báo cáo, có thể cập nhật inbox inline và tránh banner lặp. Nếu nội dung đã đổi nhưng user mất quyền, không hiển thị preview từ push. **Không tự nâng interruption level/sound** cho mọi push nhằm ép người dùng chú ý; Focus/Notification Summary và user settings phải được tôn trọng.

## 14. iOS: Notification Service Extension và mã hóa nếu thực sự cần

### 14.1. Extension can thiệp lúc nào?

Với APNs alert có `"mutable-content": 1` và các điều kiện platform tương ứng, **Notification Service Extension (NSE)** có thể nhận thông báo trước khi hiển thị để biến đổi nội dung. NSE thường có giới hạn thời gian/tài nguyên và không bảo đảm luôn thành công. Nếu extension không hoàn thành, OS có thể dùng **nội dung gốc** hoặc fallback. Do đó **nội dung gốc phải an toàn**.

### 14.2. Mẫu payload có fallback generic

~~~json
{
  "aps": {
    "alert": {
      "title": "Sổ tay hiện trường",
      "body": "Có cập nhật mới. Mở ứng dụng để xem."
    },
    "mutable-content": 1
  },
  "schema": "1",
  "event_id": "EVT-701"
}
~~~

NSE **không bắt buộc** với chiến lược event hint/fetch on tap. Nếu app cần E2EE chat previews, thêm ciphertext và key lifecycle theo protocol riêng, chỉ giải mã/hiển thị khi người dùng và chính sách màn khóa cho phép; không đưa plaintext vào APNs fallback. Cần threat model với Keychain access khi máy khóa, app groups, rotation và extension permissions.

### 14.3. Vì sao chỉ “đặt body rỗng rồi decrypt trong extension” chưa đủ?

- Ciphertext vẫn có thể lộ metadata về số lượng/kích thước/thời gian.
- Chìa khóa có thể không truy cập được khi thiết bị khóa hoặc sau reboot chưa First Unlock.
- Extension crash/timeout có thể khiến notification không như kỳ vọng; phải có generic fallback.
- Display sau decrypt trên lockscreen có thể **vẫn làm lộ plaintext** dù chặng vận chuyển E2EE.
- Cần kiểm tra người dùng đã đăng xuất/thu hồi quyền trước khi hiển thị, không chỉ key cũ còn đọc được.

Do đó “E2EE push” là một giải pháp riêng phức tạp; **minimal event hint** thường hợp lý hơn cho ứng dụng báo cáo/kế hoạch công việc.

### 14.4. Notification Content Extension cũng là bề mặt hiển thị

Một custom notification UI có thể hiện biểu đồ, ảnh hoặc chi tiết. Nó phải tuân cùng privacy policy, không fetch dữ liệu nhạy cảm trước xác thực hoặc lưu ảnh tạm không kiểm soát. Sự kiện “Mở rộng thông báo” trên lockscreen **không đồng nghĩa người dùng đã vượt app auth gate**.

## 15. Bảo vệ thao tác deep link/tap: push là dữ liệu không tin cậy

### 15.1. Một ID sự kiện không tự cho phép truy cập

~~~text
Push:
  event_id = EVT-701

User taps:
  → Validate schema + event_id syntax
  → Resolve app account/session
  → Auth gate (login/re-auth khi cần)
  → GET /me/events/EVT-701 với auth
  → Backend kiểm tra tenant/workspace/report access
  → Render detail nếu 2xx và phù hợp revision
  → 401/403/404: nội dung không khả dụng/đăng nhập lại
~~~

Không làm `SELECT report WHERE id = EVT-701` từ local DB rồi render nhạy cảm trước account check. Nếu local cache có dữ liệu A, B login vẫn có thể gặp stale cache; phải phân vùng cache theo owner/tenant và kiểm tra auth state.

### 15.2. Không nhận URL tùy ý từ push

Một field `deep_link_url: "https://untrusted.example/..."` hoặc `intent_action: "DELETE_REPORT"` có thể tạo open redirect, phishing, truy cập unauthorized hoặc hành động destructive. Thay bằng **enum route** và ID mờ. Nếu sản phẩm bắt buộc có URL, chỉ nhận các scheme/hosts/path đã allowlist, kiểm tra auth và xử lý redirect an toàn; không chuyển access token trong URL query string.

### 15.3. “Tap” không đồng nghĩa đồng ý hành động

Tap thường chỉ mở màn. Không tự approve, xóa, chuyển tiền, trả lời khách hàng hoặc thay đổi quyền chỉ vì người dùng chạm notification. Nếu cần quick action, xác thực phù hợp và hiển thị đủ ngữ cảnh trong app trước khi commit. OS callback có thể đến nhiều lần hoặc bị replay nên action cần idempotency và server authorization.

### 15.4. Pending navigation qua login

Nếu app chưa login khi tap:

1. Lưu `eventId`/route dưới dạng **opaque pending navigation intent**, không lưu raw notification body.
2. Đưa user đến login an toàn.
3. Sau khi login, fetch event bằng **account vừa xác thực**, không dùng account gắn vào push như quyền mặc định.
4. Khi server trả không có quyền, hiển thị trạng thái generic, xóa pending intent.
5. Không giữ pending intent quá lâu hoặc qua user switch nếu không còn hợp lệ.

### 15.5. Time-of-check / time-of-use

Event có thể đã được cấp lúc 09:00 nhưng đến 10:00 user bị thu hồi quyền. Auth tại thời điểm gửi không đủ; backend kiểm tra **ở thời điểm fetch/action**. Nếu user đã có cache từ 09:00, client cần cơ chế invalidation/logout protection, không mở lại cached detail khi quyền đã bị thu hồi.

## 16. Notification actions, inline reply và rủi ro màn khóa

### 16.1. Action button có thể làm thay đổi dữ liệu thật

Trên Android, actions thường thông qua `PendingIntent`, có thể dùng `RemoteInput` cho inline reply. iOS có `UNNotificationCategory`/`UNNotificationAction` và tùy chọn như yêu cầu authentication khi xử lý action. Tuy nhiên **xác thực mở khóa thiết bị không đồng nghĩa server đã xác thực account đúng**; mọi action phải qua backend authorization theo phiên bản hiện tại.

### 16.2. Các lựa chọn an toàn

| Tác vụ | Thông báo nên làm gì? | Điều phải tránh |
|---|---|---|
| “Xem báo cáo” | Mở app/auth gate rồi fetch. | Render report body từ push extras. |
| “Đã đọc” | Có thể gửi idempotent mark-read sau auth hợp lệ. | Tin rằng action từ OS là bằng chứng quyền tài khoản. |
| “Phê duyệt” | Mở màn chi tiết, xác minh yêu cầu + xác nhận. | One-tap approval từ lockscreen không kiểm tra. |
| “Trả lời” | Nếu thực sự hỗ trợ inline reply, đánh giá lockscreen/privacy, auth và text retention. | Ghi raw nội dung reply vào push telemetry. |
| “Hủy” | Chỉ áp dụng với operation user sở hữu; xác nhận server state. | Dùng eventId không ký làm bearer capability. |

### 16.3. Nội dung nhập từ hành động có thể nhạy cảm

Văn bản `RemoteInput` hoặc iOS text input action là **user-generated content**, không phải telemetry event. Không in vào `Log.d`/OSLog hoặc analytics, không tự lặp lại toàn bộ trong confirmation notification. Dùng TLS, auth, validation, expiry/idempotency và xóa local temp theo policy.

### 16.4. Quick action khi offline

Nếu app cho phép mark-read/offline reply, phải persist intent dưới **account owner bất biến**, không báo server đã commit. Khi online, server vẫn kiểm tra quyền/phiên bản; nếu người dùng đã logout hoặc report đã bị xóa thì không tự gửi bằng token account mới.

## 17. Đăng xuất, chuyển tài khoản và xoay vòng registration

### 17.1. Quy trình logout đúng

Một logout an toàn nên:

- Đánh dấu **account binding generation** cũ không còn hợp lệ trên backend, unbind installation/token khỏi user A khi điều kiện cho phép.
- Dọn hoặc ẩn **delivered/pending notifications** và cached data thuộc A ở thiết bị, trong phạm vi app có thể kiểm soát.
- Chặn app mở event A nếu B đã login, kể cả push cũ vẫn được OS đưa tới.
- Dừng local worker/queued fetch của A hoặc giữ chúng trong private, owner-bound state theo policy; không tự dùng token B.
- Không gửi tiếp push riêng tư tới một registration vừa được gắn B mà vẫn còn subscription cá nhân của A.
- Khi thiết bị offline, lưu revocation/unbind intent bền và **fail closed** ở app nếu B mở notification A; server cần xử lý race khi reconnect.

Không hứa có thể “thu hồi mọi notification đã thấy trên smartwatch hoặc đã screenshot”. Đó là lý do nội dung phải generic từ đầu.

### 17.2. Token hoặc installation ID có thể thay đổi

Android FCM và các phiên bản SDK có thể dùng registration tokens/installation identifiers với contract mới; iOS APNs có device token riêng và nếu app dùng Firebase iOS còn có ánh xạ FCM↔APNs. Không giả định một chuỗi token tồn tại mãi hoặc được dùng làm app user ID. Cần **đăng ký/làm mới sau login, handle rotation, lưu last seen, remove invalid registrations và privacy retention**.

### 17.3. Server không được suy “token = người dùng”

Một installation có thể đăng nhập nhiều tài khoản theo thời gian. **Token nhận push là địa chỉ delivery**, không phải chứng nhận quyền truy cập report. Binding có account ID + generation + status + timestamps, được xác nhận bằng authenticated API. Không cho client gửi một token và tự yêu cầu server đăng ký vào workspace bất kỳ.

### 17.4. Các sai lầm phổ biến khi dùng topics

Public topics như `news-general` có thể phù hợp để thông báo công khai, nhưng topics tên `patient-123` hoặc `client-A-secret` có thể lộ cấu trúc định danh và khó bảo đảm authorization khi subscription stale. Với dữ liệu cá nhân/tenant kín, ưu tiên **recipient targeting trên backend có auth**; nếu dùng topic/condition, thiết kế enrollment/revocation và không coi việc biết tên topic là quyền đọc.

### 17.5. Deletion và retention của push registrations

Lưu registration chỉ khi có mục đích rõ, cập nhật trạng thái active/stale, xử lý provider errors như invalid/unregistered theo API và loại binding cũ. Registration data có thể được coi là dữ liệu cá nhân/thiết bị tùy jurisdiction; có retention, access control và deletion requests phù hợp. Không giữ logs chứa full registration ID vô hạn.

## 18. Ứng dụng không mở: xử lý push đến muộn và event bị thu hồi

### 18.1. Ba nguồn sự thật khác nhau

~~~text
FCM/APNs:
  có thể giao, gộp, bỏ, trễ, retry theo transport policy.

OS Notification Center:
  có thể hiển thị thông báo dù app chưa chạy.

Backend Inbox:
  nguồn sự thật về event nào còn tồn tại và ai còn quyền.
~~~

Không dùng số push đã gửi làm số thông báo chưa đọc chính xác; không dùng delivery receipt như bằng chứng người dùng đã thấy/đọc/đồng ý.

### 18.2. Revision và ordering

Nếu `REV-12` đến trước `REV-11`, app không nên ghi `REV-11` đè lên nội dung mới. Dùng revision/cursor server authoritative, fetch/sync có idempotency và kiểm tra `eventId + account + version`. Nếu event đã bị xóa, bỏ route cũ hoặc chuyển thông báo sang trạng thái không khả dụng. Notification grouping/collapse có thể bỏ bớt các event trung gian; inbox sync giải quyết consistency.

### 18.3. Push TTL không xóa những bản đã hiển thị

Ví dụ TTL 1 giờ có thể khiến push chưa giao bị hết hạn tại provider, nhưng nếu OS đã hiển thị ở phút thứ 20, message có thể còn trong Notification Center/lịch sử cho tới khi user/app/OS dọn theo cơ chế riêng. **Đừng dùng FCM `ttl`/APNs `apns-expiration` làm lời hứa “nội dung nhạy cảm tự xóa sau một giờ”**.

### 18.4. Offline và khóa máy

User tap push khi offline. App có thể hiển thị “Chưa thể tải cập nhật, vui lòng thử lại khi có mạng”, giữ ID mờ và cho retry sau login, không tự render snapshot trong push. Nếu app có encrypted local cache được phép, có thể hiện sau kiểm tra owner/session và policy, nhưng không được coi cached authorization là vô hạn.

### 18.5. Silent push không bảo đảm background processing

iOS `content-available` background push, Android FCM data delivery và OS background jobs đều chịu scheduler/power restrictions. Không yêu cầu push phải giao chính xác đúng thời điểm, không dùng high priority trái mục đích để giữ app chạy. Khi user mở lại, app gọi **authenticated inbox sync** theo cursor để lấp sự kiện đã bỏ lỡ.

### 18.6. Phân biệt “đã gửi” và “đã xem”

Backend `send accepted`, FCM/APNs response, device delivery, OS display, tap, app API fetch và business read receipt là **các mốc riêng**. Nếu sản phẩm có audit “đã đọc”, chỉ ghi khi có hành động/ngữ nghĩa phù hợp và auth, không tự suy từ push send API success. Telemetry cần bảo vệ và minh bạch.

## 19. Localization và nội dung do người dùng tạo

### 19.1. Template cố định an toàn hơn ghép raw text

Đừng viết:

~~~text
title = customerName + " đã phản hồi " + reportTitle
body = commentText.take(120)
~~~

Cắt nội dung còn 120 ký tự **không loại tính nhạy cảm**: 20 ký tự đầu vẫn có thể là bệnh án, số định danh, địa chỉ hoặc nội dung xúc phạm. Thay vào đó, dùng key đã review:

~~~text
templateKey = PRIVATE_UPDATE_GENERIC
vi: "Có cập nhật mới. Mở ứng dụng để xem."
en: "You have a new update. Open the app to view it."
~~~

Không có biến `customerName`, `reportTitle`, `commentText` trong template push. Nếu sản phẩm công khai tin tức/thể thao thì có thể dùng template chi tiết **sau phân loại thật sự public**, không áp vào báo cáo/nhắn tin riêng tư.

### 19.2. Localized keys không được mang bí mật

APNs/FCM có hỗ trợ localization theo cách tương ứng. Trường dạng `title_loc_key`/`loc-key` và các localization arguments có thể được OS xử lý. **Không đặt bí mật trong loc-args** chỉ vì body là một key an toàn; OS vẫn format và hiển thị đối số. Tên resource key cũng không nên mã hóa định danh nghiệp vụ nhạy cảm.

### 19.3. User-generated content và Unicode

Nội dung người dùng nhập có thể có xuống dòng, ký tự điều khiển, emoji, Unicode bidirectional controls hoặc chuỗi dài. Nếu được đưa vào notification, có thể giả mạo nguồn, che mất tên app hoặc gây lộ dữ liệu. Với thông báo riêng tư, tốt nhất là **không dùng UGC trong visible content**. Với nội dung đã được phép hiển thị, cần escaping/length limits theo API và accessibility.

### 19.4. Push copy không tạo cảm giác đáng sợ hoặc gây hiểu lầm

Một thông báo generic vẫn có thể nhấn mạnh điều không đúng như “Tài khoản của bạn có nguy cơ mất dữ liệu” để ép user mở. Nội dung phải hữu ích, cụ thể vừa đủ, không chứa lời hứa sai hoặc gây áp lực. Chỉ đặt `critical`/`timeSensitive` khi đáp ứng chính sách sản phẩm và nền tảng, không dùng để bypass Focus.

### 19.5. Accessibility

“Bạn có cập nhật mới” nên đi cùng tên app rõ ràng và hành động hợp lý. Không dùng emoji/màu/âm báo làm cách duy nhất phân biệt trạng thái. TalkBack/VoiceOver có thể đọc body trên lockscreen nếu người dùng cho phép; **chính accessibility là lý do không đặt thông tin nhạy cảm trong copy**. Khi mở app sau xác thực, cung cấp cấu trúc heading và nội dung đủ ngữ cảnh cho người dùng cần trợ năng.

## 20. Badge, nhóm, collapse và TTL: đừng biến metadata thành hồ sơ

### 20.1. Badge count có thể suy diễn khối lượng công việc

Nếu app hiển thị `badge=1` cho một sự kiện sức khỏe hoặc loại hồ sơ đặc biệt, người khác có thể biết có phát sinh hoạt động. Với ứng dụng công việc, count tổng quát thường ít nhạy cảm hơn counts theo khách hàng, nhưng vẫn cần policy. Cho user tắt badge nếu phù hợp; không đặt count từ dữ liệu user khác trong shared device account switch.

### 20.2. Collapse/coalescing để giảm spam

FCM collapse keys và APNs `apns-collapse-id` có thể giúp thay thế những thông báo chưa giao tương tự, giảm nhiễu. Chọn key **không chứa PII** và **không dùng chung một khóa cho các loại sự kiện không tương đương**.

~~~text
Nên cân nhắc:
  collapse_scope = "generic-private-updates"

Tránh:
  collapse_scope = "customer-Nguyen-Van-X"
  collapse_scope = "medical-record-HN-2026-..."
~~~

Nếu collapse làm mất event trung gian, **backend inbox vẫn giữ danh sách events** và app sync theo cursor. Collapse chỉ tối ưu giao thông báo, không thay commit business data.

### 20.3. Dedupe notification trên client

Mỗi `event_id + owner + revision` có một logic dedupe. Khi FCM/APNs gửi lại hoặc app khởi động lại, không tạo 5 banners cho một sự kiện. Android notification ID và iOS `UNNotificationRequest.identifier` có thể giúp update/cancel, nhưng đảm bảo dedupe business vẫn cần repository. Đừng dùng duy nhất `eventId.hashCode()` khi nguy cơ collision gây override sai thông báo; ví dụ Kotlin trước đó chỉ là demo.

### 20.4. TTL là giao hàng, không phải sự tồn tại của nội dung

| Thuộc tính | Có thể kiểm soát | Không kiểm soát |
|---|---|---|
| FCM `ttl` | Khoảng thời gian cố gắng giao message chưa deliver theo provider. | Notification đã hiển thị, screenshot, server inbox. |
| APNs `apns-expiration` | Expiration policy ở tầng APNs theo header. | Quyền hiện tại của user hoặc xóa dữ liệu sau khi đã xem. |
| Collapse ID | Coalesce/replace một số messages chờ. | Exactly-once delivery, đã đọc của user. |
| Client inbox TTL | Thời hạn lưu events ở local repository theo policy. | Tất cả logs/providers bên ngoài. |
| Business record retention | Sự tồn tại của báo cáo/nội dung. | Không tự bị xóa vì push hết TTL. |

Khi event quá hạn hoặc bị thu hồi, route cũ phải fetch từ backend và xử lý `not available`. **Không** coi `ttl=0` là bí mật tự xóa lập tức trên mọi bề mặt.

### 20.5. Ordering trong multi-device

Thiết bị A có thể nhận REV-12 rồi REV-11; thiết bị B có thể chỉ nhận REV-12. Cả hai vẫn phải có cùng **server-authoritative inbox/detail**, không dựa vào số notification OS đang giữ. Lúc reconnect, sync bằng cursor/version và lọc account/permission.

## 21. Lock screen, đồng hồ và sự hiển thị ngoài app

### 21.1. Ma trận bề mặt quan sát

| Bề mặt | Khả năng nhìn thấy | Mitigation |
|---|---|---|
| Android secure lockscreen | Title/body hoặc public version tùy visibility/settings. | Generic text + PRIVATE/SECRET theo use case. |
| Android notification history | Bản đã hiện có thể nằm trong lịch sử theo OS/user settings. | Không bao giờ đặt bí mật trong visible fields. |
| iPhone lockscreen/Notification Center | Previews phụ thuộc user settings/Focus. | Generic APNs alert, không giả định “When Unlocked” luôn bật. |
| Apple Watch/Android watch | Có thể mirror/chuyển tiếp thông báo. | Bản thân payload phải an toàn cho người ngoài nhìn. |
| CarPlay/Android Auto hoặc hệ thống trên xe | Tùy app/category và chính sách hệ thống. | Không dựa vào app auth để bảo vệ đoạn text OS đọc/hiển thị. |
| Screen sharing/screenshot | Có thể nhìn thấy banner/pop-up. | Giảm thông tin ngay ở server, không chỉ secure window. |
| Widgets/Live Activities | Đường hiển thị khác, data source khác. | Áp privacy review riêng, tránh mirror raw event text. |
| Voice assistive technologies | Nội dung có thể được đọc thành tiếng. | Không đưa bí mật vào copy; labels chung. |

### 21.2. Screen capture protection không phải giải pháp cho push

Một app có thể giảm screenshot của màn nhạy cảm trong một số bối cảnh Android/iOS, nhưng **notification do OS hiển thị** có thể nằm ngoài Activity/view đó. Không dựa vào `FLAG_SECURE` hoặc một overlay blur để bảo vệ FCM/APNs payload đã gửi.

### 21.3. Sản phẩm có thiết bị dùng chung

Thiết kế account switching cần tính cả nhiều OS users/profiles, guest sessions, shared iPad hoặc máy công trường. Nếu account A đã logout, clear notifications A ở những bề mặt app kiểm soát được, nhưng không tuyên bố remote wearable đã xóa tất cả mirror. Một bản thông báo chung giúp tránh lộ nội dung ngay cả khi delivery race xảy ra.

### 21.4. Preview riêng tư theo opt-in?

Có thể cho người dùng **chủ động bật preview chi tiết** trong app settings cho các loại dữ liệu ít nhạy cảm. Tuy nhiên phải xác định compliance và threat model; không biến một checkbox thành giấy phép gửi token/bệnh án/địa chỉ chính xác. Nếu có lựa chọn, kiểm thử cross-account, OS preview settings, wearable và downgrade khi permission thay đổi. Mặc định generic là an toàn hơn.

## 22. Bảo vệ credentials của APNs/FCM và ngăn lạm dụng gửi thông báo

### 22.1. Server-side sender only

Credentials FCM Admin/API access, APNs signing keys và service-account credentials phải nằm ở **backend secret manager/CI secrets được bảo vệ**, không đóng gói trong APK/IPA hoặc đưa vào crash reports. Ứng dụng có thể chứa thông tin cấu hình SDK public theo contract, nhưng **không** được giữ private provider signing key để tự gửi notification tới thiết bị khác.

### 22.2. Authorization trước khi tạo event/recipient

Một người dùng A không được phép tạo push tới user B chỉ bằng việc biết `deviceToken` hoặc `eventId`. Backend xác thực principal, kiểm tra tenant/workspace permissions, loại event được gửi và rate limit. Sender service account cũng có quyền tối thiểu, audit và key rotation.

### 22.3. Rate limit và chống social engineering

Ngay cả generic push cũng có thể gây hại nếu spam hoặc gửi với lời nhắn gây hoảng loạn. Giới hạn số lần thông báo theo user/installation/event, tôn trọng quiet hours/notification preferences và không dùng priority cao khi không có nhu cầu. Rate-limit cần tránh log event IDs/recipient tokens vào các nhãn metric cardinality cao.

### 22.4. Xử lý delivery errors

FCM/APNs có thể trả invalid registration, payload error, rate limit, authentication error hoặc provider outage. Đừng tự suy “notification không hiện = token sai”: có thể user tắt permission, OS trì hoãn, app không foreground, collapse/TTL, focus hoặc network. Ghi **error category** rồi đối chiếu provider response theo API; xóa binding **chỉ khi chắc registration invalid**, không xóa toàn bộ account theo một lỗi 400 có thể do schema.

### 22.5. Provider receipts không là chứng nhận quyền

APNs/FCM có thể chấp nhận message mà OS chưa hiển thị hoặc user không thấy. Và ngược lại, thông báo đã hiện có thể trở nên không còn quyền khi tap. Business authorization vẫn thực hiện ở backend resource endpoint, không dựa vào send receipt.

## 23. Logs, analytics, retention và audit không sao chép bí mật

### 23.1. Event log gọn

~~~text
case_code,platform,event_kind,outcome,elapsed_ms
N01,android,push_enqueue,accepted,34
N02,ios,notification_tap,auth_required,121
N03,android,event_fetch,access_denied,89
N04,ios,registration_unbind,success,47
N05,android,inbox_sync,updated,304
~~~

Tất cả là **log giả lập**, không phải số đo thiết bị thật. Ở production, nên có opaque correlation ID với retention và quyền truy cập rõ, nhưng không ghi email/khách hàng/report title/GPS/token/signed URL/payload/raw comment làm nhãn telemetry. Nếu phải truy vết case support, có cơ chế access-controlled mapping ở backend tách khỏi log phổ thông.

### 23.2. Vì sao logging payload nguy hiểm?

Full FCM/APNs request có thể bao gồm `token`, `title/body`, `data`, và về sau được sao vào:

- API gateway/HTTP debug logs.
- Distributed tracing span attributes.
- Analytics/BI dashboards.
- Crash SDK breadcrumbs.
- Error ticket/chats hoặc ảnh chụp log.
- Provider console A/B testing exports.

Ngay cả khi body hiện chỉ là generic, vẫn **không nên log toàn bộ send request** vì registration data có thể nhạy cảm và policy có thể đổi sau này. Log theo event kind, outcome và correlation ID.

### 23.3. TTL cho logs và event IDs

Đặt retention cho diagnostics phù hợp nhu cầu thật và privacy policy; không giữ bản sao payload vô hạn “để tra cứu”. Nếu logs có user-linked ID, cần access controls và deletion/retention policy tương ứng. Khi user xóa account, cần xem cả registrations/inbox/log-derived data trong phạm vi áp dụng; không mặc định service logs hoàn toàn vô danh.

### 23.4. Chỉ số chất lượng và rủi ro

| Metric | Đo được gì? | Không chứng minh |
|---|---|---|
| `push_send_accepted_rate` | Provider tiếp nhận requests thành công. | User đã nhìn/đọc. |
| `notification_tap_rate` | Một số tap events được ghi nhận. | Người nhận đã xem nội dung khi được phép. |
| `event_fetch_denied_rate` | Tap event bị từ chối do auth/permission. | Mọi denied đều là tấn công; có thể stale notification. |
| `stale_registration_rate` | Tỷ lệ binding không còn hoạt động. | User đã uninstall theo từng trường hợp. |
| `sensitive_field_rejection_count` | Số lần payload builder chặn field không hợp lệ. | Không có dữ liệu nhạy cảm ở các đường khác. |
| `time_to_inbox_sync` | Độ trễ đồng bộ authoritative events. | Push đã được hiển thị đúng thời điểm. |

### 23.5. Test privacy lẫn test chức năng

Một notification hiện đúng thời điểm nhưng có khách hàng/địa chỉ trong `body` là **FAIL về privacy**, dù UX demo nhìn hấp dẫn. Ngược lại, generic push không đến do OS throttling nhưng inbox sync đầy đủ có thể **PASS về correctness**; đánh giá delivery reliability riêng theo điều kiện OS.

## 24. Nguồn sự thật và hành vi khi push bị từ chối hoặc mất

### 24.1. Backend inbox bền hơn transport

~~~mermaid
flowchart TD
    EVENT[Business event / report revision] --> TX[Backend transaction + event store]
    TX --> PUSH[Best-effort FCM/APNs hint]
    TX --> INBOX[Authenticated inbox endpoint]
    PUSH --> SYSTEM[OS may show/delay/drop]
    SYSTEM --> TAP[User tap]
    TAP --> AUTH[Current account authorization]
    AUTH --> INBOX
    OPEN[User opens app without push] --> AUTH
    INBOX --> UI[App inbox/detail after policy checks]
~~~

Không đồng bộ đầy đủ chỉ từ những event IDs đã có push: transport có thể bỏ hoặc collapse messages. Khi app mở trở lại hoặc có cơ hội phù hợp, sync inbox bằng `cursor/sinceRevision` theo backend contract; kết quả phải chính xác kể cả khi cả tuần không nhận push.

### 24.2. Notification permission và business workflow độc lập

User từ chối thông báo vẫn phải truy cập được:

- Danh sách báo cáo đã cập nhật khi mở app.
- Nội dung được phép theo account.
- Lịch sử thông báo trong app nếu sản phẩm hỗ trợ.
- Cài đặt privacy, export/xóa khi có quyền.

Không bắt user bật OS notifications mới được xem thông tin nghiệp vụ hoặc bảo vệ tài khoản.

### 24.3. Cảnh báo quan trọng không nên dựa duy nhất vào push

Nếu ứng dụng có sự kiện an toàn nghiêm trọng hoặc quy trình pháp lý cần thông báo trong thời hạn, phải đánh giá **kênh dự phòng/đảm bảo nhận**, protocol acknowledgement, server-side escalation và quy định thực tế. Push notification là best-effort và phụ thuộc settings/OS; không tự hứa “chắc chắn đến đúng phút” bằng priority/critical alerts.

### 24.4. Lỗi fetch không làm leak nội dung

Khi tap một event không tồn tại/không có quyền, UX nên generic: “Cập nhật này không còn khả dụng hoặc bạn không có quyền xem”. Không hiển thị partial data từ payload, local cache chưa kiểm tra owner, hoặc backend error tiết lộ tên khách hàng/report path cho user B.

### 24.5. Notification cleared không đồng nghĩa đã đọc

User vuốt xóa banner/notification không nhất thiết đã mở/đọc nội dung. Nếu app có read receipt, chỉ cập nhật theo hành vi rõ và server policy; không suy rằng notification dismissal là xác nhận xử lý công việc. Các tác vụ có tính pháp lý/phê duyệt cần flow xác nhận riêng.

## 25. Ma trận kiểm thử: từ payload đến màn khóa và backend

Các ca sau là **kế hoạch kiểm thử/expected behavior**, không phải log đã đo. Dùng tài khoản thử, event IDs hư cấu và server fixture có chủ đích; không dùng dữ liệu cá nhân thật hoặc full push provider credentials.

### 25.1. T01–T10: kiểm tra hợp đồng payload

| Mã | Điều kiện thử | Kết quả bắt buộc |
|---|---|---|
| **T01** | Event `EVT-701` thuộc REPORT-101, server xây generic push. | Visible title/body chỉ dùng template an toàn; data chỉ chứa allowlisted fields. |
| **T02** | Người gửi cố thêm `patient_name` vào `data`. | Payload builder từ chối key không có trong allowlist, không ghi giá trị nhạy cảm vào error log. |
| **T03** | Payload có `access_token` giả. | Reject trước FCM/APNs, security test ghi loại field bị chặn chứ không ghi token. |
| **T04** | Template có `body="Người nhận đã nhận xét: ..."`. | Không format text user-generated vào visible content; dùng generic copy. |
| **T05** | `thread-id`/`collapse_key` được tạo từ email khách hàng. | Reject metadata có PII; thay bằng key không nhận dạng. |
| **T06** | `loc-args` chứa địa chỉ cá nhân dù `loc-key` an toàn. | Reject/loại khỏi args; notification không render private string. |
| **T07** | Thêm ảnh đính kèm/large icon lấy từ ảnh báo cáo riêng tư. | Không đưa ảnh/thumbnails vào push/OS presentation. |
| **T08** | `kind` không nằm trong allowlist hoặc `schema=99`. | Client bỏ message/route không tin cậy, vẫn có thể sync inbox khi được phép. |
| **T09** | ID chứa URL, query string, ký tự điều khiển hoặc quá dài. | Validate từ chối; không open link tùy ý hoặc crash parser. |
| **T10** | Server gửi đúng event ID nhưng report title có PII. | Push không chứa title; chi tiết chỉ API sau authentication. |

### 25.2. T11–T20: Android FCM, màn khóa và notification permission

| Mã | Điều kiện thử | Kết quả |
|---|---|---|
| **T11** | FCM notification message khi app background theo cấu hình được thử. | Nếu SDK/OS tự hiển thị, copy **đã an toàn từ server**, không đợi app callback để redact. |
| **T12** | FCM data-only message nhận ở foreground. | App render thông báo generic hoặc sync inbox theo policy; không lấy raw report body từ data. |
| **T13** | FCM data-only bị trì hoãn khi Doze/OS limits. | Inbox sync khi mở app vẫn lấy event; không báo mất business record. |
| **T14** | Android 13+ user từ chối `POST_NOTIFICATIONS`. | App không cố ép permission; report/inbox vẫn xem được khi mở app. |
| **T15** | Android secure lockscreen, notification `VISIBILITY_PRIVATE`. | Quan sát không lộ nội dung riêng tư; chỉ generic public version nếu được hiện. |
| **T16** | `VISIBILITY_SECRET` cho loại dữ liệu rủi ro cao. | Theo OS/user settings, notification bị hạn chế ở secure lockscreen; không suy mọi OEM giống nhau. |
| **T17** | BigText/MessagingStyle/Person/large icon có dữ liệu test nhạy cảm. | Policy/generator không tạo các trường này; không có leak qua style phụ. |
| **T18** | User B tap một notification cũ của A sau account switch. | Server/route từ chối access event A, không render cached A detail. |
| **T19** | Notification được mirrored tới wearable. | Chỉ generic text; không có customer/report title hoặc địa điểm. |
| **T20** | Android service auto-display và app-specific rendering có thể gây duplicate. | Test đúng FCM API/SDK configuration; thông báo không hiển thị trùng/khác nội dung một cách không kiểm soát. |

### 25.3. T21–T30: iOS APNs, Notification Center, Focus và extensions

| Mã | Điều kiện | Kết quả |
|---|---|---|
| **T21** | APNs alert với `aps.alert` generic + custom event_id ngang hàng. | Payload hợp lệ, không có private text trong `aps` hoặc top-level custom fields. |
| **T22** | Custom key được đặt sai vào `aps`. | Server payload schema validation bắt lỗi trước gửi; không dựa OS bỏ qua key lạ. |
| **T23** | Background push có `content-available=1`, không alert/sound/badge. | Hành vi silent đúng contract; không hứa delivery chính xác. |
| **T24** | Low Power Mode/Background App Refresh hạn chế background push. | App chấp nhận trì hoãn; inbox sync foreground vẫn đầy đủ. |
| **T25** | iPhone Show Previews = Always / When Unlocked / Never. | Quan sát từng chế độ; dù được preview, nội dung vẫn generic. |
| **T26** | iPhone notification hiển thị trên Apple Watch. | Không leak business details trên watch/mirror. |
| **T27** | NSE nhận `mutable-content=1` nhưng timeout. | OS fallback **generic**; không lộ plaintext trong original payload. |
| **T28** | User force-quits app, notification vẫn được OS xử lý theo điều kiện. | Không phụ thuộc app callback để redact; tap sau mở lại vẫn auth-gated. |
| **T29** | User tắt notifications/Focus trì hoãn banner. | Backend event vẫn trong inbox, không bị coi “đã đọc”. |
| **T30** | iPad nhiều scenes nhận cùng event. | Không mở hai màn detail tự động, không bypass account/session check. |

### 25.4. T31–T40: quyền, account, deep link và vòng đời

| Mã | Điều kiện | Kết quả |
|---|---|---|
| **T31** | A logout, B login ngay sau khi server enqueue push của A. | Binding được unbind/update; late push generic và B không fetch A. |
| **T32** | Access A bị thu hồi sau khi push đã giao, trước tap. | Server trả denied/not available; UI không dùng cached report A. |
| **T33** | B đoán hoặc nhận `EVT-701` từ người khác. | Authenticated API không trả event nếu không có quyền. |
| **T34** | Push chứa `deep_link_url` tới host không có trong allowlist. | Client không tự open URL; route enum/ID được validated. |
| **T35** | User nhấn “Approve” từ lockscreen khi chưa auth đúng account. | Không commit nghiệp vụ; mở app/xác nhận và server reauthorize. |
| **T36** | Notification inline reply có text nhạy cảm. | Không log text hoặc sao vào outgoing notification; gửi qua protected API. |
| **T37** | FCM registration/token đổi/invalid. | Rebind qua authenticated client, loại registration invalid theo provider response, không gửi sang account khác. |
| **T38** | Installation stale subscription còn thuộc A sau logout. | Không gửi event A vào B/đăng ký topics private sai; cleanup và fail closed. |
| **T39** | Token/installation identifier bị đưa vào analytics debug. | DLP/logging test phát hiện và chặn; telemetry chỉ có ID mờ đúng scope. |
| **T40** | Event bị xóa hoặc report chuyển workspace trước tap. | Fetch trả not available/denied; không render dữ liệu cũ từ push. |

### 25.5. T41–T48: delivery, consistency và privacy telemetry

| Mã | Điều kiện | Kết quả |
|---|---|---|
| **T41** | REV-12 đến trước REV-11. | Không ghi phiên bản cũ đè phiên bản mới, dùng server cursor/revision. |
| **T42** | Provider collapse hai thông báo của một nhóm. | App sync inbox vẫn có tất cả authorized events cần xem. |
| **T43** | Push có TTL một giờ, được giao lúc phút 20 và vẫn còn ở Notification Center sau một giờ. | Không coi provider TTL là secure delete; visible copy generic ngay từ đầu. |
| **T44** | Provider nhận message nhưng device không có mạng trong thời gian dài. | Không suy người dùng đã thấy/đọc; foreground inbox sync bù sự kiện. |
| **T45** | User vuốt dismiss notification. | Không tự mark business record as read/approved. |
| **T46** | Local notification được tạo hai lần từ một event/revision. | Dedup logic theo owner/event/version, không spam. |
| **T47** | Backend push sender trả lỗi registration invalid hoặc quota. | Phân loại lỗi đúng, không log token/full payload, không gửi sang recipient khác. |
| **T48** | Incident review thấy "log full APNs request" chứa ID/secret. | Disable/redact, giới hạn access/retention, có kiểm thử chống tái phát. |

### 25.6. Thiết kế tầng kiểm thử

| Tầng | Kiểm tra tốt | Không đủ để kết luận |
|---|---|---|
| Unit payload-schema | Allowlist, template, ID syntax, enum, size, sensitive field rejection. | Hệ điều hành sẽ hiển thị thế nào. |
| Backend integration | Recipient authorization, token binding, send error, outbox, event fetch. | Delivery/preview trên thiết bị. |
| Android instrumentation | Notification channel, permission, visibility, PendingIntent, deep links. | FCM/OS giao qua mọi Doze/OEM. |
| iOS device tests | UNUserNotificationCenter, previews, NSE fallback, Focus, account switch. | APNs sẽ giao đúng giờ trên mọi mạng. |
| End-to-end multi-account | Logout, stale notifications, revoke role, cache isolation, inbox sync. | Mọi wearable/OS bản khác đều giống nhau. |
| Privacy/security review | Metadata, logs, companion surfaces, retention, API abuse. | Hệ thống tuân mọi luật chỉ vì test pass. |

**Lưu ý:** simulator/emulator hỗ trợ test UI/logic tốt, nhưng lockscreen, watches, notification forwarding, background delivery và user settings nên được đối chiếu trên **thiết bị thật** tương ứng sản phẩm. Test dùng dữ liệu giả và tách **notification visible** khỏi **server event truth**.

## 26. Bài thực hành: thiết kế push an toàn cho cập nhật báo cáo

### 26.1. Dữ kiện chung

Ứng dụng thử **Sổ tay hiện trường** có tài khoản **A** và **B**, một installation chung `DEV-1` và một báo cáo `REPORT-101`. **A được phép xem REPORT-101; B không được phép.** Khi quản lý cập nhật report, server tạo event `EVT-701` (trong hệ thống thật là ID mờ khó đoán) và có revision `REV-12`. Backend có authenticated inbox/API; Android dùng FCM, iOS dùng APNs. Với một số ca, push có thể đến trễ hoặc bị mất; **server event store vẫn là nguồn sự thật**.

Chính sách giả định của bài:

| Yếu tố | Quy định của bài tập |
|---|---|
| Visible title/body | `"Sổ tay hiện trường"` + `"Có cập nhật mới. Mở ứng dụng để xem."` |
| Custom data allowlist | `schema, event_id, kind, revision`, tất cả dạng chuỗi ngắn; `kind = private_update`. |
| Không được trong push | User/account name, report title/body, customer name, GPS, địa chỉ, tệp ảnh, token, signed URL, rich HTML. |
| Auth khi tap | Backend kiểm tra **current login/account/workspace/report permission**, không dùng event ID làm quyền. |
| TTL delivery giả định | **1 giờ** đối với một cập nhật không khẩn cấp; không phải thời hạn lưu report/inbox. |
| Hành vi offline | Có thể không hiển thị ngay; app sync inbox khi có điều kiện, không coi push là database. |
| Runtime visibility | Generic copy mọi lúc; Android PRIVATE/SECRET theo loại, iOS tôn trọng Show Previews/Focus. |

Các ca **C1–C18 độc lập**. Không dùng kết quả logout, revision hoặc permission của ca trước làm trạng thái đầu của ca sau, trừ khi ca ghi rõ timeline nội bộ. Không có dữ liệu báo cáo thật, token hoặc vị trí thật được sử dụng trong bài.

### 26.2. Đề bài từng ca

| Ca | Tình huống | Cần giải quyết |
|---|---|---|
| **C1 — Body riêng tư** | Server định gửi title là tên khách hàng, body trích nhận xét REPORT-101. | Có được gửi? Đề xuất title/body thay thế. |
| **C2 — Dữ liệu ẩn** | Body đã generic, nhưng `data` chứa GPS và token. | Có an toàn vì user không thấy data không? |
| **C3 — Metadata** | `thread-id` chứa email của A, `collapse_key` chứa tên khách hàng. | Đề xuất giá trị an toàn hơn. |
| **C4 — FCM background** | Android dùng FCM notification message, app đang background. | Có chắc app sửa body trước khi OS hiển thị không? |
| **C5 — Data-only** | Android chỉ nhận event_id qua data-only, thiết bị ở Doze nên callback đến muộn. | Lấy nội dung thế nào khi user mở app? |
| **C6 — APNs schema** | Backend đặt `event_id` bên trong `aps` và thêm nguyên comment vào `alert.body`. | Sửa payload APNs. |
| **C7 — APNs silent** | Sender dùng `content-available=1` nhưng thêm `sound`/`alert`, muốn một silent update. | Chọn cấu trúc/header nào? |
| **C8 — Logout** | A logout, B login trên DEV-1, push của A giao trễ. | B có được xem không? Local/server làm gì? |
| **C9 — Thu hồi quyền** | A từng có quyền, nhưng bị thu hồi trước khi tap. | Có được render cached report từ notification? |
| **C10 — Từ chối permission** | Android 13+ user từ chối thông báo; report đã cập nhật trên server. | Dữ liệu có bị mất không? |
| **C11 — Watch** | iPhone mirror notification sang watch; user bật Show Previews Always. | Biện pháp nào giữ privacy từ đầu? |
| **C12 — TTL** | Push enqueue lúc **09:00 UTC**, TTL **1 giờ**, device offline đến **10:01 UTC**. | Khi nào provider message đã quá TTL? Inbox/report ra sao? |
| **C13 — Revision** | Push REV-12 đến trước REV-11; Android chỉ giữ một notification do collapse. | App biết bản nào mới và mất event không? |
| **C14 — Quick action** | “Approve” từ lockscreen chỉ mang `event_id`, app chưa xác thực A. | Có được approve ngay? |
| **C15 — Registration** | FCM/APNs token hoặc registration identifier đổi; server vẫn giữ binding cũ cho A. | Phải cập nhật và loại stale thế nào? |
| **C16 — Event ID lộ** | B nhập `EVT-701` vào deep link/tap intent bằng tay. | ID đó có cho phép B xem REPORT-101 không? |
| **C17 — Xóa event** | Push vẫn trong Notification Center nhưng backend đã xóa event. | UX nên hiển thị gì khi tap? |
| **C18 — User text** | Người dùng nhập comment dài có Unicode và line breaks; team định cắt 100 ký tự cho push. | Có đủ an toàn không? |

### 26.3. Bài nộp

1. Thiết kế **một JSON FCM data-only/notification** theo schema được giao và **một JSON APNs alert** tối thiểu. Tách payload body khỏi request headers/token.
2. Lập decision table C1–C18 gồm **rủi ro, payload/action đúng, điểm xác thực**.
3. Vẽ sơ đồ **event store → push → app AuthGate → backend fetch → UI**, chỉ rõ nhánh logout/mất quyền.
4. Với C12, tính deadline TTL 1 giờ từ 09:00 UTC và giải thích **provider expiration khác notification đã hiển thị**.
5. Với C8/C9/C16, chứng minh ID mờ **không là bearer permission** và callback đến muộn không ghi dữ liệu A vào B.
6. Chọn ít nhất 8 ca kiểm thử: payload allowlist, Android background auto-render, iOS previews, FCM/APNs silent delivery, logout, revocation, log redaction, badge/metadata.
7. Đề xuất UI copy cho **có cập nhật mới**, **chưa đăng nhập**, **nội dung không còn khả dụng** và **thông báo bị tắt**.
8. Đề xuất metrics có **mã ca/event loại/kết quả/thời gian**, không ghi nội dung REPORT-101/token/GPS.

### 26.4. Tiêu chí đánh giá

Bài làm đúng khi **visible fields và custom data đều minimal**, server xác minh quyền **khi mở**, nguồn dữ liệu không phụ thuộc push delivery, không có chuyện “tự động approve vì đã tap”, và các trường hợp offline/khóa màn/đổi tài khoản được giải thích đúng. Không cần gửi push thật tới production hoặc thu dữ liệu người dùng; bài là thiết kế, validation và kiểm thử mô phỏng.

## 27. Đáp án và hướng giải C1–C18

### 27.1. Bảng lời giải

| Ca | Kết luận | Hành động đúng |
|---|---|---|
| **C1** | Không gửi tên khách hàng hoặc comment trong `title/body`. | `"Sổ tay hiện trường"` / `"Có cập nhật mới. Mở ứng dụng để xem."`. |
| **C2** | **Không an toàn.** `data` vẫn qua provider/app/log và có thể bị lộ, dù OS không hiện ngay. | Chỉ `schema, event_id, kind, revision`; không GPS/token. |
| **C3** | Metadata cũng là dữ liệu; email/tên khách hàng trong key có thể lộ. | Dùng `generic-updates` hoặc key opaque không nhận dạng, có scope đúng. |
| **C4** | Không được bảo đảm callback app sửa body trước khi OS hiển thị. | Redact **trên server**; kiểm tra FCM legacy/V2 API tương ứng. |
| **C5** | Data-only có thể bị trì hoãn; app không cần dựa vào nó. | Khi user mở, authenticated inbox sync theo cursor/version. |
| **C6** | `event_id` là custom key **ngoài `aps`**; comment không ở `alert.body`. | Dùng APNs alert generic + top-level `event_id`. |
| **C7** | Silent push không nên có `alert/sound/badge`, dùng `content-available=1` và headers background/priority phù hợp. | Coi background delivery best-effort, không làm cron. |
| **C8** | B **không có quyền** xem A. | Unbind A trên server, clear local notifications khi có thể; tap vào AuthGate → backend deny B. |
| **C9** | Không render cached report chỉ vì A từng có quyền. | Fetch/authorize hiện tại; denied thì generic unavailable. |
| **C10** | Business event vẫn ở backend. | App mở và sync inbox; không bắt permission để xem dữ liệu đã cho phép. |
| **C11** | Watch/preview có thể hiển thị trước app auth. | Nội dung an toàn ngay từ sender; không dựa vào “When Unlocked”. |
| **C12** | Expiry giả định **10:00 UTC**; lúc 10:01 đã quá TTL delivery. | Provider có thể bỏ undelivered push; authenticated inbox/report tồn tại theo retention riêng. |
| **C13** | REV-12 mới hơn, REV-11 không được overwrite. | Dedupe/revision guard, fetch authoritative inbox; collapse không làm mất server events. |
| **C14** | **Không approve trực tiếp** khi chỉ có ID và chưa auth. | Mở app, kiểm tra session/permission/revision và yêu cầu xác nhận theo nghiệp vụ. |
| **C15** | Registration có thể stale/rotate và không chứng nhận identity. | Refresh binding qua authenticated API, xử lý invalid responses có phân loại, cleanup stale. |
| **C16** | Event ID mờ **không phải mật khẩu**. | Backend từ chối user B vì không được phân quyền, dù ID hợp lệ. |
| **C17** | Notification cũ có thể tồn tại sau khi event xóa. | Fetch 404/not available → generic UX; không hiển thị cached private body. |
| **C18** | Cắt 100 ký tự **không loại nhạy cảm hoặc UGC control characters**. | Không đưa comment vào push; generic copy và fetch trong app. |

### 27.2. JSON FCM tối thiểu tham khảo

~~~json
{
  "message": {
    "token": "DEVICE_REGISTRATION_TOKEN_PLACEHOLDER",
    "data": {
      "schema": "1",
      "event_id": "EVT-701",
      "kind": "private_update",
      "revision": "12"
    },
    "android": {
      "ttl": "3600s"
    }
  }
}
~~~

Mẫu **data-only theo FCM HTTP v1 truyền thống** có thể giúp app tự dựng generic notification khi thực sự có callback; không có bảo đảm nhận đúng lúc hoặc mặc định được phép hiển thị. Backend sender dùng registration thật từ installation binding và provider credentials bảo vệ, không lưu token trong source/log.

Nếu sản phẩm chọn **notification message auto-render**, thêm `notification` với title/body **generic** như `"Sổ tay hiện trường"` và `"Có cập nhật mới. Mở ứng dụng để xem."`; dù app không có callback trước khi OS hiển thị, nội dung vẫn không làm lộ report.

### 27.3. JSON APNs alert tối thiểu tham khảo

~~~json
{
  "aps": {
    "alert": {
      "title": "Sổ tay hiện trường",
      "body": "Có cập nhật mới. Mở ứng dụng để xem."
    },
    "thread-id": "generic-updates"
  },
  "schema": "1",
  "event_id": "EVT-701",
  "kind": "private_update",
  "revision": "12"
}
~~~

APNs send request còn có device token/path và headers được xây trong server adapter; **chúng không phải nội dung custom đặt trong `aps`**. Nếu dùng background push, thay phần `aps` thành `{"content-available": 1}`, chọn `apns-push-type: background` và priority phù hợp; không kèm visible alert/sound/badge. Không giả định tất cả alerts có priority giống background.

### 27.4. C12: tính TTL không nhầm với nội dung nghiệp vụ

\[
\begin{aligned}
t_\text{enqueue}&=09{:}00\ \text{UTC},\\
\text{TTL}_\text{delivery}&=1\text{ giờ}=3600\text{ giây},\\
t_\text{expiry}&=09{:}00+1\text{ giờ}=\boxed{10{:}00\ \text{UTC}}.
\end{aligned}
\]

Lúc thiết bị online lại **10:01 UTC** tức **61 phút** sau enqueue, message đã **quá thời hạn delivery 1 phút**. Provider thường không tiếp tục giao message chưa giao đã hết TTL theo contract, nhưng hành vi thực cần xem API/policies. **Điều không suy được:** REPORT-101 đã bị xóa, event inbox bị xóa hay một notification từng hiển thị sẽ tự biến mất. Đây là ba lifecycle độc lập.

### 27.5. C8/C9/C16: chỉ ID là không đủ

~~~mermaid
flowchart TD
    TAP[User taps EVT-701] --> VALID[Validate schema + opaque ID]
    VALID --> LOGIN{Current session account?}
    LOGIN -->|Not logged in| AUTH[Login then re-evaluate]
    LOGIN -->|B| DENY[Backend denies B for REPORT-101]
    LOGIN -->|A| SERVER[Backend checks CURRENT permission]
    AUTH --> SERVER
    SERVER -->|Allowed| FETCH[Fetch latest authorized report]
    SERVER -->|Revoked or deleted| EMPTY[Generic unavailable]
    DENY --> EMPTY
~~~

Nếu A login **sau khi quyền đã bị thu hồi**, nhánh server vẫn là denied. Không cất report body trong notification extras để “tiết kiệm một lần gọi API”, vì đó sẽ bỏ qua authorization mới.

### 27.6. UI copy đối chiếu

| Điều kiện | Câu hiển thị phù hợp |
|---|---|
| Có cập nhật mới | “Có cập nhật mới. Mở ứng dụng để xem.” |
| Chưa đăng nhập | “Đăng nhập để xem các cập nhật dành cho tài khoản của bạn.” |
| Event không còn tồn tại/không có quyền | “Cập nhật này không còn khả dụng hoặc bạn không có quyền xem.” |
| User tắt notifications | “Bạn vẫn có thể xem các cập nhật trong ứng dụng. Có thể bật thông báo trong Cài đặt khi cần.” |
| Đang offline | “Chưa thể tải chi tiết. Nội dung sẽ được cập nhật khi có kết nối.” |

Tránh hiển thị **“Bạn không có quyền truy cập hồ sơ khách hàng X”** nếu chính tên khách hàng X là bí mật không được phép tiết lộ.

### 27.7. Các test ưu tiên

Ít nhất **T01/T02/T05/T11/T15/T25/T31/T32/T33/T43/T47**; tập này bao gồm payload allowlist, metadata, OS auto-render, lockscreen, iOS previews, account switch, revoked access, unguessable ID không là quyền, TTL và invalid registration. Dù unit tests pass, cần kiểm thử trên ít nhất một Android và một iPhone thật với màn khóa và settings thực.

## 28. Ví dụ xây bộ kiểm thử schema và privacy gate

### 28.1. Pure unit validation cho payload

~~~typescript
type MinimalData = {
  schema: string;
  event_id: string;
  kind: string;
  revision: string;
};

const ALLOWED_KEYS = new Set([
  "schema", "event_id", "kind", "revision"
]);
const VALID_KINDS = new Set([
  "private_update", "sync_completed"
]);

function validateMinimalPushData(
  value: unknown
): value is MinimalData {
  if (value === null ||
      typeof value !== "object" ||
      Array.isArray(value)) return false;

  const data = value as Record<string, unknown>;
  const keys = Object.keys(data);
  if (keys.length !== 4) return false;
  if (keys.some(k => !ALLOWED_KEYS.has(k))) return false;
  if (data.schema !== "1") return false;
  if (typeof data.event_id !== "string" ||
      !/^[A-Za-z0-9_-]{6,64}$/.test(data.event_id)) {
    return false;
  }
  if (typeof data.kind !== "string" ||
      !VALID_KINDS.has(data.kind)) return false;
  if (typeof data.revision !== "string" ||
      !/^[0-9]{1,12}$/.test(data.revision)) return false;
  return true;
}
~~~

Mẫu yêu cầu **đúng bốn key** để đơn giản hóa bài. Trong hệ thống thực có thể có trường optional/đa phiên bản, nhưng vẫn nên có explicit schema validation (ví dụ JSON Schema/Zod/custom validator). Regex chỉ kiểm cú pháp, **không bảo đảm ID khó đoán**, không chứng minh event thuộc user. Cần test cấu trúc FCM/APNs envelope và visible fields **riêng**, vì function trên chỉ kiểm phần data.

### 28.2. Unit cases tối thiểu

~~~typescript
const good = {
  schema: "1",
  event_id: "EVT-701",
  kind: "private_update",
  revision: "12"
};

const containsToken = {
  ...good,
  access_token: "DO_NOT_SEND"
};

const containsLocation = {
  ...good,
  latitude: "10.0"
};

const unknownKind = {
  ...good,
  kind: "patient_diagnosis_ready"
};

if (!validateMinimalPushData(good)) {
  throw new Error("Expected safe example accepted");
}
if (validateMinimalPushData(containsToken) ||
    validateMinimalPushData(containsLocation) ||
    validateMinimalPushData(unknownKind)) {
  throw new Error("Sensitive or unsupported example accepted");
}
~~~

Các trường token/location là **chuỗi giả**, không sử dụng secrets thật. Trong production, unit test còn phải kiểm metadata headers/collapse/thread/localization args, kiểm notifications được dựng trên Android/iOS và đảm bảo logger không in giá trị của key bị chặn.

### 28.3. Test khi receiver cố tự hiển thị nội dung push

Tạo fake `RemoteMessage.data` và `userInfo` có `report_body`, `url`, `token`; app phải **không** render hoặc mở URL từ các trường lạ. Với notification message auto-render từ FCM/APNs, **receiver unit test không đủ**, cần kiểm server template trước send và test OS delivery thực. Đó là lý do lớp privacy gate phải nằm ở cả sender và client.

### 28.4. Test authorization bất kể ID hợp lệ

~~~text
Fixture:
  event = EVT-701 -> report REPORT-101
  permitted = account A only
  account B authenticated

GET /me/events/EVT-701 with B session
  -> 403/404 or application-defined unavailable
  -> no report title, comment, customer, location in body

GET /me/events/EVT-701 with A session after revoke
  -> denied/unavailable

GET /me/events/EVT-701 with A valid current permission
  -> allowed event/revision, then detail with scope checks
~~~

Mục tiêu là kiểm tra **row/resource authorization** chứ không chỉ “GET 200 vì event ID có thật”. Backend có thể chọn 404 thay 403 để không xác nhận sự tồn tại của event nhạy cảm; tuân business security policy, không rò metadata trong error message.

### 28.5. Test logout race với đồng hồ giả

~~~text
t0  A login, installation bound generation = 15.
t1  Push EVT-701 queued for A.
t2  A logout, binding generation = 16 / disabled.
t3  B login trên cùng thiết bị.
t4  Provider giao push cũ.
t5  Tap -> AuthGate = B, backend denies A event.

Expected:
  no private visible content
  no cached REPORT-101 rendering
  no token B used to fetch with A privileges
  no stale binding silently restored
~~~

Nếu thiết bị offline lúc logout, client vẫn phải **không mở report A cho B**, và khi sync registration trở lại phải unbind đúng. Đây là một trong các ca quan trọng nhất, vì OS delivery không đồng bộ với business session state.

### 28.6. Báo cáo test

| Bằng chứng | Nên thu | Không nên thu |
|---|---|---|
| Payload schema | Key names/field count, pass/fail, template ID. | Raw private values, token/registration string. |
| Lock-screen | Mô tả chữ thực hiển thị hoặc screenshot từ test account giả. | Ảnh thông báo người dùng thật. |
| Backend auth | Status/result category, account test code, revision. | Full report/headers chứa credential. |
| Delivery | Provider accepted/rejected, event/case ID mờ, timing. | Device token trong log chung. |
| Logout race | Generation, cache invalidation outcome, denied fetch. | Bản sao raw comment báo cáo A. |

Không tự diễn giải screenshot “có chữ Có cập nhật mới” là đã kiểm cả field data: payload validation là một phép test riêng. Ngược lại, JSON minimal không chứng minh OS/watch không có đường hiển thị phụ; cần integration/device review.

## 29. Những sai lầm thường gặp và hậu quả

| Sai lầm | Rủi ro | Cách sửa |
|---|---|---|
| Gửi tên khách hàng/bác sĩ/người gửi vào `title`. | Người khác đọc được ở màn khóa/đồng hồ. | Dùng app name/generic title. |
| Trích raw comment vào `body` nhưng chỉ lấy 80 ký tự. | PII/bí mật vẫn nằm trong trích đoạn. | Không dùng UGC trong push; fetch sau auth. |
| Ẩn body, đưa nội dung vào `data`. | Provider/app/log vẫn nhận dữ liệu nhạy cảm. | Allowlist opaque IDs/versions; không token/GPS. |
| Đặt token đăng nhập vào `data.access_token` để fetch nhanh. | Secret leak, tăng quyền cho một thông báo. | App sử dụng auth session bảo vệ riêng; không token trong push. |
| Nhét URL ảnh hoặc file signed vào data. | URL có thể lộ quyền truy cập; fetch không qua auth gate. | Dùng event ID, server trả asset URL có quyền khi cần. |
| Cho `eventId` dễ đoán làm quyền đọc báo cáo. | IDOR/unauthorized access. | Server row-level authorization tại thời điểm fetch. |
| Chỉ kiểm quyền lúc send. | Người đã bị thu hồi quyền vẫn mở được từ push cũ. | Reauthorize khi tap/fetch/action. |
| App đọc cached report trước khi auth B/A. | Rò tài liệu giữa tài khoản trên máy chung. | Account namespace, AuthGate và cache invalidation. |
| Logout chỉ xóa token local, không unbind push registration trên server. | Push của A tiếp tục tới B. | Authenticated unbind/generation, handle offline race. |
| Quên clear delivered/pending notifications khi logout. | Nội dung cũ vẫn hiện trên máy chung. | Dọn trong phạm vi OS cho phép; generic copy là lớp phòng vệ gốc. |
| Coi registration token là app user ID. | Gán sai owner khi token rotate/share. | Separate installation delivery address vs auth identity. |
| Topic đặt theo tên khách hàng/bệnh án. | Lộ metadata và khó thu hồi quyền. | Recipient targeting/authorized enrollment và opaque groups. |
| Đặt email vào `thread-id`/collapse key. | Lộ PII qua headers/grouping/metrics. | Key trung tính, scope hợp lý. |
| `badge` hiển thị số lần đến địa điểm nhạy cảm. | Metadata suy ra hành vi cá nhân. | Generic count hoặc không badge theo threat model. |
| `loc-args` có địa chỉ dù `loc-key` là generic. | OS format private text khi hiển thị. | Không có nhạy cảm ở cả localization args. |
| Dùng BigText/Person/MessagingStyle có nội dung riêng tư. | Các trường phụ hiển thị mà QA bỏ sót. | Review tất cả visible fields/styles. |
| Thêm thumbnail báo cáo vào notification large icon. | Ảnh có người/địa điểm lộ trên màn khóa. | Chỉ icon thương hiệu, không media private. |
| Chỉ dùng Android `VISIBILITY_PRIVATE` và vẫn gửi raw body. | Wearable/OS settings/screen sharing còn nhiều đường lộ. | Gửi generic từ server, visibility là defense-in-depth. |
| Dùng `VISIBILITY_PUBLIC` cho thông báo riêng tư. | Đưa toàn body lên secure lockscreen. | PRIVATE/SECRET theo policy và generic copy. |
| Coi iOS “When Unlocked” là cài đặt mặc định mọi user. | Show Previews Always vẫn hiển thị raw text. | Không dựa vào setting, bảo vệ ngay ở payload. |
| Dùng FCM notification auto-render nhưng chỉ redact trong `onMessageReceived`. | OS có thể hiển thị trước callback. | Redact ở backend template. |
| Cho rằng FCM data-only là E2EE. | Nhầm transport TLS với end-to-end encryption. | Dữ liệu tối thiểu hoặc E2EE riêng khi thực sự cần. |
| Cho rằng data-only luôn đến đúng lúc ở background. | Mất sự kiện nếu callback không chạy. | Backend inbox/cursor sync. |
| Dùng iOS silent push thay periodic scheduler/deadline. | OS có thể bỏ/delay, làm mất nghiệp vụ. | Durable state, foreground/background sync phù hợp. |
| APNs custom keys đặt trong `aps`. | Schema sai, OS có thể bỏ qua. | Custom data ở top-level peer của `aps`. |
| Dùng `mutable-content=1` nhưng original body có plaintext. | NSE timeout khiến OS fallback leak. | Original generic/ciphertext-only contract, test timeout. |
| Chỉ giải mã ở extension mà không xét lockscreen. | Plaintext sau decrypt vẫn hiển thị cho người ngoài. | Privacy presentation policy, generic fallback. |
| Coi APNs priority cao là quyền luôn đánh thức app. | Trái background restrictions, hao pin/spam. | Tôn trọng push type/priority/OS policies. |
| Coi FCM/APNs send accepted là user đã đọc. | Read receipts sai, automation nhầm. | Authenticated read semantics riêng. |
| Xóa notification bằng `setAutoCancel` rồi nói không còn bản sao. | Screenshot/history/watch vẫn còn. | Không gửi nhạy cảm, retention và clear khi có thể. |
| Push TTL một giờ được hiểu là report tự xóa sau một giờ. | Nhầm lifecycle transport và business data. | Retention riêng cho inbox/report/cache. |
| Collapse toàn bộ thông báo rồi không sync server inbox. | Mất sự kiện trung gian. | Inbox source of truth, cursor/revision sync. |
| REV-11 đến sau REV-12 và ghi đè. | UI hiện dữ liệu cũ/đã thu hồi. | Monotonic revision, server freshness check. |
| Dùng notification ID `hashCode()` không xét collision. | Ghi đè notification khác hoặc PendingIntent lẫn extras. | Mapping/unique IDs và test collision/lifetime. |
| Cho phép deep link host tùy ý từ push. | Redirect/phishing/URL handling exploit. | Enum route, known host/path allowlist và AuthGate. |
| Auto-approve bằng một notification action. | Không có xác thực/kiểm tra business state. | Mở màn chi tiết, current auth + confirmation. |
| Ghi inline reply text vào logs. | User-generated sensitive data nằm trong telemetry. | Secure API + redaction/retention. |
| In toàn FCM/APNs request vào CI/server logs. | Lộ registration IDs và nội dung nhạy cảm. | Structured result codes, redact payload. |
| Embed APNs signing key/FCM server credential trong app. | Bất kỳ ai bóc APK/IPA có thể lạm dụng gửi push. | Credential chỉ ở backend được bảo vệ. |
| Cấp quyền server send endpoint cho mọi user dựa trên raw device token. | Spam và cross-tenant leak. | Business authorization + recipient lookup server. |
| Xóa registration do một HTTP 400 bất kỳ. | Lỗi payload bị nhầm với token invalid. | Phân loại provider error chính xác. |
| Dùng full account ID/email làm analytics event label. | Rò identity, cardinality cao. | Outcome/category/correlation ID giới hạn. |
| Test chỉ ở app foreground đã đăng nhập. | Bỏ sót lockscreen và cross-account race. | Matrix foreground/background/terminated/locked/logout. |
| Test screenshot mà không kiểm payload JSON. | Data keys có secret nhưng UI generic. | Payload schema unit tests riêng. |
| Test payload JSON mà không quan sát wearable/iOS previews. | Rich surfaces có thể còn lộ. | Test thiết bị thật và privacy review. |
| Trộn notification mới với data cần bảo toàn. | Push bị mất thì báo cáo mất. | Business event store/inbox authoritative. |
| Dùng push để kích hoạt camera/mic/location ở nền. | Privacy/OS permission violations. | User intent/foreground permission và đúng background mechanism. |

## 30. Checklist thiết kế, triển khai và phát hành

### 30.1. Mục đích và dữ liệu

- [ ] Từng loại thông báo có user value thực, recipient scope và mức độ nhạy cảm rõ.
- [ ] Có data flow từ business event qua sender, provider, OS, app và API fetch.
- [ ] Title/body chỉ dùng các template generic/đã được privacy-review.
- [ ] Không có raw report, tên khách hàng, số giấy tờ, địa chỉ/GPS, thông tin tài chính/sức khỏe hoặc token trong payload.
- [ ] `data` chỉ có keys đã duyệt, ID mờ và version, không dùng làm bản sao nội dung.
- [ ] Metadata như `thread-id`, `collapse_key`, topic, badge, localization args và image URL cũng được rà soát.
- [ ] Không sao chép user-generated comment/message vào push dù có truncate.
- [ ] Có design review riêng nếu thực sự cần previews chi tiết hoặc E2EE.
- [ ] Đối với dữ liệu cực nhạy cảm, dùng generic/no visible alert theo policy phù hợp.

### 30.2. Server và credentials

- [ ] Push sender chạy server-side, APNs/FCM credentials trong secret manager.
- [ ] Create event/recipient authorization và rate limit theo account/workspace.
- [ ] Payload builder dùng DTO/JSON Schema allowlist, có tests reject unknown/sensitive keys.
- [ ] Sender dùng đúng platform adapter/version, APNs `aps` và FCM envelope hợp lệ.
- [ ] Registration binding gắn owner account + installation + generation, không suy token là user ID.
- [ ] Logout/unbind, token rotation, invalid registration và stale pruning được xử lý.
- [ ] Recipient targeting không gửi workspace private qua public topic vô kiểm soát.
- [ ] Provider errors được phân loại; không log full request.
- [ ] Push TTL/collapse/priority có business policy riêng, không giả làm auth/retention.
- [ ] Backend inbox/event store là authoritative, độc lập delivery của push.

### 30.3. Android

- [ ] Xem cấu hình FCM hiện tại (legacy AndroidConfig hay AndroidConfigV2) và auto-display semantics thực.
- [ ] Notification messages có visible text đã an toàn trước khi gửi.
- [ ] Data-only không chứa secrets và không được xem là delivery guaranteed/E2EE.
- [ ] NotificationChannel name/description và importance không tiết lộ khách hàng/nội dung.
- [ ] Android 13+ `POST_NOTIFICATIONS` theo OS/target và user choice được kiểm tra.
- [ ] `VISIBILITY_PRIVATE`/`SECRET` và generic public version được chọn theo use case.
- [ ] BigText/Person/MessagingStyle/subText/large icon/actions không mang bí mật.
- [ ] `PendingIntent` được tạo explicit/immutable theo contract và có ID/requestCode không lẫn event.
- [ ] Tap handler chỉ nhận event ID/enum route, đi qua AuthGate trước fetch/render.
- [ ] Đóng màn/app, Doze, data-only delayed và OS auto-render đều có tests.
- [ ] Notification history/wearable/screen sharing được privacy-review.
- [ ] Không khởi động FGS không liên quan để vượt notification/background restrictions.

### 30.4. iOS/iPadOS

- [ ] `aps.alert` không có customer/report text, custom keys nằm ngang `aps`.
- [ ] APNs push-type/priority/expiration/collapse phù hợp loại alert/background.
- [ ] Silent background push không chứa alert/sound/badge và không được xem là guaranteed wake.
- [ ] Authorization/provisional/notification settings được tôn trọng.
- [ ] iOS Show Previews Always/When Unlocked/Never và Notification Center được test trên thiết bị thật.
- [ ] Notification Service Extension có generic original fallback khi timeout/crash, không cần decrypt để bảo vệ bản đầu.
- [ ] Keychain/app group/extension privacy đã review nếu dùng E2EE/custom UI.
- [ ] UNUserNotificationCenter delegate tap xử lý auth/owner/callback lifetime đúng.
- [ ] Không dùng một callback notification như lệnh phê duyệt không xác thực.
- [ ] Apple Watch/iPad scenes/Focus/summary settings được xét theo thị trường mục tiêu.

### 30.5. Account, cache và privacy

- [ ] Logout A rồi login B không làm B xem event/detail A dù push tới trễ.
- [ ] Event ID không được dùng như bearer credential; backend kiểm tra current permissions.
- [ ] Revoked/deleted events có UX generic và không lấy report từ cache cũ.
- [ ] Cache/inbox phân vùng đúng owner; credentials không xuất hiện trong push/deep link/notification extras.
- [ ] Notification actions/inline replies có xác thực, idempotency và dữ liệu trả lời được bảo vệ.
- [ ] Clear delivered/pending notifications trong phạm vi app khi logout hoặc user yêu cầu.
- [ ] Không hứa đã xóa screenshot, history, wearable copies ngoài khả năng kiểm soát.
- [ ] Logs/traces/analytics được redact, có retention và không lưu raw payload/registration/token.
- [ ] Badge/group/topic và timestamps được đánh giá nguy cơ suy diễn.
- [ ] Server inbox sync bù các push bị mất/collapse/expire.

### 30.6. Kiểm thử và quan sát

- [ ] Có unit tests schema allowlist và rejection cho PII/secrets/unknown keys.
- [ ] Có integration tests recipient authorization và cross-tenant event fetch.
- [ ] Có tests Android notification auto-render, channel, visibility và POST_NOTIFICATIONS denied.
- [ ] Có tests iOS APNs schema, previews, silent push và NSE fallback.
- [ ] Có multi-account logout/race/revocation/cache-isolation E2E.
- [ ] Có tests duplicate/out-of-order/TTL/collapse/inbox sync.
- [ ] Có negative tests cho deep-link URL injection và action không có auth.
- [ ] Có kiểm tra mirror/companion device và screenshot từ **test accounts**.
- [ ] Telemetry đo send accepted/denied fetch/inbox sync riêng, không coi send là read.
- [ ] Review policies FCM/APNs/Android/iOS/store theo SDK và OS target phát hành thực.
- [ ] Không dùng dữ liệu người dùng thật trong fixture, crash logs hoặc tài liệu test.

## 31. Câu hỏi tự kiểm tra và đáp án

### 31.1. Câu hỏi

**Câu 1.** Vì sao thông báo có TLS khi truyền vẫn có thể làm lộ dữ liệu cá nhân?

**Câu 2.** Khi báo cáo riêng tư có nhận xét mới, vì sao không gửi thẳng nhận xét trong `body`?

**Câu 3.** FCM `data` không hiện trên lockscreen thì có an toàn để chứa access token không?

**Câu 4.** Opaque `event_id` giúp việc gì, và tại sao nó không phải bearer permission?

**Câu 5.** Phân biệt `notification.title/body` với `data.event_id` về mục đích và bề mặt rủi ro.

**Câu 6.** Một payload đã generic body nhưng `thread-id` có email của khách hàng, có đạt privacy review không?

**Câu 7.** Vì sao `loc-key` an toàn nhưng `loc-args` chứa tên bệnh nhân vẫn nguy hiểm?

**Câu 8.** Đối với FCM Android notification message ở background, có chắc app được gọi để redact trước khi OS hiển thị không?

**Câu 9.** FCM data-only có bảo đảm delivery hoặc tự cấp E2EE không?

**Câu 10.** Trình bày sự khác biệt căn bản giữa FCM notification messages và data messages.

**Câu 11.** Vì sao phải xem API/SDK AndroidConfig legacy và AndroidConfigV2 khi viết kiểm thử FCM hiện đại?

**Câu 12.** Trong APNs, `aps` chứa các loại key nào? Custom `event_id` nên đặt ở đâu?

**Câu 13.** Cấu trúc `aps` phù hợp cho một background notification không cần hiển thị là gì?

**Câu 14.** Silent APNs hoặc Android data-only có phù hợp làm kênh duy nhất để đồng bộ một báo cáo quan trọng không?

**Câu 15.** Android `VISIBILITY_PUBLIC`, `PRIVATE` và `SECRET` khác nhau thế nào?

**Câu 16.** Chỉ dùng `VISIBILITY_PRIVATE` có cho phép server gửi raw comment mà vẫn bảo đảm không lộ không?

**Câu 17.** Khi user từ chối `POST_NOTIFICATIONS` trên Android, business event có nên biến mất không?

**Câu 18.** iOS Show Previews = When Unlocked có bảo đảm mọi iPhone/watch không bao giờ lộ nội dung thông báo không?

**Câu 19.** Notification Service Extension bị timeout, rủi ro nếu original APNs payload chứa plaintext là gì?

**Câu 20.** Nếu bắt buộc có E2EE push, ngoài mã hóa transport còn cần đánh giá những gì?

**Câu 21.** Account A logout và B login nhưng push của A đến muộn. App cần phản ứng ra sao?

**Câu 22.** A bị thu hồi quyền sau khi push gửi nhưng trước khi tap. Backend có nên trả nội dung dựa trên quyền lúc gửi không?

**Câu 23.** Khi tap notification, vì sao không được mở `deep_link_url` tùy ý hoặc approve ngay dựa trên `event_id`?

**Câu 24.** User inline reply từ lockscreen: điều gì phải bảo vệ ngoài push payload?

**Câu 25.** Vì sao registration/device token không nên là định danh tài khoản người dùng?

**Câu 26.** `TTL=3600s` cho push enqueue lúc 09:00 UTC có thể khiến provider ngừng giao từ khi nào? Có xóa thông báo đã hiện không?

**Câu 27.** Nếu REV-12 đến trước REV-11, app phải xử lý ordering thế nào?

**Câu 28.** Provider collapse hai notifications; làm sao app không mất các cập nhật quan trọng?

**Câu 29.** Có thể coi provider `send accepted` là bằng chứng người dùng đã đọc không?

**Câu 30.** Nêu ít nhất năm trường cần loại khỏi logs và ba metrics có thể thu mà không chứa dữ liệu báo cáo.

### 31.2. Đáp án gợi ý

1. TLS bảo vệ đường truyền từng chặng, không ngăn OS hiển thị ở lockscreen, wearable, notification center hoặc nhà cung cấp xử lý payload. Nội dung phải an toàn trước khi gửi.
2. Body có thể được OS auto-render trước khi app chạy và được đọc ở màn khóa/đồng hồ; gửi generic copy rồi fetch chi tiết sau khi auth.
3. Không. `data` vẫn qua provider/SDK/log, không có E2EE mặc định; token không được dùng làm thông tin push.
4. ID giúp app định tuyến tới một event. **Quyền** do backend xác minh theo session/account/workspace tại thời điểm fetch.
5. Title/body được OS hiển thị, data hỗ trợ app routing; **cả hai đi qua push provider**, đều cần minimization/validation.
6. Không. Email trong grouping metadata vẫn là dữ liệu định danh có thể bị lộ qua Settings, logs hoặc provider.
7. Hệ điều hành có thể format localization arguments vào bản hiển thị; giá trị trong args cũng phải generic.
8. Không. Với nhiều cấu hình FCM notification message, OS/SDK auto-display ở background; server phải redact từ đầu.
9. Không. Data-only vẫn best-effort, không mã hóa đầu cuối tự động; dùng inbox sync và E2EE riêng nếu thật cần.
10. Notification chứa visible fields do hệ thống/SDK có thể hiển thị; data messages dành cho app xử lý custom keys, bị giới hạn execution/delivery.
11. Firebase có mô hình gửi/hiển thị khác giữa API cấu hình; giả định callback tự xử lý foreground/background có thể sai. Test đúng phiên bản và giữ cùng privacy invariant.
12. `aps` có key Apple định nghĩa như `alert`, `badge`, `sound`, `category`, `thread-id`, `content-available`; custom `event_id` đặt **bên ngoài `aps`** ở top level.
13. Ví dụ `{"aps":{"content-available":1}}`, có headers background/priority phù hợp, không kèm alert/badge/sound cho silent push.
14. Không. Silent/data-only có thể bị trễ, collapse hoặc mất; backend event store/inbox và sync khi app chạy là nguồn thật.
15. PUBLIC cho nội dung hiện trong ngữ cảnh lock/screen sharing theo OS; PRIVATE ẩn private content và có thể dùng public version; SECRET hạn chế toàn notification trên secure lockscreen.
16. Không. Wearable, OS/user settings, notification history và metadata vẫn có rủi ro; không gửi raw content mới là tuyến phòng vệ chính.
17. Không. User vẫn xem authorized events qua inbox khi mở app, dù không thấy OS notifications.
18. Không. User có thể đổi settings, dùng Watch/Notification Center và các bề mặt khác; không đưa bí mật vào APNs alert ngay từ đầu.
19. OS có thể dùng original content/fallback khi extension không hoàn tất; plaintext trong original body sẽ bị lộ. Original luôn nên generic.
20. Cần key ownership/rotation/revocation, extension and file/Keychain access, lockscreen preview policy, metadata leakage và bản fallback. Với báo cáo riêng tư thường chọn event hint.
21. Generic visible content; unbind/cleanup khi có thể; khi B tap, backend deny event A; client không dùng cached A detail.
22. Không. Quyền phải được kiểm tra **tại thời điểm fetch/action**, không dựa snapshot từ lúc gửi.
23. Push là dữ liệu không tin cậy; URL/ID không là auth, action có thể destructive. Dùng route enum, AuthGate, server permission và confirmation.
24. Nội dung text reply là user-generated data; cần auth/TLS/validation, no raw logs, idempotency/offline behavior và chính sách privacy trên lockscreen.
25. Registration là địa chỉ delivery cho installation, có thể rotate hoặc nhiều accounts login; auth principal/session độc lập với push token.
26. Theo giả định TTL một giờ, expiry **10:00 UTC**. Đây là provider delivery policy cho undelivered push, **không** xóa notification đã hiển thị hoặc report/inbox.
27. Dùng revision/cursor authoritative; không cho REV-11 overwrite REV-12, fetch latest authorized event khi mở.
28. Backend inbox giữ events, app sync theo cursor khi active; collapse chỉ tối ưu delivery, không thay business state.
29. Không. Send acceptance, delivery, display, tap, authenticated fetch và read acknowledgement là các mốc khác nhau.
30. Không log raw title/body/comment, token/session credentials, GPS/địa chỉ, full device registration, signed URLs, ảnh/file. Có thể đo `push_send_accepted_rate`, `event_fetch_denied_rate`, `time_to_inbox_sync`, `stale_registration_rate` theo aggregation/retention phù hợp.

## 32. Tài liệu chính thức và kiểm tra sự thay đổi API

### 32.1. Firebase Cloud Messaging

- [Firebase — Message types](https://firebase.google.com/docs/cloud-messaging/customize-messages/set-message-type) — notification vs data messages, visible/custom payload, cấu hình AndroidConfig/AndroidConfigV2.
- [Firebase — Receive messages in Android apps](https://firebase.google.com/docs/cloud-messaging/android/receive-messages) — foreground/background routing, `FirebaseMessagingService` và hạn chế callback.
- [Firebase — Secure your message data with E2EE](https://firebase.google.com/docs/cloud-messaging/encryption) — TLS khác mã hóa đầu cuối, lưu ý loại message và app-controlled encryption.
- [Firebase — Manage registration tokens](https://firebase.google.com/docs/cloud-messaging/manage-tokens) — registration/FID lifecycle, stale/invalid bindings và thay đổi SDK.
- [Firebase — FCM message options](https://firebase.google.com/docs/cloud-messaging/concept-options) — notification/data, TTL, collapse và priority.
- [Firebase — Set lifespan of a message](https://firebase.google.com/docs/cloud-messaging/customize-messages/setting-message-lifespan) — TTL/expires và chính sách delivery.
- [Firebase — Android notification channels](https://firebase.google.com/docs/cloud-messaging/android/client) — setup SDK và các bước tích hợp, đối chiếu với Android platform.

### 32.2. Android notification APIs và lockscreen

- [Android Developers — Build a notification](https://developer.android.com/develop/ui/views/notifications/build-notification) — NotificationCompat, channels và tap intent.
- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission) — `POST_NOTIFICATIONS` theo Android 13+.
- [Android Developers — Notifications design](https://developer.android.com/design/ui/mobile/guides/home-screen/notifications) — visible/lock screen content và tính riêng tư.
- [Android Developers — Notification class reference](https://developer.android.com/reference/android/app/Notification) — `VISIBILITY_PUBLIC`/`PRIVATE`/`SECRET` và các style fields.
- [Android Developers — NotificationChannel](https://developer.android.com/reference/android/app/NotificationChannel) — channel name, importance, user settings.
- [Android Developers — PendingIntent](https://developer.android.com/reference/android/app/PendingIntent) — flags, immutability và vận chuyển intent.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — xử lý sync bền thay vì network dài trong callback ngắn.

### 32.3. Apple/APNs và UserNotifications

- [Apple Developer — Generating a remote notification](https://developer.apple.com/documentation/usernotifications/generating-a-remote-notification) — `aps` keys, custom data, size và không đặt customer/sensitive data trong payload.
- [Apple Developer — Pushing background updates to your App](https://developer.apple.com/documentation/usernotifications/pushing-background-updates-to-your-app) — `content-available`, push-type background, priority và delivery không được bảo đảm.
- [Apple Developer — User Notifications](https://developer.apple.com/documentation/usernotifications) — local/remote notification architecture.
- [Apple Developer — Asking permission to use notifications](https://developer.apple.com/documentation/usernotifications/asking-permission-to-use-notifications) — authorization/provisional/user settings.
- [Apple Developer — UNUserNotificationCenter](https://developer.apple.com/documentation/usernotifications/unusernotificationcenter) — notification requests, settings và delegate.
- [Apple Developer — Handling notifications and notification-related actions](https://developer.apple.com/documentation/usernotifications/handling-notifications-and-notification-related-actions) — tap/action/foreground handling.
- [Apple Developer — Modifying content in newly delivered notifications](https://developer.apple.com/documentation/usernotifications/modifying-content-in-newly-delivered-notifications) — NSE, mutable-content và fallback.
- [Apple Developer — Establishing a token-based connection to APNs](https://developer.apple.com/documentation/usernotifications/establishing-a-token-based-connection-to-apns) — signing token/HTTP/2 và provider authentication.
- [Apple — App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) — privacy, notifications, background và user permission requirements.

### 32.4. Bảo mật mobile và data minimization

- [OWASP MASVS](https://mas.owasp.org/MASVS/) — mobile data storage, network, authentication, code/security controls.
- [Google Play User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311) — hạn chế xử lý/tiết lộ dữ liệu người dùng và consent.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — phương pháp đánh giá rủi ro và data minimization ở cấp tổ chức.

### 32.5. Phạm vi và giới hạn của bài

1. Các mã **Kotlin/Swift/TypeScript là ví dụ học thuật**, có thể lược imports/manifest/Gradle/Swift concurrency setup/notification permission flow/backend sender. Không phải app production có thể copy nguyên và phát hành.
2. FCM có nhiều kiểu sender API và SDK, trong đó tài liệu hiện hành có thể thay đổi behavior giữa `AndroidConfig` legacy và `AndroidConfigV2`. Đối chiếu **đúng SDK và OS** tại thời điểm phát hành. APNs schema/headers, iOS capabilities, Xcode và notification permissions cũng có thể thay đổi.
3. Những giá trị `EVT-701`, `REPORT-101`, `REV-12`, `DEV-1`, A/B và TTL một giờ là **dữ kiện giả định**. ID thật phải có properties phù hợp và backend auth, không dùng `EVT-701` làm bằng chứng entropy.
4. **Push delivery best-effort:** các giả định về thời điểm giao, collapse, Focus, Doze, tắt notifications và background execution phải được kiểm chứng trên thiết bị thực; không hứa message luôn đến đúng giờ.
5. **Không có bảo mật chỉ bằng mã hóa vận chuyển:** FCM/APNs, OS, screen sharing và companion displays tạo ranh giới riêng; dùng E2EE nếu yêu cầu thực sự đòi hỏi và có threat model/khóa/UX tương ứng.
6. Xóa một notification không xóa business report/inbox, provider logs hoặc những bản đã hiển thị/chụp màn hình. Phải phân biệt delivery TTL, local cache retention và quyền xóa dữ liệu theo jurisdiction.
7. Bài này thuộc **STEP 4 — soạn Markdown kiến thức**. Chưa có mã chạy thử trên thiết bị, chưa biên dịch Kotlin/Swift, chưa chạy Content QA chuyên môn STEP 6 hoặc phát hành.

## 33. Tổng kết thiết kế

### 33.1. Sáu quy tắc cốt lõi

1. **Payload như tín hiệu:** gửi app title + câu generic + event ID mờ; không gửi nhận xét, tài khoản, GPS, ảnh, token hoặc URL ký.
2. **Review mọi trường:** title/body, data, `aps`, locale args, badge, thread, collapse, category, styles và telemetry đều có thể lộ thông tin.
3. **Auth ở thời điểm mở:** event ID chỉ để tìm; backend kiểm tra account/workspace/report access mỗi khi fetch/action.
4. **Bảo vệ mọi bề mặt:** lockscreen, watch, screen sharing, notification history và NSE fallback đòi hỏi generic content từ sender, không chỉ flags hiển thị.
5. **Tách push khỏi nguồn sự thật:** FCM/APNs có thể trễ/bỏ/gộp; backend inbox/records và cursor sync giữ dữ liệu đúng.
6. **Quản lý vòng đời:** token/installation bindings, logout, revocation, duplicate/collapse/TTL, cache và logs cần policy rõ.

### 33.2. Mẫu rà soát cuối trước khi gửi một loại notification mới

~~~text
Tôi có thể gửi thông báo này tới một thiết bị đã đăng xuất,
đang khóa màn, được mirror lên đồng hồ hoặc nằm trong log
mà không làm lộ thông tin riêng tư hay làm người khác suy ra
điều nhạy cảm không?

Nếu KHÔNG:
  Giảm title/body/metadata thành generic.
  Giữ business content ở authenticated API.
  Kiểm tra current permissions khi tap.
  Test account switch + lockscreen + provider auto-render.
~~~

**Kết luận:** thiết kế thông báo riêng tư không bắt đầu từ việc chọn màu banner hay ưu tiên notification, mà từ **quyết định dữ liệu nào tuyệt đối không được rời backend qua kênh push**. Trên Android, FCM có thể để SDK/hệ điều hành hiển thị notification trước khi app xử lý; trên iOS, APNs alert có thể được hiển thị trên màn khóa, Notification Center hoặc đồng hồ, kể cả khi app không hoạt động. Do vậy, **minimal payload** gồm thông báo chung và **ID sự kiện không cấp quyền** là mặc định an toàn hơn. Người dùng chỉ xem nội dung sau khi ứng dụng **đăng nhập, xác minh quyền hiện tại và lấy dữ liệu qua API bảo vệ**. Khi kiểm thử cả custom data, metadata, token lifecycle, logout race, notification actions và việc push bị mất, ứng dụng có thể cung cấp thông báo hữu ích mà không biến mỗi banner thành một bản sao dữ liệu nhạy cảm ngoài tầm kiểm soát.
