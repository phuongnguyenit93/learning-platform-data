# Giữ đường lui khi framework hoặc plugin không đáp ứng yêu cầu

Chọn framework đa nền tảng không có nghĩa mọi feature đều phải đi qua một abstraction duy nhất. Trong quá trình phát triển, nhóm có thể phát hiện framework không hỗ trợ API cần thiết, plugin thiếu tính năng hoặc không còn được duy trì, hiệu năng không đạt trên thiết bị mục tiêu, accessibility chưa đủ, hoặc hành vi OS đòi hỏi quyền kiểm soát native. Khi đó, ứng dụng cần một **đường lui có chủ đích (escape hatch)**: thay riêng phần không phù hợp bằng native implementation hoặc adapter khác, trong khi giữ nguyên contract và phần shared code vẫn có giá trị.

Bài thuộc chương **Chia sẻ mã và tích hợp** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng. Đề bài trực tiếp là **“Giữ đường lui khi framework hoặc plugin không đáp ứng yêu cầu”**.

> **Nguyên tắc:** shared code gọi capability qua contract ổn định; native implementation có thể thay thế implementation mặc định mà không làm rò native types vào domain; fallback phải được chọn bằng capability/requirement rõ ràng, có test parity, lifecycle ownership, telemetry và kế hoạch loại bỏ hoặc duy trì.

Các tên app, IDs, handle, thời lượng và payload trong bài là **fixture tổng hợp để học tập (synthetic)**. Các đoạn Kotlin, Swift, Dart, TypeScript, C# và pseudo-code chỉ minh họa, chưa được build hoặc chạy. API cụ thể phụ thuộc phiên bản framework/SDK, deployment target và plugin được dự án lựa chọn.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện khi nào framework/plugin không đáp ứng yêu cầu sản phẩm hoặc platform.
2. Phân biệt limitation tạm thời, lỗi cấu hình, thiếu API, defect plugin và giới hạn kiến trúc.
3. Chọn mức escape hatch phù hợp: cấu hình, extension, native adapter, thay plugin, thay riêng feature UI hoặc tách module.
4. Thiết kế capability contract để shared code không phụ thuộc trực tiếp native types.
5. Giữ API/data semantics ổn định khi thay implementation Android hoặc iOS.
6. Đặt ownership, lifecycle, cancellation và resource cleanup đúng khi gọi native code.
7. Kiểm thử parity giữa implementation mặc định và native fallback.
8. Tránh fork plugin hoặc duy trì bridge riêng khi không có owner/upgrade strategy.
9. Đo performance, accessibility, reliability, build compatibility và maintenance cost.
10. Dùng capability detection/feature flags để chọn implementation an toàn.
11. Lập kế hoạch rollback, migration và loại bỏ fallback khi framework/plugin được sửa.
12. Ghi ADR/evidence để quyết định tiếp tục, pivot, giữ fallback hoặc dừng phương án.

Các phần 2–25 đi sâu vào ownership, lifecycle và cleanup qua bridge vì đây là một trong những ranh giới thường phải xử lý khi mở native escape hatch. Các phần 26–40 tập trung trực tiếp vào chẩn đoán limitation, chọn fallback level, thiết kế contract, thay plugin, parity tests, rollout/rollback và quản trị đường lui.

## 2. Từ vựng và mô hình vòng đời

### 2.1. Resource là gì?

Resource là bất kỳ thứ gì có lifetime, chi phí hoặc quyền sở hữu cần quản lý. Không chỉ memory:

- Camera capture session, microphone/audio session.
- Location updates, sensors, Bluetooth connection.
- File descriptor, file stream, temporary media URL.
- Database cursor, transaction, connection hoặc observer.
- Network request, WebSocket, upload/download task.
- Event listener, notification observer, callback registration.
- Timer, scheduled callback, coroutine/Task/Promise.
- Native view, texture, map renderer, WebView.
- OS permission prompt, foreground service hoặc background task token.
- Bridge object, native handle hoặc reference được giữ trong registry.

Một resource có thể không tăng memory rõ ràng nhưng vẫn tiêu pin, giữ camera, khóa file, giữ socket hoặc khiến callback tiếp tục chạy.

### 2.2. Các khái niệm phải phân biệt

| Khái niệm | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| **Owner** | Thành phần chịu trách nhiệm kết thúc lifetime | Ai phải gọi close/dispose? |
| **Borrower** | Thành phần dùng tạm resource mà không sở hữu lifetime | Có được tự đóng resource không? |
| **Lease** | Quyền sử dụng có thời hạn hoặc có thể thu hồi | Khi lease hết, borrower phải làm gì? |
| **Handle** | Token/reference đại diện resource qua boundary | Handle có hết hạn? Ai invalidate? |
| **Registration** | Listener/observer đã đăng ký với publisher | Ai unsubscribe? |
| **Cancellation** | Yêu cầu dừng công việc đang chạy | Có cooperative cancellation và cleanup không? |
| **Disposal** | Kết thúc lifetime và giải phóng resource | Có idempotent không? |
| **Finalization/deinit** | Cleanup khi runtime thu hồi object | Có deterministic không? |

Không đồng nhất garbage collection/ARC với giải phóng mọi resource. GC có thể thu hồi object memory khi không còn reference, nhưng không biết business rule cần dừng camera, unsubscribe observer hay hủy background operation vào thời điểm nào. Swift ARC gọi deinit khi reference count về 0, nhưng retain cycle có thể khiến thời điểm đó không bao giờ tới.

### 2.3. Một resource có thể có nhiều borrower nhưng một owner rõ

Ví dụ một camera session có thể được preview view và capture controller cùng sử dụng. Có thể có nhiều consumer, nhưng ownership của session cần được quy định:

- Camera coordinator sở hữu session.
- Preview view chỉ attach/detach output surface.
- Capture use case mượn session trong thời gian chụp.
- Khi coordinator kết thúc, session stop và release.

Nếu preview view tự stop session khi unmount trong lúc capture vẫn đang chạy, consumer khác bị lỗi. Nếu không thành phần nào chịu trách nhiệm stop, camera có thể bị giữ sau khi rời screen.

### 2.4. Vòng đời lồng nhau

Một ứng dụng thường có nhiều lifetime lồng nhau:

```mermaid
flowchart TB
  APP["Application / process"]
  SCENE["Scene / Activity / app window"]
  SCREEN["Screen / View / Fragment"]
  COMPONENT["Component / native view"]
  TASK["Async task / subscription"]
  RESOURCE["Native resource / handle"]
  APP --> SCENE
  SCENE --> SCREEN
  SCREEN --> COMPONENT
  SCREEN --> TASK
  TASK --> RESOURCE
```

Đây là mô hình khái niệm, không phải cây ownership bắt buộc. Một background upload có thể sống lâu hơn screen; một camera session có thể sống theo feature coordinator; một database connection pool có thể sống theo process. Điều quan trọng là lifetime được chủ ý thiết kế, không vô tình kéo dài vì object reference.

### 2.5. Không có callback lifecycle duy nhất cho mọi cleanup

onDestroy, viewDidDisappear, deinit, dispose, onDetachedFromWindow, onPause, onStop, applicationDidEnterBackground và CancellationToken mang ý nghĩa khác nhau. Chọn hook theo **resource owner và điều kiện kết thúc**, không chọn một callback quen thuộc rồi đóng tất cả.

### 2.6. Escape hatch là gì?

Escape hatch là đường tích hợp có chủ đích cho phép một feature hoặc capability đi qua implementation native/platform-specific khi abstraction chung không đủ. Ví dụ:

- Shared UI gọi `CameraGateway`; Android dùng CameraX, iOS dùng AVFoundation.
- App dùng shared navigation nhưng một màn hình AR/video phức tạp được render bằng native view.
- Plugin upload không đáp ứng background/resume requirement; thay bằng Android WorkManager/foreground transfer và iOS background URLSession qua cùng upload contract.
- Shared storage abstraction giữ repository API, nhưng adapter native dùng database/secure storage phù hợp platform.

Escape hatch **không phải** quyền cho phép bất kỳ màn hình nào gọi native API tùy tiện. Nó cần interface, ownership, error semantics, test matrix, versioning và người chịu trách nhiệm. Nếu thiếu những thứ này, đường lui sẽ biến thành hai codebase rời rạc và tăng coupling.

## 3. Phân loại resource và owner

### 3.1. Bảng ownership gợi ý

| Resource | Owner thường phù hợp | Cleanup trigger | Sai lầm phổ biến |
|---|---|---|---|
| Camera session | Camera coordinator/feature scope | Feature kết thúc hoặc camera lease hết | Giữ theo app dù không cần |
| Preview surface | View/component | View detach/replaced | View tự đóng session dùng chung |
| Location subscription | Use case/service scope | User stop, permission revoke, owner cancel | Không unsubscribe |
| Sensor listener | Screen/feature scope | Screen không còn cần sensor | Đăng ký mỗi lần resume nhưng không unregister |
| Network request | Use case/task scope | Cancel, timeout, owner disposed | Callback cập nhật UI đã đóng |
| WebSocket | Session/realtime service | Logout, account switch, service shutdown | Mỗi screen mở socket riêng |
| File stream | Function/block owner | Read/write complete hoặc exception | Quên close khi lỗi |
| DB transaction | Repository operation | Commit/rollback | Để transaction vượt lifecycle |
| Event listener | Subscriber | Unsubscribe/dispose | Publisher giữ subscriber mạnh |
| Timer | Screen/service | Stop condition | Timer giữ controller sống |
| Native view | UI framework/container | Detach/dispose | Native view giữ context/activity |
| Background job | Work scheduler/use case | Complete/cancel/expiration | Nhầm screen close với job cancel |
| Auth session | Session manager | Logout/revoke/expiry | Callback cũ ghi vào user mới |

### 3.2. Hỏi “ai sở hữu?” trước “đóng ở đâu?”

Trước khi gọi API native, trả lời:

1. Ai tạo resource?
2. Ai giữ reference/handle?
3. Ai có quyền dùng?
4. Ai chịu trách nhiệm close?
5. Close có đồng bộ hay bất đồng bộ?
6. Close có thể được gọi nhiều lần không?
7. Điều gì xảy ra nếu callback đến sau close?
8. Resource có được chia sẻ giữa nhiều consumers không?
9. Owner bị hủy khi nào?
10. Cleanup failure được báo/ghi nhận thế nào?

Nếu câu trả lời chưa rõ, chưa nên đưa resource API qua bridge.

### 3.3. Ownership không nhất thiết trùng object tree

Một screen có thể khởi động upload nhưng product muốn upload tiếp tục khi screen đóng. Khi đó screen không phải owner của upload; screen chỉ là initiator/subscriber. Owner có thể là upload manager/service có scope theo account. Nếu screen dispose mà cancel upload, behavior sai yêu cầu; nếu upload manager sống mãi sau logout, có thể leak data giữa account.

### 3.4. Tách ownership và observation

Consumer quan sát trạng thái không đồng nghĩa sở hữu resource:

- Screen subscribe progress nhưng không sở hữu upload.
- UI preview quan sát camera state nhưng coordinator sở hữu camera.
- Widget lắng nghe shared state nhưng repository sở hữu data stream.
- App shell nhận notification event nhưng notification registration được quản lý bởi service.

Thiết kế API để consumer chỉ có quyền cần thiết. Một observer không nên được cấp native handle có thể tự close resource dùng chung nếu không cần.

## 4. Vòng đời Android và iOS: khác nhau ở đâu?

### 4.1. Android

Các lifecycle thường gặp:

- **Process/application:** process có thể bị OS kết thúc; không giả Application.onTerminate() sẽ chạy trên thiết bị thật.
- **Activity:** onCreate, onStart, onResume, onPause, onStop, onDestroy; Activity có thể recreate do configuration change hoặc process restoration.
- **Fragment/View lifecycle:** Fragment và view có lifecycle riêng; view có thể bị destroy trước Fragment.
- **ViewModel:** thường gắn với ViewModelStoreOwner, không nên giữ Activity/View hoặc resource gắn context lâu hơn owner.
- **LifecycleOwner:** có thể dùng lifecycle events để start/stop observation.

onDestroy không phải callback chắc chắn khi process bị kill. onPause không có nghĩa mọi resource cần đóng; onStop không nhất thiết là user rời feature vĩnh viễn. Hãy chọn cleanup policy theo use case và persistence.

### 4.2. iOS

Các lifetime thường gặp:

- **Process/app:** app có thể bị suspend/terminate; không đảm bảo callback cuối cùng trước khi process biến mất.
- **Scene:** nhiều scene/window có thể có lifecycle độc lập; app có thể active/inactive/background theo scene state.
- **UIViewController:** appearance callbacks không đồng nghĩa object bị giải phóng.
- **SwiftUI View:** value view có thể được tạo lại thường xuyên; không coi mỗi lần tính body là object lifetime.
- **Observable/state objects:** lifetime phụ thuộc ownership wrapper/container và reference graph.
- **Task:** Swift concurrency task có thể tiếp tục nếu không cancel/không propagate cancellation.
- **ARC:** object memory được release khi không còn strong references; retain cycle ngăn deallocation.

viewDidDisappear không luôn đồng nghĩa feature đã đóng; controller có thể vẫn nằm trong navigation stack. SwiftUI view value không nên là nơi duy nhất sở hữu native session dài hạn.

### 4.3. Không map lifecycle một-một

| Khái niệm | Android | iOS | Ghi chú |
|---|---|---|---|
| App active | Process/activity resumed | App/scene active | Multi-window và transient states khác |
| UI không visible | Activity/Fragment stopped hoặc view detached | Scene inactive/background, view/controller not visible | Không phải lúc nào cũng hủy task |
| Screen bị bỏ | Navigation removes destination/owner clears | Navigation removes controller/state owner released | Transition có thể trì hoãn |
| Process termination | OS kill; callbacks không đảm bảo | OS terminate; callbacks không đảm bảo | Durable state phải persist trước |
| Resource release | close, unregister, cancel, lifecycle owner | invalidate, stop, cancel, ARC/deinit | Explicit cleanup cần thiết |

### 4.4. Tách app state khỏi feature state

Không nên dùng duy nhất AppLifecycleState để quyết định mọi resource:

- App vào background có thể giữ upload theo policy.
- Camera preview có thể stop khi screen không còn visible.
- Location tracking có thể tiếp tục nếu user bật feature/background mode hợp lệ.
- WebSocket có thể pause/reconnect theo session/network policy.
- Draft editor có thể persist state nhưng dispose observers.

Mỗi resource cần policy riêng: continue, pause, stop, persist-and-recreate hoặc cancel.

## 5. Cầu nối (bridge) và ranh giới ownership

### 5.1. Bridge làm gì?

Bridge chuyển lời gọi/dữ liệu giữa runtime shared và native platform:

- **Kotlin Multiplatform:** shared Kotlin gọi platform implementation qua expect/actual hoặc interface injection; iOS interop expose API sang Swift/Objective-C.
- **Flutter:** Dart gọi native plugin qua platform channels/FFI; plugin trả kết quả và event stream.
- **React Native:** JS/TS gọi native modules/components qua runtime/bridge mechanisms tùy kiến trúc và version.
- **.NET MAUI:** shared C# gọi platform APIs qua abstractions/handlers/partial classes.
- **JNI/Objective-C interop:** chuyển object, pointer, callback hoặc native handle qua ABI boundary.

Bridge không tự giải quyết ownership. Nó chỉ chuyển lời gọi và dữ liệu; quy tắc lifetime phải được thiết kế ở API contract.

### 5.2. Các dạng API bridge

| Dạng | Ví dụ | Cleanup cần có |
|---|---|---|
| One-shot request | Lấy device capability | Timeout/cancel nếu operation dài |
| Long-running operation | Camera capture, upload | Cancel/close và final state |
| Event stream | Location, sensor, progress | Unsubscribe/dispose |
| Native object handle | Map controller, camera session | Explicit release/invalidate |
| Native view/component | Map, video preview | Attach/detach/dispose |
| Shared callback | Native event trả về JS/Kotlin | Deregister và fence late events |
| File/resource lease | Temporary media URL | Release/expire contract |

### 5.3. One-shot request không giống subscription

Một getBatteryLevel() có thể trả một kết quả rồi hoàn tất. watchLocation() đăng ký event liên tục và cần token/handle để unsubscribe. Nếu expose subscription như one-shot future, consumer không biết khi nào stop. Nếu expose một future mà native implementation giữ listener vĩnh viễn, sẽ có leak.

### 5.4. Contract nên khai báo ownership

```text
CameraSession.open(config) -> Owned<CameraHandle>
CameraSession.capture(handle) -> OneShot<CaptureResult>
CameraSession.observeState(handle) -> Subscription<State>
CameraSession.close(handle) -> Completion

Rules:
  - caller owns handle returned by open()
  - capture/observe borrow handle
  - subscription owner must unsubscribe
  - close is idempotent
  - close invalidates handle
  - late callbacks after close are ignored/reported
```

