# Xử lý giới hạn khởi chạy và thời gian chạy nền theo phiên bản Android

Một ứng dụng ghi chú Android có thể lưu bản sửa bằng **Room**, xếp lệnh đồng bộ khi offline và dùng **WorkManager** gửi lên API sau khi có mạng. Nhưng nếu lập trình viên tìm cách giữ một `Service` chạy suốt ngày, tự mở `Activity` trong `BroadcastReceiver` hoặc khởi chạy `ForegroundService` từ lúc app đã chạy nền, ứng dụng có thể hoạt động trên máy Android cũ mà thất bại trên máy mới. Nguyên nhân không chỉ là *mất mạng*: Android điều chỉnh **quyền bắt đầu công việc**, **thời gian được chạy**, **quyền truy cập thiết bị** và **phân bổ tài nguyên** theo nhiều phiên bản.

Bài **“Xử lý giới hạn khởi chạy và thời gian chạy nền theo phiên bản Android”** thuộc chương **Service và receiver** trong chương trình **ANDROID_APPLICATION_DEVELOPMENT**. Ta phân tích các quy tắc chính từ Android 8.0 tới Android 17, xây chiến lược bằng **Kotlin, Jetpack Compose, Room, WorkManager, foreground service và broadcast receiver**, rồi kiểm tra bằng ca lỗi, matrix phiên bản, ADB và test.

> **Nguyên tắc thiết kế:** Đừng hỏi “làm cách nào để giữ service sống mãi?”. Hãy hỏi “người dùng có cần tác vụ ngay lúc này không, tác vụ có phải tiếp tục nếu process chết không, API nền nào phù hợp, và điều kiện của OS + targetSdk có cho phép nó bắt đầu và chạy bao lâu?”. **Trạng thái công việc phải bền vững bên ngoài Service/Receiver** nếu yêu cầu là không mất dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `minSdk`, `compileSdk`, `targetSdk` và **API level thực tế của thiết bị**.
2. Giải thích giới hạn background service và implicit broadcast của Android 8.0 (API 26).
3. Nhận biết hạn chế tự mở Activity từ background từ Android 10 (API 29).
4. Nhận biết trường hợp `ForegroundServiceStartNotAllowedException` trên Android 12+ khi ứng dụng target API 31+.
5. Phân biệt runtime notification permission trên Android 13 với điều kiện đủ để chạy foreground service.
6. Kiểm tra foreground service type, các quyền bắt buộc và while-in-use permissions trên Android 14+.
7. Giải thích timeout của `dataSync`/`mediaProcessing` foreground service và giới hạn khởi chạy từ `BOOT_COMPLETED` trên Android 15+.
8. Giải thích job runtime quotas trên Android 16+, ngay cả khi app đang có foreground service.
9. Nắm tác động Android 17 tới những app có **phát âm thanh nền**, tách khỏi use case đồng bộ ghi chú.
10. Chọn giữa coroutine theo UI, WorkManager thường, expedited work, user-initiated data transfer job, foreground service và broadcast receiver.
11. Viết một `BroadcastReceiver` ngắn gọn chỉ lên lịch công việc, không thực hiện HTTP dài trong `onReceive`.
12. Viết `CoroutineWorker` đọc lệnh từ Room, bảo vệ trạng thái qua stop/cancel/process death.
13. Khởi chạy foreground service hợp lệ từ tương tác người dùng và xử lý trường hợp hệ thống từ chối.
14. Không dùng `BOOT_COMPLETED` để lách giới hạn `dataSync` FGS trên Android 15+.
15. Biết đọc exception/logcat/stop reason để xác định lỗi quyền, thời điểm khởi chạy, hạn ngạch hay timeout.
16. Thiết kế test matrix kết hợp **device API level × targetSdk × foreground/background × loại việc**.
17. Giải một bài tập quyết định API theo các tình huống có dữ kiện cụ thể, không áp dụng bừa một cơ chế nền cho mọi việc.

## 2. Tình huống xuyên suốt: Notes Offline

Ứng dụng ghi chú có ba yêu cầu nghiệp vụ:

| Mã | Tình huống | Yêu cầu thật |
| --- | --- | --- |
| N1 | Người dùng đang ở màn Compose, sửa note và nhấn “Lưu” | Ghi vào Room ngay; UI phản hồi, không đợi network |
| N2 | Sau khi người dùng rời app, những mutation offline phải gửi khi có mạng | Công việc **bền vững**, cho phép hệ thống trì hoãn và chạy lại |
| N3 | Người dùng chọn xuất một thư mục ghi chú lớn, thấy tiến độ ngay và có thể hủy | Công việc rõ ràng do người dùng khởi tạo, có thể dài; xem xét API chuyển dữ liệu hoặc foreground service phù hợp |

Ngoài ra, nhóm phát triển từng có ý định:

```kotlin
// PHẢN VÍ DỤ: từ bất kỳ receiver/worker nào
// đều start service để "giữ app sống".
context.startService(
    Intent(context, EndlessSyncService::class.java)
)
```

Trên các Android mới, cách làm này có thể bị chặn hoặc làm cạn ngân sách nền, và **không** cung cấp tính bền vững nếu process bị hủy. Với N2, lựa chọn nền tảng là **Room outbox + WorkManager**, không phải service vô hạn.

### 2.1. Giả định kỹ thuật

Trong bài, ứng dụng:

- Có UI Kotlin/Jetpack Compose, `ViewModel` và một `NotesRepository`.
- Dùng Room outbox gồm `accountId`, `noteId`, `mutationId`, `sequence`, `payloadJson`, `state` và thời điểm retry.
- Có quyền gọi API khi credential đúng tài khoản còn hiệu lực.
- Có thể bị hệ thống dừng do thiếu tài nguyên, Doze, App Standby, bị người dùng force-stop hoặc thay đổi trạng thái mạng.
- Không cần truy cập camera/microphone/location cho tính năng đồng bộ N2.
- Xây app cho các thiết bị nhiều Android version; ví dụ mã cần kiểm tra cả API/runtime và `targetSdk`.

**Không giả định một giá trị `minSdk` hoặc `targetSdk` cụ thể của repository** khi Prime chưa cung cấp. Các ví dụ nói rõ điều kiện áp dụng và phiên bản SDK cần thiết.

## 3. Bốn chiều khác nhau: device, target, compile và trạng thái app

Giới hạn nền là kết quả của **nhiều điều kiện** chứ không chỉ số Android mà người dùng nhìn thấy:

| Yếu tố | Câu hỏi | Ví dụ |
| --- | --- | --- |
| `Build.VERSION.SDK_INT` | Thiết bị thực sự chạy Android nào? | Máy chạy Android 15 = API 35 |
| `targetSdk` | Ứng dụng chọn tuân các behavior changes bắt buộc ở mức nào? | App target 34 trên máy API 35 |
| `compileSdk` | Có thể dùng/hợp dịch API mới đến đâu? | Dùng signature `Service.onTimeout` của API 35 |
| Trạng thái runtime | App đang visible, background, bị hạn chế pin, hay có exemption? | Background lúc receiver nhận sự kiện |

Không suy rằng `targetSdk=35` nghĩa ứng dụng **chỉ chạy trên Android 15**. App vẫn có thể chạy trên máy API thấp hơn nếu `minSdk` cho phép, với nhiều giới hạn API mới được gate bằng `SDK_INT`.

### 3.1. Hai loại thay đổi phải phân biệt

- **Chỉ khi target SDK đạt ngưỡng**: ví dụ giới hạn start FGS từ background áp dụng với app **target 31+** trên Android tương ứng; yêu cầu khai báo type FGS bắt buộc ở target 34+; `dataSync` timeout của Android 15 được mô tả cho app target 35+.
- **Cho mọi app chạy trên phiên bản OS mới**: ví dụ Android 16 điều chỉnh quota cho JobScheduler/WorkManager/DownloadManager, kể cả khi target thấp hơn; Android 17 bổ sung hardening một số hành vi audio chạy nền.

**Không dùng tăng/giảm targetSdk để cố né một thiết kế sai.** Thứ nhất, các rule cho “all apps on device” vẫn áp dụng; thứ hai, chính sách phát hành thường yêu cầu target SDK mới; thứ ba, thiết kế dễ gãy khi target được nâng.

### 3.2. Tính năng foreground không đồng nghĩa app foreground

Một **foreground service (FGS)** có notification và mức ưu tiên công việc khác, nhưng điều đó **không tự cấp** cho app quyền mở Activity tùy ý, truy cập camera/microphone/location khi while-in-use permission không đủ, hoặc vượt quota của JobScheduler. Android quản lý các năng lực này bằng những ranh giới khác nhau.

## 4. Bảng tiến hóa giới hạn theo Android

| Android | API | Thay đổi đáng chú ý | Gating cần kiểm tra |
| --- | ---: | --- | --- |
| Android 7.0 | 24 | Tối ưu một số broadcast, hạn chế các sự kiện kết nối đăng ký ở manifest | Loại broadcast và cách đăng ký |
| Android 8.0 | 26 | Giới hạn background service khi app idle; hầu hết implicit broadcasts không nhận qua manifest | Thường target API 26+ |
| Android 10 | 29 | Hạn chế bắt đầu Activity từ background | Trạng thái app và các exemption hợp lệ |
| Android 12 | 31 | Không tự do bắt đầu FGS từ background; có `ForegroundServiceStartNotAllowedException` | Device + target 31+ + exemption |
| Android 13 | 33 | Notification runtime permission `POST_NOTIFICATIONS`; khác với quyền chạy FGS | Device 33+, target và notification policy |
| Android 14 | 34 | Type/permission của FGS bắt buộc; kiểm tra while-in-use ngay khi tạo một số FGS | Device + target 34+ và loại service |
| Android 15 | 35 | Giới hạn thời lượng `dataSync`/`mediaProcessing` FGS, hạn chế `BOOT_COMPLETED` mở một số FGS | Device + target 35+ cho các yêu cầu nêu trên |
| Android 16 | 36 | Runtime quota cho background jobs, kể cả jobs chạy cùng FGS; ordered broadcast priority không bảo đảm giữa process | **Nhiều thay đổi cho mọi app trên API 36+** |
| Android 17 | 37 | Hardening thao tác **âm thanh nền**, điều kiện FGS/while-in-use nghiêm hơn đối với media/audio | Device 37+, một số điều kiện thêm khi target 37+ |

