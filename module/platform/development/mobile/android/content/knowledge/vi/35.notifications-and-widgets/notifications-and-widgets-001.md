# Tạo kênh thông báo theo mục đích người dùng hiểu được

## Mục tiêu học tập

Một ứng dụng ghi chú **Android viết bằng Kotlin và Jetpack Compose** có thể nhắc người dùng ôn bài, thông báo khi có người chia sẻ ghi chú, chạy đồng bộ offline-first bằng **Room + WorkManager** và có widget hiển thị danh sách ghi chú. Nhưng nếu mọi sự kiện đều tạo một tiếng chuông hoặc bị gom vào kênh tên “Thông báo chung”, người dùng khó biết **đang bật/tắt điều gì** trong phần Cài đặt Android.

Bài học thuộc chương **Thông báo và widget**, tập trung vào **“Tạo kênh thông báo theo mục đích người dùng hiểu được”**. Mục tiêu không phải tạo càng nhiều kênh càng tốt, mà là xác định những loại thông tin khác biệt về **mục đích và mức độ gián đoạn**, đặt tên/diễn giải rõ ràng, dùng ID ổn định và tôn trọng lựa chọn của người dùng.

Sau bài, bạn có thể:

1. Phân biệt **NotificationChannel**, **notification**, **notification group** và **NotificationChannelGroup**.
2. Từ nhu cầu người dùng thiết kế một số kênh tối thiểu, tên và mô tả dễ hiểu, không trộn nhắc việc với thông báo đồng bộ.
3. Chọn **importance** mặc định phù hợp: HIGH/DEFAULT/LOW/MIN; biết khi nào không nên gửi thông báo.
4. Tạo và đăng ký kênh bằng **NotificationManager** trên Android 8.0 (API 26+) và đăng ký lặp an toàn.
5. Gửi thông báo qua **NotificationCompat.Builder** với channel ID chính xác; tương thích Android cũ bằng priority.
6. Hiểu rằng ứng dụng **không thể tùy ý tăng importance/đổi âm thanh của kênh đã tạo**; một số API cho phép hạ importance khi người dùng chưa tùy chỉnh, còn lựa chọn của người dùng phải được tôn trọng.
7. Xử lý **POST_NOTIFICATIONS** trên Android 13+ đúng thời điểm, bao gồm từ chối và các khác biệt theo target SDK.
8. Hiển thị trạng thái kênh trong Compose/Settings, đưa người dùng tới phần cài đặt kênh khi họ chủ động yêu cầu.
9. Dùng kênh đúng ý nghĩa cho **WorkManager sync, reminder và notification từ server**, không biến thông báo thành nguồn dữ liệu chính.
10. Thiết kế kiểm thử theo **API level, quyền, importance, kênh bị tắt, localization, restart và nhiều tài khoản**.

> **Phạm vi:** ứng dụng ghi chú có **ViewModel/StateFlow**, Room ghi nhận trạng thái nghiệp vụ, WorkManager đồng bộ nền và Compose hiển thị cài đặt. Mã Kotlin/XML là những đoạn học tập cần imports, dependencies, icon và DI phù hợp; không phải một ứng dụng Gradle hoàn chỉnh. Tên kênh và dữ kiện bên dưới là ví dụ, không phải yêu cầu mặc định của mọi sản phẩm.

## 1. Vấn đề UX: người dùng muốn tắt tiếng gì?

Giả sử một người dùng chọn ba tính năng:

- **Nhắc ôn ghi chú lúc 19:00**: họ có thể muốn nghe chuông khi gần đến giờ.
- **Có người chia sẻ ghi chú**: họ muốn biết khi rảnh, nhưng không cần bị làm phiền liên tục.
- **Đồng bộ 12 ghi chú vừa hoàn tất**: thường chỉ cần trạng thái trong app; có thể có notification ít gây phiền nếu sản phẩm thật sự cần báo khi người dùng không ở trong app.

Nếu đưa mọi thứ vào một kênh duy nhất:

~~~text
Kênh: Thông báo
- 19:00: Nhắc ôn bài
- 19:01: Đồng bộ xong
- 19:02: Có ghi chú được chia sẻ
- 19:03: Đang thử lại đồng bộ
~~~

Người dùng mở **Cài đặt → Thông báo → Notes** để tắt các thông báo đồng bộ nhưng giữ nhắc lịch. Nếu chỉ có một kênh “Thông báo”, họ buộc phải tắt hoặc giảm tiếng **cả các nhắc lịch**. Thiết kế này không phản ánh mục đích người dùng.

Một phương án phù hợp hơn:

| Channel ID ổn định | Tên hiển thị | Mục đích dễ hiểu | Importance ban đầu |
|---|---|---|---|
| **note_reminders** | **Nhắc ghi chú** | Nhắc vào giờ người dùng đã chọn | **DEFAULT** |
| **shared_notes** | **Ghi chú được chia sẻ** | Báo có nội dung được người khác chia sẻ với mình | **DEFAULT** hoặc **LOW**, theo sản phẩm |
| **sync_status** | **Trạng thái đồng bộ** | Báo các sự kiện đồng bộ cần người dùng biết | **LOW** |

**Không tạo kênh cho mọi lần đồng bộ**, cho từng note hoặc từng request. Mỗi kênh biểu diễn **một lựa chọn thông báo lâu dài** mà người dùng có thể muốn bật/tắt hoặc đổi tiếng riêng.

### Tuyên bố mục đích dưới góc nhìn người dùng

Tên tốt trả lời câu hỏi **“Tắt mục này thì tôi sẽ bỏ lỡ gì?”**. Tên kém thường là tên lớp/kỹ thuật hoặc chiến dịch:

| Tên khó hiểu | Tên tốt hơn | Lý do |
|---|---|---|
| App Events | Nhắc ghi chú | Người dùng biết loại sự kiện |
| WorkManager | Trạng thái đồng bộ | Không lộ chi tiết cài đặt |
| Push_v2 | Ghi chú được chia sẻ | Diễn đạt giá trị thực |
| Notification Service | Nhắc hạn hoàn thành | Có ý nghĩa hành động |
| Important | Cần bạn xem lại ghi chú | Không tự tuyên bố sự kiện nào cũng quan trọng |
| Marketing1 | Tin sản phẩm (nếu có và được đồng ý) | Minh bạch, tách khỏi nhắc việc cốt lõi |

**Không trộn nội dung quảng bá** với kênh nhắc việc để hưởng mức quan trọng cao hơn hoặc né lựa chọn tắt quảng bá. Nếu không có loại nội dung đó trong sản phẩm, không tạo kênh chỉ vì “có thể sẽ dùng sau”.

## 2. NotificationChannel là gì?

Từ **Android 8.0 / API 26**, những notification do app đăng cần gắn với một **channel ID** hợp lệ đã được đăng ký. Kênh xác định **nhóm hành vi thông báo** như mức quan trọng, âm thanh, rung, badge và lựa chọn người dùng trong System Settings.

Phân biệt bốn khái niệm:

| Khái niệm | Chứa gì? | Điều nó không làm |
|---|---|---|
| **Notification** | Một nội dung/thông điệp: nhắc note-42 lúc 19:00 | Không là kênh mới cho mỗi lần phát |
| **NotificationChannel** | Một loại thông điệp được người dùng kiểm soát chung | Không lưu danh sách ghi chú hay lịch gửi |
| **Notification group** | Nhóm nhiều notification trong shade để dễ xem | Không thay kênh/phân quyền kênh |
| **NotificationChannelGroup** | Nhóm nhiều channel trong cài đặt hệ thống, hữu ích một số app đa tài khoản | Không đồng nghĩa nhóm notification trong shade |

Ví dụ có ba notification “Nhắc note-42”, “Nhắc note-43”, “Nhắc note-44”, tất cả có thể thuộc **note_reminders**. Để shade không bị dày, chúng có thể được gom vào một **notification group**. Người dùng tắt **note_reminders** thì các thông báo nhắc trong kênh đó bị chặn theo cài đặt hệ thống, dù app vẫn chạy logic nhắc việc.

~~~mermaid
flowchart TD
    APP["Ứng dụng Notes"]
    APP --> C1["Channel: note_reminders"]
    APP --> C2["Channel: shared_notes"]
    APP --> C3["Channel: sync_status"]
    C1 --> N1["Nhắc note-42"]
    C1 --> N2["Nhắc note-43"]
    C2 --> N3["Bạn được chia sẻ một ghi chú"]
    C3 --> N4["Đồng bộ cần chú ý"]
    N1 --> SHADE["Android notification shade"]
    N2 --> SHADE
    N3 --> SHADE
    N4 --> SHADE
~~~

### NotificationChannel khác widget

**Widget** hiển thị dữ liệu hoặc cho thao tác nhanh trên màn hình chính; nó không cần một NotificationChannel chỉ để hiển thị ghi chú. Nếu widget cho người dùng đặt nhắc, **tính năng nhắc** mới cần kênh khi thực sự đăng notification. Không tạo kênh “widget” chỉ vì một widget có thể refresh dữ liệu.

### Quyền hệ điều hành và kênh là hai lớp riêng

- **Manifest/runtime permission** quyết định app có được gửi những notification thuộc phạm vi áp dụng không.
- **Kênh** quyết định loại notification đó có được người dùng bật, cho phép làm phiền, rung, phát tiếng hay không.
- **Repository/Room** quyết định dữ liệu nghiệp vụ nào thật sự tồn tại và có quyền hiển thị.
- **WorkManager** quyết định thời điểm một tác vụ nền được chạy theo constraints/backoff.

Có channel được bật **không bảo đảm** notification sẽ xuất hiện nếu quyền app bị từ chối, DND, cài đặt hệ thống hay các yếu tố khác hạn chế hiển thị.

## 3. Chọn kênh theo nhu cầu, không theo module code

Một app ghi chú có thể có 15 lớp Worker/Service nhưng người dùng không cần 15 kênh. Thiết kế kênh từ danh sách **sự kiện hướng người dùng**.

Một bảng quyết định:

| Sự kiện | Có nên thông báo ngoài app? | Kênh nếu cần | Lý do |
|---|---|---|---|
| Đến giờ nhắc do user thiết lập | Có, nếu user bật nhắc | note_reminders | Thời điểm người dùng chủ động chọn |
| Bạn được mời xem một ghi chú | Có thể, theo preference | shared_notes | Cần biết khi rảnh |
| Có comment mới vào note chung | Có thể cùng shared_notes hoặc tách nếu nhu cầu rõ | shared_notes | Gần mục đích cộng tác |
| Đồng bộ thành công 1/12 rồi 2/12 | **Không** | Không có | Quá nhiều, ít giá trị |
| Đồng bộ 12/12 hoàn tất trong lúc app đang mở | Thường chỉ hiển thị Compose/Room | Không cần channel | Có phản hồi trên màn hình |
| Đồng bộ thất bại cần đăng nhập lại | Có thể, nếu user đang mong sync | sync_status | Cần hành động nhưng không cấp bách |
| WorkManager đang retry ở nền | Thường không gửi notification mỗi retry | Không cần | Tránh spam |
| Tin sản phẩm/quảng bá | Không tạo mặc định nếu không có mục đích và cơ chế lựa chọn riêng | Kênh riêng khi thực sự có | Không lợi dụng nhắc việc |
| Cập nhật widget | Không | Không cần | Widget tự phản ánh Room |

