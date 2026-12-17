# Xử lý trạng thái đã kết thúc khi người dùng mở lại thông báo hoặc widget cũ

## 1. Vấn đề: bề mặt hệ điều hành có thể cũ hơn trạng thái nghiệp vụ

Ứng dụng **FieldNotes** hỗ trợ kỹ thuật viên ghi một phiên làm việc tại hiện trường. Khi phiên đang hoạt động, ứng dụng tạo **thông báo** trên Android/iOS và **widget** ngoài màn hình chính để người dùng có thể mở lại. Trong lúc người dùng đang làm việc ở ứng dụng khác, phiên được hoàn tất trên server. Nhưng notification đã được giao và widget đã render **không nhất thiết được cập nhật hoặc biến mất ngay**.

Một giờ sau, người dùng nhấn notification cũ có chữ **Tiếp tục**, hoặc chạm widget vẫn hiển thị **Đang thực hiện**. Nếu ứng dụng tin metadata trên notification/widget mà không kiểm trạng thái hiện hành, nó có thể:

- Mở một màn hình thao tác trên phiên đã hoàn tất.
- Gửi yêu cầu **Resume** hoặc **Start** lần nữa, tạo tác dụng phụ hoặc bản ghi trùng.
- Hiển thị dữ liệu của tài khoản A sau khi B đã đăng nhập trên cùng thiết bị.
- Điều hướng tới màn không còn tồn tại, tạo vòng lặp đăng nhập, hoặc rơi vào màn trống.
- Bị kẹt ở widget/counter **0 giây còn lại** dù phiên đã kết thúc từ lâu.

Chủ đề nằm trong chương **Tích hợp hệ điều hành** của học phần **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; làm việc với SDK gốc, vòng đời, quyền, offline storage và background tasks, đồng thời hiểu giới hạn của giải pháp đa nền tảng. Bài tập trung vào **điểm vào từ notification, widget hoặc Live Activity đã lỗi thời**, không chỉ cách hiển thị notification.

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Nhận diện khác biệt giữa **UI snapshot tại thời điểm phát notification/widget** và **trạng thái nghiệp vụ có thẩm quyền lúc chạm**.
2. Mô tả rõ các trạng thái **ACTIVE, COMPLETED, CANCELLED, EXPIRED, REVOKED, DELETED, NOT_FOUND, FORBIDDEN** và **OFFLINE_UNVERIFIED**.
3. Thiết kế **một cổng xử lý entry intent** chung cho Android notification, Android app widget, iOS notification response, WidgetKit và Live Activity.
4. Kiểm **user identity, resource ID, version/revision, quyền hiện hành và action intent** trước khi navigate hay tạo side effect.
5. Chặn việc **hồi sinh phiên đã kết thúc** do callback cũ, snapshot stale hoặc mở app qua deep link bị replay.
6. Dùng API native để **đổi nội dung/dọn notification, cập nhật Android widget, reload WidgetKit timeline và kết thúc Live Activity** theo điều kiện OS cho phép.
7. Kiểm nghiệm bằng **fake repository, fake clock, deferred responses, process-recreation tests và device tests** mà không dựa vào sleep.
8. Truyền đạt trạng thái kết thúc rõ ràng và hỗ trợ người dùng đi tới **xem kết quả, quay về danh sách hoặc tạo phiên mới**.

Không có SPECIAL_NOTE hoặc dữ liệu PRACTICE_CONTEXT riêng. Mọi ID, mốc thời gian và nội dung dưới đây là dữ liệu **giả lập phục vụ học tập**, không phải thời gian thực của người dùng.

## 2. Phân biệt lớp hiển thị và lớp dữ liệu nguồn

| Lớp | Ai cập nhật? | Có thể cũ vì | Có được tự quyết định Resume không? |
|---|---|---|---|
| **Notification Android** | App/backend → NotificationManager/OS | Notification chưa được thay, app không chạy, push đến muộn | **Không**. |
| **App widget Android** | AppWidgetProvider/RemoteViews hoặc Glance | Scheduler, device idle, data cache, provider update chưa chạy | **Không**. |
| **iOS notification** | APNs/local notification → OS | Đã phát trước khi phiên đóng, thông báo đang trong Notification Center | **Không**. |
| **iOS WidgetKit widget** | Timeline provider → WidgetKit | Snapshot/timeline còn tồn tại, reload budget, app extension không liên tục chạy | **Không**. |
| **iOS Live Activity** | ActivityKit + updates/remote push | Activity ended vẫn có thể hiện, content final update chưa đến | **Không**. |
| **Local cache** | App repository | Offline, chưa sync, app bị suspend/kill | Chỉ được phục vụ read-only nếu có bằng chứng đủ. |
| **Authoritative server** | Backend giao dịch nghiệp vụ | Network có thể không truy cập được | **Có quyền quyết định action** tại điểm commit, nhưng vẫn phải kiểm auth/version. |

### 2.1. Notification và widget là entry point, không phải bằng chứng phiên active

Một notification có thể chứa **resourceId=TASK-42, emittedRevision=5**, còn server đã lưu **status=COMPLETED, revision=8**. Hai giá trị không mâu thuẫn: chúng phản ánh **hai thời điểm khác nhau**. Chạm notification chỉ có nghĩa người dùng muốn **mở lại một ngữ cảnh cũ**, không có nghĩa muốn hoặc được phép khởi động công việc đó một lần nữa.

### 2.2. Phân biệt expired metadata và expired business object

- **Notification TTL expired:** một thông báo không nên được phát sau thời hạn giao; không làm cho phiên của người dùng tự động kết thúc.
- **Token/auth expired:** phiên đăng nhập cần xác thực lại; không có nghĩa TASK-42 đã bị hủy.
- **Business EXPIRED:** phiên hết hạn theo quy tắc sản phẩm, không tiếp tục được nếu backend không cho phép.
- **Widget snapshot stale:** giao diện lỗi thời; chưa chứng minh resource đã EXPIRED.

**Không ánh xạ mọi loại hết hạn vào một Boolean chung.**

## 3. Fixture chuẩn: một phiên kết thúc nhưng hai bề mặt vẫn cũ

Ứng dụng FieldNotes dùng **TASK-42** của **USER-A**, một phiên ghi biên bản có trạng thái server và version tăng dần. Mốc giờ ở **UTC**, tất cả giả định **cùng ngày 10/12/2026**; không có dữ liệu thực tế.

| Mốc UTC | Biến cố | Trạng thái server | Revision | Dấu vết ở OS |
|---|---|---|---:|---|
| **09:00** | Tạo TASK-42 | ACTIVE | 1 | App mở màn làm việc. |
| **09:05** | Tạo notification **N-42** “Tiếp tục phiên” | ACTIVE | 5 | Notification có resourceId=TASK-42, emittedRevision=5. |
| **09:07** | Render widget **W-42** “Đang thực hiện” | ACTIVE | 6 | Snapshot chứa resourceId=TASK-42, displayedRevision=6. |
| **09:12** | Server hoàn tất công việc | **COMPLETED** | **8** | OS có thể vẫn hiện N-42/W-42 cũ. |
| **09:30** | USER-A chạm **N-42** | **COMPLETED** | **8** | App phải hiển thị “Phiên đã hoàn tất”, không Resume. |
| **09:35** | USER-A chạm **W-42** | **COMPLETED** | **8** | App phải cho xem kết quả hoặc quay lại danh sách. |

### 3.1. Kỳ vọng chính xác của tình huống

~~~text
Notification N-42:
  ownerHint       = USER-A          (không phải bằng chứng quyền)
  resourceId      = TASK-42
  emittedRevision = 5
  requestedIntent = OPEN_OR_RESUME  (ý định cũ, không là lệnh được phép)

Widget W-42:
  resourceId      = TASK-42
  displayedRevision = 6
  displayedState  = ACTIVE         (snapshot có thể stale)

Authoritative server at 09:30 and 09:35:
  resourceId      = TASK-42
  owner           = USER-A
  state           = COMPLETED
  revision        = 8
  endedAt         = 09:12 UTC

Expected on either tap:
  -> verify current authenticated user
  -> fetch/reconcile TASK-42
  -> show read-only Completed screen
  -> no new Resume mutation or new session for TASK-42
~~~

### 3.2. Hai nhánh thực hành phải độc lập

**Nhánh F-A:** USER-A vẫn đăng nhập lúc 09:30 → xem trạng thái COMPLETED và kết quả được phép xem. **Nhánh F-B:** USER-A đã logout, USER-B đăng nhập lúc 09:20, rồi B chạm N-42 lúc 09:30 → **không hiển thị dữ liệu TASK-42 của A**; có thể báo **“Không có quyền truy cập”** hoặc đưa về danh sách B theo policy.

Hai nhánh **không được nối tiếp**. Không lấy trạng thái B của F-B áp vào F-A để suy tất cả người dùng phải nhìn thấy 403.

### 3.3. Tạo phiên mới là một lệnh mới

Khi TASK-42 đã kết thúc, người dùng có thể bấm **Tạo phiên mới**. Backend tạo **TASK-43** với operation ID/idempotency key **mới**, không đổi TASK-42 từ COMPLETED thành ACTIVE một cách ngầm định. Nếu sản phẩm có nghiệp vụ **Mở lại phiên**, đó phải là action riêng có quyền, version và audit, không phát sinh chỉ vì chạm notification cũ.

## 4. Các trạng thái và quyền điều hướng

| Trạng thái nguồn | Có thể mở kết quả? | Có thể Resume? | Giao diện phù hợp |
|---|---|---|---|
| **ACTIVE** | Có, khi authorized | Chỉ sau server validate | Màn phiên hiện hành, action hợp lệ. |
| **COMPLETED** | Có, nếu owner có quyền | **Không** | Kết quả đã hoàn tất, read-only. |
| **CANCELLED** | Có thể xem lịch sử theo policy | **Không** | Đã hủy, lý do và lựa chọn tạo mới. |
| **EXPIRED** | Có thể xem lịch sử theo policy | **Không** | Đã hết hạn, không tiếp tục. |
| **REVOKED** | Có thể không còn quyền | **Không** | Quyền bị thu hồi, không lộ chi tiết. |
| **DELETED** | Theo retention/tombstone | **Không** | Không còn khả dụng, danh sách. |
| **NOT_FOUND** | Không biết record | **Không** | Không tìm thấy; không sinh bản mới tự động. |
| **FORBIDDEN** | Không | **Không** | Không có quyền, không tiết lộ metadata. |
| **OFFLINE_UNVERIFIED** | Chỉ dữ liệu đã cache an toàn | **Không** | Chưa thể kiểm tra, nút Thử lại. |

### 4.1. Terminal state không bị dữ liệu cũ đảo ngược

Với workflow của bài, **COMPLETED, CANCELLED, EXPIRED, REVOKED và DELETED** là các trạng thái kết thúc của phiên **cũ**. Một response ACTIVE revision=5 đến sau COMPLETED revision=8 không được làm UI quay về ACTIVE. Nếu domain cần khôi phục, dùng **operation rõ ràng, resource revision cao hơn và audit**, hoặc tạo resource mới; không coi mở lại bề mặt OS là một yêu cầu khôi phục tự động.

### 4.2. Không coi tất cả terminal là một kết quả

COMPLETED có thể cho xem kết quả; CANCELLED có thông điệp khác; EXPIRED có thể cho gia hạn bằng operation **mới**; REVOKED/DELETED cần tránh lộ dữ liệu của account khác. Một màn generic “Đã kết thúc” có thể là layout chung, nhưng **nội dung và action phải phụ thuộc trạng thái và quyền thực tế**.

### 4.3. Cấm tự Resume khi mở notification

Đặc biệt khi notification chứa nút **Tiếp tục**, app **không được tự gọi Resume trong onCreate/onOpenURL**. Nút cũ được hiểu là **ý định xem/đi tới ngữ cảnh**, sau đó app kiểm quyền/state. Nếu thực sự muốn tạo một action mutation, backend vẫn bắt buộc kiểm **expectedRevision và state=ACTIVE** tại điểm commit.

## 5. Sơ đồ xử lý mọi đường vào OS

~~~mermaid
flowchart TD
    A["Tap notification/widget/Live Activity"] --> B["Parse entry: ID + source + action + emitted revision"]
    B --> C{"Cú pháp & nguồn entry hợp lệ?"}
    C -- "Không" --> D["Safe fallback: màn danh sách"]
    C -- "Có" --> E["Đọc current authenticated session"]
    E --> F{"Đã login?"}
    F -- "Không" --> G["Login; giữ pending route tối thiểu, không giữ quyền"]
    F -- "Có" --> H["Resolve state bằng repository/server"]
    G --> H
    H --> I{"Kết quả"}
    I -- "ACTIVE authorized" --> J["Open current detail; kiểm state trước mọi mutation"]
    I -- "COMPLETED/CANCELLED/EXPIRED" --> K["Màn terminal read-only"]
    I -- "FORBIDDEN/REVOKED" --> L["Không có quyền; không lộ dữ liệu"]
    I -- "DELETED/NOT_FOUND" --> M["Không còn khả dụng; điều hướng an toàn"]
    I -- "Offline/unknown" --> N["Chưa xác minh; không Resume; retry"]
    J --> O["Refresh notification/widget nếu thích hợp"]
    K --> O
    L --> O
    M --> O
    N --> O
~~~

### 5.1. Một cổng điều phối, nhiều adapter

Android Intent, Android Glance widget action, iOS UNNotificationResponse, WidgetKit URL và ActivityKit tap **cùng tạo một EntryRequest**. Chúng **không được mang quyền quyết định trạng thái**. Tầng domain giải quyết status/authorization và trả về một **EntryResolution**, còn tầng UI chỉ render.

### 5.2. Ghi nhận tap không tự tạo side effect nghiệp vụ

Event “notification tapped” có thể được ghi analytics giảm nhạy cảm. Nhưng **không tự gửi yêu cầu start/resume/approve/cancel** chỉ vì OS gửi Intent. Một OS callback có thể lặp hoặc bị chuyển giao lại sau process recreation; idempotency và explicit confirmation vẫn cần cho hành động có tác dụng.

## 6. Hợp đồng EntryRequest độc lập nền tảng

Một route tối thiểu:

~~~json
{
  "entryId": "ENTRY-42-OPEN",
  "source": "android_notification",
  "resourceType": "field_session",
  "resourceId": "TASK-42",
  "displayedRevision": 5,
  "requestedAction": "open",
  "ownerHint": "USER-A"
}
~~~

**ownerHint, displayedRevision và requestedAction đều là dữ liệu không đáng tin**. Chúng hỗ trợ telemetry/hướng điều hướng, không xác thực quyền. Không nhúng access token, địa chỉ, dữ liệu nội bộ hay toàn bộ JSON bản ghi vào PendingIntent/notification/URL widget. Dùng ID mờ, kiểm kích thước và phiên bản schema khi parse.

### 6.1. ID phải có phạm vi và phân biệt resource

