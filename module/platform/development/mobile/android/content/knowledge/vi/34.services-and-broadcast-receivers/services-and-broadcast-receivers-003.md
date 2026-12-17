# Quản lý vòng đời service và giải phóng tài nguyên khi kết thúc

**Chương:** Service và receiver  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; ViewModel và luồng dữ liệu; Room; đồng bộ ngoại tuyến và WorkManager; kiểm thử, hiệu năng và phát hành.  
**Chủ đề:** Vòng đời `Service`, thời điểm tạo/hủy, quản lý coroutine và tài nguyên, unbind khỏi bound service, dừng foreground service, giải phóng `BroadcastReceiver` và chọn WorkManager khi cần công việc bền vững.

> **Kết luận trọng tâm:** `Service` là một Android component có vòng đời do hệ thống quản lý, **không phải một background thread tự động**. Khi kết thúc bình thường, phải hủy tác vụ, đóng kết nối, unregister callbacks/receivers và giải phóng tài nguyên theo đúng owner. **Không được giả định `onDestroy()` luôn được gọi khi tiến trình bị kill**; các thay đổi có giá trị phải được lưu bền vững từ trước và được cơ chế phù hợp (như WorkManager) tiếp tục sau khi khởi động lại.

Tài liệu sử dụng ứng dụng **Sổ tay học Android** làm ví dụ xuyên suốt. Khi người dùng bấm “Đồng bộ ngay”, ứng dụng có thể thực hiện một lượt đồng bộ có chỉ báo rõ ràng; khi cần gửi những ghi chú đang chờ sau mất mạng, **Room outbox + WorkManager** thường phù hợp hơn một service được tạo chỉ để chạy mã nền. Một dịch vụ **bound** khác chỉ tồn tại khi màn hình cần kết nối theo dõi trạng thái. Tên tài khoản `A`, note `N01`, operation `R1`, mốc thời gian và các endpoint trong bài đều là **dữ kiện minh họa**, không đại diện cho sản phẩm đã triển khai. `SPECIAL_NOTE` không có yêu cầu bổ sung.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả vòng đời của **started service**, **bound service** và service vừa started vừa bound.
2. Phân biệt `onCreate()`, `onStartCommand()`, `onBind()`, `onUnbind()`, `onRebind()`, `onDestroy()` và các callback của `ServiceConnection`.
3. Giải thích vì sao `Service` mặc định chạy callback trên **main thread** và không tự thay thế `Dispatchers.IO`.
4. Chọn ý nghĩa của `START_NOT_STICKY`, `START_STICKY` và `START_REDELIVER_INTENT` dựa trên chính sách phục hồi.
5. Phân biệt `stopSelf()`, `stopSelf(startId)`, `stopService()`, `unbindService()` và `stopForeground()`.
6. Xử lý nhiều lần `startService` mà không dừng nhầm khi một yêu cầu cũ vừa xong.
7. Tạo **service-owned CoroutineScope**, hủy `Job` đúng vòng đời và không dùng `GlobalScope` cho tác vụ thuộc service.
8. Đóng `Cursor`, stream, camera/microphone/location callbacks, socket, sensor listener, media player và receiver theo chủ sở hữu thực sự.
9. Xây dựng ví dụ `ForegroundService` loại `dataSync` có thông báo, điều kiện khởi chạy và dọn dẹp khi xong/timeout.
10. Dùng `BIND_AUTO_CREATE` cho bound service và **unbind đối xứng** trong Activity hoặc vòng đời UI phù hợp.
11. Hiểu `onServiceDisconnected()` chỉ báo ngắt kết nối **bất ngờ**, không phải callback bình thường cho thao tác unbind.
12. Đăng ký/hủy `BroadcastReceiver` theo đúng vòng đời, tránh giữ reference tới Activity đã bị hủy.
13. Phân biệt hủy coroutine với việc **đã rollback HTTP**; thiết kế operation ID, idempotency và Room outbox.
14. Nhận biết hạn chế foreground service trên Android 8, 12, 14, 15, 16 và các ngoại lệ/timeout quan trọng.
15. Chọn giữa foreground service, bound service, coroutine trong ViewModel và WorkManager bằng yêu cầu thực tế.
16. Thiết kế kiểm thử cho start/restart/bind/unbind/rotation/process death và trường hợp người dùng dừng ứng dụng.
17. Viết checklist giải phóng tài nguyên, phát hiện leak và đánh giá hiệu năng khi phát hành.

**Điều kiện tiên quyết:** Kotlin coroutine/`Job`/`CancellationException`, Activity, lifecycle, AndroidManifest và một chút kiến thức Room/WorkManager. Bài không yêu cầu đã xây dựng foreground service trước đó.

## 2. Service là gì và không phải là gì?

### 2.1. Service là thành phần của ứng dụng

`Service` là một trong những Android application components được hệ điều hành quản lý. Tùy cách tạo, nó có thể:
- được **start** bằng `startService` hoặc `startForegroundService`;
- được **bind** bởi `bindService`;
- đồng thời vừa started vừa bound;
- được đẩy sang **foreground-service state** với notification thích hợp.

Service phục vụ trường hợp ứng dụng cần một thành phần có vòng đời **không đồng nhất với vòng đời của Activity**. Tuy nhiên, hệ thống có thể dừng tiến trình và có giới hạn riêng đối với background work/foreground services.

### 2.2. Service không tự có một luồng nền

Callback như `onCreate()`, `onStartCommand()` và `onDestroy()` thường chạy trên **main thread của tiến trình ứng dụng**. Lệnh sau **sai**:

```kotlin
override fun onStartCommand(
    intent: Intent?,
    flags: Int,
    startId: Int
): Int {
    Thread.sleep(10_000) // SAI: chặn main thread, có thể ANR.
    uploadAllNotesBlocking() // SAI: blocking I/O.
    return START_NOT_STICKY
}
```

Thay bằng một `CoroutineScope` có vòng đời do service sở hữu, và gọi I/O qua API suspend hoặc `withContext(Dispatchers.IO)` khi thư viện còn blocking:

```kotlin
private val serviceJob = SupervisorJob()
private val serviceScope =
    CoroutineScope(serviceJob + Dispatchers.Main.immediate)
```

**Cảnh báo:** `withContext(IO)` giúp không chặn main thread; nó **không** làm công việc tự động tồn tại sau khi app bị kill hoặc reboot. Độ bền công việc là yêu cầu của **WorkManager/JobScheduler và dữ liệu bền vững**, không phải của coroutine dispatcher.

### 2.3. So sánh bốn hướng thực hiện công việc

| Nhu cầu | Công cụ ưu tiên | Vì sao? |
| --- | --- | --- |
| Load note khi màn hình còn hiện, hủy khi rời màn | `ViewModel.viewModelScope` | Công việc gắn với màn hình |
| Đọc dữ liệu/tiến trình do UI trực tiếp bind | `Bound Service` khi thực sự cần một service API | UI quản lý bind/unbind |
| Phát media/điều hướng/tác vụ **đang diễn ra và dễ nhận biết** | Foreground service loại phù hợp hoặc purpose-built API | Cần thông báo và lifecycle độc lập Activity |
| Sync outbox ghi chú sau khi app nền/restart, cần retry | **WorkManager** | Bền vững, constraints, backoff, unique work |
| Nhận broadcast sự kiện ngắn | `BroadcastReceiver` callback ngắn | Không cần service dài hạn |
| Nghe thay đổi Room để cập nhật Compose | `Flow` + ViewModel | Không cần service chỉ để “lắng nghe DB” |

**Anti-pattern:** Tạo một Service vô hạn chỉ để kiểm tra `SELECT COUNT(*) FROM outbox` mỗi 2 giây, rồi giữ CPU/network liên tục. Với sổ tay offline-first, lưu operation vào Room và schedule WorkManager theo nhu cầu.

## 3. Ba vòng đời cần phân biệt

### 3.1. Started service

Một client gọi `startService(Intent)`; hệ thống tạo service nếu chưa có, rồi gửi `onStartCommand`:

```text
Client: startService(intent)
       |
       v
Service.onCreate()          <-- một lần cho một instance
       |
       v
Service.onStartCommand()    <-- mỗi start request một lần, startId khác
       |
       +--------> service còn ở trạng thái started
       |
       v
stopSelf()/stopSelf(startId)/stopService()
       |
       v
Service.onDestroy()         <-- nếu có shutdown bình thường
```

Gọi `startService` nhiều lần **không nhất thiết tạo nhiều service instances**, nhưng có thể tạo nhiều callback `onStartCommand`. Một `stopSelf()` không cần gọi đúng số lần `startService` như đếm tham chiếu; service started được coi là đã yêu cầu dừng.

### 3.2. Bound service

Một client gọi `bindService` với `ServiceConnection`:

```text
Client: bindService(..., BIND_AUTO_CREATE)
       |
       v
Service.onCreate()
       |
       v
Service.onBind() ---> trả IBinder
       |
       v
Client.onServiceConnected()
       |
       v
Client sử dụng API service
       |
       v
Client.unbindService()
       |
       v
Service.onUnbind() (khi không còn client bound)
       |
       v
Service.onDestroy() nếu service không còn started
```

Một service **chỉ bound** thường được hệ thống hủy khi **không còn client nào bind**. Client phải **unbind** khi không cần nữa; service không nên tự cố kéo dài sự sống chỉ vì hoạt động màn hình đã dừng.

### 3.3. Service vừa started vừa bound

Đây là trường hợp hay gây nhầm:

```text
startService() ──────────────> trạng thái started
bindService()  ──────────────> có client bound

Client unbind()
        |
        +--> binding được tháo, NHƯNG service vẫn started
        |
        v
Client/Service stopService() hoặc stopSelf()
        |
        v
Không còn started + không còn bound
        |
        v
Service onDestroy() khi shutdown bình thường
```

**Quy tắc:** Muốn hủy một service vừa started vừa bound, phải xử lý **cả trạng thái started và binding**. Chỉ `unbindService` không dừng started service; chỉ `stopSelf` không ép service hủy ngay nếu còn client bound.

### 3.4. Bảng callback

| Callback | Khi thường được gọi | Nên làm | Không nên làm |
| --- | --- | --- | --- |
| `onCreate()` | Khi instance được tạo lần đầu | Khởi tạo tài nguyên theo service, channel/config nhẹ | HTTP/blocking I/O trên main |
| `onStartCommand(intent, flags, startId)` | Mỗi lệnh start | Xác thực lệnh, enqueue/launch tác vụ, trả policy | Thực hiện sync dài đồng bộ trên main |
| `onBind(intent)` | Có binding đầu tiên cần Binder | Trả `IBinder` thích hợp | Trả nhầm Binder mở quyền cho external callers |
| `onUnbind(intent)` | Mọi client unbind khỏi service | Thả tài nguyên chỉ cần cho binding, cân nhắc `return true` nếu muốn onRebind | Tự coi service chắc chắn kết thúc nếu vẫn started |
| `onRebind(intent)` | Có binding mới sau `onUnbind` đã trả true | Khôi phục trạng thái liên quan binding | Giả định callback này luôn chạy |
| `onDestroy()` | Shutdown bình thường | Hủy scope, unregister/close/release, gọi super | Xem là nơi duy nhất lưu dữ liệu quan trọng |
| `onTaskRemoved(rootIntent)` | Task chứa activity bị remove trong một số cấu hình | UX/state handling nếu cần | Xem là callback chắc chắn cho mọi kill |
| `onTimeout(startId, fgsType)` | Timeout một số FGS trên Android mới | Dừng việc, gọi `stopSelf()` kịp thời | Tiếp tục chạy cho hết HTTP trong timeout |

**Lưu ý:** `onDestroy` không có nghĩa “người dùng đã logout” và không nên tự xóa note/draft/outbox. Vòng đời service và vòng đời dữ liệu người dùng là hai thứ khác nhau.

## 4. Giá trị trả về onStartCommand và phục hồi

### 4.1. START_NOT_STICKY

```kotlin
override fun onStartCommand(
    intent: Intent?,
    flags: Int,
    startId: Int
): Int {
    // Launch work; tự stop khi xong.
    return START_NOT_STICKY
}
```

Nếu hệ thống kill service **sau callback này**, hệ thống không tự tái tạo nó chỉ để chạy lại trừ một số start intents còn đang chờ. Thích hợp với yêu cầu có thể được schedule lại bằng nguồn bền vững và **không cần giữ service sống**. Với offline notes, outbox + WorkManager có thể nhận trách nhiệm phục hồi.

### 4.2. START_STICKY

Sau khi process/service bị kill, hệ thống có thể tái tạo service sau đó nhưng `intent` có thể là **null**. Phù hợp với loại service diễn tả trạng thái cần tồn tại lâu, ví dụ media playback, khi có chính sách resume đúng.

**Sai:** Viết `intent!!.getStringExtra(...)` rồi dùng START_STICKY. Khi được restart với null intent, app có thể crash.

**Quan trọng:** START_STICKY **không hứa service sẽ chạy ngay lập tức hoặc mãi mãi**; nó không thay durable queue, không vô hiệu hóa background/FGS restrictions.

### 4.3. START_REDELIVER_INTENT

Khi bị kill, hệ thống có thể tạo lại và **gửi lại intent đã deliver**. Đây không phải exactly-once: một lệnh gửi HTTP có thể đã được backend xử lý trước khi app nhận ACK.

Nếu dùng:
- Chuyển payload lớn từ Intent sang Room, Intent chỉ mang operation ID.
- Dùng idempotency key phía backend.
- Không đặt access token, body note nhạy cảm trong Intent extras nếu không thật sự cần.
- Test khi process bị kill giữa upload và ACK.

### 4.4. Bảng chọn policy

| Kiểu công việc | Gợi ý | Điều kiện |
| --- | --- | --- |
| Tác vụ tương tác ngắn, có thể làm lại theo yêu cầu | `START_NOT_STICKY` | Không có yêu cầu tự phục hồi service |
| Phát nhạc cần resume khi hệ thống tạo lại | `START_STICKY` theo media architecture | Dữ liệu playback bền vững, handle null intent |
| Nhận một command cần re-delivery theo contract | `START_REDELIVER_INTENT` | Command idempotent/recoverable |
| Outbox sync khi offline, cần retry/reboot | **WorkManager** | Không dựa vào restart mode của Service |
| Bound-only monitor | Không cần `onStartCommand` | Lifetime bởi client bindings |

