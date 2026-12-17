# Thiết kế foreground service với loại tác vụ cùng thông báo phù hợp

Một ứng dụng sổ tay Android cho phép ghi chú khi mất mạng. Người dùng chọn **“Tải lên tệp đính kèm 150 MB ngay bây giờ”**, sau đó chuyển sang ứng dụng khác. Họ muốn tác vụ tiếp tục trong khi không nhìn màn hình, có thông báo thể hiện **đang tải lên tệp gì, tiến độ bao nhiêu và cách hủy**. Đây là một tình huống có thể cần **foreground service (FGS)** nếu thỏa điều kiện của Android và thực sự là tác vụ đang diễn ra, người dùng nhận biết được.

Tuy nhiên, không phải mọi việc “chạy nền” đều cần foreground service. Tự lưu ghi chú bằng **Room**, xử lý hàng đợi đồng bộ có thể trì hoãn bằng **WorkManager**, tải nội dung từ server hoặc tác vụ tải file dài theo cơ chế truyền dữ liệu do người dùng khởi tạo có thể có giải pháp khác phù hợp hơn. Chọn sai loại FGS, thiếu quyền/tuyên bố trong Manifest, gọi start từ background trái hạn chế, hoặc hiện thông báo mơ hồ có thể khiến tác vụ không chạy, bị dừng hoặc làm người dùng mất niềm tin.

Bài thuộc chương **Service và receiver** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: phát triển ứng dụng Android bằng **Kotlin và Jetpack Compose**, quản lý màn hình với **ViewModel và StateFlow**, lưu nội dung/tiến độ bằng **Room**, đồng bộ ngoại tuyến bằng **WorkManager**, kiểm thử trên thiết bị, theo dõi hiệu năng và phát hành qua Google Play. Bài tập xuyên suốt là một thao tác **tải lên tệp đính kèm lớn do người dùng nhấn bắt đầu**, dùng FGS loại `dataSync` với thông báo rõ ràng và khả năng khôi phục trạng thái an toàn.

> **Phạm vi:** Ví dụ dùng API Android/AndroidX để minh họa thiết kế. Tên API, mức hạn chế và quyền FGS có thể khác theo `compileSdk`, `targetSdk`, phiên bản Android và loại tác vụ. Trước khi phát hành, phải đối chiếu với tài liệu Android cho những phiên bản thực sự hỗ trợ; không coi một ví dụ chạy trên một máy là bảo đảm áp dụng cho mọi phiên bản.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích vòng đời và mục tiêu của foreground service so với background service, WorkManager và job truyền dữ liệu do người dùng khởi tạo.
2. Quyết định một tác vụ **có cần FGS hay không** dựa trên mức độ tức thời, thời gian, nhận biết của người dùng và chính sách Android.
3. Chọn đúng `foregroundServiceType` như `dataSync`, `mediaPlayback`, `location`, `microphone`, `camera` hoặc `connectedDevice` dựa trên **hành vi thật**.
4. Khai báo `Service` trong AndroidManifest, quyền `FOREGROUND_SERVICE` và quyền dành riêng cho loại FGS khi Android yêu cầu.
5. Phân biệt quyền **`POST_NOTIFICATIONS`** với quyền **khởi chạy foreground service** trên Android 13+.
6. Tạo **notification channel** và thông báo có icon, title, progress, content intent và hành động hủy phù hợp.
7. Dùng `ContextCompat.startForegroundService(...)` và `ServiceCompat.startForeground(...)` để đưa service vào trạng thái foreground kịp thời.
8. Nhận biết hạn chế khởi chạy từ background, điều kiện quyền khi ứng dụng foreground, giới hạn thời gian và hành vi stop trên Android mới.
9. Viết một `Service` Kotlin quản lý coroutine, lifecycle và dừng sau khi công việc hoàn tất.
10. Giữ ý định chuyển dữ liệu, checkpoint, session upload và kết quả server trong **Room** để chịu được process death.
11. Tránh gửi trùng khi dùng FGS và WorkManager trên cùng hàng đợi bằng **claim/token/idempotency**.
12. Thiết kế thông báo minh bạch, không tiết lộ dữ liệu nhạy cảm và phản ánh đúng trạng thái “đã lưu cục bộ”/“đang tải”/“đã đồng bộ”.
13. Xây dựng ma trận kiểm thử cho Manifest, các mức API, permission, thông báo, người dùng hủy, lỗi mạng, thay đổi foreground/background và crash.
14. Giải thích được các tác động của FGS đến pin, quota, Play Console declaration và trải nghiệm người dùng.

## 2. Vì sao có foreground service?

Một service thông thường là một component Android có thể chạy mà không cần Activity đang hiển thị. **Service không tự tạo một thread riêng**; code dài hoặc I/O vẫn phải tổ chức bằng coroutine/threads hoặc API phù hợp.

**Foreground service** dùng cho hoạt động **người dùng đang biết rõ và cần tiếp tục** khi ứng dụng không còn hiển thị, theo các điều kiện và giới hạn hệ điều hành. Khi chạy, service phải gắn một **notification** hợp lệ, đưa cho người dùng thông tin về hoạt động đang diễn ra.

FGS **không** đồng nghĩa ứng dụng có quyền chạy tùy ý mãi mãi. Android kiểm soát:

- Tình huống được phép **khởi chạy** FGS.
- Loại FGS đã khai báo và quyền cần thiết.
- Điều kiện sử dụng một số loại nhạy cảm (vị trí, micro, camera...).
- Các hạn chế nền và giới hạn thời gian theo hệ điều hành.
- Notification phải có và cách ứng dụng có thể tương tác với người dùng.

### Câu hỏi kiến trúc đầu tiên

**“Tác vụ này có thực sự phải tiếp tục ngay, có ý nghĩa rõ ràng với người dùng, và cần được biểu thị bằng thông báo suốt thời gian chạy không?”**

Nếu không, hãy xem WorkManager hoặc cơ chế khác trước khi tạo foreground service.

## 3. Chọn đúng cơ chế cho đúng công việc

| Công việc | Giải pháp cân nhắc trước | Vì sao |
| --- | --- | --- |
| Người dùng gõ và lưu ghi chú cục bộ | Repository/Room với coroutine | Ghi ngắn, không cần service kéo dài |
| Đồng bộ outbox khi có mạng, chấp nhận trì hoãn | **WorkManager** | Lịch chạy bền vững, constraints, retry |
| Làm sạch dữ liệu định kỳ, bảo trì DB | WorkManager/job thích hợp | Không phải hoạt động cần thông báo thường trực |
| Người dùng phát âm thanh đang nghe | FGS loại `mediaPlayback` khi hợp lệ | Phát media liên tục, người dùng nhận biết |
| Dẫn đường đang diễn ra | FGS loại `location` với quyền phù hợp | Theo dõi vị trí cần tiếp tục, notification rõ |
| Ghi âm do người dùng chủ động bật | FGS loại `microphone` khi đủ điều kiện | Sử dụng microphone kéo dài và nhạy cảm |
| Kết nối liên tục tới thiết bị ngoại vi | `connectedDevice` hoặc giải pháp thiết bị phù hợp | Bản chất kết nối thiết bị |
| Người dùng chủ động tải tệp lớn, muốn tiếp tục ngay | Cân nhắc **user-initiated data transfer job** hoặc FGS `dataSync` nếu phù hợp | Tác vụ truyền dữ liệu cụ thể, UX và hạn chế khác nhau theo API |
| Gửi notification một lần | NotificationManager/FCM theo nghiệp vụ | Không cần tạo FGS chỉ để hiện thông báo |
| Nhận một broadcast nhỏ | BroadcastReceiver xử lý nhanh/schedule work | Receiver không phải nơi giữ tác vụ dài |

### WorkManager cũng có long-running Worker

WorkManager có thể hỗ trợ tác vụ chạy lâu và cung cấp foreground notification khi thích hợp. Tuy nhiên cơ chế long-running foreground work **vẫn chịu các quy tắc FGS** trên các phiên Android liên quan, không phải cách bỏ qua hạn chế khởi chạy, loại hoặc quyền.

### User-initiated data transfer job (UIDT)

Với các phiên Android hỗ trợ, các công việc truyền dữ liệu lớn **được người dùng chủ động khởi tạo** có thể phù hợp hơn với `JobScheduler` dạng user-initiated data transfer. Nó có yêu cầu riêng về điều kiện khởi tạo, notification, API và lifecycle. Không nhầm UIDT với mọi `JobScheduler` job hay với `WorkManager` thông thường.

**Quyết định:** ví dụ dưới dùng FGS `dataSync` để học đúng loại, thông báo và lifecycle. Khi triển khai sản phẩm thật, hãy đánh giá lại UIDT/WorkManager theo phiên Android và yêu cầu tải tệp.

## 4. Một kịch bản xuyên suốt

Ứng dụng đã lưu nội dung và trạng thái upload vào Room:

```text
User: account A
Attachment: attachment-51
Filename: report.pdf (150 MB)
Local state: READY_TO_UPLOAD
Remote state: chưa được server xác nhận
```

Người dùng bấm **“Tải lên ngay”** khi màn hình ứng dụng đang mở.

1. ViewModel gọi use case để tạo/cập nhật một transfer record trong Room.
2. Giao diện khởi động FGS theo điều kiện được phép.
3. Service lập tức tạo notification **“Đang tải tệp đính kèm”** và chuyển vào foreground.
4. Coroutine chuyển dữ liệu, gửi progress lên Room/notification ở nhịp hợp lý.
5. Người dùng có thể chạm notification để quay về màn hình tiến độ hoặc chọn Hủy.
6. Khi server xác nhận upload hoàn tất, repository ghi ACK vào Room.
7. Service cập nhật thông báo kết quả hoặc thay bằng trạng thái phù hợp, rời foreground và tự dừng.

Nếu mạng mất, process bị kill hoặc service bị hệ điều hành dừng, **không được đánh mất record trong Room**. Khi có đường khôi phục được phép, ứng dụng có thể tiếp tục từ checkpoint đã được server xác nhận.

### Sơ đồ

```mermaid
flowchart TD
    UI["Compose: người dùng chọn Tải lên"] --> VM["ViewModel/use case"]
    VM --> DB["Room: transfer record + session/idempotency"]
    DB --> START["Khởi chạy FGS từ ngữ cảnh hợp lệ"]
    START --> FGS["Service: startForeground + notification"]
    FGS --> API["Upload với network protocol"]
    API --> CHECK{"Server ACK?"}
    CHECK -- "Có" --> COMMIT["Room: COMPLETED"]
    CHECK -- "Chưa" --> PAUSE["Room: PENDING/FAILED_RETRYABLE"]
    COMMIT --> STOP["Dừng FGS"]
    PAUSE --> STOP
    STOP --> RECOVER["WorkManager/UIDT/ý định user tùy chính sách"]
```

**Không coi FGS là kho lưu ý định upload**: Service là một quá trình thực thi, Room giữ dữ liệu cần khôi phục.

## 5. Foreground service type là gì?

Từ các phiên Android hiện đại, FGS phải khai báo **loại tác vụ phù hợp** với công việc đang làm. Loại không chỉ là tên để hệ thống trình bày: Android dùng nó để áp các quy định/quyền tương ứng.

Ví dụ các loại thường gặp:

| `foregroundServiceType` | Công việc phù hợp (ví dụ) | Điều cần chú ý |
| --- | --- | --- |
| `dataSync` | Upload/download dữ liệu, backup/restore khi trường hợp FGS được phép | Loại truyền dữ liệu, không phải mọi công việc nền |
| `mediaPlayback` | Phát audio/video đang diễn ra cho người dùng | Notification/media session/điều khiển hợp lý |
| `location` | Điều hướng/theo dõi vị trí theo tính năng có phép | Quyền location và giới hạn while-in-use |
| `microphone` | Ghi âm đang diễn ra | Runtime permission mic, FGS prerequisites và bảo mật |
| `camera` | Tính năng quay/ghi hình cần camera | Quyền camera và hạn chế khởi chạy từ background |
| `connectedDevice` | Giao tiếp thiết bị ngoài được phép | Điều kiện kết nối/quyền thiết bị tùy phương thức |
| `mediaProjection` | Chia sẻ/ghi màn hình với consent người dùng | Cần quy trình cấp quyền media projection |
| `phoneCall` | Công việc liên quan cuộc gọi theo điều kiện riêng | Không chọn chỉ để giữ app sống |
| `health` | Công việc sức khỏe/fitness có nhu cầu tương ứng | Quyền, sensor và chính sách dữ liệu |
| `remoteMessaging` | Chức năng truyền tin nhắn giữa thiết bị theo phạm vi loại | Không thay thế push notification thông thường |
| `shortService` | Tác vụ rất ngắn, có giới hạn thời gian chặt | Không dùng để upload lâu; có quy tắc riêng |
| `specialUse` | Trường hợp đặc biệt thỏa yêu cầu nền tảng/Play | Phải nêu subtype/lý do hợp lệ, dễ bị rà soát |
| `systemExempted` | Trường hợp thuộc diện ngoại lệ hệ thống | Không phải loại để app thường né hạn chế |
| `mediaProcessing` | Công việc xử lý media phù hợp trên phiên Android hỗ trợ | Hạn chế thời gian/phiên bản có thể áp dụng |

