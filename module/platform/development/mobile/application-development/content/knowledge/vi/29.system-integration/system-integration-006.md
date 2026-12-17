# Tích hợp lịch, danh bạ hoặc dịch vụ hệ thống theo quyền cần thiết

## 1. Một thao tác của người dùng không đồng nghĩa quyền truy cập cả thiết bị

Trong ứng dụng **Sổ tay hiện trường**, kỹ thuật viên có thể tạo một lịch hẹn khảo sát từ báo cáo, chọn người liên hệ để gọi điện và chia sẻ bản tóm tắt công việc cho đồng nghiệp. Nếu lập trình viên cứ thấy chữ “lịch” liền xin quyền đọc toàn bộ sự kiện, thấy chữ “liên hệ” liền xin quyền truy cập cả danh bạ, ứng dụng có thể hoạt động nhưng đã **mở rộng phạm vi dữ liệu vượt mục đích**. Quyền rộng còn làm tăng rủi ro lộ lịch sinh hoạt, quan hệ cá nhân và tài khoản đồng bộ ngoài phạm vi công việc.

Câu hỏi thiết kế phải là: **Người dùng muốn làm việc gì, dữ liệu nào thật sự cần đi qua app, ai xác nhận thao tác và kết quả được kiểm chứng ở đâu?** Ví dụ:

- “Thêm hẹn khảo sát 14:00 vào lịch của tôi” có thể chuyển sang **giao diện thêm sự kiện của lịch hệ thống**, cho user rà soát và tự lưu. Ứng dụng không nhất thiết cần đọc lịch.
- “Chọn một số điện thoại để liên hệ” có thể dùng **system contact picker**, chỉ nhận thuộc tính được người dùng chọn. Ứng dụng không cần quét hàng nghìn liên hệ.
- “Tìm khoảng trống để xếp hẹn giữa nhiều sự kiện” là chức năng **đọc lịch thực sự**; khi đó mới xem xét yêu cầu quyền calendar read/full, kèm giới hạn thời gian, tài khoản và quyền lưu dữ liệu.
- “Gửi email/chia sẻ báo cáo” thường nên dùng **system compose/share sheet**, để user quyết định người nhận và nội dung, thay vì xin quyền toàn bộ tài khoản mail/danh bạ.

Bài thuộc chương **Tích hợp hệ điều hành** của module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi module gồm thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào giải pháp đa nền tảng phù hợp. Trọng tâm ở đây là **lịch, danh bạ và các dịch vụ do ứng dụng/hệ điều hành khác cung cấp**, trong đó ưu tiên **user-mediated actions** thay vì xin quyền truy cập rộng. Không có `SPECIAL_NOTE` hay `PRACTICE_CONTEXT` bổ sung; tất cả tình huống và số liệu là giả định để học.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **mở system UI để user chọn/xác nhận** và **truy cập trực tiếp Calendar/Contacts provider** bằng quyền của app.
2. Thiết kế **permission ladder**: không dùng permission nếu không cần → chỉ item user chọn → write-only/limited → full access khi có bằng chứng nhu cầu.
3. Dùng Android **`Intent`, `CalendarContract`, `ContactsContract`, Activity Result APIs, `ContentResolver`** và các quyền `READ_CALENDAR`, `WRITE_CALENDAR`, `READ_CONTACTS`, `WRITE_CONTACTS` đúng phạm vi.
4. Dùng iOS/iPadOS **EventKitUI, EventKit, ContactsUI, `CNContactStore`**, phân biệt iOS 17+ calendar write-only/full và iOS 18+ contacts limited access.
5. Dùng các dịch vụ soạn **gọi điện, SMS, email, chia sẻ tệp** qua UI hệ thống khi người dùng chủ động yêu cầu, không xin các quyền nguy hiểm không cần thiết.
6. Xử lý **permission denied/limited/revoked**, không có app xử lý intent, user cancel, Activity/scene recreation và callback đến muộn.
7. Thiết kế đường dữ liệu **app → system UI/provider → app/server**, giảm field/retention, kiểm tra account owner và chống ghi trùng.
8. Tránh lỗi **URI permission, implicit intent injection, deep link, token trong share extras, timezone/DST**, và không nhầm mở màn compose với đã lưu/gửi.
9. Lập ma trận kiểm thử Android/iOS theo quyền và OS version, tạo bài thực hành có giải pháp cùng kiểm tra số liệu.

### 1.2. Tình huống xuyên suốt

Ứng dụng thử có tài khoản **A** và **B**, một lịch hẹn công việc `VISIT-101` và một báo cáo `REPORT-101`.

| Chức năng | Người dùng muốn làm | Mặc định nên thử trước | Không làm mặc định |
|---|---|---|---|
| **CAL-101** | Đưa một lịch hẹn `VISIT-101` vào lịch cá nhân. | Giao diện tạo event hệ thống, user kiểm tra/sửa/lưu. | Xin read/full calendar, quét lịch của mọi tài khoản. |
| **CNT-201** | Chọn một người để gọi/đính làm đầu mối. | System contact picker, chỉ lấy số điện thoại/email do user chọn. | Upload toàn bộ address book. |
| **SHARE-301** | Chia sẻ bản tóm tắt `REPORT-101`. | System share sheet/compose, nội dung đã được xem trước. | Gửi tệp chứa bí mật tới recipient mặc định, hoặc tự gửi không xác nhận. |

Khi dùng ví dụ account A/B: **A** có quyền với `VISIT-101`, còn B không được xem dữ liệu riêng của A. Các ID mang tính minh họa, không đại diện URI/provider IDs hoặc credentials thực.

## 2. Permission ladder: dùng quyền ít nhất có thể

### 2.1. Thang quyền theo nhu cầu

~~~mermaid
flowchart TD
    NEED[User intent: thêm lịch / chọn liên hệ / chia sẻ] --> MANUAL{Có thể nhập tay hoặc chọn qua UI hệ thống?}
    MANUAL -->|Có| UI[User-mediated system UI/picker/compose]
    MANUAL -->|Không đủ| SCOPE{Chỉ cần dữ liệu đã chọn hoặc ghi mới?}
    SCOPE -->|Có| LIMITED[Item-scoped grant / write-only / limited authorization]
    SCOPE -->|Không| READ[Đề xuất read/full provider access có rationale]
    UI --> CHECK[User xác nhận / cancel / kết quả cần verify]
    LIMITED --> CHECK
    READ --> CHECK
    CHECK --> SAFE[Data minimization + ownership + retention]
~~~

**Không cấp quyền tự động theo tên màn hình.** Quyền hệ điều hành cho app khả năng gọi API trong scope, không tự cho phép gửi dữ liệu lên cloud hoặc dùng cho mục đích mới. Ngược lại, chọn qua system UI có thể cung cấp **một URI/đối tượng được phép sử dụng**, không tạo quyền đọc mọi thứ.

### 2.2. So sánh các mức truy cập

| Mức | Khả năng của app | Ưu tiên khi |
|---|---|---|
| **Không đọc dữ liệu hệ thống** | Mở dialog/system UI để user chọn và xác nhận. | Chỉ tạo một event, gọi một số, chia sẻ một tệp. |
| **Item-level selection** | Chỉ nhận liên hệ/tệp/giá trị user chọn, grant có scope và vòng đời. | Gắn một contact hoặc một tài liệu vào báo cáo. |
| **Write-only** | Tạo mới nhưng không đọc toàn bộ dữ liệu hiện có. | Tạo lịch hẹn trực tiếp mà không cần availability search (iOS 17+). |
| **Limited** | Chỉ truy cập tập contacts user cho phép (iOS 18+). | Tìm/lặp lại truy cập một nhóm liên hệ được user chia sẻ. |
| **Full/read/write provider** | Quét, sửa hoặc xóa dữ liệu theo phạm vi API/permission. | Chỉ khi app thực sự là calendar/contact manager hoặc có workflow đòi hỏi. |

Không có một enum thống nhất cho cả Android/iOS; mỗi OS có cơ chế riêng. **Least privilege** là nguyên tắc thiết kế, không phải khẳng định các API này tương đương chức năng.

### 2.3. Quyền user chọn khác quyền backend

User chọn contact trong hệ thống **không** chứng minh tài khoản B được quyền gắn contact đó vào báo cáo của A. User cho calendar access **không** đồng nghĩa người dùng đồng ý sync toàn bộ lịch lên server. Backend vẫn xác minh report ownership, và dữ liệu hệ thống chỉ được upload theo mục đích đã giải thích.

### 2.4. Chọn đúng thời điểm xin quyền

Một lời xin “Cho phép ứng dụng đọc toàn bộ lịch?” ngay lần khởi động sẽ khó hiểu nếu người dùng chỉ mở màn ghi chú. Nên xin theo chức năng: khi user chọn “Tự động tìm thời gian trống”, giải thích cần đọc khoảng lịch nào; khi user chọn “Chọn số liên hệ”, ưu tiên system picker thay vì hỏi toàn bộ danh bạ. Nếu từ chối, **fallback nhập tay hoặc mở system UI** khi khả thi.

## 3. Phân biệt quyền OS, user intent, scope dữ liệu và mục đích lưu

### 3.1. Bốn lớp quyết định

~~~text
Platform capability:
  Calendar Provider / EventKit / Contacts / system UI có sẵn?

OS authorization:
  Permission nào được cấp? write-only, limited, full hay denied?

Feature intent:
  User muốn thêm một cuộc hẹn, chọn một số, hay đồng bộ mọi contact?

Data governance:
  App lưu gì, có upload không, ai xem được, xóa lúc nào?
~~~

Một thao tác user tap “Lưu vào lịch” **không** tự cho quyền app lưu người tham dự, location, số điện thoại và nội dung report vào analytics. Cũng không được xem quyền `READ_CONTACTS` còn được cấp như consent dùng danh bạ cho quảng cáo.

### 3.2. Bảng inventory dữ liệu

| Use case | Trường tối thiểu | Trường không cần mặc định | Nơi đi qua |
|---|---|---|---|
| Thêm lịch hẹn `VISIT-101` | Tiêu đề không nhạy cảm, start/end, timezone, location nếu user đồng ý. | Mọi sự kiện khác, danh sách calendars và attendees. | App → calendar editor. |
| Chọn đầu mối liên hệ | Một tên hiển thị + số hoặc email do user chọn. | Ngày sinh, địa chỉ, ghi chú, ảnh, toàn bộ contact IDs. | System picker → app. |
| Gọi điện cho người đã chọn | Số điện thoại đã kiểm tra. | `CALL_PHONE` nếu chỉ dùng màn quay số. | App → dialer. |
| Soạn SMS/email | Địa chỉ/số, nội dung user kiểm tra. | Quyền đọc tin nhắn/email của người dùng. | App → system composer. |
| Share báo cáo | File/bản tóm tắt user chọn xuất, MIME type và URI grant tạm. | App-private DB, token, hidden metadata/exif không cần. | App → share sheet → app nhận. |
| Kiểm tra lịch trống | Sự kiện trong khoảng thời gian đã giải thích. | Toàn bộ lịch sử nhiều năm. | Direct Calendar Provider/EventKit sau authorization. |

### 3.3. Các nguồn dữ liệu nhạy cảm

- **Lịch** có thể tiết lộ nơi ở, giờ rảnh, lịch chăm sóc y tế, họp nội bộ, tên và email người tham dự.
- **Danh bạ** có thể chứa quan hệ cá nhân, số riêng, người thân, thông tin y tế trong ghi chú, địa chỉ nhà.
- **Tệp được chia sẻ** có thể chứa ảnh EXIF GPS, nhận xét nội bộ, attachment không thuộc báo cáo.
- **URI/provider IDs** không nhất thiết là secrets, nhưng có thể liên kết người dùng hoặc cho phép truy cập theo scoped grant.
- **Log** có thể biến permission-scoped item thành bản sao dữ liệu lưu lâu hơn mục đích.

Những nguy cơ này vẫn tồn tại khi app chạy offline và không truyền Internet. Vì vậy cần xử lý cả **cache, clipboard, previews, notification và backup**, không chỉ TLS.

## 4. Ma trận lựa chọn API Android và iOS

| User story | Android: đường ít quyền | iOS/iPadOS: đường ít quyền | Khi nào cần quyền rộng hơn? |
|---|---|---|---|
| Thêm một sự kiện người dùng quyết định lưu. | `Intent.ACTION_INSERT` với `CalendarContract.Events.CONTENT_URI`. | `EKEventEditViewController` trên iOS 17+ có thể tạo event bằng system-controlled UI mà app không cần Calendar permission. | Tạo tự động không qua editor: Android provider WRITE_CALENDAR; iOS EventKit write-only. |
| Đọc các cuộc hẹn trong 7 ngày để tránh trùng lịch. | `READ_CALENDAR` + Calendar Provider Instances/Events query. | EventKit `requestFullAccessToEvents` iOS 17+ rồi query theo khoảng. | Đây thực sự là use case read; không giả dùng write-only. |
| Chọn một số của người liên hệ. | `ACTION_PICK` theo `ContactsContract.CommonDataKinds.Phone` hoặc chọn contact qua picker. | `CNContactPickerViewController`, chỉ thông tin user chọn. | Cần tìm/đồng bộ nhiều contacts tùy ý: provider/CNContactStore authorization. |
| Tìm contacts có khả năng truy cập lại sau lần chọn. | `READ_CONTACTS` nếu không thể chỉ dùng URI được chọn. | iOS 18+ `CNAuthorizationStatus.limited`, `ContactAccessButton` / access picker. | Đọc mọi contacts: full authorization thực sự cần và được giải thích. |
| Tạo một contact bằng UI hệ thống. | `Intent.ACTION_INSERT` với `ContactsContract.Contacts.CONTENT_URI`. | `CNContactViewController` create flow qua ContactsUI. | Direct create/update contacts mới dùng provider/store rights. |
| Chia sẻ file đã chọn. | `ACTION_SEND`/`Intent.createChooser`, `FileProvider` content URI + tạm grant. | `UIActivityViewController`/`ShareLink`, file export có lifecycle và file protection. | Không cần xin toàn bộ danh bạ, quyền đọc SMS hay quyền mail. |
| Mở màn quay số/soạn tin nhắn. | `ACTION_DIAL`/`ACTION_SENDTO`. | `tel:` URL hoặc `MFMessageComposeViewController`/`MFMailComposeViewController`. | Chỉ xin quyền gọi trực tiếp khi thật sự cần chức năng đó và đáp ứng policy. |

**Cập nhật SDK:** Apple thay đổi Calendar permission từ iOS 17; Contact limited access được giới thiệu với iOS 18. Android Calendar Intents, Contacts Provider và picker có behavior theo phiên bản/provider. Phải kiểm chứng target SDK/deployment version, quyền và UI thực của thiết bị; không lấy một ví dụ ở máy thử làm hợp đồng cho mọi OS.

## 5. Ranh giới tích hợp: app không sở hữu dữ liệu của ứng dụng khác

### 5.1. Đường đi của dữ liệu

~~~mermaid
flowchart LR
    APP[Mobile feature + account A] --> PLAN[Intent & permission decision]
    PLAN --> SYSUI[System picker / editor / share sheet]
    PLAN --> API[Authorized provider API]
    SYSUI --> SELECT[User chooses / edits / cancels]
    API --> SELECT
    SELECT --> VALID[Validate returned URI/contact/event]
    VALID --> OWNER[Check current account + operation generation]
    OWNER --> LOCAL[Minimized local repository]
    OWNER --> SERVER[Authorized backend if explicitly required]
    PLAN -. no bulk read without rationale .-> ALL[Full calendar/contact data]
~~~

### 5.2. Ownership và kết quả

1. **Hệ điều hành/ứng dụng đích sở hữu giao diện và lưu trữ** khi app chuyển sang picker/editor/compose.
2. **User có thể hủy**, sửa tiêu đề/giờ/recipient trước khi hoàn thành.
3. **Trả về từ UI không luôn là ACK đã commit**. Nhiều intents chỉ báo app khác đã mở, không đưa event ID hay kết quả save đáng tin.
4. **App của bạn sở hữu operation state**: ai bấm, từ báo cáo nào, mục đích, có cần đối chiếu sau hay không.
5. **Provider IDs/URIs có vòng đời riêng**: tài khoản lịch bị xóa, contact merge, quyền bị thu hồi hoặc URI grant hết hạn đều có thể làm reference không đọc được.

### 5.3. System chooser là biên tin cậy, không là lớp bảo mật duy nhất

App khác nhận intent/share có thể là một ứng dụng do bên thứ ba phát triển. Nếu user chủ động chọn đích, app cần cung cấp **nội dung đã được giới hạn và xem trước**; khi đã trao cho app nhận, bạn không thể tự xóa các bản bên ngoài. Không gửi access token, DB dump hoặc location history chỉ vì “user mở share sheet”.

## 6. UX xin quyền theo ngữ cảnh và fallback

### 6.1. Giải thích cụ thể trước lời xin quyền

| Tính năng | Microcopy phù hợp | Fallback |
|---|---|---|
| Tạo hẹn qua editor | “Mở Lịch để bạn kiểm tra và tự lưu lịch hẹn khảo sát.” | Tạo lời nhắc trong app hoặc copy thời gian. |
| Kiểm tra lịch trống | “Để gợi ý giờ không trùng, ứng dụng cần xem sự kiện trong khoảng bạn chọn.” | Người dùng tự chọn giờ, không quét lịch. |
| Chọn người liên hệ | “Chọn một số hoặc email từ Danh bạ; chúng tôi chỉ dùng mục bạn chọn.” | Nhập số/email bằng tay. |
| Đồng bộ contact nhóm công việc | “Bạn có thể chia sẻ một số liên hệ với ứng dụng. Chỉ những mục được cho phép mới hiển thị.” | System contact picker/nhập tay. |
| Share tệp | “Kiểm tra bản tóm tắt trước khi chọn ứng dụng nhận.” | Sao chép tóm tắt không nhạy cảm hoặc tải tệp xuống. |

**Đừng hứa “không truy cập contacts” nếu app thật đã đọc toàn bộ `CNContactStore` hoặc provider**. Copy phải phản ánh dữ liệu thực. Nếu có mục đích phụ (gửi server, analytics), cần disclosure riêng và review chính sách.

### 6.2. Denied không đồng nghĩa chức năng phải bị khóa hoàn toàn

User không cho `READ_CONTACTS` vẫn có thể nhập số tay/chọn qua picker theo API cho phép. User không cho full calendar vẫn có thể mở editor để user tự tạo hẹn. Với ứng dụng tập trung vào ghi chú, những fallback này phải là đường khả dụng, không phải màn “Bật toàn bộ quyền mới được sử dụng”.

### 6.3. Trạng thái permission thay đổi ngoài app

Sau khi người dùng mở Settings, app bị nền/kết thúc hoặc từ chối lần trước, phải **kiểm tra lại trạng thái thực** lúc thực hiện. Không dùng Boolean `hasEverGranted` trong Preferences làm quyền hợp lệ vĩnh viễn. Quyền system-level và access tới item-scoped URI có thể thay đổi độc lập.

### 6.4. Tôn trọng người dùng chọn sai/hủy

Không coi dismiss picker như lỗi cần xin permission. Cho quay lại form, giữ dữ liệu user đã nhập, không tự mở lại system UI thành vòng lặp. Nếu contact không có số điện thoại hoặc lịch không có calendar writable, giải thích rõ và đưa lựa chọn thay thế.