**Một channel được tạo chỉ khi có loại notification hữu ích tương ứng.** Có thể đăng ký trước những channel chắc chắn được sử dụng khi app khởi động, hoặc tạo khi tính năng liên quan được bật. Tên và mô tả cần sẵn có trước khi đăng notification đầu tiên.

### Hỏi người dùng bằng một câu

Với mỗi kênh, thử viết:

> Khi tắt **[Tên kênh]**, bạn sẽ không còn nhận **[loại sự kiện rõ ràng]**, còn **[các loại sự kiện khác]** vẫn có thể hoạt động.

Nếu câu này không thể viết chính xác vì kênh gom nhiều sự kiện không liên quan, taxonomy kênh cần sửa.

### Không chia kênh tùy theo mức độ nghiêm trọng ngẫu nhiên của từng message

Channel chủ yếu đại diện **một loại thông báo có hành vi mặc định giống nhau**. Nếu cùng một “sync_status” có lúc thông báo nhẹ và có lúc cần người dùng hành động, đừng tùy tiện dùng **IMPORTANCE_HIGH** cho tất cả. Cân nhắc:

- Phản ánh mức độ khẩn cấp thật qua **một channel khác có mục đích riêng** nếu người dùng cần kiểm soát độc lập.
- Với lỗi sync có thể chờ, giữ **LOW** và có badge/screen state ở app.
- Khi app đang mở, hiển thị thông điệp ngay trong UI thay vì đẩy notification để tạo heads-up giả.

## 4. Đặt tên, mô tả và localization

Người dùng nhìn thấy **tên kênh và mô tả** trong **System Settings**, không chỉ trong app. Vì thế tránh các nhãn kiểu NotificationChannelV1, Default, Background Task.

Ví dụ ba cặp tên/mô tả:

| Tên kênh | Mô tả cho System Settings |
|---|---|
| **Nhắc ghi chú** | Nhắc bạn xem lại ghi chú vào thời gian đã chọn |
| **Ghi chú được chia sẻ** | Báo khi có ghi chú hoặc lời mời chia sẻ liên quan đến bạn |
| **Trạng thái đồng bộ** | Báo khi đồng bộ cần bạn xử lý hoặc khi bạn chọn nhận kết quả |

**Mô tả không hứa quá khả năng hệ thống**. Ví dụ “Luôn phát chuông đúng 19:00” là sai vì scheduler, Doze, quyền thông báo, DND hoặc user có thể chặn kênh. “Nhắc vào thời gian đã chọn” là mô tả mục đích, không hứa độ chính xác tuyệt đối.

### String resources để hỗ trợ tiếng Việt, tiếng Anh

~~~xml
<resources>
    <string name="channel_reminders_name">Nhắc ghi chú</string>
    <string name="channel_reminders_desc">Nhắc bạn xem lại ghi chú vào thời gian đã chọn</string>

    <string name="channel_shared_name">Ghi chú được chia sẻ</string>
    <string name="channel_shared_desc">Báo khi có ghi chú hoặc lời mời chia sẻ liên quan đến bạn</string>

    <string name="channel_sync_name">Trạng thái đồng bộ</string>
    <string name="channel_sync_desc">Báo khi đồng bộ cần bạn xử lý hoặc khi bạn chọn nhận kết quả</string>
    <string name="notification_reminder_title">Đến giờ xem lại ghi chú</string>
</resources>
~~~

**Đây là nội dung tham khảo cho strings.xml**, không yêu cầu tạo file XML ngoài tệp bài này. Sản phẩm thật cần bản dịch tại values-en và kiểm tra độ dài trên các thiết bị. Khi locale đổi, app có thể đăng ký lại channel với **ID cũ** và tên/mô tả mới; Android cho phép cập nhật tên và mô tả theo API, nhưng lựa chọn hành vi của người dùng vẫn được bảo toàn.

### Không lấy số lượng sự kiện làm tên

Tránh đặt tên kênh **“3 ghi chú chưa đọc”**; số thay đổi liên tục và tên kênh không phải UI cho thống kê thời gian thực. Gửi badge/count phù hợp trong notification hoặc hiển thị StateFlow ở Compose. Tên kênh đại diện ý nghĩa lâu dài, không phải trạng thái hiện tại.

## 5. Importance mặc định: mức độ gián đoạn phải tương xứng

**Importance** là thuộc tính của channel trên **API 26+**. Các mức thường dùng:

| Importance | Trải nghiệm thường gặp | Khi nào cân nhắc |
|---|---|---|
| **IMPORTANCE_HIGH** | Có thể hiện heads-up, tiếng và mức làm phiền cao | Sự kiện thực sự cần phản ứng ngay |
| **IMPORTANCE_DEFAULT** | Có thể có tiếng, xuất hiện trong shade | Nhắc lịch/trao đổi mà user muốn biết sớm |
| **IMPORTANCE_LOW** | Ít gây phiền, thường không phát tiếng | Đồng bộ, thông tin nền |
| **IMPORTANCE_MIN** | Rất ít làm phiền | Trạng thái rất ít quan trọng, nhưng không nên spam |
| **IMPORTANCE_NONE** | Kênh bị chặn, không hiện notification thông thường | Trạng thái người dùng tắt kênh |

Bảng mô tả hành vi **điển hình**, không phải bảo đảm tuyệt đối về âm thanh hoặc heads-up. Người dùng có thể sửa channel, bật DND, thiết bị/OEM áp dụng hành vi khác và hệ thống có các yếu tố điều chỉnh. Đối với lựa chọn mặc định từ app, dùng IMPORTANCE_LOW cho đồng bộ thường hợp lý hơn IMPORTANCE_HIGH.

### Giá trị mặc định của bài học

~~~text
note_reminders  → IMPORTANCE_DEFAULT
shared_notes    → IMPORTANCE_DEFAULT
sync_status     → IMPORTANCE_LOW
~~~

Nếu sản phẩm xác định lời mời chia sẻ không cần tiếng, chọn **LOW** cho shared_notes. Không có một mức importance đúng cho mọi ứng dụng; phải xét user research, mục đích và mức độ cần phản ứng.

### App không được thay đổi importance tùy ý sau khi tạo

Từ khi **NotificationChannel** được đăng ký trên máy, app không thể tùy ý tăng importance hoặc đổi âm thanh/rung như thể channel chưa tồn tại. Theo API tham chiếu, nếu người dùng **chưa sửa bất kỳ thiết lập nào của kênh**, việc đăng ký lại có thể **hạ** importance (không nâng); khi user đã tùy chỉnh, phải giữ lựa chọn của họ. App có thể cập nhật **name/description** theo quy tắc API, nhưng **không sửa preferences mà user đã chọn**.

Vì vậy thiết kế kênh và initial importance là **quyết định sản phẩm lâu dài**, không phải con số thay đổi theo từng request. Không xóa/recreate channel nhằm đặt lại importance hoặc buộc thông báo bật lên: đó là hành vi gây khó chịu, có thể đánh mất lựa chọn và bị hệ thống ghi nhận lịch sử kênh đã xóa.

## 6. Đặt ID ổn định, tên thân thiện

**Channel ID** là khóa kỹ thuật để NotificationCompat.Builder biết notification thuộc kênh nào. **Tên** là thứ người dùng đọc trong Settings.

~~~kotlin
object NotesNotificationChannels {
    const val REMINDERS = "note_reminders"
    const val SHARED_NOTES = "shared_notes"
    const val SYNC_STATUS = "sync_status"
}
~~~

Quy ước:

- ID không chứa nội dung note, token, địa chỉ email hoặc tên người dùng.
- ID cố định qua các phiên bản app và không thay chỉ vì locale/ngôn ngữ.
- ID có ý nghĩa lâu dài, chẳng hạn **sync_status**, không phải **channel_2026_12_15**.
- Không tạo một channel ID mới cho mỗi WorkRequest, mỗi note, mỗi file upload hoặc mỗi FCM message.
- Nếu sau này mục đích thật sự đổi đáng kể, thiết kế **migration channel** có chủ đích, không âm thầm đưa thông báo mới vào tên cũ gây hiểu lầm.
- Khi tạo kênh cùng ID lần nữa, WorkManager/repository không nên liên quan; đây là cấu hình notification của hệ điều hành, có thể được đăng ký idempotent.

### ChannelGroup chỉ khi người dùng được lợi

Ứng dụng đa tài khoản có thể cân nhắc **NotificationChannelGroup** để nhóm các channel theo tài khoản trong System Settings. Nhưng nếu tài khoản thay đổi thường xuyên, tạo kênh/nhóm theo email/ID thật có thể vừa bộc lộ thông tin vừa tạo rác. Với ví dụ Notes, ba **channel toàn app theo mục đích** là đủ; **Room/notification content** xử lý dữ liệu theo account.

**Notification group** dùng để gom các thẻ notification trong shade lại là chuyện khác với **ChannelGroup** trong Settings.

## 7. Tạo NotificationChannel bằng Kotlin trên API 26+

**NotificationManager.createNotificationChannel(...)** và **createNotificationChannels(...)** chỉ dùng trên Android 8.0 trở lên. Kênh cần có mặt **trước khi** đăng notification đầu tiên.

Ví dụ registrar tách biệt khỏi Compose/Worker:

~~~kotlin
class NotesChannelRegistrar(
    private val context: Context
) {
    fun createChannelsIfNeeded() {
        if (
            Build.VERSION.SDK_INT <
            Build.VERSION_CODES.O
        ) return

        val manager = context.getSystemService(
            NotificationManager::class.java
        )

        val reminders = NotificationChannel(
            NotesNotificationChannels.REMINDERS,
            context.getString(
                R.string.channel_reminders_name
            ),
            NotificationManager.IMPORTANCE_DEFAULT
        ).apply {
            description = context.getString(
                R.string.channel_reminders_desc
            )
        }

        val shared = NotificationChannel(
            NotesNotificationChannels.SHARED_NOTES,
            context.getString(
                R.string.channel_shared_name
            ),
            NotificationManager.IMPORTANCE_DEFAULT
        ).apply {
            description = context.getString(
                R.string.channel_shared_desc
            )
        }

        val syncStatus = NotificationChannel(
            NotesNotificationChannels.SYNC_STATUS,
            context.getString(
                R.string.channel_sync_name
            ),
            NotificationManager.IMPORTANCE_LOW
        ).apply {
            description = context.getString(
                R.string.channel_sync_desc
            )
            setShowBadge(false)
        }

        manager.createNotificationChannels(
            listOf(reminders, shared, syncStatus)
        )
    }
}
~~~

**Imports/điều kiện:** android.app.NotificationChannel, NotificationManager, android.os.Build; Context và R.string phải tồn tại. Lời gọi **getSystemService(Class)** nằm trong nhánh API 26+ tương thích. Registrar nên dùng applicationContext hoặc được DI quản lý lifetime.

