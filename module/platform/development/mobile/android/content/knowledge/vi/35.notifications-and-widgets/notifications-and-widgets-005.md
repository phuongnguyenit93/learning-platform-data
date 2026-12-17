# Cập nhật hoặc hủy thông báo khi trạng thái công việc thay đổi

> **Chương:** Thông báo và widget  
> **Bối cảnh:** Ứng dụng sổ tay Android phát triển bằng **Kotlin và Jetpack Compose**, dùng **ViewModel/StateFlow** cho màn hình, **Room** lưu dữ liệu ngoại tuyến và **WorkManager** xử lý đồng bộ, xuất tệp hoặc tải dữ liệu khi đủ điều kiện. Một công việc có thể chuyển từ chờ xử lý sang đang chạy, tạm chờ mạng, thành công, thất bại hoặc bị người dùng hủy. **Thông báo (notification)** phải phản ánh đúng trạng thái đó; không được còn thanh tiến độ 70% sau khi công việc đã kết thúc hoặc hiển thị “Thành công” trước khi dữ liệu được xác nhận.

## 1. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Phân biệt **trạng thái nghiệp vụ của công việc**, `WorkInfo.State` và **trạng thái hiển thị của notification**.
2. Dùng `NotificationManagerCompat.notify(id, notification)` với **cùng notification ID** để **cập nhật** thông báo hiện có, thay vì tạo nhiều thông báo trùng.
3. Dùng `NotificationManagerCompat.cancel(id)` hoặc `cancel(tag, id)` phù hợp để **hủy thông báo**; hiểu rằng hủy notification **không** hủy Worker hoặc yêu cầu HTTP.
4. Thiết kế chính sách thông báo khi công việc **ENQUEUED/RUNNING/WAITING_RETRY/SUCCEEDED/FAILED/CANCEL_REQUESTED/CANCELLED**.
5. Cấu hình **notification channel** trên Android 8.0+, xử lý **POST_NOTIFICATIONS** trên Android 13+ và tôn trọng kênh bị người dùng tắt.
6. Tích hợp WorkManager, Room, ViewModel và Compose để trạng thái hiển thị thống nhất cả khi Activity bị xoay, đóng hoặc process được khởi động lại.
7. Đưa tiến độ, trạng thái thành công/thất bại và nút mở màn hình chi tiết vào notification mà **không làm lộ nội dung nhạy cảm** hoặc tái sử dụng sai PendingIntent.
8. Phân biệt notification thường với **notification của foreground service/long-running worker**; dừng foreground đúng vòng đời thay vì tùy tiện xóa biểu tượng chạy.
9. Kiểm thử các race: hai lượt cập nhật gần nhau, retry sau timeout, bấm Hủy, đổi tài khoản, từ chối quyền thông báo và ứng dụng bị kết thúc.

**Kết quả cần đạt:** Với công việc minh họa `task-42` có `notificationId = 42042`, khi tiến độ đổi **0% → 25% → 70%**, hệ thống chỉ có **một notification đang được cập nhật**. Khi hoàn tất, app **thay** thông báo tiến độ bằng “Đã xuất xong” *hoặc* **hủy** notification theo chính sách. Khi người dùng hủy công việc, app yêu cầu hủy execution, chờ trạng thái xác nhận rồi dọn notification; **không nhầm việc vuốt/xóa notification với hủy tác vụ**.

## 2. Tình huống xuyên suốt: xuất sổ tay thành tệp

Người dùng mở màn hình **Xuất ghi chú**, chọn `acct-A` và bấm **Xuất**. Ứng dụng tạo một công việc và lưu trạng thái vào Room:

~~~text
taskId         = "task-42"
accountId      = "acct-A"
notificationId = 42042
kind           = EXPORT_NOTES
state          = QUEUED
progress       = 0
~~~

Đây là **dữ liệu học tập giả định**, không phải thao tác đã chạy trên thiết bị. Tác vụ xuất tệp có thể được triển khai bằng WorkManager khi có thể hoãn và cần tiếp tục/khôi phục; với lần chuyển dữ liệu lớn được người dùng khởi phát, cần xem xét API chuyên biệt theo phiên bản Android, thay vì mặc định mọi thao tác xuất đều là Worker dài.

### 2.1. Chuỗi trạng thái và hành động với notification

| Sự kiện | Trạng thái nghiệp vụ | Phản hồi trên notification | UI Compose |
| --- | --- | --- | --- |
| Người dùng chọn Xuất | `QUEUED` | Có thể hiện “Đang chờ xuất” hoặc chưa hiện, tùy UX. | Hiện một công việc đang chờ. |
| Worker bắt đầu | `RUNNING`, 0% | **notify(42042, progress 0%)**. | “Đang xuất”, 0%. |
| Đã xử lý 25% | `RUNNING`, 25% | **notify(42042, progress 25%)**. | 25%. |
| Đã xử lý 70% | `RUNNING`, 70% | **notify(42042, progress 70%)**. | 70%. |
| Tệp đã commit thành công | `SUCCEEDED` | **notify(42042, success)** hoặc **cancel(42042)** theo chính sách. | “Đã xuất xong”, đường mở tệp. |
| Mạng lỗi tạm thời | `WAITING_RETRY` | Đổi sang “Chờ kết nối” hoặc hủy progress để tránh tiến độ giả. | “Sẽ thử lại khi phù hợp”. |
| Lỗi định dạng không thể retry | `FAILED` | Đổi thành thông báo lỗi ngắn, có đường tới chi tiết nếu phù hợp. | Hiện lỗi/đề xuất cách sửa. |
| Người dùng bấm Hủy | `CANCEL_REQUESTED` | Có thể hiện “Đang hủy”; **không** báo “Đã hủy” ngay. | Vô hiệu nút Hủy, chờ xác nhận. |
| Hủy đã được xác nhận | `CANCELLED` | **cancel(42042)** hoặc thay bằng “Đã hủy”, tùy UX. | “Đã hủy”, xóa file tạm nếu có. |

### 2.2. Chính sách một notification cho một tác vụ

~~~text
task-42, notificationId = 42042

QUEUED            RUNNING 25%       RUNNING 70%
    │                  │                 │
    └── notify(42042) ─┴── notify(42042) ┴── notify(42042)
                                    │
                       ┌────────────┴─────────────┐
                       ▼                          ▼
                  SUCCEEDED                      CANCELLED
                       │                          │
           notify(42042, success)           cancel(42042)
                 hoặc cancel
~~~

**Hai lỗi dễ mắc:**

1. Tạo notification ID mới ở mỗi lần tiến độ thay đổi, khiến status bar có **hàng chục thông báo “Đang xuất 10%, 20%, 30%…”**.
2. Gọi `cancel(42042)` khi công việc vẫn RUNNING, khiến người dùng không thấy trạng thái; **công việc vẫn chạy** vì `cancel` chỉ thao tác với notification.

### 2.3. Không phải mọi thay đổi công việc đều phải làm phiền người dùng

Với đồng bộ hàng chục ghi chú nhỏ, cập nhật notification cho từng operation sẽ tạo nhiều thông báo và có thể ảnh hưởng pin/trải nghiệm. Chỉ hiện thông báo khi **người dùng chủ động quan tâm**, công việc đủ lâu, lỗi cần can thiệp hoặc có quy định hệ thống (ví dụ foreground service). Trạng thái chi tiết như “còn 3 ghi chú đang chờ” thường có thể hiển thị trong Compose và widget, còn notification chỉ là **bề mặt bổ sung**.

## 3. Phân biệt ba tầng trạng thái

### 3.1. Trạng thái nghiệp vụ: lưu bền trong Room

Ví dụ:

~~~text
QUEUED → RUNNING → SUCCEEDED
             │
             ├── WAITING_RETRY → RUNNING
             ├── FAILED
             └── CANCEL_REQUESTED → CANCELLED
~~~

**Room** là nơi phù hợp để lưu lịch sử, tiến độ xác định và kết quả có thể khôi phục sau khi process chết. Một công việc `SUCCEEDED` theo nghiệp vụ chỉ khi các bước bắt buộc đã commit; ví dụ đã ghi tệp hoàn chỉnh và lưu URI/metadata hợp lệ. **Không coi việc hiển thị notification là bằng chứng dữ liệu đã được lưu.**

### 3.2. Trạng thái WorkManager: lịch thực thi

`WorkInfo.State` có những giá trị thường gặp:

| `WorkInfo.State` | Ý nghĩa về WorkRequest | Không được tự suy ra |
| --- | --- | --- |
| `ENQUEUED` | Work đang được lên lịch, chờ điều kiện hoặc retry. | Không khẳng định “đang upload” hoặc “sắp chạy ngay”. |
| `RUNNING` | Worker đang được thực thi. | Không bảo đảm server đã lưu thành công. |
| `SUCCEEDED` | WorkRequest hoàn tất với `Result.success()`. | Không tự suy ra *mọi* ghi chú của tài khoản đã được đồng bộ. |
| `FAILED` | WorkRequest kết thúc với thất bại. | Không có nghĩa dữ liệu Room đã biến mất. |
| `CANCELLED` | Work bị hủy theo cơ chế scheduler. | Không chứng minh một request server đã gửi được rollback. |
| `BLOCKED` | Work chờ những prerequisite WorkRequest khác trong chuỗi. | Không phải lỗi nghiệp vụ `VERSION_CONFLICT`. |

**Một status giống tên nhau nhưng khác nghĩa:** `WorkInfo.State.BLOCKED` nghĩa là work chưa được chạy vì đang chờ dependency. Ngược lại, `TaskState.NEEDS_ATTENTION` có thể là ghi chú bị server từ chối do conflict. Đừng ghép cả hai thành thông báo “Bạn không có quyền”.

### 3.3. Trạng thái notification: biểu diễn tạm thời

Notification là **giao diện của hệ điều hành**, không phải bảng trạng thái nghiệp vụ:

- Người dùng có thể vuốt xóa thông báo thông thường.
- Channel có thể bị tắt hoặc giảm mức quan trọng.
- Android 13+ có thể không cho app đăng notification thông thường khi chưa được cấp quyền.
- App hoặc Android có thể đăng lại sau process restart, tùy logic.
- Một tác vụ vẫn tồn tại trong Room/WorkManager dù notification đã bị hủy.

**Quy tắc:** Hãy **lưu trạng thái công việc ở Room/repository**, phát notification từ trạng thái đó và giữ UI Compose đồng bộ qua Flow. Không đọc số notification hiện có rồi suy ngược rằng công việc đã kết thúc.

## 4. Hai thao tác cốt lõi: notify cùng ID và cancel đúng ID

AndroidX `NotificationManagerCompat` cho phép:

~~~kotlin
// Thêm thông báo mới nếu ID chưa tồn tại,
// hoặc cập nhật thông báo hiện có khi ID giống nhau.
NotificationManagerCompat.from(context)
    .notify(42042, updatedNotification)

// Hủy riêng thông báo với ID 42042.
NotificationManagerCompat.from(context)
    .cancel(42042)
~~~

**Cùng một ID là cơ chế cập nhật**: thay tiêu đề, nội dung, progress bar, nút tương tác hoặc biến thành thông báo kết quả. `notify(42043, ...)` tạo **notification khác**; nó không cập nhật 42042.

### 4.1. Tag và ID

Hai dạng cần phân biệt:

~~~kotlin
manager.notify(42042, notification)
manager.notify("export-acct-A", 42042, notification)

manager.cancel(42042)
manager.cancel("export-acct-A", 42042)
~~~

Notification có **tag + ID** phải được cập nhật/hủy bằng đúng cặp. `cancel(42042)` không được coi là cách chắc chắn xóa notification đã đăng dưới `("export-acct-A", 42042)`. Tạo một quy ước ổn định và dùng xuyên suốt toàn ứng dụng.

### 4.2. ID ổn định, duy nhất và không đụng giữa tài khoản

**Không dùng `System.currentTimeMillis().toInt()` hoặc `Random.nextInt()` mỗi lần cập nhật.** ID mới sẽ tạo thông báo mới. Với nhiều task, không dùng một hằng `NOTIFICATION_ID = 1` cho tất cả nếu bạn muốn hiển thị chúng riêng biệt.

Một cách an toàn về thiết kế là **cấp notificationId khi tạo task và lưu trong Room**:

~~~text
taskId    accountId    notificationId
task-42   acct-A       42042
task-43   acct-A       42043
task-91   acct-B       42091
~~~

ID có thể đến từ một bộ cấp số/sequence bền vững trong app, có xử lý namespace/không trùng. `String.hashCode()` không bảo đảm duy nhất, và `hashCode()` âm có thể gây khó dùng trong giao thức khác; nếu sử dụng phép băm, cần cơ chế kiểm tra collision. Khi đổi tài khoản, **không để kết quả cũ của A cập nhật notification của B**.

### 4.3. Cancel notification không phải cancel work

~~~text
manager.cancel(notificationId)
     └── Chỉ gỡ thông báo khỏi khay.

workManager.cancelWorkById(workId)
     └── Yêu cầu hủy WorkRequest tương ứng.

repository.requestCancel(taskId)
     └── Lưu ý định hủy và xử lý trạng thái nghiệp vụ.
~~~

Một tính năng Hủy đúng có thể cần **cả ba bước**, nhưng không được trộn thứ tự khiến UI khẳng định `CANCELLED` trước khi hệ thống xác nhận. Nếu server đã nhận một lệnh ghi, cancel local Worker **không tự đảo ngược side effect ở server**; tác vụ upload cần API hủy/đối soát phù hợp.

## 5. Chuẩn bị notification channel và quyền thông báo

### 5.1. Android 8.0+: tạo notification channel

Trên Android 8.0 (API 26)+, notification được đăng vào một **channel**. Channel mô tả loại thông báo và mức độ quan trọng, cho phép người dùng kiểm soát âm thanh, rung và việc hiển thị.

Với tiến độ xuất tệp, chọn **IMPORTANCE_LOW** thường phù hợp hơn `HIGH`, vì mỗi lần progress đổi không phải sự kiện khẩn cấp:

~~~kotlin
package com.example.notebook.notifications

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

object ExportChannels {
    const val PROGRESS = "export_tasks_v1"

    fun ensureCreated(context: Context) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return

        val channel = NotificationChannel(
            PROGRESS,
            "Xuất và xử lý ghi chú",
            NotificationManager.IMPORTANCE_LOW
        ).apply {
            description = "Tiến độ và kết quả xuất dữ liệu do bạn yêu cầu"
        }

        context.getSystemService(NotificationManager::class.java)
            .createNotificationChannel(channel)
    }
}
~~~

**Gọi `ensureCreated` khi khởi tạo tính năng**, trước khi đăng notification. Gọi lại với cùng ID là thao tác hợp lệ, nhưng sau khi channel đã được tạo, **mức importance và các hành vi người dùng đã chỉnh không thể tùy tiện ghi đè bằng code**. Nếu muốn thay đổi đặc tính kênh một cách thực sự, cần thiết kế migration/channel mới và tôn trọng lựa chọn người dùng.

