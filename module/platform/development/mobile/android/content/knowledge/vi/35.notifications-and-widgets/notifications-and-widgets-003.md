# Mở đúng ghi chú và tài khoản từ thông báo

Người học dùng ứng dụng ghi chú Android với hai tài khoản **A** và **B**. Họ nhận thông báo “Có cập nhật cho ghi chú N42” lúc đang ở tài khoản A, nhưng vài giờ sau đăng xuất A và đăng nhập B. Khi bấm thông báo cũ, ứng dụng **không được** tự mở `B/N42` chỉ vì `N42` trùng mã, và cũng không được tự hiển thị `A/N42` nếu quyền truy cập A chưa được xác minh. Trên thiết bị có nhiều thông báo, một `PendingIntent` thiết kế sai còn có thể khiến **cả hai thông báo cùng mở ghi chú được tạo sau cùng**.

Chủ đề **“Mở đúng ghi chú và tài khoản từ thông báo”**, thuộc chương **Thông báo và widget** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**, giải quyết đường đi từ một thao tác nhấn notification tới màn ghi chú được phép hiển thị. Các ví dụ dùng **Kotlin, Jetpack Compose, Navigation Compose, ViewModel/StateFlow, Room** và **WorkManager** trong ứng dụng có khả năng sử dụng offline.

Trọng tâm không phải “gọi navigate ngay khi nhận Intent”. Một thao tác mở đúng phải đồng thời bảo đảm:

1. Thông báo mang **đúng cặp `(accountId,noteId)`** và không bị một `PendingIntent` khác ghi đè.
2. `MainActivity` nhận intent trong cả **cold start** và **khi Activity đang tồn tại**.
3. App bootstrap trạng thái phiên và kiểm tra **tài khoản hiện có quyền**, không tin notification như token.
4. Tầng dữ liệu xác minh ghi chú tồn tại, thuộc tài khoản hợp lệ và chưa bị xóa hoặc thu hồi quyền.
5. Navigation đưa người dùng đến đúng màn, tạo back stack hợp lý và không hiển thị dữ liệu của account cũ trong giai đoạn chuyển trạng thái.
6. Nếu không đủ điều kiện mở, người học được chuyển sang **đăng nhập/chọn tài khoản/màn không có quyền**, thay vì mở sai ghi chú.

> **Quy tắc thiết kế:** Notification chỉ mang **ý định muốn mở một tài nguyên**, không mang **bằng chứng được phép truy cập** tài nguyên đó. Mọi lượt nhấn cần được giải quyết dựa trên phiên và dữ liệu **tại thời điểm nhấn**, không phải lúc thông báo được đăng.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

- Phân biệt notification ID/tag, `PendingIntent` request code, identity của underlying `Intent` và route của Navigation Compose.
- Hiểu tại sao **Intent extras không tham gia** phép so khớp `PendingIntent` theo cách nhiều người kỳ vọng.
- Tạo content intent **explicit**, ưu tiên `FLAG_IMMUTABLE` và đặt dữ liệu định danh tài nguyên đúng cách.
- Tạo nhiều thông báo song song cho các note/account khác nhau mà không ghi đè đích nhấn.
- Tiếp nhận notification tap từ `onCreate()` và `onNewIntent()`, không đánh rơi lượt nhấn sau process recreation.
- Phân tích target URI, kiểm tra dữ liệu đầu vào và chặn route không hợp lệ.
- Tách **đích được yêu cầu** khỏi **đích được phép mở** theo session, owner và quyền.
- Thiết kế auth-gated navigation: chờ bootstrap, đăng nhập lại đúng account, xử lý account mismatch hoặc offline.
- Truy vấn Room với khóa `(accountId,noteId)` và kiểm tra quyền server khi cần.
- Không gửi dữ liệu của A bằng credential của B trong một Worker tạo notification.
- Bảo đảm notification tap không phá trạng thái bản nháp đang sửa hoặc back stack của phiên khác.
- Đặt notification channel, xử lý quyền `POST_NOTIFICATIONS` và tình huống người dùng tắt thông báo.
- Kiểm thử cold/warm start, nhiều thông báo, logout/switch, revoke, xóa note, đồng bộ offline và hành vi Android 12+.
- Đánh giá các lỗi phổ biến, có bài tập độc lập, checklist và tài liệu Android chính thức.

## 2. Tình huống xuyên suốt

Giả sử máy có dữ liệu sau:

| Đối tượng | Thông tin | Nội dung dùng để phân biệt |
|---|---|---|
| Account A, note N42 | `A/N42` | “Coroutine và Flow” |
| Account A, note N43 | `A/N43` | “Room và DAO” |
| Account B, note N42 | `B/N42` | “WorkManager” |
| Notification thứ nhất | Nhắm đến `A/N42` | Người học nhấn sau khi app đóng |
| Notification thứ hai | Nhắm đến `B/N42` | ID note trùng, account khác |
| Outbox A | Có lệnh C101 chưa ACK | Không được gửi bằng token B |

**Giả định học tập:** phía backend có phân quyền account/note; `noteId` không nhất thiết duy nhất toàn hệ thống; Room giữ bản ghi theo cặp khóa; tài khoản có thể đăng xuất hoặc bị thu hồi quyền sau khi thông báo được đăng. Các ca kiểm thử ở cuối bài là **những trường hợp độc lập**, không cộng dồn các phản hồi của chúng thành một lần nhấn.

### 2.1. Thành công nghĩa là gì?

Người học nhấn notification cho `A/N42`:

- Nếu phiên hiện tại là **A hợp lệ**, mở chi tiết **A/N42**.
- Nếu phiên hiện tại là **B**, không mở **B/N42** dù noteId giống; hiển thị yêu cầu chọn/đăng nhập A hoặc chính sách chuyển account có xác nhận.
- Nếu **A đã bị thu hồi quyền**, không hiện nội dung A/N42; chuyển trạng thái xác thực/quyền phù hợp.
- Nếu **A hợp lệ nhưng N42 đã bị xóa**, báo “Ghi chú không còn tồn tại” hoặc điều hướng về danh sách A.
- Nếu app **offline**, chỉ được đọc bản local A/N42 khi chính sách offline của A cho phép; không khẳng định server đã xác minh quyền tại thời điểm đó.
- Nếu người học đang sửa bản nháp **B/N42**, notification A không được âm thầm thay nội dung draft B.

### 2.2. Không đồng nhất notification với dữ liệu note

Một notification là một **mục UI hệ thống** có `notificationTag`, `notificationId` và `contentIntent`. Ghi chú là một **tài nguyên nghiệp vụ** với `accountId`, `noteId` và quyền. WorkRequest là một **đơn vị công việc nền**. Chúng có identity khác nhau, không được dùng một mã bất kỳ thay thế cho tất cả.

## 3. Đường đi từ thao tác nhấn đến màn chi tiết

~~~mermaid
flowchart TD
    Post["Tạo notification cho A/N42"] --> PI["PendingIntent explicit, có identity riêng"]
    PI --> Tap["Người dùng nhấn"]
    Tap --> Main["MainActivity onCreate / onNewIntent"]
    Main --> Parse{"Parse target an toàn?"}
    Parse -->|Không| Fallback["Màn an toàn / bỏ target"]
    Parse -->|Có| Queue["Giữ pending target"]
    Queue --> Session{"Phiên đang ở trạng thái nào?"}
    Session -->|Checking| Wait["Chờ bootstrap phiên"] --> Session
    Session -->|B hoặc SignedOut| Switch["Yêu cầu xác thực/chọn A"]
    Session -->|A hợp lệ| Resolve["Repository tìm A/N42 và kiểm quyền"]
    Session -->|A offline-limited| Offline{"Offline policy cho phép cache A?"}
    Offline -->|Có| Resolve
    Offline -->|Không| Switch
    Resolve --> Found{"Đủ quyền và note còn tồn tại?"}
    Found -->|Có| Detail["Navigate A/N42"]
    Found -->|Không| Fallback
    Switch -->|Xác thực A thành công| Resolve
~~~

Phân biệt ba loại trạng thái: **Intent target** (người dùng muốn gì), **Session state** (tài khoản nào được phép dùng) và **Resource state** (note có tồn tại/được xem không). Không rút gọn ba lớp thành một cuộc gọi `navController.navigate("notes/$noteId")` ở Activity.

## 4. Những thứ tạo nên một PendingIntent

Thông báo thường dùng:

~~~kotlin
val pendingIntent = PendingIntent.getActivity(
    context,
    requestCode,
    intent,
    PendingIntent.FLAG_UPDATE_CURRENT or
        PendingIntent.FLAG_IMMUTABLE
)
~~~

Các phần cần hiểu:

| Thành phần | Vai trò |
|---|---|
| `Intent` | Mô tả action/component/data/categories và payload |
| `requestCode` | Một thành phần identity do ứng dụng chọn |
| `FLAG_IMMUTABLE` | Không cho bên nhận sửa nội dung qua fill-in intent |
| `FLAG_UPDATE_CURRENT` | Creator có thể cập nhật extras của PendingIntent **cùng identity** |
| `FLAG_CANCEL_CURRENT` | Hủy token tương đương cũ trước khi tạo token mới |
| `FLAG_ONE_SHOT` | Token chỉ được gửi một lần, không phù hợp mọi UX |
| `getActivity` | Tạo PendingIntent khởi chạy Activity khi được hệ thống kích hoạt |

**Lưu ý quan trọng:** `FLAG_IMMUTABLE` **không chặn creator dùng `FLAG_UPDATE_CURRENT`** để cập nhật một PendingIntent đã tồn tại. Hai flag này có vai trò khác nhau. Điều đó khiến yêu cầu identity riêng cho từng đích trở nên thiết yếu.

### 4.1. Tại sao extras là cái bẫy?

Ví dụ sai:

~~~kotlin
fun brokenNoteTap(
    context: Context,
    accountId: String,
    noteId: String
): PendingIntent {
    val intent = Intent(context, MainActivity::class.java).apply {
        putExtra("account_id", accountId)
        putExtra("note_id", noteId)
    }
    return PendingIntent.getActivity(
        context,
        0,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
}
~~~

Nếu gọi hàm cho `A/N42` rồi `B/N42`, các `Intent` chỉ khác **extras**, cùng component/action/data và requestCode=0. Android có thể coi chúng là **cùng PendingIntent identity**; `FLAG_UPDATE_CURRENT` cập nhật extras của token cũ, dẫn đến cả hai thông báo nhắm B/N42.

### 4.2. Quy tắc equality

`Intent.filterEquals()` so khớp các trường Intent như action, data, type, component, package và categories; **extras không dùng để phân biệt ở phép so khớp này**. PendingIntent identity còn phụ thuộc requestCode, loại thao tác (activity/broadcast/service), flags liên quan identity và một số ngữ cảnh hệ thống.

Không giả định hai `Intent` khác extras là hai token riêng. Một `PendingIntent` khác nhau cần identity khác thực sự: ví dụ **`Intent.data` riêng cho từng cặp `(accountId,noteId)`**, hoặc requestCode duy nhất do app quản lý.

### 4.3. Notification ID không giải quyết lỗi này

Hai notification có ID/tag khác nhau vẫn có thể gắn **cùng PendingIntent**. `NotificationManager.notify(tag,id,...)` quản lý mục hiển thị; `PendingIntent.getActivity(...)` quản lý token hành động. Phải xử lý cả hai identity.

## 5. Thiết kế URI identity ổn định cho mỗi cặp account/note

Một cách tách PendingIntent theo tài nguyên là dùng URI dữ liệu riêng:

~~~text
learnnotes://open/accounts/A/notes/N42
learnnotes://open/accounts/A/notes/N43
learnnotes://open/accounts/B/notes/N42
~~~

`A/N42` và `B/N42` khác nhau ở **URI data**, dù requestCode=0. Đây là deep link **nội bộ** của ví dụ, không phải một HTTP URL hay bằng chứng được phép đọc note.

Dùng `Uri.Builder` để tự encode từng segment thay vì nối chuỗi trực tiếp:

~~~kotlin
data class NoteTarget(
    val accountId: String,
    val noteId: String
)

fun noteTargetUri(target: NoteTarget): Uri =
    Uri.Builder()
        .scheme("learnnotes")
        .authority("open")
        .appendPath("accounts")
        .appendPath(target.accountId)
        .appendPath("notes")
        .appendPath(target.noteId)
        .build()
~~~

`appendPath` encode segment phù hợp; không thêm tiêu đề ghi chú hoặc access token vào URI vì URI có thể bị log/inspect ở các bề mặt khác. Dùng accountId/noteId là định danh tài nguyên, không phải credential.

### 5.1. Parse URI bằng pathSegments và kiểm tra cấu trúc

~~~kotlin
fun parseNoteTarget(uri: Uri?): NoteTarget? {
    if (uri == null) return null
    if (uri.scheme != "learnnotes") return null
    if (uri.authority != "open") return null

    val segments = uri.pathSegments
    if (segments.size != 4) return null
    if (segments[0] != "accounts") return null
    if (segments[2] != "notes") return null

    val accountId = segments[1]
    val noteId = segments[3]

    fun validId(value: String): Boolean =
        value.length in 1..128 &&
            value.all { it.isLetterOrDigit() || it == '_' || it == '-' }

    if (!validId(accountId) || !validId(noteId)) {
        return null
    }
    return NoteTarget(accountId, noteId)
}
~~~

Quy tắc `validId` là **giả định ví dụ**: backend thật có thể cấp UUID, số, dấu chấm hoặc ký tự khác. Thay bằng validation khớp contract ID thực tế, giới hạn chiều dài và **không dùng input chưa kiểm tra làm path/SQL/credential**.

### 5.2. URI là target, không phải lệnh tự chuyển tài khoản

Có thể parse `A/N42` ngay cả khi current session là B. Nhưng chỉ được **ghi nhận yêu cầu** chứ không đọc note A hoặc âm thầm chuyển current account. Tầng session sẽ quyết định người dùng cần đăng nhập/chọn A như thế nào.

### 5.3. URI có thể đến từ nguồn ngoài ứng dụng

Nếu `MainActivity` hoặc activity exported hỗ trợ deep link, intent có thể được ứng dụng khác gửi tới. Không tin `Uri` nội bộ chỉ vì scheme là `learnnotes`. Tất cả dữ liệu target phải qua validation và authorization; một URI hợp lệ về cú pháp vẫn có thể chỉ tới tài nguyên không có quyền.

## 6. Tạo PendingIntent cho đúng ghi chú

Một helper cụ thể:

~~~kotlin
fun pendingIntentForNote(
    context: Context,
    target: NoteTarget
): PendingIntent {
    val openIntent = Intent(
        context,
        MainActivity::class.java
    ).apply {
        action = Intent.ACTION_VIEW
        data = noteTargetUri(target)

        // Single-activity navigation: xử lý cả intent mới
        // khi MainActivity đã nằm trong task.
        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP)
        addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP)
    }

    return PendingIntent.getActivity(
        context,
        0,
        openIntent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
}
~~~

`Intent` là **explicit**, trỏ tới activity của app. Data URI riêng giúp `A/N42`, `A/N43` và `B/N42` không dùng chung identity dù requestCode=0. `FLAG_IMMUTABLE` bảo vệ token khỏi fill-in tùy ý bởi bên nhận.

**Giới hạn:** `CLEAR_TOP`/`SINGLE_TOP` tác động lên Activity/task, **không tự tạo back stack Navigation Compose**. App vẫn phải điều phối NavHost để đích ghi chú có đường Back hợp lý. Nếu kiến trúc dùng nhiều Activity, xem `TaskStackBuilder` và navigation parent; không sao chép flags trên mà bỏ qua thiết kế task của app.

### 6.1. Khi nào dùng requestCode khác nhau?

Dùng URI khác nhau đã đủ tạo identity khác trong ví dụ. Nếu không thể đặt identity vào URI, có thể dùng requestCode **duy nhất và bền vững** do app cấp cho từng notification/target. Đừng dùng hash 32-bit của một cặp ID như bảo đảm toán học không va chạm; nếu hệ thống cần tính duy nhất tuyệt đối, lưu bảng ánh xạ ID được cấp phát và kiểm tra collision.

### 6.2. Tại sao không dùng System.currentTimeMillis().toInt()?

Mã thời gian có thể trùng khi nhiều thông báo được đăng nhanh, tràn kiểu Int hoặc thay đổi mỗi lần cập nhật khiến app để lại PendingIntent cũ. Hãy dùng identity có ý nghĩa ổn định, không dùng timestamp ngẫu nhiên thay cho thiết kế khóa.

### 6.3. Khi một note được cập nhật nhiều lần

Nếu muốn cập nhật nội dung hiển thị của **cùng notification A/N42**, giữ cùng tag/id và cùng PendingIntent identity cho A/N42. Nếu muốn có lịch sử thông báo độc lập cho nhiều sự kiện trên cùng note, cần event ID riêng và chính sách hiển thị rõ; nhưng action mở vẫn phải được xác định không nhầm note/account.

## 7. Notification tag/id, channel và contentIntent

Trước tiên tạo notification channel trên Android 8.0+:

~~~kotlin
const val NOTES_CHANNEL_ID = "note_updates"

fun createNotesChannel(context: Context) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        val manager = context.getSystemService(
            NotificationManager::class.java
        )
        val channel = NotificationChannel(
            NOTES_CHANNEL_ID,
            "Cập nhật ghi chú",
            NotificationManager.IMPORTANCE_DEFAULT
        ).apply {
            description = "Thông báo về ghi chú học tập"
        }
        manager.createNotificationChannel(channel)
    }
}
~~~

Channel ID ổn định và người dùng có thể đổi mức quan trọng trong Settings. Không dựa vào việc tự đặt lại channel importance để vượt lựa chọn của người dùng.

### 7.1. Đăng thông báo với tag riêng cho account/note

~~~kotlin
fun postNoteNotification(
    context: Context,
    target: NoteTarget
) {
    createNotesChannel(context)

    val notification = NotificationCompat.Builder(
        context,
        NOTES_CHANNEL_ID
    )
        .setSmallIcon(R.drawable.ic_stat_note)
        .setContentTitle("Có cập nhật ghi chú")
        .setContentText("Nhấn để xem khi bạn có quyền truy cập")
        .setContentIntent(
            pendingIntentForNote(context, target)
        )
        .setAutoCancel(true)
        .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
        .build()

    val tag = "note:${target.accountId}:${target.noteId}"

    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) != PackageManager.PERMISSION_GRANTED
    ) {
        return
    }

    val manager = NotificationManagerCompat.from(context)
    if (!manager.areNotificationsEnabled()) return

    manager.notify(tag, 1, notification)
}
~~~

Đây là **snippet lược giản**: khai báo icon riêng `R.drawable.ic_stat_note`, Manifest permission, imports AndroidX/Android tương ứng, xử lý `SecurityException` nếu permission thay đổi giữa lúc kiểm tra và notify, kiểm tra channel bị tắt nếu UX cần. Để bảo đảm tag không va chạm, dùng định dạng ID không chứa dấu phân cách theo contract, hoặc encode các segment; trong ví dụ IDs bị giới hạn ký tự nên dấu `:` không được dùng.

### 7.2. Ba identity tách biệt

| Identity | Ví dụ | Dùng để |
|---|---|---|
| Note key | `(A,N42)` | Đọc Room/backend chính xác |
| Notification key | `tag="note:A:N42", id=1` | Đăng/cập nhật/hủy đúng notification |
| PendingIntent key | `data=learnnotes://open/accounts/A/notes/N42` | Hệ thống mở đúng target khi nhấn |