## 7. Android: thêm một lịch hẹn bằng Calendar Intent, không xin quyền đọc lịch

### 7.1. Vì sao đây thường là giải pháp đầu tiên?

Khi user bấm **Thêm vào lịch** cho `VISIT-101`, phần mềm chỉ cần cung cấp tiêu đề, ngày giờ, địa điểm được user đồng ý. `Intent.ACTION_INSERT` với `CalendarContract.Events.CONTENT_URI` cho phép **Calendar app tự đưa màn soạn event**; người dùng kiểm tra, sửa, chọn calendar và lưu hoặc hủy. Trường hợp này **không cần `READ_CALENDAR` hay `WRITE_CALENDAR` chỉ để mở editor** theo hướng dẫn Calendar Provider. <https://developer.android.com/identity/providers/calendar-provider>

### 7.2. Kotlin mẫu

~~~kotlin
import android.content.ActivityNotFoundException
import android.content.Intent
import android.provider.CalendarContract
import androidx.activity.ComponentActivity
import java.time.Instant

fun ComponentActivity.openCalendarEditor(
    startAt: Instant,
    endAt: Instant,
    safeTitle: String
): Boolean {
    require(endAt.isAfter(startAt))

    val intent = Intent(Intent.ACTION_INSERT).apply {
        data = CalendarContract.Events.CONTENT_URI
        putExtra(CalendarContract.Events.TITLE, safeTitle)
        putExtra(
            CalendarContract.EXTRA_EVENT_BEGIN_TIME,
            startAt.toEpochMilli()
        )
        putExtra(
            CalendarContract.EXTRA_EVENT_END_TIME,
            endAt.toEpochMilli()
        )
    }

    return try {
        startActivity(intent)
        true // Chỉ có nghĩa: đã mở / giao intent, KHÔNG là đã lưu.
    } catch (e: ActivityNotFoundException) {
        false // Thiết bị không có app phù hợp.
    } catch (e: SecurityException) {
        false // Có thể có restriction của hệ thống.
    }
}
~~~

Code dùng `Instant` để biểu diễn mốc thời gian rõ ràng. `safeTitle` nên là tiêu đề tối thiểu như **“Khảo sát hiện trường”**, không chứa tên khách hàng/bệnh án/địa chỉ riêng tư nếu lịch có thể sync sang tài khoản cá nhân hoặc chia sẻ cho người khác. Người dùng có thể sửa tất cả nội dung trong editor; đừng lấy giá trị `true` của hàm làm bằng chứng user đã bấm Save.

### 7.3. Các biến thể

- Có thể thêm `Events.EVENT_LOCATION` và `Events.DESCRIPTION` **sau khi đã kiểm tra chính sách data minimization**.
- Có thể chuyển `Intent.EXTRA_EMAIL` để gợi ý attendees, nhưng **đừng tự động gửi email khách hàng lên lịch cá nhân** nếu user chưa đồng ý.
- Với all-day event, cần cẩn thận `EXTRA_EVENT_ALL_DAY`, UTC date boundaries và cách calendar app diễn giải ngày; không lấy `start+24h` làm mặc định mọi ngày có DST.
- Với event định kỳ, `Events.RRULE`/recurrence có contract phức tạp; không tự tạo vô hạn events nếu user chỉ muốn một buổi hẹn.
- Nếu Calendar app bị gỡ/tắt hoặc công ty chặn implicit intents, hiển thị fallback **“Tạo lời nhắc trong ứng dụng”** hoặc copy thời gian.

### 7.4. Không nhầm calendar insert với giao dịch hai chiều

~~~text
User taps Add to Calendar
  → App validates VISIT-101 and constructs safe intent
  → External Calendar editor opens
  → User may save, modify or cancel
  → App returns to foreground
  → Internal visit remains unchanged unless
    reliable confirmation/explicit user action available
~~~

Với `ACTION_INSERT`, **không bảo đảm có event ID hay result code phản ánh Save**; sự khác nhau tùy calendar handler. Nếu sản phẩm cần cập nhật/xóa sự kiện sau này một cách chắc chắn, phải cân nhắc cơ chế khác với quyền phù hợp, không giả tích hợp editor tự cung cấp quyền quản lý về sau.

## 8. Android: truy cập Calendar Provider trực tiếp chỉ khi chức năng cần

### 8.1. Những chức năng thật sự cần quyền

`CalendarContract` có tables `Calendars`, `Events`, `Instances`, `Attendees`, `Reminders`. Đọc lịch của user để tìm thời gian trống cần `READ_CALENDAR`. Chèn/sửa/xóa trực tiếp qua provider cần `WRITE_CALENDAR` và calendar writable thực tế. Đối với **một sự kiện do user tự tạo trong editor**, không cần cả hai. <https://developer.android.com/identity/providers/calendar-provider>

### 8.2. Manifest và runtime permission theo nhu cầu

~~~xml
<!-- CHỈ khai báo khi một use case đọc/ghi trực tiếp cần chúng. -->
<uses-permission android:name="android.permission.READ_CALENDAR" />
<uses-permission android:name="android.permission.WRITE_CALENDAR" />
~~~

Android Calendar permissions được bảo vệ theo runtime permission model trên Android hiện đại. Đừng khai báo cả hai chỉ để mở `ACTION_INSERT`. Khi app cần **chỉ đọc** lịch để đề xuất giờ trống, kiểm tra quyền đọc riêng; khi cần trực tiếp tạo sự kiện, thiết kế quyền ghi tương ứng và khả năng calendar cụ thể. Nhóm permission và dialog behavior thay đổi theo Android version/target SDK, nên **không suy menu Settings hoặc thứ tự cấp quyền từ giả định**.

### 8.3. Request READ_CALENDAR đúng lúc

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat

class CalendarAvailabilityActivity : ComponentActivity() {
    private val readCalendarLauncher =
        registerForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            if (granted) {
                // Recheck account/workflow before querying calendar.
                // Query asynchronously and only for requested date range.
            } else {
                // Fallback: user picks a time manually.
            }
        }

    fun requestAvailabilityCheck() {
        val permission = Manifest.permission.READ_CALENDAR
        if (ContextCompat.checkSelfPermission(
                this,
                permission
            ) == PackageManager.PERMISSION_GRANTED
        ) {
            // Query only authorized window and account.
        } else {
            readCalendarLauncher.launch(permission)
        }
    }
}
~~~

Đây là skeleton **không có UI/composable lifecycle hoặc query thực**. Register launcher trước lifecycle phù hợp, giải thích mục đích, xử lý denied/don't-ask-again bằng UX không ép, và **không** lấy callback sau permission dialog làm quyền của account đang ở màn cũ. Permission result có thể quay lại sau navigation/account change.

### 8.4. Query theo khoảng và projection tối thiểu

~~~kotlin
import android.content.Context
import android.provider.CalendarContract
import java.time.Instant

data class BusySlot(
    val beginsAtMs: Long,
    val endsAtMs: Long
)

fun readVisibleBusySlots(
    context: Context,
    from: Instant,
    to: Instant
): List<BusySlot> {
    require(to.isAfter(from))
    val uri = CalendarContract.Instances.CONTENT_URI.buildUpon()
    android.content.ContentUris.appendId(
        uri, from.toEpochMilli()
    )
    android.content.ContentUris.appendId(
        uri, to.toEpochMilli()
    )

    val projection = arrayOf(
        CalendarContract.Instances.BEGIN,
        CalendarContract.Instances.END
    )

    val results = mutableListOf<BusySlot>()
    context.contentResolver.query(
        uri.build(),
        projection,
        null,
        null,
        CalendarContract.Instances.BEGIN + " ASC"
    )?.use { cursor ->
        val beginIndex = cursor.getColumnIndexOrThrow(
            CalendarContract.Instances.BEGIN
        )
        val endIndex = cursor.getColumnIndexOrThrow(
            CalendarContract.Instances.END
        )
        while (cursor.moveToNext()) {
            results += BusySlot(
                beginsAtMs = cursor.getLong(beginIndex),
                endsAtMs = cursor.getLong(endIndex)
            )
        }
    }
    return results
}
~~~

Code chỉ minh họa `Instances` query với **hai trường thời gian** thay vì tải title, description, attendee và location. Cần gọi trên IO dispatcher/coroutine, giới hạn range, xử lý `SecurityException` khi quyền bị thu hồi, database/provider exceptions, visibility/calendar filtering, timezones và recurring events. Query có thể trả sự kiện ở những calendars mà app không nên dùng để tính “rảnh” theo business policy; phải hỏi user chọn calendar/phạm vi khi cần.

**Privacy note:** chỉ có start/end của sự kiện cũng đủ tiết lộ lịch sinh hoạt, nên **không upload các slots lên server theo mặc định**, không ghi vào analytics/log. Nếu chỉ cần trả “có xung đột trong khung giờ này”, hãy tính **trên thiết bị** và bỏ raw slots sau khi dùng.

### 8.5. Ghi trực tiếp qua ContentResolver

Để chèn `Events` bằng provider, phải biết `CALENDAR_ID` của calendar writable do user chọn và quyền `WRITE_CALENDAR` hợp lệ. Ví dụ thu gọn:

~~~kotlin
import android.content.ContentValues
import android.content.Context
import android.net.Uri
import android.provider.CalendarContract
import java.time.Instant
import java.time.ZoneId

fun insertEventDirectly(
    context: Context,
    writableCalendarId: Long,
    title: String,
    startAt: Instant,
    endAt: Instant,
    zone: ZoneId
): Uri? {
    require(endAt.isAfter(startAt))
    val values = ContentValues().apply {
        put(CalendarContract.Events.CALENDAR_ID, writableCalendarId)
        put(CalendarContract.Events.TITLE, title)
        put(
            CalendarContract.Events.DTSTART,
            startAt.toEpochMilli()
        )
        put(
            CalendarContract.Events.DTEND,
            endAt.toEpochMilli()
        )
        put(CalendarContract.Events.EVENT_TIMEZONE, zone.id)
    }

    return context.contentResolver.insert(
        CalendarContract.Events.CONTENT_URI,
        values
    )
}
~~~

**Không gọi mẫu này khi chưa xin quyền phù hợp.** Code chưa chọn `CALENDAR_ID`, kiểm tra writable ACL, duplicate detection, recurring/all-day logic, sync adapter policy, background threading hoặc retry. `Uri?` trả về **không phải** bằng chứng đã đồng bộ tới server calendar account; lịch có thể tiếp tục sync ở service khác, bị sửa, hoặc bị xóa sau đó. Với sản phẩm chỉ cần một event, **ưu tiên editor intent** để khỏi phức tạp.

### 8.6. Không sửa/xóa tùy tiện sự kiện mà app không sở hữu

Calendar Provider có thể chứa lịch của gia đình, công ty và nhiều tài khoản. `WRITE_CALENDAR` về OS permission không tự biến mọi sự kiện thành data nghiệp vụ của app. Phải áp **feature permission/ownership**, chọn calendar theo user intent, kiểm tra event IDs còn hợp lệ, và không tự sửa/xóa các event user đã thay đổi bằng tay trừ khi workflow có hợp đồng rõ.

## 9. Android: chọn một liên hệ bằng system contact picker

### 9.1. Trường hợp phù hợp nhất

`CNT-201` chỉ cần chọn **một số điện thoại** cho đầu mối. Với Android, `Intent.ACTION_PICK`/`ActivityResultContracts.PickContact` hoặc picker một loại dữ liệu từ `ContactsContract.CommonDataKinds` là lựa chọn tốt trước khi xin `READ_CONTACTS`. Người dùng tương tác với Contacts app, app của bạn nhận **URI của mục đã chọn** và đọc trong phạm vi provider cấp. Đừng tự truy vấn mọi liên hệ từ `ContactsContract.Contacts.CONTENT_URI`.

### 9.2. Chọn một trường phone cụ thể

~~~kotlin
import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.provider.ContactsContract
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts

class SelectPhoneActivity : ComponentActivity() {
    private val pickPhone =
        registerForActivityResult(
            ActivityResultContracts.StartActivityForResult()
        ) { result ->
            if (result.resultCode != Activity.RESULT_OK) return@registerForActivityResult
            val selected: Uri = result.data?.data
                ?: return@registerForActivityResult

            // Không lưu toàn URI vào analytics hoặc gửi server.
            // Lấy đúng field user chọn trong callback/IO context
            // với scope do picker/provider cấp, và xử lý denied.
            handlePickedPhoneUri(selected)
        }

    fun openPhonePicker() {
        val pick = Intent(Intent.ACTION_PICK).apply {
            type =
                ContactsContract.CommonDataKinds.Phone.CONTENT_TYPE
        }
        pickPhone.launch(pick)
    }

    private fun handlePickedPhoneUri(uri: Uri) {
        // Implemented in repository/presentation coordinator.
    }
}
~~~

Ví dụ minh họa callback; trong thực tế cần xử lý **không có app giải intent** (ActivityNotFoundException hoặc kiểm tra khả năng) và URI bị thu hồi, account switch, user chọn contact thiếu số hoặc nhiều số. Một số phiên bản/provider có thể đòi `READ_CONTACTS` để truy cập thêm thuộc tính ngoài mục được picker cấp; **không suy URI đã chọn cho phép đọc tất cả bảng/contacts**. Với nhu cầu một field, dùng picker chọn đúng MIME type giúp giảm dữ liệu.

### 9.3. Query dữ liệu được chọn

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import android.provider.ContactsContract

fun readPickedNumber(
    resolver: ContentResolver,
    selectedUri: Uri
): String? {
    val projection = arrayOf(
        ContactsContract.CommonDataKinds.Phone.NUMBER
    )
    return try {
        resolver.query(
            selectedUri,
            projection,
            null,
            null,
            null
        )?.use { cursor ->
            if (!cursor.moveToFirst()) return@use null
            cursor.getString(
                cursor.getColumnIndexOrThrow(
                    ContactsContract.CommonDataKinds.Phone.NUMBER
                )
            )
        }
    } catch (e: SecurityException) {
        null
    } catch (e: IllegalArgumentException) {
        null
    }
}
~~~

Đọc một số do user chọn không đòi **giữ URI mãi**. Tùy app/provider, scoped URI grants có thể ngắn hạn; nếu muốn liên hệ lại về sau, phải có user intent và chính sách lưu số riêng. Khi lưu, chỉ giữ số/alias cần thiết theo business purpose, không tự upload birthday, notes, avatar hoặc cả address book.

### 9.4. Đừng hiểu “không xin READ_CONTACTS” = data không nhạy cảm

Picker tránh full permission nhưng giá trị user chọn vẫn là **personal data**. Nếu người dùng chọn liên hệ gia đình rồi app tự gửi số tới server không giải thích, đó vẫn là rủi ro. Luồng phải nói rõ “dùng số này để gọi/đính báo cáo”, có thể cho user sửa/xóa, có TTL và quyền xem theo account/report phù hợp.

## 10. Android: ContactsContract trực tiếp, khi cần tìm kiếm/làm việc với nhiều contacts

### 10.1. Những trường hợp dùng provider trực tiếp

Ứng dụng thực sự quản lý contacts trong doanh nghiệp hoặc cần tìm/matching nhiều liên hệ liên tục có thể dùng `ContactsContract` và `READ_CONTACTS`; direct write cần `WRITE_CONTACTS` theo Android permission model. Hãy kiểm tra liệu chỉ dùng system picker/nhập tay đủ chưa, vì full contact permission cho phép app tiếp cận **nhiều loại dữ liệu không liên quan**.

### 10.2. Vì sao dữ liệu Contacts Provider phức tạp?

Android Contacts Provider có `Contacts`, `RawContacts` và `Data`. Một contact tổng hợp có thể được liên kết từ nhiều raw contacts thuộc nhiều tài khoản (Google, Exchange, local), và số/địa chỉ nằm trong các `Data` rows. User có thể merge/split/delete, sync adapter có thể cập nhật IDs. Không xây business identity dựa vào `_ID` của Contacts Provider như một mã toàn cầu bất biến. <https://developer.android.com/identity/providers/contacts-provider>

### 10.3. Projection + filter + access scope

~~~kotlin
import android.content.Context
import android.provider.ContactsContract

fun lookupContactNamesByQuery(
    context: Context,
    searchText: String,
    maxItems: Int = 20
): List<String> {
    // Chỉ được gọi SAU khi READ_CONTACTS đang hợp lệ.
    val bounded = searchText.take(80).trim()
    if (bounded.isEmpty()) return emptyList()
    val uri = android.net.Uri.withAppendedPath(
        ContactsContract.Contacts.CONTENT_FILTER_URI,
        android.net.Uri.encode(bounded)
    )
    val names = mutableListOf<String>()
    context.contentResolver.query(
        uri,
        arrayOf(ContactsContract.Contacts.DISPLAY_NAME_PRIMARY),
        null,
        null,
        null
    )?.use { cursor ->
        val index = cursor.getColumnIndexOrThrow(
            ContactsContract.Contacts.DISPLAY_NAME_PRIMARY
        )
        while (cursor.moveToNext() && names.size < maxItems) {
            names += cursor.getString(index).orEmpty()
        }
    }
    return names
}
~~~

Đây là **giản lược minh họa**, cần rà URI construction đúng theo provider, permission handling, debounce, cancellation, pagination/filter, UI IO threading và privacy. Đặc biệt không phát network search query theo từng ký tự nếu không có mục đích. Mẫu dùng **`Uri.withAppendedPath(CONTENT_FILTER_URI, Uri.encode(query))`** vì `withAppendedPath` nhận path segment đã mã hóa; không chuyển sang `buildUpon().appendPath(Uri.encode(query))` vì `appendPath` còn tự mã hóa segment và có thể thành double-encoding. Không lưu names vào logs.

### 10.4. Ghi contact là tác vụ tác động dữ liệu của người khác

`WRITE_CONTACTS` có thể tạo, sửa, xóa records qua provider. Khi chỉ muốn tạo một liên hệ mà user sẽ tự kiểm tra, **mở contact insert UI** bằng Intent ít rủi ro hơn direct write. Nếu app thật cần direct update, cần định nghĩa account source, record ownership, handling contact aggregation, collision, sync conflicts, user confirmation và audit không giữ raw contact payload.

### 10.5. Người dùng thu hồi permission

Provider call có thể trả `SecurityException`/empty cursor sau khi user thu hồi `READ_CONTACTS`. App phải vô hiệu truy vấn, clear caches theo scope, cho fallback nhập tay; **không dùng bản sao danh bạ đã cache trước đó để lách lựa chọn hiện tại**. Dữ liệu đã lưu với mục đích business riêng có thể có chính sách retention khác, cần nói rõ thay vì tự xóa hoặc tự giữ vĩnh viễn.

## 11. Android: soạn số điện thoại, email, SMS, chia sẻ bằng app hệ thống

### 11.1. Mở trình quay số thay vì gọi trực tiếp

User đã chọn số `CNT-201` và bấm **Gọi**. Nếu chỉ muốn chuyển người dùng đến dialer để họ xem/sửa/bấm gọi, dùng `Intent.ACTION_DIAL` với `tel:` URI; thông thường **không cần `CALL_PHONE`**. `ACTION_CALL` lại là hành động gọi trực tiếp có rủi ro và yêu cầu permission/policy khác.

~~~kotlin
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri

fun openDialer(
    context: Context,
    phone: String
): Boolean {
    val normalized = phone.filter {
        it.isDigit() || it == '+' || it == '*' || it == '#'
    }
    if (normalized.length !in 3..24) return false
    val intent = Intent(
        Intent.ACTION_DIAL,
        Uri.fromParts("tel", normalized, null)
    )
    return try {
        context.startActivity(intent)
        true // Dialer opened, not proof a call was placed.
    } catch (e: ActivityNotFoundException) {
        false
    }
}
~~~

Đây chỉ là **validation minh họa**, không phải thư viện chuẩn hóa số điện thoại quốc tế. Đối với các định dạng có extension, số nội bộ, USSD hoặc quốc gia khác, dùng parser theo business contract (ví dụ thư viện điện thoại đã được kiểm chứng) và giữ số gốc để user sửa; không âm thầm biến một số bất kỳ thành số khác. Nếu chạy từ non-Activity context cần flags phù hợp; không gọi ở background không có user intent.

### 11.2. Soạn SMS/email thay vì xin quyền đọc tin nhắn

~~~kotlin
import android.content.Context
import android.content.Intent
import android.net.Uri

fun openSmsComposer(
    context: Context,
    phone: String
) {
    val intent = Intent(Intent.ACTION_SENDTO).apply {
        data = Uri.fromParts("smsto", phone, null)
        putExtra("sms_body", "Xin chào, tôi muốn xác nhận lịch hẹn.")
    }
    context.startActivity(intent) // Catch ActivityNotFoundException in production.
}

fun openEmailComposer(
    context: Context,
    address: String
) {
    val intent = Intent(Intent.ACTION_SENDTO).apply {
        data = Uri.fromParts("mailto", address, null)
        putExtra(Intent.EXTRA_SUBJECT, "Xác nhận lịch hẹn")
    }
    context.startActivity(intent) // Catch ActivityNotFoundException in production.
}
~~~

Nội dung ví dụ là câu chung; trong sản phẩm thật không đặt dữ liệu báo cáo riêng tư vào SMS/email mà chưa có user confirmation. **Start composer không bảo đảm đã gửi SMS/email**. Nếu có nút “Đã liên hệ”, chỉ cập nhật sau xác nhận rõ theo UX, không dựa vào `startActivity` trả về. SMS/email mặc định có thể đi qua nhà cung cấp của người dùng ngoài backend app.

### 11.3. ACTION_SEND và hệ quả khi share

~~~kotlin
import android.content.Context
import android.content.Intent

fun shareSafeSummary(
    context: Context,
    summary: String
) {
    val send = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_TEXT, summary)
    }
    context.startActivity(
        Intent.createChooser(send, "Chia sẻ bản tóm tắt")
    )
}
~~~

`summary` phải được tạo theo **export/share policy**, không chứa token, nhật ký thô, file nội bộ hoặc dữ liệu tài khoản khác. Cho người dùng **xem trước** thứ sẽ gửi. Tên app nhận có thể do người dùng chọn hoặc OS cho thấy các lựa chọn; **không** tin mọi app nhận được dữ liệu là đáng tin. Một khi đã gửi ra ngoài, app không tự thu hồi bản sao đó.

### 11.4. Chia sẻ file đúng bằng `content://`

Với file trong app-private storage, dùng `androidx.core.content.FileProvider` cấu hình paths cụ thể và xuất **content URI** với `Intent.FLAG_GRANT_READ_URI_PERMISSION`; không dùng `file://` trần hoặc mở toàn storage. Kiểm tra:

- File có tồn tại, đúng owner/account, loại và MIME phù hợp.
- Dữ liệu đã được redact (metadata ảnh, GPS, comment, attachments) theo yêu cầu.
- URI grant chỉ cho đọc file được chọn, không toàn thư mục.
- File tạm có TTL và dọn khi được phép; không xóa trước khi app nhận đọc xong.
- Không gắn access token hoặc signed URLs có hạn dài vào share extras.

`ACTION_SEND_MULTIPLE` cho nhiều file có thể mở rộng phạm vi dữ liệu đáng kể; hiển thị rõ danh sách trước khi mở chooser.

### 11.5. Tạo contact qua UI

Android hỗ trợ `Intent.ACTION_INSERT` với `ContactsContract.Contacts.CONTENT_TYPE` và các extras như `ContactsContract.Intents.Insert.NAME`/`PHONE` để mở form tạo liên hệ cho user kiểm tra. Đây là lựa chọn khác với gọi `ContentResolver.insert` trực tiếp và xin `WRITE_CONTACTS`. Hãy kiểm tra app xử lý intent có sẵn, user hủy, và không xem “đã mở form” là “đã lưu contact”.

## 12. Android: Activity Result, process recreation và callback đến muộn

### 12.1. System picker là một workflow riêng với lifecycle UI

Khi `ActivityResultLauncher` mở ứng dụng Lịch/Danh bạ, Activity của bạn có thể bị stopped hoặc **process bị hệ thống kết thúc để giải phóng bộ nhớ**. Callback có thể đến khi Activity được tái tạo. Đừng giữ mọi thông tin về operation, account và báo cáo nguồn trong biến của Fragment/View; lưu **operation ID, account owner, report ID và generation** ở `SavedStateHandle`/repository phù hợp trước khi launch nếu cần recovery.

### 12.2. Operation state machine

~~~mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> LaunchRequested: User taps
    LaunchRequested --> SystemUIOpen: Intent resolved
    LaunchRequested --> Unavailable: No handler or restriction
    SystemUIOpen --> Selected: Picker returned one item
    SystemUIOpen --> UserCancelled: User dismissed
    Selected --> Validating: Check owner/generation and URI
    Validating --> Accepted: Scope still valid
    Validating --> Discarded: Owner changed, stale URI, denied
    Accepted --> SavedInApp: Confirm business association
    SystemUIOpen --> UnknownExternalSave: Calendar editor return ambiguous
~~~

Đối với Contact Picker, một **selected URI** có thể đọc được nếu grant và provider còn hiệu lực. Đối với Calendar Insert Editor, kết quả khác: app thường **không** có event ID hoặc xác nhận save chắc chắn. State machine tách `Selected` khỏi `UnknownExternalSave` để không nói sai.

### 12.3. Ví dụ guard account/generation

~~~kotlin
data class PendingSystemOperation(
    val id: String,
    val accountId: String,
    val reportId: String,
    val generation: Long,
    val kind: String
)

fun acceptPickerResult(
    pending: PendingSystemOperation?,
    currentAccountId: String,
    currentGeneration: Long,
    selectedUriPresent: Boolean
): Boolean =
    pending != null &&
    pending.accountId == currentAccountId &&
    pending.generation == currentGeneration &&
    pending.kind == "PICK_CONTACT_PHONE" &&
    selectedUriPresent
~~~

Đây chỉ là pure guard, chưa gọi provider hay cập nhật DB. Nếu A bắt đầu chọn contact rồi B login trước callback, `accountId/generation` không khớp → **không gắn contact của A vào report B**. Khi permission bị thu hồi giữa các bước, xử lý lỗi từ provider và yêu cầu user chọn lại/nhập tay; không tự lưu số liên hệ như untrusted stale result.

### 12.4. Activity result contracts không tự chống duplicate

Rotation, double taps hoặc hai windows có thể phát hai intents. Hạn chế bằng trạng thái `LaunchRequested/SystemUIOpen`, disable nút ngắn hạn, operation ID ổn định. Nếu callback được giao hai lần hoặc người dùng quay về màn rồi mở lại, repository phải quyết định **lần chọn nào còn hợp lệ**, không gửi hai yêu cầu thêm đầu mối trên server.

### 12.5. Không có app xử lý intent

Một thiết bị enterprise có thể không có app calendar, dialer hoặc email. Dùng handling `ActivityNotFoundException`/`SecurityException`, thử khả năng xử lý phù hợp trên Android, và fallback. Android 11+ package visibility có thể ảnh hưởng kết quả package queries; không xin `QUERY_ALL_PACKAGES` chỉ để biết có calendar editor. Nếu dùng `resolveActivity`, cấu hình package visibility/`queries` nếu thực sự cần và xác minh trên OS target.

## 13. Android: ranh giới Content URI, permission grants và bảo mật

### 13.1. Content URI không phải đường dẫn file công khai

`content://...` là reference do ContentProvider kiểm soát. Không giả định có filesystem path tương ứng, không dùng `File(uri.path)` để lấy file, không lưu một URI string trong DB rồi tin rằng access sẽ còn mãi. Với URI của Contacts/Calendar, quyền cấp có thể phụ thuộc user selection, provider, session và OS.

### 13.2. Khác biệt URI tạm và URI có thể persist

| Loại URI | Quy tắc cần nhớ |
|---|---|
| Contacts item từ `ACTION_PICK` | Chỉ dùng trong scope được provider/OS cấp; **không mặc nhiên có quyền persist dài hạn** hoặc đọc toàn danh bạ. |
| File từ `ACTION_OPEN_DOCUMENT` | Có thể hỗ trợ persistable URI permission theo contract/flags, nếu user chọn và quyền được cấp. |
| File từ `ACTION_GET_CONTENT` | Thường phù hợp chọn nội dung tạm; **đừng giả có persistent grant như SAF OpenDocument**. |
| App `FileProvider` URI | App tạo URI để cấp quyền tạm cho app nhận, thường là grant read. |
| Calendar Provider event URI | Đọc/sửa phụ thuộc Calendar permissions/ACL, không chỉ biết số ID. |

### 13.3. Nhận nội dung từ app khác là input không tin cậy

URI có thể trỏ tới provider độc hại/không tương thích hoặc stream lỗi giữa chừng. Khi xử lý import:

- Xác thực MIME/loại tệp, kích thước và content qua cách an toàn; không chỉ tin filename.
- Giới hạn bytes/thời gian đọc để tránh exhaustion.
- Không tự mở `file://` hoặc network URL từ data ngoại lai không kiểm soát.
- Không xuất nội dung vào public external storage nếu không cần.
- Bảo vệ app-private staging và xóa khi user hủy/TTL.
- Không log toàn bộ URI/path nếu nó có định danh hoặc token.

### 13.4. Kiểm tra `Intent` và ứng dụng đích

Implicit intent có thể được giải bởi nhiều ứng dụng. Nếu action dùng để **chia sẻ dữ liệu nhạy cảm**, cho user xem/được chọn đích; nếu là việc chỉ được gửi cho app/trust domain cụ thể, dùng explicit/verified app integration theo contract và kiểm tra signature khi thật sự cần. Không thêm `FLAG_GRANT_READ_URI_PERMISSION` cho toàn thư mục hoặc broadcast file URI không cần.

### 13.5. Không lạm dụng quyền gọi điện/tin nhắn

`ACTION_DIAL` và `ACTION_SENDTO` khác `ACTION_CALL`, gửi SMS trực tiếp hoặc đọc SMS. Một ứng dụng ghi chú bình thường không cần `READ_SMS`/`SEND_SMS`/`READ_CALL_LOG` chỉ để gợi ý gọi người được chọn. Google Play có chính sách hạn chế quyền SMS/call log rất chặt trong những use case đặc biệt; kiểm tra store policy trước khi thiết kế quyền nhạy cảm.

## 14. Android: lịch thời gian, timezone, recurrence và quyền trên nhiều tài khoản

### 14.1. Calendar event có giờ và vùng

User chọn “14:00–15:00, ngày 20/04/2026 tại Việt Nam”. Nếu timezone của cuộc hẹn là `Asia/Ho_Chi_Minh` (UTC+07 trong ví dụ), start/end UTC instants tương ứng **07:00–08:00Z**. **Không** truyền chuỗi `"2026-04-20 14:00"` không có timezone như một instant hoặc giả rằng máy người nhận cùng timezone.

~~~kotlin
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId

val eventZone = ZoneId.of("Asia/Ho_Chi_Minh")
val date = LocalDate.of(2026, 4, 20)
val start = date.atTime(LocalTime.of(14, 0))
    .atZone(eventZone).toInstant()
val end = date.atTime(LocalTime.of(15, 0))
    .atZone(eventZone).toInstant()
// start = 2026-04-20T07:00:00Z
// end   = 2026-04-20T08:00:00Z
~~~

### 14.2. DST: không cộng giờ mù

Một số timezone có **daylight saving time**. Có ngày địa phương dài 23 hoặc 25 giờ; một local time như 02:30 có thể không tồn tại hoặc lặp. Nếu lịch hẹn là **giờ địa phương**, xác định timezone IANA và giải quyết gap/overlap theo business rules; nếu backend lưu instant, chuyển từ `ZonedDateTime` một cách có chủ ý. Đừng giả “mỗi ngày luôn 24h” cho all-day events và recurrence.

### 14.3. Multi-calendar

Một thiết bị có calendar cá nhân, công ty, gia đình và calendars read-only. Nếu app ghi trực tiếp:

- User cần chọn calendar được phép và writable.
- `CALENDAR_ID` chỉ là provider ID trên thiết bị, không phải toàn cầu.
- Event có thể bị đổi/xóa hoặc sync lại bởi provider.
- Khi user chuyển Google/Exchange account, IDs hoặc khả năng ghi có thể thay đổi.
- Không nhầm quyền đọc calendar của một Android device với quyền truy cập workspace A/B của backend.

### 14.4. Recurrence và đồng bộ

Recurring event có RRULE và nhiều instances. Nếu business app gắn một `VISIT-101` vào một lần xuất hiện của recurrence, phải phân biệt **series master** và **single occurrence**, không tự xóa toàn bộ chuỗi. Sync provider có thể đổi recurrence IDs; direct edit/delete cần hiểu calendar API và user intent sâu hơn việc chỉ thêm một event.

### 14.5. Không lưu external event ID như sự thật bất biến

Một external calendar event ID có thể hữu ích để đối chiếu nhưng không chứng minh user còn quyền hoặc event còn tồn tại. Hãy lưu trạng thái `ExternalCalendarReference` với source/calendar/ID **theo scope và chính sách**, kiểm tra availability trước sửa/xóa. Với use case editor-only, có thể chỉ lưu rằng user **đã mở màn tạo lịch**, không lưu event ID giả hoặc báo “đã thêm” khi chưa xác nhận.

## 15. iOS 17+: dùng EventKitUI để user thêm lịch, không xin full Calendar

### 15.1. Thay đổi quan trọng của iOS 17

Apple tách các mức truy cập Calendar từ iOS/iPadOS 17:

- **System editor `EKEventEditViewController`** có thể tạo event **không cần app xin quyền đọc/ghi Calendar** nếu user trực tiếp quyết định và lưu thông qua EventKitUI (trên deployment target được hỗ trợ).
- **Write-only** qua `requestWriteOnlyAccessToEvents()` khi app cần tự tạo/lưu event nhưng **không cần đọc** calendars và events có sẵn.
- **Full access** qua `requestFullAccessToEvents()` khi app thực sự phải đọc, sửa/xóa, truy vấn lịch của người dùng.
- **Không có mức read-only events riêng** trong mô hình EventKit hiện đại; muốn đọc events qua store thì cần full access.

Do đó **không được xin full calendar permission chỉ để hiện editor tạo một cuộc hẹn**. Đây là điểm Apple nhấn mạnh trong EventKit guidance và TN3152/TN3153. <https://developer.apple.com/documentation/eventkit/accessing-the-event-store>

### 15.2. Mẫu UIKit sử dụng EKEventEditViewController

~~~swift
import EventKit
import EventKitUI
import UIKit

final class CalendarEditorCoordinator: NSObject,
    EKEventEditViewDelegate {

    private let store = EKEventStore()
    private weak var presenter: UIViewController?

    func presentEditor(
        from controller: UIViewController,
        title: String,
        startAt: Date,
        endAt: Date
    ) {
        guard endAt > startAt else { return }
        presenter = controller

        let event = EKEvent(eventStore: store)
        event.title = title
        event.startDate = startAt
        event.endDate = endAt

        let editor = EKEventEditViewController()
        editor.eventStore = store
        editor.event = event
        editor.editViewDelegate = self

        controller.present(editor, animated: true)
    }

    func eventEditViewController(
        _ controller: EKEventEditViewController,
        didCompleteWith action: EKEventEditViewAction
    ) {
        // .saved, .canceled, .deleted: chỉ xử lý đúng
        // nghĩa của callback, không tự sửa báo cáo server.
        controller.dismiss(animated: true)
    }
}
~~~

Đây là **mẫu UIKit triển khai mức cơ bản**, chưa xử lý việc coordinator bị giải phóng trước callback, SwiftUI representable, navigation ownership, localization, read-only calendar hay user chỉnh nội dung. Ở iOS 17+, EventKitUI editor có khả năng sử dụng dữ liệu Calendar trong **UI do hệ thống kiểm soát mà app không được truy cập toàn bộ**, vì vậy có thể không cần hỏi quyền calendar chỉ để thêm event qua editor. Với deployment target cũ, **đối chiếu behavior và usage description** theo phiên bản, không bê giả định iOS 17 về iOS 16.

### 15.3. Kết quả editor nên được hiểu thế nào?

`EKEventEditViewAction` có các kết quả như saved/canceled/deleted theo API. Chúng cho biết action ở editor, **khác với kết quả “đã đồng bộ lên tất cả calendar accounts”**. Nếu user sửa ngày giờ/tiêu đề, bản được lưu có thể khác draft app gửi. Không tự lấy event của user đã sửa làm bằng chứng báo cáo nội bộ phải đổi lịch; nếu muốn đồng bộ ngược, cần luồng xác nhận/business ownership và quyền đọc thực sự tương ứng.

### 15.4. Không truy cập sự kiện khác chỉ vì editor có thể nhìn thấy

Một editor system UI có thể cho user chọn calendars và xem thông tin cần cho việc tạo event. Điều đó **không nâng `EKEventStore` trong app lên full access**. Cố gọi fetch event từ app với write-only/no permission sẽ không có quyền; không tìm đường khác để đọc dữ liệu.

### 15.5. SwiftUI tích hợp EventKitUI

Trong SwiftUI, bọc editor qua `UIViewControllerRepresentable` hoặc đặt coordinator ở UIViewController host. Owner phải sống đủ lâu, delegate dismiss đúng scene, và event draft chỉ chứa field cần. Đối với iPad multiwindow, phải present ở đúng scene/window nơi user tap, không tìm “rootWindow” toàn app có thể sai.

## 16. iOS 17+: requestWriteOnlyAccessToEvents cho chức năng tạo lịch trực tiếp

### 16.1. Khi nào cần write-only?

Ví dụ người dùng bật chức năng “Tự lưu hẹn khảo sát vào một calendar đã lựa chọn theo cơ chế được hỗ trợ”, app muốn **save trực tiếp mà không mở editor mỗi lần**. Khi app tạo/lưu EventKit events bằng code, iOS 17+ có `requestWriteOnlyAccessToEvents()`. Scope này cho phép tạo/saving events nhưng **không đọc** events hiện có, kể cả những events app đã tạo. Nếu workflow phải biết lịch trống, write-only **không đủ**.

### 16.2. Purpose string trong Info.plist

~~~xml
<!-- Chỉ cho target dùng direct write-only EventKit ở iOS 17+. -->
<key>NSCalendarsWriteOnlyAccessUsageDescription</key>
<string>Ứng dụng cần thêm lịch hẹn khảo sát do bạn chọn vào Lịch.</string>
~~~