Danh sách trên là **định hướng**, không phải bảng quyền đầy đủ cho mọi API level. Những loại mới được bổ sung theo phiên Android; trước khi dùng phải đảm bảo `compileSdk` và `targetSdk` phù hợp, Manifest hợp lệ và tất cả runtime prerequisites của loại đó.

### Chọn loại theo hành động thật

Ví dụ app sổ tay tải tệp đính kèm lên server: `dataSync` có thể hợp lý.

Nếu service vừa tải tệp vừa ghi âm, **không** gắn thêm `microphone` “cho dự phòng”. Chỉ khai báo/kích hoạt đúng loại đang thực hiện và đáp ứng đầy đủ quyền tương ứng. Một service có thể khai báo nhiều type nếu thực sự cần, nhưng phải xét khi nào kích hoạt từng bitmask.

## 6. Loại type KHÔNG phải nhãn để né quyền

Một số anti-pattern:

- App theo dõi vị trí nhưng khai báo `dataSync` vì muốn tránh quyền location.
- App chạy vô hạn để ping server nhưng gắn `mediaPlayback` dù không phát media.
- App upload file 2 giờ nhưng dùng `shortService` vì thấy tên đơn giản.
- App ghi âm nền nhưng chỉ xin `FOREGROUND_SERVICE` và không đáp ứng quyền microphone.
- App khai báo `specialUse` chung chung mà không chứng minh trường hợp hợp lệ.

**Hệ điều hành và chính sách Google Play quan tâm đến hoạt động thực tế.** Một type không phù hợp có thể gây lỗi chạy, bị từ chối khi phát hành hoặc làm sai cam kết riêng tư với người dùng.

### Khi chưa biết type

Hãy phân tích:

1. Tác vụ có thật sự cần FGS không?
2. Người dùng có chủ động khởi tạo/đang nhận biết hoạt động không?
3. Loại nào mô tả chính xác tài nguyên/tác vụ đang dùng?
4. Phiên Android/targetSdk đặt những điều kiện nào?
5. Có giải pháp WorkManager/UIDT/API chuyên dụng tốt hơn không?

Không tự chọn type “tổng quát” chỉ để cho code biên dịch.

## 7. Các cấp Android làm thay đổi thiết kế

| Mốc Android | Ý nghĩa cần lưu ý |
| --- | --- |
| **Android 8.0 (API 26)** | Notification channel và hạn chế background service; bắt đầu FGS qua cơ chế thích hợp rồi kịp đưa vào foreground |
| **Android 9 (API 28)** | Có yêu cầu khai báo quyền FGS chung cho trường hợp áp dụng |
| **Android 10 (API 29)** | Bắt đầu có mô hình `foregroundServiceType` áp dụng tùy type |
| **Android 12 (API 31)** | Hạn chế **khởi động FGS từ background**; có ngoại lệ được định nghĩa, không thể gọi tùy ý |
| **Android 13 (API 33)** | Quyền runtime `POST_NOTIFICATIONS` cho notification; quy tắc thông báo FGS đặc biệt |
| **Android 14 (API 34)** | Kiểm soát type và quyền FGS loại cụ thể mạnh hơn khi target API tương ứng; một số type cần runtime prerequisites tại thời điểm tạo |
| **Android 15 (API 35)** | Bổ sung hạn chế thời gian cho một số loại FGS như `dataSync`/`mediaProcessing` trong trường hợp áp dụng; hạn chế khởi chạy từ một số sự kiện nền |
| **Android mới hơn** | Quota/lifecycle/chính sách có thể tiếp tục thay đổi; phải thử trên thiết bị và targetSdk thực |

**Tránh dùng bảng này làm thay thế tài liệu chính thức.** Nó là roadmap giúp người học biết vị trí cần tra trước khi phát hành. Quy định có thể phụ thuộc đồng thời **OS version**, **target SDK**, **loại FGS**, **ngữ cảnh khởi chạy** và **tình trạng quyền**.

## 8. AndroidManifest: quyền chung, quyền type và service

Ví dụ minh họa cho `dataSync`:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission
        android:name="android.permission.INTERNET" />

    <uses-permission
        android:name="android.permission.FOREGROUND_SERVICE" />

    <uses-permission
        android:name="android.permission.FOREGROUND_SERVICE_DATA_SYNC" />

    <uses-permission
        android:name="android.permission.POST_NOTIFICATIONS" />

    <application>
        <service
            android:name=".transfer.AttachmentUploadService"
            android:exported="false"
            android:foregroundServiceType="dataSync" />
    </application>
</manifest>
```

Đây là **đoạn Manifest minh họa** cho một dự án có cấu trúc class đúng với tên `.transfer.AttachmentUploadService`. Trong Manifest thật, giữ nguyên các thuộc tính `application` khác của app; không sao chép một thẻ `<application>` thứ hai.

### Vai trò từng dòng

- `INTERNET`: cho phép dùng network trong ứng dụng, **không phải** quyền FGS.
- `FOREGROUND_SERVICE`: quyền chung cho foreground service theo các API áp dụng.
- `FOREGROUND_SERVICE_DATA_SYNC`: quyền theo loại `dataSync` trên các phiên áp dụng, đặc biệt với ứng dụng target Android 14+.
- `POST_NOTIFICATIONS`: quyền runtime đối với thông báo từ Android 13 trở lên, **không phải** nút bật/tắt quyền khởi tạo mọi FGS.
- `android:exported="false"`: thành phần chỉ dùng nội bộ, giảm rủi ro app bên ngoài khởi chạy bằng Intent tùy ý.
- `android:foregroundServiceType="dataSync"`: tuyên bố **loại tác vụ thực sự**.

### Không thiếu type permission trên Android 14+

Một app target Android 14+ dùng FGS `dataSync` cần khai báo type phù hợp và quyền tương ứng. Sai cấu hình có thể dẫn đến `SecurityException` hoặc lỗi foreground-service type khi bắt đầu, tùy nguyên nhân và phiên nền tảng.

Đừng catch rồi bỏ qua `SecurityException` và tiếp tục chạy upload như một service nền thông thường: điều đó không làm tác vụ hợp lệ hơn.

## 9. Tách manifest của `location` hoặc `microphone`

Khi chọn loại nhạy cảm, quyền FGS type **không thay thế** runtime permission cần thiết.

Ví dụ dịch vụ dẫn đường:

```xml
<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE" />

<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE_LOCATION" />

<uses-permission
    android:name="android.permission.ACCESS_FINE_LOCATION" />

<service
    android:name=".navigation.NavigationService"
    android:exported="false"
    android:foregroundServiceType="location" />
```

Đoạn `<service>` phải đặt trong `<application>` của Manifest thực. Nếu ứng dụng muốn vị trí chính xác, phải xử lý permission runtime theo tính năng; cũng có thể cân nhắc `ACCESS_COARSE_LOCATION` tùy yêu cầu. **Quyền vị trí khi app foreground** và quyền nền là các chính sách khác nhau.

### Hạn chế while-in-use

Với microphone, camera, location và một số loại khác, hệ thống có thể kiểm tra quyền **đang có hiệu lực trong thời điểm khởi tạo**, không chỉ permission flag được cấp từ trước. Vì vậy:

- Xin permission trước khi thực sự sử dụng tài nguyên.
- Khởi tạo từ UI đang foreground hoặc trường hợp ngoại lệ được phép.
- Không giả định có quyền “while in use” là có thể khởi chạy FGS từ background tùy lúc.
- Không dùng `BOOT_COMPLETED` làm đường lách để bật camera/micro/location sau khi reboot.

### Media projection

Ghi màn hình có **luồng consent và token media projection** riêng. Khai báo `mediaProjection` không tự cho phép capture màn hình. Thiết kế phải nhận consent phù hợp, không dùng một permission trong Manifest như quyền vĩnh viễn.

## 10. Khởi chạy từ màn hình người dùng chủ động

Ví dụ trong Activity/host, sau khi một record upload hợp lệ được tạo trong Room:

```kotlin
import android.content.Context
import android.content.Intent
import androidx.core.content.ContextCompat

fun requestUserUploadNow(
    context: Context,
    transferId: String
) {
    require(transferId.isNotBlank())

    val intent = Intent(
        context,
        AttachmentUploadService::class.java
    ).apply {
        action = AttachmentUploadService.ACTION_START
        putExtra(
            AttachmentUploadService.EXTRA_TRANSFER_ID,
            transferId
        )
    }

    ContextCompat.startForegroundService(
        context,
        intent
    )
}
```

**Điều kiện tiên quyết:** gọi từ một bối cảnh khởi chạy được Android cho phép, ví dụ hành động người dùng khi màn hình app còn foreground. `startForegroundService` **không** cho phép mọi ứng dụng chạy nền tự ý tạo FGS.

### Bắt đầu kịp thời

Sau khi service được khởi chạy qua `startForegroundService`, code phải **đưa service vào foreground trong khoảng thời gian ngắn do hệ thống quy định**, không trì hoãn bởi hàng loạt I/O/Room/network trước đó.

Trật tự sai:

```kotlin
override fun onStartCommand(
    intent: Intent?,
    flags: Int,
    startId: Int
): Int {
    // SAI: thao tác mạng dài trước khi startForeground.
    blockingUploadLargeFile()
    startForeground(NOTIFICATION_ID, buildNotification())
    return START_NOT_STICKY
}
```

Trật tự đúng:

```text
User action → có record local hợp lệ
  → request FGS
  → Service tạo channel + notification nhỏ, hợp lệ
  → ServiceCompat.startForeground(...) kịp thời
  → mới thực hiện upload dài trong coroutine
```

### Không đồng nhất “đã gọi startForegroundService” với “đã chạy hợp lệ”

App có thể gặp exception do bối cảnh khởi chạy, thiếu permission, sai type, vấn đề notification hoặc quyền while-in-use. Cần có UX xử lý lỗi, giữ transfer record và cho người dùng biết không thể bắt đầu ngay; đừng báo “đang tải” khi FGS chưa bắt đầu.

## 11. Khởi chạy từ background: hạn chế quan trọng

Android 12+ giới hạn nhiều trường hợp bắt đầu FGS khi ứng dụng đang ở background. Những tình huống khởi tạo được miễn trừ phải có cơ sở trong quy định hệ điều hành, không được tự suy “đây là công việc quan trọng nên luôn được phép”.

Một lời gọi có thể ném:

```kotlin
// Có thể xảy ra khi start FGS từ background không được phép:
// android.app.ForegroundServiceStartNotAllowedException
```

### Hành vi đúng khi không thể start ngay

- Giữ ý định upload và checkpoint trong Room.
- Không thử gọi lại mỗi vài mili giây để vượt kiểm soát.
- Nếu tác vụ có thể trì hoãn, dùng WorkManager/UIDT theo điều kiện được hỗ trợ.
- Nếu cần người dùng khởi tạo từ UI, hiển thị nút **“Tiếp tục tải lên”** khi app foreground.
- Nếu có ngoại lệ Android cho phép trong trường hợp cụ thể, dùng đúng cơ chế/permission và giải thích trong UX.

### BroadcastReceiver không tự cấp quyền FGS

Khi nhận `BOOT_COMPLETED`, đổi mạng hoặc broadcast hệ thống:

- Receiver nên xử lý nhanh, không upload lâu ngay trong `onReceive`.
- Không coi `goAsync()` là quyền giữ receiver chạy vô hạn.
- Không tạo FGS từ một broadcast chỉ vì callback vừa chạy; các hạn chế background-start và type-specific vẫn áp dụng.
- Một số loại FGS còn có hạn chế riêng khi khởi chạy từ `BOOT_COMPLETED` trên các phiên Android mới.

**Quy tắc:** broadcast là tín hiệu, không phải sự cho phép vô điều kiện bắt đầu foreground service.

## 12. Notification là một phần của hợp đồng FGS

Một foreground service không nên hiển thị thông báo chung chung:

> “Ứng dụng đang chạy…”

Người dùng cần biết:

- **Điều gì** đang diễn ra: tải lên tệp đính kèm.
- **Với tài nguyên nào** ở mức đủ hiểu nhưng không lộ thông tin nhạy cảm.
- **Trạng thái**: chuẩn bị, đang tải, chờ hoàn tất, hoàn tất, không thể tiếp tục.
- **Tiến độ** nếu đo đáng tin, hoặc spinner không xác định nếu chưa có số.
- **Điều hướng**: chạm notification mở màn hình upload.
- **Hành động**: hủy/tạm dừng nếu tác vụ hỗ trợ và có thể làm an toàn.

### Bảng thông điệp

| Trạng thái | Title | Text | Progress |
| --- | --- | --- | --- |
| Đang chuẩn bị | “Đang chuẩn bị tải lên” | “Kiểm tra tệp đính kèm” | Indeterminate |
| Đang chuyển dữ liệu | “Đang tải tệp đính kèm” | “42% đã chuyển” | Determinate |
| Chờ server xác nhận | “Đang hoàn tất tải lên” | “Đợi máy chủ xác nhận” | Indeterminate/100% bytes sent nhưng chưa ACK |
| Hoàn tất đã ACK | “Tải lên hoàn tất” | “Tệp đã được lưu trên máy chủ” | Không hiển thị thanh tải đang chạy |
| Mất mạng/đã ngắt tác vụ | “Tải lên tạm gián đoạn” | “Có thể tiếp tục sau” | Không giả vờ đang tiến triển |
| Người dùng hủy | “Đã yêu cầu hủy tải lên” hoặc trạng thái chính xác | “Đang xử lý việc dừng” | Không báo hủy hoàn tất khi server còn xử lý |

**Không báo “Đã đồng bộ” chỉ vì upload đã ghi hết bytes vào socket.** Cần ACK theo hợp đồng server và commit local state phù hợp.

## 13. Tạo notification channel cho Android 8+

Từ Android 8 (API 26), notification cần channel.

```kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