Nếu chỉ dùng `notificationId=42` trên mọi account, `notify(42)` có thể thay thế notification đang hiển thị; nếu chỉ thay notification ID mà PendingIntent vẫn trùng, bug click target vẫn còn. Cần giải quyết cả hai.

### 7.3. Không để nội dung riêng tư trên lock screen theo mặc định

Thông báo có thể xuất hiện khi thiết bị bị khóa hoặc trước khi người dùng mở app. Với ghi chú riêng tư, ưu tiên title/text chung, cấu hình visibility phù hợp và cân nhắc `setPublicVersion` nếu muốn hiển thị bản rút gọn trên màn hình khóa. `VISIBILITY_PRIVATE` không phải cơ chế xác thực khi người học nhấn: app vẫn cần kiểm tra session khi mở.

## 8. Android 13+ và quyền đăng thông báo

Với những thông báo thông thường không thuộc ngoại lệ, Android 13 (API 33)+ áp dụng runtime permission `POST_NOTIFICATIONS`. Manifest cần:

~~~xml
<uses-permission
    android:name="android.permission.POST_NOTIFICATIONS" />
~~~

Trên Compose, xin khi phù hợp ngữ cảnh người học:

~~~kotlin
@Composable
fun EnableNoteNotificationsButton() {
    val context = LocalContext.current

    val permissionLauncher =
        rememberLauncherForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            // Cập nhật UX tùy lựa chọn của user.
        }

    Button(
        onClick = {
            if (Build.VERSION.SDK_INT >=
                Build.VERSION_CODES.TIRAMISU
            ) {
                permissionLauncher.launch(
                    Manifest.permission.POST_NOTIFICATIONS
                )
            }
        }
    ) {
        Text("Cho phép thông báo ghi chú")
    }
}
~~~

Đây là ví dụ minh họa; ứng dụng thật nên kiểm tra quyền hiện tại trước khi xin, và cung cấp phương án xem cập nhật trong app nếu người dùng từ chối. Trên Android thấp hơn 13 không xin runtime permission này.

### 8.1. Quyền thông báo khác quyền xem ghi chú

Người dùng từ chối `POST_NOTIFICATIONS` không làm họ mất quyền đọc/sửa note trong Room hoặc quyền sync backend. Không dùng việc `notify()` không hiển thị làm điều kiện xóa một sự kiện ghi chú.

### 8.2. Channel có thể bị tắt dù app permission còn

Người dùng có thể tắt channel “Cập nhật ghi chú” trong Settings. Tôn trọng lựa chọn; không lén chuyển sự kiện sang channel khác chỉ để hiện bằng được. Tầng dữ liệu vẫn nên lưu trạng thái cập nhật nếu đó là nghiệp vụ phải xem được.

## 9. Android 12+: tránh notification trampoline

Một anti-pattern cũ:

~~~text
Notification tap
  -> BroadcastReceiver
  -> receiver gọi startActivity(MainActivity)
  -> mở ghi chú
~~~

Với app target Android 12 (API 31)+, hệ thống hạn chế **notification trampolines**: broadcast receiver/service được chạy bởi tap không nên rồi tự khởi chạy Activity; hệ thống có thể chặn.

Cách khuyến nghị trong bài là đặt `PendingIntent.getActivity()` **trực tiếp** vào `NotificationCompat.Builder.setContentIntent()` để mở Activity người dùng cần thấy. Nếu có nút hành động không mở UI như “Đánh dấu đã đọc”, receiver/worker vẫn cần tuân theo cơ chế background và quyền của thao tác đó; không dùng receiver làm trampoline để mở một Activity.

### 9.1. Tránh PendingIntent implicit mutable

Một PendingIntent mutable với Intent implicit có thể bị thay đổi/khai thác tùy tình huống. Với hành động đơn giản **mở chi tiết note**, dùng Intent explicit và `FLAG_IMMUTABLE`; chỉ xem xét mutable khi tính năng thật sự cần điền dữ liệu lúc gửi (ví dụ inline reply) và đã đánh giá bảo mật.

### 9.2. Không tự mở Activity khi notification vừa được tạo

Đăng thông báo không phải yêu cầu tự kéo app lên foreground. Chỉ chuyển màn khi người dùng **nhấn** hoặc khi sản phẩm có một cơ chế đặc biệt được Android cho phép; tránh trải nghiệm bất ngờ và vi phạm quy tắc mở Activity nền.

## 10. Khởi động MainActivity từ notification: hai đường vào

Thông báo có thể được nhấn khi:

- App **đã bị đóng và process không còn** → `MainActivity.onCreate(intent)`.
- App vẫn chạy, Activity đã tồn tại trong task → có thể có `onNewIntent(intent)` tùy launchMode và flags.
- Activity được tạo lại do thay đổi cấu hình/process recreation → code phải phục hồi trạng thái theo persistence.
- Người học nhấn **hai notification liên tiếp** → không được mất target thứ hai hoặc tự điều hướng qua lại bất thường.

Một mẫu Activity:

~~~kotlin
class MainActivity : ComponentActivity() {
    private val appViewModel: AppViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        if (savedInstanceState == null) {
            acceptNotificationIntent(intent)
        }

        setContent {
            AppRoot(viewModel = appViewModel)
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        acceptNotificationIntent(intent)
    }

    private fun acceptNotificationIntent(intent: Intent?) {
        val incoming = intent ?: return
        if (incoming.action != Intent.ACTION_VIEW) return

        val target = parseNoteTarget(incoming.data)
            ?: return

        appViewModel.onNoteOpenRequested(target)
    }
}
~~~

Ở đây `AppViewModel` và `AppRoot` là lớp/Composable ứng dụng tự triển khai. **`savedInstanceState == null` là một lựa chọn chống xử lý lặp thông thường**, không phải cách duy nhất: khi Activity được restore, ViewModel/`SavedStateHandle` hoặc coordinator phải phục hồi target chưa xử lý một cách nhất quán; nếu không lưu pending target, việc bỏ qua initial intent lúc restore có thể đánh rơi lượt nhấn. Thiết kế đầy đủ sẽ ở các mục sau.

### 10.1. Vì sao gọi setIntent?

Khi Activity nhận `onNewIntent()`, `setIntent(intent)` cập nhật Intent được trả bởi `getIntent()` về sau. Nhưng đây **không** là cơ chế giữ quyền: SessionRepository vẫn phải xác minh tài khoản trước khi mở note.

### 10.2. Không gọi navigate trước khi NavHost sẵn sàng

Ở `onCreate()`, `NavController` của Compose có thể chưa được tạo. Dùng `AppViewModel.onNoteOpenRequested(target)` để ghi yêu cầu, sau đó UI điều phối khi session/nav đã sẵn sàng. Tránh giữ một NavController static hoặc gọi navigate trực tiếp từ notification builder ở Worker.

### 10.3. Chống xử lý duplicate intent

Khi `onNewIntent()` được gọi hoặc Activity recreate, cùng Intent có thể được xử lý hơn một lần tùy đường lifecycle. Trạng thái pending request cần ID/sự kiện tiêu thụ rõ, và navigation nên idempotent với cùng target; đừng tạo vô hạn nhiều màn N42 chồng lên nhau.

## 11. Pending target không phải state đăng nhập

Dữ liệu nhận từ notification có thể lưu như:

~~~kotlin
data class PendingNoteOpen(
    val requestId: Long,
    val target: NoteTarget
)

sealed interface SessionUiState {
    data object Checking : SessionUiState
    data class Authenticated(
        val accountId: String
    ) : SessionUiState
    data class OfflineLimited(
        val accountId: String
    ) : SessionUiState
    data object SignedOut : SessionUiState
    data class ReauthenticationRequired(
        val accountId: String?
    ) : SessionUiState
}
~~~

`PendingNoteOpen` nói “muốn xem `A/N42`”; `SessionUiState` nói “hiện có thể hành động với account nào”. Một `pending target` không được phép chuyển `Authenticated(B)` thành `Authenticated(A)` mà không có quy trình xác thực/chuyển account.

### 11.1. Authenticated không đồng nghĩa mọi note đều được phép xem

Ngay cả khi session hợp lệ của A, server có thể đã xóa N42 hoặc thu hồi quyền trên N42. Phải kiểm tra resource-level authorization ở repository/server; không chỉ so sánh accountId rồi đọc mọi row.

### 11.2. OfflineLimited phải có policy rõ ràng

Khi mạng không sẵn, app có thể cho phép xem **bản cache của đúng account** theo chính sách offline. Nhưng đó là quyền offline do ứng dụng định nghĩa, **không phải** bằng chứng máy chủ hiện đang cho phép. Nếu dữ liệu nhạy cảm cần online validation, màn phải giữ chặn/xác thực thay vì tự mở local note.

### 11.3. Tài khoản khác hiện hoạt động

Nếu notification target A, session hiện tại B, UX nên:

1. Giữ pending target A/N42 tạm thời.
2. Thông báo cần chuyển sang A hoặc đăng nhập A.
3. Người học chọn hành động chuyển account phù hợp.
4. Chờ `SessionRepository` xác nhận A, hủy protected graph B theo policy.
5. Kiểm tra tồn tại và quyền note A/N42 rồi điều hướng.
6. Nếu người học hủy, loại pending target hoặc giữ theo quy tắc sản phẩm, không tự mở B/N42.

## 12. Room phải tìm ghi chú bằng cặp (accountId,noteId)

Giả sử Room có:

~~~kotlin
@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val content: String,
    val remoteRevision: Long?,
    val pendingSync: Boolean
)

@Dao
interface NotesDao {
    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId " +
        "AND noteId = :noteId LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?
}
~~~

Một query sai:

~~~kotlin
@Query("SELECT * FROM notes WHERE noteId = :noteId LIMIT 1")
suspend fun findByIdOnly(noteId: String): NoteEntity?
~~~

Nếu A/N42 và B/N42 cùng tồn tại, query này có thể trả nhầm account. Không tự giải quyết bằng cách “lấy bản ghi đầu tiên”. ID note không phải ID toàn cục trừ khi contract backend quy định rõ.