Owned<T>, OneShot<T> và Subscription<T> ở đây là notation mô tả contract, không phải type built-in của mọi framework.

### 5.5. Handle không phải resource owner tự động

Một số bridge trả integer/string ID:

```text
handle = 1042
start(handle)
subscribe(handle)
release(handle)
```

Handle chỉ là key để lookup resource trong registry native. Cần:

- Không tái sử dụng ID khiến stale callback tác động resource mới.
- Check handle tồn tại và chưa released.
- Giới hạn scope/session/owner.
- Release xóa registry entry và listener.
- Reject duplicate release hoặc làm release idempotent.
- Không expose pointer/address nội bộ tùy tiện cho JS/UI.

### 5.6. Borrowed vs owned data

Nếu native API trả buffer/pointer có lifetime ngắn, không lưu pointer vào shared state sau callback trừ khi API cho phép retain/copy. Chọn:

- **Copy:** tạo immutable data owned bởi caller.
- **Retain/lease:** native side giữ object và cung cấp release token.
- **Borrow:** chỉ dùng trong callback/block đồng bộ được quy định.

Không giả buffer native luôn còn hợp lệ sau khi bridge serialization xong.

## 6. Thiết kế API cleanup rõ ràng

### 6.1. Quy tắc API

Một bridge API tốt cần trả lời:

1. Resource được tạo khi nào?
2. Ownership thuộc caller, callee hay shared manager?
3. Resource release bằng method nào?
4. Release đồng bộ hay async?
5. Release có idempotent không?
6. Consumer có thể cancel operation đang chờ không?
7. Callback cuối có thể đến sau dispose không?
8. Error khi release được xử lý thế nào?
9. Process death có làm server-side resource tự expire không?
10. Handle có gắn account/session generation không?

### 6.2. Dispose phải idempotent

Idempotent nghĩa là gọi cleanup nhiều lần không làm hệ thống vào trạng thái sai. Consumer có thể gọi cancel khi user bấm Stop, rồi owner dispose lại khi screen đóng. Native implementation nên xử lý:

```text
dispose():
    if state == DISPOSED:
        return
    state = DISPOSING
    reject new operations
    unregister callbacks
    cancel in-flight work
    release native resource
    invalidate handle
    state = DISPOSED
```

Thứ tự cụ thể phụ thuộc resource. Với một số native APIs, cần stop stream trước unregister listener; với API khác phải unregister trước khi close. Document và test order, không sao chép sequence này mù quáng.

### 6.3. Dispose bất đồng bộ

Một resource có thể cần async shutdown: flush file, stop media pipeline, await native callback hoặc complete transaction. API nên thể hiện:

```text
await session.close()
await subscription.cancel()
await stream.finish()
```

Nếu API chỉ có dispose trả void nhưng cleanup thực tế async, consumer không biết lúc nào resource đã thực sự release. Khi có thể, expose completion signal hoặc state CLOSING → CLOSED; tránh block UI thread để chờ.

### 6.4. Close vs pause vs detach

- **pause:** tạm ngừng hoạt động, resource còn owned và có thể resume.
- **detach:** gỡ view/surface khỏi container nhưng session có thể sống.
- **cancel:** dừng operation cụ thể.
- **unsubscribe:** ngừng nhận events.
- **close/release:** kết thúc resource lifetime.
- **dispose:** kết thúc owner/object và những resource thuộc nó.

Không dùng một method stop mơ hồ cho mọi semantics. Tên API cần thể hiện hành động.

### 6.5. Trạng thái lifecycle tường minh

```text
NEW -> OPENING -> ACTIVE -> PAUSED
                    |        |
                    v        v
                  CLOSING <- RESUMING
                    |
                    v
                  CLOSED

Any state -> FAILED (with cleanup policy)
Any state -> DISPOSED (terminal)
```

State graph thực tế có thể khác. Điều quan trọng là cấm transition không hợp lệ, ví dụ capture sau CLOSED, hoặc resume sau DISPOSED.

## 7. Quản lý event listeners và subscriptions

### 7.1. Listener là resource

Khi đăng ký observer, publisher thường giữ reference đến callback. Callback lại có thể giữ controller/view model. Nếu không unsubscribe, cả object graph vẫn sống dù screen đã đóng.

Ví dụ:

```text
publisher.addListener(screen.onLocationChanged)

// required cleanup
publisher.removeListener(screen.onLocationChanged)
```

API registration nên trả một subscription token có thể dispose thay vì yêu cầu consumer tái tạo chính xác function object để remove.

### 7.2. Subscription token

```kotlin
interface Subscription : AutoCloseable {
    override fun close()
}

fun interface LocationEvents {
    fun subscribe(
        listener: (LocationEvent) -> Unit
    ): Subscription
}

class ScreenController(
    private val events: LocationEvents
) : AutoCloseable {
    private var subscription: Subscription? = null
    private var closed = false

    fun start() {
        if (subscription != null || closed) return
        subscription = events.subscribe { event ->
            if (!closed) render(event)
        }
    }

    override fun close() {
        if (closed) return
        closed = true
        subscription?.close()
        subscription = null
    }

    private fun render(event: LocationEvent) {
        // Presentation update on the correct dispatcher.
    }
}
```

Đây là ví dụ Kotlin minh họa, chưa compile; thực tế phải bảo vệ closed/subscription nếu start/close có thể gọi từ nhiều threads và không gọi UI render từ callback background.

### 7.3. Subscription phải có scope

Gắn subscription với owner phù hợp:

- Screen visible: unsubscribe khi screen owner kết thúc.
- ViewModel/feature state: unsubscribe khi ViewModel/feature bị clear.
- Auth session: unsubscribe khi logout/expire/account switch.
- App-level service: giữ lâu hơn screen nhưng phải có shutdown policy.

Không đăng ký lại mỗi lần onResume mà không kiểm tra subscription cũ. Không gắn location/sensor listener vào application scope nếu chỉ cần khi screen visible.

### 7.4. Event stream có thể cần backpressure

Location/sensor/progress events có thể đến nhanh hơn consumer xử lý. PoC cần quyết định:

- Buffer bounded/unbounded?
- Drop oldest/drop newest/latest-only?
- Coalesce event?
- Pause upstream khi consumer không active?
- Có event nào bắt buộc không được drop?

Unbounded queue có thể tăng memory vô hạn nếu UI chậm. Với sensor visualization, latest-value stream có thể phù hợp; với transaction event, không được tự drop.

### 7.5. Event ordering và duplicate

Bridge có thể async serialize event. Ghi event sequence/version, source session/handle, monotonic timestamp nếu cần đo thứ tự trong cùng process, idempotency key nếu event có side effect và policy cho duplicate/out-of-order events. Không dùng callback arrival order như bằng chứng thứ tự server commit.

## 8. Cancellation và async work qua bridge

### 8.1. Cancellation phải đi xuyên boundary

Một user action có thể tạo chain:

```text
UI action
  -> shared use case
  -> bridge call
  -> native async operation
  -> OS callback
  -> bridge response
  -> shared state
  -> UI render
```

Khi screen đóng hoặc account đổi, cancellation nên được truyền đến native operation nếu API hỗ trợ. Nếu native API không thể cancel, callback vẫn phải bị fence để không cập nhật owner đã kết thúc.

### 8.2. Cancel không đồng nghĩa native work đã dừng

Cancellation thường là yêu cầu cooperative. Có thể xảy ra:

- Caller cancel nhưng native operation đã commit.
- Callback đang trên queue và đến sau cancel.
- Bridge không hỗ trợ cancel.
- OS API không thể abort sau một phase.
- File write đã hoàn tất nhưng result chưa được trả.

Do đó cancellation contract phải nói operation có thể ở trạng thái CANCELLED, COMPLETED_BEFORE_CANCEL, CANCEL_REQUESTED hoặc UNKNOWN. Với side effect quan trọng, cần query/reconcile state.

### 8.3. Coroutine cancellation

```kotlin
suspend fun captureWithNative(
    gateway: NativeCameraGateway
): CaptureResult = suspendCancellableCoroutine { continuation ->
    val request = gateway.capture(
        onSuccess = { result ->
            if (continuation.isActive) {
                continuation.resume(result)
            }
        },
        onFailure = { error ->
            if (continuation.isActive) {
                continuation.resumeWithException(error)
            }
        }
    )

    continuation.invokeOnCancellation {
        request.cancel()
    }
}
```

Đây là mẫu ý tưởng, chưa compile. Production phải đảm bảo callback race không resume continuation nhiều lần, cancellation và callback đồng thời được đồng bộ, exception mapping đúng và request.cancel() chạy trên thread mà native API yêu cầu. Có thể cần tryResume/completeResume hoặc abstraction an toàn hơn tùy coroutine version.

### 8.4. Swift Task cancellation

```swift
func loadPreview() async throws -> Preview {
    let task = Task {
        try await nativeGateway.loadPreview()
    }
    return try await withTaskCancellationHandler {
        try await task.value
    } onCancel: {
        task.cancel()
    }
}
```

Ví dụ chỉ minh họa propagation. Cần kiểm semantics của underlying native operation: task cancellation không tự hủy API callback-based nếu bridge không map cancellation. Tránh tạo unstructured Task mà không có owner.

### 8.5. JavaScript Promise không có cancellation mặc định

Một Promise thuần không cung cấp chuẩn cancel. Có thể thiết kế API dùng AbortSignal, request ID và cancel(id):

```typescript
const controller = new AbortController();

const result = await camera.capture({
  signal: controller.signal
});

// Owner ends or user cancels:
controller.abort();
```

Bridge/native module phải thực sự lắng nghe abort và gọi native cancellation nếu hỗ trợ. Nếu chỉ reject Promise mà camera session vẫn chạy, resource vẫn chưa được giải phóng. Promise rejection cũng phải được handle để tránh unhandled rejection.

### 8.6. Cancellation tree

```mermaid
flowchart TB
  SESSION["Account/session scope"]
  FEATURE["Feature owner"]
  SCREEN["Screen task scope"]
  REQUEST["Bridge request"]
  NATIVE["Native operation"]
  SESSION --> FEATURE
  FEATURE --> SCREEN
  SCREEN --> REQUEST
  REQUEST --> NATIVE
  SESSION -. logout/cancel .-> FEATURE
  FEATURE -. dispose .-> SCREEN
  SCREEN -. cancel .-> REQUEST
```

Đây là quan hệ cancellation gợi ý. Một upload được thiết kế để tiếp tục khi screen đóng phải nằm dưới owner khác, ví dụ account-scoped upload manager; nhưng logout vẫn cần fence/cancel theo security policy.

## 9. Ngăn stale callback và use-after-dispose

### 9.1. Race condition phổ biến

Một request được bắt đầu khi screen A đang active. User mở screen B hoặc đổi account. Native callback của A đến muộn và cập nhật state hiện tại. Nếu controller cũ đã dispose, callback có thể:

- Gọi UI object không còn tồn tại.
- Ghi kết quả của account A vào repository của B.
- Mở lại dialog sau khi user đã rời screen.
- Tạo resource mới không có owner.
- Resume continuation đã cancel.

### 9.2. Dùng generation/token để fence callback

Mỗi owner/session có generation tăng khi dispose hoặc chuyển scope. Callback chỉ được áp dụng nếu generation vẫn khớp:

```kotlin
class FeatureOwner {
    private var generation = 0L
    private var disposed = false

    fun beginRequest(): Long = generation

    fun dispose() {
        if (disposed) return
        disposed = true
        generation += 1
    }

    fun acceptCallback(callbackGeneration: Long): Boolean {
        return !disposed && callbackGeneration == generation
    }
}
```

Đây là pseudo-implementation minh họa. Nếu callback có thể chạy đồng thời, generation/disposed cần thread-safe. Generation chỉ fence state application; không tự cancel network/native resource hoặc rollback server side effect.

### 9.3. Session generation ngăn kết quả cũ ghi vào account mới

```text
login ACCOUNT-A -> sessionGeneration = 12
start upload OP-204 with generation 12
logout ACCOUNT-A -> generation = 13
login ACCOUNT-B -> generation = 14
callback OP-204 returns with generation 12
compare 12 != 14 -> discard/fence callback
reconcile ACCOUNT-A operation only under A's authorized scope
```

Không chỉ so account ID trong UI; callback có thể trỏ object đã được reuse. Dùng owner/session token không thể đoán, gắn với operation và kiểm quyền ở repository/backend.

### 9.4. Handle generation chống ABA/stale ID

Nếu registry dùng ID tăng dần rồi tái sử dụng ID sau release, callback cũ có thể tìm nhầm resource mới. Có thể dùng composite token:

```text
handle = { slot: 42, generation: 7 }
release({ slot: 42, generation: 7 })
new resource in slot 42 -> generation 8
late callback for generation 7 -> reject
```

Đây là kỹ thuật chống ABA. UUID/random token cũng có thể phù hợp; lựa chọn phụ thuộc chi phí và threat model. Không dùng raw pointer làm public handle nếu không cần.

### 9.5. State machine callback

| State | Cho phép callback? | Hành động |
|---|---|---|
| CREATED | Có | Đăng ký/bắt đầu |
| RUNNING | Có | Chấp nhận đúng request ID |
| CANCELLING | Có thể đến muộn | Không tạo side effect mới; reconcile nếu cần |
| COMPLETED | Không nhận kết quả lần hai | Ignore/log duplicate |
| FAILED | Không nhận success muộn trừ contract định nghĩa | Map lỗi |
| DISPOSED | Không | Reject stale callback |

Không giả callback đến đúng một lần nếu bridge/plugin contract không bảo đảm exactly-once.

## 10. Threading, dispatcher và actor boundary

### 10.1. Không cập nhật UI từ callback native tùy ý

Native callbacks có thể chạy trên main/UI thread, background executor, framework event loop, dedicated camera/audio thread, Kotlin coroutine dispatcher hoặc Swift actor/executor. Mọi bridge API cần nêu thread/queue contract. UI mutation phải được dispatch về UI executor phù hợp; không block UI để chờ native shutdown hoặc synchronous bridge call.

### 10.2. Kotlin

```kotlin
class NotePresenter(
    private val scope: CoroutineScope,
    private val gateway: NativeGateway
) {
    fun refresh() {
        scope.launch {
            val result = withContext(Dispatchers.IO) {
                gateway.load()
            }
            withContext(Dispatchers.Main) {
                render(result)
            }
        }
    }
}
```

Ví dụ minh họa dispatcher. Scope phải thuộc owner và bị cancel khi owner kết thúc; không dùng GlobalScope cho công việc gắn screen. Nếu native API bắt buộc gọi trên main thread, adapter phải marshal đúng thread thay vì mặc định IO.

### 10.3. Swift

```swift
@MainActor
final class PreviewModel: ObservableObject {
    @Published private(set) var state: PreviewState = .idle

    func update(_ value: PreviewState) {
        state = value
    }
}
```

MainActor bảo vệ state/UI access theo actor isolation. Native callback từ queue khác cần hop về actor; không giữ một reference UI rồi mutate từ arbitrary callback queue.

### 10.4. Dart/Flutter

Flutter UI code thường chạy trên isolate chính; platform channel messages được xử lý theo messenger/isolate contract. Không giả mọi native callback đều có thể chạm widget state trực tiếp. Kiểm mounted, owner cancellation và dispose của State; nếu dùng isolate khác, message/ownership cần serialize rõ.

### 10.5. React Native

JS runtime và native modules có scheduling/threading semantics tùy kiến trúc và version. Native module có thể nhận call ở queue khác; UI native view và JS state không mặc định cùng thread. Không block JS/UI thread bằng synchronous heavy work; kiểm event subscription cleanup và Promise settlement sau unmount.

### 10.6. Locking và reentrancy

Một native callback có thể gọi shared code, shared code lại gọi native API trước khi callback cũ kết thúc. Đây là reentrancy. Tránh:

- Giữ lock rồi gọi bridge có thể callback ngược.
- Gọi close trong callback mà native resource đang ở trạng thái callback.
- Gọi UI synchronously từ thread đang giữ native lock.
- Chia sẻ mutable object qua runtime mà không có synchronization.

Ưu tiên state machine/serial executor/actor, không giữ lock qua async boundary.

## 11. Memory ownership, retain cycles và leaks

### 11.1. Leak không chỉ là object không được giải phóng

Dấu hiệu:

- Screen/controller vẫn còn trong heap sau khi rời nhiều lần.
- Camera/microphone indicator vẫn bật.
- Location/battery usage tăng dù feature đóng.
- Timer/callback vẫn log sau dispose.
- Listener count tăng mỗi lần mount.
- Native view/texture không release.
- WebSocket hoặc upload vẫn hoạt động sau logout.

### 11.2. Retain cycle trên iOS

Ví dụ cycle:

```swift
final class ScreenModel {
    var onUpdate: (() -> Void)?
    var service: EventService?

    func start() {
        service?.subscribe {
            self.refresh()
        }
    }

    func refresh() { }
}
```