const val UPLOAD_CHANNEL_ID = "active_attachment_upload"

fun createUploadChannel(context: Context) {
    if (Build.VERSION.SDK_INT <
        Build.VERSION_CODES.O
    ) return

    val manager =
        context.getSystemService(
            NotificationManager::class.java
        )

    val channel = NotificationChannel(
        UPLOAD_CHANNEL_ID,
        "Tải lên tệp đính kèm",
        NotificationManager.IMPORTANCE_LOW
    ).apply {
        description =
            "Hiển thị tiến độ của lần tải lên bạn đã bắt đầu"
    }

    manager.createNotificationChannel(channel)
}
```

### Vì sao `IMPORTANCE_LOW`?

Notification của một tác vụ kéo dài không nên liên tục làm phiền bằng âm thanh hoặc heads-up, nhưng cần hiện diện theo yêu cầu FGS. Dùng importance đủ để hiển thị hoạt động và hạn chế gây khó chịu; **không chọn `IMPORTANCE_NONE` để cố ẩn FGS**.

Sau khi channel đã được tạo, người dùng có thể tự thay đổi hành vi của channel trong cài đặt. App không thể cứ gọi `createNotificationChannel` lần nữa để ghi đè mọi lựa chọn người dùng.

### Những việc không nên làm

- Tạo channel mới mỗi lần cập nhật %.
- Dùng channel ID ngẫu nhiên cho cùng loại công việc.
- Đặt title một cách mơ hồ hoặc tiết lộ nội dung ghi chú nhạy cảm.
- Cập nhật notification hàng chục lần/giây gây I/O và giật UI.
- Cố làm FGS “vô hình” để chạy mã ngoài tầm nhìn người dùng.

## 14. Android 13: POST_NOTIFICATIONS khác quyền khởi chạy FGS

Android 13 (API 33) có quyền runtime:

```xml
<uses-permission
    android:name="android.permission.POST_NOTIFICATIONS" />
```

Ứng dụng nên xin quyền ở thời điểm hợp lý nếu muốn thông báo xuất hiện trong khu vực notification và chức năng cần thiết, nhưng:

**`POST_NOTIFICATIONS` không phải điều kiện luôn phải được cấp trước khi app được phép khởi chạy FGS.** Trong các trường hợp quyền notification bị từ chối, thông báo gắn FGS vẫn chịu cơ chế hiển thị đặc biệt của hệ thống, chẳng hạn người dùng có thể thấy hoạt động trong khu vực quản lý tác vụ đang chạy; nó không đồng nghĩa app có quyền bỏ notification hoặc ngừng gọi `startForeground`.

### Hai câu hỏi riêng

1. App **được phép khởi chạy FGS loại này** từ context hiện tại không?
2. Hệ thống/user **cho phép thông báo xuất hiện ở bề mặt nào**?

Quyền thông báo ảnh hưởng trải nghiệm hiển thị; type/foreground-start restrictions vẫn phải thỏa. Không gộp tất cả vào một boolean `hasNotificationPermission`.

### Mẫu kiểm tra trạng thái quyền

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat

fun canPostNotifications(context: Context): Boolean {
    if (Build.VERSION.SDK_INT <
        Build.VERSION_CODES.TIRAMISU
    ) return true

    return ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.POST_NOTIFICATIONS
    ) == PackageManager.PERMISSION_GRANTED
}
```

Hàm này chỉ kiểm **quyền hiển thị notification** theo API Android 13+, không kiểm đủ mọi điều kiện để start FGS. Cần Activity Result API để xin quyền runtime ở UI khi hợp lý, và phải xử lý nếu người dùng từ chối.

## 15. Notification cần small icon, mục tiêu và hành động rõ

Ví dụ tạo notification với:

- `R.drawable.ic_upload_small`: icon đơn sắc thích hợp ở status bar, **cần tạo resource thật** trong dự án.
- Nội dung không tự động lộ tên file nếu tên nhạy cảm.
- `PendingIntent.getActivity` để quay lại màn hình tiến độ.
- `PendingIntent.getService` để gửi hành động hủy tới service nội bộ.
- `setOnlyAlertOnce(true)` để cập nhật tiến độ không gây chuông liên tục.
- `setOngoing(true)` khi tác vụ thật sự đang diễn ra.
- Progress có determinate/indeterminate tùy số liệu.

### Build notification

```kotlin
import android.app.Notification
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationCompat

fun buildUploadNotification(
    context: Context,
    transferId: String,
    percent: Int?
): Notification {
    val openIntent = Intent(
        context,
        MainActivity::class.java
    ).apply {
        action = "app.action.OPEN_TRANSFER"
        putExtra(
            AttachmentUploadService.EXTRA_TRANSFER_ID,
            transferId
        )
    }

    val openPendingIntent =
        PendingIntent.getActivity(
            context,
            101,
            openIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or
                PendingIntent.FLAG_IMMUTABLE
        )

    val cancelIntent = Intent(
        context,
        AttachmentUploadService::class.java
    ).apply {
        action = AttachmentUploadService.ACTION_CANCEL
        putExtra(
            AttachmentUploadService.EXTRA_TRANSFER_ID,
            transferId
        )
    }

    val cancelPendingIntent =
        PendingIntent.getService(
            context,
            102,
            cancelIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or
                PendingIntent.FLAG_IMMUTABLE
        )

    val builder = NotificationCompat.Builder(
        context,
        UPLOAD_CHANNEL_ID
    )
        .setSmallIcon(R.drawable.ic_upload_small)
        .setContentTitle("Đang tải tệp đính kèm")
        .setContentText(
            percent?.let { "Đã chuyển $it%" }
                ?: "Đang chuẩn bị tải lên"
        )
        .setContentIntent(openPendingIntent)
        .setOnlyAlertOnce(true)
        .setOngoing(true)
        .setPriority(NotificationCompat.PRIORITY_LOW)
        .addAction(
            R.drawable.ic_cancel_small,
            "Hủy",
            cancelPendingIntent
        )

    if (percent == null) {
        builder.setProgress(0, 0, true)
    } else {
        builder.setProgress(
            100,
            percent.coerceIn(0, 100),
            false
        )
    }

    return builder.build()
}
```

`MainActivity`, các icon và tên package là **thành phần dự án cần có**, không phải API framework có sẵn. Mã minh họa một upload đang chạy; nếu đồng thời có nhiều transfer, cần phân biệt notification ID, request code và `PendingIntent` identity phù hợp.

### Cảnh báo về PendingIntent identity

Với nhiều tệp, chỉ đổi `putExtra("transferId", ...)` chưa chắc tạo ra các PendingIntent khác nhau: cơ chế so sánh Intent cho `PendingIntent` không coi extras là một phần identity. Nếu cùng request code/Intent identity với `FLAG_UPDATE_CURRENT`, request mới có thể ghi đè extras và action Cancel cũ tác động **nhầm tệp**.

Cách xử lý: dùng request code ổn định riêng theo transfer (với collision policy) hoặc `Intent.data` duy nhất/an toàn cho mỗi transfer, và kiểm tra ID trong service. Đừng dùng một ID cố định cho nhiều upload chạy song song.

## 16. Foreground notification và quyền riêng tư

Tên ghi chú có thể chứa thông tin như “Hồ sơ sức khỏe”, “Mã khôi phục” hoặc dữ liệu cá nhân. Khi thiết bị khóa, thông báo có thể lộ nội dung.

### Nguyên tắc

- Tiêu đề có ích nhưng không vượt quá mức dữ liệu người dùng đã chấp thuận hiển thị.
- Có thể hiển thị “Đang tải một tệp đính kèm” thay vì tên file thật.
- Không đưa access token, path bí mật, full HTTP error hay note body vào notification.
- Khi có nhiều tài khoản, không hiện nội dung tài khoản A trong notification của phiên B nếu chính sách không cho phép.
- Dùng `setVisibility(NotificationCompat.VISIBILITY_PRIVATE)` khi phù hợp; thử nghiệm cách hệ thống hiển thị trên lock screen.
- Notification action phải được xử lý bởi component có quyền hạn phù hợp và kiểm tra transfer/account ID ở tầng repository.
- Không có lựa chọn “ẩn hoàn toàn notification” rồi tiếp tục tự nhận mình chạy FGS hợp lệ.

### Tiến độ phải trung thực

`percent = bytesSent/totalBytes` có thể chỉ chứng minh client đã gửi bytes tới socket, **không phải server đã lưu**. Có thể dùng 0–95% cho giai đoạn truyền và một giai đoạn “Đang xác nhận” riêng, hoặc diễn đạt rõ “42% dữ liệu đã truyền” cho đến ACK. Đừng ép progress lên 100% và báo hoàn tất trước server xác nhận.

## 17. ServiceCompat.startForeground và bitmask loại tác vụ

AndroidX Core có `ServiceCompat.startForeground` để hỗ trợ sử dụng foreground type trên những API tương thích.

```kotlin
import android.content.pm.ServiceInfo
import androidx.core.app.ServiceCompat

ServiceCompat.startForeground(
    service,
    UPLOAD_NOTIFICATION_ID,
    buildUploadNotification(
        service,
        transferId,
        null
    ),
    ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
)
```

### Quy tắc

- `service` phải là một instance `Service` đang trong lifecycle hợp lệ.
- `UPLOAD_NOTIFICATION_ID` là ID ổn định, khác `0`, dành cho thông báo ongoing của service.
- Type truyền vào phải phù hợp type khai báo trong Manifest và các prerequisites tương ứng.
- Bắt đầu foreground **trước** tác vụ network dài.
- Nếu sử dụng nhiều type ở các giai đoạn khác nhau, logic bitmask/phân quyền phải được thiết kế theo hoạt động thực tế.

**Không dùng `ServiceInfo.FOREGROUND_SERVICE_TYPE_NONE` làm cách “khỏi chọn type” trên các phiên Android yêu cầu type rõ ràng.**

## 18. Mẫu Service có coroutine và dừng sau khi hoàn thành

Để tránh rối với hạ tầng upload cụ thể, ví dụ tách **TransferEngine**: engine phải đọc transfer record trong Room, thực thi network, cập nhật trạng thái/ACK có điều kiện và không xóa dữ liệu khi bị hủy.

### Hợp đồng TransferEngine

```kotlin
interface TransferEngine {
    suspend fun upload(
        transferId: String,
        onProgress: (sent: Long, total: Long) -> Unit
    )

    suspend fun requestCancel(
        transferId: String
    )
}
```

Một app thật có thể cung cấp engine qua DI. Để ví dụ service dễ nhìn, giả định Application có reference tới engine:

```kotlin
import android.app.Application

class NotesApplication : Application() {
    lateinit var transferEngine: TransferEngine
        private set

    override fun onCreate() {
        super.onCreate()
        // Dự án thật khởi tạo bằng DI/repository/HTTP client.
        transferEngine = createTransferEngine()
    }

    private fun createTransferEngine(): TransferEngine {
        TODO("Kết nối DI/repository thật của ứng dụng")
    }
}
```

`TODO` cố ý chỉ ra integration point, **không phải mã ứng dụng hoàn chỉnh**. Không chạy ví dụ Application cho đến khi cung cấp engine thật. Với Hilt hoặc WorkerFactory, kiến trúc khởi tạo có thể khác.

### Service Kotlin