**Vì sao đăng ký lặp được?** Android cho phép đăng ký lại **channel cùng ID**. Với cùng cấu hình, thao tác này không tạo kênh trùng. Một số thay đổi được API cho phép như tên/mô tả theo locale, hoặc **hạ importance nếu user chưa tùy chỉnh**; không thể dựa vào việc đăng ký lại để tự tăng importance hay reset âm thanh và lựa chọn của người dùng.

### Đăng ký ở đâu?

Có thể gọi registrar trong **Application.onCreate**, hoặc initializer chạy đủ sớm trước notification đầu.

~~~kotlin
class NotesApplication : Application() {
    override fun onCreate() {
        super.onCreate()

        NotesChannelRegistrar(
            applicationContext
        ).createChannelsIfNeeded()
    }
}
~~~

Nếu app có dependency injection, dùng startup component/initializer thay vì tạo registrar trực tiếp. Nếu WorkManager hoặc push có thể chạy khi màn hình Compose chưa mở, bảo đảm kênh đã có trước khi worker/receiver đăng notification.

### Không tạo kênh trong thân Composable

Không viết:

~~~kotlin
// Anti-pattern: side effect mỗi lần render.
@Composable
fun NoteList() {
    NotesChannelRegistrar(
        LocalContext.current
    ).createChannelsIfNeeded()

    // Nội dung UI...
}
~~~

Dù API đăng ký lặp an toàn, **side effect không thuộc thân render**, gây coupling UI với cấu hình hệ thống. Với ứng dụng thật, tạo kênh trong Application/initializer/scheduler; Composable chỉ hiển thị trạng thái và gửi callback khi user tương tác.

## 8. Gửi notification vào đúng channel

**NotificationCompat.Builder(context, channelId)** xác định loại thông báo; **NotificationManagerCompat.notify(...)** đăng notification.

~~~kotlin
fun buildNoteReminderNotification(
    context: Context,
    title: String,
    openNoteIntent: PendingIntent
): Notification {
    return NotificationCompat.Builder(
        context,
        NotesNotificationChannels.REMINDERS
    )
        .setSmallIcon(R.drawable.ic_stat_note)
        .setContentTitle(
            context.getString(
                R.string.notification_reminder_title
            )
        )
        .setContentText(title)
        .setContentIntent(openNoteIntent)
        .setAutoCancel(true)
        .setCategory(
            NotificationCompat.CATEGORY_REMINDER
        )
        .setPriority(
            NotificationCompat.PRIORITY_DEFAULT
        )
        .build()
}
~~~

**R.drawable.ic_stat_note**, **R.string.notification_reminder_title** và PendingIntent là tài nguyên/đối tượng app cần định nghĩa. Small icon phải là icon hợp lệ cho status bar. Với ghi chú riêng tư, không đưa tiêu đề nhạy cảm lên màn hình khóa nếu policy không cho phép.

### Đăng notification sau khi kiểm quyền

~~~kotlin
@SuppressLint("MissingPermission")
fun notifyIfAllowed(
    context: Context,
    notificationId: Int,
    notification: Notification
): Boolean {
    if (
        Build.VERSION.SDK_INT >= 33 &&
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) != PackageManager.PERMISSION_GRANTED
    ) return false

    val manager = NotificationManagerCompat.from(context)
    if (!manager.areNotificationsEnabled()) {
        return false
    }

    manager.notify(notificationId, notification)
    return true
}
~~~

**Giải thích:** Lint suppression được dùng ở hàm gửi sau kiểm quyền tường minh vì static analyzer có thể không suy ra nhánh. Code minh họa chưa kiểm riêng importance từng channel và chưa bắt mọi lỗi hệ thống; production cần thêm kiểm channel, theo dõi lý do và xử lý SecurityException khi quyền bị thu hồi ở giữa check và notify. Boolean true ở đây chỉ nói app đã gọi **notify**; không bảo đảm notification xuất hiện hay phát tiếng.

### Channel ID không tồn tại

Trên API 26+, notification thông thường phải thuộc **kênh đã đăng ký**. Nếu Builder trỏ đến ID không tồn tại, thông báo có thể không hiển thị và hệ thống ghi cảnh báo. Vì vậy dùng **một object hằng số channel ID** cho registrar, builder, settings, remote-push mapping; không tự tạo string tại từng nơi.

### Android 7.1 trở xuống

Android API 25 trở xuống **chưa có NotificationChannel**. Khi ấy **NotificationCompat.priority** của từng notification là một yếu tố quan trọng để xác định mức làm phiền. Đừng chỉ set channel importance rồi giả định nó có tác dụng ở API 25. Trong ví dụ, **PRIORITY_DEFAULT** giữ ý nghĩa trên Android cũ; hành vi vẫn tùy thiết bị.

| API | Cơ chế chính |
|---|---|
| **25 trở xuống** | Không có channel, dùng priority/notification settings phù hợp |
| **26–32** | Có channel bắt buộc; importance và user channel settings là trung tâm |
| **33+** | Có channel **và** runtime POST_NOTIFICATIONS đối với notification không miễn trừ |

## 9. Android 13+: POST_NOTIFICATIONS là lớp quyền riêng

**Từ Android 13 / API 33**, ứng dụng cần xử lý quyền **POST_NOTIFICATIONS** đối với notification thông thường không thuộc diện miễn trừ. Với app target Android 13+, có thể chủ động xin vào thời điểm có ngữ cảnh thay vì bật prompt ngay khi user mới mở app.

Manifest:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.POST_NOTIFICATIONS" />

    <application
        android:name=".NotesApplication">
        <!-- Activity, service và receiver cần thiết -->
    </application>
</manifest>
~~~

**Đây là fragment minh họa**, không phải manifest hoàn chỉnh. Nếu sản phẩm chỉ hiển thị widget và không có use case gửi notification, không thêm quyền chỉ vì “sau này có thể cần”.

### Luồng xin quyền dễ hiểu

1. Người dùng bật **Nhắc ghi chú** hoặc tự tạo lịch nhắc.
2. App giải thích: “Để hiện nhắc việc ngoài ứng dụng, Android cần cho phép thông báo. Bạn vẫn có thể ghi và xem ghi chú khi không cấp quyền.”
3. Nếu API 33+ và chưa được cấp, dùng **permission prompt hệ thống** qua Activity Result API.
4. Nếu được cấp, đăng nhắc với channel **note_reminders** khi đến giờ.
5. Nếu từ chối, không ép đóng app: vẫn cho soạn/lưu ghi chú, hiển thị trạng thái phù hợp trong ứng dụng và giải thích rằng sẽ không có notification bên ngoài.
6. Nếu user tắt **riêng channel** trong Settings, không xin lại POST_NOTIFICATIONS với hy vọng override channel; đó là hai lớp kiểm soát khác nhau.

**Không xin quyền tại lần mở đầu tiên** chỉ vì app có WorkManager. Người dùng soạn ghi chú chưa chắc muốn nhận bất kỳ notification nào.

### Compose xin quyền khi user bấm

~~~kotlin
@Composable
fun EnableReminderNotificationsButton(
    onAllowed: () -> Unit,
    onNotAllowed: () -> Unit
) {
    val context = LocalContext.current

    val launcher =
        rememberLauncherForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            if (granted) onAllowed()
            else onNotAllowed()
        }

    Button(
        onClick = {
            val permission =
                Manifest.permission.POST_NOTIFICATIONS

            if (Build.VERSION.SDK_INT < 33) {
                onAllowed()
            } else if (
                ContextCompat.checkSelfPermission(
                    context,
                    permission
                ) == PackageManager.PERMISSION_GRANTED
            ) {
                onAllowed()
            } else {
                launcher.launch(permission)
            }
        }
    ) {
        Text("Bật nhắc ghi chú")
    }
}
~~~

**Ví dụ chỉ thể hiện bước xin quyền.** Production cần rationale/UX từ chối, trạng thái permission theo lifecycle, kiểm channel và chỉ kích hoạt notification thực tế nếu còn đủ điều kiện. Trên API 26–32, app vẫn có thể bị user tắt mọi thông báo hoặc riêng một channel; việc **không tồn tại POST_NOTIFICATIONS** trên hệ điều hành cũ không đồng nghĩa mọi notification đều bật.

### Khi targetSdk còn 32 hoặc thấp hơn

Trên Android 13+, thời điểm system prompt có thể bị **hệ thống điều khiển** theo việc tạo channel và chạy Activity khi app vẫn target Android 12L hoặc thấp hơn. Một lần từ chối có thể ảnh hưởng cơ hội hỏi lại theo cách khác với app target 33+. Không thiết kế dựa trên giả định app luôn tự điều khiển prompt; test theo target/API hiện hành và nâng target SDK theo chính sách phát hành.

### Nâng cấp thiết bị từ Android cũ lên Android 13+

Android có thể **tự cấp trước quyền thông báo** cho ứng dụng đủ điều kiện, chẳng hạn đã có channel và người dùng không tắt notification trước đó. Không ép tất cả người dùng nâng cấp phải cấp quyền lại. Luôn kiểm trạng thái permission thực tế.

### Foreground service và ngoại lệ

Một số notification thuộc trường hợp miễn trừ riêng như media sessions/self-managed calls đủ điều kiện, **không áp dụng thông thường cho app ghi chú**. Với foreground service, khi permission bị từ chối có sự khác nhau giữa thông tin hiển thị trong Task Manager và notification drawer. **Không dùng foreground service để lách lựa chọn tắt thông báo của người dùng**.

## 10. Vì sao không thấy notification?

Không phải tất cả trường hợp đều do Worker chạy lỗi.

| Nguyên nhân | Dấu hiệu | Cách xử lý |
|---|---|---|
| **App notification disabled** | Người dùng tắt mọi notification của app | Giải thích và cung cấp nút mở App Settings |
| **POST_NOTIFICATIONS bị từ chối** (API 33+) | Runtime permission chưa được cấp | Xin theo ngữ cảnh phù hợp, không ép |
| **Channel disabled** | App được thông báo nhưng **note_reminders** tắt | Nút mở đúng channel settings |
| **Channel chưa đăng ký** | Registrar chưa chạy | Sửa lỗi initialization |
| **Chưa đến lịch nhắc** | Work chưa đến thời điểm hoặc đang chờ constraints | Phân biệt scheduling với notification setting |
| **Không có sự kiện** | Room không có nhắc chờ | Không tạo notification giả |
| **Không có heads-up** | Channel LOW hoặc user đã hạ mức quan trọng | Có thể là hành vi đúng |
| **DND/cài đặt hệ thống** | User đã chọn hạn chế làm phiền | Tôn trọng lựa chọn |

### Hàm đọc trạng thái cơ bản

~~~kotlin
enum class ChannelAvailability {
    ENABLED,
    APP_DISABLED,
    PERMISSION_MISSING,
    CHANNEL_DISABLED,
    CHANNEL_NOT_REGISTERED
}