### 12.1. Repository kiểm quyền trước khi tải dữ liệu

~~~kotlin
sealed interface NoteOpenResult {
    data class Ready(
        val accountId: String,
        val noteId: String
    ) : NoteOpenResult

    data object RequiresAccountSwitch : NoteOpenResult
    data object RequiresSignIn : NoteOpenResult
    data object NotFound : NoteOpenResult
    data object AccessDenied : NoteOpenResult
    data object OfflineNotPermitted : NoteOpenResult
}
~~~

`Ready` không nhất thiết trả toàn bộ note trong event điều hướng. Màn detail có thể đọc `Flow` đúng cặp key từ Room và cập nhật khi sync. Để tránh race lúc account switch, root UI và detail ViewModel phải cùng scope/account guard, không chỉ check một lần rồi tin mãi.

### 12.2. Không tin notification title/content làm dữ liệu note

Notification có thể mang tiêu đề cũ hoặc chuỗi rút gọn do server gửi. Khi mở detail, dùng Room/repository làm nguồn dữ liệu, không render `notification.extras["noteContent"]` như nội dung đáng tin của một note private.

### 12.3. Authorization có thể thay đổi sau khi post

Nếu N42 bị thu hồi quyền sau khi thông báo đã xuất hiện, nhấn thông báo không được vượt qua server check. Để làm việc offline, phải có chính sách cache/access phù hợp; không lấy “từng có notification” làm bằng chứng quyền truy cập còn tồn tại.

## 13. Kiểm tra trước khi điều hướng

Một resolver có thể được mô hình hóa như sau:

~~~kotlin
interface NoteOpeningRepository {
    suspend fun resolveOpen(
        target: NoteTarget,
        session: SessionUiState
    ): NoteOpenResult
}

class DefaultNoteOpeningRepository(
    private val dao: NotesDao
) : NoteOpeningRepository {
    override suspend fun resolveOpen(
        target: NoteTarget,
        session: SessionUiState
    ): NoteOpenResult {
        val owner = when (session) {
            is SessionUiState.Authenticated ->
                session.accountId

            is SessionUiState.OfflineLimited ->
                session.accountId

            SessionUiState.Checking,
            SessionUiState.SignedOut,
            is SessionUiState.ReauthenticationRequired ->
                return NoteOpenResult.RequiresSignIn
        }

        if (owner != target.accountId) {
            return NoteOpenResult.RequiresAccountSwitch
        }

        val note = dao.find(owner, target.noteId)
            ?: return NoteOpenResult.NotFound

        return NoteOpenResult.Ready(
            note.accountId,
            note.noteId
        )
    }
}
~~~

**Đây là ví dụ rút gọn về owner và local presence**, chưa có kiểm tra quyền remote và policy OfflineLimited. Trong ứng dụng thực, nhánh Authenticated phải tra quyền tài nguyên khi cần; nhánh OfflineLimited phải kiểm tra local-access policy và không tự đánh dấu Ready nếu policy cấm offline. Nếu note không có trong Room nhưng tồn tại trên server, repository có thể fetch theo quyền và sau đó cập nhật cache, thay vì kết luận NotFound ngay. Dùng `sealed result` để diễn tả rõ các khả năng.

### 13.1. Không fetch note của A bằng token B

Khi `owner != target.accountId`, không gọi endpoint A/N42 bằng token B chỉ để “xem server có cho không”. Chặn ở session layer trước, rồi chỉ gọi request với credential đúng owner khi đã xác thực/chuyển account hợp lệ. Backend luôn phải kiểm tra quyền độc lập.

### 13.2. UI không nên giữ full note trong pending request

Pending request chỉ cần `accountId` và `noteId`. Không giữ title, body, token hoặc attachment của note riêng tư trong Intent/NavArgs/SavedStateHandle để vượt qua thời gian Checking. Giữ dữ liệu ở Room/repository theo scope.

### 13.3. Nếu server có quyền nhưng Room chưa cache

Repository có thể tải từ backend khi online và authorized, sau đó navigate đến detail. Nếu offline và note chưa có cache, hiển thị “Không thể tải ghi chú khi ngoại tuyến” thay vì tự suy ra note không tồn tại trên server.

## 14. Giữ yêu cầu mở cho đến khi phiên và NavHost sẵn sàng

Nếu `MainActivity.onCreate()` gọi `navController.navigate()` quá sớm, Navigation Compose có thể chưa tạo graph. Nếu gọi khi SessionRepository còn Checking, ứng dụng có thể hiển thị dữ liệu riêng tư trước khi xác minh. Vì vậy, lưu **đích người dùng muốn mở** như một yêu cầu tạm, sau đó giải quyết khi session và UI sẵn sàng.

~~~kotlin
data class PendingNoteOpen(
    val requestId: Long,
    val target: NoteTarget
)

class PendingOpenStore(
    private val savedState: SavedStateHandle
) {
    private fun restored(): PendingNoteOpen? {
        val account = savedState.get<String>("pending_account")
        val note = savedState.get<String>("pending_note")
        val id = savedState.get<Long>("pending_id")
        return if (
            account != null && note != null && id != null
        ) PendingNoteOpen(id, NoteTarget(account, note))
        else null
    }

    private val _pending =
        MutableStateFlow(restored())

    val pending: StateFlow<PendingNoteOpen?> =
        _pending.asStateFlow()

    fun accept(target: NoteTarget) {
        val id = (
            savedState.get<Long>("open_counter") ?: 0L
        ) + 1L

        savedState["open_counter"] = id
        savedState["pending_account"] = target.accountId
        savedState["pending_note"] = target.noteId
        savedState["pending_id"] = id
        _pending.value = PendingNoteOpen(id, target)
    }

    fun consumeIfCurrent(id: Long) {
        if (_pending.value?.requestId != id) return
        savedState.remove<String>("pending_account")
        savedState.remove<String>("pending_note")
        savedState.remove<Long>("pending_id")
        _pending.value = null
    }
}
~~~

Đây là ví dụ **state holder** để hiểu nguyên tắc, không phải class Android tự cung cấp. `SavedStateHandle` phù hợp với UI state nhỏ trong những đường khôi phục nhất định; nó **không** là inbox bền vững cho mọi trường hợp force-stop, reboot hoặc task removal. Nhiều khóa riêng trong SavedStateHandle cũng không tạo một transaction nguyên tử; nếu cần phục hồi nghiêm ngặt, dùng một record nhỏ có ID/TTL trong Room hoặc kiểu state được lưu nhất quán.

### 14.1. Pending target không phải quyền truy cập

Khi có pending A/N42, session vẫn có thể là B, SignedOut hoặc Checking. Không chuyển account sang A chỉ vì `Intent.data` chứa A; phải qua xác thực/chọn account theo policy.

### 14.2. Nhấn nhiều thông báo trong khi Checking

Mẫu trên áp dụng chính sách **last tap wins**: request sau thay request trước. Nếu yêu cầu xử lý mọi tap, hãy thiết kế queue và acknowledgment rõ ràng. Một `SharedFlow(replay=0)` không có consumer ở cold start có thể làm mất event, nên đừng dùng nó làm nguồn sự thật duy nhất.

### 14.3. Khi nào tiêu thụ yêu cầu?

Chỉ consume sau khi đã điều hướng thành công hoặc người học chủ động hủy/nhận lỗi cuối cùng. Nếu A cần đăng nhập, giữ pending target A/N42 qua màn đăng nhập. Nếu user hủy hoặc login B thay vì A, không âm thầm mở B/N42.

## 15. Điều phối Navigation Compose sau khi kiểm tra phiên

Repository nên chuyển target sang kết quả có kiểu, ViewModel thành **hiệu ứng điều hướng**, còn Composable gọi NavController khi graph đã sẵn sàng.

~~~kotlin
sealed interface OpenEffect {
    data class ShowNote(
        val requestId: Long,
        val target: NoteTarget
    ) : OpenEffect

    data class RequireAccount(
        val requestId: Long,
        val accountId: String
    ) : OpenEffect

    data class Unavailable(
        val requestId: Long
    ) : OpenEffect
}

fun toOpenEffect(
    request: PendingNoteOpen,
    result: NoteOpenResult
): OpenEffect = when (result) {
    is NoteOpenResult.Ready ->
        OpenEffect.ShowNote(
            request.requestId,
            NoteTarget(result.accountId, result.noteId)
        )

    NoteOpenResult.RequiresSignIn,
    NoteOpenResult.RequiresAccountSwitch ->
        OpenEffect.RequireAccount(
            request.requestId,
            request.target.accountId
        )

    NoteOpenResult.NotFound,
    NoteOpenResult.AccessDenied,
    NoteOpenResult.OfflineNotPermitted ->
        OpenEffect.Unavailable(request.requestId)
}
~~~

**Không phát hiệu ứng khi session Checking.** Chờ SessionRepository hoàn thành bootstrap/refresh. Trước khi phát ShowNote, resolver phải xác minh owner, quyền tài nguyên và policy offline; không chỉ so khớp accountId rồi gọi navigate.

### 15.1. Route chỉ chứa khóa nhỏ

~~~kotlin
fun noteDetailRoute(target: NoteTarget): String =
    "accounts/${Uri.encode(target.accountId)}" +
    "/notes/${Uri.encode(target.noteId)}"
~~~

Ví dụ NavHost:

~~~kotlin
NavHost(
    navController = navController,
    startDestination = "home"
) {
    composable("home") {
        HomeRoute()
    }

    composable(
        "accounts/{accountId}/notes/{noteId}"
    ) { entry ->
        val accountId =
            entry.arguments?.getString("accountId")
                ?: return@composable

        val noteId =
            entry.arguments?.getString("noteId")
                ?: return@composable

        NoteDetailRoute(
            accountId = accountId,
            noteId = noteId
        )
    }
}
~~~