```kotlin
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.IBinder
import androidx.core.app.ServiceCompat
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class AttachmentUploadService : Service() {

    companion object {
        const val ACTION_START =
            "app.action.START_ATTACHMENT_UPLOAD"
        const val ACTION_CANCEL =
            "app.action.CANCEL_ATTACHMENT_UPLOAD"
        const val EXTRA_TRANSFER_ID = "transferId"

        private const val NOTIFICATION_ID = 2401
    }

    private val scope = CoroutineScope(
        SupervisorJob() + Dispatchers.IO
    )
    private val engine: TransferEngine
        get() = (application as NotesApplication).transferEngine

    private var activeTransferId: String? = null
    private var activeJob: Job? = null
    private var latestStartId: Int = 0

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(
        intent: Intent?,
        flags: Int,
        startId: Int
    ): Int {
        latestStartId = startId
        val transferId = intent?.getStringExtra(
            EXTRA_TRANSFER_ID
        )?.takeIf { it.isNotBlank() }

        if (transferId == null) {
            stopSelfResult(startId)
            return START_NOT_STICKY
        }

        when (intent.action) {
            ACTION_START -> startUpload(
                transferId,
                startId
            )

            ACTION_CANCEL -> requestCancel(
                transferId
            )

            else -> stopSelfResult(startId)
        }

        return START_NOT_STICKY
    }

    private fun startUpload(
        transferId: String,
        startId: Int
    ) {
        // Bài này minh họa một transfer tại một thời điểm.
        if (activeJob?.isActive == true) return

        createUploadChannel(this)

        ServiceCompat.startForeground(
            this,
            NOTIFICATION_ID,
            buildUploadNotification(
                this,
                transferId,
                percent = null
            ),
            ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
        )

        activeTransferId = transferId
        activeJob = scope.launch {
            try {
                engine.upload(transferId) { sent, total ->
                    if (total > 0L) {
                        val percent =
                            ((sent.toDouble() / total) *
                                100.0).toInt()
                                .coerceIn(0, 100)

                        val manager = getSystemService(
                            NotificationManager::class.java
                        )
                        manager.notify(
                            NOTIFICATION_ID,
                            buildUploadNotification(
                                this@AttachmentUploadService,
                                transferId,
                                percent
                            )
                        )
                    }
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                // Engine phải lưu lỗi/thất bại nghiệp vụ vào
                // Room trước khi bỏ lượt. Không nuốt lỗi
                // rồi báo COMPLETED.
                reportTransferError(transferId, error)
            } finally {
                withContext(
                    NonCancellable + Dispatchers.Main
                ) {
                    ServiceCompat.stopForeground(
                        this@AttachmentUploadService,
                        ServiceCompat.STOP_FOREGROUND_REMOVE
                    )
                    // Một ACTION_CANCEL có thể đã tạo startId mới.
                    stopSelfResult(latestStartId)
                }
            }
        }
    }

    private fun requestCancel(transferId: String) {
        scope.launch {
            try {
                // Ghi ý định hủy vào Room trước khi yêu cầu
                // coroutine gửi mạng dừng.
                engine.requestCancel(transferId)

                if (activeTransferId == transferId) {
                    activeJob?.cancel()
                }
            } finally {
                withContext(
                    NonCancellable + Dispatchers.Main
                ) {
                    if (activeJob?.isActive != true) {
                        ServiceCompat.stopForeground(
                            this@AttachmentUploadService,
                            ServiceCompat.STOP_FOREGROUND_REMOVE
                        )
                        stopSelfResult(latestStartId)
                    }
                }
            }
        }
    }

    private fun reportTransferError(
        transferId: String,
        error: Exception
    ) {
        // Hook minh họa cho logging tối thiểu, không chứa
        // token/file content. Engine nên persist state.
    }

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }
}
```

### Ranh giới của đoạn mã

Đây là **skeleton học tập**, không phải implementation sẵn sàng phát hành:

- `TransferEngine.upload` phải ghi trạng thái, claim/ACK, checkpoint và phân loại lỗi Room trước khi cho Service kết thúc. `reportTransferError` chỉ là hook minh họa, không thay persistence.
- Service minh họa **một transfer đang chạy**. Một `ACTION_START` mới đến khi job khác đang chạy cần được queue/điều phối đúng, không đơn giản bỏ qua.
- Cần giới hạn tần suất `manager.notify` (ví dụ theo thời gian hoặc số %), không cập nhật mỗi vài byte.
- `ACTION_CANCEL` chỉ là yêu cầu hủy. Việc server đã nhận payload hay chưa cần xử lý với protocol idempotency/cancel riêng.
- Nếu tiến trình bị kill, `finally` và cleanup `NonCancellable` **không được bảo đảm chạy**; Room và recovery mới là nguồn sự thật.
- Khi `startForeground` thất bại do exception, cần một error boundary bên ngoài call/host để báo lỗi và không tiếp tục upload; ví dụ không catch nhằm không che cấu hình sai.
- `START_NOT_STICKY` không yêu cầu hệ thống tự recreate service sau process kill. App phải có cơ chế phục hồi transfer record bằng scheduler hoặc action hợp lệ khác.
- Thông báo đang chạy không tự trở thành notification “Đã tải xong”: production nên quyết định cập nhật notification hoàn tất theo yêu cầu UX trước/sau khi rời FGS, không báo hoàn tất trước ACK.
- Class `NotesApplication` cần đăng ký trong Manifest nếu dùng như ví dụ, và cần engine triển khai thực thay `TODO`.

### Vấn đề trong cách update notification

Trong `onProgress`, nếu network gửi 150 MB nhưng total chưa xác định hoặc server ACK chưa có, **không hiển thị 100% là “hoàn tất”**. Hàm build ở trên dùng text “Đã chuyển X%”, nên nó vẫn phân biệt được “đã gửi bytes” với “server đã ACK”. Với giai đoạn sau khi gửi xong, có thể thay text thành “Đang xác nhận trên máy chủ”.

## 19. Đừng làm việc nặng trên main thread của Service

`Service.onStartCommand` chạy theo lifecycle chính của process; không đặt I/O dài trực tiếp vào đó.

Sai:

```kotlin
override fun onStartCommand(
    intent: Intent?,
    flags: Int,
    startId: Int
): Int {
    Thread.sleep(20_000L)
    writeLargeFileSynchronously()
    return START_NOT_STICKY
}
```

Những đoạn `writeLargeFileSynchronously()` là pseudocode để mô tả sai lầm. Nó có thể gây ANR, trì hoãn foreground promotion và ảnh hưởng toàn bộ UI.

Đúng:

1. Nhận Intent và kiểm ID.
2. Tạo notification/foreground kịp thời.
3. Chạy network và I/O bằng coroutine trên dispatcher phù hợp.
4. Giữ checkpoint/ACK Room tách biệt.
5. Chỉ dừng service sau khi trạng thái nghiệp vụ đã được lưu đúng.

**Service không sở hữu một thread riêng** chỉ vì được gọi là “service”. Dùng coroutine giúp hợp tác cancellation nhưng không tự bảo đảm sống sót qua process death.

## 20. Service được start nhiều lần: không tạo lệnh trùng

Người dùng có thể nhấn nút hai lần hoặc gửi ACTION_START khi service chưa hoàn thành:

```text
T0: user nhấn Upload attachment-51
T1: app lưu transfer record và gửi start intent
T2: user nhấn Upload lần nữa
T3: Service nhận startId 2 cho cùng attachment-51
```

Một service không nên tự tạo **hai upload session mới** mỗi lần nhận start intent mà không kiểm trạng thái.

### Hướng giải quyết

- Use case tạo một transfer ID ổn định theo thao tác cụ thể, không tạo UUID mới trên mỗi recomposition.
- Repository từ chối hoặc gộp request trùng theo chính sách.
- Service kiểm `activeTransferId` và trạng thái Room.
- Nếu muốn upload song song, quản lý danh sách upload rõ và các notification ID khác nhau.
- Nếu WorkManager cũng xử lý queue, cả hai dùng chung claim token/lease để **không có hai owner cùng gửi lệnh**.
- Server nhận idempotency key hoặc upload session ID phù hợp.

**Bảo vệ ở UI một mình không đủ**: process restart hoặc một request đến trễ vẫn có thể tạo lệnh trùng nếu repository không có invariant.

## 21. WorkManager và FGS có thể tranh cùng một outbox

Giả sử một tệp đã có transfer record trong Room:

```text
transferId = attachment-51
status = PENDING
```

Người dùng chọn **“Tải lên ngay”** và service bắt đầu. Cùng thời điểm WorkManager được kích hoạt bởi mạng trở lại. Nếu cả hai cùng đọc `status=PENDING` rồi gửi, server có thể nhận **hai upload**.

### Không giải quyết bằng cách “chắc hiếm khi xảy ra”

Cần thiết kế claim:

```text
Room transfer command:
  transferId
  accountId
  operationId
  status: PENDING / IN_FLIGHT / ACKED / BLOCKED
  claimToken
  leaseUntilEpochMillis
  serverUploadSessionId
  lastServerConfirmedOffset
```

FGS và WorkManager **chung một repository**, cùng quy tắc claim atomically:

```mermaid
sequenceDiagram
    participant S as Foreground Service
    participant W as WorkManager
    participant D as Room Transfer DAO
    participant A as API Server
    S->>D: tryClaim(transferId, token-S)
    D-->>S: Claimed
    W->>D: tryClaim(transferId, token-W)
    D-->>W: Rejected - already claimed
    S->>A: Upload with operationId
    A-->>S: ACK
    S->>D: CompleteIfClaimOwned(token-S)
    Note over W: Không có quyền gửi transfer này
```

Nếu Service bị kill mà lease chưa hết, Worker không được giả định queue rỗng: cần **recovery sau lease expiry**, hoặc handoff có transaction rõ ràng.

## 22. Room giữ checkpoint chứ không để Service làm nguồn sự thật

Thiết kế transfer record:

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "attachment_transfers",
    primaryKeys = ["accountId", "transferId"],
    indices = [
        Index(value = ["accountId", "status"]),
        Index(value = ["status", "leaseUntilEpochMillis"])
    ]
)
data class AttachmentTransferEntity(
    val accountId: String,
    val transferId: String,
    val attachmentId: String,
    val operationId: String,
    val localUri: String,
    val serverUploadSessionId: String?,
    val serverConfirmedOffsetBytes: Long,
    val totalBytes: Long?,
    val status: String,
    val claimToken: String?,
    val leaseUntilEpochMillis: Long,
    val updatedAtEpochMillis: Long
)
```

### Vai trò

| Trường | Lý do |
| --- | --- |
| `accountId` | Không dùng token của account B cho file A |
| `transferId` | Định danh thao tác UI/local |
| `operationId` | Idempotency key hoặc correlator ổn định của yêu cầu logic |
| `localUri` | Nguồn file; phải bảo đảm quyền truy cập còn hiệu lực |
| `serverUploadSessionId` | Hỗ trợ upload resume khi backend có giao thức |
| `serverConfirmedOffsetBytes` | Offset **server đã xác nhận**, không phải bytes client gửi |
| `totalBytes` | Có thể null nếu chưa biết kích thước |
| `status` | PENDING, IN_FLIGHT, WAITING_NETWORK, ACKED, CANCEL_REQUESTED... |
| `claimToken` | Chống claim/ACK sai giữa Worker và Service |
| `leaseUntilEpochMillis` | Cho phép phục hồi khi process chết |
| `updatedAtEpochMillis` | Theo dõi và hiển thị trạng thái |

### Không lưu thẳng mọi tệp trong Room

Đối với file lớn, giữ metadata/checkpoint trong Room; nội dung tệp nằm ở storage/URI được quản lý hợp lý. Dùng SAF/grant hoặc copy vào app-private storage bền vững nếu cần tiếp tục sau khi user rời màn hình.

Tệp nằm trong cache tạm có thể bị xóa hoặc URI bị thu hồi quyền khi service chạy sau này. **Notification vẫn xuất hiện không chứng minh source file còn mở được.**

## 23. DAO: claim theo account, checkpoint và ACK có điều kiện

Một `AttachmentUploadService` có thể nhận `transferId` qua Intent, nhưng không được xem Intent là chứng cứ quyền truy cập. Repository phải đọc row theo **account** đã được xác thực, kiểm tra transfer thuộc account nào và claim atomically trước khi gửi.

### DAO minh họa

```kotlin
import androidx.room.Dao
import androidx.room.Query

@Dao
interface AttachmentTransferDao {

    @Query(
        """
        SELECT * FROM attachment_transfers
        WHERE accountId = :accountId
          AND transferId = :transferId
        LIMIT 1
        """
    )
    suspend fun find(
        accountId: String,
        transferId: String
    ): AttachmentTransferEntity?

    @Query(
        """
        UPDATE attachment_transfers
        SET status = 'IN_FLIGHT',
            claimToken = :newToken,
            leaseUntilEpochMillis = :newLease,
            updatedAtEpochMillis = :now
        WHERE accountId = :accountId
          AND transferId = :transferId
          AND (
               status IN ('PENDING', 'WAITING_NETWORK')
               OR (
                    status = 'IN_FLIGHT'
                    AND leaseUntilEpochMillis <= :now
               )
          )
        """
    )
    suspend fun claimIfEligible(
        accountId: String,
        transferId: String,
        newToken: String,
        newLease: Long,
        now: Long
    ): Int

    @Query(
        """
        UPDATE attachment_transfers
        SET serverConfirmedOffsetBytes = :offset,
            updatedAtEpochMillis = :now
        WHERE accountId = :accountId
          AND transferId = :transferId
          AND status = 'IN_FLIGHT'
          AND claimToken = :token
          AND serverConfirmedOffsetBytes <= :offset
        """
    )
    suspend fun checkpointIfOwned(
        accountId: String,
        transferId: String,
        token: String,
        offset: Long,
        now: Long
    ): Int