fun reminderChannelAvailability(
    context: Context
): ChannelAvailability {
    if (
        Build.VERSION.SDK_INT >= 33 &&
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) != PackageManager.PERMISSION_GRANTED
    ) {
        return ChannelAvailability.PERMISSION_MISSING
    }

    val compat =
        NotificationManagerCompat.from(context)

    if (!compat.areNotificationsEnabled()) {
        return ChannelAvailability.APP_DISABLED
    }

    if (Build.VERSION.SDK_INT < 26) {
        return ChannelAvailability.ENABLED
    }

    val manager =
        context.getSystemService(
            NotificationManager::class.java
        )

    val channel = manager.getNotificationChannel(
        NotesNotificationChannels.REMINDERS
    ) ?: return ChannelAvailability.CHANNEL_NOT_REGISTERED

    return if (
        channel.importance ==
        NotificationManager.IMPORTANCE_NONE
    ) {
        ChannelAvailability.CHANNEL_DISABLED
    } else {
        ChannelAvailability.ENABLED
    }
}
~~~

**ENABLED** nghĩa các bước kiểm tra cơ bản cho phép đăng notification, **không cam kết sẽ phát âm thanh, heads-up, đến đúng giờ hay được người dùng xem**. Với nhiều channel, thay REMINDERS bằng channel ID có allowlist nội bộ; không nhận raw ID từ Intent không tin cậy.

**UI cần đọc lại khi quay từ Settings**, khi app resume hoặc khi user yêu cầu kiểm tra, không giữ một Boolean được cache mãi trong ViewModel. Settings có thể đổi bên ngoài app.

## 11. Mở Channel Settings do người dùng chủ động yêu cầu

Android cung cấp màn hình cài đặt để user tự đổi importance/âm thanh/rung/bật tắt. App có thể mở đúng channel bằng Intent settings trên API 26+:

~~~kotlin
fun openReminderChannelSettings(
    context: Context
) {
    if (Build.VERSION.SDK_INT >= 26) {
        val intent = Intent(
            Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS
        ).apply {
            putExtra(
                Settings.EXTRA_APP_PACKAGE,
                context.packageName
            )
            putExtra(
                Settings.EXTRA_CHANNEL_ID,
                NotesNotificationChannels.REMINDERS
            )
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }

        try {
            context.startActivity(intent)
            return
        } catch (_: ActivityNotFoundException) {
            // Chuyển sang fallback cho app.
        }
    }

    val fallback = Intent(
        Settings.ACTION_APPLICATION_DETAILS_SETTINGS
    ).apply {
        data = Uri.fromParts(
            "package",
            context.packageName,
            null
        )
        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }

    context.startActivity(fallback)
}
~~~

**Imports:** android.provider.Settings, Intent, ActivityNotFoundException, Uri, Build. Khi muốn mở trang thông báo chung của app, có thể dùng **ACTION_APP_NOTIFICATION_SETTINGS** với extras tương ứng, kèm fallback cho thiết bị không hỗ trợ.

**Không tự bật màn hình Settings mỗi lần phát hiện kênh bị tắt.** Cung cấp nút **“Mở cài đặt Nhắc ghi chú”** để user tự chọn. Không xóa/recreate channel để bỏ qua lựa chọn của người dùng.

### User hạ importance thì app nên làm gì?

Nếu user đổi **note_reminders** từ DEFAULT sang LOW, tiếp tục đăng nhắc vào **note_reminders**. Không chuyển sang channel khác có HIGH để lấy lại chuông. Nếu sản phẩm cần một loại thông báo cấp bách thật sự khác, nó cần một mục đích/channel riêng, đã giải thích rõ trước khi dùng.

## 12. Compose Settings nói rõ lựa chọn nào thuộc app và Android

Một màn hình Settings có thể hiển thị:

~~~text
Nhắc ghi chú
Nhắc bạn xem lại ghi chú vào thời gian đã chọn
[ Mở cài đặt kênh ]

Ghi chú được chia sẻ
Báo khi có ghi chú được chia sẻ với bạn
[ Mở cài đặt kênh ]

Trạng thái đồng bộ
Báo những vấn đề đồng bộ cần bạn xử lý
[ Mở cài đặt kênh ]
~~~

Các nút đưa vào **System Settings**, không giả mạo một toggle của app có thể programmatically thay mọi thuộc tính channel.

Phân biệt:

- **App preference** (Room/DataStore): người dùng có muốn ứng dụng tạo lịch nhắc hoặc thông báo kết quả đồng bộ không.
- **Android channel setting**: hệ thống có cho phép hiển thị notification của kênh và độ làm phiền như thế nào.
- **Runtime POST_NOTIFICATIONS**: app đã được cấp quyền gửi notification thuộc phạm vi áp dụng chưa.

Một app preference **Nhắc ghi chú = bật** nhưng channel **note_reminders = tắt** là trạng thái hợp lệ: bản ghi nhắc có thể vẫn ở Room nhưng **không được user cho phép hiển thị notification**. UI nên nói rõ thay vì tự ý đổi lại cài đặt của Android.

### Composable thuần hiển thị trạng thái

~~~kotlin
@Composable
fun ReminderNotificationSetting(
    availability: ChannelAvailability,
    onOpenSystemSettings: () -> Unit
) {
    Column {
        Text("Nhắc ghi chú")

        Text(
            when (availability) {
                ChannelAvailability.ENABLED ->
                    "Đã cho phép thông báo nhắc"
                ChannelAvailability.APP_DISABLED ->
                    "Thông báo ứng dụng đang tắt"
                ChannelAvailability.PERMISSION_MISSING ->
                    "Chưa cấp quyền thông báo"
                ChannelAvailability.CHANNEL_DISABLED ->
                    "Kênh nhắc ghi chú đang tắt"
                ChannelAvailability.CHANNEL_NOT_REGISTERED ->
                    "Kênh chưa được khởi tạo"
            }
        )

        OutlinedButton(
            onClick = onOpenSystemSettings
        ) {
            Text("Mở cài đặt thông báo")
        }
    }
}
~~~

Mẫu này dùng chuỗi trực tiếp cho dễ đọc; production đưa vào **strings.xml**, kiểm accessibility và lifecycle, đồng thời phải giải thích rằng việc **đã cho phép không đồng nghĩa sẽ nhận mọi notification đúng giờ**.

## 13. Phân tuyến sự kiện nghiệp vụ tới kênh nào?

Đừng để mỗi lớp Worker/Activity tự chọn kênh bằng những chuỗi rời rạc. Một lớp notification coordinator có thể nhận **sự kiện nghiệp vụ đã xác minh** rồi chọn channel.

Ví dụ những sự kiện của ứng dụng:

~~~kotlin
sealed interface NoteNotificationEvent {
    data class ReminderDue(
        val noteId: String
    ) : NoteNotificationEvent

    data class NoteSharedWithMe(
        val noteId: String
    ) : NoteNotificationEvent

    data class SyncNeedsAttention(
        val reasonCode: String
    ) : NoteNotificationEvent

    data class SyncFinished(
        val syncedCount: Int
    ) : NoteNotificationEvent
}
~~~

Ánh xạ theo mục đích:

~~~kotlin
fun channelFor(
    event: NoteNotificationEvent,
    notifySyncSuccess: Boolean
): String? = when (event) {
    is NoteNotificationEvent.ReminderDue ->
        NotesNotificationChannels.REMINDERS

    is NoteNotificationEvent.NoteSharedWithMe ->
        NotesNotificationChannels.SHARED_NOTES

    is NoteNotificationEvent.SyncNeedsAttention ->
        NotesNotificationChannels.SYNC_STATUS

    is NoteNotificationEvent.SyncFinished ->
        if (notifySyncSuccess) {
            NotesNotificationChannels.SYNC_STATUS
        } else {
            null
        }
}
~~~

**Kết quả null** là một quyết định cố ý: **không gửi notification**. Nếu người dùng đang xem tiến độ đồng bộ trong app hoặc không chọn nhận notification hoàn tất, cập nhật **Room + StateFlow** đã đủ. Những sự kiện không có ích không nên bị ép vào một channel chung.

**Nguồn sự kiện phải được kiểm chứng**: một FCM payload lạ hoặc Intent từ app khác không được trực tiếp chỉ định arbitrary channel ID và ép app hiển thị nội dung. Backend/repository xác minh account/resource trước khi phát thông báo về note.

### Bảng chọn kênh theo sự kiện

| Sự kiện đã xác minh | Kênh | Thông điệp mẫu |
|---|---|---|
| Nhắc note vào giờ do user chọn | **note_reminders** | “Đến giờ xem lại ghi chú” |
| Lời mời chia sẻ hợp lệ | **shared_notes** | “Bạn có một ghi chú được chia sẻ” |
| Token đồng bộ hết hạn, user cần đăng nhập | **sync_status** | “Đăng nhập lại để tiếp tục đồng bộ” |
| Mạng tạm thời mất trong 1 retry | **Không gửi** | App hiển thị khi user mở |
| Một note đã upload thành công trong batch | **Không gửi** | Room cập nhật progress, không spam |
| Batch hoàn tất, user chọn nhận kết quả | **sync_status** | “Đợt đồng bộ đã hoàn tất” |

**Không lấy thông điệp hiển thị làm tên kênh**. Cùng channel **sync_status** có thể phát các thông báo thuộc cùng mục đích “trạng thái cần biết về đồng bộ”, nhưng không bao giờ tạo channel mới cho mỗi tổng số note.

## 14. Room, ViewModel và Compose: kênh không thay nguồn sự thật

Ứng dụng offline-first giữ dữ liệu trong **Room**, không để NotificationManager trở thành nơi lưu trạng thái đồng bộ hoặc lịch nhắc.

Một mô hình đơn giản:

~~~kotlin
@Entity(
    tableName = "note_reminders",
    primaryKeys = ["accountId", "reminderId"]
)
data class NoteReminderEntity(
    val accountId: String,
    val reminderId: String,
    val noteId: String,
    val scheduledAtMillis: Long,
    val active: Boolean
)

@Dao
interface ReminderDao {
    @Query(
        """
        SELECT * FROM note_reminders
        WHERE accountId = :accountId
          AND active = 1
        ORDER BY scheduledAtMillis
        """
    )
    fun observeActive(
        accountId: String
    ): Flow<List<NoteReminderEntity>>
}
~~~

**Room** giữ lịch nhắc và dữ liệu theo account. Khi người dùng tắt channel trong System Settings, **không tự xóa lịch nhắc khỏi Room**, trừ khi user cũng chọn tắt tính năng nhắc trong app. Giữa các lần khởi động, app có thể xác định nguyên nhân không thấy notification mà vẫn giữ thông tin lịch trong màn hình.

### ViewModel kết hợp lịch nhắc với trạng thái permission

Một model UI:

~~~kotlin
data class ReminderSettingsUiState(
    val reminderCount: Int,
    val appReminderEnabled: Boolean,
    val channelAvailability:
        ChannelAvailability,
    val message: String
)
~~~

Một repository có thể phát **Flow reminder count** từ Room và **Flow app preference** từ DataStore, còn **channel availability** được refresh khi app resume/quay lại Settings. ViewModel kết hợp các nguồn thành một StateFlow, Compose **collectAsStateWithLifecycle()** để hiển thị.

**Không biến một Boolean của System Settings thành bản sao được lưu vĩnh viễn trong Room**. Nó có thể thay đổi ngoài app, khi user vào Android Settings hoặc khi hệ thống auto-reset permission; phải đọc lại tại thời điểm phù hợp.

### Phân biệt trạng thái đồng bộ và khả năng gửi thông báo

