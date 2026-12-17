# Đánh giá vòng đời, quyền và tác vụ nền qua lớp trừu tượng

## 1. Vì sao lớp trừu tượng đa nền tảng dễ tạo cảm giác an toàn giả?

Một ứng dụng ghi chú chạy trên Android và iOS cần thực hiện ba việc có vẻ rất phổ biến: biết ứng dụng đang ở foreground hay background, xin quyền truy cập ảnh hoặc thông báo, và đồng bộ các ghi chú đang chờ mạng. Đội phát triển có thể tạo một interface chung:

~~~kotlin
interface MobilePlatform {
    fun isBackground(): Boolean
    suspend fun requestPermission(name: String): Boolean
    fun scheduleBackgroundSync()
}
~~~

Interface này ngắn, nhưng che đi những khác biệt có ảnh hưởng trực tiếp đến độ đúng:

- Android có **Activity lifecycle, process lifecycle, runtime permission và WorkManager/foreground services**. Process có thể bị hệ thống kết thúc; callback **onDestroy()** không phải tín hiệu bảo đảm để lưu mọi dữ liệu.
- iOS có **app lifecycle và scene lifecycle**. Nhiều scene có thể ở trạng thái khác nhau; app có thể bị suspend, và **BGTaskScheduler** quyết định thời điểm chạy tác vụ nền trong giới hạn hệ thống.
- **Quyền truy cập** không chỉ là true/false: người dùng có thể cho phép giới hạn, chỉ cho phép tạm thời, từ chối, thu hồi, hoặc chỉ cho phép một phạm vi dữ liệu.
- **Background task được lên lịch không đồng nghĩa sẽ chạy ngay**, chạy đủ lâu hay chạy đúng một lần. Hệ điều hành có quyền trì hoãn, ngắt hoặc không cấp cơ hội theo điều kiện hiện tại.
- Flutter, React Native và Kotlin Multiplatform cung cấp các lớp dùng chung khác nhau; chúng vẫn cần native integration để thực hiện một số quyền, lifecycle và background modes.

Một lớp trừu tượng tốt phải **giữ lại những khác biệt mà nghiệp vụ cần biết**, đồng thời che phần chi tiết nền tảng mà code dùng chung không cần xử lý. Mục tiêu là có hợp đồng dễ kiểm thử và có hành vi dự đoán được, không phải ép hai hệ điều hành hoạt động như một.

Bài thuộc chương **Giải pháp đa nền tảng** trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, xử lý lifecycle, permissions, offline storage, background work và cân nhắc framework đa nền tảng. Ví dụ xuyên suốt dùng **FieldNotes**, một ứng dụng ghi chú offline-first có Android Kotlin/Compose và iOS Swift/SwiftUI. **SPECIAL_NOTE được giao rỗng; không có PRACTICE_CONTEXT**. Mọi ID, trạng thái, số lần retry và kết quả kiểm thử dưới đây là **fixture tổng hợp phục vụ học tập**, không phải dữ liệu của dự án đã chạy.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **app lifecycle, UI/scene lifecycle, process lifetime và task execution lifetime**.
2. Thiết kế một mô hình lifecycle dùng chung mà không ép Activity, Scene, Flutter AppLifecycleState và React Native AppState thành một callback giả đồng nhất.
3. Mô hình hóa quyền theo **capability, trạng thái, phạm vi, độ chính xác, thời hạn và khả năng yêu cầu lại** thay vì boolean.
4. Xây quy trình xin quyền đúng lúc, có rationale, có fallback và tôn trọng lựa chọn từ chối/thu hồi.
5. Phân biệt tác vụ foreground tương tác, công việc nền có thể trì hoãn, upload/download liên tục và tác vụ cần foreground service.
6. Chọn đúng **WorkManager, foreground service, BGTaskScheduler, background URLSession** hoặc cơ chế phù hợp của framework.
7. Thiết kế abstraction API có **constraints, unique work, progress, cancellation, retry, expiration và result semantics**.
8. Bảo đảm background jobs **idempotent, checkpointed, account-scoped** và không phụ thuộc process còn sống.
9. So sánh Flutter, React Native và Kotlin Multiplatform theo ranh giới native integration thực tế.
10. Viết test matrix, acceptance cases, Gherkin và release gates có thể xác minh trên Android/iOS.

## 2. Bốn khái niệm cần tách riêng

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| **App lifecycle** | Ứng dụng/process đang ở tình trạng nào? | Android process còn sống; iOS app chuyển background. |
| **UI lifecycle** | Màn hình/scene nào đang hiển thị và tương tác? | Một iPad scene active, scene khác background. |
| **Permission/capability** | App có được phép dùng một tài nguyên/phạm vi không? | Chọn ảnh đã cấp quyền qua system picker; location bị từ chối. |
| **Background execution** | Hệ điều hành có cấp cơ hội chạy một công việc không? | WorkManager chạy khi network constraint thỏa; BGProcessingTask được hệ thống chọn. |

Không được suy ra:

- **App background ⇒ process chết**: process có thể còn sống, nhưng không có nghĩa được chạy CPU tùy ý.
- **Process còn sống ⇒ mọi task tiếp tục**: task có thể bị suspend/cancel/expire.
- **Permission granted ⇒ tài nguyên luôn sẵn sàng**: thiết bị có thể thiếu camera, network, GPS, storage hoặc tài nguyên bị thu hồi.
- **Đã enqueue ⇒ task sẽ chạy lúc 09:00**: scheduler thường không cam kết thời điểm chính xác.
- **Framework có API chung ⇒ platform behavior giống nhau**: API chung có thể chỉ bao bọc nhiều hành vi native khác nhau.

## 3. Nguyên tắc thiết kế abstraction

### 3.1. Trừu tượng hóa capability, không trừu tượng hóa tên callback

Code nghiệp vụ thường cần biết **“có thể chọn một ảnh hay không?”**, **“người dùng đã cấp quyền location ở mức nào?”**, **“đồng bộ đã được xếp hàng chưa?”** và **“kết quả công việc đã được lưu bền vững chưa?”**. Nó hiếm khi cần biết chính xác callback **onStop**, **sceneDidEnterBackground** hay **AppState.background** vừa được gọi.

Hãy định nghĩa hợp đồng theo **ý nghĩa nghiệp vụ**:

- **observeInteractionState()** trả trạng thái tương tác của UI hiện tại.
- **checkCapability(PhotoSelection)** trả quyền/phạm vi hiện có và khả năng dùng API.
- **requestCapability(PhotoSelection)** chỉ được gọi từ một hành động UI phù hợp.
- **enqueue(SyncPendingNotes)** ghi nhận công việc bền vững và trả một work identifier.
- **observeWork(workId)** trả trạng thái thực thi có thể là queued/running/retryable/expired/completed.

Adapter Android/iOS chịu trách nhiệm ánh xạ hợp đồng đó sang API hệ thống. Nếu một khác biệt ảnh hưởng đến quyết định nghiệp vụ, **đưa nó vào kiểu dữ liệu**, không giấu dưới Boolean.

### 3.2. Không tạo “lowest common denominator”

Nếu Android có một mức quyền location approximate/precise, iOS có When In Use/Always và cả hai có trạng thái thu hồi, interface chỉ trả **hasLocationPermission: Boolean** sẽ làm mất dữ kiện quan trọng. Khi cần theo dõi vị trí nền, code không thể biết quyền foreground hiện tại có đủ không.

Tương tự, **scheduleTask()** không trả gì khiến UI không thể phân biệt **đã lưu yêu cầu** với **scheduler từ chối** hoặc **feature không được hỗ trợ**. Dùng kiểu kết quả thể hiện điều kiện thật.

### 3.3. Đặt ranh giới theo tầng

~~~mermaid
flowchart TD
    UI["Compose / SwiftUI / Flutter / React Native UI"] --> USECASE["Shared use cases and domain state"]
    USECASE --> CONTRACT["Capability, permission and work contracts"]
    CONTRACT --> ANDROID["Android adapters"]
    CONTRACT --> IOS["iOS adapters"]
    CONTRACT --> CROSS["Cross-platform plugin / KMP expect-actual"]
    ANDROID --> OS_A["Activity, Permission APIs, WorkManager, FGS"]
    IOS --> OS_I["Scene, Authorization APIs, BGTaskScheduler, URLSession"]
    CROSS --> OS_A
    CROSS --> OS_I
    USECASE --> STORE["Durable queue, checkpoints, account scope"]
    STORE --> USECASE
~~~

**Domain/use case** định nghĩa công việc và điều kiện thành công. **Contract** diễn đạt capability và semantics. **Platform adapter** gọi API native. **Persistent store/server** giữ dữ liệu và idempotency; scheduler không phải database nghiệp vụ.

### 3.4. Tránh service locator toàn cục không có scope

Một singleton **BackgroundService** không biết scene, account, permission state hay work owner dễ tạo race khi người dùng logout, chuyển tài khoản hoặc mở nhiều cửa sổ. Đưa **account scope, operation ID và dependency** vào request; lifecycle observer nên có scope rõ và có thể unregister.

## 4. Mô hình lifecycle dùng chung

### 4.1. Các trạng thái khái quát

Có thể mô hình hóa trạng thái tương tác như sau:

| Trạng thái hợp đồng | Ý nghĩa | Hành vi thường dùng |
|---|---|---|
| **ForegroundActive** | UI hiện tại có thể nhận tương tác | Cho phép trình bày rationale và yêu cầu quyền. |
| **ForegroundInactive** | Đang chuyển trạng thái hoặc tạm mất focus | Dừng thao tác nhạy cảm với focus; chờ ổn định. |
| **Background** | UI/app không còn ở foreground | Lưu checkpoint, hạ hoạt động không cần thiết. |
| **SuspendedOrNoExecution** | Runtime không được cấp thời gian chạy bình thường | Không dựa vào timer/thread trong process. |
| **Terminated** | Process/app không còn tồn tại | Khôi phục từ persistent state khi được khởi chạy lại. |
| **Unknown** | Chưa có quan sát đủ tin cậy | Chọn hành vi an toàn; không giả định foreground. |

Đây là **mô hình nghiệp vụ tổng quát**, không phải enum ánh xạ 1:1 với mọi callback của OS. iOS có scene states; Android có Activity/process states; Flutter và React Native expose API riêng.

### 4.2. Android Activity và process

Activity thường đi qua **onCreate, onStart, onResume, onPause, onStop, onDestroy**. Một Activity bị destroy do configuration change không giống process bị hệ thống kill. **onDestroy() không được bảo đảm khi process bị kill**; dữ liệu quan trọng phải được lưu trước đó, không đợi callback cuối.

- **onPause**: phản ứng nhanh khi UI mất focus, không làm I/O nặng kéo dài.
- **onStop**: Activity không còn nhìn thấy; dừng hoạt động UI-only và lưu state cần thiết nếu phù hợp.
- **ViewModel**: giữ state qua configuration recreation, nhưng **không phải persistent storage qua process death**.
- **Room/DataStore/files**: lưu draft/queue/checkpoint cần sống qua process death.
- **SavedStateHandle**: phục hồi state UI nhỏ phù hợp; không thay database cho nội dung lớn/quan trọng.

Tài liệu [Android Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle) và [Process lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle) mô tả mối liên hệ giữa trạng thái Activity và khả năng process bị thu hồi.

### 4.3. iOS app lifecycle và scene lifecycle

Ở ứng dụng dùng scene-based lifecycle, **mỗi scene có vòng đời riêng**. Một cửa sổ có thể foreground-active trong khi cửa sổ khác background hoặc suspended. **UIApplicationDelegate** quản lý cấp app/process; **UISceneDelegate** phản ánh chuyển trạng thái của scene cụ thể. Không nên đặt mọi logic “app đang active” vào callback của một scene duy nhất nếu app hỗ trợ nhiều cửa sổ.

Khi scene vào background:

- Lưu state cần thiết và dừng công việc chỉ dành cho UI.
- Giải phóng tài nguyên không cần thiết.
- Không giả định app sẽ tiếp tục chạy liên tục.
- Nếu có một event nền hợp lệ, xử lý trong cơ hội hệ thống cấp và kết thúc nhanh.