**Tài liệu nền:** [Background execution limits](https://developer.android.com/about/versions/oreo/background), [Foreground service changes](https://developer.android.com/develop/background-work/services/fgs/changes), [Android 16 all-app changes](https://developer.android.com/about/versions/16/behavior-changes-all), [Android 17 changes](https://developer.android.com/about/versions/17/behavior-changes-17).

> Bảng tập trung **giới hạn ảnh hưởng trực tiếp tới Service/Receiver và đồng bộ**, không có nghĩa đây là toàn bộ behavior changes của từng bản Android. Đọc tài liệu của phiên bản OS/target đang hỗ trợ trước mỗi lần nâng targetSdk.

## 5. Android 8.0 / API 26: background service không còn là chỗ chạy vô hạn

Trước Android 8.0, nhiều ứng dụng khởi tạo started service và giữ công việc chạy nền khá tự do. Android 8.0 (trong phạm vi target tương ứng) đặt giới hạn với **background services** khi app idle. Nếu app cố `startService()` từ nền trong trường hợp không được phép, hệ thống có thể ném `IllegalStateException`.

### 5.1. Vì sao đoạn code cũ thất bại?

```kotlin
class ConnectivityReceiver : BroadcastReceiver() {
    override fun onReceive(
        context: Context,
        intent: Intent
    ) {
        // PHẢN VÍ DỤ trên Android mới:
        context.startService(
            Intent(
                context,
                UploadEverythingService::class.java
            )
        )
    }
}
```

Có ba vấn đề:

1. Receiver không phải một nơi đảm bảo chạy dài hay chắc chắn được đánh thức bởi mọi sự kiện mạng.
2. `startService` từ nền có thể bị chặn bởi hệ thống.
3. Service không tự tạo persistence: crash/process death có thể mất lệnh nếu chỉ để trong RAM.

### 5.2. `startForegroundService()` không phải phương án thay `startService()` mọi lúc

Trên Android 8+, `startForegroundService()` hỗ trợ tạo service dự kiến sẽ promote lên foreground. **Service phải gọi `startForeground()` trong một cửa sổ ngắn (thông lệ tài liệu nêu khoảng 5 giây)**. Nếu không promote kịp, hệ thống có thể kết thúc app với lỗi kiểu `ForegroundServiceDidNotStartInTimeException`.

Nhưng từ Android 12+, **chính quyền khởi chạy FGS từ background** cũng bị giới hạn; không thể viết một câu “đổi hết startService thành startForegroundService” rồi coi xong.

### 5.3. Hướng đi cho Notes Offline

- N1: repository ghi Room trong coroutine được điều phối theo UI.
- N2: enqueue WorkManager với network constraint; Worker đọc outbox từ Room.
- N3: xử lý hành động xuất do người dùng thực hiện qua API phù hợp; nếu thật sự dùng FGS, chỉ start từ hoàn cảnh được phép và có type/notification hợp lệ.

Không giữ một background service sống liên tục chỉ để poll server mỗi 10 giây.

## 6. Android 8.0: implicit broadcasts trong Manifest bị giới hạn

Một receiver có thể khai báo trong `AndroidManifest.xml` hoặc đăng ký bằng `registerReceiver` trong runtime. Android 8.0 hạn chế **nhiều implicit broadcasts khai báo ở Manifest** khi app target API 26+.

### 6.1. Implicit và explicit khác nhau ra sao?

```text
Implicit broadcast:
  Gửi cho mọi app quan tâm đến action
  Không chỉ rõ một component/package cụ thể.

Explicit / app-targeted broadcast:
  Nhắm một package/component cụ thể;
  thường có điều kiện nhận khác với implicit broad.
```

Ví dụ `ACTION_PACKAGE_REPLACED` broadcast rộng không nên được mặc định nhận qua manifest khi target 26+, trong khi `ACTION_MY_PACKAGE_REPLACED` là sự kiện gửi riêng ứng dụng và có ngoại lệ thích hợp.

**Không nên** viết manifest receiver cho tất cả thay đổi mạng rồi kỳ vọng sẽ khởi chạy lại app một cách đáng tin trên Android mới. Với N2, `WorkManager` có `NetworkType.CONNECTED` để hệ thống chủ động điều phối khi mạng phù hợp.

### 6.2. Một số broadcast vẫn có ngoại lệ

`ACTION_BOOT_COMPLETED` và `ACTION_LOCKED_BOOT_COMPLETED` thuộc nhóm ngoại lệ cho khai báo manifest receiver, nhưng:

- Được **nhận broadcast** không đồng nghĩa được phép **bắt đầu mọi loại foreground service**.
- Android 15+ hạn chế `BOOT_COMPLETED` receiver bắt đầu một số FGS, trong đó có `dataSync`.
- Trước khi user unlock, credential-encrypted storage (CE) có thể chưa khả dụng; `LOCKED_BOOT_COMPLETED` chỉ thích hợp nếu thiết kế direct-boot aware và sử dụng device-protected storage đúng cách.
- Một số tình huống như app bị **force-stop** có thể chặn việc đánh thức cho đến khi user mở lại; không hứa broadcast luôn đến ngay.

Nguồn: [Implicit broadcast exceptions](https://developer.android.com/develop/background-work/background-tasks/broadcasts/broadcast-exceptions).

### 6.3. Đăng ký receiver runtime

Nếu một sự kiện chỉ quan trọng **khi màn hình còn mở**, đăng ký receiver theo vòng đời là lựa chọn hợp lý hơn manifest receiver kéo app dậy liên tục.

```kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import androidx.core.content.ContextCompat

class LocalStatusReceiver : BroadcastReceiver() {
    override fun onReceive(
        context: Context,
        intent: Intent
    ) {
        // Chỉ cập nhật state/routing nhanh.
        // Không tải file dài ở đây.
    }
}

// Đăng ký trong lớp sở hữu lifecycle.
fun registerLocalStatusReceiver(
    context: Context,
    receiver: LocalStatusReceiver
) {
    val filter = IntentFilter(
        "com.example.notes.ACTION_LOCAL_STATUS"
    )

    ContextCompat.registerReceiver(
        context,
        receiver,
        filter,
        ContextCompat.RECEIVER_NOT_EXPORTED
    )
}
```

**Phải** `context.unregisterReceiver(receiver)` ở lifecycle tương ứng để tránh leak. `RECEIVER_NOT_EXPORTED` phù hợp với broadcast nội bộ do app gửi. Nếu cần nhận broadcast từ một số nguồn hệ thống/ứng dụng đặc quyền không dùng system UID, tài liệu AndroidX hướng dẫn dùng `RECEIVER_EXPORTED` trong đúng trường hợp, kết hợp permission/validation; không export bừa receiver nhận dữ liệu nhạy cảm.

## 7. Android 10 / API 29: không tự bật Activity từ nền

Giới hạn **background activity launch (BAL)** từ Android 10 ngăn app tự mở màn hình khi đang ở nền mà không thuộc ngoại lệ hợp lệ.

### 7.1. Phản ví dụ

```kotlin
// PHẢN VÍ DỤ trong receiver/worker:
context.startActivity(
    Intent(context, SyncDoneActivity::class.java)
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
)
```

Nếu app đang chạy nền, intent này có thể bị chặn; nếu không bị chặn trong tình huống exemption, việc tự bật màn hình cũng gây gián đoạn không cần thiết.

**Giải pháp:** Worker lưu trạng thái vào Room. Khi user đang mở app, Compose sẽ cập nhật qua `Flow/StateFlow`. Khi cần thông báo, dùng notification theo quyền/chính sách phù hợp và cho người dùng tự nhấn mở app.

### 7.2. FGS không tự cấp quyền mở Activity

Một `ForegroundService` có notification không nghĩa có quyền tùy ý gọi `startActivity` từ background. Android có quy tắc riêng cho BAL, PendingIntent opt-in và các ngoại lệ. Hãy xem [Background activity launch restrictions](https://developer.android.com/guide/components/activities/secure-bal).

## 8. Android 12 / API 31: hạn chế bắt đầu FGS từ nền

Với app target API 31+ chạy trên Android 12+, gọi `Context.startForegroundService()` khi ứng dụng ở background **thường không được phép**, trừ **những ngoại lệ được tài liệu mô tả rõ**.

Khi bị từ chối, hệ thống có thể ném:

```text
android.app.ForegroundServiceStartNotAllowedException
```

### 8.1. Đừng dùng một ngoại lệ dự đoán bằng clock

Một số exemption hợp lệ có thể liên quan tới **tương tác trực tiếp của người dùng**, notification/widget, một số sự kiện hệ thống/thiết bị được phép hoặc các use case đặc biệt. Không được suy “broadcast vừa tới nên chắc có quyền khởi chạy FGS”. Điều kiện cụ thể phụ thuộc **nguồn event và trạng thái runtime**.

Đặc biệt, app đang background do người dùng chuyển màn hoặc tắt màn **không mặc định** đủ điều kiện để khởi chạy FGS.

### 8.2. Khởi chạy từ Activity còn visible

```kotlin
import android.content.Context
import android.content.Intent
import android.os.Build
import android.app.ForegroundServiceStartNotAllowedException
import androidx.core.content.ContextCompat

sealed interface StartFgsResult {
    data object Started : StartFgsResult
    data object NotAllowed : StartFgsResult
    data object MissingPermission : StartFgsResult
}

fun requestVisibleUserTransfer(
    context: Context
): StartFgsResult {
    val intent = Intent(
        context,
        UserTransferService::class.java
    )

    return try {
        ContextCompat.startForegroundService(
            context,
            intent
        )
        StartFgsResult.Started
    } catch (
        error: ForegroundServiceStartNotAllowedException
    ) {
        // API 31+; đoạn ví dụ biên dịch bằng compileSdk 31+.
        StartFgsResult.NotAllowed
    } catch (
        error: SecurityException
    ) {
        StartFgsResult.MissingPermission
    }
}
```

**Ranh giới quan trọng:** Gọi hàm này **khi có hành động thật từ Activity đang hiển thị** và chỉ sau khi kiểm tra type/permissions. `Started` nghĩa hệ thống **chấp nhận yêu cầu start service**, **không** có nghĩa việc chuyển dữ liệu đã hoàn tất hay service đã promote thành công. Nếu hệ thống từ chối, hiển thị trạng thái rõ và sử dụng **lịch/flow thay thế hợp lệ**, không vòng lặp spam `startForegroundService`.

**Tương thích:** `ForegroundServiceStartNotAllowedException` chỉ có từ API 31. Đoạn mẫu dùng class trong catch và giả định build với SDK có class đó; khi triển khai thư viện hỗ trợ minSdk thấp cần kiểm chứng bytecode/lint và tạo nhánh tương thích nếu cần, hoặc tách code xử lý theo phiên bản.

### 8.3. Với đồng bộ outbox không tương tác trực tiếp

Receiver thấy mạng có lại, rồi start FGS từ nền là một lựa chọn **không phù hợp** cho N2. Dùng `WorkManager` (đủ constraints, persist) để xử lý. Nếu muốn thúc đẩy job khẩn, xem expedited work với quota; **expedited không tương đương quyền start FGS tùy ý**.

Nguồn: [Restrictions on starting an FGS from background](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start).

## 9. Android 13 / API 33: quyền notification khác quyền FGS

Android 13 đưa thêm runtime permission `POST_NOTIFICATIONS` cho non-exempt notifications khi app target/phát hành phù hợp. Điều này quan trọng với UX foreground service:

- App cần đáp ứng nghĩa vụ hiển thị **FGS notification** theo cơ chế hệ thống.
- **Không được coi việc người dùng từ chối POST_NOTIFICATIONS là tự động cấm mọi FGS**; tài liệu Android phân biệt FGS start requirement với việc notification hiển thị trong notification drawer.
- Khi bị từ chối, nhiều FGS notices có thể không hiện trong notification drawer, nhưng tác vụ FGS vẫn có thể hiển thị ở **Task Manager** theo hành vi nền tảng.
- Không được dùng FGS để lách quyền notification; thông báo nhạy cảm vẫn phải tuân privacy và UX.

### 9.1. Khai báo quyền và request đúng chỗ

```xml
<uses-permission
    android:name="android.permission.POST_NOTIFICATIONS" />
```

Việc request permission nên ở **Activity/Compose** có giải thích ngữ cảnh; không bật permission dialog từ Worker hoặc receiver đang chạy nền.

### 9.2. Notification channel và small icon

Foreground notification phải có channel hợp lệ trên Android 8+, và có small icon. Một ví dụ tạo channel:

```kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

fun ensureTransferChannel(context: Context) {
    if (Build.VERSION.SDK_INT >= 26) {
        val manager = context.getSystemService(
            NotificationManager::class.java
        )
        val channel = NotificationChannel(
            "user_transfer",
            "Xuất dữ liệu",
            NotificationManager.IMPORTANCE_LOW
        )
        manager.createNotificationChannel(channel)
    }
}
```

`IMPORTANCE_LOW` phù hợp một số FGS notification thông thường, nhưng phải xem loại công việc, khả năng người dùng hiểu và policy phiên bản Android. Không cấu hình channel giả/ẩn chỉ để che công việc đang chạy.

## 10. Android 14 / API 34: service type, quyền và while-in-use

Với app target API 34+ trên Android 14+, foreground service phải khai báo **loại công việc đúng** (`foregroundServiceType`) và **permission tương ứng**. Có thể gặp `SecurityException` hoặc exception liên quan type nếu thiếu/sai cấu hình. Một số FGS yêu cầu runtime prerequisite.

### 10.1. Manifest cho ví dụ đồng bộ `dataSync`

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission
        android:name="android.permission.FOREGROUND_SERVICE" />

    <uses-permission
        android:name="android.permission.FOREGROUND_SERVICE_DATA_SYNC" />

    <application>
        <service
            android:name=".UserTransferService"
            android:exported="false"
            android:foregroundServiceType="dataSync" />
    </application>

</manifest>
```

Đây chỉ là **cấu hình theo use case thực sự là truyền dữ liệu**. Không khai báo type không phù hợp như `location`, `microphone` hoặc `specialUse` để tìm cách qua hạn chế. Type và quyền tương ứng cũng có thể chịu yêu cầu/khai báo trên Google Play.

### 10.2. Promote lên foreground đúng thời điểm

```kotlin
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat

class UserTransferService : Service() {

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(
        intent: Intent?,
        flags: Int,
        startId: Int
    ): Int {
        ensureTransferChannel(this)

        // Resource ic_transfer phải có trong dự án.
        val notification = NotificationCompat.Builder(
            this,
            "user_transfer"
        )
            .setSmallIcon(R.drawable.ic_transfer)
            .setContentTitle("Đang xuất ghi chú")
            .setContentText("Tệp sẽ được lưu khi hoàn tất")
            .setOngoing(true)
            .build()

        val type = if (Build.VERSION.SDK_INT >= 34) {
            ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
        } else {
            0
        }

        // Phải gọi rất sớm sau khi startForegroundService().
        ServiceCompat.startForeground(
            this,
            42,
            notification,
            type
        )

        // Chỉ là skeleton lifecycle.
        // Trạng thái nghiệp vụ cần persist riêng.
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        super.onDestroy()
    }
}
```

**Mã là skeleton về promotion, không phải một export service hoàn chỉnh.** Trong ứng dụng thật phải liên kết công việc với request ID/nguồn dữ liệu, dừng FGS khi xong, cung cấp thao tác hủy, xử lý lỗi/cancellation và lưu tiến độ bền vững. Không làm HTTP dài trước `startForeground`. Trên target 35+, còn phải đáp ứng time budget của type `dataSync`. Với thao tác **user-initiated data transfer** đáp ứng yêu cầu API, có thể dùng **JobScheduler user-initiated data transfer job** thay vì tự xây FGS.

### 10.3. “Có permission” nhưng vẫn không được bắt đầu camera/mic/location FGS

Ví dụ ứng dụng có `CAMERA` permission, user chỉ cấp quyền **while in use**. Khi app đã ở background:

- Kiểm tra `checkSelfPermission(CAMERA)==GRANTED` **không** tự chứng minh app có quyền **sử dụng camera tại thời điểm này**.
- Android 14+ có thể từ chối tạo FGS thuộc loại cần while-in-use ngay từ bước khởi chạy trong điều kiện không đủ quyền; các exemption khởi chạy FGS từ nền **không tự cấp** quyền while-in-use.
- Chỉ dùng những exemption cụ thể khi thật sự đáp ứng điều kiện documented; với một số use case location, `ACCESS_BACKGROUND_LOCATION` là prerequisite bổ sung có điều kiện.

Với **N2 sync notes**, không cần camera/microphone/location, nên càng không nên khai báo các type đó.

Nguồn: [FGS types](https://developer.android.com/develop/background-work/services/fgs/service-types), [FGS launch prerequisites](https://developer.android.com/develop/background-work/services/fgs/launch).

## 11. Android 15 / API 35: thời lượng `dataSync` và `mediaProcessing` có giới hạn

Các app target API 35+ trên Android 15+ chịu giới hạn **thời lượng chạy foreground khi app chạy nền** cho các FGS type:

- `dataSync`: tổng ngân sách thường **6 giờ trong mỗi khoảng 24 giờ** cho type đó trên **toàn ứng dụng**, không phải 6 giờ cho mỗi service instance.
- `mediaProcessing`: một ngân sách tương tự **độc lập** với `dataSync`.
- Khi hết quota, hệ thống gọi callback `Service.onTimeout(startId, fgsType)` (API 35), cho thời gian ngắn để ngừng service. Không dừng kịp có thể gây ANR/remote service exception.
- Nếu đã hết ngân sách mà cố start thêm FGS cùng type, có thể nhận `ForegroundServiceStartNotAllowedException`.
- Có cơ chế reset liên quan tương tác foreground của người dùng theo tài liệu nền tảng; không lập kế hoạch dựa trên “luôn reset sau đúng 24 giờ kể từ lần đầu” hoặc tự tính budget chỉ trong một service.

### 11.1. “Một service chạy 7 giờ” không phải trường hợp duy nhất

```text
App có 3 dataSync FGS khác nhau trong ngày:

  Export A   2 giờ
  Upload B   3 giờ
  Backup C   1 giờ
  ----------------
  Tổng dataSync FGS ≈ 6 giờ

Sau đó, start dataSync FGS mới có thể bị từ chối
nếu app đã dùng hết ngân sách áp dụng.
```

Không “chia” dữ liệu qua nhiều service để tự có thêm 6 giờ cho mỗi service. Mục đích là giới hạn nguồn lực **theo type của app**.

### 11.2. Callback khi hết thời gian

```kotlin
// Thêm vào Service được biên dịch với SDK 35+.
override fun onTimeout(
    startId: Int,
    fgsType: Int
) {
    // Lưu checkpoint/đánh dấu unfinished trước đó
    // bằng cơ chế dữ liệu bền vững; tại callback
    // chỉ có rất ít thời gian để dừng.
    stopSelf(startId)
}
```

**Không chờ tải hết phần còn lại trong callback**, không `Thread.sleep` và không dùng `runBlocking` dài. Trước khi timeout, service/repository nên định kỳ ghi tiến độ bền vững và có thể resume phần việc chưa xong bằng API hợp lệ. Callback `onTimeout(Int,Int)` cần compileSdk 35+ và chỉ có runtime API 35+; trên Android cũ không có callback để dựa vào như một cơ chế phục hồi.

### 11.3. Android 15: `BOOT_COMPLETED` không được bắt đầu nhiều FGS type

Với app target API 35+ trên Android 15+, `BOOT_COMPLETED` receiver **không được khởi chạy** các loại FGS sau theo tài liệu:

- `dataSync`
- `camera`
- `mediaPlayback`
- `phoneCall`
- `mediaProjection`
- `microphone` (hạn chế liên quan BOOT_COMPLETED đã áp dụng từ target Android 14)

Vì vậy sơ đồ **“thiết bị khởi động → receiver mở ngay FGS dataSync → gửi tất cả lệnh Room”** là sai với target mới. Receiver có thể lên lịch **WorkManager**/cơ chế phục hồi phù hợp, còn WorkManager tự thực hiện job khi điều kiện/thời gian cho phép.

### 11.4. `SYSTEM_ALERT_WINDOW` không còn là tấm vé chung

Android 15 với target 35+ thu hẹp ngoại lệ khởi chạy FGS từ background khi app giữ `SYSTEM_ALERT_WINDOW`: cần **overlay hiện hữu và thực sự visible** (hoặc đáp ứng ngoại lệ khác), không chỉ permission được grant. Notes Offline không có lý do để xin quyền vẽ trên ứng dụng khác nhằm tránh giới hạn sync.

Nguồn: [Android 15 targeting behavior changes](https://developer.android.com/about/versions/15/behavior-changes-15), [FGS timeout behavior](https://developer.android.com/develop/background-work/services/fgs/timeout).

## 12. Android 16 / API 36: Jobs không thoát quota nhờ chạy cùng FGS

Android 16 thay đổi quota cho job thường/expedited trong những trạng thái trước đây dễ bị hiểu sai. Tài liệu Android nêu các thay đổi áp dụng cho **ứng dụng chạy trên Android 16+**, kể cả khi target thấp hơn:

- Job bắt đầu khi app ở **top/visible state** nhưng tiếp tục sau khi app rời foreground vẫn phải tuân **runtime quota** theo chính sách mới.
- Job chạy **đồng thời với foreground service** cũng phải tuân runtime quota.
- App Standby Bucket ảnh hưởng đến ngân sách; ngay cả bucket active có thể bị giới hạn hợp lý.
- Công việc được tạo bằng **`JobScheduler`, `WorkManager` hoặc `DownloadManager`** đều có thể chịu ảnh hưởng.
- Với chuyển dữ liệu rõ ràng do người dùng yêu cầu, xem xét **user-initiated data transfer job** nếu đủ điều kiện, vì cơ chế đó có chính sách quota riêng.

### 12.1. Phản ví dụ về quota

```text
Lập luận sai:
  "Tôi đã bật một FGS có notification,
   nên mọi WorkManager job bắt đầu bên trong
   sẽ chạy không giới hạn."

Android 16:
  Có FGS vẫn không miễn runtime quotas
  của các JobScheduler-backed jobs.
```

Vì vậy N2 cần quy tắc retry/stop/recovery và đơn vị công việc có thể tiếp tục, thay vì dựa vào “FGS chống bị dừng”. Worker bị dừng vì quota không phải lỗi dữ liệu; giữ mutation trong Room và chờ điều kiện hợp lệ.

### 12.2. Ordered broadcast priority giữa các process

Android 16 còn thay đổi độ tin cậy của **thứ tự receiver** khi broadcast được gửi có priority: thứ tự giữa **nhiều process** không còn được bảo đảm theo priority như cách một số app cũ mong đợi. Priority được tôn trọng trong cùng process theo tài liệu, và có giới hạn giá trị priority.

**Không dùng ordered broadcast priority làm transaction protocol** giữa các process; thay bằng persistent queue/dependency/ACK thích hợp.

Nguồn: [Android 16 behavior changes for all apps](https://developer.android.com/about/versions/16/behavior-changes-all).

## 13. Android 17 / API 37: hardening âm thanh nền, không biến N2 thành media service

Android 17 bổ sung quy tắc cho **audio playback, audio focus và volume changes** ở background:

- Với ứng dụng chạy trên Android 17, thao tác âm thanh nền cần điều kiện vòng đời phù hợp, như Activity visible hoặc FGS **không phải type `shortService`** theo hướng dẫn.
- Với ứng dụng target API 37+, có thêm yêu cầu foreground service có **while-in-use (WIU) capability** khi chạy nền, trừ ngoại lệ âm thanh alarm cùng quyền exact alarm theo quy định.
- Yêu cầu không hợp lệ có thể làm các thao tác playback/volume **thất bại mà không ném exception**, còn audio focus trả `AUDIOFOCUS_REQUEST_FAILED`. Cần dùng logs `AudioHardening` và kết quả API để chẩn đoán.

### 13.1. Liên hệ với ứng dụng ghi chú

Nếu Notes Offline chỉ upload văn bản/ảnh, đây **không** phải lý do khai báo type `mediaPlayback`. Nếu ứng dụng **có tính năng phát bản ghi âm ghi chú** khi user mở chế độ nghe nền, phải thiết kế lifecycle audio và foreground service type đúng chức năng, theo quy tắc Android 17; không tái sử dụng `dataSync` service cho audio.

### 13.2. Không đoán “mới hơn” là cấm mọi công việc nền

Android 17 có những thay đổi **đặc thù theo hành vi**, chứ không phải quy tắc “Android 17 cấm WorkManager”. Các tác vụ nền phải xét đúng API mục đích và công bố trong tài liệu chính thức; giữ logic WorkManager/Room cho đồng bộ ghi chú, còn audio cần xử lý bằng contract audio/FGS riêng.

Nguồn: [Android 17 background audio hardening](https://developer.android.com/about/versions/17/changes/bg-audio).

## 14. Cây quyết định: công việc nào dùng API nào?

```mermaid
flowchart TD
    A[Tác vụ được yêu cầu] --> B{Chỉ liên quan màn hình hiện tại?}
    B -- Có --> C[Coroutine trong ViewModel/Repository]
    B -- Không --> D{Cần sống qua process death?}
    D -- Có --> E{Hành động chuyển dữ liệu rõ ràng do user yêu cầu?}
    E -- Có --> F{Đáp ứng điều kiện UIDT job?}
    F -- Có --> G[User-initiated data transfer job]
    F -- Không --> H{FGS được phép và phù hợp?}
    H -- Có --> I[FGS đúng type/permission + notification + checkpoint]
    H -- Không --> J[WorkManager có constraints/retry]
    E -- Không --> J
    D -- Không --> K[Structured coroutine theo owner có lifecycle]
    L[Broadcast vừa tới] --> M[Receiver xử lý cực ngắn]
    M --> N[Chỉ persist/schedule việc phù hợp]
    N --> J
```

### 14.1. Ma trận lựa chọn cho Notes Offline

| Việc | API chính | Vì sao |
| --- | --- | --- |
| Lưu note từ Compose | ViewModel coroutine + Room transaction | Trả kết quả local, không đợi network |
| Sync outbox khi có mạng | WorkManager + Room outbox | Bền vững, có network constraint |
| Nhận tín hiệu `BOOT_COMPLETED` thực sự cần thiết | Receiver thật ngắn rồi schedule | Không giữ receiver để tải file |
| Download user chủ động chọn, dung lượng lớn | Ưu tiên cơ chế user-initiated data transfer nếu hợp lệ; cân nhắc FGS đúng type | Hiển thị tiến độ, đáp ứng luật khởi chạy |
| Tải dữ liệu để render màn hình | Lifecycle-aware coroutine | Không cần persistent work nếu màn đóng |
| Phát âm thanh ghi chú khi user muốn nghe nền | Media playback APIs/service đúng loại | Không dùng dataSync để phát audio |
| Báo kết quả sync cho user khi app nền | Notification phù hợp quyền | Không tự gọi `startActivity` |
| Công việc ngắn, cần gấp khi app foreground | WorkManager expedited nếu phù hợp và có quota | Không giả định chạy ngay tuyệt đối |
| Dọn dữ liệu định kỳ, có thể hoãn | WorkManager periodic work nếu đáp ứng yêu cầu | Không dùng FGS thường trực |

### 14.2. Thời gian chạy “ngắn” không tự đủ điều kiện FGS

Một việc chỉ mất hai giây vẫn có thể bị từ chối `startForegroundService` nếu bắt đầu từ trạng thái background **không có exemption**. Ngược lại, một việc dài có thể phù hợp WorkManager + checkpoint theo từng lượt hơn là một FGS vô hạn.

### 14.3. Receiver là tín hiệu, không phải hàng đợi

Một broadcast chỉ là dấu hiệu “có thể đã xảy ra điều gì đó”. Sau process death/battery restrictions, bạn **không được giả định broadcast sẽ chắc chắn đến đúng một lần** hoặc đúng thời điểm. Hàng đợi trong Room/JobScheduler là nơi quyết định còn việc gì chưa xong.

## 15. Kiến trúc bền vững: phát sự kiện, lưu Room, WorkManager xử lý

```mermaid
flowchart LR
    UI[Compose: thao tác user] --> VM[ViewModel]
    VM --> REP[Repository]
    REP --> TX[Room transaction note + outbox]
    TX --> DB[(Room outbox)]
    REP --> W[WorkManager enqueue]
    BOOT[Receiver hợp lệ] --> WA[Schedule/reconcile ngắn]
    WA --> W
    W --> WORKER[CoroutineWorker]
    WORKER --> CLAIM[Room query + claim]
    CLAIM --> NET[API]
    NET --> ACK{ACK / transient / conflict}
    ACK -- ACK --> DB
    ACK -- defer --> DB
    ACK -- conflict --> DB
    DB --> FLOW[Flow / StateFlow]
    FLOW --> UI
```

Đối với mutation `UPDATE(A,N01)`:

1. User lưu → **Room commit** ghi bản note mới và outbox `mutationId`.
2. Repository enqueue WorkRequest **sau commit**.
3. Khi network constraint thỏa, Worker thức dậy và **đọc lại Room**, không tin rằng payload còn ở ViewModel.
4. Worker claim đúng mutation có `sequence = lastAckedSequence + 1`.
5. Gửi API đúng account, dùng cùng payload/mutation ID khi retry **nếu server có replay contract**.
6. Khi server xác nhận, Room commit ACK; nếu timeout chưa rõ, giữ `UNCERTAIN` hoặc đối soát.
7. Nếu Worker bị stop vì quota/constraints, hàng đợi còn nguyên và có đường tiếp tục.
8. Compose quan sát Room, chỉ báo “Đã đồng bộ” khi không còn mutation liên quan chưa ACK.

**Lưu ý:** WorkManager bền vững cho việc scheduling, **không** tự giải quyết exactly-once remote side effect, conflict giữa thiết bị hoặc thứ tự mutation cùng note. Đó là trách nhiệm repository/Room và hợp đồng server.


## 16. Room outbox: nguồn công việc sống lâu hơn Service và Receiver

Một Service có thể bị dừng, receiver kết thúc rất nhanh, Worker có thể bị cancel. Để không mất ghi chú, ta lưu ý định người dùng **trong Room** trước khi kích hoạt công việc nền.

### 16.1. Entity ghi chú

```kotlin
import androidx.room.Entity

@Entity(
    tableName = "local_notes",
    primaryKeys = ["accountId", "noteId"]
)
data class LocalNoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val dirty: Boolean,
    val deletedLocally: Boolean
)
```

Trong ứng dụng nhiều tài khoản, `(A,N01)` và `(B,N01)` là **hai ghi chú khác nhau**. Đừng chỉ dùng `noteId` để cập nhật hoặc xóa, vì một lỗi background task có thể gây sai phạm vi dữ liệu.

### 16.2. Queue head

```kotlin
@Entity(
    tableName = "note_queue_heads",
    primaryKeys = ["accountId", "noteId"]
)
data class QueueHeadEntity(
    val accountId: String,
    val noteId: String,
    val lastAllocatedSequence: Long,
    val lastAckedSequence: Long,
    val serverRevision: Long?,
    val remoteId: String?
)
```

Sequence dùng để chặn một `DELETE seq 3` vượt `CREATE seq 1` hoặc `UPDATE seq 2` chưa ACK.

### 16.3. Outbox mutation bền vững

```kotlin
import androidx.room.Index

@Entity(
    tableName = "note_outbox",
    primaryKeys = [
        "accountId", "noteId", "sequence"
    ],
    indices = [
        Index(value = ["mutationId"], unique = true),
        Index(value = ["accountId", "state", "notBeforeMillis"])
    ]
)
data class NoteMutationEntity(
    val accountId: String,
    val noteId: String,
    val sequence: Long,
    val mutationId: String,
    val kind: String,
    val payloadJson: String,
    val createdAtMillis: Long,
    val state: String = "PENDING",
    val attempts: Int = 0,
    val notBeforeMillis: Long = 0L,
    val leaseId: String? = null,
    val leaseUntilMillis: Long = 0L
)
```

**Các thuộc tính không đổi:** `accountId`, `noteId`, `sequence`, `mutationId` và `payloadJson` không được tự thay khi Worker retry. Một request timeout không chứng minh server chưa commit; phát lại cùng mutation ID chỉ an toàn **nếu server thực sự hỗ trợ idempotency hoặc quy trình đối soát**.

### 16.4. RoomDatabase

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        LocalNoteEntity::class,
        QueueHeadEntity::class,
        NoteMutationEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun notes(): LocalNoteDao
    abstract fun queueHeads(): QueueHeadDao
    abstract fun mutations(): NoteMutationDao
}
```

`version=1` là schema mới để minh họa. Sản phẩm thật cần **migration** và kiểm thử trên database cũ; không dùng destructive migration để vô tình xóa lệnh chờ khi nâng phiên bản Android/targetSdk.

## 17. DAO: chọn lệnh có thứ tự và đã đến hạn

### 17.1. DAO cho ghi chú

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface LocalNoteDao {
    @Query(
        "SELECT * FROM local_notes " +
        "WHERE accountId=:accountId AND noteId=:noteId LIMIT 1"
    )
    suspend fun find(
        accountId: String, noteId: String
    ): LocalNoteEntity?

    @Upsert
    suspend fun upsert(note: LocalNoteEntity)

    @Query(
        "SELECT * FROM local_notes " +
        "WHERE accountId=:accountId " +
        "AND deletedLocally=0 ORDER BY noteId"
    )
    fun observeVisible(
        accountId: String
    ): Flow<List<LocalNoteEntity>>

    @Query(
        "UPDATE local_notes SET dirty=0 " +
        "WHERE accountId=:accountId AND noteId=:noteId"
    )
    suspend fun markClean(
        accountId: String, noteId: String
    ): Int
}
```

### 17.2. DAO cho head

```kotlin
@Dao
interface QueueHeadDao {
    @Query(
        "SELECT * FROM note_queue_heads " +
        "WHERE accountId=:accountId AND noteId=:noteId LIMIT 1"
    )
    suspend fun find(
        accountId: String, noteId: String
    ): QueueHeadEntity?

    @Upsert
    suspend fun upsert(head: QueueHeadEntity)
}
```

### 17.3. DAO cho mutation

```kotlin
import androidx.room.Insert

@Dao
interface NoteMutationDao {
    @Insert
    suspend fun insert(mutation: NoteMutationEntity)

    @Query(
        """
        SELECT m.* FROM note_outbox m
        INNER JOIN note_queue_heads h
          ON h.accountId=m.accountId AND h.noteId=m.noteId
        WHERE m.accountId=:accountId
          AND m.sequence=h.lastAckedSequence + 1
          AND m.state='PENDING'
          AND m.notBeforeMillis<=:nowMillis
        ORDER BY m.createdAtMillis,m.noteId
        LIMIT 1
        """
    )
    suspend fun nextEligible(
        accountId: String,
        nowMillis: Long
    ): NoteMutationEntity?

    @Query(
        "SELECT * FROM note_outbox " +
        "WHERE accountId=:accountId AND noteId=:noteId " +
        "AND sequence=:sequence LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String,
        sequence: Long
    ): NoteMutationEntity?

    @Query(
        "DELETE FROM note_outbox WHERE " +
        "accountId=:accountId AND noteId=:noteId " +
        "AND sequence=:sequence"
    )
    suspend fun deleteExact(
        accountId: String,
        noteId: String,
        sequence: Long
    ): Int

    @Query(
        "SELECT COUNT(*) FROM note_outbox " +
        "WHERE accountId=:accountId"
    )
    fun observeOutstandingCount(
        accountId: String
    ): Flow<Int>
}
```

**Quan trọng:** `nextEligible` trả `null` **không đồng nghĩa queue rỗng**. Có thể còn row `PENDING` với `notBeforeMillis` trong tương lai, row `IN_FLIGHT` cần recovery hoặc `CONFLICT/UNCERTAIN` cần can thiệp. Scheduler cần bảo đảm các lệnh bị defer không nằm quên mãi.

## 18. Repository lưu trước, schedule sau

### 18.1. Nguyên tắc transaction

Hai coroutine có thể cùng chỉnh N01. Nếu mỗi coroutine tự đọc sequence rồi tăng ở ngoài transaction, cả hai có thể dùng cùng sequence. Phải đặt thao tác note + head + outbox trong một `RoomDatabase.withTransaction`.

```kotlin
import androidx.room.withTransaction
import java.util.UUID

interface AccountSession {
    suspend fun requireAccountId(): String
}

interface NotePayloadEncoder {
    fun update(title: String, body: String): String
}

interface SyncScheduler {
    fun requestSync(accountId: String)
}

class NotesRepository(
    private val db: NotesDatabase,
    private val session: AccountSession,
    private val encoder: NotePayloadEncoder,
    private val scheduler: SyncScheduler,
    private val nowMillis: () -> Long =
        { System.currentTimeMillis() },
    private val nextId: () -> String =
        { UUID.randomUUID().toString() }
) {
    suspend fun updateNote(
        noteId: String,
        title: String,
        body: String
    ): String {
        require(noteId.isNotBlank())
        val owner = session.requireAccountId()
        val mutationId = nextId()
        val payload = encoder.update(title, body)
        val now = nowMillis()

        db.withTransaction {
            val note = db.notes().find(owner, noteId)
                ?: error("Note không tồn tại")
            check(!note.deletedLocally)
            check(note.localRevision < Long.MAX_VALUE)

            val head = db.queueHeads().find(owner, noteId)
                ?: QueueHeadEntity(
                    owner, noteId,
                    lastAllocatedSequence = 0L,
                    lastAckedSequence = 0L,
                    serverRevision = null,
                    remoteId = null
                )
            check(head.lastAllocatedSequence < Long.MAX_VALUE)

            val sequence =
                head.lastAllocatedSequence + 1L

            db.notes().upsert(
                note.copy(
                    title = title,
                    body = body,
                    localRevision = note.localRevision + 1,
                    dirty = true
                )
            )

            db.queueHeads().upsert(
                head.copy(
                    lastAllocatedSequence = sequence
                )
            )

            db.mutations().insert(
                NoteMutationEntity(
                    accountId = owner,
                    noteId = noteId,
                    sequence = sequence,
                    mutationId = mutationId,
                    kind = "UPDATE",
                    payloadJson = payload,
                    createdAtMillis = now
                )
            )
        }

        // Sau COMMIT mới đánh thức WorkManager.
        scheduler.requestSync(owner)
        return mutationId
    }
}
```

**Bảo đảm:** Nếu insert mutation thất bại thì transaction rollback note/head, không có trường hợp “UI lưu note rồi không còn cách gửi lên server” do transaction này. Nhưng nếu process bị kill **sau Room COMMIT và trước khi gọi scheduler**, outbox vẫn còn; phải có **đường quét/reconciliation** sau khi app khởi động/đăng nhập hoặc một scheduler bền vững thích hợp.

### 18.2. Thứ tự event UI và transaction khác nhau

`withTransaction` giúp sequence không trùng và lệnh không mất. Tuy nhiên, nếu hai sự kiện “Lưu” được gửi từ **hai coroutine không điều phối**, thứ tự *commit* không chắc trùng thứ tự user nhấn. Nếu sản phẩm cần giữ thứ tự ý định, phải tuần tự hóa event hoặc gắn revision được kiểm soát từ state holder, không dựa vào thời gian `launch`.

## 19. WorkManager với network constraint và work riêng theo account

### 19.1. One-time work xử lý các lệnh chờ

```kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

class WorkManagerSyncScheduler(
    private val workManager: WorkManager
) : SyncScheduler {

    override fun requestSync(accountId: String) {
        val request =
            OneTimeWorkRequestBuilder<NotesSyncWorker>()
                .setInputData(
                    workDataOf("accountId" to accountId)
                )
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(
                            NetworkType.CONNECTED
                        )
                        .build()
                )
                .setBackoffCriteria(
                    BackoffPolicy.EXPONENTIAL,
                    30L,
                    TimeUnit.SECONDS
                )
                .build()

        workManager.enqueueUniqueWork(
            "notes-sync-" + accountId,
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

`accountId` trong `InputData` **chỉ dùng định tuyến**, không cấp quyền. Worker phải tự lấy credential được xác minh đúng account. Không đưa access token hoặc toàn bộ payload ghi chú vào InputData hay tên work.

### 19.2. Những điều WorkManager bảo đảm và không bảo đảm

| Có thể tin WorkManager làm | Không được suy |
| --- | --- |
| Giữ trạng thái WorkRequest bền qua nhiều trường hợp app thoát/process restart | Chắc chắn chạy ngay khi mạng về |
| Áp constraints và scheduling theo hệ thống | `CONNECTED` nghĩa API luôn reachable |
| Retry WorkRequest theo backoff khi `Result.retry()` | Retry của mutation là exactly-once server |
| Theo dõi WorkInfo và stop reason | WorkInfo SUCCEEDED = mọi note trên server đã đúng |
| Unique work theo policy | `KEEP` tự loại mọi race khi công việc gần kết thúc |
| Có expedited jobs theo quota | Expedited được phép chạy không giới hạn |

### 19.3. Cửa sổ race của `KEEP`

Một trường hợp khó:

```text
Worker đã kiểm tra Room: chưa có lệnh ready
        ↓
Người dùng enqueue mutation mới
        ↓
enqueueUniqueWork(KEEP): work cũ vẫn RUNNING
        ↓
Yêu cầu mới không được thêm
        ↓
Work cũ kết thúc success
        ↓
Mutation mới có thể tồn tại mà không có wake-up
```

Cần **cơ chế liveness**: quét queue định kỳ khi phù hợp, đánh thức khi app khởi động/đăng nhập, tín hiệu bền vững hoặc giao thức scheduler state có thể kiểm chứng. Không dùng `KEEP` như database trigger đảm bảo mọi insert Room lập tức thành một WorkRequest mới.

## 20. Claim và lease: Worker không gửi cùng mutation hai lần cùng lúc theo trạng thái local

### 20.1. SQL claim có điều kiện

Thêm vào `NoteMutationDao`:

```kotlin
@Query(
    """
    UPDATE note_outbox
    SET state='IN_FLIGHT',
        leaseId=:leaseId,
        leaseUntilMillis=:leaseUntilMillis,
        attempts=attempts+1
    WHERE accountId=:accountId
      AND noteId=:noteId
      AND sequence=:sequence
      AND state='PENDING'
      AND notBeforeMillis<=:nowMillis
    """
)
suspend fun tryClaim(
    accountId: String,
    noteId: String,
    sequence: Long,
    leaseId: String,
    leaseUntilMillis: Long,
    nowMillis: Long
): Int
```

`tryClaim() == 1` nghĩa một row PENDING đã đổi sang IN_FLIGHT; `0` nghĩa không được claim, **không** gửi HTTP.

### 20.2. Chọn và claim trong transaction

```kotlin
data class ClaimedMutation(
    val mutation: NoteMutationEntity,
    val leaseId: String
)

suspend fun claimNext(
    db: NotesDatabase,
    accountId: String,
    nowMillis: Long,
    newLeaseId: () -> String =
        { UUID.randomUUID().toString() }
): ClaimedMutation? =
    db.withTransaction {
        val dao = db.mutations()
        val next = dao.nextEligible(
            accountId,
            nowMillis
        ) ?: return@withTransaction null

        val lease = newLeaseId()
        val rowsChanged = dao.tryClaim(
            accountId = next.accountId,
            noteId = next.noteId,
            sequence = next.sequence,
            leaseId = lease,
            leaseUntilMillis = nowMillis + 60_000L,
            nowMillis = nowMillis
        )

        if (rowsChanged == 1) {
            ClaimedMutation(next, lease)
        } else {
            null
        }
    }
```

**Giới hạn:** Lease 60 giây chỉ là ví dụ. Nếu request kéo dài hơn lease, Worker cũ và mới vẫn có thể gửi cùng mutation lên server. Transaction/lease là **local concurrency guard**, không có nghĩa exactly-once side effect; server cần idempotency hoặc đối soát.

### 20.3. Quarantine lease khi bị stop

Thêm vào DAO:

```kotlin
@Query(
    """
    UPDATE note_outbox
    SET state='UNCERTAIN',
        leaseId=NULL,
        leaseUntilMillis=0
    WHERE accountId=:accountId
      AND state='IN_FLIGHT'
      AND leaseUntilMillis<=:nowMillis
    """
)
suspend fun quarantineExpiredClaims(
    accountId: String,
    nowMillis: Long
): Int
```

Trạng thái `UNCERTAIN` nghĩa client **không có bằng chứng** server đã commit hay chưa. Nếu server hỗ trợ idempotency trong phạm vi/thời hạn hợp lệ, có thể đánh giá replay **cùng `mutationId` và payload**. Nếu không, phải đối soát hoặc xử lý riêng; không mặc định trả PENDING để retry mù.

## 21. Định nghĩa kết quả API và ACK bền vững

### 21.1. Transport contract

```kotlin
sealed interface MutationOutcome {
    data class Ack(
        val mutationId: String,
        val serverRevision: Long?,
        val remoteId: String?
    ) : MutationOutcome

    data class SafeToRetryLater(
        val notBeforeMillis: Long
    ) : MutationOutcome

    data object NeedsAuthentication : MutationOutcome
    data object Conflict : MutationOutcome
    data object UnknownOutcome : MutationOutcome
}

interface NoteMutationTransport {
    suspend fun send(
        mutation: NoteMutationEntity,
        remoteId: String?,
        expectedRevision: Long?
    ): MutationOutcome
}
```

**Hợp đồng then chốt:** `SafeToRetryLater` chỉ được trả nếu tầng transport/server contract chứng minh **phát lại cùng mutation là an toàn**. HTTP timeout trên POST/UPDATE có thể có remote side effect mà client chưa biết; lúc đó nếu không có idempotency hoặc truy vấn kết quả, dùng `UnknownOutcome`, không chỉ “IOException ⇒ retry”.

### 21.2. ACK transaction

```kotlin
suspend fun acknowledge(
    db: NotesDatabase,
    claimed: ClaimedMutation,
    ack: MutationOutcome.Ack
): Boolean =
    db.withTransaction {
        val m = claimed.mutation
        val stored = db.mutations().find(
            m.accountId,
            m.noteId,
            m.sequence
        ) ?: return@withTransaction false

        val head = db.queueHeads().find(
            m.accountId,
            m.noteId
        ) ?: error("Thiếu queue head")

        if (
            stored.state != "IN_FLIGHT" ||
            stored.leaseId != claimed.leaseId ||
            stored.mutationId != ack.mutationId ||
            m.sequence != head.lastAckedSequence + 1
        ) {
            return@withTransaction false
        }

        db.queueHeads().upsert(
            head.copy(
                lastAckedSequence = m.sequence,
                serverRevision = ack.serverRevision
                    ?: head.serverRevision,
                remoteId = ack.remoteId ?: head.remoteId
            )
        )

        check(
            db.mutations().deleteExact(
                m.accountId,
                m.noteId,
                m.sequence
            ) == 1
        )

        if (head.lastAllocatedSequence == m.sequence) {
            db.notes().markClean(
                m.accountId,
                m.noteId
            )
        }

        true
    }
```

**Ví dụ minh họa giả định ACK đã được transport xác thực đúng account/note và đã commit trên server.** Trong code production, nên xác minh identity, endpoint, signature/response context và revision server trước khi gọi `acknowledge`; không tin một chuỗi `mutationId` do dữ liệu không đáng tin tự cung cấp.

### 21.3. Không đánh dấu note đã sync do một ACK cũ

```text
N01:
  seq 1 CREATE  ACK
  seq 2 UPDATE  IN_FLIGHT
  seq 3 UPDATE  PENDING (bản chỉnh sửa mới)

ACK seq 2 về:
  lastAckedSequence = 2
  lastAllocatedSequence = 3
  note.dirty vẫn true
```

Đừng ghi đè body local seq3 bằng response của seq2, và đừng báo “Đã đồng bộ” trong UI vì một HTTP request vừa trả `200`.

## 22. CoroutineWorker: xử lý trong ngân sách có thể tiếp tục

### 22.1. Engine làm nghiệp vụ, Worker làm điều phối

```kotlin
sealed interface SyncPassOutcome {
    data object NoReadyItems : SyncPassOutcome
    data object BudgetExhausted : SyncPassOutcome
    data object NeedsUserAction : SyncPassOutcome
    data object RetryWholeWork : SyncPassOutcome
}

interface SyncEngine {
    suspend fun flush(
        accountId: String,
        commandBudget: Int
    ): SyncPassOutcome
}
```

`flush` cần:

1. Kiểm tra account/credential có quyền.
2. Đối soát các row `UNCERTAIN`/lease hết hạn theo policy.
3. Claim lệnh đủ điều kiện trong Room.
4. Gửi API qua `suspend`, **ngoài Room transaction**.
5. Commit ACK/`notBeforeMillis`/`CONFLICT`/`NEEDS_AUTH` bằng update có lease token.
6. Nếu N01 phải defer, tiếp tục lệnh N02 độc lập khi phù hợp.
7. Có giới hạn `commandBudget`/thời gian, không `while(true)` vô hạn.
8. Bảo đảm lệnh còn defer có **đường đánh thức phù hợp trong tương lai**.

### 22.2. Worker code

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class NotesSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val engine: SyncEngine
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val accountId =
            inputData.getString("accountId")
                ?: return Result.failure()

        return when (
            engine.flush(
                accountId = accountId,
                commandBudget = 20
            )
        ) {
            SyncPassOutcome.NoReadyItems,
            SyncPassOutcome.BudgetExhausted,
            SyncPassOutcome.NeedsUserAction ->
                Result.success()

            SyncPassOutcome.RetryWholeWork ->
                Result.retry()
        }
    }
}
```

**Quan trọng khi triển khai:** Đây là skeleton trình bày mapping `SyncPassOutcome → Result`. `NotesSyncWorker` có dependency `engine` nên phải có **custom WorkerFactory/HiltWorkerFactory** đăng ký với WorkManager; mặc định WorkManager **không** tự tạo Worker có constructor 3 tham số. Và `Result.success()` ở `NeedsUserAction` không có nghĩa note đã sync: outbox có thể còn `CONFLICT/NEEDS_AUTH`.

**Không** để một Worker `runAttemptCount` lớn tự xóa mọi outbox khi hết ngân sách. Số lần chạy lại WorkRequest khác với `attempts` của một mutation.

### 22.3. Không dùng `GlobalScope` hay `Thread.sleep`

```kotlin
// PHẢN VÍ DỤ:
override suspend fun doWork(): Result {
    GlobalScope.launch {
        transport.uploadAll()
    }
    return Result.success() // HTTP vẫn chạy ngoài WorkManager.
}
```

Một `CoroutineWorker` nên đợi các `suspend` calls phù hợp, propagate `CancellationException` và lưu trạng thái trước khi trả Result. Nếu hệ thống stop Worker lúc đang gửi mutation, request **có thể đã commit remote** dù coroutine bị cancel. Để outbox ở trạng thái có thể đối soát thay vì tự coi rollback.

### 22.4. Expedited work không có nghĩa chạy ngay tuyệt đối

```kotlin
import androidx.work.OutOfQuotaPolicy

val request =
    OneTimeWorkRequestBuilder<NotesSyncWorker>()
        .setExpedited(
            OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST
        )
        .build()
```

Khi không đủ quota, policy trên cho phép downgrade thành **non-expedited**. Nếu chọn `DROP_WORK_REQUEST`, có thể bị hủy request khi thiếu quota — không nên dùng khi đó là **đường đánh thức duy nhất** của mutation bền vững.

Với WorkManager expedited trên những API cũ, phải đáp ứng các yêu cầu foreground info/notification của thư viện và thiết bị; kiểm tra tài liệu phiên bản `androidx.work` thực tế. Không cố chuyển mọi công việc nền thành expedited để “lấy ưu tiên”.

### 22.5. Giới hạn job trên Android 16 ảnh hưởng Worker này ra sao?

Nếu Android 16 stop Worker vì quota:

- `doWork` có thể không hoàn thành một pass.
- `WorkInfo.stopReason` (nếu API/library hỗ trợ) giúp chẩn đoán nguyên nhân.
- Mutation PENDING còn trong Room; mutation IN_FLIGHT cần recovery.
- App không tự start FGS để cố vô hiệu hóa quota của WorkManager: tài liệu Android 16 nêu jobs chạy đồng thời với FGS **vẫn phải chịu quota**.
- Scheduler cần có lộ trình tiếp tục khi quota/tài nguyên cho phép; **không dựa vào số giờ cố định** trừ khi OS cho biết rõ.

## 23. BroadcastReceiver: onReceive ngắn, schedule công việc bền

### 23.1. Receiver hợp lệ chỉ làm công việc rất ngắn

Một receiver không phải thread worker lâu dài. `BroadcastReceiver.onReceive()` thông thường chạy trên main thread và có **thời hạn ngắn**; nhiều tài liệu khuyên thực hiện trong khoảng dưới 10 giây. `goAsync()` có thể rời main thread **nhưng không tự nâng thời gian sống của broadcast thành vô hạn**; `PendingResult.finish()` phải được gọi kịp.

### 23.2. Ví dụ dùng sự kiện app-specific để kiểm tra queue

```kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

class ResumeNotesSyncReceiver : BroadcastReceiver() {

    override fun onReceive(
        context: Context,
        intent: Intent
    ) {
        if (
            intent.action != Intent.ACTION_MY_PACKAGE_REPLACED
        ) {
            return
        }

        // Với mô hình app đơn tài khoản đang active,
        // việc quét queue/credential thực hiện trong Worker.
        val work = OneTimeWorkRequestBuilder<
            ReconcilePendingNotesWorker
        >()
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(
                        NetworkType.CONNECTED
                    )
                    .build()
            )
            .build()

        WorkManager.getInstance(context)
            .enqueueUniqueWork(
                "reconcile-notes",
                ExistingWorkPolicy.KEEP,
                work
            )

        // Không query Room hàng nghìn row, không gọi API.
    }
}
```

**Thiết kế:** Receiver này chỉ là **một nguồn trigger bổ sung** khi app được cập nhật. `ReconcilePendingNotesWorker` phải tồn tại, có WorkerFactory/DI nếu cần, và tự kiểm tra account/session/outbox; không đoán token từ màn hiện tại. WorkManager có cơ chế quản lý công việc đã schedule của nó; **không cần thêm receiver BOOT_COMPLETED chỉ để phục hồi các WorkRequests mà WorkManager vốn đã quản lý**.

### 23.3. Manifest cho app-targeted broadcast

```xml
<receiver
    android:name=".ResumeNotesSyncReceiver"
    android:exported="false">
    <intent-filter>
        <action
            android:name="android.intent.action.MY_PACKAGE_REPLACED" />
    </intent-filter>
</receiver>
```

`ACTION_MY_PACKAGE_REPLACED` là một ví dụ app-targeted. `android:exported="false"` giúp hạn chế ứng dụng ngoài gửi intent đến receiver. Vẫn cần kiểm tra `intent.action` ở code và tránh xử lý dữ liệu cá nhân trực tiếp từ extras.

### 23.4. Nếu thật sự cần BOOT_COMPLETED

```xml
<uses-permission
    android:name="android.permission.RECEIVE_BOOT_COMPLETED" />

<receiver
    android:name=".BootRecoveryReceiver"
    android:exported="false">
    <intent-filter>
        <action
            android:name="android.intent.action.BOOT_COMPLETED" />
    </intent-filter>
</receiver>
```

Receiver nên chỉ schedule một job/reconciliation phù hợp, **không** start `dataSync` FGS trên target Android 15+ khi bị cấm. Với locked boot, phải cân nhắc device-protected vs credential-protected storage; đừng đọc Room chứa token/note trong credential-encrypted storage trước unlock.

### 23.5. `goAsync()` không phải giấy phép upload file 20 phút

```kotlin
// PHẢN VÍ DỤ:
override fun onReceive(
    context: Context,
    intent: Intent
) {
    val pending = goAsync()
    // Bắt đầu HTTP tải vài trăm MB...
    // "Tôi sẽ finish() sau 20 phút."
}
```

Dù dùng thread/coroutine khác, thời gian budget broadcast vẫn có giới hạn ngắn. Không mở service vô hạn từ receiver để giữ process; schedule work/UIDT/FGS **nếu đủ điều kiện thực sự**.

## 24. Khi nào dùng `BOOT_COMPLETED` và khi nào không?

### 24.1. `BOOT_COMPLETED` được nhận không đồng nghĩa phải có việc ngay

Một broadcast xảy ra khi máy khởi động không chứng minh:

- Có tài khoản đăng nhập hợp lệ;
- User đã unlock credential storage;
- Có mutation pending thật sự;
- Network đã kết nối hoặc backend reachable;
- Có quyền khởi chạy FGS dataSync;
- App được phép vượt Doze/job quotas.

### 24.2. Recovery phù hợp cho Notes Offline

Với Room outbox + WorkManager:

1. WorkManager tự xử lý phần lớn khía cạnh persistence/rescheduling của WorkRequests.
2. Khi app được mở lại, repository có thể yêu cầu **reconcile** những mutation còn trong Room.
3. Với một số thay đổi hệ thống/app update, app có thể cung cấp receiver trigger **rất ngắn** nếu có lý do cụ thể.
4. Nếu lên lịch trùng, unique work giúp giảm trùng WorkRequest, nhưng **Room claim + idempotency** vẫn quyết định an toàn.
5. Khi user force-stop app, hệ thống có những giới hạn riêng: không hứa broadcast/job sẽ đánh thức ngay trước khi người dùng mở app lại.

### 24.3. Android 15 bắt đầu `dataSync` FGS từ boot

```mermaid
flowchart TD
    A[BOOT_COMPLETED đến] --> B{Receiver có việc cần phục hồi?}
    B -- Không --> C[Return ngay]
    B -- Có --> D[Schedule WorkManager / reconcile]
    D --> E[Worker chờ constraints và quota]
    E --> F[Room: lấy mutation đủ điều kiện]
    F --> G[API + ACK/Retry]
    A -. Không làm trên target 35+ .-> H[Start dataSync ForegroundService ngay]
```

**Không** tự viết `startForegroundService(dataSync)` trong boot receiver để “thử rồi catch exception”; thay bằng API phù hợp ngay từ thiết kế.

## 25. Quản lý timeout foreground service đúng quy tắc

### 25.1. Ba loại thời hạn đừng đánh đồng

| Loại thời hạn | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Promotion deadline | Vài giây sau `startForegroundService()` | Service phải gọi `startForeground` kịp |
| FGS runtime budget | Android 15 `dataSync`/`mediaProcessing`; `shortService` có giới hạn riêng | Hết hạn phải dừng, có thể bị từ chối lần sau |
| Broadcast execution time | `onReceive`/`goAsync` thời gian ngắn | Receiver không được giữ lâu như job |
| Job runtime/quota | WorkManager/JobScheduler theo OS và standby state | Hệ thống có thể defer/stop job |

Vì cùng gọi là “timeout”, dễ nhầm lỗi. Stack trace `ForegroundServiceDidNotStartInTimeException` khác với `onTimeout` sau nhiều giờ FGS chạy, và khác với `WorkInfo.stopReason` quota của JobScheduler.

### 25.2. `shortService` không thay thế một sync service dài

`shortService` là type chuyên cho việc ngắn với giới hạn nghiêm hơn (khoảng vài phút theo tài liệu), không phải “type nhẹ” dùng để tránh khai báo `dataSync`. Nếu công việc kéo dài hoặc cần resume, dùng API đúng mục đích và persist tiến độ. Không đổi FGS type chỉ để vượt ngân sách time budget.

### 25.3. Khi nhận `onTimeout`

- Dừng foreground service trong thời gian rất ngắn mà hệ thống cho phép;
- Hủy/đánh dấu công việc local phù hợp;
- Giữ checkpoint/progress/outbox để lần sau có thể tiếp tục;
- Không đưa callback vào vòng retry FGS liên tục khi ngân sách đã cạn;
- Không dùng `onTimeout` làm lần đầu tiên lưu toàn bộ dữ liệu vì có thể quá trễ.

### 25.4. Thời gian chạy quá lâu trước khi user rời màn

Ngay cả khi service được khởi chạy hợp lệ từ một thao tác rõ ràng của user, sau khi user rời app Android vẫn quản lý quota/time budget. Không suy rằng “đã start lúc foreground” nghĩa service được chạy không giới hạn mãi mãi.

## 26. Quyền khởi chạy vs quyền sử dụng tài nguyên

| Tình huống | Có thể khởi chạy? | Có thể dùng tài nguyên? |
| --- | --- | --- |
| User nhấn nút xuất ghi chú khi Activity visible | Có thể theo loại API và cấu hình | Nếu đúng FGS type/permission và quota |
| Receiver nhận tín hiệu khi app background Android 12 target 31+ | FGS thường bị chặn, trừ exemption | Còn phụ thuộc từng type |
| Receiver BOOT_COMPLETED Android 15 target 35+, yêu cầu dataSync FGS | **Bị cấm** | Không nên đến bước sử dụng |
| Camera FGS Android 14 target 34+, while-in-use permission không active | Có thể ném `SecurityException` khi tạo | Không được suy được dùng camera |
| WorkManager không có mạng theo constraint | Defer job | Không gửi HTTP |
| User từ chối `POST_NOTIFICATIONS` Android 13 | Không tự mặc định cấm tất cả FGS | Notification visibility bị ảnh hưởng theo nền tảng |
| App Android 16 có FGS và chạy một JobScheduler job | Job có thể chạy tùy scheduler | Vẫn bị runtime quotas |
| App Android 17 phát audio từ background nhưng thiếu lifecycle/FGS phù hợp | Có thể có service hợp lệ cho việc khác | Audio API có thể từ chối/silent failure |

**Không “lách” bằng cách** start FGS khi app visible, rồi nhét mọi công việc nền không liên quan vào đó. Type, quyền, policy và thời hạn phải đúng với **từng công việc**.

## 27. Lỗi và exception phổ biến: đọc nguyên nhân trước khi retry

### 27.1. Bảng triệu chứng

| Triệu chứng | Khả năng | Cách kiểm tra đầu tiên |
| --- | --- | --- |
| `IllegalStateException` khi `startService` ở background | Android 8+ background service limit | OS API, target, trạng thái app, stack trace |
| `ForegroundServiceStartNotAllowedException` | FGS launch từ nền hoặc quota FGS không phù hợp | Trạng thái app, exemption, type, ngân sách |
| `ForegroundServiceDidNotStartInTimeException` | Đã yêu cầu start FGS nhưng không promote kịp | Thời gian đến `ServiceCompat.startForeground` |
| `SecurityException` khi promote FGS | Thiếu type-specific permission/runtime prerequisite | Manifest, runtime grants, while-in-use |
| `MissingForegroundServiceTypeException` | Type FGS không được khai báo/đúng quy định | `android:foregroundServiceType` và target |
| `ANR` khi receiver xử lý HTTP | `onReceive`/`goAsync` quá lâu | Trace, block main thread, PendingResult.finish |
| WorkManager không chạy ngay | Constraints/quota/Doze/standby bucket | `WorkInfo`, stop reason, JobScheduler logs |
| Worker chạy rồi dừng sau một thời gian | Runtime budget/job quota hoặc cancellation | Stop reason, checkpoint, device state |
| Audio không phát nền Android 17 | Thiếu lifecycle/FGS WIU phù hợp | `AudioHardening` logs, audio focus result |
| Receiver không nhận mạng thay đổi | Implicit broadcast manifest limit/lifecycle | Cách đăng ký, action, target |
| Boot receiver nhận nhưng FGS dataSync bị từ chối | Android 15+ boot restriction | Target 35+, type, origin event |

### 27.2. Bắt exception là fallback, không phải giấy phép cố lại vô hạn

```kotlin
fun handleStartFailure(
    result: StartFgsResult,
    showMessage: (String) -> Unit
) {
    when (result) {
        StartFgsResult.Started -> {
            showMessage("Đã bắt đầu yêu cầu xuất")
        }

        StartFgsResult.NotAllowed -> {
            showMessage(
                "Không thể chạy ngay trong nền. " +
                    "Hãy mở ứng dụng để thực hiện."
            )
        }

        StartFgsResult.MissingPermission -> {
            showMessage(
                "Cần kiểm tra quyền cho tác vụ này."
            )
        }
    }
}
```

**Không** catch `ForegroundServiceStartNotAllowedException` rồi gọi lại sau mỗi 100 ms; không catch `SecurityException` rồi dùng service type khác sai ngữ nghĩa; không ẩn lỗi bằng `Result.success()` khi dữ liệu vẫn chưa xử lý.


## 28. Chẩn đoán bằng ADB và Logcat theo phiên bản

Các lệnh bên dưới là **hướng dẫn thực hành trên máy test**; không phải lệnh đã chạy cho repository trong bước viết bài. Thay `com.example.notes` bằng package thực và đọc quyền/lệnh tương thích với emulator hoặc thiết bị.

### 28.1. Xác định OS API và trạng thái package

```bash
adb shell getprop ro.build.version.release
adb shell getprop ro.build.version.sdk

# Lấy thông tin package/targetSdk trong phần dumpsys:
adb shell dumpsys package com.example.notes
```

Trong Android Studio, cũng kiểm tra `targetSdk` của variant đang cài. Đừng chỉ đọc `compileSdk` của Gradle rồi suy ra target hoặc API của thiết bị.

### 28.2. Xem WorkManager/JobScheduler

```bash
adb shell dumpsys jobscheduler
adb shell am get-standby-bucket com.example.notes
adb shell am set-standby-bucket com.example.notes rare
```

**Cẩn trọng:** `dumpsys jobscheduler` có thể tạo output rất dài và chứa jobs của nhiều package; hãy lọc/tìm đúng UID/package trong công cụ phù hợp. `set-standby-bucket` thay điều kiện hệ thống test, cần khôi phục sau thử nghiệm. Trong quá trình test WorkManager, dùng `WorkInfo` và khả năng đọc `stopReason` của phiên bản WorkManager/OS tương thích.

### 28.3. Giả lập Android 15 FGS timeout trên máy API 35+

Các lệnh sau xuất hiện trong hướng dẫn chính thức của Android 15 và dùng trên **emulator/thiết bị test**, không dùng bừa trên thiết bị khách hàng:

```bash
# Bật compat behavior cho app đang test:
adb shell am compat enable FGS_INTRODUCE_TIME_LIMITS com.example.notes

# Hạ thời hạn type dataSync để dễ kiểm thử
# ví dụ 60 giây = 60000 ms:
adb shell device_config put activity_manager data_sync_fgs_timeout_duration 60000

# Sau khi hoàn tất, xóa override để trả về cấu hình mặc định:
adb shell device_config delete activity_manager data_sync_fgs_timeout_duration
```

**Lưu ý:** Tính sẵn có cú pháp `am compat`/`device_config` phụ thuộc bản build Android và quyền shell. Không chạy những lệnh này trong CI production device không kiểm soát được. Test phải chứng minh service **dừng đúng hạn**, tiến độ còn bền vững và không bắt đầu lại liên tục khi ngân sách type đã cạn.

### 28.4. Kiểm tra BOOT_COMPLETED restriction

Trên môi trường Android 15+ phù hợp, tài liệu Android nêu compat change:

```bash
adb shell am compat enable FGS_BOOT_COMPLETED_RESTRICTIONS com.example.notes
```

Khi thử `BOOT_COMPLETED`, cần phân biệt broadcast có tới hay không, receiver có được chạy hay không và **foreground service type** có được phép start hay không. Giả lập `BOOT_COMPLETED` bằng shell có thể bị giới hạn trên thiết bị cụ thể; khởi động lại emulator hoặc sử dụng flow test hệ thống phù hợp nếu cần.

### 28.5. Kiểm thử Android 16 job quota

Trên máy Android 16+, có thể thay App Standby Bucket và theo dõi JobScheduler/WorkInfo để quan sát hoãn/dừng do quota. Đừng kết luận `set-standby-bucket rare` tạo ngay một timeout chính xác như mong đợi: quota phụ thuộc nhiều yếu tố và cần test nhiều vòng/lượng công việc phù hợp.

Android 16 còn cung cấp `JobScheduler#getPendingJobReasonsHistory` để hiểu lịch sử vì sao job chưa chạy, với điều kiện API/permission và SDK theo tài liệu. Không dựa vào một flag không có trên thiết bị cũ.

### 28.6. Logcat cho FGS và receiver

Tìm các cụm:

```text
ForegroundServiceStartNotAllowedException
ForegroundServiceDidNotStartInTimeException
MissingForegroundServiceTypeException
SecurityException
ANR in ...BroadcastReceiver
A foreground service of type dataSync did not stop...
AudioHardening
JobScheduler ... quota
WorkManager ... stop reason
```

Không chỉ nhìn một chuỗi exception. Ghi lại **device API, targetSdk, action nguồn, trạng thái foreground/background, type, permission, deadline, quota và account/request ID** rồi tái hiện.

## 29. Kiểm thử Room in-memory: WorkManager dừng nhưng không mất lệnh

Một test fake `MutableList` không chứng minh SQL/transaction Room đúng. Với ứng dụng offline-first, chạy instrumentation test Room in-memory trên emulator để bảo vệ ít nhất trường hợp lệnh sau **không vượt** lệnh trước.

### 29.1. Tạo database test cô lập

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class BackgroundSyncRoomTest {

    private lateinit var db: NotesDatabase

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        db = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()
    }

    @After
    fun tearDown() {
        db.close()
    }

    private suspend fun seedHead(
        accountId: String,
        noteId: String,
        allocated: Long,
        acked: Long
    ) {
        db.queueHeads().upsert(
            QueueHeadEntity(
                accountId = accountId,
                noteId = noteId,
                lastAllocatedSequence = allocated,
                lastAckedSequence = acked,
                serverRevision = acked,
                remoteId = "remote-" + noteId
            )
        )
    }

    private suspend fun seedMutation(
        accountId: String,
        noteId: String,
        sequence: Long,
        kind: String = "UPDATE",
        notBeforeMillis: Long = 0L
    ) {
        db.mutations().insert(
            NoteMutationEntity(
                accountId = accountId,
                noteId = noteId,
                sequence = sequence,
                mutationId =
                    accountId + "-" + noteId +
                        "-" + sequence,
                kind = kind,
                payloadJson = """{"demo":true}""",
                createdAtMillis = sequence * 100L,
                notBeforeMillis = notBeforeMillis
            )
        )
    }

    // Đặt @Test ở các phần tiếp theo
    // trong class này.
}
```

`Room.inMemoryDatabaseBuilder` dùng để kiểm thử SQL/transaction trong Android process. Để kiểm chứng dữ liệu tồn tại **qua process recreation**, cần một test file-backed riêng vì database in-memory **không bền qua restart**.

### 29.2. Test chỉ chọn sequence kế sau ACK

```kotlin
@Test
fun selectNextSequenceDoesNotSkipUnackedCommand() =
    runTest {
        seedHead(
            accountId = "A",
            noteId = "N01",
            allocated = 3L,
            acked = 1L
        )

        seedMutation(
            "A", "N01", 2L, "UPDATE"
        )
        seedMutation(
            "A", "N01", 3L, "DELETE"
        )

        val eligible = db.mutations()
            .nextEligible(
                accountId = "A",
                nowMillis = 1_000L
            )

        assertEquals(2L, eligible?.sequence)
        assertEquals("UPDATE", eligible?.kind)
    }