Nếu service giữ closure và closure giữ self mạnh, object graph có thể thành cycle. Cần weak/unowned capture phù hợp, subscription cancellation hoặc service không giữ closure sau unsubscribe. Không dùng weak capture máy móc nếu closure cần owner sống trong operation.

### 11.3. Weak reference không thay cleanup

Weak reference có thể tránh giữ owner sống, nhưng camera/session vẫn cần stop, publisher vẫn cần remove registration, timer vẫn cần cancel, file handle vẫn cần close và server-side subscription vẫn cần kết thúc. Dùng weak reference để kiểm soát object graph, đồng thời vẫn unsubscribe/close resource.

### 11.4. Android Context và view references

Không để singleton/service giữ Activity, Fragment view hoặc Context gắn Activity lâu dài. Dùng application context chỉ khi API thực sự cần application scope; resource gắn UI vẫn cần lifecycle owner. ViewModel không nên giữ view binding/callback đến Activity.

### 11.5. Timer và scheduled callbacks

Timer có thể giữ closure, closure giữ screen. Khi dispose:

- Cancel timer/future.
- Gỡ callback khỏi handler/queue nếu API cho phép.
- Fence callback đã enqueue.
- Đặt state terminal trước khi callback có thể chạy.

Không chỉ null reference trong UI rồi mong scheduler tự dừng.

### 11.6. Registry và cache

Native registry cần explicit release, TTL/lease nếu resource có expiry, max-entry/eviction policy cho cache, owner/session scope, diagnostic count và cleanup khi session/app shutdown. Không dùng cache eviction cho resource đang active mà không có reference/lease semantics.

## 12. Quản lý native views và UI component lifecycle

### 12.1. Attach/detach khác create/destroy

Một native view có thể detach khỏi window rồi attach lại do navigation, virtualization hoặc layout changes. Không nhất thiết mỗi detach phải destroy underlying session. Ngược lại, view có thể vẫn tồn tại nhưng không còn visible; camera preview có thể nên pause.

Phân biệt create view object, attach to parent/window, become visible/active, pause interaction/rendering, detach from parent và dispose/release native resource.

### 12.2. Flutter widget lifecycle

initState thường phù hợp khởi tạo subscription gắn với State; didUpdateWidget xử lý khi dependency/argument thay đổi; deactivate/dispose dùng theo semantics widget tree. dispose phải unsubscribe/cancel controller do State sở hữu. Không gọi setState sau dispose; kiểm mounted là guard UI, nhưng vẫn phải stop upstream resource.

### 12.3. React Native component lifecycle

Với hooks, effect cleanup chạy khi dependency đổi hoặc component unmount:

```typescript
useEffect(() => {
  const subscription = NativeEvents.addListener(
    "cameraState",
    onCameraState
  );

  return () => {
    subscription.remove();
  };
}, [onCameraState]);
```

Ví dụ cần chú ý identity của callback/dependencies để tránh subscribe lại ngoài ý muốn. Nếu native subscription có request ID hoặc async setup, cleanup phải xử lý race setup hoàn tất sau unmount.

### 12.4. Compose/native view interop

Trong Compose, DisposableEffect có thể gắn resource vào key/lifecycle của composable; remember chỉ giữ object qua recomposition trong scope đó, không thay owner app/service. Khi key thay đổi, cleanup cũ phải chạy trước khi setup mới được dùng. Android View interop cần detach/reuse behavior và không giữ Activity qua singleton.

### 12.5. SwiftUI

SwiftUI View là value description, không phải stable owner object. Dùng state/reference owner phù hợp (StateObject, observable model, coordinator/service) và quản lý task/subscription theo lifetime đó. .task có cancellation semantics khi view lifecycle thay đổi theo framework behavior, nhưng underlying callback API vẫn cần explicit cancel mapping. Không dựa onDisappear như bằng chứng mọi resource đã bị giải phóng.

### 12.6. Virtualized lists

Cell/view có thể được reuse cho item khác. Khi item ID thay đổi:

- Hủy request cũ hoặc fence bằng item ID/generation.
- Gỡ listener cũ.
- Reset image/media state.
- Không gắn callback cũ vào item mới.
- Không giữ native view/resource cho từng row sau khi recycle.

## 13. Resource đặc thù: camera, location, sensors và media

### 13.1. Camera

Owner nên là camera coordinator/session manager. Preview surface chỉ borrow session. Khi app mất foreground hoặc permission bị thu hồi, policy quyết định pause/stop. Khi feature kết thúc, stop capture, unregister observers, detach surface và release camera resources theo đúng API order.

Test mở/đóng screen nhiều lần, camera từ hai feature cạnh tranh, permission deny/revoke, app background trong preview, rotation/scene transition, camera unavailable/busy và capture callback trả về sau dispose.

### 13.2. Location và sensors

Không đăng ký listener khi không có user intent hoặc permission. Gắn subscription với scope feature/session; dừng khi user stop, permission revoked hoặc owner disposed. Sensor events có thể high-frequency, cần throttle/coalesce và buffer bounded. Không lưu location callback closure vào global singleton nếu không có explicit tracking feature.

### 13.3. Audio/Bluetooth

Audio session có routing/interruption/permission semantics riêng; Bluetooth connection có state, delegate, timeout và reconnect. Resource owner phải nhận interruption/disconnect, không chỉ đợi user bấm stop. Release listener/delegate và native handles khi session kết thúc.

### 13.4. File và media pipeline

- Close input/output streams trong success và failure path.
- Xóa temporary files khi cancel/failed nếu policy cho phép.
- Không xóa file đang được upload/borrow bởi consumer khác.
- Persist file identity/owner scope.
- Handle file provider/security-scoped URL lifetime theo OS.
- Không giữ large byte arrays qua bridge nếu streaming/URI abstraction đủ.

### 13.5. Database và observers

Cursor/transaction phải đóng trong block/operation. Observer của database phải unsubscribe khi owner kết thúc. Không giữ managed object/context qua bridge; map sang immutable DTO/domain object. Transaction không nên tồn tại qua app background/process death trừ khi database API explicitly supports và use case yêu cầu.

## 14. Khác biệt ownership theo framework và interop

### 14.1. Kotlin Multiplatform

Trong KMP, common code có thể định nghĩa interface cho platform service; Android/iOS source sets cung cấp implementation. Hãy giữ native types trong platform source set nếu không có contract portable. Với iOS interop:

- Xác định object nào được export sang Swift và ai giữ strong reference.
- Tránh giữ callback Swift/Kotlin qua lại vô thời hạn.
- Quy định cách cancel coroutine khi Swift Task hoặc owner bị kết thúc.
- Map native errors thành domain error có ý nghĩa.
- Kiểm memory behavior khi object qua Objective-C/Swift boundary.
- Đảm bảo native resource được close rõ ràng; không chờ GC/finalizer.

Một Kotlin object được Swift giữ reference có lifetime phụ thuộc cả hai runtime. Không suy ra ARC sẽ giải phóng resource native mà Kotlin object vẫn giữ hoặc vice versa.

### 14.2. Objective-C/Swift interop

ARC quản lý strong/weak references trong object graph Objective-C/Swift. Nhưng Core Foundation hoặc C APIs có thể yêu cầu retain/release riêng. Nếu API trả unmanaged reference, phải tuân ownership annotations/documentation. Không gọi release thủ công lên object do ARC quản lý nếu contract không yêu cầu.

Với delegate/closure:

- Delegate thường là weak hoặc strong tùy API; đọc rõ ownership.
- Closure capture có thể tạo retain cycle.
- NotificationCenter/KVO/Combine subscriptions cần cancellation/removal phù hợp.
- Swift Task/AsyncStream cần cancellation/termination handler nếu bọc callback API.

### 14.3. JNI

JNI phân biệt local references và global references. Local reference thường chỉ hợp lệ trong scope JNI call/thread; nếu lưu qua callback hoặc native worker, cần quản lý global reference và delete khi hoàn tất. Native-created thread cần attach/detach JVM theo JNI contract. Không giữ JNIEnv pointer tùy tiện qua thread hoặc qua lifetime.

### 14.4. Flutter platform channels

Dart side có thể giữ StreamSubscription; native side có thể đăng ký listener với OS. Khi Dart cancel subscription, plugin cần stop native stream/unregister listener. onCancel/stream handler phải được implement đúng; chỉ ngừng emit event sang Dart không đồng nghĩa GPS/camera đã dừng.

Nếu plugin dùng EventChannel, kiểm subscription count, multiple subscribers và last-listener cleanup. Nếu resource dùng chung, cần reference counting hoặc shared coordinator thay vì mỗi listener tự close resource của người khác.

### 14.5. React Native native modules

JS subscription object thường có method remove; native module phải gỡ listener/delegate thực sự. Khi module invalidated/reloaded, native observers và pending promises cần được xử lý. Với TurboModules/Fabric/New Architecture, lifecycle hooks và threading details phụ thuộc version; đọc contract của architecture/runtime đang dùng.

Không dựa vào component unmount để native module tự dispose nếu API không cung cấp cơ chế đó. Hãy expose explicit subscription/cancel API và test module invalidation.

### 14.6. .NET MAUI

Shared C# code có thể dùng IDisposable/IAsyncDisposable và event subscriptions; native handlers/platform-specific implementations phải detach delegates, observers và native views đúng lúc. Event publisher giữ subscriber mạnh là nguồn leak phổ biến. Handler disconnect/dispose cần idempotent và không giả native view đã release chỉ vì managed wrapper bị thu hồi.

### 14.7. Framework comparison

| Framework/boundary | Resource lifetime concern | Cơ chế cần tìm |
|---|---|---|
| KMP ↔ Swift/ObjC | Cross-runtime references/coroutine cancellation | Explicit close, cancellation mapping, interop ownership |
| Flutter ↔ plugin | Dart stream vs native listener | Stream cancel + native stream cleanup |
| React Native ↔ module | JS subscription vs native observer | remove/cancel/invalidate hooks |
| MAUI ↔ native handler | Managed wrapper vs native view/delegate | Dispose/disconnect and event unsubscription |
| JNI ↔ JVM/native | Local/global refs and thread attach | DeleteGlobalRef, attach/detach, scoped refs |

Đây là nhóm vấn đề cần kiểm tra, không phải cam kết rằng mọi framework version có cùng API names hoặc semantics.

## 15. Error handling trong quá trình cleanup

### 15.1. Cleanup cũng có thể thất bại

Native close/stop/unregister có thể throw, trả error code hoặc callback timeout. Không bỏ qua tất cả lỗi, nhưng cũng không để cleanup error che mất lỗi gốc:

- Nếu capture fail rồi close cũng fail, giữ cả hai trong diagnostic context.
- Nếu unsubscribe fail, ghi resource/session ID để điều tra.
- Nếu file close fail, không báo operation đã hoàn tất một cách thiếu căn cứ.
- Nếu resource không release được, chuyển owner sang state FAILED/NEEDS_RECONCILIATION.

### 15.2. Best-effort cleanup và retry

Một số resource cleanup có thể retry; số khác cần release một lần theo contract. Không lặp vô hạn stop/close vì có thể làm native state tệ hơn. Quy định retryable error codes, timeout, maximum attempts, terminal state khi release không xác nhận, app/session shutdown fallback và telemetry không chứa dữ liệu nhạy cảm.

### 15.3. Dispose trong nhiều nhánh lỗi

Mọi đường đi phải cleanup:

- Success.
- Native error.
- Timeout.
- Cancellation.
- Owner disposed.
- Permission revoked.
- Process/scene lifecycle transition.
- Partial initialization failure.

Nếu mở camera thành công nhưng attach preview thất bại, phải release camera session đã tạo. Partial construction cần cleanup ngay ở constructor/factory error path.

### 15.4. Partial initialization

```text
openResource():
    camera = createCamera()
    try:
        surface = createPreviewSurface(camera)
        listener = registerStateListener(camera)
        return OwnedSession(camera, surface, listener)
    catch error:
        unregister(listener if created)
        detach(surface if created)
        close(camera)
        throw error
```

Pseudo-code minh họa rollback theo những bước đã thành công. Production nên dùng scope guard/defer/finally để cleanup không phụ thuộc biến nào đã khởi tạo.

### 15.5. Error contract qua bridge

| Domain/platform-neutral code | Native detail có thể đính kèm |
|---|---|
| CANCELLED | User/system cancellation |
| PERMISSION_DENIED | Capability và OS authorization state |
| UNAVAILABLE | Hardware/API/service unavailable |
| TIMEOUT | Operation ID, elapsed duration |
| DISPOSED | Handle/session đã kết thúc |
| BUSY | Resource đang được owner khác sử dụng |
| FAILED | Safe diagnostic code |

Đừng chỉ truyền native exception text vào shared UI. Không expose stack trace, file path, token hoặc raw OS object vào user-facing message.

## 16. Resource manager và reference counting

### 16.1. Khi nhiều consumer cùng dùng một resource

Camera/session, WebSocket hoặc location provider có thể được share. Có thể dùng coordinator hoặc reference counting:

- Consumer acquire lease.
- Coordinator mở native resource khi lease đầu tiên xuất hiện.
- Consumer release lease khi không còn cần.
- Coordinator close native resource khi lease cuối cùng kết thúc.

Reference count chỉ là một cơ chế; không dùng nếu consumer cần priority/foreground policy hoặc lease expiration phức tạp.

### 16.2. Lease API minh họa

```kotlin
interface Lease : AutoCloseable {
    val isActive: Boolean
    override fun close()
}

interface CameraCoordinator {
    fun acquire(ownerId: String): Lease
}
```

Coordinator phải xử lý acquire/release concurrent, duplicate close, owner crash và lease bị revoke. Không cho consumer giữ lease vô thời hạn mà không có diagnostics/expiry policy.

### 16.3. Không dùng reference count thay owner semantics

Reference count có thể sai khi consumer crash trước release, duplicate acquire/release không cân bằng, resource bị revoke từ OS, background policy yêu cầu pause dù lease còn hoặc account logout buộc close tất cả lease. Thêm owner registry/session generation và reconciliation; không chỉ tin số đếm.

### 16.4. Shared manager shutdown

App-level/session-level manager cần reject new acquire khi shutdown bắt đầu, snapshot active leases, notify/revoke consumers theo policy, cancel operations, stop native source, clear registry và emit diagnostics nếu còn lease chưa release.

Process kill không chạy shutdown sequence đáng tin cậy; mọi state cần phục hồi an toàn khi app khởi động lại.

## 17. Security và privacy trong bridge lifecycle

### 17.1. Handle là capability

Nếu một handle cho phép capture, read file hoặc điều khiển device, nó là capability. Cần:

- Scope theo user/session/feature.
- Không đoán được nếu handle đi qua untrusted runtime.
- Kiểm owner ở mỗi native call.
- Invalidate khi logout/permission revoke/dispose.
- Không reuse handle cũ mà thiếu generation.
- Không log raw secret-bearing handle nếu có thể dùng correlation ID riêng.

### 17.2. Callback không được vượt session boundary

Trước khi apply late callback:

1. Kiểm request ID/generation.
2. Kiểm owner/session vẫn active.
3. Kiểm resource thuộc đúng account.
4. Kiểm permission/authorization còn hợp lệ khi operation cần.
5. Chỉ sau đó persist/render.

Không xem generation token phía client là authorization; backend phải kiểm quyền.

### 17.3. File handles và path traversal

Không cho shared JS/UI truyền path tùy ý để native module đọc/xóa. Dùng opaque file ID, app sandbox scope và allowlisted operations. Validate file ownership/URI grant; không log signed URLs hoặc private paths.

### 17.4. Native bridge attack surface

Chỉ expose các capabilities cần thiết. Validate arguments, types, lengths, enum values và ownership. Không expose generic executeNative(command, args) cho runtime không tin cậy. Dispose/release phải kiểm handle scope để một account không đóng resource của account khác.

### 17.5. Privacy khi app background

Khi app chuyển nền, policy có thể ẩn sensitive UI, stop camera/mic, pause screen subscriptions và tiếp tục upload theo user intent. Không tiếp tục location/mic/camera ngoài consent và platform policy. Logs cleanup phải scrub identifiers/payload.

## 18. Diagnostics và quan sát resource lifetime

### 18.1. Đếm resource đang active

Một resource manager nên có diagnostics tối thiểu:

- Số handle đang active theo loại.
- Số subscription/listener đang đăng ký.
- Số operation đang running/cancelling.
- Tuổi của resource lâu nhất.
- Owner/session scope ở dạng đã redacted.
- Số lần dispose/close/unsubscribe.
- Số late callback bị fence.
- Số cleanup failure/timeouts.

Không log raw token, full file path, nội dung note, ảnh hoặc precise location. Dùng correlation ID tổng hợp.

### 18.2. Lifecycle trace

