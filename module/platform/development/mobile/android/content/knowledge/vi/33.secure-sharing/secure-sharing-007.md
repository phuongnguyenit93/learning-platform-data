# Chọn PendingIntent bất biến hoặc có thể thay đổi theo mục đích sử dụng

Trong ứng dụng sổ tay Android, người dùng nhấn thông báo để **mở ghi chú**, bấm action **đánh dấu đã xem**, nhập nội dung qua **trả lời nhanh**, hoặc chia sẻ văn bản và tệp ra ngoài ứng dụng bằng **Android Sharesheet**. Không phải hành vi nào cũng cần `PendingIntent`; và không phải mọi `PendingIntent` đều nên có thể thay đổi.

`PendingIntent` là một **token do hệ thống quản lý**. Ứng dụng tạo token và trao cho hệ thống hoặc một ứng dụng khác; bên giữ token có thể kích hoạt một thao tác **với danh tính/quyền của ứng dụng tạo**. Vì thế, `FLAG_IMMUTABLE` và `FLAG_MUTABLE` là lựa chọn về mức ủy quyền, không chỉ là hai cờ giúp code biên dịch.

Bài nằm trong chương **Chia sẻ an toàn**, thuộc lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, tổ chức ViewModel và luồng dữ liệu, lưu ghi chú với Room, đồng bộ ngoại tuyến và xử lý nền qua WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Trọng tâm là **chọn PendingIntent bất biến hay có thể thay đổi đúng mục đích sử dụng**, với những ví dụ chia sẻ ghi chú, hành động trên thông báo và phản hồi trực tiếp.

> **Nguyên tắc:** Ưu tiên **`FLAG_IMMUTABLE`**. Chỉ dùng **`FLAG_MUTABLE`** khi có nhu cầu xác định được là Android hoặc bên kích hoạt phải bổ sung thông tin vào Intent khi thực thi, chẳng hạn `RemoteInput`. Với mutable, luôn chọn **component đích tường minh**, hạn chế trường còn trống và xác minh mọi dữ liệu ở bên nhận. Tất cả package, ID và ca kiểm thử trong bài là ví dụ, không phải ứng dụng đã phát hành.

## 1. Kết quả học tập

Sau khi học, bạn có thể:

1. Giải thích `Intent` khác `PendingIntent` và vì sao token này có khả năng ủy quyền hành động.
2. Phân biệt creator, invoker và Android component thực thi.
3. Phân biệt `FLAG_IMMUTABLE` với `FLAG_MUTABLE` theo điều invoker có thể bổ sung.
4. Giải thích immutable **không** đồng nghĩa chỉ dùng một lần hoặc creator không được cập nhật token.
5. Chọn đúng cờ cho notification mở note, action cố định, inline reply, Sharesheet custom action.
6. Nhận ra `ACTION_SEND` trực tiếp không cần tạo PendingIntent và URI grant khác mutability.
7. Dùng explicit component/action/data, `requestCode` và `Intent.filterEquals` để ngăn nhấn note A mở note B.
8. Hiểu `FLAG_UPDATE_CURRENT`, `FLAG_CANCEL_CURRENT`, `FLAG_ONE_SHOT`, `FLAG_NO_CREATE` theo vòng đời.
9. Biết Android 12/API 31+ yêu cầu khai báo mutability với target phù hợp.
10. Biết Android 14/API 34+ chặn tạo mutable PendingIntent chứa implicit Intent khi target 34+, thay vì thêm unsafe flag để né kiểm tra.
11. Nhận diện các giới hạn riêng của background activity launch Android 14/15 và force-stop Android 15.
12. Viết Kotlin với `PendingIntent.getActivity/getBroadcast`, `NotificationCompat` và `RemoteInput`.
13. Thiết kế đường chia sẻ text/tệp an toàn bằng `Intent.createChooser` và `FileProvider`.
14. Xác minh session/owner/ghi chú tại thời điểm nhận action, kể cả sau logout hoặc chuyển tài khoản.
15. Viết unit test chính sách, instrumented test mutability/identity và test thông báo/chooser trên thiết bị.
16. Tạo ma trận nghiệm thu và xử lý các lỗi về flag, fill-in, replay, permission, token collision và dữ liệu nhận.

## 2. Tư duy đúng về Intent và PendingIntent

### 2.1. Intent chạy ngay

```kotlin
val intent = Intent(context, NoteDetailActivity::class.java)
context.startActivity(intent)
```

Ứng dụng chủ động yêu cầu khởi chạy Activity ngay lúc code thực hiện. Với Compose, hành động này thường ở callback của nút (sau khi đã kiểm tra quyền).

### 2.2. PendingIntent được thực thi muộn

```kotlin
val intent = Intent(context, NoteDetailActivity::class.java)

val pending = PendingIntent.getActivity(
    context,
    0,
    intent,
    PendingIntent.FLAG_IMMUTABLE
)

// Có thể trao pending cho NotificationManager
// để hệ thống thực thi khi user nhấn notification.
```

Một `PendingIntent` có thể được kích hoạt khi app không còn ở foreground, thậm chí khi tiến trình đã được tạo mới. Nhưng **không phải vật chứa dữ liệu bền vững**: nội dung ghi chú vẫn phải ở Room, và component đích cần xác minh phiên hiện hành.

### 2.3. Ba vai trò

| Vai trò | Khả năng | Trách nhiệm |
| --- | --- | --- |
| **Creator** | Tạo token, chọn Intent, loại component và flags. | Cố định mục đích, phạm vi quyền và vòng đời. |
| **Invoker** | Nhận token, gọi `send()` hoặc để hệ thống kích hoạt. | Không nên được quyền tự chọn action/đích trái mục đích creator. |
| **Component đích** | Nhận Intent cuối cùng và thực hiện nghiệp vụ. | Xác minh `noteId`, account/session và dữ liệu đầu vào. |

```mermaid
flowchart LR
    APP["Ứng dụng sổ tay"] -->|"Tạo token"| PI["PendingIntent"]
    PI -->|"Giao cho"| SYS["System UI / app ngoài"]
    SYS -->|"Kích hoạt"| TARGET["Activity / Receiver / Service"]
    TARGET --> CHECK{"Session + ownership OK?"}
    CHECK -- Có --> DB["Đọc/ghi Room"]
    CHECK -- Không --> DENY["Từ chối / đăng nhập lại"]
```

**Vì token được kích hoạt với quyền của creator**, thiếu kiểm tra quyền ở thành phần đích có thể biến action hợp lệ thành lỗ hổng khi note đã bị xóa, tài khoản đã logout hoặc token bị chia sẻ lại.

## 3. Cơ chế bất biến và khả biến chính xác

### 3.1. `FLAG_IMMUTABLE`

Khi tạo:

```kotlin
PendingIntent.FLAG_IMMUTABLE
```

Bên kích hoạt **không được dùng fill-in Intent để thay đổi ý nghĩa của Intent gốc**. Token vẫn có thể được gọi `send()` và hệ thống vẫn thực thi hành động đã cấp.

- Phù hợp mở ghi chú, đánh dấu đã xem, nhắc lịch, custom action có đích cố định.
- Không tự bảo vệ khỏi **replay** hoặc việc action đã được ủy quyền bị kích hoạt lúc phiên không hợp lệ.
- Không khóa chính creator: `FLAG_UPDATE_CURRENT` vẫn có thể cập nhật extras của token đó.
- Không phải cơ chế mã hóa nội dung notification hoặc dữ liệu chia sẻ.

### 3.2. `FLAG_MUTABLE`

Khi tạo:

```kotlin
PendingIntent.FLAG_MUTABLE
```

Bên kích hoạt (hệ thống/ứng dụng khác) có thể **điền các phần Intent** theo hành vi `Intent.fillIn` của hệ thống. Chức năng như `RemoteInput` cần khả năng chèn kết quả người dùng nhập **sau khi token được tạo**, vì vậy có lý do chọn mutable.

**Mutable không đồng nghĩa “mọi field có thể bị ghi đè bất kỳ lúc nào”.** Phạm vi merge phụ thuộc những trường đã đặt trong base Intent và cơ chế fill-in. Điều nguy hiểm là **để trống quá nhiều trường** trong một token mà bên khác có quyền kích hoạt.

### 3.3. Không gộp cả hai

```kotlin
// Sai: không kết hợp hai trạng thái loại trừ.
val invalid =
    PendingIntent.FLAG_IMMUTABLE or
    PendingIntent.FLAG_MUTABLE
```

Chỉ chọn một trong hai; có thể kết hợp thêm `FLAG_UPDATE_CURRENT`, `FLAG_ONE_SHOT` khi mục đích đòi hỏi.

### 3.4. Câu hỏi lựa chọn

> **Android hay bên giữ token có thật sự cần bổ sung field hoặc kết quả mới vào Intent khi gửi không?**

Nếu **không** → `IMMUTABLE`. Nếu **có và API yêu cầu rõ** → cân nhắc `MUTABLE`, đặt component tường minh, action cố định, giới hạn dữ liệu và kiểm tra bên nhận.

**Đừng** dùng mutable “cho chắc” hoặc chuyển hết sang mutable để sửa cảnh báo.

## 4. Bảng quyết định theo chức năng sổ tay

| Tình huống | Hệ thống cần bổ sung dữ liệu? | Lựa chọn | Vì sao? |
| --- | --- | --- | --- |
| Chạm thông báo “Mở ghi chú A” | Không | **IMMUTABLE** | ID và Activity đã xác định. |
| Action “Đánh dấu đã xem” | Không | **IMMUTABLE** | Chỉ một lệnh cố định, receiver nội bộ. |
| Action “Thử đồng bộ lại” | Không | **IMMUTABLE** | Chỉ khởi tạo công việc theo policy, không nhận input mới. |
| Action “Thêm dòng nhanh” bằng `RemoteInput` | **Có** | **MUTABLE** | Android đưa text mới vào Intent. |
| Bubble của conversation theo API yêu cầu | Theo API cụ thể | **MUTABLE khi bắt buộc** | Đọc hợp đồng API cho bubble thật. |
| Sharesheet custom action “Ghim ghi chú” | Không | **IMMUTABLE** | Callback có đích cố định. |
| Chia sẻ text qua `Intent.ACTION_SEND` | Không sử dụng PendingIntent | **Không áp dụng** | Gửi chooser Intent trực tiếp. |
| Chia sẻ PDF/ảnh qua FileProvider | Không sử dụng PendingIntent | **Không áp dụng** | Quyền URI dùng `FLAG_GRANT_READ_URI_PERMISSION`. |
| Reminder AlarmManager không cần extra mới | Không | **IMMUTABLE** | Mục đích báo nhắc đã biết. |
| Alarm lặp dùng `EXTRA_ALARM_COUNT` hệ thống điền | Có, nếu thực sự cần | **MUTABLE khi API yêu cầu** | Không làm mặc định cho mọi alarm. |
| Vị trí nhận sự kiện qua PendingIntent với extras do hệ thống thêm | Có, theo API | **MUTABLE theo hợp đồng** | Không phải luồng chia sẻ ghi chú. |
| Một token chỉ được thực thi một lần | Không | **IMMUTABLE + ONE_SHOT** thường hợp lý | Chống replay và mutability là hai vấn đề riêng. |

Lưu ý: Các API alarm/location có các biến thể và yêu cầu riêng; **không suy ra mọi PendingIntent của chúng luôn mutable**. Cần kiểm tra API cụ thể và test.

## 5. Đóng ranh giới an toàn ở cả ba lớp

1. **Token:** mutable/immutable, one-shot, vòng đời.
2. **Intent:** component, action, data/type/categories, phạm vi fill-in.
3. **Nghiệp vụ:** session, account/owner, note ID, quyền xem/sửa, trạng thái dữ liệu hiện tại.

Một immutable token trỏ đến receiver “xóa mọi note” không có xác nhận vẫn nguy hiểm. Một mutable token để reply tới receiver explicit, kiểm tra input/owner và chỉ ghi Room hợp lệ có thể đúng yêu cầu.

### 5.1. Mẫu rủi ro mutable + Intent thiếu đích

```kotlin
// Anti-pattern: implicit Intent + mutable.
val unsafe = PendingIntent.getBroadcast(
    context,
    0,
    Intent("com.example.notebook.ACTION_UPDATE_NOTE"),
    PendingIntent.FLAG_MUTABLE
)
```