## 5. stopSelf, stopSelf(startId) và stopSelfResult

### 5.1. Một lỗi thường gặp với hai lệnh liên tiếp

```text
T0 start(intent R1) -> onStartCommand(startId=1)
T1 start(intent R2) -> onStartCommand(startId=2)
T2 Job R1 xong -> gọi stopSelf()
T3 Service có thể dừng dù Job R2 chưa xong
```

`stopSelf()` yêu cầu dừng **không điều kiện theo startId**. Vì vậy nếu bạn cho nhiều job chạy đồng thời mà mỗi job tự gọi stopSelf() khi xong, job đầu có thể dừng service trong lúc job khác còn hoạt động.

### 5.2. stopSelf(startId)

`stopSelf(startId)` chỉ yêu cầu stop nếu `startId` được truyền phản ánh start request **mới nhất đã biết**, tránh việc job của startId cũ kết thúc làm dừng service sau khi đã có request mới.

`stopSelfResult(startId)` trả một `Boolean` cho biết yêu cầu stop đã được chấp nhận trong điều kiện đó. **Không** hiểu nó là “`onDestroy` đã chạy xong”, vì destroy là bước lifecycle tiếp theo.

### 5.3. Chỉ startId cũng chưa đủ nếu job chạy song song

Giả sử R2 **kết thúc trước** R1:
- R2 có startId mới nhất, `stopSelfResult(2)` có thể chấp nhận stop;
- nhưng R1 vẫn đang xử lý.

Vì vậy cần **đếm job còn hoạt động** hoặc **serialize tất cả tác vụ trong một hàng đợi**, sau đó chỉ gọi stopSelfResult khi không còn job đang chạy. Đoạn ví dụ foreground service ở mục 8 dùng `activeRequests` và `latestStartId` trên main thread.

### 5.4. Kết thúc service và rời foreground là hai hành động khác

| API | Tác động |
| --- | --- |
| `stopSelf()` | Yêu cầu dừng **started state** của service |
| `stopSelf(startId)` | Yêu cầu dừng nếu không có start request mới hơn |
| `stopSelfResult(startId)` | Tương tự, có kết quả Boolean |
| `Context.stopService(intent)` | Client yêu cầu dừng started service |
| `Context.unbindService(connection)` | Client tháo binding; không xóa started state |
| `Service.stopForeground(STOP_FOREGROUND_REMOVE)` | Service rời foreground và gỡ notification; **không dừng service** |
| `Service.stopForeground(STOP_FOREGROUND_DETACH)` | Service rời foreground nhưng notification được tách, có thể còn hiện sau service dừng |
| `Service.onDestroy()` | Callback dọn dẹp khi shutdown bình thường, **không phải phương thức tự gọi để dừng** |

**Không gọi thẳng `onDestroy()` từ Activity**. Chỉ dùng API start/stop/bind/unbind hợp lệ để hệ thống điều khiển lifecycle.

## 6. Chủ sở hữu tài nguyên và điểm giải phóng

### 6.1. Bảng nguồn tài nguyên

| Tài nguyên | Ai sở hữu hợp lý? | Acquire | Release |
| --- | --- | --- | --- |
| Service coroutine scope | `Service` instance | Tạo `SupervisorJob` và `CoroutineScope` | `scope.cancel()` ở `onDestroy`/timeout |
| Job cho từng start request | Service hoặc coordinator | `scope.launch` | Job tự hoàn tất hoặc `cancel` khi dừng |
| Bound `ServiceConnection` | Activity/Fragment/owner UI | `bindService` | `unbindService` đối xứng |
| Dynamic `BroadcastReceiver` | Context đăng ký (Service/Activity) | `registerReceiver` | `unregisterReceiver` một lần |
| `SensorEventListener` | Component cần sensor | `registerListener` | `unregisterListener` |
| Location callback | Component đăng ký request | Request location updates | Remove updates/callback |
| MediaPlayer/Camera/Recorder | Component đang dùng thiết bị | Mở/acquire | `release`/`close`/`stop` theo API |
| SQLite `Cursor` thủ công | Scope đọc query | `rawQuery` | `cursor.use { ... }` |
| InputStream/OutputStream | Scope thao tác file | Mở stream | `use { ... }` |
| Socket / OkHttp response body | Scope HTTP/network | Connect/receive | Close response/stream khi xong |
| WakeLock nếu thật sự cần | Owner của tác vụ ngắn | Acquire với timeout | Release trong `finally` |
| Foreground notification | Foreground service | `startForeground` | Dừng service hoặc `stopForeground` đúng ý |
| Room database singleton | Application/DI container | Mở app-scoped DB | App container/test teardown; không đóng mỗi service |
| ViewModel `StateFlow` collection | UI/lifecycle owner | lifecycle-aware collection | Dừng theo lifecycle |

### 6.2. Không đóng tài nguyên thuộc Application từ một Service

Một lỗi phổ biến:

```kotlin
override fun onDestroy() {
    applicationRoomDatabase.close() // SAI nếu DB là singleton toàn app.
    super.onDestroy()
}
```

Nếu Room database được DI container cung cấp cho cả UI và WorkManager, Service **không sở hữu database** và không nên đóng nó lúc kết thúc. Quy tắc chung: **component nào tạo hoặc được giao quyền sở hữu resource thì component đó chịu trách nhiệm release**; nếu Service chỉ *mượn* Repository/Room singleton, đừng release nó.

### 6.3. Mỗi lần acquire phải có đường release

Khi resource chỉ tồn tại trong một hàm, ưu tiên `use`/`try-finally`:

```kotlin
suspend fun readHeader(file: java.io.File): String =
    kotlinx.coroutines.withContext(
        kotlinx.coroutines.Dispatchers.IO
    ) {
        file.bufferedReader().use { reader ->
            reader.readLine().orEmpty()
        }
    }
```

`use` đóng reader khi thoát thành công, có exception hoặc coroutine bị hủy **nếu execution đi qua khối finally bình thường**. Nếu process bị kill, Kotlin `finally` không phải một callback có thể tin cậy; OS thu hồi process resources, còn dữ liệu nghiệp vụ chưa commit phải được phục hồi riêng.

### 6.4. Idempotent cleanup

Khi timeout, user bấm Stop và `onDestroy` diễn ra gần nhau, code release nên **idempotent**: gọi hai lần không đóng sai resource của phiên mới và không ném lỗi không cần thiết.

```kotlin
package com.example.notes.sync

class CloseOnce(
    private val releaseAction: () -> Unit
) {
    private var closed = false

    @Synchronized
    fun close() {
        if (closed) return
        closed = true
        releaseAction()
    }
}
```

**Phạm vi:** `CloseOnce` là helper minh họa. Nếu `releaseAction` ném exception, `closed` vẫn thành true để không thử release một handle đã ở trạng thái không rõ; production cần quyết định cách ghi nhận lỗi và có thể đưa từng resource vào close guards riêng. Không xem idempotent cleanup là lời hứa mọi external API đều an toàn khi gọi close hai lần.

## 7. Structured concurrency và cancellation trong Service

### 7.1. Service-owned scope

```kotlin
private val serviceJob =
    kotlinx.coroutines.SupervisorJob()

private val serviceScope =
    kotlinx.coroutines.CoroutineScope(
        serviceJob +
        kotlinx.coroutines.Dispatchers.Main.immediate
    )

override fun onDestroy() {
    serviceScope.cancel()
    super.onDestroy()
}
```

Cần import extension `kotlinx.coroutines.cancel` khi dùng cách gọi ngắn `serviceScope.cancel()`. Scope trên:
- thuộc một service instance;
- giúp các child jobs bị hủy khi service bị destroy bình thường;
- dùng `SupervisorJob` để một child failure không tự cancel tất cả sibling jobs, nhưng **vẫn phải xử lý exception của từng child**;
- dùng dispatcher Main cho lifecycle/count logic, còn I/O qua `withContext(IO)` hoặc suspend API.

### 7.2. Bảo vệ cancellation

```kotlin
serviceScope.launch {
    try {
        withContext(Dispatchers.IO) {
            repository.uploadPendingNotes()
        }
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (error: java.io.IOException) {
        // Chỉ log metadata; giao retry cho coordinator/WorkManager.
    } finally {
        // Release các resource trong phạm vi job nếu job sở hữu.
    }
}
```

Nếu `catch (e: Exception)` bao cả `CancellationException` rồi coi như thành công, coroutine có thể tiếp tục chạy hoặc UI có thể báo đã gửi dù hệ thống đã yêu cầu dừng.

### 7.3. Không launch GlobalScope từ callback lifecycle

Sai:

```kotlin
override fun onStartCommand(
    intent: Intent?,
    flags: Int,
    startId: Int
): Int {
    GlobalScope.launch {
        uploadPendingNotes()
    }
    return START_NOT_STICKY
}
```

`GlobalScope` không thuộc Service instance. Service có thể dừng nhưng job vẫn còn chạy khi process còn sống, dễ giữ reference đến Service/Activity và sinh duplicate network requests. Cũng không có guarantee qua process death.

### 7.4. Không dùng sleep/busy loop

Sai:

```kotlin
while (true) {
    Thread.sleep(1000)
    checkRoomForPending()
}
```

Một vòng vô hạn có thể tiêu tốn pin và không có recovery policy. Với pending Room operations, dùng WorkManager; với UI bound service thực sự cần cập nhật liên tục, dùng `delay` có cancellation và dừng theo binding/lifecycle.

### 7.5. Cancellation không rollback server

Nếu `uploadPendingNotes()` đã gửi R1, việc `scope.cancel()` có thể hủy HTTP client call ở client, **không bảo đảm backend chưa commit**. Khi cần retry:
- dữ liệu local được lưu vào Room trước khi gửi;
- operation có `operationId` ổn định;
- server hỗ trợ idempotency;
- ACK cập nhật outbox trong Room transaction;
- logout/đổi tài khoản không gửi R1 của A với token B.

Không xóa operation vì coroutine bị cancel hoặc vì Service nhận `onDestroy`.

## 8. Ví dụ thực hành: Foreground service có cleanup đầy đủ

### 8.1. Chọn đúng bài toán trước khi dùng FGS

Giả định người dùng **đang mở ứng dụng và bấm “Đồng bộ ngay”**, muốn thấy một tác vụ đang diễn ra qua notification. Để minh họa các callback và cleanup, ví dụ dùng `ForegroundService` loại `dataSync`. Tuy nhiên, trong một ứng dụng sổ tay thật:
- Nếu mục tiêu là **đồng bộ outbox tin cậy khi app không mở**, dùng `WorkManager` với network constraints/unique work.
- Nếu là **truyền dữ liệu lớn do người dùng chủ động khởi tạo**, xem xét API user-initiated data transfer theo yêu cầu platform.
- Chỉ dùng FGS khi use case và quy định Android/Google Play cho phép. “Muốn code không bị kill” **không phải lý do hợp lệ để giữ FGS vô hạn**.

Mẫu sau minh họa lifecycle. Nó gọi một `SyncRunner` được cung cấp bởi Application; việc gửi operation, retry, idempotency, Room outbox được implement ở tầng data. Không dựng network client hoặc mở Room DB mỗi lần service start.

### 8.2. Manifest và permission

Trích đoạn trong `AndroidManifest.xml` của module app:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_DATA_SYNC" />

    <application>
        <service
            android:name=".sync.NoteSyncForegroundService"
            android:exported="false"
            android:foregroundServiceType="dataSync" />
    </application>
</manifest>
```

**Cách sử dụng trong project:** Nếu đã có manifest, **chèn** `uses-permission` và `service` vào đúng thẻ hiện có, **không tạo hai thẻ `application`**. `dataSync` cần được khai báo với foreground-service-type permission tương ứng trên Android 14+ khi target áp dụng; với type có camera/microphone/location sẽ còn yêu cầu runtime permission và while-in-use restrictions riêng.

Nếu app cần notification không phải FGS hoặc notification user-facing khác ở Android 13+, phải xét `POST_NOTIFICATIONS` theo UX. **Từ chối POST_NOTIFICATIONS không có nghĩa một foreground service hợp lệ không thể khởi chạy**; foreground service notification vẫn chịu cơ chế hiển thị của platform, bao gồm Task Manager. Không dùng việc người dùng từ chối quyền để tìm cách ẩn FGS.

### 8.3. Contract dependency của demo

```kotlin
package com.example.notes.sync

interface SyncRunner {
    /**
     * Một lượt xử lý outbox đang chờ đã được lưu trong Room.
     * Không mang raw note content/token vào Intent.
     * Khi HTTP lỗi, giữ operation để WorkManager retry.
     */
    suspend fun drainAuthorizedPendingNotes()
}

interface SyncServiceDependencies {
    val syncRunner: SyncRunner
}
```

Một `Application` hoặc DI container cung cấp implementation của `SyncServiceDependencies` và `SyncRunner`. Dữ liệu note và operation phải được lưu bền vững trước khi service được đánh thức. Không hardcode access token trong `Service`; implementation phải xác thực account phù hợp ở thời điểm HTTP request.

### 8.4. Service Kotlin với scope, mutex và stopSelfResult

Tạo file `NoteSyncForegroundService.kt` trong package `com.example.notes.sync`:

```kotlin
package com.example.notes.sync

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.util.Log
import androidx.annotation.RequiresApi
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext

class NoteSyncForegroundService : Service() {

    companion object {
        const val ACTION_SYNC =
            "com.example.notes.action.SYNC_NOW"
        private const val CHANNEL_ID = "note_sync"
        private const val NOTIFICATION_ID = 1001
        private const val TAG = "NoteSyncService"
    }

    private val serviceJob: Job = SupervisorJob()
    private val scope =
        CoroutineScope(serviceJob + Dispatchers.Main.immediate)
    private val syncMutex = Mutex()