Nếu cần full access, dùng `NSCalendarsFullAccessUsageDescription` với lý do cụ thể. Trên iOS 17+, chỉ có `NSCalendarsUsageDescription` cũ **không đủ** cho các yêu cầu access level mới. Nếu deployment target hỗ trợ iOS cũ, kiểm tra compatibility APIs và các Info.plist keys cần thiết theo build. Không thêm full usage string chỉ để tăng tỉ lệ user grant.

### 16.3. Swift async minh họa write-only

~~~swift
import EventKit
import Foundation

@available(iOS 17.0, *)
final class CalendarDirectWriter {
    private let store = EKEventStore()

    func addVisit(
        title: String,
        startAt: Date,
        endAt: Date
    ) async throws -> String? {
        guard endAt > startAt else { return nil }

        let granted =
            try await store.requestWriteOnlyAccessToEvents()
        guard granted else { return nil }

        let event = EKEvent(eventStore: store)
        event.title = title
        event.startDate = startAt
        event.endDate = endAt
        event.calendar = store.defaultCalendarForNewEvents

        try store.save(event, span: .thisEvent)
        return event.eventIdentifier
    }
}
~~~

Đây là **ví dụ được giới hạn phạm vi**, không phải giải pháp sync production. `eventIdentifier` có thể thay đổi/trở nên không hợp lệ vì calendar sync/migration, và write-only access **không cho app fetch lại** event ID đó theo cách full access. App cần xử lý `defaultCalendarForNewEvents` không khả dụng/không writable, error `EKError`, timezone, account choice, callback state, duplicate attempts và user revoke. Nếu cần UI để user chọn calendar và chỉnh trước khi lưu, **EventKitUI không xin quyền** là lối đơn giản hơn.

### 16.4. Không tự suy write-only = quyền đọc “các sự kiện do tôi tạo”

Apple mô tả write-only có thể trình một **virtual calendar** để phục vụ lưu và không tiết lộ danh sách calendars/events của người dùng. Không dùng `events(matching:)`/`calendars(for:)` để lấy các sự kiện do app tạo rồi thất vọng vì kết quả rỗng; hãy chọn full access **chỉ khi feature thực sự cần đọc**, đồng thời thay đổi privacy disclosure và tests.

### 16.5. Tính nhất quán với báo cáo

Giả sử backend đã lưu `VISIT-101`, app write-only tạo một event. Nếu `save` thành công nhưng app crash trước khi lưu external ID, retry có thể tạo trùng lịch hẹn vì EventKit write-only không thể đơn giản query lịch tìm sự kiện tương ứng. Cần thiết kế UX/risk trade-off:

- Cho user xác nhận thủ công trước khi thử lại, tránh tự động tạo trùng.
- Duy trì operation/checkpoint local và idempotency logic ở những phần app kiểm soát được.
- Với workflow yêu cầu two-way synchronization chắc chắn, review full access, provider IDs và conflict handling.
- **Không tuyên bố exactly-once event creation trong mọi trường hợp chỉ nhờ một Boolean `saved`**.

## 17. iOS EventKit full access: đọc sự kiện, reminders và scope

### 17.1. Khi nào full là hợp lý?

Một tính năng “kiểm tra lịch rảnh trong 7 ngày theo calendars đã chọn” thực sự cần đọc events. EventKit iOS 17+ cung cấp `requestFullAccessToEvents()`, yêu cầu `NSCalendarsFullAccessUsageDescription`. User có thể từ chối; app cần đưa fallback “Tôi tự chọn giờ” thay vì khóa toàn chức năng báo cáo.

### 17.2. Query Events trong khoảng đã đồng ý

~~~swift
import EventKit
import Foundation

@available(iOS 17.0, *)
func busyIntervals(
    from start: Date,
    to end: Date,
    eventStore store: EKEventStore
) async throws -> [(start: Date, end: Date)] {
    guard end > start else { return [] }

    let granted =
        try await store.requestFullAccessToEvents()
    guard granted else { return [] }

    let predicate = store.predicateForEvents(
        withStart: start,
        end: end,
        calendars: nil
    )
    let events = store.events(matching: predicate)

    return events
        .filter { !$0.isAllDay }
        .map { (start: $0.startDate, end: $0.endDate) }
}
~~~

**Không coi code này là availability engine hoàn chỉnh.** `calendars:nil` có thể bao gồm nhiều nguồn mà user không muốn dùng; cần user calendar selection, event status/availability, all-day busy handling, recurring events, timezone, permission revocation và performance. Lọc `isAllDay` trong code chỉ là **chọn lọc minh họa**, có thể làm kết luận “rảnh” sai nếu all-day event thực sự chặn ngày. Không tự gửi các event titles, locations, attendees hay raw intervals lên server nếu chỉ cần flag conflict.

### 17.3. Quyền reminders là một entity/access khác

Nếu ứng dụng muốn đọc/ghi Reminders qua EventKit thay vì Calendar events, iOS hiện đại dùng authorization và usage description riêng, ví dụ `requestFullAccessToReminders` và `NSRemindersFullAccessUsageDescription`. **Không** xin full calendar access để lấy reminders, và không đồng nhất notifications/local reminders của app với Reminders database. Nếu chỉ cần nhắc việc trong app, local notifications là một giải pháp khác nhưng có permission và OS delivery riêng.

### 17.4. Cache invalidation khi người dùng sửa Calendar

`EKEventStoreChanged` giúp app biết event store có thay đổi; đây là **tín hiệu cần refresh**, không là payload chi tiết đáng tin hoặc quyền đọc. Khi nhận change, kiểm tra authorization và refresh theo khoảng/calendar user đồng ý. Không giả calendar IDs, events hoặc object references bất biến qua sync/restart.

### 17.5. Permission không phải sự chấp thuận export

Full access cho phép app gọi API ở phạm vi hệ điều hành nhưng **không biến mọi event thành nội dung được phép upload cho công ty**. Nếu muốn đồng bộ lịch cá nhân lên backend, phải đánh giá privacy policy, mục đích, người được xem, dữ liệu tối thiểu, thời hạn lưu và luật áp dụng, không dùng “user đã ấn Allow” làm cơ sở duy nhất.

## 18. iOS ContactsUI: chọn contact không cần xin full access

### 18.1. Một contact picker có quyền rất hẹp

`CNContactPickerViewController` hiển thị giao diện Danh bạ để user chọn một hoặc nhiều contacts/properties. Theo tài liệu Apple, app sử dụng picker **không cần được cấp quyền truy cập danh bạ toàn bộ**, và chỉ nhận **lựa chọn cuối cùng của user**. Đây là đường nên ưu tiên khi chức năng chỉ cần chọn một số điện thoại hoặc email. <https://developer.apple.com/documentation/contactsui/cncontactpickerviewcontroller>

### 18.2. Swift UIKit minh họa

~~~swift
import Contacts
import ContactsUI
import UIKit

final class SingleContactPickerCoordinator: NSObject,
    CNContactPickerDelegate {

    private weak var presenter: UIViewController?
    var onSelection: ((String?) -> Void)?

    func present(from controller: UIViewController) {
        presenter = controller
        let picker = CNContactPickerViewController()
        picker.delegate = self
        controller.present(picker, animated: true)
    }

    func contactPicker(
        _ picker: CNContactPickerViewController,
        didSelect contact: CNContact
    ) {
        // Chỉ một email (nếu đã được chọn/exposed).
        let selectedEmail =
            contact.emailAddresses.first?.value as String?
        onSelection?(selectedEmail)
    }

    func contactPickerDidCancel(
        _ picker: CNContactPickerViewController
    ) {
        onSelection?(nil)
    }
}
~~~

Code là **khung UI chọn liên hệ**, chưa đủ để bảo đảm người dùng đã chọn **chính địa chỉ email nào** khi contact có nhiều email. Production nên dùng property selection flow (`contactPicker(_:didSelect:)` với `CNContactProperty` theo thiết kế UI), hiển thị lựa chọn cho người dùng và không tự lấy `first` rồi gửi email. Delegate/coordinator phải sống đủ lâu, được present đúng scene. Picker cho phép một lần truy cập dữ liệu được chọn; không suy app có quyền `CNContactStore` duyệt mọi contact sau callback.

### 18.3. Contact có thể thiếu dữ liệu

Một contact có thể có tên nhưng không có phone/email, có nhiều label (work/home), số nội bộ, số không chuẩn hóa, duplicated raw entries hoặc dữ liệu bị giới hạn do policy/permission. Không “lấy số đầu tiên và gửi SMS ngay”; cho user xem và sửa, không lấy avatar/địa chỉ/note nếu không cần.

### 18.4. iPhone, iPad và multiple scenes

Picker được present từ đúng UI hierarchy. Nếu user mở picker từ Scene A, rồi account switch ở Scene B trước khi callback, kiểm tra immutable owner/generation của operation; không gắn contact A vào report B. Khi scene đóng giữa chừng, xử lý cancel/cleanup, không hiện alert trên scene không còn hoạt động.

### 18.5. Fallback không cần mở danh bạ

Cho phép nhập tên/số/email thủ công. Nếu user không muốn chia sẻ bất kỳ contact nào, tính năng thêm đầu mối vẫn có thể hoạt động với giá trị tự nhập, có validation và quyền dữ liệu theo báo cáo. Không phát sinh prompt Contacts nếu người dùng chỉ nhập một số.

## 19. iOS 18+: CNContactStore có limited access, không phải chỉ Allow/Deny

### 19.1. Những trạng thái Contacts cần xử lý

Từ iOS 18, người dùng có thể cho app **quyền truy cập một phần danh bạ** bằng `CNAuthorizationStatus.limited`. Các trạng thái thường gồm `notDetermined`, `restricted`, `denied`, `authorized` và `limited`. `authorized` là quyền truy cập full theo mô hình; `limited` chỉ các contacts đã được user cho phép. User có thể đổi tập được chia sẻ ở Settings hoặc thông qua UI được Apple hỗ trợ. <https://developer.apple.com/documentation/contacts/accessing-the-contact-store>

### 19.2. Permission matrix iOS

| `CNAuthorizationStatus` | App nên xử lý thế nào? | Không được làm |
|---|---|---|
| `notDetermined` | Giải thích và request khi có feature thật cần Contacts store; picker một lần không cần full request. | Xin toàn danh bạ khi app launch. |
| `limited` | Chỉ dùng contacts trong tập được phép, dùng `ContactAccessButton`/access picker để user chọn thêm khi cần. | Coi danh sách partial là “đã đọc toàn bộ”. |
| `authorized` | Vẫn dùng projection/fields tối thiểu theo purpose. | Tự upload cả address book vì OS đã cấp full. |
| `denied` | Nhập tay hoặc `CNContactPickerViewController` cho one-time selection theo contract. | Loop permission dialog liên tục. |
| `restricted` | Giải thích restriction, cho fallback. | Bỏ qua MDM/parental controls bằng API khác. |

Khi app hỗ trợ iOS cũ, API/enum mới cần availability guards phù hợp. Một authorization status khác sau khi user đổi Settings phải được đọc lại trước mỗi use case quan trọng.

### 19.3. Giới thiệu ContactAccessButton và contactAccessPicker

Trên iOS 18+ với SwiftUI, `ContactAccessButton` giúp user thêm người từ danh bạ vào **tập Contacts store mà app được phép xem** theo query. `contactAccessPicker(isPresented:completionHandler:)` là UI chọn thêm contacts và quản lý phạm vi limited. Đây là cơ chế **khác với `CNContactPickerViewController` chọn một lần**.

~~~swift
import ContactsUI
import SwiftUI

@available(iOS 18.0, *)
struct ContactAccessView: View {
    @State private var query = ""

    var body: some View {
        VStack {
            TextField("Tìm liên hệ được chia sẻ", text: $query)
            ContactAccessButton(queryString: query) {
                addedIdentifiers in
                // Chỉ sau callback và authorization mới
                // fetch allowed IDs bằng CNContactStore.
                // Không log identifiers hoặc contact fields.
                handleNewlyGrantedContactIds(addedIdentifiers)
            }
        }
    }

    private func handleNewlyGrantedContactIds(
        _ identifiers: [String]
    ) {
        // Demo: coordinator sẽ fetch những IDs còn được phép.
    }
}
~~~

Đây là **SwiftUI illustration** chưa có Contacts store query, permission UX hoặc actor concurrency; đồng thời API availability/hàm callback phải đối chiếu Xcode/deployment target thực. `ContactAccessButton`/access picker cho phép **mở rộng limited access do user chọn**, không phải cấp quyền full âm thầm. Nếu app chỉ cần một contact không cần đọc lại, `CNContactPickerViewController` vẫn thường đơn giản hơn.

### 19.4. Request và fetch chỉ các fields cần thiết

~~~swift
import Contacts
import Foundation

func displayNameForPermittedContact(
    identifier: String,
    store: CNContactStore
) throws -> String? {
    let predicate = CNContact.predicateForContacts(
        withIdentifiers: [identifier]
    )
    let contacts = try store.unifiedContacts(
        matching: predicate,
        keysToFetch: [
            CNContactGivenNameKey as CNKeyDescriptor,
            CNContactFamilyNameKey as CNKeyDescriptor
        ]
    )
    guard let contact = contacts.first else { return nil }
    return [contact.givenName, contact.familyName]
        .filter { !$0.isEmpty }
        .joined(separator: " ")
}
~~~

Code chỉ dùng một ID được user cho phép, không query toàn database. Có thể throw hoặc không trả contact nếu permission bị thu hồi/limited set thay đổi, contact bị xóa/merge, hoặc ID không còn valid. Đừng dùng `identifier` làm số định danh vĩnh viễn trên backend; khi cần liên kết người trong app, dùng internal ID với business consent và retention riêng.

### 19.5. Quyền limited phải được kiểm thử thật

Một lỗi phổ biến: app thấy `limited` rồi vẽ kết quả rỗng và khẳng định “Danh bạ không có ai”. Thực tế chỉ có **subset được phép**, còn user vẫn có contacts khác. UX nên nói “Chỉ hiển thị các liên hệ bạn đã chia sẻ” và có nút chọn thêm hoặc dùng one-time picker, không dụ bật full permission.

## 20. iOS: chia sẻ, email, SMS và cuộc gọi qua giao diện hệ thống

### 20.1. Share sheet thay vì tự xây danh sách ứng dụng

`UIActivityViewController` hoặc SwiftUI `ShareLink` giúp user quyết định app/đích nhận nội dung. Với `SHARE-301`, ứng dụng chỉ truyền **bản tóm tắt đã được phép xuất**, không truyền access token, full database hoặc file địa điểm thô. Không xin Contacts permission chỉ để hiển thị share sheet.

~~~swift
import UIKit

func presentSummaryShare(
    from controller: UIViewController,
    summary: String,
    sender: UIView?
) {
    let activity = UIActivityViewController(
        activityItems: [summary],
        applicationActivities: nil
    )

    // iPadOS: popover cần anchor hợp lệ.
    if let popover = activity.popoverPresentationController {
        if let sender = sender {
            popover.sourceView = sender
            popover.sourceRect = sender.bounds
        } else {
            popover.sourceView = controller.view
            popover.sourceRect = controller.view.bounds
        }
    }

    controller.present(activity, animated: true)
}
~~~

`summary` đã phải qua **privacy review** trước khi mở share sheet; nếu là tệp, quản lý temporary file URL, Data Protection, sandbox access và cleanup. Một completion callback của share sheet có thể báo user chọn activity/hoàn tất theo activity contract, nhưng **không mặc nhiên chứng minh người nhận đã đọc, server của app khác đã nhận hoặc nội dung có thể thu hồi**.

### 20.2. Soạn email và tin nhắn

Ứng dụng có thể dùng:

- `MFMailComposeViewController` từ MessageUI khi thiết bị có thể gửi mail theo điều kiện, user tự xem/chỉnh người nhận, tiêu đề, attachments và bấm Send.
- `MFMessageComposeViewController` cho SMS/MMS theo capability hỗ trợ; permission và UI behavior riêng, user quyết định gửi.
- `mailto:` và `sms:` URL nếu phù hợp theo platform và UX, có validation/encoding.

Không dùng một API “send email now” ngoài UI để tự gửi dữ liệu contact/report không có xác nhận. Compose result chỉ phản ánh action trong UI, **không phải xác nhận email/SMS đã tới người nhận**. Nếu tính năng yêu cầu delivery receipt, phải có quy trình riêng và ràng buộc nhà cung cấp.

### 20.3. Mở trình gọi điện

~~~swift
import UIKit

func openPhoneDialer(
    digits: String
) {
    let allowed = digits.filter {
        $0.isNumber || $0 == "+"
    }
    guard allowed.count >= 3,
          let url = URL(string: "tel:" + allowed),
          UIApplication.shared.canOpenURL(url)
    else { return }

    UIApplication.shared.open(url)
}
~~~

Đây là **mẫu basic**, không thay thư viện kiểm tra số quốc tế và không bảo đảm cuộc gọi đã được thực hiện. User interaction/platform handling của `tel:` thay đổi theo thiết bị/sim restrictions; không để payload lấy từ deep link ngoài ý muốn trực tiếp kích hoạt cuộc gọi. Không dùng `tel:` như một API đọc Call History hoặc bypass user consent.

### 20.4. Chia sẻ file với Apple Files/document picker

`UIDocumentPickerViewController` và related APIs giúp user chọn/nhập/xuất tài liệu theo cơ chế system-controlled. Với file security-scoped URL, cần gọi `startAccessingSecurityScopedResource()`/`stopAccessingSecurityScopedResource()` đúng vòng đời khi bắt buộc, đọc một lượng dữ liệu giới hạn và bảo vệ file bản sao. Không giả rằng một URL bookmark/security scope luôn dùng mãi; có thể stale hoặc permission bị user thu hồi.

### 20.5. Mở Maps/Calendar từ nội dung không tin cậy

Nếu app cho phép mở địa điểm trên Apple Maps/Maps app, **tọa độ/địa chỉ được user đồng ý chia sẻ** mới nên đi qua query/URL. Validate endpoint/URL scheme và giảm độ chính xác nếu đủ nhu cầu. Không truyền raw lịch trình, GPS histories hoặc app credentials qua `maps:`/`https` URLs chỉ vì app hệ thống có thể mở chúng.

## 21. iOS: Scene lifecycle, async permission và kết quả đến muộn

### 21.1. Permission prompt có thể làm thay đổi Scene state

Khi request Contacts/EventKit authorization, dialog hệ thống có thể làm scene trở thành `inactive`. User cũng có thể đổi Settings, app bị suspend hoặc màn hiện tại biến mất. Một callback permission `granted = true` **không** chứng minh operation ban đầu vẫn còn hợp lệ hay current account vẫn là A.

### 21.2. Một state machine ở domain

~~~mermaid
stateDiagram-v2
    [*] --> Prepared
    Prepared --> AwaitingSystemUI: Open picker/editor/permission
    AwaitingSystemUI --> UserCancelled: Dismiss
    AwaitingSystemUI --> Returned: Selected/completed
    Returned --> Validating: Check owner + session + scope
    Validating --> Accepted: Still permitted
    Validating --> Discarded: Account changed or revoked
    Accepted --> Persisted: Save minimized data
    AwaitingSystemUI --> Unavailable: Restriction or no service
~~~

Lưu `PendingSystemOperation(id, ownerAccountId, reportId, generation, kind)` ở coordinator/repository theo nhu cầu. Với `SwiftUI@State` đơn thuần, một Scene có thể bị recreate; để tránh lẫn, owner phải có vòng đời **rõ** và guard ngay trước commit vào app repository/backend.