Khi target Android 14/API 34+ và chạy trên nền tảng có quy tắc tương ứng, tạo mutable PendingIntent chứa implicit Intent còn có thể **ném IllegalArgumentException**. Quan trọng hơn, component không xác định làm tăng nguy cơ bị điều hướng/điền field không mong muốn.

**Cách sửa đúng:** explicit component bằng `Intent(context, Receiver::class.java)` và chỉ chọn mutable nếu chức năng cần. Không thêm cờ unsafe để bỏ qua kiểm tra nền tảng.

### 5.2. Một token là quyền được ủy quyền

`FLAG_IMMUTABLE` không ngăn người giữ token gọi lại token khi nó vẫn hợp lệ. Bởi vậy, action thay đổi dữ liệu phải:

- Xác minh người dùng/tài khoản đang được phép.
- Xác minh note thuộc account tương ứng.
- Không biến extras do Intent cung cấp thành quyền truy cập.
- Hỗ trợ idempotency hoặc kiểm tra trạng thái trước khi ghi.
- Thu hồi token/kết thúc quyền khi session chuyển hoặc ghi chú bị xóa nếu phù hợp.
- Cẩn thận với side effect khi một request đã được gửi nhưng UI đã logout.

## 6. Gom lựa chọn cờ thành một policy có thể kiểm thử

```kotlin
enum class NotePendingPurpose {
    OPEN_NOTE,
    MARK_READ,
    RETRY_SYNC,
    CHOOSER_PIN_NOTE,
    INLINE_REPLY,
    BUBBLE_WITH_FILL_IN
}

enum class MutabilityChoice {
    IMMUTABLE,
    MUTABLE
}

fun chooseMutability(
    purpose: NotePendingPurpose
): MutabilityChoice =
    when (purpose) {
        NotePendingPurpose.OPEN_NOTE,
        NotePendingPurpose.MARK_READ,
        NotePendingPurpose.RETRY_SYNC,
        NotePendingPurpose.CHOOSER_PIN_NOTE ->
            MutabilityChoice.IMMUTABLE

        NotePendingPurpose.INLINE_REPLY,
        NotePendingPurpose.BUBBLE_WITH_FILL_IN ->
            MutabilityChoice.MUTABLE
    }
```

Hàm này mô tả **các use case cụ thể trong bài**. Bubble chỉ ở nhánh mutable nếu API tích hợp thật đòi hỏi fill-in. Không áp dụng cho mọi bubble không phân biệt.

### 6.1. Ánh xạ policy vào Android flags

```kotlin
import android.app.PendingIntent

fun mutabilityFlag(
    purpose: NotePendingPurpose
): Int =
    when (chooseMutability(purpose)) {
        MutabilityChoice.IMMUTABLE ->
            PendingIntent.FLAG_IMMUTABLE

        MutabilityChoice.MUTABLE ->
            PendingIntent.FLAG_MUTABLE
    }
```

Ví dụ giả định **minSdk 23+**. Nếu app cần Android API 22 trở xuống, cần đường fallback tương thích và đánh giá rủi ro bảo mật trên những OS không có `FLAG_IMMUTABLE`. Chỉ tăng `targetSdk` không tự bảo đảm một PendingIntent thiết kế sai trở nên an toàn.

### 6.2. Anti-pattern chọn cờ theo OS thay vì mục đích

```kotlin
// Sai: hễ chạy Android 12+ là mutable.
val flags = if (Build.VERSION.SDK_INT >= 31) {
    PendingIntent.FLAG_MUTABLE
} else {
    0
}
```

Android 12 yêu cầu **khai báo rõ** mutable hay immutable khi target SDK phù hợp, chứ không yêu cầu chọn mutable.

## 7. Notification “Mở ghi chú” — `FLAG_IMMUTABLE`

Khi người dùng nhấn notification, app mở `NoteDetailActivity` và tải note qua Room theo ID. Android không cần bổ sung nội dung mới.

### 7.1. Helper tạo token có component rõ

```kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri

const val EXTRA_NOTE_ID =
    "com.example.notebook.extra.NOTE_ID"

fun pendingOpenNote(
    context: Context,
    noteId: String
): PendingIntent {
    require(noteId.isNotBlank())

    val uniqueUri = Uri.Builder()
        .scheme("notebook")
        .authority("open-note")
        .appendPath(noteId)
        .build()

    val explicit = Intent(
        context,
        NoteDetailActivity::class.java
    ).apply {
        action = Intent.ACTION_VIEW
        data = uniqueUri
        putExtra(EXTRA_NOTE_ID, noteId)
    }

    return PendingIntent.getActivity(
        context,
        0,
        explicit,
        PendingIntent.FLAG_IMMUTABLE or
            PendingIntent.FLAG_UPDATE_CURRENT
    )
}
```

`NoteDetailActivity` là một class mà ứng dụng thực phải cung cấp. App nhận `noteId` rồi **xác minh session và owner trước khi đọc Room**, không hiển thị body được truyền từ notification. `com.example.notebook` là package ví dụ.

### 7.2. Vì sao dùng `data`?

`Intent.filterEquals` so sánh action, data, type, component, categories và một số trường identity, **không so sánh extras**. Nếu hai `PendingIntent` có cùng kiểu, requestCode, component/action/data nhưng chỉ khác `EXTRA_NOTE_ID`, Android có thể trả cùng một token.

```text
Token A: noteId extra = A
Token B: noteId extra = B
requestCode đều 0, Intent khác nhau chỉ vì extras
→ Có thể cùng PendingIntent identity.
→ FLAG_UPDATE_CURRENT cập nhật extras thành B.
→ Nhấn notification A có thể mở nhầm B.
```

Trong helper, `data` có noteId ổn định. Điều này khiến token A và B **khác các trường được dùng để so khớp**. Một lựa chọn khác là quản lý `requestCode` khác nhau có kiểm soát; không dùng `hashCode()` mù quáng khi collision có thể gây trộn hai token nhạy cảm.

### 7.3. Dùng trong `NotificationCompat`

```kotlin
import android.app.Notification
import android.content.Context
import androidx.core.app.NotificationCompat

fun buildNoteNotification(
    context: Context,
    noteId: String
): Notification =
    NotificationCompat.Builder(
        context,
        "notebook_updates"
    )
        .setSmallIcon(R.drawable.ic_note)
        .setContentTitle("Có ghi chú cần xem")
        .setContentText("Chạm để mở")
        .setContentIntent(
            pendingOpenNote(context, noteId)
        )
        .setAutoCancel(true)
        .build()
```

`R.drawable.ic_note` và channel `notebook_updates` cần tồn tại trong app. Với Android 8+, app phải tạo notification channel. Android 13+ có runtime `POST_NOTIFICATIONS` cho nhiều loại thông báo thông thường. Nếu notification không hiển thị do permission/channel, đó **không phải lỗi chọn immutable**.

### 7.4. Không để lộ nội dung qua notification

Notification có thể xuất hiện trên lock screen. Tên hoặc body nhạy cảm không nên được đưa trực tiếp vào title/description mà không có chính sách disclosure. Một immutable PendingIntent **không mã hóa notification text**.

## 8. Action trên notification “Đánh dấu đã đọc” — vẫn immutable

Người dùng bấm một lệnh cố định. Không có text cần hệ thống thêm nên dùng `getBroadcast` immutable.

```kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri

const val ACTION_MARK_READ =
    "com.example.notebook.action.MARK_READ"

fun pendingMarkRead(
    context: Context,
    noteId: String
): PendingIntent {
    require(noteId.isNotBlank())

    val explicit = Intent(
        context,
        MarkReadReceiver::class.java
    ).apply {
        action = ACTION_MARK_READ
        data = Uri.Builder()
            .scheme("notebook")
            .authority("mark-read")
            .appendPath(noteId)
            .build()
        putExtra(EXTRA_NOTE_ID, noteId)
    }

    return PendingIntent.getBroadcast(
        context,
        0,
        explicit,
        PendingIntent.FLAG_IMMUTABLE or
            PendingIntent.FLAG_UPDATE_CURRENT
    )
}
```

Receiver nội bộ phải kiểm tra action, ID, quyền sở hữu note và trạng thái phiên trước khi update Room. Nếu user logout hoặc chuyển sang tài khoản khác, action cũ **không được phép sửa note cũ**.

### 8.1. Receiver trong manifest

```xml
<receiver
    android:name=".MarkReadReceiver"
    android:exported="false" />
```

`android:exported="false"` hạn chế app khác gửi Intent trực tiếp đến receiver. Nó **không làm PendingIntent đã trao trở nên vô dụng**: token có thể cho phép kích hoạt hành động mà creator cấp. Do đó vẫn cần xác minh nghiệp vụ trong receiver.

### 8.2. Không dùng notification trampoline

Nếu chạm notification phải mở Activity, hãy dùng `getActivity` trực tiếp ở `contentIntent`. Không gắn `getBroadcast` rồi từ receiver gọi `startActivity` như một đường vòng; Android mới hạn chế notification trampolines và background activity launch.

### 8.3. Mark-read cần idempotency

Nếu người dùng nhấn action hai lần, hoặc hệ thống phát lại một token vẫn còn hiệu lực, `markRead(noteId)` nên **không gây hai side effects nguy hiểm**. Cờ immutable không ngăn replay. Với hành động chỉ được làm một lần, cân nhắc `FLAG_ONE_SHOT` cùng kiểm tra trạng thái trong repository.

## 9. Inline reply `RemoteInput` — một lý do chính đáng để mutable

Một notification có nút **“Thêm nhanh vào ghi chú”**. User nhập text sau khi notification đã được tạo; hệ thống phải đưa kết quả vào Intent khi kích hoạt `PendingIntent`. Do đó token của action này dùng `FLAG_MUTABLE`.

### 9.1. Tạo token trả lời với component explicit

```kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri

const val ACTION_ADD_QUICK_NOTE =
    "com.example.notebook.action.ADD_QUICK_NOTE"

fun pendingQuickReply(
    context: Context,
    noteId: String
): PendingIntent {
    require(noteId.isNotBlank())

    val explicit = Intent(
        context,
        QuickReplyReceiver::class.java
    ).apply {
        action = ACTION_ADD_QUICK_NOTE
        data = Uri.Builder()
            .scheme("notebook")
            .authority("quick-note")
            .appendPath(noteId)
            .build()
        putExtra(EXTRA_NOTE_ID, noteId)
    }

    return PendingIntent.getBroadcast(
        context,
        0,
        explicit,
        PendingIntent.FLAG_MUTABLE or
            PendingIntent.FLAG_UPDATE_CURRENT
    )
}
```

**Chỉ action reply mutable.** `contentIntent` mở ghi chú và các action không nhận text vẫn nên immutable. `QuickReplyReceiver` là receiver do ứng dụng cần khai báo.

### 9.2. Tạo action `NotificationCompat` với `RemoteInput`

```kotlin
import android.content.Context
import androidx.core.app.NotificationCompat
import androidx.core.app.RemoteInput

const val KEY_NOTE_REPLY =
    "com.example.notebook.remote_input.TEXT"

fun quickReplyAction(
    context: Context,
    noteId: String
): NotificationCompat.Action {
    val input = RemoteInput.Builder(KEY_NOTE_REPLY)
        .setLabel("Nhập dòng bổ sung")
        .build()

    return NotificationCompat.Action.Builder(
        R.drawable.ic_reply,
        "Thêm nhanh",
        pendingQuickReply(context, noteId)
    )
        .addRemoteInput(input)
        .build()
}
```

Thêm action vào notification:

```kotlin
NotificationCompat.Builder(context, "notebook_updates")
    .setSmallIcon(R.drawable.ic_note)
    .setContentTitle("Ghi chú đang mở")
    .setContentIntent(pendingOpenNote(context, noteId))
    .addAction(quickReplyAction(context, noteId))
    .build()
```

### 9.3. Nhận kết quả ở receiver

```kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.core.app.RemoteInput

class QuickReplyReceiver : BroadcastReceiver() {

    override fun onReceive(
        context: Context,
        intent: Intent
    ) {
        if (intent.action != ACTION_ADD_QUICK_NOTE) return

        val noteId =
            intent.getStringExtra(EXTRA_NOTE_ID)
                ?: return

        val text =
            RemoteInput.getResultsFromIntent(intent)
                ?.getCharSequence(KEY_NOTE_REPLY)
                ?.toString()
                ?.trim()
                ?: return

        if (text.isBlank() || text.length > 1_000) return

        // Skeleton:
        // - Xác minh session, owner và noteId.
        // - Ghi text vào Room qua repository/transaction.
        // - Bật pendingSync khi cần đồng bộ bằng WorkManager.
        // - Xử lý tác vụ ngắn với goAsync và finish đúng hạn,
        //   hoặc enqueue một công việc bền vững thích hợp.
        // - Không tin input chỉ vì nó đến từ notification.
    }
}
```