    @Query(
        """
        UPDATE attachment_transfers
        SET status = 'ACKED',
            claimToken = NULL,
            leaseUntilEpochMillis = 0,
            updatedAtEpochMillis = :now
        WHERE accountId = :accountId
          AND transferId = :transferId
          AND status = 'IN_FLIGHT'
          AND claimToken = :token
        """
    )
    suspend fun ackIfOwned(
        accountId: String,
        transferId: String,
        token: String,
        now: Long
    ): Int

    @Query(
        """
        UPDATE attachment_transfers
        SET status = 'CANCEL_REQUESTED',
            updatedAtEpochMillis = :now
        WHERE accountId = :accountId
          AND transferId = :transferId
          AND status IN ('PENDING', 'WAITING_NETWORK',
                         'IN_FLIGHT')
        """
    )
    suspend fun requestCancel(
        accountId: String,
        transferId: String,
        now: Long
    ): Int
}
```

### Giới hạn cần hiểu

- `checkpointIfOwned` chỉ kiểm offset **không đi lùi**. Repository còn phải kiểm offset không âm, không vượt tổng kích thước (nếu biết), và đúng upload session trên server.
- `claimIfEligible` không tự bảo đảm thứ tự giữa nhiều file cùng note. Quy tắc đó thuộc coordinator.
- `ackIfOwned` chỉ nên gọi sau khi **server đã trả kết quả cuối cùng hợp lệ**; không coi “socket write hoàn tất” là ACK.
- Lệnh `requestCancel` đặt status theo ý định người dùng; server có thể đã commit, vì vậy cần reconcile để biết cancellation thực sự thành công hay upload đã hoàn tất.
- Nếu service và Worker cùng dùng một row, mọi cập nhật nhạy cảm phải kiểm **claim token**, account ID và phiên server phù hợp.

### Ví dụ repo claim trong transaction

```kotlin
import androidx.room.withTransaction
import java.util.UUID

data class TransferClaim(
    val entity: AttachmentTransferEntity,
    val token: String
)

suspend fun claimTransfer(
    db: NotesDatabase,
    accountId: String,
    transferId: String,
    now: Long
): TransferClaim? = db.withTransaction {
    val dao = db.attachmentTransferDao()
    val row = dao.find(accountId, transferId)
        ?: return@withTransaction null

    val token = UUID.randomUUID().toString()
    val updated = dao.claimIfEligible(
        accountId = accountId,
        transferId = transferId,
        newToken = token,
        newLease = now + 120_000L,
        now = now
    )

    if (updated == 1) {
        TransferClaim(row, token)
    } else null
}
```

`NotesDatabase` và `attachmentTransferDao()` là thành phần dự án cần có; ở app đã có Room DB, bổ sung `AttachmentTransferEntity`, DAO và migration. **120 giây là giá trị minh họa**, không phải thời lượng lease tối ưu cho upload lớn. Nếu upload có thể chạy lâu, cần gia hạn lease đúng quyền hoặc cơ chế phiên riêng.

## 24. Resume upload: checkpoint phải dựa vào server

Một file lớn có thể truyền được 80 MB rồi mất kết nối. “Đã gửi 80 MB vào socket” **khác** “server đã lưu 80 MB”.

Nếu protocol upload hỗ trợ resume:

1. Tạo upload session ID ổn định ở server.
2. Chia file thành chunk có ID/offset rõ.
3. Server xác nhận mỗi chunk hoặc offset đã được lưu.
4. Ghi `serverConfirmedOffsetBytes` và session vào Room.
5. Khi Service bị dừng hoặc process chết, lần sau hỏi server **offset thực tế**.
6. Chỉ truyền tiếp từ vị trí server xác nhận, kiểm tính toàn vẹn/checksum.
7. Kết thúc khi server ACK object hoàn chỉnh và app commit trạng thái `ACKED`.

### Sơ đồ tiến độ

```text
File: 150 MB

Client đã gửi bytes qua socket: 90 MB
Server đã ACK checkpoint:        64 MB
Room checkpoint bền vững:         64 MB

→ Khi tiếp tục, không được mặc định bỏ qua 26 MB
  chưa được server xác nhận.
```

### Idempotency

`operationId` hoặc upload session ID phải có ngữ nghĩa ổn định:

- Retry **cùng thao tác logic**: giữ ID phù hợp.
- Nếu user cố ý tạo bản đính kèm mới: tạo operation mới.
- Nếu server trả ACK sau khi client timeout: reconcile session/operation để không tạo file trùng.
- Nếu đổi payload nhưng giữ ID cũ: server nên từ chối mismatch hoặc xử lý theo hợp đồng, không âm thầm coi là cùng request.

**Room + FGS không tạo exactly-once network.** Tính lặp an toàn cần sự hợp tác của server.

## 25. Cập nhật notification theo nhịp hợp lý

Một upload engine có thể gọi `onProgress` hàng nghìn lần. Cập nhật NotificationManager với tần suất ấy sẽ tốn CPU và làm giao diện nhấp nháy.

### Chính sách throttling

Ví dụ chỉ cập nhật khi:

- Ít nhất 1 giây đã qua, **hoặc**
- Tiến độ đổi tối thiểu vài phần trăm, **hoặc**
- Chuyển trạng thái quan trọng: chuẩn bị → tải → chờ xác nhận → kết thúc.

Các ngưỡng là **thông số UX/hiệu năng cần đo**, không phải quy tắc Android bắt buộc.

### Determinate và indeterminate

| Có số đo tin cậy? | Kiểu thông báo |
| --- | --- |
| Có tổng byte và lượng byte được xác nhận | `setProgress(100, percent, false)` |
| Chưa biết kích thước/đang handshake | `setProgress(0, 0, true)` |
| Đã gửi bytes nhưng chờ ACK | Text “Đang xác nhận”, không báo SYNCED |
| Hoàn tất | Bỏ progress, hiển thị kết quả rõ |
| Bị hủy | Không giữ thanh tiến độ như đang chạy |

### Mẫu hàm cho trạng thái hoàn tất

```kotlin
fun buildUploadCompletedNotification(
    context: Context
): android.app.Notification =
    NotificationCompat.Builder(
        context,
        UPLOAD_CHANNEL_ID
    )
        .setSmallIcon(R.drawable.ic_upload_small)
        .setContentTitle("Tải lên hoàn tất")
        .setContentText(
            "Tệp đã được máy chủ xác nhận"
        )
        .setProgress(0, 0, false)
        .setOngoing(false)
        .setAutoCancel(true)
        .setOnlyAlertOnce(true)
        .build()
```

Có thể tạo một notification hoàn tất riêng sau khi kết thúc foreground, tùy trạng thái quyền thông báo và UX. **Không tái dùng một ongoing FGS notification để đánh lừa rằng service vẫn chạy sau khi đã dừng**.

### Khi app có nhiều transfer

Có thể gộp thông tin thành một ongoing summary notification hoặc mỗi transfer một ID tùy UX. Các action phải liên kết chính xác transfer; không dùng một PendingIntent có extras bị cập nhật làm nút Hủy của file X tác động file Y.

## 26. Nút “Hủy” thực sự phải hủy điều gì?

Khi người dùng nhấn Hủy trên thông báo:

1. Hệ thống gửi `ACTION_CANCEL` đến service nội bộ đã khai báo.
2. Service xác minh transfer ID.
3. Repository ghi **CANCEL_REQUESTED** hoặc trạng thái nghiệp vụ tương đương.
4. Coroutine local được yêu cầu hủy/đóng I/O.
5. Nếu server có upload session, gửi cancel/abort theo giao thức khi được phép.
6. App reconcile để phân biệt **đã hủy**, **server đã nhận đủ**, **hủy thất bại**.
7. UI và notification cập nhật theo trạng thái **đã xác minh**.

### Hủy không hoàn tác một request đã tới server

Nếu server đã commit tệp trước khi nhận cancel, local `job.cancel()` không thể làm tệp biến mất một cách thần kỳ. Muốn hủy tác dụng sau commit phải có một operation riêng được server hỗ trợ, có quyền và idempotency.

### Đừng xóa file gốc quá sớm

Với upload ngoại tuyến, file local có thể là bản sao duy nhất. Không xóa file khi người dùng chỉ hủy một **lượt gửi** nếu chưa có chính sách rõ rằng họ muốn xóa cả đính kèm.

### Phân biệt Pause và Cancel

- **Pause**: giữ session/checkpoint và có đường Resume rõ.
- **Cancel transfer**: chấm dứt ý định tải; có thể cần xóa upload session phía server.
- **Delete attachment**: xóa thực thể/tệp, là nghiệp vụ riêng, có thể cần confirmation.

Đừng đặt nút `Hủy` vừa stop Service vừa xóa bản ghi/tệp mà người dùng chưa được giải thích.

## 27. Khi nào gọi stopForeground và stopSelf?

FGS không nên tiếp tục chạy sau khi nghiệp vụ đã kết thúc.

### Luồng hoàn tất

```text
Server ACK
  ↓
Room transaction: ACK + metadata chính xác
  ↓
Tùy UX, hiển thị notification hoàn tất
  ↓
ServiceCompat.stopForeground(... STOP_FOREGROUND_REMOVE)
  ↓
stopSelfResult(startId) / stopSelf theo lifecycle phù hợp
```

Trong service được start nhiều lần, `stopSelfResult(startId)` giúp tránh dừng một service khi có start request mới hơn cần xử lý. Tuy nhiên code phải phối hợp **Job đang chạy + startId**, không chỉ dựa vào một câu lệnh stop.

### Không dừng chỉ vì Activity biến mất

Activity có thể bị tạo lại do cấu hình hoặc người dùng chỉ chuyển app khác. Một upload đã khởi chạy hợp lệ bằng FGS có thể tiếp tục theo policy. Đừng gọi `stopSelf()` từ `onPause()` của Activity khi sản phẩm đã hứa “tải lên tiếp khi bạn chuyển ứng dụng”.

### Khi thất bại

Nếu API lỗi tạm thời và không thể xử lý tiếp trong lượt này, engine ghi trạng thái retryable/pending vào Room rồi FGS dừng. Một cơ chế điều phối phù hợp có thể thử lại; không để notification “Đang tải” mãi khi không còn service hoặc network transfer thực.

## 28. onDestroy và onTaskRemoved không phải cam kết cleanup

Service có lifecycle callback như `onDestroy()`, và một số trường hợp có `onTaskRemoved(...)`. Nhưng hệ thống có thể hủy process theo cách **không cho app thực hiện toàn bộ cleanup tùy ý**.

### Vì sao phải lưu trước?

Giả sử:

```text
T0  Service claim upload.
T1  App gửi 64 MB.
T2  Server ACK offset 64 MB.
T3  App ghi checkpoint vào Room.
T4  Android kill process.
T5  App mở lại → Room còn offset 64 MB.
```

Nếu chỉ giữ offset trong biến `lastUploadedBytes` và định ghi trong `onDestroy()`, process death có thể làm mất vị trí đã biết.

### Cleanup trong finally

`finally` và `NonCancellable` có thể hữu ích để dọn nhanh khi coroutine bị cancel **trong cùng tiến trình còn sống**. Chúng **không chống được process kill**, không thay lease expiry hoặc server reconcile.

### START_STICKY hay START_NOT_STICKY?

- `START_STICKY` có thể yêu cầu hệ thống tạo lại service với Intent null trong những điều kiện nhất định; không có nghĩa phục hồi nguyên upload session tự động.
- `START_NOT_STICKY` không yêu cầu recreation theo cách ấy, thích hợp khi transfer record bền vững và scheduler/user action quyết định khởi động lại.
- Đừng chọn `START_STICKY` chỉ để che việc chưa lưu checkpoint/outbox.

Mỗi lần service được tái tạo, cần kiểm tra account, quyền, session upload, constraints/thời gian và tính hợp lệ của thao tác **trước khi tiếp tục**.

## 29. Android 15: giới hạn thời gian cho một số loại FGS

Android 15 (API 35) đưa ra các hạn chế thời gian áp dụng cho một số foreground service type, đặc biệt `dataSync` và `mediaProcessing`, với các điều kiện liên quan target SDK và trạng thái ứng dụng. Trong trường hợp áp dụng, hệ thống có ngân sách thời lượng theo cửa sổ thời gian, không thể coi `dataSync` là service chạy vô hạn ở background.

Một quy tắc đáng nhớ trong thiết kế cho Android 15 là **ngân sách khoảng sáu giờ trong cửa sổ 24 giờ cho từng loại `dataSync` và `mediaProcessing`** khi những hạn chế đó áp dụng. Cách tính, thời điểm reset và hành vi timeout phụ thuộc quy định phiên bản/target SDK; cần kiểm tra tài liệu chính thức cho cấu hình phát hành.

### Xử lý timeout

Android cung cấp callback timeout thích hợp trên các phiên bản hỗ trợ. Với API tương ứng, service cần **dừng nhanh**, ghi trạng thái có thể tiếp tục và không cố kéo dài bằng vòng lặp.

```kotlin
// Ví dụ định hướng cho Android 15+ (compileSdk phù hợp).
// Phải tích hợp vào class Service thực sự:
//
// override fun onTimeout(startId: Int, fgsType: Int) {
//     // Yêu cầu upload dừng, không bắt đầu request mới.
//     // Tác vụ phải có checkpoint đã lưu sẵn trong Room.
//     activeJob?.cancel()
//     stopSelfResult(startId)
// }
```

### Hai hiểu lầm cần tránh

- **Có notification không nghĩa không có time limit.**
- **Đưa app về foreground không phải thủ thuật để che tác vụ background vô hạn.** Chỉ sử dụng type và cơ chế chạy phù hợp hoạt động thật.

Với upload lớn liên tục, cần đánh giá UIDT jobs, resumable protocol hoặc chia nhỏ theo kiến trúc thích hợp, thay vì chỉ gia tăng thời lượng FGS.

## 30. BroadcastReceiver và BOOT_COMPLETED

Khi điện thoại khởi động lại, ứng dụng có thể muốn tiếp tục upload. Nhưng việc nhận `BOOT_COMPLETED` **không làm mọi FGS type được phép khởi tạo từ receiver**; Android mới có hạn chế riêng, ví dụ `dataSync` khi target những phiên mới áp dụng.

### Cách thiết kế

```mermaid
flowchart TD
    B["Hệ thống khởi động/BOOT_COMPLETED"] --> R["Receiver: nhận tín hiệu ngắn"]
    R --> D["Room vẫn giữ transfer record"]
    D --> C{"Được phép khởi động cơ chế nào?"}
    C -- "Deferrable" --> W["WorkManager / scheduler hợp lệ"]
    C -- "User action cần thiết" --> U["Chờ app mở và user chọn Resume"]
    C -- "UIDT phù hợp và được phép" --> J["JobScheduler UIDT theo hợp đồng"]