### 21.3. Actor/cancellation không thay quyền

`Task.cancel()` trong Swift concurrency giúp ngừng công việc app có kiểm tra cancellation; nó **không bảo đảm OS permission prompt sẽ biến mất hoặc việc user đã lưu trong Calendar sẽ rollback**. Nếu callback đến sau cancel, invalidate operation/generation để không ghi contact/event vào report cũ. Nếu event đã lưu ngoài app, cần UX/cleanup được user cho phép thay vì tự sửa trái quyền.

### 21.4. iPad multiwindow

Hai scenes có thể cùng trình một picker khác nhau hoặc cùng tạo event từ `VISIT-101`. Không dùng một biến global `selectedContact` để ghi vào screen hiện tại. Mỗi operation có ID và owner; khi callback, ghép đúng scene/report. Nếu user bấm “Thêm lịch” hai lần, prevent duplicate launch và hiển thị trạng thái cho user; direct EventKit save cần xem race/idempotency riêng.

### 21.5. Permission prompt không phải business confirmation

User bấm “Cho phép toàn bộ danh bạ” không có nghĩa họ đã chọn người tham gia cuộc họp. User cho write-only Calendar không có nghĩa đã đồng ý gửi `VISIT-101` tới calendar công ty. Hai việc cần **thao tác và xác nhận riêng**, với UI thể hiện rõ dữ liệu sẽ đi đâu.

## 22. Kiến trúc chung: SystemIntegrationCoordinator là adapter, không là database

### 22.1. Chia các lớp

~~~mermaid
flowchart TD
    UX[UI: user taps feature] --> APP[Feature ViewModel / Coordinator]
    APP --> POLICY[Permission + purpose policy]
    APP --> OP[Persisted operation context]
    POLICY --> ADAPTER[Platform system adapter]
    ADAPTER --> AOS[Android Intents/Provider]
    ADAPTER --> IOS[iOS EventKit/ContactsUI/Compose]
    AOS --> RESULT[Selected/Cancelled/UnknownExternalSave]
    IOS --> RESULT
    RESULT --> VALID[Check immutable owner/generation]
    VALID --> MIN[Minimize fields + validation]
    MIN --> REPO[Account-scoped repository]
    REPO --> BACKEND[Authorized API if purpose explicitly needs sync]
~~~

**Adapter** không nên tự biết access token server hoặc upload cả contact. Nó xuất một domain result tối thiểu như `SelectedPhone(number)`, `EditorOpened`, `UserCancelled`, `PermissionDenied` hay `ExternalSaveUncertain`. **Repository** quyết định business state với account/report ownership; **backend** quyết định quyền chia sẻ dữ liệu trên server.

### 22.2. Domain result nên phản ánh sự thật

~~~kotlin
sealed interface SystemActionOutcome {
    data object UserCancelled : SystemActionOutcome
    data object NoHandler : SystemActionOutcome
    data object PermissionDenied : SystemActionOutcome
    data class PickedPhone(val number: String) : SystemActionOutcome
    data object CalendarEditorOpened : SystemActionOutcome
    data object ExternalSaveUncertain : SystemActionOutcome
    data class Failure(val code: String) : SystemActionOutcome
}
~~~

Đây là syntax Kotlin hiện đại, có thể cần phiên bản ngôn ngữ hỗ trợ `data object`. Không tạo `CalendarSaved` khi Android intent chỉ trả `startActivity` thành công. iOS EventKitUI `.saved` có thể tạo kết quả `UserSavedInEditor`, nhưng **không** là bằng chứng đã sync ra cloud.

### 22.3. Adapter contract gợi ý

| Chức năng | Input tối thiểu | Output | Đường fallback |
|---|---|---|---|
| `openCalendarEditor` | Title, start/end UTC, zone, operation ID. | EditorOpened / NoHandler / Cancelled / Unknown. | In-app reminder, copy details. |
| `writeCalendarDirect` | Chỉ event đã user đồng ý, quyền write, calendar choice. | Local provider saved ID / error. | System editor, manual entry. |
| `pickPhone` | Feature context + owner. | Một số hoặc Cancelled. | Manual phone input. |
| `searchContactsLimited` | Query và authorization scope. | Một tập fields tối thiểu. | Chọn thêm qua Contacts UI. |
| `shareSummary` | Redacted summary/file URI. | Cho phép mở share sheet, possible UI outcome. | Copy non-sensitive text. |

Không nhúng provider-specific IDs trong domain models dùng chung mà thiếu scope/version; sau sync hoặc reinstall, IDs có thể invalid.

### 22.4. Shared Kotlin/Swift logic có giới hạn

Một app dùng Flutter/React Native/Kotlin Multiplatform vẫn có thể dùng shared domain policy, test fixtures, owner generation và payload minimization. Nhưng **Calendar Provider, EventKit access levels, ContactsUI limited flows, popover iPad và URI grants** là native platform contracts; plugin đa nền tảng có thể chưa expose mức quyền mới hoặc trả result quá chung. Khi đánh giá chọn cross-platform, kiểm tra:

- Plugin có system UI without full permission không?
- Hỗ trợ iOS 17 Calendar write-only và iOS 18 limited Contacts không?
- Tách picked item khỏi entire address book không?
- Đảm bảo Activity/scene lifecycle, iPad popover, intent no-handler và error mapping thế nào?
- Có thể viết adapter native và test trên đúng OS target không?

**Không chọn plugin chỉ vì một API `getContacts()` dễ gọi** nếu nó buộc xin quyền rộng hơn nhu cầu.

## 23. Privacy sau khi picker đóng: chỉ giữ dữ liệu thật sự cần

### 23.1. Chọn một contact không có nghĩa copy toàn bộ contact

Giả sử user chọn **một số điện thoại** từ ContactsUI/Android picker. App có thể chỉ cần giữ số đó cùng alias đã được user xác nhận trong `REPORT-101`. Không tự lưu:

- Mọi số/email khác của cùng người.
- Địa chỉ nhà, ngày sinh, ảnh đại diện, ghi chú riêng, tổ chức.
- Toàn bộ danh bạ để phục vụ “autofill về sau”.
- Contacts provider ID/URI làm khóa danh tính trên backend.
- Lịch sử tất cả người từng được chọn mà không có mục đích/TTL.

Kể cả một số điện thoại đơn lẻ là **thông tin cá nhân**; quyền chia sẻ theo business account/report và chính sách lưu trữ vẫn áp dụng.

### 23.2. Calendar invite cũng có thể tiết lộ dữ liệu

Tên sự kiện như “Khảo sát nhà ông X – vấn đề sức khỏe” có thể xuất hiện trong calendar cá nhân, trên lockscreen, notification, tài khoản đồng bộ với gia đình/cơ quan. Thay bằng “Khảo sát hiện trường” nếu đủ; user có thể tự sửa chi tiết trong editor. Nếu thêm attendees vào Calendar, lịch có thể **gửi thư mời** theo provider/setting, nghĩa là dữ liệu có thể tới người khác. Không tự thêm email từ report trước khi user đồng ý.

### 23.3. Tách bản ghi nghiệp vụ và external references

~~~text
Internal VISIT-101:
  ownerAccountId = A
  reportId = REPORT-101
  startAtUTC, endAtUTC, timezone
  business status and permissions

ExternalCalendarReference (optional):
  source = ANDROID_CALENDAR | IOS_EVENTKIT
  providerCalendarId / eventId (if reliably available)
  associatedAt, lastVerifiedAt
  userConsentScope and policyVersion

PickedContactInfo (optional):
  ownerAccountId = A
  selectedPhoneOrEmail only
  purpose = report_contact
  createdAt, expiresAt
~~~

External reference **không phải chứng nhận user đã lưu/sync**. Đặc biệt khi dùng Calendar Intent mà không có reliable event ID, **không tự tạo ID giả** hoặc nói “liên kết đã tồn tại trên Google Calendar”. Nếu chỉ cần user được hướng dẫn thêm vào lịch, có thể không cần ExternalCalendarReference.

### 23.4. Retention theo mục đích

Một ví dụ policy đào tạo (không phải thời hạn luật):

| Data class | Thời hạn minh họa | Lý do |
|---|---|---|
| Picker URI tạm | Chỉ trong thao tác hiện tại; không cố persist. | Không cần đọc lại ngoài user selection. |
| Contact search query | Trong RAM của màn đang dùng. | Chỉ tìm người để chọn. |
| Selected phone trong report | Theo vòng đời hồ sơ/báo cáo và quyền xóa tương ứng. | Có mục đích nghiệp vụ đã xác nhận. |
| Calendar availability intervals | Không lưu bền; discard sau khi tính xung đột. | Chỉ cần biết slot có trùng hay không. |
| External calendar event reference | Chỉ khi app có workflow cập nhật/xóa sau này. | Không tạo bản ghi vô hạn không thể verify. |
| Diagnostic event | Ví dụ 7 ngày, **không chứa tên/số/giờ riêng tư**. | Phân tích lỗi tích hợp. |

Các con số là **giả định đào tạo**; app thật cần privacy/legal/security review theo jurisdiction và nghĩa vụ hợp đồng.

### 23.5. Logs, analytics, crash reports

Không log `CNContact`, phone/email, calendar title/description, attendee, EventKit IDs, `content://` URI đầy đủ hoặc exported file path. Thay bằng:

~~~text
case,platform,action,outcome,elapsed_ms
P01,android,calendar_insert_intent,opened,22
P02,ios,contact_picker,user_cancelled,1850
P03,ios,calendar_permission,write_only_granted,404
P04,android,contact_pick,uri_unavailable,67
~~~

Những dòng này là **kết quả giả định**, không phải phép đo. Even diagnostic logs có data class, TTL và access control. Khi cần correlation, dùng opaque operation ID có scope, không dùng email/số liên hệ làm tag.

## 24. Tài khoản, ngoại tuyến, backups và thu hồi quyền

### 24.1. Hệ điều hành không biết toàn bộ business ownership

Android Calendar permission hay iOS `CNAuthorizationStatus.authorized` cấp cho **ứng dụng**, không phân theo account A/B đang login trong Sổ tay hiện trường. Nếu A bắt đầu chọn contact rồi B login, OS có thể vẫn trả thông tin; app phải **tự từ chối gán vào B**.

### 24.2. Logout/đổi người dùng

1. Hủy/invalidating pending operations thuộc account cũ, hoặc giữ trạng thái an toàn theo policy.
2. Dọn account-bound caches, contact aliases, report previews và nhắc UI tương ứng.
3. Không tự xóa event trong calendar user vừa tạo nếu không có quyền và user intent rõ; user sở hữu dữ liệu ở external app.
4. Không dùng quyền Calendar/Contacts OS còn được cấp để B đọc dữ liệu A.
5. Với offline outbox còn pending upload selected contact, không để A data được gửi bằng token B; khi reconnect phải revalidate owner, consent và report permission.

### 24.3. Khi user thu hồi permission sau khi đã chọn

Thu hồi `READ_CONTACTS`/Calendar access có thể chặn **thu thập/thao tác mới**, nhưng dữ liệu selected contact đã lưu theo business purpose có thể tồn tại trong app/backend. Không tự suy “permission revoked = phải xóa mọi số đã đính vào hợp đồng”, cũng không dùng dữ liệu cache để tiếp tục quét contact. Hãy tách **quyền OS** và **yêu cầu xóa dữ liệu**; cung cấp UX xóa/đổi liên hệ nếu cần.

### 24.4. Offline intent cho tác vụ bên ngoài

Calendar editor có thể hoạt động offline tùy app/calendar. Việc người dùng lưu event local **không đảm bảo** đã đồng bộ lên tài khoản lịch cloud. Chia sẻ email/SMS qua composer khi không có mạng cũng không bảo đảm delivery. Nếu cần bảo toàn business action (ví dụ đặt lịch khảo sát trên backend), **lưu backend appointment độc lập** rồi xem external event là tiện ích user-controlled, không là nguồn sự thật về lịch hẹn đã xác nhận.

### 24.5. Backup và restore

Một local DB backup có thể giữ selected phone, provider IDs hoặc pending action generation đã cũ. Sau restore:

- Kiểm tra account hiện tại và report permission trước khi hiện/contact/use data.
- Đừng tự tin external calendar event ID còn hợp lệ trên thiết bị mới.
- Tránh retry trực tiếp tạo event mới nếu trước backup app đã mở calendar editor nhưng user có thể đã lưu ở cloud.
- Đừng cố persist item-scoped URI grants qua restore khi OS không bảo đảm.
- Áp retention, encryption/file protection và deletion state theo policy.

### 24.6. Không dùng import/export để vòng qua quyền

Nếu user đã chọn limited contacts trên iOS 18, app không nên đề xuất “nhập vCard của toàn bộ danh bạ” nhằm lách giới hạn nếu workflow chỉ cần một số. Nếu user tự export vCard và import, file vẫn chứa dữ liệu cá nhân; cần giải thích scope, không tự upload toàn bộ, có quyền xóa.

## 25. Đồng bộ hai chiều, idempotency và thay đổi từ phía hệ thống

### 25.1. Giao diện bên ngoài không phải transaction của backend

Ví dụ user nhấn “Thêm lịch” khi `VISIT-101` đã tồn tại trên server. App mở Calendar editor nhưng user **có thể Save, Cancel, đổi thời gian hoặc chọn tài khoản khác**. Không có distributed transaction ACID giữa server của app và Calendar app. Do vậy:

- Server `VISIT-101` là nguồn thật cho nghiệp vụ lịch khảo sát.
- Calendar entry chỉ là **bản sao tiện ích user-controlled**.
- Nếu có two-way sync, cần mô hình cụ thể và quyền đọc/ghi phù hợp thay vì gắn thẳng IDs vào business table.

### 25.2. Các race dễ xảy ra

| Race | Lỗi nếu thiếu thiết kế | Cơ chế |
|---|---|---|
| User double tap “Thêm lịch”. | Hai event giống nhau trong calendar. | UI single-flight; nếu direct write, operation ID/chống lặp có giới hạn. |
| User Save, app crash trước lưu external ID. | Retry có thể tạo trùng. | UX đối chiếu/hỏi user; không hứa exactly-once từ editor. |
| iOS write-only save thành công nhưng không thể query. | Không biết event đã tồn tại khi retry. | Prompt/confirmed UX, hoặc review full access nếu sync hai chiều cần. |
| Calendar event bị user sửa ngoài app. | Internal visit không còn khớp. | Rõ ownership/source-of-truth; optional full-access reconciliation. |
| Contact merge/split/provider reassign ID. | Reference stale/đính nhầm contact. | Dùng lựa chọn user xác nhận, re-resolve hạn chế, không coi ID bất biến. |
| Permission bị thu hồi trong query. | Crash/security exception. | Recheck authorization, catch errors, fallback. |
| Account A logout trước callback. | Data A được gắn vào B. | Immutable owner + generation guard. |
| Two scenes cùng nhận callback. | Duplicate save/upload. | Operation ID/transaction/serialization. |

### 25.3. Xác định mức xác nhận

| Mức | Có thể nói gì? | Không nên nói |
|---|---|---|
| **Intent launched** | “Đã mở ứng dụng Lịch.” | “Đã lưu lịch hẹn.” |
| **Editor saved callback** | “Bạn đã chọn lưu sự kiện trong ứng dụng Lịch” theo callback đáng tin. | “Đã đồng bộ tới mọi thiết bị.” |
| **Provider insert returned URI** | “Provider đã nhận tạo bản ghi trên thiết bị” theo contract. | “Sự kiện đã đến tài khoản cloud.” |
| **Cloud sync observed** | “Đã xác minh theo sync contract cụ thể”. | “Chắc chắn không bao giờ bị user sửa/xóa.” |
| **Contact selected** | “Đã nhận thông tin mục được chọn.” | “Đã được truy cập toàn bộ danh bạ.” |
| **Share composer opened** | “Đã mở màn chia sẻ/soạn gửi.” | “Người nhận đã đọc.” |

### 25.4. Chống duplicate ở backend không tự chống duplicate Calendar

Idempotency key của API backend `POST /visits` có thể bảo đảm không tạo hai `VISIT-101`. Nhưng nếu app mở hai Calendar editors, người dùng vẫn có thể lưu hai sự kiện trên hai calendars. Đây là **hai hệ thống khác nhau**. Đừng dùng “backend request đã idempotent” để kết luận Calendar integration exactly once.

### 25.5. Đồng bộ full-calendar là một sản phẩm khác

Nếu mục tiêu chuyển từ “thêm một hẹn” thành “quản lý mọi lịch cá nhân và đồng bộ hai chiều”, độ phức tạp tăng mạnh: multiple calendar accounts, recurring events, timezones, conflict resolution, sync cursors/provider IDs, delete vs tombstone, partial failures, permission scope, privacy, import/export và support. Nên làm **architecture/security review riêng**, không mở quyền full âm thầm trong một tính năng thêm hẹn đơn giản.

## 26. Ma trận kiểm thử 48 ca: quyền ít nhất và kết quả thực tế

Ma trận bên dưới là **kế hoạch kiểm thử** với expected outcomes; không phải kết quả đã chạy. Mỗi test phải ghi OS/version, target SDK/deployment target, thiết bị thật/emulator, user settings, account, loại tích hợp và dữ liệu đầu ra. Dùng contacts/events **giả** trong tài khoản thử, không thu thập danh bạ cá nhân thật.

### 26.1. T01–T10: Android Calendar

| Mã | Đầu vào/trạng thái | Kết quả mong đợi |
|---|---|---|
| **T01** | User bấm thêm `VISIT-101`, Android app không khai báo Calendar permissions. | Calendar `ACTION_INSERT` editor mở khi có handler; app không đọc lịch. |
| **T02** | User hủy Calendar editor. | Không tự báo “đã thêm sự kiện”; `VISIT-101` nội bộ không bị xóa. |
| **T03** | Không có Calendar app xử lý intent / app bị enterprise policy chặn. | Catch lỗi, hiển thị fallback, không crash/loop. |
| **T04** | User sửa start/end/title trong editor trước Save. | App không tự tin event giống draft, không overwrite internal visit tự động. |
| **T05** | Android đọc `Instances` nhưng không có `READ_CALENDAR`. | Không tự truy vấn và không crash; giải thích quyền/fallback chọn giờ tay. |
| **T06** | User cấp `READ_CALENDAR` để check lịch trống 7 ngày. | Chỉ query time range/fields cần, không upload raw events. |
| **T07** | User thu hồi `READ_CALENDAR` trong Settings khi app background. | Recheck permission, handle `SecurityException`, không dùng cached calendar data vượt scope. |
| **T08** | App direct insert với `WRITE_CALENDAR` nhưng calendar read-only. | Từ chối/chọn calendar writable khác; không báo Save thành công giả. |
| **T09** | Sự kiện định kỳ có nhiều instances và giờ DST. | Query đúng khung thời gian, không coi local date là epoch instant hay xóa cả series khi sửa một lần. |
| **T10** | Hai lần nhấn Add hoặc process kill sau editor Save. | Không mở duplicate editors không kiểm soát; khi trạng thái uncertain thì yêu cầu user đối chiếu trước retry. |

### 26.2. T11–T20: Android Contacts/system services