```

Nếu query lấy `DELETE seq3` trước `UPDATE seq2`, test sẽ thất bại. Điều này độc lập Android version: quy tắc đúng của dữ liệu nghiệp vụ không được thay đổi vì WorkManager chạy vào thời điểm khác.

### 29.3. Test note khác vẫn tiến khi note đầu bị defer

```kotlin
@Test
fun deferredN01DoesNotBlockIndependentN02() =
    runTest {
        seedHead("A", "N01", allocated = 1L, acked = 0L)
        seedHead("A", "N02", allocated = 1L, acked = 0L)

        seedMutation(
            "A", "N01", 1L,
            notBeforeMillis = 50_000L
        )
        seedMutation(
            "A", "N02", 1L
        )

        val eligible = db.mutations()
            .nextEligible(
                "A",
                nowMillis = 1_000L
            )

        assertEquals("N02", eligible?.noteId)
    }
```

**Kết quả:** `N01` phải đợi `notBeforeMillis`, nhưng `N02` độc lập vẫn được xử lý khi có mạng và hệ thống cho phép chạy.

### 29.4. Test claim hai lần không thành công đồng thời

```kotlin
@Test
fun secondClaimOfSameMutationFails() = runTest {
    seedHead(
        "A", "N01", allocated = 1L, acked = 0L
    )
    seedMutation("A", "N01", 1L)

    val first = db.mutations().tryClaim(
        accountId = "A",
        noteId = "N01",
        sequence = 1L,
        leaseId = "lease-1",
        leaseUntilMillis = 60_000L,
        nowMillis = 1_000L
    )

    val second = db.mutations().tryClaim(
        accountId = "A",
        noteId = "N01",
        sequence = 1L,
        leaseId = "lease-2",
        leaseUntilMillis = 60_000L,
        nowMillis = 1_000L
    )

    assertEquals(1, first)
    assertEquals(0, second)
}
```

Test này xác nhận conditional update trong SQLite, **không** chứng minh backend exactly-once. Cần fake server có idempotency test riêng.

## 30. Kiểm thử WorkManager và hệ thống nền theo chiều sâu

### 30.1. Test `SyncEngine` trước rồi mới test Worker

Trước tiên tách engine khỏi Android scheduling:

- Fake `NoteMutationTransport` trả ACK/`SafeToRetryLater`/`UnknownOutcome`/`Conflict`.
- Room in-memory giữ queue/head.
- Fake clock điều khiển `nowMillis` và `notBeforeMillis`.
- Fake credential provider đảm bảo mutation A không gửi bằng token B.
- Kiểm tra sau mỗi pass, mutation được ACK/giữ pending/block đúng trạng thái.
- Sau đó test `CoroutineWorker.doWork()` mapping result với custom WorkerFactory/Hilt.

Ví dụ test fake server:

```text
Attempt 1:
  Worker gửi A:N01 UPDATE mutation m-102.
  Fake server COMMIT một lần.
  Fake transport đánh rơi response.
  Outbox còn UNCERTAIN, seq3 chưa eligible.