**Không đổi channel ID mỗi lần process restart**: tạo hàng loạt channel rác hoặc làm người dùng phải chỉnh lại settings. Đặt ID ổn định và phiên bản hóa khi thật sự có thay đổi chính sách.

### 5.2. Android 13+: POST_NOTIFICATIONS là quyền runtime

Khi ứng dụng target API phù hợp trên Android 13 (API 33)+, việc đăng **thông báo không phải ngoại lệ** thường yêu cầu người dùng cấp quyền `POST_NOTIFICATIONS`:

~~~xml
<uses-permission
    android:name="android.permission.POST_NOTIFICATIONS" />
~~~

Ví dụ yêu cầu quyền từ **Activity/Compose UI**, không từ Worker:

~~~kotlin
import android.Manifest
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun EnableExportNotificationsButton(
    onResult: (Boolean) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        onResult(granted)
    }

    if (Build.VERSION.SDK_INT >= 33) {
        Button(
            onClick = {
                launcher.launch(Manifest.permission.POST_NOTIFICATIONS)
            }
        ) {
            Text("Bật thông báo tiến độ")
        }
    }
}
~~~

Đây chỉ là **một phần của luồng xin quyền**: trước khi hiện nút/prompt, app nên giải thích lợi ích, kiểm tra quyền đã cấp và tuân thủ hành vi khi người dùng từ chối/không muốn hỏi lại. Không tự động gọi `launcher.launch` từ thân composable sau mỗi recomposition.

**Nếu người dùng từ chối:** công việc trong Room/WorkManager **vẫn có thể thực hiện** khi hệ thống cho phép. App có thể hiển thị tiến độ trong Compose, lịch sử công việc hoặc widget; không tự báo “xuất thất bại” chỉ vì không thể hiện notification. Không spam lại hộp thoại xin quyền.

### 5.3. Kiểm tra thêm channel bị tắt

`NotificationManagerCompat.areNotificationsEnabled()` cho biết trạng thái thông báo ở cấp ứng dụng, nhưng từng channel cũng có thể bị tắt. Đối với Android 8.0+, có thể đọc:

~~~kotlin
import android.app.NotificationManager
import android.os.Build

fun isExportChannelEnabled(
    manager: NotificationManager
): Boolean {
    if (Build.VERSION.SDK_INT < 26) return true
    return manager.getNotificationChannel(ExportChannels.PROGRESS)
        ?.importance != NotificationManager.IMPORTANCE_NONE
}
~~~

Nếu channel chưa được tạo, giá trị `null` cần được xử lý sau bước `ensureCreated()`; hàm ví dụ phía trên chỉ minh họa kiểm tra importance của channel đã có. Không tìm cách bật lại channel người dùng đã tắt bằng cách tạo đi tạo lại cùng channel ID.

### 5.4. Notification thường khác notification bắt buộc của FGS

Với **foreground service** hoặc WorkManager foreground worker, notification tham gia vòng đời foreground và phải đáp ứng các điều kiện riêng. Trên Android 13+, khi người dùng từ chối `POST_NOTIFICATIONS`, foreground service vẫn phải cung cấp notification đúng quy định; cách hiển thị có thể khác trong notification drawer và vùng quản lý tác vụ của hệ thống.

**Không áp dụng quy tắc “không có quyền thì bỏ qua toàn bộ notification” cho một foreground service đang hoạt động.** Service phải chuyển sang foreground hợp lệ và dừng đúng API, không dùng `cancel(id)` của notification thường để lách cơ chế foreground.

## 6. Kotlin NotificationController: tạo, cập nhật, hủy theo cùng ID

Ví dụ sau quản lý **notification thông thường cho công việc có thể hoãn**. Nó không tự đăng ký một foreground service. Để bảo vệ nội dung ghi chú, notification chỉ hiện tên tác vụ và phần trăm, **không** chứa body của note, token hay đường dẫn tệp nhạy cảm.

### 6.1. Kiểu dữ liệu đầu vào

~~~kotlin
package com.example.notebook.notifications

data class NotificationTask(
    val taskId: String,
    val accountId: String,
    val notificationId: Int
)

enum class NotificationPhase {
    QUEUED,
    RUNNING,
    WAITING_RETRY,
    CANCEL_REQUESTED,
    SUCCEEDED,
    FAILED
}

interface TaskNotifier {
    fun publish(
        task: NotificationTask,
        phase: NotificationPhase,
        percent: Int = 0
    ): Boolean

    fun dismiss(task: NotificationTask)
}
~~~

**Cần giữ ổn định `taskId`, `notificationId` và account scope** trong Room. Các loại trạng thái ở đây là **bản trình bày**, không phải toàn bộ state machine của dữ liệu nghiệp vụ.

### 6.2. Cài đặt NotificationTaskPublisher

~~~kotlin
package com.example.notebook.notifications

import android.Manifest
import android.app.Notification
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.example.notebook.MainActivity

class NotificationTaskPublisher(
    private val context: Context
) : TaskNotifier {
    companion object {
        const val EXTRA_TASK_ID = "extra_task_id"
    }

    private val manager = NotificationManagerCompat.from(context)

    init {
        ExportChannels.ensureCreated(context)
    }

    private fun canPostRegularNotification(): Boolean {
        if (!manager.areNotificationsEnabled()) return false

        if (
            Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.POST_NOTIFICATIONS
            ) != PackageManager.PERMISSION_GRANTED
        ) {
            return false
        }

        if (Build.VERSION.SDK_INT >= 26) {
            val systemManager =
                context.getSystemService(NotificationManager::class.java)
            val channel =
                systemManager.getNotificationChannel(ExportChannels.PROGRESS)
            if (channel == null ||
                channel.importance == NotificationManager.IMPORTANCE_NONE
            ) {
                return false
            }
        }
        return true
    }

    private fun detailPendingIntent(
        task: NotificationTask
    ): PendingIntent {
        val intent = Intent(context, MainActivity::class.java).apply {
            // Dữ liệu unique để PendingIntent khác nhau theo task.
            data = Uri.Builder()
                .scheme("notebook")
                .authority("task")
                .appendPath(task.taskId)
                .build()
            putExtra(EXTRA_TASK_ID, task.taskId)
            flags =
                Intent.FLAG_ACTIVITY_CLEAR_TOP or
                    Intent.FLAG_ACTIVITY_SINGLE_TOP
        }

        return PendingIntent.getActivity(
            context,
            task.notificationId,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or
                PendingIntent.FLAG_IMMUTABLE
        )
    }

    private fun buildNotification(
        task: NotificationTask,
        phase: NotificationPhase,
        percent: Int
    ): Notification {
        val safePercent = percent.coerceIn(0, 100)

        val title = when (phase) {
            NotificationPhase.QUEUED -> "Đang chờ xuất ghi chú"
            NotificationPhase.RUNNING -> "Đang xuất ghi chú"
            NotificationPhase.WAITING_RETRY -> "Đang chờ thử lại"
            NotificationPhase.CANCEL_REQUESTED -> "Đang hủy công việc"
            NotificationPhase.SUCCEEDED -> "Đã xuất xong"
            NotificationPhase.FAILED -> "Không xuất được ghi chú"
        }

        val description = when (phase) {
            NotificationPhase.QUEUED ->
                "Công việc đã được ghi nhận."
            NotificationPhase.RUNNING ->
                "Đã xử lý " + safePercent + "%"
            NotificationPhase.WAITING_RETRY ->
                "Sẽ thử lại khi đủ điều kiện."
            NotificationPhase.CANCEL_REQUESTED ->
                "Đang dừng và dọn dẹp dữ liệu tạm."
            NotificationPhase.SUCCEEDED ->
                "Chạm để xem tệp đã xuất."
            NotificationPhase.FAILED ->
                "Chạm để xem lỗi và cách thử lại."
        }

        // Thông tin trên lockscreen không lộ nội dung ghi chú.
        val publicVersion = NotificationCompat.Builder(
            context,
            ExportChannels.PROGRESS
        )
            .setSmallIcon(android.R.drawable.stat_sys_upload)
            .setContentTitle("Sổ tay")
            .setContentText("Có trạng thái công việc mới.")
            .build()

        val builder = NotificationCompat.Builder(
            context,
            ExportChannels.PROGRESS
        )
            .setSmallIcon(android.R.drawable.stat_sys_upload)
            .setContentTitle(title)
            .setContentText(description)
            .setContentIntent(detailPendingIntent(task))
            .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
            .setPublicVersion(publicVersion)
            .setOnlyAlertOnce(true)
            .setAutoCancel(
                phase == NotificationPhase.SUCCEEDED ||
                    phase == NotificationPhase.FAILED
            )
            .setOngoing(phase == NotificationPhase.RUNNING)

        if (phase == NotificationPhase.RUNNING) {
            builder.setProgress(100, safePercent, false)
        } else {
            // Xóa progress bar khi chuyển sang trạng thái khác.
            builder.setProgress(0, 0, false)
        }

        return builder.build()
    }

    /**
     * Return false nếu người dùng/Android chưa cho đăng
     * notification thông thường. Công việc vẫn có thể chạy.
     */
    override fun publish(
        task: NotificationTask,
        phase: NotificationPhase,
        percent: Int
    ): Boolean {
        if (!canPostRegularNotification()) return false
        return try {
            // Mọi lần đều dùng task.notificationId ổn định.
            @Suppress("MissingPermission")
            manager.notify(
                task.notificationId,
                buildNotification(task, phase, percent)
            )
            true
        } catch (denied: SecurityException) {
            false
        }
    }

    override fun dismiss(task: NotificationTask) {
        manager.cancel(task.notificationId)
    }
}
~~~

**Lưu ý tích hợp:** `MainActivity` trong ví dụ là Activity thực tế của app và phải được tạo/đổi package khi tích hợp. Activity cần lấy `EXTRA_TASK_ID`, xác định account đã xác thực, kiểm tra quyền xem task rồi điều hướng. **PendingIntent không phải authorization token**; việc người dùng bấm vào notification không cho phép mở ghi chú của tài khoản khác.

Ví dụ dùng biểu tượng hệ thống để dễ đọc; trong ứng dụng phát hành, nên tạo **small icon đơn sắc** riêng phù hợp quy tắc notification. Nếu `NotificationCompat` hoặc API phiên bản dự án dùng có yêu cầu khác, kiểm tra dependency AndroidX Core đang sử dụng.

### 6.3. Gọi cập nhật bằng cùng ID

~~~kotlin
val task = NotificationTask(
    taskId = "task-42",
    accountId = "acct-A",
    notificationId = 42042
)

val publisher = NotificationTaskPublisher(context)
publisher.publish(task, NotificationPhase.QUEUED)
publisher.publish(task, NotificationPhase.RUNNING, percent = 25)
publisher.publish(task, NotificationPhase.RUNNING, percent = 70)
publisher.publish(task, NotificationPhase.SUCCEEDED)

// Nếu UX chọn ẩn thay vì giữ thông báo kết quả:
publisher.dismiss(task)
~~~

Chỉ có **một ID 42042** được cập nhật. Hệ điều hành có thể điều chỉnh thời điểm hiển thị hoặc sắp xếp, nhưng ứng dụng **không cố tình tạo thêm notification** ở mỗi mốc tiến độ.

### 6.4. Khi thành công, giữ thông báo hay hủy?

Hai chính sách đều có thể hợp lý:

- **Giữ một thông báo hoàn thành:** người dùng có thể chạm để mở tệp đã xuất, đặc biệt nếu họ rời app trong lúc xử lý. Chuyển `RUNNING` thành `SUCCEEDED`, gỡ progress bar và dùng `setAutoCancel(true)`.
- **Hủy ngay:** phù hợp tác vụ nhỏ, không cần người dùng thực hiện thêm hành động; trạng thái thành công vẫn được ghi trong Room và hiển thị ở màn hình lịch sử.

**Đừng làm cả hai liên tiếp** nếu mục tiêu là người dùng nhìn thấy thông báo thành công: `notify(success)` rồi `cancel` tức thì có thể khiến notification vừa xuất hiện đã biến mất.

## 7. Lưu trạng thái công việc trong Room để có thể khôi phục

Một notification không phải nơi lưu trạng thái. Khi Activity bị xoay, process chết hoặc người dùng xóa notification, công việc vẫn có thể có kết quả trong Room. Ta thiết kế bảng `export_tasks` chứa định danh và trạng thái chính thức.

### 7.1. Entity và DAO có điều kiện chuyển trạng thái

~~~kotlin
package com.example.notebook.tasks

import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Index
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(
    tableName = "export_tasks",
    indices = [
        Index(value = ["notificationId"], unique = true),
        Index(value = ["accountId", "state"])
    ]
)
data class ExportTaskEntity(
    @PrimaryKey val taskId: String,
    val accountId: String,
    val notificationId: Int,
    val state: String = "QUEUED",
    val progress: Int = 0,
    val revision: Long = 0,
    val resultUri: String? = null
)

@Dao
interface ExportTaskDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(task: ExportTaskEntity)

    @Query(
        "SELECT * FROM export_tasks " +
            "WHERE taskId = :taskId AND accountId = :accountId LIMIT 1"
    )
    suspend fun findForAccount(
        accountId: String,
        taskId: String
    ): ExportTaskEntity?

    @Query(
        "SELECT * FROM export_tasks " +
            "WHERE taskId = :taskId AND accountId = :accountId LIMIT 1"
    )
    fun observeForAccount(
        accountId: String,
        taskId: String
    ): Flow<ExportTaskEntity?>

    @Query(
        "UPDATE export_tasks " +
            "SET state = 'RUNNING', revision = revision + 1 " +
            "WHERE taskId = :taskId AND accountId = :accountId " +
            "AND state IN ('QUEUED', 'WAITING_RETRY', 'RUNNING')"
    )
    suspend fun markRunning(
        accountId: String,
        taskId: String
    ): Int

    @Query(
        "UPDATE export_tasks " +
            "SET progress = :percent, revision = revision + 1 " +
            "WHERE taskId = :taskId AND accountId = :accountId " +
            "AND state = 'RUNNING' AND progress <= :percent"
    )
    suspend fun updateProgressIfRunning(
        accountId: String,
        taskId: String,
        percent: Int
    ): Int

    @Query(
        "UPDATE export_tasks " +
            "SET state = 'WAITING_RETRY', revision = revision + 1 " +
            "WHERE taskId = :taskId AND accountId = :accountId " +
            "AND state = 'RUNNING'"
    )
    suspend fun markWaitingRetry(
        accountId: String,
        taskId: String
    ): Int

    @Query(
        "UPDATE export_tasks " +
            "SET state = 'SUCCEEDED', progress = 100, " +
            "resultUri = :resultUri, revision = revision + 1 " +
            "WHERE taskId = :taskId AND accountId = :accountId " +
            "AND state = 'RUNNING'"
    )
    suspend fun markSucceeded(
        accountId: String,
        taskId: String,
        resultUri: String
    ): Int

    @Query(
        "UPDATE export_tasks " +
            "SET state = 'FAILED', revision = revision + 1 " +
            "WHERE taskId = :taskId AND accountId = :accountId " +
            "AND state = 'RUNNING'"
    )
    suspend fun markFailed(
        accountId: String,
        taskId: String
    ): Int

    @Query(
        "UPDATE export_tasks " +
            "SET state = 'CANCEL_REQUESTED', revision = revision + 1 " +
            "WHERE taskId = :taskId AND accountId = :accountId " +
            "AND state IN ('QUEUED', 'RUNNING', 'WAITING_RETRY')"
    )
    suspend fun requestCancel(
        accountId: String,
        taskId: String
    ): Int

    @Query(
        "UPDATE export_tasks " +
            "SET state = 'CANCELLED', revision = revision + 1 " +
            "WHERE taskId = :taskId AND accountId = :accountId " +
            "AND state = 'CANCEL_REQUESTED'"
    )
    suspend fun confirmCancelled(
        accountId: String,
        taskId: String
    ): Int
}
~~~