**Đoạn receiver chỉ minh họa cách đọc và validate RemoteInput**, chưa là chức năng lưu ghi chú hoàn chỉnh. Code sản phẩm cần adapter repository/DI và quản lý thời gian `BroadcastReceiver` đúng cách; không làm network/DAO dài hoặc chặn main thread trong `onReceive`.

### 9.4. Chọn immutable cho reply có sao không?

Nếu token reply là immutable, hệ thống có thể không đưa được text mới vào Intent theo cách `RemoteInput` cần. Đây là lỗi chức năng. **Không sửa bằng cách cho tất cả PendingIntent thành mutable**; chỉ token cần fill-in mới mutable.

### 9.5. Dữ liệu RemoteInput là không tin cậy

- Không truyền trực tiếp thành SQL/HTML/command.
- Giới hạn độ dài và nội dung, xử lý Unicode.
- Kiểm tra hiện đang đăng nhập đúng account.
- Ghi vào Room rồi mới báo thành công.
- Không gửi note body/token vào WorkManager `Data` khi không cần.
- Khi tài khoản vừa logout, không dùng token cũ để sửa ghi chú của tài khoản khác.

## 10. Khi mutable, luôn đóng component và giảm trường còn trống

`Intent.fillIn` có thể lấp các trường Intent chưa xác định theo luật của nền tảng. Vì thế, chọn mutable không có nghĩa để base Intent trống rồi hy vọng hệ thống điền đúng.

### 10.1. Cách tạo rủi ro

```kotlin
// Anti-pattern: mutable, implicit, không có component.
val unsafeBase =
    Intent("com.example.notebook.DO_ANY_ACTION")

val unsafe = PendingIntent.getBroadcast(
    context,
    0,
    unsafeBase,
    PendingIntent.FLAG_MUTABLE
)
```

Rủi ro: token có thể bị dùng để lấp trường còn trống, Intent resolution không đúng đích và dữ liệu chạy với danh tính creator. Android 14/API 34+ với target 34+ còn chặn tạo dạng mutable-implicit trong trường hợp được mô tả.

### 10.2. Nguyên tắc hardening

1. Dùng **`Intent(context, ExactReceiver::class.java)`**.
2. Đặt action cụ thể, không để receiver thực thi “bất kỳ command”.
3. Gắn noteId ổn định vào data URI/extras; không tin ID như permission.
4. Không để invoker tự xác định component.
5. Xác minh action, URI, session, owner, revision trong receiver.
6. Hạn chế dữ liệu nhập ngoài bằng validation.
7. Dùng `FLAG_ONE_SHOT` khi action chỉ nên thực hiện một lần, nhưng vẫn kiểm tra domain.
8. Có kế hoạch thu hồi token và xử lý action đến muộn sau logout.
9. Kiểm thử theo OS/target SDK và trường hợp bị lạm dụng, không chỉ happy path.

### 10.3. Đừng dùng `FLAG_ALLOW_UNSAFE_IMPLICIT_INTENT` để né kiểm tra

Cờ Android 14 này cho phép một số mutable PendingIntent chứa implicit Intent vượt qua kiểm tra hạn chế, nhưng **không phải khuyến nghị an toàn**. App sổ tay nên dùng **explicit component** hoặc immutable nếu không cần fill-in. Không mở rộng quyền để làm tắt lỗi `IllegalArgumentException`.

## 11. Cho phép chia sẻ text qua Sharesheet không cần PendingIntent

Một nút Compose **Chia sẻ ghi chú** thường gửi `Intent.ACTION_SEND` trực tiếp tới Android Sharesheet. Không cần token trì hoãn.

### 11.1. Kotlin chia sẻ text

```kotlin
import android.content.Context
import android.content.Intent

fun shareNoteText(
    context: Context,
    title: String,
    body: String
) {
    val text = title + "\n\n" + body

    val send = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_TEXT, text)
    }

    context.startActivity(
        Intent.createChooser(
            send,
            "Chia sẻ ghi chú qua"
        )
    )
}
```

Không có lời gọi `PendingIntent.get...` → **không cần `FLAG_IMMUTABLE` hay `FLAG_MUTABLE`** trong luồng này.

### 11.2. Compose button

```kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext

@Composable
fun ShareNoteButton(
    title: String,
    body: String,
    canShare: Boolean
) {
    val context = LocalContext.current

    Button(
        enabled = canShare,
        onClick = {
            shareNoteText(context, title, body)
        }
    ) {
        Text("Chia sẻ ghi chú")
    }
}
```

Trong app thực, `canShare` phải đi cùng **kiểm tra session/owner tại lúc bấm** trong ViewModel/repository. Không giữ bản copy nội dung A trong UI rồi tiếp tục chia sẻ sau khi đã đăng xuất A và đăng nhập B.

### 11.3. Chia sẻ có thể không thu hồi được

Khi người dùng chọn app ngoài nhận text, app nhận có thể lưu và chia sẻ tiếp. `PendingIntent.FLAG_IMMUTABLE` ở nơi khác **không** giới hạn quyền của app nhận đối với bản sao đã nhận. Nếu ghi chú riêng tư, cần thông báo rõ phạm vi chia sẻ và tránh gửi âm thầm.

## 12. FileProvider và `FLAG_GRANT_READ_URI_PERMISSION` không liên quan mutability

Khi chia sẻ ảnh/PDF đính kèm, dùng `content://` URI do `FileProvider` tạo, không gửi `file://` path nội bộ.

### 12.1. Kotlin chia sẻ attachment

```kotlin
import android.content.ClipData
import android.content.Context
import android.content.Intent
import android.net.Uri

fun shareAttachment(
    context: Context,
    contentUri: Uri,
    mimeType: String
) {
    require(contentUri.scheme == "content")

    val send = Intent(Intent.ACTION_SEND).apply {
        type = mimeType
        putExtra(Intent.EXTRA_STREAM, contentUri)
        clipData = ClipData.newRawUri(
            "Notebook attachment",
            contentUri
        )
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    context.startActivity(
        Intent.createChooser(
            send,
            "Chia sẻ tệp ghi chú"
        )
    )
}
```

`contentUri` phải xuất phát từ tệp **được phép chia sẻ** sau khi session/owner xác minh. Không chia sẻ một URI tùy ý của app khác hoặc một đường dẫn user tự nhập khi chưa thẩm định.

### 12.2. Cấu hình FileProvider

Ví dụ manifest trong app thật:

```xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="com.example.notebook.files"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/notebook_file_paths" />
</provider>
```

`com.example.notebook.files` là **authority giả định**, phải thay theo applicationId/build variants thực. `@xml/notebook_file_paths` là file cấu hình phải tạo trong project thật với phạm vi thư mục hạn chế; ở bài học này **không tạo thêm file**, chỉ mô tả nội dung cần có.

### 12.3. Không nhầm hai flag

| Câu hỏi | Công cụ |
| --- | --- |
| Bên kích hoạt token có được lấp Intent không? | `FLAG_IMMUTABLE` / `FLAG_MUTABLE` của **PendingIntent**. |
| App nhận tệp có được đọc URI không? | `Intent.FLAG_GRANT_READ_URI_PERMISSION` cùng FileProvider. |
| Có cần PendingIntent trong `ACTION_SEND` trực tiếp? | Không; dùng chooser bình thường. |
| Người đang đăng nhập có được phép chia sẻ file không? | Kiểm tra session/owner và quyền trước khi cấp URI. |
| Khi chia sẻ ra ngoài, có thể thu hồi mọi bản sao không? | Không thể bảo đảm chỉ từ app gửi. |

**Không chọn mutable chỉ vì người dùng chia sẻ file**. URI grant và PendingIntent mutability giải quyết hai loại quyền hoàn toàn khác nhau.


## 13. Custom action của Android Sharesheet: immutable khi callback đã xác định

Android 14 (API 34)+ hỗ trợ **custom actions** trong Sharesheet. Ví dụ khi người dùng chia sẻ một ghi chú, app thêm action **“Ghim ghi chú”**. Action đó gọi một receiver nội bộ với note ID đã xác định, **không cần hệ thống điền thêm dữ liệu**.

### 13.1. Tạo token của action

```kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri

const val ACTION_PIN_NOTE =
    "com.example.notebook.action.PIN_NOTE"

fun pendingPinNote(
    context: Context,
    noteId: String
): PendingIntent {
    require(noteId.isNotBlank())

    val intent = Intent(
        context,
        PinNoteReceiver::class.java
    ).apply {
        action = ACTION_PIN_NOTE
        data = Uri.Builder()
            .scheme("notebook")
            .authority("pin-note")
            .appendPath(noteId)
            .build()
        putExtra(EXTRA_NOTE_ID, noteId)
    }

    return PendingIntent.getBroadcast(
        context,
        0,
        intent,
        PendingIntent.FLAG_IMMUTABLE or
            PendingIntent.FLAG_UPDATE_CURRENT
    )
}
```

`PinNoteReceiver` là một receiver nội bộ phải được triển khai và kiểm tra session/owner/note ID; việc một nút đã được người dùng bấm **không** tự cấp quyền sửa note sau logout.

### 13.2. Gắn action vào chooser API 34+

```kotlin
import android.content.Context
import android.content.Intent
import android.graphics.drawable.Icon
import android.os.Build
import android.service.chooser.ChooserAction

fun shareWithPinAction(
    context: Context,
    noteId: String,
    noteText: String
) {
    val send = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_TEXT, noteText)
    }

    val chooser = Intent.createChooser(
        send,
        "Chia sẻ ghi chú"
    )

    if (Build.VERSION.SDK_INT >=
        Build.VERSION_CODES.UPSIDE_DOWN_CAKE
    ) {
        val action = ChooserAction.Builder(
            Icon.createWithResource(
                context,
                R.drawable.ic_pin
            ),
            "Ghim ghi chú",
            pendingPinNote(context, noteId)
        ).build()

        chooser.putExtra(
            Intent.EXTRA_CHOOSER_CUSTOM_ACTIONS,
            arrayOf(action)
        )
    }

    context.startActivity(chooser)
}
```

**Giả định triển khai:** `R.drawable.ic_pin` là icon có trong dự án; app có `PinNoteReceiver` và giới hạn phiên. Trên Android thấp hơn API 34, chooser bình thường vẫn hoạt động nhưng không thêm custom action. Bài mẫu chỉ minh họa một custom action, không khẳng định mọi phiên bản Sharesheet/thiết bị luôn hiển thị nó.

### 13.3. Vì sao không chọn mutable?

Hệ thống chỉ gọi một PendingIntent đã có action và noteId. Không có text/URI động cần hệ thống điền vào callback này. Dùng immutable là đủ; việc Sharesheet là giao diện do Android quản lý **không tự yêu cầu mutable**.

### 13.4. Không đánh đồng “Ghim” với “Đã chia sẻ”

Nếu người dùng bấm action “Ghim” trong Sharesheet rồi thoát mà không chọn ứng dụng nhận, note có thể đã ghim nhưng **chưa được chia sẻ**. Tách hai sự kiện nghiệp vụ; không ghi telemetry “share success” chỉ vì callback đã được kích hoạt.

## 14. `FLAG_UPDATE_CURRENT`: creator vẫn cập nhật được immutable token

Một hiểu lầm phổ biến:

> “Nếu PendingIntent immutable thì mọi extras sẽ không bao giờ thay đổi.”

Sai. Immutable hạn chế **invoker** bổ sung/sửa semantics qua `send`, chứ **creator** vẫn có thể lấy cùng token và cập nhật extras bằng `FLAG_UPDATE_CURRENT`.

Ví dụ:

```kotlin
val intent = Intent(
    context,
    NoteDetailActivity::class.java
).apply {
    action = "com.example.notebook.OPEN"
    data = Uri.parse("notebook://open-note/note-01")
    putExtra("display_mode", "normal")
}

val first = PendingIntent.getActivity(
    context,
    0,
    intent,
    PendingIntent.FLAG_IMMUTABLE or
        PendingIntent.FLAG_UPDATE_CURRENT
)

val updated = PendingIntent.getActivity(
    context,
    0,
    Intent(intent).putExtra("display_mode", "compact"),
    PendingIntent.FLAG_IMMUTABLE or
        PendingIntent.FLAG_UPDATE_CURRENT
)
```