```text
resource_id: CAM-POC-07
owner_id: FEATURE-INSPECTION-02
event: OPENED
generation: 4
timestamp: monotonic_elapsed

event: SUBSCRIBER_ADDED
subscriber_count: 1

event: PAUSED
reason: APP_BACKGROUND

event: CLOSE_REQUESTED
event: CALLBACK_UNREGISTERED
event: NATIVE_RELEASE_CONFIRMED
event: HANDLE_INVALIDATED
event: CLOSED
```

Trace giúp biết resource có thực sự đóng hay chỉ ngừng emit events. Dùng state/event names ổn định; không đưa dữ liệu nhạy cảm vào attributes.

### 18.3. Memory diagnostics

Trên Android có thể quan sát heap, allocations, retained objects, native memory và thread count bằng công cụ profiler phù hợp. Trên iOS có thể quan sát allocations, leaks, retain cycles, object graph và memory footprint. Chọn công cụ theo runtime/SDK; ghi build mode và device.

Một heap snapshot đơn lẻ không đủ kết luận leak. So sánh sau warm-up, lặp chu kỳ mở/đóng feature, đợi cleanup hoàn tất và chụp lại. Theo dõi cả native memory vì texture, camera buffers và graphics resources có thể không hiện như object heap thông thường.

### 18.4. Resource plateau test

Một test leak hữu ích:

1. Khởi chạy app và ghi baseline.
2. Mở feature, đăng ký listener, tạo resource.
3. Đóng feature và đợi cleanup completion.
4. Lặp nhiều chu kỳ với cùng fixture.
5. So listener/handle count và memory sau mỗi chu kỳ.
6. Xác minh count quay về baseline hoặc plateau được giải thích.

Không yêu cầu memory lập tức giảm về baseline sau mỗi close; allocator/GC có thể giữ memory đã cấp phát để tái sử dụng. Quan trọng là object/resource không còn active, retained graph không tăng vô hạn và native capability được release.

### 18.5. Late callback counter

Đếm callback bị bỏ qua vì owner đã dispose hoặc generation không khớp. Một vài callback race có thể bình thường nếu API async; số lượng tăng liên tục có thể cho thấy cancellation không được propagate hoặc native API vẫn phát events. Log loại resource và request ID đã redacted để điều tra.

### 18.6. Cleanup failure không được che giấu

Nếu close timeout hoặc native release fail:

- Giữ owner state rõ ràng, ví dụ RELEASE_PENDING/FAILED.
- Không cấp handle mới nếu resource singleton vẫn bận.
- Có retry/reconciliation policy nếu API hỗ trợ.
- Báo diagnostics có rate limit.
- Cung cấp manual recovery path nếu capability bị kẹt.

Không báo “đã giải phóng” chỉ vì shared wrapper đã bị drop.

## 19. Chiến lược kiểm thử vòng đời và cleanup

### 19.1. Test theo nhiều lớp

| Lớp | Mục tiêu | Ví dụ |
|---|---|---|
| Unit | State machine, ownership transitions | Double close, invalid transition |
| Fake bridge | Callback ordering/cancellation | Late callback after dispose |
| Adapter integration | Native unsubscribe/release thật | Camera/location listener |
| Lifecycle integration | App/scene/activity transitions | Background/resume/rotation |
| UI component | Mount/unmount/reuse | Repeated screen navigation |
| Device | OS permission/resource behavior | Camera busy/revoke |
| Stress | Lặp và concurrent calls | Acquire/release race |
| Diagnostics | Leak/resource plateau | Listener count/heap/native memory |

Fake bridge hữu ích để tạo deterministic races; nó không thay thế integration tests chứng minh native listener hoặc hardware resource đã dừng.

### 19.2. Test double dispose

Gọi dispose hai lần và kiểm:

- Native release chỉ xảy ra theo contract.
- Registry không còn handle.
- Listener không còn được đăng ký.
- Không throw ngoài dự kiến.
- Callback đến sau đó bị ignore/fence.
- Resource manager không giảm reference count dưới 0.

### 19.3. Test close trong lúc operation chạy

Start capture/stream/upload, rồi close owner ngay trước callback. Kỳ vọng:

- Operation cancel nếu native API hỗ trợ.
- Callback race không mutate disposed state.
- Nếu side effect đã commit, reconcile đúng.
- Cleanup completion được xác nhận hoặc timeout được ghi nhận.
- Không tạo unhandled rejection/continuation resume twice.

### 19.4. Test repeated mount/unmount

Mở/đóng screen nhiều lần, thay navigation destination, đổi item trong virtualized list, thay component key và recreate Activity/Scene. Sau mỗi chu kỳ:

- Listener count không tăng dần.
- Native handles không tích lũy.
- Timer không fire sau dispose.
- Không có duplicate subscription.
- View/context cũ không bị giữ.

### 19.5. Test concurrency

Chạy acquire/release, start/cancel và subscribe/unsubscribe đồng thời. Kiểm:

- Không tạo resource hai lần ngoài policy.
- Không close resource khi borrower còn lease hợp lệ.
- Không có deadlock/reentrant lock.
- Registry state nhất quán.
- Release idempotent.
- Callback ordering được xử lý.

### 19.6. Test process death khác cleanup test

OS có thể terminate process mà không gọi cleanup. Vì vậy cần hai nhóm:

- **Graceful cleanup tests:** verify explicit close/unsubscribe khi owner kết thúc bình thường.
- **Crash/process death tests:** verify app khởi động lại không giả resource native vẫn còn; durable state được khôi phục/reconcile; server-side operation không bị duplicate.

Không thể chứng minh process death đã gọi dispose. Thiết kế để resource tự timeout/expire ở OS/server khi process biến mất và để app recreate state an toàn.

### 19.7. Test permission revoke/interruption

Test user revoke permission trong Settings, system interruption, hardware unavailable, Bluetooth disconnect, audio interruption và app background. Khi resume, đọc lại capability state; không tin permission snapshot trước đó.

### 19.8. Test evidence

Ghi test ID, platform, OS/device, app build, framework/plugin version, owner/handle generation, expected/observed, resource count trước/sau, cleanup completion, logs redacted và limitation. Test chưa chạy phải giữ trạng thái NOT_RUN.

## 20. Ma trận 80 ca kiểm thử lifecycle/interop cho native fallback

Các mã **LIF-01…LIF-80** là test designs, chưa được thực thi. Đây là bộ kiểm tra sâu cho native fallback có resource/session/callback phức tạp. Trạng thái mặc định là **NOT_RUN**. Mỗi ca cần ghi platform, device/OS, build, framework/plugin versions, owner scope, expected/observed và evidence. Chỉ đánh PASS khi có lần chạy thực tế.

### 20.1. Ownership và bridge contracts (LIF-01…LIF-16)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **LIF-01** | Resource được tạo qua bridge | Owner và cleanup API được khai báo | Contract |
| **LIF-02** | Borrower dùng handle | Borrower không tự close owner resource | Ownership |
| **LIF-03** | Double close | Idempotent, không crash | Disposal |
| **LIF-04** | Use handle sau close | Reject DISPOSED/invalid handle | Handle |
| **LIF-05** | Handle ID được tái sử dụng | Generation ngăn stale callback | Handle |
| **LIF-06** | Duplicate release | Không giảm reference count sai | Ownership |
| **LIF-07** | Resource open thành công, attach view fail | Partial resource được cleanup | Failure |
| **LIF-08** | Close async | Completion chỉ sau native release confirmation | Disposal |
| **LIF-09** | Cleanup timeout | State FAILED/RELEASE_PENDING được ghi | Error |
| **LIF-10** | One-shot request hoàn tất | Không còn listener sau completion | Request |
| **LIF-11** | Event subscription cancel | Native listener thực sự unregister | Stream |
| **LIF-12** | Nhiều subscriber | Owner/resource không bị close bởi subscriber đơn lẻ | Shared resource |
| **LIF-13** | Last subscriber leaves | Shared source dừng theo policy | Stream |
| **LIF-14** | Borrowed native buffer | Không giữ pointer ngoài lifetime | Memory |
| **LIF-15** | Handle từ account khác | Access bị từ chối | Security |
| **LIF-16** | Registry shutdown | New acquire bị reject và active handles được reconcile | Manager |

### 20.2. Lifecycle và callback races (LIF-17…LIF-32)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **LIF-17** | Android Activity pause/resume | Resource theo policy pause/resume | Android |
| **LIF-18** | Android Activity recreate | Không duplicate listener/session | Android |
| **LIF-19** | Android Fragment view destroy | View-scoped resource được detach/cleanup | Android |
| **LIF-20** | Android process kill | Durable state phục hồi; không chờ onDestroy | Android |
| **LIF-21** | iOS scene inactive/active | Resource theo scene/feature policy | iOS |
| **LIF-22** | iOS app background | Camera/UI resources pause/stop theo policy | iOS |
| **LIF-23** | iOS controller disappear nhưng còn stack | Không dispose nhầm owner sống | iOS |
| **LIF-24** | SwiftUI body recompute | Không tạo duplicate native resource | iOS |
| **LIF-25** | Screen dispose trước callback | Callback bị fence | Race |
| **LIF-26** | Account A logout trước callback | Kết quả A không ghi vào B | Security |
| **LIF-27** | Callback sau double close | Ignore/log duplicate theo contract | Race |
| **LIF-28** | Callback đến hai lần | Không resume/complete hai lần | Race |
| **LIF-29** | Request cancel đồng thời success | Một terminal outcome nhất quán | Race |
| **LIF-30** | Handle generation cũ trả về | Reject stale generation | Race |
| **LIF-31** | Permission revoke khi stream active | Stream dừng và state cập nhật | Permission |
| **LIF-32** | Native callback sau module invalidation | Không gọi disposed runtime | Bridge |

### 20.3. Subscription, cancellation và threading (LIF-33…LIF-48)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **LIF-33** | Screen subscribe rồi unmount | Listener count trở baseline | Subscription |
| **LIF-34** | Repeated mount/unmount | Không tích lũy listener | Leak |
| **LIF-35** | Dependency đổi trong effect | Subscription cũ cleanup trước subscription mới | UI |
| **LIF-36** | Native stream high frequency | Buffer/backpressure bounded | Stream |
| **LIF-37** | Event duplicate/out of order | Sequence/idempotency policy áp dụng | Stream |
| **LIF-38** | Coroutine owner cancel | Native request cancel được gọi | Kotlin |
| **LIF-39** | Coroutine callback race | Continuation chỉ complete một lần | Kotlin |
| **LIF-40** | Swift Task cancel | Underlying operation nhận cancellation nếu hỗ trợ | Swift |
| **LIF-41** | Promise AbortSignal | Native operation thực sự cancel hoặc fence | JavaScript |
| **LIF-42** | Promise reject sau unmount | Không unhandled rejection | JavaScript |
| **LIF-43** | UI update từ background queue | Dispatch về UI executor | Threading |
| **LIF-44** | Native API yêu cầu main thread | Adapter gọi đúng queue | Threading |
| **LIF-45** | Reentrant callback | Không deadlock/lock inversion | Concurrency |
| **LIF-46** | Acquire/release concurrent | Registry state nhất quán | Concurrency |
| **LIF-47** | Timer sau dispose | Không callback UI/resource owner | Timer |
| **LIF-48** | Handler callback đã enqueue | Generation fence chặn stale update | Threading |

### 20.4. Native resource và framework interop (LIF-49…LIF-64)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **LIF-49** | Camera session close | Session và capture resources release | Camera |
| **LIF-50** | Preview view detach | Surface detach, session theo owner policy | Camera |
| **LIF-51** | Location stream unsubscribe | OS location updates dừng | Location |
| **LIF-52** | Sensor listener unregister | Không nhận event sau stop | Sensor |
| **LIF-53** | Audio interruption | Session pause/recover theo policy | Audio |
| **LIF-54** | Bluetooth disconnect | Delegate/connection state cleanup | Bluetooth |
| **LIF-55** | File stream exception | Stream close trong failure path | File |
| **LIF-56** | Temporary media cancel | Orphan file cleanup theo policy | Media |
| **LIF-57** | DB cursor/transaction exit | Cursor/transaction đóng/commit/rollback | Storage |
| **LIF-58** | KMP Swift retains shared object | Cross-runtime references được release | KMP |
| **LIF-59** | Swift closure retain cycle | Owner deallocate sau unsubscribe | ARC |
| **LIF-60** | JNI global reference | DeleteGlobalRef sau lifetime | JNI |
| **LIF-61** | JNI native worker thread | Attach/detach JVM đúng contract | JNI |
| **LIF-62** | Flutter EventChannel last listener cancel | Native source dừng | Flutter |
| **LIF-63** | React Native module invalidation | Listener/pending operation cleanup | React Native |
| **LIF-64** | MAUI handler disconnect | Native delegate/view detached/disposed | MAUI |

### 20.5. Security, diagnostics và stress (LIF-65…LIF-80)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **LIF-65** | Logout khi native handle active | Handle revoke theo session scope | Security |
| **LIF-66** | Permission revoke | Handle không tiếp tục capability bị cấm | Security |
| **LIF-67** | Arbitrary file path qua bridge | Allowlist/sandbox validation từ chối | Security |
| **LIF-68** | Native bridge command không được phép | Capability allowlist reject | Security |
| **LIF-69** | Callback mang owner ID sai | Repository/backend reject | Security |
| **LIF-70** | Resource trace | Không lộ token/path/payload | Privacy |
| **LIF-71** | Active handle counter sau close | Counter quay về expected baseline | Diagnostics |
| **LIF-72** | Cleanup failure | Error/owner state được ghi, không báo close giả | Diagnostics |
| **LIF-73** | Repeated open/close stress | Không tăng listener/handle vô hạn | Stress |
| **LIF-74** | Memory snapshot sau nhiều cycles | Không giữ screen/resource graph ngoài policy | Memory |
| **LIF-75** | Native memory/texture | Resource footprint được release/plateau | Native memory |
| **LIF-76** | App process kill | Server lease/operation tự expire/reconcile | Recovery |
| **LIF-77** | Registry lease timeout | Stale owner được revoke có kiểm soát | Manager |
| **LIF-78** | Concurrent double dispose | Không race/corrupt state | Concurrency |
| **LIF-79** | Resource manager shutdown | New acquire reject, cleanup diagnostics đầy đủ | Shutdown |
| **LIF-80** | End-to-end bridge lifecycle | Open → use → cancel/unsubscribe → close → stale callback rejected | E2E |

### 20.6. Mẫu ghi kết quả

```text
TEST ID: LIF-xx
PLATFORM / OS / DEVICE: [...]
APP BUILD / FRAMEWORK / PLUGIN: [...]
RESOURCE TYPE / HANDLE GENERATION: [...]
OWNER SCOPE: [...]
EXPECTED: [...]
OBSERVED: [...]
STATUS: PASS / FAIL / NOT_RUN / BLOCKED / N/A
ACTIVE COUNT BEFORE/AFTER: [...]
EVIDENCE: logs, profiler, callback trace, screenshot
LIMITATION / OWNER: [...]
```

Không đánh PASS cho test design chưa chạy. Nếu simulator không thể chứng minh hardware cleanup, đánh BLOCKED/NOT_RUN và nêu physical target cần có.

## 21. Bài thực hành bổ trợ: ownership/lifecycle khi dùng native fallback

### 21.1. Quy ước chung

Bạn là kỹ sư phụ trách một ứng dụng đa nền tảng có camera, location, upload offline, WebSocket và shared UI. Các nhánh A–L dưới đây là **tình huống độc lập**, không cộng dồn dữ kiện. Mọi IDs/resource names là synthetic.

Với mỗi nhánh, hãy xác định:

1. Resource nào được tạo và ai là owner?
2. Borrowers/subscribers nào đang dùng?
3. Cleanup trigger nào kết thúc lifetime?
4. Cancellation có đi qua bridge đến native API không?
5. Late callback được fence ra sao?
6. Test/evidence nào chứng minh resource đã release?

### 21.2. Nhánh A — Listener tăng sau mỗi lần mở màn hình

**Đề:** Mỗi lần mở màn hình bản đồ, app đăng ký một location listener. Sau mười lần mở/đóng, diagnostics báo mười listener còn active.

**Tự đối chiếu:** Screen/feature owner phải giữ Subscription token và close/unsubscribe khi kết thúc. Kiểm cả listener native, không chỉ ngừng render ở UI. Thêm repeated mount/unmount test và assert active count trở baseline. Nếu location được share giữa nhiều screens, dùng coordinator/lease có reference count rõ.

### 21.3. Nhánh B — Camera vẫn bật sau khi rời screen

**Đề:** User mở camera preview, sau đó back về home. Preview view detach nhưng camera session vẫn chạy.

**Tự đối chiếu:** Xác định camera coordinator/session owner và phân biệt detach preview với close session. Nếu không có consumer nào cần camera, stop/close và release. Nếu session được share, release lease cuối cùng. Test camera indicator/resource state sau close; không chỉ kiểm view biến mất.

### 21.4. Nhánh C — Callback account cũ đến muộn