    // Mọi lần thay đổi ba biến này đều ở main thread:
    // onStartCommand, onTimeout, onDestroy và launch trên Main.
    private var activeRequests = 0
    private var latestStartId = 0
    private var destroying = false

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
        // Chỉ khởi tạo resource service-owned ở đây.
        // Không bắt đầu HTTP/blocking I/O trên main thread.
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(
        intent: Intent?,
        flags: Int,
        startId: Int
    ): Int {
        latestStartId = startId

        // Phải promote rất sớm sau startForegroundService().
        // Type + manifest + permission phải hợp lệ.
        ServiceCompat.startForeground(
            this,
            NOTIFICATION_ID,
            createRunningNotification(),
            ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
        )

        if (intent?.action != ACTION_SYNC) {
            // Chỉ chấp nhận lệnh do app định nghĩa.
            if (activeRequests == 0) {
                stopSelfResult(startId)
            }
            return START_NOT_STICKY
        }

        activeRequests++

        scope.launch {
            try {
                // Không cho hai start requests cùng instance
                // gửi outbox song song.
                syncMutex.withLock {
                    val deps = application as SyncServiceDependencies
                    withContext(Dispatchers.IO) {
                        deps.syncRunner.drainAuthorizedPendingNotes()
                    }
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                // Không log payload note, token, HTTP body.
                // Trạng thái phải còn ở Room để retry/recover.
                Log.w(TAG, "Lượt sync không hoàn tất; giữ outbox.")
            } finally {
                // Launch trên Main -> các biến lifecycle cập nhật
                // trên Main dù I/O bên trong dùng Dispatchers.IO.
                activeRequests--

                if (!destroying && activeRequests == 0) {
                    // Không dừng nếu có startId mới hơn.
                    stopSelfResult(latestStartId)
                }
            }
        }

        // App không nên đòi service tự restart vô hạn;
        // pending operations thuộc về Room + WorkManager.
        return START_NOT_STICKY
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "Đồng bộ ghi chú",
                NotificationManager.IMPORTANCE_LOW
            )
            val manager =
                getSystemService(NotificationManager::class.java)
            manager.createNotificationChannel(channel)
        }
    }

    private fun createRunningNotification(): Notification =
        NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(android.R.drawable.stat_sys_upload)
            .setContentTitle("Đang đồng bộ ghi chú")
            .setContentText("Đang xử lý các thay đổi đã lưu")
            .setOngoing(true)
            .build()

    @RequiresApi(Build.VERSION_CODES.VANILLA_ICE_CREAM)
    override fun onTimeout(startId: Int, fgsType: Int) {
        // Android 15+ có timeout với dataSync.
        // Phải dừng trong khoảng thời gian rất ngắn.
        destroying = true
        scope.cancel()
        stopSelf()
    }

    override fun onDestroy() {
        destroying = true
        scope.cancel()
        // Notification FGS được hệ thống quản lý khi service
        // thực sự dừng; không gọi stopForeground để "dừng" service.
        super.onDestroy()
    }
}
```

**Những điểm phải hiểu trước khi dùng code:**

1. **`ServiceCompat.startForeground()` được gọi ngay** trong `onStartCommand`, trước khi khởi chạy coroutine. Khi app gọi `startForegroundService`, Android yêu cầu service promote trong vài giây; việc chạy network trước rồi mới promote có thể gây lỗi `ForegroundServiceDidNotStartInTimeException`.
2. `onStartCommand` chạy trên main thread. `activeRequests` và `latestStartId` chỉ được cập nhật ở main thread nên không cần synchronized trên những biến này trong demo.
3. `syncMutex.withLock` serialize các lượt gọi đến **cùng một service instance**. Đây **không** phải mutex xuyên các worker/process/thiết bị. Nếu một WorkManager Worker khác cũng gửi cùng outbox, tầng Repository cần DB claim/lease và backend idempotency.
4. `withContext(Dispatchers.IO)` giúp xử lý blocking I/O không chặn main. Nếu `drainAuthorizedPendingNotes()` đã là suspend với dispatcher thích hợp, tầng repository có thể tự quản lý dispatcher.
5. `activeRequests` chỉ giảm trong `finally`, dù job thành công, ném exception hoặc bị cancel. Khi tất cả request kết thúc, service gọi `stopSelfResult(latestStartId)`.
6. `START_NOT_STICKY` nghĩa sau khi bị kill không dựa vào hệ thống để re-create service chỉ vì muốn sync tiếp. **Room outbox và WorkManager** phải xử lý việc bền vững bên ngoài demo.
7. `onTimeout` xử lý giới hạn Android 15+ cho `dataSync`, hủy scope và dừng nhanh. Không cố “chờ request HTTP đang gửi kết thúc” quá lâu; backend có thể đã commit, nên retry dựa vào operation ID.
8. `onDestroy` dọn coroutine scope ở đường shutdown bình thường. Khi system kill process hoặc người dùng nhấn **Stop** ở Task Manager Android 13+, callback **có thể hoàn toàn không được gửi**.
9. Notification chỉ hiển thị trạng thái chung, **không đưa title/body note, token hoặc dữ liệu nhạy cảm** vào `Notification`.
10. Mẫu chỉ định scope của FGS, **không làm backend sync tự đúng**: xử lý 401, 409/412, mất ACK, outbox transaction, retry và account isolation thuộc `SyncRunner`/Repository/WorkManager.
11. Nếu cấu hình type/permission sai, promotion có thể ném `SecurityException` hoặc exception khác. Cần xác minh manifest, permission và eligibility trước khi chạy; **không nuốt exception rồi âm thầm coi service đang foreground**.

### 8.5. Tránh một lỗi tinh vi: service chỉ started hay đã bound?

`NoteSyncForegroundService` trên trả `null` ở `onBind` và chỉ có **started lifecycle**. Nó không hỗ trợ UI bind. Vì vậy `stopSelfResult(latestStartId)` có thể làm service hủy sau các jobs cuối cùng.

Nếu biến service này thành **started + bound**, phải xét thêm trạng thái client bindings; dù started state đã được dừng, service có thể còn sống vì Activity đang bind. Đừng sao chép nguyên cách shutdown sang hybrid service rồi kỳ vọng `onDestroy` được gọi ngay.

## 9. Bắt đầu foreground service và dừng đúng lúc

### 9.1. Gọi khi Activity đang hiển thị

Từ một sự kiện người dùng trực tiếp như nút Compose “Đồng bộ ngay”:

```kotlin
import android.content.Context
import android.content.Intent
import androidx.core.content.ContextCompat

fun requestVisibleSync(context: Context) {
    val intent = Intent(
        context,
        NoteSyncForegroundService::class.java
    ).apply {
        action = NoteSyncForegroundService.ACTION_SYNC
    }

    // Chỉ gọi khi UI đang ở trạng thái được phép launch FGS.
    ContextCompat.startForegroundService(context, intent)
}
```

Trong Composable, gọi function này **từ callback onClick** của Button, không gọi từ thân Composable mỗi lần recompose:

```kotlin
@Composable
fun SyncNowButton() {
    val context = LocalContext.current

    Button(onClick = { requestVisibleSync(context) }) {
        Text("Đồng bộ ngay")
    }
}
```

Để dùng đoạn Compose trong project, import `androidx.compose.material3.Button`, `Text`, `androidx.compose.runtime.Composable` và `androidx.compose.ui.platform.LocalContext`. `ContextCompat` có trong AndroidX Core. Trong production, cần xử lý hợp lý trường hợp thiết bị/target SDK không cho start FGS tại thời điểm request, thay vì crash và mất outbox.

### 9.2. Android không cho khởi chạy FGS từ mọi ngữ cảnh

Đặc biệt với app target Android 12 (API 31)+, có hạn chế **khởi chạy foreground service khi app ở background**, trừ những exemption được tài liệu liệt kê. Gọi FGS từ một broadcast hoặc sync scheduler vô điều kiện có thể gây `ForegroundServiceStartNotAllowedException`.

Trên Android 14+ nếu foreground type yêu cầu permission while-in-use, việc app background không được dùng resource có thể ném `SecurityException` ngay khi tạo/khởi chạy service dù đã được cấp permission khi app foreground. Đây là một phần lý do cần chọn purpose-built API/WorkManager khi phù hợp.

### 9.3. Chủ động dừng từ UI

Nếu ứng dụng hỗ trợ “Dừng đồng bộ ngay”:

```kotlin
fun stopVisibleSync(context: Context) {
    context.stopService(
        Intent(context, NoteSyncForegroundService::class.java)
    )
}
```

`stopService` yêu cầu dừng **started service**. Trong đường shutdown bình thường, service nhận `onDestroy` và hủy scope. **Không** coi thao tác này là rollback HTTP; giữ outbox operations chưa ACK để Worker tiếp tục sau.

Nếu app cần nút stop theo từng operation, phải thiết kế cancellation/DB state theo operation ID; stopService dừng cả service, **không chỉ một request**.

### 9.4. stopForeground không phải stopSelf

```kotlin
// Bên trong Service:
stopForeground(STOP_FOREGROUND_REMOVE)
```

Đoạn trên **chỉ rời foreground và gỡ notification**. Service còn ở started state nếu chưa gọi `stopSelf`/`stopService` và có thể bị hệ thống kill nhanh hơn. Trường hợp muốn kết thúc hoàn toàn, ưu tiên `stopSelfResult(startId)` hoặc `stopSelf()` rồi để hệ thống xử lý FGS notification tương ứng.

**Cấm anti-pattern:** gọi `stopForeground(STOP_FOREGROUND_REMOVE)` giữa lúc vẫn chạy network lâu để “ẩn thông báo”, giữ service chạy nền trái chính sách foreground. Nếu công việc không cần foreground, chuyển sang WorkManager.

### 9.5. Notification lifecycle

Các trường hợp:
- FGS được promote: có notification theo hệ thống.
- Khi dừng service: hệ thống xử lý notification FGS; nếu có notification “Đã hoàn tất” riêng thì tạo notification mới theo yêu cầu và permission.
- `STOP_FOREGROUND_REMOVE`: gỡ notification foreground.
- `STOP_FOREGROUND_DETACH`: tách notification, có thể giữ hiện sau khi service dừng; chỉ dùng khi UX có lý do rõ.
- Android có cơ chế hiển thị/defer notification FGS khác nhau theo phiên bản, nhưng app vẫn phải thực thi tiền điều kiện startForeground.
- Android 13+ có Task Manager cho phép người dùng dừng app đang chạy FGS; đừng cố ngăn quyền kiểm soát đó.

## 10. Ví dụ Bound Service: kết nối chỉ khi UI cần

### 10.1. Bài toán

Một Activity có màn hình **đồng hồ phiên học** muốn đọc một counter được cập nhật từ `ACTION_TIME_TICK` hệ thống. Màn hình có thể rời đi; khi không còn ai bind, service **không cần tồn tại**. Đây là demo minh họa callback/binder/receiver cleanup; trong app thật, đồng hồ đơn giản thường không cần Service vì có thể tính từ timestamp và ViewModel.

### 10.2. Bound Service cung cấp StateFlow

Tạo `ClockBoundService.kt`:

```kotlin
package com.example.notes.monitor

import android.app.Service
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.Binder
import android.os.IBinder
import androidx.core.content.ContextCompat
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

class ClockBoundService : Service() {

    inner class LocalBinder : Binder() {
        fun getService(): ClockBoundService =
            this@ClockBoundService
    }

    private val binder = LocalBinder()
    private val _minuteTicks = MutableStateFlow(0)
    val minuteTicks: StateFlow<Int> = _minuteTicks.asStateFlow()

    private var tickReceiverRegistered = false

    private val tickReceiver = object : BroadcastReceiver() {
        override fun onReceive(
            context: Context?,
            intent: Intent?
        ) {
            if (intent?.action == Intent.ACTION_TIME_TICK) {
                // Callback thật ngắn, không gọi network/I/O.
                _minuteTicks.value += 1
            }
        }
    }

    override fun onCreate() {
        super.onCreate()

        // ACTION_TIME_TICK được đăng ký động khi service sống,
        // không khai báo receiver này trong Manifest.
        ContextCompat.registerReceiver(
            this,
            tickReceiver,
            IntentFilter(Intent.ACTION_TIME_TICK),
            ContextCompat.RECEIVER_NOT_EXPORTED
        )
        tickReceiverRegistered = true
    }

    override fun onBind(intent: Intent?): IBinder = binder

    override fun onDestroy() {
        if (tickReceiverRegistered) {
            unregisterReceiver(tickReceiver)
            tickReceiverRegistered = false
        }
        super.onDestroy()
    }
}
```

**Chức năng và giới hạn:**
- Receiver đăng ký bằng **Service context**, nên chỉ tồn tại khi Service đang sống; `unregisterReceiver` ở `onDestroy` tương ứng `registerReceiver`.
- Receiver chỉ tăng counter trong RAM, không dùng để lưu dữ liệu quan trọng.
- `ContextCompat.RECEIVER_NOT_EXPORTED` phù hợp để tránh mở receiver cho external app trong ví dụ này; với một số broadcast từ privileged system apps, chính sách exported cần xem lại theo tài liệu.
- `minuteTicks` không phải thời gian thực tuyệt đối. Nếu thiết bị ngủ/ứng dụng bị kill, số ticks có thể không phản ánh phút trôi qua; để tính thời lượng thật, lưu elapsed timestamp hợp lệ thay vì đếm broadcast.
- Không cần `stopSelf()` vì service **chỉ bound** (không gọi startService).
- Local Binder chỉ nên dùng trong **cùng process** theo kiến trúc app. Khi cần IPC cross-process, dùng giao diện/bảo vệ permission thích hợp, không ép kiểu local binder từ process khác.

### 10.3. Manifest cho bound service

Trích đoạn bên trong `<application>`:

```xml
<service
    android:name=".monitor.ClockBoundService"
    android:exported="false" />
```

`android:exported="false"` giảm bề mặt bị app khác bind vào trong ví dụ nội bộ. **Không coi cờ này là cơ chế phân quyền cho backend**: Service không được tự mở một endpoint HTTP theo account chỉ vì client local đã bind thành công.

### 10.4. Activity bind trong onStart, unbind trong onStop

Tạo Activity mẫu:

```kotlin
package com.example.notes.monitor

