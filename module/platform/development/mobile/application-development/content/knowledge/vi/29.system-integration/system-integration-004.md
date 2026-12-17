# Thiết kế widget hoặc extension theo khả năng từng nền tảng

Người dùng không phải lúc nào cũng mở ứng dụng để xem một thông tin hoặc làm một thao tác nhỏ. Một ô trên màn hình chính có thể cho biết còn bao nhiêu ghi chú chưa đồng bộ; một nút trong bảng Chia sẻ có thể gửi đường dẫn/ảnh từ trình duyệt vào sổ tay; một Live Activity có thể thông báo tiến độ của một phiên công việc đang diễn ra. Tuy nhiên, **widget hoặc extension không phải một Activity/SwiftUI screen thu nhỏ có thể chạy liên tục**: hệ điều hành quyết định khi nào tạo, render, đánh thức, cấp thời gian xử lý và thu hồi tài nguyên.

Bài này bàn về thiết kế **widget hoặc extension theo năng lực thật của Android và iOS**, trong phạm vi dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: phát triển Android/iOS gốc, quản lý vòng đời, quyền, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc phần nào có thể chia sẻ trong giải pháp đa nền tảng. Nội dung tập trung vào **điểm tích hợp hệ điều hành**, không coi hai nền tảng có một API widget thống nhất.

Ví dụ xuyên suốt là ứng dụng giả định **FieldNotes**: nhân viên tạo ghi chú khảo sát ngoại tuyến, có thể đính kèm ảnh hoặc đường dẫn, xem số bản nháp còn chờ đồng bộ. Tài khoản học tập `test-A` có ghi chú `NOTE-204` và hai thao tác `OP-204`, `OP-205` đang pending. Các mã/tình huống là **dữ liệu tổng hợp của bài**, không phải dữ liệu Prime cung cấp dưới dạng PRACTICE_CONTEXT. Mọi thông tin xuất hiện trên widget phải được thiết kế theo giả định **người khác có thể nhìn thấy màn hình chính hoặc màn hình khóa**.

> **Nguyên tắc:** Thiết kế từ câu hỏi “người dùng muốn biết hoặc làm gì trong vài giây?”, rồi chọn **bề mặt của OS**. Ứng dụng chính giữ vai trò điều phối dữ liệu và quyền; widget/extension chỉ nhận **snapshot tối thiểu hoặc một hành động có phạm vi**, không mang theo toàn bộ database, credential và quyền truy cập.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **Android App Widget, Android shortcuts, share targets, Quick Settings tiles** với **iOS WidgetKit, App Intents, Live Activities, Share Extension và Controls** theo đúng mục đích.
2. Chọn widget, share extension, deep link hoặc mở app chính khi yêu cầu khác nhau về thao tác, thông tin, thời gian thực và quyền truy cập.
3. Giải thích mô hình **host process / provider / extension process**, giới hạn cập nhật và vì sao không thể đặt một vòng HTTP polling vô hạn vào widget.
4. Thiết kế **snapshot** chỉ gồm dữ liệu đủ để hiển thị, đi kèm schema version, owner, generation, timestamp và privacy scope.
5. Xây một Android App Widget bằng **Jetpack Glance**, khai báo `GlanceAppWidgetReceiver`, metadata XML và cập nhật widget khi repository đổi.
6. Hiểu giới hạn của **RemoteViews/PendingIntent** và lý do Glance không thể dùng mọi composable của Jetpack Compose thông thường.
7. Thiết kế hành động `Mở sổ tay` hoặc `Tạo ghi chú` qua explicit Activity/deep link, tránh exported component và intent injection.
8. Xây iOS **WidgetKit Widget** với `TimelineProvider`/`TimelineEntry`, `StaticConfiguration`, `WidgetCenter` và snapshot từ App Group.
9. Biết khi nào dùng **AppIntentConfiguration/interactive widgets (iOS 17+)** và vì sao App Intent phải được phân quyền ngay cả khi bấm từ widget.
10. Cấu hình **App Groups** để app và extension chia sẻ dữ liệu có kiểm soát; phân biệt shared files, UserDefaults suite và Keychain access group.
11. Thiết kế **Share Extension** nhận văn bản/URL/ảnh bằng `NSExtensionContext` và `NSItemProvider`, sao chép vào vùng staging bền vững trước khi báo hoàn tất.
12. Phân biệt **Live Activities (ActivityKit)** với widget theo timeline và biết giới hạn OS đối với cập nhật, điều kiện khả dụng và dữ liệu riêng tư.
13. Xác định chiến lược **update/coalescing, accessibility, localization, responsive sizes, offline/background, logout/account switch**.
14. Lập ma trận kiểm thử cho Android launcher, iOS WidgetKit host, extension bị kill, lock screen, nhiều widget instances và OS versions.
15. Trình bày các lựa chọn kiến trúc đa nền tảng: **dùng chung domain contracts/test fixtures**, để adapter UI/host/scheduler theo SDK mỗi OS.

## 2. Bản đồ các điểm mở rộng hệ điều hành

Không phải bề mặt nào cũng là “widget” theo định nghĩa SDK. Cần phân loại trước khi bắt đầu code:

| Nhu cầu của người dùng | Android | iOS / iPadOS | Điều cần tránh |
| --- | --- | --- | --- |
| Xem vài số liệu ở màn hình chính | **App Widget** (`Glance` hoặc `RemoteViews`) | **WidgetKit Home Screen widget** | Poll server mỗi giây |
| Xem trạng thái trên màn hình khóa | Tùy host/OS, widget/notification phù hợp | **Lock Screen widget**, Live Activity nếu đúng nghiệp vụ | Lộ nội dung cá nhân khi khóa |
| Chạm để mở trang ghi chú cụ thể | Widget action → `Activity` / verified deep link | `widgetURL`/`Link` → app | Tin ID trong link là đã có quyền |
| Bấm thao tác nhỏ không cần màn đầy đủ | Glance action callback hoặc component được bảo vệ | Interactive widget + `AppIntent` (iOS 17+) | Bỏ authorization trong callback |
| Tạo ghi chú nhanh từ launcher | `Shortcuts` hoặc widget button | App Shortcut/App Intent hoặc widget link | Tạo quá nhiều entries/shortcut không cần |
| Nhận ảnh/link từ app khác | `ACTION_SEND`/`ACTION_SEND_MULTIPLE` share target | **Share Extension** | Giữ URI/file tạm ngoài lifetime được cấp |
| Hiển thị tiến độ phiên đang diễn ra | Notification (và các surfaces được OS hỗ trợ) | **Live Activity**/ActivityKit khi phù hợp | Dùng widget timeline như video realtime |
| Điều khiển tính năng hệ thống tức thì | Quick Settings tile (nếu use case phù hợp) | WidgetKit **Controls/Control Center** theo OS support | Giả định API giống nhau |
| Nhận/biến đổi notification | `NotificationListenerService`/notification action tùy quyền | Notification Service/Content Extension theo entitlement | Xin quyền rộng không có mục đích |
| Xử lý tệp mở từ bên ngoài | Intent filters, `ContentResolver`/Document Provider | Document interaction, file importer/provider extension | Sao chép file nhạy cảm không giới hạn |
| Bàn phím tùy chỉnh | Android IME, quyền/nguồn dữ liệu riêng | Custom Keyboard extension | Coi là một widget đơn giản |
| Đồng bộ ngoại tuyến thực thụ | `WorkManager` + repository | `BGTaskScheduler`/background `URLSession` + repository | Bắt widget/extension làm scheduler chính |

**Không có một “Android extension target” tương đương chung với mọi iOS app extension.** Android đa số cung cấp **app components / providers / services / intents** với manifest và IPC; Apple đóng gói nhiều extension thành **target/bundle sandboxed riêng** theo extension point. Hai hệ thống chia sẻ ý tưởng “mở rộng trải nghiệm app ra ngoài app”, không chia sẻ một cơ chế tiến trình hoặc quyền giống nhau.

### 2.1. Widget không phải notification

Widget là thông tin/điểm thao tác được đặt chủ động và duy trì ở một host. Notification báo sự kiện, chịu quyền thông báo và yêu cầu attention khác; trên Android gần đây, quyền notification và background-start restrictions có thể quyết định việc dùng notification. Nếu product chỉ cần báo “đồng bộ hoàn tất”, một notification hoặc thông tin trong app có thể thích hợp hơn widget chiếm diện tích màn hình chính.

### 2.2. Extension không phải app riêng không cần review

Share/notification/widget extensions dùng app bundle/capabilities/entitlements tương ứng và có quy tắc App Store/Google Play về privacy, network và quảng cáo. Extension **không tự có mọi quyền của containing app**, nhất là iOS sandbox/App Group. Bất cứ việc đọc/chia sẻ dữ liệu nào cũng phải được thiết kế và kiểm chứng riêng.

## 3. Chọn sản phẩm bằng một ma trận quyết định

Trước khi chọn API, chấm nhu cầu theo tiêu chí sau:

| Tiêu chí | Widget Home Screen | Share Extension/Share Target | Deep link/Shortcut | Live Activity |
| --- | --- | --- | --- | --- |
| Người dùng chủ động đặt sẵn một ô | Phù hợp | Không | Shortcut có thể phù hợp | Không phải điều kiện chính |
| Chỉ cần một cái nhìn 1–3 giây | Rất phù hợp | Không | Có thể cần mở app | Phù hợp khi có hoạt động đang diễn ra |
| Nhận URL/ảnh từ ứng dụng khác | Không trực tiếp | **Phù hợp nhất** | Hạn chế, tùy OS | Không |
| Hiển thị trạng thái thay đổi mỗi vài giây | Không nên dùng để poll | Không | Không | Chỉ khi đúng activity lifecycle/API |
| Cần nhập văn bản dài/biểu mẫu phức tạp | Không | Extension có UI hạn chế; thường mở app | **Mở app** | Không |
| Cần đăng nhập mới/reauth | Không thực hiện trên widget | Bắt buộc kiểm trạng thái, thường đưa vào app | **Mở app** | Không thay login |
| Cần nhiều dữ liệu private | Rủi ro lộ/giới hạn size | Input có scope, cần import an toàn | App đầy đủ | Chỉ hiển thị dữ liệu tối thiểu |
| Offline-first | Snapshot local tốt | Staging local rồi import | App local DB | Hiển thị state đã chuẩn bị |
| Nhiều tài khoản trên một máy | Phải cấu hình per instance và redaction | Account target explicit | Deep link + authorization | Account-scoped activity |
| Cần hoạt động dài/sync nền | **Không** | **Không** | App/worker riêng | Không phải sync engine |

### 3.1. Ba lựa chọn thiết kế FieldNotes

- **A — “Ghi chú của tôi” widget:** hiển thị số bản nháp/số pending, một tiêu đề đã được rút gọn nếu người dùng bật tùy chọn, nút mở app. Phù hợp Android/iOS, dữ liệu đọc từ snapshot.
- **B — “Lưu vào FieldNotes” share surface:** nhận URL/ảnh từ trình duyệt/Photos/Files để đưa vào inbox và gắn vào ghi chú sau. Android dùng share target, iOS dùng Share Extension.
- **C — “Đang khảo sát” Live Activity:** chỉ dùng nếu product thực sự có một **phiên khảo sát đang diễn ra** với trạng thái, điểm bắt đầu/kết thúc và điều khiển ngắn; không dùng để thay widget thống kê sổ tay.

Bài triển khai sâu **A và B**, so sánh C. Không tự giả định FieldNotes phải cài đầy đủ mọi extension chỉ vì SDK hỗ trợ.

## 4. Hợp đồng UX: ít thông tin, ít thao tác và an toàn khi nhìn lướt

Đối với widget đếm ghi chú, định nghĩa một giao diện ý nghĩa:

~~~text
+-----------------------------------+
| FieldNotes                        |
|                                   |
|  12 ghi chú                        |
|  03 mục đang chờ đồng bộ           |
|                                   |
|  Cập nhật: 09:42                  |
|  [Mở sổ tay]       [Ghi chú mới]   |
+-----------------------------------+
~~~

Các giá trị trên là **minh họa**, có thể đổi khi repository cập nhật. Nếu snapshot cũ hoặc chưa có tài khoản:

~~~text
SIGNED_OUT  -> "Mở FieldNotes để đăng nhập."
LOCKED      -> "Nội dung riêng tư bị ẩn."
NO_DATA     -> "Chưa có ghi chú. Tạo ghi chú đầu tiên."
STALE       -> "Cập nhật lúc 09:42" (không giả dạng realtime)
PENDING     -> "Đã lưu trên máy; còn 3 mục chờ đồng bộ."
ERROR       -> "Không thể cập nhật. Mở ứng dụng để kiểm tra."
~~~

### 4.1. Hai hành động đủ dùng

- **Mở sổ tay:** explicit navigation vào `NotebookHome`; app kiểm account/permissions sau khi được mở.
- **Ghi chú mới:** mở editor có thể làm việc offline; không tạo rỗng một ghi chú bên trong widget chỉ vì ai đó chạm nhầm ngoài màn khóa.

Một interactive widget đánh dấu “đã xem” có thể hợp lý nếu product cần, nhưng **tác vụ thay đổi dữ liệu** phải được commit local (outbox nếu cần sync) và kiểm account/revision một cách có kiểm soát, không chỉ đổi Text màu xanh trên widget.

### 4.2. Thông tin phải có thời điểm và tính chất

Dòng “3 đang chờ” là **snapshot tại 09:42**, không phải lời hứa số lượng đang realtime. Khi mạng mất, widget vẫn có thể đúng về trạng thái local: “3 chưa đồng bộ” có ý nghĩa nhưng phải tránh nói “còn 3 lỗi”. Khi data bị khóa do OS protection, không kéo dữ liệu từ nguồn kém an toàn để lấp cho đủ.

## 5. Ranh giới: process, host, sandbox và độ tin cậy

~~~mermaid
flowchart TD
    USER["User trên Launcher/Home Screen/Share Sheet"] --> HOST["OS host process"]
    HOST --> AND["Android: AppWidgetHost / receiver / RemoteViews"]
    HOST --> IOS["iOS: WidgetKit / extension process"]
    HOST --> SHARE["Share activity or iOS Share Extension"]
    AND --> SNAP["Snapshot read / app repository"]
    IOS --> GROUP["App Group read-only snapshot"]
    SHARE --> IMPORT["Validated import staging"]
    SNAP --> DOMAIN["Domain repository + permission checks"]
    GROUP --> DOMAIN
    IMPORT --> DOMAIN
    DOMAIN --> LOCAL["Durable local DB/outbox"]
    LOCAL --> SYNC["WorkManager / BGTaskScheduler / URLSession"]
    SYNC --> API["Authenticated server"]
~~~

Sơ đồ là **logical data flow**, không có nghĩa iOS widget được gọi trực tiếp vào application process qua một function pointer. iOS app và extension thường có **tiến trình riêng**, phải chia sẻ dữ liệu qua App Group hoặc các API dành riêng cho extension; Android AppWidget host render remote UI/receive intents và app process có thể bị kill bất cứ lúc nào.

### 5.1. Vòng đời không do UI của bạn sở hữu

- Android Launcher có thể yêu cầu render lại widget sau resize, restart launcher, update package; app process có thể không còn sống.
- iOS WidgetKit có thể tạo provider/extension khi cần timeline, render view biểu diễn thành nội dung cached, sau đó chấm dứt tiến trình extension.
- Share Extension có thể bị host hoặc OS đóng sau khi người dùng hoàn tất/hủy.
- App Intent có thể chạy trong **widget extension process** theo loại intent; không giả định in-memory singleton của app chính có sẵn.
- OS có thể trì hoãn updates và giới hạn thời gian/bộ nhớ; không viết polling loop hoặc lưu network socket vào widget lifetime.

### 5.2. “Mở app” là một boundary bảo mật

Launcher, shortcut, deep link và share input là những dữ liệu **có thể bị tạo bởi bên ngoài ứng dụng**. Một URI chứa `noteId=NOTE-204` không chứng minh người vừa chạm có quyền xem NOTE-204. App phải **revalidate account, owner, tenant, auth state và note existence** trước navigation, không trả nội dung private vì ID hợp lệ về cú pháp.

## 6. Source of truth và snapshot versioned

**Local repository** là source of truth cho ghi chú, attachment/outbox và trạng thái xác thực. Widget chỉ cần một **public-safe projection** (một bản nhìn rút gọn theo chính sách bảo mật), ví dụ:

~~~json
{
  "schemaVersion": 2,
  "ownerScope": "opaque-account-A",
  "generation": 42,
  "writtenAtUtc": "2026-11-10T09:42:00Z",
  "visibility": "SUMMARY_ONLY",
  "notebookId": "NOTEBOOK-TEST",
  "noteCount": 12,
  "pendingOperations": 3,
  "lastStatus": "PENDING_SYNC",
  "displayTitle": null,
  "nextAction": "OPEN_APP"
}
~~~

Các trường là **contract ứng dụng giả định**, không phải built-in OS widget keys. Snapshot **không chứa** token, email, full note body, GPS, private photo path, signed URL hay dữ liệu người khác. Dùng `opaque account ID` không làm lộ email; snapshot vẫn cần access control/retention.

### 6.1. Bất biến cần giữ

