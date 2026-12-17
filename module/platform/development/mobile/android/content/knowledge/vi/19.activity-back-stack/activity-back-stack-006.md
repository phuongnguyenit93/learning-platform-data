# Xây đường quay lại khi mở ghi chú từ thông báo

Một ứng dụng sổ tay Android gửi thông báo: **“Đã đến giờ xem ghi chú Họp nhóm”**. Người dùng chạm thông báo và mong được đưa tới **đúng ghi chú**. Nhưng sau khi đọc xong, họ sẽ đi đâu khi nhấn **Back**? Về danh sách ghi chú, về ứng dụng trước đó, hay gặp một màn hình rỗng? Khi nhấn mũi tên **Up** trên thanh ứng dụng thì sao?

Câu trả lời liên quan tới **Activity và task stack của Android**, **ngăn xếp điều hướng bên trong ứng dụng** và **cách xây `PendingIntent` cho thông báo**. Ba cơ chế này có liên quan nhưng không phải một. Nếu thiết kế thiếu một lớp, người dùng có thể mở được ghi chú mà **không có đường trở về hợp lý**.

Bài thuộc chương **Activity và task stack** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: phát triển Android bằng **Kotlin và Jetpack Compose**, sử dụng ViewModel/Flow, Room để lưu ghi chú, WorkManager cho công việc nền, kiểm thử và phát hành Google Play. Tình huống chính là **mở ghi chú theo id từ thông báo và quay lại danh sách**. Bài phân biệt hai kiến trúc phổ biến: **nhiều Activity** (dùng `TaskStackBuilder`) và **một Activity với Compose/Navigation 3** (dựng back stack màn hình ngay trong ứng dụng).

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích **task**, **Activity back stack** và **back stack của màn hình Compose** khác nhau như thế nào.
2. Mô tả đường đi **thông báo → chi tiết ghi chú → danh sách ghi chú → rời ứng dụng**.
3. Phân biệt nút/gesture **Back** của hệ thống với nút **Up** trên app bar.
4. Phân loại **regular Activity** và **special Activity** khi mở từ thông báo.
5. Tạo `PendingIntent` trực tiếp đến Activity và dùng `TaskStackBuilder` xây **parent stack** cho ứng dụng nhiều Activity.
6. Đặt `android:parentActivityName` trong manifest và kiểm tra việc quay lại.
7. Sử dụng `noteId` ổn định trong `Intent`, tránh dùng toàn bộ Entity hoặc dữ liệu nhạy cảm.
8. Tránh va chạm `PendingIntent` khi có nhiều thông báo mở các ghi chú khác nhau.
9. Xây đường về danh sách trong ứng dụng **một Activity + Navigation 3/`NavDisplay`**.
10. Xử lý tình huống mở lạnh, ứng dụng đang chạy, thay đổi cấu hình, ghi chú bị xóa và dữ liệu chưa lưu.
11. Nhận diện yêu cầu liên quan tới Android 12 notification trampoline, tính bất biến của `PendingIntent` và quyền thông báo Android 13+.
12. Lập ma trận kiểm thử cho Back/Up, Recents, multi-window, process death và dữ liệu Room.

**Điều kiện trước:** Biết Kotlin, Intent/Activity cơ bản, `@Composable`, ViewModel và trạng thái Compose. Ví dụ dùng `NotificationCompat` của AndroidX và một số đoạn Navigation 3. Các khối code được phân chia theo kiến trúc để bạn không phải sử dụng cả hai mô hình Activity trong cùng một ứng dụng.

## 2. Yêu cầu sản phẩm: người dùng mong đường đi nào?

Giả sử ứng dụng có ba ghi chú:

| ID | Tiêu đề | Nội dung mẫu |
| --- | --- | --- |
| `note-01` | Kế hoạch học Compose | Tạo giao diện và kiểm thử ViewModel. |
| `note-02` | Họp nhóm Android | Chuẩn bị buổi họp về danh sách ghi chú. |
| `note-03` | Kiểm tra ngoại tuyến | Lưu bằng Room; đồng bộ khi có mạng. |

Một công việc WorkManager có thể nhắc người dùng xem `note-02`. Tại thời điểm thông báo được phát, ứng dụng có thể **chưa chạy**, đang ở nền, hoặc đang mở một ghi chú khác.

**Đường đi mong đợi khi mở từ thông báo:**

```text
[Màn hình chính / ứng dụng khác]
          │
          │ Người dùng chạm thông báo "Họp nhóm Android"
          ▼
[Chi tiết note-02]
          │
          │ Back hoặc Up trong luồng sổ tay
          ▼
[Danh sách ghi chú]
          │
          │ Back ở đích gốc
          ▼
[Rời task ứng dụng / quay về ngữ cảnh hệ thống phù hợp]
```

Đây là **chính sách điều hướng được chọn cho bài thực hành**. Một ứng dụng có nhiều task hoặc điều hướng phức tạp có thể cần quyết định khác cho Back. Điều quan trọng là phải **chọn chính sách rõ ràng và kiểm thử đúng đường đi**, không chỉ kiểm tra rằng màn hình chi tiết hiện lên.

### 2.1. Tiêu chí đạt

- Chạm thông báo mở đúng **id ghi chú**, không phụ thuộc thứ tự danh sách.
- Trên luồng mở mới, Back từ chi tiết cho phép đến danh sách ghi chú theo chính sách bài.
- Up trên chi tiết giúp người dùng đi về cấp cha **Danh sách**.
- Không có trường hợp Back bấm một lần nhưng chi tiết vẫn hiện do hai đích trùng nhau.
- Thông báo thứ hai mở `note-03`, không vô tình mở `note-02` do `PendingIntent` bị dùng chung.
- Khi ghi chú đã bị xóa, màn hình có thông báo dễ hiểu và hành động trở về.
- Việc mở từ thông báo không tự ghi, xóa hoặc đồng bộ dữ liệu chỉ vì UI được dựng.
- Dữ liệu đang sửa quan trọng không mất mà không có cảnh báo/chính sách lưu bản nháp phù hợp.

## 3. Ba ngăn xếp dễ bị nhầm lẫn

### 3.1. Task là tập hợp các Activity trong hệ thống Android

Một **task** là tập hợp các instance Activity được Android quản lý dưới dạng ngăn xếp. Ví dụ ứng dụng nhiều Activity:

```text
Task của sổ tay
┌───────────────────────┐
│ NoteDetailActivity    │  ← Activity trên cùng
├───────────────────────┤
│ MainActivity          │  ← Activity cha
└───────────────────────┘
```

Back có thể loại Activity trên cùng để Activity phía dưới hoạt động lại. Người dùng cũng có thể đưa task về nền rồi quay lại từ **Recents**.

**Lưu ý:** `MainActivity` trong sơ đồ là một **instance Activity**, không phải một composable tên “Main”. Khi hệ thống tái tạo Activity, instance và trạng thái có thể thay đổi.

### 3.2. Back stack bên trong một Activity

Với ứng dụng Compose theo kiến trúc **một Activity**, chỉ một `MainActivity` có thể chứa nhiều **đích composable**:

```text
Task Android
┌─────────────────────────────────┐
│ MainActivity                    │
│                                 │
│ Back stack Navigation 3:        │
│   [NotesListKey,               │
│    NoteDetailsKey("note-02")]   │
└─────────────────────────────────┘
```

Ở đây Back từ chi tiết **không nhất thiết hủy Activity**. Nó có thể chỉ **pop `NoteDetailsKey`** trong Navigation 3, để `NavDisplay` hiển thị danh sách. Khi đã ở đích gốc, Back mới được điều phối ở mức Activity/hệ thống.

### 3.3. Notification không phải một phần tử stack

Một thông báo nằm trong vùng thông báo của hệ thống. Chạm thông báo sẽ kích hoạt một **`PendingIntent`** để hệ thống mở Activity hoặc thực hiện tác vụ được cho phép. Thông báo **không tự tạo** các đích cha phù hợp trong ứng dụng chỉ vì nội dung thông báo ghi tên ghi chú.

Từ đó có ba câu hỏi riêng:

1. Hệ thống cần mở **Activity nào**?
2. Android cần có những **Activity cha** nào trong task?
3. Bên trong Activity, người dùng cần có những **đích Compose** nào để Back/Up hợp lý?

**Kết luận:** Với nhiều Activity, câu (2) thường liên quan `TaskStackBuilder`. Với ứng dụng một Activity, câu (3) thuộc Navigation/Compose. Có thể cần cả hai cơ chế khi kiến trúc đòi hỏi, nhưng **`TaskStackBuilder` không tự thêm composable vào `NavDisplay`**.

## 4. Back và Up: gần nhau nhưng không phải một

Trên Android:

- **Back** là thao tác điều hướng của hệ thống: gesture quay lại, nút Back hoặc hành vi tương đương. Nó đi lùi qua lịch sử điều hướng phù hợp với task/ngữ cảnh.
- **Up** là hành động cấp trên trong giao diện app (thường là nút mũi tên trên app bar). Nó thể hiện **cấu trúc phân cấp trong ứng dụng**, ví dụ Chi tiết → Danh sách.

| Tình huống | Back nên làm gì? | Up nên làm gì? |
| --- | --- | --- |
| Vừa mở chi tiết từ danh sách bình thường | Quay về danh sách trước đó. | Đi lên danh sách cha. |
| Mở chi tiết từ thông báo với synthetic stack `[List, Details]` | Pop Details, về List. | Về List. |
| Đang ở danh sách gốc | Rời hoặc đưa task về nền theo hành vi hệ thống/phạm vi ứng dụng. | Thường không hiển thị nút Up. |
| Mở một liên kết từ ngữ cảnh/task khác | Có thể quay về ngữ cảnh trước tùy cách Activity/task được mở. | Nên giữ đường về cấu trúc cha của ứng dụng. |