import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.ServiceConnection
import android.os.Bundle
import android.os.IBinder
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

class ClockMonitorActivity : ComponentActivity() {

    private var serviceForUi by mutableStateOf<ClockBoundService?>(null)
    private var bindingRegistered = false

    private val connection = object : ServiceConnection {
        override fun onServiceConnected(
            name: ComponentName?,
            binder: IBinder?
        ) {
            serviceForUi =
                (binder as? ClockBoundService.LocalBinder)
                    ?.getService()
        }

        override fun onServiceDisconnected(
            name: ComponentName?
        ) {
            // Chỉ khi kết nối mất bất ngờ; không phải khi unbind.
            serviceForUi = null
        }

        override fun onBindingDied(name: ComponentName?) {
            serviceForUi = null
            // Nếu còn cần, chủ động unbind + bind lại có kiểm soát.
        }

        override fun onNullBinding(name: ComponentName?) {
            serviceForUi = null
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            ClockMonitorScreen(serviceForUi)
        }
    }

    override fun onStart() {
        super.onStart()

        // Đánh dấu đã yêu cầu bind để biết phải unbind sau đó.
        bindingRegistered = true
        try {
            bindService(
                Intent(this, ClockBoundService::class.java),
                connection,
                Context.BIND_AUTO_CREATE
            )
        } catch (error: RuntimeException) {
            // Trường hợp bind fail/permission issue, dọn an toàn.
            runCatching { unbindService(connection) }
            bindingRegistered = false
            serviceForUi = null
        }
    }

    override fun onStop() {
        serviceForUi = null
        if (bindingRegistered) {
            unbindService(connection)
            bindingRegistered = false
        }
        super.onStop()
    }
}
```

**Điểm quan trọng trong `bindService`:** Một vài ví dụ chỉ gọi `unbindService` nếu `onServiceConnected` đã chạy. Điều này sai về ownership vì quá trình bind đã được đăng ký **trước khi callback connection xảy ra**. Activity cần ghi nhận rằng nó **đã yêu cầu bind**, rồi unbind khi kết thúc scope, kể cả callback chưa đến. Theo tài liệu `Context.bindService`, client phải có đường `unbindService` ngay cả khi kết quả bind trả false để giải phóng registration đã tạo.

`onServiceDisconnected` báo **mất connection bất thường** như process service bị kill; nó **không** được gọi khi Activity tự `unbindService`. Vì vậy khi `onStop` phải chủ động set `serviceForUi=null`.

### 10.5. Compose đọc StateFlow qua lifecycle

```kotlin
package com.example.notes.monitor

import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun ClockMonitorScreen(service: ClockBoundService?) {
    if (service == null) {
        Text("Chưa kết nối bộ theo dõi.")
        return
    }

    val minuteTicks by service.minuteTicks.collectAsStateWithLifecycle()
    Text("Số tín hiệu phút: " + minuteTicks)
}
```

Khi Activity rời màn hình, nó unbind; bound-only service có thể được hủy và receiver được unregister. **Không để service giữ reference trực tiếp tới Activity/Composable/View**; UI quan sát `StateFlow` khi đã có binder.

### 10.6. Khi nào đăng ký receiver ở Activity thay vì Service?

Nếu sự kiện chỉ hữu ích khi Activity hiển thị, đăng ký bằng Activity context trong `onStart` rồi unregister trong `onStop` thường đơn giản hơn. Nếu cần nhận sự kiện trong lifetime của bound service độc lập với Activity, đăng ký bằng Service context như demo. Không đăng ký receiver bằng Application context rồi kỳ vọng hệ thống tự hủy khi Activity đóng.

## 11. BroadcastReceiver: vòng đời ngắn và nguyên tắc unregister

### 11.1. Hai kiểu receiver

| Kiểu | Thời gian sống | Dọn dẹp |
| --- | --- | --- |
| Context-registered `BroadcastReceiver` | Theo context đăng ký, từ `registerReceiver` đến `unregisterReceiver` hoặc context không còn hiệu lực | **Unregister đối xứng** để tránh leak |
| Manifest-declared receiver | Được Android kích hoạt theo action/hạn chế platform | Không có `unregisterReceiver` tương ứng, callback phải rất ngắn |

**Không đăng ký động mỗi lần onStart mà không unregister onStop.** Khi rotate Activity, các instance cũ có thể bị giữ vì receiver reference.

### 11.2. onReceive không phải chỗ thực hiện sync lâu

Sai:

```kotlin
override fun onReceive(context: Context, intent: Intent) {
    Thread.sleep(20_000)
    uploadAllPendingNotes()
}
```

`onReceive` thường chạy trên main thread và có giới hạn thời gian nghiêm ngặt; block quá lâu có thể ANR. Bắt đầu một `Thread` bất chấp rồi return cũng không bảo đảm process còn sống; system có thể reclaim process sau `onReceive`.

Hướng đúng:
1. Kiểm tra action/intent/permission.
2. Cập nhật một state nhỏ nếu thực sự cần.
3. Schedule `WorkManager` cho công việc bền vững.
4. Return nhanh.

### 11.3. Ví dụ receiver chỉ đánh thức WorkManager

```kotlin
package com.example.notes.sync

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/**
 * Receiver chỉ là trigger, không chạy HTTP lâu.
 * WorkScheduler phải lưu unique work bằng WorkManager,
 * và payload phải được lưu Room trước đó.
 */
class SyncWakeReceiver(
    private val wake: (Context) -> Unit
) : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != ACTION_WAKE) return
        wake(context.applicationContext)
    }

    companion object {
        const val ACTION_WAKE =
            "com.example.notes.action.WAKE_SYNC"
    }
}
```

**Lưu ý:** Receiver có constructor callback trên là ví dụ dành cho **đăng ký động** trong code, không đưa thẳng vào Manifest vì hệ thống tạo manifest receiver bằng constructor mặc định. Khi phát broadcast từ ngoài app, phải kiểm tra origin/permission, không tin Intent extras chứa account/token. Với nhu cầu **trong nội bộ app**, thường gọi trực tiếp scheduler thay cho broadcast sẽ dễ kiểm soát hơn.

### 11.4. goAsync không tạo “service vô hạn”

`BroadcastReceiver.goAsync()` cho phép hoàn tất một ít xử lý ngoài `onReceive` trước khi gọi `PendingResult.finish()`, nhưng vẫn có giới hạn thời gian. Nó **không** thích hợp để tải file lớn hoặc đồng bộ offline dài hạn.

Nếu dùng:
- phải gọi `finish()` trong `finally`;
- không giữ `PendingResult` vô hạn;
- không nuốt cancellation;
- ưu tiên schedule WorkManager nếu cần công việc sống qua process death.

### 11.5. Receiver được đăng ký động cần cờ exported phù hợp

Ví dụ AndroidX:

```kotlin
ContextCompat.registerReceiver(
    context,
    receiver,
    IntentFilter("com.example.notes.action.INTERNAL_WAKE"),
    ContextCompat.RECEIVER_NOT_EXPORTED
)
```

Chọn `RECEIVER_NOT_EXPORTED` khi chỉ xử lý broadcast trong app, `RECEIVER_EXPORTED` khi cần nhận từ bên ngoài và đã có kiểm soát permission/input. **Không thay cờ ngẫu nhiên để “fix” việc không nhận được một privileged system broadcast**; đọc yêu cầu riêng của nguồn broadcast và API level.

## 12. Giải phóng listener, sensor, network và file

### 12.1. Listener phải được tháo đúng callback

Một `SensorEventListener` nên được đăng ký/unregister bằng **cùng listener instance**:

```kotlin
private lateinit var sensorManager: SensorManager
private val sensorListener = object : SensorEventListener {
    override fun onSensorChanged(event: SensorEvent?) {
        // Xử lý nhanh, không giữ sensor events nếu không cần.
    }
    override fun onAccuracyChanged(
        sensor: Sensor?,
        accuracy: Int
    ) = Unit
}

fun beginSensing() {
    sensorManager.registerListener(
        sensorListener,
        sensorManager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER),
        SensorManager.SENSOR_DELAY_NORMAL
    )
}

fun endSensing() {
    sensorManager.unregisterListener(sensorListener)
}
```

Đây là **đoạn minh họa trong class sở hữu sensor**, cần import `android.hardware.SensorManager`, `SensorEventListener`, `SensorEvent` và `Sensor`. Trong production phải kiểm tra sensor có tồn tại, kết quả register thành công và policy permission/power. Nếu listener thuộc Service, gọi `endSensing` ở shutdown bình thường; nếu chỉ thuộc một screen, để screen lifecycle sở hữu và release khi rời screen.

### 12.2. Location, Camera, Recorder và MediaPlayer

Tài nguyên phần cứng thường có state machine riêng; không chỉ gọi `scope.cancel()`:
- Location: `removeLocationUpdates` hoặc tháo callback đã đăng ký.
- CameraX: unbind camera use cases theo LifecycleOwner phù hợp; Camera2: close CameraDevice/CaptureSession đúng thứ tự.
- MediaRecorder: stop/release tùy trạng thái, xử lý exception nếu chưa start.
- MediaPlayer: release instance khi không còn dùng; quản lý audio focus và playback state.
- Microphone: tuân thủ foreground-service type, runtime permission và while-in-use restrictions.

**Đừng gọi `release()` trên tài nguyên thuộc media component khác** chỉ vì một Activity bị rotate. Xác định rõ ownership và truyền trạng thái qua lifecycle-aware API.

### 12.3. Socket và HTTP responses

Với HTTP client:
- Close response body và stream (hoặc dùng `use`).
- Hủy call khi không còn cần, nhưng nhớ server có thể đã nhận request.
- Không tạo một OkHttpClient lớn mới mỗi `onStartCommand` nếu DI container cung cấp shared client.
- Không giữ reference tới Activity trong interceptor/callback lâu hơn vòng đời.
- Khi hủy Service do logout, không tự đánh dấu operation đã upload thành công nếu chưa có ACK.

### 12.4. WakeLock chỉ khi có lý do, luôn có timeout

`WakeLock` sai cách có thể làm hao pin nghiêm trọng. Không dùng nó như một cách “giữ Service sống mãi”. WorkManager/JobScheduler đã tích hợp cơ chế scheduling phù hợp cho phần lớn background tasks.

Nếu use case đặc biệt cần WakeLock:
- giới hạn thời gian `acquire(timeoutMillis)`;
- release trong `finally` nếu đang held;
- không chuyển ownership mơ hồ giữa jobs;
- kiểm thử stop/error/timeout;
- không giữ khóa qua các thao tác chờ người dùng.

### 12.5. StateFlow/observer không phải tự nhiên vô hại

Một coroutine `collect` Flow vô hạn trong `GlobalScope` có thể giữ Repository/service/Activity mãi khi UI đã rời đi. Sử dụng:
- `viewModelScope` cho luồng gắn ViewModel;
- `collectAsStateWithLifecycle`/`repeatOnLifecycle` cho UI;
- `serviceScope` cho luồng thuộc Service và `cancel()` khi service kết thúc;
- `callbackFlow { awaitClose { unregisterListener(...) } }` cho API callback-based, nếu thiết kế một adapter có lifecycle tương ứng.

**Đừng** mở `Room Flow` trong Service chỉ để giữ UI cập nhật khi không có màn hình nào cần nó.

## 13. onDestroy không được bảo đảm: xử lý process death

### 13.1. Đường dừng bình thường

```text
Hoàn thành job
      |
      v
stopSelfResult(latestStartId)
      |
      v
Service không còn started/bound
      |
      v
onDestroy()
      |
      +-- scope.cancel()
      +-- unregisterReceiver()
      +-- sensorManager.unregisterListener()
      +-- mediaPlayer.release() / stream.close()
      |
      v
Service instance kết thúc
```

Đây là đường mà callback dọn tài nguyên theo vòng đời có thể chạy.

### 13.2. Khi tiến trình bị kill, không chờ onDestroy

```text
ForegroundService / Activity / Worker
             |
             v
OS kill process / app crash / user Stop (Task Manager)
             |
             X  Không có guarantee onDestroy()/finally()/onTaskRemoved()
             |
             v
OS reclaim process memory / file descriptors
             |
             v
App mở lại:
  Room outbox tồn tại nếu đã COMMIT
  Worker/recovery đọc và xử lý phần còn lại
```

Khi Android chấm dứt cả tiến trình:
- Các tài nguyên **trong process** (RAM, thread, file descriptors) được OS thu hồi.
- `onDestroy()` hoặc `finally` trong coroutine **không phải lúc nào cũng chạy**.
- Các tác động bên ngoài (server HTTP đã commit, remote session, file đã ghi dở) không tự rollback.
- Room/SQLite transaction có tính nguyên tử khi dùng đúng API: một transaction commit thì vẫn tồn tại, transaction chưa commit phải rollback theo database semantics.
- App phải định nghĩa **recovery** dựa trên trạng thái bền vững thay vì chỉ cố giải phóng memory khi không còn process.

Đặc biệt trên Android 13+, khi người dùng chọn **Stop** từ Task Manager cho app đang có FGS, hệ thống có thể dừng **toàn bộ app mà không gửi callback**. Không cố can thiệp để ngăn người dùng dừng.

### 13.3. onTaskRemoved không thay onDestroy

`Service.onTaskRemoved(rootIntent)` có thể được gọi khi người dùng loại task liên quan khỏi màn hình đa nhiệm trong một số điều kiện. Nhưng:
- **Không phải** tín hiệu chung cho mọi app kill, force-stop hoặc crash.
- Hành vi phụ thuộc cấu hình task, thuộc tính service và OS.
- Không dùng làm chỗ **duy nhất** ghi draft, outbox hoặc báo ACK.
- Không dùng để tự start lại FGS bất chấp background-start restrictions.

Nếu app cần cleanup khi người dùng điều hướng đi, quan sát lifecycle UI đúng cách; nếu cần công việc tồn tại sau app close, dùng WorkManager và Room.

### 13.4. Đường recovery của sổ tay

Giả sử:
- A/N01 có bản sửa local mới;
- Room đã commit nội dung + outbox R1;
- Service gọi HTTP PATCH R1 rồi app bị kill trước khi nhận ACK.

```text
Room transaction:
   notes[A,N01] = nội dung mới, PENDING
   outbox[R1] = PENDING, operationId ổn định
          |
          v