| Bất biến | Vì sao |
| --- | --- |
| Widget không tự trở thành source of truth | Host có thể hiển thị snapshot cũ |
| `generation` tăng theo mỗi lần đổi account | Callback cũ không ghi/hiện của account mới |
| `schemaVersion` được kiểm khi đọc | App update không crash khi format thay đổi |
| Snapshot có timestamp | UI phân biệt stale với realtime |
| Đọc snapshot phải nhất quán | Không đọc nửa JSON đang ghi |
| Không chia sẻ full DB khi không cần | Tối thiểu hóa dữ liệu và tránh khóa DB đa tiến trình |
| Account logout tạo redacted/empty snapshot | Không hiển thị A khi B login |
| Action mở app vẫn kiểm quyền | Shortcut/deep link có thể bị làm giả |
| Update widget không tạo business ACK | Outbox/server mới quyết định SYNCED |
| Bấm liên tục không tạo duplicate operations | Idempotency/transaction ở domain layer |

### 6.2. Viết snapshot nguyên tử

Nếu dùng file JSON trong App Group (iOS) hoặc private app storage (Android), nên ghi vào **tệp staging cùng filesystem**, flush/close phù hợp rồi **atomic replace** theo bảo đảm API; record nên có `schemaVersion/generation`. Đọc bằng immutable snapshot và từ chối partial/malformed JSON. Nếu dùng `UserDefaults(suiteName:)` cho vài scalar fields, nên gói dữ liệu thành **một Codable/Data blob** hoặc có cơ chế version/commit marker, thay vì ghi 7 keys riêng và đọc một hỗn hợp của hai generations.

### 6.3. Dữ liệu nhạy cảm không được coi “an toàn vì trong container”

iOS App Group mở quyền cho **mọi targets cùng entitlement**; Android widget provider có thể được OS host render ở màn hình chính. Hãy giả định screenshot, lock screen, Always-On và iPhone widgets on Mac (khi supported) có thể đưa nội dung ra môi trường không dự kiến. Snapshot nên có thể bị ẩn mà app không mất dữ liệu.

## 7. Đồng bộ offline-first: widget không làm job scheduler chính

Một ghi chú có thể đang pending vì không có mạng hoặc OS chưa cho background worker chạy. Luồng chuẩn:

~~~mermaid
sequenceDiagram
    participant User
    participant App as Main app/editor
    participant DB as Local repository
    participant Host as Widget host
    participant Job as Background sync
    participant API as Server
    User->>App: Edit NOTE-204
    App->>DB: Transaction note + outbox
    DB-->>App: Local commit
    App->>DB: Write safe snapshot generation 42
    App->>Host: Request widget refresh
    Host-->>User: "3 mục chờ"
    App->>Job: Enqueue durable sync
    Job->>API: Send OP-204 with idempotency key
    API-->>Job: ACK
    Job->>DB: Persist ACK/remote revision
    DB->>DB: Write snapshot generation 43
    DB->>Host: Request widget refresh
    Host-->>User: "2 mục chờ" (when OS renders)
~~~

**Không có quan hệ 1:1 giữa một ACK và một lần widget render ngay.** Android Glance update hoặc WidgetKit reload có thể bị hệ thống trì hoãn/batching; vẫn giữ timestamp và dữ liệu local hợp lệ. User mở app cần đọc repository hiện tại chứ không tin snapshot cũ từ widget.

### 7.1. Widget click không được upload tự phát vì “thấy pending”

Nếu nút chỉ nói “Mở sổ tay”, action phải mở app. Nếu có nút “Thử đồng bộ”, tương tác cần rõ ý nghĩa, kiểm tình trạng mạng/authorization và **enqueue work qua coordinator** theo user policy. Không thực hiện HTTP upload 40 MB ngay trong `BroadcastReceiver.onReceive` hoặc WidgetKit timeline provider.

### 7.2. Tách các lớp khi dùng công nghệ đa nền tảng

Có thể chia sẻ mô hình `NoteSummary`, `WidgetSnapshot`, `EligibilityPolicy`, `OutboxOperation`, server API contract, serialization và unit tests. Nhưng **host presentation, receiver/extension registration, App Groups, PendingIntents/App Intents, refresh budgets, deep links** bắt buộc có adapter Android/iOS đúng SDK. Một UI layer đa nền tảng không tự động biến thành WidgetKit extension chạy native trên iOS.

## 8. Ma trận năng lực theo hệ điều hành và OS version

| Năng lực | Android | iOS/iPadOS | Ghi chú kiểm thử |
| --- | --- | --- | --- |
| Launcher/Home Screen widget | `AppWidgetProvider/Glance/RemoteViews` | WidgetKit `Widget` | Test host và kích thước |
| Render liên tục như Activity | **Không** | **Không** | Render snapshot/update budget |
| Resize/layout biến đổi | Launcher có thể resize widget | Widget families do OS định nghĩa | Không ép một layout cho mọi kích thước |
| Cấu hình mỗi widget instance | Configuration Activity/Glance state, `appWidgetId` | `AppIntentConfiguration`/widget config | Multi-instance ownership |
| Tap mở app | Explicit `PendingIntent`/`actionStartActivity` | `Link`/`widgetURL` | Validate note/account |
| Button không mở app | Glance action callback/RemoteViews actions | Interactive widget + App Intent (iOS 17+) | Availability guard |
| Timeline provider | Không phải mô hình gốc của AppWidget | **WidgetKit timeline** | Entry dates không là exact schedule |
| Periodic update | `updatePeriodMillis` ≥30 phút với update broadcasts | Timeline/reload budget do OS xét | Không poll mỗi giây |
| App-to-widget refresh | `GlanceAppWidget.updateAll`/`AppWidgetManager` | `WidgetCenter.reloadTimelines` | Refresh best-effort |
| Chia sẻ data app ↔ widget | Cùng app private repository/snapshot | App Group capability/entitlement | Không truy cập app sandbox riêng |
| Share dữ liệu từ app khác | `ACTION_SEND` target | `Share Extension` | Input URI/item validation |
| Hoạt động hiển thị trạng thái liên tục | Notification/ongoing task surfaces | ActivityKit Live Activity | Không lấy widget tĩnh làm live monitor |
| Màn hình khóa | Tùy OS/launcher/widget host | Lock Screen widget, privacy controls | Kiểm redaction |
| Đồng bộ lâu ở nền | WorkManager/transport | BGTaskScheduler/background URLSession | Widget chỉ tiêu thụ kết quả |
| Điều khiển Control Center/Quick Settings | Quick Settings tile/shortcut khi phù hợp | WidgetKit Controls trên OS hỗ trợ | Chọn theo UX và minimum OS |
| Watch face complication | Wear OS complications/tiles riêng | watchOS WidgetKit complications | Không dùng code iPhone widget nguyên xi |

**Availability phải được kiểm bằng project target/min SDK**. Các tính năng Apple đổi theo iOS 17 trở lên cho interactive widgets, iOS 18 trở lên cho một số Controls và những thay đổi tiếp theo; Android Glance/launcher widgets cũng khác theo API level/host. **Không nâng yêu cầu minimum OS hoặc khai báo entitlement chỉ để bắt chước một nền tảng** khi use case có thể giải bằng deep link thông thường.

## 9. Android App Widget: Glance nằm trên AppWidget framework

Android **AppWidget** hiển thị một giao diện trong ứng dụng host, thường là launcher. `AppWidgetProvider` về cơ bản là `BroadcastReceiver` xử lý sự kiện widget; `AppWidgetManager` quản lý các widget instances, metadata và updates. Host không phải Activity của ứng dụng FieldNotes.

**Jetpack Glance** cho viết UI widget theo cú pháp Kotlin/Compose, nhưng đầu ra vẫn chịu giới hạn nền tảng AppWidget/`RemoteViews`. Không thể lấy toàn bộ `LazyColumn`/`NavHost`/`rememberSaveable` của màn hình Compose thông thường đặt vào widget mà mong nó hoạt động giống hệt.

### 9.1. Những thành phần chính

| Thành phần | Vai trò | Nơi giữ dữ liệu |
| --- | --- | --- |
| `GlanceAppWidget` | Định nghĩa nội dung và cung cấp `provideGlance` | Chỉ đọc snapshot/adapter |
| `GlanceAppWidgetReceiver` | Kết nối AppWidget broadcasts vào Glance | Không chứa network sync |
| AppWidgetProviderInfo XML | Kích thước, resize, update cadence, initial layout | Tài nguyên khai báo |
| `GlanceId` | Nhận diện widget instance từ Glance | Scope render/interaction |
| `AppWidgetManager` | Quản lý widget instances/host updates | OS service |
| `GlanceModifier`, Glance composables | Xây UI hạn chế theo host | Render only |
| `actionStartActivity`/`ActionCallback` | Sự kiện click | Command → app/domain |
| Repository snapshot | Counts, timestamp, privacy state | Persisted, versioned |

Tài liệu: [Android — Jetpack Glance](https://developer.android.com/develop/ui/compose/glance), [Create an app widget with Glance](https://developer.android.com/develop/ui/compose/glance/create-app-widget).

### 9.2. Không tạo network request trên mỗi lần render

`provideGlance` chạy khi widget cần render nội dung, có thể không do user trực tiếp yêu cầu. Đọc snapshot đã chuẩn bị từ local store nhanh; nếu cần query DB không nhỏ, chuyển sang dispatcher phù hợp. Không khởi tạo HTTP polling/đăng ký GPS/WorkManager vô hạn từ UI composition.

Một widget là **read model** của repository, không phải một database clone. Nếu một snapshot đã quá hạn, hiển thị “Cập nhật lần cuối…” hoặc fallback; không hiển thị thông tin như realtime chỉ vì widget đang ở màn hình chính.

## 10. Android: khai báo Glance receiver và AppWidgetProviderInfo

Ví dụ các đoạn mã thuộc **một app Android demo**:

~~~xml
<!-- AndroidManifest.xml, inside <application> -->
<receiver
    android:name=".widget.NotesWidgetReceiver"
    android:exported="true"
    android:label="@string/notes_widget_name">

    <intent-filter>
        <action android:name=
          "android.appwidget.action.APPWIDGET_UPDATE" />
    </intent-filter>

    <meta-data
        android:name="android.appwidget.provider"
        android:resource="@xml/notes_widget_info" />
</receiver>
~~~

~~~xml
<!-- res/xml/notes_widget_info.xml -->
<appwidget-provider
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:minWidth="180dp"
    android:minHeight="100dp"
    android:resizeMode="horizontal|vertical"
    android:widgetCategory="home_screen"
    android:initialLayout="@layout/glance_default_loading_layout"
    android:updatePeriodMillis="0"
    android:description="@string/notes_widget_description" />
~~~

~~~kotlin
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver

class NotesWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget =
        NotesWidget()
}
~~~

**Chú ý manifest exported:** các ví dụ/tài liệu Android/Glance có thể minh họa `android:exported` khác nhau theo SDK/sample và việc host gửi broadcast. Khi chọn `true` cho receiver nhận AppWidget host broadcasts, hãy **giới hạn intent filters** và không để exported receiver xử lý arbitrary business commands; cần test bằng launcher/target API thực. Không đưa các action xử lý xóa/sync private vào cùng receiver như một public interface. Với Android 12+ (target tương ứng), component có intent filter phải khai báo exported một cách rõ ràng.

`updatePeriodMillis="0"` trong ví dụ nghĩa là **không xin update định kỳ qua metadata**; app chủ động yêu cầu update khi snapshot thay đổi hoặc dùng WorkManager theo chính sách. Nếu đặt một khoảng >0, periodic update broadcasts **không có tần suất nhanh hơn 30 phút** do platform giới hạn. Một app có dữ liệu thay đổi liên tục nên cân nhắc coalescing thay vì lịch refresh ngắn nhất có thể.

### 10.1. Kích thước không tính bằng screen pixels cố định

`minWidth/minHeight` và resize mode mô tả kích thước/khả năng widget được host cung cấp, không bảo đảm mọi launcher hiển thị đúng số dp hoặc số ô. Trên Android 12+ có thêm metadata/target cell sizes và responsive layouts; kiểm launcher thực và bản OS. Nếu widget chỉ 2×1 không đủ text, thiết kế phiên bản rút gọn, không ép scale font 6sp để chứa 10 chỉ số.

### 10.2. Khi có cấu hình widget instance

Nếu user cần chọn sổ tay cụ thể trong màn hình cấu hình, AppWidgetProviderInfo có thể trỏ `android:configure` tới Activity. **Cấu hình tạo mới là một lifecycle path riêng**: Android có thể không phát `ACTION_APPWIDGET_UPDATE` ban đầu sau khi configuration activity hoàn tất; Activity phải gọi update và trả widget ID/result thích hợp. Không chỉ dựa `onUpdate` mà bỏ trạng thái lần đầu.

## 11. Android: một Glance widget đọc snapshot

Sườn sau dùng lớp `WidgetSnapshotRepository` giả định do app định nghĩa (không có sẵn trong AndroidX); repository đọc snapshot đã được ghi bởi app, không fetch mạng từ widget:

~~~kotlin
import android.content.Context
import androidx.compose.runtime.Composable
import androidx.compose.ui.unit.dp
import androidx.glance.Button
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.provideContent
import androidx.glance.layout.Column
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.padding
import androidx.glance.text.Text
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

data class NotesWidgetSnapshot(
    val signedIn: Boolean,
    val noteCount: Int,
    val pendingCount: Int,
    val updatedAtLabel: String
)

interface WidgetSnapshotRepository {
    suspend fun readPublicSummary(): NotesWidgetSnapshot
}

class NotesWidget(
    private val snapshotRepository: WidgetSnapshotRepository =
        NotesWidgetDependencies.repository()
) : GlanceAppWidget() {
    override suspend fun provideGlance(
        context: Context,
        id: GlanceId
    ) {
        val snapshot = withContext(Dispatchers.IO) {
            snapshotRepository.readPublicSummary()
        }

        provideContent {
            NotesWidgetView(snapshot)
        }
    }
}

@Composable
private fun NotesWidgetView(
    snapshot: NotesWidgetSnapshot
) {
    Column(
        modifier = GlanceModifier
            .fillMaxSize()
            .padding(12.dp)
    ) {
        Text(text = "FieldNotes")
        if (snapshot.signedIn) {
            Text(text = "Ghi chú: " + snapshot.noteCount)
            Text(text = "Chờ đồng bộ: " +
                snapshot.pendingCount)
            Text(text = snapshot.updatedAtLabel)
        } else {
            Text(text = "Mở ứng dụng để đăng nhập")
        }
        Button(
            text = "Mở sổ tay",
            onClick = actionStartActivity<MainActivity>()
        )
    }
}
~~~

`WidgetSnapshotDependencies.repository()`/`MainActivity` phải do project tạo và inject; code là **sườn minh họa**. Khi triển khai thực tế, chuẩn bị một **default snapshot khi data chưa sẵn/khóa hoặc decode lỗi**, không để exception làm cả widget trống. Giữ tài nguyên ảnh/icon nhỏ và kiểm layout theo locale.

**Lưu ý về thread:** tài liệu Glance cho biết `provideGlance` chạy trên main thread, do đó việc đọc DB/file nặng phải chuyển dispatcher/coroutine phù hợp. `provideContent` nhận dữ liệu **đã load** để render Glance UI; không tự gọi suspend database trong một composable rồi kỳ vọng lifecycle giống Activity.

### 11.1. Tách “tôi vừa lưu” và “OS đã hiển thị”

Sau khi user lưu NOTE-204, app commit local trước, cập nhật snapshot rồi gọi `NotesWidget().updateAll(context)`. Update request được gửi thành công không có nghĩa mọi launcher đã render tức thì. Tests cần đọc snapshot repository để xác nhận data và kiểm trên launcher UI khi khả dụng.

## 12. Android: cập nhật Glance sau khi repository đổi

Theo hướng dẫn [Manage and update GlanceAppWidget](https://developer.android.com/develop/ui/compose/glance/glance-app-widget), ứng dụng có thể cập nhật một instance, tất cả instances hoặc các instances thỏa điều kiện.

~~~kotlin
import android.content.Context
import androidx.glance.appwidget.updateAll

suspend fun notifyNotesWidgetChanged(context: Context) {
    // Write a versioned privacy-safe snapshot first.
    // Update notification never substitutes DB commit.
    NotesWidget().updateAll(context.applicationContext)
}
~~~

Có thể gọi từ một `CoroutineWorker` sau khi đồng bộ backend đã được xác nhận:

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import androidx.glance.appwidget.updateAll

class NotesSyncWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        // Real implementation: account-scoped outbox,
        // idempotent HTTP, persistent ACK, snapshot commit.
        NotesWidget().updateAll(applicationContext)
        return Result.success()
    }
}
~~~

**Worker mẫu không thực hiện network sync**, chỉ chỉ ra nơi gọi widget refresh. Production phải có `SyncEngine` kiểm auth/idempotency/revision, transaction và retry; không return `Result.success()` nếu business work thực sự fail. Nếu Glance không thể render vì data protection hoặc repository load lỗi, widget nên cho biết stale/error state.

### 12.1. Đừng update trên từng phím gõ

Nếu user gõ 100 ký tự, mỗi lần `updateAll` có thể tốn IPC, render và pin. Thiết kế **debounce/coalescing** theo commit nghiệp vụ: chỉ khi note count/pending status/visible fields thay đổi, và theo giới hạn OS. Không gọi `updateAll` trong mỗi `@Composable` recomposition của app chính.

### 12.2. Widget nhiều instances

Hai widget `appWidgetId` khác nhau có thể chọn hai sổ tay khác nhau. `updateAll` có thể cập nhật tất cả, nhưng **mỗi instance phải đọc đúng configuration**; đừng dùng global `selectedNotebookId` khiến một widget đổi khi user sửa cấu hình widget khác. Khi widget bị xóa, dọn **chỉ mapping per instance**, không xóa toàn bộ notes/outbox.