**Những điểm quan trọng:**

- `notificationId` là **định danh ổn định được lưu bền**; nếu app restart, nó vẫn tìm ra đúng notification cần cập nhật hoặc hủy.
- `accountId` được dùng trong mọi truy vấn/UPDATE, tránh cập nhật trạng thái công việc của tài khoản khác.
- `revision` tăng khi một sự kiện trạng thái được commit. Nó giúp xác định snapshot mới hơn khi chẩn đoán và xử lý đồng thời; để bảo vệ đầy đủ trước race nhiều process, cần coordinator có cơ chế serialization/compare-and-swap thích hợp.
- `UPDATE ... AND state = 'RUNNING'` ngăn một update progress hoặc success cũ vô tình ghi đè trạng thái `CANCEL_REQUESTED`/terminal.
- `progress <= :percent` ngăn tiến độ thụt lùi **trong cùng lượt công việc**. Nếu retry phải bắt đầu lại từ 0 một cách hợp lệ, cần một **attempt/generation** riêng để reset progress và phân biệt tiến độ từng lượt; không dùng điều kiện tăng đơn điệu này cho dữ liệu có semantics khác.
- `markRunning` cho phép `RUNNING` khi Worker được lên lịch lại sau process death nhưng Room còn trạng thái RUNNING. Nếu người dùng đã yêu cầu hủy, truy vấn không đưa trạng thái đó quay lại RUNNING.
- `resultUri` chỉ nên chứa URI/metadata được phép lưu và được xác minh khi mở; nó không phải bằng chứng người dùng hiện tại có quyền truy cập file.

**Schema minh họa:** Để dùng production, bổ sung migration, thời gian cập nhật, mã lỗi đã phân loại, task type, thời hạn giữ lịch sử, cancel reason và ràng buộc sở hữu dữ liệu. Không đặt access token, toàn bộ ghi chú nhạy cảm hay nội dung file vào bảng chỉ để tạo notification.

### 7.2. Chuyển trạng thái phải dựa trên kết quả nghiệp vụ, không dựa trên thời gian

~~~text
Export thực sự tạo file tạm
        │
        ▼
Ghi file hoàn chỉnh, xác minh metadata
        │
        ▼
Atomic rename/commit theo cách lưu file đã chọn
        │
        ▼
Room.markSucceeded(taskId, resultUri) thành công
        │
        ▼
Notification đổi sang "Đã xuất xong"
~~~

Đừng dùng `delay(2000)` rồi `notify(SUCCEEDED)` vì “đã chờ hai giây”, cũng đừng coi `setProgress(100)` là ACK. **100% bytes xử lý** có thể vẫn chưa bao gồm bước ghi/commit cuối hoặc xác nhận từ server.

Nếu `markSucceeded` bị từ chối vì task đã chuyển `CANCEL_REQUESTED`, lớp nghiệp vụ phải quyết định liệu artifact đã hoàn tất có thể hủy, xóa hay cần đối soát; **không tự phát notification thành công khi Room vẫn nói đang hủy**.

## 8. Projector: biến trạng thái Room thành notification

Thay vì mỗi màn hình, Worker và receiver tự tạo notification theo cách riêng, hãy có **một thành phần chuyên hiển thị** đọc trạng thái mới nhất từ Room rồi quyết định `publish` hay `dismiss`.

### 8.1. Cài đặt projector cho một process

~~~kotlin
package com.example.notebook.notifications

import com.example.notebook.tasks.ExportTaskDao
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class ExportNotificationProjector(
    private val tasks: ExportTaskDao,
    private val publisher: TaskNotifier
) {
    private val lock = Mutex()

    suspend fun refresh(
        accountId: String,
        taskId: String
    ) = lock.withLock {
        val latest = tasks.findForAccount(accountId, taskId)
            ?: return@withLock

        val notificationTask = NotificationTask(
            taskId = latest.taskId,
            accountId = latest.accountId,
            notificationId = latest.notificationId
        )

        when (latest.state) {
            "QUEUED" -> publisher.publish(
                notificationTask, NotificationPhase.QUEUED
            )
            "RUNNING" -> publisher.publish(
                notificationTask,
                NotificationPhase.RUNNING,
                percent = latest.progress
            )
            "WAITING_RETRY" -> publisher.publish(
                notificationTask, NotificationPhase.WAITING_RETRY
            )
            "CANCEL_REQUESTED" -> publisher.publish(
                notificationTask, NotificationPhase.CANCEL_REQUESTED
            )
            "SUCCEEDED" -> publisher.publish(
                notificationTask, NotificationPhase.SUCCEEDED
            )
            "FAILED" -> publisher.publish(
                notificationTask, NotificationPhase.FAILED
            )
            "CANCELLED" -> publisher.dismiss(notificationTask)
        }
    }
}
~~~

**Một điểm thiết kế đáng giá:** Caller không truyền `RUNNING, 25%` hoặc `SUCCEEDED` do nó tự đoán. Nó chỉ yêu cầu `refresh(taskId)`, còn projector **đọc lại trạng thái đã commit**. Điều này giảm nguy cơ callback tiến độ chậm đến sau khi Room đã ghi `SUCCEEDED` rồi đăng đè thông báo thành 70%.

**Giới hạn:** `Mutex` trên bảo vệ các lần `refresh` **thông qua cùng instance trong cùng process**; không tự đồng bộ nếu có hai process, hai instance projector độc lập hoặc thành phần khác gọi thẳng `notify`. Trong ứng dụng cần nhiều process, thiết kế một notification owner/coordinator duy nhất và cơ chế kiểm tra revision có tính nguyên tử. Không lấy ví dụ này làm bằng chứng xử lý mọi race phân tán.

### 8.2. Chính sách hiển thị terminal

Projector ở trên **giữ** thông báo `SUCCEEDED`/`FAILED` và **hủy** thông báo `CANCELLED`. Đây chỉ là chính sách UX mẫu. Có thể thay:

~~~kotlin
// Chính sách khác: tác vụ nhỏ, chỉ cần lịch sử trong app.
when (latest.state) {
    "SUCCEEDED", "CANCELLED" ->
        publisher.dismiss(notificationTask)

    "FAILED" ->
        publisher.publish(
            notificationTask, NotificationPhase.FAILED
        )

    // Các nhánh khác như trước...
}
~~~

Nếu dùng `NotificationManagerCompat.cancelAll()`, tất cả thông báo mà app đang quản lý theo API đó có thể biến mất, kể cả thông báo của **task khác hoặc tài khoản khác**. Đối với một task kết thúc, ưu tiên **cancel đúng ID/tag** thay vì `cancelAll`.

### 8.3. Không hiện nội dung nhạy cảm qua notification

Một notification có thể xuất hiện trên màn hình khóa hoặc đồng bộ với thiết bị đeo tùy cài đặt hệ thống. Vì vậy:

~~~text
Nên:
  "Đã xuất xong sổ tay"
  "Có 3 thay đổi cần xử lý"
  "Chạm để xem chi tiết"

Tránh:
  Toàn bộ body ghi chú
  Access token hoặc refresh token
  Nội dung lỗi backend chứa dữ liệu riêng tư
  Đường dẫn tệp nhạy cảm hoặc email tài khoản không cần thiết
~~~

`VISIBILITY_PRIVATE` và `publicVersion` giúp giảm lượng dữ liệu hiển thị trên lockscreen theo cài đặt, nhưng không thay việc **không đưa dữ liệu nhạy cảm vào notification ngay từ đầu**.

## 9. WorkManager: cập nhật tiến độ khi Worker thực sự chạy

Với công việc **có thể hoãn và phải tiếp tục sau khi app không còn hiển thị**, WorkManager là lựa chọn thông dụng. Trong ví dụ `task-42`:

1. Người dùng yêu cầu xuất, ứng dụng **tạo task trong Room**.
2. Repository enqueue một WorkRequest có `taskId` và `accountId`, **không chứa token hay nội dung ghi chú**.
3. Khi Worker bắt đầu, nó đổi Room sang `RUNNING`, rồi projector cập nhật notification.
4. Sau mỗi mốc tiến độ có ý nghĩa, Worker ghi Room, gọi `setProgress` để WorkInfo có tiến độ phụ trợ và yêu cầu projector refresh.
5. Khi xuất xong và đã commit tệp, Worker đánh dấu `SUCCEEDED`, rồi projector thay thông báo progress bằng kết quả.
6. Khi lỗi tạm thời, Worker chuyển `WAITING_RETRY` và trả `Result.retry()`; khi lỗi không thể khắc phục tự động, đánh dấu `FAILED`.

### 9.1. Interface tầng xuất tệp

~~~kotlin
package com.example.notebook.tasks

data class ExportArtifact(
    val uriString: String
)

class InvalidExportRequestException(
    message: String
) : Exception(message)

interface ExportEngine {
    /**
     * Chỉ trả kết quả khi tệp thực sự được commit và kiểm tra.
     * Callback percent chỉ báo tiến độ, không xác nhận thành công.
     */
    suspend fun export(
        task: ExportTaskEntity,
        onProgress: suspend (Int) -> Unit
    ): ExportArtifact
}
~~~

`ExportEngine` là một interface dành cho dependency injection. Production implementation phải thực sự tạo tệp, ghi vào vùng lưu trữ được phép, đảm bảo cleanup khi hủy, không đặt file tạm làm “đã hoàn thành” và có chiến lược resume hoặc ghi lại an toàn khi Worker được chạy lại.

### 9.2. CoroutineWorker có Room state và notification projector

Ví dụ sử dụng **Hilt Worker** để nhận dependency. Những phần cấu hình Hilt, WorkManager Configuration.Provider và dependencies trong Gradle phải được bổ sung theo dự án thật; code dưới đây tập trung vào **quan hệ giữa trạng thái công việc và notification**.

~~~kotlin
package com.example.notebook.tasks

import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import com.example.notebook.notifications.ExportNotificationProjector
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject
import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

@HiltWorker
class ExportTaskWorker @AssistedInject constructor(
    @Assisted appContext: Context,
    @Assisted params: WorkerParameters,
    private val dao: ExportTaskDao,
    private val engine: ExportEngine,
    private val notifications: ExportNotificationProjector
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val taskId = inputData.getString("taskId")
            ?: return Result.failure()
        val accountId = inputData.getString("accountId")
            ?: return Result.failure()

        val started = dao.markRunning(accountId, taskId)
        if (started == 0) {
            // Đã terminal/cancel/không thuộc account được giao.
            notifications.refresh(accountId, taskId)
            return Result.success()
        }
        notifications.refresh(accountId, taskId)

        val task = dao.findForAccount(accountId, taskId)
            ?: return Result.failure()

        return try {
            val artifact = engine.export(task) { rawPercent ->
                currentCoroutineContext().ensureActive()

                // 100% chỉ xuất hiện sau khi kết quả được commit.
                val percent = rawPercent.coerceIn(0, 99)
                val updated = dao.updateProgressIfRunning(
                    accountId, taskId, percent
                )
                if (updated == 0) {
                    throw CancellationException(
                        "Task không còn RUNNING hoặc đã bị hủy."
                    )
                }

                setProgress(
                    workDataOf("percent" to percent)
                )
                notifications.refresh(accountId, taskId)
            }

            val committed = dao.markSucceeded(
                accountId,
                taskId,
                artifact.uriString
            )
            // Chỉ đăng thành công nếu Room đã nhận kết quả.
            notifications.refresh(accountId, taskId)
            if (committed == 1) {
                Result.success()
            } else {
                // Ví dụ: user đã yêu cầu hủy trước khi lưu terminal.
                // Artifact phải được đối soát/dọn theo policy.
                Result.success()
            }
        } catch (cancel: CancellationException) {
            // WorkManager hoặc domain có thể đã yêu cầu ngừng.
            // Không tự coi mọi cancellation là user CANCELLED.
            throw cancel
        } catch (network: IOException) {
            dao.markWaitingRetry(accountId, taskId)
            notifications.refresh(accountId, taskId)
            Result.retry()
        } catch (invalid: InvalidExportRequestException) {
            dao.markFailed(accountId, taskId)
            notifications.refresh(accountId, taskId)
            Result.failure()
        }
    }
}
~~~

**Điểm phải hiểu trước khi dùng code:**

- `@HiltWorker` yêu cầu cấu hình DI thích hợp; không kỳ vọng WorkerFactory mặc định tự tạo constructor có `ExportTaskDao`, `ExportEngine` và `ExportNotificationProjector`.
- Ví dụ **không dùng notification để xác nhận commit**: Worker chỉ cập nhật notification khi Room đã ghi state mới.
- `setProgress` cập nhật thông tin `WorkInfo` để quan sát, nhưng UI nên xem **Room task state** là nguồn sự thật nghiệp vụ. Mốc 99% không được tự biến thành 100% trước khi file được commit.
- Một **CancellationException** có thể do người dùng yêu cầu hủy, WorkManager stop vì constraints/quota hoặc Android hủy execution. Không được tự đánh dấu `CANCELLED` cho mọi loại dừng; cần một coordinator dựa vào **ý định hủy đã lưu trong Room** và trạng thái WorkInfo/cleanup.
- Nếu Worker bị kill đột ngột, `finally` cũng có thể không chạy. Vì vậy phải có **reconciliation** để xử lý notification progress còn sót và các task từng RUNNING.
- Ví dụ chưa có vòng lặp retry giới hạn theo lỗi domain, chưa xử lý tất cả loại exception của file/URI và không phải full implementation của một exporter. Các quyết định đó thuộc `ExportEngine`/repository thực tế.

### 9.3. Scheduler tạo một WorkRequest theo task ID

~~~kotlin
package com.example.notebook.tasks

import android.content.Context
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

fun uniqueExportName(
    accountId: String,
    taskId: String
): String = "export-task:" + accountId + ":" + taskId