Nếu identity trùng, creator cập nhật extras token cũ; người đã giữ `first` có thể kích hoạt token với extras mới. Vì thế:

- `IMMUTABLE` không có nghĩa `FLAG_UPDATE_CURRENT` vô hiệu.
- Với nội dung có tính riêng tư/phiên, không cập nhật token cũ để đại diện quyền mới.
- Nếu cần thu hồi quyền đã cấp, cân nhắc `FLAG_CANCEL_CURRENT`, `PendingIntent.cancel()` hoặc kiến trúc authorization/expiry; vẫn phải kiểm tra ở component đích.

### 14.1. Rủi ro `FLAG_UPDATE_CURRENT` khi chỉ khác extras

```text
Notification A: requestCode=0, Intent chỉ có extra noteId=A
Notification B: requestCode=0, Intent chỉ có extra noteId=B
→ Intent.filterEquals() coi hai Intent tương đương.
→ Cùng PendingIntent identity.
→ FLAG_UPDATE_CURRENT đưa extra thành B.
→ Nhấn notification A có thể mở B.
```

**Sửa:** identity phân biệt bằng `data` URI hoặc requestCode được quản lý ổn định. Ví dụ helper `pendingOpenNote` ở mục 7 dùng `data` mang ID opaque.

### 14.2. `requestCode` không phải nơi cất token bí mật

Một số code lấy `noteId.hashCode()` làm requestCode; cách này có thể gây collision. Nếu app yêu cầu tính duy nhất cao, hãy dùng `data` chứa ID ổn định hoặc map requestCode được kiểm soát, và có test nhiều ghi chú song song. Không đưa email, access token hoặc note body vào URI/requestCode.

## 15. Những cờ vòng đời khác không phải cờ mutability

| Flag | Ý nghĩa | Khi dùng | Cẩn thận |
| --- | --- | --- | --- |
| `FLAG_UPDATE_CURRENT` | Creator lấy token có cùng identity và cập nhật extras. | Notification nội dung mới, không cần thu hồi token cũ. | Người giữ token cũ có thể thấy extras mới. |
| `FLAG_CANCEL_CURRENT` | Hủy token tương đương trước đó và tạo token mới. | Muốn vô hiệu token cũ khi đổi quyền/phiên. | Holder cũ có thể gặp `CanceledException`. |
| `FLAG_ONE_SHOT` | Token thường chỉ kích hoạt thành công một lần. | Hành động không nên replay. | Không thay thế kiểm tra nghiệp vụ/idempotency. |
| `FLAG_NO_CREATE` | Tìm token đã có, không tạo token mới. | Kiểm tra/hủy một token cụ thể. | Có thể trả null; phải khớp identity/flags. |
| `FLAG_IMMUTABLE` | Bên kích hoạt không fill-in thay đổi Intent. | Mặc định. | Không ngăn kích hoạt lại token. |
| `FLAG_MUTABLE` | Bên kích hoạt có thể fill-in theo API. | RemoteInput hoặc nhu cầu tương đương. | Giảm phạm vi và cố định component. |

### 15.1. `ONE_SHOT` không làm việc thay authorization

```kotlin
val oneTime = PendingIntent.getBroadcast(
    context,
    17,
    intent,
    PendingIntent.FLAG_IMMUTABLE or
        PendingIntent.FLAG_ONE_SHOT
)
```

Một lần `send()` hợp lệ có thể khiến token tự hủy. Nhưng nếu nghiệp vụ “xóa note” đòi người dùng xác nhận, **ONE_SHOT không thay xác nhận**. Nếu request đã chạy một phần, một token khác hoặc action trực tiếp vẫn có thể tạo side effect; domain phải kiểm soát transaction.

### 15.2. `NO_CREATE` cần match cả flag nhận diện

Để kiểm tra token immutable đã tồn tại:

```kotlin
val existing = PendingIntent.getActivity(
    context,
    0,
    intentWithSameIdentity,
    PendingIntent.FLAG_IMMUTABLE or
        PendingIntent.FLAG_NO_CREATE
)

if (existing != null) {
    existing.cancel()
}
```

`intentWithSameIdentity` phải khớp các trường Identity (action/data/type/component...), requestCode và các flag thuộc identity như immutable/one-shot khi đã dùng. Không mong `NO_CREATE` tìm mọi token bất kỳ chỉ dựa vào extra.

### 15.3. Hủy notification không phải lúc nào cũng đủ

`NotificationManager.cancel(id)` xóa một notification hiển thị, nhưng **không nên coi đó là biện pháp duy nhất thu hồi mọi token đã phát**. Nếu có PendingIntent giữ ở nơi khác, cần chính sách `cancel()` và xác minh quyền tại receiver/activity. Với phiên đã logout, dữ liệu Room phải được bảo vệ ở tầng session cho dù notification còn hay không.

## 16. Android 12+: mutability flag là yêu cầu rõ ràng

Khi ứng dụng target **Android 12/API 31 trở lên**, tạo PendingIntent cần khai báo `FLAG_IMMUTABLE` **hoặc** `FLAG_MUTABLE` trên những hệ điều hành thực thi quy tắc đó.

Nếu tạo thiếu flag trên môi trường áp dụng, có thể thấy `IllegalArgumentException` mô tả target S+ cần xác định mutability.

```kotlin
// Anti-pattern khi target Android 12+:
val pending = PendingIntent.getActivity(
    context,
    0,
    intent,
    PendingIntent.FLAG_UPDATE_CURRENT
)
```

Sửa:

```kotlin
val pending = PendingIntent.getActivity(
    context,
    0,
    intent,
    PendingIntent.FLAG_IMMUTABLE or
        PendingIntent.FLAG_UPDATE_CURRENT
)
```

**Không hiểu sai:** “Phải chỉ rõ mutability” **không** nghĩa “phải chọn mutable”. Với notification mở ghi chú, chọn immutable.

### 16.1. Chú ý API cũ

- `FLAG_IMMUTABLE` có từ API 23.
- `FLAG_MUTABLE` được định nghĩa từ API 31; trước đó hành vi mặc định có thể mutable khi không có immutable.
- Với minSdk thấp, dùng `PendingIntentCompat` từ AndroidX Core (phiên bản tương thích) hoặc nhánh theo `Build.VERSION.SDK_INT` để chọn cờ hợp lệ.
- Không sử dụng một flag mới rồi mặc định mọi OS thấp hơn sẽ diễn giải giống Android 12+.
- Nếu dự án bắt đầu từ minSdk 23+, ví dụ immutable được dùng trực tiếp là phù hợp.

Ví dụ helper với một nhu cầu mutable cụ thể:

```kotlin
import android.app.PendingIntent
import android.os.Build

fun mutableFlagCompat(): Int =
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        PendingIntent.FLAG_MUTABLE
    } else {
        // Trên OS cũ, mutable là mặc định khi
        // không có FLAG_IMMUTABLE.
        0
    }
```

Đặt helper này **chỉ ở những chỗ thực sự cần mutable**. Nếu dùng AndroidX `PendingIntentCompat`, truyền `isMutable` theo hợp đồng thư viện, không tự gộp thêm cờ mutability trái hướng dẫn API đó.

### 16.2. Không “fix” code bằng cách gắn mutable mọi nơi

Một app có nhiều notification, widget, alarm có thể gặp crash khi nâng target. Cách sửa đúng là **kiểm kê từng nơi gọi `PendingIntent.get...`**, xác định mục đích, chọn cờ thích hợp và test. Hành động cần text động là ngoại lệ chứ không phải lý do nới toàn bộ ứng dụng.

## 17. Android 14+: chặn mutable PendingIntent implicit

Trên Android 14/API 34 khi ứng dụng target SDK 34+, việc tạo `PendingIntent` vừa **MUTABLE** vừa chứa **Intent ngầm định (implicit)** bị hệ thống từ chối bằng `IllegalArgumentException` trong trường hợp mà API mô tả.

### 17.1. Ví dụ dễ gặp lỗi

```kotlin
// Anti-pattern:
val implicit = Intent(
    "com.example.notebook.action.REPLY"
)

val token = PendingIntent.getBroadcast(
    context,
    0,
    implicit,
    PendingIntent.FLAG_MUTABLE
)
```

### 17.2. Sửa đích xác

```kotlin
val explicit = Intent(
    context,
    QuickReplyReceiver::class.java
).apply {
    action = ACTION_ADD_QUICK_NOTE
}

val token = PendingIntent.getBroadcast(
    context,
    0,
    explicit,
    PendingIntent.FLAG_MUTABLE
)
```

Không dùng `FLAG_ALLOW_UNSAFE_IMPLICIT_INTENT` để bỏ qua check nếu có thể làm explicit hoặc immutable. Cờ bypass làm yếu mô hình an toàn và không giải quyết việc receiver xử lý input thiếu kiểm soát.

### 17.3. Tường minh component không đồng nghĩa an toàn tuyệt đối

Người giữ token mutable vẫn có thể bổ sung những field phù hợp như RemoteInput. Component phải **validate input** và kiểm tra session/owner, chứ không tin nó chỉ vì tên class của receiver đã được đặt trước.

## 18. Android 14/15: background activity launch khác với mutability

Một số dự án gặp tình huống nhấn một PendingIntent nhưng Activity không mở theo dự tính, rồi thử đổi immutable sang mutable. Đây thường là **sai loại vấn đề**.

- Android 14/API 34 tăng hạn chế khi **sender** muốn cấp đặc quyền khởi chạy Activity từ background thông qua PendingIntent; có cơ chế `ActivityOptions` opt-in trong trường hợp phù hợp.
- Khi target Android 15/API 35+, **creator** cũng không mặc định cấp background activity launch privilege cho token; phải opt-in có chủ đích khi use case thực sự yêu cầu.
- Android 16+ còn bổ sung công cụ chẩn đoán hạn chế background activity launch.
- **Không nên tự nâng đặc quyền** chỉ vì muốn làm một notification mở màn hình bình thường: notification user tap thường đi qua trường hợp mà hệ thống cho phép. Cần kiểm tra đường khởi chạy thực, foreground/background context và documentation đúng target.

### 18.1. Vấn đề và cách giải quyết khác nhau

| Hiện tượng | Thường liên quan | Không nên làm |
| --- | --- | --- |
| Tạo PI thiếu flag crash khi target 31+. | Mutability declaration. | Chọn mutable vô điều kiện. |
| Mutable + implicit crash khi target 34+. | Destination ambiguity. | Bật unsafe implicit flag để né. |
| `RemoteInput` trả text trống. | Mutable cần thiết và RemoteInput key/action. | Đổi contentIntent cũng thành mutable. |
| Activity bị chặn do background launch. | BAL restriction/ActivityOptions. | Đổi cờ mutability để “xin quyền”. |
| Notification không hiển thị. | Channel/POST_NOTIFICATIONS/user settings. | Đổi immutable sang mutable. |

### 18.2. Android 15 và forced-stopped apps

Android 15 có thay đổi trong việc xử lý app ở trạng thái **stopped** (ví dụ sau force-stop): hệ thống có thể **hủy các PendingIntent đang chờ** khi app đi vào trạng thái đó. Vì vậy không lấy `force-stop rồi kích hoạt PI cũ` làm bằng chứng token phải sống vĩnh viễn.

Khi người dùng mở lại app, ứng dụng có thể phải **đăng ký lại** những PendingIntent cần thiết theo hướng dẫn platform. Đừng nhầm:

- **Process bị kill thông thường**: token có thể vẫn dùng được theo thiết kế.
- **Force-stop/stopped state**: các hạn chế/hủy token riêng của hệ điều hành.
- **Uninstall/clear data**: dữ liệu và token liên quan không nên được coi còn.

### 18.3. Không bảo đảm PI luôn mở màn hình

Thành công của `PendingIntent.getActivity` phụ thuộc thêm vào lifecycle/task/back stack, session, màn hình khóa, quyền/notification settings và các hạn chế OS. `FLAG_IMMUTABLE` chỉ giải quyết **khả năng bị sửa khi kích hoạt**.

## 19. Đăng xuất, đổi tài khoản và PendingIntent đang tồn tại