| Thông tin | Nguồn đúng |
|---|---|
| Đã upload 8/12 note | **Room outbox / server ACK** |
| Worker RUNNING/ENQUEUED | **WorkInfo Flow** |
| User muốn nhận notification hoàn tất | **App preference** |
| App có POST_NOTIFICATIONS hay không | **Android permission** |
| Kênh sync_status có bị tắt không | **NotificationManager.getNotificationChannel** |
| Người dùng có xem notification không | Không suy ra chỉ từ notify() |

Nếu user chặn notification đồng bộ, **WorkManager vẫn có thể thực hiện sync dữ liệu theo policy** và màn hình vẫn cho biết trạng thái. Tắt tiếng thông báo không đồng nghĩa người dùng đã yêu cầu dừng xử lý nền hoặc xóa dữ liệu.

## 15. WorkManager đồng bộ: chọn thời điểm thông báo đúng

Ứng dụng có 12 ghi chú trong outbox Room; WorkManager chạy khi có mạng:

~~~text
T0: User lưu 12 ghi chú vào Room khi offline.
T1: WorkManager ENQUEUED, chờ network.
T2: Mạng trở lại, Worker RUNNING.
T3: Worker đã ACK 4/12 rồi 8/12.
T4: Worker hoàn tất 12/12 hoặc cần user xử lý.
~~~

Không nên gửi **12 notification** “Đã gửi note thứ N” chỉ vì progress tăng. Thay vào đó:

- **Trong app:** hiển thị WorkInfo/Room StateFlow như “8/12 ghi chú”.
- **Khi app không ở foreground và đồng bộ thành công:** có thể **không gửi**, hoặc gửi một thông báo **LOW** ở **sync_status** nếu người dùng đã bật nhận kết quả.
- **Khi bị 401/403 hoặc xung đột nghiệp vụ cần xử lý:** một notification có giá trị có thể được gửi trong **sync_status**, với thông tin không nhạy cảm.
- **Khi IOException hoặc timeout đang retry tự động:** thường không gửi thông báo cho từng retry.
- **Khi người dùng đã tắt channel sync_status:** giữ kết quả/notification intent trong Room nếu là nghiệp vụ cần phản hồi; không chuyển sang channel nhắc để né chặn.

### Kết nối Worker với NotificationCoordinator

~~~kotlin
interface SyncNotificationCoordinator {
    suspend fun maybeShowAttention(
        reasonCode: String
    )

    suspend fun maybeShowCompletion(
        syncedCount: Int
    )
}

class NotesSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val repository: NotesSyncRepository,
    private val notifications:
        SyncNotificationCoordinator
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val result = repository.syncPendingNotes()

        return when (result) {
            is SyncResult.Complete -> {
                notifications.maybeShowCompletion(
                    result.syncedCount
                )
                Result.success()
            }

            is SyncResult.NeedsAttention -> {
                notifications.maybeShowAttention(
                    result.reasonCode
                )
                Result.failure()
            }

            SyncResult.TransientNetworkError ->
                Result.retry()
        }
    }
}
~~~

**NotesSyncRepository, SyncResult, SyncNotificationCoordinator là abstractions của app**, chưa phải mã hoàn chỉnh. Worker cần WorkerFactory/Hilt-assisted injection; repository phải bảo đảm idempotency, Room transaction và xử lý cancellation. NotificationCoordinator chịu trách nhiệm kiểm app preference/permission/channel, chống spam, không đặt logic gửi vào mỗi DAO hoặc mỗi screen.

**Lưu ý lỗi nghiệp vụ:** Với 409/412 conflict, có thể lưu conflict và kết thúc job để chờ user; với 401/403 cần UX/auth phù hợp. Không gửi notification “Đồng bộ thành công” chỉ vì Worker trả Result.success nếu outbox vẫn còn nhiều thao tác chưa ack ngoài batch.

### Long-running workers và foreground notification

Nếu một tác vụ đủ dài và cần foreground theo policy nền tảng, WorkManager có **setForeground(ForegroundInfo)**, dùng notification hiển thị trạng thái công việc. Đây là **khác nhu cầu** so với việc gửi một notification kết quả khi xong:

- Kênh foreground/sync nên có mô tả dễ hiểu, không đặt tên “Foreground service”.
- Dùng mức làm phiền thấp phù hợp khi công việc chỉ đang chạy.
- Trên Android mới, foreground service type, permission, quota và chính sách nền cần cấu hình riêng; không mặc định chỉ tạo channel là đủ.
- Không dùng foreground service để né lựa chọn tắt notification của user.
- Một công việc nền deferrable thông thường không cần foreground chỉ vì có progress bar trong app.

Với app có nhiều loại long-running tasks khác nhau, chọn channel theo **mục đích nhìn từ user**, không theo tên implementation Worker.

## 16. Nhắc việc theo lịch và độ chính xác thời điểm

Một **nhắc việc người dùng đặt lúc 19:00** có hai phần riêng:

1. **Dữ liệu nhắc** ở Room (thời gian, account, noteId, enabled).
2. **Lịch kích hoạt** bằng cơ chế nền thích hợp, rồi **đăng notification vào note_reminders** khi đến lượt.

**WorkManager phù hợp với công việc có thể trì hoãn** và điều kiện chạy nền, **không bảo đảm thực thi chính xác đúng một mốc 19:00** trong mọi điều kiện. Với use case báo giờ chính xác cao, app cần đánh giá **AlarmManager/exact alarms** và các quyền, chính sách nền tảng/Google Play tương ứng, không mặc định xin quyền exact alarm chỉ để nhắc nhẹ.

**Importance của channel không làm thời điểm schedule chính xác hơn**. Đặt IMPORTANCE_HIGH không khiến WorkManager chạy đúng 19:00; nó chỉ liên quan khả năng notification làm phiền khi được đăng.

### Nhắc lịch khác thông báo hệ thống

Nếu app đồng bộ ghi chú bằng WorkManager lúc 03:00, không nên tạo một kênh “Nhắc việc đêm khuya” rồi phát tiếng cho tác vụ sync. Nhắc là **user-facing request**; đồng bộ là **background technical operation**. Tách kênh để user không phải hy sinh nhắc việc chỉ vì muốn tắt tiếng sync.

## 17. Push từ máy chủ: channel vẫn do app quản lý

Nếu ứng dụng dùng **Firebase Cloud Messaging (FCM)** hoặc một hệ thống push khác để báo ghi chú mới được chia sẻ, channel vẫn phải có mục đích rõ như **shared_notes**. Không tạo channel theo mỗi payload do server gửi.

### Mapping ở biên nhận push

Một payload server có thể chứa loại sự kiện:

~~~json
{
  "type": "NOTE_SHARED",
  "noteId": "note-42",
  "eventId": "event-1001"
}
~~~

Đây là **dữ liệu cần xác minh**, không phải quyền đọc note-42. App phải kiểm account, event authenticity/authorization theo contract và tải dữ liệu được phép trước khi hiển thị nội dung nhạy cảm.

Ví dụ mapping:

~~~kotlin
fun channelForRemoteType(
    type: String
): String? = when (type) {
    "NOTE_SHARED" ->
        NotesNotificationChannels.SHARED_NOTES

    "SYNC_NEEDS_ATTENTION" ->
        NotesNotificationChannels.SYNC_STATUS

    else -> null
}
~~~

**Không nhận channelId tùy ý từ JSON rồi tự đăng ký channel mới có HIGH**. Bằng cách mapping allowlist, một payload sai không thể đổi nghĩa những kênh người dùng đã cấu hình.

### FCM notification messages và channel ID

Với các message để SDK/Android tự hiển thị khi app ở background, cần cấu hình **default notification channel ID** thích hợp hoặc chỉ định channel ID hợp lệ ở payload theo contract FCM; app phải tạo channel đủ sớm. Nếu channel được chỉ định không tồn tại, FCM/SDK có thể dùng fallback theo cơ chế riêng. **Fallback kỹ thuật không thay thế taxonomy channel sản phẩm** và có thể tạo một kênh kém hiểu với người dùng.

**Các message data-only và notification messages có đường xử lý foreground/background khác nhau**; phải test app ở cả hai trạng thái và không giả định code onMessageReceived luôn có cơ hội tự chọn channel cho mọi thông báo tự hiển thị. Nếu sản phẩm cần kiểm rất chặt channel/content, thiết kế payload và đường hiển thị phù hợp với kiến trúc push của mình.

### Không gửi tên ghi chú nhạy cảm mặc định

Một notification “Bạn được chia sẻ ghi chú Kế hoạch nhân sự 2027” có thể xuất hiện trên màn hình khóa. Một lựa chọn an toàn hơn là **“Bạn có ghi chú mới được chia sẻ”**, rồi user mở app và được kiểm quyền. Cân nhắc **NotificationCompat.VISIBILITY_PRIVATE** và thiết lập trên lockscreen, nhưng đừng coi visibility là sự thay thế cho bảo vệ dữ liệu push payload/server.

## 18. Notification ID, grouping và chống spam

**Channel ID** không phải **notification ID**. Khi đăng notification:

~~~kotlin
val channelId =
    NotesNotificationChannels.REMINDERS

val notificationId = 4201

val notification = NotificationCompat.Builder(
    context,
    channelId
)
    .setSmallIcon(R.drawable.ic_stat_note)
    .setContentTitle("Đến giờ xem lại ghi chú")
    .setContentText("Mở ứng dụng để xem nhắc việc")
    .build()

// Chỉ gọi khi permission và channel cho phép:
NotificationManagerCompat
    .from(context)
    .notify(notificationId, notification)
~~~

**Code rút gọn** minh họa sự khác nhau giữa hai ID; trong app thật phải check POST_NOTIFICATIONS và channel, có thể cần lint suppression như mục 8. Một notification ID có thể dùng để **update/cancel** notification tương ứng, trong khi channel ID cho biết nó thuộc nhóm hành vi nào.

### Chọn ID tránh đè thông báo khác

Nếu mọi nhắc đều dùng notificationId=1, thông báo mới có thể thay thông báo cũ. Hệ thống có hai dạng gọi hữu ích: **notify(id, notification)** và **notify(tag, id, notification)**. Định danh nên dựa trên **business reminder ID** được quản lý ổn định và account scope, không đặt theo thời gian mỗi lần chạy Worker nếu muốn cập nhật cùng một nhắc.

Nếu người dùng có 50 nhắc cùng lúc, có thể dùng **notification grouping** với summary và từng child; tuy nhiên các child vẫn phải có ý nghĩa khi đứng riêng và vẫn dùng đúng channel **note_reminders**. **Không tạo 50 channels** hoặc chỉ dùng grouping để che nguồn spam.

### Mức quan trọng không được dùng để ép tương tác

Nếu một notification chỉ báo “Đồng bộ thành công”, không gắn IMPORTANCE_HIGH để gây heads-up nhằm tăng engagement. Người dùng có quyền chọn sự chú ý; những thông tin ít quan trọng nên cập nhật UI, badge hoặc LOW channel khi được bật.

## 19. Channels, nhiều tài khoản và dữ liệu riêng tư