```

### Không viết Receiver upload trực tiếp

```kotlin
// Sai ý tưởng:
// override fun onReceive(context: Context, intent: Intent) {
//     uploadFileSynchronouslyForTwoHours()
// }
```

Receiver có giới hạn thực thi, không phải thay thế Service. `goAsync()` cũng không cấp quyền chạy vô hạn hoặc né hạn chế FGS từ background.

### Trigger mạng trở lại

Các broadcast mạng phổ biến có hạn chế đăng ký/nhận khác nhau theo API. Với đồng bộ có thể trì hoãn, dùng WorkManager constraints thường phù hợp hơn việc cố khởi FGS từ mọi tín hiệu connectivity.

## 31. Loại service nhạy cảm: camera, microphone, location

Không chỉ quan tâm Manifest: Android có những điều kiện **while-in-use**. Ví dụ:

- App có quyền microphone khi foreground.
- App chuyển background.
- Một receiver bất ngờ muốn bật `microphone` FGS.

Điều này có thể bị chặn dù app từng xin quyền microphone, vì quyền while-in-use chỉ hợp lệ trong hoàn cảnh nhất định.

### Checklist cho loại nhạy cảm

| Kiểm tra | Vì sao |
| --- | --- |
| Có lý do nghiệp vụ thật sự dùng camera/mic/location? | Tránh khai báo sai type |
| Đã xin runtime permission theo API? | Manifest permission chưa đủ |
| Có quyền đang hiệu lực lúc tạo Service? | While-in-use restrictions |
| Khởi tạo từ foreground hoặc ngoại lệ thật? | Background FGS start restrictions |
| Có UX cho người dùng biết tác vụ tiếp diễn? | Tính minh bạch |
| Có action dừng/chuyển trạng thái phù hợp? | Người dùng kiểm soát |
| Có xử lý khi user thu hồi quyền giữa tác vụ? | Không tiếp tục truy cập trái quyền |
| Đã test trên API mục tiêu? | Hành vi phụ thuộc phiên bản |

**Không thêm `ACCESS_BACKGROUND_LOCATION` tự động chỉ để mọi thứ chạy**. Đây là quyền nhạy cảm có chính sách riêng; chỉ xin khi tính năng thực sự cần và được phép.

## 32. Notification permission bị từ chối: xử lý UX ra sao?

Tình huống:

1. App xin `POST_NOTIFICATIONS` trên Android 13+.
2. Người dùng chọn “Không cho phép”.
3. Người dùng vẫn bấm tải lên một file lớn.

Không nên suy ngay rằng service được phép bỏ `startForeground` hoặc tạo notification “vô hình”. Tính hợp lệ của FGS vẫn phải theo service type/context; hệ thống có cơ chế thể hiện FGS ngay cả khi notification permission bị từ chối ở những trường hợp áp dụng.

### UX nên làm

- Giải thích vì sao notification giúp theo dõi tiến độ và hủy.
- Nếu có thể chạy FGS hợp lệ, vẫn gọi `startForeground` với notification đúng.
- Có màn hình **Transfers** trong app hiển thị tiến độ khi notification drawer không hiện thông báo như mong đợi.
- Cung cấp đường user trở lại cài đặt notification khi họ muốn.
- Không hiện prompt xin quyền lặp lại trên mọi lần bấm, bất chấp quyết định của user.

### Không nhầm với lỗi thiếu FOREGROUND_SERVICE permission

Quên khai báo `FOREGROUND_SERVICE_DATA_SYNC` khi target API yêu cầu là **lỗi cấu hình Manifest/type**, không phải việc user từ chối `POST_NOTIFICATIONS`. Cách sửa hoàn toàn khác.

## 33. Lỗi khởi tạo FGS cần phản hồi trung thực

Có nhiều lý do start không thành công:

| Nguyên nhân | Dấu hiệu có thể thấy | Hướng xử lý |
| --- | --- | --- |
| Start từ background không được phép | `ForegroundServiceStartNotAllowedException` trên API hỗ trợ | Không cố chạy lén; giữ record, đổi scheduler/đợi UI |
| Type Manifest thiếu/sai | Lỗi liên quan foreground service type | Sửa manifest và cách gọi, không bỏ type |
| Thiếu type permission | `SecurityException` | Khai báo quyền đúng và thỏa runtime prerequisites |
| Chưa xin quyền while-in-use phù hợp | `SecurityException` hoặc bị từ chối theo phiên bản | Yêu cầu permission đúng lúc, không bypass |
| Notification invalid | Lỗi promotion/notification | Icon/channel/ID/content hợp lệ |
| Main thread bị chặn trước foreground promotion | Timeout/crash/ANR liên quan startup | Start notification kịp, I/O ở coroutine |
| Service bị stop do giới hạn thời gian | Callback stop/timeout và tác vụ bị ngắt | Dừng, checkpoint, dùng lịch chạy hợp lệ khác |
| Source URI không còn quyền | I/O exception dù FGS đã chạy | Thông báo file cần cấp lại quyền, giữ record |
| Server trả 401/403 | Lỗi auth/permission | Không gọi đây là lỗi FGS; chờ auth/quyền |
| Server trả 409/412 | Conflict/version | Giải quyết theo protocol, không resend mù |

### Không nuốt mọi exception

```kotlin
// Nguy hiểm: báo “đang tải” dù start thất bại.
try {
    ContextCompat.startForegroundService(
        context, intent
    )
} catch (error: Exception) {
    uiState.value = UploadUiState.Uploading
}
```

Giải pháp: phân loại lỗi, lưu trạng thái `PENDING/CANNOT_START` trong Room, báo “Chưa thể bắt đầu tải lên” và đưa ra lựa chọn retry hợp lệ. Đừng hiển thị một tiến trình không tồn tại.

## 34. An toàn của Intent, component và hành động notification

Ngay cả service `exported=false` vẫn cần kiểm dữ liệu đến từ Intent:

- `transferId` phải có định dạng hợp lệ, không rỗng/quá lớn.
- Không dùng `Uri`/path do extras cung cấp để mở file bất kỳ mà bỏ qua repository.
- Lookup transfer theo **account** có quyền và trạng thái được phép.
- `ACTION_CANCEL` chỉ hủy transfer đang đúng ID hoặc được repo xác nhận user có quyền.
- Nếu support nhiều transfer, mỗi pending intent action phải có identity chính xác.
- Không đặt bearer token trong notification extras.

### Nếu cần expose service ra ứng dụng khác

Điều đó là một thiết kế bảo mật riêng: permission protection, explicit IPC contract, caller authorization. Không tự đổi `exported="true"` vì một PendingIntent “không hoạt động”; các PendingIntent được tạo bởi chính app cho component internal vẫn có cơ chế phù hợp để gọi nội bộ.

### Notification action từ màn hình khóa

Một người cầm thiết bị có thể bấm nút Hủy từ lock screen tùy cấu hình. Với tác vụ nhạy cảm, cân nhắc action nào được phép khi máy khóa, xác nhận ở foreground và thông tin được lộ. Một pending intent click không tự chứng minh người dùng đã xác thực server.

## 35. Tính nhất quán khi logout/chuyển tài khoản

Trong ví dụ, upload của A đang chạy:

```text
T0: A bắt đầu tải file attachment-51.
T1: Service gửi 30%.
T2: User logout A.
T3: User login B.
T4: Service nhận callback HTTP/progress A đến muộn.
```

Bất biến:

1. Transfer record vẫn thuộc **A**.
2. Service không tự thay token A bằng token B.
3. Notification không hiển thị tên/nội dung file riêng của A trong ngữ cảnh không được phép.
4. Nếu policy là single-active-account, service phải ngừng bắt đầu request mới cho A, ghi trạng thái chờ xác thực.
5. Nếu A đã gửi request tới server, cancel local không bảo đảm server chưa nhận; cần idempotency/reconcile.
6. UI B không phát lại `TransferUiState(A)`.
7. ACK của A không được đánh dấu note/attachment B là hoàn tất khi ID trùng.

### Credential provider theo account

```kotlin
interface TransferCredentialProvider {
    suspend fun credentialFor(
        accountId: String
    ): AccountCredential?
}

data class AccountCredential(
    val accountId: String,
    val accessToken: String
)
```

Khi engine upload:

```kotlin
val credential =
    credentialProvider.credentialFor(
        transfer.accountId
    )