Giả sử ứng dụng có hai tài khoản trên thiết bị:

| Tài khoản | Ghi chú | Trạng thái |
| --- | --- | --- |
| **A** | `note-A` | Có trên Room, chưa đồng bộ. |
| **B** | `note-B` | Có trên Room, đã đồng bộ. |

Khi A đang đăng nhập, app tạo notification mở `note-A` và action reply cho `note-A`. Sau đó A **đăng xuất**, B đăng nhập. Nếu user nhấn notification cũ:

- **Không** được mở body của note-A trong phiên B.
- **Không** được dùng token B để gửi reply/sync note-A.
- **Không** được xem extra `noteId=A` là bằng chứng B có quyền.
- Nếu app giữ dữ liệu A cục bộ, phải khóa theo policy; nếu xóa A, hiển thị trạng thái đã không còn.
- Có thể hủy notification/PI A khi logout nhưng vẫn **bắt buộc kiểm tra** ở component đích vì một token/action có thể đến muộn.

### 19.1. Domain check ở receiver/activity

```kotlin
sealed interface NoteAccess {
    data object Allowed : NoteAccess
    data object SignedOut : NoteAccess
    data object WrongAccount : NoteAccess
    data object Missing : NoteAccess
}

fun evaluateNoteAccess(
    activeAccountId: String?,
    noteOwnerId: String?,
    noteExists: Boolean
): NoteAccess =
    when {
        activeAccountId == null ->
            NoteAccess.SignedOut

        !noteExists ->
            NoteAccess.Missing

        noteOwnerId != activeAccountId ->
            NoteAccess.WrongAccount

        else ->
            NoteAccess.Allowed
    }
```

Đây là **policy đơn giản để dạy cách phân loại**. Trong app thật, session authorization/Room query phải được kiểm tra trong data layer, cùng ranh giới transaction/lifecycle hợp lý; không gọi pure function rồi dùng một note object từ cache A mà chưa xác thực lại.

### 19.2. URL/URI không được coi là quyền

Uri như `notebook://open-note/note-A` chỉ giúp **định danh** note. Nó không phải token authorization để mở bất kỳ note nào. Deep link/notification ID có thể bị đoán, chia sẻ hoặc tồn tại sau phiên.

### 19.3. UI cần thông báo chính xác

Nếu user B nhấn action A, thông báo phù hợp:

> “Ghi chú không thuộc tài khoản đang đăng nhập. Hãy chọn đúng tài khoản để tiếp tục.”

Không hiển thị nội dung A trong thông báo lỗi. Nếu đã logout, đưa về màn hình login/chọn account theo UX mà không tạo vòng điều hướng về màn hình ghi chú cũ.

## 20. Không tiết lộ quyền truy cập qua `getCreatorPackage`

`PendingIntent.getCreatorPackage()` cho biết **ứng dụng tạo token**, không cho biết ai đã chuyển token đó tới bạn. Một ứng dụng có thể nhận token từ app khác rồi chuyển tiếp tiếp.

Vì vậy:

- Không dùng `getCreatorPackage()` làm bằng chứng bên vừa trao token là một package đáng tin.
- Không coi token mutable nhận từ app khác là hành động có thể sửa trong ứng dụng bạn mà không kiểm tra.
- Không giả định một token có thể được “đảo ngược” để xem toàn bộ nội dung Intent và quyền.
- Nếu app bạn đang tạo token cho app/hệ thống khác, kiểm tra **mức quyền mà token trao**, không chỉ danh tính creator (vốn là chính bạn).

### 20.1. Nếu ứng dụng nhận PendingIntent của bên khác

Đó là một trường hợp khác với bài tập chính. Hãy giới hạn khả năng dùng token, xét nguồn/giao thức tin cậy và chỉ kích hoạt khi có lý do rõ. Token không tự chứng minh người gửi trực tiếp là bên đã tạo ra nó.

## 21. Kiểm tra mục đích ở tầng ViewModel thay vì rải flags trong UI

Compose chỉ cần phát event nghiệp vụ:

```kotlin
sealed interface NoteEvent {
    data class Open(val id: String) : NoteEvent
    data class Share(val id: String) : NoteEvent
    data class QuickReply(val id: String) : NoteEvent
}
```

Tầng nền/notification factory mới tạo PendingIntent theo policy. UI không cần nhập `Mutable`/`Immutable` dưới dạng checkbox cho người dùng cuối, và không nên quyết định bảo mật chỉ từ trạng thái Compose.

### 21.1. Nơi tạo token phù hợp

- `NotificationFactory` nhận note ID/metadata an toàn, tạo `contentIntent` và actions.
- `ShareController` xây `ACTION_SEND`/`createChooser` sau khi xác thực nội dung được chia sẻ.
- `ViewModel` quản lý state qua Room/Flow, không giữ `PendingIntent` như nguồn dữ liệu bền vững.
- `Receiver` xử lý event với quyền kiểm tra lại.
- `WorkManager` xử lý các công việc đồng bộ dài, không phải mỗi lần bấm notification tự gửi network trong receiver.

### 21.2. Với dữ liệu offline

Mất Internet không làm receiver được phép bỏ qua session guard. Một action reply có thể được **lưu vào Room cục bộ** khi tài khoản vẫn hợp lệ, đánh dấu pending và để WorkManager gửi khi có mạng. Nếu tài khoản đã logout thì không tiếp tục ghi vào note của account đó theo token cũ.

### 21.3. Không đẩy nội dung nhạy cảm vào token

Nên truyền:

```text
opaque note ID
action code
request identity
```

Không nên nhét:

```text
full note body
refresh token
access token
password
toàn bộ data file
```

vào `PendingIntent` extras/data URI, notification extras, unique tag hoặc log. Nếu cần nội dung thực, component đích truy vấn Room sau khi xác minh quyền.


## 22. Unit test chính sách chọn immutable/mutable

Phần chọn cờ là **quy tắc nghiệp vụ** có thể test trên JVM, không cần thiết bị. Hàm `chooseMutability` ở mục 6 không phụ thuộc Android.

### 22.1. Test từng loại action

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class PendingIntentChoiceTest {

    @Test
    fun openingNoteIsImmutable() {
        assertEquals(
            MutabilityChoice.IMMUTABLE,
            chooseMutability(
                NotePendingPurpose.OPEN_NOTE
            )
        )
    }

    @Test
    fun markingReadIsImmutable() {
        assertEquals(
            MutabilityChoice.IMMUTABLE,
            chooseMutability(
                NotePendingPurpose.MARK_READ
            )
        )
    }

    @Test
    fun chooserPinIsImmutable() {
        assertEquals(
            MutabilityChoice.IMMUTABLE,
            chooseMutability(
                NotePendingPurpose.CHOOSER_PIN_NOTE
            )
        )
    }

    @Test
    fun inlineReplyIsMutable() {
        assertEquals(
            MutabilityChoice.MUTABLE,
            chooseMutability(
                NotePendingPurpose.INLINE_REPLY
            )
        )
    }

    @Test
    fun retrySyncIsImmutable() {
        assertEquals(
            MutabilityChoice.IMMUTABLE,
            chooseMutability(
                NotePendingPurpose.RETRY_SYNC
            )
        )
    }
}
```

**Giới hạn:** Test này xác minh **policy**, không chứng minh Android đã tạo đúng token, notification đã hiển thị hay receiver đã nhận kết quả RemoteInput. Cần test thành phần và thiết bị riêng.

### 22.2. Test quyền mở note sau chuyển tài khoản

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class NoteAccessPolicyTest {

    @Test
    fun ownerCanOpenExistingNote() {
        assertEquals(
            NoteAccess.Allowed,
            evaluateNoteAccess(
                activeAccountId = "user-a",
                noteOwnerId = "user-a",
                noteExists = true
            )
        )
    }

    @Test
    fun wrongOwnerMustNotOpenNote() {
        assertEquals(
            NoteAccess.WrongAccount,
            evaluateNoteAccess(
                activeAccountId = "user-b",
                noteOwnerId = "user-a",
                noteExists = true
            )
        )
    }

    @Test
    fun loggedOutMustNotOpenCachedNote() {
        assertEquals(
            NoteAccess.SignedOut,
            evaluateNoteAccess(
                activeAccountId = null,
                noteOwnerId = "user-a",
                noteExists = true
            )
        )
    }

    @Test
    fun deletedNoteIsNotOpened() {
        assertEquals(
            NoteAccess.Missing,
            evaluateNoteAccess(
                activeAccountId = "user-a",
                noteOwnerId = null,
                noteExists = false
            )
        )
    }
}
```

Không dừng ở pure test: app thật phải kiểm tra trong repository/Room theo account đã xác thực. Một boolean `NoteAccess.Allowed` cũ vẫn có thể stale khi user logout giữa kiểm tra và thao tác ghi.

## 23. Instrumented test tạo PendingIntent trên Android

Các tính chất thật của `PendingIntent` thuộc nền tảng Android, nên cần instrumented test trên emulator/thiết bị với target SDK rõ ràng.

### 23.1. Kiểm tra `isImmutable` trên API 31+

Android cung cấp `PendingIntent.isImmutable()` từ API 31. Ví dụ:

```kotlin
import android.content.Context
import android.os.Build
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class PendingIntentMutabilityTest {

    @Test
    fun openingNoteIsImmutable() {
        assumeTrue(
            Build.VERSION.SDK_INT >=
                Build.VERSION_CODES.S
        )

        val context =
            ApplicationProvider.getApplicationContext<Context>()

        val pi = pendingOpenNote(
            context,
            "test-immutable-001"
        )

        assertTrue(pi.isImmutable)
        pi.cancel()
    }

    @Test
    fun inlineReplyMustBeMutable() {
        assumeTrue(
            Build.VERSION.SDK_INT >=
                Build.VERSION_CODES.S
        )

        val context =
            ApplicationProvider.getApplicationContext<Context>()

        val pi = pendingQuickReply(
            context,
            "test-mutable-001"
        )

        assertFalse(pi.isImmutable)
        pi.cancel()
    }
}
```

**Yêu cầu fixture:** `NoteDetailActivity`, `QuickReplyReceiver` tồn tại trong test app; minSdk/target/manifest hợp lệ, helper tạo PendingIntent đã được đưa vào project. `assumeTrue` khiến ca bị skip trên API thấp hơn 31, không phải PASS về tính chất đó trên thiết bị cũ.

### 23.2. Test tính phân biệt của nhiều note

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals

val a = pendingOpenNote(
    context,
    "test-note-A"
)

val b = pendingOpenNote(
    context,
    "test-note-B"
)

val aAgain = pendingOpenNote(
    context,
    "test-note-A"
)

assertNotEquals(a, b)
assertEquals(a, aAgain)

a.cancel()
b.cancel()
```

Đây là đoạn **bên trong test instrumented đã có `context`**. Do hai note có `data` khác nhau, chúng phải có token identity khác nhau. Hai request tới cùng note có cùng identity và cờ thì có thể trả token tương đương. Nếu code chỉ đổi extras mà không đổi identity, test sẽ dễ phát hiện lỗi mở nhầm note.

### 23.3. Test receiver chứ không test chỉ token

Để kiểm tra action `MarkRead`:

1. Dựng Room test có note A và B.
2. Tạo PI bất biến cho A.
3. Kích hoạt PI trong fixture được phép.
4. Chờ receiver xử lý xong bằng callback/test gate phù hợp.
5. Đọc Room để xác nhận **chỉ A** được đánh dấu đã đọc.
6. Đổi account thành B, kích hoạt PI A còn tồn tại.
7. Xác nhận A **không** bị sửa trong phiên B.

Test không được dùng một receiver chỉ tăng biến RAM rồi kết luận đã kiểm chứng Room hoặc quyền truy cập.

### 23.4. Kiểm tra `getActivity` và điều hướng

Với notification mở note:

- Tạo note A và B có title dễ phân biệt.
- Tạo hai notification, dùng `pendingOpenNote` tương ứng.
- Nhấn A, xác minh màn hình/Room hiển thị A.
- Back, nhấn B, xác minh hiển thị B.
- Thử thay đổi thứ tự tạo notification để phát hiện collision với `FLAG_UPDATE_CURRENT`.
- Xoay màn hình/khởi tạo lại Activity: dữ liệu vẫn truy vấn từ Room.

Không dùng `assertEquals(title, extra)` làm chứng cứ nếu màn hình thực tế không đọc database.

## 24. Kiểm thử RemoteInput thực và dữ liệu không tin cậy

Một test giả lập chỉ gọi `pendingQuickReply` và thấy `isImmutable == false` **chưa chứng minh text người dùng sẽ được lưu**. Cần đi qua notification/RemoteInput và receiver thật.

### 24.1. Chuỗi kiểm tra

```text
Tạo note A trong Room
    → Hiển thị notification có RemoteInput action
    → Nhập "Thêm vào biên bản"
    → Android kích hoạt Mutable PendingIntent
    → QuickReplyReceiver đọc kết quả
    → Validate session và note A
    → Repository ghi Room transaction
    → UI đọc lại note A có nội dung mới