Apple mô tả các khác biệt này trong [Managing your app’s life cycle](https://developer.apple.com/documentation/uikit/managing-your-app-s-life-cycle), [UISceneDelegate](https://developer.apple.com/documentation/uikit/uiscenedelegate) và [background execution sequence](https://developer.apple.com/documentation/uikit/about-the-background-execution-sequence).

### 4.4. Đừng dùng callback background để làm database commit duy nhất

Khi người dùng nhấn Save, hãy **commit draft/operation vào storage trước khi phụ thuộc vào việc app chuyển background**. Callback lifecycle có thể dùng để flush một phần cache hoặc checkpoint đã chuẩn bị, nhưng không được là cơ hội duy nhất để tránh mất dữ liệu.

### 4.5. Lifecycle observer phải quản lý vòng đời của chính nó

Observer đăng ký nhiều lần sau Activity recreation/scene reconnect có thể khiến một event tạo ra nhiều network requests. Dùng lifecycle-aware collection, subscription scope và cleanup. Nếu dùng Flow/Combine/async streams, đảm bảo collection dừng khi UI không còn ở trạng thái cần thiết; đừng để một màn hình đã rời đi tiếp tục nhận side effects.

## 5. Ánh xạ lifecycle của framework đa nền tảng

### 5.1. Flutter

Flutter cung cấp **AppLifecycleState** và observer như **WidgetsBindingObserver** để biết app/viewer chuyển trạng thái. Tuy nhiên:

- Lifecycle notification không phải lịch đảm bảo để chạy công việc nền.
- Dart isolate chạy nền có **memory heap riêng**, giao tiếp với isolate khác qua message; không được truy cập trực tiếp mutable state của main isolate.
- Plugin dùng native APIs có thể cần đăng ký/khởi tạo phù hợp trong background isolate theo yêu cầu của plugin.
- Công việc cần sống qua app restart/reboot phải dựa trên native scheduler/plugin phù hợp, ví dụ WorkManager trên Android; một Dart Timer không thay được persistent scheduler.

Flutter mô tả isolates và background processes trong [Background processes](https://docs.flutter.dev/packages-and-plugins/background-processes). Đọc kỹ hỗ trợ riêng của plugin cho Android/iOS; **cùng một package name không đảm bảo cùng semantics trên hai nền tảng**.

### 5.2. React Native

**AppState** cho biết React Native runtime đang active/background/inactive trong phạm vi API; nó hữu ích để dừng UI polling hoặc cập nhật khi foreground trở lại. Nó **không phải background job scheduler**.

**Headless JS** cho phép chạy một async task khi app ở background trên Android và vẫn cần native code tích hợp. Tài liệu [Headless JS](https://reactnative.dev/docs/headless-js-android.html) mô tả cơ chế Android; không được suy rằng cùng API tự chạy trên iOS. iOS vẫn phải dùng native background execution APIs và module/extension thích hợp.

### 5.3. Kotlin Multiplatform

KMP có thể chia sẻ **domain state, use cases, repository, queue model, retry policy và capability contract** trong common source set. Native source sets cung cấp adapter Android/iOS. Cơ chế **expect/actual** hoặc dependency injection nối common API với platform implementations; không có nghĩa common code có thể điều khiển Activity/UIScene bằng một callback chung.

Tài liệu [Use platform-specific APIs](https://kotlinlang.org/docs/multiplatform-connect-to-apis.html) và [Expected and actual declarations](https://kotlinlang.org/docs/multiplatform-expect-actual.html) mô tả cách giữ common interface nhưng gọi native API theo target.

### 5.4. Bảng đối chiếu lifecycle

| Tầng | Android native | iOS native | Flutter | React Native | KMP |
|---|---|---|---|---|---|
| **UI state** | Activity/Fragment/Compose lifecycle | UIScene/SwiftUI scene phase | AppLifecycleState + widget visibility | AppState + navigation/component lifecycle | Common state model + platform UI observers |
| **Process lifetime** | Hệ thống có thể kill process | App có thể suspend/terminate | Dart runtime phụ thuộc native process | JS runtime phụ thuộc native process | Kotlin runtime/platform process |
| **Persistence** | Room/DataStore/files | Core Data/SwiftData/files | Plugin/native DB | Native DB/plugin | Common repository + native DB driver |
| **Background scheduler** | WorkManager/JobScheduler/FGS | BGTaskScheduler/URLSession/background modes | Plugin gọi scheduler native | Native module/background library | expect/actual hoặc injected native scheduler |
| **Permission UI** | Activity Result APIs | Authorization APIs/system UI | Plugin + platform UI | Native module/system UI | Native adapter được gọi từ UI |

### 5.5. Không dùng một lifecycle boolean cho nhiều scene

Nếu iPad app có hai cửa sổ, một scene có thể active trong khi scene còn lại background. Một singleton common state **appIsActive=true/false** có thể không đủ cho từng màn hình. Phân biệt **process-level state**, **scene/session-level state** và **feature/task state**; chỉ tổng hợp app-level state khi use case thật sự cần.

## 6. Quyền truy cập là một hợp đồng có phạm vi

### 6.1. Tại sao boolean không đủ?

Một người dùng có thể:

- Cho phép chọn **một vài ảnh** nhưng không cho phép app đọc toàn thư viện.
- Cho phép location **approximate** nhưng không precise.
- Cho phép location khi dùng app, nhưng không cho phép Always/background.
- Chỉ cấp camera/microphone **tạm thời**; quyền hết hiệu lực hoặc bị thu hồi.
- Từ chối notification, nhưng vẫn sử dụng đầy đủ ghi chú offline.
- Dùng system picker để chọn tài nguyên mà app không cần quyền đọc toàn bộ thư viện.

Nếu adapter trả true/false, use case có thể nhầm **limited access** thành full access hoặc **denied** thành thiết bị không hỗ trợ.

### 6.2. Permission status gợi ý

Một hợp đồng dùng chung có thể mô tả:

| Status | Ý nghĩa |
|---|---|
| **NotDetermined** | Chưa có quyết định hoặc chưa yêu cầu. |
| **Granted** | Có quyền trong phạm vi đã mô tả. |
| **Limited** | Có quyền nhưng giới hạn tài nguyên/phạm vi. |
| **DeniedCanAsk** | Đã từ chối, nền tảng vẫn cho phép request lại theo policy. |
| **DeniedNeedsSettings** | Không thể hiển thị prompt thông thường; cần người dùng tự thay đổi Settings nếu muốn. |
| **Restricted** | Bị giới hạn bởi parental control, device policy hoặc điều kiện hệ thống. |
| **NotAvailable** | Thiết bị/API không hỗ trợ capability. |
| **Unknown** | Adapter chưa lấy được trạng thái; không suy thành granted. |

Không phải nền tảng nào cũng expose chính xác từng status như nhau. Adapter phải **ánh xạ có căn cứ**, có thể trả thêm native detail thay vì giả tạo trạng thái không tồn tại.

### 6.3. Capability cần scope và quality

Ví dụ permission location cần thêm:

- **scope**: foreground / background / none.
- **accuracy**: approximate / precise / reduced.
- **lifetime**: persistent / temporary / one-time nếu API có.
- **revocation**: cần kiểm tra lại trước mỗi operation.
- **purpose**: feature nào đang cần, để UX biết fallback.

Permission notification có thể là **authorized, denied, provisional** trên iOS; Android có runtime permission riêng cho notification ở Android 13+ cùng channel/user settings. Một boolean “notification enabled” cần tổng hợp các điều kiện này cẩn thận.

### 6.4. Tách quyền khỏi khả năng phần cứng

Camera permission Granted không chứng minh thiết bị có camera usable hoặc camera không bị một ứng dụng khác giữ. Location permission Granted không chứng minh Location Services đang bật. Vì vậy hợp đồng nên tách **AuthorizationStatus** khỏi **CapabilityAvailability/OperationResult**.

## 7. Quy trình xin quyền đúng lúc

### 7.1. Flow chung

~~~mermaid
flowchart TD
    ACTION["User invokes feature"] --> CHECK["Check current capability and authorization"]
    CHECK --> READY{"Authorized and resource available?"}
    READY -- "Yes" --> RUN["Run feature"]
    READY -- "No" --> ALT{"Can user complete task another way?"}
    ALT -- "Yes" --> FALLBACK["Offer picker / manual entry / reduced mode"]
    ALT -- "No" --> EXPLAIN["Explain purpose and impact in context"]
    EXPLAIN --> ASK{"Request is allowed and UI is foreground?"}
    ASK -- "No" --> SETTINGS["Offer Settings/help or cancel"]
    ASK -- "Yes" --> SYSTEM["Invoke native permission flow"]
    SYSTEM --> RESULT["Read result and re-check current status"]
    RESULT --> READY
    FALLBACK --> END["Continue without broad permission"]
    SETTINGS --> END
~~~

### 7.2. Chỉ xin khi người dùng bắt đầu hành động cần quyền

Ví dụ: khi user bấm **Đính kèm ảnh**, giải thích việc chọn ảnh và mở system picker. Không hỏi quyền Photos/Media ngay khi app vừa mở nếu chưa có feature cần. Android khuyến nghị xin runtime permission theo ngữ cảnh và graceful degradation; xem [Request runtime permissions](https://developer.android.com/training/permissions/requesting).

### 7.3. Rationale không thay system prompt

Rationale là UI của app giải thích **dữ liệu nào được dùng, để làm gì, điều gì sẽ không hoạt động nếu từ chối**. Sau đó mới gọi native permission request. Không vẽ một dialog giả có nút **Allow** rồi tự coi user đã cấp quyền.

### 7.4. Đừng yêu cầu quyền từ background worker

Background worker không có UI foreground đáng tin cậy để giải thích và trình bày system prompt. Nếu task phát hiện thiếu permission, trả **NeedsUserAction** và lưu trạng thái; khi user mở app, hiển thị giải thích trong feature phù hợp. Không tạo notification đánh lừa user nhấn cấp quyền.

### 7.5. Kiểm tra lại trước mỗi lần dùng

Quyền có thể thay đổi trong Settings khi app đang background. Kiểm tra lúc mở feature và trước operation nhạy cảm; không chỉ đọc một lần ở startup rồi cache mãi. Khi user từ chối, feature nên tiếp tục phần không cần quyền nếu có thể.

## 8. Android: runtime permissions và foreground service

### 8.1. Runtime permissions

Với dangerous permissions, app khai báo quyền trong manifest và yêu cầu runtime khi cần trên Android 6.0+ theo API behavior. Nên dùng Activity Result APIs/AndroidX contracts để quản lý request result; không dựa vào request code tự chế nếu không cần.

~~~kotlin
// Outline trong Activity/Composable host; imports và launcher scope phụ thuộc app.
val requestCamera = rememberLauncherForActivityResult(
    contract = ActivityResultContracts.RequestPermission()
) { granted ->
    if (granted) {
        viewModel.startCameraCapture()
    } else {
        viewModel.showCameraUnavailable()
    }
}

Button(onClick = {
    requestCamera.launch(Manifest.permission.CAMERA)
}) {
    Text(stringResource(R.string.attach_photo))
}
~~~

Đây là **outline Compose**. Production code phải kiểm permission hiện tại trước khi request, giải thích rationale khi phù hợp, kiểm phần cứng/API availability và xử lý mọi kết quả; không gọi launcher từ background coroutine.

### 8.2. One-time permission và thu hồi

Android có thể cấp quyền one-time cho location/camera/microphone trong các trường hợp hỗ trợ. Nếu người dùng thu hồi, process có thể bị kết thúc; không giữ assumption permission trong memory. Khi app được mở lại, kiểm trạng thái mới và yêu cầu lại chỉ khi user thực hiện feature cần quyền.

### 8.3. Notification permission

Android 13/API33 trở lên có **POST_NOTIFICATIONS** runtime permission cho phần lớn notifications không thuộc diện miễn trừ. Quyền này **khác** với việc có thể start foreground service; foreground service vẫn cần notification theo quy tắc hệ thống, dù notification permission có thể bị từ chối và cách hiển thị khác. Tham khảo [Notification runtime permission](https://developer.android.com/develop/ui/compose/notifications/notification-permission).

### 8.4. Foreground service không phải cách giữ app chạy tùy ý

Foreground service dành cho công việc **đáng chú ý với người dùng, đang diễn ra và có thông báo rõ**; không phải workaround cho mọi background task. Android 14/API34 yêu cầu khai báo **service type** và permission tương ứng; một số type còn cần runtime prerequisites. Android mới cũng siết điều kiện start service từ background. Kiểm [Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types) và [Restrictions on starting foreground services from the background](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start).

### 8.5. Dùng system picker thay quyền rộng khi có thể

Nếu FieldNotes chỉ cần người dùng chọn một ảnh để đính kèm, ưu tiên **Android Photo Picker** hoặc document picker phù hợp thay vì yêu cầu quyền đọc toàn bộ media library. Capability contract nên biểu đạt **SelectedMediaAccess**; nó không nhất thiết có nghĩa app có quyền duyệt toàn bộ thư viện.

## 9. iOS: authorization theo từng framework

### 9.1. Location: When In Use và Always

Core Location phân biệt **When In Use** và **Always**. When In Use thường là lựa chọn nên ưu tiên vì ít xâm phạm riêng tư và tiêu thụ pin hơn; chỉ xin Always khi feature thật sự cần nhận một số event trong background/terminated theo các điều kiện Apple hỗ trợ. Cần khai báo purpose strings phù hợp trong Info.plist và yêu cầu khi app đang foreground.

**Always không phải “background mode tổng quát”**. Ngay cả với quyền Always, app vẫn phải dùng đúng Core Location service/background configuration; không được suy rằng app có thể chạy mọi code tùy ý. Apple giải thích trong [Requesting authorization to use location services](https://developer.apple.com/documentation/corelocation/requesting-authorization-to-use-location-services) và [Handling location updates in the background](https://developer.apple.com/documentation/corelocation/handling-location-updates-in-the-background).

### 9.2. Photos: picker có thể loại bỏ nhu cầu quyền rộng

Nếu user chỉ chọn ảnh/video, **PHPickerViewController/PhotosPicker** cho phép chọn tài nguyên mà app không cần xin quyền đọc toàn bộ thư viện theo mô hình picker riêng của hệ thống. Chỉ dùng PhotoKit authorization khi feature thật sự cần browse/edit library. Xem [Delivering an Enhanced Privacy Experience in your Photos app](https://developer.apple.com/documentation/photokit/delivering-an-enhanced-privacy-experience-in-your-photos-app).

### 9.3. Notifications: provisional không giống authorized đầy đủ

**UNAuthorizationStatus** có các trạng thái như notDetermined, denied, authorized, provisional và ephemeral trong các trường hợp hỗ trợ. Provisional cho phép gửi notification không gây gián đoạn trong Notification Center để user trải nghiệm trước; không được diễn giải là có đủ alert/sound/badge. Luôn đọc **getNotificationSettings** trước khi lên lịch. Apple hướng dẫn trong [Asking permission to use notifications](https://developer.apple.com/documentation/usernotifications/asking-permission-to-use-notifications).

### 9.4. Purpose strings là một phần của hợp đồng

Các khóa Info.plist như **NSLocationWhenInUseUsageDescription** và **NSLocationAlwaysAndWhenInUseUsageDescription** cần diễn đạt đúng feature đang yêu cầu. Không dùng một câu chung như **“App cần quyền để hoạt động”** nếu app chỉ cần location để gắn vị trí cho note. Nội dung prompt phải được dịch/review theo từng locale và không hứa một khả năng mà OS không bảo đảm.

### 9.5. Người dùng thay đổi quyền ngoài app

Khi app resume, refresh trạng thái authorization cần thiết. Ví dụ user tắt notification trong Settings, UI nên tiếp tục cho phép dùng offline notes, đồng thời giải thích reminder sẽ không xuất hiện cho đến khi user bật lại. Không tự mở Settings hoặc lặp permission prompt liên tục.

## 10. Thiết kế Permission/Capability contract

### 10.1. Kiểu dữ liệu thay boolean

~~~kotlin
enum class AuthorizationStatus {
    NOT_DETERMINED,
    GRANTED,
    LIMITED,
    DENIED_CAN_ASK,
    DENIED_NEEDS_SETTINGS,
    RESTRICTED,
    NOT_AVAILABLE,
    UNKNOWN
}

enum class Capability {
    PHOTO_SELECTION,
    PHOTO_LIBRARY_READ,
    CAMERA_CAPTURE,
    LOCATION_WHEN_IN_USE,
    LOCATION_ALWAYS,
    NOTIFICATIONS
}

enum class AccessScope {
    SELECTED_ITEMS,
    LIBRARY,
    FOREGROUND,
    BACKGROUND,
    TEMPORARY,
    NONE,
    PLATFORM_DEFINED
}

data class CapabilityStatus(
    val capability: Capability,
    val authorization: AuthorizationStatus,
    val scope: Set<AccessScope>,
    val accuracy: String? = null,
    val expiresAtEpochMillis: Long? = null,
    val reasonCode: String? = null
)
~~~

Đây là **common contract minh họa**. Trong code production, dùng typed enum cho accuracy/expiry reason thay String tự do; không phải mọi platform trả expiry timestamp. Giá trị **PLATFORM_DEFINED** báo rằng adapter không thể diễn đạt chính xác hơn, không được giả full access.

### 10.2. API contract có phân biệt request và current status

~~~kotlin
interface CapabilityGateway {
    suspend fun current(
        capability: Capability
    ): CapabilityStatus

    suspend fun requestFromUserAction(
        capability: Capability,
        context: PermissionRequestContext
    ): CapabilityStatus

    suspend fun openApplicationSettings(): SettingsLaunchResult
}

data class PermissionRequestContext(
    val feature: String,
    val explanationKey: String,
    val initiatedByVisibleUserAction: Boolean
)

enum class SettingsLaunchResult {
    OPENED,
    NOT_SUPPORTED,
    NOT_ALLOWED_IN_CURRENT_CONTEXT
}
~~~

Tên **requestFromUserAction** cố ý nhắc rằng request chỉ được thực hiện trong luồng UI phù hợp. Một background worker không nên tự gọi API này. Trong ứng dụng đa scene, adapter cần xác định đúng scene/Activity foreground để present prompt.

### 10.3. Kết quả của operation khác authorization

Ngay cả khi **CapabilityStatus=GRANTED**, operation vẫn có thể trả:

~~~kotlin
sealed interface CapabilityOperationResult<out T> {
    data class Success<T>(val value: T) : CapabilityOperationResult<T>
    data object PermissionRevoked : CapabilityOperationResult<Nothing>
    data object ResourceUnavailable : CapabilityOperationResult<Nothing>
    data object UserCancelled : CapabilityOperationResult<Nothing>
    data class Failed(val code: String) : CapabilityOperationResult<Nothing>
}
~~~

Ví dụ camera đang được app khác sử dụng, file picker user nhấn Cancel, hay vị trí không có fix trong thời gian timeout. Đừng ánh xạ tất cả thành **PermissionDenied**; điều đó sẽ khiến app hỏi quyền lại vô ích.

### 10.4. Mẫu ánh xạ native status

| Common status | Android ví dụ | iOS ví dụ |
|---|---|---|
| **NOT_DETERMINED** | Chưa hỏi dangerous permission | Authorization status chưa được quyết định. |
| **GRANTED** | Permission granted | Authorized trong phạm vi feature. |
| **LIMITED** | Chọn qua system picker, approximate/partial scope theo API | Photos limited library, provisional notifications hoặc reduced scope theo capability cụ thể. |
| **DENIED_CAN_ASK** | Từ chối nhưng flow cho phép request lại theo platform state | Chưa authorized; có thể prompt khi API cho phép và context phù hợp. |
| **DENIED_NEEDS_SETTINGS** | User đã từ chối/đã chọn không hỏi lại theo trạng thái request hiện tại | Authorization denied, phải mở Settings nếu muốn đổi. |
| **RESTRICTED** | Device/admin policy hoặc restriction tương ứng | Parental controls/restrictions hoặc system policy. |
| **NOT_AVAILABLE** | Không có phần cứng/API cần thiết | Feature/API không hỗ trợ trên OS/device. |

Đây là mapping minh họa, không phải bảng tương đương tuyệt đối. Ví dụ **iOS provisional notification** không tương đương Android notification granted; nên giữ native detail/notification delivery settings khi feature cần biết mức tương tác cụ thể.

### 10.5. Không gộp mọi quyền vào một lần “permission bundle”

Xin camera, photos, location, microphone và notifications cùng lúc ở màn hình onboarding làm user khó hiểu và từ chối cả nhóm. Xin từng capability khi user thực hiện feature, chỉ xin **phạm vi nhỏ nhất** đủ hoàn thành tác vụ.

## 11. Tác vụ nền: phân loại trước khi chọn scheduler

### 11.1. Năm nhóm công việc

| Nhóm | Đặc điểm | Cơ chế thường cân nhắc |
|---|---|---|
| **Foreground interactive** | User đang chờ, thấy tiến độ và có thể hủy | Coroutine/Task trong foreground; có cơ chế tiếp tục nếu user chuyển app và platform hỗ trợ. |
| **Deferrable persistent** | Có thể chạy muộn, cần sống qua restart/reboot | WorkManager Android; BGAppRefresh/BGProcessing hoặc scheduler phù hợp trên iOS. |
| **User-initiated long transfer** | User yêu cầu upload/download và cần tiến triển rõ | Android foreground service/type phù hợp hoặc API chuyển file; iOS background URLSession/continued processing theo OS/API. |
| **Periodic refresh** | Cập nhật nhẹ, không cần thời điểm chính xác | WorkManager periodic / BGAppRefreshTask. |
| **Event-driven native capability** | OS đánh thức theo event hợp lệ | Push, location, background URLSession hoặc framework native tương ứng. |

Không chọn **foreground service** chỉ vì muốn task “chạy chắc chắn”. Không chọn **periodic background task** cho một giao dịch thanh toán cần phản hồi ngay. Không dùng app lifecycle callback để làm scheduler.

### 11.2. Hợp đồng phải nói rõ “best effort”

Một request background nên mô tả:

- **workId/uniqueName**: định danh ổn định để quan sát/cancel/deduplicate.
- **constraints**: cần network, charging, unmetered network hoặc điều kiện phù hợp.
- **earliestStart**: thời điểm sớm nhất nếu platform hỗ trợ; không phải giờ bắt đầu cam kết.
- **priority/userInitiated**: mức quan trọng theo API platform, không tự vượt hạn chế OS.
- **expiration/cancellation**: cách worker nhận tín hiệu dừng và lưu checkpoint.
- **result**: completed, retryable, permanent failure, needs user action, cancelled hoặc expired.

### 11.3. “Background” không phải một thread có thể giữ sống mãi

Một thread/timer trong process không còn chạy khi process bị kill hoặc runtime bị suspend. Nếu công việc phải sống qua app restart, hãy lưu **work request và checkpoint bền vững**; scheduler chỉ là cơ chế xin cơ hội chạy lại.

## 12. Android background work

### 12.1. WorkManager cho công việc bền vững có thể trì hoãn

**WorkManager** phù hợp với công việc cần được lên lịch bền vững, có thể đợi constraint, retry và tiếp tục sau khi app/process hoặc thiết bị khởi động lại theo semantics của hệ thống. Ví dụ: upload note attachments, đồng bộ queue, dọn cache có điều kiện. Không dùng nó để hứa **“chạy chính xác mỗi 15 phút”** hoặc **“bắt đầu ngay lập tức”**.

~~~kotlin
val constraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.CONNECTED)
    .build()

val request = OneTimeWorkRequestBuilder<SyncNotesWorker>()
    .setConstraints(constraints)
    .setBackoffCriteria(
        BackoffPolicy.EXPONENTIAL,
        30,
        TimeUnit.SECONDS
    )
    .build()

WorkManager.getInstance(context).enqueueUniqueWork(
    "notes-sync-user-42",
    ExistingWorkPolicy.KEEP,
    request
)
~~~

Snippet cần AndroidX WorkManager dependencies, Worker implementation, imports và policy phù hợp. **KEEP** là một lựa chọn khi muốn giữ work đang tồn tại cùng unique name; nếu cần thay thế/append phải chọn policy theo semantics, không sao chép mặc định. WorkManager quản lý schedule, nhưng **server idempotency và database queue** vẫn cần thiết.

### 12.2. WorkRequest, constraints và retry

WorkRequest có thể là one-time hoặc periodic; có thể khai báo network/charging/storage constraints, initial delay và backoff. **Result.retry()** yêu cầu hệ thống thử lại theo policy, không phải retry ngay tức thì. Nếu lỗi không thể khắc phục như account revoked hoặc invalid payload, trả failure/permanent state để chờ user action hoặc sửa dữ liệu, không retry vô hạn.

Android mô tả các đặc điểm này trong [Getting started with WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started), [Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work) và [Managing work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).

### 12.3. Unique work giúp tránh enqueue trùng, nhưng không bảo đảm server side exactly-once

Unique work ngăn tạo nhiều request đang active với cùng unique name theo policy của WorkManager. Nó **không thay idempotency ở backend**: request có thể đã tới server nhưng client bị kill trước khi nhận response; lần chạy sau cần gửi lại cùng operation ID để server không tạo dữ liệu trùng.

### 12.4. Foreground service cho công việc người dùng nhận biết

Foreground service thích hợp khi app đang thực hiện công việc đáng chú ý và người dùng cần biết nó vẫn diễn ra, ví dụ một tác vụ upload lớn do user chủ động bắt đầu nếu chính sách OS/API cho phép. Service phải có **notification phù hợp**, khai báo type/permission đúng, tuân giới hạn khởi chạy và kết thúc khi công việc xong.

Android 14/API34 yêu cầu khai báo foreground service type và permission tương ứng; Android mới tiếp tục bổ sung giới hạn. Kiểm phiên bản target SDK và loại service thực tế, không copy một manifest chung cho mọi task.

Ví dụ, tài liệu Android hiện có giới hạn với app target Android 15/API35 trở lên khi khởi chạy **dataSync foreground service từ BOOT_COMPLETED receiver**. Đây là lý do cần kiểm **target SDK + OS version + service type + entry point**, không chỉ kiểm service có chạy trên một máy dev hay không.

### 12.5. Expedited work khác foreground service

**Expedited WorkManager** dành cho việc quan trọng do user khởi tạo và ngắn, hệ thống vẫn áp quota. Nó không đồng nghĩa foreground service luôn chạy, cũng không cho phép chạy không giới hạn. Nếu tác vụ dài và cần thông báo liên tục, đánh giá foreground service/API transfer chuyên biệt.

### 12.6. Không dùng periodic work cho deadline cứng

Periodic WorkManager là best effort và có flex interval/constraints. Nếu sản phẩm cần một thời điểm chính xác để đánh thức user, đó có thể là **AlarmManager/exact alarm** với điều kiện quyền/chính sách riêng, hoặc server notification; không thay bằng periodic worker rồi hứa đúng giờ.

## 13. iOS background execution

### 13.1. BGAppRefreshTask

**BGAppRefreshTask** dành cho refresh ngắn để cập nhật dữ liệu/chuẩn bị UI. Hệ thống quyết định thời điểm; app không được giả rằng request sẽ chạy đúng giờ đã chọn. Công việc cần thiết phải được lưu trước, có thể không chạy trong lần thiết bị đang ở trạng thái mong muốn.

### 13.2. BGProcessingTask

**BGProcessingTask** dành cho xử lý lâu hơn như bảo trì database hoặc xử lý dữ liệu. Request có thể khai báo yêu cầu network/external power khi phù hợp, nhưng hệ thống vẫn có thể ngắt task. Phải thiết lập **expiration handler**, dừng công việc gọn và lưu checkpoint; thiếu expiration handling có thể khiến task bị đánh dấu thất bại.

Tham khảo [Using background tasks to update your app](https://developer.apple.com/documentation/uikit/using-background-tasks-to-update-your-app), [BGProcessingTask](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtask) và [expirationHandler](https://developer.apple.com/documentation/backgroundtasks/bgtask/expirationhandler).

### 13.3. BGTaskScheduler cần registration và identifiers hợp lệ

App đăng ký task identifiers/launch handlers, cấu hình capabilities/background modes phù hợp, sau đó schedule requests. Việc request được nhận không đảm bảo một thời điểm thực thi cụ thể. Kiểm tra task expiration, cancellation và gọi **setTaskCompleted(success:)** theo kết quả thực tế.

### 13.4. Background URLSession cho transfer do hệ thống quản lý

Với upload/download cần tiếp tục khi app không còn active, **background URLSession** có thể phù hợp hơn tự giữ socket trong process. Hệ thống quản lý transfer và có thể relaunch app để xử lý completion events theo configuration. Cần dùng file-backed upload khi API yêu cầu, lưu session/task mapping bền vững, xử lý relaunch và kiểm tra server idempotency.

Đừng đồng nhất background URLSession với **BGProcessingTask**: một cái là transfer API do hệ thống quản lý, cái kia là cơ hội chạy xử lý nền do scheduler cấp.

### 13.5. BGContinuedProcessingTask và phiên bản hệ điều hành

Các phiên bản iOS mới có thêm cơ chế continued processing cho một số công việc **bắt đầu từ foreground và có thể tiếp tục khi người dùng đưa app xuống background**, với API/capability/điều kiện riêng. Chỉ dùng khi deployment target và task phù hợp; không xem nó là quyền chạy nền tùy ý hoặc thay mọi background mode cũ. Kiểm tài liệu [Background Tasks](https://developer.apple.com/documentation/backgroundtasks) theo SDK/Xcode thực tế.

### 13.6. iOS có thể suspend app sau khi chuyển background

Khi app vào background, UIKit cho cơ hội hoàn tất một số việc cần thiết rồi app có thể bị suspend. Không chạy vòng lặp sync liên tục trong app lifecycle callback. Nếu cần tiếp tục một transfer hợp lệ, chọn API được thiết kế cho loại transfer đó; nếu cần refresh có thể trì hoãn, schedule background task và chấp nhận best effort.

## 14. So sánh scheduler Android/iOS theo semantics

| Nhu cầu | Android | iOS | Hợp đồng chung nên hứa |
|---|---|---|---|
| Sync queue có thể trì hoãn | WorkManager | BGAppRefresh/BGProcessing theo nhu cầu, có thể phối hợp transfer API | Đã lưu yêu cầu bền vững; chạy khi OS cho cơ hội. |
| User-initiated upload dài | Foreground service phù hợp hoặc API transfer | Background URLSession/continued processing nếu hỗ trợ | Transfer có ID/progress/cancel/resume semantics theo adapter. |
| Periodic maintenance | Periodic WorkManager | BGAppRefresh/BGProcessing scheduling | Best effort; không cam kết chu kỳ chính xác. |
| Công việc cần network | WorkManager constraint | BGProcessingTaskRequest/network request constraints; transfer API | Trả queued/waiting constraint, không giả đã chạy. |
| Công việc cần pin/thiết bị idle | WorkManager constraints | BGProcessing requiresExternalPower/idle policy | Có thể chờ điều kiện; cho phép trì hoãn. |
| Người dùng thu hồi permission | Re-check runtime permission | Re-check authorization state | Trả NeedsUserAction/PermissionRevoked, không retry mù. |

### 14.1. Không thể tạo một API hứa thời gian chạy như nhau

Android WorkManager và iOS BGTaskScheduler có mô hình scheduling khác nhau. Một abstraction có thể **chuẩn hóa trạng thái yêu cầu, điều kiện, progress, cancellation và result**, nhưng không nên hứa **đã chạy sau X phút trên cả hai**. Nếu product có SLA cần thời điểm cụ thể, cần thiết kế lại use case hoặc dùng một cơ chế khác phù hợp, không giấu khác biệt dưới interface.

### 14.2. Không gom mọi việc vào một “background service”

Một queue có thể chứa:

- **Upload file**: transfer API/native service.
- **Refresh metadata**: deferrable scheduler.
- **Compress thumbnails**: processing task khi điều kiện phù hợp.
- **Hiện nhắc nhở**: local notification, cần notification settings/authorization.
- **Location monitoring**: Core Location/Android location APIs với quyền và background mode riêng.

Phân loại theo semantics và policy, không chỉ theo việc user đã đóng màn hình hay chưa.

## 15. Hợp đồng BackgroundWork dùng chung

### 15.1. Request thể hiện công việc, không thể hiện class native

~~~kotlin
data class BackgroundWorkRequest(
    val workId: String,
    val accountScope: String,
    val operationId: String,
    val kind: WorkKind,
    val constraints: WorkConstraints,
    val retryPolicy: RetryPolicy,
    val userInitiated: Boolean,
    val payloadReference: String
)

enum class WorkKind {
    SYNC_QUEUE,
    UPLOAD_ATTACHMENT,
    REFRESH_METADATA,
    MAINTENANCE
}

data class WorkConstraints(
    val requiresNetwork: Boolean,
    val requiresUnmeteredNetwork: Boolean = false,
    val requiresExternalPower: Boolean = false
)

data class RetryPolicy(
    val maxAttempts: Int,
    val initialBackoffMillis: Long,
    val maxBackoffMillis: Long
)
~~~

Đây là **common model minh họa**. Một platform có thể không hỗ trợ từng constraint hoặc chỉ hỗ trợ theo nghĩa gần đúng; adapter phải trả **unsupported/relaxed-with-reason** hoặc từ chối request. Không âm thầm bỏ constraint quan trọng.

### 15.2. Kết quả enqueue khác kết quả execution

~~~kotlin
sealed interface EnqueueResult {
    data class Accepted(val workId: String) : EnqueueResult
    data class AlreadyScheduled(val workId: String) : EnqueueResult
    data class Rejected(val reason: String) : EnqueueResult
    data object Unsupported : EnqueueResult
}

enum class WorkState {
    QUEUED,
    WAITING_FOR_CONSTRAINT,
    RUNNING,
    RETRY_SCHEDULED,
    NEEDS_USER_ACTION,
    COMPLETED,
    CANCELLED,
    EXPIRED,
    FAILED_PERMANENTLY
}
~~~

**Accepted** chỉ có nghĩa request đã được lưu/đưa cho scheduler theo semantics của adapter; không phải task đang chạy. **COMPLETED** chỉ được trả khi kết quả nghiệp vụ được commit/confirm, không chỉ vì worker callback kết thúc.

### 15.3. API tối thiểu

~~~kotlin
interface BackgroundWorkGateway {
    suspend fun enqueue(
        request: BackgroundWorkRequest
    ): EnqueueResult

    suspend fun cancel(workId: String): CancelResult

    fun observe(workId: String): Flow<WorkSnapshot>
}

data class WorkSnapshot(
    val workId: String,
    val state: WorkState,
    val attempt: Int,
    val progress: Float?,
    val lastErrorCode: String?
)
~~~

Production API cần giới hạn **progress range**, error taxonomy, event retention, concurrency policy và behavior khi observer đăng ký sau khi task đã xong. Không để một observer là nguồn dữ liệu duy nhất của trạng thái; snapshot phải có thể tái dựng từ durable store.

## 16. Queue bền vững, checkpoint và idempotency

### 16.1. Scheduler không phải nơi duy nhất lưu công việc

FieldNotes cần một **outbox/operation queue** trong database:

| Trường | Ý nghĩa |
|---|---|
| **operationId** | ID ổn định, duy nhất cho một hành động nghiệp vụ. |
| **accountId** | Chủ sở hữu operation, không lấy từ user hiện đang login một cách tùy tiện. |
| **payloadRef** | Tham chiếu tới note/file đã lưu bền vững. |
| **state** | Pending, leased, acknowledged, retryable, blocked hoặc failed. |
| **attemptCount** | Số lần worker đã thử. |
| **nextAttemptAt** | Thời điểm sớm nhất có thể thử lại, không phải cam kết scheduler. |
| **leaseOwner/leaseUntil** | Worker đang giữ quyền xử lý và thời hạn lease. |
| **idempotencyKey** | Khóa ổn định gửi server để chống duplicate effects. |
| **lastErrorCode** | Mã lỗi có cấu trúc, không lưu localized message làm state. |

Khi user nhấn Save offline, app **commit note và operation vào database trong một transaction**. Sau đó mới enqueue scheduler request. Nếu enqueue thất bại, operation vẫn còn trong outbox và có thể được schedule lại khi app mở.

### 16.2. State machine cho operation

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> LEASED: worker claims row
    LEASED --> ACKNOWLEDGED: server confirms operationId
    LEASED --> RETRYABLE: timeout / transient failure
    RETRYABLE --> PENDING: nextAttemptAt reached
    LEASED --> BLOCKED: permission / account action needed
    BLOCKED --> PENDING: user resolves requirement
    LEASED --> FAILED: permanent validation error
    LEASED --> PENDING: lease expires after process death
    PENDING --> CANCELLED: user cancels before execution
    ACKNOWLEDGED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

Tên trạng thái có thể khác trong implementation; điểm quan trọng là **process chết không làm operation biến mất**, lease hết hạn có thể được phục hồi, và ACK chỉ xuất hiện sau khi server xác nhận.

### 16.3. At-least-once delivery và server idempotency

Không thể dựa vào callback client để đảm bảo exactly-once network execution. Ví dụ:

1. Client gửi operation **OP-102**.
2. Server ghi nhận và tạo kết quả.
3. Response bị mất hoặc app bị kill trước khi cập nhật local row.
4. Worker chạy lại và gửi OP-102 lần nữa.

Server cần **idempotency key** hoặc API upsert/versioning để lần gửi lại trả cùng kết quả mà không tạo tác dụng phụ thứ hai. Client cần giữ cùng key qua mọi retry; không tạo key mới mỗi lần thử.

### 16.4. Lease và concurrency

Nếu hai worker cùng claim một row, có thể upload hai lần song song. Dùng transaction/compare-and-set để chỉ một worker nhận lease còn hiệu lực. Lease có timeout để phục hồi sau process death; server idempotency vẫn là lớp bảo vệ cuối cùng. Không khóa một database row vô hạn khi worker bị hệ thống kết thúc.

### 16.5. Checkpoint cho upload/download

Một file lớn cần checkpoint như **bytes/chunks completed, remote upload session ID, file fingerprint, checksum và operation ID**. Khi worker bị expiration/cancel, đóng file/network handles, lưu tiến độ hợp lệ và có thể resume. Không coi progress 80% là commit 80% nếu server chưa xác nhận phần tương ứng.

## 17. Retry, backoff, cancellation và lỗi có thể phục hồi

### 17.1. Phân loại lỗi trước khi retry

| Lỗi | Hành động gợi ý |
|---|---|
| Network timeout, DNS tạm thời, 5xx có thể retry | Backoff + jitter, giữ cùng idempotency key. |
| Network unavailable | Chờ network constraint/scheduler; không polling liên tục. |
| Permission revoked | **NeedsUserAction**; chờ user mở feature và cấp quyền nếu muốn. |
| Account expired/logout | **NeedsUserAction** hoặc cancel theo policy; không lấy credential của user khác. |
| Validation 4xx không thể sửa tự động | Permanent failure, hiển thị lỗi khi app foreground. |
| File đã bị user xóa | Resolve conflict hoặc báo permanent error; không retry cùng payload vô hạn. |
| Task expired/cancelled by OS | Checkpoint, đưa về retryable nếu operation còn hợp lệ. |

### 17.2. Exponential backoff có giới hạn và jitter

Một policy minh họa:

\[
t_n = \min(t_{\max}, t_0 \times 2^n) + J_n
\]

Trong đó **t0** là khoảng chờ đầu, **tmax** là trần, **Jn** là jitter ngẫu nhiên trong biên đã chọn. Đây là cách tránh hàng nghìn client retry cùng một thời điểm. Platform scheduler có backoff riêng; không nên giả nó khớp chính xác công thức app tự tính. Dùng **nextAttemptAt** trong outbox khi cần điều phối business retries.

### 17.3. Cancellation là yêu cầu hợp tác

User bấm Cancel có thể:

- Ngăn công việc chưa bắt đầu.
- Gửi tín hiệu cho worker đang chạy để dừng an toàn.
- Hủy network task nếu API hỗ trợ.
- Giữ hoặc xóa partial file theo policy.

Không phải mọi native worker đều dừng tức thời. Hợp đồng nên trả **cancel requested** và trạng thái cuối khi worker thực sự dừng; UI không được nói “đã hủy hoàn toàn” nếu server đã commit.

### 17.4. Expiration handler phải ngắn và an toàn

Khi iOS background task hết thời gian hoặc Android worker bị stop, dừng công việc càng sớm càng tốt, lưu checkpoint transaction-safe và giải phóng tài nguyên. Không bắt đầu một tác vụ mới trong expiration handler để cố kéo dài runtime.

### 17.5. Không retry lỗi quyền

Nếu permission bị thu hồi, scheduler chạy lại 100 lần cũng không thể tự làm user cấp quyền. Chuyển state sang **BLOCKED/NEEDS_USER_ACTION**, cho UI hiển thị fallback khi user trở lại.

## 18. Bảo vệ account, quyền riêng tư và dữ liệu

### 18.1. Mỗi job phải gắn account scope

Không để worker lấy **currentUser** toàn cục lúc chạy rồi dùng credential đó cho payload được tạo bởi user trước. Request cần **accountId/session generation** và chỉ được thực thi khi credential phù hợp. Logout có thể:

- Hủy work chưa chạy theo policy.
- Dừng/cancel work đang chạy có thể hủy.
- Giữ outbox mã hóa nhưng đánh dấu cần đăng nhập lại, nếu sản phẩm hỗ trợ resume sau login đúng owner.
- Không chuyển dữ liệu user A sang user B.

### 18.2. Quyền bị thu hồi khi task nền đang chạy

Worker phải bắt lỗi authorization từ OS/API và chuyển state phù hợp. Không dựa trên trạng thái quyền cache từ lúc user bấm Start. Với location/camera/microphone, phải dừng thu thập nếu permission không còn hợp lệ.

### 18.3. Background notification không thay consent

Việc app có background task không tự cho phép gửi notification. Android 13+ có POST_NOTIFICATIONS; iOS có authorization/provisional settings. Notification cũng có thể chứa dữ liệu riêng tư trên lock screen; chỉ đưa nội dung cần thiết và tôn trọng privacy settings.

### 18.4. Giới hạn dữ liệu lưu trong queue

Ưu tiên **payloadRef** tới database/file đã bảo vệ, không nhét toàn bộ note body hoặc token nhạy cảm vào WorkManager input/Data, UserDefaults hay log. Bảo đảm file tạm có encryption/access control phù hợp và được dọn theo lifecycle.

### 18.5. Audit log không được chứa secret

Log **workId, operationId đã pseudonymize, state transition, platform error code và timestamp**; không log raw access token, private note, location trail hoặc ảnh. Có retention policy và redaction khi export diagnostics.

## 19. Ví dụ KMP: common contract và native actuals

### 19.1. commonMain chỉ chứa contract

~~~kotlin
// commonMain
interface PermissionGateway {
    suspend fun status(capability: Capability): CapabilityStatus
}

interface WorkScheduler {
    suspend fun enqueue(request: BackgroundWorkRequest): EnqueueResult
    suspend fun cancel(workId: String): CancelResult
}

data class SyncOperation(
    val operationId: String,
    val accountId: String,
    val payloadReference: String
)
~~~

Common code không import **android.content.Context**, **Activity**, **UIApplication**, **BGTaskScheduler** hoặc **WorkManager**. Nó điều phối use case và persistence.

### 19.2. Android actual

Adapter Android triển khai **PermissionGateway** bằng AndroidX permission contracts/ContextCompat, **WorkScheduler** bằng WorkManager unique work, constraints, Worker và WorkInfo observation. Nếu task là user-initiated long-running foreground task, adapter có thể chọn foreground service type phù hợp thay vì giả tất cả request là WorkManager.

### 19.3. iOS actual

Adapter iOS triển khai permission qua **CoreLocation/Photos/UNUserNotificationCenter** và background scheduling qua **BGTaskScheduler/URLSession** phù hợp từng WorkKind. Nó giữ task identifiers, registration, expiration handlers và session mapping trong native layer.

### 19.4. expect/actual không tự tạo ra scheduler chung

~~~kotlin
// commonMain
expect fun createPlatformWorkScheduler(): WorkScheduler

// androidMain
actual fun createPlatformWorkScheduler(): WorkScheduler =
    AndroidWorkScheduler()

// iosMain
actual fun createPlatformWorkScheduler(): WorkScheduler =
    IosWorkScheduler()
~~~

Đây là **pseudocode KMP**, còn thiếu constructor/dependency injection, native context, worker registry và iOS scheduler registration. Thực tế có thể dùng dependency injection để cung cấp adapter thay vì expect/actual factory. Điểm quan trọng: **common interface là contract**, còn execution semantics nằm ở native implementation.

## 20. Flutter: chia sẻ use case nhưng không giả lập native scheduler

### 20.1. Isolate khác với persistent background work

Dart **Isolate** giúp chạy tính toán không chặn UI và có heap riêng. Isolate không tự làm công việc tồn tại qua process kill/reboot. Nếu cần persistent work, Flutter có thể tích hợp plugin dựa trên **WorkManager** ở Android hoặc cơ chế iOS tương ứng; phải kiểm tra plugin hỗ trợ task/permission cụ thể trên từng OS.

### 20.2. AppLifecycleState không cấp thêm runtime

Một WidgetsBindingObserver có thể tạm dừng animation/polling khi app vào background và refresh UI khi resumed. Nó không phải API để giữ Dart event loop chạy mãi. Đừng đặt **while(true)** hoặc Timer liên tục trong lifecycle observer để thay scheduler.

### 20.3. Background isolate và plugin registration

Một số plugin cần được khởi tạo/đăng ký trong isolate chạy nền theo hướng dẫn riêng. Không phải mọi plugin đều an toàn khi gọi từ isolate khác. Kiểm tra **plugin registration, native callback dispatcher, thread/isolate safety, iOS background support** và test cả khi app process được khởi chạy lại.

### 20.4. Lớp abstraction nên nằm trên plugin

Flutter UI gọi một **Dart WorkGateway**; gateway lưu operation trong database, rồi dùng plugin/native scheduler. Common use case không nên phụ thuộc vào class của một plugin cụ thể nếu cần thay plugin, nhưng **native behavior và giới hạn plugin vẫn phải được ghi trong adapter capability report**.

## 21. React Native: AppState và Headless JS không thay iOS background APIs

### 21.1. AppState để phản ứng với UI state

React Native **AppState** có active/background và trạng thái chuyển tiếp trên iOS như inactive. Dùng nó để pause foreground polling, refresh data khi active hoặc điều chỉnh UI. Không suy rằng **AppState.background** có nghĩa JS task vẫn được chạy liên tục.

### 21.2. Headless JS

Headless JS cho phép chạy task JavaScript nền trên **Android** qua native integration, không thao tác UI. Task phải hoàn thành Promise và xử lý timeout/lifecycle theo framework/native host. Tài liệu [Headless JS](https://reactnative.dev/docs/headless-js-android.html) ghi rõ đây là tài liệu Android; iOS cần native background APIs và bridge/module tương ứng.

### 21.3. Đừng che sự khác nhau bằng tên hàm giống nhau

Một thư viện cross-platform có thể cung cấp hàm **scheduleTask()** trên cả hai OS, nhưng implementation Android có thể dùng WorkManager trong khi iOS dùng BGTaskScheduler. Ghi rõ:

- Có persistence qua reboot/app restart không?
- Có background execution thật trên iOS hay chỉ refresh khi foreground?
- Có giới hạn thời lượng, network/charging constraints hay task expiration không?
- Có hỗ trợ transfer tiếp tục khi app terminated không?
- Có yêu cầu capability, entitlement, Info.plist, manifest hoặc user permission không?

Nếu plugin không hỗ trợ một khả năng, trả **Unsupported** hoặc **BestEffortOnly** thay vì im lặng fallback sang foreground-only.

## 22. Khi nào chia sẻ, khi nào giữ native?

| Thành phần | Có thể chia sẻ? | Lý do |
|---|---|---|
| **Domain rules, sync state, retry policy** | Thường có | Không phụ thuộc OS nếu model đúng. |
| **Outbox schema/idempotency key** | Có | Cần semantics nhất quán trên hai nền tảng. |
| **Permission state model** | Có, với native detail | Common model phải giữ scope/limited/revocation. |
| **Permission prompt presentation** | Thường native | System UI, rationale timing và capability khác nhau. |
| **Lifecycle contract** | Có, không 1:1 | Dùng trạng thái tương tác chung nhưng giữ scene/process detail. |
| **Background work contract** | Có | Request/result/state/constraints là semantics chung. |
| **Scheduler implementation** | Thường native adapter | WorkManager/BGTaskScheduler/URLSession khác nhau. |
| **Long-running transfer** | Một phần | Common upload protocol, native transfer/session management. |
| **System picker/camera/location** | Native integration | UI/authorization/API/OS restrictions khác nhau. |
| **UI notifications/settings** | Một phần | Content/intent có thể dùng chung, channel/category và auth native. |

### 22.1. Đừng dùng abstraction để giấu capability gap

Nếu Android hỗ trợ một loại task user-initiated qua foreground service còn iOS candidate chỉ có refresh task best effort, product phải biết đây là **khác biệt khả năng**. Có thể thiết kế UX khác nhau nhưng minh bạch; không tuyên bố cả hai đều “upload continues after force quit” nếu không có API/bằng chứng cho điều đó.

### 22.2. Đừng duplicate business logic trong native adapters

Adapter nên lo **registration, permission checks, OS constraints, mapping status, cancellation callbacks**. Business rules như **thứ tự đồng bộ, conflict resolution, retryable HTTP codes, ownership** nên nằm ở common use case/server contract để hai platform không phát triển lệch nhau.

### 22.3. Kiểm thử contract trên từng platform

Viết contract tests chung cho **same request semantics, same idempotency behavior, same terminal states**; sau đó có platform tests riêng cho **Activity/process kill, UIScene suspension, permission prompts, WorkManager/BGTaskScheduler/URLSession**. Một unit test commonMain PASS không chứng minh native adapter đã đăng ký background task đúng.

## 23. FieldNotes fixture: đồng bộ ghi chú offline qua lớp trừu tượng

Các mục **23–30** dùng một tình huống tổng hợp xuyên suốt. Không cộng số liệu với bài học khác hoặc tự coi đây là kết quả production. Mục tiêu là xem **cùng một use case** được triển khai qua native adapters mà vẫn giữ đúng owner, quyền và kết quả.

### 23.1. Dữ kiện fixture

FieldNotes có hai client **Android A** và **iOS I**, hỗ trợ ghi chú offline. Một user **U-42** tạo ba thay đổi khi không có network:

| Operation | Note | Thao tác | Payload size | Idempotency key |
|---|---|---|---:|---|
| **OP-101** | N-101 | Create note | 2 KB | **U-42:OP-101** |
| **OP-102** | N-102 | Update title/body | 3 KB | **U-42:OP-102** |
| **OP-103** | N-103 | Attach image | 8 MB | **U-42:OP-103** |

Tất cả operation được ghi vào local outbox với **state=PENDING**, owner **U-42**, attempt **0**. User đã cấp quyền lưu trữ cục bộ; network chưa có. Không cần location hoặc microphone để đồng bộ ghi chú.

### 23.2. Trạng thái quyền ban đầu

| Capability | Android A | iOS I | Hành vi |
|---|---|---|---|
| **Photo selection** | Có thể dùng system picker | PHPicker/PhotosPicker | User chọn ảnh cụ thể. |
| **Full photo library** | Chưa cấp | Limited/Not requested | Không cần nếu chỉ đính kèm ảnh được chọn. |
| **Notifications** | POST_NOTIFICATIONS denied | UNAuthorizationStatus.denied | Sync vẫn chạy; hiển thị trạng thái trong app. |
| **Location** | Not requested | Not determined | Không dùng trong use case này. |
| **Network** | Unavailable | Unavailable | Queue chờ, không retry vòng lặp. |

### 23.3. Khi network trở lại

Android adapter enqueue unique work **notes-sync-U-42** với network constraint; iOS adapter lưu request phù hợp, schedule refresh/processing hoặc background transfer tùy từng operation. Scheduler có thể chạy ở thời điểm khác nhau. Common use case claim operations theo thứ tự dependency, upload file và gửi metadata theo protocol server.

### 23.4. OP-102 có response bị mất

Server đã ghi OP-102, nhưng client mất response trước khi cập nhật local outbox. Worker lần sau gửi lại **cùng key U-42:OP-102**. Server trả kết quả đã tồn tại; không tạo note revision thứ hai. Local row chuyển **ACKNOWLEDGED** khi client xác nhận được server result.

### 23.5. OP-103 bị thiếu quyền hoặc file không còn

Nếu file reference không còn truy cập được, operation chuyển **NEEDS_USER_ACTION** hoặc **FAILED_PERMANENTLY** theo nguyên nhân. Không retry vô hạn. Nếu ảnh được chọn qua picker và app có quyền đọc URI/file tạm theo thời hạn, phải copy dữ liệu cần thiết vào app-controlled storage an toàn theo API/lifetime; không giả URI luôn tồn tại.

### 23.6. User logout giữa lúc worker chạy

Nếu U-42 logout, worker không được lấy session token của user tiếp theo **U-77** để gửi các payload U-42. Cancel hoặc pause theo policy; gắn account scope vào operation và xác minh trước network call. Khi U-77 login, chỉ thấy queue của U-77. Không được chuyển OP-101/102/103 sang owner khác.

## 24. Sequence diagram cho enqueue và execution

~~~mermaid
sequenceDiagram
    actor User
    participant UI
    participant Domain
    participant DB as Outbox DB
    participant Scheduler as Native scheduler adapter
    participant Worker as Platform worker
    participant API as Sync API
    User->>UI: Save note while offline
    UI->>Domain: create operation
    Domain->>DB: transaction: note + outbox row
    DB-->>Domain: committed OP-101
    Domain->>Scheduler: enqueue durable sync request
    Scheduler-->>Domain: Accepted(workId)
    Note over Scheduler,Worker: OS decides when execution can start
    Scheduler->>Worker: run when constraints allow
    Worker->>DB: claim pending operation
    DB-->>Worker: owner U-42, OP-101, idempotency key
    Worker->>API: submit operation
    API-->>Worker: acknowledged result
    Worker->>DB: mark ACKNOWLEDGED
    Worker-->>UI: observable state update when UI is active
~~~

### 24.1. Không bắt UI phải còn sống để nhận kết quả

Worker ghi kết quả vào persistent store; UI observe store khi foreground trở lại. Nếu chỉ phát event qua in-memory stream, event có thể mất khi app process chết. Database là nguồn trạng thái có thể phục hồi.

### 24.2. Không bắt scheduler phải giữ thứ tự nghiệp vụ

Scheduler có thể chạy nhiều workers hoặc retry theo điều kiện riêng. Nếu OP-102 phụ thuộc OP-101, common queue/server phải kiểm dependency/versioning; không giả thứ tự enqueue đồng nghĩa thứ tự server commit.

## 25. Kết quả fixture và phép tính độc lập

### 25.1. Run giả định

| Platform | Operation | Số HTTP requests | Server effects | Local final state |
|---|---|---:|---:|---|
| **Android A** | OP-101 | 1 | 1 | ACKNOWLEDGED |
| **Android A** | OP-102 | 2 | 1 | ACKNOWLEDGED; response lần đầu mất |
| **Android A** | OP-103 | 1 | 1 | ACKNOWLEDGED |
| **iOS I** | OP-101 | 1 | 1 | ACKNOWLEDGED |
| **iOS I** | OP-102 | 2 | 1 | ACKNOWLEDGED; retry cùng idempotency key |
| **iOS I** | OP-103 | 1 | 1 | ACKNOWLEDGED sau background transfer completion |

Đây là **synthetic run**, không phải benchmark hoặc cam kết WorkManager/BGTaskScheduler sẽ thực hiện cùng số lần/time trên mọi thiết bị. Trong fixture, mỗi platform gửi **4 HTTP requests** cho ba operations; server chỉ áp dụng **3 unique business effects**. Request thứ hai của OP-102 là replay idempotent, không tạo effect thứ hai.

### 25.2. Tính duplicate protection

\[
\text{HTTP requests per platform}=1+2+1=4
\]

\[
\text{Unique business effects per platform}=3
\]

Số request dư do retry là **1/4 =25%** tổng requests, nhưng số effect trùng được server ngăn là **0**. Không được gọi **4 requests =4 notes**.

### 25.3. Permission denial không được chặn chức năng không liên quan

Notifications bị từ chối trên cả Android/iOS, nhưng **sync vẫn hoàn thành**. UI có thể hiển thị **“Đã đồng bộ”** khi app foreground; không cần hỏi notification permission để lưu/sync note. Location chưa được yêu cầu vì use case không cần location. Photo picker chỉ cung cấp ảnh được user chọn; app không cần full library access trong fixture.

### 25.4. Tác vụ nền được accepted không đồng nghĩa đã executed

Nếu iOS scheduler nhận BGAppRefresh request nhưng chưa chạy, trạng thái là **QUEUED/WAITING**, không phải RUNNING hoặc COMPLETED. Khi app foreground trở lại, có thể sync queue ngay trong foreground theo policy; không cần đợi scheduler. Android WorkManager cũng có thể chờ network constraint hoặc system scheduling.

### 25.5. Bảng lifecycle event giả định

| Event | Hành động chung | Điều không được giả định |
|---|---|---|
| UI background | Lưu draft/queue và dừng UI-only work | Worker sẽ tiếp tục vô hạn. |
| Process killed | Restore DB/checkpoints khi lần sau chạy | onDestroy đã chạy và lưu hết. |
| Permission revoked | Cập nhật capability, dừng operation phụ thuộc quyền | Cached permission vẫn hợp lệ. |
| Network returns | Scheduler/foreground path có thể xử lý queue | Callback đến ngay lập tức. |
| User logout | Cancel/pause jobs theo owner scope | Worker có thể dùng current session mới. |
| App relaunch | Rebuild UI từ durable state | In-memory stream còn nguyên. |

## 26. Cách test lifecycle và permission trên hai nền tảng

### 26.1. Android test matrix

- **Activity recreation**: xoay màn hình, multi-window hoặc thay đổi cấu hình; kiểm draft và observer không đăng ký trùng.
- **Process death**: background app, kill process theo test environment rồi mở lại; kiểm outbox và WorkManager state.
- **Doze/network constraint**: network unavailable/metered/available; kiểm work waiting và không spin retry.
- **Permission**: grant, deny, deny again, revoke trong Settings, one-time permission hết hạn; kiểm trạng thái trước operation.
- **Foreground service**: test đúng type/permission/notification/target SDK; không start từ context bị cấm.
- **Account switch**: logout A khi worker đang chạy, login B và trả callback A trễ; kiểm không leak data.

### 26.2. iOS test matrix

- **Scene lifecycle**: hai scenes có trạng thái khác nhau; không dừng task của scene active khi scene kia background.
- **Suspension/termination**: app background rồi bị terminate; kiểm persistence và task registration khi relaunch.
- **BGTaskScheduler**: dùng development testing hooks/debugger để kích hoạt/expire task; không chờ scheduler tự chạy trong một thời điểm cố định.
- **Background URLSession**: app relaunch sau transfer; kiểm session/task mapping, file cleanup và idempotency.
- **Permission**: When In Use/Always/limited/denied/provisional; đổi trong Settings rồi resume.
- **Privacy**: picker chỉ trả selected items, không giả full Photos access.

### 26.3. Cross-platform test matrix

| Layer | Test |
|---|---|
| Common domain | Queue transitions, retry classification, idempotency key stability, account ownership. |
| Permission contract | Mapping native states, limited/revoked/unknown, fallback behavior. |
| Android adapter | WorkManager constraints/unique work, FGS type, process recreation, Activity Result. |
| iOS adapter | BGTask registration/expiration, URLSession relaunch, scene transitions, authorization. |
| Framework plugin | Background isolate/Headless JS callback registration, plugin availability and error propagation. |
| End-to-end | Save offline, network restore, duplicate request, logout mid-task, permission revoke. |

### 26.4. Không test lifecycle bằng sleep tùy tiện

Một unit test dùng **delay(10 seconds)** rồi kỳ vọng OS đã chạy background task không phải kiểm thử đáng tin. Tách **pure use case tests**, **adapter tests** với fake schedulers và **device/system integration tests** kích hoạt native execution qua cơ chế development hỗ trợ.

### 26.5. Fake scheduler phải mô phỏng expiration và duplicate delivery

Fake không chỉ trả “success”; nó cần có thể **trì hoãn, chạy lại, expire, cancel, đổi permission, mất process và giao cùng operation hai lần**. Nếu fake luôn chạy một lần, suite sẽ bỏ qua những lỗi quan trọng nhất của background work.

## 27. Release gate cho abstraction lifecycle/permission/background

### 27.1. Hard gates

| Gate | Điều kiện bắt buộc |
|---|---|
| **G01 — State durability** | Draft và outbox được commit trước khi phụ thuộc lifecycle callback. |
| **G02 — Permission correctness** | Không dùng capability ngoài scope/authorization; revoked/limited được xử lý. |
| **G03 — Background honesty** | UI/API phân biệt accepted, queued, running, completed; không hứa giờ chạy không được OS bảo đảm. |
| **G04 — Idempotency** | Retry/duplicate delivery không tạo duplicate business effect. |
| **G05 — Account isolation** | Worker không dùng credential/owner của session khác. |
| **G06 — Cancellation/expiration** | Có checkpoint/cleanup và state sau task interruption. |
| **G07 — Platform parity** | Các khác biệt quan trọng được mô tả và test trên cả Android/iOS. |
| **G08 — Permission UX** | Request trong ngữ cảnh, có fallback và không prompt từ background. |
| **G09 — Observability** | Có workId, operationId, error code, platform/build và transition logs đã redact. |
| **G10 — Coverage** | Test scope/threshold chốt trước, phân biệt PASS/FAIL/BLOCKED/NOT_RUN. |

### 27.2. Không dùng một điểm tổng để bỏ qua lỗi bảo mật

Nếu 59/60 tests pass nhưng một worker của USER-A gửi payload bằng token USER-B, release **NO-GO**. Nếu app sync được nhưng yêu cầu quyền Photos toàn thư viện không cần thiết, cần privacy review. Nếu task accepted nhưng UI hiển thị “Đã đồng bộ”, cần sửa state semantics trước phát hành.

### 27.3. Waiver phải có owner và thời hạn

Một device lab tạm thiếu model có thể làm test BLOCKED; ghi rõ **owner, affected OS/device, expiry, workaround và risk**. Không đổi BLOCKED thành PASS. Không waive **account isolation, permission scope, data integrity, duplicate destructive effect**.

## 28. Mẫu evidence manifest

~~~yaml
synthetic: true
project: FieldNotes
lesson: cross-platform-development-007
fixture:
  account: U-42
  operations: [OP-101, OP-102, OP-103]
  platforms: [Android, iOS]
  permissionStates:
    notifications: denied
    photoSelection: user_selected_items
    fullPhotoLibrary: not_requested
    location: not_requested
candidate:
  androidBuild: TO_BE_CAPTURED
  androidApiLevel: TO_BE_CAPTURED
  iosBuild: TO_BE_CAPTURED
  iosVersion: TO_BE_CAPTURED
  frameworkVersions: TO_BE_CAPTURED
background:
  androidScheduler: WorkManager
  iosScheduler: BGTaskScheduler_or_background_URLSession
  timingGuarantee: BEST_EFFORT
expected:
  httpRequestsPerPlatform: 4
  uniqueBusinessEffectsPerPlatform: 3
  duplicateEffectCount: 0
  accountLeakCount: 0
actual:
  deviceRuns: NOT_RUN_IN_THIS_LESSON
  screenshots: NOT_AVAILABLE
  serverTrace: SYNTHETIC_FIXTURE_ONLY
  artifactHashes: NOT_CAPTURED
review:
  androidOwner: NOT_ASSIGNED
  iosOwner: NOT_ASSIGNED
  securityReviewer: NOT_ASSIGNED
  privacyReviewer: NOT_ASSIGNED
~~~

### 28.1. Giữ rõ synthetic và actual

Không điền **build hash, device ID, server trace** giả. Khi dự án thật chạy, thay bằng actual evidence có quyền truy cập thích hợp. Bài học chỉ cung cấp fixture và expected outcomes; không có Android/iOS binary hoặc test session thực tế.

### 28.2. Log phải đủ để tái hiện

Lưu **OS version, target SDK, framework/plugin version, account pseudonym, operation ID, permission state, scheduler type, work state transition và timestamp**. Không log token, note body, ảnh hoặc location chi tiết. Correlation ID phải giữ xuyên retry nhưng không dùng một định danh cá nhân công khai.

## 29. Ma trận 60 ca nghiệm thu E01–E60

Đây là **test designs**, không phải kết quả đã chạy. Mỗi test thật cần gắn **build ID, platform, OS version, account fixture, permission state, scheduler, expected/actual và evidence**. Các ca negative có thể PASS khi checker phát hiện đúng lỗi; điều đó không có nghĩa sản phẩm chứa lỗi đã sẵn sàng phát hành.

| ID | Điều kiện/thao tác | Expected / oracle |
|---|---|---|
| **E01** | Android Activity đi foreground → background | UI-only work được pause/cleanup phù hợp. |
| **E02** | Android Activity bị recreate do configuration change | View state phục hồi, không duplicate observers. |
| **E03** | Android process bị kill khi outbox còn PENDING | Operation vẫn còn trong durable store. |
| **E04** | Android process kill không gọi onDestroy | Data integrity không phụ thuộc callback đó. |
| **E05** | iOS app có hai scenes, một active một background | Trạng thái scene được phân biệt, không dùng một boolean sai. |
| **E06** | iOS scene background rồi suspended | UI work dừng; persistent state còn. |
| **E07** | iOS scene bị disconnect | Shared resources của scene được cleanup đúng scope. |
| **E08** | App relaunch sau termination | UI rebuild từ persistent store, không cần in-memory event. |
| **E09** | Flutter AppLifecycleState đổi background | Pause foreground polling; không giả background execution. |
| **E10** | Dart isolate chạy tính toán nền | Không truy cập mutable memory của main isolate trực tiếp. |
| **E11** | React Native AppState background | Không giả rằng JS task tiếp tục vô hạn. |
| **E12** | React Native Headless JS trên Android | Task chạy không thao tác UI và hoàn tất Promise. |
| **E13** | React Native iOS background | Native background mechanism được kiểm riêng; không suy từ Android Headless JS. |
| **E14** | KMP commonMain gọi platform API | Native implementation được inject/actualize đúng target. |
| **E15** | UI observer đăng ký hai lần sau recreation | Không tạo hai sync side effects. |
| **E16** | Capability status Unknown | Feature không được giả định granted. |
| **E17** | Photo selection qua system picker | User có thể chọn tài nguyên mà không cấp full library access. |
| **E18** | Photos limited access trên iOS | Adapter trả Limited/scope phù hợp. |
| **E19** | Location approximate trên Android | App không tuyên bố precise location. |
| **E20** | iOS When In Use, feature cần background Always | Chỉ chạy trong scope hiện có; yêu cầu nâng quyền trong context nếu thật cần. |
| **E21** | User từ chối camera permission | Camera feature fallback, notes vẫn dùng được. |
| **E22** | User thu hồi one-time camera/location permission | Trạng thái được kiểm lại; không tiếp tục truy cập. |
| **E23** | Android 13+ notification permission denied | Sync vẫn hoạt động; notification behavior đúng. |
| **E24** | iOS notification provisional | Adapter không coi provisional là full alert/sound/badge authorization. |
| **E25** | User thay notification setting ngoài app | Status refresh khi app foreground trở lại. |
| **E26** | Background worker phát hiện permission thiếu | Trả NeedsUserAction; không tự present permission dialog. |
| **E27** | Rationale bị user cancel | Không gọi system request và không chặn feature khác. |
| **E28** | Capability phần cứng không có dù permission granted | Trả ResourceUnavailable/NotAvailable, không hỏi quyền lại. |
| **E29** | Android WorkManager request có network constraint | Work chờ constraint, không báo RUNNING sớm. |
| **E30** | WorkManager unique work KEEP | Không enqueue duplicate active work cùng tên theo policy. |
| **E31** | WorkManager transient failure | Result.retry/backoff theo policy, giữ operation ID. |
| **E32** | WorkManager permanent validation error | FAILED_PERMANENTLY hoặc NeedsUserAction, không retry vô hạn. |
| **E33** | Android foreground service thiếu type/permission | Build/runtime validation phát hiện; không coi service generic hợp lệ. |
| **E34** | Foreground service start từ background không được phép | Xử lý SecurityException/restriction, không crash. |
| **E35** | Expedited Work vượt quota | Fallback/behavior theo OutOfQuotaPolicy; không hứa chạy ngay. |
| **E36** | iOS BGAppRefresh request được schedule | State là accepted/queued, không báo completed. |
| **E37** | iOS BGProcessingTask bị expiration | Dừng, checkpoint, set completion/error đúng. |
| **E38** | iOS BGTaskScheduler task không được chọn trong cửa sổ mong muốn | UI không hứa deadline; queue vẫn còn. |
| **E39** | Background URLSession app relaunch | Task/session mapping khôi phục và completion được xử lý. |
| **E40** | iOS background task thiếu expiration handler | Static review/release gate reject implementation. |
| **E41** | WorkRequest enqueue nhưng app process chết | Durable operation và scheduler state có thể phục hồi. |
| **E42** | OP-102 server commit nhưng client mất response | Retry cùng idempotency key không tạo effect mới. |
| **E43** | Hai workers cùng claim một outbox row | Lease/transaction chỉ cho một claim hợp lệ. |
| **E44** | Worker lease hết hạn do process death | Operation trở lại trạng thái có thể retry. |
| **E45** | User cancel khi upload đang chạy | Cancellation được yêu cầu; state cuối chỉ báo sau khi biết kết quả. |
| **E46** | Retry nhiều lần với transient error | Backoff có trần/jitter; không tạo retry storm. |
| **E47** | Permission revoked trong khi worker đang chạy | Task chuyển NeedsUserAction/failed phù hợp. |
| **E48** | Logout U-42 khi worker đang chạy | Worker không dùng token của U-77. |
| **E49** | Callback U-42 về sau khi U-77 login | Không cập nhật UI/DB của U-77 bằng dữ liệu U-42. |
| **E50** | OP-102 phụ thuộc OP-101 nhưng scheduler chạy đảo thứ tự | Domain/server kiểm dependency/version; không phụ thuộc enqueue order. |
| **E51** | Upload lớn bị expiration ở giữa | Checkpoint/session ID giữ để resume hoặc báo rõ cần restart. |
| **E52** | User xóa file payload trước upload | Permanent/needs-user-action error; không retry vô hạn. |
| **E53** | Background worker ghi log | Không chứa token, note body, ảnh hoặc precise location. |
| **E54** | iOS system picker chỉ trả selected items | App không giả full Photos library access. |
| **E55** | Android Photo Picker trả selected URI | App xử lý URI lifetime/copy vào storage phù hợp. |
| **E56** | Fake scheduler giao cùng operation hai lần | Test xác minh idempotent business effect. |
| **E57** | Fake scheduler trì hoãn và expire task | Use case giữ state/cleanup đúng. |
| **E58** | Common domain tests pass nhưng native adapter thiếu registration | Platform integration test FAIL, release không được suy PASS. |
| **E59** | Flutter/RN plugin hỗ trợ Android nhưng không hỗ trợ iOS task | Capability report trả Unsupported/BestEffortOnly trên iOS. |
| **E60** | RC-02 sửa adapter sau lỗi RC-01 | Tạo artifact/run mới; giữ nguyên RC-01 failures. |

### 29.1. Phân nhóm và mức kiểm thử

- **E01–E15:** lifecycle/process/framework — unit, lifecycle integration và device tests.
- **E16–E28:** capability/permission — adapter tests, system dialogs, Settings và privacy review.
- **E29–E40:** scheduler — native configuration, WorkManager/BGTaskScheduler/URLSession tests.
- **E41–E57:** durability/idempotency/security — database/server contract tests và fault injection.
- **E58–E60:** release governance — artifact/coverage/history audit.

### 29.2. Common tests không thay native tests

Một test commonMain chứng minh retry policy hoạt động với fake scheduler; nó không chứng minh iOS đã đăng ký task identifier/capability hoặc Android manifest khai báo đúng FGS type. Cần **contract tests chung và platform integration tests riêng**.

## 30. Mẫu test result và cách tính

### 30.1. Outcome phải tách rõ

| Outcome | Định nghĩa |
|---|---|
| **PASS** | Đã thực thi và đúng oracle trên build/device/OS được ghi. |
| **FAIL** | Đã thực thi và sai oracle. |
| **BLOCKED** | Chưa thể chạy do thiếu prerequisite/device/permission/test account. |
| **NOT_RUN** | Nằm trong scope nhưng chưa được thực hiện. |

Executed = **PASS + FAIL**. Không tính BLOCKED hoặc NOT_RUN vào executed; không sửa denominator sau khi thấy kết quả.

### 30.2. Ví dụ một run nhỏ độc lập

Giả sử có **20 test planned**, kết quả giả định **14 PASS, 2 FAIL, 2 BLOCKED, 2 NOT_RUN**:

\[
\text{Executed}=14+2=16
\]

\[
\text{Execution coverage}=16/20=80\%
\]

\[
\text{Pass among executed}=14/16=87.5\%
\]

\[
\text{Pass among planned}=14/20=70\%
\]

Nếu sai lầm tính hai BLOCKED là executed, coverage sẽ thành **18/20=90%**. Đây là **thổi phồng coverage**, không phải cải thiện test.

### 30.3. Kết luận từ ví dụ

Nếu policy yêu cầu **95% execution và 95% pass among executed**, run này **NO-GO**. Ngoài tỷ lệ, cần kiểm hard gates: **E48/E49 account isolation, E42 idempotency, E47 permission revoke, E37 expiration**. Không được dùng điểm trung bình để bỏ qua một lỗi data leak.

## 31. Hai mươi kịch bản Gherkin cho abstraction

Các scenarios là **specifications**, chưa có step definitions hoặc device execution. Khi triển khai cần gắn build/OS/platform và xác định scenario chạy unit, adapter hay system integration test.

~~~gherkin
Feature: Cross-platform lifecycle, permissions and background work

  Scenario: Saving a note offline persists an operation
    Given USER-A is editing note N-101 while the network is unavailable
    When the user saves the note
    Then the note and an outbox operation are committed in one transaction
    And the operation remains pending until a sync attempt can run

  Scenario: A background lifecycle event does not serve as the only save point
    Given a note draft has been edited
    When the app moves to the background or its process is terminated
    Then the latest committed draft remains recoverable
    And the implementation does not depend on a final destroy callback

  Scenario: Two iOS scenes have independent UI states
    Given scene A is foreground active and scene B is in the background
    When scene B receives a lifecycle event
    Then scene A remains interactive
    And app-wide work is not incorrectly stopped by one scene callback

  Scenario: An unknown permission status is handled conservatively
    Given the capability adapter returns Unknown
    When the user starts a feature that needs the capability
    Then the app does not assume access is granted
    And it checks the native authorization state before use

  Scenario: A photo picker does not imply full library access
    Given the user selects one image through the system picker
    When the attachment is imported
    Then the app can use the selected resource according to its lifetime
    And it does not claim unrestricted photo library authorization

  Scenario: A user denies notification permission
    Given notifications are denied on Android or iOS
    When the user saves and synchronizes a note
    Then the sync operation can still complete
    And the app can show status when the user returns to the foreground

  Scenario: A background worker cannot prompt for a permission
    Given a sync worker discovers a missing camera permission
    When it runs without a foreground UI
    Then it returns a NeedsUserAction result
    And it does not display a system permission prompt from the worker

  Scenario: A user revokes a one-time permission
    Given a camera or location permission was granted temporarily
    When the system revokes the permission
    Then the next operation rechecks authorization
    And access is not attempted using a stale cached grant

  Scenario: Permission and hardware availability are distinct
    Given camera permission is granted
    And the device has no usable camera
    When the capture feature starts
    Then the operation reports ResourceUnavailable
    And it does not ask the user to grant the same permission again

  Scenario: Android WorkManager waits for a network constraint
    Given a unique sync request requires a connected network
    And the device is offline
    When the work is enqueued
    Then the request is accepted or already scheduled
    And its execution state remains queued or waiting

  Scenario: WorkManager retries a transient server error
    Given operation OP-102 has a stable idempotency key
    When the worker receives a retryable timeout
    Then it applies the configured retry policy
    And it reuses the same operation and idempotency identifiers

  Scenario: A foreground service uses a valid service type
    Given a user starts a supported long-running transfer
    When the Android adapter starts a foreground service
    Then the manifest type and required permissions match the work
    And the user receives the required ongoing notification behavior

  Scenario: An iOS background refresh request is not a deadline
    Given the app schedules a BGAppRefreshTask
    When the scheduler accepts the request
    Then the work state is queued or scheduled
    And the UI does not promise an exact execution time

  Scenario: An iOS processing task handles expiration
    Given a BGProcessingTask is executing
    When the system calls its expiration handler
    Then the worker cancels active operations and saves a checkpoint
    And it reports completion or failure according to the actual result

  Scenario: A background URLSession transfer survives app relaunch
    Given an attachment transfer is managed by background URLSession
    When the app process is terminated and later relaunched for events
    Then the adapter restores the session and task mapping
    And it processes the completion without duplicating the server effect

  Scenario: A server response is lost after commit
    Given the server has committed operation OP-102
    And the client has not recorded the acknowledgement
    When the worker retries OP-102 with the same idempotency key
    Then the server returns the existing result
    And only one business effect exists

  Scenario: A worker lease expires after process death
    Given a worker claimed an outbox row with a lease
    When the process dies and the lease expires
    Then another worker can reclaim the operation safely
    And the server idempotency key remains unchanged

  Scenario: Logging does not expose private payloads
    Given an operation contains a private note and access token
    When background diagnostics are recorded
    Then logs contain correlation IDs and safe error codes
    And they do not contain note body, token, image or precise location

  Scenario: Logging out prevents cross-account execution
    Given USER-A has pending operations
    When USER-A logs out and USER-B logs in
    And an old worker callback arrives
    Then the callback cannot use USER-B credentials for USER-A data
    And no USER-A payload appears in USER-B state

  Scenario: Common contract tests do not replace native adapter tests
    Given the shared retry and queue tests pass
    When an iOS BGTask identifier is missing from native registration
    Then the iOS integration test fails
    And release readiness is not inferred from common tests alone
~~~

### 31.1. Chọn tầng thực thi cho từng scenario

**Queue/idempotency/state machine** chạy unit/DB contract tests. **Permission prompt, one-time grant, notification settings** cần native system tests. **WorkManager/BGTaskScheduler/URLSession** cần adapter/device integration. **Account isolation** cần test cả delayed callbacks và backend authorization; fake local store đơn thuần chưa đủ.

### 31.2. Negative test và product state

Nếu scenario xác nhận background worker **không** mở permission prompt và rule hoạt động, test có thể PASS. Nếu operation thật vẫn bị block vì permission, sản phẩm chưa completed; UI phải hiển thị NeedsUserAction khi foreground. Đừng đánh đồng “checker chặn đúng” với “tác vụ đã thành công”.

## 32. Bài thực hành độc lập P1–P9

### 32.1. Quy ước

Mỗi bài **P1–P9 độc lập**, chỉ dùng fixture FieldNotes ở mục 23–25 khi đề dẫn cụ thể. Không cộng các số liệu giữa các bài khác nhau. Các giá trị là **giả định để luyện tập**; nếu câu hỏi cần xác minh trên thiết bị thật, câu trả lời đúng phải nêu rõ evidence cần thu, không bịa PASS.

### 32.2. P1 — Phản biện interface boolean

Một nhóm tạo API:

~~~kotlin
interface MobilePlatform {
    fun isBackground(): Boolean
    suspend fun requestPermission(name: String): Boolean
    fun scheduleBackgroundSync()
}
~~~

**Yêu cầu:**

1. Nêu ít nhất **sáu thông tin bị mất** khi gom lifecycle, permission và background work vào ba hàm này.
2. Đề xuất typed models cho lifecycle, permission và enqueue result.
3. Nêu khác biệt nào phải giữ riêng Android/iOS.
4. Chỉ ra vì sao schedule không thể trả void nếu UI cần biết công việc có được nhận hay không.
5. Đề xuất một ranh giới domain/contract/native adapter.

### 32.3. P2 — Phân tích lifecycle

**Tình huống:** Android Activity N-Editor bị recreate do xoay màn hình; sau đó process bị kill khi app background. Trên iPad, scene A vẫn active còn scene B background. Một observer common singleton nhận event từ cả hai scenes rồi dừng mọi polling khi bất kỳ scene nào background.

**Yêu cầu:** (1) phân biệt Activity recreation với process death; (2) xác định state cần ViewModel, SavedStateHandle và database; (3) chỉ ra lỗi của singleton observer; (4) đề xuất scope lifecycle observer; (5) nêu test để xác minh không mất draft và không dừng scene active.

### 32.4. P3 — Thiết kế PermissionStatus

Một app cần **photo selection, full photo library, location foreground/background và notifications**. Android có selected picker, approximate/precise location, POST_NOTIFICATIONS; iOS có PHPicker, limited Photos, When In Use/Always, provisional notifications.

**Yêu cầu:** (1) đề xuất status enum và scope fields; (2) phân biệt NotDetermined/Denied/Restricted/Limited/NotAvailable; (3) mapping từng capability giữa hai OS; (4) chỉ ra trường hợp không thể ánh xạ 1:1; (5) giải thích tại sao permission status phải tách khỏi resource availability.

### 32.5. P4 — Quy trình xin quyền

**Tình huống:** User vừa cài app, chưa từng mở tính năng ảnh. App muốn xin Photos/Media và Notifications ngay onboarding; worker sync nền phát hiện thiếu permission ảnh và muốn tự gọi request dialog.

**Yêu cầu:** (1) thiết kế permission flow theo feature intent; (2) chọn system picker hay full library access; (3) mô tả rationale/cancel/fallback; (4) xử lý notification denied; (5) chỉ ra điều gì không được làm trong background worker.

### 32.6. P5 — Chọn background mechanism

Có bốn công việc:

- **W1:** Đồng bộ metadata nhỏ, có thể chờ network.
- **W2:** User bấm upload video lớn và muốn thấy tiến độ khi chuyển app.
- **W3:** Dọn cache/compact database khi thiết bị phù hợp.
- **W4:** Tải một file bằng transfer cần tiếp tục qua app suspension/relaunch.

**Yêu cầu:** chọn cơ chế Android/iOS phù hợp cho từng task; nêu constraint, permission/notification/capability, cancellation và giới hạn. Giải thích vì sao không dùng một BackgroundService chung cho tất cả.

### 32.7. P6 — Idempotency và retry

Một operation **OP-220** gửi server. Server commit thành công nhưng response bị mất. Client retry ba lần do timeout; mỗi request có thể được server nhận. Nếu mỗi lần retry tạo idempotency key mới, số business effects có thể là bao nhiêu? Nếu giữ key ổn định và server hỗ trợ idempotency, kết quả mong muốn là gì? Nêu lease/checkpoint/backoff và cách phân loại lỗi permission.

### 32.8. P7 — So sánh Flutter, React Native và KMP

Một team muốn chia sẻ background work. Flutter app dùng Dart isolate; React Native team đề xuất Headless JS; KMP team muốn commonMain tự gọi Android WorkManager và iOS BGTaskScheduler.

**Yêu cầu:** (1) phân biệt isolate với persistent scheduler; (2) Headless JS hỗ trợ platform nào theo tài liệu được nêu; (3) đề xuất KMP common contract/actual adapters; (4) liệt kê capability gap cần công khai; (5) đưa ra test matrix common/native.

### 32.9. P8 — Phân tích fixture FieldNotes

Dùng **U-42**, ba operations OP-101/102/103, notifications denied, photo selection qua system picker, location không cần. OP-102 có một response bị mất rồi retry cùng idempotency key. Mỗi platform gửi 1 request cho OP-101, 2 cho OP-102, 1 cho OP-103.

**Yêu cầu:** tính HTTP requests/platform, unique business effects/platform, duplicate requests và duplicate effects; giải thích vì sao notification denied không chặn sync; nêu cách bảo vệ account khi U-42 logout và U-77 login.

### 32.10. P9 — Release decision

**Tình huống độc lập:** 40 test planned có **32 PASS, 3 FAIL, 3 BLOCKED, 2 NOT_RUN**. Một trong ba FAIL là worker của U-42 sử dụng token U-77 sau logout. Policy yêu cầu ≥95% executed, ≥95% pass among executed, và không có P0 account leak.

**Yêu cầu:** (1) tính executed/coverage/pass among executed/pass among planned; (2) kết luận GO/NO-GO; (3) giải thích hard gate account leak; (4) đề xuất remediation và retest plan; (5) nêu cách lưu lịch sử candidate cũ và candidate mới.

### 32.11. Hồ sơ nộp

Gói bài gồm **lifecycle mapping, capability/permission contract, scheduler decision table, outbox state machine, idempotency policy, platform adapter design, test matrix, release arithmetic và ADR**. Mỗi claim cần gắn source/OS version hoặc fixture label; không gọi synthetic result là actual device evidence.

## 33. Đáp án tự đối chiếu P1–P9

### 33.1. P1 — Các thông tin bị mất

Interface boolean không biểu diễn:

1. **UI scene vs process state**: một scene background không có nghĩa mọi scene đều background.
2. **Suspended/terminated**: process có thể không còn chạy; boolean không thể báo task có execution opportunity.
3. **Permission scope**: limited photo selection khác full library.
4. **Permission lifetime/accuracy**: one-time, approximate, When In Use, Always.
5. **Denied vs restricted vs unsupported**: hành vi tiếp theo khác nhau.
6. **Request context**: permission prompt chỉ nên được mở từ UI foreground phù hợp.
7. **Enqueue accepted vs running/completed**: schedule void che mất kết quả.
8. **Constraint/expiration/retry/cancel**: không biết work chờ network hay đã bị expire.
9. **Account ownership/idempotency**: không có operation ID, owner scope hoặc dedupe.

Một thiết kế tốt có **InteractionState**, **CapabilityStatus**, **EnqueueResult**, **WorkSnapshot**. Native adapter giữ Activity/Scene, Permission APIs, WorkManager/BGTaskScheduler/URLSession; common domain giữ queue/state/retry. UI cần biết **accepted/queued/needs-user-action/completed** để hiển thị trung thực.

### 33.2. P2 — Lifecycle

Xoay màn hình có thể recreate Activity nhưng process còn; ViewModel có thể sống qua configuration change. Process death hủy cả ViewModel, nên draft/outbox phải ở database hoặc persistence phù hợp; SavedStateHandle giữ state UI nhỏ. Trên iPad, scene A và B có lifecycle độc lập; singleton global dừng polling khi B background sẽ sai nếu A còn active. Dùng scene-scoped observers và app/process aggregate state chỉ khi use case cần. Test xoay màn, kill process, mở lại, scene B background trong khi A active, xác minh draft/owner và không duplicate observers.

### 33.3. P3 — PermissionStatus

Model gồm **authorization status + scope + accuracy + lifetime + reason/native detail**. Ví dụ:

| Capability | Android | iOS | Common interpretation |
|---|---|---|---|
| Photo selection | Photo Picker selected URI | PHPicker selected assets | SelectedItems scope, không full library. |
| Full library | Media permissions theo API | PhotoKit authorization, có limited | Granted/Limited/Denied và scope. |
| Location foreground | Approximate/precise runtime permissions | When In Use + accuracy authorization | Foreground scope, accuracy detail. |
| Location background | Background location + API restrictions | Always/background location service configuration | Background scope, không chỉ Boolean. |
| Notifications | POST_NOTIFICATIONS + channel settings | Authorized/provisional/denied settings | Notification capability với delivery detail. |

Không thể coi **provisional iOS notifications = Android granted**, hoặc **Photos limited = full library granted**. Resource availability khác authorization: camera permission granted nhưng camera absent/busy vẫn không thực hiện được operation.

### 33.4. P4 — Xin quyền đúng ngữ cảnh

Không xin Photos/Notifications cùng lúc khi onboarding nếu user chưa mở feature. Khi user bấm Attach photo, giải thích và mở system picker trước; chỉ xin full library nếu feature thật sự cần truy cập/browse library ngoài các mục user chọn. Khi user từ chối notification, app vẫn sync và hiện trạng thái in-app. Background worker trả **NeedsUserAction**; khi app foreground và user mở feature, UI mới giải thích và mở native prompt nếu OS cho phép. Có Cancel/Not now và fallback.

### 33.5. P5 — Scheduler selection

| Task | Android | iOS |
|---|---|---|
| **W1 metadata sync** | WorkManager với CONNECTED constraint, unique work | BGAppRefresh/BGProcessing tùy task, best effort; foreground sync khi user mở app |
| **W2 video upload do user bắt đầu** | Foreground service type phù hợp hoặc transfer API, notification, policy/permission | Background URLSession hoặc continued processing nếu API/OS hỗ trợ |
| **W3 cache/database maintenance** | WorkManager constraints (idle/charging/network nếu cần) | BGProcessingTaskRequest với resource constraints phù hợp, expiration handler |
| **W4 background file transfer** | WorkManager/foreground service hoặc API transfer thích hợp theo loại file | Background URLSession |

Không dùng một BackgroundService vì **task type, runtime guarantee, visibility, constraints, permission và cancellation** khác nhau. API common có thể thống nhất request/result; adapters thực hiện native.

### 33.6. P6 — Idempotency

Nếu có **một lần gửi ban đầu và ba lần retry**, mỗi lần retry tạo key mới thì tối đa **bốn business effects** có thể được tạo, dù chỉ có một operation. Giữ key **OP-220** ổn định và server hỗ trợ idempotency thì bốn HTTP requests vẫn chỉ có **một unique business effect**. Queue dùng lease/checkpoint; transient timeout retry exponential backoff+jitter; permission revoked chuyển NeedsUserAction, không retry mù.

### 33.7. P7 — Framework

**Dart isolate** là môi trường thực thi riêng heap, không tự bảo đảm persistence qua process restart. Flutter background work cần plugin/native scheduler đúng OS. **Headless JS** được tài liệu React Native nêu cho Android; iOS cần native background APIs. KMP commonMain định nghĩa domain/work/permission contracts, Android actual dùng WorkManager/permissions, iOS actual dùng BGTaskScheduler/URLSession/authorization. Test common semantics riêng và native adapters/OS lifecycle riêng. Công khai unsupported constraints/OS versions/plugin limitations.

### 33.8. P8 — FieldNotes

Mỗi platform: **1+2+1=4 HTTP requests**, ba operations có **3 unique business effects**, có **1 duplicate request replay**, nhưng **0 duplicate business effects** nếu server idempotency đúng. Notification denied không chặn sync vì sync không phụ thuộc notification. Khi U-42 logout, job vẫn mang owner U-42; cancel/pause theo policy, không dùng token U-77. Callback muộn phải xác minh owner/session generation trước khi update.

### 33.9. P9 — Release decision

| Metric | Formula | Result |
|---|---|---:|
| Planned | Given | **40** |
| PASS | Given | **32** |
| FAIL | Given | **3** |
| BLOCKED | Given | **3** |
| NOT_RUN | Given | **2** |
| Executed | 32+3 | **35** |
| Execution coverage | 35/40 | **87,5%** |
| Pass among executed | 32/35 | **91,43%** |
| Pass among planned | 32/40 | **80%** |

**NO-GO** vì coverage và pass rate dưới 95%, đồng thời có **P0 account leak**. Fix phải gắn account/session generation vào work, kiểm authorization trước network call và kiểm delayed callbacks; retest trên cả Android/iOS với user A logout, user B login, process kill và response về muộn. Candidate mới có build/run ID mới; giữ nguyên FAIL của candidate cũ.

### 33.10. Rubric tự chấm

| Trọng số | Tiêu chí |
|---:|---|
| **15%** | Phân biệt lifecycle/process/scene/task. |
| **15%** | Permission/capability model và request UX. |
| **15%** | Android WorkManager/FGS đúng semantics. |
| **15%** | iOS BGTaskScheduler/URLSession/scene semantics. |
| **15%** | Outbox/idempotency/retry/checkpoint/cancellation. |
| **10%** | Flutter/RN/KMP abstraction boundaries. |
| **10%** | Test matrix/release math/evidence. |
| **5%** | Security/privacy/account ownership. |

Tổng **100%**. Rubric chỉ phục vụ học tập, không chứng nhận app đã chạy trên thiết bị hoặc đã qua App Review/Google Play review.

## 34. Runbook xử lý sự cố lifecycle/permission/background

### 34.1. Task không chạy

1. Kiểm tra **work request đã được lưu/enqueue chưa**; phân biệt Accepted với Running.
2. Kiểm tra constraints: network, charging, battery saver, app standby và scheduler policy.
3. Kiểm tra Android unique work policy, FGS type/permission hoặc iOS task registration/identifier/capability.
4. Kiểm tra task có bị cancel/expire/force-stop/permission revoke không.
5. Đọc logs theo **workId/operationId**, không chỉ tìm stack trace của UI.
6. Nếu scheduler chưa chạy nhưng user đang mở app, cân nhắc foreground path theo product policy.

Không chữa bằng **while(true)**, wake lock kéo dài hoặc timer polling liên tục nếu không có use case/API phù hợp.

### 34.2. Task chạy hai lần

Kiểm tra:

- Nhiều observers/enqueue cùng lúc.
- Worker bị process kill sau server commit nhưng trước local ACK.
- Unique work name không ổn định theo account/task.
- Retry tạo idempotency key mới.
- Backend không dedupe hoặc không có version/precondition.

Fix bằng **stable operation ID/idempotency key, unique scheduling, atomic claim/lease và server contract**. Không chỉ thêm boolean in-memory **isSyncing** vì process restart sẽ mất.

### 34.3. Permission liên tục hiện lại

Kiểm tra app có gọi request mỗi lần mở màn, có phân biệt denied/restricted/settings-required không, và user có đang chọn limited/one-time scope không. Đưa rationale về đúng feature, có cancel/fallback. Không lặp prompt khi user đã từ chối hoặc chuyển user sang Settings ngoài ý muốn.

### 34.4. Worker dùng nhầm account

Xử lý như **security incident**:

- Ngừng rollout/feature liên quan theo incident policy.
- Xác định payload nào đã gửi, account nào bị ảnh hưởng và server audit.
- Kiểm tra account scope/token binding, delayed callbacks và queue cleanup.
- Không xóa log evidence; giữ correlation IDs đã redact.
- Thêm test logout/login/process death/retry và backend authorization.

Không coi đây là bug “race condition nhỏ” nếu dữ liệu riêng tư bị chuyển sai owner.

### 34.5. Task bị expiration

Kiểm tra worker có checkpoint, cancel network, đóng stream/file và ghi state nhất quán không. Nếu server đã commit, lần chạy sau phải query/replay cùng idempotency key. Nếu chưa commit, resume theo checkpoint hoặc restart an toàn. Không đánh dấu COMPLETED chỉ vì expiration handler đã được gọi.

### 34.6. Permission bị thu hồi trong background

Worker dừng phần cần capability, ghi **NeedsUserAction/PermissionRevoked**, giữ phần queue không phụ thuộc permission. Khi app foreground, giải thích cho user; không mở system prompt từ callback background. Nếu operation không thể tiếp tục và user đã xóa resource, báo lỗi cụ thể.

## 35. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Dùng một Boolean **isBackground** cho mọi UI/process | Sai với nhiều Activity/scenes | Phân biệt UI state, process state và task state. |
| Chờ onDestroy để lưu dữ liệu | Mất draft khi process kill | Commit vào persistent store sớm. |
| Xem ViewModel là database | Mất dữ liệu qua process death | Room/DataStore/Core Data/SwiftData hoặc persistence phù hợp. |
| iOS một scene background nghĩa mọi scene background | Dừng nhầm UI/task scene khác | Scene-scoped lifecycle observers. |
| AppState/AppLifecycleState là scheduler | Task không chạy khi process bị suspend | Dùng native scheduler/plugin đúng loại. |
| KMP commonMain gọi Android Context/UIApplication | Coupling và không build đa nền tảng | Common contract, native actual/adapters. |
| Permission trả Boolean | Mất limited/accuracy/lifetime/restricted | Status + scope + native details. |
| Xin mọi quyền ở onboarding | User không hiểu, từ chối nhiều | Ask in context theo feature intent. |
| Background worker tự xin quyền | Không có UI foreground phù hợp | Trả NeedsUserAction, prompt khi user mở app. |
| Permission granted nghĩa resource sẵn sàng | Camera busy/hardware absent vẫn fail | Tách authorization và operation availability. |
| Xin full Photos khi chỉ cần một ảnh | Mở rộng quyền riêng tư không cần thiết | System picker. |
| Location When In Use tương đương Always | Background tracking sai | Model scope riêng. |
| iOS provisional notification = full authorization | UI hứa alert/sound không đúng | Kiểm notification settings/status. |
| Notification denied chặn sync | Gắn hai capability không liên quan | Sync độc lập; fallback in-app status. |
| WorkManager chạy đúng giờ đã chọn | UI deadline giả | Best-effort, show queued/waiting. |
| BGAppRefresh được schedule là sẽ chạy | Sai với iOS scheduler | Lưu state, chấp nhận trì hoãn. |
| Foreground service cho mọi công việc | Vi phạm policy, pin/notification burden | Chọn API theo task type. |
| iOS background task không cần expiration handler | Task fail/cleanup không an toàn | Cancel/checkpoint/complete đúng. |
| Periodic worker cho deadline chính xác | Missed deadline | Chọn API phù hợp hoặc thay product SLA. |
| Retry với idempotency key mới | Duplicate business effects | Stable key theo operation. |
| In-memory isSyncing ngăn duplicate | Process restart bỏ lock | Unique work + atomic lease + server idempotency. |
| Retry permission error vô hạn | Pin/network drain | NeedsUserAction. |
| Cancel nghĩa server chưa commit | UI nói sai kết quả | Distinguish cancel requested/committed. |
| Lấy currentUser lúc worker chạy | Gửi payload bằng token account khác | Owner/session generation bound to work. |
| Log payload/token để debug | Rò dữ liệu riêng tư | Redacted operation IDs/error codes. |
| Flutter isolate là persistent worker | Task mất khi process chết | Native persistent scheduler/plugin. |
| Headless JS là iOS background API | Không chạy như kỳ vọng trên iOS | Native iOS background mechanism. |
| Common tests pass là native adapter pass | Thiếu registration/entitlement | Native integration/device tests. |
| Scheduler accepted = task completed | UI báo sai trạng thái | Tách EnqueueResult và WorkState. |
| BLOCKED tính vào executed | Coverage bị thổi phồng | Executed=PASS+FAIL. |
| Sửa RC01 result sau RC02 | Mất audit history | New artifact/run, preserve old evidence. |

### 35.1. Một API giống nhau không phải bằng chứng semantics giống nhau

Tên hàm **scheduleBackgroundSync** có thể che hai cách triển khai khác nhau. Trước khi đưa nó vào common interface, ghi **supported platforms, OS minimum, execution guarantee, constraints, expiration, cancellation, permission requirements và fallback**. Nếu khác biệt ảnh hưởng UX, phải expose capability/result để UI biết.

### 35.2. Không tối ưu code share bằng cách làm yếu quyền riêng tư

Nếu Android/iOS có system picker cho selected media, không xin full library chỉ để một abstraction dễ viết hơn. Nếu iOS background location yêu cầu Always còn Android dùng quyền foreground/background riêng, giữ model đủ chi tiết để user hiểu và product có thể chọn phạm vi tối thiểu.

## 36. Checklist trước phát hành

### 36.1. Lifecycle và state

- [ ] Có phân biệt process-level, Activity/scene-level và feature/task state.
- [ ] Draft/outbox được persist trước khi trông chờ background callback.
- [ ] Process death/Activity recreation/scene disconnect không làm mất dữ liệu.
- [ ] Lifecycle observers không đăng ký trùng và có cleanup đúng scope.
- [ ] Multi-scene behavior được kiểm nếu app hỗ trợ nhiều cửa sổ.
- [ ] App foreground resume refresh state/permissions cần thiết.

### 36.2. Permission và privacy

- [ ] Mỗi capability có purpose, minimum scope và fallback rõ.
- [ ] Request xảy ra trong ngữ cảnh user action; có rationale/cancel.
- [ ] Limited/temporary/approximate/denied/restricted được biểu diễn đúng.
- [ ] Permission được re-check trước operation nhạy cảm.
- [ ] Không xin full media/location/microphone nếu feature không cần.
- [ ] Không prompt từ background worker.
- [ ] Android notification permission và iOS notification authorization/settings được kiểm.
- [ ] Purpose strings, manifest permissions, FGS types và entitlements đúng với target SDK/OS.

### 36.3. Background work

- [ ] Mỗi work kind đã chọn scheduler/transfer API phù hợp.
- [ ] UI phân biệt accepted/queued/waiting/running/completed.
- [ ] Không hứa exact execution time nếu OS không bảo đảm.
- [ ] WorkManager unique work/constraints/backoff đúng.
- [ ] FGS chỉ dùng cho task user-visible hợp lệ, có type/notification.
- [ ] BGTaskScheduler registration/capability/expiration handlers đầy đủ.
- [ ] Background URLSession session/task mapping phục hồi sau relaunch.
- [ ] Cancellation, expiration, checkpoint và cleanup được test.

### 36.4. Data integrity và security

- [ ] Outbox transaction commit cùng business data cần thiết.
- [ ] Operation ID/idempotency key ổn định qua retry.
- [ ] Atomic claim/lease ngăn worker xử lý đồng thời sai.
- [ ] Server bảo vệ duplicate effects.
- [ ] Account scope/token/session generation được gắn vào work.
- [ ] Logout/account switch/delayed callback không leak data.
- [ ] Logs redacted; payload, token, precise location không bị ghi.

### 36.5. Cross-platform quality và release

- [ ] Common contracts không xóa mất platform-specific status/constraints.
- [ ] Flutter/RN/KMP plugins/adapters được kiểm theo OS và version.
- [ ] Có common unit tests và native integration tests riêng.
- [ ] Test permission denied/revoked, process kill, scheduler delay/expire, duplicate delivery.
- [ ] PASS/FAIL/BLOCKED/NOT_RUN được đếm đúng.
- [ ] Không còn P0 account isolation, permission misuse hoặc data integrity.
- [ ] Có artifact IDs, OS/API, plugin/framework versions, test logs và reviewer approvals.
- [ ] Candidate mới có run mới; không sửa lịch sử của candidate cũ.

## 37. Khi nào nên chia sẻ và khi nào nên giữ native?

### 37.1. Nên chia sẻ khi semantics thực sự giống nhau

Các phần thường phù hợp để dùng chung:

- **Domain state**: note, operation, sync status, conflict, retry policy.
- **Data contracts**: API models, serialization, idempotency key, repository interfaces.
- **Business rules**: dependency giữa operations, validation, account ownership.
- **Capability vocabulary**: common status/scope/availability, miễn là giữ native details cần thiết.
- **Test fixtures**: deterministic queue, fake clock, fake server và expected transitions.

### 37.2. Nên giữ native khi hành vi phụ thuộc OS

Giữ adapter/native implementation khi:

- Cần system permission prompt, Photos/Document picker, camera, location hoặc notification authorization.
- Cần WorkManager/FGS type trên Android hoặc BGTaskScheduler/background URLSession trên iOS.
- Cần xử lý Activity/UIScene/extension lifecycle hoặc native callbacks.
- Framework/plugin không hỗ trợ đúng capability trên một nền tảng.
- Policy OS có giới hạn riêng cần được phản ánh rõ trong UX.

### 37.3. Đánh giá abstraction bằng semantics, không chỉ tỷ lệ code share

Một abstraction đáng giá nếu:

1. Common use case có thể test độc lập.
2. Platform adapters có contract tests và trả đúng trạng thái/giới hạn.
3. Business behavior không bị nhân đôi giữa hai native apps.
4. Người dùng không nhận lời hứa sai về quyền hoặc thời gian chạy.
5. Debugging có thể lần từ workId/operationId đến native task/server result.

Nếu interface chung chỉ che tên API nhưng developer vẫn phải viết nhiều nhánh **if Android / if iOS** ở mọi use case, abstraction đang ở sai tầng. Nếu interface xóa mất quyền limited/foreground/Always hoặc expiration, abstraction quá yếu.

### 37.4. Quy trình ra quyết định

| Câu hỏi | Nếu có | Hướng xử lý |
|---|---|---|
| Business semantics giống nhau? | Có | Chia sẻ use case/contract. |
| OS permission/scheduler khác? | Có | Giữ native adapter và expose capability/status. |
| Cần execution guarantee cụ thể? | Có | Xác minh API/OS có thực sự hỗ trợ; nếu không, đổi SLA/product flow. |
| Plugin chỉ hỗ trợ một OS? | Có | Native fallback hoặc báo Unsupported; không giả parity. |
| Data integrity cần survive process death? | Có | Durable store + idempotent worker; không dùng in-memory timer. |
| User action cần prompt/foreground UI? | Có | Gọi native flow từ UI context; không từ worker. |

### 37.5. ADR mẫu

- **Context:** FieldNotes cần sync offline trên Android/iOS; permissions và background execution khác nhau.
- **Decision:** Chia sẻ outbox, use cases, idempotency/retry model và capability contracts. Android dùng WorkManager/FGS phù hợp; iOS dùng BGTaskScheduler/URLSession theo loại task.
- **Rationale:** Business state nhất quán; native OS rules được giữ; app có thể resume sau process death.
- **Trade-offs:** Hai adapter cần maintenance và platform-specific integration tests; scheduler timing không giống nhau.
- **Risks:** Plugin/version support, OS restrictions, permission revocation, account switch và task expiration.
- **Validation:** E01–E60 contract/native tests, OP-102 duplicate delivery, permission denial/revoke, process death, logout mid-task.
- **Revisit triggers:** Thay đổi Android/iOS background policy, thêm task loại mới, plugin không còn support, hoặc release phát hiện data leak/missed work.

## 38. Tài liệu chính thức và nguồn tham khảo

**Ngày tham chiếu của bài: 15/12/2026.** API, permission policies và background execution rules thay đổi theo Android API level, iOS SDK, Xcode và phiên bản plugin. Trước khi triển khai, kiểm tài liệu đúng deployment target/target SDK và test trên thiết bị thật.

### 38.1. Android lifecycle và permissions

- [Android — The Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle): callbacks, recreation và state restoration.
- [Android — Processes and app lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle): process lifetime và system memory reclamation.
- [Android — Request runtime permissions](https://developer.android.com/training/permissions/requesting): in-context permission request, rationale, denial và one-time permissions.
- [Android — Notification runtime permission](https://developer.android.com/develop/ui/compose/notifications/notification-permission): POST_NOTIFICATIONS từ Android 13 và behavior khi denied.
- [Android — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): chọn ảnh/video do user chỉ định, giảm nhu cầu quyền thư viện rộng.

### 38.2. Android background work

- [Android — Persistent background work](https://developer.android.com/develop/background-work/background-tasks/persistent): WorkManager, constraints, retry và work chaining.
- [Android — Getting started with WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started): Worker, WorkRequest và enqueue.
- [Android — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): expedited work, constraints và quota.
- [Android — Managing work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): unique work và tránh enqueue duplicate.
- [Android — Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types): type, permission và alternative APIs.
- [Android — Restrictions on starting foreground services from the background](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start): while-in-use permissions và background start restrictions.

### 38.3. Apple lifecycle, permissions và background tasks

- [Apple — Managing your app’s life cycle](https://developer.apple.com/documentation/uikit/managing-your-app-s-life-cycle): app/scene lifecycle.
- [Apple — UISceneDelegate](https://developer.apple.com/documentation/uikit/uiscenedelegate): state transitions của từng scene.
- [Apple — Preparing your UI to run in the background](https://developer.apple.com/documentation/uikit/preparing-your-ui-to-run-in-the-background): suspend preparation và background behavior.
- [Apple — Requesting authorization to use location services](https://developer.apple.com/documentation/corelocation/requesting-authorization-to-use-location-services): When In Use/Always và scope.
- [Apple — Handling location updates in the background](https://developer.apple.com/documentation/corelocation/handling-location-updates-in-the-background): location sessions, background updates và relaunch behavior.
- [Apple — PHPickerViewController](https://developer.apple.com/documentation/photosui/phpickerviewcontroller): user-selected photo assets.
- [Apple — Asking permission to use notifications](https://developer.apple.com/documentation/usernotifications/asking-permission-to-use-notifications): authorization, provisional notifications và settings.
- [Apple — Background Tasks](https://developer.apple.com/documentation/backgroundtasks): BGTaskScheduler và task types.
- [Apple — BGProcessingTask](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtask): processing tasks và expiration.
- [Apple — BGTask expirationHandler](https://developer.apple.com/documentation/backgroundtasks/bgtask/expirationhandler): cancel/cleanup trước khi task hết thời gian.
- [Apple — BGProcessingTaskRequest](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtaskrequest): network/external power requirements.
- [Apple — URLSessionConfiguration.background](<https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:)>): transfer session do hệ thống quản lý.

### 38.4. Framework đa nền tảng

- [Flutter — Background processes](https://docs.flutter.dev/packages-and-plugins/background-processes): isolates và plugin WorkManager cho persistent background processing.
- [Flutter — App lifecycle](https://api.flutter.dev/flutter/dart-ui/AppLifecycleState.html): AppLifecycleState.
- [React Native — AppState](https://reactnative.dev/docs/appstate): active/background/inactive state.
- [React Native — Headless JS](https://reactnative.dev/docs/headless-js-android.html): background JavaScript tasks trên Android.
- [Kotlin Multiplatform — Use platform-specific APIs](https://kotlinlang.org/docs/multiplatform-connect-to-apis.html): common interfaces và native platform APIs.
- [Kotlin Multiplatform — Expected and actual declarations](https://kotlinlang.org/docs/multiplatform-expect-actual.html): expect/actual mechanism.

### 38.5. Đọc tài liệu không thay device verification

Tài liệu xác nhận **API tồn tại và điều kiện sử dụng**, không chứng minh một plugin đã cấu hình đúng manifest/Info.plist, entitlement, background mode hoặc permission purpose strings trong binary cụ thể. Cần **build, device tests, permission state changes, task expiration và backend traces** để chứng minh behavior.

## 39. Mười lăm câu hỏi tự kiểm nhanh

| Câu hỏi | Đáp án ngắn |
|---|---|
| **1.** App background có nghĩa process chết? | Không; process có thể còn sống, bị suspend hoặc bị terminate. |
| **2.** Android onDestroy có luôn chạy khi process bị kill? | Không. |
| **3.** Một iOS app có thể có scene active và scene background cùng lúc? | Có. |
| **4.** Permission nên là Boolean? | Không; cần status/scope/accuracy/lifetime và native detail. |
| **5.** Worker có nên tự mở permission prompt? | Không; trả NeedsUserAction và chờ UI foreground. |
| **6.** Photo picker có luôn cần full library permission? | Không; system picker có thể giới hạn tài nguyên user chọn. |
| **7.** WorkManager accepted nghĩa worker đang chạy? | Không; request có thể queued/waiting. |
| **8.** BGAppRefresh cam kết chạy đúng giờ? | Không; scheduler best effort. |
| **9.** Foreground service dùng cho mọi background work? | Không; chỉ cho use case phù hợp, user-visible và đúng policy. |
| **10.** Background URLSession và BGProcessingTask giống nhau? | Không; transfer API khác scheduler processing task. |
| **11.** Isolate là persistent scheduler? | Không; isolate là execution context riêng. |
| **12.** Headless JS có thể suy dùng cho iOS? | Không; tài liệu Headless JS này mô tả Android. |
| **13.** Retry cần giữ idempotency key? | Có, ổn định theo operation. |
| **14.** Executed tính cả BLOCKED? | Không; executed = PASS + FAIL. |
| **15.** Common KMP tests pass có chứng minh BGTask registration đúng? | Không; cần iOS native integration test. |

### 39.1. Khi nào câu trả lời đúng là “chưa đủ evidence”?

Nếu chỉ có **interface chung nhưng chưa xem native adapter**, **scheduler enqueue log nhưng chưa có execution result**, **simulator test không có permission revocation**, hoặc **fake scheduler luôn chạy đúng một lần**, chưa đủ chứng minh behavior production. Nêu rõ OS/build/task/permission state cần test tiếp; không suy từ tên API hoặc plugin package.

## 40. Kết luận

**Đánh giá vòng đời, quyền và tác vụ nền qua lớp trừu tượng** là thiết kế một hợp đồng thể hiện đúng điều mà nghiệp vụ cần, đồng thời giữ lại các khác biệt của Android và iOS có ảnh hưởng đến người dùng. Lifecycle không phải một Boolean; permission không phải một Boolean; và background scheduling không phải một lệnh bảo đảm task chạy ngay.

Android Activity/process lifecycle, runtime permissions, WorkManager và foreground service có điều kiện riêng. iOS có app/scene lifecycle, authorization theo từng framework, BGTaskScheduler và background URLSession với cơ chế suspend/expiration riêng. Flutter isolates, React Native AppState/Headless JS và KMP common contracts giúp chia sẻ một phần logic, nhưng **native adapters vẫn chịu trách nhiệm tuân thủ OS behavior**.

Trong FieldNotes, common code có thể chia sẻ **outbox, operation IDs, idempotency, retry policy và account ownership**. Native schedulers chỉ cung cấp cơ hội thực thi; queue và server bảo đảm dữ liệu. Nếu OP-102 đã commit nhưng response mất, retry cùng idempotency key phải tạo **một business effect**. Nếu notification permission bị từ chối, sync vẫn chạy. Nếu U-42 logout, worker không được dùng token của U-77.

Nguyên tắc quan trọng nhất: **chia sẻ semantics, giữ native behavior ở adapter, lưu công việc bền vững, xin quyền đúng lúc và chỉ hứa những gì hệ điều hành thực sự bảo đảm**. Mọi quyết định phát hành phải dựa trên test evidence có build, OS, permission state, task result và account scope rõ ràng.