**TASK-42** trong ví dụ là ID trong namespace **field_session**. Không lấy cùng chuỗi rồi truy vấn bảng **payment** hoặc **account** tùy ý. Nếu có nhiều tenant/project, API phải kiểm scope bằng authenticated claims, không chỉ dựa vào resource ID từ deep link.

### 6.2. Replay và dedupe

Một tap đôi, Android Activity recreation, iOS scene activation và callback navigation có thể khiến cùng entry đến hai lần. Có thể dedupe **các lệnh navigate đang xử lý** bằng entry ID/in-flight key trong một phiên UI, nhưng không nên chặn người dùng **cố ý mở lại màn read-only lần khác**. Bất cứ mutation thật nào phải có **operation ID idempotent riêng**.

## 7. Bốn nguồn dữ liệu và độ tin cậy của chúng

| Nguồn | Dùng để | Không dùng để |
|---|---|---|
| **Notification/widget payload** | Nhận diện resource và nguồn tương tác | Quyết định status hoặc user quyền. |
| **Local cached terminal state** | Hiển thị nhanh trạng thái kết thúc đã từng xác minh, offline fallback an toàn | Suy một active snapshot cũ vẫn được Resume. |
| **API snapshot hiện hành** | Hiển thị trạng thái server và điều hướng sau auth | Bỏ qua kiểm version khi user thực thi mutation sau khi fetch. |
| **API mutate-if-active** | Bảo vệ hành động Resume/Complete bằng auth, expectedRevision và transaction | Tin rằng client đã kiểm một lần thì server có thể bỏ kiểm. |

### 7.1. Cache terminal có thể dùng để hạ quyền, không nâng quyền

Nếu local DB đã lưu **COMPLETED revision=8** cho TASK-42, nhưng app offline và widget cũ nói ACTIVE revision=6, có thể **tắt nút Resume** và hiển thị kết thúc từ dữ liệu đã xác minh. Ngược lại, nếu cache ACTIVE revision=6 còn server chưa truy vấn được, **không được giả Active là chắc chắn hiện hành** để gửi mutation trong môi trường offline.

### 7.2. Cơ chế bất biến cần có dữ liệu tin cậy

Chỉ áp nguyên tắc “terminal không tự hồi sinh” nếu domain định nghĩa terminal là **absorbing**. Nếu quy trình cho phép reopening hợp pháp, nên dùng event **REOPENED** được ghi audit và revision cao, hoặc một resource instance mới. **Không từ chối vĩnh viễn một reopen thật chỉ vì client giữ cache terminal cũ**; cần reconciliation theo hợp đồng server.

## 8. Backend API: đọc trạng thái và mutation phải tách rời

Một endpoint truy vấn sau khi người dùng chạm:

~~~http
GET /v1/field-sessions/TASK-42
Authorization: Bearer <CURRENT_USER_SESSION>
Accept: application/json
~~~

**Với USER-A được xác thực**, server có thể trả:

~~~json
{
  "id": "TASK-42",
  "state": "COMPLETED",
  "revision": 8,
  "endedAt": "2026-12-10T09:12:00Z",
  "canViewResult": true,
  "canResume": false,
  "nextActions": ["view_result", "create_new_session"]
}
~~~

**Với USER-B**, endpoint có thể trả **403 Forbidden hoặc 404 Not Found** theo chính sách chống suy đoán sự tồn tại; không trả metadata của A trong body lỗi. **Authorization: Bearer** chỉ là placeholder, không đưa access token thật vào notification hay widget.

### 8.1. HTTP 410 Gone không phải lựa chọn bắt buộc cho mọi terminal

**410 Gone** phù hợp khi tài nguyên không còn sẵn theo hợp đồng API. Nhưng một phiên **COMPLETED** vẫn có thể tồn tại để xem kết quả; **GET 200 với state=COMPLETED** thường hợp lý hơn cho ví dụ. Không ánh xạ **COMPLETED=410** một cách máy móc, cũng không biến mọi 404 thành thông báo “đã hoàn tất”.

### 8.2. Endpoint mutation có conditional semantics

~~~http
POST /v1/field-sessions/TASK-42/resume
Authorization: Bearer <CURRENT_USER_SESSION>
If-Match: "rev-8"
Idempotency-Key: RESUME-TASK42-REQUEST1
~~~

Với TASK-42 COMPLETED, backend từ chối (ví dụ **409 Conflict** theo business contract) dù request có đúng auth. Với resource đang ACTIVE nhưng revision không khớp, có thể trả **412 Precondition Failed** nếu dùng HTTP conditional headers đúng. Không coi 409/412 là lỗi mạng rồi retry vô hạn.

### 8.3. Kiểm ngay trong transaction server

~~~sql
-- Pseudocode transaction cho trạng thái ACTIVE,
-- không phải toàn bộ schema production.
BEGIN;
UPDATE field_sessions
SET revision = revision + 1, updated_at = CURRENT_TIMESTAMP
WHERE owner_user_id = :authenticated_user
  AND session_id = :session_id
  AND state = 'ACTIVE'
  AND revision = :expected_revision;
-- Kiểm affectedRows = 1 trước khi thực hiện side effect.
-- Dùng idempotency table/transaction cho mutation thật.
COMMIT;
~~~

**Đây là khung bảo vệ condition**, không phải business implementation Resume hoàn chỉnh. Nếu domain đã COMPLETED, câu UPDATE tác động **0 hàng**; không phát sinh side effect. App không được tự cập nhật local state ACTIVE khi server đã từ chối.

## 9. TOCTOU: kiểm state lúc mở chưa đủ để bảo vệ nút thao tác

TOCTOU (time-of-check/time-of-use) xuất hiện khi app:

~~~text
09:30:00 App fetch TASK-42 -> ACTIVE revision=7
09:30:01 App hiển thị nút "Tiếp tục"
09:30:02 Server nhận Complete từ một thiết bị khác -> COMPLETED rev=8
09:30:03 User nhấn Tiếp tục trong app đang hiển thị rev=7
09:30:03 API Resume(expectedRevision=7) -> 409/412, KHÔNG thay state
09:30:04 App reload -> "Phiên đã hoàn tất" rev=8
~~~

**Các mốc là giả định độc lập**, không nối vào fixture chính nơi rev=8 đã kết thúc lúc 09:12. Mục đích chứng minh **read-time validation + commit-time validation** đều cần thiết.

### 9.1. Hai hàng rào không thay thế nhau

**Hàng rào 1:** khi mở notification/widget, resolve status/auth để **không điều hướng sai**. **Hàng rào 2:** khi user chủ động nhấn mutation, server kiểm **state/version/permission lần nữa**, tạo idempotent business effect. Hàng rào 1 giúp UX; hàng rào 2 bảo vệ dữ liệu trong race.

### 9.2. Mutation response đến sau logout

Nếu USER-A bấm một action rồi logout, callback success đến khi USER-B đã đăng nhập, app không được ghi TASK-42 của A vào màn B. Repository và navigation coordinator kiểm **originOwnerID + sessionGeneration** trước khi commit trạng thái local hoặc navigate.

## 10. Version monotonic và terminal precedence trong local cache

Một snapshot có **revision** tăng theo source/tenant/resource; app cần so sánh:

| Local snapshot | Incoming snapshot | Hành động |
|---|---|---|
| ACTIVE rev=5 | COMPLETED rev=8 | Ghi COMPLETED rev=8, render read-only. |
| COMPLETED rev=8 | ACTIVE rev=5 | **Bỏ qua** incoming cũ. |
| ACTIVE rev=6 | ACTIVE rev=7 | Cập nhật nếu cùng owner/source. |
| COMPLETED rev=8 | COMPLETED rev=8 | Không tạo side effect thứ hai; có thể refresh metadata an toàn. |
| COMPLETED rev=8 | ACTIVE rev=9 | **Cần chính sách domain**: chỉ nhận nếu là reopen được server xác nhận; không tự suy hợp lệ. |
| Snapshot A rev=8 | Snapshot B rev=9 | Không so chung nếu owner/resource scope khác; từ chối cross-account. |

### 10.1. Version không phải timestamp ở điện thoại

Đồng hồ thiết bị có thể sai, time zone thay đổi, response network đến đảo thứ tự. **Server revision, ETag hoặc event sequence** là cách đáng tin hơn để so state. Không dùng **lastTappedAt** để suy snapshot nào mới hơn.

### 10.2. Terminal projection cho widget

Nếu server đã ghi rev=8 COMPLETED, một event **StateChanged(TASK-42,rev=8)** có thể cập nhật local cache và yêu cầu widget refresh. Nếu chưa refresh được OS, chạm widget rev=6 vẫn dẫn tới resolver rev=8. **Widget projection là kết quả hiển thị, không phải nguồn sự thật.**

## 11. Lưu dữ liệu terminal có thời hạn và tombstone

Không phải sản phẩm nào cũng lưu phiên đã kết thúc vĩnh viễn. Nếu sau retention, backend xóa hẳn TASK-42, notification/widget cũ vẫn có thể được chạm. Có thể giữ **tombstone tối thiểu**:

~~~json
{
  "resourceId": "TASK-42",
  "terminalKind": "DELETED",
  "revision": 9,
  "deletedAt": "2027-01-10T00:00:00Z",
  "contentAvailable": false
}
~~~

**Mốc xóa là một nhánh giả định khác**, không thêm vào timeline 10/12/2026 của fixture. Tombstone nên giảm nhạy cảm, có retention/permission riêng và tránh cho người lạ suy đoán tài nguyên tồn tại. Với user không được xem, trả 403/404 theo contract thay vì tombstone đầy đủ.

### 11.1. Đừng tự tạo lại khi GET 404

Nếu user chạm notification cũ mà resource không còn, không coi đó là yêu cầu **CreateSession(TASK-42)**. Điều hướng về danh sách hoặc màn “Không còn khả dụng” với action tạo phiên **mới có ID khác**; không hồi sinh dữ liệu đã xóa trái ý người dùng.

### 11.2. Ngay cả lịch sử đã kết thúc cũng cần auth

Lý do kết thúc, thời gian, địa chỉ làm việc hoặc kết quả báo cáo có thể nhạy cảm. Màn COMPLETED không có quyền mặc định cho mọi người chỉ vì không còn thao tác. Kiểm authorization trước khi đọc lịch sử, không để widget hoặc notification body chứa dữ liệu đó khi thiết bị chuyển tài khoản.

## 12. Android: notification PendingIntent mở đúng màn nhưng không tự Resume

Android đặt nội dung tap trong một **PendingIntent**. Khi user nhấn notification, OS có thể mở Activity dù process ứng dụng đã chết; Intent chỉ mang **resource ID, source và emittedRevision**, không chứa dữ liệu nhạy cảm hoặc quyền thao tác.

~~~kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.core.app.TaskStackBuilder

fun sessionNotificationTapIntent(
    context: Context,
    taskId: String,
    notificationId: Int,
    emittedRevision: Long
): PendingIntent {
    require(taskId.matches(Regex("[A-Za-z0-9-]{1,80}")))

    val entryIntent = Intent(context, MainActivity::class.java).apply {
        action = "com.example.fieldnotes.OPEN_SESSION"
        // Intent data góp phần phân biệt PendingIntent;
        // không đưa token, email hay quyền vào URI.
        data = Uri.Builder()
            .scheme("fieldnotes")
            .authority("session")
            .appendPath(taskId)
            .appendQueryParameter("source", "notification")
            .build()
        putExtra("entry_revision", emittedRevision)
    }

    return TaskStackBuilder.create(context).run {
        addNextIntentWithParentStack(entryIntent)
        getPendingIntent(
            notificationId,
            PendingIntent.FLAG_UPDATE_CURRENT or
                PendingIntent.FLAG_IMMUTABLE
        ) ?: error("Cannot create notification PendingIntent")
    }
}
~~~

**MainActivity là Activity của dự án**, cần khai báo trong Manifest và cấu hình navigation phù hợp; snippet không gồm project hoàn chỉnh. **TaskStackBuilder** sử dụng parent stack từ Manifest để Back đưa người dùng qua luồng bình thường. Với ứng dụng single-Activity + Navigation Compose, xây back stack tương thích root/navigation graph thay vì tạo chuỗi Activity không tồn tại.

### 12.1. Vì sao phải có data URI hoặc requestCode riêng?

Android **PendingIntent identity không dựa trên extras**. Nếu dùng cùng requestCode, action, component và data cho TASK-41/TASK-42 mà chỉ khác extra taskId, hệ thống có thể tái sử dụng PendingIntent. **FLAG_UPDATE_CURRENT** khi đó thay extras, làm notification cũ mở nhầm task mới. Chọn **unique data URI theo resource/action** hoặc requestCode ổn định không đụng nhau, và kiểm cả trường hợp nhiều notification song song.

### 12.2. FLAG_IMMUTABLE không có nghĩa data sẽ không bao giờ cũ

FLAG_IMMUTABLE bảo vệ người gọi PendingIntent bên ngoài không sửa Intent khi gửi. **Ứng dụng tạo PendingIntent vẫn có thể cập nhật extras với FLAG_UPDATE_CURRENT** theo Android API. Flag này **không tự kiểm TASK-42 đã COMPLETED**; resolver vẫn là lớp bảo vệ trạng thái.

### 12.3. FLAG_MUTABLE chỉ khi thực sự cần

Với notification tap thông thường, **FLAG_IMMUTABLE** là lựa chọn mặc định. Những tính năng như inline reply có thể cần mutable theo API; không cấp mutable rộng cho một PendingIntent mang action nhạy cảm mà không cần. Trên Android 12/API 31+ phải khai báo mutability rõ cho target SDK tương ứng.

## 13. Android: nhận Intent ở lần mở đầu và onNewIntent

Activity có thể nhận entry qua **onCreate** khi process khởi động lại hoặc **onNewIntent** khi instance đang hoạt động được tái sử dụng theo launch mode. Cả hai phải đưa vào **một router**, không viết hai nhánh điều hướng khác nhau.

~~~kotlin
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity

data class AndroidEntry(
    val taskId: String,
    val displayedRevision: Long,
    val source: String
)

fun parseAndroidEntry(intent: Intent?): AndroidEntry? {
    val uri: Uri = intent?.data ?: return null
    if (uri.scheme != "fieldnotes" || uri.host != "session") {
        return null
    }
    val path = uri.pathSegments
    if (path.size != 1) return null
    val id = path.single()
    if (!id.matches(Regex("[A-Za-z0-9-]{1,80}"))) {
        return null
    }
    val source = uri.getQueryParameter("source") ?: "unknown"
    if (source !in setOf("notification", "widget")) return null
    return AndroidEntry(
        taskId = id,
        displayedRevision = intent.getLongExtra(
            "entry_revision", -1L
        ),
        source = source
    )
}

// MainActivity trong dự án thực cần đồng bộ với NavHost/ViewModel.
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        receiveEntry(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        receiveEntry(intent)
    }

    private fun receiveEntry(incoming: Intent?) {
        val entry = parseAndroidEntry(incoming) ?: return
        // Đưa vào EntryCoordinator thuộc lifecycle ViewModel/app scope:
        // 1. current authenticated session
        // 2. fetch authoritative state
        // 3. route based on ACTIVE/terminal/forbidden/offline
        // 4. không gọi Resume chỉ vì entry nhận được.
        // Không khởi chạy HTTP bằng một coroutine không có owner ở đây.
    }
}
~~~