Thiết bị có thể lần lượt đăng nhập **user-A**, **user-B** hoặc nhiều workspace. Ba channel **note_reminders**, **shared_notes**, **sync_status** thường có thể dùng chung theo **mục đích**, trong khi dữ liệu từng notification và PendingIntent phải được scope theo tài khoản.

~~~text
Channel: note_reminders (toàn app)
  Notification của user-A → note-A-42
  Notification của user-B → note-B-42
  Cùng ý nghĩa "Nhắc ghi chú"

Room / Repository:
  accountId + workspaceId + noteId
  Kiểm quyền trước khi mở
~~~

Đừng đưa email hoặc tên tài khoản vào tên channel nếu không cần, vì channel có thể còn hiển thị trong System Settings khi user đã đăng xuất. Nếu sản phẩm thực sự cần người dùng bật/tắt notification riêng cho mỗi account, hãy thiết kế **channel group hoặc preference per-account** có migration/cleanup và privacy audit, không tạo tự do hàng nghìn channels theo từng note/account.

### Notification nhắc của tài khoản cũ sau logout

Khi user-A logout:

- Hủy/đánh giá lại các nhắc đã lên lịch theo policy; không phát notification chứa nội dung A khi app đang là user-B.
- Xóa/ẩn những notification hiện hành có thể lộ dữ liệu A theo policy.
- Worker/receiver kiểm session + account owner trước khi dựng nội dung.
- PendingIntent đến từ notification cũ phải **revalidate** account/permission khi nhấn, không mở cache A trong phiên B.
- Room, DataStore và notification center phải có vòng đời dữ liệu và thông tin cá nhân nhất quán.

**Không dùng NotificationChannel như lớp authorization**. Nó chỉ là nhóm hiển thị; backend/repository mới quyết định user được đọc ghi chú nào.

## 20. Kiểm thử được phần logic kênh mà không cần chạy cả app

Một số quyết định của bài học là **logic thuần Kotlin**, nên được test tách khỏi Android UI/NotificationManager.

### Test mapping sự kiện thành channel

Với hàm **channelFor** ở mục 13:

~~~kotlin
class NotesChannelRoutingTest {

    @Test
    fun reminderUsesReminderChannel() {
        val channel = channelFor(
            NoteNotificationEvent.ReminderDue(
                noteId = "note-42"
            ),
            notifySyncSuccess = false
        )

        assertEquals(
            NotesNotificationChannels.REMINDERS,
            channel
        )
    }

    @Test
    fun sharedNoteDoesNotUseReminderChannel() {
        val channel = channelFor(
            NoteNotificationEvent.NoteSharedWithMe(
                noteId = "note-78"
            ),
            notifySyncSuccess = false
        )

        assertEquals(
            NotesNotificationChannels.SHARED_NOTES,
            channel
        )
    }

    @Test
    fun syncSuccessSilentByDefault() {
        val channel = channelFor(
            NoteNotificationEvent.SyncFinished(
                syncedCount = 12
            ),
            notifySyncSuccess = false
        )

        assertNull(channel)
    }

    @Test
    fun syncAttentionUsesQuietChannel() {
        val channel = channelFor(
            NoteNotificationEvent.SyncNeedsAttention(
                reasonCode = "AUTH_REQUIRED"
            ),
            notifySyncSuccess = false
        )

        assertEquals(
            NotesNotificationChannels.SYNC_STATUS,
            channel
        )
    }
}
~~~

**Cần JUnit imports**; đây là logic mapping không cần emulator. Test đảm bảo sự kiện đồng bộ không bị nhầm với nhắc lịch, và hoàn tất khi user không opt-in thì không có notification. **Unit test này chưa chứng minh Android đã đăng ký channel đúng importance**; phần đó cần test khác.

### Test quy tắc thiết kế bằng bảng dữ kiện

Cho một sự kiện và kỳ vọng:

| Sự kiện | Điều kiện | Channel mong đợi |
|---|---|---|
| ReminderDue(note-42) | User có bật nhắc, notification được phép | note_reminders |
| NoteSharedWithMe(note-78) | Quyền xem note hợp lệ | shared_notes |
| SyncNeedsAttention(AUTH_REQUIRED) | Có vấn đề cần xử lý | sync_status |
| SyncFinished(12) | User chọn không nhận kết quả | **Không đăng** |
| SyncFinished(12) | User bật nhận kết quả | sync_status |
| SyncRetry(1) | Mạng tạm lỗi, tự thử lại | **Không đăng** |

**Không đồng nhất mapping với quyền gửi**: Mapping cho ra channel vẫn phải qua kiểm app permission, channel importance và policy/dedupe. Backend vẫn cần xác minh sự kiện chia sẻ đúng user.

## 21. Kiểm thử Android channel lifecycle trên thiết bị

Từ Android 8.0, chỉ tạo channel thôi chưa đủ; cần biết hệ thống lưu trạng thái ra sao khi app restart, cập nhật và khi user sửa Settings.

### Instrumentation test đăng ký kênh

Một test có thể chạy trên emulator/API 26+ trong **package test riêng**, không thử xóa/recreate channel của người dùng thật:

~~~kotlin
@RunWith(AndroidJUnit4::class)
class NotesChannelRegistrationTest {

    @Test
    fun channelsHaveExpectedNamesAndDefaults() {
        assumeTrue(
            Build.VERSION.SDK_INT >= 26
        )

        val context =
            ApplicationProvider.getApplicationContext<Context>()

        NotesChannelRegistrar(
            context
        ).createChannelsIfNeeded()

        val manager =
            context.getSystemService(
                NotificationManager::class.java
            )

        val reminders =
            requireNotNull(
                manager.getNotificationChannel(
                    NotesNotificationChannels.REMINDERS
                )
            )

        assertEquals(
            context.getString(
                R.string.channel_reminders_name
            ).toString(),
            reminders.name.toString()
        )

        val sync =
            requireNotNull(
                manager.getNotificationChannel(
                    NotesNotificationChannels.SYNC_STATUS
                )
            )

        assertEquals(
            NotificationManager.IMPORTANCE_LOW,
            sync.importance
        )
    }
}
~~~

**Giới hạn:** Test importance trên một package/thiết bị mà người dùng hoặc test khác đã đổi channel sẽ không còn phù hợp với assertion **“giá trị mặc định lúc mới tạo”**. Test phải dùng **app data sạch, package test cô lập** hoặc test riêng việc **giữ user override**. Không reset kênh thực của user để ép test pass. Import androidx.test.ext.junit.runners.AndroidJUnit4, ApplicationProvider, JUnit và các Android classes.

### Test quan trọng nhất: không ghi đè user preference

Kịch bản:

~~~text
GIVEN:
  App đã tạo note_reminders với DEFAULT.
  User vào Settings hạ note_reminders xuống LOW.

WHEN:
  App restart hoặc nâng version.
  NotesChannelRegistrar.createChannelsIfNeeded() chạy lại.

THEN:
  Channel note_reminders vẫn LOW theo user setting.
  Tên/mô tả có thể được cập nhật theo resource.
  App không tạo kênh khác để né LOW.
~~~

**Nếu test tự sửa channel importance từ code sau khi tạo**, đó không mô phỏng đúng hành động người dùng và cũng không bảo đảm API sẽ chấp nhận. Hãy thực hiện phần thay đổi bằng **Settings trên emulator/thiết bị** rồi đọc getNotificationChannel().importance sau khi khởi động lại.

### Test từ chối runtime permission

~~~text
GIVEN:
  Android 13+ với POST_NOTIFICATIONS chưa cấp.
  App đã có note_reminders channel.
  User lưu note hoặc tạo reminder.

THEN:
  Ứng dụng không crash.
  Room vẫn ghi note/reminder đúng policy.
  UI giải thích sẽ không có notification ngoài app.
  Không đăng thông báo trái phép.
  User có thể mở System Settings khi muốn.
~~~

Các kết quả cần được test độc lập khi app target 33+ và khi target khác nếu dự án còn hỗ trợ. **Không lạm dụng việc gọi permission prompt nhiều lần** trong test thủ công ở production account; dùng emulator/test account và reset dữ liệu/permission rõ ràng.

## 22. Ma trận 34 tình huống độc lập

| Mã | Điều kiện đầu vào | Kết quả kỳ vọng |
|---|---|---|
| N01 | Android API 25, app gửi nhắc ghi chú | Không gọi NotificationChannel; notification dùng priority tương ứng |
| N02 | Android API 26, channel chưa tạo | Registrar tạo trước lần đăng đầu |
| N03 | Android API 26+, registrar chạy hai lần | ID không nhân đôi, không reset behavior |
| N04 | App locale đổi vi → en | Tên/mô tả cập nhật, ID giữ nguyên |
| N05 | note_reminders mặc định DEFAULT | Có mức làm phiền phù hợp nhắc, không HIGH vô cớ |
| N06 | sync_status mặc định LOW | Không phát tiếng mặc định cho sync thông thường |
| N07 | User hạ note_reminders xuống LOW | App không tự tăng lại DEFAULT |
| N08 | User tắt note_reminders trong Settings | Nhắc bị chặn, lịch trong Room vẫn theo policy |
| N09 | User tắt chỉ sync_status | Reminders/share không bị trộn kênh |
| N10 | User tắt mọi notification của app | App không báo đã đăng thành công như chắc chắn hiển thị |
| N11 | Android 13+, POST_NOTIFICATIONS chưa cấp | App xin theo ngữ cảnh khi user bật tính năng |
| N12 | Android 13+, user từ chối permission | Không crash, lưu note bình thường |
| N13 | Android 13+, user vuốt bỏ dialog | App không giả định đã cấp |
| N14 | Thiết bị nâng cấp 12L → 13, đủ điều kiện pre-grant | App kiểm grant thực tế, không hỏi lại vô cớ |
| N15 | App target 32 trên Android 13 | Test dialog timing do hệ thống kiểm soát |
| N16 | Builder dùng channel ID sai trên API 26+ | Phát hiện lỗi cấu hình, không im lặng ghi nhận success |
| N17 | FCM gửi NOTE_SHARED với channel hợp lệ | Phân tuyến shared_notes |
| N18 | FCM gửi channelId lạ từ payload | Không tạo kênh tùy ý theo input |
| N19 | User chọn không nhận sync success | SyncFinished không đăng notification |
| N20 | Worker upload 12 notes, mỗi item ACK | Không đăng 12 notification nhỏ |
| N21 | Worker retry IOException 3 lần | Không gửi ba thông báo gây phiền |
| N22 | Worker phát AUTH_REQUIRED | Có thể dùng sync_status nếu permission/opt-in cho phép |
| N23 | Room có 3 reminder, user tắt channel | Nhắc lưu trong Room nhưng channel không phát notification |
| N24 | App settings bật reminder, system channel tắt | UI phân biệt hai lựa chọn, không bật channel lén |
| N25 | User mở cài đặt note_reminders bằng nút | Đi đúng System channel settings/fallback |
| N26 | User quay lại app sau đổi channel Settings | UI refresh trạng thái hiện hành |
| N27 | WorkInfo SUCCEEDED nhưng Room còn 2 item mới | UI không nói “mọi thứ đã đồng bộ” |
| N28 | Notification của user-A còn trên máy sau logout | Không mở nội dung A dưới session B |
| N29 | Note title nhạy cảm trên màn hình khóa | Nội dung được ẩn/giảm theo privacy policy |
| N30 | 20 notification cùng channel được nhóm | Channel giữ nguyên, grouping không tạo 20 kênh |
| N31 | Widget refresh ghi chú | Không tạo notification channel riêng nếu không phát notification |
| N32 | Locale đổi hoặc font tăng lớn | Channel name/description vẫn dễ hiểu trong Settings |
| N33 | Reinstall/clear data rồi app tạo kênh mới | Mặc định phù hợp, không dựa vào stale app preference |
| N34 | User tắt sync_status nhưng WorkManager có mạng | Đồng bộ tiếp tục theo nghiệp vụ, notification được chặn |