class ExportTaskScheduler(
    context: Context
) {
    private val workManager =
        WorkManager.getInstance(context.applicationContext)

    fun enqueue(task: ExportTaskEntity) {
        val request = OneTimeWorkRequestBuilder<ExportTaskWorker>()
            .setInputData(
                workDataOf(
                    "taskId" to task.taskId,
                    "accountId" to task.accountId
                )
            )
            .build()

        workManager.enqueueUniqueWork(
            uniqueExportName(task.accountId, task.taskId),
            ExistingWorkPolicy.KEEP,
            request
        )
    }

    fun requestCancel(accountId: String, taskId: String) {
        workManager.cancelUniqueWork(
            uniqueExportName(accountId, taskId)
        )
    }
}
~~~

**Vì sao `KEEP` ở đây?** Mỗi export task có **một ID bất biến riêng** và mục tiêu là không tạo thêm Worker trùng cho **chính export đó**. Với một hàng đợi outbox được cập nhật liên tục, chính sách `KEEP` có thể tạo race bỏ lượt đánh thức mới khi work cũ sắp kết thúc; cần chọn cơ chế khác hoặc reconcile theo thiết kế. Không áp dụng một ExistingWorkPolicy cho mọi loại công việc.

**Cần giới hạn chính sách:** Nếu người dùng tạo **một lệnh export mới**, tạo `taskId` mới; không tái sử dụng task đã SUCCEEDED để gọi một yêu cầu hoàn toàn khác. Tên unique work là ID điều phối, không phải bằng chứng quyền account.

### 9.4. Khi bắt đầu lại sau process death

Nếu process chết lúc Room vẫn `RUNNING` nhưng WorkManager dự định chạy lại:

~~~text
Room: task-42 RUNNING, progress=70
Android: process bị kill
          │
          ▼
WorkManager phục hồi lịch khi điều kiện cho phép
          │
          ▼
Worker được tạo lại → markRunning cho task còn hợp lệ
          │
          ▼
ExportEngine kiểm tra file tạm/checkpoint
          │
          ▼
Tiếp tục hoặc làm lại an toàn theo taskId
          │
          ▼
Room cập nhật state → projector refresh notification
~~~

Nếu có thể bắt đầu lại từ 0%, app phải có trạng thái **attempt** để progress không bị buộc tăng từ 70% trên dữ liệu mới. Ví dụ schema đơn giản ở mục 7 dùng tiến độ **không giảm**, phù hợp khi exporter có checkpoint hoặc progress là tổng khối lượng đã commit. Nếu engine phải làm lại toàn bộ, hãy mở rộng schema với `attemptNumber`, reset progress có kiểm soát và thể hiện UI như “Đang thử lại từ đầu”.

### 9.5. Không tự tin rằng Worker chạy ngay

WorkManager quản lý lịch với giới hạn Android (Doze, App Standby, constraints, quota và các phiên bản mới). Người dùng thấy notification “Đang chờ” **không đồng nghĩa Worker đang chạy**. Chỉ hiển thị “Đang xuất” sau khi state RUNNING đã được xác nhận ở tầng công việc.

Với một tác vụ xuất ngắn do người dùng yêu cầu, bạn có thể chạy phần chuẩn bị nhanh trong coroutine có vòng đời phù hợp, rồi đưa phần cần bền vững sang Worker. Với việc tải/đẩy tệp lớn có điều kiện đặc biệt, xem xét **user-initiated data transfer job** hoặc API chuyên biệt thay vì ép mọi thứ vào một Worker.

## 10. Người dùng bấm Hủy: hủy execution rồi mới kết luận trạng thái

Từ **Hủy** có thể chỉ những hành động khác nhau:

| Hành động | API/đối tượng | Tác động |
| --- | --- | --- |
| Đóng một thông báo trong khay | `NotificationManagerCompat.cancel(id)` | Chỉ gỡ notification. |
| Hủy lịch một WorkRequest | `WorkManager.cancelUniqueWork(name)` hoặc `cancelWorkById(id)` | Yêu cầu scheduler dừng/hủy work; kết quả có thể bất đồng bộ. |
| Yêu cầu hủy nghiệp vụ xuất dữ liệu | `TaskRepository.requestCancel(taskId)` | Lưu ý định, dừng tiếp nhận progress và dọn file tạm theo chính sách. |
| Hủy upload trên server | API cancel/rollback/compensating action khi được hỗ trợ | Phụ thuộc hợp đồng backend; **không** được suy từ việc cancel Worker local. |

### 10.1. Luồng Hủy có thể kiểm chứng

~~~text
Người dùng nhấn Hủy
         │
         ▼
Room: RUNNING → CANCEL_REQUESTED
         │
         ▼
Projector: notify(42042, "Đang hủy...")
         │
         ▼
WorkManager.cancelUniqueWork(uniqueName)
         │
         ▼
Worker dừng hợp tác / engine đóng stream
         │
         ▼
Coordinator kiểm tra work và cleanup tệp tạm
         │
         ▼
Room: CANCEL_REQUESTED → CANCELLED
         │
         ▼
Projector: cancel(42042)
         │
         ▼
Compose: "Đã hủy"
~~~

**Điểm mấu chốt:** Chỉ chuyển `CANCELLED` sau khi **thực sự xác nhận điều kiện kết thúc của nghiệp vụ**. Nếu một request đã đến server và tạo tệp/ghi chú ở đó, cần đối soát hoặc thực hiện thao tác hủy riêng; không đánh dấu “Đã hủy” chỉ vì client không còn chờ response.

### 10.2. Repository gửi yêu cầu Hủy

~~~kotlin
package com.example.notebook.tasks

import com.example.notebook.notifications.ExportNotificationProjector

class ExportTaskCommands(
    private val dao: ExportTaskDao,
    private val scheduler: ExportTaskScheduler,
    private val projector: ExportNotificationProjector
) {
    suspend fun requestCancel(
        accountId: String,
        taskId: String
    ) {
        val updated = dao.requestCancel(accountId, taskId)
        if (updated == 0) return

        projector.refresh(accountId, taskId)

        // Yêu cầu hủy là bất đồng bộ, không chứng minh đã cleanup.
        scheduler.requestCancel(accountId, taskId)
    }

    suspend fun confirmCancelledAfterCleanup(
        accountId: String,
        taskId: String
    ) {
        // Caller phải xác minh work đã kết thúc và dữ liệu tạm
        // đã được dọn/đối soát theo policy.
        if (dao.confirmCancelled(accountId, taskId) > 0) {
            projector.refresh(accountId, taskId)
        }
    }
}
~~~

**Tên `confirmCancelledAfterCleanup` là một contract:** code ví dụ không tự kiểm tra WorkInfo/file trong phương thức. Trong ứng dụng thực tế chỉ coordinator đã **quan sát WorkManager terminal state và hoàn tất cleanup** mới được gọi nó. Việc một `Operation` trả từ `cancelUniqueWork` hoàn thành không nên bị nhầm thành xác nhận mọi side effect server đã bị rollback.

### 10.3. Điều gì xảy ra khi Hủy cạnh tranh với Thành công?

Giả sử:

~~~text
T0: Worker export đã ghi gần xong tệp.
T1: Người dùng bấm Hủy.
T2: Worker cố ghi SUCCEEDED.
~~~

Nếu `requestCancel` đã commit trước T2, câu lệnh `markSucceeded` có điều kiện `state = 'RUNNING'` sẽ không ghi đè `CANCEL_REQUESTED`. Ngược lại, nếu Worker đã commit SUCCEEDED trước T1, `requestCancel` sẽ không chuyển một task terminal về CANCEL_REQUESTED. UI nên **đọc trạng thái cuối thực tế**, không mặc định yêu cầu nào luôn thắng.

**Không có cách nào chỉ bằng cách xóa notification để giải quyết tranh chấp này.** Cần transaction/điều kiện cập nhật ở nguồn sự thật và một chính sách rõ cho artifact đã xuất.

### 10.4. Người dùng vuốt notification có phải yêu cầu Hủy?

Thông thường **không**. Việc người dùng dismiss một notification là lựa chọn về **giao diện**, không nhất thiết là yêu cầu dừng một export/đồng bộ đang diễn ra. Trên những phiên bản Android cụ thể, notification ongoing/FGS có các quy tắc dismiss riêng; không phụ thuộc duy nhất vào khả năng vuốt để định nghĩa lifecycle.

Nếu sản phẩm muốn ghi nhớ “người dùng đã ẩn thông báo”, có thể dùng `deleteIntent` hoặc callback phù hợp cho notification thường và lưu `dismissedAtRevision`/một cờ preference theo task. Từ đó **không đăng lại thông báo cùng nội dung ngay lập tức** sau khi người dùng đã ẩn. Với notification foreground service cần tuân thủ yêu cầu hiển thị riêng; không dùng tính năng ẩn thông báo để bỏ notification bắt buộc.

### 10.5. Đặt nút Hủy trên notification thế nào?

Nút Hủy có thể dùng một `PendingIntent` trỏ tới **Activity xác nhận hủy** hoặc **BroadcastReceiver nội bộ được bảo vệ**, sau đó gọi repository/scheduler. Nếu là receiver, `onReceive()` phải xử lý ngắn: không thực hiện cả quá trình xóa file hoặc HTTP dài trong đó; có thể chuyển công việc tới coordinator/WorkManager và hoàn tất theo vòng đời phù hợp.

**Bảo mật:** Intent từ notification phải chứa **task ID phi bí mật** chứ không mang bearer token. Receiver/Activity phải kiểm tra người dùng hiện tại có quyền với task trước khi hủy; dùng explicit Intent, `PendingIntent.FLAG_IMMUTABLE` khi không cần mutable và phân biệt PendingIntent giữa các task.

## 11. Notification của foreground service/foreground worker cần xử lý khác

Bài đang minh họa **notification thông thường**. Nhưng nếu tác vụ được đưa lên foreground, notification có quan hệ với **trạng thái foreground của service**. Điều này thay đổi cách cập nhật và dọn dẹp.

### 11.1. Một long-running Worker dùng ForegroundInfo

WorkManager có API `setForeground(ForegroundInfo)` cho công việc dài phù hợp, với notification ID, một Notification và loại foreground service khi nền tảng yêu cầu:

~~~kotlin
// Bên trong một CoroutineWorker được cấu hình foreground đúng.
import android.content.pm.ServiceInfo
import androidx.work.CoroutineWorker
import androidx.work.ForegroundInfo

suspend fun CoroutineWorker.showForegroundProgress(
    notificationId: Int,
    notification: android.app.Notification
) {
    val type = if (
        android.os.Build.VERSION.SDK_INT >= 29
    ) {
        ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
    } else {
        0
    }

    setForeground(
        ForegroundInfo(
            notificationId,
            notification,
            type
        )
    )
}
~~~

**Phạm vi ví dụ:** `showForegroundProgress` là **extension function của CoroutineWorker** và chỉ nên được gọi trong luồng thực thi Worker phù hợp. Đoạn code chỉ minh họa cách cập nhật ForegroundInfo; loại `dataSync` chỉ hợp lệ khi hoạt động thực tế khớp loại này. Một công việc **xuất tệp local không có đồng bộ mạng** chưa chắc được phép nhận loại `dataSync`; phải chọn loại FGS và phương thức nền theo use case/Android API hiện hành.

### 11.2. Manifest/quyền dành cho long-running Worker

Trên phiên bản Android yêu cầu FGS type, WorkManager foreground service cần khai báo **loại dịch vụ tương ứng** trong Manifest merged và quyền thích hợp; ví dụ với loại `dataSync`:

~~~xml
<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE" />
<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE_DATA_SYNC" />

<application>
    <service
        android:name="androidx.work.impl.foreground.SystemForegroundService"
        android:foregroundServiceType="dataSync"
        tools:node="merge" />
</application>
~~~

**Lưu ý:** Manifest chứa `tools:node="merge"` cần namespace `xmlns:tools="http://schemas.android.com/tools"` tại phần tử `manifest`. Đây là **đoạn minh họa để ghép**, không phải manifest đầy đủ; phải kiểm tra chính xác bản WorkManager/target SDK, các type được phép và giới hạn khởi chạy. Android 14+ có quy tắc quyền/type rõ ràng, Android 15+ có time limit cho một số FGS type, và Android 16+ còn cần xem quota liên quan WorkManager/JobScheduler.

### 11.3. Cập nhật progress khi WorkManager sở hữu foreground

Khi đang dùng `setForeground(ForegroundInfo)`, **ưu tiên cập nhật notification qua đường quản lý foreground của Worker** theo tài liệu phiên bản đang dùng thay vì tùy tiện xóa ID của nó từ một UI observer:

~~~text
Worker đang chạy foreground
       │
       ├── progress 25% → ForegroundInfo(notification ID cố định, 25%)
       ├── progress 70% → ForegroundInfo(cùng ID, 70%)
       └── Worker kết thúc/dừng
                    │
                    ▼
          WorkManager quản lý vòng đời foreground
                    │
                    ▼
          App tùy policy đăng notification kết quả thông thường
~~~

**Không xóa notification FGS giữa chừng và nghĩ rằng service vẫn còn trạng thái foreground hợp lệ.** Đối với một Service do bạn tự tạo, dùng API `stopForeground`/dừng service đúng vòng đời; với WorkManager, để WorkManager xử lý trạng thái foreground theo Worker lifecycle.

**Một race UX thường gặp:** Worker đăng một thông báo success **cùng ID** trong khi WorkManager đang cleanup notification foreground, khiến thông báo success có thể bị dọn ngay. Khi muốn giữ kết quả sau foreground, cần thiết kế **ID/lifecycle riêng cho notification hoàn tất**, hoặc chỉ đăng thông báo kết quả sau khi ownership foreground đã kết thúc qua một coordinator đáng tin cậy.

### 11.4. Không biến mọi export thành FGS

Nếu export có thể hoãn và không cần notification liên tục, một Worker thông thường + Room state + notification tùy nhu cầu có thể đủ. Nếu người dùng yêu cầu một lần upload lớn cần chạy ngay và giám sát, xem xét **user-initiated data transfer job** hoặc API chuyên biệt trên Android hỗ trợ. **Không dùng foreground worker để né quota hay chạy vô hạn**.

## 12. Khôi phục và đối soát notification khi app/process khởi động lại

Một lỗi không hiếm gặp:

~~~text
20:00  Worker đăng "Đang xuất 70%".
20:01  Process bị hệ thống kill đột ngột.
20:02  Notification progress vẫn đang hiển thị.
20:15  Task đã được hệ thống lên lịch lại/chờ điều kiện.
~~~

**Notification có thể bị “stale”** nếu app không có cơ chế đối soát. Không thể sửa việc này chỉ bằng `finally { cancel(id) }`, bởi khi process bị kill bất ngờ, code `finally` có thể không chạy.

### 12.1. Reconciliation khi có cơ hội chạy

Khi Activity/ứng dụng khởi động, Worker mới bắt đầu, user mở màn hình lịch sử hoặc một tín hiệu hợp lệ đánh thức app:

1. Đọc những task chưa terminal hoặc gần đây từ Room, theo account scope.
2. Đối chiếu `WorkInfo` từ WorkManager theo work ID/unique name.
3. Nếu Room ghi RUNNING nhưng WorkManager thực tế ENQUEUED/đang chờ retry, sửa trạng thái biểu diễn hoặc cập nhật thông báo thành **“Đang chờ tiếp tục”**, không giữ thanh tiến độ như đang xử lý liên tục.
4. Nếu Room đã SUCCEEDED/FAILED/CANCELLED, cập nhật hoặc hủy notification theo chính sách.
5. Nếu task không còn hợp lệ (đã xóa, chuyển account, hết thời hạn retention), hủy đúng notification ID/tag đã được lưu trước khi xóa metadata.

**Không thể hứa sửa ngay một notification stale nếu process chưa được phép chạy lại.** Thực thi reconciliation theo thời điểm app/Worker thực sự được khởi chạy; nếu cần tránh tồn tại lâu một notification thường, có thể cân nhắc timeout notification phù hợp, nhưng không dùng timeout để giả lập hoàn thành công việc.

### 12.2. Dọn metadata sau khi đã hủy notification

Giả sử task-42 bị xóa khỏi bảng Room trước khi hủy notification; ứng dụng mất ánh xạ taskId → notificationId 42042. Vì vậy:

~~~text
Đọc task + notificationId
         │
         ▼
Hủy notification (theo đúng ID/tag)
         │
         ▼
Thực hiện retention cleanup trong Room
~~~

Nếu thao tác cancel thất bại hoặc app chết giữa hai bước, cần lưu **tombstone/cleanup cursor** hoặc một chính sách có thể retry; không coi việc gọi `cancel` là transaction nguyên tử với Room. Không xóa ngẫu nhiên mọi notification khi phát hiện một ID không tìm được.

### 12.3. Khi người dùng đã tắt channel

Reconciler vẫn cập nhật Room và UI. Nếu `publish()` trả false vì permission/channel:

- **Không** rollback task.
- **Không** tự bật lại channel.
- **Không** đăng qua một channel khác có importance cao hơn chỉ để né lựa chọn người dùng.
- Cho phép xem lịch sử/tiến độ trong app và mở phần cài đặt notification khi người dùng yêu cầu.

**Kết quả nghiệp vụ và quyền hiển thị notification là hai chiều trạng thái độc lập.**

## 13. Jetpack Compose và widget: hai bề mặt cùng một nguồn dữ liệu

Notification, màn hình Compose và widget có thể cùng hiển thị một công việc, nhưng **không nên tự điều khiển trạng thái của nhau**:

~~~text
             Worker / Repository
                     │
                     ▼
                  Room DAO
                  Flow<Task>
                     │
          ┌──────────┼─────────────┐
          ▼          ▼             ▼
     ViewModel    Notification     Widget
     StateFlow     Projector      refresh
          │          │             │
          ▼          ▼             ▼
      Compose    Android tray     Home screen
~~~

Khi Worker thay `state = RUNNING` thành `SUCCEEDED`, cả ba nơi có thể cập nhật dựa trên cùng kết quả đã commit. Nếu channel bị tắt, Compose và widget **vẫn có thể hiển thị** trạng thái vì quyền đăng notification không phải điều kiện quyết định trạng thái công việc.

### 13.1. ViewModel quan sát Room, không đọc NotificationManager

~~~kotlin
package com.example.notebook.tasks

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch

data class ExportScreenState(
    val title: String = "Xuất ghi chú",
    val state: String = "LOADING",
    val percent: Int = 0,
    val resultUri: String? = null
)

class ExportTaskViewModel(
    private val accountId: String,
    private val taskId: String,
    private val dao: ExportTaskDao,
    private val commands: ExportTaskCommands
) : ViewModel() {
    private val _ui = MutableStateFlow(ExportScreenState())
    val ui: StateFlow<ExportScreenState> = _ui.asStateFlow()

    init {
        viewModelScope.launch {
            dao.observeForAccount(accountId, taskId)
                .collectLatest { record ->
                    _ui.value = if (record == null) {
                        ExportScreenState(state = "NOT_FOUND")
                    } else {
                        ExportScreenState(
                            state = record.state,
                            percent = record.progress,
                            resultUri = record.resultUri
                        )
                    }
                }
        }
    }

    fun cancel() {
        viewModelScope.launch {
            commands.requestCancel(accountId, taskId)
        }
    }
}
~~~

Nếu người dùng chuyển tài khoản A → B, **không giữ ViewModel đang quan sát account A trong destination của B**. Navigation/DI cần cấp đúng account scope, đóng job cũ và ngăn response thuộc A cập nhật màn hình B.

### 13.2. Compose hiển thị trạng thái chính xác

~~~kotlin
package com.example.notebook.tasks

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun ExportTaskScreen(vm: ExportTaskViewModel) {
    val task by vm.ui.collectAsStateWithLifecycle()

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        when (task.state) {
            "QUEUED" ->
                Text("Đã ghi nhận công việc; đang chờ bắt đầu.")

            "RUNNING" -> {
                Text("Đang xuất: " + task.percent + "%")
                LinearProgressIndicator(
                    progress = { task.percent / 100f }
                )
            }

            "WAITING_RETRY" ->
                Text("Tạm dừng do điều kiện thực thi; sẽ thử lại.")

            "CANCEL_REQUESTED" ->
                Text("Đang hủy và dọn dẹp...")

            "CANCELLED" ->
                Text("Đã hủy công việc.")

            "SUCCEEDED" ->
                Text("Đã xuất thành công. Chọn mở trong lịch sử.")

            "FAILED" ->
                Text("Không xuất được. Xem chi tiết để thử lại.")

            "NOT_FOUND" ->
                Text("Không tìm thấy công việc.")

            else ->
                Text("Đang tải trạng thái...")
        }

        if (
            task.state == "QUEUED" ||
            task.state == "RUNNING" ||
            task.state == "WAITING_RETRY"
        ) {
            Button(onClick = vm::cancel) {
                Text("Hủy công việc")
            }
        }
    }
}
~~~

**Không gọi `publisher.publish` trong thân composable**. Compose có thể recompose nhiều lần; nếu mỗi lần vẽ màn hình đều gửi notification, nó có thể cập nhật thừa và gây hoạt động không cần thiết. Worker/coordinator chịu trách nhiệm việc đó; Compose chỉ render StateFlow.

**Hạn chế của ví dụ:** `resultUri` là thông tin kết quả lưu ở Room; khi người dùng bấm mở, Activity phải kiểm tra URI hợp lệ, quyền truy cập tệp và tài khoản hiện tại. Không cho một notification/URI đã lưu từ A mở file của A khi B đang sử dụng app.

### 13.3. Widget không phải notification

Widget ở màn hình chính có vòng đời và API cập nhật riêng, chẳng hạn **Jetpack Glance** hoặc `RemoteViews/AppWidgetManager`. Không dùng:

~~~kotlin
notificationManager.cancel(42042)
~~~

để “xóa dòng đang xuất” trong widget; câu lệnh này chỉ hủy notification, **không cập nhật widget**. Một widget cần được render lại từ dữ liệu đúng account/task sau khi state thay đổi.

Với Jetpack Glance, luồng khái niệm:

~~~text
Room task-42 đổi RUNNING 70% → SUCCEEDED
                     │
                     ├── NotificationProjector.refresh(task-42)
                     │        └── notify(42042, success)
                     │
                     └── WidgetCoordinator.refresh()
                              └── Glance widget update
                                  (hoặc RemoteViews update)
~~~

Ví dụ gọi cập nhật cho mọi instance của một widget Glance:

~~~kotlin
import android.content.Context
import androidx.glance.appwidget.updateAll

suspend fun refreshExportWidgets(context: Context) {
    ExportStatusGlanceWidget().updateAll(context)
}
~~~

**Điều kiện:** `ExportStatusGlanceWidget` là lớp `GlanceAppWidget` do ứng dụng tự triển khai; cần cấu hình Glance/AppWidget receiver và trạng thái được lấy từ repository. Đoạn này chỉ minh họa lời gọi cập nhật, không phải một widget hoàn chỉnh. Cập nhật widget cũng có quota/giới hạn hệ thống; đừng cập nhật mọi widget sau từng byte upload. **Thường chỉ cần refresh ở mốc quan trọng hoặc sau trạng thái terminal**.

### 13.4. Thống nhất chính sách riêng tư giữa các bề mặt

| Bề mặt | Nguyên tắc |
| --- | --- |
| Compose trong app | Chỉ hiển thị nội dung khi account/session/local unlock policy cho phép. |
| Notification | Tránh body ghi chú, token, URI nhạy cảm; dùng publicVersion/visibility phù hợp. |
| Widget | Có thể xuất hiện trên Home screen khi app chưa mở khóa; ưu tiên tóm tắt không nhạy cảm. |
| WorkManager WorkInfo | Chỉ lưu progress/ID không bí mật; đừng dùng WorkData để chứa toàn bộ dữ liệu cá nhân. |

**Một app có thể không có quyền thông báo nhưng vẫn có widget.** Chọn chính sách hiển thị độc lập theo quyền và mức độ nhạy cảm của từng bề mặt.

## 14. Giảm cập nhật thừa, chống rung và chống kết quả lỗi thời

### 14.1. Không đăng notify cho mọi byte

Giả sử exporter đọc tệp 100 MB theo từng gói 4 KB: nếu mỗi gói đều cập nhật `notify`, ứng dụng có thể tạo hàng chục nghìn lần IPC/layout notification, tiêu pin và làm UI nhấp nháy.

**Giải pháp:** chỉ phát notification khi:

- Phần trăm **thay đổi đủ lớn**, ví dụ ít nhất 5 điểm phần trăm.
- Đã qua một khoảng thời gian tối thiểu giữa hai cập nhật, nếu vẫn cần tiến độ liên tục.
- Có **thay đổi state quan trọng** như RUNNING → WAITING_RETRY, SUCCEEDED, FAILED hoặc CANCEL_REQUESTED.

Ví dụ quyết định đơn giản:

~~~kotlin
fun shouldPublishProgress(
    lastPublishedPercent: Int?,
    newPercent: Int
): Boolean {
    val value = newPercent.coerceIn(0, 99)
    if (lastPublishedPercent == null) return true
    return value >= lastPublishedPercent + 5
}
~~~

**Không dùng hàm này để trì hoãn terminal state**: thành công/thất bại/hủy phải được xử lý dù chênh lệch phần trăm chưa tới 5. Nếu progress chạy lại từ 0 sau retry, cần gắn attempt/generation thay vì ép monotonic trên mọi attempt.

### 14.2. Callback đến sai thứ tự

~~~text
T1: Worker gửi progress 70% (sự kiện đang xếp hàng).
T2: Room đánh dấu SUCCEEDED.
T3: Projector đăng notification SUCCEEDED.
T4: Callback cũ 70% tới.
~~~

Nếu T4 đăng thẳng `notify(42042, RUNNING 70%)`, kết quả hiển thị **thụt lùi** dù công việc đã xong. Để giảm rủi ro:

1. **Chỉ publish từ state đã commit** thay vì payload của callback.
2. **Serialization** các thao tác cập nhật notification qua một coordinator.
3. Gắn `revision`/attempt vào event; bỏ sự kiện cũ hơn state đã xử lý.
4. Không cho Room cập nhật RUNNING/percent khi state đã terminal.
5. Khi app restart, **đọc lại Room và đối soát**, không dựa vào event queue trước khi chết.

Projector dùng một `Mutex` ở mục 8 là mẫu đơn process; nếu nhiều process hoặc nhiều nguồn notification, cần sở hữu thống nhất để bảo đảm đúng thứ tự.

### 14.3. Khi có nhiều task cùng lúc

Giả sử A đang xuất ba sổ tay:

~~~text
task-42 → notificationId=42042 (25%)
task-43 → notificationId=42043 (70%)
task-44 → notificationId=42044 (WAITING_RETRY)
~~~

Mỗi task có ID riêng, nên một `cancel(42043)` không xóa progress của task-42. Nếu muốn gộp nhiều thông báo, Android hỗ trợ **notification groups** với `setGroup(groupKey)` và **group summary** có ID riêng. Khi hủy một child, cần cập nhật số lượng/nội dung group summary theo policy; không mặc định hủy summary sẽ giải quyết trạng thái của các work bên trong.

**Giới hạn thông báo nhiều tài khoản:** Đừng hiển thị danh sách ghi chú A trong một group của B. Khi người dùng đổi account, làm sạch notification thuộc account cũ theo chính sách riêng tư, nhưng không hủy toàn bộ Worker của A nếu sản phẩm cho phép tác vụ đó tiếp tục và có session thích hợp.

### 14.4. Giảm quyền/kênh quan trọng không cần thiết

Không đưa cập nhật `25% → 30%` qua channel `IMPORTANCE_HIGH` để rung/đánh thức người dùng mỗi vài giây. Nếu lỗi cuối cùng thực sự cần người dùng can thiệp, có thể dùng một channel lỗi riêng **được người dùng chấp nhận**, nhưng không “nâng cấp vòng” những channel đã bị tắt nhằm lách quyền.

## 15. Kiểm thử notification lifecycle bằng fake notifier và Room

Chỉ nhìn notification trên thiết bị là chưa đủ để chứng minh state transition đúng. Bắt đầu bằng **test quy tắc projector** với một notifier giả ghi nhận các lệnh `publish`/`dismiss`. Sau đó kiểm thử Android notification thật trên emulator/thiết bị.

### 15.1. Fake notifier ghi lại ID và trạng thái

~~~kotlin
package com.example.notebook.notifications

data class RecordedNotificationEvent(
    val kind: String,
    val notificationId: Int,
    val phase: NotificationPhase? = null,
    val percent: Int = 0
)

class RecordingTaskNotifier : TaskNotifier {
    val events = mutableListOf<RecordedNotificationEvent>()

    override fun publish(
        task: NotificationTask,
        phase: NotificationPhase,
        percent: Int
    ): Boolean {
        events += RecordedNotificationEvent(
            kind = "PUBLISH",
            notificationId = task.notificationId,
            phase = phase,
            percent = percent
        )
        return true
    }

    override fun dismiss(task: NotificationTask) {
        events += RecordedNotificationEvent(
            kind = "DISMISS",
            notificationId = task.notificationId
        )
    }
}
~~~

**Ưu điểm:** Không yêu cầu quyền POST_NOTIFICATIONS và không tạo thông báo thật; JUnit có thể kiểm tra rằng mọi cập nhật cùng task dùng cùng ID và terminal state được xử lý đúng. **Giới hạn:** Fake không chứng minh notification thực sự xuất hiện trong status bar hoặc quyền/channel được Android chấp nhận.

### 15.2. Android instrumented test với Room in-memory

Ví dụ test dưới đây dùng các lớp ở mục 7–8. Đặt trong `src/androidTest` và cấu hình Room, AndroidX Test/JUnit4 tương thích:

~~~kotlin
package com.example.notebook.notifications

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.example.notebook.tasks.ExportTaskDao
import com.example.notebook.tasks.ExportTaskEntity
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@Database(
    entities = [ExportTaskEntity::class],
    version = 1,
    exportSchema = false
)
abstract class NotificationTestDatabase : RoomDatabase() {
    abstract fun tasks(): ExportTaskDao
}

@RunWith(AndroidJUnit4::class)
class ExportNotificationProjectionTest {

    @Test
    fun sameTaskUpdatesOneIdThenShowsSuccess() = runBlocking {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        val db = Room.inMemoryDatabaseBuilder(
            context,
            NotificationTestDatabase::class.java
        ).build()
        try {
            val dao = db.tasks()
            val notifier = RecordingTaskNotifier()
            val projector = ExportNotificationProjector(
                dao, notifier
            )

            dao.insert(
                ExportTaskEntity(
                    taskId = "task-42",
                    accountId = "acct-A",
                    notificationId = 42042
                )
            )
            projector.refresh("acct-A", "task-42")

            assertEquals(1, dao.markRunning("acct-A", "task-42"))
            dao.updateProgressIfRunning("acct-A", "task-42", 25)
            projector.refresh("acct-A", "task-42")

            dao.updateProgressIfRunning("acct-A", "task-42", 70)
            projector.refresh("acct-A", "task-42")

            dao.markSucceeded(
                "acct-A", "task-42", "content://example/export/42"
            )
            projector.refresh("acct-A", "task-42")

            assertEquals(
                listOf(
                    NotificationPhase.QUEUED,
                    NotificationPhase.RUNNING,
                    NotificationPhase.RUNNING,
                    NotificationPhase.SUCCEEDED
                ),
                notifier.events.map { it.phase }
            )
            assertTrue(
                notifier.events.all {
                    it.notificationId == 42042 &&
                        it.kind == "PUBLISH"
                }
            )
            assertEquals(
                listOf(0, 25, 70, 0),
                notifier.events.map { it.percent }
            )
        } finally {
            db.close()
        }
    }

    @Test
    fun cancelledTaskDismissesOnlyItsOwnNotification() =
        runBlocking {
            val context =
                ApplicationProvider.getApplicationContext<Context>()
            val db = Room.inMemoryDatabaseBuilder(
                context,
                NotificationTestDatabase::class.java
            ).build()
            try {
                val dao = db.tasks()
                val notifier = RecordingTaskNotifier()
                val projector = ExportNotificationProjector(
                    dao, notifier
                )

                dao.insert(
                    ExportTaskEntity(
                        taskId = "task-42",
                        accountId = "acct-A",
                        notificationId = 42042
                    )
                )
                dao.insert(
                    ExportTaskEntity(
                        taskId = "task-43",
                        accountId = "acct-A",
                        notificationId = 42043
                    )
                )
                dao.markRunning("acct-A", "task-42")
                dao.requestCancel("acct-A", "task-42")
                projector.refresh("acct-A", "task-42")

                assertEquals(
                    NotificationPhase.CANCEL_REQUESTED,
                    notifier.events.last().phase
                )

                // Trong sản phẩm thật chỉ confirm sau stop + cleanup.
                dao.confirmCancelled("acct-A", "task-42")
                projector.refresh("acct-A", "task-42")

                val last = notifier.events.last()
                assertEquals("DISMISS", last.kind)
                assertEquals(42042, last.notificationId)
                assertTrue(
                    notifier.events.none {
                        it.kind == "DISMISS" &&
                            it.notificationId == 42043
                    }
                )
            } finally {
                db.close()
            }
        }
}
~~~

**Ý nghĩa của test:** Nó xác nhận projector **chọn đúng lệnh notification** khi Room chuyển trạng thái. Nó **không** xác minh WorkManager đã dừng, file tạm được dọn hoặc Android notification bị gỡ thật. Những phần đó cần test riêng.

### 15.3. Test Android notification thật

Trên thiết bị/emulator có quyền và channel thích hợp:

1. Tạo channel, cấp quyền thông báo khi cần.
2. Đăng notification 42042 ở 0%.
3. Cập nhật **cùng 42042** sang 25%, rồi 70%.
4. Kiểm tra thông báo tiến độ không bị nhân bản.
5. Gọi `notify(42042, success)` và xác nhận progress bar không còn.
6. Nếu policy là hủy, gọi `cancel(42042)` và xác nhận thông báo biến mất.
7. Với `task-43` ID 42043 còn chạy, xác nhận hủy task-42 không đụng tới task-43.
8. Thu hồi quyền/thay đổi channel, xác nhận công việc vẫn cập nhật Room và app không crash.

**Quan sát trạng thái Android:** có thể dùng UI test/notification listener trong môi trường test được cấp quyền, hoặc kiểm tra thủ công bằng notification shade. Đừng yêu cầu quyền đọc notification của người dùng trong app production chỉ để tự test việc hiển thị thông báo của chính mình.

### 15.4. Ma trận kiểm thử mở rộng

| Ca | Điều kiện | Kết quả cần xác minh |
| --- | --- | --- |
| 01 | Task mới QUEUED | Có thể hiện một notification chờ, không báo RUNNING trước Worker. |
| 02 | Task-42 RUNNING 0% | Đăng notification ID 42042. |
| 03 | Progress 25%, 70% | Cùng ID 42042, cập nhật một notification. |
| 04 | Callback 25% đến sau 70% cùng attempt | Room/projection không thụt lùi tiến độ. |
| 05 | Room commit SUCCEEDED sau 70% | Notification đổi success, không còn thanh progress. |
| 06 | Policy chỉ hiển thị trong lúc chạy | `cancel(42042)` sau terminal, Room vẫn SUCCEEDED. |
| 07 | FAILED do lỗi không retry | Thông báo lỗi ngắn, giữ đường mở chi tiết, không tuyên bố thành công. |
| 08 | WAITING_RETRY do mạng | Không tiếp tục hiện “Đang upload 70%” như đang chạy. |
| 09 | Android 13+, người dùng không cấp POST_NOTIFICATIONS | Không crash, Room/WorkManager vẫn vận hành khi hợp lệ. |
| 10 | Channel bị tắt trong Settings | Không tự mở lại/vượt kênh, UI vẫn có tiến độ. |
| 11 | App bị xoay màn hình | Không đăng notification trùng do Compose recomposition. |
| 12 | Activity đóng khi Worker đang chạy | Notification được cập nhật bởi Worker/coordinator, không phụ thuộc Activity observer. |
| 13 | Process chết tại 70% | Sau lần khởi chạy hợp lệ tiếp theo, trạng thái được đối soát, không giữ thông tin sai mãi. |
| 14 | Người dùng bấm Hủy | Room ghi CANCEL_REQUESTED và gửi yêu cầu dừng WorkManager. |
| 15 | CancelRequest chưa hoàn tất | Không báo CANCELLED trước khi cleanup/đối soát. |
| 16 | Đã confirm CANCELLED | Hủy đúng notification của task, không xóa task khác. |
| 17 | User chỉ vuốt thông báo thường | Work không tự bị cancel trừ khi có chính sách/action riêng. |
| 18 | Worker success đồng thời user cancel | Trạng thái Room có điều kiện, notification phản ánh kết quả cuối thật. |
| 19 | Task-42 và task-43 cùng chạy | Hai notification ID ổn định, cập nhật độc lập. |
| 20 | Group nhiều task | Summary/child theo quy ước; xóa child không làm lẫn dữ liệu. |
| 21 | A logout, B login | Không mở nội dung A bằng PendingIntent khi B đang sử dụng. |
| 22 | Worker của A còn chạy sau switch | Không dùng credential của B, notification không lộ ghi chú A. |
| 23 | User chạm notification đã hoàn tất | Vào màn chi tiết đúng task sau khi kiểm tra account/quyền. |
| 24 | PendingIntent của hai task khác nhau | Chạm mỗi thông báo mở đúng task ID, không bị tái sử dụng extras sai. |
| 25 | Progress cập nhật mỗi 4 KB | Có throttle/rate limit, không spam notification hay hao pin. |
| 26 | Foreground worker đang chạy | Không cancel notification bắt buộc giữa chừng; dừng đúng WorkManager lifecycle. |
| 27 | Android mới giới hạn FGS type/quota | App xử lý điều kiện và không dùng notification thường để lách foreground. |
| 28 | WorkInfo SUCCEEDED nhưng outbox vẫn có thao tác khác | Không nói “mọi dữ liệu đã đồng bộ”; UI phản ánh Room. |
| 29 | WorkInfo BLOCKED do prerequisite | Không hiển thị “conflict nghiệp vụ” chỉ vì tên state. |
| 30 | Bản ghi task bị xóa khi notification còn tồn tại | Có dọn ID/tag theo chính sách retention, không dùng cancelAll mù quáng. |
| 31 | Widget đang hiển thị trạng thái cũ | Widget được refresh riêng từ Room, không phụ thuộc cancel notification. |
| 32 | Người dùng force-stop app | Không hứa notification/work được cập nhật tức thì khi app không được chạy. |

### 15.5. Chẩn đoán qua một bảng trạng thái

Khi người dùng báo **“Thông báo vẫn hiện Đang xuất dù đã xong”**, kiểm tra theo thứ tự:

~~~text
Room task.state là gì?
    ├── RUNNING
    │    └── Có phải Worker bị dừng, cần reconcile?
    │
    └── SUCCEEDED
         │
         ▼
Projector có nhận yêu cầu refresh sau commit không?
         ├── Không → thiếu event/coordinator
         └── Có
              │
              ▼
Notification ID/tag có đúng không?
         ├── Sai → đã tạo notification khác hoặc cancel nhầm
         └── Đúng
              │
              ▼
Permission/channel có cho hiển thị không?
         ├── Không → vẫn lưu status Room; không ép bật kênh
         └── Có → kiểm tra race giữa update cũ và mới,
                  ownership foreground và test trên thiết bị
~~~

Không coi `notify()` được gọi trong log là bằng chứng người dùng đã nhìn thấy thông báo; Android và người dùng vẫn kiểm soát quyền, channel và bề mặt hiển thị.

## 16. Lỗi triển khai thường gặp và cách khắc phục

### Lỗi 1 — Sinh notification ID mới ở mỗi lần cập nhật

**Triệu chứng:** Một task có nhiều notification 10%, 20%, 30%, 40%.

**Sửa:** Lưu `notificationId` ổn định theo task trong Room; mọi lần `notify()` dùng đúng ID/tag.

### Lỗi 2 — Dùng một ID chung cho mọi công việc

**Triệu chứng:** Task B ghi đè notification của task A, hoặc `cancel(1)` làm mất notification của tác vụ khác.

**Sửa:** Ánh xạ một ID riêng cho từng task hoặc một cơ chế nhóm có ID child/summary tách biệt.

### Lỗi 3 — Dùng tag khi notify nhưng không dùng tag khi cancel

**Triệu chứng:** Gọi `cancel(42042)` không hủy notification đã đăng dưới `("export-A", 42042)`.

**Sửa:** Dùng thống nhất cặp `tag + ID` cho cả notify/update/cancel hoặc thống nhất chỉ dùng ID.

### Lỗi 4 — Xóa notification rồi nghĩ rằng Worker đã bị hủy

**Triệu chứng:** Khay thông báo trống nhưng file vẫn tiếp tục xuất và tiêu thụ tài nguyên.

**Sửa:** Hủy execution qua WorkManager/domain coordinator, thực hiện cleanup và cập nhật Room; chỉ sau đó mới quyết định notification cần hiển thị hay hủy.

### Lỗi 5 — Bấm Hủy là đánh dấu CANCELLED ngay

**Triệu chứng:** UI báo “Đã hủy” nhưng server/Worker vẫn hoàn tất một side effect đã bắt đầu.

**Sửa:** Có trạng thái `CANCEL_REQUESTED`, xác minh WorkInfo và kết quả cleanup/đối soát trước khi ghi `CANCELLED`.

### Lỗi 6 — Thay thông báo RUNNING bằng SUCCEEDED khi tiến độ tới 100%

**Triệu chứng:** Notification nói thành công trước khi file được ghi hoàn chỉnh hoặc server ACK.

**Sửa:** Progress là thước đo tiến độ; SUCCEEDED chỉ sau commit nghiệp vụ. Có thể giới hạn progress dưới 100% cho đến bước commit cuối.

### Lỗi 7 — Báo thất bại chỉ vì notification permission bị từ chối

**Triệu chứng:** Người dùng không cấp POST_NOTIFICATIONS, export bị đánh dấu FAILED dù file vẫn có thể tạo.

**Sửa:** Quyền notification quyết định khả năng hiển thị, không quyết định trạng thái công việc. Dùng Room/Compose để theo dõi khi notification không được phép.

### Lỗi 8 — Tạo channel mới ở mỗi lượt cập nhật

**Triệu chứng:** Phần cài đặt thông báo có nhiều channel lạ, người dùng không kiểm soát được.

**Sửa:** Channel ID ổn định; tạo một lần/kiểm tra khi cần. Không đổi importance của channel đã được người dùng cấu hình bằng việc tạo lại.

### Lỗi 9 — Đặt channel HIGH cho cập nhật tiến độ liên tục

**Triệu chứng:** Thiết bị rung/bật màn hình liên tục khi đã xử lý thêm vài phần trăm.

**Sửa:** Channel LOW cho tiến độ thông thường, `setOnlyAlertOnce(true)`, throttle cập nhật; sự kiện thật sự cần can thiệp có chính sách riêng.

### Lỗi 10 — Không bỏ progress bar khi công việc terminal

**Triệu chứng:** Thông báo “Đã xuất xong” vẫn hiển thị thanh progress 70%.

**Sửa:** Khi chuyển state, gọi `setProgress(0, 0, false)` hoặc xây dựng notification terminal không có progress.

### Lỗi 11 — Đăng notification ngay trong thân composable

**Triệu chứng:** Mỗi lần recomposition hoặc xoay màn hình làm notification cập nhật thừa.

**Sửa:** Việc đăng notification thuộc Worker/repository/coordinator; Compose chỉ collect StateFlow và render.

### Lỗi 12 — Chỉ update notification từ Activity observer

**Triệu chứng:** Khi người dùng rời app, Worker vẫn chạy nhưng notification đứng ở 25%.

**Sửa:** Worker hoặc một application-scoped coordinator chịu trách nhiệm projection, không phụ thuộc Activity đang RESUMED.

### Lỗi 13 — Worker trực tiếp đăng progress cũ sau SUCCEEDED

**Triệu chứng:** Notification trở về “Đang chạy 70%” sau khi đã báo hoàn thành.

**Sửa:** Commit Room state có điều kiện, projector đọc state mới nhất, serialize update và bỏ event/revision đã lỗi thời.

### Lỗi 14 — Chỉ lưu tiến độ trong WorkInfo