HTTP PATCH R1 --------> server có thể commit
          |
          X app bị kill, không có ACK vào Room
          |
          v
WorkManager retry / app re-open
          |
          v
Gửi lại R1 cùng Idempotency-Key
          |
          v
Server trả trạng thái đã xử lý (theo contract)
          |
          v
Room transaction ACK R1
```

**Không** tạo operation R2 mới chỉ vì lần HTTP đầu không nhận được ACK. Backend cần xử lý idempotency/request fingerprint. WorkManager đảm nhiệm lịch chạy bền vững, **không bảo đảm HTTP chỉ được gửi đúng một lần**.

### 13.5. Room transaction nên bao lấy điều gì?

```kotlin
// Pseudocode trong Repository, không phải API DAO đầy đủ.
database.withTransaction {
    dao.updateNoteContent(accountId, noteId, body)
    dao.insertPendingOperation(
        operationId = stableOperationId,
        accountId = accountId,
        noteId = noteId
    )
}

// Gửi thông báo đồng bộ sau COMMIT:
// syncScheduler.requestSync(accountId)
```

Cả hai thay đổi **nội dung + outbox** phải commit hoặc rollback cùng nhau. Dấu `onDestroy` không phải nơi tạo operation; nếu Service không được gọi onDestroy, dữ liệu vẫn phải có đường phục hồi.

**Lưu ý:** Code giả định các method DAO/`database` được khai báo trong project thật; đừng coi đoạn pseudocode này là tệp có thể compile độc lập. Với API real, outbox phải có payload/version/owner cần thiết để retry đúng.

## 14. Giới hạn foreground service theo Android phiên bản

Các thay đổi hệ điều hành ảnh hưởng trực tiếp đến **khi nào service có thể sống, phải dừng và cleanup**.

| Android | Điều cần quan tâm | Tác động đến vòng đời |
| --- | --- | --- |
| Android 8 / API 26 | Background service limits; `startForegroundService` yêu cầu promote kịp | Không bắt đầu service nền tùy ý; promote trong vài giây, thường nói **5 giây** |
| Android 9 / API 28 | FGS cần `FOREGROUND_SERVICE` permission khi target áp dụng | Thiếu permission có thể khiến service không start hợp lệ |
| Android 12 / API 31 | Hạn chế launch FGS từ background khi target 31+ | `ForegroundServiceStartNotAllowedException` nếu không đủ điều kiện/exemption |
| Android 13 / API 33 | Người dùng có Task Manager để stop app có FGS | App bị stop có thể **không nhận callbacks**, cần state bền vững |
| Android 13 / API 33 | Runtime `POST_NOTIFICATIONS` cho notification theo policy | Không nhầm việc từ chối permission với việc FGS không thể chạy |
| Android 14 / API 34 | FGS type và type-specific permissions bắt buộc khi target 34+ | Manifest/type/runtime prerequisites phải đúng |
| Android 14 / API 34 | Một số FGS cần while-in-use permission | Không tự launch từ background khi permission chỉ active lúc foreground |
| Android 15 / API 35 | FGS `dataSync` và `mediaProcessing` có giới hạn tổng **6 giờ trong 24 giờ** khi app background/target áp dụng | Service nhận `onTimeout(startId,fgsType)`, phải `stopSelf` nhanh |
| Android 15 / API 35 | `BOOT_COMPLETED` không còn được tùy ý launch một số FGS types khi target 35+ | Không viết boot receiver start FGS để “phục hồi mọi sync” |
| Android 16 / API 36 | Một số jobs chạy từ FGS cũng chịu **JobScheduler quotas**, gồm WorkManager/DownloadManager theo tài liệu | Có FGS không làm mọi background job được miễn quota |
| Mọi phiên bản | Process có thể bị kill, network/permission có thể đổi | `onDestroy` không thể là giải pháp phục hồi bền vững |

**Lưu ý về điều kiện áp dụng:** Một số thay đổi dựa trên **`targetSdkVersion`**, số khác dựa trên **OS chạy thực tế**. Đừng đọc bảng như mọi hạn chế áp cho mọi target trên mọi phiên bản. Khi build/release, đối chiếu Android Developers cho targetSdk hiện tại và từng foreground-service type cụ thể.

### 14.1. Android 15 dataSync timeout

Đối với app target Android 15+:
- Giới hạn tổng **6 giờ / 24 giờ** áp cho nhóm `dataSync` FGS đang chạy nền; `mediaProcessing` có hạn mức riêng.
- Khi hết hạn, hệ thống gọi `Service.onTimeout(int startId, int fgsType)`.
- Service có một khoảng thời gian rất ngắn để gọi `stopSelf()`; nếu không, app có thể crash bằng `RemoteServiceException`.
- Chỉ đặt `scope.cancel()` mà **không `stopSelf()`** là chưa đủ.
- Nếu đã có outbox bền vững, có thể dừng mà không xóa trạng thái người dùng.
- Không tìm cách chia một task dài thành nhiều service instances để “lách” quota; hạn mức có thể tính tổng theo app/type.

**Không xem 6 giờ là thời lượng được khuyến khích sử dụng**. Một lượt đồng bộ ghi chú bình thường nên hoàn tất sớm hoặc dùng WorkManager theo nhu cầu.

### 14.2. shortService có deadline ngắn hơn

FGS loại `shortService` có thời hạn chỉ khoảng **3 phút**, với timeout/ANR policy riêng, và không phải loại chung cho mọi tác vụ kéo dài. Nếu sử dụng, phải xử lý `onTimeout` phiên bản API phù hợp và dừng công việc đúng giới hạn. Không đổi `dataSync` sang `shortService` chỉ để né các permission/scheduling restrictions.

### 14.3. Tránh START_STICKY để lách background restrictions

`START_STICKY` mô tả restart behavior **khi hệ thống kill service**, không cấp phép vô hạn để khởi chạy FGS từ background trong mọi điều kiện. Nó không thay:
- background-start eligibility;
- foreground service type/permission;
- notification;
- timeout;
- WorkManager/JobScheduler quotas;
- backend idempotency.

### 14.4. Dùng API purpose-built khi có

| Tác vụ | API cần cân nhắc thay cho FGS tự viết |
| --- | --- |
| Đồng bộ dữ liệu khi mạng trở lại, có retry | WorkManager |
| Chuyển dữ liệu lớn do người dùng khởi tạo | User-initiated data transfer job nếu đủ điều kiện |
| Phát nhạc | AndroidX Media3 session/service và foreground playback theo hướng dẫn media |
| Định vị liên tục | Location APIs/FGS location đúng permission và chính sách |
| Công việc ngắn theo UI | Coroutine trong ViewModel hoặc Activity lifecycle |
| Tải ảnh khi màn hình mở | Image loader và scope của UI |
| Nhận trạng thái mạng | `ConnectivityManager.NetworkCallback` ở scope thích hợp, không polling Service |

Nếu use case không đòi Service, **đừng chọn Service chỉ vì tên nó nghe giống “chạy nền”**.

## 15. Chọn WorkManager thay cho service đồng bộ dài hạn

### 15.1. Một thiết kế có lifecycle rõ ràng

```text
Compose màn hình notes
   |
   v
NotesViewModel
   |
   v
Repository.saveNote()
   |
   v
Room transaction
   notes[A,N01] = local edit
   outbox[R1] = PENDING
   |
   v
WorkManager enqueueUniqueWork("notes-sync:A", KEEP)
   |
   v
Worker khi network constraints thỏa
   |
   +-- Đọc outbox theo account
   +-- Gửi R1 với token đúng account
   +-- 200/204 -> ACK Room transaction
   +-- 401 -> đợi xác thực lại
   +-- 409/412 -> giữ conflict
   +-- 429/5xx -> retry/backoff
   |
   v
Compose nhận Room Flow và hiển thị trạng thái mới
```

WorkManager tự quản lý công việc có thể sống qua process death và reboot theo platform constraints; Service không cần giữ process chạy chỉ để chờ network.

### 15.2. Mẫu scheduler cực ngắn

```kotlin
fun enqueueNotesSync(
    context: android.content.Context,
    accountSlot: String
) {
    val request =
        androidx.work.OneTimeWorkRequestBuilder<NotesSyncWorker>()
            .setInputData(
                androidx.work.workDataOf(
                    "account_slot" to accountSlot
                )
            )
            .setConstraints(
                androidx.work.Constraints.Builder()
                    .setRequiredNetworkType(
                        androidx.work.NetworkType.CONNECTED
                    ).build()
            )
            .build()

    androidx.work.WorkManager.getInstance(context)
        .enqueueUniqueWork(
            "notes-sync:" + accountSlot,
            androidx.work.ExistingWorkPolicy.KEEP,
            request
        )
}
```

`NotesSyncWorker` phải được tạo riêng với `CoroutineWorker` và dependency injection. `accountSlot` nên là ID cục bộ **không chứa token hay dữ liệu cá nhân trực tiếp**; Worker vẫn phải xác thực account trước HTTP. Với `KEEP`, một trigger đến sát cuối Worker có thể bị bỏ qua khi Worker còn running; cần durable outbox cùng recovery trigger để không kẹt operation.

### 15.3. WorkManager không tự giải quyết mọi vấn đề

- WorkManager có thể retry, vì vậy operation gửi HTTP phải **idempotent**.
- `WorkInfo.State.SUCCEEDED` không tự chứng minh **server đã ACK mọi operation** nếu Worker cố ý dừng do auth/conflict.
- WorkManager long-running work có thể dùng foreground service nội bộ và cũng chịu những ràng buộc platform liên quan.
- Multiple workers hoặc direct Service cùng gửi một outbox vẫn có nguy cơ duplicate nếu không claim/lease.
- Không xóa Room outbox trong `onDestroy()` của bất kỳ component nào.

### 15.4. Khi nào vẫn dùng Service?

Service hợp lý khi feature có vòng đời **thực sự khác UI** và cần một OS-visible component: playback/navigation hoặc một FGS được nền tảng cho phép với UX đang diễn ra. Bound service hợp lý khi client cần binder kết nối tới một thành phần sống trong lúc bind. Nếu toàn bộ nhu cầu là **“làm việc sau khi app đóng”**, WorkManager thường là điểm khởi đầu tốt hơn.

## 16. Race conditions quanh service lifecycle

### 16.1. Hai lần start, job kết thúc ngược thứ tự

```text
T0 start A, startId=1 -> Job A lâu
T1 start B, startId=2 -> Job B nhanh
T2 Job B hoàn tất
T3 Job A vẫn chạy
T4 Job A hoàn tất
```

Một implement gọi `stopSelfResult(2)` ngay ở T2 có thể stop cả service dù A chưa xong. Mã mục 8 đếm `activeRequests`: tại T2 vẫn có 1 job, chưa dừng; tới T4 đếm về 0 mới gọi `stopSelfResult(latestStartId)`.

### 16.2. Activity bind rồi xoay màn hình

```text
Activity#1 onStart -> bind ClockBoundService
Activity#1 onStop  -> unbind
Activity#1 onDestroy
Activity#2 onCreate/onStart -> bind lại
```

Nếu Activity#1 không unbind, nó có thể giữ connection và service lâu hơn cần thiết. Nếu Activity gọi `unbindService` hai lần, có thể ném `IllegalArgumentException`. Track trạng thái đăng ký binding theo từng Activity instance và clear reference service trong `onStop`.

### 16.3. Service stop trong khi callback đến muộn

Một callback location/sensor/network có thể được xếp hàng trước khi unregister. Khi cleanup:
- đặt một cờ `destroying` hoặc token/generation cho callbacks;
- unregister/close resource;
- hủy job;
- callback nào về muộn phải kiểm tra resource/session còn active và bỏ qua;
- không để callback cũ cập nhật UI của account mới.

Cờ `destroying` **không thay thế** unregister/cancel; nó là lớp bảo vệ cho các callback đã được dispatch.

### 16.4. ACK HTTP đến sau logout

```text
T0 Session A, Worker/Service gửi R1(A)
T1 User logout A, login B
T2 Response ACK của R1(A) đến
```

Không đưa nội dung A lên UI B. Repository phải:
- ghi ACK vào đúng Room partition của A nếu nghiệp vụ cho phép;
- kiểm tra operation/account/version, không dùng token B cho R1;
- giữ bản nháp B không bị ảnh hưởng;
- không tự xóa R1 từ DB nếu response không hợp lệ.

Tránh nhét `Activity` vào Retrofit callback để cập nhật UI trực tiếp.

### 16.5. Receiver double register hoặc unbind sai

Hai nguồn lỗi:
- `onStart` gọi `registerReceiver` nhiều lần mà không có unregister tương ứng;
- Activity gọi `unbindService` khi chưa từng đăng ký binding hoặc gọi hai lần.

Dùng cờ theo instance owner, assert trong test và log metadata. Nếu catch unregister exception để “khỏi crash”, cần điều tra lỗi ownership thay vì chỉ nuốt exception để tích lũy leak.

### 16.6. Mutex trong service không phải khóa toàn hệ thống

`syncMutex` ở mục 8 chỉ ngăn **hai jobs trong cùng instance** chạy đồng thời:
- WorkManager khác có thể chạy cùng lúc.
- Một process khác của app có thể có service khác.
- Người dùng có thể chạy cùng tài khoản trên thiết bị thứ hai.
- Server có thể nhận hai request cùng operation ID sau timeout.

Cần account-scoped Room transaction/lease, unique work phù hợp và server idempotency, không chỉ một mutex trong RAM.

## 17. Checklist cleanup theo từng đường kết thúc

| Kịch bản | Coroutine/job | Receiver/listener | Notification/Service | Durable data |
| --- | --- | --- | --- | --- |
| Job cuối hoàn tất | Job xong, scope hủy ở `onDestroy` | Unregister khi instance hủy | `stopSelfResult(latestStartId)`, notification kết thúc | Room/outbox đã commit trước |
| UI unbind bound-only | Không còn client; service có thể destroy | Tháo listener service-owned khi destroy | `unbindService` ở client | Dữ liệu ngoài UI vẫn bền nếu cần |
| UI stop started FGS | Service scope cancel ở destroy | Release theo owner | `stopService`, notification dừng | Operation chưa ACK vẫn pending |
| FGS timeout Android 15 | `scope.cancel()` ngay | Release sớm nếu cần | `stopSelf()` nhanh | Phục hồi qua WorkManager |
| Worker nhận retry | Hủy/hoàn tất run attempt | Release job-owned handles | Worker framework quản lý | Outbox không mất |
| Rotate Activity | Cancel UI collector/clear binder | UI receiver unregister | Unbind owner cũ, bind owner mới | Không hủy DB singleton |
| Process bị kill | Không hứa finally/onDestroy | OS reclaim process resources | Không có callback bảo đảm | Dựa Room transaction + WorkManager |
| User Stop qua Task Manager | Toàn process bị dừng, không callback | Không chờ cleanup code | Notification FGS bị gỡ bởi OS | Outbox và recovery policy |
| Logout A/login B | Cancel owner-specific jobs, invalidate session | Tháo callbacks A | Stop/cancel work A theo policy | Không xóa pending A trái policy |
| Error mở file/socket | `catch/finally` đúng scope | Close handle trong `use/finally` | Không để service chạy vô hạn | Mark error/retry state trong DB |
| Notification permission denied | Job vẫn phải tuân thủ platform FGS policy | Không liên quan | Đừng giả định có thể ẩn notification | Không đụng dữ liệu người dùng |
| Invalid FGS type/permission | Không spawn job nếu promotion fail | Không leak resource đã tạo | Báo lỗi/hợp thức hóa cấu hình | Không mất outbox, chuyển sang retry đúng |

**Một nguyên tắc quan trọng:** Cleanup là trách nhiệm của **owner** khi nó còn được chạy; **khả năng phục hồi khi owner biến mất** là trách nhiệm của persistent data và scheduler. Hai cơ chế cần song hành.

## 18. Kiểm thử cleanup bằng unit test

Một service có thể bị hệ thống tạo/hủy nhiều lần. Trước khi test Android callbacks, hãy tách những quy tắc không phụ thuộc platform thành pure Kotlin và kiểm tra độc lập.

### 18.1. Test giải phóng đúng một lần

Helper `CloseOnce` ở mục 6 có thể được kiểm tra bằng JUnit 4. Đặt file `src/test/java/com/example/notes/sync/CloseOnceTest.kt` và dùng cùng package với `CloseOnce` được khai báo trong source:

```kotlin
package com.example.notes.sync