Các screen do ứng dụng tự định nghĩa; cần imports Compose, Navigation và URI tương ứng. Nếu ID thực tế có định dạng khác, cần encode/decode/validation theo contract. Màn detail vẫn phải đối chiếu session/owner với route parameters, vì route cũng là input có thể bị giả mạo khi dùng external deep links.

### 15.2. Không chuyển NoteEntity hay token trong route

Title và body có thể dài, riêng tư và stale sau đồng bộ. Route/Intent chỉ cần accountId và noteId; màn chi tiết đọc qua Room/Repository. Không truyền access token, refresh token hoặc toàn bộ note vào Navigation arguments hay SavedStateHandle.

### 15.3. Thu thập hiệu ứng khi graph đã tồn tại

~~~kotlin
@Composable
fun ObserveNoteOpenEffects(
    viewModel: AppViewModel,
    navController: NavHostController
) {
    LaunchedEffect(viewModel, navController) {
        viewModel.openEffects.collect { effect ->
            when (effect) {
                is OpenEffect.ShowNote -> {
                    navController.navigate(
                        noteDetailRoute(effect.target)
                    ) {
                        launchSingleTop = true
                    }

                    viewModel.acknowledgeOpen(
                        effect.requestId
                    )
                }

                is OpenEffect.RequireAccount -> {
                    viewModel.showAccountGate(
                        effect.accountId
                    )
                }

                is OpenEffect.Unavailable -> {
                    viewModel.showUnavailableMessage()
                    viewModel.acknowledgeOpen(
                        effect.requestId
                    )
                }
            }
        }
    }
}
~~~

`AppViewModel.openEffects`, `acknowledgeOpen`, `showAccountGate` và `showUnavailableMessage` là API **minh họa cần triển khai**. Nếu dùng Channel/SharedFlow, cần bảo đảm effect không mất trước khi subscriber xuất hiện; giữ pending target tới khi có ack. `launchSingleTop` tránh đẩy lại một đích đã ở trên cùng, nhưng không tự xóa mọi duplicate ở sâu trong back stack.

### 15.4. Không navigate mỗi lần recomposition

Một `LaunchedEffect` có key thay đổi liên tục hoặc callback render tự gọi navigate có thể tạo hàng loạt màn N42. Mỗi tap cần ID rõ, kết quả resolve chỉ phát hiệu ứng khi đã có thay đổi có ý nghĩa, và consume request có chủ đích.

## 16. Cold start, warm start và process death

| Trường hợp | Đường nhận có thể xảy ra | Xử lý |
|---|---|---|
| Không còn process, user tap | `onCreate(intent)` | Parse rồi bootstrap session |
| MainActivity đã tồn tại, singleTop hợp lệ | `onNewIntent(intent)` | Nhận target mới |
| Activity recreation | `onCreate(savedInstanceState)` | Restore pending có kiểm soát |
| Process bị hệ thống kill | Activity/VM mới | Đọc session từ persistence, check lại quyền |
| Force-stop/task removal | Saved state có thể không còn | Tap mới phải tự mang URI đủ parse |
| Hai lượt tap liên tiếp | Hai Intent target | Không trộn account/note |

### 16.1. onNewIntent không được bảo đảm trong mọi task state

Nếu Android tạo Activity mới, `onNewIntent()` không chạy trên instance trước. Vì vậy bắt buộc hỗ trợ cả `onCreate` và `onNewIntent`. `setIntent(intent)` trong onNewIntent cập nhật dữ liệu từ `getIntent`, không cấp thêm quyền cho note.

### 16.2. Khi onCreate có savedInstanceState

Ví dụ mục 10 bỏ qua xử lý initial intent lúc savedInstanceState khác null. Điều đó chỉ hợp lệ nếu pending target đã được giữ/phục hồi ở nơi khác; nếu chưa có, bạn có thể làm mất lượt nhấn sau process recreation. Phải thiết kế Activity và state holder nhất quán, tránh **vừa xử lý lặp vừa đánh rơi**.

### 16.3. Không render Home cũ trong khi Checking

Một token lưu hôm qua có thể đã hết hạn/bị thu hồi. Root UI nên bắt đầu Checking, không dựng màn riêng tư từ Boolean isLoggedIn. Notification chỉ yêu cầu A/N42; nó không chứng minh session A còn được phép dùng.

## 17. Back stack khi mở từ notification

Thông thường, sau mở A/N42 từ notification, nút Back nên trở lại danh sách/home **đúng tài khoản A** nếu còn quyền. Không nên quay về B/N42 hoặc đột ngột xóa bản nháp B đang sửa.

### 17.1. Ứng dụng một Activity

Trong Jetpack Compose, `MainActivity` có thể chứa `NavHost` với startDestination `home`. Khi session hợp lệ, coordinator điều hướng từ home đến `accounts/A/notes/N42`. Android flags `CLEAR_TOP` và `SINGLE_TOP` **không tự tạo Navigation Compose back stack**; cấu trúc graph và cách pop phải được thiết kế.

### 17.2. Dự án legacy có nhiều Activity

Một phương án khác dùng `TaskStackBuilder`:

~~~kotlin
val detailIntent = Intent(
    context,
    NoteDetailActivity::class.java
).apply {
    action = Intent.ACTION_VIEW
    data = noteTargetUri(target)
}