**Mỗi ca độc lập**, có API, app data, channel state và tài khoản khởi tạo rõ ràng. N07–N08 minh họa riêng user override; N09 giả định nhắc vẫn bật; N34 không tự kế thừa việc tắt cả app ở N10.

### Nhóm kiểm thử

- **N01–N06:** API compatibility, đăng ký, tên và importance mặc định.
- **N07–N16:** lựa chọn user, permission và channel lifecycle.
- **N17–N22:** remote push, WorkManager, tránh spam.
- **N23–N29:** state nguồn sự thật, Settings, privacy, account scope.
- **N30–N34:** grouping, widget, localization và tính độc lập của sync.

Nếu chỉ thử N02 (kênh được tạo), vẫn có thể bỏ sót một lỗi UX quan trọng: **sync_status bị tắt khiến reminder cũng im**, do app đã vô tình dùng chung một channel.

## 23. Bài thực hành: thiết kế kênh cho app ghi chú học tập

### Dữ kiện đầu vào

Ứng dụng Notes phục vụ một người dùng đang học Android và có ba loại sự kiện:

| Sự kiện | Dữ liệu | Nhu cầu |
|---|---|---|
| **E1: Nhắc ôn bài** | 2 note có giờ nhắc 19:00 và 20:30 | Người dùng muốn nhận khi đến giờ |
| **E2: Được chia sẻ ghi chú** | 3 lời mời trong ngày | User muốn biết nhưng không quá gấp |
| **E3: Đồng bộ offline** | 12 ghi chú chờ upload; Worker có thể retry | Trạng thái chính trong app, chỉ báo ngoài app khi cần |

Giả định:

- App target Android 13+ và chạy trên Android 14, có khả năng xin **POST_NOTIFICATIONS** theo ngữ cảnh.
- Ba kênh đã thiết kế: **note_reminders DEFAULT**, **shared_notes DEFAULT**, **sync_status LOW**.
- WorkManager có thể upload lần lượt 12 notes, Room giữ ACK count.
- User bật tính năng nhắc và chọn **không** nhận notification cho mọi lần sync thành công.
- User có thể tắt kênh riêng trong System Settings.
- Những câu hỏi sau là **ca độc lập**, không cộng dồn trạng thái trừ khi câu mô tả rõ.

### Phần A — Thiết kế taxonomy

1. Có cần 2 channel cho 2 note nhắc khác nhau không? Vì sao?
2. E1 thuộc channel ID nào và tên tiếng Việt là gì?
3. E2 nên dùng kênh chung với đồng bộ không? Vì sao?
4. E3 upload 12 notes: nên đăng bao nhiêu notification “đã upload từng note”?
5. Nếu user chỉ muốn tắt thông báo đồng bộ, họ cần tắt channel nào?
6. Có nên đặt **IMPORTANCE_HIGH** cho E3 để user thấy progress nhanh hơn không?
7. Nếu app có widget hiển thị 5 note gần nhất, có cần channel “Widget refresh” không?

### Phần B — Quyền và System Settings

**Ca B1 độc lập:** Android 14, người dùng **từ chối POST_NOTIFICATIONS** nhưng vẫn muốn lưu lịch nhắc. Trả lời:

8. Có được ép họ cấp quyền để tiếp tục soạn ghi chú không?
9. Room có nên xóa bản ghi nhắc không?
10. Notification nhắc trên thanh trạng thái có xuất hiện như thông thường không?
11. UI nên giải thích điều gì và cung cấp hành động nào?

**Ca B2 độc lập:** App đã được cấp POST_NOTIFICATIONS, user vào Android Settings **tắt riêng sync_status**; **note_reminders vẫn bật**. Trả lời:

12. Worker có nên dừng đồng bộ dữ liệu Room không?
13. E1 vẫn có thể đăng notification trong note_reminders không?
14. App có được tự xóa và tạo lại sync_status để bật lên không?

**Ca B3 độc lập:** User vào Settings hạ **note_reminders** từ DEFAULT xuống LOW, rồi app nâng phiên bản và registrar chạy lại. Trả lời:

15. Importance cuối nên là LOW hay DEFAULT?
16. Tên/mô tả tiếng Việt của kênh có được cập nhật không?
17. Channel ID có nên đổi thành note_reminders_v2 chỉ để lấy lại DEFAULT không?

### Phần C — Đồng bộ, tài khoản và thông báo

**Ca C1 độc lập:** Worker tải 12 notes, hoàn tất 10/12 thì gặp IOException, retry sau và cuối cùng ACK đủ 12.

18. Lúc 10/12, UI đọc tiến độ từ đâu?
19. Mỗi retry có nên tạo một notification không?
20. Khi hoàn tất 12/12 nhưng user không chọn nhận kết quả, có nên đăng sync success notification không?
21. Nếu 12/12 là batch cũ còn 2 notes mới chưa upload, UI có thể nói “Đã đồng bộ tất cả dữ liệu” không?

**Ca C2 độc lập:** user-A logout rồi user-B login, nhưng một notification nhắc note của A vẫn nằm trong shade.

22. Khi user-B chạm notification cũ, có được mở note A không?
23. Có nên đưa nội dung nhạy cảm của A vào PendingIntent extras không?
24. Nên lưu mapping notification ID với account/reminder như thế nào?

### Đáp án tự đối chiếu

| Câu | Đáp án hoặc hướng giải thích |
|---|---|
| 1–2 | **Một** channel note_reminders cho cả hai note; tên **Nhắc ghi chú** |
| 3 | Không; E2 thuộc **shared_notes**, khác mục đích đồng bộ |
| 4 | **0** notification từng note; progress ở Room/WorkInfo/Compose |
| 5 | Tắt **sync_status**, giữ note_reminders |
| 6 | Không; importance không tăng tốc WorkManager và HIGH làm phiền vô cớ |
| 7 | Không, widget refresh bản thân không phải notification |
| 8–11 | Không ép; Room vẫn quản lý lịch theo policy; notification thông thường không hiển thị khi permission bị từ chối; UI giải thích và cho chọn Settings |
| 12–14 | Sync tiếp tục theo nghiệp vụ; reminder vẫn có kênh riêng; không recreate để vượt user setting |
| 15–17 | Giữ **LOW** do user chọn; tên/mô tả có thể cập nhật; không đổi ID để ép importance |
| 18–21 | WorkInfo/Room ACK cho tiến độ; không notify mỗi retry; nếu không opt-in thì không gửi success; batch success khác toàn bộ pending |
| 22–24 | Revalidate session/permission, không mở A trong B; chỉ truyền ID tối thiểu, mapping scope account/reminder ổn định |

**Không cộng dồn các ca B1, B2, B3 và C1/C2**. B1 là quyền app bị từ chối; B2 đã được cấp quyền nhưng tắt một channel; B3 thay importance user của reminders; C1 tập trung retry, C2 tập trung account switch.

### Bài tập mở rộng

Thử thiết kế lời mô tả kênh cho một app có đồng thời **nhắc quá hạn** và **tin sản phẩm**. Hãy kiểm tra hai câu:

- Khi tắt tin sản phẩm, người dùng vẫn nhận nhắc quá hạn đã chủ động đặt không?
- Khi user hạ importance của kênh nhắc, app có tôn trọng và không tự đổi lại không?

Nếu không trả lời “có” cho cả hai trong phương án đề xuất, taxonomy/channel policy chưa đạt mục đích người dùng hiểu được.

## 24. Các lỗi thiết kế phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Tạo duy nhất channel “Thông báo chung” | User không tắt riêng sync/reminder được | Phân kênh theo mục đích user hiểu |
| Đặt tên “WorkManager”, “Default”, “Push_v2” | Người dùng không biết lựa chọn nào đang bị tắt | Tên “Nhắc ghi chú”, “Trạng thái đồng bộ” |
| Tên kênh quá dài hoặc gắn số pending | UI Settings khó đọc, luôn lỗi thời | Tên ngắn, mô tả hành vi ổn định |
| Mọi sự kiện dùng IMPORTANCE_HIGH | Gây heads-up/tiếng không cần thiết | Importance tương xứng nhu cầu |
| Dùng channel HIGH cho notification quảng bá | Gây phiền, mất tin tưởng | Mục đích/consent riêng, importance phù hợp |
| Dùng channel LOW cho nhắc quan trọng nhưng user không biết | User tưởng có chuông mà không có | Giải thích đặc tính, chọn default đúng |
| Tạo channel theo noteId/workId/FCM ID | Rất nhiều channels vô nghĩa trong Settings | ID theo loại sự kiện ổn định |
| Đổi channel ID mỗi bản phát hành | Mất continuity với lựa chọn của người dùng | Giữ ID nếu semantics không đổi |
| Xóa/recreate channel để ép bật tiếng | Phá sở thích user, anti-pattern | Giữ importance user chọn |
| Cố đổi importance của channel đã đăng ký | Không có tác dụng theo mong đợi | Chỉ đặt đúng khi tạo lần đầu |
| Không tạo channel trước khi notify trên API 26+ | Notification không được đăng/hiện | Registrar trước notification đầu |
| Gắn sai channel ID khi build notification | Không xuất hiện hoặc sai loại | Hằng số chung và test routing |
| Tạo kênh ở mỗi Composable render | Side effect rải rác, khó bảo trì | Application/initializer/coordinator |
| Chỉ dùng importance, bỏ priority trên API 25 | Trải nghiệm Android cũ sai | NotificationCompat.priority cho API cũ |
| Coi POST_NOTIFICATIONS là duy nhất | Channel/app level có thể bị tắt riêng | Kiểm app permission + channel settings |
| Xin POST_NOTIFICATIONS ngay khi mở lần đầu | User không hiểu lý do | Xin sau khi user bật nhắc |
| Từ chối quyền là không được lưu note | Khóa chức năng không liên quan | Note/Room vẫn hoạt động |
| App bật preference là tự bật channel Android | Trạng thái UI báo sai | Tách app toggle với system channel |
| Không refresh trạng thái sau khi quay từ Settings | Hiển thị kênh đang bật dù đã tắt | Recheck on resume |
| Tự mở Settings mỗi lần thấy channel bị tắt | UX ép buộc | Chỉ mở theo nút user chọn |
| Lấy notify() thành công làm chứng cứ user đã thấy | Sai: DND/permission/channel/OEM | Chỉ coi notify là attempt |
| Không phân biệt notification ID và channel ID | Notification ghi đè/không update đúng | Channel theo mục đích; ID theo item/job |
| Dùng notification group thay channel | Không cho tắt từng loại trong Settings | Grouping và channel là hai lớp khác |
| Dùng ChannelGroup thay notification group | Shade không được gom như dự định | Dùng NotificationCompat grouping |
| Gửi một notification cho từng item đồng bộ | Spam, pin dày | Progress ở UI, báo khi cần |
| Mỗi retry network lại đẩy một notification | Gây phiền không mang giá trị | Debounce/dedupe, báo actionable error |
| Đồng bộ đã xong batch thì nói mọi note đều synced | Room có thể còn item mới | ACK/outbox là nguồn đúng |
| Nhắc lịch bằng WorkManager rồi hứa đúng 19:00 | Scheduler có thể trì hoãn | Chọn cơ chế timing phù hợp |
| Đồng bộ bị tắt notification thì ngừng sync | Nhầm hiển thị với nghiệp vụ | Tách quyền thông báo và sync policy |
| FCM tự tạo channel theo dữ liệu server | Sender điều khiển taxonomy | Mapping allowlist, tạo kênh trước |
| Lộ tên note/tài khoản trên lockscreen | Rò thông tin riêng tư | Generic content, visibility/private policy |
| PendingIntent thông báo cũ mở ghi chú A trong phiên B | Rò dữ liệu đa tài khoản | Revalidate account khi nhấn |
| Đổi locale nhưng tên channel vẫn sai/khó hiểu | Settings không đồng nhất ngôn ngữ | Đăng ký lại tên/mô tả hợp lệ |
| Chỉ test tạo channel mới mà bỏ user override | Nâng version có thể phá settings | Test user hạ importance, restart |
| Widget refresh tạo notification không cần thiết | Làm phiền không liên quan | Chỉ phát notification cho sự kiện hữu ích |