```

**Lưu ý:** Receiver ví dụ mục 9 mới minh họa đọc input, chưa implement ghi Room. Để test E2E thành công phải bổ sung adapter xử lý dữ liệu trước; không tự điền PASS khi chỉ có skeleton.

### 24.2. Các ca kiểm thử input

| Dữ liệu nhập | Kỳ vọng |
| --- | --- |
| `Thêm vào biên bản` | Lưu đúng note A khi session A hợp lệ. |
| Chuỗi rỗng | Từ chối/không sửa note. |
| Chỉ khoảng trắng | Từ chối/không sửa note. |
| 1.001 ký tự với giới hạn 1.000 | Từ chối theo policy bài. |
| `Đà Lạt 🌿` | Giữ Unicode đúng khi lưu/đọc Room. |
| Chuỗi chứa `' " < >` | Xử lý như **text**, không thành SQL/HTML command. |
| A đã logout, B đang active | Không append vào note A. |
| Note ID không tồn tại | Trạng thái Missing/không ghi. |
| Gửi lại cùng action | Chống lặp theo policy (không nhân đôi trái ý muốn). |

### 24.3. Test mutable fill-in theo mức an toàn

Một instrumented test chuyên sâu có thể truyền `fillInIntent` chứa extras bổ sung tới token mutable:

```kotlin
import android.content.Intent

val extraIntent = Intent().apply {
    putExtra("untrusted_key", "caller-supplied")
}

// Chỉ thực hiện trong fixture test, với Receiver đã
// được instrument và có thể quan sát kết quả.
// pendingQuickReply(context, noteId).send(context, 0, extraIntent)
```

Nhưng **không lấy việc thấy extra mới trong receiver làm quyền được tin tưởng**. Test phải kiểm tra receiver không dùng `untrusted_key` để chọn account hoặc chuyển đích xử lý. Với `FLAG_IMMUTABLE`, fill-in Intent của invoker bị bỏ qua theo hợp đồng platform; xác minh bằng receiver test khi cần.

### 24.4. Dọn token test

Kết thúc test, hủy các PI test đã tạo, dọn notification và chỉ xóa **database test riêng**. Không gọi clear data hoặc xóa Room của ứng dụng người dùng thật khi mục tiêu chỉ là một test mutability.

## 25. Test Sharesheet và FileProvider không trộn với PendingIntent

Một ma trận kiểm tra luồng chia sẻ:

| Bài test | Loại API | Kỳ vọng |
| --- | --- | --- |
| Chia sẻ text tiêu đề/nội dung | `ACTION_SEND`, chooser | Có chooser; payload text đúng sau khi user xác nhận. |
| Chia sẻ PDF attachment | `ACTION_SEND` + `content://` | App nhận đọc được URI trong phạm vi grant. |
| File đã bị xóa trước chia sẻ | FileProvider/Room | Báo Missing, không phát URI trỏ sai. |
| User B cố chia sẻ file note A | Session/owner guard | Từ chối; không cấp URI grant. |
| Chia sẻ text trên Android cũ hơn 34 | Chooser thường | Chia sẻ được; không phụ thuộc custom action. |
| Custom action “Ghim” trên Android 34+ | `ChooserAction` + immutable PI | Receiver đúng note, không cần mutable. |
| Nhấn “Ghim” rồi đóng chooser | Callback riêng | Không tự báo dữ liệu đã gửi cho app khác. |
| App nhận muốn giữ file lâu hơn thời hạn grant | URI grant/lifecycle | Xử lý theo phạm vi grant, không mặc định quyền vĩnh viễn. |

### 25.1. Kiểm thử URI grant

Dùng một app nhận test có thể mở `contentUri` và đọc một tệp fixture. Không cần mở rộng grant tới cả storage. Sau đó thử app không nhận grant hoặc URI không thuộc phạm vi cho phép và xác minh quyền bị từ chối như mong đợi.

### 25.2. Không tự động lộ body từ notification

Kiểm tra lock screen/cài đặt hiển thị nội dung riêng tư. Dù PendingIntent immutable, phần text title/body đã được đặt vào notification có thể bị người khác đọc trên màn hình khóa nếu app/thiết bị cấu hình như vậy.

## 26. Ma trận tương thích OS và target SDK

Nên kiểm thử trên các tổ hợp có liên quan với ứng dụng thay vì chỉ một máy duy nhất.

| Thiết bị | target SDK của app | Điểm kiểm tra |
| --- | --- | --- |
| Android 11/API 30 | 30 hoặc cao hơn trong phạm vi tương thích | Hành vi mutable legacy, flag immutable nếu API hỗ trợ. |
| Android 12/API 31 | 31+ | Thiếu mutability flag bị từ chối theo quy tắc target. |
| Android 13/API 33 | 33+ | Mutability; notification permission/channels. |
| Android 14/API 34 | 34+ | Mutable + implicit Intent bị chặn; custom chooser action. |
| Android 15/API 35 | 35+ | Creator background activity launch privilege; stopped state và token. |
| Android 16/API 36 hoặc phiên bản mới hơn nếu thuộc ma trận hỗ trợ | Theo target thực tế | Re-test quyền nền, notification và security behavior thay đổi. |

**Không giả định** thiết bị chạy Android 11 có thể áp dụng toàn bộ kiểm tra Android 14, hoặc chỉ thay `targetSdkVersion` là đủ nếu emulator vẫn ở phiên bản cũ. Ghi rõ **OS API level** và **target SDK** trong báo cáo.

### 26.1. Báo cáo loại lỗi chính xác

Nếu một test thiếu quyền hiển thị notification, ghi **NOT RUN/BLOCKED: NOTIFICATION_PERMISSION** hoặc lỗi tương ứng, không báo “IMMUTABLE_FAIL” khi notification thậm chí chưa hiện ra.

Nếu test mutable+implicit bị hệ thống chặn ở Android 14+ target 34+, đó là một **negative test PASS**: hệ thống đang ngăn pattern nguy hiểm, không phải yêu cầu tắt kiểm tra.

## 27. Ma trận nghiệm thu theo chức năng và bảo mật

Fixture độc lập sử dụng ba note:

| Note | Owner | Title | Status |
| --- | --- | --- | --- |
| **N-A** | `user-a` | `Lịch họp A` | `pendingSync=true`. |
| **N-B** | `user-a` | `Lịch họp B` | `pendingSync=false`. |
| **N-C** | `user-b` | `Sổ tay riêng B` | `pendingSync=false`. |

**Các tình huống mặc định độc lập.** Một ca kết thúc bằng logout/xóa note không được tự động làm precondition cho ca sau trừ khi bảng ghi rõ.

| Mã | Điều kiện | Hành động | Kết quả mong đợi |
| --- | --- | --- | --- |
| **PI-01** | A đăng nhập, N-A tồn tại. | Nhấn notification mở A. | Mở N-A, immutable token. |
| **PI-02** | A đăng nhập, N-B tồn tại. | Nhấn notification mở B. | Mở N-B, không mở nhầm A. |
| **PI-03** | A có hai notification N-A/N-B. | Tạo B sau A, nhấn A. | Đúng A, không collision extras. |
| **PI-04** | A đăng nhập. | Nhấn “Đánh dấu đã xem” của N-A. | Receiver xử lý N-A, immutable. |
| **PI-05** | A đăng nhập. | Dùng RemoteInput thêm text vào N-A. | Mutable, text được validate/lưu Room. |
| **PI-06** | A đăng nhập. | Gửi RemoteInput rỗng. | Không ghi. |
| **PI-07** | A đăng nhập. | Gửi text quá giới hạn. | Không ghi hoặc báo validation lỗi. |
| **PI-08** | A đăng nhập. | Gửi text Unicode. | Không mất ký tự khi lưu/đọc. |
| **PI-09** | A đã logout, N-A notification còn. | Nhấn Open N-A. | Yêu cầu login/từ chối, không lộ note. |
| **PI-10** | B đăng nhập, N-A notification còn. | Nhấn action MarkRead N-A. | Không thay đổi note A. |
| **PI-11** | B đăng nhập, N-A reply còn. | Dùng RemoteInput gửi text. | Không append vào A hoặc C. |
| **PI-12** | Có token immutable đang sống. | Invoker cung cấp fill-in khác. | Không được thay đổi intent semantics. |
| **PI-13** | Có token mutable explicit. | Invoker cung cấp RemoteInput. | Data được nhận nhưng không được tin quyền. |
| **PI-14** | target 34+, OS 34+. | Cố tạo mutable implicit token. | Bị chặn; không dùng unsafe bypass. |
| **PI-15** | App target 31+, OS 31+. | Tạo PI không có mutability flag. | Bị từ chối theo quy tắc platform. |
| **PI-16** | App minSdk 23+. | Tạo PI immutable đúng. | Không bị crash do flag. |
| **PI-17** | N-A có PI one-shot. | Kích hoạt hai lần. | Lần sau bị từ chối theo cơ chế one-shot. |
| **PI-18** | Có PI bất biến với stable identity. | Creator dùng UPDATE_CURRENT. | Extras có thể được creator cập nhật; invoker không tự sửa. |
| **PI-19** | Có PI đang tồn tại. | Tìm bằng NO_CREATE đúng identity. | Tìm được token. |
| **PI-20** | PI đã hủy. | Gửi lại. | `CanceledException` hoặc xử lý thất bại theo API. |
| **PI-21** | A đăng nhập. | Chia sẻ N-A text. | Chooser có text, không cần PI. |
| **PI-22** | A có attachment hợp lệ. | Chia sẻ qua FileProvider. | App nhận đọc URI qua grant. |
| **PI-23** | B đăng nhập. | Cố chia sẻ attachment A. | Từ chối, không cấp URI. |
| **PI-24** | Android 34+. | Nhấn custom action ghim N-A. | Callback immutable, ghim đúng N-A. |
| **PI-25** | Android thấp hơn 34. | Mở chooser. | Chia sẻ bình thường không cần custom action. |
| **PI-26** | Notification bị tắt trong Settings. | Yêu cầu notification. | Không hiển thị; phân loại permission, không kết luận mutability lỗi. |
| **PI-27** | App nhận PI từ bên khác. | Kiểm tra creatorPackage. | Không suy ra ai đã chuyển token đến. |
| **PI-28** | Android 15, app bị force-stop. | Dùng token cũ. | Theo stopped-state policy; không hứa token còn. |
| **PI-29** | App tắt mạng. | MarkRead/QuickReply local. | Nếu session hợp lệ, ghi Room; sync WorkManager chờ mạng. |
| **PI-30** | N-A bị xóa. | Nhấn notification mở N-A. | Không crash; hiển thị Missing phù hợp. |

### 27.1. Mỗi test cần bằng chứng đúng tầng

- PI-01/02/03: nội dung được render từ Room, đúng note ID.
- PI-04/05/06/08: query Room để đối chiếu kết quả.
- PI-09/10/11/23: không có truy cập trái phép hoặc thao tác chéo account.
- PI-12/13/14/15: kiểm chứng hành vi platform trên OS và target phù hợp.
- PI-17/18/19/20: quan sát token identity/lifecycle.
- PI-21/22/24/25: chooser và app nhận/callback hoạt động đúng.
- PI-26/28: phân loại permission/stopped state đúng, không gắn nhầm vào immutable.

**Không công bố đã vượt qua toàn bộ 30 ca chỉ vì unit test `chooseMutability` PASS.**