**Đề:** Upload của ACCOUNT-A đang chạy. User logout, login ACCOUNT-B. Callback thành công của A đến sau đó và UI gắn attachment vào note B.

**Tự đối chiếu:** Gắn owner/session generation vào request; logout fence/cancel operation theo policy; callback kiểm generation và account scope trước persist/render. Backend vẫn xác minh owner. Test response đến sau account switch.

### 21.5. Nhánh D — Dispose và callback cùng lúc

**Đề:** Screen gọi dispose đúng lúc camera callback trả về. Có lúc continuation resume hai lần.

**Tự đối chiếu:** State machine terminal và synchronization cho callback/cancel race; dùng API continuation có cơ chế atomic resume phù hợp runtime; dispose idempotent; native request cancel. Test nhiều interleavings bằng fake bridge, sau đó integration test native callback.

### 21.6. Nhánh E — Native view được reuse

**Đề:** Một list cell dùng native preview component. Khi scroll, cell được reuse cho item mới nhưng callback ảnh cũ đến sau và hiển thị nhầm item.

**Tự đối chiếu:** Fence bằng item ID/generation, cancel request cũ, unsubscribe, reset preview state trước khi bind item mới. Không gắn resource lifetime với index của cell; dùng stable item identity.

### 21.7. Nhánh F — Swift retain cycle

**Đề:** Event service giữ closure; closure capture ScreenModel mạnh. ScreenModel không deinit dù controller đã pop.

**Tự đối chiếu:** Xem object graph/retain cycle; chọn weak/unowned capture theo ownership contract, unsubscribe khi owner kết thúc. Weak reference không thay close camera/stop timer. Kiểm deallocation sau repeated navigation bằng memory diagnostics.

### 21.8. Nhánh G — Flutter EventChannel

**Đề:** Dart StreamSubscription cancel nhưng native location listener vẫn tiếp tục chạy.

**Tự đối chiếu:** Kiểm EventChannel stream handler, onCancel và native listener removal. Nếu nhiều Dart subscribers, chỉ stop native source khi subscriber cuối cùng rời hoặc policy coordinator quyết định. Test native listener count chứ không chỉ Dart stream im lặng.

### 21.9. Nhánh H — JNI global reference

**Đề:** Native worker giữ callback Java trong global reference sau khi request hoàn tất.

**Tự đối chiếu:** Xác định ai tạo global reference và delete ở success/error/cancel/timeout. Attach/detach native thread đúng JNI contract. Không giữ JNIEnv qua thread. Test repeated requests và heap/native reference diagnostics.

### 21.10. Nhánh I — Screen đóng nhưng upload phải tiếp tục

**Đề:** User bắt đầu upload ảnh, rời screen và mong upload tiếp tục. Khi logout, upload phải dừng hoặc được fence.

**Tự đối chiếu:** Screen là subscriber/initiator, upload manager theo account/session là owner. Screen unsubscribe progress; logout revoke/cancel/fence owner theo security policy. Test screen unmount không cancel, logout có cancel/fence.

### 21.11. Nhánh J — Dispose bất đồng bộ

**Đề:** Native media pipeline cần 300 ms để flush/stop. API dispose trả ngay, app mở camera mới và nhận BUSY.

**Tự đối chiếu:** Expose close completion/state CLOSING → CLOSED; coordinator không cấp session mới trước khi native release xác nhận hoặc policy recovery được thực hiện. Không block UI thread; có timeout/error state.

### 21.12. Nhánh K — Process bị kill

**Đề:** OS terminate app khi camera/location stream active. Không có dispose callback. Khi mở lại, app cần phục hồi.

**Tự đối chiếu:** Không dựa callback cuối. Native/OS resources gắn process sẽ bị OS thu hồi theo semantics; durable operations/server leases cần timeout/reconciliation. Khởi động lại phải tạo resource mới, kiểm permission mới và phục hồi state persisted. Test process death riêng với graceful cleanup.

### 21.13. Nhánh L — Shared resource nhiều consumer

**Đề:** Hai màn hình cùng dùng WebSocket. Màn hình thứ nhất đóng, connection bị đóng dù màn hình thứ hai vẫn active.

**Tự đối chiếu:** WebSocket owner là session/realtime manager; screens là borrowers/subscribers. Dùng shared coordinator/lease hoặc one connection with multiple subscriptions. Close connection khi owner/session hết hoặc lease cuối rời theo policy; logout vẫn close/fence.

### 21.14. Phiếu ghi kết quả

```text
STUDY: CODE-SHARING-INTEROP-006
SCENARIO: [A-L]
RESOURCE:
  [...]
OWNER:
  [...]
BORROWERS/SUBSCRIBERS:
  [...]
LIFETIME END CONDITION:
  [...]
CANCEL / UNSUBSCRIBE / CLOSE API:
  [...]
LATE CALLBACK POLICY:
  [...]
THREAD / EXECUTOR CONTRACT:
  [...]
TESTS / EVIDENCE:
  [...]
LIMITATIONS:
  [...]
```

Một câu trả lời tốt phân biệt owner với subscriber, UI unmount với process death và cancellation request với native resource release confirmation.

## 22. Checklist ownership và cleanup cho native fallback

### 22.1. Ownership contract

- [ ] Mỗi resource có một owner được ghi rõ.
- [ ] Borrowers không tự close shared resource ngoài quyền hạn.
- [ ] API phân biệt one-shot, operation, subscription, handle và view.
- [ ] Handle có scope, generation/expiry và invalidation rule.
- [ ] Dispose/close/unsubscribe idempotent.
- [ ] Async cleanup có completion/error contract.
- [ ] Partial initialization failure cleanup đầy đủ.
- [ ] Resource manager có shutdown/revoke policy.
- [ ] Lease/reference count có concurrent semantics và diagnostics.
- [ ] Không phụ thuộc GC/ARC để stop native capabilities.

### 22.2. Lifecycle và async

- [ ] Activity/Fragment/View lifecycle được phân biệt.
- [ ] App/Scene/UIViewController/SwiftUI View lifetimes được phân biệt.
- [ ] Không map lifecycle Android/iOS một-một.
- [ ] Screen task scope khác account/session/background job scope.
- [ ] Cancellation được propagate qua bridge nếu native API hỗ trợ.
- [ ] Callback sau dispose bị fence.
- [ ] Request/session generation ngăn stale account callback.
- [ ] Continuation/Promise chỉ settle một lần.
- [ ] UI updates được dispatch đúng thread/actor.
- [ ] No lock held across async/bridge calls.

### 22.3. Native resource và memory

- [ ] Camera/location/sensor/audio/Bluetooth stop/unregister đúng lúc.
- [ ] Native view attach/detach/dispose có semantics rõ.
- [ ] File streams/DB cursors/transactions đóng trong success và failure.
- [ ] Temporary media reference được copy/retain đúng lifetime.
- [ ] Swift closure/delegate ownership không tạo retain cycle.
- [ ] Android Context/ViewModel không giữ Activity/View quá scope.
- [ ] JNI local/global references được quản lý đúng.
- [ ] Flutter/React Native subscriptions dừng native source thật.
- [ ] MAUI handlers detach delegates/native views.
- [ ] Registry/cache không giữ resource stale vô hạn.

### 22.4. Diagnostics và testing

- [ ] Có active resource/listener/handle counters.
- [ ] Có trace OPEN/PAUSE/CANCEL/CLOSE/RELEASED/INVALIDATED.
- [ ] Có late callback và cleanup failure counters.
- [ ] Test double dispose và close while in-flight.
- [ ] Test repeated mount/unmount/reuse.
- [ ] Test process death riêng với graceful cleanup.
- [ ] Test permission revoke/interruption.
- [ ] Test concurrency acquire/release/cancel races.
- [ ] Test memory/native resource plateau trên thiết bị.
- [ ] Evidence ghi platform, OS, build, plugin và limitation.
- [ ] Logs không chứa secrets/payload/private paths.

## 23. Sai lầm lifecycle thường gặp khi mở native escape hatch

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Cho rằng GC/ARC tự đóng mọi native resource | Memory collection không đồng nghĩa resource shutdown | Explicit close/unsubscribe/cancel |
| Mọi resource sống theo app | Tốn pin, giữ hardware và data lâu | Chọn owner theo feature/session/task |
| Screen là owner của mọi operation nó khởi động | Upload có thể phải sống sau screen | Tách initiator/subscriber khỏi owner |
| Gọi dispose khi view disappear | View có thể vẫn trong navigation stack | Dùng owner lifecycle/feature state |
| Dùng onDestroy làm cleanup duy nhất | Process kill có thể bỏ callback | Durable state + OS/server expiry/reconcile |
| Dùng weak reference thay unsubscribe | Listener/native resource vẫn hoạt động | Unsubscribe và close rõ |
| Mỗi onResume đăng ký listener mới | Listener tăng dần | Idempotent start + paired stop |
| Chỉ remove listener phía Dart/JS | Native source vẫn chạy | Plugin onCancel/native cleanup |
| Dispose trả ngay trong khi native close async | Consumer tưởng resource đã release | Completion/state CLOSED |
| Reuse handle ID không generation | Callback cũ có thể tác động resource mới | Generation token/UUID |
| Callback update UI sau unmount | Stale state/use-after-dispose | Owner token + cancellation + UI guard |
| Cancel Promise nhưng native work vẫn chạy | Reject JS không dừng hardware | Map cancellation xuống native |
| Resume coroutine nhiều lần | Callback/cancel race | Atomic completion/terminal state |
| Giữ lock khi gọi bridge | Reentrancy/deadlock | State machine/actor/serial executor |
| Update UI từ native background thread | Thread violation/race | Main dispatcher/actor |
| View sở hữu camera session dùng chung | Một consumer đóng resource của consumer khác | Coordinator + lease |
| Close resource trong mỗi subscriber dispose | Shared source bị đóng sớm | Reference counting/coordinator |
| Không cleanup partial initialization | Leak khi bước sau fail | try/finally/defer/scope guard |
| Không close file trong exception path | File descriptor leak | Scoped resource management |
| Không xóa orphan temp file | Storage growth | Cleanup policy + reconciliation |
| Giữ Activity trong singleton | Context leak | Application scope hoặc lifecycle owner phù hợp |
| Swift closure capture self mạnh | Retain cycle | Ownership-aware capture + unsubscribe |
| Không delete JNI global reference | Java object giữ mãi | DeleteGlobalRef khi hoàn tất |
| Không attach/detach native thread đúng | JNI misuse | Theo JNI thread contract |
| SwiftUI body tạo native resource | Recompute gây duplicate | Stable owner/coordinator/state object |
| Compose remember bị xem như app singleton | Scope thực tế là composition | Chọn owner phù hợp và cleanup effect |
| React Native effect callback identity thay đổi | Subscribe/unsubscribe ngoài ý muốn | Stable callback/dependency review |
| Không xử lý last subscriber | Native stream tiếp tục khi không ai nghe | Last-listener cleanup |
| Buffer event unbounded | Memory tăng khi consumer chậm | Bounded backpressure/coalescing |
| Callback arrival order coi là commit order | Async bridge/retry có thể reorder | Sequence/revision/server receipt |
| Process death giả định gọi dispose | Không có guarantee | OS resource recovery và persisted state |
| Reference count không xử lý crash | Lease không release | Lease expiry/owner reconciliation |
| Release failure bị nuốt | Resource kẹt không ai biết | Diagnostics/state FAILED |
| Cleanup error che original error | Mất nguyên nhân gốc | Preserve primary + cleanup errors |
| Native handle là public pointer | Security/memory risk | Opaque scoped token |
| Bridge nhận arbitrary file path | Path traversal/data exposure | Opaque asset ID + sandbox validation |
| Logout chỉ clear UI | Callback/worker vẫn hoạt động | Session fencing/cancel/revoke |
| Chỉ test fake bridge | Không chứng minh native cleanup | Adapter integration/device tests |
| Chỉ chụp heap snapshot một lần | Không thấy trend leak | Repeated lifecycle plateau test |
| Memory không giảm ngay bị coi là leak | Allocator có thể giữ memory để reuse | Theo dõi retained objects/active resources |
| Không ghi plugin/framework version | Không tái lập lifecycle issue | Environment fingerprint |

## 24. Câu hỏi bổ trợ về ownership và lifecycle

1. Resource lifetime khác object memory lifetime như thế nào?
2. Owner, borrower và lease khác nhau ở trách nhiệm nào?
3. Vì sao một resource có thể có nhiều consumers nhưng vẫn cần một owner?
4. Những loại resource nào ngoài memory cần explicit cleanup?
5. Vì sao garbage collection không thay thế stop camera/unsubscribe listener?
6. ARC có thể không giải phóng object trong trường hợp nào?
7. Activity lifecycle và Fragment view lifecycle khác nhau thế nào?
8. Vì sao onDestroy không được bảo đảm khi Android process bị kill?
9. SwiftUI View value có phải stable resource owner không?
10. viewDidDisappear có luôn có nghĩa controller bị giải phóng không?
11. Vì sao Android/iOS lifecycle không có mapping một-một?
12. App background có bắt buộc cancel mọi upload không?
13. Bridge có tự định nghĩa ownership không?
14. One-shot request khác event subscription ở cleanup nào?
15. Native handle cần những metadata/semantics gì?
16. Borrowed buffer có thể được giữ sau callback không?
17. Dispose idempotent nghĩa là gì?
18. Close, pause, detach, cancel và unsubscribe khác nhau thế nào?
19. Vì sao async cleanup cần completion signal?
20. Partial initialization failure phải cleanup những gì?
21. Subscription token tốt hơn remove callback bằng function identity ở điểm nào?
22. Khi nào event stream cần backpressure/coalescing?
23. Vì sao callback arrival order không chứng minh server commit order?
24. Cancellation có bảo đảm side effect chưa xảy ra không?
25. Coroutine continuation cần tránh race nào?
26. Swift Task cancellation có tự dừng callback-based native API không?
27. Promise JavaScript có cancellation mặc định không?
28. Cancellation tree nên đặt upload sống lâu hơn screen ở scope nào?
29. Generation token giúp ngăn stale callback ra sao?
30. Handle generation chống ABA như thế nào?
31. Vì sao callback phải kiểm owner/session trước khi persist?
32. Native callbacks có thể chạy trên những thread/queue nào?
33. MainActor và Android Main dispatcher giúp gì?
34. Vì sao không giữ lock qua bridge/async call?
35. Retain cycle có thể hình thành giữa service và closure thế nào?
36. Weak reference có thay thế unregister listener không?
37. Vì sao singleton giữ Activity có thể gây leak?
38. Timer có thể giữ screen sống bằng cách nào?
39. Flutter EventChannel cần cleanup native listener ở đâu?
40. React Native module invalidation cần xử lý pending operations nào?
41. JNI local/global references khác nhau thế nào?
42. .NET event publisher có thể giữ subscriber ra sao?
43. Attach/detach native view khác create/destroy thế nào?
44. Virtualized list cần fence callback bằng item identity ra sao?
45. Camera coordinator và preview surface nên phân chia ownership thế nào?
46. File stream cần close trong những đường đi nào?
47. Khi nhiều consumer dùng chung WebSocket, ai nên sở hữu connection?
48. Reference counting có thể sai khi consumer crash ra sao?
49. Handle có thể được xem như capability bảo mật thế nào?
50. Evidence nào chứng minh native resource thực sự được release thay vì chỉ ngừng emit event?

## 25. Trường hợp chuyên sâu: ownership rõ ràng làm bridge an toàn

Bridge giúp shared code sử dụng Android/iOS capabilities, nhưng cũng đưa thêm một ranh giới nơi object, callback, thread, cancellation và resource lifetime có thể không còn hiển nhiên. Một thiết kế an toàn phải nói rõ ai tạo resource, ai sở hữu, ai chỉ mượn, khi nào close, callback nào có thể đến muộn và cách invalidation được thực thi. Garbage collection, ARC hoặc component unmount không tự thay thế native cleanup.

Android Activity/Fragment/View lifecycles và iOS app/scene/controller/SwiftUI lifetimes khác nhau; không dùng một callback chung để đóng tất cả. Hãy gắn camera/session, location stream, native view, file handle, database observer và background job với owner phù hợp. Một upload có thể sống lâu hơn screen nhưng vẫn phải bị fence khi logout. Một view có thể detach mà camera session còn active; một screen có thể biến mất trong khi callback đang chờ; một process có thể bị kill mà không chạy cleanup sequence.

Thiết kế bridge API có handle opaque, ownership contract, close/dispose idempotent, subscription token, cancellation propagation và completion state. Fence stale callbacks bằng request/session generation; marshal UI updates về đúng dispatcher/actor; tránh retain cycles, unbounded streams, stale registries và lock qua async boundary. Khi cleanup thất bại, giữ state và diagnostics rõ thay vì báo thành công giả.