Attempt 2, sau reconciliation/idempotency:
  Worker gửi cùng m-102, cùng payload.
  Fake server trả ACK đã lưu.
  Outbox ACK seq2 và mới mở seq3.

Assertions:
  HTTP attempts = 2
  Server side effect count(m-102) = 1
  seq3 không được gửi trước ACK seq2
```

### 30.2. WorkManager testing API

Với AndroidX WorkManager `work-testing` có thể:

1. Khởi tạo WorkManager trong test process bằng API thử nghiệm, tránh đụng instance production.
2. Đưa vào một `WorkerFactory` hoặc Hilt test configuration tạo được `NotesSyncWorker`.
3. Enqueue request có network constraint.
4. Dùng TestDriver (nếu version đang dùng hỗ trợ) để điều khiển trạng thái constraints/initial delay.
5. Quan sát `WorkInfo.State`, `runAttemptCount` và stop reason khi có API.
6. Không dùng mạng thật hoặc chờ nguyên 6 giờ để kiểm tra timeout; dùng compat flags trên emulator theo hướng dẫn phiên bản.

**Đừng** kỳ vọng việc gọi constructor `NotesSyncWorker(Context,WorkerParameters,engine)` tự hoạt động với WorkManager mặc định; constructor có tham số dependency cần factory.

### 30.3. Test `Result.success()` không đồng nghĩa outbox rỗng

Nếu engine trả `NoReadyItems` nhưng Room còn row `PENDING` với `notBeforeMillis` tương lai:

```text
WorkInfo.State = SUCCEEDED
Outbox A:N01 seq2 = PENDING, notBefore > now
UI status = "Đã lưu trên thiết bị, chờ đồng bộ"
```

Test phải bảo vệ ý nghĩa trạng thái này. Nếu ứng dụng dùng WorkInfo SUCCEEDED để hiện “Đã đồng bộ tất cả”, đó là bug giao diện.

### 30.4. Test bị stop do quota

Một test tích hợp trên Android 16 emulator:

- Dựng một job nền có checkpoint/WorkInfo stop reason;
- Đưa app vào trạng thái phù hợp để job chịu quota;
- Thử cả trường hợp app đang có FGS;
- Xác minh job có thể bị defer/stop theo quota và **không mất mutation trong Room**;
- Khi điều kiện được cho phép trở lại, job đọc lại mutation và tiếp tục;
- Không gắn kỳ vọng thời gian chạy chính xác nếu OS không bảo đảm.

Việc test quota cần dùng điều kiện do hệ thống test xác lập, không tạo vòng bận để “ép” quota trên máy người dùng.

### 30.5. Test receiver không giữ process bằng coroutine mồ côi

Một receiver test nên kiểm tra:

- Chỉ xử lý action mong muốn.
- Gọi lịch WorkManager/reconcile và return nhanh.
- Không chứa HTTP/Room query kéo dài trong `onReceive`.
- Nếu dùng `goAsync` thì `finish()` ở mọi nhánh, kể cả exception.
- Nếu receiver đăng ký runtime thì có unregister theo lifecycle.
- Receiver exported/permission phù hợp, không bị app khác gửi intent giả có payload nguy hiểm.

Không thể dựa vào test unit của một hàm `onReceive` để chứng minh toàn bộ broadcast delivery trên thiết bị thật; cần instrumentation và test theo API level.

## 31. Kiểm thử Foreground Service trên nhiều Android version

### 31.1. Test start hợp lệ từ Activity visible

Với một màn Compose hiển thị:

1. User chạm nút xuất dữ liệu N3.
2. App kiểm tra API/permission/type/quota phù hợp.
3. Gọi `requestVisibleUserTransfer`.
4. Nếu start được chấp nhận, service promote ngay và hiển thị notification phù hợp.
5. Kiểm tra tiến độ được lưu bền vững, có nút hủy, và service stop khi hoàn tất.
6. Đóng màn rồi kiểm tra behavior và time budget của OS, không giả định chạy vô hạn.

### 31.2. Test start khi app background trên Android 12+

Với device API 31 và app target 31, thử trường hợp app không visible và không có exemption: `startForegroundService()` phải được xử lý như request **có thể bị từ chối**, không làm app crash. Ghi stack trace và chuyển sang schedule/UX hợp lệ.

**Đừng** thiết kế test phụ thuộc “mọi lời gọi start FGS từ background đều luôn bị từ chối”: có những ngoại lệ hợp lệ. Test phải chỉ ra **không có exemption nào** trong fixture.

### 31.3. Test thiếu permission/type trên API 34+

Với app target 34+:

- Manifest thiếu `FOREGROUND_SERVICE_DATA_SYNC` hay thiếu type phù hợp có thể gây exception khi promote;
- Có type camera/mic/location thì điều kiện while-in-use phải được xét riêng;
- Đừng fix bằng cách lén tắt targetSdk hoặc khai báo type vô lý;
- Kiểm tra negative test và sửa manifest/flow đúng loại công việc.

### 31.4. Test hết budget `dataSync` trên API 35+

Giả lập duration trên emulator, cho FGS chạy tới khi callback timeout:

- `onTimeout(startId,fgsType)` được gọi khi phù hợp;
- Service dừng nhanh; không ANR;
- Chưa hoàn tất được ghi checkpoint, người dùng được thông báo đúng;
- Khi budget type đã cạn, start FGS mới cùng type không được giả định thành công;
- Nếu app chuyển sang WorkManager, hiểu WorkManager chịu quota/job constraints độc lập.

### 31.5. Test Android 17 audio nếu app có phát bản ghi âm

Với app có audio playback tính năng thật, kiểm tra:

- Activity visible: thao tác media đúng vòng đời;
- Activity background, không có FGS phù hợp: audio API có thể fail;
- target 37+: FGS cần WIU capability hoặc exemption audio alarm theo tài liệu;
- Không dùng `shortService` làm service phát media;
- Audio focus result và `AudioHardening` log được kiểm tra.

Nếu app **không có audio**, test này là **phạm vi mở rộng**, không phải điều kiện để chức năng đồng bộ text pass.

## 32. Ma trận phiên bản và trạng thái để chạy thử

| Ca | Device API | targetSdk | Trạng thái | Điều cần xác minh |
| --- | ---: | ---: | --- | --- |
| V01 | 26 | 26 | Background/idle | `startService` có thể bị giới hạn |
| V02 | 26 | 26 | Manifest implicit broadcast | Không dựa vào broadcast rộng bị hạn chế |
| V03 | 29 | 29 | Background | Không tự bật Activity khi sync xong |
| V04 | 31 | 31 | Background không exemption | FGS start bị từ chối, không crash |
| V05 | 31 | 31 | Activity visible | FGS start từ user action nếu hợp lệ |
| V06 | 33 | 33 | POST_NOTIFICATIONS denied | FGS/notification UX đúng, không lẫn permission |
| V07 | 34 | 34 | FGS dataSync thiếu type permission | Báo/cấu hình lỗi đúng |
| V08 | 34 | 34 | Camera FGS, permission only while-in-use, background | Không bắt đầu trái điều kiện |
| V09 | 35 | 35 | BOOT_COMPLETED | Không start dataSync FGS trái hạn chế |
| V10 | 35 | 35 | dataSync đã dùng hết 6h/24h | Timeout, stop, không restart loop |
| V11 | 35 | 34 | FGS type dùng đúng permission | Phân biệt device OS và target behavior |
| V12 | 36 | 35 | Job cạnh FGS | Vẫn chịu runtime quota |
| V13 | 36 | 36 | App vào rare bucket | WorkManager defer/stop có thể xảy ra |
| V14 | 36 | 36 | Ordered broadcasts nhiều process | Không dựa vào thứ tự cross-process |
| V15 | 37 | 36 | Audio background không Activity/FGS | Chẩn đoán hardening |
| V16 | 37 | 37 | Audio background FGS thiếu WIU | Theo dõi fail/điều kiện exemption |
| V17 | 37 | 37 | Notes sync text | WorkManager/Room vẫn đúng hướng |
| V18 | 35 | 35 | Mạng đổi giữa Worker đang gửi | Không mất mutation, đối soát timeout |
| V19 | 36 | 36 | Force-stop app | Không hứa job sẽ thức khi chưa mở lại |
| V20 | 35 | 35 | Worker còn deferred mutation | Có đường wake-up, không báo synced sai |
| V21 | 34 | 34 | Receiver `goAsync` chạy HTTP lâu | Không giữ receiver quá deadline |
| V22 | 35 | 35 | UI rời màn trong lúc xuất | Tiến độ bền, FGS/job đúng policy |
| V23 | 33 | 33 | App có hai account A/B | Worker A không dùng token B |
| V24 | 36 | 36 | App process bị kill giữa server commit và ACK | Không tự gửi seq sau/đánh dấu ACK |
| V25 | 37 | 37 | Target nâng phiên bản | Cập nhật manifest/permissions/tests trước release |

**Chiến lược kiểm thử:** Chọn các cặp đại diện trong CI/emulator và kiểm tra thêm trên thiết bị thật/OEM theo thị trường. Một test pass trên API 26 không chứng minh API 35 hợp lệ; một test pass ở target 34 cũng không chứng minh target 35 sẽ vượt boot restrictions. Phải ghi **cả hai con số** vào biên bản lỗi.

## 33. Các anti-pattern trong xử lý nền

| Anti-pattern | Hậu quả | Cách thay thế |
| --- | --- | --- |
| Giữ started service chạy vô hạn | Bị hạn chế/kill/tốn pin | WorkManager/job hoặc FGS đúng use case |
| Gửi network trong `BroadcastReceiver.onReceive` | ANR/mất công việc | Schedule rồi trả nhanh |
| `goAsync` giữ HTTP 30 phút | Vượt broadcast deadline | Job/WorkManager hoặc FGS hợp lệ |
| Manifest receiver cho mọi implicit broadcast | Không được nhận ở target mới | Runtime register hoặc constraints |
| Receiver thấy mạng về rồi bật dataSync FGS | Android 12/15 có thể cấm | WorkManager network constraint |
| BOOT_COMPLETED khởi chạy dataSync FGS target 35+ | Bị từ chối | Schedule work hợp lệ |
| Tự mở Activity báo sync thành công | Bị hạn chế BAL, UX xấu | Notification + Compose state |
| `startForegroundService` nhưng chờ HTTP mới promote | Timeout promotion và crash | Promote ngay |
| FGS không khai báo type/permission target 34+ | Exception | Cấu hình type và quyền đúng |
| Khai báo camera/mic type cho upload text | Sai permission/policy | Dùng dataSync/worker đúng nghĩa |
| Check granted CAMERA rồi coi while-in-use active | SecurityException | Xét trạng thái foreground và exemption |
| `POST_NOTIFICATIONS` denied ⇒ “FGS tuyệt đối không chạy” | Nhầm hai loại rule | Hiểu Task Manager và notification UX |
| Chạy nhiều FGS dataSync để cộng thêm 6 giờ | Cạn shared time budget | Checkpoint, chuyển API phù hợp |
| Dùng một FGS để “miễn quota” JobScheduler Android 16 | Job vẫn bị quota | Thiết kế resume/UIDT khi hợp lệ |
| Đổi type sang shortService để tránh timeout | Lệch ý nghĩa, budget ngắn | Type đúng chức năng |
| Worker load mọi mutation vào InputData | Quá size, stale, lộ data | Payload ở Room outbox |
| Worker chỉ đọc singleton RAM queue | Process death mất lệnh | Room/DB persistent |
| Worker success là mọi note synced | Báo sai khi còn defer/conflict | UI state từ Room/ACK |
| Retry POST timeout bằng ID mới | Lặp server side effect | Idempotency/reconciliation |
| Worker bỏ qua `CancellationException` | Chạy ngoài lifetime work | Structured concurrency |
| Không xử lý `KEEP` race | Mutation mới có thể bị bỏ lại | Durable wake-up/reconciliation |
| App target 34 nhưng không test target 35 | Lỗi boot/timeout khi nâng target | Matrix OS × target |
| Dựa vào ordered broadcast priority cross-process Android 16 | Thứ tự không còn bảo đảm | Persistent event/sequence |
| Android 17 audio fail thì spam play request | Không giải quyết lifecycle/WIU | Media flow/FGS đúng |
| Không có telemetry phiên bản và stop reason | Khó phân biệt quota vs network | Log API, target, reason an toàn |
| Xin quyền đặc biệt để né giới hạn mà không có nhu cầu | Vấn đề privacy/Play policy | Chọn API đúng bài toán |

## 34. Bài thực hành: chọn API và kết quả theo phiên bản Android

### 34.1. Dữ kiện ứng dụng

Ứng dụng **Notes Offline**:

- Tài khoản A có ghi chú `N01` và ba mutation: `m-101 CREATE seq1`, `m-102 UPDATE seq2`, `m-103 DELETE seq3`; tất cả đã lưu bền trong Room.
- Tài khoản B có `N02 UPDATE seq1` độc lập và credential riêng.
- API server hỗ trợ idempotency **theo mutationId/payload** cho các ca yêu cầu retry.
- WorkManager worker đồng bộ có network constraint, đọc `Room.note_outbox` và chỉ claim `sequence = lastAcked + 1`.
- `Result.success()` của WorkRequest **không** tự động đồng nghĩa mọi mutation ACK.
- Không có nhu cầu camera, microphone hay location cho đồng bộ ghi chú.
- Mỗi ca A–F **độc lập**, bắt đầu từ dữ kiện gốc, trừ khi ca đó cung cấp mốc trạng thái riêng. Không cộng dồn biến cố qua các ca.
- `targetSdk` trong từng ca là của app được cài; `device API` là runtime OS thực tế.

### 34.2. Ca A — Android 8.0

```text
Device: API 26
targetSdk: 26
App: background, idle
Nguồn: một implicit broadcast rộng không được exempt
Code cũ: manifest receiver -> startService để upload note.
```

**Hỏi:** (1) Receiver có được bảo đảm nhận broadcast ở manifest không? (2) `startService` có phù hợp khi app background không? (3) Hãy thiết kế luồng thay thế cho N2 để không mất ba mutation.

### 34.3. Ca B — Android 12

```text
Device: API 31
targetSdk: 31
App: background, không có ngoại lệ FGS start
Nguồn: một component tự động muốn chạy đồng bộ.
Code: startForegroundService(dataSync FGS)
```

**Hỏi:** (4) Exception nào có thể xảy ra? (5) Có nên lặp lời gọi start FGS ngay không? (6) Dùng API nào phù hợp với sync không cần người dùng theo dõi liên tục?

### 34.4. Ca C — Android 14

```text
Device: API 34
targetSdk: 34
App: background
Code 1: Service dataSync được promote nhưng thiếu
        FOREGROUND_SERVICE_DATA_SYNC trong manifest.