import org.junit.Assert.assertEquals
import org.junit.Test

class CloseOnceTest {

    @Test
    fun repeatedCloseCallsReleaseExactlyOnce() {
        var releases = 0
        val owner = CloseOnce {
            releases += 1
        }

        owner.close()
        owner.close()
        owner.close()

        assertEquals(1, releases)
    }
}
```

**Giới hạn:** Test chứng minh `CloseOnce` idempotent trong một object instance. Nó không chứng minh media player/location callback thực tế đã unregister đúng API, không chứng minh kernel luôn chạy `finally` khi process kill và không thay cần kiểm thử Android.

### 18.2. Test service-owned coroutine cancellation

Dùng `kotlinx-coroutines-test` và `runTest`:

```kotlin
package com.example.notes.sync

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ServiceScopeTest {

    @Test
    fun cancellingServiceOwnerCancelsChildJob() = runTest {
        val serviceScope = CoroutineScope(
            SupervisorJob() +
                StandardTestDispatcher(testScheduler)
        )

        var resourceReleases = 0

        val job = serviceScope.launch {
            try {
                awaitCancellation()
            } finally {
                resourceReleases++
            }
        }

        // Đảm bảo child đã được dispatcher cho chạy.
        runCurrent()
        serviceScope.cancel()
        runCurrent()

        assertTrue(job.isCancelled)
        assertEquals(1, resourceReleases)
    }
}
```

Test này cố tình điều khiển coroutine scheduler thay vì `Thread.sleep()`, nên không phụ thuộc tốc độ emulator. Trong mã Service thật, cancellation cũng phải tháo các callback/hardware resources mà coroutine không tự sở hữu.

### 18.3. Test bảng trạng thái request

Tách logic đếm active request/startId ra khỏi Android nếu project có nhiều service commands:

```kotlin
package com.example.notes.sync

class StartRequestTracker {
    private var active = 0
    private var latestStartId = 0

    // Caller chịu trách nhiệm gọi trên một thread
    // (ví dụ main thread của Service).
    fun started(startId: Int) {
        latestStartId = startId
        active++
    }

    fun completed(): Int? {
        check(active > 0)
        active--
        return if (active == 0) latestStartId else null
    }

    val activeCount: Int get() = active
}
```

Test:

```kotlin
package com.example.notes.sync

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class StartRequestTrackerTest {

    @Test
    fun serviceStopsOnlyAfterEveryJobFinished() {
        val tracker = StartRequestTracker()

        tracker.started(startId = 1)
        tracker.started(startId = 2)

        // Job B hoàn tất trước; A vẫn đang chạy.
        assertNull(tracker.completed())
        assertEquals(1, tracker.activeCount)

        // Job A cuối cùng hoàn tất; stop với startId mới nhất.
        assertEquals(2, tracker.completed())
        assertEquals(0, tracker.activeCount)
    }
}
```

**Điểm mấu chốt:** Trong một phiên Service, tracker chỉ nói **khi nào đủ điều kiện yêu cầu stop**. Khi gọi `stopSelfResult(latestStartId)`, Android vẫn quyết định lifecycle. Code ví dụ chính mục 8 đã dùng ba biến tương tự trực tiếp trên main thread; không cần triển khai cả tracker và biến đếm trùng trong cùng class production.

## 19. Android instrumentation test cho Bound Service

### 19.1. Dùng ServiceTestRule đúng giới hạn API

AndroidX Test cung cấp `ServiceTestRule` để bind tới service và chờ Binder thay vì sleep. Ví dụ file `src/androidTest/java/com/example/notes/monitor/ClockBoundServiceTest.kt`:

```kotlin
package com.example.notes.monitor

import android.content.Context
import android.content.Intent
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.rule.ServiceTestRule
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ClockBoundServiceTest {

    @get:Rule
    val serviceRule = ServiceTestRule()

    @Test
    fun boundServiceExposesLocalBinder() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        val intent = Intent(context, ClockBoundService::class.java)

        val binder = serviceRule.bindService(intent)
        assertTrue(binder is ClockBoundService.LocalBinder)

        val service =
            (binder as ClockBoundService.LocalBinder).getService()
        assertNotNull(service.minuteTicks)

        // Không dựa vào onServiceDisconnected để unbind.
        serviceRule.unbindService()
    }
}
```

### 19.2. Lưu ý đặc biệt về ServiceTestRule.startService

`ServiceTestRule.startService(intent)` **không** phải cách kiểm thử thích hợp cho **mọi started-only service**. Theo AndroidX Test reference, method này **còn thực hiện bind để chờ connection**, vì vậy chỉ dùng với service có `onBind()` trả `IBinder` hợp lệ; nếu `onBind=null` như `NoteSyncForegroundService` ở mục 8, test có thể timeout.

**Cách đúng cho started-only FGS:**
- Chạy từ một Activity/test harness đang ở trạng thái đủ điều kiện start FGS.
- Inject fake `SyncRunner` vào `Application` của test.
- Tạo notification/type/permission đúng.
- Dùng barrier/test hooks để điều khiển `drainAuthorizedPendingNotes` và quan sát trạng thái bền vững.
- Không start FGS từ background rồi kết luận Service bug khi hệ thống từ chối theo API 31+.
- Không chạy HTTP thật trong test vòng đời.

### 19.3. Test bind/unbind khi rotate

Một integration test với `ActivityScenario`:

```text
1. Launch ClockMonitorActivity.
2. Activity onStart -> bindService.
3. Chờ onServiceConnected (không sleep).
4. Recreate Activity bằng ActivityScenario.recreate().
5. Activity cũ onStop -> unbindService.
6. Activity mới onStart -> bindService.
7. Dùng test hook assert số binding registration không tăng vô hạn.
8. Đóng ActivityScenario -> không còn binding và bound-only Service
   được hệ thống phép hủy.
9. Không giữ Activity cũ trong static holder/service listener.
```

Để kiểm chứng leak thực tế, có thể dùng Android Studio Memory Profiler hoặc một leak detection library nếu dự án có; không coi số lần `onDestroy` được log là bằng chứng chắc chắn toàn bộ Activity object đã GC.

### 19.4. Test started + bound hybrid

Trong một Service hybrid test riêng, kiểm tra:

| Bước | Started state | Số client bound | Có thể hủy? |
| --- | --- | ---: | --- |
| `startService` | Có | 0 | Chưa, trừ khi stop |
| Activity bind | Có | 1 | Chưa |
| Activity unbind | Có | 0 | **Chưa**, vì still started |
| `stopSelf` | Không | 0 | Có, shutdown bình thường |
| Chỉ bind ở ca độc lập | Không | 1 | Chưa, còn binding |
| Unbind client cuối | Không | 0 | Có |

Đừng chạy hai test khác nhau trên **cùng instance còn sống** mà không cleanup giữa ca, vì state có thể bị ảnh hưởng qua dependency/test process.

### 19.5. Khi nào dùng ActivityScenario thay ServiceTestRule?

| Công cụ | Phù hợp |
| --- | --- |
| `ServiceTestRule` | Chờ bound Binder và kiểm tra API của bound service |
| `ActivityScenario` | Test UI lifecycle, bind/unbind do Activity điều khiển |
| `WorkManagerTestInitHelper` | Test scheduling, constraints/backoff của Worker |
| Fake Repository/SyncRunner | Test logic start/stop, retry, callback, no real HTTP |
| Android Profiler/`dumpsys` | Kiểm tra instance, memory, CPU và pin |
| ADB stop-app/process test | Kiểm chứng không dựa vào onDestroy sau process/user stop |

## 20. Kiểm thử process death, Task Manager Stop và timeout

### 20.1. Phân biệt các cách “kill app”

| Cách | Điều đang kiểm tra | Không được kết luận |
| --- | --- | --- |
| Activity `finish()` | Vòng đời Activity/possibly bindings | Service đã bị kill nếu vẫn started |
| User swipe task từ Recents | Task removal và một số callbacks | Luôn có `onDestroy`/`onTaskRemoved` |
| `adb shell am kill <package>` | Yêu cầu kill process khi đủ điều kiện background | Chắc chắn kill được một foreground process |
| `adb shell am force-stop <package>` | App bị force-stop theo semantics platform | Giống hoàn toàn OS low-memory kill |
| `adb shell cmd activity stop-app <package>` (Android 13+) | Mô phỏng người dùng Stop app trong Task Manager | Sẽ gọi cleanup callback |
| OS memory pressure/real crash | Recover từ trạng thái persisted sau process death | Kotlin finally chắc chắn chạy |

Android 13+ cung cấp lệnh mô phỏng Task Manager Stop:

```bash
adb shell cmd activity stop-app com.example.notes
```

`com.example.notes` là **applicationId giả định**; thay bằng applicationId của bản debug/test. Sau đó mở lại app và kiểm tra Room/outbox. Theo Android Developers, khi người dùng bấm Stop trong Task Manager, **hệ thống không gửi callback cho app**; đây là test quan trọng cho nguyên tắc không phụ thuộc `onDestroy`.

### 20.2. Ma trận thử nghiệm trên thiết bị

| Test ID | Điều kiện | Thao tác | Kết quả |
| --- | --- | --- | --- |
| LC01 | Bound-only monitor chưa có client | Bind lần đầu | `onCreate`/`onBind`, nhận Binder |
| LC02 | Một client bound | Unbind | Service có thể destroy, receiver unregister |
| LC03 | Hai clients bound | Một client unbind | Service còn hoạt động cho client kia |
| LC04 | Hybrid started+bound | Unbind client cuối | Service **vẫn started** |
| LC05 | Started request R1 | Xử lý xong | `stopSelfResult(startId)` và shutdown |
| LC06 | R1 và R2 cùng chạy | R2 xong trước | Không stop khi R1 còn active |
| LC07 | R1 và R2 cùng chạy | R1 xong cuối | Stop với latestStartId |
| LC08 | FGS user bấm Sync Now | Start khi UI foreground | Notification hợp lệ, bắt đầu không chặn main |
| LC09 | FGS đang chạy | User chọn Stop | Hủy scope nếu callback diễn ra, outbox còn bền |
| LC10 | FGS đang chạy | Android 13+ Task Manager Stop | Không dựa vào callbacks; mở lại phục hồi |
| LC11 | Android 15 dataSync FGS | Giả lập timeout theo tài liệu | Dừng nhanh, không crash, outbox pending |
| LC12 | FGS type permission sai | Start thử trong test variant | Bị từ chối có xử lý, không coi foreground thành công |
| LC13 | UI đang ở background target31+ | Cố start FGS không có exemption | Hệ thống có thể từ chối; chọn WorkManager |
| LC14 | Service có dynamic receiver | Register/unregister nhiều lượt | Không double register/leak |
| LC15 | Activity rotate 10 lần | Bind/unbind liên tiếp | Không giữ Activity instances cũ |
| LC16 | R1 gửi HTTP trước crash | Kill trước ACK | Retry cùng operationId, không mất note |
| LC17 | User logout A, login B | Worker A còn pending | Không gửi R1 với credential B |
| LC18 | Notification visible | Service dừng bình thường | Không giữ FGS notification ngoài UX |
| LC19 | Android 16 | Job từ FGS bị quota hạn chế | App xử lý delay, không giả định job miễn quota |
| LC20 | Reader/socket mở | Exception giữa đọc | Resource được close theo `use/finally` |
| LC21 | WorkManager retry | Network mất | Backoff, không có busy loop |
| LC22 | Emulator/thiết bị yếu | Dừng UI giữa I/O | Không ANR/main-thread block |

Các test trên là **kế hoạch cần thực thi**, không phải báo cáo đã chạy. Khi test một app thật, ghi `PASS`, `FAIL`, `NOT_RUN` và ghi model/API level/targetSdk tương ứng.

### 20.3. ADB và công cụ debug

Một số lệnh đọc trạng thái phù hợp khi đang có test app:

```bash
# Xem những service liên quan đến app test:
adb shell dumpsys activity services com.example.notes