**Mã này chỉ minh họa parse và nơi chuyển giao entry**, không triển khai UI/NavHost hoặc EntryCoordinator. Trong một project thật, cần xử lý Activity recreation, cấu hình launchMode, notification taps khi app background và route dedupe theo current lifecycle. Không biến MainActivity thành một background service.

### 13.1. Mọi URI bên ngoài đều phải được xem là untrusted

Không chỉ PendingIntent do app tự tạo có thể dẫn đến Activity; exported deep-link Activity có thể nhận input từ app khác. Sử dụng **explicit component** khi tạo PendingIntent nội bộ; với external App Links, cần domain verification và **vẫn phải xác thực API**. Chỉ cho phép resource type/URI/path/query dự kiến, giới hạn độ dài, không thực thi lệnh nhận từ parameter.

### 13.2. Điều hướng và Back

Nếu TASK-42 COMPLETED, màn kết quả nên thuộc luồng **Danh sách → Chi tiết → Kết quả**, để Back trở về nơi hợp lý. Không điều hướng tới màn editor của phiên đã khóa rồi bật dialog chặn ở trên; cách đó dễ tạo back stack lặp/khó dùng với accessibility.

### 13.3. Không dùng BroadcastReceiver/Service làm trampoline mở Activity

Android hiện đại hạn chế khởi chạy Activity từ background trong nhiều ngữ cảnh. Nếu mục đích tap là mở UI, dùng **PendingIntent.getActivity** hoặc actionStartActivity phù hợp, thay vì phát broadcast rồi mở Activity trong receiver. Receiver có thể xử lý dữ liệu ngắn, nhưng **không thay thế điều hướng từ tương tác trực tiếp**.

## 14. Android App Widget: RemoteViews vẫn có thể hiển thị trạng thái cũ

Widget truyền thống sử dụng **AppWidgetProvider + RemoteViews**. Nên cập nhật giao diện **COMPLETED** khi app biết session kết thúc, nhưng app widget host có thể vẫn giữ một snapshot **ACTIVE** trong một khoảng thời gian. Vì vậy **PendingIntent của widget phải mở lại qua resolver**, bất kể text hiện trên widget.

~~~kotlin
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.widget.RemoteViews

fun renderTaskWidget(
    context: Context,
    widgetId: Int,
    taskId: String,
    displayedRevision: Long,
    textForDisplay: String
) {
    val views = RemoteViews(
        context.packageName,
        R.layout.widget_session
    )
    views.setTextViewText(R.id.widget_status, textForDisplay)

    val intent = Intent(context, MainActivity::class.java).apply {
        action = "com.example.fieldnotes.OPEN_SESSION"
        data = Uri.Builder()
            .scheme("fieldnotes")
            .authority("session")
            .appendPath(taskId)
            .appendQueryParameter("source", "widget")
            .appendQueryParameter("widgetId", widgetId.toString())
            .build()
        putExtra("entry_revision", displayedRevision)
    }
    val pending = PendingIntent.getActivity(
        context,
        widgetId,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
    views.setOnClickPendingIntent(R.id.widget_root, pending)
    AppWidgetManager.getInstance(context)
        .updateAppWidget(widgetId, views)
}
~~~

**R.layout.widget_session** và **R.id.widget_root/widget_status** là resource app phải cung cấp; snippet không tự tạo XML, AppWidgetProviderInfo, receiver hoặc permission. Data URI có widgetId làm cho nhiều widget instances khác nhau không vô tình chia sẻ cùng PendingIntent, nhưng **widgetId không phải authentication**.

### 14.1. Dọn widget khi session kết thúc

Khi server xác nhận TASK-42 COMPLETED, app có thể:

1. Commit state terminal vào local DB.
2. Yêu cầu cập nhật đúng widget instances đang hiển thị TASK-42.
3. Render text **Đã hoàn tất** thay vì **Đang thực hiện**, bỏ nút ghi/Resume.
4. Giữ action **Xem kết quả** (mở Activity và kiểm lại trạng thái).

Nếu host chưa nhận update, widget cũ vẫn được chạm an toàn nhờ resolver. **Không gọi updateAppWidget mỗi giây** để ép OS thay mọi snapshot; tôn trọng pin và thiết bị.

### 14.2. Restore widget

Khi widget được phục hồi sau backup, **AppWidgetProvider.onRestored** có thể ánh xạ oldWidgetIds → newWidgetIds. App không nên tự suy quyền USER-A từ widgetId cũ hoặc persisted display data; phải reconcile resource và current account trước khi render thông tin cá nhân.

## 15. Android Jetpack Glance: actionStartActivity và widget state

Với widget viết bằng **Jetpack Glance**, dùng **actionStartActivity** để mở Activity. Tránh dùng **ActionCallback** chỉ nhằm mở Activity gián tiếp qua service/receiver; Android background-activity restrictions có thể ngăn cách làm đó.

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.glance.GlanceModifier
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.provideContent
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.action.actionParametersOf
import androidx.glance.action.actionStartActivity
import androidx.glance.action.clickable
import androidx.glance.layout.Column
import androidx.glance.text.Text
import androidx.glance.action.ActionParameters

private val TaskIdKey = ActionParameters.Key<String>("task_id")

class SessionGlanceWidget : GlanceAppWidget() {
    override suspend fun provideGlance(
        context: android.content.Context,
        id: androidx.glance.GlanceId
    ) {
        // Demo snapshot từ projection an toàn, không fetch trong composable.
        val taskId = "TASK-42"
        provideContent {
            SessionGlanceContent(taskId, "Trạng thái cần kiểm tra")
        }
    }
}

@Composable
private fun SessionGlanceContent(taskId: String, status: String) {
    Column {
        Text(
            text = status,
            modifier = GlanceModifier.clickable(
                actionStartActivity<MainActivity>(
                    parameters = actionParametersOf(
                        TaskIdKey to taskId
                    )
                )
            )
        )
    }
}

class SessionGlanceReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget = SessionGlanceWidget()
}
~~~

**Snippet minh họa Glance action API, chưa phải widget production**. MainActivity phải nhận **TaskIdKey** từ Intent extras và đưa vào cùng EntryCoordinator; ở đây parseAndroidEntry chỉ đọc data URI, nên dự án cần **adapter riêng cho Glance extras** với validation tương đương. Không cho actionStartActivity hoặc actionRunCallback gọi Resume trực tiếp chỉ dựa vào snapshot. Widget projection, user scope và widget instance config cần được đưa vào production thay vì hằng TASK-42.

### 15.1. Không coi Glance như Compose UI liên tục chạy

Glance render vào widget host, không hoạt động như một Composable trong Activity được cập nhật liên tục khi state thay đổi. App có thể yêu cầu **SessionGlanceWidget().update(context, glanceId)** hoặc cập nhật các widget thích hợp khi local DB đổi, nhưng OS vẫn kiểm soát nhiều yếu tố lịch và resources.

### 15.2. Hạn chế callback và work kéo dài

ActionRunCallback phù hợp cho công việc ngắn hoặc yêu cầu refresh, nhưng không nên làm HTTP dài trực tiếp trong callback/widget. Nếu action cần network, enqueue work phù hợp hoặc mở app; khi xử lý server-side mutation vẫn phải auth/state/version guard.

## 16. iOS: UNUserNotificationCenterDelegate tiếp nhận phản hồi

Khi người dùng chạm notification, **UNUserNotificationCenterDelegate** nhận **UNNotificationResponse**. Cách an toàn là **lấy ID tài nguyên tối thiểu, chuyển vào navigation coordinator**, hoàn thành callback theo yêu cầu OS, rồi coordinator xác thực user và fetch trạng thái hiện hành.

~~~swift
import Foundation
import UserNotifications

struct NotificationEntry: Sendable {
    let resourceID: String
    let source: String
}

@MainActor
final class NotificationEntryInbox {
    static let shared = NotificationEntryInbox()
    private(set) var pending: [NotificationEntry] = []

    func enqueue(_ entry: NotificationEntry) {
        pending.append(entry)
        // App coordinator sẽ consume, dedupe và resolve theo auth.
    }
}

final class FieldNotesNotificationDelegate: NSObject,
    UNUserNotificationCenterDelegate {

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        didReceive response: UNNotificationResponse,
        withCompletionHandler completionHandler:
            @escaping () -> Void
    ) {
        let info = response.notification.request.content.userInfo
        if let resourceID = info["resource_id"] as? String,
           resourceID.range(
                of: "^[A-Za-z0-9-]{1,80}$",
                options: .regularExpression
           ) != nil {
            Task { @MainActor in
                NotificationEntryInbox.shared.enqueue(
                    NotificationEntry(
                        resourceID: resourceID,
                        source: "ios_notification"
                    )
                )
            }
        }
        completionHandler()
    }
}
~~~

**Ví dụ chỉ minh họa OS delegate → inbox**, không tự mở màn hay gọi server. Ứng dụng phải gán **UNUserNotificationCenter.current().delegate** khi khởi động, xử lý actionIdentifier (tap bình thường, dismiss, custom actions) theo policy, và có coordinator consume inbox sau khi auth/UI sẵn sàng. Nếu cần bảo đảm event không mất khi process chết sau completion, lưu **route intent tối thiểu vào persistent storage** trước completion hoặc thiết kế phục hồi bằng launch context phù hợp; không chỉ dùng array RAM như production.

### 16.1. iOS có overload async

Theo tài liệu Apple, **userNotificationCenter(_:didReceive:withCompletionHandler:)** có dạng completion handler và có thể có overload **async** trong SDK tương ứng. Không triển khai cả hai theo cách khiến cùng event được xử lý hai lần. Với dạng completion handler, **phải gọi completionHandler** và không chờ vô hạn một API network trong callback.

### 16.2. Notification action có thể được thực thi ở background

Một custom action từ notification có thể gọi app khi app không hiện foreground. Nếu action có nghĩa **Hoàn tất** hoặc **Tiếp tục**, app phải kiểm auth/state và gửi mutation idempotent có điều kiện, **không chấp nhận vì actionIdentifier khớp**. Với dữ liệu nhạy cảm, cân nhắc yêu cầu mở app để xác nhận khi user đang đăng nhập.

### 16.3. Local/remote notification đều cũ được

Notification local do app lên lịch trước khi TASK-42 kết thúc cũng có thể tồn tại như APNs remote notification. Khi TASK-42 kết thúc, app có thể gỡ các pending/delivered notifications thuộc resource theo identifier, nhưng **không đảm bảo thu hồi một thông báo đã được user thấy**.

## 17. iOS WidgetKit: timeline là snapshot, không phải live database query

**WidgetKit** quản lý widget thông qua **TimelineEntry** và timeline provider. App extension không chạy liên tục. Apple cho phép app gọi **WidgetCenter.shared.reloadTimelines(ofKind:)** khi dữ liệu đổi, nhưng **widget host và OS có ngân sách làm mới**; không thể hứa widget sẽ đổi từ ACTIVE sang COMPLETED đúng giây TASK-42 kết thúc.

### 17.1. Một widget tối thiểu có URL mở app

~~~swift
import SwiftUI
import WidgetKit

struct SessionWidgetEntry: TimelineEntry {
    let date: Date
    let resourceID: String
    let displayedRevision: Int
    let displayText: String
}

struct SessionTimelineProvider: TimelineProvider {
    func placeholder(in context: Context) -> SessionWidgetEntry {
        SessionWidgetEntry(
            date: .now,
            resourceID: "TASK-42",
            displayedRevision: 6,
            displayText: "Đang xử lý"
        )
    }

    func getSnapshot(
        in context: Context,
        completion: @escaping (SessionWidgetEntry) -> Void
    ) {
        completion(placeholder(in: context))
    }

    func getTimeline(
        in context: Context,
        completion: @escaping (Timeline<SessionWidgetEntry>) -> Void
    ) {
        // Demo. Production: đọc projection đã được phân quyền
        // từ App Group hoặc nguồn hợp lệ, không hardcode TASK-42.
        let entry = placeholder(in: context)
        completion(
            Timeline(
                entries: [entry],
                policy: .after(Date(timeIntervalSinceNow: 30 * 60))
            )
        )
    }
}

struct SessionWidgetView: View {
    let entry: SessionWidgetEntry

    var body: some View {
        VStack(alignment: .leading) {
            Text("FieldNotes")
            Text(entry.displayText)
        }
        .widgetURL(
            URL(string: "fieldnotes://session/" + entry.resourceID)
        )
    }
}

struct SessionStatusWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(
            kind: "com.example.fieldnotes.session",
            provider: SessionTimelineProvider()
        ) { entry in
            SessionWidgetView(entry: entry)
        }
        .configurationDisplayName("Trạng thái phiên")
        .description("Mở phiên gần đây trong FieldNotes")
    }
}
~~~

**Tất cả entry trong snippet là placeholder**, không phải dữ liệu thực. Khi production, widget nên có entry **LoggedOut/NoActiveSession/Completed** và đọc projection đã được phân vùng theo profile từ App Group nếu cần chia sẻ giữa app và extension. **Người dùng chạm widget rev=6 phải được app resolve lại rev=8**; widgetURL chỉ là deep link.

### 17.2. Timeline sau 30 phút không có nghĩa cập nhật đúng 30 phút

**TimelineReloadPolicy.after(...)** cho WidgetKit biết mốc có thể yêu cầu timeline mới, không phải timer chính xác. Reload còn chịu battery và hệ thống. Khi TASK-42 kết thúc, app gọi **WidgetCenter.shared.reloadTimelines(ofKind:)** để đề nghị refresh, nhưng vẫn phải chuẩn bị cho trường hợp widget cũ được chạm trước khi repaint.

### 17.3. Không lộ nội dung private trong widget khi đổi account

Widget có thể tiếp tục hiển thị snapshot user A ngay cả khi B đang dùng máy. Nội dung widget nhạy cảm cần được giới hạn, thay bằng trạng thái trung tính hoặc xóa projection thuộc A khi logout. **App Group storage không phải nguồn xác thực quyền**; extension chỉ được đọc dữ liệu đã được sản phẩm chọn chia sẻ và giảm nhạy cảm.

## 18. iOS: onOpenURL đưa widget và Live Activity vào cùng router

Theo tài liệu Apple, một widget sử dụng **widgetURL** hoặc **Link** có thể mở scene cụ thể trong app. Với SwiftUI, **onOpenURL** là một trong các entry points cần hỗ trợ.

~~~swift
import Foundation
import SwiftUI

struct SessionDeepLink: Equatable {
    let resourceID: String
}

func parseSessionURL(_ url: URL) -> SessionDeepLink? {
    guard url.scheme == "fieldnotes",
          url.host == "session" else {
        return nil
    }
    let path = url.pathComponents.filter { $0 != "/" }
    guard path.count == 1 else { return nil }
    let id = path[0]
    guard id.range(
        of: "^[A-Za-z0-9-]{1,80}$",
        options: .regularExpression
    ) != nil else { return nil }
    return SessionDeepLink(resourceID: id)
}