## 13. Android Glance: tương tác bằng action và phạm vi xử lý

Glance có các hành động:

- `actionStartActivity`: trực tiếp mở một Activity; phù hợp nút “Mở sổ tay”.
- `actionRunCallback`: thực thi một callback ngắn (ví dụ cập nhật một local flag được phép, yêu cầu refresh).
- `actionSendBroadcast`/actionStartService theo tính năng, nhưng chịu ràng buộc exported/security và background execution của Android.
- `GlanceModifier.clickable` hoặc `Button(onClick = ...)` gắn action vào UI.

### 13.1. Callback không nên tự chạy I/O lâu

~~~kotlin
import android.content.Context
import androidx.glance.GlanceId
import androidx.glance.action.ActionParameters
import androidx.glance.appwidget.action.ActionCallback
import androidx.glance.appwidget.update
import androidx.glance.appwidget.action.actionRunCallback

class RefreshSummaryAction : ActionCallback {
    override suspend fun onAction(
        context: Context,
        glanceId: GlanceId,
        parameters: ActionParameters
    ) {
        // Real app: read/commit latest safe snapshot
        // or enqueue appropriately bounded WorkManager work.
        NotesWidget().update(context, glanceId)
    }
}
~~~

Để gắn callback vào một Glance `Button`, dùng `actionRunCallback<RefreshSummaryAction>()` làm `onClick` theo phiên bản Glance đang dùng. Ví dụ chỉ refresh từ persisted snapshot; không đăng ký camera/GPS hoặc gửi file 40MB trong callback.

**Đường mở Activity phải trực tiếp:** Android 12+ hạn chế **notification/broadcast trampolines** (receiver/service nhận click rồi mới gọi `startActivity`). Nếu muốn mở app, dùng `actionStartActivity` hoặc `PendingIntent.getActivity` phù hợp, không dùng action callback chạy service để “bật màn hình”.

### 13.2. Không tin parameters của action là permission

Một callback nhận note ID/opaque widget instance ID vẫn phải kiểm:

~~~text
1. Widget ID còn được cấu hình?
2. Owner scope của widget khớp tài khoản hợp lệ?
3. Note có thuộc account/tenant đã được cấp quyền?
4. User đang thao tác trong trạng thái cho phép?
5. Operation có thể lặp nếu user double tap?
6. Transaction local/outbox đã commit trước khi refresh UI?
~~~

Không dùng `actionRunCallback` để thực thi thanh toán/đổi quyền/chia sẻ ghi chú riêng tư mà không có xác nhận/reauth tương xứng.

## 14. Android: RemoteViews và PendingIntent khi không dùng Glance

Widget truyền thống dùng `RemoteViews` chỉ hỗ trợ tập con thao tác/layout được phép cho host process. `AppWidgetProvider.onUpdate` thường dựng `RemoteViews` và gọi `AppWidgetManager.updateAppWidget`. Một nút có thể gắn `PendingIntent` để mở Activity:

~~~kotlin
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.content.Context
import android.content.Intent
import android.widget.RemoteViews

fun updateClassicWidget(
    context: Context,
    widgetId: Int
) {
    val intent = Intent(context, MainActivity::class.java)
        .putExtra("destination", "notebook")

    val pending = PendingIntent.getActivity(
        context,
        widgetId, // unique request code per instance
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )

    val views = RemoteViews(
        context.packageName,
        R.layout.notes_widget_layout
    )
    views.setTextViewText(
        R.id.pending_count,
        "Có ghi chú đang chờ đồng bộ"
    )
    views.setOnClickPendingIntent(
        R.id.open_notebook_button,
        pending
    )

    AppWidgetManager.getInstance(context)
        .updateAppWidget(widgetId, views)
}
~~~

**Sườn cần các resources `R.layout...`/`R.id...` thực của app** và Activity bảo vệ navigation; không có trong bài. Với `PendingIntent`, dùng **explicit component** và cờ mutability phù hợp (mẫu là immutable); tránh `FLAG_MUTABLE` khi không cần. Mọi `Intent extras` từ widget là yêu cầu điều hướng, không là quyền. Nếu widget A và B cần note IDs khác nhau, phải đảm bảo PendingIntent identity/`requestCode`/data URI tạo **đúng PendingIntent riêng**, không bị FLAG_UPDATE_CURRENT ghi đè cho mọi widget.

### 14.1. Glance không loại bỏ tất cả giới hạn RemoteViews

- Glance vẫn chịu tập UI/widget host hỗ trợ.
- Không dựa vào touch gestures phức tạp, Compose navigation hoặc layout measuring giống app screen.
- Ảnh/Bitmap lớn có thể gây vấn đề IPC/memory; downsample/cache hợp lý.
- Với widgets cũ, migration cần kiểm appwidget provider IDs, layouts và state của user đã đặt widget trước khi nâng cấp.
- Không phát network/DB lâu trực tiếp từ `BroadcastReceiver.onReceive`; chuyển sang work phù hợp.

## 15. Android update cadence, refresh budgets và pin

`AppWidgetProviderInfo.updatePeriodMillis` chỉ yêu cầu OS phát broadcast cập nhật theo khoảng thời gian. **Tối thiểu 30 phút** và không bảo đảm mọi đợt phát đúng giờ. Nếu app cần snapshot cập nhật khi user sửa/sync, gọi update qua Glance/`AppWidgetManager` lúc dữ liệu đổi.

| Trigger | Chiến lược |
| --- | --- |
| User mở app/sửa note | DB commit → snapshot commit → request widget refresh |
| Worker sync xong | Persist ACK → snapshot mới → request refresh |
| Widget được thêm/resized | Đọc snapshot/instance config để render |
| Locale/theme/font scale đổi | Host/OS yêu cầu render phù hợp; xử lý |
| App process bị kill | Host giữ render cũ; lần cập nhật sau đọc durable snapshot |
| Server có thay đổi khi app không chạy | Background sync/push khi OS cho phép, không polling widget |
| User bấm refresh trên widget | Short callback → update hoặc enqueue bounded work |
| Nhiều events dồn | Debounce/coalesce, chỉ update fields thực sự hiển thị |

Android Glance docs có gợi ý `WorkManager` cho periodic updates nếu cần, nhưng một WorkManager 15 phút **không tạo bảo đảm widget sẽ luôn “cập nhật đúng mỗi 15 phút”** dưới Doze/quotas; chạy 1 phút mỗi lần sẽ lãng phí pin và đi ngược UX glanceable.

### 15.1. Đừng đăng ký một worker periodic mỗi widget instance

Nếu user đặt 5 widgets, không cần 5 periodic HTTP jobs cùng gọi một API. Một background sync engine account-scoped ghi repository/snapshot; sau đó update các widget instance có liên quan. Per-instance configuration chỉ quyết định **projection nào được hiển thị**, không sở hữu riêng transport layer.

## 16. Android: quản lý nhiều widget instances và resize

`AppWidgetManager` cấp mỗi widget instance một `appWidgetId`, có thể tái tạo/rebind khi launcher/widget host thay đổi. `GlanceId` là abstraction tương ứng trong Glance. Ví dụ user tạo:

~~~text
Widget A: notebook=F-204, size=small
Widget B: notebook=F-300, size=medium
Widget C: summary all notebooks, size=large
~~~

**Không gắn dữ liệu của A vào B** do một singleton `activeNotebookId`. Cần lưu mapping:

~~~text
WidgetInstanceConfig {
    widgetInstanceId: OS-provided ID
    accountScope: opaque-account-A
    notebookScope: F-204 | ALL
    privacyMode: COUNTS_ONLY | TITLES_IF_ALLOWED
    themeChoice: SYSTEM
    configVersion: 3
}
~~~

- Cập nhật theo instance configuration và owner scope, không theo app foreground screen.
- Khi account A logout, B không được kế thừa lựa chọn notebook A mà tự hiển thị title của A; cần redaction hoặc yêu cầu cấu hình lại.
- Khi widget instance bị xóa, cleanup mapping của **instance đó**, không xóa local notes của user.
- Khi thay đổi kích thước, layout nên ưu tiên một **semantic summary** và bớt nội dung tùy size, không làm text overflow.
- Có thể sử dụng Glance `SizeMode.Responsive`/`LocalSize` tùy phiên bản library; không hardcode grid 4×2 cho mọi launcher.

## 17. Android: receiving shares bằng ACTION_SEND là một extension point khác

Nếu user ở trình duyệt muốn **Lưu liên kết vào FieldNotes**, đừng bắt họ thêm widget rồi copy/paste vào đó. Android nhận input qua `ACTION_SEND` và `ACTION_SEND_MULTIPLE` với MIME types phù hợp:

~~~xml
<!-- AndroidManifest.xml -->
<activity
    android:name=".share.ImportShareActivity"
    android:exported="true">
    <intent-filter>
        <action android:name="android.intent.action.SEND" />
        <category android:name=
            "android.intent.category.DEFAULT" />
        <data android:mimeType="text/plain" />
        <data android:mimeType="image/*" />
    </intent-filter>
</activity>
~~~

Code đọc intent **không tin dữ liệu input**:

~~~kotlin
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.core.content.IntentCompat

class ImportShareActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        if (intent.action != Intent.ACTION_SEND) {
            finish()
            return
        }

        when {
            intent.type == "text/plain" -> {
                val text = intent.getStringExtra(
                    Intent.EXTRA_TEXT
                ).orEmpty()
                // Validate length / URL scheme / ownership
                // before import into a new local note.
                showImportConfirmation(text)
            }

            intent.type?.startsWith("image/") == true -> {
                val uri: Uri? =
                    IntentCompat.getParcelableExtra(
                        intent,
                        Intent.EXTRA_STREAM,
                        Uri::class.java
                    )
                // Treat URI as untrusted; read using
                // ContentResolver and bounded stream,
                // copy to durable private staging.
                if (uri != null) showImageConfirmation(uri)
                else finish()
            }

            else -> finish()
        }
    }

    private fun showImportConfirmation(text: String) {
        // App-specific confirmation UI.
    }

    private fun showImageConfirmation(uri: Uri) {
        // App-specific staging and confirmation UI.
    }
}
~~~

`ACTION_SEND_MULTIPLE` cần intent-filter và logic xử lý riêng, không tự giả định Intent.EXTRA_STREAM chỉ chứa một Uri. Android `ContentResolver` đọc stream từ content URI mà app gửi đã grant quyền phù hợp; **quyền đọc có thể tạm thời**, không giữ URI string rồi chỉ nhập sau nhiều ngày. Sau khi người dùng xác nhận, copy file vào app-private durable location, xác minh MIME/bytes/kích thước, lưu note+attachment/outbox trong transaction, dọn tệp staging lỗi. Tránh truy cập `file://` tùy ý hoặc lấy real filesystem path của app gửi.

Tài liệu: [Android Sharesheet — Receiving data](https://developer.android.com/training/sharing/receive), [Intent ACTION_SEND](https://developer.android.com/reference/android/content/Intent#ACTION_SEND).

### 17.1. Exported share target là đầu vào không đáng tin

`ImportShareActivity` ở trên exported vì app khác phải gọi được. Nó **không** được tự động tạo/sửa note dưới account đang active nếu payload không được kiểm. Chọn inbox/cho user xác nhận account/target notebook, đặc biệt khi app hỗ trợ nhiều tenants; cần giới hạn độ dài text, URL scheme (`https` cho link mạng), media dimensions/file size và loại content thực tế.

### 17.2. Không đi qua mạng để “đọc trước” mọi URL người dùng chia sẻ

Một URL được gửi từ app khác có thể là nội bộ, chứa access token trong query hoặc trỏ tới server không đáng tin. Không tự gọi HTTP GET arbitrary URL ngay khi nhận share, tránh SSRF-like behavior ở server proxy và data exfiltration. Tối thiểu hóa preview; với network preview cần consent/policy, allowlisted schemes và checks redirects/private addresses ở backend nếu proxy server.

## 18. Android Shortcuts, Sharesheet targets và Quick Settings tiles

Một số nhu cầu FieldNotes không cần widget:

| Bề mặt | Dùng cho | Chú ý |
| --- | --- | --- |
| Static/dynamic App Shortcuts | “Ghi chú mới”, “Mở ghi chú gần đây” | Không để shortcut stale mở note của account trước |
| Pinned shortcut | Người dùng chủ động ghim vào launcher | Opaque ID/intent, kiểm quyền khi mở |
| Sharesheet target | Nhập nội dung từ app khác | MIME/URI/temporary permissions |
| Quick Settings Tile | Toggle một chế độ cụ thể có ý nghĩa và permission đúng | Không tạo tile chỉ để hiển thị pending count |
| Notification action | Phản hồi sự kiện cần attention | Runtime notification policy/permission và action security |
| Deep link / App Link | Chuyển từ URL/shortcut vào app screen | Verify domains/paths, guard auth |

### 18.1. Dùng shortcut cho “Ghi chú mới” nếu cần một thao tác

User chỉ muốn mở editor ngay: shortcut có thể đáp ứng tốt hơn widget 4×2. Widget phù hợp khi phải **nhìn số lượng pending và thao tác**; nếu không có giá trị thông tin, diện tích Home Screen không được sử dụng hiệu quả.

### 18.2. Không bắt người dùng cấp quyền không liên quan

Quick Settings tile hoặc share target không cần tự xin location/microphone/camera nếu chỉ tạo ghi chú văn bản. Nếu nút “Ghi ảnh” phải mở camera, khi user thực sự vào flow chụp mới request camera permission trong ngữ cảnh; widget không phải lý do xin quyền sớm.

## 19. iOS WidgetKit: timeline và extension process thay vì Activity view

**WidgetKit** là framework cho widgets trên Apple platforms. Bạn tạo **Widget Extension target** trong Xcode; extension chứa `Widget` configuration và các SwiftUI views, có thể được hệ thống chạy khi cần tạo timeline/snapshot. **SwiftUI view không được render bằng một main app process chạy liên tục**: WidgetKit có thể archive cách biểu diễn và hiển thị lại khi extension không chạy.

WidgetKit dùng:

| Thành phần | Vai trò |
| --- | --- |
| `Widget` / `WidgetBundle` | Khai báo một hoặc nhiều widget kinds |
| `StaticConfiguration` | Widget không cần cấu hình riêng của người dùng |
| `AppIntentConfiguration` | Widget có options tùy user, từ iOS 17+ theo API hiện đại |
| `TimelineProvider` / `AppIntentTimelineProvider` | Tạo entry(s) và refresh policy |
| `TimelineEntry` | Snapshot tại mốc ngày giờ để render |
| `WidgetCenter` | App yêu cầu reload timelines và xem widget configurations |
| `App Group` | Shared container giữa containing app và extension |
| `AppIntent` | Tương tác trực tiếp hoặc tùy biến, chạy theo OS execution model |
| `widgetURL` / `Link` | Điều hướng user từ widget tới app |
| `privacySensitive` | Redact nội dung có thể lộ khi Lock Screen/Always-On |

Tài liệu: [Creating a widget extension](https://developer.apple.com/documentation/widgetkit/creating-a-widget-extension), [WidgetKit timelines](https://developer.apple.com/documentation/widgetkit/timeline).

### 19.1. Ba lần gọi provider có ý nghĩa khác nhau

- **placeholder**: nội dung đại diện khi hệ thống cần nhanh, thường không dùng dữ liệu riêng tư thật.
- **snapshot**: một entry để preview/widget gallery; nên nhanh, tránh network/blocking.
- **timeline**: tập entries với `date` và reload policy; hệ thống dùng entries vào những lúc thích hợp.

Một widget hiển thị “3 pending” có thể chỉ cần **một entry ở thời điểm hiện tại**, cộng policy `.after(...)` hoặc `.never` theo sản phẩm. Đừng tạo 1.440 entries mỗi phút chỉ để giả một dashboard realtime.

### 19.2. Timeline date không phải hợp đồng thời gian thực

Apple xác nhận `TimelineReloadPolicy.after(date)` là **thời điểm sớm nhất để WidgetKit yêu cầu timeline mới**, không phải bảo đảm đúng giây; WidgetKit có update budget nhằm tiết kiệm pin. Nếu status đổi từ pending sang synced, containing app có thể gọi `WidgetCenter.reloadTimelines(ofKind:)` sau commit, nhưng host vẫn có thể hiển thị snapshot cũ một lúc.

## 20. iOS: StaticConfiguration và TimelineProvider đọc snapshot

Ví dụ giả định **minimum deployment iOS 17** để dùng `containerBackground(for: .widget)` và không phải viết thêm nhánh layout cho OS cũ. Các struct được đặt trong **Widget Extension target**, một `App Group` đã được cấu hình ở mục 21.

~~~swift
import Foundation
import WidgetKit
import SwiftUI

struct NoteSummaryEntry: TimelineEntry {
    let date: Date
    let noteCount: Int
    let pendingCount: Int
    let isSignedIn: Bool
    let updatedLabel: String
}

struct NoteSummaryProvider: TimelineProvider {
    func placeholder(in context: Context)
        -> NoteSummaryEntry {
        NoteSummaryEntry(
            date: .now,
            noteCount: 0,
            pendingCount: 0,
            isSignedIn: false,
            updatedLabel: "Dữ liệu mẫu"
        )
    }

    func getSnapshot(
        in context: Context,
        completion: @escaping (NoteSummaryEntry) -> Void
    ) {
        completion(loadEntry())
    }

    func getTimeline(
        in context: Context,
        completion: @escaping (
            Timeline<NoteSummaryEntry>
        ) -> Void
    ) {
        let entry = loadEntry()
        let later = Date().addingTimeInterval(60 * 60)

        completion(
            Timeline(
                entries: [entry],
                policy: .after(later)
            )
        )
    }

    private func loadEntry() -> NoteSummaryEntry {
        let store = SharedWidgetSnapshotReader()
        let snapshot = store.read()
        return NoteSummaryEntry(
            date: .now,
            noteCount: snapshot.noteCount,
            pendingCount: snapshot.pendingCount,
            isSignedIn: snapshot.isSignedIn,
            updatedLabel: snapshot.updatedLabel
        )
    }
}
~~~

~~~swift
import WidgetKit
import SwiftUI

struct NoteSummaryWidget: Widget {
    let kind = "FieldNotesSummaryWidget"

    var body: some WidgetConfiguration {
        StaticConfiguration(
            kind: kind,
            provider: NoteSummaryProvider()
        ) { entry in
            NoteSummaryEntryView(entry: entry)
        }
        .configurationDisplayName("Tóm tắt FieldNotes")
        .description("Xem bản nháp và mục chờ đồng bộ.")
        .supportedFamilies([
            .systemSmall, .systemMedium
        ])
    }
}

struct NoteSummaryEntryView: View {
    let entry: NoteSummaryEntry

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("FieldNotes").font(.headline)

            if entry.isSignedIn {
                Text("Ghi chú: " +
                     String(entry.noteCount))
                Text("Chờ đồng bộ: " +
                     String(entry.pendingCount))
                Text(entry.updatedLabel)
                    .font(.caption)
                    .foregroundStyle(.secondary)
            } else {
                Text("Mở ứng dụng để đăng nhập")
            }
        }
        .padding()
        .containerBackground(for: .widget) {
            Color(.systemBackground)
        }
        .widgetURL(
            URL(string: "fieldnotes://open/notebooks")
        )
    }
}
~~~