# Quan sát process và crash/timeout logs theo nhu cầu:
adb logcat -s ActivityManager AndroidRuntime

# Android 13+: mô phỏng người dùng Stop qua Task Manager.
adb shell cmd activity stop-app com.example.notes
```

**Không** xem output của `dumpsys` như một snapshot duy nhất chứng minh mọi resource đã release; cần kết hợp kiểm tra listener registration, heap, file descriptors và queue state.

### 20.4. Thử timeout foreground dataSync trên Android 15+

Tài liệu Android Developers có hướng dẫn thử giới hạn thời gian bằng compatibility change và device_config ở môi trường phát triển. Ví dụ (chỉ trên emulator/thiết bị test đã xác nhận hỗ trợ):

```bash
adb shell am compat enable FGS_INTRODUCE_TIME_LIMITS com.example.notes

# Giới hạn thời gian giả lập 10 giây cho dataSync FGS:
adb shell device_config put activity_manager data_sync_fgs_timeout_duration 10000
```

Lưu ý:
- Các lệnh này **thay đổi môi trường kiểm thử của thiết bị**; không chạy trên thiết bị của người dùng production.
- Test trên Android/API level hỗ trợ change, sau đó **khôi phục cấu hình device_config/compat** về trạng thái kiểm thử ban đầu hoặc dùng emulator snapshot riêng; không để ảnh hưởng tới các test khác.
- Không dùng thời gian timeout giả lập làm khuyến nghị thời lượng FGS trong sản phẩm.
- Đảm bảo service dừng nhanh trong `onTimeout` và outbox vẫn hợp lệ để resume khi có scheduling hợp pháp.
- Mục tiêu là xem app có crash/giữ resource khi bị giới hạn không, chứ không phải “ép service chạy lâu hơn”.

### 20.5. Kiểm thử hiệu năng

Theo dõi:
- số service instances và start requests;
- số coroutine jobs active;
- listener/receiver registrations sau nhiều lần mở/đóng màn hình;
- CPU trên main thread, jank và ANR;
- số kết nối network/sockets còn mở;
- số file descriptors và memory allocations;
- thời gian FGS thực sự chạy;
- số operation Room còn pending sau stop/process death;
- số request gửi lại từ backend;
- pin và hành vi khi màn hình khóa/Doze/network thay đổi.

**Không bật log nội dung ghi chú/token** chỉ để debug lifecycle. Chỉ cần metadata như event code, startId, activeRequestCount, lifecycle phase và operation ID đã được làm mờ theo chính sách.

## 21. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| UI bị đơ/ANR khi start service | HTTP/file I/O chạy trong `onStartCommand` trên main | Dùng `CoroutineScope` và suspend/`Dispatchers.IO`, không block main |
| Service vẫn chạy sau khi rời màn | Service đã được started, UI chỉ unbind | Gọi `stopSelf`/`stopService` cho started state |
| Bound service không bị destroy | Activity/Fragment quên `unbindService` | Unbind đúng scope, kể cả callback bind chưa đến |
| Crash `Service not registered` khi unbind | Gọi unbind nhiều lần hoặc chưa bind đúng | Track ownership/registration, một bind có một unbind |
| Activity rò bộ nhớ sau rotate | Service giữ Activity context/view/listener | Service không giữ UI references; unbind và clear |
| Broadcast nhận nhiều lần | Receiver register lại mà không unregister | Register/unregister đối xứng và đúng instance |
| `onDestroy` không chạy khi kill | Process bị terminate không có lifecycle callbacks | Room outbox + WorkManager/recovery, không chờ destructor |
| `GlobalScope` vẫn gọi API sau service stop | Job không nằm trong service scope | Dùng service-owned `SupervisorJob` và `cancel` |
| Coroutine đã cancel nhưng callback vẫn cập nhật UI | Callback đến muộn, thiếu session/state guard | Unregister, check owner/generation, bỏ kết quả stale |
| FGS crash vì không gọi `startForeground` kịp | Chạy network trước khi promote | Promote ngay ở `onStartCommand` |
| `SecurityException` khi promote FGS | Thiếu `FOREGROUND_SERVICE`/type permission hoặc runtime prerequisite | Khai báo type đúng và kiểm tra permission |
| `ForegroundServiceStartNotAllowedException` | Khởi chạy FGS từ background không thuộc exemption | Dùng WorkManager/purpose-built API hoặc user action đủ điều kiện |
| Android 15 timeout crash | `dataSync` FGS vượt limit, không stopSelf kịp | Implement `onTimeout(startId, fgsType)`, hủy và dừng nhanh |
| Worker chạy FGS nhưng vẫn bị quota | Android 16 có background job quotas áp dụng | Thiết kế scheduling theo quota, không giả định FGS miễn |
| FGS notification vẫn còn sau công việc | Chỉ rời màn, chưa stop service; dùng DETACH sai | `stopSelfResult` hoặc stop service, chọn notification behavior đúng |
| Stop foreground nhưng sync vẫn chạy | `stopForeground` không dừng started service | Dùng `stopSelf`/`stopService` và hủy job theo policy |
| Job R1 hoàn tất làm R2 bị cancel | Mỗi job đều gọi `stopSelf()` | Track active jobs/latestStartId hoặc serialize queue |
| Job mới hoàn tất trước làm service dừng | Chỉ dùng `stopSelfResult(latestId)` mà không đếm active | Chỉ stop khi **tất cả** jobs kết thúc |
| `ServiceTestRule.startService` timeout | Started-only service trả `onBind=null` nhưng test rule đợi bind | Dùng Activity/test harness cho FGS; `ServiceTestRule.bindService` cho bound |
| `onServiceDisconnected` không chạy khi UI unbind | Callback này dành cho disconnect bất thường | Chủ động clear binder trong `onStop` |
| `START_STICKY` null intent crash | Dereference `intent!!` sau restart | Handle null intent, lưu state trước và chọn policy |
| Dữ liệu outbox mất khi app dừng | Chỉ giữ operation trong Intent/RAM | Commit Room note + operation trước khi schedule |
| ACK mất nhưng server nhận request hai lần | Không có idempotency, retry tạo ID mới | Stable operationId + server dedup |
| User B nhận note A sau logout | Worker/UI dùng global session state sai owner | Account-scoped DB/auth; invalidate generation |
| Camera/microphone vẫn hoạt động sau màn hình đóng | Resource owner không release khi rời UI/service | Stop/unbind đúng lifecycle, release phần cứng |
| Pin tụt vì “service chạy nền” | Poll liên tục, WakeLock không timeout | WorkManager/network callbacks; bounded WakeLock |
| Nhiều HttpClient/Room DB instances | Tạo object nặng trong mỗi `onStartCommand` | DI Application singleton, Service chỉ mượn |
| Dùng `START_REDELIVER_INTENT` nhưng request nhân đôi | Tưởng redelivery exactly once | Idempotency và ACK bền vững |
| Receiver `onReceive` timeout/ANR | Chạy network dài ngay trong callback | Return nhanh, schedule WorkManager |
| App bị người dùng Stop mà không log cleanup | Task Manager Stop không phát callback | Kiểm thử recovery sau restart, không coi là leak tự động |

### 21.1. Thứ tự chẩn đoán gợi ý

1. **Xác định loại service:** started, bound, hybrid hay foreground? Trong manifest `exported` và `foregroundServiceType` có đúng không?
2. **Tìm entry point:** Activity gọi `startService` hay `bindService`, Worker tạo request, receiver nhận sự kiện?
3. **Xem callback/order:** `onCreate`, `onStartCommand(startId)`, `onBind`, `onUnbind`, `onDestroy`; đừng giả định `onDestroy` sẽ có trong crash.
4. **Xem số job/owner:** serviceScope, activeRequests, latestStartId, cancellation.
5. **Xem resource:** receiver registrations, sensors, location, file handles, sockets, notification.
6. **Xem điều kiện platform:** targetSdk, Android version, permissions, app foreground/background và FGS timeout.
7. **Xem queue bền vững:** Room transaction đã commit? operation R1 còn pending? WorkManager đã schedule?
8. **Xem auth:** Worker có đang gửi đúng account không?
9. **Tái hiện trường hợp khó:** job kết thúc ngược, rotate 10 lần, process kill trước ACK, Task Manager Stop.
10. **Đo thay vì đoán:** profiler/dumpsys/WorkInfo/Room inspection, ghi PASS/FAIL/NOT_RUN theo device.

## 22. Bài tập thực hành: service đồng bộ có vòng đời an toàn

### 22.1. Bối cảnh và dữ kiện

Bạn đang phát triển ứng dụng *Sổ tay học Android*. Người dùng **A** có hai ghi chú và một số thay đổi đang đợi đồng bộ. Ở màn hình chính, người dùng có nút “Đồng bộ ngay”. Một màn hình kiểm thử khác bind tới `ClockBoundService` để xem status; chương trình có thể rotate, bị user stop và mất mạng.

**Dữ kiện dành riêng cho bài thực hành:**

| Mã | Giá trị giả định |
| --- | --- |
| Tài khoản | `A` |
| Note đầu tiên | `N01` |
| Note thứ hai | `N02` |
| Operation thứ nhất | `R1` trên A/N01 |
| Operation thứ hai | `R2` trên A/N02 |
| Trạng thái ban đầu | R1, R2 đã lưu trong Room outbox, `PENDING` |
| Service | `NoteSyncForegroundService` (started-only, loại `dataSync`) |
| Lần start đầu | `startId=1`, xử lý R1 |
| Lần start thứ hai | `startId=2`, xử lý R2 |
| Thời điểm hoàn tất | Job R2 **xong trước** R1 |
| Bound service độc lập | `ClockBoundService`, client Activity |
| Thiết bị test đề xuất | Một emulator Android 14+ và một Android 15+ |
| Network | Có thể bật/tắt để thử timeout/stop |
| Backend | Fake API có khả năng trả ACK hoặc timeout |

Các mốc `startId=1,2` được giả định cho timeline. **Không hardcode giả định rằng Android luôn bắt đầu từ 1** trong production; callback cung cấp startId thực. Mỗi test độc lập bắt đầu lại bằng database/test harness sạch.

### 22.2. Phần A — xác định vòng đời

1. Vẽ sơ đồ `onCreate → onStartCommand → stopSelf → onDestroy` cho started-only service.
2. Vẽ `onCreate → onBind → onUnbind → onDestroy` cho bound-only service.
3. Mô tả hybrid khi gọi cả start và bind; tại sao unbind không đủ?
4. Viết bảng ai sở hữu mỗi tài nguyên: service scope, Activity binding, Room database singleton, network client, receiver và notification.
5. Giải thích tại sao không gọi `Thread.sleep` trong `onStartCommand`.

### 22.3. Phần B — sửa lỗi dừng sớm

6. Giả sử Job R1 startId1 và Job R2 startId2 chạy đồng thời, R2 xong trước. Cho biết vì sao gọi `stopSelfResult(2)` ngay lúc R2 xong có thể sai.
7. Viết tracker hoặc đếm active jobs sao cho **chưa dừng** ở thời điểm chỉ R2 xong.
8. Khi R1 cuối cùng xong, gọi `stopSelfResult(latestStartId)`.
9. Giả lập một start request mới đến giữa lúc R1/R2 chưa xong; bảo đảm tracker giữ latestStartId đúng.
10. Test cleanup idempotent bằng `CloseOnce`.

### 22.4. Phần C — viết foreground service

11. Khai báo `FOREGROUND_SERVICE` và permission/type tương ứng cho `dataSync`.
12. Tạo notification channel và notification nội dung chung không chứa body note.
13. Promote bằng `ServiceCompat.startForeground` **trước khi** chạy network.
14. Dùng `CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)`, `withContext(IO)` và `Mutex` theo yêu cầu.
15. Bắt `CancellationException` rồi ném lại; lỗi mạng không làm mất Room outbox.
16. Tự dừng khi mọi jobs xong; hủy scope trong `onDestroy`.
17. Trên Android 15+, thử `onTimeout(startId, fgsType)` và dừng service kịp thời.
18. Giải thích tại sao cùng use case pending R1/R2 lâu dài nên được chuyển sang WorkManager khi cần retry qua reboot.

### 22.5. Phần D — bound service và receiver

19. Tạo `ClockBoundService` trả LocalBinder.
20. Register `ACTION_TIME_TICK` động, unregister trong `onDestroy`.
21. Activity bind trong `onStart`, unbind trong `onStop`.
22. Xoay Activity nhiều lần và dùng instrumentation assert không tích lũy listener/binding registration.
23. Giải thích tại sao `onServiceDisconnected` không chạy khi unbind bình thường.
24. Thử chuyển cùng service thành hybrid và dự đoán hành vi sau Activity unbind.

### 22.6. Phần E — process death và độ bền dữ liệu

**Ca độc lập 1:**
- Room đã commit R1 PENDING.
- Service gửi R1, backend xử lý nhưng app bị kill trước ACK.

25. Giải thích tại sao `onDestroy` không chắc được gọi.
26. Thiết kế WorkManager retry cùng operationId R1.
27. Nêu giả định cần có ở backend để retry không tạo side effect lặp.
28. Xác nhận R1 không bị xóa khỏi Room chỉ do Service bị dừng.

**Ca độc lập 2:**
- Người dùng A logout/login B khi Worker A còn pending.

29. Đảm bảo Worker không dùng token B cho R1 của A.
30. Mô tả cách UI clear/khóa StateFlow của A và giữ outbox theo account policy.

**Ca độc lập 3:**
- Người dùng nhấn Stop trong Task Manager Android 13+.

31. Dùng ADB command thử lại trên emulator phù hợp.
32. Quan sát **không dựa vào callback** và kiểm tra Room/WorkManager recovery sau khi app mở lại.

### 22.7. Phần F — ghi bằng chứng kiểm thử

Bảng người học cần điền:

| Test | Kỳ vọng | Kết quả thực tế |
| --- | --- | --- |
| Started lifecycle | Một onCreate/instance, nhiều onStartCommand đúng lệnh | PASS/FAIL/NOT_RUN |
| Job R2 xong trước | Không dừng khi R1 còn | PASS/FAIL/NOT_RUN |
| Bound client unbind | Service hết binding, receiver được unregister | PASS/FAIL/NOT_RUN |
| Activity rotate | Không leak connection/Activity | PASS/FAIL/NOT_RUN |
| Network timeout | Operation pending được giữ để retry | PASS/FAIL/NOT_RUN |
| FGS dataSync timeout | onTimeout stop nhanh, không crash | PASS/FAIL/NOT_RUN |
| Process death | Không cần onDestroy để giữ nội dung Room | PASS/FAIL/NOT_RUN |
| Task Manager Stop | Không nhầm user stop với graceful cleanup | PASS/FAIL/NOT_RUN |
| Account A → B | Không gửi R1 bằng token B | PASS/FAIL/NOT_RUN |
| Notification cleanup | Không giữ notification ngoài ý định | PASS/FAIL/NOT_RUN |

**Không ghi PASS khi chưa chạy.** Với thử nghiệm chỉ mô tả trên giấy, dùng `NOT_RUN` và nêu công cụ/emulator cần thiết. Với ca WorkManager, quan sát operation state của Room để phân biệt “worker chạy xong” với “server đã ACK”.

### 22.8. Rubric chấm bài

| Tiêu chí | Trọng số | Bằng chứng |
| --- | ---: | --- |
| Hiểu ba vòng đời | 15% | Sơ đồ started/bound/hybrid đúng |
| Correct stop semantics | 15% | Active jobs + latestStartId, không stop sớm |
| Coroutine cleanup | 15% | Scope theo service, cancel đúng, không GlobalScope |
| Receiver/Binding cleanup | 10% | Register/unregister và bind/unbind đối xứng |
| Foreground service | 15% | Manifest/type/notification/timeout hợp lệ |
| Process death & recovery | 15% | Outbox + WorkManager, không phụ thuộc onDestroy |
| Kiểm thử & chứng cứ | 10% | Tests, test matrix và trạng thái thực tế |
| Bảo mật/hiệu năng | 5% | No token/note logs, không busy loop |
| **Tổng** | **100%** | Mô hình thực thi được theo điều kiện Android |

### 22.9. Tự đối chiếu case dừng sớm

Giả sử timeline:

```text
T0 start R1 -> startId=1, active=1, latestStartId=1
T1 start R2 -> startId=2, active=2, latestStartId=2
T2 R2 xong -> active=1: KHÔNG gọi stopSelfResult
T3 R1 xong -> active=0: gọi stopSelfResult(2)
T4 Nếu không có lệnh mới/binding -> có thể onDestroy bình thường
```

Nếu ở T2 một implementation gọi `stopSelfResult(2)` ngay, nó có thể vô tình yêu cầu stop **khi R1 vẫn active**, vì startId2 là mới nhất. **Phải kết hợp latestStartId với việc đếm các tác vụ đang chạy**.

### 22.10. Tự đối chiếu ca process death

```text
Đúng:
    Room notes + outbox R1 COMMIT
    service send R1
    process killed
    app/WorkManager re-open
    retry R1 cùng operationId
    server trả kết quả đã xử lý theo contract
    Room ACK R1