Code 2: Camera FGS, user đã grant CAMERA while-in-use
        nhưng app không visible; không có exemption
        hoặc background camera capability nào phù hợp.
```

**Hỏi:** (7) Code 1 có nguy cơ exception gì và sửa thế nào? (8) Code 2 có tự do dùng camera chỉ vì `checkSelfPermission` từng báo GRANTED không? (9) Với Notes Offline upload text, có nên dùng camera FGS không?

### 34.5. Ca D — Android 15

```text
Device: API 35
targetSdk: 35

D1: BOOT_COMPLETED receiver nhận event và muốn
    start dataSync FGS ngay để upload outbox.

D2: App có hai lần dataSync FGS:
    Phiên 1 dùng 4 giờ trong background.
    Phiên 2 dùng thêm 2 giờ trong background.
    Giả định cùng cửa sổ quota áp dụng,
    chưa có sự kiện reset budget.
    App muốn start lần thứ 3.
```

**Hỏi:** (10) D1 có được bắt đầu dataSync FGS từ boot không? (11) Với D2, 6 giờ cộng dồn có ý nghĩa gì? (12) Nếu hết quota, callback nào có thể xảy ra với FGS đang chạy và app phải làm gì? (13) Vì sao đây không phải “3 service, mỗi service có 6 giờ”?

### 34.6. Ca E — Android 16

```text
Device: API 36
targetSdk: 35
App đang có foreground service đúng type.
WorkManager job chạy song song rồi bị OS defer/stop
do job runtime quota.
```

**Hỏi:** (14) Vì sao việc FGS đang chạy không miễn quota của job? (15) Việc app target 35 có tránh được thay đổi của Android 16 không? (16) Room outbox/Worker phải giữ trạng thái gì để tiếp tục an toàn?

### 34.7. Ca F — Android 17, ứng dụng mở rộng có audio

```text
Device: API 37
targetSdk: 37
App ở background, không visible.
Ứng dụng muốn phát bản ghi âm note.
Không có FGS có while-in-use capability;
không có ngoại lệ alarm phù hợp.
```

**Hỏi:** (17) Audio playback/audio focus có thể xảy ra gì? (18) Dùng `shortService` để né rule có đúng không? (19) Nếu app chỉ sync văn bản và không phát âm thanh, có cần chuyển N2 sang mediaPlayback FGS không?

### 34.8. Câu hỏi tổng hợp

20. Với mọi ca A–F, khi WorkManager bị hoãn hoặc Service không được start, có được xóa `m-101`, `m-102`, `m-103` khỏi Room không?
21. Khi `m-102` đã gửi và timeout, có được gửi `m-103` ngay không? Tại sao?
22. Khi Worker A chạy sau đổi account A → B, token nào được dùng để gửi A:N01?
23. Một receiver gọi `goAsync` có được dùng để chờ tải 200 MB hay không? Vì sao?
24. Hãy liệt kê **ít nhất tám** test/thiết bị cần có trong ma trận trước khi phát hành.
25. Nếu UI muốn hiển thị tiến độ sync, nên lấy “đã đồng bộ” từ `WorkInfo.State.SUCCEEDED` hay từ ACK/outbox của Room?

### 34.9. Tự đối chiếu

<details>
<summary>Đáp án và giải thích cho từng ca</summary>

**1.** Không. Với app target API 26+, nhiều implicit broadcasts rộng không exempt **không còn được bảo đảm nhận qua manifest receiver**. Dùng sự kiện được exempt/app-targeted hợp lệ hoặc runtime receiver theo vòng đời nếu cần; với sync theo mạng, ưu tiên WorkManager constraints.

**2.** Không phù hợp. Android 8+ giới hạn `startService` trong background khi app idle; có thể gặp `IllegalStateException`. Không dùng started service vô hạn.

**3.** Persist mutation bằng Room trước, enqueue WorkManager sau, dùng `NetworkType.CONNECTED`, Worker đọc Room và retry/ACK theo contract. Có đường recovery nếu scheduler chưa được kích hoạt sau Room COMMIT.

**4.** `ForegroundServiceStartNotAllowedException` có thể được ném vì app target API 31+, background và không có exemption.

**5.** Không. Retry start FGS liên tục không làm thay đổi quyền khởi chạy và có thể tốn pin/Crash loop.

**6.** WorkManager cho sync outbox bền vững; đừng coi FGS là scheduler thay thế. Nếu job cần khẩn và đáp ứng tiêu chí, có thể xem xét expedited work với quota.

**7.** Có nguy cơ `SecurityException` khi promote FGS vì thiếu type-specific permission. Cần khai báo `FOREGROUND_SERVICE` và `FOREGROUND_SERVICE_DATA_SYNC`, đúng `foregroundServiceType="dataSync"`, cùng các điều kiện khác.

**8.** Không. Quyền CAMERA while-in-use **không đồng nghĩa quyền dùng camera trong background**; Android 14+ kiểm tra nghiêm hơn tại lúc tạo FGS, có thể ném `SecurityException` trong trường hợp không đáp ứng điều kiện.

**9.** Không. Upload ghi chú text không phải công việc camera; dùng WorkManager hoặc API truyền dữ liệu đúng loại.

**10.** Không. Với target 35+ trên Android 15+, `BOOT_COMPLETED` không được trực tiếp launch `dataSync` FGS. Receiver nên chỉ schedule work/reconcile phù hợp.

**11.** 4 + 2 = **6 giờ** `dataSync` foreground background trong cửa sổ 24 giờ giả định. Ngân sách này là tổng **cho app/type**, không riêng từng instance. Nếu đã cạn, việc start thêm `dataSync` FGS có thể bị từ chối.

**12.** Khi đang chạy tới timeout, hệ thống có thể gọi `Service.onTimeout(startId,fgsType)` (API 35). Service phải dừng nhanh để tránh ANR; giữ checkpoint để tiếp tục khi hợp lệ.

**13.** Vì OS tính quota theo type trên toàn app. Tạo nhiều service không sinh ngân sách 6 giờ mới cho từng service.

**14.** Android 16 điều chỉnh runtime quotas cho `JobScheduler`/`WorkManager` jobs, kể cả khi chạy đồng thời cùng FGS; FGS không phải miễn trừ quota.

**15.** Không. Tài liệu mô tả thay đổi này cho **apps chạy trên Android 16+** bất kể targetSdk, nên target 35 không né được.

**16.** Để mutation PENDING/IN_FLIGHT có recovery/UNCERTAIN khi kết quả không rõ. Không bỏ queue, không coi stop vì quota là ACK. Lần sau claim từ Room theo sequence, retry cùng mutation khi server contract an toàn.

**17.** Theo Android 17, một số audio operations từ background không có điều kiện FGS/WIU có thể fail; audio focus có thể trả `AUDIOFOCUS_REQUEST_FAILED`. Phải có lifecycle/media service hợp lệ.

**18.** Không. `shortService` không phải cách thay thế media playback service và có giới hạn thời gian riêng; Android 17 audio hardening không cho dùng shortService thay đúng type/capability.

**19.** Không. Đồng bộ text N2 vẫn dùng Room outbox + WorkManager. Chỉ khi ứng dụng có tính năng audio thật mới cần xử lý media playback theo API nền tảng.

**20.** Không. Không start được task **không** làm mutation được ACK. Giữ mutation bền cho lần retry/đối soát hợp lệ.

**21.** Không. `m-103` là seq3 phụ thuộc seq2; timeout không chứng minh server chưa hoặc đã xử lý. Cần idempotency/đối soát rồi ACK seq2 trước.

**22.** Chỉ token **A** có quyền (nếu chính sách cho phép sync A); không dùng token B. Nếu không có credential A, giữ pending và yêu cầu login/reauth.

**23.** Không. `goAsync` cho phép rời main thread nhưng **không biến receiver thành công việc 200 MB không giới hạn thời gian**; phải schedule work/job/FGS đúng điều kiện.

**24.** Ví dụ: API 26 target26 startService limit; API31 target31 bg FGS exception; API33 target33 notifications denied; API34 target34 type permission; API34 target34 while-in-use; API35 target35 BOOT_COMPLETED; API35 target35 FGS timeout; API36 target35 quota; API36 target36 ordered broadcast cross-process; API37 target37 audio; API35 process death/ACK recovery; API36 network constraint/job stop.

**25.** Từ **Room outbox và ACK server**. `WorkInfo.SUCCEEDED` chỉ mô tả WorkRequest đã kết thúc; có thể còn lệnh bị defer/blocked, nên không được tự báo “đã đồng bộ”.

</details>

## 35. Checklist trước khi phát hành

- [ ] Đã ghi rõ minSdk, compileSdk, targetSdk và API level thiết bị trong báo cáo test.
- [ ] Đã kiểm tra phần behavior changes của mọi API level mà app chạy hoặc target.
- [ ] Không dựa vào background started service vô hạn trên Android 8+.
- [ ] Manifest receivers không phụ thuộc implicit broadcasts bị giới hạn.
- [ ] Receiver xử lý cực ngắn, không chạy network/tải file trong onReceive.
- [ ] Dùng `goAsync` chỉ khi thật cần và luôn gọi `finish` đúng hạn.
- [ ] Receiver runtime đăng ký/unregister đúng lifecycle, exported flag phù hợp.
- [ ] Không bắt đầu Activity từ background để báo đồng bộ xong.
- [ ] Với FGS, chỉ start khi đúng user intent/exemption/OS condition.
- [ ] Xử lý trường hợp `ForegroundServiceStartNotAllowedException` có UX/fallback hợp lệ.
- [ ] Promote FGS bằng `ServiceCompat.startForeground` trong thời hạn ngắn.
- [ ] Foreground notification có channel, small icon và tuân privacy.
- [ ] Không nhầm `POST_NOTIFICATIONS` với quyền khởi chạy mọi FGS.
- [ ] Target 34+ khai báo đúng FGS type và type-specific permission.
- [ ] Kiểm tra while-in-use prerequisites của camera/mic/location đúng thời điểm.
- [ ] Target 35+ tuân thời lượng `dataSync`/`mediaProcessing`, có `onTimeout` và stop.
- [ ] Target 35+ không launch dataSync FGS từ `BOOT_COMPLETED` trái hạn chế.
- [ ] Không dùng `SYSTEM_ALERT_WINDOW` chỉ để né hạn chế start FGS.
- [ ] Android 16 kiểm tra quota Jobs ngay cả khi app có FGS.
- [ ] Android 16 không dựa ordered broadcast priority qua nhiều process.
- [ ] Nếu có audio, test Android 17 background audio/WIU và media service đúng.
- [ ] Có quyết định API dựa trên user-initiated vs deferred work, không chọn FGS theo thói quen.
- [ ] WorkManager dùng constraints/backoff và unique policy có phân tích race.
- [ ] Expedited work tuân quota và có downgrade/recovery phù hợp.
- [ ] Queue mutation ở Room, không ở RAM hoặc chỉ trong InputData.
- [ ] Enqueue local note + outbox atomically trước khi schedule work.
- [ ] Hàng đợi có sequence, payload snapshot, mutation ID và account scope.
- [ ] Không gửi seq sau cùng note trước khi seq trước đã ACK.
- [ ] Worker claim có lease và transaction ngắn, không HTTP trong Room transaction.
- [ ] Retry sau timeout không tạo mutation ID mới; chỉ replay khi an toàn.
- [ ] Khi process death/quota/stop, mutation chưa ACK không biến mất.
- [ ] Có scheduler/reconciliation cho mutation deferred và race `KEEP`.
- [ ] `Result.success()` không bị dùng để báo mọi note đã synced.
- [ ] Worker không dùng credential tài khoản B cho mutation A.
- [ ] Compose/ViewModel hiển thị tình trạng từ Room/ACK thật.
- [ ] Có test Room in-memory, fake network, file-backed persistence và WorkManager testing.
- [ ] Có test trên API 26/29/31/33/34/35/36/37 phù hợp khả năng.
- [ ] Dùng ADB compat trên emulator và khôi phục cấu hình sau test.
- [ ] Tái hiện các lỗi FGS, background receiver ANR, quota và timeout.
- [ ] Ghi telemetry an toàn: OS/target/action/stop reason, không log token/note payload.
- [ ] Đã kiểm thử quyền và UI trên thiết bị thật, dark mode, font lớn, TalkBack.
- [ ] Đã rà soát chính sách quyền/foreground service của Google Play trước khi phát hành.

## 36. Tài liệu tham khảo chính thức

- [Android — Background execution limits trên Android 8.0](https://developer.android.com/about/versions/oreo/background): started services, implicit broadcasts và những giới hạn nền tảng.
- [Android — Implicit broadcast exceptions](https://developer.android.com/develop/background-work/background-tasks/broadcasts/broadcast-exceptions): danh sách hành động được exempt, có `BOOT_COMPLETED`.
- [Android — Broadcasts overview](https://developer.android.com/develop/background-work/background-tasks/broadcasts): khai báo receiver, exported/runtime flags, thời gian onReceive.
- [Android — BroadcastReceiver API](https://developer.android.com/reference/android/content/BroadcastReceiver): `goAsync()` và thời hạn xử lý.
- [Android — Services overview](https://developer.android.com/develop/background-work/services): service lifecycle và foreground service.
- [Android — Background activity launch restrictions](https://developer.android.com/guide/components/activities/secure-bal): giới hạn từ Android 10 và PendingIntent.
- [Android — FGS changes by Android version](https://developer.android.com/develop/background-work/services/fgs/changes): các target/runtime changes quan trọng.
- [Android — Restrictions on starting FGS from background](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start): Android 12+, exemptions và while-in-use.
- [Android — Launch a foreground service](https://developer.android.com/develop/background-work/services/fgs/launch): start, promotion, permission/type checks.
- [Android — Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types): type, permission, use case, alternatives.
- [Android — FGS timeout behavior](https://developer.android.com/develop/background-work/services/fgs/timeout): Android 15, `onTimeout` và ADB compat testing.
- [Android 15 — Behavior changes for target 35](https://developer.android.com/about/versions/15/behavior-changes-15): `dataSync` timeout, BOOT_COMPLETED restrictions, overlays.
- [Android 16 — Behavior changes for all apps](https://developer.android.com/about/versions/16/behavior-changes-all): JobScheduler quota và ordered broadcast priority.
- [Android 17 — Background audio hardening](https://developer.android.com/about/versions/17/changes/bg-audio): playback, focus, WIU.
- [Android 17 — Behavior changes for target 37](https://developer.android.com/about/versions/17/behavior-changes-17): thông tin mới khi nâng target.
- [Android — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): persistent work.
- [Android — Define WorkRequests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): constraints, backoff, expedited quotas và unique work.
- [Android — Testing WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): TestDriver và work-testing.
- [Android — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn dữ liệu local, queue và đồng bộ.
- [Android — Room](https://developer.android.com/training/data-storage/room): entity/DAO/transactions.
- [Android — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): quản lý UI state.
- [Android — State in Compose](https://developer.android.com/develop/ui/compose/state): state-driven rendering.
- [Kotlin — Coroutines cancellation](https://kotlinlang.org/docs/cancellation-and-timeouts.html): structured concurrency và cancellation.

**Ghi nhớ:** Android giới hạn **khi nào** ứng dụng được bắt đầu service/Activity, **loại quyền** cần có, **tài nguyên nào** được dùng khi chạy nền, và **thời gian/quota** được phép. Android 8.0 chặn nhiều background services và implicit broadcasts; Android 12 siết start FGS từ background; Android 14 yêu cầu foreground-service types/quyền; Android 15 thêm quota thời gian type `dataSync` và giới hạn boot; Android 16 áp quota jobs ngay cả cạnh FGS; Android 17 tăng bảo vệ audio chạy nền. **Receiver chỉ phát tín hiệu**, WorkManager điều phối việc có thể trì hoãn, **Room outbox bảo vệ dữ liệu**, và UI chỉ báo thành công sau ACK server — không phải khi một Service vừa được start hay một Worker vừa trả `Result.success()`.