**Đây là sườn WidgetKit có ranh giới rõ**, cần bổ sung `@main` Widget/WidgetBundle entry point, theme/layout, resources, App Group entitlements, test target và deep-link router thực của ứng dụng. `SharedWidgetSnapshotReader` là adapter do dự án tạo ở mục sau. Các ví dụ Swift phải được kiểm compiler/availability theo Xcode/SDK và minimum deployment đã chọn; không coi code là artifact build đã chạy.

### 20.1. Vì sao WidgetTimelineProvider đọc file mà không fetch HTTP?

WidgetKit có thời gian và budget hạn chế; một request mạng ngay khi provider chạy có thể timeout, không có auth, hoặc gây nhiều hosts cùng gọi server. Nên để **main app / background task** lấy và persist dữ liệu; widget chỉ đọc snapshot có timestamp. Nếu app offline, snapshot vẫn có ý nghĩa và UI có thể ghi “Cập nhật: 09:42”.

### 20.2. Widget Entry không phải entity mutable

`TimelineEntry` đại diện một **giá trị tại một thời điểm**. Không giữ `@StateObject` với kết nối DB/Socket và tưởng WidgetKit sẽ duy trì object lifetime như foreground SwiftUI Scene. Hành động interactive phải chuyển thành domain command riêng, cập nhật persistent store trước khi WidgetKit reload.

## 21. iOS App Groups: chia sẻ dữ liệu giữa app và extension

Trên iOS, **containing app và widget extension** thường có sandbox/process khác nhau. Extension không thể tùy ý đọc `Documents`/UserDefaults.standard của main app. **App Groups entitlement** cho phép hai targets cùng quyền truy cập **group container** và một `UserDefaults(suiteName:)`.

Các bước Xcode:

1. Chọn app target → **Signing & Capabilities → App Groups**, cấu hình `group.com.example.fieldnotes`.
2. Chọn Widget Extension target → bật App Groups với **chính xác cùng group**.
3. Nếu có Share Extension, cấp group entitlement đó cho extension **chỉ khi thực sự cần share staging**.
4. Xác minh signing profiles/capabilities ở Development và Release; target mới không tự thừa hưởng entitlement app chính.
5. Chọn snapshot schema/retention/permissions, không share toàn bộ database nếu không có lý do.