Ma trận **80 ca LIF-01…LIF-80**, **12 nhánh thực hành A–L** và **50 câu hỏi tự kiểm tra** trong bài là học liệu/test designs tổng hợp, chưa được thực thi. Code snippets chưa compile hoặc chạy trên SDK/thiết bị. Content QA/refactor chuyên môn thuộc các bước tiếp theo của quy trình.

**Nguyên tắc ownership:** mỗi resource có owner; mỗi subscription có unsubscribe; mỗi operation có cancellation policy; mỗi handle có expiry/invalidation; mỗi callback xác minh owner còn hợp lệ; mỗi cleanup có evidence. Khi những hợp đồng này rõ ràng, shared code có thể dùng native capabilities mà không để lifetime của chúng vượt khỏi phạm vi được phép.

## 26. Chẩn đoán đúng nguyên nhân trước khi mở escape hatch

### 26.1. Không phải mọi lỗi đều cần native rewrite

Khi framework/plugin không đáp ứng một requirement, trước tiên phân loại nguyên nhân:

| Loại vấn đề | Ví dụ | Hướng xử lý đầu tiên |
|---|---|---|
| Cấu hình sai | Permission declaration thiếu, plugin chưa register | Sửa cấu hình và kiểm lại |
| API chưa được expose | Native SDK có API nhưng plugin chưa bọc | Extension/adapter hoặc plugin khác |
| Plugin defect | Callback không unregister, race condition | Kiểm version, issue/fix, fork có owner |
| Framework limitation | Không hỗ trợ native view/lifecycle cần thiết | Native view/feature boundary |
| OS policy | Background work bị trì hoãn, permission hạn chế | Thiết kế theo OS policy, không tìm workaround trái contract |
| Performance bottleneck | Decode ảnh trên UI thread, bridge chatty | Profile trước, tối ưu boundary |
| Accessibility gap | Custom widget thiếu semantics | Sửa semantics/native component |
| Build incompatibility | Plugin không support Xcode/Gradle target | Pin/upgrade/replace hoặc native adapter |
| Product mismatch | Shared navigation không hợp platform convention | Chia sẻ route contract, giữ native shell |

Một native rewrite trước khi chẩn đoán có thể tạo thêm code và vẫn giữ nguyên nguyên nhân gốc, chẳng hạn blocking I/O hoặc API contract sai.

### 26.2. Mô tả failure bằng evidence

Một issue report nên có requirement/acceptance criterion cụ thể, expected và observed behavior, Android/iOS platform, OS version, device class, framework/runtime/plugin/SDK versions, minimal reproduction, build mode/configuration, logs/profiler/accessibility evidence đã scrub, khả năng tái hiện trên native-only sample và phạm vi ảnh hưởng/severity.

Không ghi “plugin kém” hoặc “framework không hỗ trợ” nếu chưa xác định API, version và điều kiện tái hiện.

### 26.3. Tách workaround khỏi fix

Ví dụ plugin camera trả callback sau khi screen dispose:

1. **Workaround UI:** kiểm mounted trước khi render. Có thể ngăn crash nhưng camera native vẫn chạy.
2. **Adapter fix:** cancel request, unregister callback, release camera session.
3. **Plugin fix:** sửa bug trong plugin upstream hoặc fork.
4. **Architecture fallback:** thay plugin bằng CameraX/AVFoundation qua cùng CameraGateway.

Mỗi mức xử lý có phạm vi khác nhau. Không gọi workaround UI là resource leak đã được sửa.

### 26.4. Hard requirement và preference

Phân biệt:

- **Hard requirement:** bắt buộc theo security, privacy, accessibility, target OS, reliability hoặc business SLA.
- **Preference:** mong muốn animation, style, convenience API, code sharing percentage hoặc developer ergonomics.

Nếu plugin không đáp ứng hard requirement, cần fallback/replace hoặc thay đổi product requirement qua quyết định có thẩm quyền. Không bỏ qua hard requirement để giữ tỷ lệ shared code.

## 27. Thang lựa chọn escape hatch

### 27.1. Chọn mức nhỏ nhất đủ giải quyết vấn đề

| Mức | Cách làm | Khi phù hợp | Rủi ro |
|---|---|---|---|
| 0 | Cấu hình framework/plugin | Thiếu permission, flag, manifest hoặc registration | Có thể che bug nếu không test |
| 1 | Dùng extension/hook public | Framework có extension point được hỗ trợ | Phụ thuộc API/version |
| 2 | Bọc plugin bằng adapter | Plugin API không hợp domain nhưng capability đủ | Adapter mapping phức tạp |
| 3 | Thay plugin | Plugin thiếu API, không maintain hoặc không tương thích | Migration/behavior differences |
| 4 | Native implementation cho capability | Chỉ một capability cần native SDK | Bridge/lifecycle ownership |
| 5 | Native view/screen cho feature | UI/rendering/interaction đặc thù OS | UI duplication |
| 6 | Tách module/app boundary | Nhiều feature cần platform-specific runtime | Integration/release complexity |

Không mặc định phải đi đến mức 6. Nếu một plugin upload không hỗ trợ resume, có thể chỉ thay upload adapter trong khi giữ shared use case, state machine và UI.

### 27.2. Quy tắc quyết định

Hỏi theo thứ tự:

1. Requirement có thật sự bắt buộc không?
2. Có phải lỗi cấu hình hoặc dùng sai API?
3. Framework/plugin có extension point được hỗ trợ?
4. Có plugin khác đáp ứng tốt hơn với maintenance risk chấp nhận được?
5. Có thể thay riêng một capability qua native adapter?
6. UI có phải native vì semantics/performance/accessibility?
7. Có contract ổn định để shared code không biết implementation cụ thể?
8. Chi phí bridge, test và maintenance có thấp hơn benefit?

### 27.3. Khi nào giữ native implementation lâu dài?

Native fallback có thể là implementation chính thức khi API OS thay đổi thường xuyên và native SDK có support tốt hơn; feature cần camera/audio/AR/graphics/background capability đặc thù; platform UX/accessibility yêu cầu native controls; plugin upstream không có owner hoặc không đáp ứng support policy; hoặc native implementation có test/maintenance cost thấp hơn việc duy trì fork.

Không cần coi native path là temporary workaround. ADR nên ghi rõ fallback là tạm thời hay được chấp nhận lâu dài.

### 27.4. Khi nào không nên mở escape hatch?

- Chỉ vì developer quen native hơn nhưng chưa có evidence.
- Một lỗi có thể sửa bằng cấu hình/upgrade đơn giản.
- Chỉ khác style nhỏ không ảnh hưởng requirement.
- Native path không có owner, test hoặc build pipeline.
- Bridge sẽ làm lộ native types vào toàn bộ shared domain.
- Tạo một nhánh platform-specific mà không có lý do và không có kế hoạch bảo trì.

## 28. Capability contract: giữ shared code độc lập implementation

### 28.1. Dùng port/interface ở ranh giới

Shared use case nên phụ thuộc contract theo capability, ví dụ:

```text
interface MediaCapture {
    fun availability(): CaptureAvailability
    suspend fun capture(request: CaptureRequest): CaptureResult
    suspend fun release(session: CaptureSession)
}

interface ResumableUpload {
    suspend fun enqueue(file: OwnedFile, owner: AccountScope): UploadId
    fun observe(id: UploadId): Subscription<UploadState>
    suspend fun cancel(id: UploadId): CancelResult
}
```

Đây là pseudo-contract, chưa phải API compile-ready. Mục tiêu là để domain hiểu ý nghĩa nghiệp vụ, không phải tên lớp Android/iOS.

### 28.2. Không để native types rò vào shared domain

Tránh contract như:

```text
fun capture(activity: android.app.Activity): android.net.Uri
fun render(controller: UIViewController): UIImage
```

Contract portable nên dùng request/response DTO, opaque asset ID, stream abstraction hoặc immutable bytes có giới hạn rõ. Native implementation giữ Activity, UIViewController, Uri, UIImage, AVAsset, CameraX session ở platform boundary.

### 28.3. Typed results thay boolean và exception text

```text
CaptureResult =
  Captured(assetId, metadata)
  | Cancelled
  | PermissionRequired(capability)
  | PermissionDenied(capability, canOpenSettings)
  | Unavailable(reason)
  | Unsupported(reason)
  | Failed(stableErrorCode)
```

Result type nên thể hiện khác biệt mà product cần xử lý. Không gộp cancel, permission denial và hardware unavailable thành một kết quả false.

### 28.4. Giữ semantics nhất quán, cho phép implementation khác

Android adapter và iOS adapter có thể dùng API khác nhau, nhưng cùng contract phải đảm bảo cùng ý nghĩa success/cancel/denied/unavailable, cùng ownership/release expectations, cùng operation identity/idempotency nếu có side effect, cùng error classification, cùng authorization/account scope và cùng guarantee được tuyên bố (cũng như cùng uncertainty).

Không bắt hai nền tảng cung cấp capability mà OS không hỗ trợ. Contract có thể trả Unsupported rõ ràng.

### 28.5. Capability negotiation

Một interface có thể cung cấp capabilities:

```text
Capabilities:
  camera.capture = true
  camera.concurrentSessions = false
  upload.backgroundResume = platform-dependent
  location.precise = permission-dependent
  mediaPicker.limitedLibrary = platform-dependent
```

Đây là dữ liệu runtime minh họa. Capability có thể phụ thuộc OS, hardware, permission, entitlement, app configuration và user setting. Không hardcode một boolean chung cho mọi device.

## 29. Chọn implementation: compile-time, dependency injection và runtime capability

### 29.1. Compile-time platform selection

Khi mỗi OS có implementation riêng, có thể bind ở composition root/source set:

```text
Android app:
  MediaCapture -> AndroidMediaCapture

iOS app:
  MediaCapture -> IOSMediaCapture
```

Ưu điểm: dependency rõ, compiler giúp phát hiện thiếu implementation. Phù hợp khi implementation phụ thuộc platform và không cần đổi trong runtime.

### 29.2. Dependency injection

Shared use case nhận interface qua constructor. Composition root Android/iOS đăng ký implementation tương ứng. Không để domain tự kiểm platform name rồi tự khởi tạo plugin.

### 29.3. Runtime capability selection

Chỉ dùng runtime selection khi thực sự cần, ví dụ device có hardware/capability khác nhau hoặc plugin/native fallback có thể được bật theo feature flag:

```text
provider = resolver.select(
    requirement = MediaCaptureRequirement,
    capabilities = deviceCapabilities,
    policy = rolloutPolicy
)
```

Resolver phải deterministic, log implementation selected và có fallback behavior nếu capability mất giữa session. Không chọn bằng user-agent string hoặc brand name nếu có thể hỏi capability thật.

### 29.4. Tránh silent fallback

Nếu implementation A fail rồi âm thầm gọi B, user có thể thấy behavior khác giữa lần thử, debugging khó xác định code path, resource từ A có thể vẫn active và state/permission/side effect có thể bị chạy hai lần.

Chỉ retry qua implementation khác khi operation idempotent hoặc chắc chắn chưa có side effect; ghi rõ reason và selected provider.

### 29.5. Fallback theo feature flag

Feature flag có thể rollout native adapter cho cohort/build/platform cụ thể. Flag cần default safe value, owner và expiry/review date, platform/build targeting rõ, telemetry implementation/version, kill switch nếu crash/regression và không được bypass security/permission policy.

## 30. Thay plugin, fork plugin hay viết native adapter?

### 30.1. Bảng lựa chọn

| Phương án | Chọn khi | Chi phí cần tính |
|---|---|---|
| Upgrade plugin | Bug đã fix ở version mới | Breaking changes/migration |
| Configure plugin | Capability có sẵn nhưng chưa bật | Platform config/testing |
| Extension/patch upstream | Có public extension point hoặc fix nhỏ | Review/merge/upstream delay |
| Fork plugin | Cần fix gấp và có năng lực duy trì fork | Rebase, security updates, license |
| Replace plugin | Plugin không maintain/không đáp ứng core requirement | API/behavior migration |
| Native adapter | Cần control native SDK và plugin abstraction quá hạn chế | Hai implementation + bridge |

### 30.2. Đánh giá plugin health

Trước khi phụ thuộc, kiểm maintainer/organization activity, release gần nhất và compatibility matrix, issues về memory/lifecycle/security, Android/iOS targets và new OS versions, license/transitive dependencies, native source access, khả năng pin/rollback, alternatives và người chịu trách nhiệm upgrade.

Download count/star count không thay thế review kỹ thuật.

### 30.3. Khi fork

Fork cần fork owner/code owners, patch set nhỏ có documentation, upstream tracking branch, rebase cadence, security advisory monitoring, CI tests cho Android/iOS và exit/replace strategy.

Không tạo fork vô thời hạn chỉ để tránh quyết định thay plugin. Nếu patch không thể upstream, ghi rõ lý do và chi phí duy trì.

### 30.4. Plugin replacement phải có migration plan

1. Map old API semantics sang capability contract.
2. So permission/error/cancel behavior.
3. Chuyển persisted data/handles nếu format khác.
4. Chạy parity tests.
5. Xử lý pending operations được tạo bởi plugin cũ.
6. Rollout theo platform/build nếu cần.
7. Xóa plugin cũ khi không còn consumers.

### 30.5. Native adapter có thể là lựa chọn bền vững

Nếu native SDK ổn định và plugin wrapper là nguồn hạn chế, adapter riêng có thể cho control tốt hơn. Nhưng team phải chịu trách nhiệm API changes, OS compatibility, permissions, lifecycle, tests, build settings và documentation.

## 31. Kiểm thử parity giữa implementation mặc định và fallback

### 31.1. Parity là tương đương contract, không phải cùng code

Android có thể dùng CameraX, iOS dùng AVFoundation. Hai implementation không cần giống nhau bên trong. Chúng cần giữ cùng ý nghĩa contract:

- Success trả asset bền vững có owner rõ.
- Cancel không tạo attachment rỗng.
- Permission denied không bị map thành generic success.
- Resource release có completion semantics.
- Error code ổn định để shared use case xử lý.
- Account/session scope không bị mất.

### 31.2. Contract test dùng chung

Tạo test suite độc lập implementation:

```text
MediaCaptureContract:
  availability_is_reported
  capture_success_returns_owned_asset
  cancel_does_not_create_asset
  permission_denied_is_typed
  unsupported_capability_is_explicit
  close_invalidates_session
  late_callback_after_close_is_fenced
  repeated_close_is_idempotent
```

Chạy suite trên fake adapter để kiểm domain, sau đó chạy adapter integration/device tests cho native implementation. Fake pass không chứng minh native adapter pass.

### 31.3. Test vectors cho fallback

Với cùng fixture, chạy cả default provider và native provider:

| Fixture | Expected semantic result |
|---|---|
| Permission granted | Capture available |
| User cancels | Cancelled, không tạo asset |
| Permission denied | PermissionDenied |
| Hardware unavailable | Unavailable |
| Session disposed | Disposed/invalid handle |
| Account generation cũ | Callback bị fence |
| File persistence failure | Failed, không báo success |
| Duplicate close | Completed/idempotent |

Nếu một platform không có capability tương đương, expected phải là Unsupported có giải thích, không ép giả lập thành success.

### 31.4. Test side effects

Khi fallback switch xảy ra, đảm bảo:

- Không chạy song song hai provider cho cùng operation trừ khi contract cho phép.
- Không gửi request hai lần do retry qua adapter khác.
- Không tạo hai listener/camera sessions.
- Không ghi cùng file/asset hai lần.
- Không đóng resource của provider khác.
- Không nhận callback từ provider cũ sau switch.

### 31.5. Test fallback khi provider đang hoạt động

Không đổi provider giữa một operation đang dùng native handle nếu không có migration protocol. Chọn:

- Để operation cũ hoàn tất/cancel/reconcile.
- Fence callback cũ bằng generation.
- Chỉ route operation mới sang provider mới.
- Persist provider/version trong operation metadata nếu cần phục hồi.

Đổi provider giữa session mà không kiểm ownership có thể làm handle cũ bị release nhầm.

## 32. Lifecycle và resource ownership khi mở native escape hatch

### 32.1. Native fallback làm tăng trách nhiệm lifecycle

Native implementation có thể giải quyết API gap nhưng đưa thêm ownership:

- Android Activity/Context/Fragment/View references.
- iOS UIViewController/Scene/delegate/ARC references.
- Camera/audio/session handles.
- Listener/observer registrations.
- Background tasks và OS callbacks.
- File URI/security-scoped resource.
- Cross-runtime callbacks/handles.

Vì vậy các nguyên tắc ở phần 2–25 là một phần của escape hatch design, không phải chi tiết phụ.

### 32.2. Không để domain phụ thuộc Activity hoặc UIViewController

Shared use case chỉ nên nhận request/contract. Composition root/native coordinator truyền platform context đúng lúc:

```text
Shared use case
  -> MediaCapture contract
      -> Android adapter
          -> Activity-scoped permission launcher
          -> CameraX session coordinator
      -> iOS adapter
          -> authorization provider
          -> AVFoundation capture coordinator
```