if (credential == null ||
    credential.accountId != transfer.accountId
) {
    // Giữ record; chờ đăng nhập đúng account.
    return
}
```

Không fallback sang `currentAccessToken()` của B. Foreground service type và notification **không mang lại bất kỳ quyền server nào**.

## 36. Kiểm thử lựa chọn cơ chế trước khi viết Service

Không nên chỉ có một test “bấm nút upload và thấy notification”. Trước hết cần kiểm quyết định **có cần FGS** và **type nào**.

### Ma trận thiết kế

| Ca sử dụng | Kỳ vọng quyết định | Điều không nên làm |
| --- | --- | --- |
| Autosave một dòng note vào Room | Coroutine/repository cục bộ | Tạo FGS cho mỗi phím |
| Đồng bộ ghi chú theo lịch khi có mạng | WorkManager với network constraint | Start `dataSync` FGS từ receiver nền tùy ý |
| User bấm tải file lớn ngay khi app đang foreground | Xem UIDT hoặc `dataSync` FGS phù hợp | Chạy upload trong main thread |
| User nghe audio liên tục khi chuyển app | `mediaPlayback` FGS khi hợp lệ | Dùng `dataSync` để phát âm thanh |
| Định vị dẫn đường đang hoạt động | `location` FGS + quyền/while-in-use phù hợp | Chỉ khai báo `FOREGROUND_SERVICE` chung |
| Ghi âm do user bật | `microphone` type + runtime permission hợp lệ | Dùng một notification giả để chạy microphone |
| Gửi nhắc nhở một lần | Cơ chế notification/scheduling phù hợp | Giữ FGS chạy chỉ để chờ mốc giờ |
| Backup định kỳ không cần user xem tiến độ tức thì | WorkManager/job | Giữ FGS vô hạn không có tác vụ ongoing |

### Câu hỏi cần được trả lời trong review

- Hoạt động có gắn rõ với **hành động người dùng** hay yêu cầu trải nghiệm liên tục không?
- Service có phù hợp một loại `foregroundServiceType` cụ thể không?
- Có giải pháp khác ít tốn tài nguyên hơn?
- App có đang bị background-start restriction không?
- Notification nào sẽ giải thích rõ tác vụ?
- Khi service bị dừng trước ACK, dữ liệu được giữ ở đâu?

Nếu không chứng minh được lý do cần FGS, **không nên tạo FGS chỉ vì “công việc phải chạy nền”**.

## 37. Test Manifest, channel và permission theo API

Dùng kiểm thử build/instrumentation cùng kiểm thử thủ công để xác minh:

1. Service được khai báo đúng class và `android:exported="false"`.
2. `android:foregroundServiceType="dataSync"` phù hợp với type dùng trong `ServiceCompat.startForeground`.
3. Có quyền chung `FOREGROUND_SERVICE` và quyền `FOREGROUND_SERVICE_DATA_SYNC` khi target/API áp dụng.
4. App có `INTERNET` khi thật sự truy cập mạng.
5. Channel `active_attachment_upload` tồn tại trên Android 8+ và có importance phù hợp.
6. Notification có small icon hợp lệ; không bị crash khi start.
7. Android 13+ xử lý `POST_NOTIFICATIONS` được cấp, từ chối và thay đổi ở Settings.
8. Android 14+ kiểm tra lỗi type permission, runtime prerequisites và bối cảnh start.
9. Android 15+ kiểm tra hạn chế timeout/khởi chạy trên trường hợp áp dụng.
10. Với bản release, kiểm tra **merged manifest**, không chỉ đọc Manifest source.

### Ví dụ instrumentation: notification channel

```kotlin
import android.app.NotificationManager
import android.content.Context
import android.os.Build
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertNotNull
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class UploadChannelTest {
    @Test
    fun channelExistsOnAndroidOAndAbove() {
        val context =
            ApplicationProvider
                .getApplicationContext<Context>()

        createUploadChannel(context)

        if (Build.VERSION.SDK_INT >=
            Build.VERSION_CODES.O
        ) {
            val manager = context.getSystemService(
                NotificationManager::class.java
            )
            assertNotNull(
                manager.getNotificationChannel(
                    UPLOAD_CHANNEL_ID
                )
            )
        }
    }
}
```

Test trên chỉ kiểm channel được tạo trong môi trường Android test; nó **không tự chứng minh FGS start thành công**, thông báo hiển thị đúng trên lock screen hoặc quyền notification được cấp.

## 38. Test UI và hành động trên notification

Các tương tác tối thiểu cần thử:

| Hành động | Kỳ vọng |
| --- | --- |
| User chọn Upload khi app đang foreground | Bắt đầu service hợp lệ và thấy trạng thái đúng |
| Chạm notification | Mở đúng transfer ID và account theo policy |
| Bấm Hủy | Tạo cancellation intent đúng transfer, không xóa file gốc ngoài ý định |
| App đang mở nhiều transfer | Nút Hủy của file X không hủy file Y |
| Progress 30% → 40% | Notification cập nhật vừa đủ, không spam |
| Chuyển app khác | Tác vụ hợp lệ có thể tiếp tục, notification còn phản ánh hoạt động |
| User tắt notification permission | App xử lý đúng policy, không bỏ `startForeground` |
| File hoàn tất nhưng chưa có server ACK | Không báo “Đồng bộ hoàn tất” |
| Server ACK và Room commit | Tác vụ được xác nhận, service dừng và notification kết thúc phù hợp |
| Nhấn Back trong Activity | Không tự ý hủy transfer khi UX hứa tiếp tục |
| Service lỗi do URI mất quyền | UI báo cần chọn/cấp lại file, không báo lỗi chung “FGS hỏng” |

### Kiểm thử PendingIntent uniqueness

Tạo hai Intent hủy:

```text
Cancel transferId = attachment-51
Cancel transferId = attachment-52
```

Nếu cả hai PendingIntent cùng requestCode/action/component và chỉ khác extras, chúng có thể được coi là cùng identity khi hệ thống quản lý. Kiểm thử rằng mỗi PendingIntent được tạo khác danh tính (theo request code/data phù hợp) và khi click, repository nhận **đúng transfer ID**.

### Accessibility và đa ngôn ngữ

Notification title/action cần ngắn, có nghĩa; ứng dụng dùng `strings.xml` thay chuỗi hardcoded trong sản phẩm. Kiểm tra TalkBack, font scale, tiếng Việt/Anh, nội dung dài và khi tên file bị ẩn vì quyền riêng tư.

## 39. Test lifecycle, hủy giữa chừng và process death

Không chỉ test Service chạy thành công. Hãy tạo kịch bản khó:

### Kịch bản A — Activity bị recreate

1. User bấm tải lên.
2. Foreground service bắt đầu đúng.
3. Xoay màn hình/Activity recreation.
4. UI mới quan sát Room `transferId` và tiếp tục hiển thị trạng thái.
5. Không tạo transfer mới do recomposition/recreation.

**Không** kết luận test này chứng minh process death.

### Kịch bản B — Process chết sau server checkpoint

1. Server xác nhận 64 MB.
2. Room đã lưu offset 64 MB.
3. Tiến trình bị kill khi FGS đang chạy.
4. Mở app lại.
5. Repository khôi phục row và kiểm quyền source URI/session.
6. Scheduler phù hợp hoặc user Resume khởi chạy lại.
7. Engine hỏi server offset, không upload lại 64 MB vô điều kiện.

### Kịch bản C — Server ACK nhưng client chưa commit

1. Fake server nhận đủ payload và tạo attachment.
2. App bị kill trước khi cập nhật Room `ACKED`.
3. Room còn `IN_FLIGHT`/pending.
4. Sau lease expiry, client reconcile bằng operation ID cũ.
5. Server trả kết quả thao tác đã hoàn tất.
6. App commit ACK một lần, không tạo attachment thứ hai.

### Kịch bản D — User hủy ở 80%

1. Ghi `CANCEL_REQUESTED` trong Room.
2. Cancel coroutine/đóng network I/O.
3. Kiểm server đã lưu dữ liệu nào; gọi abort nếu hỗ trợ.
4. UI báo hủy hoàn tất **khi** server/local protocol xác nhận, không chỉ sau `job.cancel()`.

### Kịch bản E — User/System dừng Service

Hệ thống hoặc người dùng có thể kết thúc foreground service/ứng dụng. Test rằng:

- Không có chỗ nào chỉ giữ upload state trong RAM.
- `onDestroy`/`finally` không phải điều kiện bắt buộc để Room record còn.
- UI không tiếp tục hiện “Đang tải” khi không có hoạt động.
- Có đường resume/reconcile hợp lệ sau khi ứng dụng hoạt động lại.

## 40. Test giả lập server: lỗi mạng, idempotency và quyền A/B

Dùng fake API hoặc MockWebServer để điều khiển response:

| Tình huống HTTP | Kỳ vọng local |
| --- | --- |
| Server trả 2xx và ACK đúng operation | `ACKED` sau Room transaction |
| Timeout sau server đã lưu đủ file | Retry/reconcile cùng operation ID |
| 503 hoặc connection reset | Giữ record, backoff/đợi mạng |
| 401 token A hết hạn | Refresh/re-auth đúng A, không dùng token B |
| 403 không có quyền upload | Đánh dấu bị chặn/thiếu quyền, không retry mù |
| 409/412 xung đột version | Rebase/giải quyết theo API, không ghi đè |
| Server trả ACK cho operation khác | Không commit ACK sai |
| Hai client gửi cùng operation ID | Server xử lý idempotent theo hợp đồng |
| Server nhận upload chunk thiếu checksum | Không tăng confirmed offset |
| App hủy sau khi server đã commit | Reconcile trạng thái thật trước khi hiển thị kết quả |

### Test credential A/B quan trọng

```text
Given:
  transfer.accountId = acct-A
  provider có TOKEN_B, không có TOKEN_A
  app đang hiển thị account B

When:
  Service hoặc Worker định gửi transfer A

Then:
  credentialFor("acct-A") được hỏi
  HTTP request count = 0
  Room transfer owner vẫn acct-A
  trạng thái là NEEDS_AUTH / chờ A
  không xuất hiện payload A dưới authorization TOKEN_B
```

Đây là test bảo mật ở tầng dịch vụ/đồng bộ. **Foreground service và notification không cấp quyền server**, bất kể Service đã chạy thành công thế nào.

## 41. Hiệu năng, pin, quota và phép đo

Một upload tệp lớn có thể làm nóng CPU, dùng pin, dữ liệu di động và tài nguyên radio. FGS cho phép biểu thị tác vụ liên tục theo quy định, **không khiến nó miễn phí về tài nguyên**.

### Metric đáng theo dõi

| Metric | Ý nghĩa |
| --- | --- |
| `fgs_start_attempts` | Số lần app thử bắt đầu Service |
| `fgs_start_rejected_count` | Lỗi bối cảnh/permission/type |
| `time_to_foreground_ms` | Thời gian từ start request đến foreground promotion |
| `active_transfer_duration_ms` | Thời gian có transfer đang thực hiện |
| `bytes_sent` và `bytes_server_acked` | Phân biệt socket progress với server checkpoint |
| `progress_notification_updates` | Tần suất notification update |
| `cancel_request_count` | Số yêu cầu hủy |
| `resume_after_process_death_count` | Số lần khôi phục từ trạng thái persisted |
| `duplicate_operation_detected` | Số request lặp được server nhận diện |
| `transfer_failure_by_reason` | Lỗi mạng, auth, permission, URI, conflict... |
| `oldest_pending_age_ms` | Phát hiện transfer mắc kẹt |
| `service_timeout_count` | Theo dõi các lần bị giới hạn thời gian |

### Không log dữ liệu nhạy cảm

Không ghi full file path bí mật, note body, token, raw URI permission hoặc payload tệp vào telemetry. `transferId` cũng có thể là một mã liên kết dữ liệu người dùng; cân nhắc hashing/redaction theo chính sách.

### Đánh giá hiệu năng thực tế

Thử trên thiết bị tầm thấp, mạng không ổn định, khi màn hình tắt và nhiều tệp liên tiếp. Đo CPU, memory, pin, thời gian hoàn tất, notification jank và tỷ lệ checkpoint. Đừng chọn `IMPORTANCE_HIGH` hoặc cập nhật notification mỗi 50 ms để tạo cảm giác “nhanh hơn”.

## 42. Google Play và việc khai báo foreground service

Khi phát hành, một số ứng dụng cần khai báo mục đích sử dụng foreground service/type tương ứng trong **Play Console** theo chính sách áp dụng của Google Play. Việc app chạy được trên máy debug **không bảo đảm** loại FGS/UX đã đáp ứng điều kiện phân phối.

### Chuẩn bị mô tả

Một mô tả có căn cứ nên trả lời:

1. Chức năng nào khiến app phải chạy FGS?
2. Người dùng **tự bắt đầu** tác vụ theo cách nào?
3. Vì sao tác vụ phải tiếp tục ngay khi app chuyển background?
4. Notification nào thể hiện tác vụ ongoing?
5. Người dùng có cách nào **dừng** hoặc kiểm soát?
6. Vì sao không thể chỉ dùng cơ chế ít đặc quyền hơn?
7. Loại FGS khai báo có phản ánh đúng hoạt động thực tế không?
8. Có sử dụng data, vị trí, mic, camera hoặc dữ liệu nhạy cảm nào?
9. App xử lý time limits/permissions/background restrictions như thế nào?
10. Có thử trên `targetSdk` và OS version mục tiêu không?

### Không dùng `specialUse` để tránh thuyết minh

`specialUse` có điều kiện khai báo và rà soát riêng. Đây không phải một “loại dự phòng” khi `dataSync` hay `mediaPlayback` bị giới hạn.

### Mô tả UX minh bạch

Ví dụ hợp lý:

> “Khi người dùng chủ động tải tệp đính kèm dung lượng lớn, ứng dụng hiển thị một thông báo tiến độ và cho phép hủy trong lúc tệp được chuyển. Trạng thái được lưu vào thiết bị để có thể kiểm tra hoặc tiếp tục nếu bị gián đoạn.”

Tránh:

> “Ứng dụng dùng foreground service để luôn chạy và đồng bộ tất cả mọi thứ mọi lúc.”

Lời mô tả thứ hai không nêu một tác vụ foreground cụ thể và có thể mâu thuẫn với các giới hạn nền hiện đại.

## 43. Sai lầm thường gặp và cách xử lý

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Tạo FGS cho mọi thay đổi nhỏ trong Room | Tốn tài nguyên và dễ vi phạm chính sách | Room coroutine/WorkManager |
| Mọi service đều khai báo `dataSync` | Type không đúng nghiệp vụ | Chọn loại theo tác vụ thật |
| Bỏ `FOREGROUND_SERVICE_DATA_SYNC` khi target yêu cầu | Có thể `SecurityException` | Kiểm Manifest/type permission |
| Chỉ khai báo `FOREGROUND_SERVICE` cho mic/location | Thiếu runtime prerequisites | Xin đúng quyền và thời điểm |
| Gọi `startForegroundService` từ mọi receiver | Bị chặn bởi background restriction | Dùng lịch chạy hợp lệ/đợi user |
| Upload dài trước `startForeground` | Timeout/crash/ANR | Tạo notification kịp thời |
| Dùng notification không có icon/channel | Lỗi hiển thị/promotion | Channel + icon hợp lệ |
| Hiển thị “App running” suốt nhiều giờ | UX mơ hồ | Nêu tác vụ, tiến độ, hủy |
| Dùng `IMPORTANCE_NONE` để ẩn FGS | Không phù hợp mục đích notification | Importance LOW/hợp lý |
| Xem notification permission bị từ chối là miễn notification | Hiểu sai Android 13+ | Vẫn tuân thủ FGS/notification rules |
| Progress 100% = server đã ACK | Báo hoàn tất sai | Phân biệt bytes sent và ACK |
| Gửi notification mỗi byte | Tốn CPU, nhiễu thông báo | Throttle progress |
| Hai file chia sẻ cùng Cancel PendingIntent | Hủy nhầm transfer | Identity riêng + kiểm ID |
| `onDestroy` mới lưu offset | Mất checkpoint khi process kill | Lưu mỗi ACK server trong Room |
| `START_STICKY` thay thế recovery | Tái tạo service không có context | Room + reconciliation |
| Service và Worker đồng thời xử lý một command | Gửi trùng | Claim/lease/idempotency chung |
| Dùng token B cho upload A | Rò dữ liệu hoặc gán sai owner | Credential theo account |
| Thời gian FGS không giới hạn | Bị timeout/ANR trên API mới | Thiết kế chia nhỏ/UIDT/recovery |
| Upload file từ cache tạm | File mất khi app rời màn hình | SAF permission hoặc copy bền vững |
| Cancel local được hiểu là server rollback | Sai trạng thái | Server abort/reconcile |
| Hiển thị tên tệp nhạy cảm trên lock screen | Lộ thông tin | Redaction/visibility policy |
| Không test trên Android 12–15+ | Lỗi permission/start khác nhau | Ma trận API/target |
| Test Activity recreation thay process death | Bỏ sót mất trạng thái | DB file-backed/cold start |
| Chỉ test debug, không xem Play declarations | Rủi ro phân phối | Kiểm Play policy/type trước release |
| Đăng ký FGS rồi cho chạy nền vô hạn | Vi phạm UX/tài nguyên | Chọn đúng cơ chế và thời hạn |

## 44. Bài thực hành

### Bài 1 — Chọn công cụ

Ứng dụng có ba công việc:

- A: lưu một dòng ghi chú vào Room.
- B: đồng bộ 20 ghi chú khi có mạng, không yêu cầu ngay.
- C: người dùng bấm tải một video đính kèm 200 MB và muốn thấy tiến độ trong khi chuyển app.

Với mỗi công việc, chọn Room coroutine, WorkManager, FGS hay UIDT tùy điều kiện. Giải thích tradeoff.

### Bài 2 — Chọn loại

Ứng dụng đang phát nhạc trong khi màn hình tắt. Developer khai báo `dataSync` vì “dữ liệu âm thanh vẫn đang chạy”.

Loại nào phù hợp hơn và vì sao?

### Bài 3 — Sửa Manifest

Manifest có:

```xml
<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE" />