struct FieldNotesRootView: View {
    var body: some View {
        Text("FieldNotes")
            .onOpenURL { url in
                guard let route = parseSessionURL(url) else {
                    return
                }
                // Chuyển route.resourceID tới coordinator thuộc app scope.
                // Không điều hướng tới màn sửa trước khi resolve auth/state.
                _ = route
            }
    }
}
~~~

**Bản root view là ví dụ parse**, không phải màn điều hướng hoàn chỉnh. Ứng dụng cần đăng ký URL scheme hoặc Associated Domains/Universal Links nếu sử dụng; với widget URL riêng, tuyệt đối không cho phép URL query chứa bearer token. Một external deep link cũng có thể tới từ app khác, nên **validate URI vẫn phải làm trước API**, không được coi custom URL scheme là chứng cứ nguồn tin cậy.

### 18.1. Cold start và nhiều scene

Khi app chưa chạy, route có thể tới lúc authentication state chưa khôi phục xong. Ghi **pending route tối thiểu** vào coordinator, hiển thị Loading/Login, rồi resolve sau khi session được xác minh. Trên iPad hoặc đa cửa sổ, có thể có **nhiều scene**, không tự giả một singleton navigation state luôn điều khiển đúng cửa sổ; cần policy xác định scene đích hoặc dùng router theo scene.

### 18.2. Navigation race

Hai taps gần nhau có thể khởi phát hai fetch. Nếu người dùng chạm N-42 rồi W-99, response của N-42 đến muộn không được ghi đè màn đang xem W-99 ngoài ý muốn. Dùng request generation hoặc cancel in-flight navigation đúng ngữ nghĩa; việc cancel một fetch không hủy business state trên server.

## 19. iOS ActivityKit: Live Activity ended vẫn có thể hiện

**ActivityKit Live Activity** không phải WidgetKit timeline thông thường. Khi nhiệm vụ kết thúc, app nên **end Live Activity** và cung cấp **final content state**, nhưng một Live Activity đã ended **có thể vẫn xuất hiện trên Lock Screen** cho tới khi người dùng hoặc OS loại bỏ theo dismissal policy.

~~~swift
import ActivityKit
import Foundation

struct SessionActivityAttributes: ActivityAttributes {
    struct ContentState: Codable, Hashable {
        var statusText: String
        var isTerminal: Bool
    }

    var resourceID: String
}

func finishSessionLiveActivity(
    activity: Activity<SessionActivityAttributes>
) async {
    let finalState = SessionActivityAttributes.ContentState(
        statusText: "Phiên đã hoàn tất",
        isTerminal: true
    )
    let finalContent = ActivityContent(
        state: finalState,
        staleDate: nil
    )
    await activity.end(
        finalContent,
        dismissalPolicy: .default
    )
}
~~~

**Đây là hàm kết thúc khi app đã được server xác nhận terminal**, không phải hàm kết thúc mọi activity trong hệ thống. App phải quản lý đúng activity instance/resource owner, xây ActivityConfiguration view và các quyền/capability cần thiết. Với SDK mới dùng **end(_:dismissalPolicy:)**, không dùng overload **end(using:dismissalPolicy:)** đã deprecated.

### 19.1. ended, dismissed và stale là những trạng thái khác nhau

Theo ActivityKit, **ended** nghĩa activity đã kết thúc nhưng có thể còn hiển thị; **dismissed** là đã không còn thấy; **stale** nghĩa nội dung cũ. Ba trạng thái này **không tự thay** cho **business status** của TASK-42. Nếu Live Activity vẫn hiển thị, chạm vào nó vẫn phải resolve resource/auth.

### 19.2. Remote updates đến muộn

Nếu push update cũ ACTIVE đến sau final update COMPLETED, backend phải có **event order/version** và không phát lại trạng thái cũ sau terminal. Client có thể dùng revision để bỏ update cũ, nhưng **chỉ dựa vào thứ tự nhận push là không đủ**. Khi app được mở, truy vấn server authoritative.

## 20. Dọn bề mặt OS khi phiên kết thúc nhưng vẫn giữ fallback

| Bề mặt | Điều có thể thực hiện | Không được hứa |
|---|---|---|
| **Android NotificationManager** | Update cùng notification ID/tag sang “Đã hoàn tất” hoặc cancel theo policy | Mọi notification đã từng xem sẽ biến mất ngay. |
| **Android AppWidgetManager** | Cập nhật widget instances hiển thị TASK-42 sang read-only | Host sẽ repaint đúng giây. |
| **Android Glance** | Request update widget instance/nhóm liên quan | Glance composable chạy liên tục như Activity. |
| **iOS UNUserNotificationCenter** | Remove pending/delivered notifications theo identifiers | Thu hồi một thông báo đã hiện trên màn khóa từ trước. |
| **iOS WidgetCenter** | Reload đúng kind/all timelines khi projection đổi | Reload ngay hoặc được chạy không giới hạn quota. |
| **iOS ActivityKit** | End activity với final content + dismissal policy | Ended nghĩa lập tức biến mất hoàn toàn. |

### 20.1. Cập nhật OS là tối ưu UX, không phải hàng rào bảo mật

Nếu lời gọi cancel notification thất bại hoặc WidgetKit trì hoãn reload, app **vẫn phải ngăn Resume khi người dùng nhấn**. Do đó, trình tự quan trọng là **server terminal commit → local terminal projection → request OS UI update → re-entry validation**, không đặt tính đúng dựa vào bước request update vốn có thể không chạy ngay.

### 20.2. Dọn theo resource và owner

Logout USER-A không được xóa nhầm notification/widget của USER-B nếu hai phiên đang chạy trên cùng app. Dùng **tag/notification ID, widget instance config, resource key, account scope và session generation**. Android cancelAll chỉ phù hợp khi policy muốn xóa toàn bộ notification thuộc app, không phải một callback logout cũ đến sau khi B đã login.

### 20.3. Đừng để notification cũ chứa mutation action không còn đúng

Sau TASK-42 COMPLETED, update notification từ **Tiếp tục** sang **Xem kết quả** nếu sản phẩm phù hợp; remove custom action **Hoàn tất** nếu đã hết hiệu lực. Tuy vậy, PendingIntent/action cũ có thể vẫn được gửi do race, nên server-side conditional mutation còn bắt buộc.

## 21. Kotlin domain: một EntryResolver không phụ thuộc Android SDK

Đưa logic trạng thái ra khỏi Activity, NotificationReceiver và WidgetProvider để có thể test không cần thiết bị. Code sau định nghĩa một hợp đồng tối thiểu; repository triển khai thật phải đọc server bằng credential hiện hành, xác minh scope và có dữ liệu local cache theo policy.

~~~kotlin
enum class FieldSessionState {
    ACTIVE, COMPLETED, CANCELLED, EXPIRED, REVOKED, DELETED
}

data class ViewerSession(
    val userId: String,
    val generation: Long
)

data class FieldSessionSnapshot(
    val id: String,
    val ownerId: String,
    val state: FieldSessionState,
    val revision: Long
)

sealed interface SessionLookup {
    data class Found(
        val snapshot: FieldSessionSnapshot
    ) : SessionLookup
    data class Offline(
        val verifiedCachedSnapshot: FieldSessionSnapshot?
    ) : SessionLookup
    data object Forbidden : SessionLookup
    data object NotFound : SessionLookup
}

interface CurrentSession {
    fun read(): ViewerSession?
}

interface SessionLookupRepository {
    suspend fun findForViewer(
        resourceId: String, viewer: ViewerSession
    ): SessionLookup
}

sealed interface EntryDestination {
    data object LoginRequired : EntryDestination
    data object InvalidRoute : EntryDestination
    data object Forbidden : EntryDestination
    data object NotFound : EntryDestination
    data object OfflineUnverified : EntryDestination
    data object Superseded : EntryDestination
    data class ActiveDetail(
        val resourceId: String,
        val revision: Long
    ) : EntryDestination
    data class EndedDetail(
        val resourceId: String,
        val state: FieldSessionState,
        val revision: Long,
        val fromVerifiedCache: Boolean
    ) : EntryDestination
}

fun FieldSessionState.isTerminal(): Boolean = this !=
    FieldSessionState.ACTIVE
~~~

### 21.1. View state khác mutation permission

**ActiveDetail** chỉ cho phép hiển thị chi tiết và cân nhắc nút hành động, **không xác nhận lệnh Resume đã được thực hiện**. Nếu người dùng chọn action, backend còn phải xác minh **state=ACTIVE** và **expectedRevision** tại transaction. Tránh đặt tên result kiểu **CanResume=true** mà frontend có thể tin như một quyền vĩnh viễn.

### 21.2. OfflineVerifiedCache phải có owner chính xác

Không lấy cache chỉ theo TASK-42 trên một máy dùng chung nhiều tài khoản. Snapshot phải được phân vùng theo **owner/session**, có nguồn gốc tin cậy và revision; chỉ cho phép read-only nếu terminal được xác thực trước đó, chưa bị xóa/revoke và retention còn phù hợp.

## 22. Kotlin resolver: kiểm session lại sau await

~~~kotlin
class FieldSessionEntryResolver(
    private val sessions: CurrentSession,
    private val repository: SessionLookupRepository
) {
    suspend fun resolve(resourceId: String): EntryDestination {
        if (!resourceId.matches(Regex("[A-Za-z0-9-]{1,80}"))) {
            return EntryDestination.InvalidRoute
        }
        val atStart = sessions.read()
            ?: return EntryDestination.LoginRequired

        val result = repository.findForViewer(
            resourceId, atStart
        )

        // A logout và B login trong lúc request đang chờ?
        if (sessions.read() != atStart) {
            return EntryDestination.Superseded
        }

        return when (result) {
            SessionLookup.Forbidden -> EntryDestination.Forbidden
            SessionLookup.NotFound -> EntryDestination.NotFound
            is SessionLookup.Found -> {
                val snapshot = result.snapshot
                if (snapshot.ownerId != atStart.userId ||
                    snapshot.id != resourceId) {
                    EntryDestination.Forbidden
                } else if (snapshot.state ==
                    FieldSessionState.REVOKED) {
                    EntryDestination.Forbidden
                } else if (snapshot.state ==
                    FieldSessionState.DELETED) {
                    EntryDestination.NotFound
                } else if (snapshot.state.isTerminal()) {
                    EntryDestination.EndedDetail(
                        resourceId, snapshot.state,
                        snapshot.revision,
                        fromVerifiedCache = false
                    )
                } else {
                    EntryDestination.ActiveDetail(
                        resourceId, snapshot.revision
                    )
                }
            }
            is SessionLookup.Offline -> {
                val cached = result.verifiedCachedSnapshot
                if (cached != null &&
                    cached.id == resourceId &&
                    cached.ownerId == atStart.userId &&
                    cached.state in setOf(
                        FieldSessionState.COMPLETED,
                        FieldSessionState.CANCELLED,
                        FieldSessionState.EXPIRED
                    )
                ) {
                    EntryDestination.EndedDetail(
                        resourceId, cached.state,
                        cached.revision,
                        fromVerifiedCache = true
                    )
                } else {
                    EntryDestination.OfflineUnverified
                }
            }
        }
    }
}
~~~

**Đây là một pure domain resolver**, không tự gọi Android API. Repository phải trả **Forbidden** khi backend không cho xem, và chỉ trả **Offline.verifiedCachedSnapshot** nếu có căn cứ local đã kiểm quyền. Mã mẫu mặc định ánh xạ **REVOKED → Forbidden**, **DELETED → NotFound**, kể cả khi API vẫn trả object có status; offline cache của hai trạng thái này không được tiết lộ detail. Production có thể dùng policy 403/404 khác nhưng vẫn phải tránh làm lộ thông tin.

### 22.1. Cancel response đến muộn

Một coroutine có thể bị hủy khi UI đóng, nhưng network callback cũ vẫn có thể được delivery qua lớp khác. Kiểm **atStart generation** sau await là lớp bảo vệ không điều hướng nhầm khi A logout rồi B login. Nếu B logout rồi A login trở lại, generation cũng phải khác; **so mỗi userId thôi chưa đủ**.

### 22.2. Superseded không phải lỗi mạng

Nếu session đổi trước khi API trả về, không tự chạy lại resource A với credential B. Bỏ kết quả hoặc đưa vào route pending được xét lại theo auth hiện hành nếu product có chính sách; tuyệt đối không commit data A vào store B.

## 23. Kotlin/JUnit: kiểm notification/widget cùng đọc được trạng thái cuối

~~~kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class MutableSession(
    var active: ViewerSession?
) : CurrentSession {
    override fun read(): ViewerSession? = active
}

class FakeSessionLookup(
    var lookup: SessionLookup
) : SessionLookupRepository {
    var requestCount = 0
        private set

    override suspend fun findForViewer(
        resourceId: String,
        viewer: ViewerSession
    ): SessionLookup {
        requestCount += 1
        return lookup
    }
}

class OldSurfaceEntryTest {
    private val completed = FieldSessionSnapshot(
        id = "TASK-42",
        ownerId = "USER-A",
        state = FieldSessionState.COMPLETED,
        revision = 8
    )

    @Test
    fun oldNotificationOpensCompletedReadonly() = runTest {
        val session = MutableSession(ViewerSession("USER-A", 1))
        val api = FakeSessionLookup(SessionLookup.Found(completed))
        val resolver = FieldSessionEntryResolver(session, api)

        // Intent N-42 mang rev=5, nhưng resolver đọc server rev=8.
        val result = resolver.resolve("TASK-42")
        assertEquals(
            EntryDestination.EndedDetail(
                "TASK-42", FieldSessionState.COMPLETED, 8,
                fromVerifiedCache = false
            ),
            result
        )
        assertEquals(1, api.requestCount)
    }

    @Test
    fun oldWidgetOpensSameCompletedState() = runTest {
        val session = MutableSession(ViewerSession("USER-A", 1))
        val api = FakeSessionLookup(SessionLookup.Found(completed))
        val result = FieldSessionEntryResolver(session, api)
            .resolve("TASK-42")
        assertTrue(result is EntryDestination.EndedDetail)
        assertEquals(8L, (result as EntryDestination.EndedDetail).revision)
    }

    @Test
    fun userBCannotReadUsersACompletedSession() = runTest {
        val session = MutableSession(ViewerSession("USER-B", 3))
        val api = FakeSessionLookup(SessionLookup.Forbidden)
        assertEquals(
            EntryDestination.Forbidden,
            FieldSessionEntryResolver(session, api)
                .resolve("TASK-42")
        )
    }

    @Test
    fun offlineOldActiveSnapshotCannotAuthorizeResume() = runTest {
        val session = MutableSession(ViewerSession("USER-A", 1))
        val staleActive = completed.copy(
            state = FieldSessionState.ACTIVE,
            revision = 6
        )
        val api = FakeSessionLookup(SessionLookup.Offline(staleActive))
        assertEquals(
            EntryDestination.OfflineUnverified,
            FieldSessionEntryResolver(session, api)
                .resolve("TASK-42")
        )
    }