## 28. Các lỗi thực tế và phương án xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| App crash khi tạo PI target Android 12+. | Thiếu mutability flag. | Chọn immutable/mutable theo use case. |
| Tạo mutable PI Android 14+ bị IllegalArgumentException. | Intent implicit. | Explicit component; không dùng unsafe bypass. |
| Chạm notification N-A mở N-B. | Hai PI chỉ khác extras; UPDATE_CURRENT trùng identity. | Thêm data URI hoặc requestCode ổn định khác. |
| Notification mở note được nhưng reply mất text. | RemoteInput action PI immutable hoặc key sai. | Mutable **chỉ** cho reply; kiểm tra RemoteInput key. |
| Cho reply mutable thì app khác sửa được note bất kỳ. | Receiver tin extras và thiếu session/owner. | Explicit receiver, validate, authorize. |
| Notification chạm rồi không thấy Activity. | BAL/notification/channel/Intent/back stack. | Kiểm tra đúng nhóm lỗi, không đổi mutable tùy tiện. |
| App bị logout nhưng notification vẫn mở body A. | Không guard tại thời điểm nhận. | Kiểm tra phiên và owner ở repository/Activity. |
| User B gửi reply vào note A. | Còn token A và receiver dùng current token B. | Scope account, hủy notification và chặn cross-account. |
| Action MarkRead bị thực hiện hai lần. | Token có thể replay. | Idempotent data operation, ONE_SHOT nếu hợp đồng cần. |
| ONE_SHOT nhưng double action vẫn ghi hai lần. | Có nhiều token hoặc thiếu idempotency nghiệp vụ. | Kiểm tra event uniqueness và transaction. |
| CANCEL_CURRENT làm notification cũ không hoạt động. | Token cũ bị hủy theo thiết kế. | Cập nhật notification/UX, xử lý CanceledException. |
| UPDATE_CURRENT làm thay đổi extras trong token cũ. | Creator có quyền update dù immutable. | Giữ identity đúng, không reuse giữa quyền khác. |
| NO_CREATE luôn null. | Không match requestCode, action/data, flags. | So khớp toàn bộ identity. |
| Chia sẻ text mà code đòi FLAG_MUTABLE. | Nhầm ACTION_SEND với PendingIntent. | Dùng chooser Intent trực tiếp. |
| Chia sẻ file bị SecurityException. | Thiếu `FLAG_GRANT_READ_URI_PERMISSION`/ClipData/provider mapping. | Kiểm tra FileProvider authority/grant/paths. |
| App nhận thấy URI nhưng không mở được. | Quyền/grant hết hạn hoặc file không còn. | Test app nhận và vòng đời URI. |
| File URI chứa đường dẫn private. | Dùng `file://` hoặc public path không an toàn. | Dùng FileProvider content URI. |
| Chia sẻ xong báo “Đã gửi thành công”. | Chooser opened không đồng nghĩa app nhận thành công. | Chọn nhãn trạng thái trung thực. |
| Sharesheet custom action không xuất hiện. | OS dưới 34, resource/config/target khác. | Guard API, test trên API 34+. |
| Bấm custom action nhưng note không ghim. | Receiver chưa triển khai/không có quyền. | Xác minh callback, Room update. |
| App tạo notification nhưng không thấy. | Notification permission hoặc channel thiếu. | Android 13+ POST_NOTIFICATIONS, settings. |
| Token cũ không sống sau force-stop Android 15. | Stopped-state behavior. | Đăng ký lại khi app được khởi chạy phù hợp. |
| Receiver được export nhầm. | Manifest cấu hình không chặt. | Dùng `android:exported=false` cho nội bộ. |
| Receiver chặn main thread. | Gọi IO/network trực tiếp trong onReceive. | goAsync ngắn hoặc WorkManager cho việc bền vững. |
| App log ra text ghi chú từ URI/extras. | Debug logging không lọc dữ liệu. | Chỉ log event type/opaque ID đã làm mờ. |
| App nhầm creatorPackage với caller. | Không hiểu token được chuyển tiếp. | Creator không cho biết sender trực tiếp. |
| Gửi token mutable cho app không tin cậy. | Cấp quyền quá rộng. | Giảm phạm vi, explicit, immutable khi được. |
| Test policy PASS nhưng thiết bị bị lỗi. | Chưa test Android platform/target. | Instrumented/E2E test đúng ma trận. |

### 28.1. Thứ tự gỡ lỗi có ích

1. **Có thật sự cần PendingIntent** hay chỉ cần `ACTION_SEND` trực tiếp?
2. Component đích là Activity/Receiver/Service nào?
3. Có cần framework thêm dữ liệu khi kích hoạt không?
4. Nếu không, đã chọn immutable chưa?
5. Nếu cần mutable, Intent đã explicit chưa?
6. OS API level và target SDK đang test là gì?
7. Có chỗ nào gộp đồng thời mutable + immutable không?
8. Có duplicate identity vì extras bị loại khỏi `filterEquals` không?
9. `FLAG_UPDATE_CURRENT` có làm token cũ đổi extras không?
10. Action nào có nguy cơ replay, cần ONE_SHOT/idempotency không?
11. Notification permission/channel hợp lệ chưa?
12. Nếu Activity không mở, có liên quan BAL/back stack không?
13. Với RemoteInput, key và kết quả được đọc đúng chưa?
14. Receiver có xác minh account, session và note owner không?
15. Với FileProvider, URI grant và file paths có đúng không?
16. Nếu vừa logout, action cũ có bị chặn ở data layer không?
17. Đã test sai owner, note đã xóa và input không hợp lệ chưa?
18. Có kết quả nào chưa chạy mà báo PASS không?


## 29. Bài thực hành: chọn cờ đúng cho ứng dụng sổ tay

**Bối cảnh:** Nhóm đang phát triển một sổ tay Android bằng Kotlin và Jetpack Compose. Ghi chú được lưu trong Room, có `ViewModel`/Flow để hiển thị và WorkManager đồng bộ khi có mạng. Ứng dụng có tính năng chia sẻ text/file, thông báo “Mở ghi chú”, đánh dấu đã xem và thêm nội dung từ notification bằng `RemoteInput`.

### 29.1. Dữ liệu đầu vào

Giả định tài khoản thử:

| Thuộc tính | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Account A | `user-a` | Tài khoản đang đăng nhập ở đầu mỗi ca. |
| Account B | `user-b` | Tài khoản khác trên thiết bị. |
| Note A1 | `note-A-01` | Ghi chú của A, title `Lịch họp A`. |
| Note A2 | `note-A-02` | Ghi chú của A, title `Bản nháp A`. |
| Note B1 | `note-B-01` | Ghi chú của B, title `Sổ tay riêng B`. |
| Extra ID | `EXTRA_NOTE_ID` | Chỉ mang định danh, không phải quyền. |
| RemoteInput key | `KEY_NOTE_REPLY` | Text mới do người dùng nhập. |
| Target chính | **API 34+** trong nhóm ca liên quan | Kiểm tra mutable implicit và Sharesheet custom action. |
| OS chính | **Android 14/API 34** | Những ca cần OS khác ghi riêng. |

Tại đầu mỗi ca, database fixture được đưa về trạng thái đã định, trừ khi ca mô tả chuỗi nhiều bước. **Không cộng dồn việc đã logout hoặc xóa note từ một ca sang ca khác.**

### 29.2. Sáu yêu cầu thiết kế

**Yêu cầu E1 – Mở ghi chú từ notification**

Người dùng nhận hai notification cho `note-A-01` và `note-A-02`. Nhấn mỗi notification phải mở đúng note, kể cả khi cả hai dùng `requestCode = 0`. Hãy chọn mutability, loại `PendingIntent.get...`, identity và cách kiểm tra session.

**Yêu cầu E2 – Đánh dấu đã xem**

Notification có nút đánh dấu đã xem, không nhận text mới. Hãy chọn mutability, component đích, cách chống double-tap và điều gì xảy ra khi người dùng đã logout.

**Yêu cầu E3 – Thêm dòng nhanh**

User nhập `“Đã cập nhật kế hoạch”` trong action `RemoteInput`. Hãy chọn mutability, mục đích của field được bổ sung, receiver và đường lưu Room. Nếu user đổi từ A sang B trước khi gửi, phải làm gì?

**Yêu cầu E4 – Chia sẻ text và file**

Từ Compose, user chọn chia sẻ body của A1 hoặc PDF đính kèm A2 qua Android Sharesheet. Hãy giải thích có cần PendingIntent không, cách dùng `FileProvider` và trách nhiệm cấp quyền URI.

**Yêu cầu E5 – Custom action trên Sharesheet**

Trên Android 14+, muốn thêm nút **“Ghim ghi chú”** có callback về receiver của app. Hãy chọn mutability, kiểm tra `ChooserAction` và giải thích “Ghim” không phải “đã chia sẻ”.

**Yêu cầu E6 – Android API/target thay đổi**

Sau khi nâng `targetSdk`, app gặp crash vì thiếu mutability flag; một token mutable+implicit lại crash trên Android 14. Hãy xác định **hai nguyên nhân độc lập** và hướng sửa không mở rộng quyền.

### 29.3. Phiếu thiết kế

| Ca | API/loại Intent | IMMUTABLE/MUTABLE/Không PI | Identity | Kiểm tra bắt buộc |
| --- | --- | --- | --- | --- |
| E1 | [Điền] | [Điền] | [Điền] | [Điền] |
| E2 | [Điền] | [Điền] | [Điền] | [Điền] |
| E3 | [Điền] | [Điền] | [Điền] | [Điền] |
| E4 | [Điền] | [Điền] | [Điền] | [Điền] |
| E5 | [Điền] | [Điền] | [Điền] | [Điền] |
| E6 | [Điền] | [Điền] | [Điền] | [Điền] |

### 29.4. Nhiệm vụ lập trình

1. Viết enum `NotePendingPurpose` và hàm `chooseMutability`.
2. Tạo helper `pendingOpenNote` bằng `getActivity` và explicit Activity.
3. Dùng `data` URI hoặc requestCode được quản lý để bảo đảm note-A-01/A-02 có token identity khác.
4. Tạo `pendingMarkRead` bằng `getBroadcast` và receiver nội bộ.
5. Tạo `pendingQuickReply` bằng `FLAG_MUTABLE`, explicit receiver và RemoteInput action.
6. Trong receiver, validate input và phiên; kết quả hợp lệ phải lưu bằng repository/Room.
7. Dùng `NotificationCompat.Builder` để gắn contentIntent + hai actions.
8. Dùng Compose button để mở `Intent.ACTION_SEND` cho text ghi chú.
9. Với PDF attachment, xây `contentUri` từ FileProvider sau khi kiểm tra quyền và thêm URI read grant.
10. Trên Android 14+, thêm custom chooser action dùng immutable PendingIntent.
11. Viết unit test policy; instrumented test `isImmutable`/identity.
12. Tạo test session A logout → B login rồi nhấn notification A còn tồn tại.
13. Kiểm tra Android 12/14 target tương ứng để không còn crash.
14. Thực hiện ít nhất một E2E test trên thiết bị thực hoặc emulator đã cấu hình thông báo/permissions phù hợp.
15. Ghi biên bản PASS/FAIL/NOT RUN, không tự đánh PASS chỉ vì code đã viết.

### 29.5. Biên bản QA

| Kiểm tra | Kết quả mong đợi | Quan sát | PASS/FAIL/NOT RUN |
| --- | --- | --- | --- |
| Token open note là immutable | Có | [Điền] | [Điền] |
| Token mark read là immutable | Có | [Điền] | [Điền] |
| Token RemoteInput là mutable | Có | [Điền] | [Điền] |
| Hai note không dùng nhầm token | N-A và N-B mở riêng | [Điền] | [Điền] |
| Reply tới đúng note | Room ghi đúng | [Điền] | [Điền] |
| Empty/long reply bị xử lý phù hợp | Không sửa sai | [Điền] | [Điền] |
| Logout chặn action cũ | Không lộ/ghi A từ B | [Điền] | [Điền] |
| ACTION_SEND text | Có Sharesheet | [Điền] | [Điền] |
| Attachment `content://` | App nhận đọc theo grant | [Điền] | [Điền] |
| Custom action chooser (API 34+) | Callback tới receiver | [Điền] | [Điền] |
| Android 12+ mutability declaration | Không crash do thiếu flag | [Điền] | [Điền] |
| Android 14 mutable implicit negative test | Bị chặn như mong đợi | [Điền] | [Điền] |
| ONE_SHOT khi được yêu cầu | Không replay token hợp lệ | [Điền] | [Điền] |
| Notification permission/channel | Có cấu hình phù hợp | [Điền] | [Điền] |