| Mã | Đầu vào/trạng thái | Kết quả |
|---|---|---|
| **T11** | Chọn một Phone từ Contacts picker, app không có `READ_CONTACTS`. | Nhận đúng URI/item được user chọn theo grant, không quét address book. |
| **T12** | User cancel picker. | Không lưu contact rỗng, form tiếp tục và cho nhập tay. |
| **T13** | Contact đã chọn không có số điện thoại hoặc URI không truy cập được. | Thông báo rõ/fallback, không crash hoặc tự xin full permission. |
| **T14** | Picker trả URI, nhưng permission/grant bị thu hồi trước query. | Catch `SecurityException`, yêu cầu chọn lại, không dùng stale cache. |
| **T15** | Chỉ được xem một contact, app thử query `ContactsContract.Contacts` toàn bộ. | Security/privacy test phát hiện sai scope; không triển khai quét danh bạ. |
| **T16** | App có `READ_CONTACTS`, user search theo tên. | Projection/fetch được giới hạn, không log search text/contacts; denied fallback. |
| **T17** | User bấm `ACTION_DIAL` trên số test. | Dialer mở, không cần `CALL_PHONE` chỉ để quay số; không tự báo đã gọi xong. |
| **T18** | `ACTION_SENDTO` mở SMS/email composer, user bấm Cancel. | Không đánh dấu đã gửi tin nhắn/email. |
| **T19** | `ACTION_SEND` chia sẻ file qua `FileProvider`. | Chỉ file user chọn, content URI + read grant, không lộ app-private path/token. |
| **T20** | Không có app nhận ACTION_SEND/DIAL/INSERT hoặc URI không hợp lệ. | Catch/fallback, không crash, không mở URL/file bất kỳ. |

### 26.3. T21–T30: iOS Calendar/EventKit

| Mã | Đầu vào/trạng thái | Kết quả |
|---|---|---|
| **T21** | iOS 17+ user mở `EKEventEditViewController` để tự tạo hẹn. | Không cần app xin full Calendar permission; editor hiện đúng scene. |
| **T22** | Editor user cancel. | Delegate không báo saved; internal visit giữ trạng thái thật. |
| **T23** | Editor báo saved sau khi user chỉnh giờ/đổi calendar. | Chỉ báo kết quả editor, không suy cloud sync hay internal visit đã bị đổi. |
| **T24** | App xin `requestWriteOnlyAccessToEvents`. | Dùng `NSCalendarsWriteOnlyAccessUsageDescription` phù hợp; user có thể deny. |
| **T25** | iOS write-only, app cố fetch full events. | Không dùng làm read permission; UI fallback, không nâng quyền âm thầm. |
| **T26** | App cần check free/busy và user cấp full access. | Dùng `requestFullAccessToEvents` và purpose string, query bounded range/calendars. |
| **T27** | User thu hồi full Calendar sau khi app đang background. | Recheck status/handle errors khi resume, không render stale private events. |
| **T28** | iOS cũ với deployment target hỗ trợ và app chỉ khai key iOS 17 mới. | Kiểm tra compatibility/Info.plist keys/API availability; không crash. |
| **T29** | EventKit write-only lưu event xong app bị kill trước save external ID. | Không retry mù tạo bản trùng; UX nêu trạng thái uncertain. |
| **T30** | Calendar store thay đổi do user sửa/xóa từ Calendar app. | `EKEventStoreChanged` trigger re-evaluation nếu app có quyền, không coi event ID bất biến. |

### 26.4. T31–T40: iOS Contacts và system services

| Mã | Đầu vào/trạng thái | Kết quả |
|---|---|---|
| **T31** | `CNContactPickerViewController` chọn một contact. | App chỉ nhận item user chọn mà không cần full Contacts authorization. |
| **T32** | User cancel picker hoặc chọn contact thiếu email. | Không tự lấy email khác/đòi full; cho nhập tay/chọn lại. |
| **T33** | iOS 18+ `CNAuthorizationStatus.limited` cho 2 contacts, máy có 50 contacts. | Chỉ query permitted subset; UI không nói “danh bạ chỉ có 2 người”. |
| **T34** | User dùng `ContactAccessButton` để cấp thêm một contact. | Fetch chỉ allowed identifier sau callback; không tự mở rộng full scope. |
| **T35** | User đổi limited set trong Settings, contact cũ không còn cho phép. | Không dùng stale CNContact data; xử lý fetch denied/unavailable. |
| **T36** | `CNContactStore` request khi thiếu `NSContactsUsageDescription`. | Kiểm thử cấu hình bắt buộc trước phát hành, không để app crash. |
| **T37** | iPad nhiều scenes, picker từ Scene A nhưng user đổi account ở B. | Owner/generation guard, không gắn A contact vào B. |
| **T38** | `UIActivityViewController` chia sẻ bản tóm tắt. | UI user chọn đích, file/text đã redacted, iPad popover anchor hợp lệ. |
| **T39** | `MFMailComposeViewController` mở nhưng user Cancel/thiết bị không cấu hình mail. | Fallback và outcome đúng; không báo người nhận đã nhận. |
| **T40** | File security-scoped URL revoked/không còn truy cập được. | Xử lý error/stop security-scoped access, không leak trong log. |

### 26.5. T41–T48: Cross-platform, privacy, owner và offline

| Mã | Đầu vào/trạng thái | Kết quả |
|---|---|---|
| **T41** | A bắt đầu picker, logout, B login trước callback. | Kết quả A bị invalid, không ghi vào B. |
| **T42** | User từ chối cả Calendar full lẫn Contacts full. | Vẫn thêm event qua system UI/nhập liên hệ tay khi platform hỗ trợ. |
| **T43** | Android share file có EXIF GPS/notes ngoài scope. | Privacy filter loại sensitive metadata hoặc xin confirmation; không tự share raw file. |
| **T44** | VISIT-101 14:00–15:00 ngày 20/04/2026 tại `Asia/Ho_Chi_Minh`. | Chuyển UTC đúng 07:00–08:00Z, không cộng trừ múi giờ hai lần. |
| **T45** | Backend tạo VISIT-101 idempotently, nhưng user mở Calendar editor hai lần. | Không suy backend dedupe bảo đảm calendar chỉ có một event. |
| **T46** | App offline mở composer/Calendar editor và user Save. | Không nói cloud calendar/email đã đồng bộ/giao thành công khi chưa có xác nhận. |
| **T47** | Restore backup trên thiết bị mới, contact/calendar provider IDs cũ. | Revalidate ownership/authorization/external references, không tự truy vấn và upload stale IDs. |
| **T48** | Production diagnostics vô tình log contact names, `content://` URI, event notes. | Tests/observability review phát hiện và redact; chỉ log code/outcome/timing. |

### 26.6. Tầng kiểm thử phù hợp

| Tầng | Kiểm tra tốt | Không tự chứng minh |
|---|---|---|
| **Unit/domain** | Permission decision table, owner generation guard, timezone conversion, parser/field minimization. | System picker có mở trên mọi máy. |
| **Android instrumented** | Activity Result, intents/URI grants, Calendar/Contacts Provider, permission denied. | Calendar cloud đã đồng bộ. |
| **iOS device** | EventKitUI, write-only/full access, Contacts limited, iPad scene, security-scoped files. | App khác nhận file/email đã gửi tới người cuối. |
| **Backend integration** | Report owner auth, dedupe visit, retention, account switch. | User thực sự đã bấm Save trong Calendar editor. |
| **Multi-device/restore** | Stale references, recovery, permission changes, contact merge, synced events. | Mọi account/provider/OEM có behavior giống nhau. |
| **Privacy/security review** | Không bulk read/PII leak, share payload, logs, provider surfaces. | Thay thế hoàn toàn legal review theo quốc gia. |

### 26.7. Test fixtures không được dùng dữ liệu cá nhân thật

Tạo contacts test `“Người thử 01”`, số không gọi thật, email `test.invalid`, calendars riêng trong tài khoản sandbox và event `VISIT-101`. Khi test `ACTION_DIAL`/SMS, **không bấm Gọi/Gửi tới số thật**; khi cần E2E có xác nhận gửi, dùng môi trường sandbox/thiết bị và người nhận test được phép. Cẩn thận calendar sync giữa thiết bị: event test có thể hiện trên tài khoản thật nếu đăng nhập nhầm.

## 27. Bài thực hành: một lịch hẹn, một đầu mối và một bản tóm tắt

### 27.1. Dữ kiện chung

Ứng dụng thử có:

- `Account A` sở hữu `VISIT-101` và `REPORT-101`; `Account B` **không** có quyền với hai bản ghi.
- `VISIT-101` diễn ra **ngày 20/04/2026, 14:00–15:00** theo timezone **`Asia/Ho_Chi_Minh`** (trong ví dụ UTC+07).
- `CNT-201`: user chọn **một số điện thoại hoặc email** từ danh bạ, không cần đọc tất cả contacts.
- `SHARE-301`: user muốn chia sẻ **một bản tóm tắt không nhạy cảm** của `REPORT-101`.
- Android có `CalendarContract`/`ContactsContract`, iOS/iPadOS có `EventKit`/`ContactsUI`. Với iOS, giả định thiết bị **iOS 18+** khi thử Contacts limited và **iOS 17+** khi thử EventKit write-only.
- Backend report permission bắt buộc **tại thời điểm ghi vào report**. System UI có thể trả cancel hoặc result trễ.
- Không có yêu cầu đồng bộ full calendar/contacts; không giả app được full permission trước.

**Mỗi ca C1–C18 độc lập**, reset quyền, account session, test records và calendar/contact fixtures trước từng ca. Không tự lấy Save/permission/ID của ca trước làm kết quả của ca sau.

### 27.2. Các tình huống

| Ca | Bối cảnh riêng | Câu hỏi/nhiệm vụ |
|---|---|---|
| **C1** | Android user bấm “Thêm VISIT-101 vào lịch”. App chưa có Calendar permission. | Chọn API và quyền cần/không cần. |
| **C2** | User mở Calendar editor, sửa giờ rồi hủy. | App có được nói “đã lưu lịch” không? |
| **C3** | Android không có Calendar app xử lý intent. | Thiết kế fallback và error handling. |
| **C4** | Android muốn đọc các events trong 7 ngày để tìm khoảng trống. | Xin quyền gì? Projection và privacy scope? |
| **C5** | Android Contact Picker trả một `content://` URI. | Quyền có bao rộng? Lấy field nào? Có lưu URI mãi không? |
| **C6** | Android user chỉ muốn quay số từ CNT-201. | Dùng `ACTION_DIAL` hay `ACTION_CALL`? |
| **C7** | Android user muốn tạo contact mới qua system UI. | Có cần `WRITE_CONTACTS` trực tiếp không? |
| **C8** | iOS 17+ user chỉ muốn tự thêm một event. | Chọn EventKitUI, write-only hay full? |
| **C9** | iOS app muốn tự lưu event không mở editor, **không cần đọc** lịch. | Xin access level và Info.plist key gì? |
| **C10** | iOS app muốn đọc toàn bộ events trong khoảng được user chọn để tính busy slots. | Có thể dùng write-only không? |
| **C11** | iOS 18+ user chỉ cho `CNAuthorizationStatus.limited` với hai contacts. | App có được tìm 50 contacts không? Cách cho chọn thêm? |
| **C12** | iOS user từ chối full Contacts access nhưng chỉ muốn chọn một liên hệ một lần. | API phù hợp và fallback? |
| **C13** | A mở picker rồi logout, B login trước callback. | Gắn contact vào báo cáo nào? |
| **C14** | User bấm share report ra email; bản gốc có GPS EXIF và token trong attachment. | Cần làm gì trước share? |
| **C15** | Calendar write-only save thành công rồi app crash trước khi lưu external ID. | Có thể retry tạo event tự động ngay không? |
| **C16** | User chọn giờ **14:00–15:00 Asia/Ho_Chi_Minh** ngày 20/04/2026. | Tính UTC start/end. |
| **C17** | User từ chối Calendar read và Contacts read trên cả hai nền tảng. | Những tính năng nào vẫn nên hoạt động? |
| **C18** | Restore backup trên máy khác, external calendar/contact IDs cũ; một permission đã bị thu hồi. | Kiểm tra gì trước khi dùng reference? |

### 27.3. Yêu cầu sản phẩm đầu ra

1. Vẽ luồng **UI → permission decision → system editor/picker → result → owner guard → app repository** cho Android/iOS.
2. Lập decision table **C1–C18**: API, mức quyền, trạng thái kết quả, fallback và rủi ro privacy.
3. Viết một ví dụ Android `ACTION_INSERT` và `ACTION_PICK`, một ví dụ iOS EventKitUI và ContactsUI. Ghi rõ chỗ **không biết Save đã xảy ra**.
4. Với C16, tính UTC start/end và kiểm tra local wall-clock không đổi ý nghĩa nếu thiết bị có timezone khác.
5. Với C13, vẽ timeline A logout/B login trước picker callback; dùng immutable operation owner và generation.
6. Với C14, lập checklist **trường dữ liệu xuất ra**, EXIF, URI grant, file TTL và chọn app nhận.
7. Lập ít nhất 8 tests gồm permission denied/limited, no handler, user cancel, account switch, DST/timezone, URI revoked và backup restore.
8. Đề xuất log schema chỉ có **mã ca, loại action, outcome, thời gian**, không chứa số điện thoại, tên contact hoặc calendar title.

### 27.4. Giới hạn dữ kiện

Bài **không** cho phép suy rằng user đã lưu event chỉ vì Intent mở; **không** cho quyền full calendar/contacts mặc định; **không** cung cấp email/phone thực; **không** yêu cầu bấm Gọi/Gửi tới người thật. `C15` là trường hợp trạng thái **uncertain**, không có bằng chứng an toàn để kết luận “chưa có event”. Thời gian ở `C16` có timezone tường minh, không cộng timezone của thiết bị hai lần.

## 28. Đáp án và hướng giải C1–C18

### 28.1. Bảng đối chiếu

| Ca | Quyết định đúng | Quyền và hệ quả |
|---|---|---|
| **C1** | Android `ACTION_INSERT` + `CalendarContract.Events.CONTENT_URI`, user xem/sửa/lưu. | **Không** cần `READ_CALENDAR`/`WRITE_CALENDAR` để mở editor. |
| **C2** | User hủy, giữ `VISIT-101` trong app và báo “Đã hủy thêm vào lịch”. | Mở editor không có nghĩa event đã lưu. |
| **C3** | Catch `ActivityNotFoundException`/security restrictions, fallback in-app reminder hoặc copy giờ. | Không xin quyền rộng để “sửa” tình huống thiếu Calendar handler. |
| **C4** | Xin `READ_CALENDAR` khi user bật check availability; query `Instances` trong 7 ngày, lấy start/end tối thiểu. | Không tự upload titles/locations/attendees; handle denied/expired permissions. |
| **C5** | Chỉ dùng URI item được user chọn, đọc field cần (phone/email). | Picker grant **không phải full READ_CONTACTS**, không persist URI tùy tiện. |
| **C6** | `ACTION_DIAL` với `tel:` URI và validation số. | Không xin `CALL_PHONE` chỉ để mở dialer; không xác nhận cuộc gọi đã xảy ra. |
| **C7** | `ACTION_INSERT` Contacts UI để user tự kiểm tra và lưu. | Không cần direct `WRITE_CONTACTS` cho một form tạo contact. |
| **C8** | `EKEventEditViewController` iOS 17+ cho user thêm event. | **Không xin full Calendar**; không cần permission EventKit trực tiếp cho system editor này. |
| **C9** | `requestWriteOnlyAccessToEvents` và `NSCalendarsWriteOnlyAccessUsageDescription`. | Cho tạo/lưu, không đọc/tra lại events, kể cả event app đã tạo. |
| **C10** | `requestFullAccessToEvents` và `NSCalendarsFullAccessUsageDescription`. | Không có read-only events access level trong mô hình này; scope query/calendar hạn chế. |
| **C11** | `limited` chỉ hai contacts được user chia sẻ; cho chọn thêm bằng `ContactAccessButton`/`contactAccessPicker`. | Không quét cả 50; không nói danh bạ thật chỉ có 2 người. |
| **C12** | `CNContactPickerViewController` cho one-time selection, hoặc nhập tay. | Không cần app-wide full Contacts permission chỉ để chọn một contact. |
| **C13** | Discard callback/giữ theo owner A được bảo vệ nếu business cần, **không gắn vào B**. | Owner/generation guard trước commit, kể cả OS permission vẫn cấp. |
| **C14** | Redact/export đúng tệp, bỏ token, xử lý EXIF GPS theo policy, user xem trước, URI tạm grant và TTL. | Không gửi cả raw file/tokens qua share sheet rồi hy vọng app nhận bảo mật. |
| **C15** | **Uncertain**: đã save ở EventKit nhưng app chưa ghi ID; không retry tự động mù. | Có thể tạo duplicate; yêu cầu user đối chiếu hoặc thiết kế sync access phù hợp. |
| **C16** | **07:00–08:00 UTC, ngày 20/04/2026**. | Vì Asia/Ho_Chi_Minh trong ví dụ UTC+07. |
| **C17** | Tạo hẹn bằng Calendar editor, chọn contact qua picker, nhập tay, mở dialer/composer/share sheet vẫn khả thi theo OS. | Denied full access không đồng nghĩa app vô dụng. |
| **C18** | Revalidate account, permission, provider URI/event ID, source calendar/contact, TTL và operation state. | Không tự upload/dereference stale IDs hoặc tạo duplicate event. |

### 28.2. C16: tính UTC có kiểm tra

Giả định `Asia/Ho_Chi_Minh` tại **20/04/2026** có offset **+07:00**:

\[
\begin{aligned}
\text{Start local} &= 2026\text{-}04\text{-}20\ 14{:}00\ (+07{:}00),\\
\text{Start UTC} &= 2026\text{-}04\text{-}20\ \boxed{07{:}00Z},\\
\text{End local} &= 2026\text{-}04\text{-}20\ 15{:}00\ (+07{:}00),\\
\text{End UTC} &= 2026\text{-}04\text{-}20\ \boxed{08{:}00Z}.
\end{aligned}
\]

Khoảng thời gian là **60 phút**. Nếu người dùng đổi timezone hiển thị của điện thoại, backend instant **không đổi**; Calendar có thể hiển thị các giờ local khác theo timezone mới. Không lấy `Instant.now()` cộng bảy giờ hoặc lưu local string thiếu zone rồi cộng tiếp lần nữa.

### 28.3. C13: guard account switching

~~~mermaid
sequenceDiagram
    participant A as Account A UI
    participant UI as System picker
    participant CO as IntegrationCoordinator
    participant B as Account B UI
    participant DB as App repository
    A->>CO: Start PICK_PHONE owner=A gen=17
    CO->>UI: Launch picker
    A->>CO: Logout A, invalidate gen=17
    B->>CO: Login B, gen=18
    UI-->>CO: Selected phone from A action
    CO->>CO: Check owner A != B / generation 17 != 18
    CO-->>DB: Do NOT insert into B report
    CO-->>B: No private A value displayed
~~~

Không được cho một URI/contact object được chọn từ A đi qua `currentAccountId` hiện tại ở thời điểm callback rồi gắn vào B; phải giữ **owner bất biến** từ lúc user bắt đầu.

### 28.4. C14: checklist share một báo cáo an toàn

~~~text
Before opening share sheet:
  □ User has permission to export REPORT-101.
  □ Only selected summary/attachments are included.
  □ Token/cookies/private DB state removed.
  □ Image EXIF GPS and hidden metadata reviewed.
  □ User sees recipients/destination choice.
  □ File gets MIME type and app-private temp URI.
  □ Grant read is temporary and scoped to this item.
  □ Temp file has cleanup/retention policy.
  □ UI never claims receiver read the file.