Nguồn: [Apple — Configuring app groups](https://developer.apple.com/documentation/xcode/configuring-app-groups), [Developing a WidgetKit strategy](https://developer.apple.com/documentation/widgetkit/developing-a-widgetkit-strategy).

### 21.1. Swift: đọc một public-safe blob trong UserDefaults suite

~~~swift
import Foundation

struct SafeWidgetSnapshot: Codable {
    let schemaVersion: Int
    let generation: Int
    let noteCount: Int
    let pendingCount: Int
    let updatedAtUtc: Date
    let isSignedIn: Bool
}

struct WidgetDisplayData {
    let noteCount: Int
    let pendingCount: Int
    let updatedLabel: String
    let isSignedIn: Bool

    static let signedOut = WidgetDisplayData(
        noteCount: 0,
        pendingCount: 0,
        updatedLabel: "Cần mở ứng dụng",
        isSignedIn: false
    )
}

struct SharedWidgetSnapshotReader {
    private let groupID = "group.com.example.fieldnotes"
    private let key = "notes_widget_snapshot_v2"

    func read() -> WidgetDisplayData {
        guard let defaults = UserDefaults(
            suiteName: groupID
        ), let data = defaults.data(forKey: key),
           let snapshot = try? JSONDecoder().decode(
                SafeWidgetSnapshot.self,
                from: data
           ), snapshot.schemaVersion == 2,
           snapshot.noteCount >= 0,
           snapshot.pendingCount >= 0,
           snapshot.isSignedIn else {
            return .signedOut
        }

        // No note title, token or private GPS here.
        let label = DateFormatter.localizedString(
            from: snapshot.updatedAtUtc,
            dateStyle: .none,
            timeStyle: .short
        )
        return WidgetDisplayData(
            noteCount: snapshot.noteCount,
            pendingCount: snapshot.pendingCount,
            updatedLabel: "Cập nhật: " + label,
            isSignedIn: true
        )
    }
}
~~~

Đây là **reader hướng an toàn**, không cho rằng UserDefaults suite luôn sẵn khi device bị khóa; `nil` hoặc decode error phải được xử lý bằng empty/redacted UI. `DateFormatter.localizedString` trong provider là demo, production có thể precompute label/freshness ở app/entry để giảm chi phí, dùng locale/timezone đúng và hiển thị stale state.

### 21.2. Writer ở app: commit dữ liệu rồi mới reload

~~~swift
import Foundation
import WidgetKit

func publishSafeWidgetSnapshot(
    snapshot: SafeWidgetSnapshot
) throws {
    guard let defaults = UserDefaults(
        suiteName: "group.com.example.fieldnotes"
    ) else {
        throw CocoaError(.fileNoSuchFile)
    }

    let bytes = try JSONEncoder().encode(snapshot)
    defaults.set(
        bytes,
        forKey: "notes_widget_snapshot_v2"
    )

    // Call only after note/outbox commit and after
    // the shared snapshot is safely available.
    WidgetCenter.shared.reloadTimelines(
        ofKind: "FieldNotesSummaryWidget"
    )
}
~~~

Đoạn này minh họa **small one-key blob**. `UserDefaults` thay đổi có cơ chế đồng bộ/process visibility riêng, **không** bảo đảm một transaction giữa app database và widget host. Nếu cần atomic filesystem semantics rõ và payload lớn hơn, dùng `FileManager.default.containerURL(forSecurityApplicationGroupIdentifier:)` và ghi/replace file có kiểm chứng; không ghi từng field qua 8 keys riêng rồi cho widget đọc hỗn hợp generations.

### 21.3. Quy tắc Data Protection

Widget có thể được hiển thị khi màn hình khóa. Shared snapshot là dữ liệu tối thiểu; nếu chứa thông tin riêng tư, cân nhắc `privacySensitive`/Data Protection entitlement, lớp bảo vệ file/Keychain và chính sách redaction. **Đừng giảm file protection của toàn bộ sổ tay chỉ để widget hiện tiêu đề khi user chưa unlock.**

## 22. iOS WidgetCenter: cập nhật theo data change và budget

Sau khi local DB commit trạng thái NOTE-204, main app có thể gọi:

~~~swift
import WidgetKit

func requestNotesWidgetReload() {
    WidgetCenter.shared.reloadTimelines(
        ofKind: "FieldNotesSummaryWidget"
    )
}
~~~

Apple cho biết WidgetKit sử dụng **budget/refresh policy**; gọi `reloadTimelines` là **đề nghị nạp timeline mới**, không đảm bảo host hiển thị ngay. Nguồn: [Keeping a widget up to date](https://developer.apple.com/documentation/widgetkit/keeping-a-widget-up-to-date), [WidgetCenter](https://developer.apple.com/documentation/widgetkit/widgetcenter).

### 22.1. Reload đúng widget kind khi có thay đổi

Nếu app có 5 widget kinds, không gọi `reloadAllTimelines()` sau mọi local edit. Chỉ reload kinds có fields hiển thị bị thay đổi, coalesce khi nhiều edits/sync events đến trong cùng khoảng ngắn. Với nhiều configured instances, logic provider phải tôn trọng cấu hình của từng instance, không dùng selection global.

### 22.2. .after(date) không phải timer chính xác

~~~text
09:42 snapshot: pending=3
09:50 user edits; app saves snapshot pending=4
09:50 app requests WidgetCenter reload
??:?? host displays pending=4 when WidgetKit allows

10:42 timeline policy .after(10:42)
??:?? system may request next timeline later
~~~

Trong test Xcode debugger, refresh budgets có thể hoạt động khác so với bản Release ngoài đời; test trên thiết bị thật và **không đặt SLA** “widget sẽ cập nhật trong 1 giây”. Với state rất quan trọng cần attention, xem notification/foreground experience hoặc cơ chế OS khác phù hợp thay vì cố tạo 60 refresh mỗi phút.

### 22.3. Push update không thay local repository

Một số phiên bản WidgetKit có cơ chế push notifications để thông báo widget có nội dung mới. Push **không bảo đảm** máy đang online/OS cấp refresh và không nên mang token/note body lộ trong payload. App/server vẫn phải cập nhật snapshot cho widget khi dữ liệu được đồng bộ, và widget cần fallback offline/stale.

## 23. iOS interactive widgets: App Intents, iOS 17+ và transaction

Trên iOS 17 trở lên, interactive widgets có thể chứa **Button** và **Toggle** dùng **App Intents**; thay vì chỉ mở app, một `AppIntent.perform()` chạy để thực hiện hành động. Apple nói rõ **App Intent thường chạy trong widget extension process**, trừ một số intent categories/`openAppWhenRun`. Không giả định extension truy cập `@EnvironmentObject` hoặc singleton database của app chính.

Nguồn: [Adding interactivity to widgets and Live Activities](https://developer.apple.com/documentation/widgetkit/adding-interactivity-to-widgets-and-live-activities).

### 23.1. Chọn hành động phù hợp

FieldNotes có thể cho **“Đã xem trạng thái”** trên widget, nhưng không nên đưa thao tác “Xóa vĩnh viễn ghi chú”, “Chia sẻ lên mạng” hoặc “Đổi tenant” vào một Button không có UI xác nhận.

Ví dụ contract:

~~~text
Intent ReviewNote:
    input: noteId (opaque)
    execution context: extension/app according to intent
    verify: account bound to widget instance
    verify: note belongs to authorized notebook
    commit: local reviewFlag + outbox if sync required
    output: IntentResult
    refresh: WidgetKit reloads timeline after perform returns
    errors: unavailable/account_locked/conflict
~~~

### 23.2. Swift sườn AppIntent cho một command nhẹ

~~~swift
import AppIntents
import Foundation

struct ReviewNoteIntent: AppIntent {
    static var title: LocalizedStringResource =
        "Đánh dấu đã xem"

    @Parameter(title: "Ghi chú")
    var noteID: String

    init() {}

    init(noteID: String) {
        self.noteID = noteID
    }

    func perform() async throws -> some IntentResult {
        // App-defined shared command facade:
        // must check account/revision/owner and persist
        // the operation before returning.
        try await WidgetReviewCommands.shared
            .markReviewed(noteID: noteID)
        return .result()
    }
}
~~~

Trong SwiftUI entry view (iOS 17+):

~~~swift
Button(intent: ReviewNoteIntent(noteID: "NOTE-204")) {
    Label("Đã xem", systemImage: "checkmark")
}
~~~

**`WidgetReviewCommands` là adapter giả định, không phải Apple API.** Đưa `ReviewNoteIntent` vào **extension target và app target** theo hướng dẫn Apple. Nếu `perform` chạy trong extension, command facade phải dùng shared persistent storage/App Group hoặc một API được cho phép, không mượn RAM của containing app. Sau khi persist state xong rồi mới return để WidgetKit nạp timeline mới; Apple nêu interactive button/toggle sẽ dẫn đến timeline reload sau `perform`. Nếu không thể truy cập auth/protected data, **không giả vờ thành công** bằng cách đổi nhãn tại client; UI có thể đưa user vào app để đăng nhập.

### 23.3. Tác vụ qua AppIntent phải idempotent

Hai lần bấm liên tiếp không được tạo hai thao tác giống nhau hoặc chuyển trạng thái qua lại ngoài ý muốn. Ưu tiên lệnh **“setReviewed(true)”** có request ID/generation/conditional update thay vì `toggle()` không có precondition. Nếu cần network, ghi local intent/outbox bền vững rồi để sync engine thực hiện, không giữ intent process cho tới khi upload 40MB.

### 23.4. Mở app thì dùng Link/widgetURL, không lạm dụng Button intent

Apple khuyến cáo Button/Toggle dành cho thao tác thực sự làm việc **không cần mở app**; để mở app, dùng `Link` hoặc `widgetURL`. Đừng định nghĩa một intent chỉ để gọi `openAppWhenRun=true` cho mọi nút nếu deep link đã giải quyết gọn và rõ hơn.

## 24. iOS widget có thể cấu hình: AppIntentConfiguration

Một widget có thể cho user chọn notebook A/B khi thêm widget; trên iOS 17+, dùng `WidgetConfigurationIntent` + `AppIntentTimelineProvider` trong `AppIntentConfiguration`. Không nhầm với `AppIntent` action trên button: một cái mô tả **tùy chọn cấu hình instance**, một cái thực hiện **lệnh khi bấm**.

~~~swift
import AppIntents

struct SelectNotebookIntent: WidgetConfigurationIntent {
    static var title: LocalizedStringResource =
        "Chọn sổ tay hiển thị"

    @Parameter(title: "Mã sổ tay")
    var notebookID: String?

    init() {}
}
~~~

Đây là **sườn contract**, chưa phải picker hoàn chỉnh: một danh sách sổ tay thực tế cần `AppEntity`/dynamic options với authorization/visibility scope, không dùng raw IDs tùy tiện do người dùng nhập. `AppIntentTimelineProvider` nhận configuration và trả entry tương ứng; không cho widget chọn notebook của tài khoản khác hoặc để dữ liệu A lộ sau logout.

Nguồn: [Making a configurable widget](https://developer.apple.com/documentation/widgetkit/making-a-configurable-widget), [AppIntentConfiguration](https://developer.apple.com/documentation/widgetkit/appintentconfiguration).

### 24.1. Tương thích iOS 16 và dưới

Nếu project hỗ trợ OS cũ, không đưa `AppIntentConfiguration`/interactive button iOS 17+ vào code path không có availability guard. Có thể dùng `StaticConfiguration`/IntentConfiguration theo SDK cũ, hoặc hạ chức năng tương tác thành `Link` mở app ở OS chưa hỗ trợ. Không hứa feature parity 100% nếu capability của OS khác.

## 25. iOS WidgetKit privacy: Lock Screen, Always-On và redaction

Widgets thường được nhìn thấy không cần mở app. Apple hỗ trợ đánh dấu view nhạy cảm bằng `privacySensitive(_:)` và các cơ chế redaction/Data Protection ở widget target.

Ví dụ trong SwiftUI view:

~~~swift
Text(entry.updatedLabel)
    .font(.caption)
    .privacySensitive()

// If showing title is explicitly allowed by user:
Text("Ghi chú khảo sát")
    .privacySensitive()
~~~

**`privacySensitive` không phải một hệ thống phân quyền đầy đủ.** App vẫn phải chọn **không đưa full note title/body vào widget snapshot** khi policy không cho, đặc biệt trên lockscreen, watch face, StandBy và bề mặt mirrored. Sau logout, writer ghi redacted snapshot; host có thể giữ render cũ một lúc, nên cần bảo vệ sẵn từ thời điểm chọn design (ví dụ counts-only) và dùng Data Protection phù hợp.

### 25.1. Trạng thái khi device locked

| Tình huống | Hành vi phù hợp |
| --- | --- |
| User cho hiển thị counts trên Home Screen | Có thể dùng summary không PII |
| Widget trên Lock Screen | Ẩn titles/thumbnail khi locked |
| iPhone Always-On | Kiểm redaction/contrast/burn-in theo OS |
| Shared App Group file bị Data Protection khóa | Trả placeholder, không crash |
| Người dùng logout A/login B | Redact A, hiển thị B chỉ sau auth + snapshot commit |
| User bật ẩn nội dung nhạy cảm | Áp `privacySensitive` và/redacted policy |
| Widget mirror sang device khác khi hỗ trợ | Không dựa device fingerprint để cấp quyền |
| Widget host screenshot | Không đưa token, signed URL, GPS/ảnh riêng tư lên UI |

Nguồn: [Creating a widget extension — Hide sensitive content](https://developer.apple.com/documentation/widgetkit/creating-a-widget-extension).

### 25.2. Privacy copy phải trung thực

“Đã đồng bộ” chỉ khi server ACK đúng operation; “3 đang chờ” có thể hiện khi user offline. Không giả “Đang đồng bộ…” như spinner chạy mãi trong một snapshot host, vì widget process không chạy liên tục để xác minh tiến độ từng giây.

## 26. iOS Live Activities: khi nào không dùng WidgetKit timeline?

**ActivityKit Live Activities** hiển thị tiến độ một hoạt động có bắt đầu/kết thúc rõ, ví dụ một phiên kiểm tra đang diễn ra, giao hàng hoặc sự kiện trực tiếp. UI được định nghĩa qua WidgetKit/SwiftUI và có thể xuất hiện trên Lock Screen, Dynamic Island và bề mặt khác theo OS/device. Nhưng **Live Activity không dùng TimelineProvider theo cơ chế widget thông thường**; `ActivityKit` quản lý start/update/end và có thể nhận updates qua push theo setup tương ứng.

Nguồn: [Displaying live data with Live Activities](https://developer.apple.com/documentation/activitykit/displaying-live-data-with-live-activities).

### 26.1. Phù hợp vs không phù hợp với FieldNotes

| Use case | Widget | Live Activity |
| --- | --- | --- |
| Số ghi chú đang chờ | **Có** | Không nên |
| Mở màn hình tạo note | **Có** | Không cần |
| Phiên khảo sát hiện đang chạy, có start/end | Có thể có shortcut | **Có thể** phù hợp |
| Mỗi ảnh upload cập nhật % mỗi giây | Không phù hợp | Chỉ khi business/OS policy phù hợp, không coi là transport engine |
| Việc không có ngày kết thúc, kéo dài nhiều ngày | Snapshot/widget | Không nên lạm dụng Live Activity |
| Hành động “Dừng phiên” ngắn | Widget/shortcut có thể | AppIntent interactive Live Activity khi supported |

### 26.2. Availability/permissions

App phải kiểm `ActivityAuthorizationInfo.areActivitiesEnabled` và lỗi `Activity.request`, limits/số activity đang active và state user đã tắt Live Activities. Không giả định mọi iPad/iPhone/mac/CarPlay đều có một Dynamic Island giống nhau; layouts và khả năng bấm khác nhau theo device/OS. Live Activities **không nên là nơi tự bật GPS hoặc mạng liên tục** chỉ vì đang hiển thị trạng thái, và không bỏ qua các điều kiện background task.

### 26.3. Mã cấu trúc ActivityAttributes

~~~swift
import ActivityKit

struct SurveyActivityAttributes: ActivityAttributes {
    public struct ContentState: Codable, Hashable {
        var completedSteps: Int
        var totalSteps: Int
        var isPaused: Bool
    }

    var sessionId: String
}
~~~

Đây mới là contract; phần request/update/end, push token, permissions và UI `ActivityConfiguration` phải được thiết kế riêng nếu tính năng thật cần. Không tạo Live Activity chỉ vì muốn “widget làm được realtime hơn” mà chưa có một activity lifecycle chính đáng.

## 27. iOS Share Extension: nhận URL/ảnh từ ứng dụng khác

Nếu người dùng mở Safari, Photos hoặc Files và chọn **Share → FieldNotes**, Share Extension chạy dưới host context, nhận `NSExtensionContext` với `NSExtensionItem` và `NSItemProvider`. **Containing app không nhất thiết đang chạy**, và extension có giới hạn thời gian/bộ nhớ/entitlement khác app chính.

~~~mermaid
flowchart TD
    HOST["Safari/Photos/Files user chooses Share"] --> NSE["Share Extension process"]
    NSE --> INPUT["NSExtensionContext / NSItemProvider"]
    INPUT --> CHECK["Validate UTType/size/number/source"]
    CHECK --> COPY["Copy bytes/file into App Group staging"]
    COPY --> META["Commit import envelope in shared store"]
    META --> DONE["completeRequest / success"]
    DONE --> APP["Main app later reconciles import inbox"]
    APP --> AUTH["Choose account/notebook + permission"]
    AUTH --> DB["Durable app-private attachment + outbox"]
    DB --> WIDGET["Publish safe summary snapshot"]
~~~

**Không gọi `completeRequest` trước khi dữ liệu đầu vào được sao chép an toàn.** `NSItemProvider.loadFileRepresentation` có thể cấp một file URL tạm chỉ dùng trong callback/completion scope; phải copy vào App Group staging **trong thời gian quyền và file còn hiệu lực**. Nếu không import thành công, báo lỗi/để user thử lại, không nhắm mắt gọi complete rồi mất file.

Nguồn: [App and system extensions](https://developer.apple.com/documentation/technologyoverviews/app-extensions), [NSExtensionContext](https://developer.apple.com/documentation/foundation/nsextensioncontext).

### 27.1. Bước cấu hình

1. Trong Xcode tạo **Share Extension target**, thiết lập deployment và entitlements.
2. Khai báo extension point và **activation rules** tương ứng nội dung muốn nhận (URL, text, image), không quảng cáo hỗ trợ file type app không giải mã/không kiểm được.
3. Enable **App Groups** cho containing app và share target nếu cần shared staging.
4. Dùng `NSItemProvider` để load item phù hợp UTType; kiểm size, count, duration/content type và quyền đọc.
5. Ghi một **ImportEnvelope** (session ID, source type, checksum, app group file name, createdAt, expiry) trong shared store.
6. Gọi `extensionContext.completeRequest(...)` sau khi commit để host biết kết thúc; nếu thất bại, hiển thị/cancel theo lifecycle.
7. Khi user mở app, xác minh account/target notebook, nhập staging vào local DB/outbox, dọn theo retention.

### 27.2. Swift minh họa đọc URL được chia sẻ

~~~swift
import Foundation
import UniformTypeIdentifiers

func captureSharedURL(
    from provider: NSItemProvider,
    completion: @escaping (Result<URL, Error>) -> Void
) {
    let type = UTType.url.identifier

    guard provider.hasItemConformingToTypeIdentifier(
        type
    ) else {
        completion(.failure(
            CocoaError(.fileReadUnknown)
        ))
        return
    }

    provider.loadItem(
        forTypeIdentifier: type,
        options: nil
    ) { item, error in
        if let error {
            completion(.failure(error))
            return
        }

        guard let url = item as? URL,
              ["https", "http"].contains(
                  url.scheme?.lowercased() ?? ""
              ) else {
            completion(.failure(
                CocoaError(.fileReadCorruptFile)
            ))
            return
        }
        completion(.success(url))
    }
}
~~~

`NSItemProvider` có thể cung cấp nhiều representations, chẳng hạn URL/NSURL/Data tùy host/registered types; ví dụ chỉ xử lý `URL` trực tiếp, **chưa phải importer đầy đủ cho mọi host**. Với image/video dùng `loadFileRepresentation`/`loadDataRepresentation` và staging có giới hạn; phải copy file tạm trong completion, không giữ URL tới ngày hôm sau.

### 27.3. iOS share input là dữ liệu không đáng tin

Không cho extension gửi URL/ảnh thẳng lên server dưới “active account” chưa xác minh. Khi app bị logout, imported item có thể vào **pending inbox chưa gắn account** hoặc yêu cầu user mở app, theo policy; tránh gắn nội dung của host app vào notebook của tài khoản khác. Giới hạn số lượng attachments, bytes, MIME/UTType thực, encoding, tên file, EXIF/GPS và thời hạn staging. Không tự tải nội dung từ mọi HTTP URL trước khi user xác nhận.

## 28. Share Extension file handling: App Group, temp lifetime và quyền

Một file ảnh do host cung cấp có thể chỉ sống trong `loadFileRepresentation` callback. Quy trình đúng:

~~~text
Host NSItemProvider gives tempURL for image/jpeg
  -> inspect declared UTType and actual bytes
  -> check file size limit (ex: 25 MB app policy)
  -> copy into group container /share-staging/<UUID>
  -> verify resulting bytes/checksum and file protection
  -> persist envelope pointing to durable group file
  -> completeRequest for host
  -> main app later reads + authorizes account
  -> import into app-private durable attachment store
  -> transaction note/attachment/outbox
  -> delete group staging after successful commit
~~~

**App Group là vùng chung có entitlement, không tự là “an toàn mãi”**. File staging phải có TTL, encryption/protection phù hợp, tránh backup/diagnostics không mong muốn và dọn trên cả success/failure/restart. Xử lý một ảnh 200MB trong extension bằng một `Data` duy nhất có thể vượt memory; chọn streaming/file copy có giới hạn.

### 28.1. Extension không được dựa vào containing app singleton

Một Share Extension có thể được gọi từ Photos khi FieldNotes không chạy. Nếu code gọi `SessionManager.shared.currentUser` của app target, đó không phải shared singleton; extension cần kiểm persisted auth/context theo kiến trúc riêng và tốt nhất **chỉ stage dữ liệu**. Chọn notebook/tenant/reauth trong app là đường an toàn cho thao tác có hậu quả business.

### 28.2. Đừng ép extension chạy background vô hạn

Extension host có thể kết thúc ngay sau `completeRequest`, hoặc OS terminate khi dùng quá nhiều thời gian/bộ nhớ. Việc kéo từ remote URL/nén ảnh 40MB/upload có thể dài hơn budget. Chỉ stage nhanh, sau đó app/worker/background URLSession tiếp tục khi platform cho phép; không tự khởi chạy containing app bằng private API để “giữ sống”.

## 29. Các iOS extension types khác: chọn đúng thay vì “một extension làm mọi việc”

| Extension point | Dùng cho | Ràng buộc cần nhớ |
| --- | --- | --- |
| WidgetKit widget | Snapshot thông tin, vài actions | Timeline budget, host controls |
| Share Extension | Nhận dữ liệu khi user Share từ app khác | Host lifecycle, input providers, staging |
| Action Extension | Thực hiện hành động trên content được host cấp | Có type restrictions và UI/lifecycle riêng |
| Notification Service Extension | Biến đổi payload notification trước khi hiển thị trong giới hạn OS | Thời gian chạy hạn chế, push/auth/capability |
| Notification Content Extension | Tùy biến hiển thị notification theo OS | Không phải foreground app |
| File Provider Extension | Cung cấp tài liệu từ kho của app trong Files và OS | File coordination, domain, auth, sync phức tạp |
| Custom Keyboard Extension | Bàn phím cho ứng dụng khác | Privacy, input trust, capability restrictions |
| Safari Web Extension | Mở rộng web browsing | Web permissions, review và target riêng |
| Watch complication | Thông tin trên watch face | watchOS WidgetKit target/families/budget |
| WidgetKit Controls | Nút/toggle ở bề mặt Controls OS hỗ trợ | App Intents, OS availability, không có UI tự do |

### 29.1. Khi nào tạo File Provider thay vì Share Extension?

Share Extension nhận **một bản sao do user gửi vào app**. File Provider làm dữ liệu của app xuất hiện/sẵn sàng thao tác qua Files như một provider, đòi domain enumeration, placeholder/download/upload/sync states và cơ chế bảo mật khác hẳn. Nếu sản phẩm chỉ cần “đính ảnh vào ghi chú”, tạo File Provider Extension thường là overengineering.

### 29.2. Notification Service Extension không phải cách vượt BackgroundTasks

Một Notification Service Extension được OS cấp cửa sổ ngắn để biến đổi một push notification được hỗ trợ; **không được coi** là worker chạy hàng giờ để đồng bộ toàn bộ sổ tay. App vẫn cần outbox/idempotency/background transfer theo đúng yêu cầu nghiệp vụ.

## 30. Đưa shortcut và widget link về app: deeplink an toàn

Một deep link như `fieldnotes://note/NOTE-204` hoặc một Universal Link được xác minh **chỉ là yêu cầu điều hướng**. Router phải:

1. Parse URI theo allowlist scheme/host/path; không diễn giải arbitrary SQL/file path.
2. Kiểm signed-in account, tenant và quyền xem note.
3. Nếu account chưa unlock, yêu cầu đăng nhập/unlock và **không hiển thị title cũ**.
4. Nếu note chưa có local hoặc server báo đã xóa, trả trạng thái hợp lệ thay vì crash.
5. Nếu route từ widget instance của account A nhưng app hiện B, không tự mở data A.
6. Phân biệt `open new note editor` (hành động UI) và `create note` (operation nghiệp vụ chỉ sau user xác nhận).
7. Chống repeated navigation, double tap và stale session intents.
8. Dùng OS verified App Links/Universal Links khi dùng HTTPS URLs công khai; custom schemes cần coi URI là input không đáng tin.

### 30.1. Android: PendingIntent flags và mutable input

`PendingIntent.FLAG_IMMUTABLE` phù hợp nút mở Activity khi caller không cần thay extras. `FLAG_MUTABLE` chỉ khi feature thực sự cần do API, không dùng như mặc định. Nếu `PendingIntent` dùng một requestCode cố định cho tất cả note IDs, OS có thể tái sử dụng một identity làm nút của widget A lại mở note B; tạo identity riêng đúng `requestCode/data URI` và revalidate trong Activity.

### 30.2. iOS: widgetURL/Link và App Intent không thay authentication

`widgetURL` dùng URL router, `Button(intent:)` dùng command. Dù iOS lockscreen hạn chế một số interactive actions tới khi user unlock, app/extension vẫn phải kiểm account/authorization của thao tác. Không dùng việc “user có thể đặt widget” làm chứng cứ người đang nhấn có quyền gửi/xóa dữ liệu.

## 31. Đa nền tảng: chia sẻ domain contract, không giả định cùng host API

Nếu ứng dụng dùng Kotlin Multiplatform, Flutter, React Native hoặc một framework hybrid, vẫn cần **native entry point** cho WidgetKit extension và Android AppWidget receiver. Câu hỏi không chỉ “framework có vẽ được một ô UI không?”, mà còn là nó đóng gói extension target, signing, App Groups, host sizing và App Intents ra sao.

| Tầng | Có thể chia sẻ | Adapter riêng theo OS |
| --- | --- | --- |
| Dữ liệu | `NoteSummary`, counts, status, IDs | Room/SQLite vs Core Data/SwiftData/Files |
| API contract | Revision/idempotency/auth decisions | Kết nối mạng/token/permissions |
| Visibility policy | `COUNTS_ONLY/REDACTED/SIGNED_OUT` | Lock Screen, Always-On, launcher |
| Snapshot serialization | Versioned JSON/Codable | App Group vs app-private storage |
| Action contract | `OpenNotebook/CreateNote/MarkReviewed` | PendingIntent/Glance vs AppIntent/Link |
| Scheduling intent | `NeedsRefresh`, outbox event | WorkManager/Glance vs WidgetCenter/BGTask |
| Widget UI | Labels, design tokens, semantics | Glance/RemoteViews vs WidgetKit SwiftUI |
| Share import | Content validation, ownership, storage quota | ContentResolver/Intent vs NSItemProvider/App Group |
| Tests | Fixtures, acceptance, account isolation | Launcher host vs WidgetKit extension |
| Release | Privacy inventory, capability matrix | AndroidManifest vs entitlements/provisioning |

### 31.1. Domain command mẫu

~~~text
WidgetCommand {
    commandId: UUID
    requestedAction: OPEN_NOTE | CREATE_NOTE | MARK_REVIEWED
    requestedNoteId: opaque ID or null
    instanceId: OS-provided widget ID (not a permission)
    accountScope: opaque scope
    snapshotGeneration: Long
}
CommandDecision:
    ACCEPTED_LOCAL | NEEDS_APP_UNLOCK | NEEDS_SIGN_IN
    STALE_INSTANCE | NOT_AUTHORIZED | NOT_FOUND | CONFLICT
~~~

Một `WidgetCommand` không phải access token. Domain resolver luôn đọc session/auth state và repository, kiểm instance owner, expected revision và các preconditions trước khi sửa dữ liệu. **Chia sẻ JSON models không có nghĩa chia sẻ Keychain/Keystore credentials hoặc UI host runtime.**

### 31.2. Feature parity theo mục tiêu người dùng

Android widget có thể đánh dấu ghi chú ngay bằng action callback; một iOS target cũ chưa hỗ trợ interactive widgets có thể mở app vào đúng ghi chú. Đây là **functional parity**, không phải API parity. Giữ nhất quán về quyền riêng tư, offline durability, trạng thái business; không cố có cùng số nút hay lifecycle.

## 32. Bảo mật: snapshot có thể lộ ngoài màn hình app

Widget được nhìn trên Home/Lock Screen, StandBy hoặc thiết bị khác theo OS. Không chỉ token: tiêu đề ghi chú, tên khách hàng, hình ảnh, GPS, số ghi chú đang mở và timestamp cũng có thể mang thông tin nhạy cảm.

| Loại trường | Hiển thị mặc định? | Giải thích |
| --- | --- | --- |
| App icon/name | Có | Không mang nội dung cá nhân |
| Note count | Có thể, tùy preference | Có thể lộ khối lượng công việc |
| Pending count | Có thể, tùy preference | Trạng thái công việc |
| Last update time | Có thể | Metadata có ý nghĩa |
| Note title | **Không mặc định** | Có thể nêu tên khách/địa điểm |
| Full note body | Không | Riêng tư, không phù hợp glance |
| GPS chính xác/track | Không | Location sensitive |
| Thumbnails | Chỉ khi opt-in và redaction | Có thể chứa PII |
| Tokens/signed URLs | **Không bao giờ** | Credentials/capabilities |
| Raw server error | Không | Nội bộ/stack trace |

**Dữ liệu an toàn nhất cho widget thường là dữ liệu không được đưa vào snapshot ngay từ đầu.** OS có thể giữ render cũ ngay cả sau khi app phát lệnh reload/logout; Data Protection/privacySensitive và redaction là nhiều lớp bảo vệ bổ sung.

### 32.1. Logout, generation và callback đến muộn

~~~text
t0 A tạo snapshot generation=41.
t1 Widget hiển thị A pending=3.
t2 A logout → REDACTED generation=42.
t3 B login → B snapshot generation=43.
t4 Worker của A nhận ACK muộn.
Sai: publish snapshot A lên widget toàn cục.
Đúng: kiểm owner/generation, cập nhật A repository
      nhưng không overwrite public snapshot thuộc B.
~~~

Mọi writer (editor save, sync worker, widget action, share import) phải qua **một snapshot coordinator**. Đừng để một worker đời cũ viết snapshot sau khi đã đổi tài khoản.

### 32.2. Checklist bảo mật ở component boundaries

- Android exported receiver chỉ nhận những actions cần; exported share Activity coi mọi Intent extras/URI là **untrusted input**.
- Android `PendingIntent` có identity/immutability đúng, không cho người gọi thay target note tùy tiện.
- iOS App Group cấp đúng targets cần, file protection và TTL phù hợp; không thêm tất cả extensions vào group cho tiện.
- App Links/Universal Links cần domain verification; custom scheme vẫn được parse/authorize.
- Share input phải kiểm **MIME/UTType và bytes thực**; không tin chỉ phần đuôi hoặc declared type.
- Server luôn authorize account/tenant/revision; các flags client không thay phân quyền.
- Không gửi note body/ảnh/token trong analytics, crash reports hoặc screenshot logging của widget.

## 33. Accessibility và responsive layout

Một widget nhỏ không nên trở thành widget chỉ người nhìn tốt mới dùng được. Kiểm **TalkBack/VoiceOver, font scaling, high contrast, dark mode, RTL/localization, screen reader order và touch target**.

| Bề mặt | Thông tin nên ưu tiên | Tránh |
| --- | --- | --- |
| Android nhỏ | App name + pending count | 6 nút hoặc biểu đồ chi tiết |
| Android trung bình | Counts, timestamp, 1–2 actions | Full note list |
| Android lớn | 2–3 summaries, mở app rõ | Navigation screen phức tạp |
| iOS systemSmall | Một chỉ số + nhãn rõ | Bảng 10 dòng |
| iOS systemMedium | Summary, 1 action khi OS hỗ trợ | Text dài |
| iOS accessory Lock Screen | Một nhãn ngắn, redacted | Full note title/body |
| Live Activity compact | Trạng thái phiên rõ | Biểu mẫu dài |
| Share Extension | Import confirmation/Cancel | Editor nhiều bước như app chính |

### 33.1. Semantics/labels

- Android Glance `Image` có `contentDescription` phù hợp; không dùng một icon trạng thái chỉ khác màu mà không có text.
- Nút “Mở sổ tay” phải được TalkBack/VoiceOver mô tả; tránh chỉ để ba chấm không tên.
- iOS SwiftUI có `accessibilityLabel`/`accessibilityValue`, nên đọc “3 mục chờ đồng bộ” thay vì “3”, “Pending”, “Sync” rời rạc.
- Nếu action được bấm, chỉ thông báo “Đã lưu” khi transaction local đã commit; không gọi “Đã đồng bộ” nếu thiếu server ACK.
- Dòng tiếng Việt dài, dấu, Dynamic Type, màn hình nhỏ phải test clipping; ưu tiên nội dung cốt lõi thay thu nhỏ font quá mức.
- WidgetKit có API mô tả accessibility riêng cho widgets/Live Activities. Nguồn: [Apple — Accessible descriptions](https://developer.apple.com/documentation/activitykit/adding-accessible-descriptions-to-widgets-and-live-activities).

### 33.2. Preview không thay launcher host

Android Studio Preview/Xcode Preview giúp rà layout nhưng không xác minh update budget, lockscreen, deep link, app process death hoặc share provider. Cần test trên launcher và extension host thật, gồm nhiều widget instances, resize và OS versions.

## 34. Hiệu năng: tránh hao pin vì một ô thông tin

| Chi phí | Lỗi điển hình | Phương án |
| --- | --- | --- |
| Query toàn DB mỗi render | Widget reload chậm | Public-safe immutable snapshot |
| HTTP trong provider | Timeout, network spam | Main app/background sync |
| Bitmap lớn | IPC/OOM | Thumbnail downsample |
| Refresh sau mỗi phím gõ | Battery/render storm | Debounce/coalescing |
| Reload all widget kinds | Cạn budget | Reload targeted kind |
| Shared JSON nhiều MB | Extension memory pressure | Small summary blob |
| Không cleanup instance | Stale mappings | Dọn instance đã xóa |
| Share 200MB ảnh vào `Data` | Extension bị kill | Bounded file copy |
| AppIntent làm HTTP lâu | Extension bị terminate | Commit outbox rồi schedule |
| Cố live cập nhật từng giây | Host thrash | Live Activity/notification nếu hợp UX |

### 34.1. Metrics cho QA

Đo `snapshotDecodeMs`, `widgetRenderMs`, `reloadRequestCount`, `extensionMemoryPeak`, `shareImportBytes`, `staleAge`, `redactionLatency` và lỗi parse/schema. **Không log full note text, email hay signed URLs**. Request refresh và host render là hai mốc khác nhau, thời gian giữa chúng phụ thuộc OS.

### 34.2. Không giữ extension sống bằng timer

Nếu Share Extension nhận tệp quá lớn hoặc kiểu không hỗ trợ, báo rõ “Mở ứng dụng để hoàn tất” hoặc lỗi. Extension có thời gian/bộ nhớ giới hạn; không tạo background loop/timer để cưỡng ép sống lâu. Sau staging có kiểm chứng, main app/worker thực hiện import và sync theo OS policy.

## 35. Đóng gói và ký ứng dụng: Android manifest khác iOS entitlements

| Hạng mục | Android | iOS |
| --- | --- | --- |
| Widget declaration | `receiver` + provider info XML | Widget Extension target/bundle |
| UI | Glance/RemoteViews | WidgetKit SwiftUI |
| Share entry point | Exported Activity/intent filters | Share Extension point/activation rules |
| Deep link | Intent filter/App Links | Universal Links/custom URL scheme |
| Shared data | App-private repository, widget config | App Groups entitlement trên từng target |
| Permission | Manifest/exported components | Extension sandbox/entitlements |
| Build output | APK/AAB components/resources | App bundle chứa extension bundles |
| Release QA | Merged manifest + launcher + targetSdk | Archive/signing/provisioning/App Group |
| Upgrade | Provider ID/config mapping | Widget kind/schema/App Group migration |

### 35.1. Android kiểm merged manifest

Manifest source có thể khác manifest của **Release variant** sau khi các libraries được merge. Rà exported Activities/Receivers/Providers, intent filters, MIME types và permissions. Android share Activity là một external input endpoint: ngay cả khi được OS mở qua Sharesheet, content URI, text và extras đều phải kiểm trong code.

### 35.2. iOS ký riêng extension targets

Widget và Share Extension có bundle IDs và signing settings tương ứng; App Group capability phải được cấp cho **đúng cả containing app và extension cần dùng**. Thiếu entitlement có thể khiến shared UserDefaults/container không đọc được trong bản Release. Test archive/release-like trên thiết bị; không chỉ tin debug simulator.

### 35.3. App upgrade và snapshot version

- Android không nên đổi tùy tiện provider class/resource khiến các widgets đã ghim mất mapping.
- iOS `WidgetConfiguration.kind` là ID dùng để reload, cần migration nếu đổi.
- Snapshot schema v1→v2 phải được kiểm và fallback, không parse crash loop.
- Đổi App Group ID có thể làm extension không thấy snapshot cũ, dù app DB còn.
- Host có thể giữ cached render một lúc sau app update; nên thiết kế privacy ngay ở dữ liệu gốc.

## 36. Các race conditions phải kiểm

| Tình huống | Nguy cơ | Hành vi đúng |
| --- | --- | --- |
| A logout khi widget đang refresh | A snapshot ghi đè B | Guard generation/account |
| Process kill sau local save | Widget chưa update | Local note/snapshot vẫn bền |
| iOS extension bị kill giữa timeline build | Placeholder hoặc cached UI | Fail-safe, không mất note |
| Android launcher restart | Instance config bị mất | Persist config/rebind |
| User resize widget | Text cắt/overflow | Responsive layout |
| Hai instances chọn hai notebooks | Global selectedNote leak | Per-instance config |
| App Group file đang ghi | Provider đọc nửa JSON | Atomic replace/one-key blob |
| Device locked | Data Protection chặn đọc | Redacted placeholder |
| Share A nhận ảnh, user login B | Nhập ảnh vào B nhầm | Pending inbox + auth |
| Extension kill khi copy temp file | Half staging file | Size/checksum verify + cleanup |
| Double tap button | Duplicate outbox mutation | Idempotency ID |
| Widget URL trỏ note đã xóa | Crash/private leak | Safe not-found state |
| PendingIntent identities trùng | Widget A mở note B | Unique request codes |
| BG job callback về sau logout | Snapshot cũ tái xuất | Generation guard |
| Widget host không refresh ngay | Stale UI | Timestamp, best-effort reload |
| Extension không đọc được token | Unauthorized action | Needs-sign-in/unlock state |

### 36.1. Thứ tự xử lý chuẩn cho widget action

~~~text
tap
 -> parse and validate input
 -> compare widget instance/account/generation
 -> authenticate and authorize target note
 -> begin short DB transaction
 -> mutate note + append outbox if needed
 -> commit
 -> publish new safe snapshot
 -> request widget refresh
 -> schedule background sync
 -> return action result
~~~

Nếu nút chỉ mở app, không cần database transaction; router vẫn phải kiểm auth và URI. Nếu action thay đổi business state, không báo thành công trước local commit; không báo SYNCED trước server ACK.

## 37. Android unit tests và launcher integration

Có thể test privacy gate bằng Kotlin/JVM không phụ thuộc widget host:

~~~kotlin
data class SafeCounts(
    val owner: String,
    val generation: Long,
    val notes: Int,
    val pending: Int
)

sealed interface WidgetPresentation {
    data class Summary(
        val notes: Int,
        val pending: Int
    ) : WidgetPresentation

    data object Redacted : WidgetPresentation
}

fun presentWidget(
    snapshot: SafeCounts?,
    activeOwner: String?,
    minGeneration: Long
): WidgetPresentation {
    if (snapshot == null ||
        activeOwner == null ||
        snapshot.owner != activeOwner ||
        snapshot.generation < minGeneration ||
        snapshot.notes < 0 ||
        snapshot.pending < 0
    ) return WidgetPresentation.Redacted

    return WidgetPresentation.Summary(
        snapshot.notes, snapshot.pending
    )
}
~~~

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class WidgetPolicyTest {
    @Test
    fun accountAIsHiddenAfterLoginB() {
        val a = SafeCounts("A", 41, 12, 3)
        assertEquals(
            WidgetPresentation.Redacted,
            presentWidget(a, "B", 42)
        )
    }

    @Test
    fun validSnapshotShowsCounts() {
        val a = SafeCounts("A", 43, 12, 2)
        assertEquals(
            WidgetPresentation.Summary(12, 2),
            presentWidget(a, "A", 43)
        )
    }
}
~~~

Test này **chỉ kiểm domain logic**, không chứng minh Glance render đúng trên launcher. Test Android trên AVD/thiết bị:

1. Cài app và thêm widget từ widget picker; kiểm metadata/receiver.
2. Resize, font size, locale, dark mode; không tràn nội dung.
3. Tạo hai instances và chọn hai notebooks khác nhau nếu có config.
4. Lưu NOTE-204 offline; xác minh DB, snapshot và host widget.
5. Bấm Open, kiểm direct Activity và auth guard.
6. Double tap action, kiểm chỉ một logical operation.
7. Restart launcher/app process, config và snapshot vẫn có.
8. Logout A/login B, verify no A private contents.
9. Chia sẻ URL/ảnh từ app khác, kiểm URI lifetime và staging.
10. Gửi intents bất thường tới exported share Activity, verify reject.
11. Quan sát không có HTTP/polling mỗi phút từ widget provider.
12. Kiểm TalkBack và screen reader labels theo widget host.

### 37.1. Preview không thay host

Android Studio/Compose preview hữu ích nhưng không kiểm được launcher resize/corner radius, RemoteViews IPC, PendingIntent identity hay process recreation. Dùng ít nhất một launcher trên thiết bị thật và launcher OEM nếu app hướng tới nhiều thiết bị.

## 38. iOS XCTest, previews và extension lifecycle

Tách hàm privacy khỏi WidgetKit host để test bằng XCTest:

~~~swift
import Foundation

func canDisplayWidgetSummary(
    snapshotOwner: String,
    currentOwner: String?,
    locked: Bool
) -> Bool {
    !locked && currentOwner == snapshotOwner
}
~~~

~~~swift
import XCTest

final class WidgetSecurityTests: XCTestCase {
    func testDifferentAccountIsHidden() {
        XCTAssertFalse(
            canDisplayWidgetSummary(
                snapshotOwner: "A",
                currentOwner: "B",
                locked: false
            )
        )
    }

    func testLockedStateIsHidden() {
        XCTAssertFalse(
            canDisplayWidgetSummary(
                snapshotOwner: "A",
                currentOwner: "A",
                locked: true
            )
        )
    }
}
~~~

Test Xcode Preview/WidgetKit host/Share Extension riêng:

- Preview systemSmall/systemMedium, placeholder/snapshot/timeline và Dynamic Type.
- App Group suite name và entitlements của app/widget/share targets.
- `WidgetCenter.reloadTimelines(ofKind:)` từ app sau local commit; không assert hiển thị ngay.
- AppIntent chạy trong extension process, kiểm auth/commit/reload.
- iOS trước 17 có fallback nếu cần hỗ trợ interaction không có sẵn.
- Share URL/ảnh từ Safari/Photos/Files qua `NSItemProvider`, kiểm representation và file temp lifetime.
- Kill Share Extension giữa import; verify orphan staging/TTL cleanup.
- Device lock/after reboot; Data Protection chặn snapshot thì phải placeholder.
- Logout A/login B, callback A muộn không publish dữ liệu cũ.
- VoiceOver, Lock Screen, Always-On nếu device hỗ trợ.
- Test release-like archive, không chỉ debugger.

Apple có [Debugging widgets](https://developer.apple.com/documentation/widgetkit/debugging-widgets). Debugger/WidgetKit simulator có thể khác update budget thực; device QA mới chứng minh hành vi hệ thống.

## 39. Ma trận regression hai nền tảng

| ID | Tình huống | Android | iOS | Kết quả cần chứng minh |
| --- | --- | --- | --- | --- |
| TC01 | Widget mới thêm, chưa có tài khoản | Glance empty state | Placeholder/timeline | Không lộ data cũ |
| TC02 | App có safe snapshot | AppWidget host | WidgetKit entry | Counts và time đúng |
| TC03 | User tạo note offline | DB + Glance refresh | App Group + reload | Đã lưu local, không nói SYNCED |
| TC04 | Worker sync server ACK | WorkManager + snapshot | BGTask/URLSession + snapshot | Pending giảm sau ACK |
| TC05 | Widget refresh bị hoãn | Launcher cached UI | WidgetKit budget | Timestamp rõ, không nói realtime |
| TC06 | 2 widget instances khác notebook | Per-ID config | Config intent | Không trộn notebook |
| TC07 | Resize small/medium | Glance/RemoteViews | Widget families | Không mất key information |
| TC08 | Font scale/Dynamic Type lớn | TalkBack layout | VoiceOver/SwiftUI | Nội dung hiểu được |
| TC09 | Dark/contrast/RTL | Launcher host | WidgetKit host | Không mất nhãn/contrast |
| TC10 | A logout | Gen guard + redacted snapshot | Same in App Group | Không lộ A |
| TC11 | B login, callback A về muộn | Coordinator check | Shared writer check | B không bị ghi đè |
| TC12 | Deeplink ghi chú thuộc tài khoản khác | Activity authorization | URL router auth | Không bypass access |
| TC13 | Double-tap hành động nhỏ | ActionCallback | AppIntent | Không duplicate operation |
| TC14 | Interaction từ màn khóa | OS policy/guard | Device unlock policy | Không làm lệnh nhạy cảm trái ý |
| TC15 | Receiver exported nhận broadcast bất thường | Reject/ignore | N/A | Không chạy business command |
| TC16 | PendingIntent identity trùng | Unique codes/data | N/A | Không mở nhầm note |
| TC17 | Launcher/extension process restart | Widget rebind | WidgetKit relaunched | Snapshot không mất |
| TC18 | Widget removed | Cleanup instance mapping | OS remove | Không xóa note/outbox |
| TC19 | User share URL từ browser | ACTION_SEND | Share Extension | Import validated + consent |
| TC20 | User share image 30 MB | ContentResolver streaming | NSItemProvider file copy | Bounded staging |
| TC21 | URL lạ/invalid scheme | URI parser | UTType/URL parser | Không tự fetch |
| TC22 | Extension bị kill giữa import | Activity restart | Extension termination | Dọn orphan staging |
| TC23 | Input URI/temp URL hết lifetime | Copy within permission | Copy inside file completion | Không mất file durable |
| TC24 | App Group entitlement thiếu | N/A | suiteName read fail | Placeholder, không crash |
| TC25 | Widget schema v1→v2 | Read schema fallback | Codable fallback | Không lộ và không crash |
| TC26 | Hệ thống thiếu bộ nhớ | Widget host re-render | Extension killed | Fallback |
| TC27 | Background sync bị OS hoãn | WorkManager policy | BGTaskScheduler policy | Widget không poll |
| TC28 | Ảnh pending offline nhiều ngày | Data local | Shared safe counts | Không show private attachment |
| TC29 | Live Activity user disabled | Alternative OS surface | ActivityKit disabled | Fallback, không crash |
| TC30 | iOS cũ chưa interactive | Android action normal | Link fallback | User goal vẫn đạt |
| TC31 | Upgrade app | Provider instance migration | Widget kind entitlement | Widgets cũ hồi phục |
| TC32 | Release archive | Manifest review | Provisioning review | Capabilities đúng |
| TC33 | Device tiếng Việt/tiếng Anh | Localized strings | Localized strings | Không cắt label |
| TC34 | Share nhiều input không hỗ trợ | ACTION_SEND_MULTIPLE handling | Multiple NSItemProviders | Reject safely |
| TC35 | User B chọn note của A trong config | Config auth | WidgetConfigurationIntent options | Không enumerate private notes A |
| TC36 | Share staging file cũ bị dọn | Reconciliation | App Group cleanup | Không tạo attachment giả |
| TC37 | Cảnh báo thay đổi notification chưa được cấp quyền | Notification policy | Widget/privacy policy | Không tự xin quyền dư |
| TC38 | Tạo widget nhưng chưa config xong | Android config Activity updates initial | iOS config provider | Widget có placeholder hợp lệ |
| TC39 | Worker hiện pending count mới | `updateAll` targeted | `WidgetCenter` reload targeted | Best-effort update |
| TC40 | Tắt app, người dùng thử share từ app khác | Exported Activity | Independent Share Extension | Không dựa main app singleton |

### 39.1. Phân loại tầng kiểm thử

- **T1 — Unit:** snapshot schema/owner/generation, redaction, idempotency, deep-link parser, content validation và UI state reducers.
- **T2 — Integration:** Glance receiver/launcher test, PendingIntent, Android Sharesheet, WidgetKit timeline, App Group entitlements, AppIntent, Share Extension.
- **T3 — Thiết bị/release QA:** launcher OEM, Lock Screen/Always-On, WidgetKit budgets, memory pressure, app kill, app update, font scale, device language.

TC05/17/24/26/31 đặc biệt khó chứng minh chỉ bằng unit test. Một widget chạy đẹp trong Preview không đảm bảo được host tiến trình thật sẽ giữ/refresh nó đúng khi system pressure hoặc phiên người dùng thay đổi.

## 40. Case Study: FieldNotes widget và Share Extension bảo vệ NOTE-204

### 40.1. Yêu cầu giả định

~~~text
App: FieldNotes (native Android + iOS)
Account: test-A
Notebook: F-204
Note: NOTE-204
Outbox: OP-204, OP-205 are PENDING
Android: Glance widget (summary + open app)
iOS: WidgetKit widget (summary + widgetURL)
Share: URL/image captured by Android share target or iOS Share Extension
Lock screen: counts-only or redacted
Sync: local-first, OS background scheduling outside widget
No camera/location/microphone permission for widget itself
~~~

Mục đích user là **xem nhanh số việc đang chờ**, **mở đúng sổ tay**, **nhập một liên kết/ảnh từ app khác**. Product không cần dashboard realtime từng giây, không cần extension luôn chạy và không có yêu cầu bí mật nào từ SPECIAL_NOTE.

### 40.2. Chuỗi sự kiện đúng

| Mốc | Android | iOS | Bằng chứng |
| --- | --- | --- | --- |
| A viết note offline | Room/outbox local, publish snapshot | Core Data/SQLite local, App Group snapshot | Pending=2, durable |
| User thêm widget | Launcher cấp appWidgetId | Host tạo instance/timeline | Summary hoặc placeholder |
| User bấm Mở | actionStartActivity | widgetURL/Link | Router authorize A/F-204 |
| User share URL | ACTION_SEND Activity | Share Extension | Validated input staged |
| User share ảnh | ContentResolver copy | NSItemProvider file copy | Durable staging, correct owner |
| Share host bị dừng | Reopen/cleanup | Extension killed/recovery | Không mất data đã commit |
| Widget chưa render state mới | Render cached with timestamp | Timeline cached with timestamp | Không nói realtime |
| Worker nhận server ACK | Outbox commit + update widget | Outbox + App Group + reload | Pending giảm |
| A logout | Publish REDACTED gen+1 | Shared redacted snapshot | Không lộ title/ảnh A |
| B login | B snapshot/per instance rules | B snapshot/config validation | Không dùng NOTE-204 A |
| Callback A trả về | Account/generation guard | Same | Không overwrite B |
| App update schema | Safe fallback/migrate | Codable decode fallback | Không crash |

### 40.3. Hai lựa chọn thiết kế còn cân nhắc

**Lựa chọn 1 — Counts-only widget mặc định:** giảm rủi ro lockscreen/share; thích hợp khi NOTE-204 có thông tin khách hàng. Có thể cho opt-in show title ở Home Screen khi product cho phép và redaction phù hợp.

**Lựa chọn 2 — Interactive “Đã xem” trên OS hỗ trợ:** thao tác nhẹ có giá trị nhưng cần idempotent local transaction và auth. Khi iOS minimum target chưa hỗ trợ interactive widgets, fallback mở app. Không nên đưa thao tác “Xóa ghi chú vĩnh viễn” hoặc “Chia sẻ cho mọi người” lên widget vì rủi ro bấm nhầm.

### 40.4. Acceptance criteria

| ID | Điều kiện |
| --- | --- |
| AC-01 | Widget không đòi main app process sống liên tục |
| AC-02 | Không chứa token/full note body/đường dẫn ảnh private |
| AC-03 | Android receiver/metadata build và render trên launcher |
| AC-04 | iOS WidgetKit timeline và App Group entitlement đúng |
| AC-05 | Refresh không hứa SLA giây/phút cụ thể do OS |
| AC-06 | Pending giảm chỉ sau server ACK đúng operation |
| AC-07 | Widget locked có redaction/placeholder đúng |
| AC-08 | Multiple instances không trộn sổ tay |
| AC-09 | Deeplink/account/tenant được kiểm trong app |
| AC-10 | PendingIntent identity không mở nhầm widget |
| AC-11 | Action không duplicate, transaction commit trước UI success |
| AC-12 | Android ACTION_SEND/iOS Share Extension nhập URL/ảnh có xác minh |
| AC-13 | Input URI/temp file được copy trước khi hết quyền |
| AC-14 | Extension bị kill không làm mất dữ liệu đã commit |
| AC-15 | Logout A/login B không lộ dữ liệu A |
| AC-16 | Empty/error/stale/locked states có fallback |
| AC-17 | Layout responsive và accessibility trên thiết bị |
| AC-18 | Release manifest/entitlements/permissions kiểm đúng |
| AC-19 | Không dùng widget như perpetual background worker |
| AC-20 | Minimum OS và feature availability được kiểm trên từng nền tảng |

## 41. Các anti-pattern dễ mắc khi thiết kế widget/extension

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Xem widget như Activity thu nhỏ | Crash/lifecycle sai | Host UI + snapshot |
| Dùng Compose `NavHost` trong Glance | Không tương thích UI set | Glance composables riêng |
| Đọc toàn DB trong mọi render | Tốn pin/latency | Public-safe snapshot |
| Fetch API mỗi lần WidgetKit timeline chạy | Update budget/network fail | Main app sync + shared snapshot |
| Poll mỗi giây vì muốn realtime | Quota/pin | Live Activity/notification nếu đúng activity |
| Không ghi timestamp snapshot | Stale data giống realtime | Display last update |
| Ghi từng key snapshot riêng lẻ | Data mixed generations | One blob/atomic file |
| Đưa token/note body vào shared snapshot | Lộ thông tin | Data minimization |
| App logout rồi chỉ reload mà không redact nguồn | Host có thể giữ A | Publish redacted state + protection |
| Worker A đến muộn ghi đè B | Cross-account leak | Generation/owner guard |
| Dùng widget instance ID như authorization | Bypass quyền | Repository/server check |
| Hardcode notebook global cho nhiều instances | Trộn dữ liệu | Per-widget configuration |
| Đặt `updatePeriodMillis=1000` | Không được OS đảm bảo | ≥30 phút hoặc event updates |
| Gọi `updateAll` mỗi lần gõ | IPC spam | Debounce/coalescing |
| Widget onUpdate chạy HTTP/file copy nặng | Broadcast timeout | WorkManager/repository |
| Android PendingIntent mutable bừa bãi | Intent mutation risk | Immutable/explicit |
| PendingIntent requestCode giống mọi widget | Mở sai note | Unique PendingIntent identity |
| Android receiver exported xử lý xóa note từ intent | App khác có thể gọi | Hạn chế actions, auth guard |
| Dùng callback Glance để start Activity trampoline | Android 12+ bị hạn chế | actionStartActivity |
| Coi WidgetKit `.after(date)` là exact timer | Kỳ vọng sai | Best-effort, timestamp |
| Coi `WidgetCenter.reload` là render ngay | Test flaky | Separate data vs host assertions |
| SwiftUI `@StateObject` như state bền cho widget | Extension bị terminate | Persist model |
| iOS WidgetKit không cấp App Group | Không đọc được snapshot | Entitlement on both targets |
| Dùng UserDefaults.standard của app trong extension | Sandbox khác | Shared suite |
| AppIntent dùng app-only singleton | Không chạy trong extension | Shared persistent command |
| AppIntent double tap tạo duplicate ops | Double count | Idempotency/transaction |
| Button intent chỉ mở app | Semantics sai | Link/widgetURL |
| Không availability guard interactive widget | Crash/build fail OS cũ | iOS 17+ guard |
| Mọi URI share đều coi đáng tin | Malware/PII ingestion | MIME/bytes/quota validation |
| Share Extension lưu temp URL vào DB rồi complete | File mất sau callback | Copy into durable App Group staging |
| Đọc ảnh 200MB vào `Data` | OOM/extension termination | Bounded file copy |
| Share Extension tự upload mọi URL | Data leakage/SSRF risk | User confirm + policy |
| Coi extension có quyền của app chính | Auth/runtime failure | Explicit entitlements/authorization |
| Bật background modes chỉ để extension chạy mãi | OS/review risk | Appropriate background system |
| Xóa hết notes khi widget bị remove | Mất data | Cleanup instance config only |
| Chỉ test Preview screenshot | Miss host/permissions/process | Integration + device QA |
| Quên localization/VoiceOver | Không tiếp cận được | Semantic labels, sizes |
| Không test Release entitlements/merged manifest | Production-only errors | Archive/merged configuration QA |
| Tạo Live Activity để đếm pending suốt nhiều ngày | Sai lifecycle | Standard widget |

## 42. Bài tập thực hành

### Bài A — Chọn đúng điểm tích hợp OS

FieldNotes có bốn nhu cầu: xem 3 mục pending ở Home Screen; nhập URL từ Safari/Chrome; mở ghi chú mới bằng một chạm; hiển thị tiến độ của một phiên khảo sát có start/stop. Hãy gán Android/iOS surfaces cho từng nhu cầu, không ép dùng widget cho tất cả.

### Bài B — Một widget có được chạy liên tục không?

Developer đề xuất đặt một coroutine polling API mỗi 2 giây trong `GlanceAppWidget.provideGlance`, và một `Timer` trong WidgetKit `TimelineProvider`. Nêu ít nhất bốn vấn đề về OS lifecycle, pin, refresh budget và snapshot.

### Bài C — Privacy trước tiên

Ứng dụng có note title “Khảo sát khách hàng K tại địa chỉ X”, counts và token. Dữ liệu nào có thể đưa vào widget snapshot mặc định? Trường nào cần opt-in/redaction? Trường nào **không bao giờ** có mặt?

### Bài D — Android Glance vs Jetpack Compose

Tại sao không copy một màn hình Compose có `NavHost`, `LazyColumn` và `rememberSaveable` nguyên xi vào Glance widget? Nêu ranh giới host/RemoteViews và cách tổ chức UI phù hợp.

### Bài E — Manifest/receiver

Thiết kế manifest receiver Glance và provider info cho widget FieldNotes. `updatePeriodMillis=1000` có khiến OS gửi update đúng mỗi giây không? Nếu không, chọn chiến lược nào khi note pending thay đổi?

### Bài F — Two widgets hai notebooks

A thêm một widget chỉ xem notebook F-204, một widget khác xem F-300. Developer chỉ lưu `selectedNotebookId` toàn app, khi cấu hình widget thứ hai widget đầu hiển thị sai. Thiết kế lại config mapping.

### Bài G — PendingIntent identity

Hai widgets cùng tạo `PendingIntent.getActivity` với requestCode=0 và cùng Intent component, chỉ khác `noteId` extra. Khi dùng `FLAG_UPDATE_CURRENT`, tại sao widget A có thể mở note B? Cách tạo identity riêng và kiểm auth?

### Bài H — Callback Android và navigation

Người dùng bấm “Mở sổ tay” trên Glance; developer dùng `actionRunCallback` rồi từ callback gọi `startActivity`. Tại sao nên dùng `actionStartActivity` trực tiếp, nhất là Android 12+?

### Bài I — Một widget cũ sau app kill

User lưu NOTE-204 local rồi app process bị kill trước khi launcher refresh. Có nên coi ghi chú mất? Chỉ ra source of truth và cách widget phục hồi sau host yêu cầu update.

### Bài J — WidgetKit timeline 09:42

Provider tạo `Timeline(entries:[entry], policy:.after(10:42))`. User sửa note lúc 09:50, containing app gọi `WidgetCenter.reloadTimelines`. Có cam kết 09:50:01 widget hiển thị giá trị mới không? UX nào làm rõ độ mới?

### Bài K — iOS App Group

Containing app lưu `UserDefaults.standard`, widget extension đọc `UserDefaults.standard` và thấy nil. Giải thích sandbox/process boundaries và cách cấu hình App Groups/`suiteName` đúng cho cả targets.

### Bài L — Schema generation

Snapshot v1 thiếu field mới, v2 thêm `generation`. Khi extension v2 đọc blob v1 và lỗi decode, có được crash không? Đưa chiến lược migration/fallback và làm sao không hiển thị data A sau login B.

### Bài M — App Intent interactive

Trên iOS 17+ user bấm “Đã xem” từ widget, `perform()` chạy trong extension process. Developer định gọi singleton của containing app để update Room/Core Data. Lỗi tư duy gì? Trình bày đường commit đúng.

### Bài N — Double tap

Hai lần chạm `MarkReviewed` với cùng `noteId` trong 300ms; một implementation dùng `toggleReviewed()` nên trạng thái quay về ban đầu. Đổi domain command thành thao tác nào và cần điều kiện idempotency nào?

### Bài O — AppIntent vs Link

Nút “Mở chi tiết NOTE-204” chỉ có nhiệm vụ mở màn hình. Có nên tạo AppIntent chạy background để mở app hay dùng `widgetURL`/`Link`? Vì sao?

### Bài P — iOS interactive availability

App có minimum iOS 16 nhưng dùng `Button(intent:)` mà không check availability. Cách cung cấp fallback cho user iOS 16? AppIntentConfiguration có thay thế được mọi dạng widget cũ không?

### Bài Q — Live Activity hay widget?

Một tiến trình khảo sát bắt đầu lúc 08:00 và kết thúc lúc 09:00 cần hiển thị số bước còn lại; một chỉ số “3 pending notes” tồn tại vài ngày. Chọn bề mặt cho từng trường hợp và nêu vì sao Live Activity không phải worker đồng bộ vô hạn.

### Bài R — Android Sharesheet

Một app khác gửi `content://...` image URI tới exported `ImportShareActivity`. App chỉ lưu URI string vào DB và vài ngày sau mới mở. Tại sao việc này rủi ro? Thiết kế import đúng.

### Bài S — iOS NSItemProvider temp file

Share Extension gọi `loadFileRepresentation` lấy temporary URL; nó gọi `completeRequest` rồi mới để main app copy. Vì sao ảnh có thể biến mất? Thứ tự đúng là gì?

### Bài T — Share source không đáng tin

Một URL được share có query token và scheme lạ. Product muốn tự tải preview bằng server. Nêu checks cho scheme, redirects, size, SSRF-like risk và user consent, đồng thời giới hạn dữ liệu trong telemetry.

### Bài U — Logout race

Snapshot A generation=41; sau đó logout A/ login B generation=43; sync worker A trả về ở t=44 và viết snapshot A. Nêu các ràng buộc của snapshot coordinator để không rò dữ liệu.

### Bài V — iOS widget lockscreen

Một widget hiển thị note title có tên khách hàng trên màn khóa. `privacySensitive` có đủ để thay backend authorization và data minimization không? Khi device locked/shared group unreadable thì UI cần hiện gì?

### Bài W — Android security

Một BroadcastReceiver exported xử lý `ACTION_DELETE_NOTE` từ bất cứ app nào. Làm thế nào giới hạn attack surface? Nếu một action thật cần chạy từ widget, nên giữ logic authorization ở đâu?

### Bài X — QA 2 nền tảng

Đưa ít nhất 12 test cases bao phủ widget size, locale, update delayed, process death, multiple instances, pending status, App Group entitlements, share imports, double taps, deep links, logout/account switch và lockscreen.

### Bài Y — Tối ưu pin và ngân sách refresh

Mỗi keystroke gọi `NotesWidget.updateAll` và `WidgetCenter.reloadAllTimelines`. Nếu user gõ 100 ký tự, chỉ số thực sự hiển thị thay đổi một lần khi Save. Nêu cách giảm updates mà vẫn đúng dữ liệu.

### Bài Z — Tiêu chí chọn dự án

Product có ý tưởng “FieldNotes có 6 extensions: Home Widget, Share, File Provider, Notification Service, Keyboard, Live Activity” nhưng thực tế chỉ cần hiển thị số pending và lưu URL. Hãy chọn phạm vi MVP, giải thích về permissions/complexity, chi phí QA và mục tiêu người dùng.

## 43. Gợi ý tự đối chiếu

<details>
<summary>Mở gợi ý đáp án A–Z</summary>

- **A:** Android Glance AppWidget / Android ACTION_SEND share target / App Shortcut hoặc widget button / notification hay surface diễn tiến phù hợp. iOS WidgetKit / Share Extension / App Shortcut-Link / ActivityKit Live Activity nếu phiên có lifecycle thực.
- **B:** Provider/host không giữ process luôn chạy, OS giới hạn update budget, tốn pin/data/IPC, polling có thể bị kill, không giữ state bền. Chỉ đọc snapshot và refresh theo event/OS policy.
- **C:** App name và counts có thể theo preference. Title có khách hàng/GPS/ảnh cần opt-in/redaction hoặc không hiện. Token và signed URL không bao giờ vào snapshot.
- **D:** Glance dùng một tập composables riêng sinh output cho AppWidget/RemoteViews, không phải Compose Activity runtime; dùng UI ngắn, actions và snapshot.
- **E:** Receiver + provider XML + APPWIDGET_UPDATE; `updatePeriodMillis` không nhanh hơn 30 phút và không chính xác. Sau local commit publish snapshot rồi request update, có coalescing.
- **F:** Lưu mapping theo `appWidgetId/GlanceId`, account scope và notebook scope. Khi xóa widget, dọn config của đúng instance.
- **G:** Intent extras không nhất thiết tham gia PendingIntent identity; cùng requestCode/component có thể bị reuse. Dùng unique request code/data Uri; Activity lại kiểm account/tenant/note.
- **H:** Android giới hạn background activity launch/trampoline; `actionStartActivity` mở Activity trực tiếp, callback dành cho short domain action.
- **I:** Local DB/outbox là source of truth; widget có thể stale, lần update sau đọc snapshot mới. Không xóa/recreate note vì host chưa render.
- **J:** Không; WidgetKit refresh theo OS. Có snapshot timestamp và reload request sau commit, không hứa giờ render.
- **K:** App/extension là processes/sandboxes riêng; bật cùng App Group entitlement, dùng `UserDefaults(suiteName:)` hoặc group container, xử lý nil/protection.
- **L:** Decode/migrate theo schemaVersion, fallback redacted/empty, không crash; generation/owner check trước hiển thị.
- **M:** AppIntent có thể chạy extension, không dùng app-only singleton. Dùng shared persistent command/repository, xác minh auth, commit local/outbox trước return.
- **N:** `setReviewed(true)` với expected revision/operationId ổn định, không `toggle()` vô điều kiện. Double tap không phải hai logical actions trái nhau.
- **O:** `Link`/`widgetURL` để navigation. AppIntent interactive dùng cho thay đổi dữ liệu thực, không lạm dụng.
- **P:** Availability guard iOS 17+, iOS 16 dùng Link mở app hoặc StaticConfiguration/legacy widget config phù hợp; không hứa interactive action trên OS không hỗ trợ.
- **Q:** Phiên 08:00–09:00 có thể dùng Live Activity với start/update/end; pending count nhiều ngày dùng widget. Live Activity không tự sync 24/7.
- **R:** URI permission có thể tạm; copy content bounded vào durable private storage trong thời gian grant, validate bytes/type/size rồi ghi note+outbox.
- **S:** FileRepresentation temporary URL có thể chỉ tồn tại trong callback. Copy vào App Group staging trước completeRequest, verify và commit envelope.
- **T:** Allowlist schemes/host, kiểm redirects/size/content, không fetch internal/private addresses qua server proxy, cần consent và redacted logs; không gửi raw URL token.
- **U:** Writer reject stale generation/account, update A repository riêng, publish B only after comparing activeOwner and generation atomically.
- **V:** `privacySensitive` là UI redaction layer, không thay tối thiểu hóa data và backend auth; locked phải placeholder/summary-safe, không crash.
- **W:** Không expose arbitrary business action trên receiver public; explicit PendingIntent/action callbacks với authorization, per-instance config và repository/server check.
- **X:** T1 cho policy/schema/deeplink, T2 cho launcher/WidgetKit/App Group/share, T3 cho lockscreen/host update budgets/process death/OS variations.
- **Y:** Debounce/coalesce theo **save/data projection change**, dùng targeted `updateAll` hoặc `reloadTimelines(ofKind:)`, không update 100 lần/100 ký tự.
- **Z:** MVP: Home Widget + Android share target/iOS Share Extension và deep link. Tránh File Provider/keyboard/notification service/Live Activity nếu không có use case, vì tăng entitlements/permissions, QA và lifecycle complexity.

</details>

## 44. Checklist thiết kế, kiểm thử và phát hành

**Mục đích và lựa chọn OS surface**

- [ ] Có một user goal cụ thể mà widget/extension làm tốt hơn mở app.
- [ ] Đã so widget với shortcut/share/notification/Live Activity.
- [ ] Không tạo extension chỉ vì framework hỗ trợ.
- [ ] Minimum Android/iOS versions và feature flags được xác định.
- [ ] Có fallback khi OS không hỗ trợ interactive controls.
- [ ] UX copy nói rõ dữ liệu snapshot, không cam kết realtime.

**Domain contracts và dữ liệu**

- [ ] App repository vẫn là source of truth cho note/outbox/auth.
- [ ] Snapshot public-safe chỉ có fields tối thiểu.
- [ ] Snapshot có schemaVersion, owner, generation, writtenAt.
- [ ] Readback snapshot bị lỗi/locked cho placeholder, không crash.
- [ ] File snapshot có atomic commit hoặc one-key blob nhất quán.
- [ ] Account A logout không để snapshot mới ghi đè B.
- [ ] Không có token, signed URL, note body, GPS trong widget snapshot.
- [ ] Có policy redaction/retention/backup cho shared data.
- [ ] Server authorization không phụ thuộc widget ID/deep-link ID.
- [ ] Hành động thay đổi dữ liệu có idempotency/revision guard.
- [ ] Background sync giữ outbox riêng, widget không làm scheduler chính.

**Android AppWidget/Glance**

- [ ] Receiver/metadata XML đúng, `APPWIDGET_UPDATE` intent filter.
- [ ] Merged Release manifest có exported/components/permissions phù hợp.
- [ ] Glance composables là UI set được Glance hỗ trợ, không trộn Compose app UI.
- [ ] `provideGlance` không thực hiện HTTP/query DB nặng trên main.
- [ ] Có initial/empty/stale/locked/failure widget states.
- [ ] Mọi PendingIntent có identity riêng khi cần và mutability đúng.
- [ ] Nút mở app dùng direct `actionStartActivity`, không trampoline.
- [ ] Action callback ngắn và kiểm owner/auth/instance.
- [ ] `updatePeriodMillis` không dùng để hứa refresh dưới 30 phút.
- [ ] `updateAll`/`update` chỉ sau dữ liệu commit và coalescing.
- [ ] Widget nhiều instances lưu config per instance.
- [ ] Resize/small/medium/font scale/dark mode/RTL được test.
- [ ] Remove widget cleanup mapping, không xóa business notes.
- [ ] Share target exported validate all input; content URI được copy trong grant.
- [ ] ACTION_SEND_MULTIPLE, MIME mismatch và file quá lớn được xử lý khi hỗ trợ.

**iOS WidgetKit và App Intents**

- [ ] Widget Extension target có `@main`/Widget entry point đúng.
- [ ] `TimelineProvider` có placeholder/snapshot/timeline hợp lệ.
- [ ] Entry render từ small safe snapshot, không fetch HTTP mỗi lần.
- [ ] Widget kind ổn định và dùng trong `WidgetCenter.reloadTimelines`.
- [ ] Timeline policy/refresh budget được hiểu đúng; không SLA giây.
- [ ] App Group entitlement đúng ở app và widget/Share targets.
- [ ] `UserDefaults(suiteName:)`/shared container có nil/protection fallback.
- [ ] `WidgetConfigurationIntent` nếu có chỉ liệt kê tài liệu được phép.
- [ ] AppIntent interactive có availability iOS 17+ và target membership đúng.
- [ ] AppIntent `perform` có auth/transaction/idempotency, không dùng app RAM.
- [ ] Link/widgetURL dùng cho navigation, không lạm dụng Button intent.
- [ ] `privacySensitive`/Data Protection/Lock Screen redaction được kiểm.
- [ ] Share Extension activation rules/UTType đúng, không quảng cáo loại không hỗ trợ.
- [ ] NSItemProvider temporary files được copy trước `completeRequest`.
- [ ] App Group staging có quota/TTL/cleanup và owner confirmation.
- [ ] Live Activity chỉ có khi session start/end hợp use case.
- [ ] Archive entitlement/provisioning/App Store privacy review được kiểm.

**Kiểm thử và vận hành**

- [ ] Có unit tests snapshot privacy, generation, owner, schema migration.
- [ ] Có test double-tap action và account-switch race.
- [ ] Android launcher/receiver/RemoteViews/Glance được test trên thiết bị/AVD.
- [ ] iOS WidgetKit/Share extension/App Group được test trên device/release-like.
- [ ] Có test Lock Screen, Always-On, Dynamic Type, TalkBack/VoiceOver.
- [ ] Có test nhiều widget instances và per-instance config.
- [ ] Có test app/process/launcher/extension bị terminate/restart.
- [ ] Có test malformed URL/image, oversized file và expired URI permission.
- [ ] Có test no network, stale timeline, update budget và user logout.
- [ ] Crash/log telemetry không chứa private note body/token/URI.
- [ ] Mỗi feature có owner/quy trình maintenance cho OS version tiếp theo.
- [ ] Có release notes/fallback nếu extension unavailable.

## 45. Tổng kết

- **Widget là điểm nhìn và điểm thao tác ngắn do OS host quản lý**, không phải một Activity/SwiftUI screen chạy không ngừng.
- **Android Glance** giúp viết widget với Kotlin nhưng vẫn chịu các ràng buộc AppWidget/RemoteViews/launcher, PendingIntent và background execution.
- **iOS WidgetKit** dùng timeline/entry do hệ thống điều phối, extension process riêng và update budget. `WidgetCenter.reloadTimelines` là yêu cầu cập nhật, không bảo đảm đúng giây.
- **App Groups** là ranh giới chia sẻ dữ liệu quan trọng trên iOS; phải có entitlements cho từng target, schema version và fallback khi locked/unavailable.
- **Android ACTION_SEND và iOS Share Extension** là công cụ nhập dữ liệu từ app khác, khác hẳn widget; input phải được validate, file tạm phải được copy vào staging bền vững khi quyền còn hiệu lực.
- **Interactive widgets và App Intents** cần command có auth/idempotency/transaction; một nút không nên đổi dữ liệu riêng tư bằng việc sửa UI mà không ghi repository.
- **Live Activities** phù hợp phiên có lifecycle start/update/end; không phải cách ép widget tĩnh cập nhật mỗi giây hoặc chạy upload nền vô hạn.
- **Privacy trước layout:** counts-only, redaction, Data Protection và không giữ title/body/token trong snapshot sẽ an toàn hơn che nội dung sau khi đã render.
- **Đổi tài khoản là test bắt buộc:** worker callback từ A về muộn không được hiển thị/ghi dữ liệu A trong widget của B.
- **Phần dùng chung đa nền tảng là domain contract và tests**, không phải host runtime, permissions, entitlements hay scheduler.
- **Release QA cần host thật và archive thật**, không chỉ UI previews; kết quả kỹ thuật và UX phải được kiểm trên OS/deployment mục tiêu.

Một widget/extension được thiết kế tốt giúp người dùng **thực hiện đúng một thao tác nhỏ hoặc nhìn thấy đúng một thông tin cần thiết**, vẫn giữ quyền truy cập, dữ liệu ngoại tuyến và trạng thái đồng bộ nhất quán với ứng dụng chính.

## Tài liệu tham khảo chính thức

- Android Developers — [App Widgets overview](https://developer.android.com/develop/ui/views/appwidgets).
- Android Developers — [Create a basic App Widget](https://developer.android.com/develop/ui/views/appwidgets).
- Android Developers — [Build an advanced app widget](https://developer.android.com/develop/ui/views/appwidgets/advanced).
- Android Developers — [Flexible widget layouts](https://developer.android.com/develop/ui/views/appwidgets/layouts).
- Android Developers — [AppWidgetProviderInfo](https://developer.android.com/reference/android/appwidget/AppWidgetProviderInfo).
- Android Developers — [AppWidgetProvider](https://developer.android.com/reference/android/appwidget/AppWidgetProvider).
- Android Developers — [AppWidgetManager](https://developer.android.com/reference/android/appwidget/AppWidgetManager).
- Android Developers — [Jetpack Glance](https://developer.android.com/develop/ui/compose/glance).
- Android Developers — [Create App Widget with Glance](https://developer.android.com/develop/ui/compose/glance/create-app-widget).
- Android Developers — [Manage and update GlanceAppWidget](https://developer.android.com/develop/ui/compose/glance/glance-app-widget).
- Android Developers — [User interaction in Glance](https://developer.android.com/develop/ui/compose/glance/user-interaction).
- Android Developers — [Glance widget configuration](https://developer.android.com/develop/ui/compose/glance/configuration).
- Android Developers — [App Widgets quality](https://developer.android.com/develop/ui/views/appwidgets/quality).
- Android Developers — [Receiving shared data](https://developer.android.com/training/sharing/receive).
- Android Developers — [Sharing simple data](https://developer.android.com/training/sharing/send).
- Android Developers — [Intent ACTION_SEND](https://developer.android.com/reference/android/content/Intent#ACTION_SEND).
- Android Developers — [FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider).
- Android Developers — [PendingIntent](https://developer.android.com/reference/android/app/PendingIntent).
- Android Developers — [App shortcuts](https://developer.android.com/develop/ui/views/launch/shortcuts).
- Android Developers — [Quick Settings tiles](https://developer.android.com/develop/ui/views/quicksettings-tiles).
- Android Developers — [WorkManager background tasks](https://developer.android.com/develop/background-work/background-tasks/persistent).
- Apple Developer — [WidgetKit](https://developer.apple.com/documentation/widgetkit).
- Apple Developer — [Creating a widget extension](https://developer.apple.com/documentation/widgetkit/creating-a-widget-extension).
- Apple Developer — [Developing a WidgetKit strategy](https://developer.apple.com/documentation/widgetkit/developing-a-widgetkit-strategy).
- Apple Developer — [Timeline](https://developer.apple.com/documentation/widgetkit/timeline).
- Apple Developer — [TimelineProvider](https://developer.apple.com/documentation/widgetkit/timelineprovider).
- Apple Developer — [Keeping a widget up to date](https://developer.apple.com/documentation/widgetkit/keeping-a-widget-up-to-date).
- Apple Developer — [WidgetCenter](https://developer.apple.com/documentation/widgetkit/widgetcenter).
- Apple Developer — [AppIntentConfiguration](https://developer.apple.com/documentation/widgetkit/appintentconfiguration).
- Apple Developer — [Making a configurable widget](https://developer.apple.com/documentation/widgetkit/making-a-configurable-widget).
- Apple Developer — [Adding interactivity to widgets and Live Activities](https://developer.apple.com/documentation/widgetkit/adding-interactivity-to-widgets-and-live-activities).
- Apple Developer — [Configuring App Groups](https://developer.apple.com/documentation/xcode/configuring-app-groups).
- Apple Developer — [App and system extensions](https://developer.apple.com/documentation/technologyoverviews/app-extensions).
- Apple Developer — [NSExtensionContext](https://developer.apple.com/documentation/foundation/nsextensioncontext).
- Apple Developer — [NSItemProvider](https://developer.apple.com/documentation/foundation/nsitemprovider).
- Apple Developer — [Share extensions](https://developer.apple.com/library/archive/documentation/General/Conceptual/ExtensibilityPG/Share.html).
- Apple Developer — [ActivityKit: Live Activities](https://developer.apple.com/documentation/activitykit/displaying-live-data-with-live-activities).
- Apple Developer — [Widget accessibility descriptions](https://developer.apple.com/documentation/activitykit/adding-accessible-descriptions-to-widgets-and-live-activities).
- Apple Developer — [Debugging widgets](https://developer.apple.com/documentation/widgetkit/debugging-widgets).
- Apple Developer — [File protection types](https://developer.apple.com/documentation/foundation/fileprotectiontype).
- Apple Developer — [App privacy details](https://developer.apple.com/app-store/app-privacy-details/).
- OWASP — [Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