**Tiêu chí hoàn thành:** Quyết định cờ có lý do chức năng, đích explicit cho action nội bộ, Identity không bị collision, dữ liệu input/URI được kiểm soát, và hành động không hoạt động trái quyền khi user logout. Không đánh đồng “PendingIntent được tạo” với “đã bảo mật luồng chia sẻ”.

## 30. Gợi ý tự đối chiếu bài thực hành

### 30.1. E1 – Mở ghi chú

- `getActivity`, `FLAG_IMMUTABLE`.
- Explicit `NoteDetailActivity`.
- Note ID ở `data` URI để khác identity hoặc requestCode được cấp riêng.
- Activity đọc Room và xác minh session/owner; không tin noteId là token quyền.
- Sau logout, dẫn về login/chọn tài khoản hoặc từ chối an toàn.

### 30.2. E2 – Đánh dấu đã xem

- `getBroadcast` đến `MarkReadReceiver` explicit.
- `FLAG_IMMUTABLE` vì action không nhận text mới.
- Cập nhật Room có xác minh phiên và idempotency; có thể dùng `FLAG_ONE_SHOT` nếu tương thích UX, nhưng không thay thế kiểm tra trạng thái.
- Khi logout, không được sửa note A từ session B.

### 30.3. E3 – RemoteInput

- `getBroadcast` explicit tới `QuickReplyReceiver`.
- **`FLAG_MUTABLE`** cho token reply.
- `RemoteInput.Builder(KEY_NOTE_REPLY)` và `addRemoteInput`.
- Receiver đọc `RemoteInput.getResultsFromIntent`, validate text/owner/session, ghi Room, đánh dấu pendingSync để WorkManager xử lý sau.
- Không dùng credential B để xử lý nội dung A.

### 30.4. E4 – Chia sẻ

- `ACTION_SEND` và `Intent.createChooser` **không cần PendingIntent** trong luồng thông thường.
- Text có `type="text/plain"`, `EXTRA_TEXT`.
- Attachment có URI `content://` từ FileProvider, `EXTRA_STREAM`, `ClipData` và `FLAG_GRANT_READ_URI_PERMISSION`.
- Kiểm tra quyền trước khi tiết lộ nội dung; không hứa có thể thu hồi mọi bản sao bên ngoài.

### 30.5. E5 – Sharesheet custom action

- Android 14+ `ChooserAction.Builder`.
- Token `getBroadcast` explicit và **immutable** vì callback cố định.
- Receiver validate note/account.
- Ghim ghi chú là một action nội bộ; nó không chứng minh đã gửi dữ liệu tới app nhận.

### 30.6. E6 – Nâng target

- Thiếu mutability flag với target Android 12+ ở OS thực thi quy tắc: khai báo rõ đúng một cờ.
- Mutable implicit PendingIntent với target Android 14+ ở OS áp dụng: dùng **explicit component**, không chọn unsafe bypass.
- Đừng đổi tất cả token thành mutable để sửa crash.

## 31. Câu hỏi tự kiểm tra

1. Một `PendingIntent` khác `Intent` thông thường ở đâu?
2. Ai là creator, ai là invoker?
3. Vì sao PendingIntent được xem như một capability token?
4. `FLAG_IMMUTABLE` có ngăn token được gửi hay không?
5. `FLAG_IMMUTABLE` có ngăn creator dùng `FLAG_UPDATE_CURRENT` không?
6. `FLAG_MUTABLE` được dùng cho chức năng nào rõ ràng trong bài?
7. Vì sao `RemoteInput` cần mutable?
8. Vì sao không nên để component trống khi mutable?
9. Android 12/API 31+ yêu cầu khai báo gì khi target thích hợp?
10. Android 14/API 34+ chặn mẫu mutable nào?
11. `FLAG_ALLOW_UNSAFE_IMPLICIT_INTENT` có phải giải pháp khuyến nghị không?
12. `FLAG_ONE_SHOT` giải quyết bài toán gì?
13. Một immutable token có thể bị replay không?
14. `Intent.filterEquals` có so sánh extras không?
15. Vì sao hai notification chỉ khác extra noteId có thể mở nhầm note?
16. `data` URI có thể giúp identity như thế nào?
17. `getActivity` khác `getBroadcast` ở mục đích nào?
18. Vì sao không mở Activity từ receiver như một notification trampoline?
19. Có thể dùng `FLAG_MUTABLE` thay cho `FLAG_GRANT_READ_URI_PERMISSION` không?
20. Chia sẻ text qua `ACTION_SEND` có bắt buộc tạo PI không?
21. Chia sẻ file phải dùng loại URI và grant nào?
22. `FileProvider` có tự kiểm tra quyền account sổ tay không?
23. Android Sharesheet custom action trên API 34+ chọn cờ gì khi không có fill-in?
24. `getCreatorPackage` có cho biết ai vừa trao token tới app bạn không?
25. Nếu B đang đăng nhập, notification A cũ có nên mở note A không?
26. Hủy notification có bảo đảm mọi token đã trao đều vô hiệu không?
27. `FLAG_NO_CREATE` dựa trên những yếu tố identity nào?
28. Tại sao không nên nhét body/token vào PendingIntent extras?
29. Android 13 notification không hiển thị có luôn là lỗi mutability không?
30. Android 15 app force-stop có thể ảnh hưởng token cũ thế nào?
31. `isImmutable` có thể test trực tiếp trên API nào?
32. Unit test policy có chứng minh receiver ghi đúng Room không?
33. Tại sao cần test negative mutable+implicit trên Android 14 target 34?
34. Nếu user nhập text quá dài trong reply, xử lý ở đâu?
35. Bấm custom action “Ghim” có nghĩa note đã được chia sẻ thành công không?
36. Backoff WorkManager có quyết định immutable/mutable của notification không?
37. Khi user đang offline, action reply hợp lệ có thể lưu vào Room không?
38. Nếu một PendingIntent đã bị cancel, gửi lại có thể gây gì?
39. Nếu một note đã xóa nhưng notification cũ vẫn còn, UI nên xử lý thế nào?
40. Có thể kết luận chia sẻ an toàn chỉ từ việc không còn crash khi tạo PI không?

### 31.1. Đáp án gợi ý

1. Token hệ thống để người khác/hệ thống thực thi hành động dưới danh tính creator về sau.
2. Creator tạo/định nghĩa, invoker kích hoạt.
3. Người có token có thể làm một hành động được ủy quyền.
4. Không; chỉ ngăn invoker fill-in thay đổi Intent.
5. Không; creator vẫn có thể cập nhật extras của cùng token.
6. Inline reply/RemoteInput (và API khác thực sự cần fill-in).
7. Hệ thống phải thêm kết quả người dùng nhập sau khi token đã tạo.
8. Làm tăng nguy cơ bị điền đích/action ngoài ý muốn.
9. `FLAG_IMMUTABLE` hoặc `FLAG_MUTABLE`, chọn đúng một.
10. Mutable PendingIntent chứa implicit Intent theo điều kiện OS/target.
11. Không; ưu tiên explicit hoặc immutable.
12. Hạn chế token chỉ kích hoạt một lần, không phải authorization.
13. Có nếu vẫn còn hiệu lực và không có cơ chế hạn chế.
14. Không.
15. Token có thể cùng identity và `UPDATE_CURRENT` cập nhật extras.
16. Phân biệt các Intent theo trường được dùng so khớp.
17. Một cái mở Activity, một cái gửi Broadcast.
18. Các hạn chế notification trampoline và background Activity.
19. Không; hai flag giải quyết hai loại quyền khác.
20. Không.
21. `content://` + `Intent.FLAG_GRANT_READ_URI_PERMISSION`.
22. Không; app cần kiểm tra session/owner trước khi cấp URI.
23. Immutable cho callback cố định.
24. Không; chỉ nhận diện creator.
25. Không; phải kiểm tra session và account.
26. Không nên coi đó là bảo đảm duy nhất, phải guard ở component.
27. Kind, requestCode, Intent identity và flag nhận diện phù hợp.
28. Dữ liệu nhạy cảm có thể bị lưu/quan sát không cần thiết.
29. Không; có thể do channel hoặc `POST_NOTIFICATIONS`.
30. Stopped-state behavior có thể hủy PendingIntents; cần re-register.
31. `PendingIntent.isImmutable` từ API 31.
32. Không; cần test receiver/Room thực.
33. Để xác minh hệ thống từ chối mẫu không an toàn như thiết kế.
34. Validate tại receiver/domain trước khi ghi Room.
35. Không; callback riêng và kết quả share là hai sự kiện khác.
36. Không; WorkManager retry và PendingIntent mutability khác mục đích.
37. Có, nếu session hợp lệ và Room lưu local, sync xử lý sau.
38. `PendingIntent.CanceledException` hoặc hành động không còn hợp lệ.
39. Missing state an toàn; không crash hoặc lộ dữ liệu.
40. Không; còn identity, input, session, permissions, URI grants và E2E.

## 32. Ghi nhớ

- **Mặc định `FLAG_IMMUTABLE`.** Chỉ dùng `FLAG_MUTABLE` khi API thực sự cần invoker/system bổ sung dữ liệu, điển hình `RemoteInput`.
- **Mutable phải đi cùng explicit component và validation**. Đừng tạo mutable implicit token hoặc dùng unsafe bypass để sửa crash.
- **`FLAG_IMMUTABLE` không phải ONE_SHOT**, không thay session check hay authorization. Người có token vẫn kích hoạt được hành động đã cấp.
- **Creator có thể dùng `FLAG_UPDATE_CURRENT` kể cả khi token immutable**. Extras không dùng để so khớp identity, nên phải phân biệt note bằng data URI/requestCode phù hợp.
- **Notification open note:** `getActivity` + immutable; **mark-read:** `getBroadcast` + immutable; **inline reply:** `getBroadcast` + mutable.
- **Chia sẻ text/PDF bằng ACTION_SEND không tự cần PendingIntent**. FileProvider URI grant là cơ chế quyền riêng.
- **Custom chooser action** trên Android 14+ dùng token cho callback; immutable khi không cần fill-in.
- **Android 12+ target cần khai báo mutability**; **Android 14+ target hạn chế mutable implicit**; background Activity launch/force-stop có quy tắc riêng.
- **Thông báo bị từ chối vì permission không phải lỗi immutable**. Test channel, `POST_NOTIFICATIONS` và OS/target phù hợp.
- **Sau logout/đổi account phải kiểm tra lại quyền ở component đích**, không tin noteId/URI như chứng chỉ quyền.
- **Không cho extras hay log chứa body note/token không cần thiết**.
- **Kiểm thử nhiều tầng:** policy thuần, PendingIntent platform identity/mutability, receiver+Room, Sharesheet URI grants và E2E trên thiết bị.
- **Không công bố PASS cho những ca chưa chạy.** Đoạn code skeleton minh họa chưa có nghĩa ứng dụng thực đã an toàn.

### Tài liệu tham khảo chính thức

- [Android Developers — PendingIntent API reference](https://developer.android.com/reference/android/app/PendingIntent).
- [Android Developers — Intents and intent filters](https://developer.android.com/guide/components/intents-filters).
- [Android Developers — PendingIntent security risks](https://developer.android.com/privacy-and-security/risks/pending-intent).
- [Android Developers — RemoteInput API](https://developer.android.com/reference/android/app/RemoteInput).
- [Android Developers — Build notifications (Jetpack Compose)](https://developer.android.com/develop/ui/compose/notifications/create-notification).
- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/compose/notifications/notification-permission).
- [Android Developers — Send data to other apps / Sharesheet](https://developer.android.com/develop/ui/compose/sharing/send).
- [Android Developers — Secure background activity launches](https://developer.android.com/guide/components/activities/secure-bal).
- [Android Developers — Android 14 behavior changes](https://developer.android.com/about/versions/14/behavior-changes-14).
- [Android Developers — Android 15 behavior changes](https://developer.android.com/about/versions/15/behavior-changes-15).
- [Android Developers — Android 15 behavior changes for all apps](https://developer.android.com/about/versions/15/behavior-changes-all).
- [Android Developers — FileProvider API](https://developer.android.com/reference/androidx/core/content/FileProvider).
- [Android Developers — Share files with other apps](https://developer.android.com/training/secure-file-sharing).
- [Android Developers — PendingIntentCompat API](https://developer.android.com/reference/androidx/core/app/PendingIntentCompat).
- [Android Developers — Room database](https://developer.android.com/training/data-storage/room).
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
- [Android Developers — Test Android apps](https://developer.android.com/training/testing).