~~~

Nếu người dùng chủ động gửi một báo cáo đầy đủ theo workflow được phép, cần mô tả rõ rủi ro và quyền truy cập, không bắt buộc mọi báo cáo luôn được rút gọn giống nhau. Mục tiêu ở đây là **user-controlled and scoped export**.

### 28.5. C8–C10: khác biệt iOS EventKitUI và EventKit

| Mục tiêu | API | Read access? |
|---|---|---|
| Người dùng tự thêm, sửa, lưu qua editor. | `EKEventEditViewController`, iOS 17+. | Không cần app xin Calendar data permission. |
| App save event bằng code, không đọc. | `requestWriteOnlyAccessToEvents`. | Không. |
| App tìm xung đột từ lịch user. | `requestFullAccessToEvents`. | Có, theo scope full. |

Không thể dùng write-only để tìm tất cả events “do app từng tạo”. Với business yêu cầu full-calendar bidirectional sync, cần privacy review riêng.

### 28.6. C11/C12: hai Contacts UIs khác nhau

`CNContactPickerViewController` dùng cho lựa chọn **một lần** ngay cả khi app không có full Contacts permission. `ContactAccessButton`/`contactAccessPicker` trên iOS 18+ dùng để **quản lý tập contact mà app được phép đọc** dưới limited authorization. Không tạo UX “chỉ chọn một số” mà âm thầm chuyển sang `CNContactStore.requestAccess` rồi thu cả danh bạ.

### 28.7. Microcopy đối chiếu

| Trường hợp | Câu phù hợp |
|---|---|
| Mở editor | “Đang mở Lịch để bạn kiểm tra và lưu hẹn.” |
| User hủy | “Bạn chưa thêm cuộc hẹn vào Lịch.” |
| Intent đã mở nhưng không có save ACK | “Bạn có thể kiểm tra cuộc hẹn trong ứng dụng Lịch.” |
| Không có Calendar app | “Thiết bị không có ứng dụng Lịch phù hợp. Bạn có thể sao chép thời gian hoặc dùng lời nhắc trong ứng dụng.” |
| Contacts permission denied | “Bạn vẫn có thể chọn một liên hệ qua Danh bạ hoặc nhập số thủ công.” |
| Contacts limited | “Chỉ các liên hệ bạn đã chia sẻ mới xuất hiện. Bạn có thể chọn thêm.” |
| Provider URI hết quyền | “Không còn truy cập được mục đã chọn. Vui lòng chọn lại.” |
| Account đổi trước callback | “Thao tác trước đó đã được đóng để bảo vệ dữ liệu tài khoản.” |

Không nói “Không có liên hệ nào trên điện thoại” khi iOS chỉ cho limited set hoặc Android `READ_CONTACTS` bị denied. Không nói “Đã lưu lịch” chỉ vì `startActivity(intent)` chạy thành công.

## 29. Test harness: policy decision, owner guard và giả lập callback

### 29.1. Permission decision là logic có thể unit test

~~~kotlin
enum class SystemAction {
    ADD_EVENT_BY_EDITOR,
    CHECK_CALENDAR_AVAILABILITY,
    SELECT_PHONE,
    READ_ENTIRE_CONTACTS,
    OPEN_DIALER,
    SHARE_SUMMARY
}

enum class IntegrationPath {
    SYSTEM_UI_NO_GENERAL_PERMISSION,
    CALENDAR_READ_PERMISSION_REQUIRED,
    CONTACTS_READ_PERMISSION_REQUIRED
}

fun chooseAndroidPath(action: SystemAction): IntegrationPath =
    when (action) {
        SystemAction.ADD_EVENT_BY_EDITOR,
        SystemAction.SELECT_PHONE,
        SystemAction.OPEN_DIALER,
        SystemAction.SHARE_SUMMARY ->
            IntegrationPath.SYSTEM_UI_NO_GENERAL_PERMISSION

        SystemAction.CHECK_CALENDAR_AVAILABILITY ->
            IntegrationPath.CALENDAR_READ_PERMISSION_REQUIRED

        SystemAction.READ_ENTIRE_CONTACTS ->
            IntegrationPath.CONTACTS_READ_PERMISSION_REQUIRED
    }

check(
    chooseAndroidPath(SystemAction.ADD_EVENT_BY_EDITOR) ==
        IntegrationPath.SYSTEM_UI_NO_GENERAL_PERMISSION
)
check(
    chooseAndroidPath(SystemAction.CHECK_CALENDAR_AVAILABILITY) ==
        IntegrationPath.CALENDAR_READ_PERMISSION_REQUIRED
)
~~~

Hàm trên là **quy tắc policy cụ thể của bài**, không phải hệ thống permissions đầy đủ. Dù `SELECT_PHONE` không yêu cầu full permission để **mở picker**, quyền đọc **cụ thể returned URI** vẫn do provider/OS kiểm soát, có thể khác theo MIME/API. `READ_ENTIRE_CONTACTS` cần business justification và policy, không được tự động gọi chỉ vì enum tồn tại.

### 29.2. Unit test account switch

~~~kotlin
val pending = PendingSystemOperation(
    id = "OP-101",
    accountId = "A",
    reportId = "REPORT-101",
    generation = 17L,
    kind = "PICK_CONTACT_PHONE"
)

check(
    acceptPickerResult(
        pending,
        currentAccountId = "A",
        currentGeneration = 17L,
        selectedUriPresent = true
    )
)
check(
    !acceptPickerResult(
        pending,
        currentAccountId = "B",
        currentGeneration = 18L,
        selectedUriPresent = true
    )
)
check(
    !acceptPickerResult(
        pending,
        currentAccountId = "A",
        currentGeneration = 17L,
        selectedUriPresent = false
    )
)
~~~

Các checks xác minh pure guard, **không** chứng minh OS đã cấp URI grant hoặc backend quyền report. Thử nghiệm thật phải có Activity result/Contacts provider/permission denial và account authorization trước DB commit.

### 29.3. Timezone test

~~~kotlin
import java.time.LocalDateTime
import java.time.ZoneId
import java.time.Instant

val local = LocalDateTime.of(2026, 4, 20, 14, 0)
val actual = local.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh")
).toInstant()
val expected = Instant.parse("2026-04-20T07:00:00Z")

check(actual == expected)
~~~

Đây là một example với offset rõ; test bổ sung cần có timezone có DST để phát hiện local times missing/repeated, all-day semantics, recurrence, timezone device thay đổi và sync provider.

### 29.4. Integration tests qua adapter giả

~~~text
CalendarEditorAdapter.open(VISIT-101)
  -> Opened
  -> UserCancelled
  => app does NOT claim saved

ContactPickerAdapter.pick(CNT-201)
  -> URI for one selected phone
  -> permission revoked before query
  => app returns item unavailable / manual fallback

SystemShareAdapter.share(SHARE-301)
  -> redacted file preview
  -> target app cancelled
  => no "recipient confirmed" state
~~~

Adapter fake giúp test domain decisions mà không cần đọc contacts thật. Nó **không** kiểm tra behavior của một Calendar app vendor hay Contacts provider thực, vì vậy instrumented/device tests vẫn cần.

### 29.5. Dữ liệu log an toàn

~~~text
test_case,platform,operation,result,duration_ms
T01,android,calendar_editor,opened,25
T12,android,contact_picker,user_cancelled,1180
T25,ios,calendar_read,insufficient_permission,12
T33,ios,contacts_limited,subset_visible,76
T41,android,owner_guard,discard_stale_result,9
T48,ios,export_log,redacted,14
~~~

Số thời gian là **giả lập**, không phải phép đo. Không log phone/email, title, description, URI path, event ID đầy đủ hoặc location; nếu cần trace, dùng opaque operation ID trong logging tier có retention và quyền truy cập phù hợp.

### 29.6. Những thứ unit test không giải quyết

- Android implicit intent thực tế có app nhận hay không.
- Calendar editor result có contract khác nhau giữa apps/OEM.
- Contact picker returned URI có read grant theo provider/OS.
- iOS EventKitUI editor iOS 17+ không cần full permission trong môi trường hỗ trợ.
- iOS 18+ contact limited và mở rộng allowed set đúng theo user settings.
- Background/foreground scene recreation, iPad popover và permission prompt state.
- Calendar cloud account đã sync sau local provider Save.

Những điểm này phải được thử bằng **thiết bị/emulator phù hợp và fixture giả**, không chỉ code mock.

## 30. Những sai lầm thường gặp và cách sửa

| Sai lầm | Vì sao sai? | Cách sửa |
|---|---|---|
| Bấm “Thêm lịch” là xin `READ_CALENDAR` và `WRITE_CALENDAR` ngay. | User chỉ muốn tạo một event; xin quyền quá rộng. | Android `ACTION_INSERT`; iOS 17+ `EKEventEditViewController`. |
| Dùng `startActivity(Intent)` trả về để báo “Calendar saved”. | Mở editor không chứng minh user Save. | Phân biệt EditorOpened / Cancelled / UnknownExternalSave. |
| Giả Calendar Intent luôn trả event ID. | Handler apps có behavior khác, nhiều luồng không có ID. | Không giả event ID; cần direct access khi product thật sự cần. |
| Đưa tên khách hàng/ghi chú riêng tư vào event title. | Calendar có thể sync/mirror/hiển thị cho người khác. | Generic title, review description/attendees/location. |
| Auto-add tất cả attendees từ report. | Có thể gửi lời mời và tiết lộ danh sách. | User review và consent theo purpose. |
| Lưu giờ local string không timezone. | Khi device đổi timezone sẽ tạo cuộc hẹn sai. | ZonedDateTime/Date + timezone rõ. |
| Tính all-day event bằng cộng 24h cho mọi timezone. | DST có ngày 23/25 giờ. | Dùng calendar date/zone semantics. |
| Query all calendar events để chỉ biết bận một khung giờ. | Thu dữ liệu nhạy cảm không cần. | Bounded query/projection và on-device conflict evaluation. |
| `READ_CALENDAR` còn cấp thì tự upload events lên server. | OS permission không là consent export. | Privacy review, explicit purpose và data minimization. |
| Direct insert vào calendar ID đầu tiên. | Calendar có thể read-only hoặc tài khoản sai. | User choose writable calendar, verify ACL/capability. |
| Xóa event có ID mà không kiểm owner/recurrence. | Có thể xóa lịch người khác/toàn series. | Scope/ownership/occurrence handling và user consent. |
| Dùng Calendar ID làm khóa toàn cầu giữa Android/iOS. | ID phụ thuộc provider/device/account. | Internal business ID + optional scoped external references. |
| iOS xin `requestFullAccessToEvents` chỉ để thêm event. | iOS 17+ cho write-only/EventKitUI ít quyền hơn. | Chọn mức theo purpose. |
| iOS write-only rồi cố fetch lại events đã tạo. | Write-only không cấp quyền đọc, kể cả app-created. | Không rely on readback; nếu cần thì review full access. |
| Chỉ khai `NSCalendarsUsageDescription` cũ cho iOS 17+ direct access. | Usage description mới cần đúng access level. | Khai `NSCalendarsWriteOnlyAccessUsageDescription`/`NSCalendarsFullAccessUsageDescription` theo use case. |
| Dùng EventKitUI không cần permission rồi tự xem mọi calendars trong app. | UI system có thể truy cập dữ liệu mà app không được đọc. | Tách editor UI khỏi `EKEventStore` access. |
| Dùng `requestFullAccessToEvents` để truy cập Reminders. | Reminders có quyền/usage description riêng. | `requestFullAccessToReminders` khi thực sự cần. |
| Coi save local Calendar là cloud sync hoàn tất. | Sync adapter/tài khoản có thể offline hoặc lỗi. | Outcome semantics rõ, không hứa cloud ACK giả. |
| App crash sau save EventKit, retry tạo bản thứ hai. | Không có exactly-once nếu không đối chiếu. | Operation state/UX confirm hoặc sync design phù hợp. |
| Chọn một contact liền xin full `READ_CONTACTS`. | Picker có thể trả đúng item mà không quét cả danh bạ. | Android `ACTION_PICK`, iOS `CNContactPickerViewController`. |
| User chọn số nhưng app upload toàn contact record. | Thu dữ liệu ngoài purpose, privacy leak. | Chỉ field user chọn và được giải thích. |
| Contact picker trả `content://` → app quét provider toàn bộ. | Scoped grant không là full read permission. | Query selected URI/field, catch denied. |
| Lưu picker URI mãi rồi đọc lại sau restore. | Grant/URI có thể hết hạn, provider IDs đổi. | Dùng field cần thiết đã xác nhận hoặc user chọn lại. |
| Android Contacts Provider `_ID` là định danh người toàn cầu. | Contact merge/split, account sync và device khác làm ID thay đổi. | App internal identity, không gắn cố định external ID. |
| iOS limited chỉ cho 2 contacts nhưng app nói danh bạ có 2 người. | Limited là subset, không phải tổng số. | UX “2 contacts được chia sẻ”, cho chọn thêm. |
| iOS limited bị coi như denied. | User có thể đọc những contacts đã cho phép. | Handle `CNAuthorizationStatus.limited` riêng. |
| User chỉ cần one-time picker nhưng app mở `CNContactStore.requestAccess`. | Xin quyền rộng không cần. | `CNContactPickerViewController`. |
| `ContactAccessButton` được coi là nút cấp toàn bộ Contacts. | Nó giúp mở rộng set user cấp, không tự full access. | Chỉ fetch granted identifiers/fields. |
| App dùng `CNContactPickerViewController` rồi lấy email đầu tiên khi có nhiều email. | Có thể dùng địa chỉ không user muốn. | Property selection/confirmation trong UI. |
| Dùng `ACTION_CALL` thay `ACTION_DIAL` để user tự bấm gọi. | Gọi trực tiếp là quyền/hành động khác. | `ACTION_DIAL`, no CALL_PHONE cho use case này. |
| Dùng `SEND_SMS`/`READ_SMS` chỉ để soạn một tin nhắn. | Quyền nhạy cảm và policy hạn chế. | `ACTION_SENDTO`/Message compose UI. |
| Composer mở thành công thì báo “email đã gửi”. | User có thể Cancel/chưa gửi/không delivery. | Outcome ghi “đã mở composer” riêng. |
| Share `file://` nội bộ hoặc cả DB. | Sai URI grant, lộ dữ liệu. | `FileProvider`/app-private export được giới hạn. |
| Copy token vào `Intent.EXTRA_TEXT` để “người nhận tải file”. | Bearer secret có thể bị app nhận/log. | Authenticated export hoặc file tạm đúng quyền. |
| Tin MIME/filename của URI provider ngoài app. | Input có thể độc hại/lớn/sai loại. | Bound read, validate content/size/type. |
| Share một file ảnh còn EXIF GPS ngoài mục đích. | Lộ vị trí ẩn trong metadata. | Review/strip metadata hoặc explicit consent. |
| Ipad present share sheet không có popover anchor. | Runtime UI error. | Cấu hình `popoverPresentationController`. |
| Callback picker dùng `currentAccount` mà không giữ owner lúc mở. | B có thể nhận dữ liệu của A sau account switch. | Immutable owner + generation check trước commit. |
| Dùng `onDisappear` để coi picker luôn bị hủy. | OS/scene lifecycle không phản ánh kết quả người dùng. | Distinct domain state/real callback. |
| Xóa dữ liệu report khi permission denied. | OS permission denial không có nghĩa report không hợp lệ. | Fallback và xử lý state riêng. |
| Giữ raw Contacts/calendar availability vào analytics. | Rò dữ liệu đời sống cá nhân. | Chỉ operation codes/results/timing. |
| Chọn plugin cross-platform chỉ vì có hàm `getContacts()`. | Có thể bắt user cấp full quyền dù chỉ cần chọn một mục. | Kiểm tra native permission granularity/adapter. |
| Test chỉ trên simulator, không thử provider/corporate calendars. | Khác biệt OS account/handler/MDM bị bỏ sót. | Thiết bị thật, sandbox accounts và permission matrix. |
| Test đòi permission full rồi mới kiểm tra fallback. | Không kiểm tra đường ít quyền là đường chính. | Thiết kế test no-permission trước. |

## 31. Checklist triển khai và phát hành

### 31.1. Trước khi gọi một API hệ thống

- [ ] User intent được mô tả một câu cụ thể: thêm lịch, chọn liên hệ, gọi, chia sẻ.
- [ ] Có đường **không xin full permission** hoặc system UI nếu phù hợp.
- [ ] Nếu cần read/full, có rationale thật, permission scope, UX purpose string và fallback.
- [ ] Không request quyền tại app launch chỉ vì SDK hỗ trợ.
- [ ] Có data inventory cho từng field: title, event times, contacts, addresses, URIs, metadata.
- [ ] Các quyền backend/tenant/account độc lập với quyền OS.
- [ ] Có trạng thái user cancel, no handler, denied, limited và revoked.
- [ ] Phân biệt EditorOpened/Selected/ProviderSaved/CloudSynced và Unknown.

### 31.2. Android Calendar

- [ ] `ACTION_INSERT` với `CalendarContract.Events.CONTENT_URI` ưu tiên cho một event user-confirmed.
- [ ] Không khai `READ_CALENDAR`/`WRITE_CALENDAR` chỉ để mở Calendar editor.
- [ ] Catch `ActivityNotFoundException`/`SecurityException` và fallback.
- [ ] Không coi `startActivity` trả về là event đã lưu.
- [ ] Nếu direct provider: xin quyền hợp lệ, chọn calendar writable và kiểm tra ACL.
- [ ] Query availability hạn chế date range, projection, calendars và IO dispatcher.
- [ ] Recurrence, all-day, timezone/DST và events bị user sửa được review.
- [ ] Calendar provider ID không được coi bất biến/toàn cầu.

### 31.3. Android Contacts và dịch vụ

- [ ] `ACTION_PICK`/item picker trước `READ_CONTACTS` cho một số/email.
- [ ] Query selected URI với projection tối thiểu, xử lý grant expiry/denied.
- [ ] Không đọc `RawContacts`/`Data` toàn bộ nếu chỉ có one-time selection.
- [ ] Nếu direct provider thật sự cần: permission runtime, account/provider complexity được xử lý.
- [ ] Cho user nhập tay; contact thiếu số/email không gây crash.
- [ ] `ACTION_DIAL` thay `ACTION_CALL` khi người dùng phải tự bấm gọi.
- [ ] `ACTION_SENDTO` cho SMS/email compose; không xin quyền đọc/gửi trực tiếp ngoài mục đích.
- [ ] `ACTION_SEND`/chooser và `FileProvider` scoped content grant cho file.
- [ ] URI inputs được coi không tin cậy, bounds/MIME/size/metadata được kiểm tra.
- [ ] Không log số điện thoại, URI, email hoặc contact names.

### 31.4. iOS Calendar