    @Test
    fun offlineVerifiedTerminalStateIsReadonly() = runTest {
        val session = MutableSession(ViewerSession("USER-A", 1))
        val api = FakeSessionLookup(SessionLookup.Offline(completed))
        assertEquals(
            EntryDestination.EndedDetail(
                "TASK-42", FieldSessionState.COMPLETED, 8,
                fromVerifiedCache = true
            ),
            FieldSessionEntryResolver(session, api)
                .resolve("TASK-42")
        )
    }

    @Test
    fun revokedSessionDoesNotExposeTerminalDetail() = runTest {
        val session = MutableSession(ViewerSession("USER-A", 1))
        val revoked = completed.copy(
            state = FieldSessionState.REVOKED, revision = 9
        )
        val api = FakeSessionLookup(SessionLookup.Found(revoked))
        assertEquals(
            EntryDestination.Forbidden,
            FieldSessionEntryResolver(session, api)
                .resolve("TASK-42")
        )
    }
}
~~~

### 23.1. Đúng nguồn dữ liệu trong test

Hai test notification/widget chỉ khác **nguồn phát EntryRequest** bên ngoài resolver; cùng resource ID và server snapshot phải cho kết quả tương đương. **Revision hiển thị 5/6 không được tự thay server revision=8**. Test này chứng minh route logic, không chứng minh OS chắc chắn giao callback đúng thời gian.

### 23.2. Negative control

Nếu sửa resolver để tin **displayedRevision** hoặc **old displayedState=ACTIVE** và bỏ bước fetch, hai test terminal phải trượt. Nếu bỏ owner guard, test USER-B phải trượt khi fake trả snapshot A. Nếu cho cached ACTIVE dùng làm Resume, offline test phải trượt.

## 24. Kotlin: chủ động đảo thứ tự response và account switch

Kiểm race bằng **CompletableDeferred** và coroutine test scheduler; không dùng Thread.sleep hoặc đợi mạng chập chờn.

~~~kotlin
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.async
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class GatedRepository : SessionLookupRepository {
    val gate = CompletableDeferred<SessionLookup>()

    override suspend fun findForViewer(
        resourceId: String,
        viewer: ViewerSession
    ): SessionLookup = gate.await()
}

class SessionSwitchRaceTest {
    @Test
    fun delayedResponseForADoesNotNavigateB() = runTest {
        val session = MutableSession(
            ViewerSession("USER-A", generation = 1)
        )
        val repo = GatedRepository()
        val resolver = FieldSessionEntryResolver(session, repo)
        val inFlight = async {
            resolver.resolve("TASK-42")
        }

        // Không đợi thời gian; đổi session trước khi mở gate.
        runCurrent()
        session.active = ViewerSession("USER-B", generation = 2)
        repo.gate.complete(
            SessionLookup.Found(
                FieldSessionSnapshot(
                    "TASK-42", "USER-A",
                    FieldSessionState.COMPLETED, 8
                )
            )
        )

        // runCurrent đã đưa request A vào gate trước khi session đổi.
        assertEquals(EntryDestination.Superseded, inFlight.await())
    }
}
~~~

**Điểm bắt buộc để test deterministic:** với StandardTestDispatcher mặc định của runTest, lời gọi async có thể chưa chạy trước khi session đổi. Đoạn test đã gọi **runCurrent() ngay sau tạo inFlight và trước gán session.active=B**; trong triển khai QA thêm assert repository đã nhận request A để xác minh ranh giới. Nếu bỏ runCurrent, test có thể bắt đầu với B rồi kết luận sai.

### 24.1. Vì sao không chỉ hủy coroutine?

Cancellation giúp tránh dùng response cũ, nhưng callback qua API khác vẫn có thể hoàn tất hoặc UI state bị thay bởi một coroutine khác. Kiểm **owner/session generation ở nơi commit UI state** là hàng rào cuối, không dựa hoàn toàn vào việc hủy request thành công.

## 25. Swift domain và XCTest: cùng nguyên tắc trên iOS

Tách logic hiển thị khỏi WidgetKit và UNUserNotificationCenterDelegate. Hàm thuần bên dưới nhận **session trước/sau request**, kết quả đọc từ API có auth và trả route. Đây là phần nền tảng cho test độc lập với hệ điều hành.

~~~swift
import Foundation

struct ViewerIdentity: Equatable {
    let userID: String
    let generation: Int
}

enum IOSSessionState: Equatable {
    case active
    case completed
    case cancelled
    case expired
    case revoked
    case deleted
}

struct VerifiedSessionSnapshot {
    let id: String
    let ownerID: String
    let state: IOSSessionState
    let revision: Int
}

enum VerifiedLookup {
    case found(VerifiedSessionSnapshot)
    case forbidden
    case notFound
    case offline
}

enum SessionRouteResult: Equatable {
    case loginRequired
    case superseded
    case openActive(String, Int)
    case showEnded(String, IOSSessionState, Int)
    case forbidden
    case notFound
    case offlineUnverified
}

func resolveIOSRoute(
    resourceID: String,
    startedFor: ViewerIdentity?,
    currentAfterLookup: ViewerIdentity?,
    lookup: VerifiedLookup
) -> SessionRouteResult {
    guard let startedFor else { return .loginRequired }
    guard startedFor == currentAfterLookup else {
        return .superseded
    }
    switch lookup {
    case .forbidden: return .forbidden
    case .notFound: return .notFound
    case .offline: return .offlineUnverified
    case .found(let data):
        guard data.ownerID == startedFor.userID,
              data.id == resourceID else {
            return .forbidden
        }
        if data.state == .revoked { return .forbidden }
        if data.state == .deleted { return .notFound }
        if data.state == .active {
            return .openActive(resourceID, data.revision)
        }
        return .showEnded(resourceID, data.state, data.revision)
    }
}
~~~

**Function này kiểm domain input đã được API xác minh**, không tin owner của widget URL. Hai trạng thái **REVOKED/DELETED** được ánh xạ mặc định sang Forbidden/NotFound để tránh làm lộ detail; ứng dụng production có thể áp chính sách khác nhưng không được giảm quyền. Nếu muốn hỗ trợ offline verified-terminal cần repository tin cậy và coordinator kiểm race với các scene. Không đặt token/secret trong link.

### 25.1. XCTest: cũ hơn server nhưng không hồi sinh phiên

~~~swift
import XCTest

final class OldSurfaceRouterTests: XCTestCase {
    let a = ViewerIdentity(userID: "USER-A", generation: 1)
    let b = ViewerIdentity(userID: "USER-B", generation: 3)
    let completed = VerifiedSessionSnapshot(
        id: "TASK-42",
        ownerID: "USER-A",
        state: .completed,
        revision: 8
    )

    func testOldNotificationOpensCompleted() {
        XCTAssertEqual(
            resolveIOSRoute(
                resourceID: "TASK-42",
                startedFor: a,
                currentAfterLookup: a,
                lookup: .found(completed)
            ),
            .showEnded("TASK-42", .completed, 8)
        )
    }

    func testOldWidgetOpensCompleted() {
        let result = resolveIOSRoute(
            resourceID: "TASK-42",
            startedFor: a,
            currentAfterLookup: a,
            lookup: .found(completed)
        )
        XCTAssertEqual(
            result, .showEnded("TASK-42", .completed, 8)
        )
    }

    func testAccountSwitchInvalidatesDelayedResponse() {
        XCTAssertEqual(
            resolveIOSRoute(
                resourceID: "TASK-42",
                startedFor: a,
                currentAfterLookup: b,
                lookup: .found(completed)
            ),
            .superseded
        )
    }

    func testBIsNotAuthorizedForAsSession() {
        XCTAssertEqual(
            resolveIOSRoute(
                resourceID: "TASK-42",
                startedFor: b,
                currentAfterLookup: b,
                lookup: .forbidden
            ),
            .forbidden
        )
    }

    func testOfflineDoesNotAuthorizeResume() {
        XCTAssertEqual(
            resolveIOSRoute(
                resourceID: "TASK-42",
                startedFor: a,
                currentAfterLookup: a,
                lookup: .offline
            ),
            .offlineUnverified
        )
    }
}
~~~

### 25.2. Hai nền tảng phải trả cùng quyết định nghiệp vụ

Android Kotlin và iOS Swift có API callback khác nhau, nhưng với cùng input **A auth + TASK-42 COMPLETED rev=8**, cùng trả **EndedDetail/read-only**. Với **B auth + tài nguyên A**, cùng không mở chi tiết. Với **offline và chỉ có ACTIVE rev=6**, cùng không tự Resume.

## 26. Offline-first: những gì có thể hiển thị khi không kiểm được server

| Dữ liệu đang có | Server reachable? | Hành vi an toàn |
|---|---|---|
| Widget ACTIVE rev=6, không cache | Không | “Chưa thể xác minh”, không Resume. |
| Notification ACTIVE rev=5, cache ACTIVE rev=6 | Không | Hiển thị pending/offline, không tạo mutation. |
| Cache **COMPLETED rev=8** được xác minh cho USER-A | Không | Có thể hiển thị terminal read-only nếu quyền cache vẫn hợp lệ. |
| Cache COMPLETED của A, current USER-B | Không | Không hiển thị data A; đòi auth/scope mới. |
| Server 403 cho B | Có | Không lấy cache A làm fallback cho B. |
| Server 404/410 đúng contract | Có | NotFound/Gone; không tự tạo lại. |
| Server 503/timeout | Không chắc | Retry có giới hạn; phân biệt với NotFound. |

### 26.1. Không dùng 503 làm kết luận đã kết thúc

Server lỗi hoặc mất mạng là **UNKNOWN/UNVERIFIED**, không phải COMPLETED. Nếu UI thông báo “Phiên đã kết thúc” chỉ vì không tải được dữ liệu thì người dùng có thể bỏ lỡ phiên đang còn active. Ngược lại, một cache ACTIVE cũ cũng không cho phép thao tác tiếp khi không có chứng cứ server.

### 26.2. Dữ liệu đọc offline có thể cần xóa khi logout

Ngay cả màn terminal cũng có thể chứa dữ liệu nhạy cảm. Khi logout USER-A, cache/index/widget projection của A phải được tách/xóa hoặc khóa lại theo policy. Không dùng old UI cache để cho B xem lịch sử A trong lúc offline.

### 26.3. Nếu offline mutation được phép bởi domain khác

Một số sản phẩm cho phép offline draft và replay sau. Đó là **kiến trúc outbox riêng**, không có nghĩa app được phép Resume TASK-42 hoàn toàn dựa trên notification stale. Mỗi pending mutation khi đồng bộ phải kiểm precondition, auth và version; server có thể từ chối khi resource đã terminal và app cần báo conflict/needs-review thay vì báo success giả.

## 27. Phân biệt notification, widget và Live Activity lifecycle

| Nội dung | Android notification | Android widget | iOS notification | iOS WidgetKit | iOS ActivityKit |
|---|---|---|---|---|---|
| Entry ID | PendingIntent | PendingIntent/Glance Action | UNNotificationResponse | widgetURL/Link | widgetURL/Link |
| Cơ chế hiển thị | NotificationManager/OS | RemoteViews/Glance host | UserNotifications/APNs | Timeline entries | ActivityContent state |
| Update terminal | notify/cancel cùng ID | update widget instances | remove pending/delivered | WidgetCenter reload | activity.end(finalContent) |
| OS có thể giữ UI cũ | Có | Có | Có | Có | Ended vẫn có thể hiện |
| Tap phải reauthorize | **Có** | **Có** | **Có** | **Có** | **Có** |
| Mutation action phải kiểm server | **Có** | **Có** | **Có** | **Có** | **Có** |

### 27.1. Không ép chung một callback kỹ thuật cho mọi OS

Một thư viện cross-platform có thể bọc các entry points, nhưng widget host, notification delegate, ActivityKit lifecycle và Android PendingIntent có các quy tắc riêng. Abstraction chung nên là **EntryRequest → authenticated lookup → EntryDestination**, không giả mọi bề mặt đều có thể được refresh chính xác tức thời.

### 27.2. Plugin không vượt giới hạn OS

Flutter/React Native hay shared Kotlin module không biến widget thành Activity đang sống hoặc bỏ giới hạn WidgetKit reload. Cần adapter native và test thiết bị cho từng nơi hiển thị, nhất là nếu API mới chỉ hỗ trợ từ OS/SDK version cụ thể.

## 28. Quy trình làm mới khi server xác nhận terminal

Một chuỗi hợp lý:

~~~mermaid
sequenceDiagram
    participant Server as Backend
    participant App as Mobile repository
    participant Cache as Local state
    participant OS as Notification / Widget OS
    participant User as Người dùng
    Server->>Server: Commit TASK-42 COMPLETED rev8
    Server-->>App: State update (nếu app được thông báo)
    App->>Cache: Persist terminal rev8
    App->>OS: Request update/cancel old notification and widget
    Note over OS: UI update có thể hoãn theo OS
    User->>OS: Tap N-42 rev5 / W-42 rev6
    OS->>App: EntryRequest TASK-42
    App->>Server: GET TASK-42 with current auth
    Server-->>App: COMPLETED rev8 (hoặc 403 nếu B)
    App-->>User: Read-only completed / Forbidden
~~~

### 28.1. Không giả server push luôn đánh thức app

Thông báo silent/data-only có các giới hạn background delivery trên Android/iOS. Khi app không nhận được terminal event, cache/widget có thể vẫn cũ. **Khi người dùng mở app qua entry**, bắt buộc tự reconcile; không phụ thuộc đã từng nhận một push báo Completed.

### 28.2. Cập nhật widget theo đúng ngữ cảnh

Nếu một user có ba widget khác nhau, chỉ widget đang hiển thị TASK-42 cần nội dung terminal theo resource. Khi app logout, cập nhật widget projections theo owner, không ghi content của B vào một widget cấu hình cho A. WidgetKit timeline reload có thể bị hoãn, vì vậy **tại điểm chạm vẫn phải kiểm quyền**.

### 28.3. Không spam widget reload để đạt “đúng giây”

Apple mô tả budget WidgetKit và Android khuyến nghị giảm các cập nhật quá thường xuyên để tiết kiệm pin. Dùng **event-driven updates khi state đổi**, timeline dự đoán khi có mốc hợp lệ và foreground refresh; không gửi reload liên tục mỗi giây rồi coi đó là giải pháp chống stale.

## 29. Ma trận 60 tình huống nghiệm thu trạng thái kết thúc

**Fixture mặc định** (trừ khi từng case ghi khác): TASK-42 thuộc USER-A, notification N-42 được tạo ACTIVE rev=5 lúc 09:05 UTC, widget W-42 render ACTIVE rev=6 lúc 09:07 UTC, server đã **COMPLETED rev=8 lúc 09:12 UTC**, user A chạm lúc 09:30/09:35 ngày 10/12/2026. **Mỗi ca độc lập** trừ chuỗi event ghi trực tiếp trong cùng hàng. Không cộng dữ kiện của nhánh A/B hoặc trường hợp TOCTOU sang timeline chính.