### Khi nào được phép thêm channel mới?

Một channel mới có thể hợp lý khi sản phẩm bổ sung **một loại sự kiện khác về mục đích và lựa chọn người dùng**. Ví dụ app sau này có **Nhắc deadline quan trọng** do user chủ động đặt, khác với **Ghi chú được chia sẻ** và **Trạng thái đồng bộ**. Quy trình thêm:

1. Viết mục đích theo ngôn ngữ người dùng.
2. Xác định vì sao channel hiện có không đủ để kiểm soát độc lập.
3. Chọn **importance ban đầu** và nội dung thông báo tương ứng.
4. Chọn ID ổn định, không trùng channel cũ.
5. Cập nhật registrar, mapping, tài nguyên tên/mô tả và tests.
6. Cân nhắc người dùng cũ: preference nào chuyển, cần giải thích điều gì, có gây notification bất ngờ không.
7. Không dùng migration này như cách **reset kênh cũ mà user đã tắt**.

## 25. Checklist nghiệm thu

### Taxonomy dễ hiểu

- [ ] Mỗi channel đại diện một loại sự kiện có ý nghĩa rõ với user.
- [ ] Người dùng có thể tắt sync notification mà vẫn nhận nhắc ghi chú.
- [ ] Không gom nhắc quan trọng và tin ít quan trọng vào kênh chung vô nghĩa.
- [ ] Không có tên channel kiểu Default, WorkManager, Push_v2 hoặc Marketing1 khi không minh bạch.
- [ ] Name và description ngắn, mô tả chính xác sự kiện và hành vi.
- [ ] Tên/mô tả có strings.xml/translation, xem được trong Settings ở locale mục tiêu.
- [ ] Importance ban đầu phù hợp, không HIGH cho mọi sự kiện.
- [ ] Có chính sách event nào **không gửi notification** để tránh spam.

### Đăng ký và phân tuyến

- [ ] Channel ID là hằng số ổn định, không chứa PII/ID của từng note.
- [ ] Registrar tạo kênh trước khi notification đầu được gửi trên API 26+.
- [ ] Đăng ký lặp idempotent và không reset user choices.
- [ ] Không tạo kênh từ thân Composable hay payload FCM không đáng tin.
- [ ] NotificationCompat.Builder luôn dùng channel đúng mục đích.
- [ ] Android <=25 có notification priority phù hợp.
- [ ] Không nhầm notification ID, notification group và channel group.
- [ ] Nếu thêm channel mới, có đánh giá migration/UX cho user hiện hữu.
- [ ] Nếu có FCM auto-display, channel được tạo đủ sớm và default/channel mapping đúng.

### Permission và Settings

- [ ] Manifest khai POST_NOTIFICATIONS nếu tính năng cần trên API áp dụng.
- [ ] Xin permission trên API 33+ đúng ngữ cảnh, không ép khi app vừa mở.
- [ ] Người dùng từ chối vẫn lưu/xem ghi chú và dùng widget khi phù hợp.
- [ ] Kiểm riêng app permission, app notification enabled, channel importance.
- [ ] Chặn notification không được phép mà không xóa dữ liệu nghiệp vụ.
- [ ] Người dùng có nút tự mở System Channel Settings hoặc fallback.
- [ ] Khi user tắt/hạ importance, app không tự bật lại/không đổi channel để né.
- [ ] StateFlow/Settings được refresh sau khi người dùng trở lại app.
- [ ] UI không hứa chuông/heads-up/ETA chính xác chỉ từ importance.

### Offline-first, quyền và privacy

- [ ] Room giữ trạng thái note/reminder/pending độc lập notification system.
- [ ] WorkManager chỉ báo thành công sau ACK đúng batch, không spam từng item/retry.
- [ ] User không opt-in sync success thì không phát notification kết quả.
- [ ] Scheduler cho reminder có semantics thời gian đúng use case, không hứa WorkManager chạy đúng phút.
- [ ] Notification content/PendingIntent không làm lộ dữ liệu tài khoản hoặc token.
- [ ] PendingIntent cũ sau logout được kiểm account/permission trước khi mở.
- [ ] FCM remote payload được validate, không quyết định arbitrary channel ID.
- [ ] Widget chỉ dùng channel nếu thực sự có notification hữu ích, không gắn chỉ vì refresh.
- [ ] Các notification có thể update/cancel theo notification ID ổn định và scope đúng.
- [ ] Privacy disclosure/retention phù hợp nếu notification có thể xuất hiện ở lockscreen.

### Kiểm thử

- [ ] Test trên thiết bị/emulator API 25, 26–32 và API 33+ khi sản phẩm hỗ trợ.
- [ ] Test channel tạo mới và đăng ký lặp, app restart và upgrade.
- [ ] Test user tự đổi importance rồi registrar chạy lại không ghi đè.
- [ ] Test channel disabled, app disabled và POST_NOTIFICATIONS denied độc lập.
- [ ] Test user quay về từ Settings và Compose hiển thị trạng thái mới.
- [ ] Test routing cho reminders, shared_notes và sync_status.
- [ ] Test WorkManager retries không phát notification từng attempt.
- [ ] Test FCM background/foreground và channel fallback phù hợp.
- [ ] Test account logout/switch, notification cũ và privacy.
- [ ] Test locale, cỡ chữ, TalkBack và khả năng hiểu channel names.
- [ ] Test notification group không làm thay đổi channel semantics.
- [ ] Test người dùng không nhận notification nhưng dữ liệu Room/WorkManager vẫn đúng.

## 26. Tổng kết

**Tạo kênh thông báo theo mục đích người dùng hiểu được** nghĩa là thiết kế **taxonomy thông báo như một lựa chọn có thể kiểm soát**, không phải chỉ chọn một string channelId để code biên dịch. Một ứng dụng ghi chú có thể bắt đầu bằng **Nhắc ghi chú**, **Ghi chú được chia sẻ** và **Trạng thái đồng bộ**. Mỗi channel có tên/mô tả rõ, ID bền vững, importance mặc định vừa phải và một nhóm sự kiện đúng nghĩa.

Trên **Android 8.0+**, NotificationChannel phải được tạo trước notification; app có thể đăng ký lại channel nhưng **không tự đổi hành vi đã khóa để ghi đè lựa chọn user**. Trên **Android 13+**, POST_NOTIFICATIONS bổ sung một lớp permission khác với channel settings; việc từ chối phải được xử lý mà không khóa các tính năng ghi chú cơ bản. Một màn hình Compose tốt phân biệt **app preference, quyền thông báo và trạng thái channel**, cho người dùng tự mở System Settings, không bắt họ qua nhiều prompt vô ích.

Với **Room + WorkManager**, sự thật nghiệp vụ là **lịch nhắc, outbox và server ACK**, không nằm trong notification shade. Đồng bộ nhiều ghi chú cần cập nhật tiến độ qua ViewModel/StateFlow và chỉ đẩy thông báo khi sự kiện thực sự mang lại giá trị. Widget hiển thị dữ liệu cũng không cần một channel riêng nếu không phát notification. Khi người dùng đổi tài khoản, đổi locale hoặc tắt riêng một channel, app phải giữ sự độc lập giữa **quyền xem dữ liệu, xử lý nền và quyền bị làm phiền**.

Câu hỏi tự kiểm cuối: **“Nếu tắt tên kênh này trong Settings, người dùng có hiểu chính xác loại thông tin nào sẽ không còn làm phiền mình không?”** Nếu không, hãy chỉnh lại mục đích, tên hoặc ranh giới giữa các kênh trước khi phát hành.

### Tài liệu tham khảo chính thức

- [Android Developers — Create and manage notification channels](https://developer.android.com/develop/ui/compose/notifications/channels)
- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/compose/notifications/notification-permission)
- [Android Developers — About notifications](https://developer.android.com/develop/ui/compose/notifications)
- [Android Developers — Create a notification](https://developer.android.com/develop/ui/compose/notifications/create-notification)
- [Android Developers — Notifications design guidance](https://developer.android.com/design/ui/mobile/guides/home-screen/notifications)
- [Android Developers — NotificationChannel API reference](https://developer.android.com/reference/android/app/NotificationChannel)
- [Android Developers — NotificationManager API reference](https://developer.android.com/reference/android/app/NotificationManager)
- [Android Developers — NotificationCompat.Builder API reference](https://developer.android.com/reference/androidx/core/app/NotificationCompat.Builder)
- [Android Developers — NotificationManagerCompat API reference](https://developer.android.com/reference/androidx/core/app/NotificationManagerCompat)
- [Android Developers — NotificationChannelGroup API reference](https://developer.android.com/reference/android/app/NotificationChannelGroup)
- [Android Developers — Notification settings and channel behaviors](https://developer.android.com/develop/ui/compose/notifications/channels)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Long-running workers](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running)
- [Android Developers — WorkManager observing work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/observe)
- [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting)
- [Android Developers — Notification permission behavior on Android 13](https://developer.android.com/develop/ui/compose/notifications/notification-permission)
- [Android Developers — Navigation Compose](https://developer.android.com/develop/ui/compose/navigation)
- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — App widgets](https://developer.android.com/develop/ui/views/appwidgets/overview)
- [Firebase — Receive messages in an Android app](https://firebase.google.com/docs/cloud-messaging/android/receive)
- [Firebase — Android message priority and notification channel](https://firebase.google.com/docs/cloud-messaging/android/message-priority)