- [ ] iOS 17+ EventKitUI editor dùng nếu chỉ user thêm event.
- [ ] Nếu direct write-only: `requestWriteOnlyAccessToEvents` + Info.plist purpose đúng.
- [ ] Nếu read events: `requestFullAccessToEvents` + full purpose, query theo phạm vi.
- [ ] Không dùng write-only như quyền đọc event app tự tạo.
- [ ] iOS cũ có availability guards/keys và behavior phù hợp.
- [ ] EventKitUI callback actions được phân biệt, không suy cloud ACK.
- [ ] `EKEventStoreChanged` chỉ là invalidate signal, không phải chi tiết event.
- [ ] Reminders có entity/permissions riêng, không dùng Calendar full thay thế.
- [ ] Multi-calendar/account/timezone/recurrence/duplicate save được kiểm thử.

### 31.5. iOS Contacts và services

- [ ] `CNContactPickerViewController` cho one-time selected contact không cần full access.
- [ ] iOS 18+ `limited` được xử lý riêng `authorized/denied/restricted`.
- [ ] `ContactAccessButton`/access picker cho user chia sẻ thêm contacts khi cần.
- [ ] `NSContactsUsageDescription` đúng khi app dùng `CNContactStore` permission path.
- [ ] Direct fetch chỉ các `keysToFetch` có nhu cầu; không mặc định export toàn contact.
- [ ] `UIActivityViewController`/`ShareLink` dùng cho nội dung user xác nhận.
- [ ] Mail/SMS compose và `tel:` URL không bị đánh đồng delivery/call completion.
- [ ] iPad popover đúng anchor, scene/coordinator sống đủ.
- [ ] Security-scoped file URLs được mở/đóng đúng lifecycle.

### 31.6. Vòng đời, privacy và kiểm thử

- [ ] Pending operation giữ immutable owner/account/report/generation.
- [ ] Sau callback, kiểm tra account, permission và report authorization trước persist.
- [ ] Double tap, process recreation, scene change và logout không tạo duplicate/đính nhầm.
- [ ] External provider ID/URI không được coi authorization hoặc key bất biến.
- [ ] Auth và storage/cache được phân vùng account; logout không lộ data sang B.
- [ ] Export files/EXIF/GPS, token, temp data/URI grants và TTL được review.
- [ ] Có bản tóm tắt an toàn thay vì full report cho share, trừ trường hợp được phép rõ.
- [ ] Local/calendar data không bị tự upload chỉ vì OS permission granted.
- [ ] Logging chỉ có loại sự kiện, outcome và timing, không raw contact/calendar values.
- [ ] Unit tests policy/timezone/owner; Android/iOS device integration tests permission/no-handler/cancel.
- [ ] Test iOS 17+ EventKit access, iOS 18+ Contacts limited, Android runtime permissions đúng target.
- [ ] Test backup restore, URI invalid, account switch, calendar cloud sync/MDM restrictions.
- [ ] Có privacy/legal/security review trước khi mở chức năng bulk read/sync của calendar/contacts.

## 32. Câu hỏi tự kiểm tra và gợi ý trả lời

### 32.1. Câu hỏi

**Câu 1.** Vì sao bấm “Thêm một cuộc hẹn vào Lịch” không đồng nghĩa phải xin quyền đọc tất cả sự kiện lịch?

**Câu 2.** Permission ladder trong bài gồm những mức chính nào?

**Câu 3.** Quyền Calendar/Contacts của OS có chứng minh app được phép upload dữ liệu lên backend không?

**Câu 4.** Android `Intent.ACTION_INSERT` cùng `CalendarContract.Events.CONTENT_URI` giúp gì?

**Câu 5.** Khi Android `startActivity` mở Calendar editor thành công, app có thể nói “Sự kiện đã được lưu” không?

**Câu 6.** Khi nào Android cần `READ_CALENDAR` và khi nào cần `WRITE_CALENDAR`?

**Câu 7.** Vì sao query `CalendarContract.Instances` nên giới hạn phạm vi và projection?

**Câu 8.** Với Android calendar nhiều tài khoản, tại sao `CALENDAR_ID` không đủ để quyết định ghi event?

**Câu 9.** Khi recurrence có DST hoặc một event all-day, tại sao không luôn cộng chính xác 24 giờ?

**Câu 10.** Android `ACTION_PICK` Contacts khác gì query cả `ContactsContract.Contacts`?

**Câu 11.** URI từ contact picker có mặc định cấp `READ_CONTACTS` toàn app hoặc persistable grant vô hạn không?

**Câu 12.** Vì sao một contact có thể có nhiều `RawContacts`/`Data`, và hệ quả của điều đó?

**Câu 13.** Một chức năng chỉ cần đưa người dùng đến màn quay số nên dùng `ACTION_DIAL` hay `ACTION_CALL`?

**Câu 14.** Vì sao mở SMS/email composer không chứng minh người dùng đã gửi hoặc người nhận đã nhận?

**Câu 15.** Tại sao chia sẻ file qua Android cần `FileProvider`/content URI và grant thích hợp?

**Câu 16.** Android `ACTION_OPEN_DOCUMENT` và `ACTION_GET_CONTENT` khác gì về kỳ vọng persistable URI grant?

**Câu 17.** Từ iOS 17, `EKEventEditViewController` có thể giúp app thêm event mà không xin full Calendar permission thế nào?

**Câu 18.** `requestWriteOnlyAccessToEvents` cho phép/không cho phép thao tác gì?

**Câu 19.** Khi nào iOS cần `requestFullAccessToEvents`, có Calendar read-only authorization level riêng không?

**Câu 20.** Những `Info.plist` usage description keys nào cần xem xét cho iOS 17+ EventKit?

**Câu 21.** EventKit Reminders access có tự động được cấp khi có full Calendar events access không?

**Câu 22.** `CNContactPickerViewController` có cần full Contacts authorization chỉ để chọn một liên hệ không?

**Câu 23.** Từ iOS 18, `CNAuthorizationStatus.limited` có nghĩa gì?

**Câu 24.** `ContactAccessButton` khác `CNContactPickerViewController` ở mục đích nào?

**Câu 25.** Nếu người dùng iOS cấp limited cho hai contacts và máy có 50 contacts, có được khẳng định danh bạ máy chỉ có hai người không?

**Câu 26.** Account A mở picker, B login trước callback. Vì sao không được ghi kết quả vào B?

**Câu 27.** Sau khi user chia sẻ file ra app khác, app của mình có bảo đảm thu hồi mọi bản sao không?

**Câu 28.** Calendar write-only save thành công rồi app crash trước lưu event ID. Vì sao retry ngay có thể nguy hiểm?

**Câu 29.** Hẹn `20/04/2026 14:00–15:00 Asia/Ho_Chi_Minh` là mốc UTC nào trong ví dụ?

**Câu 30.** Hãy nêu bốn ca kiểm thử bảo mật/quyền bắt buộc trước release và ba loại thông tin không nên log.

### 32.2. Đáp án gợi ý

1. Chỉ tạo một event có thể mở system editor cho user tự quyết định; không cần app đọc các lịch khác của họ.
2. Không permission/system UI → chọn một item → write-only/limited → full/direct provider khi có business rationale.
3. Không. OS permission là quyền gọi API ở scope; export/cloud sync là mục đích xử lý khác cần privacy/legal/business authorization.
4. Mở Calendar editor để user chỉnh và lưu; theo Calendar Provider guidance, không cần Calendar read/write permission chỉ để handoff.
5. Không. `startActivity` chỉ chứng minh đã mở/giao intent, user còn có thể Save, sửa, Cancel hoặc calendar sync thất bại.
6. `READ_CALENDAR` khi thực sự phải query events/instances; `WRITE_CALENDAR` khi app ghi trực tiếp qua provider. Dùng Intent editor cho một event không cần cả hai.
7. Calendar title, attendees, location và giờ có thể tiết lộ lịch sinh hoạt; query hạn chế theo thời gian/calendars và chỉ fields cần để giảm dữ liệu.
8. ID là provider-local, calendar có thể read-only, thuộc tài khoản khác hoặc đã bị xóa; phải chọn user-intended writable calendar và verify.
9. DST có ngày 23/25 giờ và local times gap/overlap; all-day/recurrence dùng calendar date/timezone semantics, không cộng duration mù.
10. Picker trả một item user chọn và scope hẹp; query Contacts Provider toàn bộ đòi quyền đọc rộng và có thể tiếp cận nhiều trường nhạy cảm.
11. Không. URI grant theo provider/OS/item/lifecycle; không cho app tự đọc mọi contacts hoặc persist mãi.
12. Contacts Provider tổng hợp contacts từ nhiều accounts/raw contacts; IDs/data có thể merge/split, không dùng một provider ID làm global business identity.
13. `ACTION_DIAL` để user tự bấm gọi; `ACTION_CALL` là hành động gọi trực tiếp có permission/behavior khác.
14. User có thể Cancel, app email/SMS có thể offline hoặc delivery thất bại; chỉ mở composer không phải receipt gửi/đọc.
15. App-private files cần content URI scoped + temporary read permission; không dùng file:// trần hoặc share token/private DB.
16. `ACTION_OPEN_DOCUMENT` theo SAF có thể cho persisted URI permissions trong contract phù hợp; `ACTION_GET_CONTENT` thường dành cho lựa chọn tạm.
17. Trên iOS 17+, EventKitUI editor cho phép user tạo/sửa/lưu qua giao diện system-controlled mà app không cần full Calendar data access.
18. Write-only cho app tạo/lưu events trực tiếp; không đọc calendars/events có sẵn, kể cả những event app tự tạo.
19. Cần full khi app đọc events/availability, có purpose string phù hợp. EventKit hiện đại không cung cấp read-only events permission level độc lập.
20. `NSCalendarsWriteOnlyAccessUsageDescription` cho write-only, `NSCalendarsFullAccessUsageDescription` cho full; deployments cũ cần review compatibility với `NSCalendarsUsageDescription`.
21. Không. Reminders có entity/permission/usage description riêng, ví dụ `requestFullAccessToReminders` và `NSRemindersFullAccessUsageDescription`.
22. Không. Picker cho user chọn contact/properties và app chỉ được lựa chọn đó mà không cần app-wide full Contacts permission.
23. Chỉ subset contacts user chia sẻ với app có thể đọc từ `CNContactStore`; user có thể thay đổi tập này.
24. `ContactAccessButton`/access picker giúp user **mở rộng** contacts trong limited set; `CNContactPickerViewController` phục vụ chọn một lần.
25. Không. Hai người là số contacts **được app quyền đọc**, không phải tổng contacts thực trên thiết bị.
26. Picker callback vẫn gắn owner/generation A; OS permission không là backend auth cho B, nên phải discard/giữ an toàn theo policy của A.
27. Không. App nhận có thể lưu/screenshot/chia sẻ lại; phải minimization, user review và temporary grant trước share.
28. Event có thể đã tồn tại bên ngoài, nhưng app chưa biết ID; retry tạo mới có thể duplicate. Dùng UX confirm/reconciliation hoặc thiết kế sync khác.
29. **07:00–08:00 UTC ngày 20/04/2026**, khi offset ví dụ là +07:00.
30. Ví dụ test permission denied/limited, user cancel/no handler, account A→B callback, URI grant revoked, restore IDs stale, calendar DST/share metadata. Không log số điện thoại/email, calendar title/attendees/location, URI provider đầy đủ/tokens.

## 33. Tài liệu chính thức, giới hạn và kết luận

### 33.1. Android: Calendar, Contacts và Intents

- [Android Developers — Calendar Provider overview](https://developer.android.com/identity/providers/calendar-provider) — Calendar intents không cần general read/write permission; direct provider cần quyền.
- [Android Developers — CalendarContract](https://developer.android.com/reference/android/provider/CalendarContract) — Events, Instances, Calendars, reminders và provider schema.
- [Android Developers — Contacts Provider](https://developer.android.com/identity/providers/contacts-provider) — Contacts/RawContacts/Data, READ_CONTACTS và WRITE_CONTACTS.
- [Android Developers — ContactsContract](https://developer.android.com/reference/android/provider/ContactsContract) — URI/schema/keys của danh bạ.
- [Android Developers — Common intents](https://developer.android.com/guide/components/intents-common) — ACTION_PICK, Calendar insert, DIAL, SENDTO, SEND và kiểm tra handler.
- [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting) — context, rationale, denied và handling quyền thay đổi.
- [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result) — registerForActivityResult và lifecycle.
- [Android Developers — FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider) — content URI, grant read, share app-private files.
- [Android Developers — Storage Access Framework](https://developer.android.com/training/data-storage/shared/documents-files) — ACTION_OPEN_DOCUMENT và persistable grants.
- [Google Play — Permissions and APIs that Access Sensitive Information](https://support.google.com/googleplay/android-developer/answer/9888170) — quyền nhạy cảm và store policies cần tuân thủ.

### 33.2. Apple: EventKit, Contacts và system UIs

- [Apple Developer — Accessing Calendar using EventKit and EventKitUI](https://developer.apple.com/documentation/eventkit/accessing-calendar-using-eventkit-and-eventkitui) — iOS 17+ UI không cần Calendar data permission, write-only/full.
- [Apple Developer — Accessing the event store](https://developer.apple.com/documentation/eventkit/accessing-the-event-store) — permission levels, virtual calendar khi write-only, entity separation.
- [Apple Developer — TN3152 Migrating to the latest Calendar access levels](https://developer.apple.com/documentation/technotes/tn3152-migrating-to-the-latest-calendar-access-levels) — lựa chọn ít quyền khi chuyển sang iOS 17.
- [Apple Developer — TN3153 Adopting API changes for EventKit](https://developer.apple.com/documentation/technotes/tn3153-adopting-api-changes-for-eventkit-in-ios-macos-and-watchos) — iOS 17 SDK/access/capabilities.
- [Apple Developer — EventKitUI](https://developer.apple.com/documentation/eventkitui) — `EKEventEditViewController`/`EKEventViewController`.
- [Apple Developer — Accessing the contact store](https://developer.apple.com/documentation/contacts/accessing-the-contact-store) — full/limited/denied, iOS 18+ và CNContactStore.
- [Apple Developer — ContactsUI](https://developer.apple.com/documentation/contactsui) — Contacts picker và ContactAccessButton.
- [Apple Developer — CNContactPickerViewController](https://developer.apple.com/documentation/contactsui/cncontactpickerviewcontroller) — one-time picker không yêu cầu toàn bộ Contacts authorization.
- [Apple Developer — ContactAccessButton](https://developer.apple.com/documentation/contactsui/contactaccessbutton) — mở rộng limited contacts.
- [Apple Developer — WWDC24 Meet the Contact Access Button](https://developer.apple.com/videos/play/wwdc2024/10121/) — demo iOS 18 limited access, access button/picker.
- [Apple Developer — UIActivityViewController](https://developer.apple.com/documentation/uikit/uiactivityviewcontroller) — share sheet và app destinations.
- [Apple Developer — MessageUI](https://developer.apple.com/documentation/messageui) — MFMailComposeViewController và MFMessageComposeViewController.
- [Apple Developer — UIDocumentPickerViewController](https://developer.apple.com/documentation/uikit/uidocumentpickerviewcontroller) — file selection/export và security-scoped handling.
- [Apple — App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) — privacy, permissions và trách nhiệm xử lý dữ liệu.

### 33.3. Privacy và security

- [OWASP MASVS](https://mas.owasp.org/MASVS/) — mobile privacy-adjacent storage, authentication, network và platform interaction.
- [Google Play — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311) — minimization, user disclosure và xử lý dữ liệu nhạy cảm.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — quản trị rủi ro riêng tư.

### 33.4. Phạm vi kỹ thuật và những giả định

1. Các đoạn Kotlin/Swift/SQL-like pseudocode là **mẫu minh họa từng lớp**, chưa phải ứng dụng build hoàn chỉnh. Cần Android Manifest/Gradle, iOS Info.plist/deployment target, ActivityResult registration, EventKit/ContactsUI delegate lifecycle, dependency injection, exception/actor handling, permission UX, dữ liệu thử và bảo mật backend khi triển khai.
2. **iOS 17 và iOS 18 là ranh giới quan trọng**: EventKit write-only/full và EventKitUI no-calendar-data permission được mô tả theo iOS 17+, Contacts limited authorization và ContactAccessButton theo iOS 18+. Trên OS cũ, kiểm tra APIs/key availability và user flows; luôn xem tài liệu SDK chính thức của deployment target.
3. Android permission behavior, package visibility, calendar apps, contacts providers và URI grants có thể khác theo OS/target/OEM/account. **Không** xem một behavior trên emulator là phổ quát.
4. `VISIT-101`, `REPORT-101`, `CNT-201`, `SHARE-301`, A/B, timestamp **20/04/2026 14:00–15:00 Asia/Ho_Chi_Minh** là dữ kiện giả lập, **không phải dữ liệu người dùng**. Mọi thông số retention mẫu không phải chuẩn bắt buộc của luật/OS.
5. **Không có transaction ACID giữa app của bạn và Calendar/Contacts/share app bên ngoài.** Không hứa exactly-once/đã gửi/đã đồng bộ khi API chỉ xác nhận đã mở editor hoặc tạo bản ghi local.
6. Một quyền OS được cấp **không cấp phép tự động cho cloud export**, use case khác, tracking người dùng, hay log tất cả sự kiện/danh bạ. Dùng purpose, data minimization, access control, retention và privacy review.
7. Bài chỉ thực hiện **STEP 4 — soạn một bài Markdown knowledge**, chưa biên dịch Kotlin/Swift, chưa kiểm thử device thật và chưa chạy Content QA chuyên môn STEP 6.

### 33.5. Sáu nguyên tắc ghi nhớ

1. **User interface trước, permission sau:** nếu system editor/picker/chooser đáp ứng nhu cầu thì không xin full Calendar/Contacts.
2. **Write-only không phải read:** iOS 17+ có EventKit write-only, iOS 18+ có Contacts limited; không gộp mọi quyền thành Allow/Deny.
3. **Một lựa chọn không phải toàn bộ dữ liệu:** contact picked URI/`CNContactPickerViewController` không cho app quét toàn address book.
4. **External action có kết quả giới hạn:** opened, selected, saved ở provider và cloud delivered là các trạng thái khác nhau.
5. **Owner và lifecycle luôn được xét lại:** callback có thể trễ khi app đổi Activity/scene/account, permission bị thu hồi hoặc URI hết hạn.
6. **Tối thiểu hóa cả sau tích hợp:** chỉ giữ trường cần, không lộ qua logs, tệp share, calendar invitation, backup hay analytics.

**Kết luận:** một ứng dụng di động tích hợp hệ điều hành tốt không phải ứng dụng xin nhiều quyền nhất, mà là ứng dụng **biết giao đúng thao tác cho system UI**, chỉ nhận thông tin user chủ động chọn, và dùng quyền đọc/ghi trực tiếp khi có nhu cầu thực sự. Trên Android, **Calendar Intents, Contacts picker, ACTION_DIAL/ACTION_SENDTO, FileProvider và Activity Result APIs** giúp giảm quyền; trên iOS, **EventKitUI, EventKit write-only/full, ContactsUI, CNContactStore limited và share/compose sheet** cho phép lựa chọn granularity phù hợp. Kết quả phải được kiểm tra theo **quyền hiện tại, tài khoản sở hữu, vòng đời callback và phạm vi dữ liệu**; mở editor không đồng nghĩa đã lưu, có URI không đồng nghĩa được đọc mãi, và user chọn một contact không phải chấp thuận upload cả danh bạ. Kết hợp fallback khi từ chối, kiểm thử đa thiết bị/đổi tài khoản, đúng timezone và data minimization sẽ tạo trải nghiệm liền mạch với hệ điều hành mà không đánh đổi quyền riêng tư.