<service
    android:name=".UploadService"
    android:foregroundServiceType="dataSync" />
```

Khi target Android 14+ và dùng FGS `dataSync`, cần kiểm tra/sửa gì? Vì sao không chỉ xin `POST_NOTIFICATIONS` để giải quyết lỗi start?

### Bài 4 — Khởi chạy từ background

Một receiver chạy lúc reboot và gọi `startForegroundService` cho dataSync upload. Trên phiên Android mới, app bị từ chối.

Giải thích vì sao và đề xuất hai lộ trình tiếp tục hợp lệ.

### Bài 5 — Notification ẩn

App tạo notification channel `IMPORTANCE_NONE` và title “Running” cho upload 2 giờ.

Nêu ít nhất bốn thay đổi để notification minh bạch, phù hợp tác vụ và không spam.

### Bài 6 — Quyền notification bị từ chối

Người dùng Android 13+ từ chối `POST_NOTIFICATIONS` rồi bấm Upload khi app đang foreground.

Developer đề xuất “không cần gọi `startForeground` nữa”.

Đúng hay sai? Phân biệt quyền hiển thị notification với điều kiện khởi tạo FGS.

### Bài 7 — PendingIntent hủy nhầm

Hai notification upload chỉ khác `putExtra("transferId", ...)`, nhưng đều dùng `PendingIntent.getService(..., requestCode=1, ...)` và `FLAG_UPDATE_CURRENT`.

Điều gì có thể xảy ra? Sửa theo hướng identity nào?

### Bài 8 — Progress và ACK

App đã ghi 100% bytes vào socket nhưng server chưa xác nhận. Có nên ghi `status=ACKED` và thông báo “Tải xong” không? Đề xuất thông điệp chính xác.

### Bài 9 — Service bị kill

Service đã gửi 80 MB nhưng Room mới ghi server-confirmed offset 64 MB. Process chết.

Khi tiếp tục, từ offset nào client có thể bắt đầu an toàn? Có cần hỏi server không?

### Bài 10 — Service + Worker race

WorkManager và FGS cùng đọc transfer `PENDING`. Cả hai bắt đầu upload.

Thiết kế câu SQL/transaction claim như thế nào để chỉ một owner hợp lệ? Nếu lease hết hạn nhưng request cũ vẫn bay thì sao?

### Bài 11 — Cancellation

User bấm Hủy trên notification. App gọi `job.cancel()` và xóa record khỏi Room ngay, trong khi server có thể đã lưu file.

Giải thích lỗi và thiết kế trạng thái `CANCEL_REQUESTED`, abort/reconcile.

### Bài 12 — API 35 timeout

Một `dataSync` FGS chạy lâu trong background và gặp giới hạn thời gian theo chính sách Android mới. Service nhận timeout callback.

Nên xử lý gì với coroutine, Room, notification và lịch chạy tiếp? Có được bỏ qua callback và để service tiếp tục không?

### Bài 13 — Đa tài khoản

Account A có transfer đang chờ; người dùng chuyển sang B. Worker chỉ tìm thấy token B.

Khi bấm “Mở thông báo tải lên”, điều gì phải được kiểm trước khi hiển thị/gửi dữ liệu A? Có được gửi với token B không?

### Bài 14 — Test toàn diện

Lập ít nhất mười case test, gồm:

- User start khi foreground.
- Start bị chặn do background.
- Thiếu FGS type permission.
- Không có notification channel.
- User từ chối POST_NOTIFICATIONS.
- Progress update và Cancel action.
- Hai transfer cùng PendingIntent identity.
- Process death sau checkpoint.
- Server ACK trước khi Room ACK.
- FGS/WorkManager claim race.
- Android mới time limit.
- Đổi tài khoản khi transfer còn chạy.

Với mỗi case, xác định: **service có được start không, notification hiển thị ra sao, Room status nào đúng và có request server nào được phép gửi**.

## 45. Tự đối chiếu và giải thích

**Bài 1:** A dùng Room/repository coroutine; B dùng WorkManager có constraint mạng; C đánh giá UIDT trên API phù hợp hoặc FGS `dataSync` khi được phép, có notification, checkpoint và action hủy. Không gọi FGS cho mỗi thay đổi text.

**Bài 2:** `mediaPlayback` phù hợp với hoạt động phát media đang diễn ra; `dataSync` không phản ánh tác vụ thật. Cần notification/media controls tương ứng.

**Bài 3:** Bổ sung quyền `FOREGROUND_SERVICE_DATA_SYNC` theo yêu cầu API và kiểm type/permission, exported, class/notification. `POST_NOTIFICATIONS` là quyền khác, không sửa lỗi thiếu type permission.

**Bài 4:** `BOOT_COMPLETED`/background không cho phép tùy ý khởi dataSync FGS trên các phiên/target mới. Giữ transfer record; dùng WorkManager/UIDT hợp lệ hoặc chờ người dùng mở app và chủ động Resume.

**Bài 5:** Tạo channel importance đủ hiển thị, title cụ thể “Đang tải tệp”, text tiến độ có nghĩa, icon, content intent về màn transfer, hủy phù hợp, throttling và giới hạn nội dung nhạy cảm.

**Bài 6:** Sai. Permission notification không tự miễn nghĩa vụ foreground promotion. Dù bị từ chối, app vẫn phải đáp ứng các quy tắc FGS; Android có cơ chế hiển thị riêng cho hoạt động FGS trong các trường hợp áp dụng.

**Bài 7:** PendingIntent có thể cùng identity và extras bị thay bằng transfer mới, dẫn đến Hủy nhầm. Dùng request code/data identity riêng cùng kiểm account/transfer ở service và repository.

**Bài 8:** Chưa. “Đã truyền dữ liệu, đang chờ máy chủ xác nhận” là phù hợp. Chỉ commit `ACKED` khi có server ACK hợp lệ.

**Bài 9:** Dựa vào checkpoint **server xác nhận**, tức 64 MB trong record; nên hỏi server offset hiện tại để reconcile, vì server có thể đã nhận thêm hoặc rollback một phần theo protocol.

**Bài 10:** Claim bằng `UPDATE ... WHERE status=PENDING` hoặc lease expired trong một Room transaction, kiểm số row affected = 1; dùng claimToken cho ACK. Server idempotency vẫn cần vì request cũ có thể tiếp tục khi lease hết.

**Bài 11:** `job.cancel()` không undo server commit. Ghi cancel intent trong Room, dừng I/O hợp tác cancellation, gọi abort nếu server hỗ trợ và reconcile; không xóa file/record mù.

**Bài 12:** Ngừng tác vụ đúng hạn, lưu/checkpoint từ trước, dừng foreground và service, giữ pending để lập lịch lại qua cơ chế hợp lệ/cho user Resume. Không bỏ qua timeout hoặc cố chạy vô hạn.

**Bài 13:** Kiểm accountId của transfer, permission UI/session, credential theo account. Không dùng token B cho A; khi thiếu token A, giữ `NEEDS_AUTH` và không gửi HTTP.

**Bài 14:** Kết hợp instrumented channel/Manifest, device test cho background-start/API level, fake server cho ACK/cancel/idempotency, Room test cho transaction/claim/lease, Compose/notification UI test và process restart test. Không đòi mọi work/service restart ngay lập tức; ưu tiên bất biến dữ liệu và quyền.

## 46. Checklist trước khi phát hành

| Phần | Đã kiểm tra? |
| --- | --- |
| Quyết định FGS | Thực sự cần tiếp tục tức thời và user nhận biết |
| Giải pháp khác | Đã so với WorkManager/UIDT |
| Type | Khớp hoạt động thật, không dùng để né quy định |
| Manifest | Service, `exported`, type và permission đúng |
| Android 8+ | Notification channel tồn tại |
| Android 12+ | Bối cảnh khởi chạy foreground/background hợp lệ |
| Android 13+ | Notification permission UX được xử lý |
| Android 14+ | Type permission/runtime prerequisites được kiểm |
| Android 15+ | Timeout, budget và BOOT_COMPLETED restrictions được kiểm |
| Startup | `startForeground` kịp thời, trước I/O nặng |
| Notification | Icon, title, tiến độ, content intent, cancel rõ |
| Privacy | Không lộ note body/token/tên file nhạy cảm |
| PendingIntent | Không trùng identity giữa nhiều transfer |
| Lifecycle | Không chặn main; stop service khi hoàn tất |
| Process death | Room record + server checkpoint phục hồi được |
| Resume | Dựa vào server-confirmed offset và session |
| WorkManager | Không tranh cùng command với Service |
| Idempotency | Retry cùng operation đúng hợp đồng |
| Cancel | Không nhầm cancel network với undo server |
| Account | Không gửi transfer A bằng token B |
| Server ACK | Không đánh dấu hoàn tất trước ACK |
| UI | Phân biệt local saved/đang tải/đã đồng bộ |
| Tests | Có API matrix, permission, crash, notification |
| Play Console | Declaration và chính sách FGS phù hợp |
| Performance | Không update notification quá dày, đo pin/quota |

## 47. Ghi nhớ

**Foreground service là cơ chế cho một tác vụ người dùng nhận biết và cần tiếp diễn, không phải công cụ chạy nền vô hạn.** Muốn thiết kế đúng, trước hết chọn **FGS hay WorkManager/UIDT**, rồi chọn đúng `foregroundServiceType` theo nghiệp vụ, khai báo quyền/Manifest phù hợp API, khởi chạy từ ngữ cảnh được phép và **đưa service vào foreground kịp thời**.

**Thông báo là một phần của trải nghiệm và hợp đồng hệ thống**: phải có channel, icon và nội dung cho biết việc đang diễn ra; cập nhật tiến độ vừa phải, có đường quay lại/hủy và không tiết lộ dữ liệu nhạy cảm. `POST_NOTIFICATIONS` trên Android 13+ và quyền FGS là **hai vấn đề khác nhau**; việc notification bị từ chối không cho phép bỏ qua quy định foreground service.

Với ứng dụng **Kotlin + Jetpack Compose + ViewModel/StateFlow + Room + WorkManager**, hãy giữ transfer record, checkpoint và outbox trong **Room**, gửi request với quyền **đúng account**, dùng claim/lease và idempotency để không tranh với Worker, chỉ ACK sau khi máy chủ xác nhận. Khi FGS bị dừng do process death, giới hạn thời gian hoặc người dùng hủy, **không dựa vào `onDestroy`/`finally` để bảo toàn dữ liệu**: recovery phải dựa vào những thông tin đã được commit.

**Một FGS tốt làm rõ công việc đang chạy, cho người dùng quyền kiểm soát và dừng ngay khi không còn cần thiết.** Điều này giúp tính năng hoạt động ổn định hơn, tôn trọng pin/quyền riêng tư và dễ chứng minh tính phù hợp khi phát hành qua Google Play.