Android Navigation có những quy tắc cụ thể về Up và Back theo **task**. Không nên giả định việc gọi `finish()` luôn chính là Up đúng trong mọi hoàn cảnh: nếu Activity cha không có trong stack, chỉ `finish()` có thể đưa người dùng ra khỏi ứng dụng thay vì về danh sách.

**Chính sách bài:** thông báo đưa đến một **đích thường xuyên có trong ứng dụng**. Ta dựng đường đi giống như người dùng đã vào Danh sách rồi mở Chi tiết, để Back/Up đến nơi hợp lý.

## 5. Hai loại Activity được mở từ thông báo

Tài liệu Android phân biệt:

| Loại đích | Ví dụ | Cách tổ chức |
| --- | --- | --- |
| **Regular Activity** | Chi tiết ghi chú — cũng có thể được mở từ danh sách trong app. | Cần một back stack đầy đủ cho luồng ứng dụng thông thường; thường dùng `TaskStackBuilder` khi có nhiều Activity. |
| **Special Activity** | Trang thông tin ngắn chỉ được mở từ một thông báo riêng, không nằm trong cấu trúc chính của app. | Có thể tạo một task riêng biệt/không cần parent stack tùy thiết kế. |

**Chi tiết ghi chú là regular destination** trong bài này. Không nên cấu hình nó thành một special Activity chỉ vì thông báo cũng có thể mở nó: người dùng vẫn cần quay về danh sách.