val pending = TaskStackBuilder.create(context)
    .addNextIntentWithParentStack(detailIntent)
    .getPendingIntent(
        0,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
~~~

Đây là **phương án thay thế** single-activity MainActivity, cần khai báo parent activity đúng trong Manifest. `NoteDetailActivity` vẫn kiểm quyền theo session. Không trộn lẫn hai flow mà không có chiến lược thống nhất.

### 17.3. Không dùng CLEAR_TASK bừa

`FLAG_ACTIVITY_NEW_TASK or FLAG_ACTIVITY_CLEAR_TASK` có thể xóa task và bản nháp đang mở. Phân biệt regular activity với special notification-only activity; chọn flags theo kỳ vọng Back/Recents và cách app lưu nội dung cục bộ.

### 17.4. Logout phải hủy protected graph cũ

Sau logout A, Back không được phục hồi A/N42. Root app nên thay graph/scope theo session epoch hoặc pop protected destinations, không chỉ hiển thị dialog che nội dung cũ.

## 18. Tài khoản B đang hoạt động nhưng notification nhắm A

Người học đang sửa **B/N42**, nhấn notification **A/N42**:

1. Lưu pending target A/N42; không query B/N42 chỉ vì noteId giống.
2. Hiển thị yêu cầu chuyển/đăng nhập A; không tự chuyển.
3. Bảo vệ bản nháp B theo chính sách lưu cục bộ trước khi đổi graph.
4. SessionRepository xác thực account A, tăng session epoch.
5. Loại protected graph B; repository kiểm quyền và tìm A/N42.
6. Chỉ sau đó phát ShowNote cho A/N42.
7. Nếu user hủy hoặc login B, không biến A/N42 thành B/N42.

### 18.1. AccountId không phải token

Thông báo có `accountId=A` không cho phép app giả định người đang dùng thiết bị có quyền A. Access/refresh token không được mang trong URI/extras; chúng có thể hết hạn, bị thu hồi hoặc rò qua log. Backend luôn kiểm tra quyền note theo principal.

### 18.2. Bảo vệ draft ở account hiện tại

Nếu B/N42 đang có thay đổi chưa commit, một account switch đột ngột có thể mất nội dung. Cần policy lưu draft B vào Room hoặc cho user xác nhận trước khi đổi; không sao chép nội dung B sang A/N42 để “khôi phục trạng thái”.

### 18.3. Session epoch chống phản hồi cũ

Nếu fetch A/N42 bắt đầu ở epoch=5, rồi B trở lại ở epoch=6 trước khi response đến, không dùng response A để ghi UiState của B hoặc navigate A. Check owner/epoch khi commit state. ACK nghiệp vụ của A có thể cập nhật outbox A nếu hợp lệ, nhưng không phục hồi phiên A.

## 19. Phiên hết hạn, bị thu hồi hoặc tài nguyên không còn quyền

| Tình huống khi nhấn | Hành động |
|---|---|
| Access token A hết hạn; refresh hợp lệ | Refresh A, kiểm quyền note rồi mở |
| Refresh token A bị server revoke | ReauthenticationRequired(A), không mở note sai quyền |
| API trả 403 cho N42 | Báo thiếu quyền note, không nhất thiết logout A |
| Máy offline | Trạng thái chưa xác minh; theo offline access policy |
| A đã logout local | Yêu cầu login A hoặc chuyển account có xác nhận |
| B đang active | Không mở B/N42; yêu cầu account A |
| Note N42 đã xóa | Báo không còn tài liệu hoặc về danh sách A |

### 19.1. Không coi timeout là server revoke

`IOException` của refresh API không chứng minh session đã bị thu hồi. Không tự xóa Room/cache/draft chỉ vì một request thất bại tạm. Nếu offline được phép, hiển thị dữ liệu A đã lưu với nhãn chưa xác minh online; nếu policy cấm, giữ màn yêu cầu kết nối.

### 19.2. Phân biệt 401 và 403

401 thường liên quan credential và có thể kích hoạt refresh một cách có giới hạn; 403 có thể là thiếu quyền trên tài nguyên. Diễn giải theo hợp đồng API, không làm “mọi lỗi HTTP → logout”.

### 19.3. Notification cũ có thể còn trên màn khóa

Hủy notification A khi logout có ích cho UX/privacy, nhưng không thay kiểm quyền lúc nhấn: có thể có race giữa thao tác tap và cancellation.

## 20. Ghi chú bị xóa, chuyển không gian hoặc mất quyền

Một thông báo A/N43 được đăng lúc ghi chú còn tồn tại. Trước khi người dùng nhấn, note có thể đã bị xóa từ thiết bị khác, bị chuyển sang workspace khác hoặc bị thu hồi quyền cộng tác.

~~~kotlin
sealed interface NoteAvailability {
    data class Available(
        val accountId: String,
        val noteId: String
    ) : NoteAvailability

    data object Deleted : NoteAvailability
    data object Forbidden : NoteAvailability
    data object OfflineUnknown : NoteAvailability
    data object NotCached : NoteAvailability
}
~~~

Repository cần phân biệt **không có trong Room** với **không tồn tại trên server**. Khi offline mà không có cache, không được khẳng định NotFound từ backend. Khi biết note đã bị xóa hoặc không có quyền, hiển thị màn an toàn của A hoặc lỗi phù hợp; **không chọn B/N43 hoặc một noteId tương tự** làm fallback.

### 20.1. Nội dung notification có thể cũ

Tiêu đề/tóm tắt ghi chú trong notification có thể đã lỗi thời. Detail phải đọc dữ liệu thật từ Room/repository theo quyền, không dùng `notification.extras["body"]` làm nguồn hiển thị chính.

### 20.2. Local tombstone và bản nháp

Nếu note đang có tombstone do người dùng xóa offline, app phải xem policy merge/sync trước khi mở lại qua notification cũ. Không tự “khôi phục” note đã xóa chỉ vì PendingIntent vẫn trỏ tới ID hợp lệ.

## 21. Offline-first: đúng account trước, trạng thái server sau

Khi nhấn notification A/N42 lúc không có mạng:

1. Xác định local session có thể dùng account A theo offline policy.
2. Nếu chỉ có session B, yêu cầu chuyển/xác thực A, không mở B/N42.
3. Nếu có cache A/N42 và offline policy cho phép, mở bản local với nhãn **“Chưa thể kiểm tra cập nhật với máy chủ”**.
4. Nếu chưa cache, báo không thể tải khi offline, không nói server đã xóa.
5. Khi có mạng, kiểm tra lại phiên và quyền; nếu bị từ chối, chuyển state phù hợp và hạn chế nội dung.

**Quyền offline do ứng dụng quyết định không đồng nghĩa server hiện còn cho phép.** Với nội dung nhạy cảm, chính sách có thể yêu cầu xác thực online trước khi hiển thị dù có cache trong Room.

### 21.1. WorkManager và việc đồng bộ không phải điều kiện của tap

Một command outbox có thể đang chờ WorkManager. Người học vẫn có thể mở ghi chú đã lưu cục bộ nếu policy cho phép. Notification tap không phải một cam kết rằng sync đã hoàn tất và không phải lý do xóa bản nháp chưa ACK.

### 21.2. ACK cũ không làm bản nháp mới biến mất

Nếu Worker gửi revision 12 nhưng người dùng đã sửa tiếp localRevision 13, ACK của command revision 12 chỉ xác nhận đúng command cũ. Không đặt `pendingSync=false` cho revision 13. Notification có thể cũ, nhưng Room/UiState phải giữ bản local mới nhất hợp lệ.

## 22. WorkManager và push event phải giữ owner

Thông báo có thể được tạo sau khi một WorkManager job xử lý outbox hoặc nhận sự kiện được server gửi. Worker chạy độc lập với vòng đời Activity và có thể thực thi **sau khi người học đã chuyển account**.

~~~kotlin
data class NoteNotificationEvent(
    val accountId: String,
    val noteId: String,
    val eventId: String
)

interface NoteEventRepository {
    suspend fun findEvent(
        accountId: String,
        eventId: String
    ): NoteNotificationEvent?
}
~~~

### 22.1. Một ca worker đến muộn

~~~text
14:00  Work của A được enqueue.
14:01  Người học logout A và login B.
14:05  Worker A được hệ thống cấp lịch.
14:06  Worker muốn post thông báo A/N42.
~~~

Các mốc giờ chỉ là **ví dụ**, không phải WorkManager hứa chạy đúng giờ. Worker phải kiểm tra account scope và chính sách thông báo của A. Tùy sản phẩm, có thể không post khi A không active, hoặc chỉ hiện thông báo chung không lộ title/body của A. Không lấy token B để fetch nội dung A/N42 rồi hiện trong B.

### 22.2. FCM/push payload không phải bằng chứng quyền truy cập

Nếu event đến từ push, `accountId`/`noteId` trong payload chỉ là một đích cần xác minh. Không đưa access/refresh token trong push; không coi một payload chứa A/N42 là quyền vượt qua session gate. Backend vẫn phải kiểm tra quyền đối với API/đối tượng.

### 22.3. Notification permission bị từ chối không xóa sự kiện

Nếu người học tắt POST_NOTIFICATIONS hoặc channel, sự kiện quan trọng vẫn có thể được lưu dưới dạng **in-app inbox** trong Room theo account, để họ xem sau khi mở ứng dụng. Không phụ thuộc vào khả năng hiển thị notification để quyết định có lưu metadata nghiệp vụ hay không.

### 22.4. Trạng thái WorkInfo không thay thế outbox

Một Worker có thể trả Success khi chỉ còn command WAITING_AUTH/CONFLICT trong Room. UI muốn nói “Đã đồng bộ” cần dựa vào ACK của từng command, không chỉ WorkInfo.SUCCEEDED hoặc thông báo “Đồng bộ hoàn tất”.

## 23. Dọn thông báo cũ khi logout hoặc xóa note

Một chính sách sau khi logout A có thể:

- Chặn protected graph A ngay.
- Hủy những notification A không nên còn hiển thị trên màn khóa.
- Giữ/xóa cache và outbox theo quy định nghiệp vụ/bảo mật.
- Đóng pending target A hoặc yêu cầu xác thực lại trước khi tiếp tục.
- Không tự chuyển A/N42 sang B/N42.
- Vẫn xử lý an toàn một tap xảy ra đúng lúc notification bị cancel.

Ví dụ hủy notification theo tag/id nhất quán với mục 7:

~~~kotlin
fun cancelNoteNotification(
    context: Context,
    target: NoteTarget
) {
    val tag = "note:${target.accountId}:${target.noteId}"

    NotificationManagerCompat.from(context)
        .cancel(tag, 1)
}
~~~

Nếu app có nhiều event thông báo cho một note, cần registry tag/id hoặc policy hủy theo nhóm. Không nên duyệt một danh sách accountId bất kỳ rồi hủy nhầm thông báo B.

### 23.1. Hủy notification không phải thu hồi quyền server

`NotificationManagerCompat.cancel(tag,id)` chỉ hủy mục hiển thị. Nó không xóa token backend, không thu hồi một PendingIntent đã được giữ ở nơi khác và không chặn một tap đang được hệ thống xử lý. Kiểm quyền ở màn detail vẫn bắt buộc.

### 23.2. FLAG_CANCEL_CURRENT và FLAG_ONE_SHOT

`FLAG_CANCEL_CURRENT` hủy token cũ cùng identity trước khi tạo token mới; nó không sửa lỗi thiết kế khi hai ghi chú lẽ ra phải có identity riêng. `FLAG_ONE_SHOT` ngăn token được send hơn một lần, nhưng không thay thế authorization. Chọn các flag này chỉ khi UX/lifecycle cần, không để che lỗi extras collision.

### 23.3. Nội dung private trên màn hình khóa

`VISIBILITY_PRIVATE`, text chung, public version ít thông tin và channel setting giúp giảm tiết lộ thông tin, nhưng người dùng vẫn có thể nhấn. Khi màn hình khóa được mở hoặc Activity bắt đầu, vẫn phải qua SessionRepository, biometric/local unlock nếu chính sách yêu cầu, rồi kiểm quyền từng note.

## 24. Lỗi phổ biến và nguyên nhân

### 24.1. Cùng requestCode, cùng component, chỉ đổi extras

**Lỗi:** nhiều notification đều mở note vừa đăng sau cùng do `FLAG_UPDATE_CURRENT`. **Sửa:** tách PendingIntent identity bằng `Intent.data` riêng cho `(accountId,noteId)` hoặc requestCode được cấp phát duy nhất.

### 24.2. Đã đổi notificationId thì nghĩ click target sẽ khác

**Lỗi:** NotificationManager giữ hai mục hiển thị nhưng cả hai trỏ cùng PendingIntent. **Sửa:** phân biệt cả identity notification và identity PendingIntent.

### 24.3. Chỉ truyền noteId, bỏ accountId

**Lỗi:** A/N42 và B/N42 bị nhầm khi người dùng chuyển account. **Sửa:** target/DAO/route phải có cả hai khóa, kiểm session trước khi mở.

### 24.4. Tin Intent là bằng chứng được phép xem

**Lỗi:** external deep link tự mở ghi chú private. **Sửa:** validate target và check credential, account, quyền tài nguyên theo backend/offline policy.

### 24.5. Chỉ xử lý onCreate hoặc chỉ xử lý onNewIntent

**Lỗi:** tap hoạt động khi app đóng nhưng không hoạt động khi app đang chạy, hoặc ngược lại. **Sửa:** xử lý cả hai đường và chống lặp khi recreation.

### 24.6. Điều hướng trước khi auth bootstrap xong

**Lỗi:** app chớp nội dung A trước khi phát hiện A revoked. **Sửa:** giữ target; root Checking; chỉ navigate khi session+resource verified.

### 24.7. Dùng token của tài khoản hiện tại cho note thuộc account khác

**Lỗi:** event A đến khi B active, app gọi API A bằng token B hoặc làm lộ dữ liệu. **Sửa:** worker/repository scope đúng owner, yêu cầu switch/auth nếu cần.

### 24.8. 401/403/timeout đều coi là logout

**Lỗi:** một lỗi mạng hoặc thiếu quyền note khiến xóa dữ liệu cục bộ. **Sửa:** phân loại theo contract; 401 có thể refresh, 403 có thể là object-level, timeout chưa chứng minh revoke.

### 24.9. Notification trampoline qua BroadcastReceiver

**Lỗi:** ứng dụng target Android 12+ bị chặn startActivity từ receiver/service sau tap. **Sửa:** đặt explicit activity PendingIntent trực tiếp trong notification.

### 24.10. FLAG_MUTABLE không cần thiết

**Lỗi:** bên nhận có thể thay đổi fill-in fields ngoài ý muốn. **Sửa:** mặc định `FLAG_IMMUTABLE` cho tap mở note; chỉ dùng mutable cho tính năng thực sự cần như inline reply với đánh giá bảo mật.

### 24.11. Đã cancel notification nên không cần kiểm quyền

**Lỗi:** race hoặc token tồn tại vẫn dẫn tới màn note cũ. **Sửa:** authorization ở thời điểm mở là lớp bảo vệ bắt buộc.

### 24.12. Đọc nội dung note từ notification extras

**Lỗi:** dữ liệu stale/riêng tư bị truyền qua Intent rồi hiển thị sai. **Sửa:** chỉ truyền ID, tải Room/Repository đúng owner.

### 24.13. WorkManager Success nghĩa đã sync tất cả

**Lỗi:** UI hiện “Đã đồng bộ” dù outbox còn WAITING_AUTH/CONFLICT. **Sửa:** đọc trạng thái command và ACK server.

## 25. Unit test: URI identity, parser và account guard

Một bộ unit test thuần dễ chạy nhanh:

~~~kotlin
@Test
fun noteTargetUriKeepsAccountAndNoteDistinct() {
    val a = NoteTarget("A", "N42")
    val b = NoteTarget("B", "N42")

    assertNotEquals(noteTargetUri(a), noteTargetUri(b))
    assertEquals(a, parseNoteTarget(noteTargetUri(a)))
    assertEquals(b, parseNoteTarget(noteTargetUri(b)))
}

@Test
fun invalidTargetDoesNotPassParser() {
    assertNull(
        parseNoteTarget(
            Uri.parse("learnnotes://other/accounts/A/notes/N42")
        )
    )
    assertNull(
        parseNoteTarget(
            Uri.parse("learnnotes://open/accounts/A/notes/")
        )
    )
}
~~~

Đây là ví dụ sử dụng JUnit; kiểm tra `Uri` của Android trong JVM unit test có thể cần Robolectric hoặc instrumented tests. Thay đổi cách dựng ID nếu backend cho phép ký tự khác với mẫu `validId` đã giới thiệu.

### 25.1. Test PendingIntent không trùng nhau

Trong instrumented test có Android framework:

~~~kotlin
@Test
fun twoNoteNotificationsHaveDistinctPendingIntents() {
    val context = ApplicationProvider
        .getApplicationContext<Context>()

    val pendingA = pendingIntentForNote(
        context,
        NoteTarget("A", "N42")
    )
    val pendingB = pendingIntentForNote(
        context,
        NoteTarget("B", "N42")
    )

    assertNotEquals(pendingA, pendingB)
}
~~~

Test này yêu cầu Manifest/Activity thích hợp và test environment. **Không chỉ kiểm tra extras trước và sau khi build**: cần khẳng định pending intent token khác nhau. Bài test đối chứng có thể tạo hai token với cùng requestCode/data chỉ khác extras để thấy vì sao cấu hình đó nguy hiểm.

### 25.2. Test parser không chấp nhận URI thiếu cấu trúc

Bao phủ: scheme sai, authority sai, thiếu segments, dư segments, ID trống, ID quá dài, segment encoded nguy hiểm, và request với query parameters lạ. `parseNoteTarget` không có nhiệm vụ cấp quyền; sau parser vẫn phải test account guard.

### 25.3. Test session B không mở A

~~~text
Given:
  Room có A/N42 = "Coroutine và Flow".
  Room có B/N42 = "WorkManager".
  Session hiện tại Authenticated(B).
  Pending target A/N42.

When:
  Resolve opening.

Then:
  RequiresAccountSwitch.
  Không navigate B/N42.
  Không query/load body A trong protected UI B.
~~~

### 25.4. Test yêu cầu login A mới tiếp tục

~~~text
Given:
  User SignedOut, pending target A/N42.

When:
  User login B.
Then:
  Không mở B/N42.

When:
  User login A và A/N42 đủ quyền.
Then:
  Mở đúng A/N42, consume pending target.
~~~

### 25.5. Test note đã bị xóa hoặc revoke

Cho fake Repository trả NotFound/AccessDenied; ViewModel phát Unavailable, không tự fallback sang note ID tương tự và không giữ body cũ trên màn.

## 26. Integration test: Android notification + Navigation Compose

Unit test route không đủ để xác minh hành vi hệ thống. Cần **instrumented tests** hoặc test thủ công có kiểm soát.

### 26.1. Hai thông báo đang hiển thị cùng lúc

~~~text
Post notification(tag=A:N42, id=1)
  -> pendingIntent data A/N42

Post notification(tag=B:N42, id=1)
  -> pendingIntent data B/N42

Tap notification A:
  -> Account gate hoặc mở A/N42 theo phiên.
Tap notification B:
  -> Account gate hoặc mở B/N42 theo phiên.
Không có trường hợp cả hai cùng mở B/N42.
~~~

Đảm bảo test chạy với quyền thông báo/channel được cho phép; nếu không, phải kiểm bằng PendingIntent builder ở tầng thấp và đánh giá UX từ notification disabled riêng.

### 26.2. Cold start sau process death

1. Đăng thông báo A/N42.
2. Đưa app ra nền và kết thúc process trong môi trường test, **không xóa notification trước**.
3. Nhấn notification.
4. Xác minh Activity nhận `onCreate()` với target A/N42.
5. App Checking/refresh rồi mới mở đúng note.
6. Back về home của A nếu session hợp lệ; không lộ dữ liệu của B.

### 26.3. Warm start và onNewIntent

1. Mở app ở Home(A).
2. Đăng thông báo A/N43.
3. Nhấn từ shade.
4. Xác minh target mới được nhận ở onNewIntent **nếu task/flags thỏa**, hoặc đường onCreate phù hợp nếu Android tạo Activity mới.
5. UI mở A/N43, không giữ target A/N42 từ lần nhấn trước.
6. Tránh đẩy nhiều màn N43 trùng lên nhau.

### 26.4. Logout rồi nhấn thông báo cũ

Đăng notification A/N42, logout A và login B, rồi dùng một notification tồn tại trong kịch bản test. Tap không được mở B/N42 hoặc content A/N42 trước auth. Hủy notification khi logout là UX tốt, nhưng test vẫn nên thử **tap một PendingIntent cũ** để kiểm tra lớp authorization.

### 26.5. Nhấn khi offline, token hết hạn, token revoke

Tách từng ca với fixture độc lập:

- Offline + cache A được phép → xem cache A/N42 và trạng thái chưa xác minh online.
- Offline + không có cache → không mở nội dung giả, báo chưa tải được.
- Access token A hết hạn nhưng refresh hợp lệ → refresh rồi mở.
- Server xác nhận refresh A revoked → yêu cầu login, không render A/N42 sai policy.
- 403 chỉ đối với N42 → báo thiếu quyền note, không logout cả account vô cớ.

### 26.6. Test accessibility và lock screen

Nếu notification không được phép hiển thị nội dung ghi chú trên lock screen, xác minh text chung hoặc publicVersion phù hợp. TalkBack cần đọc được tiêu đề hành động; màn account gate phải có nút “Đăng nhập tài khoản A” hoặc nhãn tương đương và cách hủy rõ.

## 27. Ma trận kiểm thử tổng hợp

| Ca | Điều kiện | Kỳ vọng |
|---|---|---|
| 1 | A/N42 và B/N42 cùng noteId | Cặp account/note quyết định đúng đích |
| 2 | Hai PendingIntent chỉ khác extras | Phát hiện trùng identity |
| 3 | Hai Intent.data khác nhau | PendingIntents không bị đè |
| 4 | Cùng notification tag/id post lại | Cập nhật đúng mục |
| 5 | Hai notification tags khác nhau, same PendingIntent | Test phát hiện click sai |
| 6 | App cold start | onCreate parse đúng URI, chờ session |
| 7 | App warm start | onNewIntent/onCreate nhận target mới |
| 8 | Activity recreation | Không navigate lặp vô hạn |
| 9 | Process death | Khôi phục session từ persistence, recheck quyền |
| 10 | Force-stop/task removal | Tap mới không cần state RAM cũ |
| 11 | SignedOut, target A | Yêu cầu login A |
| 12 | Session B, target A/N42 | Không mở B/N42, yêu cầu switch |
| 13 | Session A hợp lệ | Mở A/N42 sau resource check |
| 14 | Access A hết hạn, refresh hợp lệ | Refresh rồi mở A |
| 15 | Refresh A revoked | Không mở A sai quyền |
| 16 | 403 chỉ note A/N42 | Không logout toàn A |
| 17 | Offline, cache A và policy cho phép | Xem cache A, gắn trạng thái offline |
| 18 | Offline, chưa cache | Không kết luận server đã xóa |
| 19 | Note A/N42 bị xóa | Màn unavailable/danh sách A |
| 20 | Note đổi tên sau post | Hiện nội dung cập nhật từ repository |
| 21 | User hủy account gate | Không tự mở note account hiện tại |
| 22 | User login B thay vì A | Không mở B/N42 |
| 23 | A/N42 draft và A/N43 notification | Không mất draft cũ tùy policy |
| 24 | B/N42 draft, tap A/N42 | Không ghi draft B sang A |
| 25 | Logout A, PendingIntent A còn | Tap vẫn bị auth gate |
| 26 | Android 13+ từ chối POST_NOTIFICATIONS | Không ép quyền; inbox in-app vẫn có |
| 27 | Channel tắt trong Settings | Tôn trọng lựa chọn |
| 28 | Android 12+ target, notification trampoline | Không khởi Activity qua receiver |
| 29 | URI sai scheme/authority/path | Reject, không crash |
| 30 | URI target có ID rất dài/encoded | Validate/không mở sai |
| 31 | Hai tap nhanh | Policy last-tap wins hoặc queue rõ |
| 32 | Worker A chạy sau login B | Không hiển thị content A trong B |
| 33 | Server ACK command cũ | Không xóa pending local revision mới |
| 34 | Notification trên lock screen | Không lộ body private ngoài policy |
| 35 | Back từ detail sau tap | Về home đúng account |
| 36 | Back sau logout | Không mở protected graph cũ |

### 27.1. Các ca độc lập

Các kịch bản “refresh hợp lệ”, “refresh revoked”, “offline unknown” và “note bị xóa” là **các fixture riêng**, không cộng dồn tất cả thành một luồng duy nhất. Đặt lại session/Room/server fake trước mỗi test để kết quả rõ ràng.

### 27.2. Ưu tiên test không lộ nội dung, không chỉ route

Nếu cuối cùng app hiển thị đúng A/N42 nhưng từng có một frame B/N42 lộ khi Checking, đó vẫn là lỗi. Compose UI tests và kiểm tra state transition nên xác minh các màn riêng tư **không được render** khi session/owner chưa hợp lệ.

## 28. Bài thực hành: notification mở đúng note trong ứng dụng đa tài khoản

**Bối cảnh giả định:** ứng dụng Android dùng Kotlin/Jetpack Compose, Navigation Compose, Room và WorkManager. Người học lưu ghi chú offline. Backend có account-based authorization. Android notification chứa một target `(accountId,noteId)`, không chứa token hay note body.

### Dữ liệu bài tập

| Thuộc tính | Giá trị |
|---|---|
| Account A | Ghi chú `A/N42` = “Coroutine và Flow” |
| Account A | Ghi chú `A/N43` = “Room và DAO” |
| Account B | Ghi chú `B/N42` = “WorkManager” |
| Thông báo NA | Target A/N42 |
| Thông báo NB | Target B/N42 |
| Session ban đầu | A hợp lệ trong ca 1 |
| Chính sách offline | Chỉ mở cache của đúng account nếu account được phép dùng offline |
| App | Một MainActivity với Navigation Compose |

Năm ca là **độc lập**, đặt lại fixture trước khi chạy:

- **Ca 1 — Cold start:** App không chạy, A hợp lệ; nhấn NA.
- **Ca 2 — Hai notification:** NA và NB cùng hiển thị; nhấn lần lượt mỗi cái theo phiên được phép.
- **Ca 3 — Account switch:** A logout, B login; nhấn NA cũ.
- **Ca 4 — Revocation:** Backend xác nhận A không còn quyền trên N42 trước lúc nhấn NA.
- **Ca 5 — Offline:** Thiết bị không có mạng, có cache A/N42, policy cho xem offline.

### Phần A — PendingIntent

1. Viết `noteTargetUri(NoteTarget("A","N42"))` và URI cho B/N42.
2. Dùng explicit Intent MainActivity, `FLAG_IMMUTABLE` và `FLAG_UPDATE_CURRENT`.
3. Giải thích vì sao chỉ đổi extras với requestCode=0 là lỗi.
4. Tách notification tag/id khỏi PendingIntent identity.
5. Đưa ra test hai PendingIntent NA/NB không trùng nhau.

### Phần B — Activity/Navigation

1. Nhận notification tap trong cả onCreate và onNewIntent.
2. Parse URI và reject scheme/authority/path sai.
3. Giữ pending target khi SessionUiState.Checking.
4. Khi Authenticated(A) và A/N42 đủ quyền, navigate đúng route.
5. Khi Authenticated(B) và target A/N42, không mở B/N42; hiển thị account gate.
6. Dùng back stack phù hợp để Back không trở về account đã logout.

### Phần C — Room, quyền và offline

1. Viết DAO tìm note bằng accountId + noteId.
2. Giải thích vì sao accountId trong notification không phải token.
3. Ca 4 xử lý như thế nào khi server báo không có quyền?
4. Ca 5 mở cache A/N42 với trạng thái offline thế nào?
5. Nếu local A/N42 bị xóa, phải điều hướng fallback ra sao?
6. Vì sao không đưa toàn bộ nội dung note vào Intent/notification extras?

### Phần D — Kiểm thử

1. Test hai thông báo cùng noteId nhưng khác account.
2. Test cold start không flash nội dung account cũ.
3. Test logout A, login B rồi tap NA.
4. Test user hủy account gate.
5. Test note bị xóa hoặc revoke sau khi notification đăng.
6. Test quyền thông báo bị từ chối nhưng app vẫn xem được cập nhật trong Room.
7. Test WorkManager A thức dậy khi B active không dùng token B để gửi A.
8. Test Back từ detail về danh sách account phù hợp.

### Đáp án tự đối chiếu

| Ca | Kết quả |
|---|---|
| 1 | Cold start → Checking → Authenticated(A) → A/N42 |
| 2 | NA và NB có PendingIntent URI identity khác; không mở chung một đích |
| 3 | Session B + NA(A/N42) → RequireAccount(A), không mở B/N42 |
| 4 | A không còn quyền → Unavailable/AccessDenied, không render body |
| 5 | Offline policy cho phép → mở cache A/N42 kèm nhãn chưa xác minh server |

**Tiêu chí đạt:** test phải chứng minh đồng thời **đúng note**, **đúng account**, **không lộ nội dung trái quyền**, **không trùng PendingIntent identity** và **khôi phục đúng lifecycle**. Việc một notification hiển thị đẹp không đủ chứng minh click mở an toàn.

## 29. Checklist khi triển khai

- [ ] Notification mang accountId và noteId, không chỉ noteId.
- [ ] PendingIntent của mỗi target có identity riêng (data/requestCode).
- [ ] Không dựa vào extras để phân biệt PendingIntents.
- [ ] Notification tag/id độc lập và có chính sách cập nhật/hủy đúng.
- [ ] Content intent là explicit Intent đến Activity phù hợp.
- [ ] Dùng FLAG_IMMUTABLE trừ khi chức năng thật sự cần mutable.
- [ ] Hiểu FLAG_UPDATE_CURRENT vẫn cập nhật extras của token immutable do creator sở hữu.
- [ ] Không tạo trampoline qua receiver/service để mở Activity.
- [ ] Android 13+ kiểm tra POST_NOTIFICATIONS và lựa chọn channel.
- [ ] Không lộ tiêu đề/body private ở lock screen trái policy.
- [ ] Nhận target trong onCreate lẫn onNewIntent.
- [ ] Pending target không mất khi UI/NavHost chưa sẵn sàng.
- [ ] Không tự navigate mỗi lần recomposition.
- [ ] Phân tích URI có schema/authority/path/ID validation.
- [ ] Không đưa access token, refresh token hoặc NoteEntity vào intent/route.
- [ ] Root UI bắt đầu Checking, không hiển thị protected note trước auth.
- [ ] Account mismatch phải có gate/chuyển account rõ, không mở noteId của active account.
- [ ] Session epoch chặn response A cũ xuất hiện sau login B.
- [ ] DAO Room dùng accountId + noteId.
- [ ] Repository phân biệt note not cached, deleted, forbidden, offline unknown.
- [ ] Access token hết hạn có refresh policy, revoked không bị coi là timeout.
- [ ] Offline access có chính sách riêng và thông điệp trung thực.
- [ ] Back stack không quay về protected graph đã logout.
- [ ] Draft chưa lưu được xử lý trước khi account switch.
- [ ] WorkManager/outbox dùng đúng credential owner, không dùng token account hiện tại tùy tiện.
- [ ] Nếu notification bị tắt, sự kiện vẫn có thể hiện trong in-app inbox.
- [ ] Có test multi-notification, cold/warm start, A/B same noteId, logout/revoke và click cũ.
- [ ] Không log raw token, nội dung ghi chú riêng tư hoặc ID nhạy cảm khi không cần.

## 30. Tài liệu tham khảo

- [Android Developers — Create a notification](https://developer.android.com/develop/ui/views/notifications/build-notification): xây notification và content intent.
- [Android Developers — Notification navigation](https://developer.android.com/develop/ui/views/notifications/navigation): regular activity, parent stack, TaskStackBuilder và Back.
- [Android Developers — PendingIntent](https://developer.android.com/reference/android/app/PendingIntent): identity, FLAG_UPDATE_CURRENT, FLAG_CANCEL_CURRENT, immutable/mutable.
- [Android Developers — Intent](https://developer.android.com/reference/android/content/Intent): data URI, filterEquals và Intent flags.
- [Android Developers — Intent filters](https://developer.android.com/guide/components/intents-filters): explicit/implicit intents và an toàn.
- [Android Developers — Android 12 behavior changes](https://developer.android.com/about/versions/12/behavior-changes-12): notification trampoline restrictions.
- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/compose/notifications/notification-permission): POST_NOTIFICATIONS trên Android 13+.
- [Android Developers — Notification channels](https://developer.android.com/develop/ui/views/notifications/channels): channel ID, người dùng điều khiển importance.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): NavHost, routes, deep links và back stack.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): UI state giữ qua recreation.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): SavedStateHandle và giới hạn saved UI state.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): quan sát state và phát events.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): account-scoped local queries.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): cache và đồng bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): background work, retry và constraints.
- [Android Developers — App Links](https://developer.android.com/training/app-links): phân biệt liên kết ngoài và validation.
- [OWASP MAS](https://mas.owasp.org/): bảo vệ dữ liệu riêng tư, authorization và lifecycle.

**Ghi nhớ:** một notification mở đúng ghi chú chỉ khi **PendingIntent định danh đúng `(accountId,noteId)`**, MainActivity nhận được yêu cầu, SessionRepository xác minh **đúng account**, Repository kiểm **quyền và sự tồn tại của note**, rồi Navigation Compose mới điều hướng. Notification ID khác nhau không sửa được PendingIntent chỉ khác extras; `FLAG_IMMUTABLE` cũng không tự chống creator dùng `FLAG_UPDATE_CURRENT` trên token trùng identity. Hãy tách identity rõ ràng, kiểm quyền tại lúc nhấn và giữ Room/WorkManager/UiState theo owner để không bao giờ mở nhầm ghi chú hoặc làm lộ nội dung tài khoản khác.