**Triệu chứng:** App không biết kết quả nghiệp vụ sau khi WorkRequest terminal hoặc khi tạo lượt mới.

**Sửa:** Dùng Room task record cho state/progress/receipt cần bền; `WorkInfo` là thông tin về scheduling/execution.

### Lỗi 15 — Hiểu WorkInfo.BLOCKED là lỗi nghiệp vụ

**Triệu chứng:** Notification báo lỗi quyền hoặc xung đột khi WorkRequest chỉ đang chờ prerequisite.

**Sửa:** Tách `WorkInfo.State.BLOCKED` khỏi trạng thái `NEEDS_ATTENTION` hay `VERSION_CONFLICT` do domain định nghĩa.

### Lỗi 16 — Không đối soát sau khi process chết

**Triệu chứng:** Thông báo progress có thể tồn tại ở một mốc cũ dù Worker đã bị dừng.

**Sửa:** Reconcile Room và WorkInfo khi app/Worker có cơ hội chạy lại, cập nhật hoặc hủy ID tương ứng. Không hứa chạy cleanup ngay lúc hệ thống chưa cho process khởi động.

### Lỗi 17 — Hủy notification foreground để “ẩn cho đẹp”

**Triệu chứng:** Foreground service/long-running worker không còn notification hợp lệ theo chính sách, có thể bị hệ thống dừng hoặc vi phạm yêu cầu.

**Sửa:** Dùng foreground lifecycle API (WorkManager `setForeground` hoặc Service `stopForeground` và stop service) đúng thời điểm; không dùng cancel thông thường để giả vờ công việc không còn đang diễn ra.

### Lỗi 18 — Đăng kết quả foreground dưới cùng ID khi hệ thống đang cleanup

**Triệu chứng:** Notification “Đã xong” biến mất ngay sau khi Worker kết thúc.

**Sửa:** Phân biệt ownership của notification foreground với notification kết quả thông thường; có thể dùng ID riêng hoặc coordinator sau khi foreground kết thúc.

### Lỗi 19 — Đưa nội dung ghi chú riêng tư lên lockscreen

**Triệu chứng:** Một người chưa đăng nhập tài khoản A vẫn thấy body ghi chú A trong notification/widget.

**Sửa:** Chỉ hiện summary, dùng visibility/publicVersion phù hợp và kiểm tra quyền khi mở màn chi tiết.

### Lỗi 20 — PendingIntent của mọi notification mở cùng task

**Triệu chứng:** Chạm task-42 nhưng Activity mở task-43 vì các PendingIntent bị coi là tương đương hoặc extras được cập nhật ngoài ý muốn.

**Sửa:** Explicit Intent, requestCode/data URI riêng theo task, `FLAG_UPDATE_CURRENT`/immutability phù hợp; không đưa token vào Intent.

### Lỗi 21 — Dùng cancelAll() sau khi một task xong

**Triệu chứng:** Notification của các task khác hoặc tài khoản khác đều biến mất.

**Sửa:** Hủy đúng ID/tag, trừ khi người dùng chủ động chọn một hành động có phạm vi toàn bộ app và UX đã định nghĩa rõ.

### Lỗi 22 — Notification được đăng lại sau khi user đã dismiss

**Triệu chứng:** Người dùng vuốt thông báo, app lập tức đăng lại cùng trạng thái ở tick progress kế tiếp.

**Sửa:** Với notification thường, có chính sách ghi nhớ thao tác ẩn theo revision/task và chỉ đăng lại ở trạng thái quan trọng nếu hợp lý; không áp dụng để bỏ notification FGS bắt buộc.

### Lỗi 23 — Đổi tài khoản nhưng notification cũ mở dữ liệu A trong phiên B

**Triệu chứng:** Người dùng B chạm notification còn sót của A, app hiển thị tệp/ghi chú A.

**Sửa:** Activity kiểm tra session và account scope mỗi khi mở; khi switch, cleanup notification theo privacy policy, đồng thời Worker của A không dùng token B.

### Lỗi 24 — Widget chỉ cập nhật khi notification đổi

**Triệu chứng:** Thông báo đã được hủy nhưng widget vẫn hiện RUNNING 70%.

**Sửa:** Notification và widget đều lấy từ Room/Repository, nhưng có **API cập nhật riêng**; không coi `cancel()` là lệnh refresh widget.

### Lỗi 25 — Catch mọi exception rồi đăng FAILED

**Triệu chứng:** Lỗi mạng tạm thời hoặc `CancellationException` bị coi là lỗi vĩnh viễn, trong khi Worker còn có thể retry.

**Sửa:** Phân loại lỗi tạm thời, lỗi cần người dùng xử lý, cancel theo yêu cầu và stop do hệ thống; không nuốt coroutine cancellation.

### Lỗi 26 — Đếm số lần notify làm số lần nghiệp vụ

**Triệu chứng:** Telemetry báo đã xuất 50 tệp chỉ vì một task cập nhật 50 lần progress.

**Sửa:** Event nghiệp vụ dựa trên taskId, trạng thái Room và artifact/server receipt; event notification chỉ là thống kê UI.

## 17. Bài tập thực hành

**Bộ dữ kiện chung:** Nếu đề không nói khác, sử dụng `task-42` thuộc `acct-A`, `notificationId = 42042`; trạng thái và phần trăm được lưu trong Room. Các bài độc lập bắt đầu bằng trạng thái được nêu riêng; **không cộng dồn số notification hoặc kết quả giữa các bài**.

### Bài 1 — Điền hành động notify/cancel

Cho chuỗi:

~~~text
T0: QUEUED 0%
T1: RUNNING 25%
T2: RUNNING 70%
T3: SUCCEEDED 100%
~~~

Với chính sách **giữ notification thành công**, hãy ghi API/ID cần gọi ở T0–T3, tiêu đề/nội dung ngắn thích hợp và số notification thuộc task-42 kỳ vọng sau mỗi lần. Thanh tiến độ còn hiển thị ở T3 không?

### Bài 2 — Tìm lỗi trong code cập nhật tiến độ

~~~kotlin
fun badProgress(context: Context, percent: Int) {
    val id = (System.currentTimeMillis() % 100000L).toInt()
    val notification = buildProgress(percent)
    NotificationManagerCompat.from(context).notify(id, notification)
}
~~~

Hãy giải thích vì sao code có thể tạo nhiều notification và viết hướng sửa dùng ID ổn định từ Room. Có nên dùng `String.hashCode()` như một bảo đảm duy nhất không?

### Bài 3 — Khác nhau giữa cancel notification và cancel Worker

Người dùng bấm **Hủy** khi task-42 đang `RUNNING, 70%`. Một lập trình viên chỉ gọi:

~~~kotlin
NotificationManagerCompat.from(context).cancel(42042)
~~~

Những điều nào chắc chắn đã xảy ra? Worker còn có thể ghi file không? Hãy đề xuất chuỗi từ `CANCEL_REQUESTED` tới `CANCELLED`.

### Bài 4 — Bấm Hủy đúng lúc thành công

Worker đang ghi tệp cuối cùng. Người dùng bấm Hủy và Room ghi `CANCEL_REQUESTED`. Ngay sau đó, Worker gọi `markSucceeded` với điều kiện `state = 'RUNNING'`.

1. Câu UPDATE có ghi đè CANCEL_REQUESTED không?
2. Có thể gọi notification “Đã xuất xong” chỉ dựa trên `ExportEngine.export` trả về artifact không?
3. Nếu Worker đã commit SUCCEEDED trước khi yêu cầu hủy, kết quả nên xử lý thế nào?

### Bài 5 — Progress 100% nhưng chưa commit

Ứng dụng đã đọc xong 100% bytes, nhưng chưa đóng/commit file output. Thông báo hiện:

~~~text
Đã xuất ghi chú thành công!
~~~

Thông báo này có chính xác không? Hãy đề xuất cách hiển thị 99%/“Đang hoàn tất” và tiêu chí chuyển `SUCCEEDED`.

### Bài 6 — Android 13 từ chối quyền thông báo

Thiết bị chạy Android 13+, app target phù hợp, người dùng chọn **Không cho phép** với `POST_NOTIFICATIONS`. Task-42 vẫn được WorkManager chạy và xuất thành công.

UI/Room nên hiện gì? Có được coi việc không thể `notify` là `Result.failure()` của Worker không? Khi nào nên giải thích cách vào Settings để bật notification?

### Bài 7 — Channel bị người dùng tắt

App tạo channel `export_tasks_v1` với IMPORTANCE_LOW. Người dùng vào Settings tắt channel. Developer thử tạo lại channel với IMPORTANCE_HIGH.

App có được tự bật thông báo lại không? Thay channel ID liên tục có phải giải pháp tốt không? Nêu UX đúng.

### Bài 8 — Process death ở 70%

Tại T0, Room ghi `RUNNING, 70%`, notification hiện “Đang xuất 70%”. Tại T1, Android kill process. Tại T2, WorkManager đã chuyển work về `ENQUEUED` để chờ điều kiện.

Khi ứng dụng được phép chạy lại, coordinator cần kiểm tra gì và nên hiển thị thế nào? Có thể bảo đảm notification sửa ngay ở T1 không?

### Bài 9 — Progress callback về muộn

Room đã ghi SUCCEEDED nhưng một callback cũ mang 70% vừa được giao tới notifier.

Tại sao callback không được trực tiếp gọi `notify(42042, RUNNING 70%)`? Hãy nêu ít nhất hai cách giảm race và giải thích vai trò của `revision`.

### Bài 10 — WorkInfo.SUCCEEDED nhưng chưa đồng bộ hết

WorkRequest của một batch kết thúc SUCCEEDED, nhưng Room còn:

~~~text
op-A → ACKED
op-B → PENDING
op-C → NEEDS_ATTENTION (VERSION_CONFLICT)
~~~

Notification được phép nói “Tất cả ghi chú đã đồng bộ” không? Nêu nguồn sự thật và cách thông báo ngắn chính xác hơn.

### Bài 11 — WorkInfo.BLOCKED

WorkInfo của một WorkRequest ghi `BLOCKED`, nhưng không có lỗi từ backend. Người viết code lập tức hiện “Không có quyền đồng bộ” trên notification.

Giải thích lỗi suy luận này. `BLOCKED` trong WorkManager nghĩa là gì, và khi nào app nên báo lỗi conflict nghiệp vụ?

### Bài 12 — PendingIntent bị tái sử dụng

Task-42 và task-43 đều tạo:

~~~kotlin
PendingIntent.getActivity(
    context,
    0,
    Intent(context, MainActivity::class.java)
        .putExtra("taskId", taskId),
    PendingIntent.FLAG_UPDATE_CURRENT or
        PendingIntent.FLAG_IMMUTABLE
)
~~~

Người dùng bấm thông báo task-42 nhưng mở task-43. Hãy phân tích nguyên nhân và đề xuất cách tạo PendingIntent khác nhau cho từng task mà không lộ token.

### Bài 13 — Hai tác vụ, hủy một thông báo

~~~text
task-42, notificationId=42042, RUNNING 30%
task-43, notificationId=42043, RUNNING 80%
~~~

Người dùng hủy thành công task-43. Cần dùng API/ID gì để gỡ đúng notification? Vì sao không dùng `cancelAll()`? Nếu đang dùng group summary, phải cập nhật gì?

### Bài 14 — Foreground worker dùng notification

Một long-running Worker được nâng lên foreground với `ForegroundInfo(notificationId = 42042, ...)`. Người viết code gọi `NotificationManagerCompat.cancel(42042)` giữa lúc Worker còn chạy nhằm “ẩn tiến độ”.

Nêu điểm sai và hai cách xử lý đúng khi (a) chỉ muốn cập nhật progress, (b) tác vụ đã kết thúc và muốn hiện thông báo thành công.

### Bài 15 — Widget vẫn hiện trạng thái cũ

Room ghi `task-42 = SUCCEEDED`, projector đổi notification thành “Đã xuất xong”, nhưng widget ngoài Home screen vẫn hiện “Đang xuất 70%”.

Cần cập nhật lớp nào? Tại sao `cancel(42042)` không ảnh hưởng widget? Hãy mô tả cách Glance/RemoteViews đọc lại Room và refresh có kiểm soát.

### Bài 16 — Đổi tài khoản A → B

Tài khoản A đã tạo task-42, có notification 42042. A logout, B login. B chạm notification còn trên khay và Activity nhận `taskId = task-42`.

Ứng dụng phải kiểm tra gì trước khi mở tệp/chi tiết? Có được gửi bearer token B để lấy task A trên server không? Nêu chính sách cleanup notification và giữ/đồng bộ công việc A.

### Bài 17 — Giảm số lần cập nhật tiến độ

Worker gửi các mốc:

~~~text
0, 1, 3, 5, 7, 9, 10, 12, 18, 20, 21, 70, 99
~~~

Áp dụng quy tắc “đăng mốc đầu tiên, sau đó chỉ đăng nếu tăng ít nhất **5 điểm phần trăm so với mốc đã đăng gần nhất**”. Hãy ghi ra các mốc sẽ được đăng. Khi công việc chuyển SUCCEEDED ngay sau 99%, có phải đợi thêm 5% mới đăng kết quả không?

### Bài 18 — Kiểm thử notification controller

Viết một test bằng fake notifier với chuỗi:

~~~text
task-42 QUEUED
task-42 RUNNING 25
task-42 RUNNING 70
task-42 SUCCEEDED
~~~

Những assertion nào bảo đảm ID không đổi, success không còn progress và không đăng thêm notification mới? Phần nào bắt buộc phải kiểm tra trên emulator/thiết bị thay vì chỉ bằng fake?

### Bài 19 — Force-stop và kỳ vọng không thực tế

Người dùng force-stop ứng dụng. Công việc đang ENQUEUED nhưng app không được chạy trong trạng thái đó. PM muốn “notification phải tự cập nhật thành SUCCEEDED sau đúng 10 giây”.

Hãy giải thích vì sao yêu cầu này không thể được cam kết theo cách đó; đề xuất SLA và UX có thể kiểm chứng.

### Bài 20 — Lập kế hoạch kiểm thử đầy đủ

Thiết kế ma trận ít nhất **12 ca** phải có: cập nhật cùng ID, hủy đúng ID, success/failure, cancel race, POST_NOTIFICATIONS denied, channel disabled, process death, background Worker, foreground notification lifecycle, PendingIntent collision, account switching, widget refresh và throttling.

Với mỗi ca, nêu **trạng thái Room**, **WorkInfo**, **notification/widget dự kiến** và **cách kiểm tra**. Phân biệt test logic thuần, instrumented test và kiểm thử thủ công trên Android thật.

## 18. Gợi ý tự đối chiếu

- **Bài 1:** T0 `notify(42042, QUEUED)`; T1 `notify(42042, RUNNING 25)`; T2 `notify(42042, RUNNING 70)`; T3 `notify(42042, SUCCEEDED)` với progress được gỡ. Về mặt ID, luôn là **một notification của task-42**, không phải bốn thông báo độc lập. Lúc terminal, giữ notification success nếu chính sách cho phép người dùng mở tệp.