| Mã | Tình huống đầu vào | Kết quả phải kiểm |
|---|---|---|
| **S01 — Old notification** | A chạm N-42 ACTIVE rev=5 | Resolve server rev=8, hiển thị COMPLETED read-only. |
| **S02 — Old widget** | A chạm W-42 ACTIVE rev=6 | Cùng kết quả COMPLETED rev=8. |
| **S03 — Notification while B active** | B chạm N-42 của A | Forbidden/NotFound, không lộ dữ liệu A. |
| **S04 — Widget while B active** | B chạm W-42 của A | Không mở editor/kết quả A. |
| **S05 — Cold start** | App process đã chết, tap N-42 | Khôi phục session rồi resolve; không tin state RAM cũ. |
| **S06 — Warm start** | Activity đang sống, tap N-42 | onNewIntent/route tương đương cold start. |
| **S07 — Double tap** | Tap N-42 hai lần nhanh | Không hai Resume effects, navigation không trùng. |
| **S08 — Notification + widget taps** | Chạm N-42 rồi W-42 | Cùng trạng thái cuối, không tạo hai phiên. |
| **S09 — Wrong resource ID** | URI không hợp lệ | Safe fallback; không crash và không mở resource khác. |
| **S10 — Foreign resource type** | Route payment bị xử lý như session | Reject resource type, không đọc nhầm bảng. |
| **S11 — Stale owner hint** | ownerHint=A, current=B | Chỉ auth B mới quyết định quyền, không tin ownerHint. |
| **S12 — No login** | Tap N-42 khi session nil | Login/pending route, không fetch private detail trước auth. |
| **S13 — Session A→B while fetching** | Response A đến sau login B | Superseded, không navigate hoặc cache A vào B. |
| **S14 — A logout then A relogin** | Same userId nhưng generation khác | Response phiên A cũ vẫn Superseded. |
| **S15 — 403** | Server từ chối quyền | Forbidden, không fallback cache A cho B. |
| **S16 — 404** | Resource không tồn tại/không lộ tồn tại | NotFound, không tự create TASK-42. |
| **S17 — 410 Gone** | Resource bị gỡ theo contract | Gone/NotAvailable, không mặc định COMPLETED. |
| **S18 — COMPLETED** | Server state COMPLETED rev=8 | Đã hoàn tất, không Resume. |
| **S19 — CANCELLED** | Server state CANCELLED | “Đã hủy”, không Resume và không báo Completed. |
| **S20 — EXPIRED** | Server state EXPIRED | “Hết hạn”, action phù hợp policy, không Resume cũ. |
| **S21 — REVOKED** | Permission bị thu hồi | Không lộ nội dung, 403/NotFound. |
| **S22 — DELETED** | Tombstone đã xác minh | Không còn khả dụng, không tự hồi sinh. |
| **S23 — Active authorized** | Server ACTIVE rev=7 | Mở chi tiết hiện hành; mutation vẫn phải conditional. |
| **S24 — TOCTOU race** | Active rev7 → server Completed rev8 trước Resume | Resume(expectedRev7) từ chối; UI refresh Completed. |
| **S25 — 503** | Server tạm lỗi | Offline/Unknown, không coi Completed. |
| **S26 — Offline cached ACTIVE** | Widget/cache rev6 ACTIVE | Không cho Resume khi chưa xác minh server. |
| **S27 — Offline cached terminal** | Cache COMPLETED rev8 của A, current A | Có thể read-only theo policy, không mutation. |
| **S28 — Offline A cache under B** | B login, máy còn cache A | Không hiện dữ liệu A. |
| **S29 — Response order reversed** | Completed rev8 rồi Active rev5 | Không downgrade terminal về Active. |
| **S30 — Same revision duplicate** | Completed rev8 đến hai lần | State không đổi, không gửi mutation thứ hai. |
| **S31 — Legitimate reopen** | Server có explicit REOPENED rev9 | Theo domain audit; không tự cấm reopen nếu hợp lệ. |
| **S32 — Backend version mismatch** | Mutation If-Match rev7 khi server rev8 | 409/412, không side effect. |
| **S33 — Distinct create new** | A bấm Tạo phiên mới sau Completed | TASK-43 mới, TASK-42 vẫn Completed. |
| **S34 — Intent extras collision** | Hai PendingIntents chỉ khác extras | Test bắt trường hợp notification cũ mở sai task. |
| **S35 — Unique URI/requestCode** | TASK-41 và TASK-42 cùng tồn tại | Tap đúng resource, không dùng nhầm extras. |
| **S36 — Immutable PendingIntent** | Notification tap bình thường | FLAG_IMMUTABLE, không dùng mutable không cần thiết. |
| **S37 — Android parent stack** | Mở terminal từ notification | Back tới danh sách/home phù hợp. |
| **S38 — Android trampoline** | Tap notification để mở UI | Dùng direct Activity PendingIntent, không mở qua service tùy tiện. |
| **S39 — Android RemoteViews stale** | Widget host chưa repaint | Tap vẫn resolve server, không Resume. |
| **S40 — Multiple widget IDs** | W-42 và W-99 | Không chia PendingIntent sai resource/instance. |
| **S41 — Android widget restore** | oldWidgetId → newWidgetId | Remap config theo owner, không tin owner cũ. |
| **S42 — Glance action** | Widget actionStartActivity | MainActivity nhận ID, resolver kiểm auth/state. |
| **S43 — Glance stale data** | Glance snapshot ACTIVE rev6 | Tap mở Completed rev8, không action trực tiếp. |
| **S44 — iOS UNNotificationResponse** | Notification cũ được chọn | Delegate enqueue intent, gọi completion handler. |
| **S45 — iOS custom Resume action** | Action response khi task Completed | Không gọi mutation trái state; guard server. |
| **S46 — iOS cold launch** | App mở từ notification cũ | Pending route chờ auth init, không navigate trước. |
| **S47 — iOS WidgetKit timeline stale** | Displayed rev6, server rev8 | widgetURL mở Completed rev8. |
| **S48 — WidgetCenter delayed reload** | Request reload nhưng UI vẫn rev6 | Không hứa repaint ngay; route vẫn đúng. |
| **S49 — Widget extension privacy** | USER-A logout, B login | Không render dữ liệu cá nhân A từ App Group cho B. |
| **S50 — Widget URL malformed** | URL thiếu resource ID | Validate/fallback, không fetch tùy ý. |
| **S51 — Live Activity ended visible** | Activity end nhưng còn Lock Screen | Tap vẫn mở terminal state hợp lệ. |
| **S52 — Live Activity final content** | End activity TASK-42 | Final text terminal, không tiếp tục countdown. |
| **S53 — Old activity push** | ACTIVE update đến sau completed | Không hồi sinh business state vì push cũ. |
| **S54 — OS update missed** | Không nhận silent push/server event | Tap vẫn tự reconcile trạng thái. |
| **S55 — Logout cleanup race** | Callback A xóa notification khi B active | Không xóa notification B do generation guard. |
| **S56 — Multi-scene iPad** | Hai cửa sổ nhận routes khác nhau | Scene navigation không ghi đè sai nơi. |
| **S57 — External malicious deep link** | App khác tạo URI tới TASK-42 | Không tin scheme; API vẫn auth/version. |
| **S58 — Event delivery duplication** | OS chuyển giao cùng Intent nhiều lần | Không mutation hai lần; route dedupe hợp lý. |
| **S59 — Accessibility** | VoiceOver/TalkBack đến màn terminal | Có tiêu đề, trạng thái, action an toàn, focus hợp lý. |
| **S60 — Cross-platform parity** | N-42/W-42 trên Android và iOS | A thấy Completed, B bị chặn, không Resume. |

### 29.1. Nhóm nghiệm thu bắt buộc của bài

Ưu tiên **S01–S08, S11–S16, S18–S21, S24–S29, S33–S35, S37, S39, S42, S44, S47–S48, S51, S55, S57–S60**. Nhóm này chứng minh **đúng state, đúng owner, đúng route và không tạo side effect khi chạm bề mặt cũ**.

### 29.2. Phải đo cả việc không xảy ra

- Không gọi **POST /resume** khi N-42/W-42 dẫn tới server Completed.
- Không tự tạo TASK-43 nếu user chỉ chạm notification cũ.
- Không xuất dữ liệu A khi B là current session.
- Không downgrade COMPLETED rev8 thành ACTIVE rev5.
- Không dựa vào widget đã được repaint mới bắt đầu kiểm trạng thái.
- Không xóa notification/widget của B vì callback logout A cũ.

### 29.3. Chia test theo tầng

| Tầng | Ví dụ | Chứng cứ |
|---|---|---|
| **Pure unit** | Kotlin/Swift resolver, revision reducer | Assert destinations, terminal precedence, session generation. |
| **Backend integration** | 409/412 conditional mutation, 403/404 | Không có side effect, đúng auth/ETag. |
| **Android integration** | PendingIntent equality, TaskStackBuilder, WidgetProvider | Đúng resource URI, widgetID và back stack. |
| **iOS integration** | URL parse, UNNotificationResponse, WidgetCenter adapter | Route queue, completion handler, no leak. |
| **Device** | WidgetKit reload budget, ActivityKit ended, process kill | OS thực có thể giữ UI cũ nhưng tap an toàn. |
| **Privacy/security** | Logout A, B login, stale notifications | Không lộ content A, không giữ cached credential. |

**Không tuyên bố OS đã được kiểm thử thực tế chỉ vì unit test fake trả đúng**; STEP 4 thiết kế nội dung và bài test, còn build/device QA thuộc giai đoạn kiểm tra sau.

## 30. Kịch bản Gherkin nghiệm thu khi mở lại bề mặt cũ

~~~gherkin
Feature: Xử lý một phiên đã kết thúc khi mở notification hoặc widget cũ

  Scenario: Notification vẫn hiển thị Active sau khi server Completed
    Given notification N-42 được phát lúc TASK-42 ACTIVE revision 5
    And server đã COMPLETED TASK-42 revision 8 lúc 09:12 UTC
    And người đang đăng nhập là USER-A
    When A nhấn N-42 lúc 09:30 UTC
    Then app xác thực và đọc TASK-42 hiện hành
    And hiển thị Phiên đã hoàn tất ở revision 8
    And không gửi lệnh Resume

  Scenario: Widget stale vẫn mở đúng trạng thái cuối
    Given widget W-42 còn snapshot ACTIVE revision 6
    And server TASK-42 đã COMPLETED revision 8
    When USER-A nhấn W-42 lúc 09:35 UTC
    Then app hiển thị chi tiết read-only COMPLETED
    And widget snapshot không được dùng để cho phép Resume

  Scenario: B nhấn notification do A tạo
    Given USER-A đã logout
    And USER-B đang đăng nhập
    When B nhấn notification N-42 thuộc TASK-42 của A
    Then app không tiết lộ nội dung TASK-42
    And API trả Forbidden hoặc NotFound theo policy

  Scenario: Notification mở app từ cold start
    Given app đã bị hệ thống terminate
    And notification N-42 vẫn có trên OS
    When USER-A nhấn N-42
    Then app khôi phục authenticated session trước
    And kiểm trạng thái authoritative trước navigation
    And không dựa vào biến RAM từ process cũ

  Scenario: Notification được gửi lại khi Activity còn sống
    Given MainActivity đang hoạt động
    When OS gửi một Intent mới cho N-42
    Then onNewIntent dùng cùng EntryCoordinator với onCreate
    And không mở hai màn Resume

  Scenario: Nhiều notification không chia nhầm PendingIntent
    Given TASK-41 và TASK-42 đều có notification riêng
    When người dùng nhấn notification của TASK-41
    Then Intent nhận ID TASK-41
    And không dùng extras của TASK-42 do collision

  Scenario: Android widget chưa nhận bản cập nhật terminal
    Given host còn vẽ widget TASK-42 là Đang thực hiện
    When app chưa cập nhật được RemoteViews
    And user nhấn widget đó
    Then MainActivity vẫn resolve server COMPLETED revision 8

  Scenario: WidgetKit bị hoãn reload
    Given WidgetCenter đã nhận reloadTimelines request
    And WidgetKit vẫn còn entry ACTIVE revision 6
    When USER-A chạm widget
    Then onOpenURL chỉ đưa resource ID vào resolver
    And không dựa vào thời điểm widget repaint

  Scenario: Live Activity đã ended nhưng vẫn còn trên Lock Screen
    Given TASK-42 COMPLETED revision 8
    And ActivityKit activity đã ended với final content
    When người dùng nhấn Live Activity còn hiển thị
    Then app mở trạng thái terminal read-only
    And không tạo một phiên chạy tiếp mới

  Scenario: Offline và chỉ có cache Active cũ
    Given app đang offline
    And local cache ACTIVE revision 6
    And notification N-42 có displayedRevision 5
    When USER-A nhấn N-42
    Then app hiển thị Chưa thể xác minh
    And không cho phép Resume từ cache Active

  Scenario: Offline nhưng đã lưu terminal có xác minh
    Given app đang offline
    And local cache của USER-A có COMPLETED revision 8 đã xác minh
    When USER-A mở W-42
    Then app có thể hiện màn Completed read-only theo policy
    And không gửi mutation

  Scenario: Một response Active cũ đến sau Completed mới
    Given local store đã nhận COMPLETED revision 8
    When callback cũ trả ACTIVE revision 5
    Then reducer không ghi đè Completed bằng Active
    And widget projection không bị lùi về Đang thực hiện

  Scenario: Kiểm state trước rồi user mới nhấn Resume
    Given app vừa hiển thị ACTIVE revision 7
    And server đã chuyển sang COMPLETED revision 8
    When user bấm Resume với expectedRevision 7
    Then backend từ chối mutation do revision hoặc state mismatch
    And app tải lại Completed revision 8

  Scenario: Server không tìm thấy phiên
    Given resource TASK-42 đã bị xóa theo retention policy
    When user nhấn notification cũ của TASK-42
    Then app không tự tạo lại TASK-42
    And hiển thị Không còn khả dụng hoặc danh sách

  Scenario: Session A đổi sang B lúc request đang chờ
    Given request đọc TASK-42 được tạo dưới USER-A generation 1
    And API response chưa trả
    When A logout và B login generation 2
    And response của request A đến sau
    Then coordinator bỏ response A như Superseded
    And không navigate tới dữ liệu A dưới session B

  Scenario: Cùng user đăng nhập lại vẫn là session khác
    Given request A được tạo ở generation 1
    When A logout rồi A đăng nhập lại ở generation 3
    And response generation 1 tới muộn
    Then app không coi response cũ là current
    And kiểm lại phiên hiện hành trước khi render

  Scenario: Bấm Tạo phiên mới sau khi Completed
    Given TASK-42 đã COMPLETED revision 8
    When USER-A chủ động bấm Tạo phiên mới
    Then backend có thể tạo TASK-43 với operation mới
    And TASK-42 không bị đổi ngầm về ACTIVE

  Scenario: Lệnh mở không phải lệnh hoàn tất
    Given notification action cũ có nhãn Tiếp tục
    When USER-A nhấn action khi TASK-42 đã Completed
    Then app giải quyết state trước mọi mutation
    And không gọi API tác động trạng thái chỉ từ actionIdentifier

  Scenario: Logout cũ không xóa widget của B
    Given A logout rồi B đăng nhập trên cùng thiết bị
    And B đã có widget và notification mới
    When callback cleanup của A tới muộn
    Then ứng dụng dùng owner generation để loại callback cũ
    And không xóa dữ liệu hay notification của B

  Scenario: Hai nền tảng có cùng kết quả nghiệp vụ
    Given Android PendingIntent và iOS widgetURL cùng trỏ TASK-42
    And server xác nhận TASK-42 COMPLETED revision 8
    When USER-A mở từ một trong hai hệ điều hành
    Then mỗi app dùng cùng rule verified terminal
    And mỗi app hiển thị kết quả không có Resume