Native context/view controller chỉ sống ở adapter/presentation boundary. Không lưu nó vào singleton hoặc shared domain object.

### 32.3. Native callback phải tôn trọng owner

Mỗi callback cần request ID, owner/session generation và terminal state. Nếu screen đóng, account đổi hoặc provider bị thay:

- Cancel native request nếu API hỗ trợ.
- Unregister listener.
- Fence callback đã enqueue.
- Không mutate UI hoặc repository sai scope.
- Reconcile side effect đã commit trước cancellation.

### 32.4. Native view detach không đồng nghĩa session close

Escape hatch có thể cung cấp native view cho map/video/camera. Contract phải tách:

- Attach/detach view.
- Pause/resume rendering.
- Start/stop underlying session.
- Release native resource.

Một native view bị virtualization/recreate không nên làm rò hoặc đóng nhầm shared session.

### 32.5. Ownership checklist cho native adapter

- Ai tạo session/handle?
- Adapter hay caller sở hữu?
- Có bao nhiêu borrowers?
- Callback nào có thể đến muộn?
- Close có async/idempotent không?
- Permission revoke được xử lý ra sao?
- Account switch fence như thế nào?
- Resource có timeout khi process death không?
- Test nào chứng minh native release?

Nếu chưa trả lời được, adapter chưa sẵn sàng cho production.

## 33. Performance, accessibility và security là lý do mở fallback phổ biến

### 33.1. Performance

Mở fallback khi profiler chỉ ra framework/bridge là bottleneck thực sự:

- Native view cho camera preview/graphics.
- Native streaming API cho large media.
- Batch bridge calls thay vì round-trip mỗi item.
- Native background transfer khi plugin không expose OS capability.

Đo cùng workload/device/build. Không dùng benchmark micro khác nhau để so. Nếu bottleneck là image decode trên UI thread hoặc database query, sửa nguyên nhân trước khi viết native module.

### 33.2. Accessibility

Một custom shared widget có thể thiếu semantics hoặc focus control. Fallback native có thể dùng platform control/semantics API, nhưng vẫn phải test:

- TalkBack và VoiceOver.
- Keyboard/focus order.
- Dynamic Type/font scaling.
- Error announcement.
- Switch/voice control nếu thuộc target.
- Localization/RTL.

Native implementation không tự động accessible; nó chỉ mở quyền kiểm soát cần thiết.

### 33.3. Security/privacy

Native fallback cần giữ:

- Least-privilege capability exposure.
- Runtime permission và Settings state.
- Secure storage.
- File sandbox/URI ownership.
- Callback/session fencing.
- Bridge input validation.
- No secrets in logs.

Không dùng native adapter để né server authorization hoặc app permission model.

### 33.4. Background/lifecycle

Nếu plugin không đáp ứng background requirement:

- Kiểm product SLA có thực tế theo OS không.
- Chọn Android/iOS APIs phù hợp use case.
- Đưa scheduling uncertainty vào contract.
- Persist operation state để resume/reconcile.
- Không hứa exact timing nếu OS không bảo đảm.

Escape hatch không thể tạo quyền OS không cấp.

### 33.5. Build/release compatibility

Native code làm tăng build matrix:

- Android manifest/Gradle/SDK/NDK/ABI.
- iOS deployment target/Xcode/entitlements/signing.
- Plugin transitive dependencies.
- Symbols/crash reporting.
- Simulator/device architecture differences.

PoC fallback phải build được trên CI target đã công bố; debug-only local success chưa đủ.

## 34. Rollout, rollback và migration giữa providers

### 34.1. Không đổi provider một cách mù quáng

Provider switch có thể làm thay đổi:

- Error mapping.
- Permission timing.
- Asset/file format.
- Callback order.
- Background behavior.
- Persisted handle/operation format.
- Performance/resource usage.

Trước khi rollout, so contract và lưu metadata cần thiết để phục hồi operation cũ.

### 34.2. Rollout theo platform/build/capability

Feature flag có thể bật native provider cho:

- Một platform.
- Một OS version range.
- Một app build.
- Một cohort/test account.
- Một capability state.

Không target theo user-agent string dễ giả mạo nếu có thể dùng capability detection. Ghi provider name/version vào telemetry để phân tích lỗi.

### 34.3. Rollback

Rollback plan cần trả lời:

1. Có thể quay về provider cũ không?
2. Provider cũ có đọc data/operation do provider mới tạo không?
3. Handle nào cần invalidate?
4. In-flight operations sẽ complete, cancel hay reconcile?
5. Có cần migration ngược?
6. Ai bật kill switch và theo metric nào?

Không rollback nếu dữ liệu đã chuyển sang format mà provider cũ không hiểu mà chưa có compatibility layer.

### 34.4. Persist provider-independent state

Lưu domain operation, stable IDs, server revision và asset identity portable. Tránh persist opaque native handle lâu dài qua app restart. Native handle thường chỉ có ý nghĩa trong process/session; khi restart, recreate từ durable domain state.

### 34.5. Deprecate fallback

Khi plugin upstream đã fix:

- Kiểm phiên bản fix và release notes.
- Chạy lại contract/device suite.
- So performance/resource behavior.
- Rollout thử có telemetry.
- Giữ fallback trong một khoảng quan sát có owner.
- Xóa native adapter chỉ khi không còn consumers và rollback path được giải quyết.

Đừng xóa fallback ngay sau một lần demo pass của plugin mới.

## 35. Governance, ownership và total cost of ownership

### 35.1. Ai sở hữu đường lui?

Ghi rõ:

- Shared contract owner.
- Android adapter owner.
- iOS adapter owner.
- Plugin/fork maintainer.
- CI/signing owner.
- Security/accessibility reviewers.
- On-call/incident owner.
- Decision maker cho retire/replace.

Không để fallback trở thành “đoạn code của team mobile” mà không có cá nhân/team chịu trách nhiệm.

### 35.2. TCO của escape hatch

```text
Escape hatch TCO =
  initial native implementation
  + bridge/interop maintenance
  + platform-specific tests
  + framework/plugin upgrades
  + OS compatibility work
  + signing/build pipeline
  + debugging and incident response
  + accessibility/security reviews
  + data/provider migration
  + onboarding and ownership
```

Native fallback có thể giảm rủi ro kỹ thuật nhưng tăng chi phí bảo trì hai nền tảng. So với plugin fork, adapter native có thể ít chi phí upstream merge hơn nhưng team phải tự theo dõi SDK changes.

### 35.3. Không dùng tỷ lệ shared code làm KPI duy nhất

Đo thêm:

- Feature success/error rate theo provider.
- Resource leaks/crashes.
- Native fallback maintenance hours.
- Time to upgrade framework/plugin.
- Test coverage parity.
- Accessibility task completion.
- Performance theo device class.
- Release lead time và rollback readiness.

Nếu fallback ngày càng nhiều, xem lại framework/architecture selection; đừng tiếp tục thêm escape hatch vô hạn mà không đánh giá pivot.

### 35.4. ADR cho escape hatch

```text
ADR: MOBILE-ESCAPE-HATCH-001
Context:
  framework/plugin and unmet requirement
Evidence:
  versions, reproduction, devices, measurements
Decision:
  chosen fallback level and capability contract
Alternatives:
  configure, upgrade, patch, replace, native adapter, native UI
Ownership:
  shared/API, Android, iOS, CI, security
Risks:
  lifecycle, maintenance, parity, release
Rollout:
  flags, targets, telemetry, rollback
Exit/Review:
  upstream fix, threshold, review date
```

ADR là mẫu. Quyết định thật cần ngày, trạng thái, owners, references đến evidence và review trigger.

## 36. Bài thực hành: chọn escape hatch cho các luồng khó

### 36.1. Quy ước

Bạn là technical lead của ứng dụng **Nhật ký hiện trường** chạy Android/iOS. App có note offline, camera, upload, enterprise login và dashboard. Các nhánh A–L dưới đây là tình huống độc lập; IDs và dữ liệu là synthetic. Với mỗi nhánh, xác định failure category, mức fallback nhỏ nhất, contract, owner, parity tests và rollback.

### 36.2. Nhánh A — Plugin camera thiếu permission state

**Đề:** Plugin chỉ trả boolean success/fail. Product cần phân biệt denied, restricted, cancel và hardware unavailable.

**Tự đối chiếu:** Trước tiên kiểm plugin version/API. Nếu không expose typed states, bọc bằng adapter nếu native callbacks có thể phân biệt; nếu không, thay plugin hoặc native CameraGateway. Contract cần CaptureResult typed; test permission/cancel/unavailable trên Android và iOS. Không suy state từ error message text.

### 36.3. Nhánh B — Upload plugin không resume sau app restart

**Đề:** Upload ảnh lớn bị dừng khi app background hoặc process restart; business cần retry/resume có kiểm soát.

**Tự đối chiếu:** Kiểm OS policy và plugin capability trước. Nếu plugin thiếu background transfer, thay riêng UploadTransport adapter bằng Android/iOS native APIs phù hợp; giữ shared outbox, operation IDs và state machine. Test process death, ACK lost, file integrity và server idempotency. Không hứa chạy liên tục nếu OS không bảo đảm.

### 36.4. Nhánh C — Shared chart không accessible

**Đề:** Chart custom render đúng nhưng VoiceOver không đọc data points và focus order không usable.

**Tự đối chiếu:** Thử semantics API/accessible summary trước. Nếu framework không expose đủ control, dùng native chart/view hoặc text/table alternative cho feature đó. Acceptance là task completion bằng VoiceOver/TalkBack, không chỉ screenshot. Giữ data aggregation/domain shared.

### 36.5. Nhánh D — Plugin không tương thích toolchain mới

**Đề:** Plugin yêu cầu Xcode/Gradle version cũ, trong khi CI và store target cần toolchain mới.

**Tự đối chiếu:** Kiểm release/compatibility matrix và upstream fix. Nếu upgrade không có, đánh giá fork có owner hoặc thay plugin/native adapter. Đây có thể là hard gate vì build/release không tái lập được. Ghi dependency/license/security review và rollback.

### 36.6. Nhánh E — WebView bridge thiếu security boundary

**Đề:** Một WebView plugin expose generic native command executor cho JavaScript content.

**Tự đối chiếu:** Không mở rộng generic bridge. Thu hẹp thành allowlisted capability APIs, validate schema/origin/owner và dùng opaque handles. Nếu plugin không cho giới hạn surface, thay plugin hoặc dùng native WebView wrapper an toàn hơn. Security review là hard gate.

### 36.7. Nhánh F — Native navigation cần khác shared navigation

**Đề:** Shared navigation không thể biểu diễn Android predictive back và iOS interactive swipe-back theo UX yêu cầu.

**Tự đối chiếu:** Share route/deep-link/auth semantics; giữ native navigation shell hoặc thay riêng navigation adapter. Test dirty form, modal, restoration, back gesture và accessibility trên hai OS. Không buộc hai platform có cùng visual transition.

### 36.8. Nhánh G — KMP interop API không ergonomic

**Đề:** Shared Kotlin API expose collection/error/concurrency types khiến Swift consumer khó dùng và cancellation không rõ.

**Tự đối chiếu:** Prototype Swift-facing facade/wrapper và typed Swift API trước khi thay toàn bộ framework. Giữ domain contract shared, map errors/flows/cancellation tại interop boundary. Nếu cost wrapper/maintenance lớn, cân nhắc tách module API hoặc giữ implementation platform-specific.

### 36.9. Nhánh H — Flutter camera preview jank

**Đề:** Camera preview embedded native view bị jank khi overlay controls và scrolling.

**Tự đối chiếu:** Profile frame time, texture/preview pipeline, composition và memory. Nếu bottleneck do bridge/view embedding, giữ capture/preview rendering native và share controls/state/domain. Đừng rewrite camera chỉ từ một debug screenshot; so trên cùng physical devices/build.

### 36.10. Nhánh I — Plugin location không dừng native listener

**Đề:** Dart/JS subscription cancel nhưng location listener vẫn hoạt động.

**Tự đối chiếu:** Xác định defect ở plugin lifecycle. Upgrade/fix upstream nếu có; nếu không, fork có owner hoặc native LocationGateway. Contract phải unsubscribe thực sự, xử lý last subscriber, permission revoke và cleanup. Chạy resource counter/energy tests.

### 36.11. Nhánh J — Database plugin thiếu migration control

**Đề:** Plugin storage không cho transaction/migration cần thiết cho outbox.

**Tự đối chiếu:** Kiểm xem API configuration/extension có đủ. Nếu không, thay riêng persistence adapter bằng database platform-appropriate; giữ domain repository contract và shared sync policy. Test crash giữa transaction, upgrade schema, old outbox và file references.

### 36.12. Nhánh K — Native fallback tạo hai behavior khác nhau

**Đề:** Android native adapter trả Cancelled, iOS adapter map cancel thành Failed; shared UI hiển thị lỗi không nhất quán.

**Tự đối chiếu:** Chuẩn hóa error/result semantics trong capability contract, thêm contract test suite chạy trên cả adapters. Không ép native internals giống nhau; đảm bảo shared use case nhận cùng meaning.

### 36.13. Nhánh L — Plugin upstream đã sửa bug

**Đề:** Native fallback đã tồn tại sáu tháng; upstream plugin mới tuyên bố fix lifecycle leak.

**Tự đối chiếu:** Không xóa fallback ngay. Pin version mới trong test branch, chạy contract/device/stress suite, kiểm resource plateau và performance; rollout canary có telemetry. Nếu đạt acceptance trong observation window, deprecate fallback theo ADR và giữ rollback plan.

### 36.14. Phiếu quyết định

```text
STUDY: CODE-SHARING-INTEROP-011
SCENARIO: [A-L]
UNMET REQUIREMENT:
  [...]
ROOT CAUSE CATEGORY:
  [...]
EVIDENCE / REPRODUCTION:
  [...]
FALLBACK LEVEL:
  CONFIG / EXTENSION / ADAPTER / REPLACE PLUGIN /
  NATIVE CAPABILITY / NATIVE UI / MODULE BOUNDARY
CAPABILITY CONTRACT:
  [...]
OWNERS:
  shared / Android / iOS / CI / security
PARITY TESTS:
  [...]
ROLLOUT / ROLLBACK:
  [...]
EXIT / REVIEW TRIGGER:
  [...]
```

Một lựa chọn tốt giải quyết requirement với boundary nhỏ, có owner và test; không tối đa hóa native code hoặc shared code.

## 37. Ma trận 80 ca kiểm thử escape hatch

Các mã **ESH-01…ESH-80** là test designs, chưa được thực thi. Trạng thái mặc định là NOT_RUN. Mỗi test cần ghi platform, OS/device, build, framework/plugin versions, provider được chọn, expected/observed, evidence và owner. PASS chỉ khi test chạy thật.

### 37.1. Chẩn đoán và quyết định (ESH-01…ESH-16)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **ESH-01** | Requirement không có acceptance criterion | Không mở fallback trước khi làm rõ | Planning |
| **ESH-02** | Lỗi do thiếu permission config | Sửa config, không rewrite native | Diagnosis |
| **ESH-03** | Plugin version có known fix | Upgrade path được đánh giá | Dependency |
| **ESH-04** | Plugin API thiếu typed error | Ghi API gap và contract cần có | Diagnosis |
| **ESH-05** | Native SDK có capability nhưng plugin không expose | Adapter/extension option được thử | Diagnosis |
| **ESH-06** | Performance issue chưa được profile | Chưa kết luận framework limitation | Performance |
| **ESH-07** | Issue chỉ xảy ra ở một OS version | Reproduction/fingerprint đầy đủ | Diagnosis |
| **ESH-08** | Issue tái hiện trên native-only sample | Framework bridge không bị kết luận nhầm | Diagnosis |
| **ESH-09** | Issue biến mất khi bỏ plugin | Plugin boundary được cô lập | Diagnosis |
| **ESH-10** | Hard requirement fail | Soft score không bù hard gate | Governance |
| **ESH-11** | Preference nhỏ khác platform style | Không mở fallback không cần thiết | Product |
| **ESH-12** | Root cause là blocking I/O | Sửa scheduling, đo lại | Performance |
| **ESH-13** | Root cause là bridge chatty calls | Batch/stream contract được đánh giá | Performance |
| **ESH-14** | Plugin không có maintainer | Ownership risk được ghi | Governance |
| **ESH-15** | Framework target không support deployment OS | Stop/pivot có ADR | Compatibility |
| **ESH-16** | Fallback proposal thiếu owner | Decision gate chặn rollout | Governance |