Sai:
    service giữ R1 chỉ trong mutableListOf
    process killed
    R1 biến mất
    UI lại báo đã đồng bộ
```

Service cleanup và durability là hai yêu cầu khác nhau; kết quả thực hành phải chứng minh cả hai.

## 23. Câu hỏi tự kiểm tra

**1. Service có tự chạy trên background thread không?**  
Không. Các callback lifecycle của Service thường được gọi trên main thread; I/O dài phải được đưa sang suspend/IO phù hợp.

**2. onCreate có chạy mỗi lần startService không?**  
Không, nó chạy khi một service instance được tạo; nhiều start requests tới cùng instance có thể gọi onStartCommand nhiều lần.

**3. Bound-only service kết thúc khi nào?**  
Khi không còn client bound và nó không ở trạng thái started, hệ thống có thể hủy.

**4. Hybrid service có dừng khi Activity unbind không?**  
Không nếu nó vẫn ở trạng thái started; phải stop started state riêng.

**5. `stopForeground(STOP_FOREGROUND_REMOVE)` có dừng Service không?**  
Không. Nó bỏ trạng thái foreground/notification, còn started service có thể vẫn chạy.

**6. `stopSelf()` và `stopSelf(startId)` khác nhau thế nào?**  
`stopSelf()` yêu cầu dừng không theo ID; bản có startId giúp tránh request cũ dừng service sau khi có start mới hơn.

**7. Có chỉ dùng stopSelfResult(latestStartId) sau mọi job không?**  
Chưa đủ nếu jobs chạy song song; phải đảm bảo không còn job cũ active.

**8. Vì sao dùng SupervisorJob trong serviceScope?**  
Để failure của một child không tự cancel sibling jobs, đồng thời owner vẫn hủy tất cả children khi scope bị cancel.

**9. Vì sao không dùng GlobalScope trong onStartCommand?**  
Job không thuộc service lifecycle và có thể giữ reference/tiếp tục khi service đã stop.

**10. CancellationException nên được xử lý thế nào?**  
Thông thường ném lại sau khi cleanup, không nuốt nó và báo công việc thành công.

**11. onDestroy có bảo đảm chạy khi OS kill process không?**  
Không; mọi thay đổi quan trọng cần được commit trước đó và có recovery.

**12. Khi process chết, Android có thu hồi file descriptors không?**  
OS thu hồi resource process nhưng không rollback tác động server và không tự phục hồi outbox chưa commit.

**13. Vì sao started service có START_REDELIVER_INTENT vẫn cần idempotency?**  
Vì intent có thể được gửi lại sau kill, trong khi server có thể đã commit lần đầu.

**14. START_STICKY có thể nhận null intent không?**  
Có, nên không dereference `intent!!` tùy tiện.

**15. onServiceDisconnected được gọi khi Activity unbind bình thường không?**  
Không. Nó dùng khi kết nối mất bất ngờ; Activity phải tự clear binding/reference lúc unbind.

**16. Tại sao bindService trả false vẫn cần có đường unbind?**  
Tài liệu Context yêu cầu giải phóng binding registration ngay cả khi bind không tạo connection thành công; không chỉ dựa vào callback onServiceConnected.

**17. Receiver đăng ký bằng Service context phải unregister khi nào?**  
Khi Service không còn cần receiver, thường trong onDestroy ở shutdown bình thường; không giữ reference vô hạn.

**18. Có thể dùng onReceive để tải file 100 MB không?**  
Không. Broadcast receiver phải kết thúc nhanh; schedule WorkManager/job phù hợp.

**19. goAsync có giúp receiver chạy vô hạn không?**  
Không. Nó kéo dài xử lý một khoảng ngắn có giới hạn và phải gọi PendingResult.finish.

**20. Vì sao Service không nên đóng Room singleton trong onDestroy?**  
Vì Room singleton thuộc Application/DI container, còn service chỉ mượn; đóng nó có thể làm hỏng UI/Worker khác.

**21. API nào giúp close InputStream đúng scope?**  
`use { ... }` hoặc try/finally với `close()`.

**22. Vì sao phải unregister SensorEventListener/location callback?**  
Để không tiếp tục sử dụng sensor/location hoặc giữ reference khi owner đã kết thúc, giảm leak và hao pin.

**23. Nếu Service hủy HTTP sau khi request gửi đi, server có chắc rollback không?**  
Không. Cần stable operation ID và idempotency.

**24. Android 12 giới hạn điều gì với FGS?**  
Với target áp dụng, không cho launch FGS tùy ý từ background nếu không thuộc exemption.

**25. Android 14 yêu cầu thêm gì cho FGS?**  
Khai báo foreground service type phù hợp và permission tương ứng; một số type cần runtime/while-in-use prerequisites.

**26. Android 15 dataSync giới hạn điều gì?**  
Một mức thời gian tổng khi chạy nền (6 giờ/24 giờ theo điều kiện áp dụng); khi timeout phải stopSelf nhanh.

**27. Android 13 Task Manager Stop có gửi onDestroy chắc chắn không?**  
Không. Có thể chấm dứt toàn app mà không callback.

**28. Android 16 có làm job trong FGS luôn miễn quota không?**  
Không. Tài liệu ghi một số background jobs khởi chạy từ FGS vẫn chịu runtime quotas.

**29. Khi nào nên dùng WorkManager thay vì Service?**  
Khi công việc phải được schedule/retry và tiếp tục qua app close/reboot theo constraints, ví dụ offline outbox sync.

**30. WorkManager có bảo đảm HTTP exactly once không?**  
Không. Worker có thể retry; backend cần contract idempotent.

**31. Tại sao không dùng START_STICKY để “giữ service sống mãi”?**  
Nó không vô hiệu background/FGS restrictions, timeout hoặc process death; không thay durable work.

**32. Trong FGS, có cần notification nội dung note không?**  
Không. Dùng thông báo trạng thái chung, tránh lộ nội dung nhạy cảm.

**33. Vì sao ServiceTestRule.startService có thể timeout với started-only service?**  
Test rule còn bind để chờ onServiceConnected; onBind=null thì không có Binder hợp lệ.

**34. Khi rotate Activity, component nào phải unbind?**  
Activity instance đã bind phải unbind theo lifecycle của nó, thường onStop.

**35. Nếu app rơi vào background rồi gọi startForegroundService, nên xử lý thế nào?**  
Kiểm tra eligibility/exemption theo OS/target, chọn WorkManager hoặc API phù hợp thay vì cố start trái policy.

## 24. Tài liệu tham khảo chính thức

### Android Developers — Service và foreground

- [Services overview](https://developer.android.com/develop/background-work/services) — started/bound service, onStartCommand return values, stopSelf và lifecycle.
- [Service API reference](https://developer.android.com/reference/android/app/Service) — callbacks, `stopSelfResult`, `onTaskRemoved`, `stopForeground` và `onTimeout`.
- [Bound services overview](https://developer.android.com/develop/background-work/services/bound-services) — Binder, ServiceConnection, onBind/onUnbind/onRebind, started+bound behavior.
- [Context API: startService/bindService/unbindService](https://developer.android.com/reference/android/content/Context) — yêu cầu bind/unbind và lifecycle của client.
- [Foreground service overview](https://developer.android.com/develop/background-work/services/fgs) — yêu cầu foreground service, notification và lựa chọn thay thế.
- [Launch a foreground service](https://developer.android.com/develop/background-work/services/fgs/launch) — `startForegroundService`, `ServiceCompat.startForeground`, điều kiện launch.
- [Stop a foreground service](https://developer.android.com/develop/background-work/services/fgs/stop-fgs) — stopSelf, stopService và stopForeground.
- [Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types) — type-specific permissions/prerequisites.
- [Restrictions on starting a foreground service from background](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start) — Android 12+ background-start limits.
- [Foreground service timeout behavior](https://developer.android.com/develop/background-work/services/fgs/timeout) — Android 15 dataSync/mediaProcessing budgets và test timeout.
- [Changes to foreground services](https://developer.android.com/develop/background-work/services/fgs/changes) — khác biệt Android 14/15/16 và target/OS conditions.
- [Troubleshoot foreground services](https://developer.android.com/develop/background-work/services/fgs/troubleshooting) — exceptions, ANR, timeout, thiếu permissions.
- [Handle user-initiated stopping of apps running foreground services](https://developer.android.com/develop/background-work/services/fgs/handle-user-stopping) — Android 13 Task Manager Stop và không có callbacks.

### Android Developers — Broadcasts, WorkManager và kiểm thử

- [Broadcasts overview](https://developer.android.com/develop/background-work/background-tasks/broadcasts) — register/unregister receiver, `goAsync`, `onReceive` phải ngắn.
- [BroadcastReceiver API reference](https://developer.android.com/reference/android/content/BroadcastReceiver) — PendingResult và finish.
- [Task scheduling with WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent) — persistent/deferrable work, network constraints và retries.
- [WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager) — lifecycle và work scheduling qua restart/reboot.
- [WorkManager unique work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work) — enqueueUniqueWork, KEEP và work status.
- [ServiceTestRule API reference](https://developer.android.com/reference/androidx/test/rule/ServiceTestRule) — binding test rule và giới hạn startService.
- [Test a service](https://developer.android.com/training/testing/other-components/services) — instrumentation cho Android services.
- [Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing) — TestDriver, constraints và fake workers.
- [ActivityScenario API](https://developer.android.com/reference/androidx/test/core/app/ActivityScenario) — recreate và kiểm thử vòng đời UI.
- [Kotlin coroutines on Android](https://developer.android.com/kotlin/coroutines) — suspend, cancellation và dispatcher.
- [Android app architecture — UI layer](https://developer.android.com/topic/architecture/ui-layer) — ViewModel, StateFlow và lifecycle-aware UI.
- [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room là nguồn sự thật, outbox/queued writes và đồng bộ.
- [Android Studio Memory Profiler](https://developer.android.com/studio/profile/memory-profiler) — quan sát memory allocations và leaks.

**Điều cần ghi nhớ:** **Quản lý vòng đời Service là quản lý đúng chủ sở hữu của tài nguyên.** Với started service, nhận lệnh qua `onStartCommand`, chạy I/O ngoài main thread, chỉ dừng khi các jobs thực sự hoàn tất và không có start request mới hơn. Với bound service, client **bind/unbind đối xứng**, service không giữ Activity và receiver/listener phải được unregister. Với foreground service, phải tuân thủ notification, type, permission, điều kiện launch và timeout theo Android version. **`onDestroy` chỉ là đường cleanup khi shutdown bình thường, không phải guarantee khi process bị kill**; nếu ghi chú/outbox cần tồn tại và đồng bộ sau đó, lưu Room transaction trước và để WorkManager + backend idempotency đảm nhận phục hồi. Kiểm thử cả normal shutdown, cancellation, rotate, service timeout và user/system stop để không nhầm “đã đóng Service” với “không mất dữ liệu”.