~~~

### 30.1. Kiểm chứng Gherkin bằng fake events

Các bước Given/When/Then phải có test fixture cụ thể: **server snapshot rev=8**, **notification rev=5**, **widget rev=6**, **current viewer** và **session generation**. Với race, fake cho phép **hold/release response**, không dùng sleep để may rủi tạo thứ tự. Assert cả **destination** và **số lần API mutation đã gọi**, vì UI đúng nhưng đã gửi POST Resume vẫn là lỗi.

### 30.2. Không nhầm kiểm UI với kiểm API

Một UI hiển thị “Đã hoàn tất” không chứng minh backend chặn POST Resume stale; kiểm server conditional update riêng. Một backend trả 409 đúng cũng không chứng minh WidgetKit repaint ngay; kiểm iOS widget/device riêng. **Cả hai cần đúng, nhưng là hai loại bằng chứng khác nhau.**

## 31. Bài thực hành FieldNotes: mở lại thông báo và widget sau khi phiên đóng

### 31.1. Quy ước chung

Dùng lại **TASK-42/USER-A** với timeline chuẩn ở mục 3: N-42 phát **09:05 UTC, ACTIVE rev=5**; W-42 render **09:07 UTC, ACTIVE rev=6**; server kết thúc lúc **09:12 UTC, COMPLETED rev=8**. **Các ca P1–P9 độc lập**, trừ khi mỗi ca mô tả chuỗi sự kiện có thứ tự bên trong nó. Không cộng trạng thái TOCTOU riêng vào fixture chính.

### 31.2. P1 — Hai entry points, một kết quả

**Nhánh A, user không đổi:** USER-A vẫn đăng nhập. N-42 được chạm lúc 09:30, W-42 được chạm lúc 09:35.

1. Với từng tap, lấy **emittedRevision/displayedRevision** và **authoritativeRevision**.
2. Chọn màn UI phù hợp và cho biết action **Resume** có xuất hiện/được phép không.
3. Nếu OS chưa cập nhật N-42/W-42, app có phải bắt người dùng đợi repaint trước khi mở không?
4. Giải thích vì sao **TASK-43** không được tạo khi chỉ chạm.
5. Viết Kotlin/JUnit hoặc Swift/XCTest assert với **state=COMPLETED rev=8**.

### 31.3. P2 — Chuyển tài khoản trước khi chạm

**Nhánh B độc lập:** USER-A logout lúc **09:18 UTC**, USER-B login lúc **09:20 UTC**, B chạm N-42 của A lúc **09:30 UTC**.

1. App được phép hiển thị kết quả TASK-42 cho B không?
2. Nếu notification body đã chứa địa chỉ làm việc của A trước logout, client có thể thu hồi thông tin B đã nhìn thấy không?
3. Backend GET nên trả 403 hay 404 trong trường hợp này? Giải thích rằng lựa chọn phụ thuộc policy.
4. Nếu response request của phiên A (generation=1) về sau khi B login (generation=2), xử lý thế nào?
5. Tạo fake gate phát response cũ **sau** login B, không dùng sleep.

### 31.4. P3 — Hai PendingIntent Android vô tình trùng

**Fixture độc lập:** N-41 trỏ **TASK-41**, N-42 trỏ **TASK-42**, hai PendingIntent có cùng action/component/requestCode nhưng chỉ khác Intent extras.

1. Android có thể coi hai PendingIntent là một không?
2. FLAG_UPDATE_CURRENT có thể gây hậu quả gì với extras?
3. Đề xuất cách định danh PendingIntent bằng **data URI hoặc requestCode**.
4. FLAG_IMMUTABLE có đủ để kiểm TASK-42 còn ACTIVE không?
5. Với user nhấn Back sau khi vào màn terminal, back stack nên đi đâu?

### 31.5. P4 — Active vừa đọc xong, server đổi trạng thái

**Ca TOCTOU độc lập:** app đọc **ACTIVE rev=7** lúc 09:30:00; server chuyển **COMPLETED rev=8** lúc 09:30:02; user bấm Resume lúc 09:30:03.

1. Frontend có thể còn hiển thị nút Resume trong khoảnh khắc đó không?
2. Server phải so expectedRevision và state nào?
3. Nếu POST dùng If-Match rev7, kết quả hợp lý?
4. Có được retry 409/412 như timeout không?
5. App cần hiển thị gì sau khi nhận conflict?

### 31.6. P5 — Offline và trạng thái không xác minh

**Ba nhánh độc lập:**

- **P5-A:** offline, chỉ còn widget ACTIVE rev=6 và cache ACTIVE rev=6.
- **P5-B:** offline, local DB đã lưu **COMPLETED rev=8 được xác minh** cho USER-A, A vẫn login.
- **P5-C:** offline, local DB giữ COMPLETED rev=8 của USER-A nhưng USER-B đã login.

Yêu cầu chọn **OfflineUnverified, Ended read-only hoặc Forbidden/NoDetail**, giải thích nguồn sự thật và có/không action Resume. Không được coi lỗi mạng là COMPLETED.

### 31.7. P6 — Android widget và iOS WidgetKit/Live Activity

**Ba bề mặt độc lập** cùng hiển thị TASK-42:

1. **Android RemoteViews/Glance widget** còn trạng thái ACTIVE rev=6.
2. **iOS WidgetKit** còn timeline entry ACTIVE rev=6, app đã gọi WidgetCenter.reloadTimelines.
3. **iOS Live Activity** được end với final content COMPLETED nhưng vẫn hiện trên Lock Screen.

Với từng bề mặt, nêu **API update**, **điểm vào khi tap** và **lý do không thể hứa mọi UI biến mất/đổi đúng 09:12**. Trình bày UI sau khi tap khi server vẫn COMPLETED rev8.

### 31.8. P7 — Notification đã bị hủy hoặc tài nguyên đã xóa

**Ba nhánh độc lập:**

- **P7-A:** TASK-42 có trạng thái CANCELLED.
- **P7-B:** TASK-42 có trạng thái EXPIRED.
- **P7-C:** TASK-42 đã bị DELETED/tombstone hoặc server trả NotFound.

Hãy thiết kế màn read-only/fallback riêng cho ba trường hợp, không dùng một dòng “Đã hoàn tất” cho tất cả. Nếu người dùng bấm “Tạo phiên mới”, backend tạo resource nào và phải giữ gì của phiên cũ?

### 31.9. P8 — Link không hợp lệ và callback tới muộn

**Hai thử nghiệm độc lập:**

- **P8-A:** một ứng dụng khác gửi deep link **fieldnotes://session/../../admin** hoặc URI dài bất thường.
- **P8-B:** A mở W-42, request đang chờ; A logout rồi B login, response Completed của A về muộn.

Yêu cầu:

1. Parser phải kiểm những thành phần nào của URL/Intent?
2. Có được coi custom URL scheme là authentication không?
3. Tại sao **ownerHint trong payload** không chứng minh quyền?
4. Chặn response cũ tại điểm nào của coordinator?
5. Nêu một test negative control khiến bộ test trượt khi bỏ guard.

### 31.10. P9 — Kế hoạch nghiệm thu trên hai hệ điều hành

Chọn tối thiểu **15 ca** trong S01–S60, bắt buộc có **S01, S02, S03, S05, S13, S18, S24, S26, S29, S34, S39, S44, S47, S51, S60**. Phân lớp **unit, backend integration, Android device, iOS device**, và với mỗi ca ghi:

- Input/tình huống cùng owner/session và revision.
- Expected EntryDestination hoặc màn UI.
- Số lượng **POST Resume** được phép gửi.
- Kỳ vọng cache, notification/widget/Live Activity sau khi nhận event.
- Chứng cứ OS thực hay fake, môi trường SDK/OS và cách dọn state.

### 31.11. Bàn giao bài thực hành

Một sản phẩm tối thiểu gồm **EntryRequest model**, **EntryResolver**, **server conditional mutation**, **Kotlin/JUnit và Swift/XCTest deterministic tests**, **Android PendingIntent/Glance adapter**, **iOS NotificationDelegate/WidgetKit URL adapter**, **terminal UI** và **15+ acceptance cases**. Người học ghi rõ phần nào là prototype không build được nếu chưa có project resources/SDK.

## 32. Đáp án tự đối chiếu P1–P9

### 32.1. P1 — Mở lại N-42 và W-42

| Tap | Revision trên OS | Revision server | Kết quả |
|---|---:|---:|---|
| N-42 lúc 09:30 | **5** | **8** | USER-A thấy **COMPLETED, read-only**, không Resume. |
| W-42 lúc 09:35 | **6** | **8** | USER-A thấy **COMPLETED, read-only**, không Resume. |

Không cần chờ OS repaint để mở app. **POST Resume count=0**, **new task count=0** khi chỉ tap. TASK-43 chỉ được tạo khi user chủ động yêu cầu bằng operation mới.

### 32.2. P2 — A logout, B login

USER-B không được xem TASK-42 của A. Server có thể trả **403/404** tùy policy ẩn sự tồn tại; payload notification chứa chi tiết nhạy cảm **không thể thu hồi hoàn toàn sau khi người dùng đã nhìn thấy**, nên cần gửi payload trung tính từ trước. Request A generation=1 đến sau B generation=2 phải bị **Superseded**, không ghi vào state B.

### 32.3. P3 — Android PendingIntent

**Có**, hai PendingIntent chỉ khác extras có thể cùng identity. **FLAG_UPDATE_CURRENT** có thể thay extras của PendingIntent trước, khiến N-41 mở TASK-42. Dùng **data URI riêng theo resource/action** hoặc requestCode ổn định duy nhất; **FLAG_IMMUTABLE** không chứng minh business state. Back đi về **Danh sách/Home** hợp flow, không vào editor bị khóa.

### 32.4. P4 — TOCTOU

Frontend có thể tạm còn nút Resume từ rev7, nhưng server cần condition **state=ACTIVE AND revision=7**. Khi nguồn đã COMPLETED rev8, request bị từ chối **409 Conflict** hoặc **412 Precondition Failed** tùy HTTP contract. Không retry vô hạn như lỗi mạng; reload và hiển thị **COMPLETED rev8**.

### 32.5. P5 — Offline

| Nhánh | Quyết định |
|---|---|
| P5-A: chỉ cache ACTIVE rev6 | **OfflineUnverified**, không Resume. |
| P5-B: verified terminal cache A rev8 | **EndedDetail read-only** nếu retention/permission cho phép. |
| P5-C: cache A nhưng session B | **Forbidden/NoDetail**, không dùng cache A cho B. |

Không tạo Completed chỉ từ HTTP 503; không cho Resume chỉ từ snapshot ACTIVE chưa đối soát.

### 32.6. P6 — Native surface differences

**Android widget:** AppWidgetManager.updateAppWidget/Glance update, tap qua PendingIntent/actionStartActivity, MainActivity resolver. **iOS WidgetKit:** WidgetCenter.reloadTimelines với timeline budget, tap qua widgetURL/Link và onOpenURL. **ActivityKit:** activity.end(finalContent,dismissalPolicy), ended vẫn có thể hiện, tap mở app. **Tất cả** dẫn tới Completed rev8 và không Resume dù UI cũ chưa biến mất.

### 32.7. P7 — Các kiểu terminal

- **CANCELLED:** “Phiên đã hủy”, lý do/trạng thái theo policy, không Resume.
- **EXPIRED:** “Phiên đã hết hạn”, lựa chọn gia hạn/tạo mới chỉ qua operation có quyền.
- **DELETED/NotFound:** “Không còn khả dụng”, trở về danh sách; không đọc dữ liệu đã xóa.

Nếu tạo phiên mới, backend cấp **TASK-43** và lưu audit/reference phù hợp; TASK-42 không được tự chuyển ACTIVE.

### 32.8. P8 — Deep link và callback

Parser kiểm **scheme/host, path segment count, ID charset/length, resource type và query allowlist**; external URI không tạo authentication. **ownerHint** chỉ là dữ liệu người gửi, cần backend verify. Khi request A về muộn sau B login, **session generation guard sau await và trước navigation/cache commit** loại response; test trượt nếu bỏ guard.

### 32.9. P9 — Bằng chứng nghiệm thu

Ít nhất 15 ca, trong đó bắt buộc đủ S01, S02, S03, S05, S13, S18, S24, S26, S29, S34, S39, S44, S47, S51 và S60. Với mọi terminal state, **POST Resume count=0** trong luồng chỉ mở/đọc; với TOCTOU, server phải từ chối mutation stale. Phân biệt **unit fake route** với **device evidence của notification/widget/ActivityKit**.

### 32.10. Rubric gợi ý

| Trọng số | Tiêu chí | Dấu hiệu đạt |
|---:|---|---|
| **20%** | Quyết định terminal | N-42/W-42 cũ dẫn tới COMPLETED rev8, không Resume. |
| **20%** | Server authorization | USER-B không xem A, conditional mutation chống TOCTOU. |
| **15%** | Android OS entry | PendingIntent định danh đúng, cold/warm start, widget tap. |
| **15%** | iOS OS entry | Notification delegate, WidgetKit URL, Live Activity ended. |
| **10%** | Offline và revision | Không nâng quyền từ stale ACTIVE, không downgrade terminal. |
| **10%** | QA và race | Fake gated responses, negative control, no duplicate actions. |
| **10%** | UX/privacy | Màn terminal rõ, Back/accessibility, không lộ dữ liệu A. |

**Rubric chỉ phục vụ học tập**, không phải cấu hình chấm điểm của hệ thống.