### 37.2. Capability contracts và provider selection (ESH-17…ESH-32)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **ESH-17** | Android native adapter implements contract | Contract suite pass | Adapter |
| **ESH-18** | iOS native adapter implements contract | Contract suite pass | Adapter |
| **ESH-19** | Adapter expose native type vào domain | Architecture test phát hiện coupling | Boundary |
| **ESH-20** | Capture cancelled | Cùng Cancelled semantics | Parity |
| **ESH-21** | Permission denied | Typed PermissionDenied trên hai platforms | Parity |
| **ESH-22** | Hardware unavailable | Typed Unavailable | Parity |
| **ESH-23** | Capability unsupported trên OS | Unsupported rõ, không fake success | Capability |
| **ESH-24** | Native asset result | Opaque portable asset ID | Contract |
| **ESH-25** | Close/dispose | Idempotent theo contract | Lifecycle |
| **ESH-26** | Runtime capability changes | Resolver re-check và safe behavior | Capability |
| **ESH-27** | Compile-time binding thiếu adapter | Build fail sớm | DI |
| **ESH-28** | Runtime provider selection | Deterministic, selected provider logged | Routing |
| **ESH-29** | Provider A fail sau side effect | Không silent retry provider B | Idempotency |
| **ESH-30** | Feature flag off | Default provider được chọn | Rollout |
| **ESH-31** | Kill switch enabled | Fallback route an toàn | Rollback |
| **ESH-32** | User agent/device brand giả | Không quyết định capability bằng string | Detection |

### 37.3. Plugin, fork và native adapter (ESH-33…ESH-48)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **ESH-33** | Upgrade plugin | Compatibility/parity suite pass | Upgrade |
| **ESH-34** | Plugin config extension | Public API được dùng, không patch hack | Extension |
| **ESH-35** | Fork plugin | Patch owner/upstream tracking rõ | Fork |
| **ESH-36** | Fork security advisory | Rebase/fix process được kích hoạt | Security |
| **ESH-37** | Plugin replacement | API semantics được map | Migration |
| **ESH-38** | Pending operation từ plugin cũ | Reconcile không duplicate | Migration |
| **ESH-39** | Native adapter open/close | Native resource cleanup đúng | Lifecycle |
| **ESH-40** | Native view attach/detach | Session ownership không bị nhầm | UI |
| **ESH-41** | Adapter permission revoke | Resource dừng/recheck state | Permission |
| **ESH-42** | Adapter callback sau dispose | Generation fence hoạt động | Race |
| **ESH-43** | Adapter build Android | CI target build pass | Build |
| **ESH-44** | Adapter build iOS | CI target build pass | Build |
| **ESH-45** | Native dependency version bump | Compatibility tests chạy | Dependency |
| **ESH-46** | Plugin license/transitive dependency | Policy review complete | Governance |
| **ESH-47** | Plugin source inaccessible | Debug/maintenance risk được ghi | Governance |
| **ESH-48** | Native fallback có owner mới | Handover/runbook được cập nhật | Ownership |

### 37.4. Parity, lifecycle, security và rollout (ESH-49…ESH-64)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **ESH-49** | Same fixture trên default/native provider | Same domain result | Parity |
| **ESH-50** | Provider switch khi operation in-flight | Old operation complete/cancel/reconcile | Migration |
| **ESH-51** | Resource handle từ provider cũ | Invalidated, không dùng provider mới | Handle |
| **ESH-52** | Account switch khi fallback callback về | Không cross-account write | Security |
| **ESH-53** | Native adapter repeated mount/unmount | Không listener leak | Lifecycle |
| **ESH-54** | Native adapter double dispose | Idempotent | Lifecycle |
| **ESH-55** | Camera fallback trên low-memory device | Resource/performance trong budget | Performance |
| **ESH-56** | Background fallback | OS scheduling semantics được ghi | Background |
| **ESH-57** | Native accessibility component | Critical tasks pass screen reader | Accessibility |
| **ESH-58** | Shared/native error mapping | User feedback semantic nhất quán | UX |
| **ESH-59** | Native bridge malformed payload | Runtime validation reject | Security |
| **ESH-60** | Arbitrary file path request | Sandbox/allowlist reject | Security |
| **ESH-61** | Provider telemetry | Platform/build/provider version đầy đủ | Observability |
| **ESH-62** | Rollback flag | In-flight state được xử lý an toàn | Rollback |
| **ESH-63** | Old provider đọc persisted data mới | Compatibility/migration được xác minh | Data |
| **ESH-64** | Upstream plugin fix | Canary parity/stress suite pass trước retire | Deprecation |

### 37.5. Governance, release và TCO (ESH-65…ESH-80)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **ESH-65** | ADR thiếu evidence | Decision chưa được approve | Governance |
| **ESH-66** | ADR thiếu owner/review trigger | Ownership gate fail | Governance |
| **ESH-67** | Android signing/build flavor | Secrets/config đúng | Release |
| **ESH-68** | iOS signing/entitlements | Profiles/entitlements đúng | Release |
| **ESH-69** | Release train Android/iOS lệch | API/provider version compatibility | Release |
| **ESH-70** | Plugin upgrade bị block | Fallback support path được kích hoạt | Maintenance |
| **ESH-71** | Fallback crash rate tăng | Kill switch/rollback trigger hoạt động | Operations |
| **ESH-72** | Fallback performance regress | Rollback/mitigation theo threshold | Performance |
| **ESH-73** | Accessibility regression | Hard gate chặn rollout | Accessibility |
| **ESH-74** | Security review fail | Không phát hành fallback | Security |
| **ESH-75** | Native adapter owner rời team | Handover/code ownership có hiệu lực | Governance |
| **ESH-76** | Fork không rebase | Maintenance risk escalation | Governance |
| **ESH-77** | Escape hatch count tăng nhiều feature | Architecture review trigger | Architecture |
| **ESH-78** | Shared code ratio tăng nhưng defect tăng | Không tối ưu ratio đơn lẻ | Metrics |
| **ESH-79** | Plugin fix được validate trên target matrix | Retire decision có evidence | Deprecation |
| **ESH-80** | Kết thúc review escape hatch | ADR ghi decision, risks, owner, rollout/exit | Governance |

### 37.6. Mẫu báo cáo test

```text
TEST ID: ESH-xx
REQUIREMENT / HYPOTHESIS: [...]
PLATFORM / OS / DEVICE: [...]
APP BUILD / FRAMEWORK / PLUGIN: [...]
SELECTED PROVIDER: [...]
FIXTURE: synthetic
EXPECTED / OBSERVED: [...]
STATUS: PASS / FAIL / NOT_RUN / BLOCKED / N/A
EVIDENCE: [...]
LIMITATION / OWNER: [...]
```

Không đánh PASS cho test design chưa chạy. Mock evidence phải ghi SIMULATED; device/native integration evidence phải ghi exact target.

## 38. Checklist và sai lầm khi duy trì escape hatch

### 38.1. Checklist trước khi mở fallback

- [ ] Requirement và acceptance criterion được viết rõ.
- [ ] Root cause đã được phân loại, có reproduction.
- [ ] Đã kiểm cấu hình, version và extension points.
- [ ] Đã kiểm plugin health/support matrix/license.
- [ ] Đã xác định hard gate và soft preference.
- [ ] Đã chọn fallback level nhỏ nhất đủ giải quyết vấn đề.
- [ ] Capability contract có typed results/errors.
- [ ] Shared domain không phụ thuộc native types.
- [ ] Android/iOS owners được chỉ định.
- [ ] Lifecycle/ownership/cancellation được thiết kế.
- [ ] Parity tests và device targets được xác định.
- [ ] Build/CI/signing dependencies được ghi.
- [ ] Feature flag/rollout/rollback có owner.
- [ ] ADR ghi evidence, risks và review trigger.

### 38.2. Checklist khi triển khai và rollout

- [ ] Provider được chọn deterministic và có telemetry.
- [ ] Không silent fallback sau side effect không idempotent.
- [ ] Native handles có owner/generation/invalidation.
- [ ] Permission revoke và app lifecycle được xử lý.
- [ ] Callback stale không ghi vào session mới.
- [ ] Error semantics nhất quán.
- [ ] Contract suite chạy trên mọi adapter.
- [ ] Native integration/device tests chạy trên targets.
- [ ] Performance/accessibility/security hard gates pass.
- [ ] CI clean build và release-like build pass.
- [ ] Kill switch/rollback được thử.
- [ ] Pending operations/data compatibility được xác minh.
- [ ] Plugin/fork upgrade cadence và owner được ghi.

### 38.3. Checklist khi retire fallback

- [ ] Upstream/plugin fix đã được xác minh trên version cụ thể.
- [ ] Reproduction cũ không còn tái hiện.
- [ ] Contract/parity suite pass trên Android/iOS.
- [ ] Lifecycle/stress/resource tests pass.
- [ ] Performance/accessibility/security không regression.
- [ ] Canary rollout có telemetry và observation window.
- [ ] Rollback path hoạt động.
- [ ] Không còn pending operation/consumer phụ thuộc fallback.
- [ ] Code/flag/dependency cũ được xóa có kiểm soát.
- [ ] ADR và docs cập nhật.

### 38.4. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Rewrite native ngay khi plugin fail | Có thể chữa nhầm nguyên nhân | Reproduce và phân loại root cause |
| Escape hatch cho toàn app | Shared/native code phân tán | Giới hạn theo capability/feature |
| Native types đi vào domain | Coupling khó thay implementation | Capability contract/opaque DTO |
| Chỉ có một implementation được test | Platform divergence không lộ | Contract suite cho mọi adapter |
| Silent fallback sau timeout | Duplicate side effects/resource leak | Explicit provider selection/reconcile |
| Chọn provider theo device brand | Sai khi model/OS khác nhau | Runtime capability detection |
| Fork không owner | Không merge security/OS updates | Owner, upstream tracking, exit plan |
| Dùng download count để chọn plugin | Không phản ánh lifecycle/security | Review source, issues, support matrix |
| Native fallback chỉ build debug | Release/CI có thể fail | Clean CI/release-like build |
| Không ghi plugin version | Không tái lập được lỗi | Environment fingerprint |
| Fallback có behavior error khác | Shared UX không nhất quán | Typed contract/error mapping |
| Mỗi screen tự gọi native API | Ownership/lifecycle phân tán | Adapter/coordinator boundary |
| Dùng feature flag không có expiry | Fallback tồn tại mãi | Owner/review date/retire criteria |
| Rollback không xét persisted data | Provider cũ không đọc được state mới | Versioned data/migration plan |
| Đổi provider khi operation in-flight | Handle/callback bị lẫn | Drain/cancel/reconcile trước switch |
| Xóa fallback ngay khi upstream release | Regression chưa quan sát đủ | Canary, telemetry, rollback window |
| Coi native là tự động accessible | Có thể thiếu semantics/focus | Screen reader acceptance |
| Dùng native để bypass OS policy | Không ổn định và vi phạm contract | Thiết kế theo platform capability |
| Tối ưu shared code ratio | TCO và defect divergence tăng | Đo maintenance/outcomes |
| Không có ADR | Quên lý do và trigger retire | Decision record có evidence |

## 39. Câu hỏi tự kiểm tra

1. Escape hatch trong ứng dụng đa nền tảng là gì?
2. Vì sao escape hatch không đồng nghĩa rewrite toàn bộ app bằng native?
3. Những loại failure nào cần phân biệt trước khi mở fallback?
4. Vì sao lỗi cấu hình không nên dẫn tới native rewrite?
5. Hard requirement khác preference như thế nào?
6. Khi nào extension point tốt hơn fork plugin?
7. Khi nào thay plugin hợp lý hơn tự duy trì fork?
8. Khi nào native adapter nên trở thành implementation lâu dài?
9. Những mức escape hatch từ cấu hình đến native module khác nhau thế nào?
10. Vì sao nên chọn mức nhỏ nhất đủ giải quyết vấn đề?
11. Capability contract cần có method/result semantics nào?
12. Vì sao shared domain không nên nhận Activity/UIViewController?
13. Opaque asset ID giúp giảm coupling ra sao?
14. Typed result tốt hơn boolean success/fail ở điểm nào?
15. Capability negotiation phụ thuộc những yếu tố runtime nào?
16. Compile-time binding và runtime provider selection khác nhau thế nào?
17. Vì sao không nên chọn provider bằng user-agent hoặc device brand?
18. Silent fallback có thể gây duplicate side effects như thế nào?
19. Feature flag fallback cần owner/expiry/kill switch ra sao?
20. Plugin health review cần kiểm tra gì ngoài popularity?
21. Fork plugin cần upstream tracking và security cadence vì sao?
22. Plugin replacement phải xử lý pending operations cũ như thế nào?
23. Parity test kiểm contract nào thay vì implementation internals?
24. Vì sao fake adapter pass không chứng minh native adapter pass?
25. Cùng fixture trên Android/iOS cần cho kết quả semantic nào giống nhau?
26. Khi nào capability nên trả Unsupported thay vì fake success?
27. Provider switch trong operation đang chạy cần drain/cancel/reconcile gì?
28. Vì sao native fallback làm tăng trách nhiệm lifecycle?
29. Camera session owner và preview view borrower khác nhau thế nào?
30. Callback sau account switch cần generation fence ra sao?
31. Vì sao cancellation request không đồng nghĩa native resource đã release?
32. Performance profiler cần loại trừ bottleneck nào trước khi mở native view?
33. Accessibility gap có thể giải quyết bằng semantics hay cần native control khi nào?
34. Vì sao native implementation không tự động giải quyết accessibility?
35. Escape hatch có thể làm tăng attack surface của bridge như thế nào?
36. Vì sao native adapter không được bypass backend authorization?
37. Android/iOS background APIs có thể đảm bảo exact timing không?
38. Build matrix thay đổi ra sao khi thêm native plugin/adapter?
39. Debug build pass khác release-like build pass ở điểm nào?
40. Rollback provider cần kiểm persisted data compatibility ra sao?
41. Khi upstream plugin đã fix bug, cần evidence gì trước khi retire fallback?
42. Vì sao nên dùng canary/observation window trước khi xóa fallback?
43. ADR cho escape hatch cần ghi alternatives/owners/risks nào?
44. TCO của native fallback gồm khoản nào ngoài implementation ban đầu?
45. Vì sao shared code percentage không phải KPI duy nhất?
46. Khi nào số lượng escape hatch là tín hiệu cần review framework choice?
47. Làm sao phân biệt workaround UI với fix resource lifecycle?
48. Khi native API không hỗ trợ capability trên một OS, contract nên biểu diễn thế nào?
49. Test matrix ESH và LIF bổ trợ nhau ở điểm nào?
50. Evidence nào đủ để quyết định giữ fallback, thay plugin, pivot hoặc retire native path?

## 40. Kết luận: đường lui phải là một phần kiến trúc được quản lý

Framework và plugin giúp chia sẻ code, tăng tốc phát triển và chuẩn hóa một số capability. Nhưng ứng dụng Android/iOS vẫn phải đáp ứng SDK, lifecycle, permission, accessibility, performance, background scheduling, storage và release behavior riêng của từng OS. Khi abstraction không đáp ứng một requirement, nhóm cần có đường lui rõ ràng để thay đúng capability hoặc feature, giữ phần shared code có giá trị và bảo đảm contract không thay đổi ngoài ý muốn.

Quyết định tốt bắt đầu bằng chẩn đoán: xác định đó là cấu hình, plugin defect, API gap, framework limitation, OS policy hay performance issue. Sau đó chọn mức nhỏ nhất: cấu hình, extension, adapter, thay plugin, native capability, native UI hoặc module boundary. Shared domain nên phụ thuộc capability contract với typed results, opaque handles và error semantics; Android/iOS adapters giữ native types, lifecycle và resource ownership. Provider selection phải deterministic, có telemetry, parity tests và không silent fallback sau side effect.

Native fallback không miễn trách nhiệm bảo trì. Nó cần owner, CI/build/signing, security/accessibility review, resource cleanup, upgrade strategy, feature flag, rollout/rollback và TCO. Khi upstream plugin được sửa, chỉ retire fallback sau khi reproduction, contract/device/stress tests, telemetry và rollback plan chứng minh provider mới đáp ứng yêu cầu. Nếu escape hatch tăng liên tục, hãy đánh giá lại framework/architecture thay vì tích lũy thêm các nhánh riêng vô hạn.

Ma trận **80 ca ESH-01…ESH-80** kiểm tra chẩn đoán, provider contract, plugin/fork, parity, rollout và governance; ma trận **80 ca LIF-01…LIF-80** kiểm tra sâu ownership, callback, cancellation và native resource lifecycle. **12 nhánh thực hành A–L** và **50 câu hỏi tự kiểm tra** giúp người học áp dụng decision process. Đây là học liệu/test designs tổng hợp, chưa được thực thi; code snippets chưa compile hoặc chạy trên SDK/thiết bị. Content QA/refactor chuyên môn thuộc các bước tiếp theo của quy trình.

**Nguyên tắc cuối:** đừng để framework trở thành giới hạn của sản phẩm, cũng đừng để native fallback trở thành một codebase thứ hai không ai quản lý. Giữ một contract ổn định, mở đường native tại boundary có lý do, đo parity và chi phí duy trì, rồi giữ hoặc retire fallback bằng evidence.