Tài liệu chính thức: [Start an Activity from a Notification](https://developer.android.com/develop/ui/views/notifications/navigation).

### 5.1. Vì sao không chỉ gọi `startActivity` trong worker?

Một công việc WorkManager hoặc service có thể tạo thông báo, nhưng không nên lập tức mở màn hình ghi chú lúc ứng dụng đang ở nền. Việc mở UI thường bắt đầu từ **lựa chọn của người dùng khi chạm thông báo**.

Ở Android 12 (đối với ứng dụng target Android 12 trở lên), hệ thống hạn chế **notification trampoline**: sau khi chạm thông báo, app không được dùng một service/broadcast receiver trung gian rồi gọi `startActivity()` để mở UI. Thay vào đó, **`PendingIntent` của thông báo cần trỏ trực tiếp tới Activity** mà người dùng sẽ thấy.

Điều này không cấm receiver/worker thực hiện công việc nền khác theo các quy tắc Android. Vấn đề là **đường mở Activity từ lần chạm thông báo**.

## 6. Phương án A: ứng dụng nhiều Activity

Giả sử ứng dụng có:

- `MainActivity`: danh sách ghi chú.
- `NoteDetailActivity`: chi tiết một ghi chú.

Khi người dùng mở từ danh sách:

```text
[MainActivity] → [MainActivity, NoteDetailActivity]
```

Nếu thông báo mở thẳng `NoteDetailActivity` mà không tạo parent:

```text
[NoteDetailActivity]
```

Back có thể khiến người dùng **rời ngay** Activity chi tiết thay vì về danh sách. Để cung cấp lịch sử giống luồng thông thường, ta dùng **`TaskStackBuilder`**.

### 6.1. Khai báo quan hệ cha trong Manifest

Ví dụ `AndroidManifest.xml`, chỉ minh họa phần cần thiết:

```xml
<application
    ... >

    <activity
        android:name=".MainActivity"
        android:exported="true">
        <intent-filter>
            <action android:name="android.intent.action.MAIN" />
            <category android:name="android.intent.category.LAUNCHER" />
        </intent-filter>
    </activity>

    <activity
        android:name=".NoteDetailActivity"
        android:exported="false"
        android:parentActivityName=".MainActivity" />
</application>
```

**Giải thích:**

- `MainActivity` là điểm khởi động chính. Nếu có intent-filter launcher, Android yêu cầu khai báo `android:exported` rõ ràng theo các yêu cầu target SDK hiện đại.
- `NoteDetailActivity` là màn hình nội bộ, không có lý do phải xuất ra ngoài cho ứng dụng khác trong ví dụ. Đặt `exported="false"` giảm bề mặt nhận Intent từ bên ngoài.
- `android:parentActivityName=".MainActivity"` nói cho hệ thống biết Activity cha trong cấu trúc ứng dụng.
- `TaskStackBuilder` có thể dùng thông tin parent để tạo chuỗi Activity đi từ cha đến đích.

Khi dự án có Activity con sâu hơn, khai báo cây parent tương ứng. **Manifest parent Activity không phải định nghĩa đích bên trong Navigation 3**.

### 6.2. Dùng id nhỏ thay vì đưa nguyên ghi chú

Tạo một khóa extra dùng chung:

```kotlin
const val EXTRA_NOTE_ID =
    "com.example.notebook.extra.NOTE_ID"

const val ACTION_OPEN_NOTE =
    "com.example.notebook.action.OPEN_NOTE"
```

Thay tên package ví dụ thành application ID/naming convention thực tế. Chỉ truyền `noteId`, ví dụ `"note-02"`. Activity chi tiết sẽ tải dữ liệu từ repository/Room bằng id.

**Không đưa** cả `NoteEntity`, body dài, token hay đối tượng Activity vào `Intent`. Điều đó làm dữ liệu dễ lỗi thời, gây vấn đề serializing và không cần thiết cho điều hướng.

## 7. Tạo PendingIntent bằng `TaskStackBuilder`

Phần cốt lõi của phương án nhiều Activity:

```kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.core.app.TaskStackBuilder

fun noteDetailPendingIntent(
    context: Context,
    noteId: String
): PendingIntent {
    val detailIntent = Intent(
        context,
        NoteDetailActivity::class.java
    ).apply {
        action = ACTION_OPEN_NOTE

        // Data URI phân biệt các PendingIntent
        // dành cho các ghi chú có id khác nhau.
        data = Uri.Builder()
            .scheme("notebook-internal")
            .authority("open-note")
            .appendPath(noteId)
            .build()

        putExtra(EXTRA_NOTE_ID, noteId)
    }

    val builder = TaskStackBuilder.create(context)
        .addNextIntentWithParentStack(detailIntent)

    return requireNotNull(
        builder.getPendingIntent(
            0,
            PendingIntent.FLAG_UPDATE_CURRENT or
                PendingIntent.FLAG_IMMUTABLE
        )
    )
}
```

**Lưu ý khi tích hợp:** `NoteDetailActivity` phải là lớp Activity thật trong ứng dụng; manifest có parent như mục 6. URI `notebook-internal://open-note/...` là **định danh nội bộ cho Intent explicit**, không phải web deep link hay lời mời đăng ký intent-filter public. `Uri.Builder.appendPath` xử lý mã hóa từng segment tốt hơn ghép chuỗi URI thô.

### 7.1. `TaskStackBuilder` thực hiện việc gì?

`addNextIntentWithParentStack(detailIntent)` thêm các Intent tới Activity cha đã khai báo và cuối cùng là `NoteDetailActivity`. Khi `PendingIntent` được kích hoạt, hệ thống có thể tạo luồng task với parent stack tương ứng.

```text
Notification tap
      │
      ▼
TaskStackBuilder
      │
      ├── MainActivity (parent)
      └── NoteDetailActivity (top)
               │
               └── Back → MainActivity
```

Đó là lý do phương án này phù hợp với **Activity chi tiết thông thường**. Nếu chuỗi parent chưa được khai báo đúng, `TaskStackBuilder` không thể suy ra ý định sản phẩm thay bạn.

### 7.2. Vì sao dùng `FLAG_IMMUTABLE`?

`PendingIntent` là một capability mà ứng dụng tạo ra để hệ thống hoặc một bên khác có thể thực hiện hành động được mô tả ở thời điểm sau đó. Với một thông báo chỉ cần **mở đúng Activity/id**, phần lớn trường hợp không cần bên gửi sửa `Intent`.

- `FLAG_IMMUTABLE` hạn chế khả năng bên kích hoạt thay đổi nội dung của `PendingIntent`.
- `FLAG_UPDATE_CURRENT` cho phép **ứng dụng tạo** cập nhật extras khi có một `PendingIntent` trùng danh tính.
- Với ứng dụng target Android 12+, Android yêu cầu khai báo rõ tính mutable/immutable. Nên chọn immutable trừ khi chức năng thực sự cần mutable, ví dụ một số hình thức trả lời trực tiếp.

**Không sử dụng `FLAG_MUTABLE` chỉ để “chữa lỗi mở sai ghi chú”.** Nếu mở sai id, trước tiên kiểm tra danh tính PendingIntent và extras.

### 7.3. Vì sao `getPendingIntent(0, ...)` vẫn phân biệt được các ghi chú?

Trong ví dụ, mọi request code đều là `0` nhưng `Intent.data` khác nhau theo id:

```text
notebook-internal://open-note/note-01
notebook-internal://open-note/note-02
notebook-internal://open-note/note-03
```

Android so sánh danh tính Intent theo những trường dùng cho filtering như action, data, component và categories — **không dựa vào extras**. Vì `data` khác nhau, các PendingIntent cho `note-01` và `note-02` có danh tính khác nhau dù cùng request code.

Đây là ví dụ một chiến lược phân biệt. Bạn cũng có thể dùng **request code ổn định, duy nhất** cho từng đích theo hệ thống ID của ứng dụng. Tránh chỉ dựa vào `noteId.hashCode()` khi cần bảo đảm tuyệt đối không va chạm, vì hash code có thể trùng.

### 7.4. Một lỗi rất phổ biến: extras khác nhưng PendingIntent trùng

Ví dụ dễ gây lỗi:

```kotlin
fun badPendingIntent(
    context: Context,
    noteId: String
): PendingIntent {
    val intent = Intent(
        context,
        NoteDetailActivity::class.java
    ).apply {
        putExtra(EXTRA_NOTE_ID, noteId)
    }

    // Cùng requestCode, action, data, component:
    // note-01 và note-02 có thể dùng lại cùng PI.
    return PendingIntent.getActivity(
        context,
        0,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
}
```

Khi bạn tạo thông báo thứ hai cho `note-02`, `FLAG_UPDATE_CURRENT` có thể cập nhật extras của PendingIntent trùng danh tính mà thông báo thứ nhất cũng dùng. Hệ quả: chạm thông báo “note-01” lại mở “note-02”.

**Cách sửa:** phân biệt `Intent.data` hoặc request code theo id (và cấu hình task/parent đúng), rồi thử tạo **hai thông báo cùng lúc** trước khi kết luận đã sửa.

## 8. Hiển thị thông báo và gắn PendingIntent

Giả sử ứng dụng đã có Notification Channel `"note_reminders"` và được phép gửi thông báo.

```kotlin
import android.content.Context
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat

private const val CHANNEL_ID = "note_reminders"

fun buildNoteReminder(
    context: Context,
    noteId: String,
    noteTitle: String
): android.app.Notification {
    return NotificationCompat.Builder(context, CHANNEL_ID)
        .setSmallIcon(R.drawable.ic_stat_note)
        .setContentTitle("Nhắc xem ghi chú")
        .setContentText(noteTitle)
        .setContentIntent(
            noteDetailPendingIntent(context, noteId)
        )
        .setAutoCancel(true)
        .setPriority(NotificationCompat.PRIORITY_DEFAULT)
        .build()
}
```

`R.drawable.ic_stat_note` là tài nguyên icon **giả định** đã có trong dự án. Nếu chưa có, bạn cần dùng một icon trạng thái thông báo hợp lệ được thiết kế cho app. Đừng dùng `mipmap` launcher icon như một thay thế mặc định mà chưa kiểm tra khả năng hiển thị.

**`setContentIntent(...)` là đoạn quyết định thao tác chạm thông báo mở đích nào.** `setAutoCancel(true)` giúp thông báo thường tự biến mất sau khi người dùng chọn nó theo hành vi notification; điều đó **không tự thao tác back stack** và không đồng nghĩa xóa ghi chú.

### 8.1. Tạo Notification Channel

Trên Android 8.0 (API 26) trở lên, thông báo cần dùng channel phù hợp:

```kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

fun ensureNoteReminderChannel(context: Context) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        val manager = context.getSystemService(
            NotificationManager::class.java
        )
        manager.createNotificationChannel(
            NotificationChannel(
                CHANNEL_ID,
                "Nhắc xem ghi chú",
                NotificationManager.IMPORTANCE_DEFAULT
            ).apply {
                description = "Nhắc mở các ghi chú cần xem."
            }
        )
    }
}
```

Hàm có thể gọi trong lớp điều phối thông báo phù hợp, không phải tại mỗi recomposition Compose. Một channel đã tạo có id ổn định; các mức importance hoặc tùy chỉnh sau đó chịu chính sách quản lý của hệ thống/người dùng.

### 8.2. Quyền `POST_NOTIFICATIONS`

Android 13 (API 33) trở lên sử dụng quyền runtime `android.permission.POST_NOTIFICATIONS` cho phần lớn loại thông báo không được miễn trừ. Nếu người dùng chưa cho phép, ứng dụng có thể **không hiển thị thông báo**; đây là vấn đề khác với lỗi Back/Up.

Manifest:

```xml
<uses-permission
    android:name="android.permission.POST_NOTIFICATIONS" />
```

Trong UI, xin quyền tại ngữ cảnh thích hợp bằng Activity Result API, giải thích rõ vì sao tính năng nhắc ghi chú cần thông báo. Đừng tự bật quyền hoặc gửi thông báo liên tục để ép người dùng đồng ý.

Đoạn gọi phát thông báo sau khi bảo đảm quyền:

```kotlin
// Minh họa đường phát tại Android boundary.
// Chỉ gọi sau khi đã kiểm tra quyền và thiết lập channel.
ensureNoteReminderChannel(context)

NotificationManagerCompat.from(context).notify(
    notificationId,
    buildNoteReminder(context, noteId, noteTitle)
)
```

`notificationId` là số nguyên ổn định theo thông báo/cách ứng dụng quản lý. Nó **khác** danh tính của `PendingIntent`. Ví dụ gọi này chưa bao gồm hàm kiểm tra/yêu cầu quyền runtime đầy đủ; nếu dùng trực tiếp, cần xử lý trường hợp permission denied và chính sách Android phù hợp.

### 8.3. Vị trí phù hợp để tạo thông báo

Một `CoroutineWorker` có thể nhận Application Context do WorkManager cung cấp, kiểm tra yêu cầu nghiệp vụ, xây thông báo và đăng lên hệ thống nếu được phép. UI/VM không nên sở hữu một `Activity` chỉ để worker có thể tạo thông báo sau nhiều giờ.

Ví dụ kiến trúc:

```mermaid
flowchart TD
    A["WorkManager / tác vụ nhắc"] --> B["Đọc ghi chú qua repository/Room"]
    B --> C["Notification adapter"]
    C --> D["Notification + PendingIntent"]
    D --> E["Người dùng chạm"]
    E --> F["Activity hiển thị ghi chú theo ID"]
    F --> G["Back / Up về danh sách"]
```

**Worker tạo thông báo, không mở UI thay cho người dùng.** Chỉ khi người dùng chạm, hệ thống thực thi `PendingIntent`.

## 9. Nhận noteId và mở dữ liệu đúng trong Activity chi tiết

Ở phương án nhiều Activity, `NoteDetailActivity` nhận `Intent`. Một bước đọc tham số tối thiểu:

```kotlin
private fun noteIdFromIntent(
    intent: Intent?
): String? {
    if (intent?.action != ACTION_OPEN_NOTE) {
        return null
    }

    return intent.getStringExtra(EXTRA_NOTE_ID)
        ?.takeIf { it.isNotBlank() }
}
```

Nếu Activity còn có đường mở nội bộ từ danh sách bằng action khác, bạn phải thiết kế cách nhận dữ liệu cho từng đường vào, không mặc định mọi `Intent` chỉ đến từ thông báo.

**Điểm bảo mật:** `noteId` là **đầu vào**, không phải bằng chứng người dùng được quyền xem ghi chú. Trong app có tài khoản/đồng bộ, repository hoặc tầng truy cập dữ liệu phải kiểm tra quyền sở hữu/quyền xem theo user hiện tại. Đừng gửi toàn bộ nội dung ghi chú nhạy cảm qua extras hoặc notification trên màn hình khóa.

### 9.1. Activity Compose để hiển thị chi tiết

Ví dụ tích hợp tối thiểu:

```kotlin
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme

class NoteDetailActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val noteId = noteIdFromIntent(intent)

        setContent {
            MaterialTheme {
                if (noteId == null) {
                    MissingNoteScreen(
                        onBack = { finish() }
                    )
                } else {
                    NoteDetailRoute(
                        noteId = noteId,
                        onBack = { finish() }
                    )
                }
            }
        }
    }
}
```

`MissingNoteScreen` và `NoteDetailRoute` là **các composable cần triển khai trong app**, không phải class có sẵn trong Android. Route đúng sẽ sử dụng ViewModel và Room/Flow để tải chi tiết theo id, xử lý loading, empty/deleted, error. Đây là đoạn minh họa cách nối Intent với UI, không phải toàn bộ dự án chạy độc lập.

Với **synthetic Activity stack đúng** có `MainActivity` ở dưới, `finish()` khi nhấn nút Up nội bộ có thể đưa người dùng về parent đang có trong task. Nhưng nếu app có **đường mở Activity chi tiết khác** không tạo parent hoặc có ngữ cảnh task phức tạp, chỉ `finish()` **không bảo đảm** cấu trúc Up đúng. Cần thiết kế/kiểm thử Up bằng API điều hướng Activity phù hợp với cả các đường vào.

### 9.2. Up trong Activity nhiều màn hình

Các API như `NavUtils` có thể hỗ trợ điều hướng lên parent Activity, và `TaskStackBuilder` có thể xây parent stack khi cần. Sự khác nhau giữa “Back về lịch sử” và “Up về parent” quan trọng khi Activity được mở từ một task khác hoặc một deep link.

Để bài thực hành không nhầm lẫn, hãy bảo đảm **đường thông báo luôn tạo parent** bằng `TaskStackBuilder`, rồi kiểm tra riêng trường hợp Activity được mở trực tiếp từ nơi khác trước khi thêm logic Up dùng chung.

### 9.3. Ghi chú đã bị xóa hoặc chưa tải xong

`noteId` có thể hợp lệ về cú pháp nhưng không tồn tại trong Room:

- **Loading:** chưa biết kết quả, có progress phù hợp.
- **Found:** hiển thị tiêu đề/nội dung.
- **Missing/deleted:** thông báo “Ghi chú không còn tồn tại” và nút về danh sách.
- **Error:** repository gặp lỗi đọc dữ liệu, giữ khả năng thử lại nếu phù hợp.

Không dùng `first { it.id == noteId }` hoặc ép non-null trên giá trị có thể thiếu để tránh crash khi người dùng chạm một thông báo đã cũ.

## 10. Phương án B: một Activity + Jetpack Compose/Navigation 3

Đây là kiến trúc phổ biến của ứng dụng Kotlin/Compose hiện đại:

- Chỉ có `MainActivity` chứa `setContent`.
- Bên trong có màn hình **Danh sách**, **Chi tiết**, **Biên tập**.
- Navigation 3 quản lý các khóa như `NotesListKey` và `NoteDetailsKey` trong `rememberNavBackStack`.
- `NavDisplay` hiển thị đúng composable theo key.

**Điểm dễ nhầm:** Nếu thông báo chỉ mở `MainActivity`, Android không tự biết ứng dụng cần thêm `NoteDetailsKey("note-02")` vào ngăn xếp Compose.

```text
Notification tap
       │
       ▼
PendingIntent → MainActivity
       │
       ▼
Đọc noteId từ Intent (tại Android boundary)
       │
       ▼
Tạo/điều chỉnh Navigation 3 stack:
    [NotesListKey, NoteDetailsKey("note-02")]
       │
       ▼
NavDisplay hiển thị chi tiết
       │
       ▼
Back pop NoteDetailsKey → NotesListKey
```

### 10.1. Định nghĩa navigation key

```kotlin
import androidx.navigation3.runtime.NavKey
import kotlinx.serialization.Serializable

@Serializable
data object NotesListKey : NavKey

@Serializable
data class NoteDetailsKey(
    val noteId: String
) : NavKey
```

Với `rememberNavBackStack`, các key cần tuân thủ serialization requirements (ví dụ `@Serializable` cùng Kotlin Serialization plugin phù hợp). Truyền **id ghi chú**, không truyền `Context` hoặc Room Entity qua key.

### 10.2. PendingIntent trỏ trực tiếp đến MainActivity

Ứng dụng một Activity có thể tạo `PendingIntent` mở thẳng `MainActivity`, kèm note id:

```kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri

fun notebookMainPendingIntent(
    context: Context,
    noteId: String
): PendingIntent {
    val intent = Intent(
        context,
        MainActivity::class.java
    ).apply {
        action = ACTION_OPEN_NOTE
        data = Uri.Builder()
            .scheme("notebook-internal")
            .authority("open-note")
            .appendPath(noteId)
            .build()
        putExtra(EXTRA_NOTE_ID, noteId)
    }

    // Ứng dụng một Activity có thể dùng TaskStackBuilder
    // nếu muốn thiết lập task mới theo chính sách thông báo.
    // Đây là trường hợp explicit Activity PendingIntent.
    return PendingIntent.getActivity(
        context,
        0,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
}
```

Phần này minh họa cách chuyển **tham số vào Activity**. Với chính sách Android khuyến nghị cho **regular notification destination**, nếu bạn cần tạo **task mới/synthetic parent stack**, hãy sử dụng `TaskStackBuilder` phù hợp với manifest thay cho chỉ `getActivity`; khi `MainActivity` chính là root, chuỗi Activity có thể chỉ chứa một Activity, nhưng **stack Compose vẫn cần dựng riêng**. Không ghép cờ `NEW_TASK | CLEAR_TASK` tùy tiện vào Intent thông thường chỉ để “cho Back hoạt động”.

### 10.3. Trình bày đơn giản bằng Navigation 3

Giả sử Activity đã đọc một yêu cầu mở `noteId` **một lần** và chuyển cho container điều hướng, ta có thể tạo stack:

```kotlin
import androidx.compose.runtime.Composable
import androidx.navigation3.runtime.entryProvider
import androidx.navigation3.runtime.rememberNavBackStack
import androidx.navigation3.ui.NavDisplay

@Composable
fun NotebookNavContent() {
    val backStack = rememberNavBackStack(NotesListKey)

    NavDisplay(
        backStack = backStack,
        onBack = {
            if (backStack.size > 1) {
                backStack.removeLastOrNull()
            }
        },
        entryProvider = entryProvider {
            entry<NotesListKey> {
                NotesListRoute(
                    onOpenNote = { id ->
                        backStack.add(NoteDetailsKey(id))
                    }
                )
            }

            entry<NoteDetailsKey> { key ->
                NoteDetailRoute(
                    noteId = key.noteId,
                    onBack = {
                        if (backStack.size > 1) {
                            backStack.removeLastOrNull()
                        }
                    }
                )
            }
        }
    )
}
```

`NotesListRoute` và `NoteDetailRoute` là các **route của dự án**, không phải API Android có sẵn. Khi người dùng đã ở trong ứng dụng, thao tác bình thường cũng sử dụng chính các key này.

**Chưa đủ:** Đoạn này chỉ tạo stack gốc và luồng chọn từ danh sách. Để xử lý thông báo, cần **nhận sự kiện Intent** và chuyển thành đúng một thao tác điều hướng, được giải thích ở mục 11.

## 11. Nhận Intent một lần: tránh push lại khi recomposition/recreation

Một anti-pattern phổ biến trong `MainActivity`:

```kotlin
// Sai ý tưởng:
setContent {
    val backStack = rememberNavBackStack(NotesListKey)

    val noteId = intent.getStringExtra(EXTRA_NOTE_ID)
    if (noteId != null) {
        // Không mutate stack mỗi lần composition!
        backStack.add(NoteDetailsKey(noteId))
    }
}
```

Vì `setContent` có thể **recompose**, việc thêm key ngay trong thân composable có thể làm back stack:

```text
[List, Details(note-02), Details(note-02), Details(note-02), ...]
```

Ngay cả khi dùng `LaunchedEffect(noteId)`, nếu **Intent cũ** còn tồn tại sau Activity recreation nhưng người dùng đã Back về danh sách, một lần dựng mới có thể vô tình **mở lại chi tiết**. Cần phân biệt yêu cầu mở mới với dữ liệu Intent đã xử lý.

### 11.1. Thiết kế một sự kiện mở có id nhỏ

Ta có thể mô hình hóa thông tin cần chuyển:

```kotlin
data class OpenNoteRequest(
    val noteId: String,
    val sequence: Long
)
```

- `noteId`: đích nghiệp vụ.
- `sequence`: định danh **một lần nhận lệnh** trong phiên Activity, giúp phân biệt các lần chạm thông báo có cùng id.
- Khi đã áp dụng request lên navigation stack, phải **đánh dấu đã xử lý**.

### 11.2. Ví dụ Activity điều phối yêu cầu từ thông báo

Đoạn sau minh họa cách tách **Android Intent** và **Compose navigation** trong một Activity:

```kotlin
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

class MainActivity : ComponentActivity() {
    private var nextSequence = 0L

    private var pendingOpenRequest
        by mutableStateOf<OpenNoteRequest?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Khi hệ thống đang restore Activity, ưu tiên
        // back stack đã lưu thay vì diễn lại Intent cũ.
        if (savedInstanceState == null) {
            acceptIntent(intent)
        }

        setContent {
            NotebookNavigationHost(
                openRequest = pendingOpenRequest,
                onRequestConsumed = { sequence ->
                    if (pendingOpenRequest?.sequence == sequence) {
                        pendingOpenRequest = null
                    }
                }
            )
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        acceptIntent(intent)
    }

    private fun acceptIntent(intent: Intent?) {
        if (intent?.action != ACTION_OPEN_NOTE) return

        val id = intent.getStringExtra(EXTRA_NOTE_ID)
            ?.takeIf { it.isNotBlank() }
            ?: return

        pendingOpenRequest = OpenNoteRequest(
            noteId = id,
            sequence = ++nextSequence
        )
    }
}
```

**Ý nghĩa:**

- `onCreate` nhận Intent khi Activity mới được tạo, nhưng nếu Android có saved state để restore, không áp lại yêu cầu cũ một cách máy móc.
- `onNewIntent` xử lý một Intent **mới** nếu hệ thống tái sử dụng instance Activity theo launch mode/flags. Nó **không được gọi trong mọi lần chạm thông báo**; có trường hợp Android tạo instance mới và đi vào `onCreate`.
- `pendingOpenRequest` là Compose-observable state để container điều hướng nhận event.
- Sau khi dùng request, UI gọi `onRequestConsumed(sequence)` để xóa event, tránh xử lý lặp.

Đây là **mẫu dạy cơ chế**, không phải framework event delivery bền vững. Nếu cần bảo đảm không bỏ lỡ một yêu cầu đến đúng lúc process death, hoặc muốn giữ nhiều yêu cầu trong hàng đợi, cần phối hợp saved state/intent handling và chính sách xử lý sự kiện có kiểm thử thực tế. Một request đơn lẻ trong RAM không phải hàng đợi bền vững.

### 11.3. Áp dụng sự kiện lên Navigation 3 stack

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.navigation3.runtime.entryProvider
import androidx.navigation3.runtime.rememberNavBackStack
import androidx.navigation3.ui.NavDisplay

@Composable
fun NotebookNavigationHost(
    openRequest: OpenNoteRequest?,
    onRequestConsumed: (Long) -> Unit
) {
    val backStack = rememberNavBackStack(NotesListKey)

    // Chính sách bài: nhấn notification mở một đường đi
    // [Danh sách, Chi tiết(id)] xác định.
    LaunchedEffect(openRequest) {
        val request = openRequest ?: return@LaunchedEffect

        while (backStack.size > 1) {
            backStack.removeLastOrNull()
        }
        backStack.add(NoteDetailsKey(request.noteId))

        onRequestConsumed(request.sequence)
    }

    NavDisplay(
        backStack = backStack,
        onBack = {
            if (backStack.size > 1) {
                backStack.removeLastOrNull()
            }
        },
        entryProvider = entryProvider {
            entry<NotesListKey> {
                NotesListRoute(
                    onOpenNote = { id ->
                        if (backStack.lastOrNull()
                            != NoteDetailsKey(id)
                        ) {
                            backStack.add(NoteDetailsKey(id))
                        }
                    }
                )
            }

            entry<NoteDetailsKey> { key ->
                NoteDetailRoute(
                    noteId = key.noteId,
                    onBack = {
                        if (backStack.size > 1) {
                            backStack.removeLastOrNull()
                        }
                    }
                )
            }
        }
    )
}
```

Với màn hình sổ tay **không có bản nháp chưa lưu**, chính sách này tạo đường đi rõ ràng: **List → Details(id)** dù người dùng mở ghi chú qua notification. Nếu người dùng đang ở Editor có nội dung chưa lưu, **không được xóa stack bằng `while` như vậy mà bỏ qua bản nháp**. Sản phẩm cần lưu bản nháp bền vững, yêu cầu xác nhận hoặc chọn chính sách giữ màn hình hiện tại trước khi thay đổi stack.

### 11.4. Khi nào nên **giữ** stack hiện tại thay vì dựng lại?

Tùy trải nghiệm, bạn có thể chọn:

- **Dựng lại `[List, Details(id)]`:** đơn giản, Back luôn về danh sách; phù hợp yêu cầu bài.
- **Push Details(id) lên stack đang hoạt động:** Back quay về **màn hình người dùng đang ở** trước khi chạm thông báo; phù hợp một số luồng đa nhiệm.
- **Tìm đích đã tồn tại và `popUpTo` hoặc điều chỉnh stack:** giảm lặp entry nhưng cần quy tắc rõ với trạng thái editor, id và deep link.

Trong mọi lựa chọn, **một lần chạm thông báo phải có chính sách nhất quán** cho cold start, warm start và chuyển Activity.

### 11.5. Up trong một Activity

Nút Up ở màn hình chi tiết Compose có thể gọi callback pop `NoteDetailsKey`. Điều này là điều hướng **bên trong cùng Activity**, không dùng `TaskStackBuilder` ở thời điểm bấm Up.

```kotlin
IconButton(
    onClick = {
        if (backStack.size > 1) {
            backStack.removeLastOrNull()
        }
    }
) {
    Icon(
        imageVector = Icons.AutoMirrored.Filled.ArrowBack,
        contentDescription = "Quay về danh sách ghi chú"
    )
}
```

Đoạn trên giả định có import các Material icons tương ứng, `backStack` trong scope và chính sách bố cục một ngăn. Có thể dùng `TextButton("Quay về danh sách")` để tránh phụ thuộc icon. Phải đảm bảo cùng hành động Back/Up có semantics và không **pop hai lần** do vừa dùng `NavDisplay.onBack` vừa gắn `BackHandler` cạnh tranh.

## 12. Trường hợp ứng dụng đang ở nền hoặc đang mở

Nhấn thông báo khi ứng dụng đang chạy phức tạp hơn cold start vì Android có thể:

- Đưa task/Activity hiện tại lên trước.
- Tạo Activity mới.
- Giao `Intent` mới cho Activity đang tồn tại khi launch mode/flags phù hợp.
- Tạo ngữ cảnh task mới theo cách bạn cấu hình `PendingIntent`.

**Không có một câu “onNewIntent luôn được gọi” cho mọi trường hợp.** Cần nhìn vào:

1. Activity hiện tại nằm ở đâu trong task?
2. Launch mode của Activity là `standard` hay `singleTop`/khác?
3. `Intent` có các flag như `SINGLE_TOP`, `CLEAR_TOP`, `NEW_TASK` không?
4. PendingIntent được tạo bằng `TaskStackBuilder` hay `getActivity`?
5. Ứng dụng có nhiều task/multi-window không?

### 12.1. `singleTop` không phải “chống trùng mọi nơi”

Với `singleTop`, Activity đang ở **đỉnh task** có thể nhận `onNewIntent` khi được mở lại. Nếu Activity không ở đỉnh, hệ thống vẫn có thể tạo instance mới (trừ khi các flag/launch mode khác làm thay đổi điều đó).

Do đó:

- Có `onNewIntent` **không** chứng minh Activity sẽ luôn tái sử dụng.
- Không nên chỉ xử lý note id trong `onCreate` rồi bỏ qua `onNewIntent` nếu cấu hình cho phép tái sử dụng.
- Khi `onNewIntent` được gọi, cần đưa dữ liệu mới vào state quan sát được của Compose; chỉ `setIntent(intent)` không tự bảo đảm composable đang hiển thị sẽ dựng lại đúng detail.

### 12.2. Không tùy tiện dùng `CLEAR_TOP | SINGLE_TOP`

Các flag này có thể làm thay đổi lịch sử task hoặc cách Activity nhận Intent. Nếu dùng để “đỡ tạo Activity trùng” mà không kiểm tra các đường Back, bạn có thể vô tình xóa màn hình người dùng đang làm việc hoặc làm mất phần nhập liệu.

Với bài thực hành, ưu tiên:

- **Nhiều Activity:** dùng `TaskStackBuilder` theo parent hierarchy cho regular destination.
- **Một Activity:** dùng PendingIntent mở MainActivity và **xây đúng stack Compose**.
- **Cả hai:** kiểm thử các đường cold/warm/Recents/Back trước khi tối ưu reuse Activity.

## 13. Đừng nhầm special Activity với màn hình chi tiết ghi chú

Tài liệu Android có ví dụ **special Activity** chỉ hiện khi người dùng mở một thông báo; không cần parent stack như màn hình ứng dụng bình thường. Cấu hình thường gồm `taskAffinity=""`, `excludeFromRecents="true"` và các task flag phù hợp.

Điều này **không phải lựa chọn mặc định cho chi tiết ghi chú**, vì:

1. Chi tiết là một màn hình bình thường trong sổ tay.
2. Người dùng cần đường về danh sách.
3. Ghi chú có thể có chức năng sửa/lưu và điều hướng tiếp.
4. Task riêng không có lịch sử ứng dụng có thể làm Back rời màn hình quá đột ngột.

Chỉ cân nhắc special Activity nếu thật sự thiết kế một UI chỉ tồn tại như phần mở rộng của thông báo và **không cần** đường trở lại luồng app.

## 14. Giữ ranh giới Activity, Navigation và dữ liệu

Một id ghi chú đi từ thông báo vào app theo ba tầng:

```mermaid
flowchart LR
    N["Notification\nnoteId"] --> P["PendingIntent\nexplicit Intent"]
    P --> A["Activity boundary\nđọc/kiểm tra noteId"]
    A --> B["Activity parent stack\nhoặc Navigation 3 keys"]
    B --> V["ViewModel\nloadNote(id)"]
    V --> R["Repository"]
    R --> D[("Room")]
    V --> U["Compose UI\nloading/data/missing"]
```

**Những thứ không nên làm:**

- Không chuyển cả `RoomDatabase` hoặc `ViewModel` vào `Intent` extras.
- Không truyền Activity Context qua navigation key.
- Không tự động tải/ghi dữ liệu ở thân `entryProvider` như một side effect mỗi lần recomposition.
- Không cho `TaskStackBuilder` quyết định logic dữ liệu: nó chỉ xây task stack.
- Không để ViewModel quyết định Android task flag nếu tầng điều hướng có thể cung cấp yêu cầu cấp cao hơn.
- Không cho WorkManager biết toàn bộ back stack UI chỉ để phát một thông báo.

### 14.1. ViewModel sử dụng id và Room như thế nào?

Một hợp đồng repository tối thiểu:

```kotlin
data class Note(
    val id: String,
    val title: String,
    val body: String
)

interface NotesRepository {
    fun observeNote(noteId: String): Flow<Note?>
}
```

`Flow` thuộc `kotlinx.coroutines.flow.Flow`. ViewModel nhận `noteId`, dùng `repository.observeNote(noteId)` để theo dõi dữ liệu, phát state cho Compose và hiển thị `Loading/Data/Missing/Error`.

Khi người dùng đi từ thông báo vào detail, **data layer không cần biết đường vào**. Nếu có quyền truy cập dữ liệu và ghi chú còn tồn tại, cùng một màn hình detail sẽ được dùng cho cả mở từ danh sách lẫn thông báo.

### 14.2. Vì sao không truyền `noteTitle` làm nguồn sự thật?

Thông báo có thể được tạo từ snapshot dữ liệu cũ: “Họp nhóm Android”, nhưng người dùng đã sửa tiêu đề trong Room thành “Họp nhóm sản phẩm”. Màn hình chi tiết nên tải **dữ liệu mới nhất** theo id, không mặc định dùng tiêu đề được đóng gói tại thời điểm phát thông báo.

`noteTitle` có thể dùng làm phần **nội dung thông báo** nhưng không nên thay thế dữ liệu trong repository khi mở app.

### 14.3. Kiểm tra quyền truy cập

Nếu sổ tay có tài khoản hoặc đồng bộ nhiều người:

- Người dùng có thể đăng xuất sau khi thông báo được phát.
- Bản ghi có thể bị xóa hoặc không còn quyền xem.
- Một Intent nội bộ có thể chứa id lỗi thời hoặc bị tạo bởi các luồng không tin cậy.

Hãy kiểm tra **phiên đăng nhập/quyền truy cập** trước khi hiển thị nội dung; nếu cần, đưa người dùng tới flow đăng nhập rồi tiếp tục mở đích một cách an toàn. Không xem chỉ riêng `noteId` là bằng chứng ủy quyền.

## 15. Dữ liệu chưa lưu và hành vi Back

Đây là tình huống dễ gây mất dữ liệu nhất:

1. Người dùng đang chỉnh sửa ghi chú `note-01`, chưa bấm Lưu.
2. Thông báo nhắc ghi chú `note-02` xuất hiện.
3. Người dùng chạm thông báo.
4. Ứng dụng đưa đến `note-02`.
5. Người dùng Back hoặc quay lại màn hình soạn.

Nếu app xóa toàn bộ stack hoặc đóng Editor mà **không lưu bản nháp hay hỏi xác nhận**, người dùng có thể mất nội dung.

Các chính sách cần cân nhắc:

| Chính sách | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- |
| Giữ back stack hiện tại rồi push note-02. | Có thể Back về công việc trước. | Stack có thể dài; cần kiểm tra lệnh trùng và ViewModel scope. |
| Lưu bản nháp trước khi thay stack. | Hỗ trợ phục hồi về sau. | Cần lưu bền vững thật, xử lý lỗi ghi. |
| Hỏi xác nhận nếu có thay đổi chưa lưu. | Người dùng quyết định. | Không nên liên tục làm phiền; phải xử lý process death. |
| Luôn dựng `[List, Details]`. | Đường Back đơn giản. | **Không an toàn** với editor chưa lưu nếu xóa state mà không có chính sách bổ sung. |

**Khuyến nghị thực hành:** Với bài mẫu, dùng ghi chú chỉ-đọc hoặc đảm bảo không có bản nháp chưa lưu. Khi mở rộng sang Editor, bổ sung lưu bản nháp vào Room hoặc chiến lược bảo toàn state trước khi áp dụng thao tác reset stack.

### 15.1. Back ở chi tiết không đồng nghĩa lưu dữ liệu

Nếu người dùng đã sửa ghi chú ở detail, việc nhấn Back có thể chỉ thay UI/stack. Không được tự nói “Đã lưu” khi chưa có commit vào Room hoặc nguồn bền vững.

Trong một ứng dụng offline-first:

- **Bản nháp trong RAM**: chưa được đảm bảo sau process death.
- **Đã lưu vào Room**: dữ liệu có trên thiết bị.
- **Đang chờ đồng bộ**: server chưa được xác nhận.
- **Đã đồng bộ**: có xác nhận phù hợp từ server.

Back từ thông báo không thay đổi các ý nghĩa này.

### 15.2. Process death và notification

Người dùng có thể chạm thông báo khi tiến trình app không tồn tại. Khi đó Android tạo lại các Activity cần thiết và app tải dữ liệu từ Room.

Nếu ứng dụng đang ở một detail rồi bị hệ thống thu hồi ở nền, `rememberNavBackStack` có thể khôi phục các key theo cơ chế saved state phù hợp. Nhưng sự kiện Intent mới và quá trình restore cần được kết hợp cẩn thận để không **push cùng detail hai lần**.

Không dùng force-stop làm thử nghiệm duy nhất rồi kết luận mọi dạng process death đều giống nhau. Force-stop có cơ chế khác việc hệ thống thu hồi tiến trình ở nền.

## 16. Thông báo có nhiều ghi chú: nhận diện, quyền riêng tư và cập nhật

Một người dùng có thể nhận ba thông báo:

```text
Notification #101 → note-01
Notification #102 → note-02
Notification #103 → note-03
```

Hai loại định danh cần tách:

- **`notificationId`** để `NotificationManager` cập nhật/hủy đúng thông báo.
- **Danh tính `PendingIntent`** để mỗi lần chạm mở đúng Activity/id.

Chúng không tự động đồng bộ với nhau.

### 16.1. Ma trận kiểm tra PendingIntent

| Cấu hình | Kết quả có thể gặp | Đánh giá |
| --- | --- | --- |
| Cùng request code, cùng component/action/data, chỉ khác extras. | PendingIntent có thể dùng chung; `FLAG_UPDATE_CURRENT` đổi extras. | **Không phù hợp** khi hai thông báo cần mở hai ghi chú khác nhau. |
| Cùng request code nhưng `data` khác theo noteId. | PendingIntent có danh tính khác theo id. | **Phù hợp** với ví dụ. |
| Request code khác nhau và ổn định cho từng note. | Có thể phân biệt nếu quản lý id đúng. | Phù hợp, phải kiểm tra va chạm. |
| Tất cả đều dùng `FLAG_MUTABLE` không cần thiết. | Tăng khả năng thay đổi bởi bên khác. | Không nên. |
| Toàn bộ body ghi chú đặt trong extras/thông báo. | Có thể gây lộ dữ liệu hoặc nội dung cũ. | Không nên khi chỉ cần id. |

### 16.2. Quyền riêng tư của nội dung thông báo

Thông báo có thể được nhìn thấy trên màn hình khóa hoặc thiết bị đang chia sẻ. Với ghi chú có thông tin nhạy cảm:

- Ưu tiên nội dung nhắc trung tính nếu người dùng chọn ẩn nội dung riêng tư.
- Cân nhắc `visibility` của notification và chính sách người dùng/cấu hình hệ thống.
- Không đưa token, khóa, dữ liệu đăng nhập vào extras.
- Không tự hiển thị nội dung ghi chú trước khi xác nhận tài khoản/quyền xem.
- Tránh log toàn bộ body/id nhạy cảm không cần thiết khi gỡ lỗi.

Navigation và bảo mật là hai lớp bổ sung: một đường Back hoàn hảo **không bù được** việc mở sai tài khoản hoặc hiển thị dữ liệu không được phép.

## 17. Accessibility và Back từ thông báo

Người dùng có thể mở thông báo bằng TalkBack, Switch Access hoặc bàn phím ngoài. Khi Activity/đích detail hiện ra:

- Đảm bảo có tiêu đề rõ, ví dụ “Chi tiết ghi chú”.
- Cung cấp nút Up có label dễ hiểu, ví dụ “Quay lại danh sách”.
- Nút Back hệ thống và Up cần hoạt động theo chính sách đã chọn.
- Khi dùng Compose Navigation, tránh tự đưa focus vào ô nhập và làm bật bàn phím **mỗi lần Activity tái tạo hoặc nhận Intent**.
- Nếu ghi chú không tồn tại, phải có thông báo và nút quay về; không để một màn hình trắng.
- Nếu một action bị vô hiệu hóa do đang lưu, giải thích trạng thái bằng chữ/semantics, không chỉ đổi màu.

### 17.1. Predictive Back

Trên Android hỗ trợ predictive Back và ứng dụng đã tích hợp phù hợp, người dùng có thể nhìn thấy một phần chuyển động dự báo khi quay lại. Nếu có Navigation 3/`NavDisplay`, hãy để cơ chế điều hướng phù hợp quản lý việc hoàn tất Back, tránh **pop key ngay khi cử chỉ vừa bắt đầu**.

Người dùng có thể **hủy cử chỉ Back**. Nếu bạn tự xóa stack quá sớm, UI có thể chuyển đích dù thao tác chưa hoàn tất. Điều này đặc biệt quan trọng khi từ detail trở về list hoặc khi editor còn dữ liệu chưa lưu.

### 17.2. Test bằng nhiều phương thức nhập

- Back gesture của hệ thống.
- Nút Back trên thanh điều hướng 3 nút.
- Nút Up ở top app bar.
- Bàn phím ngoài (phím Back/Escape theo thiết bị và hành vi được hỗ trợ).
- TalkBack/Switch Access kích hoạt nút Up.
- Resize tablet/multi-window sau khi mở từ thông báo.

Các phương thức có thể mang sự kiện khác nhau; kiểm tra chúng trên runtime thay vì chỉ suy đoán từ screenshot.

## 18. Kế hoạch kiểm thử chức năng

Một bài kiểm thử tốt không chỉ xác nhận mở đúng ghi chú mà phải xác nhận **cả phần quay lại** và trạng thái task.

| Mã | Trạng thái trước khi nhấn thông báo | Thao tác | Kỳ vọng |
| --- | --- | --- | --- |
| N01 | App chưa chạy. | Chạm thông báo note-02. | Mở chi tiết note-02 theo id. |
| N02 | Sau N01. | Nhấn Back. | Về danh sách theo chính sách bài. |
| N03 | Sau N01. | Nhấn Up. | Về danh sách, không rời app đột ngột. |
| N04 | Ở danh sách gốc. | Back. | Task/hệ thống xử lý rời app đúng, không có stack rỗng gây crash. |
| N05 | App đang ở nền, task có dữ liệu. | Chạm thông báo note-03. | Mở đúng note-03; Back theo chính sách task/Navigation đã chọn. |
| N06 | App đang mở chi tiết note-01. | Chạm thông báo note-02. | Đúng note-02; không tạo đích lặp hoặc mất bản nháp. |
| N07 | Hai thông báo note-01, note-02 cùng tồn tại. | Chạm lần lượt từng thông báo. | Mỗi thông báo mở đúng ghi chú tương ứng. |
| N08 | Note-02 đã bị xóa khỏi Room. | Chạm thông báo cũ. | Thông báo không tồn tại, có đường về danh sách. |
| N09 | Đang ở detail từ thông báo. | Xoay màn hình. | Đúng note và đường Back không bị push trùng. |
| N10 | Đang ở detail, ứng dụng nền. | Mô phỏng system process death và khôi phục. | Khôi phục theo saved state phù hợp, dữ liệu đọc từ Room. |
| N11 | Thiết bị Android 13+ chưa cấp quyền. | Thử gửi thông báo. | App xử lý không có quyền, không crash hoặc khẳng định đã hiển thị. |
| N12 | Android 12+ target tương ứng. | Nhấn notification có contentIntent. | Mở Activity trực tiếp, không dùng trampoline receiver/service. |
| N13 | Tablet/multi-window. | Chạm notification rồi resize. | Nội dung/id đúng, Back vẫn hợp lý. |
| N14 | Ghi chú đang có bản nháp. | Chạm thông báo ghi chú khác. | Không mất thay đổi mà thiếu cảnh báo/chính sách. |
| N15 | Notification được cập nhật cho cùng noteId. | Chạm thông báo mới. | Dữ liệu đọc đúng bản ghi hiện tại trong Room. |
| N16 | Chế độ Recents. | Mở từ thông báo rồi vào Recents. | Task được tổ chức theo mô hình regular Activity dự kiến. |

**Các ca độc lập**, không cộng dồn trạng thái Activity/notification từ ca này sang ca khác khi báo cáo. Riêng chuỗi N01→N04 là một luồng liên tiếp được chỉ rõ.

### 18.1. Kiểm tra task stack bằng công cụ

Trong môi trường phát triển, có thể dùng:

- **Android Studio Logcat:** theo dõi `onCreate`, `onNewIntent`, `onDestroy` với log không chứa nội dung ghi chú nhạy cảm.
- **Activity/Task inspection:** kiểm tra ngăn xếp khi mở notification và Back.
- **ADB** (theo quyền môi trường): xem `dumpsys activity activities` hoặc công cụ phân tích task phù hợp phiên bản Android.
- **Compose UI test:** xác nhận màn hình chi tiết, nút Up và nội dung đúng.
- **Instrumented test:** kiểm tra `PendingIntent`/Activity launch, lifecycle và các cấu hình thiết bị được hỗ trợ.
- **Room test:** xác nhận `noteId` truy cập đúng bản ghi và trường hợp bị xóa.

Không chạy lệnh ADB từ nội dung bài học mà không có môi trường kiểm thử phù hợp. Nhiệm vụ tạo tài liệu này chỉ yêu cầu soạn nội dung, chưa chạy Gradle/Android instrumentation.

### 18.2. Test logic “đường quay lại” ở cấp ứng dụng

Với back stack Compose, có thể kiểm tra quy tắc nhỏ không cần Android:

```kotlin
sealed interface NoteRoute {
    data object ListRoute : NoteRoute
    data class DetailsRoute(val noteId: String) : NoteRoute
}

fun routeForNotification(
    noteId: String
): List<NoteRoute> = listOf(
    NoteRoute.ListRoute,
    NoteRoute.DetailsRoute(noteId)
)

fun <T> popUnlessRoot(
    stack: MutableList<T>
): Boolean {
    if (stack.size <= 1) return false
    stack.removeAt(stack.lastIndex)
    return true
}
```

JUnit:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NotificationNavigationPolicyTest {
    @Test
    fun notificationRouteHasListAsParent() {
        val route = routeForNotification("note-02")

        assertEquals(
            listOf(
                NoteRoute.ListRoute,
                NoteRoute.DetailsRoute("note-02")
            ),
            route
        )
    }

    @Test
    fun backFromDetailsReturnsList() {
        val stack =
            routeForNotification("note-02").toMutableList()

        assertTrue(popUnlessRoot(stack))
        assertEquals(
            listOf(NoteRoute.ListRoute),
            stack
        )

        assertFalse(popUnlessRoot(stack))
    }
}
```

**Giới hạn:** Test này chỉ xác nhận **chính sách ngăn xếp logic**, không chứng minh TaskStackBuilder/`PendingIntent` đã tạo đúng Activity stack trên Android. Cần kiểm thử runtime riêng.

### 18.3. Kiểm tra PendingIntent bị dùng chung

Một test quan trọng hơn vẻ ngoài:

1. Tạo notification A mở `note-01`.
2. Tạo notification B mở `note-02` khi A vẫn tồn tại.
3. Không bấm ngay; kiểm tra cả hai cùng xuất hiện.
4. Chạm A; ghi nhận id được hiển thị.
5. Quay về và chạm B; ghi nhận id.
6. Đổi thứ tự tạo B rồi A; thử lại.
7. Cập nhật nội dung notification A (vẫn note-01) rồi thử lại.

Kỳ vọng: `note-01` luôn mở `note-01` và `note-02` luôn mở `note-02`. Nếu A mở thành B, kiểm tra **requestCode, Intent.action/data/component và `FLAG_UPDATE_CURRENT`**, không chỉ xem extras.

## 19. Các lỗi thường gặp và hướng sửa

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Nhấn notification mở chi tiết, Back thoát ngay. | Regular Activity được mở mà không có parent task stack; hoặc Compose thiếu đích List. | Dùng `TaskStackBuilder` cho nhiều Activity; tạo `[List, Details]` với một Activity. |
| Nút Up thoát app thay vì về danh sách. | Chỉ `finish()` nhưng parent không có trong stack; hoặc Up callback không dùng navigation đúng. | Xây parent stack và kiểm tra riêng hành vi Up. |
| Notification A mở nội dung B. | Hai PendingIntent chỉ khác extras, dùng chung danh tính. | Phân biệt `data`/requestCode; kiểm tra cập nhật. |
| Nhấn thông báo không mở UI trên Android 12+. | Notification trampoline qua receiver/service. | Đặt explicit Activity PendingIntent ở `setContentIntent`. |
| App target Android 12+ báo thiếu mutability flag. | PendingIntent không khai báo immutable/mutable. | Dùng `FLAG_IMMUTABLE` khi không cần mutable. |
| Không thấy thông báo trên Android 13+. | Chưa có quyền POST_NOTIFICATIONS hoặc channel bị tắt. | Xin quyền hợp lý, kiểm tra channel và trạng thái cho phép. |
| Android mở đúng Activity nhưng Compose luôn ở Danh sách. | Không chuyển noteId từ Intent sang Navigation state. | Đọc id và push key đúng một lần. |
| Back phải bấm 3 lần để về Danh sách. | Push detail trong mỗi recomposition hoặc xử lý lại Intent cũ. | Xử lý request một lần; đừng mutate stack trong composable body. |
| App đang chạy nhận notification mới mà không đổi note. | Chỉ xử lý `onCreate`, bỏ `onNewIntent` trong mode tái sử dụng. | Cập nhật state observability khi nhận Intent mới. |
| Xoay màn hình lại mở detail lần nữa. | Intent đã xử lý vẫn bị replay sau Activity recreation. | Phân biệt restore saved state và yêu cầu mở mới. |
| Mở notification làm mất bản nháp. | Reset stack khi editor còn dữ liệu RAM chưa lưu. | Lưu draft/giữ stack/hỏi xác nhận trước khi thay đổi. |
| Thông báo cũ gây crash ở detail. | Không xử lý noteId không có trong Room. | Màn hình Missing và đường quay về. |
| App mở sai task hoặc nhiều Activity trùng. | Cờ task/launchMode được ghép tùy tiện. | Quay lại mô hình regular Activity với parent hierarchy và kiểm thử lifecycle. |
| App nói “Đã đồng bộ” sau khi quay về từ notification. | Lẫn trạng thái UI với việc ghi Room và sync server. | Chỉ báo đồng bộ sau khi server xác nhận. |
| Deep link public có thể mở dữ liệu riêng tư. | Tin tưởng id trong Intent và không kiểm tra user access. | Kiểm tra xác thực/quyền ở repository/server. |
| Dùng `TaskStackBuilder` nhưng vẫn không có Danh sách Compose. | TaskStackBuilder chỉ dựng Activity, app chỉ có một Activity. | Dựng **in-app navigation stack** riêng. |

### 19.1. Gỡ lỗi theo ba tầng

Khi đường Back từ thông báo sai, hãy xác minh lần lượt:

1. **Notification:** ContentIntent có trỏ trực tiếp tới Activity đúng không?
2. **PendingIntent:** Mỗi note có danh tính Intent phân biệt chưa?
3. **Manifest:** Parent Activity/`exported` có khai báo đúng chưa?
4. **Android task:** Sau khi mở, task có những Activity nào?
5. **Intent handling:** `noteId` được đọc ở `onCreate` hoặc `onNewIntent` đúng lúc không?
6. **Compose navigation:** Back stack có `[List, Details(id)]` hay chỉ có `[List]`?
7. **Back/Up:** Có hai handler cạnh tranh hoặc pop quá một key không?
8. **Data:** Repository có tìm thấy note id và kiểm tra quyền không?
9. **Lifecycle:** Sau xoay màn hình, Intent cũ có bị xử lý lại không?
10. **Draft:** Có state nhập liệu quan trọng nào bị bỏ khi điều hướng không?

Đây là cách tách lỗi **Activity task**, **navigation trong Compose** và **dữ liệu ghi chú**. Không sửa mọi lỗi Back bằng cách thêm `FLAG_ACTIVITY_CLEAR_TASK` — cách đó có thể xóa lịch sử mà người dùng vẫn muốn giữ.

## 20. Thực hành: mở ghi chú từ thông báo rồi quay lại

**Bối cảnh:** Ứng dụng sổ tay Android cần gửi nhắc việc xem ghi chú `note-02`. Khi người dùng chạm thông báo, app mở chi tiết và cho phép quay về Danh sách. Có hai kiểu kiến trúc để học; chỉ chọn **một** phương án phù hợp với dự án đang thực hành.

### 20.1. Dữ liệu thực hành

| Ghi chú | Tiêu đề thông báo | Đích mở |
| --- | --- | --- |
| `note-01` | “Xem kế hoạch học Compose” | Chi tiết note-01 |
| `note-02` | “Xem lịch họp nhóm Android” | Chi tiết note-02 |
| `note-03` | “Kiểm tra ghi chú ngoại tuyến” | Chi tiết note-03 |

Giả định cả ba note đã có trong Room hoặc bộ dữ liệu mẫu. Trong ca kiểm tra “note đã xóa”, chủ động xóa đúng bản ghi trước khi chạm thông báo. Các ca khác **độc lập**, không cộng dồn task hoặc notification nếu đề không chỉ định.

### 20.2. Lựa chọn A — nhiều Activity

Thực hiện:

1. Tạo `MainActivity` hiển thị danh sách.
2. Tạo `NoteDetailActivity` nhận `EXTRA_NOTE_ID` và tải note tương ứng.
3. Khai báo `NoteDetailActivity` có `android:parentActivityName=".MainActivity"`.
4. Tạo `PendingIntent` bằng `TaskStackBuilder.addNextIntentWithParentStack`.
5. Gắn PendingIntent vào `NotificationCompat.Builder.setContentIntent`.
6. Tạo hai thông báo có noteId khác nhau đồng thời.
7. Kiểm tra Back từ detail → MainActivity; Up → danh sách.
8. Kiểm tra Activity/task ở Recents và khi app đang nền.
9. Kiểm tra note đã bị xóa và không có quyền truy cập nếu app có tài khoản.
10. Ghi nhận kết quả theo bảng đánh giá.

### 20.3. Lựa chọn B — một Activity + Compose/Navigation 3

Thực hiện:

1. Tạo `NotesListKey` và `NoteDetailsKey(noteId)`.
2. Tạo back stack bằng `rememberNavBackStack(NotesListKey)`.
3. Dùng `NavDisplay` cùng `entryProvider` cho Danh sách/Chi tiết.
4. Gắn `PendingIntent` trực tiếp đến `MainActivity`, kèm noteId.
5. Nhận Intent và chuyển sang một request **chỉ xử lý một lần**.
6. Theo chính sách bài, tạo stack `[List, Details(noteId)]` khi người dùng mở từ thông báo.
7. Nhấn Back hoặc Up ở detail phải trở về List.
8. Kiểm tra cold start, warm start, `onNewIntent` nếu Activity tái sử dụng.
9. Đảm bảo không push duplicate khi xoay màn hình/recomposition.
10. Thêm xử lý bản nháp trước khi áp dụng reset stack trong sản phẩm có Editor.

**Không bắt buộc làm cả A và B trong cùng một ứng dụng.** Mục tiêu là hiểu loại back stack mà mỗi giải pháp xử lý.

### 20.4. Bảng ghi nhận

| Mã | Kịch bản | Kết quả mong đợi | Quan sát | PASS/FAIL |
| --- | --- | --- | --- | --- |
| P01 | App chưa chạy, chạm note-02. | Mở note-02. | [Điền] | [Điền] |
| P02 | Back từ note-02. | Về Danh sách. | [Điền] | [Điền] |
| P03 | Up từ note-02. | Về Danh sách. | [Điền] | [Điền] |
| P04 | Tạo note-01, note-03 notifications cùng lúc. | Mỗi thông báo mở đúng id. | [Điền] | [Điền] |
| P05 | App nền rồi chạm note-03. | Mở note-03; Back hợp lý. | [Điền] | [Điền] |
| P06 | Xoay khi ở note-02. | Không push trùng. | [Điền] | [Điền] |
| P07 | Note-02 đã xóa. | Missing note + đường về. | [Điền] | [Điền] |
| P08 | Thông báo bị từ chối quyền. | Không crash; UX rõ. | [Điền] | [Điền] |
| P09 | App có bản nháp chưa lưu. | Không mất nội dung thiếu xác nhận. | [Điền] | [Điền] |
| P10 | Từ thông báo mở ứng dụng, xem Recents. | Task theo mô hình đã chọn. | [Điền] | [Điền] |

### 20.5. Tiêu chí hoàn thành

- Có đường điều hướng hợp lệ **Thông báo → Chi tiết → Danh sách**.
- Back và Up được kiểm tra như **hai tương tác riêng**.
- Một thông báo mở một `noteId` chính xác, kể cả khi nhiều thông báo cùng tồn tại.
- `PendingIntent` phù hợp yêu cầu immutable/update và không dùng trampoline.
- Không có màn hình trắng hoặc crash khi id thiếu/đã bị xóa.
- Với Compose, không có lệnh push trực tiếp trong thân composable khi recomposition.
- Không sử dụng `TaskStackBuilder` để giả định đã xây được Navigation 3 stack.
- Dữ liệu Room và bản nháp có chiến lược riêng; không tuyên bố lưu/đồng bộ sai.

### 20.6. Câu hỏi tự kiểm tra

1. Task Android và back stack của Compose khác nhau ở điểm nào?
2. Vì sao mở `NoteDetailActivity` trực tiếp từ notification có thể làm Back rời app ngay?
3. `TaskStackBuilder.addNextIntentWithParentStack` dựa vào thông tin gì để xây Activity cha?
4. Với một Activity/Compose, `TaskStackBuilder` có tự tạo `NoteDetailsKey` không?
5. Nút Up và Back luôn có cùng tác dụng khi ứng dụng được mở từ task ngoài không?
6. Vì sao không nên truyền toàn bộ `NoteEntity` vào `PendingIntent`?
7. Hai Intent chỉ khác `putExtra(EXTRA_NOTE_ID, ...)` có chắc tạo hai PendingIntent riêng không?
8. `FLAG_UPDATE_CURRENT` có còn hoạt động khi PendingIntent là immutable không?
9. Vì sao `FLAG_IMMUTABLE` thường phù hợp cho notification chỉ mở Activity?
10. Vì sao không nên mở Activity từ BroadcastReceiver sau khi nhấn notification trên app target Android 12+?
11. Vì sao Compose không nên gọi `backStack.add(...)` vô điều kiện trong thân composable?
12. `onNewIntent` có được gọi trong mọi lần chạm notification không?
13. Khi ghi chú bị xóa khỏi Room nhưng notification còn, màn hình cần làm gì?
14. Nếu người dùng có bản nháp chưa lưu, điều gì nguy hiểm khi reset stack?
15. Android 13+ có yêu cầu gì ảnh hưởng khả năng phát thông báo?
16. “Đã lưu trên thiết bị” có đồng nghĩa “Đã đồng bộ” không?
17. Vì sao cần test cả Recents và multi-window?
18. Nếu root chỉ còn một key, có nên pop nốt rồi tiếp tục gọi `NavDisplay` không?

### 20.7. Gợi ý tự đối chiếu

1. Task chứa các instance Activity do Android quản lý; Compose stack chứa các đích trong một Activity.
2. Không có parent Activity ở dưới để trở về.
3. Quan hệ parent Activity trong manifest.
4. Không. Phải tự xây state điều hướng ở mức Compose.
5. Không phải ở mọi task/ngữ cảnh ngoài; Up theo cấu trúc app còn Back theo lịch sử.
6. ID nhỏ ổn định, dễ khôi phục và tránh dữ liệu cũ/nhạy cảm.
7. Không. Extras thường không tham gia so khớp danh tính PendingIntent.
8. Có. Ứng dụng tạo PendingIntent vẫn có thể cập nhật extras.
9. Người kích hoạt không cần sửa Intent.
10. Tránh notification trampoline bị hệ thống hạn chế.
11. Recomposition có thể push nhiều lần.
12. Không. Tùy task/launchMode, Android có thể tạo Activity mới.
13. Hiển thị Missing, có lối về danh sách, không crash.
14. Có thể làm mất state editor nếu chưa lưu bền vững.
15. Quyền runtime POST_NOTIFICATIONS cho phần lớn thông báo không được miễn trừ.
16. Không. Room commit và server sync là hai trạng thái riêng.
17. Vì task và cửa sổ có thể được quản lý khác so với chỉ một Activity màn hình đầy đủ.
18. Không nếu không có chính sách phù hợp cho stack rỗng; để hệ thống/cấp cao xử lý root Back.

## 21. Ghi nhớ

- **Chạm thông báo cần mở đúng ghi chú và có đường quay lại hợp lý** — không chỉ mở được Activity.
- **Android task stack** và **back stack của Compose/Navigation 3** là hai lớp khác nhau.
- **Regular Activity** trong ứng dụng nhiều Activity nên có parent stack phù hợp; `TaskStackBuilder` có thể xây từ `android:parentActivityName`.
- **Ứng dụng một Activity** nhận noteId từ Intent và **tự dựng ngăn xếp màn hình** như `[NotesListKey, NoteDetailsKey(id)]` cho `NavDisplay`.
- **Back** đi theo lịch sử; **Up** theo cấp cha của ứng dụng, có thể khác nhau ở một số đường vào từ task ngoài.
- `PendingIntent` cho nhiều ghi chú phải có **danh tính riêng**, không chỉ thay extras. Ưu tiên `FLAG_IMMUTABLE` khi không cần thay đổi Intent từ bên kích hoạt.
- Không dùng **notification trampoline** để mở Activity trên các phiên bản/target bị hạn chế.
- Đừng đẩy key nhiều lần do **recomposition**, **Activity recreation** hoặc xử lý lại Intent đã tiêu thụ.
- Chỉ truyền **noteId**, tải dữ liệu qua **ViewModel/Room** và xử lý ghi chú không tồn tại hoặc không có quyền.
- Cần bảo vệ **bản nháp chưa lưu** trước khi xóa/ngắt các đích. **Room lưu cục bộ khác đồng bộ WorkManager/server**.
- Kiểm tra bằng **thiết bị/runtime**: cold/warm start, Back, Up, nhiều notification, Recents, xoay màn hình, multi-window và lỗi dữ liệu.

### Tài liệu tham khảo chính thức

- [Android Developers — Start an Activity from a Notification](https://developer.android.com/develop/ui/views/notifications/navigation).
- [Android Developers — Tasks and the back stack](https://developer.android.com/guide/components/activities/tasks-and-back-stack).
- [Android Developers — Principles of navigation](https://developer.android.com/guide/navigation/principles).
- [Android Developers — Create a notification](https://developer.android.com/develop/ui/views/notifications/build-notification).
- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/compose/notifications/notification-permission).
- [Android Developers — PendingIntent API](https://developer.android.com/reference/android/app/PendingIntent).
- [Android Developers — TaskStackBuilder API](https://developer.android.com/reference/android/app/TaskStackBuilder).
- [Android Developers — Android 12 notification trampoline restrictions](https://developer.android.com/about/versions/12/behavior-changes-12).
- [Android Developers — Navigation 3 basic DSL](https://developer.android.com/guide/navigation/navigation-3/recipes/basicdsl).
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room).