## 33. Những sai lầm thường gặp khi mở lại bề mặt hệ điều hành

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Tin chữ **Đang thực hiện** trên widget | Mở editor của phiên đã kết thúc | Resolve trạng thái hiện hành khi tap. |
| Tin revision trong notification là revision server | Coi ACTIVE rev5 như đang còn active | Payload là snapshot, fetch server rev8. |
| Tự gọi Resume trong Android onCreate | Tap cũ tạo side effect | Entry chỉ mở detail; Resume phải explicit + conditional. |
| Tự gọi Resume trong SwiftUI onOpenURL | Widget cũ hồi sinh session | Parse → auth → lookup → route read-only. |
| Nhầm Completed với Deleted | Ẩn mất lịch sử hợp lệ | 200 Completed khi còn xem được, 404/410 theo contract. |
| Nhầm 401/auth expired với business EXPIRED | Cho user nghĩ phiên đã hết hạn | Phân biệt xác thực và trạng thái tài nguyên. |
| Nhầm HTTP 503 thành terminal | Báo phiên đã kết thúc giả | OfflineUnverified/retry, không mutation. |
| Tin cached ACTIVE khi offline | Cho Resume trên phiên đã đóng | Chỉ read-only, không nâng quyền từ stale cache. |
| Đọc cached terminal của USER-A cho USER-B | Lộ dữ liệu khác account | Partition/guard owner, clear cache khi logout. |
| Coi ownerHint trong URI là quyền | App khác có thể giả owner | Xác thực từ session server. |
| Nhúng access token vào PendingIntent/widget URL | Rò credential qua logs/OS | Chỉ ID mờ, auth ở app. |
| Không validate scheme/host/path | Deep link malformed/crash/route sai | Parse allowlist, giới hạn size/type. |
| Hai PendingIntent chỉ khác extras | Notification N-41 mở TASK-42 | Unique data/requestCode theo route. |
| Nghĩ FLAG_IMMUTABLE cập nhật business state | Vẫn mở UI cũ | Immutable chỉ giới hạn người gọi sửa Intent. |
| Dùng FLAG_MUTABLE cho mọi tap | Mở rộng bề mặt bị sửa Intent | Immutable mặc định, mutable chỉ khi cần. |
| Dùng BroadcastReceiver làm Activity trampoline | Android hạn chế khởi chạy nền | Direct PendingIntent.getActivity/actionStartActivity. |
| Chỉ xử lý onCreate, quên onNewIntent | Tap khi app đang mở bị bỏ qua | Handoff cả hai qua một router. |
| Lưu navigation state chỉ trong RAM | Cold start thiếu context | Parse entry khi launch, state owner rõ. |
| Không xây back stack | Back đưa người dùng về nơi lạ | TaskStackBuilder/NavHost behavior đúng. |
| Glance widget có action trực tiếp sửa dữ liệu | Mutation không kiểm server | Action mở app hoặc server conditional action. |
| Coi Glance là Compose UI liên tục chạy | UI stale, tốn tài nguyên | Projection + update theo event. |
| Coi updateAppWidget là đồng bộ ngay | Host có thể chưa repaint | Tap phải resolve bất kể snapshot. |
| Coi WidgetKit timeline là timer chính xác | Widget còn ACTIVE sau Completed | reload request + safe tap fallback. |
| Gọi WidgetCenter reload lặp vô hạn | Hết budget, hao pin | Event-driven refresh, không spam. |
| Nghĩ widget extension giữ phiên đăng nhập | Dùng auth cũ không hợp lệ | App Group projection giảm nhạy cảm, auth app. |
| Quên iOS notification completionHandler | Callback OS không được hoàn tất hợp lệ | Gọi handler và enqueue intent nhanh. |
| Chờ network vô hạn trong notification delegate | OS có thể cắt app | Handoff, completion, resolve khi UI sẵn. |
| Coi UNNotificationResponse là quyền của user | Notification thuộc A được B mở | Current auth + API authorization. |
| Coi ActivityKit ended đồng nghĩa đã biến mất | Tap vào activity cũ vẫn có thể xảy ra | Final content + resolver. |
| Coi ActivityKit stale là business CANCELLED | Hiển thị status sai | Tách activity lifecycle và business status. |
| Update ActivityKit bằng event không version | Push cũ ACTIVE sau Completed | Monotonic version/terminal policy. |
| Chỉ gọi cancel notifications khi Completed | Race/OS có thể vẫn hiển thị | Server-side mutation guard và tap resolver. |
| Gỡ notification không theo owner | Callback A xóa luôn B | Tag/ID + generation guard. |
| Server chỉ kiểm state khi GET | Resume race với Complete | Kiểm state/version trong mutation transaction. |
| Retry 409 như timeout | Spam POST vô ích | Reload state; conflict/needs review. |
| Không dùng idempotency cho POST Resume | Nhấn đôi tạo hai effects | Operation ID, server dedupe. |
| Chỉ so userId, quên session generation | Logout rồi login lại cùng A nhận response cũ | Guard userID + generation. |
| Response cũ rev5 ghi đè rev8 | Widget/chi tiết hồi sinh ACTIVE | Reducer revision monotonic và terminal rules. |
| Terminal không có chính sách reopening | Có thể chặn nghiệp vụ reopen hợp pháp | Explicit REOPENED/new resource + audit. |
| Gọi mọi 404 là Completed | Tạo dữ liệu sai/bỏ qua xóa | NotFound/Forbidden/Gone theo API. |
| Không test nhiều cửa sổ iPad | Navigate sai scene | Router theo scene/owner của view. |
| Hiển thị nội dung private ở lock screen | B nhìn thấy dữ liệu A trước auth | Payload trung tính, privacy-aware widget. |
| Test có sleep mới tạo được race | CI flakiness | Gated fake response + virtual test scheduler. |
| Unit fake đạt rồi bỏ device test | Không thấy hạn chế WidgetKit/OS | Integration/device testing riêng. |
| Không đo POST count | UI đúng nhưng side effect bị gửi | Assert mutation call count bằng 0 khi chỉ open. |

## 34. Checklist triển khai và phát hành

### 34.1. Business state và backend

- [ ] Mỗi resource có **ID, owner/scope, state, revision** và terminal semantics rõ.
- [ ] TASK-42 Completed rev8 **không thể tự chuyển Active** vì một entry rev5/6.
- [ ] Có conditional mutation **state=ACTIVE + expectedRevision + auth** ở server.
- [ ] Có operation ID/idempotency cho mutation thực.
- [ ] Phân biệt Completed, Cancelled, Expired, Revoked, Deleted, NotFound và Forbidden.
- [ ] API 200 Completed khác 410 Gone và 503 Unavailable theo contract.
- [ ] Cache reducer không downgrade state vì response đến muộn.
- [ ] Domain hỗ trợ explicit Reopened nếu có yêu cầu hợp pháp, có audit/version.
- [ ] Không tạo resource mới khi user chỉ chạm notification/widget cũ.

### 34.2. Android

- [ ] PendingIntent dùng **explicit Activity**, URI/requestCode tránh collision.
- [ ] FLAG_IMMUTABLE theo mặc định; FLAG_MUTABLE chỉ khi API cần.
- [ ] Notification click không tự gọi Resume/Complete.
- [ ] onCreate/onNewIntent cùng đi vào EntryCoordinator.
- [ ] Deep link parser giới hạn scheme/host/path/query/ID.
- [ ] TaskStackBuilder hoặc NavHost tạo Back behavior hợp lý.
- [ ] AppWidgetProvider/RemoteViews render terminal projection khi có state mới.
- [ ] Nhiều widget instances không chia sẻ sai PendingIntent/resource.
- [ ] Glance actionStartActivity đưa ID tới Activity được bảo vệ.
- [ ] Widget restore/logout không tái hiển thị nội dung USER-A cho B.
- [ ] Notification update/cancel theo tag/owner, không dùng cancelAll mù quáng.
- [ ] Có test Android cold/warm start, widget stale và PendingIntent equality.

### 34.3. iOS

- [ ] UNUserNotificationCenterDelegate được đăng ký lúc app khởi tạo.
- [ ] Notification response có completion handler hoặc async lifecycle đúng.
- [ ] Custom notification actions có auth/state/permission checks.
- [ ] WidgetKit timeline provider không hứa reload chính xác thời điểm.
- [ ] WidgetCenter reload được yêu cầu khi projection state thay đổi.
- [ ] WidgetURL/Link đi qua onOpenURL/router có validate.
- [ ] App Group projection được phân quyền/giảm nhạy cảm theo profile.
- [ ] ActivityKit end dùng final content, dismissalPolicy phù hợp.
- [ ] Live Activity ended vẫn được chạm an toàn; stale không bị hiểu nhầm là business terminal.
- [ ] Notification/Live Activity content không để lộ dữ liệu private trên Lock Screen.
- [ ] Có test iOS cold start, nhiều scene, WidgetKit delay và Live Activity ended.

### 34.4. Dữ liệu, quyền riêng tư và khả năng truy cập

- [ ] Current session đọc tại start và kiểm lại sau await, gồm generation.
- [ ] USER-B không được xem cached data hoặc result của USER-A.
- [ ] Offline cached ACTIVE không cấp quyền mutation.
- [ ] Offline terminal cache chỉ read-only nếu verified và retention còn phù hợp.
- [ ] Notification/widget chỉ chứa ID mờ và trạng thái giảm nhạy cảm.
- [ ] Logs/telemetry không chứa token, tài liệu riêng tư, địa chỉ và payload đầy đủ.
- [ ] UI terminal có mô tả rõ, Back hợp lý, action **Xem kết quả/Tạo mới** khi có quyền.
- [ ] TalkBack/VoiceOver có text label/focus, không dựa hoàn toàn vào màu.
- [ ] Double tap/queued responses không gây navigation hoặc mutation nhân đôi.
- [ ] Unit test, backend test và device test được báo cáo riêng; không ngộ nhận fake = OS.

## 35. Nguồn tài liệu chính thức và lưu ý phiên bản

### 35.1. Android

- [Android Developers — Start an Activity from a Notification](https://developer.android.com/develop/ui/views/notifications/navigation): PendingIntent, TaskStackBuilder và Back stack.
- [Android Developers — PendingIntent API](https://developer.android.com/reference/android/app/PendingIntent): identity, FLAG_IMMUTABLE, FLAG_UPDATE_CURRENT, mutability requirements.
- [Android Developers — AppWidgetProvider](https://developer.android.com/reference/android/appwidget/AppWidgetProvider): onUpdate/onRestored, widget IDs và lifecycle.
- [Android Developers — App widgets overview](https://developer.android.com/develop/ui/views/appwidgets/overview): widget host, RemoteViews và update.
- [Android Developers — Manage and update GlanceAppWidget](https://developer.android.com/develop/ui/compose/glance/glance-app-widget): cập nhật Glance khi app/widget state đổi.
- [Android Developers — Handle user interaction in Glance](https://developer.android.com/develop/ui/compose/glance/user-interaction): actionStartActivity, callback, giới hạn hoạt động nền.
- [Android Developers — Glance action APIs](https://developer.android.com/reference/kotlin/androidx/glance/action/package-summary): ActionParameters và actionStartActivity.
- [Android Developers — App Links](https://developer.android.com/training/app-links): verified link routing và phạm vi URI.
- [Android Developers — Navigation](https://developer.android.com/guide/navigation): back stack và deep links theo navigation graph.

### 35.2. Apple

- [Apple — UNUserNotificationCenterDelegate didReceive response](https://developer.apple.com/documentation/usernotifications/unusernotificationcenterdelegate/usernotificationcenter(_:didreceive:withcompletionhandler:)): nhận notification tap/actions và completion.
- [Apple — Handling notifications and notification-related actions](https://developer.apple.com/documentation/usernotifications/handling-notifications-and-notification-related-actions): actionable notifications và delegate.
- [Apple — WidgetKit](https://developer.apple.com/documentation/widgetkit/): widgets và timeline model.
- [Apple — Keeping a widget up to date](https://developer.apple.com/documentation/widgetkit/keeping-a-widget-up-to-date/): reload budgets, WidgetCenter, timeline updates.
- [Apple — WidgetKit Timeline](https://developer.apple.com/documentation/widgetkit/timeline): TimelineReloadPolicy và thời điểm reload không được bảo đảm chính xác.
- [Apple — Linking to specific app scenes from widgets](https://developer.apple.com/documentation/widgetkit/linking-to-specific-app-scenes-from-your-widget-or-live-activity): widgetURL, Link, onOpenURL và multi-scene routing.
- [Apple — WidgetCenter](https://developer.apple.com/documentation/widgetkit/widgetcenter): reloadTimelines/reloadAllTimelines.
- [Apple — ActivityKit](https://developer.apple.com/documentation/activitykit): Live Activity lifecycle.
- [Apple — Displaying live data with Live Activities](https://developer.apple.com/documentation/activitykit/displaying-live-data-with-live-activities): final content/end và dismissal.
- [Apple — ActivityState](https://developer.apple.com/documentation/activitykit/activitystate): active, stale, ended, dismissed.
- [Apple — Activity.end(_:dismissalPolicy:)](https://developer.apple.com/documentation/activitykit/activity/end(_:dismissalpolicy:)): hàm kết thúc hiện hành.

### 35.3. Kiến trúc và bảo mật

- [OWASP Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/): authentication, authorization, deep links và dữ liệu riêng tư.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status code, conditional requests và tài nguyên không còn tồn tại.

**Lưu ý 2026:** Glance, Jetpack Navigation, WidgetKit, ActivityKit và các overload Swift concurrency có thể thay đổi theo SDK/OS. Khi triển khai phải đối chiếu **deployment target, targetSDK, lifecycle và platform restrictions** của app thực; ví dụ trong bài được thiết kế làm tài liệu STEP 4, **chưa build Gradle/Xcode, chưa chạy device tests hay Content QA chuyên môn STEP 6**.

## 36. Kết luận

**Một notification hoặc widget còn hiển thị không chứng minh tác vụ bên trong còn hoạt động.** Trong tình huống chuẩn, notification N-42 giữ **ACTIVE rev5**, widget W-42 giữ **ACTIVE rev6**, nhưng server đã **COMPLETED rev8**. USER-A chạm một trong hai bề mặt phải vào **màn kết quả read-only**, còn USER-B phải bị chặn vì không có quyền xem TASK-42 của A. Không được tự Resume hay tạo TASK-43 chỉ vì OS chuyển một entry cũ tới app.

Để đúng trên Android và iOS, mỗi entry cần qua **parse/validate → current authenticated session → fetch/reconcile authoritative state → route theo status/permission**. Việc cập nhật/cancel notification, update AppWidget/Glance, reload WidgetKit timeline và end Live Activity giúp **cải thiện UX**, nhưng không phải hàng rào tính đúng duy nhất vì OS có thể giữ UI cũ. Cache terminal cần revision, dữ liệu offline chỉ nâng quyền khi được server xác minh, callback tới muộn phải bị chặn theo **owner + session generation**, và mọi mutation vẫn cần **server-side state/version/idempotency** tại lúc commit.

Một bài kiểm thử đạt phải chứng minh **chạm bề mặt cũ không tạo side effect**, **trạng thái terminal không bị callback ACTIVE cũ ghi đè**, **offline không dùng snapshot để tự cho Resume**, **Back và accessibility hợp lý**, và **tài khoản khác không bao giờ nhận dữ liệu của chủ sở hữu cũ**. Những nguyên tắc này áp dụng cho notifications, home-screen widgets, Lock Screen widgets và Live Activities, kể cả khi ứng dụng đa nền tảng vẫn cần adapter native riêng.