- **Bài 2:** Mỗi lần `System.currentTimeMillis()` khác nhau có thể tạo ID khác, dẫn tới notification trùng. Sửa bằng cách đọc `notificationId` đã lưu trong Room rồi gọi `notify(id, updated)`. `String.hashCode()` có thể collision, không phải cơ chế cấp ID duy nhất tuyệt đối.

- **Bài 3:** `cancel(42042)` chỉ gỡ notification; Worker vẫn có thể chạy và xuất file. Cần `Room.requestCancel` → yêu cầu WorkManager hủy → Worker/coordinator xác minh dừng và cleanup → `Room.confirmCancelled` → projector `cancel(42042)`.

- **Bài 4:** `markSucceeded` với `WHERE state='RUNNING'` không ghi đè CANCEL_REQUESTED nếu yêu cầu hủy đã commit trước. Không đăng success khi Room từ chối chuyển trạng thái. Nếu SUCCEEDED đã commit trước, một yêu cầu hủy đến muộn phải xử lý theo kết quả cuối và chính sách artifact, không tự đảo ngược thành CANCELLED.

- **Bài 5:** Chưa chính xác. Trong giai đoạn finalize, có thể hiện “Đang hoàn tất” và giữ progress 99%; chỉ đánh dấu SUCCEEDED sau khi file được ghi hoàn chỉnh/commit, metadata hợp lệ và Room đã lưu kết quả.

- **Bài 6:** Room `SUCCEEDED`, Compose hiển thị thành công; quyền thông báo bị từ chối chỉ làm `publish()` không thể đăng notification thường. Không trả `Result.failure()` vì lỗi hiển thị. Giải thích cách bật quyền khi người dùng chủ động muốn theo dõi qua notification.

- **Bài 7:** Người dùng có quyền tắt channel; app không thể tùy tiện ép bật importance bằng việc tạo lại. Không đổi channel ID liên tục để né cài đặt. Đưa người dùng tới phần cài đặt thông báo khi có yêu cầu rõ ràng và tiếp tục hiển thị trạng thái trong app.

- **Bài 8:** Khi process được khởi chạy lại theo điều kiện hợp lệ, đối chiếu Room và WorkInfo; nếu work đang ENQUEUED, hiển thị “Chờ tiếp tục” thay vì khẳng định đang xử lý 70% ngay lúc này. Không bảo đảm có cơ hội cập nhật notification tại chính thời điểm process bị kill.

- **Bài 9:** Callback cũ không phản ánh state mới nhất. Dùng projector đọc lại Room, serialize notification update, tăng revision và từ chối event cũ, dùng điều kiện UPDATE ngăn progress ghi đè terminal. Với nhiều process cần coordinator cấp hệ thống phù hợp.

- **Bài 10:** Không. Room vẫn có op-B PENDING và op-C cần giải quyết. Có thể hiện “Một số thay đổi đang chờ hoặc cần bạn xử lý”. `WorkInfo.SUCCEEDED` chỉ nói một WorkRequest hoàn thành; nguồn sự thật nghiệp vụ là Room outbox/ACK.

- **Bài 11:** `WorkInfo.State.BLOCKED` mô tả work đang chờ những prerequisite WorkRequest khác. Conflict dữ liệu là trạng thái của backend/repository, cần mã lỗi và dữ liệu chứng minh; không thể suy ra từ `BLOCKED`.

- **Bài 12:** Hai PendingIntent có cùng requestCode và `Intent` tương đương theo các trường dùng so khớp; **extras không đủ** để tạo hai PendingIntent khác nhau. Dùng requestCode hoặc data URI riêng theo task, explicit component, `FLAG_IMMUTABLE` và kiểm tra quyền khi Activity mở.

- **Bài 13:** Sau khi task-43 được xác nhận hủy, gọi `cancel(42043)`; task-42 ID 42042 còn hiển thị. `cancelAll()` sẽ gây ảnh hưởng tới các notification khác. Nếu có group summary, cập nhật count/text summary hoặc hủy summary nếu không còn child theo policy.

- **Bài 14:** Notification đang được foreground worker/service sở hữu, không nên xóa tùy tiện. (a) Cập nhật progress qua `setForeground(ForegroundInfo)`/API quản lý tương ứng với cùng ID. (b) Kết thúc/dừng foreground đúng lifecycle; nếu muốn thông báo success ở khay, tổ chức việc đăng kết quả sau khi foreground cleanup và tránh race cùng ID.

- **Bài 15:** Widget có cơ chế cập nhật riêng: Glance `update`/`updateAll` hoặc `AppWidgetManager` với RemoteViews. Gọi khi Room state đổi theo nhịp hợp lý; `NotificationManagerCompat.cancel` không phải API widget.

- **Bài 16:** Kiểm tra accountId của task-42, phiên B có quyền hay không và URI/metadata được phép mở; không dùng token B cho tài nguyên của A. Chính sách có thể ẩn/hủy notification A sau switch nhưng giữ work/outbox A có bảo vệ, hoặc quản lý nhiều account riêng nếu sản phẩm cho phép.

- **Bài 17:** Các mốc đăng: **0, 5, 10, 18, 70, 99**. Mốc success là **thay đổi terminal quan trọng** nên cập nhật ngay sau khi commit, không phải chờ tăng thêm 5 điểm.

- **Bài 18:** Assert tất cả `notificationId == 42042`, phase lần lượt QUEUED/RUNNING/RUNNING/SUCCEEDED, percent tương ứng 0/25/70 và không có cập nhật RUNNING sau success. Fake chỉ chứng minh các lệnh projector gọi; cần kiểm tra trên Android thật rằng notification được hiển thị/thay thế đúng, không bị nhân bản và tuân theo channel/permission.

- **Bài 19:** Force-stop khác process death thông thường; không thể cam kết Worker hoặc app callback được chạy ngay khi app còn force-stopped. Đề xuất SLA “khi hệ thống cho phép và khi app hoạt động lại, trạng thái được đối soát”, Room giữ dữ liệu bền, không hứa thành công trong 10 giây.

- **Bài 20:** Cần phối hợp fake notifier/unit tests cho quyết định cập nhật, instrumented Room/WorkManager/notification tests cho state và ID, thử trên API 26+/33+/34+ với các cấu hình quyền khác nhau, kiểm tra FGS/permission/quota và thực hiện manual test lockscreen, process death, account switch, notification shade, widget. Ghi rõ expected **Room + WorkInfo + bề mặt UI** thay vì chỉ kiểm tra app không crash.

## 19. Checklist trước khi triển khai

### Nguồn sự thật và vòng đời

- [ ] Mỗi task có `taskId`, `accountId` và `notificationId` được lưu bền, ánh xạ không va chạm.
- [ ] State nghiệp vụ nằm ở Room/repository; WorkInfo chỉ là thông tin lịch thực thi bổ trợ.
- [ ] Có transition QUEUED/RUNNING/WAITING_RETRY/SUCCEEDED/FAILED/CANCEL_REQUESTED/CANCELLED phù hợp.
- [ ] Progress chỉ tăng khi có công việc thực sự hoàn tất; 100% không thay cho commit.
- [ ] Mọi state terminal được ghi trước khi projector cập nhật/hủy notification.
- [ ] Không để callback cũ ghi đè notification terminal; có serialization/revision khi cần.
- [ ] Có reconcile Room/WorkInfo khi app/Worker chạy lại sau process death.
- [ ] Khi task bị xóa/retention cleanup, không mất ánh xạ ID trước khi xử lý notification còn sót.

### Notification API

- [ ] Dùng `notify(sameId, updatedNotification)` để cập nhật, không sinh ID mới mỗi lần.
- [ ] Khi hủy, dùng đúng `cancel(id)` hoặc `cancel(tag, id)` đã thống nhất.
- [ ] Không gọi `cancelAll()` chỉ vì một task hoàn tất.
- [ ] Không giữ progress bar trong notification SUCCEEDED/FAILED.
- [ ] `setOnlyAlertOnce`, importance và tần suất cập nhật phù hợp, không spam.
- [ ] Notification hiển thị nội dung tóm tắt không nhạy cảm; có publicVersion/visibility theo policy.
- [ ] PendingIntent explicit, immutable khi phù hợp, unique theo task và có kiểm tra quyền ở màn hình đích.
- [ ] Nếu người dùng dismiss notification thường, UX không tự đăng lại liên tục một cách khó chịu.

### Permission, channel và Android version

- [ ] Channel được tạo trước khi đăng notification trên Android 8.0+.
- [ ] Channel ID ổn định và không cố nâng importance của channel đã bị người dùng tắt.
- [ ] Android 13+ xin `POST_NOTIFICATIONS` khi thật sự cần và có fallback UI nếu bị từ chối.
- [ ] Không coi quyền notification bị từ chối là lỗi nghiệp vụ.
- [ ] Foreground worker/service có notification, FGS type và permission đúng theo API/target.
- [ ] Không cancel notification foreground giữa chừng để lách điều kiện Android.
- [ ] Không dùng notification thường để né quota WorkManager/JobScheduler hay hạn chế FGS.

### WorkManager và dữ liệu ngoại tuyến

- [ ] WorkRequest input chỉ chứa ID phi bí mật, không chứa token hoặc ghi chú đầy đủ.
- [ ] Room/task state và WorkManager unique work name có cùng account/task scope.
- [ ] Retry sau lỗi mạng không tạo task/operationId nghiệp vụ mới ngoài ý muốn.
- [ ] Worker không báo SUCCEEDED nếu file/server chưa xác nhận kết quả.
- [ ] Nếu user yêu cầu hủy, có trạng thái trung gian và chính sách cleanup/đối soát.
- [ ] Cancel WorkManager không bị nhầm với rollback request server đã gửi.
- [ ] Khi A logout/B login, Worker và notification không dùng token hoặc nội dung của tài khoản khác.

### Compose và widget

- [ ] Compose lấy state từ ViewModel/Room Flow, không gọi `notify` trong thân composable.
- [ ] Không chỉ quan sát WorkInfo từ Activity để cập nhật notification vì Activity có thể không mở.
- [ ] Widget đọc trạng thái từ cùng repository nhưng cập nhật bằng API Glance/RemoteViews riêng.
- [ ] Home screen/lockscreen không lộ nội dung nhạy cảm khi người dùng chưa xác thực.
- [ ] Trạng thái vẫn xem được trong app khi thông báo bị tắt.

### Kiểm thử và giám sát

- [ ] Có test QUEUED → RUNNING 25/70 → SUCCEEDED với cùng notification ID.
- [ ] Có test FAILED/WAITING_RETRY/CANCEL_REQUESTED/CANCELLED và cleanup.
- [ ] Có test chạy đồng thời progress với terminal, cancel race và process death.
- [ ] Có test multiple tasks, PendingIntent collision, permission denied và channel disabled.
- [ ] Có test foreground lifecycle, Android 13+ permission và API/target liên quan.
- [ ] Có test account switching, WorkInfo/Room mismatch và widget stale.
- [ ] Có đo số lần notify, hiệu quả throttling và mức sử dụng pin.
- [ ] Không log token, body ghi chú hoặc URI nhạy cảm vào telemetry.

## 20. Tài liệu tham khảo

Khi áp dụng bài học, cần đối chiếu API/target SDK, AndroidX version, trạng thái WorkManager và quy tắc foreground service của ứng dụng thực tế:

- **Android Developers — Notifications overview:** https://developer.android.com/develop/ui/views/notifications
- **Android Developers — Create and manage notification channels:** https://developer.android.com/develop/ui/views/notifications/channels
- **Android Developers — Notification runtime permission:** https://developer.android.com/develop/ui/views/notifications/notification-permission
- **Android Developers — Build a notification:** https://developer.android.com/develop/ui/views/notifications/build-notification
- **AndroidX — NotificationManagerCompat API:** https://developer.android.com/reference/androidx/core/app/NotificationManagerCompat
- **AndroidX — NotificationCompat.Builder API:** https://developer.android.com/reference/androidx/core/app/NotificationCompat.Builder
- **Android — PendingIntent:** https://developer.android.com/reference/android/app/PendingIntent
- **Android Developers — WorkManager overview:** https://developer.android.com/topic/libraries/architecture/workmanager
- **Android Developers — Manage and observe work:** https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work
- **Android Developers — Long-running workers:** https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running
- **Android Developers — Foreground services:** https://developer.android.com/develop/background-work/services/fgs
- **Android Developers — Jetpack Glance:** https://developer.android.com/develop/ui/compose/glance
- **Android Developers — Room:** https://developer.android.com/training/data-storage/room
- **Android Developers — State in Compose:** https://developer.android.com/develop/ui/compose/state

**Giới hạn của mã ví dụ:** Các đoạn Kotlin minh họa trách nhiệm của notification publisher, Room, Worker và Compose; khi tích hợp cần bổ sung Hilt/WorkerFactory, AndroidX Core, Room compiler, dữ liệu xuất thật, lifecycle/navigation, Manifest và permission phù hợp. Bài học không tuyên bố các snippet đã được build bằng Gradle hay chạy trên thiết bị. Một lần fake notifier test PASS chỉ chứng minh lệnh notification được chọn đúng, không chứng minh Android đã hiển thị nó.

## 21. Ghi nhớ

**Cập nhật một notification:** sử dụng **cùng notification ID** (và cùng tag nếu có) để gọi `notify(id, updated)`. Thay progress 25% → 70% → trạng thái kết thúc bằng **một thông báo được thay nội dung**, không tạo notification mới ở từng mốc.

**Hủy một notification:** gọi `cancel(id)` đúng ID/tag khi chính sách yêu cầu ẩn thông báo. **Đừng nhầm `cancel(notificationId)` với hủy Worker hoặc rollback server**. Khi người dùng muốn hủy công việc, hãy lưu `CANCEL_REQUESTED`, yêu cầu execution dừng, đối soát/cleanup rồi mới ghi `CANCELLED` và dọn notification.

**Nguồn sự thật là trạng thái công việc đã commit**, không phải thanh tiến độ hoặc số notification đang hiển thị. WorkManager cung cấp lịch/thông tin chạy; Room lưu trạng thái nghiệp vụ, còn projector biến trạng thái thành notification phù hợp. Compose và widget đọc cùng dữ liệu nhưng có cơ chế cập nhật giao diện riêng. Khi quyền thông báo bị từ chối, kênh bị tắt hoặc người dùng dismiss notification, **công việc và dữ liệu không vì thế tự mất**.

Cuối cùng, notification của **foreground service/long-running worker** có quy tắc vòng đời riêng: phải cập nhật và dừng thông qua API foreground phù hợp, không xóa bừa để ẩn hoạt động. Kiểm thử các trường hợp process death, retry, cancel race, đổi tài khoản, permission và Android version giúp ứng dụng Kotlin/Jetpack Compose phản ánh đúng công việc nền trước khi đo hiệu năng và phát hành trên Google Play.
