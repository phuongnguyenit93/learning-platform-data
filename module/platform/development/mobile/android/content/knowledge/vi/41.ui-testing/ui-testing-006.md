# Kiểm tra xoay màn hình khác với kiểm tra hệ thống hủy tiến trình

Khi phát triển ứng dụng Android bằng **Kotlin, Jetpack Compose, ViewModel và Flow**, người học thường thử xoay điện thoại, thấy nội dung vẫn xuất hiện rồi kết luận: “Ứng dụng đã vượt qua được việc Android giết tiến trình”. Kết luận đó **không đúng**. **Xoay màn hình** thường gây *configuration change* và khiến Activity được tạo lại trong **cùng một process**; ViewModel có thể được giữ qua lần tạo lại này. **System process death** lại làm mất toàn bộ bộ nhớ của process, kể cả ViewModel, singleton, coroutine đang chạy và state chỉ nằm trong RAM. Hai tình huống cần **hai phép thử độc lập** và hai nhóm bằng chứng khác nhau.

Bài thuộc chương **Kiểm thử giao diện**, dùng một ứng dụng sổ tay offline-first: người dùng chỉnh ghi chú trong Compose, lưu vào **Room**, hiển thị trạng thái lưu từ ViewModel và dùng **WorkManager** để đồng bộ sau khi có mạng. Chúng ta sẽ xây fixture có dữ liệu rõ ràng, thử **xoay thật** và **Activity recreation**, sau đó thử **Android kill process khi ứng dụng đã ở nền** bằng quy trình có kiểm chứng PID. Kết quả còn phân biệt với việc bật **Don't keep activities**, vuốt task khỏi Recents và **Force stop**.

## 1. Mục tiêu học tập và dữ kiện của bài kiểm thử

Sau bài này, bạn có thể:

1. Giải thích tại sao Activity recreation do xoay màn không tương đương system-initiated process death.
2. Phân biệt vòng đời của **Activity, Compose composition, ViewModel, SavedStateHandle và process** qua từng tình huống.
3. Chọn chỗ lưu state phù hợp: `remember`, `rememberSaveable`, `SavedStateHandle`, **Room** và backend.
4. Viết một màn chỉnh sửa ghi chú có **testTag**, phản hồi “Đang lưu/Đã lưu trên thiết bị” dựa trên transaction Room thay vì chỉ dựa vào callback UI.
5. Viết Compose UI test cho state restoration và instrumented test cho `ActivityScenario.recreate()`, đồng thời biết **chính xác điều những test này chưa chứng minh**.
6. Thực hiện kiểm thử **xoay thiết bị thật** với orientation được ghi nhận, không nhầm kích thước cửa sổ với hướng cầm điện thoại.
7. Thiết lập test process death có **hai pha trước/sau**, ghi PID, dùng ADB kill khi process đủ điều kiện, và tránh biến cố `am force-stop` nếu đang muốn thử system kill thông thường.
8. Đối chiếu note đã commit trong Room, draft chưa commit, quyền truy cập ảnh đính kèm và outbox WorkManager sau khi mở app trở lại.
9. Phát hiện test không đủ bằng chứng: app chưa chết, chỉ Activity được recreate, database bị clear, hoặc test vô tình khởi động lại app trước khi đo.
10. Tạo ma trận PASS/FAIL/INCONCLUSIVE theo phiên bản Android, session account và tình trạng lưu dữ liệu.

### 1.1. Fixture nhất quán

Giả sử ứng dụng `com.example.notes` đang có một phiên đăng nhập `acct-A` và một ghi chú `note-42`. Trước khi thực hiện bất kỳ phép thử nào, Room đã commit:

| Thuộc tính | Giá trị |
| --- | --- |
| Tài khoản | `acct-A` |
| Note ID | `note-42` |
| Tiêu đề | “Kế hoạch tuần” |
| Nội dung bản đã lưu | “Họp nhóm lúc 09:00” |
| `localRevision` | 7 |
| `acknowledgedRevision` | 6 |
| Outbox | `op-007` chứa thay đổi của revision 7, chưa có ACK từ server |
| Trạng thái đồng bộ | “Đã lưu trên thiết bị — Chờ đồng bộ” |

Trong màn chỉnh sửa, user có thể gõ thêm một **draft chưa lưu**: “Họp nhóm lúc 10:00”. Draft này **không được đồng nhất** với bản Room đã commit. Để kiểm tra rõ, mỗi ca sẽ nêu đang ở trạng thái nào:

- **Bản đã lưu:** “Họp nhóm lúc 09:00”, revision 7, có thể đọc lại từ Room.
- **Draft chưa lưu:** “Họp nhóm lúc 10:00”, có thể chỉ ở UI state; không được tuyên bố bền qua mọi loại process death.
- **ACK từ server:** mới đến revision 6, nên không được hiển thị “Đã đồng bộ toàn bộ” kể cả khi nội dung đã tồn tại trong Room.

**Các ca thực hành ở cuối độc lập với nhau**: sau mỗi ca phải dựng lại fixture ban đầu, trừ khi đề nói rõ một chuỗi thao tác liên tục. Không lấy revision 8 đã lưu trong ca trước làm dữ liệu đầu của ca kế tiếp.

### 1.2. Ba câu hỏi riêng cần đo

1. **Giao diện có phục hồi đúng không?** Màn đang mở, nội dung ô nhập, vị trí cuộn, trạng thái mở phần chi tiết có còn như yêu cầu sản phẩm?
2. **Dữ liệu đã commit có bền không?** Room có giữ ghi chú, local revision và operation outbox hay không, kể cả process cũ biến mất?
3. **Đồng bộ có đúng không?** WorkManager có tiếp tục công việc hợp lệ khi điều kiện cho phép không; ACK có được ghi đúng revision/account hay không?

Một màn hình hiển thị đúng sau xoay **không trả lời được** câu thứ hai hoặc thứ ba trong điều kiện process death. Ngược lại, Room còn đủ dữ liệu không tự chứng minh UI khôi phục đúng lựa chọn tab/scroll/draft.

## 2. Bản đồ các biến cố: cấu hình, Activity và process

| Biến cố | Process cũ có nhất thiết chết? | Activity cũ có thể bị hủy/tạo lại? | ViewModel cũ thường thế nào? | Cách kiểm tra |
| --- | --- | --- | --- | --- |
| **Xoay màn thật** khi Activity không tự handle config change | **Không**; thường vẫn cùng PID. | Có: framework thường recreate Activity. | ViewModel thuộc Activity/Navigation scope được **retain** qua config recreation. | Ghi orientation, PID, Activity ID, ViewModel ID, UI state. |
| `ActivityScenario.recreate()` | Không: mô phỏng recreation trong **cùng process**. | Có. | Có thể retain như configuration change. | Compose/Activity instrumented test. |
| Thay đổi font scale, dark mode, locale/window size | Không mặc định phải kill. | Có thể recreate hoặc dispatch config changes tùy manifest/môi trường. | Theo scope; không coi là process death. | Test cấu hình và layout riêng. |
| **Don't keep activities** trong Developer options | Không mặc định kill process. | Activity bị phá khi rời khỏi foreground trong điều kiện áp dụng. | Không bảo đảm retained như config change thông thường. | Ghi PID và lifecycle, không suy là OS kill. |
| Home rồi **system kill process** | **Có nếu chứng minh process thực sự chết.** | Cả process/Activity cũ biến mất. | **Mất**; process mới tạo ViewModel mới. | Ghi PID trước/sau; Room/đã save; khởi động lại hợp lệ. |
| Vuốt task khỏi Recents | **Không đồng nhất** trên mọi thiết bị/OEM. | Task bị loại; service/process khác theo trường hợp. | Không thể áp một quy tắc cho mọi máy. | Ghi hành động, PID, task/Room. |
| Settings → Apps → **Force stop** | Process của package bị dừng, package vào trạng thái stopped. | Bị dừng. | Mất; không mong tự khởi chạy bằng scheduler/broadcast thông thường. | Test riêng `am force-stop` và user launch. |
| Android 13+ Task Manager **Stop** app có FGS | Process bị kết thúc, FGS dừng theo quy tắc user-initiated stop. | Back stack bị xóa. | Mất. | Test riêng `cmd activity stop-app` khi phù hợp. |
| Clear storage / Uninstall | Dữ liệu app-private có thể bị xóa. | Dừng app/cài đặt thay đổi. | Mất. | **Không** dùng để chứng minh Room sống qua process death. |

**Điểm mấu chốt:** *Activity recreation* nói về **lifecycle của giao diện**; *process death* nói về **toàn bộ bộ nhớ của ứng dụng**. Cùng nhìn thấy `onCreate()` chạy lại không đủ để kết luận biến cố nào đã diễn ra.

### 2.1. Các cấp nhận diện nên log

Gắn một ID sinh ở lần tạo mới cho từng đối tượng:

```text
processId        = PID từ android.os.Process.myPid()
processInstance  = random ID tạo trong Application.onCreate
activityInstance = random ID tạo trong Activity.onCreate
viewModelInstance= random ID tạo trong ViewModel constructor
noteKey          = (accountId, noteId)
revision        = số đã commit trong Room
```

Với **xoay màn bình thường** (không dùng manifest `configChanges` để bỏ recreation), kết quả điển hình là **PID và ViewModel instance giữ nguyên, Activity instance đổi**. Với **process death thực**, PID/process instance đổi và ViewModel phải được tạo mới. **PID mới một mình** chưa chứng minh lý do process chết; cần thao tác test và các quan sát khác vì một PID có thể được hệ điều hành tái sử dụng về sau.

### 2.2. onDestroy không phải “callback trước khi kill”

Khi configuration change, Activity thường đi qua callback hủy/tạo lại có trật tự. Nhưng khi hệ thống thu hồi process ở nền, Android **không bảo đảm** `Activity.onDestroy()` được gọi. Vì vậy:

- **Không** chỉ lưu ghi chú trong `onDestroy()`.
- **Không** xóa outbox trong `onDestroy()` với lý do “app đã đóng”.
- **Không** dùng việc không thấy `onDestroy()` làm FAIL cho system kill.
- **Không** coi việc nhìn thấy `onDestroy()` là bằng chứng rằng process chắc chắn đã bị kill.

Ghi chú mà UI báo “Đã lưu trên thiết bị” phải được Room commit **trước** khi thông báo đó xuất hiện, chứ không chờ Activity đi qua một lifecycle callback không chắc xảy ra.

## 3. Xoay màn hình thật sự thử điều gì?

Android theo dõi **configuration** (orientation, screen size, density, font scale, locale, night mode...). Trên phần lớn Activity mặc định, một thay đổi cần recreation khiến Activity cũ được destroy và Activity mới được tạo trong **cùng app process**.

```text
Xoay portrait → landscape
          │
          ▼
  Activity cũ onPause/onStop/onDestroy
          │     (configuration change)
          ▼
  Activity mới onCreate/onStart/onResume
          │
          ├── Cùng process PID thường giữ nguyên
          ├── ViewModel của scope phù hợp được retain
          ├── Compose composition được dựng lại
          ├── remember chỉ ở composition cũ mất
          └── rememberSaveable có thể được khôi phục qua saved state
```

Đây là **sơ đồ diễn giải điển hình**, không phải cam kết mọi callback luôn xuất hiện cùng thứ tự trên mọi mode/thiết bị. Nếu Activity khai báo `android:configChanges` để tự xử lý một loại thay đổi, framework có thể gọi `onConfigurationChanged()` thay vì recreate; khi đó test “xoay = Activity mới” sẽ sai về tiền đề.

### 3.1. ViewModel qua xoay

`ViewModel` thuộc `ViewModelStoreOwner` (Activity, Fragment hoặc Navigation back stack entry) có cơ chế **retain qua configuration change**. Vì thế biến `MutableStateFlow` chưa lưu xuống disk vẫn có thể còn sau xoay nếu ViewModel giữ nguyên. Đó là lý do một test xoay **quá dễ đậu** khi app chỉ dựa vào RAM.

Ngược lại, sau process death:

- `ViewModelStore` bị mất.
- ViewModel mới được tạo nếu app được phép khởi động lại.
- Mọi singleton repository hoặc Flow state chỉ ở RAM phải được xây dựng lại.
- Coroutine đang chạy bị dừng, không thể tự coi là đã commit Room/HTTP.

`SavedStateHandle` có thể được hệ thống khôi phục từ *saved instance state* trong những điều kiện được hỗ trợ; nó **không làm ViewModel cũ sống lại**. Bản mới được tạo với một bộ dữ liệu khôi phục phù hợp, và không thể thay database bền.

### 3.2. Thay chiều không bảo đảm thay width class

Một app Compose responsive thường dùng **chiều rộng cửa sổ** để chọn layout compact/expanded. Xoay điện thoại có thể tăng usable width, nhưng trong split-screen, foldable hoặc trên tablet, chiều rộng có thể không đổi đủ để vượt breakpoint. Vì vậy:

- Test **orientation** bằng `resources.configuration.orientation` khi mục tiêu là xoay thật.
- Test **layout thích ứng** bằng kích thước *window bounds/width class* và semantics UI thực.
- Không assert “hễ landscape thì luôn hai cột”.
- Nếu test chụp screenshot, cần cố định thiết bị, density, font scale và window mode.

### 3.3. Vì sao ActivityScenario.recreate không bằng xoay thật

`ActivityScenario.recreate()` hữu ích để ép Activity được tạo lại trong test. Nó kiểm tra nhiều hành vi giống configuration recreation và cơ chế giữ ViewModel. Nhưng nó **không tự thay orientation**, không chứng minh layout landscape có đúng breakpoint, không đi qua thao tác vật lý xoay hoặc policy multi-window.

Vì vậy cần hai test nếu sản phẩm có yêu cầu:

1. **Recreation test:** kiểm tra state/registration/side effects khi Activity được tạo lại.
2. **Real rotation test:** thay hướng thiết bị thật, xác nhận configuration và UI trong orientation đích.

Cả hai **vẫn chưa chứng minh** app có thể phục hồi sau system process death.

## 4. System process death thử điều gì khác?

Khi app không còn ở foreground, Android có thể chấm dứt process để giải phóng tài nguyên. Điều này không nhất thiết xảy ra ngay khi user bấm Home. Khi process bị kết thúc, **tất cả RAM do process nắm giữ mất**. Khi người dùng mở app trở lại và package được phép chạy, Android tạo **process mới** với Application, Activity, ViewModel và dependency graph mới.

```text
App foreground: ghi chú đang mở
        │ người dùng bấm Home
        ▼
App background: Room đã commit revision 7
        │
        ▼
Android/system kill process đủ điều kiện
        │
        ├── ViewModel, remember, singleton, coroutine cũ: MẤT
        ├── Saved instance state: CÓ THỂ được phục hồi
        │    nếu hệ thống đã lưu và khôi phục task phù hợp
        ├── Room on-disk đã commit: CÒN
        ├── WorkManager persisted work: theo scheduler/constraint
        └── Server ACK/operation status: không tự đổi
        │
        ▼
User mở app hợp lệ → process mới
        │
        ├── Xây UI theo session/tài khoản hiện tại
        ├── Đọc ghi chú và outbox từ Room
        ├── Khôi phục state nhỏ nếu Android cung cấp
        └── Đối soát work khi được phép
```

### 4.1. Kill nền đủ điều kiện không phải Force stop

**System-initiated kill** và **Settings Force stop** không tương đương:

- System kill thường loại process vì tài nguyên/lifecycle, **không chủ ý đánh dấu package stopped** như Force stop.
- Settings Force stop là hành động người dùng buộc dừng package; app không nên tự chạy nền để vượt trạng thái đó.
- Lệnh `adb shell am kill <package>` yêu cầu hệ thống kill một process nền **khi đủ điều kiện**, có thể không giết process foreground. Phải kiểm tra PID **thực sự biến mất**.
- Lệnh `adb shell am force-stop <package>` mô phỏng một **hành vi khác**, không thể thay thế một bài test system kill chỉ vì nó dễ thực hiện hơn.

Ngay cả khi sau system kill user mở lại màn chỉnh sửa được, đó là kết quả của **tái tạo UI và đọc dữ liệu bền**; không phải ViewModel cũ “sống sót” qua process death.

### 4.2. Saved state là cơ chế khôi phục có điều kiện

Khi Activity đi vào trạng thái phù hợp, Android có thể lưu một **Bundle nhỏ** qua `onSaveInstanceState()`/SavedStateRegistry. `rememberSaveable` và `SavedStateHandle` được thiết kế để tham gia cơ chế này. Nhưng:

- Saved state **không phải một database** và không thay thế việc lưu note bằng Room.
- Có trường hợp user chủ động kết thúc task, gọi `finish()`, Force stop hoặc hệ thống không có snapshot phù hợp; **không hứa** trạng thái draft sẽ luôn phục hồi.
- Những cập nhật state **sau thời điểm snapshot được chụp** có thể không có trong saved state của lần restore.
- Bundle có **giới hạn kích thước**; không đưa bitmap/ảnh lớn, toàn bộ danh sách ghi chú hoặc HTTP response vài MB vào `rememberSaveable`/`SavedStateHandle`.
- Không để business operation “đã lưu” phụ thuộc việc hệ thống gọi `onSaveInstanceState()`.

**Phân biệt rõ:** một test process death có thể kiểm tra *best-effort restoration* của ô nhập, nhưng **tiêu chí bắt buộc của dữ liệu đã lưu** là Room on-disk và backend/outbox đúng trạng thái. Nếu muốn **draft chưa commit cũng phải tồn tại sau bất kỳ lần app bị dừng nào**, thiết kế phải **persist draft có chủ đích** vào Room/DataStore/file theo policy, không chỉ dựa vào saved state.

### 4.3. Don't keep activities không mô phỏng process death

Tùy chọn Developer options **Don't keep activities** yêu cầu hệ thống hủy Activity ngay khi người dùng rời màn trong điều kiện áp dụng. Nó hữu ích để phát hiện phụ thuộc Activity lifecycle, nhưng:

1. Process vẫn có thể tồn tại.
2. `Application` và một số singleton có thể vẫn còn trong RAM.
3. Việc ViewModel bị clear hay được giữ phụ thuộc đường lifecycle/scope, không được suy giống system kill.
4. Nếu quay lại và màn khôi phục đúng, điều đó **không** chứng minh app đã sống qua process death.

Muốn kiểm tra process death, bắt buộc có bằng chứng process cũ đã chết và process mới khởi động. Đừng đánh dấu ca “system kill” PASS chỉ vì đã bật Don't keep activities.

### 4.4. ProcessExitInfo chỉ là dữ liệu hậu kiểm

Trên Android 11+, `ActivityManager.getHistoricalProcessExitReasons()` có thể cung cấp lý do kết thúc process, chẳng hạn `REASON_LOW_MEMORY` hoặc `REASON_USER_REQUESTED`. Nó hữu ích **sau khi app mở lại**, nhưng có giới hạn lịch sử, không phải callback trước kill, và mã user-requested có thể gộp nhiều tác động khác nhau.

Khi kiểm thử:

- Ghi **lệnh/thao tác thực tế** tạo biến cố.
- Ghi **PID trước và sau**, có thể bổ sung process instance ID.
- So sánh trạng thái Room bằng test code/diagnostics.
- Dùng exit history để **bổ trợ**, không dùng một reason duy nhất làm chân lý rằng đó chắc chắn là Settings Force stop hay low-memory.
- Không log nội dung ghi chú/token chỉ để chẩn đoán PID.

## 5. Chọn nơi lưu state: remember, rememberSaveable, ViewModel, Room

Không có một API state nào phù hợp với tất cả loại thông tin. Một màn chỉnh sửa ghi chú nên phân loại rõ:

| Loại state | Ví dụ | Công cụ phù hợp | Qua xoay? | Qua process death? |
| --- | --- | --- | --- | --- |
| **Tạm thời trong composition** | Animation tick, hiệu ứng ripple | `remember` | Thường **mất** khi composition cũ bị hủy. | Mất. |
| **UI nhỏ có thể restore** | Tab đang mở, phần chi tiết expanded | `rememberSaveable` | Có thể restore qua cơ chế saved state. | Có thể restore **nếu Android lưu/cấp lại state**, không bảo đảm mọi cách dừng. |
| **UI logic trong ViewModel** | StateFlow cho loading, filter, message | `ViewModel` | ViewModel được retain qua configuration recreation theo scope. | ViewModel cũ mất; phải tái tạo. |
| **SavedStateHandle trong VM** | noteId điều hướng, draft text nhỏ | `SavedStateHandle` | Retain/restore theo cơ chế VM/saved state. | Có điều kiện tương tự saved instance state. |
| **Dữ liệu ghi chú đã lưu** | Body, updatedAtMs, localRevision | **Room on-disk** | Còn sau commit. | Còn sau process death nếu app data không bị xóa. |
| **Outbox nghiệp vụ** | operationId, pending revision, accountId | **Room transaction** cùng note | Còn sau commit. | Còn sau process death, cần reconciliation. |
| **Công việc nền đã schedule** | Upload note khi có mạng | **WorkManager** | Không phụ thuộc Activity xoay. | Có cơ chế khôi phục/scheduler theo điều kiện; không vượt Force stop. |
| **Trạng thái server** | Acknowledged revision | Backend + local cache đã xác minh | Có | Không phụ thuộc RAM client. |

### 5.1. Ví dụ dễ sai: dùng remember cho draft rồi nghĩ đã lưu

```kotlin
// Chỉ minh họa state dễ mất khi Activity/composition được tạo lại.
@Composable
fun FragileDraftEditor() {
    var draft by remember { mutableStateOf("") }
    TextField(
        value = draft,
        onValueChange = { draft = it }
    )
}
```

`remember` giữ giá trị trong **composition đang tồn tại** và qua các lần recomposition bình thường. Khi Activity bị recreate do xoay (và composition cũ bị tháo), `draft` có thể trở về chuỗi rỗng. Bản thân việc `TextField` vẫn vẽ được không chứng minh giá trị đã được lưu.

Đổi sang `rememberSaveable`:

```kotlin
// Ví dụ state UI nhỏ: có thể restore bằng SavedStateRegistry.
@Composable
fun SaveableDraftEditor() {
    var draft by rememberSaveable { mutableStateOf("") }
    TextField(
        value = draft,
        onValueChange = { draft = it }
    )
}
```

Điều này tốt hơn cho **state UI ngắn**, nhưng không biến chuỗi draft thành một bản ghi ghi chú đã commit. Với ghi chú offline quan trọng, lưu nội dung khi user bấm Save (hoặc autosave với transaction rõ) vào Room, và chỉ hiện **“Đã lưu trên thiết bị”** sau khi Room commit thành công.

### 5.2. SavedStateHandle không bằng Room

`SavedStateHandle` thường được ViewModel dùng để giữ argument định danh và state nhỏ phục hồi được. Nó hữu ích cho:

```kotlin
// Ví dụ một dữ kiện navigation, không chứa toàn bộ note.
val noteId: String = checkNotNull(savedStateHandle["noteId"])

// Lưu một draft ngắn theo policy:
savedStateHandle["draftBody"] = "Họp nhóm lúc 10:00"
```

Nhưng nếu app đánh dấu ghi chú **đã lưu** khi chỉ gán `savedStateHandle["draftBody"]`, nó đang nói sai. Khi process chết mà không có saved-state snapshot thích hợp, giá trị đó có thể biến mất. Tên SavedState **không phải cam kết** ghi xuống disk như Room.

### 5.3. Không làm mất bản ghi mới vì response/ACK cũ

Sổ tay offline có thể có `localRevision=7` và `acknowledgedRevision=6`. Khi xoay hay process chết:

- Room vẫn phải giữ `localRevision=7` và outbox `op-007`.
- Nếu một callback sync cũ sau này ACK revision 6, nó **không** được đánh dấu revision 7 đã đồng bộ.
- UI sau khi mở app mới hiển thị “Chờ đồng bộ” cho đến khi ACK đúng revision 7.
- WorkManager không tạo operation ID mới cho cùng một request chỉ vì Activity/ViewModel mới được tạo.

Đây là **độc lập vòng đời**: state ở UI có thể rebuild bất cứ lúc nào, còn số revision/outbox là dữ liệu nghiệp vụ bền và có thể đối chiếu.

## 6. Thiết kế một ứng dụng sổ tay testable trước khi thử xoay

Để các phép thử nói lên đúng vấn đề, ta cần một màn lưu ghi chú với **nguồn dữ liệu bền**. Đừng để test chỉ nhìn thấy text do fake repository nằm trong RAM rồi kết luận Room qua được process death.

### 6.1. Room entity và DAO theo tài khoản

```kotlin
// com.example.notes.data.NoteEntity.kt
package com.example.notes.data

import androidx.room.Entity

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val acknowledgedRevision: Long
)
```

```kotlin
// com.example.notes.data.NoteDao.kt
package com.example.notes.data

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(note: NoteEntity)

    @Update
    suspend fun update(note: NoteEntity): Int

    @Query("""
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
    """)
    fun observe(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?>

    @Query("""
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
    """)
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?
}
```

```kotlin
// com.example.notes.data.OutboxEntity.kt
package com.example.notes.data

import androidx.room.Entity

@Entity(
    tableName = "sync_outbox",
    primaryKeys = ["accountId", "operationId"]
)
data class OutboxEntity(
    val accountId: String,
    val operationId: String,
    val noteId: String,
    val revision: Long,
    val bodySnapshot: String,
    val state: String = "PENDING"
)
```

```kotlin
// com.example.notes.data.OutboxDao.kt
package com.example.notes.data

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(row: OutboxEntity)

    @Query("""
        SELECT * FROM sync_outbox
        WHERE accountId = :accountId
          AND operationId = :operationId
        LIMIT 1
    """)
    suspend fun find(
        accountId: String,
        operationId: String
    ): OutboxEntity?
}
```

```kotlin
// com.example.notes.data.NotesDatabase.kt
package com.example.notes.data

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class, OutboxEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun outboxDao(): OutboxDao
}
```

`version=1` là **schema của ví dụ mới**, không phải version ứng dụng thực mà bạn phải dùng. Nếu đã có Room schema history, thay đổi entity phải đi kèm migration thích hợp thay vì fallback phá hủy dữ liệu. Hai bảng cần cập nhật trong **cùng transaction Room**, vì ghi chú đã lưu nhưng outbox chưa được thêm khi process chết giữa hai lệnh sẽ tạo trạng thái khó khôi phục.

### 6.2. Repository trả thành công chỉ sau transaction

```kotlin
// com.example.notes.data.LocalNotesRepository.kt
package com.example.notes.data

import androidx.room.withTransaction
import kotlinx.coroutines.flow.Flow
import java.util.UUID

class LocalNotesRepository(
    private val db: NotesDatabase
) {
    fun observe(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?> =
        db.noteDao().observe(accountId, noteId)

    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity? = db.noteDao().find(accountId, noteId)

    suspend fun saveBody(
        accountId: String,
        noteId: String,
        newBody: String
    ): Long = db.withTransaction {
        val current = checkNotNull(
            db.noteDao().find(accountId, noteId)
        )
        val next = current.copy(
            body = newBody,
            localRevision = current.localRevision + 1L
        )
        check(db.noteDao().update(next) == 1)
        db.outboxDao().insert(
            OutboxEntity(
                accountId = accountId,
                operationId = UUID.randomUUID().toString(),
                noteId = noteId,
                revision = next.localRevision,
                bodySnapshot = newBody
            )
        )
        next.localRevision
    }
}
```

Ví dụ này giả định một note đã tồn tại và mỗi lần Save tạo một revision/outbox operation. Trong ứng dụng thật, cần thêm validation quyền sở hữu theo session, tránh conflict khi có nhiều đường ghi, thống nhất chính sách coalesce các revision chờ gửi và kiểm tra ACK đúng operation. **Điểm để test ở đây:** chỉ sau khi Room commit cả **note + outbox**, repository mới trả về revision mới.

### 6.3. Snapshot nhấn Save và phản hồi UI

```text
Click Save
    │
    ▼
ViewModel snapshot nội dung draft
    │
    ▼
Repository Room transaction
    │
    ├── lỗi / cancel trước commit
    │      → không hiện "Đã lưu"
    │
    └── commit note+outbox
            → trả revision mới
            → UI "Đã lưu trên thiết bị"
            → WorkManager enqueue sau commit
                    (mất mạng vẫn còn outbox)
```

Nếu app bị kill **sau commit nhưng trước khi enqueue WorkManager**, note và outbox vẫn còn, nên lần mở app/đợt đối soát hợp lệ tiếp theo phải quét pending operation và enqueue. **Không** đồng nhất “WorkRequest đã được tạo” với “server đã nhận dữ liệu”.

## 7. ViewModel: draft khôi phục được khác dữ liệu đã commit

Màn chỉnh sửa cần nhận `noteId` từ navigation và `accountId` từ session đã xác thực. Không lấy accountId không tin cậy từ một deep link rồi dùng trực tiếp để truy vấn ghi chú riêng của người khác.

### 7.1. State model phân biệt lưu và đồng bộ

```kotlin
// com.example.notes.ui.EditorModels.kt
package com.example.notes.ui

sealed interface SaveStatus {
    data object Idle : SaveStatus
    data object Saving : SaveStatus
    data class SavedLocally(val revision: Long) : SaveStatus
    data class Failed(val message: String) : SaveStatus
}
```

Đối với bài test, ô nhập có thể lấy draft từ `SavedStateHandle`. Nội dung Room được quan sát độc lập để kiểm tra đã commit và còn chờ đồng bộ.

### 7.2. Ví dụ ViewModel có dữ liệu bền và state nhỏ

```kotlin
// com.example.notes.ui.NoteEditorViewModel.kt
package com.example.notes.ui

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.data.LocalNotesRepository
import com.example.notes.data.NoteEntity
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    private val savedStateHandle: SavedStateHandle,
    private val notes: LocalNotesRepository,
    // Dữ kiện được lấy từ session đã xác minh, không từ URI tự do.
    private val accountId: String
) : ViewModel() {
    private val noteId: String =
        checkNotNull(savedStateHandle["noteId"])

    val persisted: StateFlow<NoteEntity?> =
        notes.observe(accountId, noteId).stateIn(
            viewModelScope,
            SharingStarted.WhileSubscribed(5_000),
            null
        )

    val draft: StateFlow<String> =
        savedStateHandle.getStateFlow("draftBody", "")

    // Ngăn Save khi nội dung ban đầu vẫn đang được đọc từ Room.
    val draftReady = MutableStateFlow(false)

    val saveStatus =
        MutableStateFlow<SaveStatus>(SaveStatus.Idle)

    init {
        // Nếu saved state có draft, không ghi đè nó bằng dữ liệu Room.
        // Nếu không có, nạp body đã commit làm nội dung ban đầu.
        viewModelScope.launch {
            val row = notes.find(accountId, noteId)
            if (!savedStateHandle.contains("draftBody")) {
                savedStateHandle["draftBody"] = row?.body.orEmpty()
            }
            draftReady.value = true
        }
    }

    fun editDraft(newText: String) {
        if (!draftReady.value) return
        savedStateHandle["draftBody"] = newText
        // Không mở nút Save thứ hai khi transaction cũ đang chạy.
        if (saveStatus.value != SaveStatus.Saving) {
            saveStatus.value = SaveStatus.Idle
        }
    }

    fun save() {
        if (!draftReady.value ||
            saveStatus.value == SaveStatus.Saving
        ) return
        val snapshot = draft.value
        saveStatus.value = SaveStatus.Saving
        viewModelScope.launch {
            try {
                val committedRevision =
                    notes.saveBody(accountId, noteId, snapshot)
                // Một lần save đã commit xong, nhưng text có thể đã
                // tiếp tục thay đổi trong lúc coroutine đang chạy.
                saveStatus.value = if (draft.value == snapshot) {
                    SaveStatus.SavedLocally(committedRevision)
                } else {
                    SaveStatus.Idle
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                saveStatus.value = SaveStatus.Failed(
                    "Không thể lưu ghi chú. Hãy thử lại."
                )
            }
        }
    }
}
```

**Giới hạn kiến trúc:** ví dụ giữ `accountId` cố định theo ViewModel scope của route. Khi user logout hoặc đổi account, router/session coordinator phải **loại bỏ route/ViewModel cũ**, ngừng thao tác của session trước và tạo màn mới theo account hiện tại. Ngoài ra, `viewModelScope` dùng để cập nhật UI không đảm bảo một save đang chạy sẽ hoàn tất nếu process bị kill; nếu sản phẩm muốn autosave mọi ký tự, cần policy debounce/transaction và test riêng.

`saveStatus = SavedLocally` chỉ xuất hiện **sau transaction thành công** và khi draft hiện tại vẫn bằng snapshot đã lưu. Nếu user gõ thêm trong lúc save, không được nói toàn bộ draft mới đã lưu. ViewModel mới sau process death phải nạp body từ Room; nó **không** cần một `SaveStatus.SavedLocally` tồn tại từ process cũ để biết dữ liệu đã bền.

### 7.3. Tại sao không lưu toàn bộ NoteEntity trong SavedStateHandle?

`SavedStateHandle` phù hợp với state nhỏ, như `noteId` và draft ngắn. Nếu lưu cả danh sách ghi chú, bitmap hoặc dữ liệu offline quan trọng vào saved state:

- Có thể vượt hạn mức Binder/Bundle và gây lỗi khi lưu trạng thái.
- Dữ liệu có thể lỗi thời khi Room/WorkManager cập nhật trong nền.
- Không có transaction đảm bảo đồng nhất note và outbox.
- Không thể dùng làm nguồn chân lý khi backend ACK hoặc revoked.

Vì vậy: **ID + UI state nhỏ trong SavedStateHandle; bản ghi chính và outbox trong Room; server ACK được đối soát theo đúng revision**.

## 8. Giao diện Compose có semantics dễ test

Một UI test bền cần chọn phần tử bằng **semantics/testTag** và trạng thái người dùng nhìn thấy, thay vì dựa vào tọa độ ngón tay hoặc chụp màn hình từng pixel cho mọi thao tác. Ví dụ:

```kotlin
// com.example.notes.ui.NoteEditorScreen.kt
package com.example.notes.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.material3.TextField
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteEditorScreen(
    viewModel: NoteEditorViewModel
) {
    val note by viewModel.persisted.collectAsStateWithLifecycle()
    val draft by viewModel.draft.collectAsStateWithLifecycle()
    val ready by viewModel.draftReady.collectAsStateWithLifecycle()
    val saveStatus by viewModel.saveStatus.collectAsStateWithLifecycle()

    // Chỉ là UI state, không phải nội dung ghi chú đã commit.
    var showDetails by rememberSaveable {
        mutableStateOf(false)
    }

    Column(
        modifier = Modifier
            .testTag("note-editor-screen")
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = note?.title ?: "Đang tải ghi chú",
            modifier = Modifier.testTag("note-title")
        )
        TextField(
            value = draft,
            onValueChange = viewModel::editDraft,
            enabled = ready,
            modifier = Modifier
                .fillMaxWidth()
                .testTag("note-body-input"),
            label = { Text("Nội dung ghi chú") }
        )
        Button(
            onClick = viewModel::save,
            enabled = ready && note != null &&
                saveStatus != SaveStatus.Saving,
            modifier = Modifier.testTag("note-save-button")
        ) {
            Text("Lưu")
        }

        val message = when (saveStatus) {
            SaveStatus.Idle -> "Có thể chỉnh sửa ghi chú"
            SaveStatus.Saving -> "Đang lưu trên thiết bị"
            is SaveStatus.SavedLocally -> "Đã lưu trên thiết bị"
            is SaveStatus.Failed -> "Không thể lưu, hãy thử lại"
        }
        Text(
            text = message,
            modifier = Modifier.testTag("note-save-status")
        )

        if (note != null) {
            Text(
                text = if (
                    note!!.localRevision >
                    note!!.acknowledgedRevision
                ) "Chờ đồng bộ" else "Đã xác nhận phiên bản hiện tại",
                modifier = Modifier.testTag("note-sync-status")
            )
        }
        Button(
            onClick = { showDetails = !showDetails },
            modifier = Modifier.testTag("note-details-toggle")
        ) {
            Text("Chi tiết")
        }
        if (showDetails) {
            Text(
                text = "Thông tin bổ sung của ghi chú",
                modifier = Modifier.testTag("note-details-content")
            )
        }
    }
}
```

**Giới hạn ví dụ:** `note == null` trong mã trên có thể nghĩa là “chưa tải” hoặc “không tìm thấy”; app thật nên có UI state tách `Loading/NotFound/Error`. Trạng thái “Đã xác nhận phiên bản hiện tại” ở ví dụ dựa vào revision đã cache trong Room; với nghiệp vụ thật, repository phải bảo đảm ACK đúng operation và scope account, đồng thời xử lý outbox/conflict và phiên đăng nhập. Không lấy status của Compose làm nguồn quyết định entitlement/authorization ở backend.

### 8.1. Vì sao testTag hữu ích?

Một test kiểm tra ô nhập:

```kotlin
composeRule.onNodeWithTag("note-body-input")
    .assertExists()
    .performTextReplacement("Họp nhóm lúc 10:00")
```

Khác với click ở tọa độ `(x=430,y=700)`, test tag ít bị ảnh hưởng bởi orientation và kích thước cửa sổ. Tuy nhiên testTag **không phải một ID duy nhất tự động cho mọi instance**: nếu hai màn/modal cùng chứa `note-save-button` trong semantics tree, test phải scope theo ancestor hoặc chọn một node đúng.

### 8.2. UI layout có thể đổi sau xoay mà dữ liệu không đổi

Một thiết kế thích ứng có thể:

```kotlin
@Composable
fun AdaptiveNoteEditor(viewModel: NoteEditorViewModel) {
    BoxWithConstraints {
        if (maxWidth < 600.dp) {
            // Compact: nội dung một cột.
            NoteEditorScreen(viewModel)
        } else {
            // Expanded: ví dụ một cột editor và một cột metadata.
            Row {
                NoteEditorScreen(viewModel)
                // NoteMetadataPanel(...)
            }
        }
    }
}
```

Đoạn này chỉ minh họa branch theo chiều rộng; cần import Compose layout/`dp` khi ghép code. **Không** kiểm tra “xoay ngang = luôn expanded”, bởi cửa sổ Android có thể bị giới hạn multi-window, density/font/window insets. Hãy ghi **usable width thực** và assert nhánh được chọn phù hợp với breakpoint.

### 8.3. Phân loại những gì UI nên hiển thị sau recreation

Với fixture:

- `note-title` phải tiếp tục là “Kế hoạch tuần”.
- `note-sync-status` phải tiếp tục báo “Chờ đồng bộ” nếu Room có localRevision 7, ACK 6.
- `note-details-content` có thể được restore nếu user đã mở nó và có saved state phù hợp.
- Ô `note-body-input` có thể giữ draft ngắn theo ViewModel/`SavedStateHandle` trong recreation bình thường.
- Việc hiện “Đã lưu trên thiết bị” chỉ hợp lệ **sau** Save commit; không hiện chỉ vì Activity vừa recreate.

Với process death thực, chỉ hai dữ kiện Room **đã commit** và scope account được kiểm tra là nền tảng bắt buộc. Những state UI khác phải tuân chính sách restore có điều kiện, không làm mất bản ghi bền.

## 9. Compose test: xác minh saved state nhưng không gọi đó là process death

Jetpack Compose cung cấp `StateRestorationTester` để mô phỏng khôi phục saved state trong test. Nó không giết process Android và không kiểm tra persistence của một Room database trong process mới.

### 9.1. Ví dụ StateRestorationTester

```kotlin
// src/androidTest/.../SaveableRestorationTest.kt
package com.example.notes.ui

import androidx.compose.material3.Text
import androidx.compose.material3.TextField
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.junit4.StateRestorationTester
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performTextReplacement
import org.junit.Rule
import org.junit.Test

class SaveableRestorationTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun draftWithRememberSaveableRestoresWithinHarness() {
        val tester = StateRestorationTester(composeRule)

        tester.setContent {
            var text by rememberSaveable {
                mutableStateOf("")
            }
            TextField(
                value = text,
                onValueChange = { text = it },
                label = { Text("Draft") },
                modifier = Modifier.testTag("draft")
            )
        }

        composeRule.onNodeWithTag("draft")
            .performTextReplacement("Họp nhóm lúc 10:00")
        tester.emulateSavedInstanceStateRestore()

        composeRule.onNodeWithTag("draft")
            .assertTextContains("Họp nhóm lúc 10:00")
    }
}
```

Test này chứng minh **trong Compose test harness** state lưu được/khôi phục được từ SaveableStateRegistry. Nó **không chứng minh**:

- Process ID đã thay đổi.
- Android đã thực sự thu hồi process vì bộ nhớ thấp.
- Room đã commit note/outbox.
- Draft sẽ sống qua Settings Force stop hoặc task bị người dùng xóa.
- Các nguồn dữ liệu bên ngoài (camera, file URI, network) còn sẵn sàng.

### 9.2. Control experiment: remember không được xem là durable state

Thử đổi `rememberSaveable` thành `remember` trong Composable của test, giữ nguyên quy trình restore. Khi composition được tái tạo, state chỉ được giữ bằng `remember` có thể trở về giá trị đầu. Đây là cách dạy sự khác biệt giữa **recomposition** (vẫn cùng composition) và **recreation/restoration** (composition cũ không còn).

Đừng viết một test chỉ gọi `composeRule.waitForIdle()` vài lần rồi tuyên bố đã thử recreation; idle/recomposition **không tự phá composition**, không mô phỏng rotation và càng không kill process.

### 9.3. Đo UI state thay vì đo implementation detail không cần thiết

Khi mục tiêu sản phẩm là “người dùng không mất text đang gõ sau xoay”, assertion tốt là:

- Ô nhập vẫn chứa text “Họp nhóm lúc 10:00”.
- Nút Lưu vẫn có thể thao tác.
- Không xuất hiện thêm một note/outbox row chỉ vì recreation.
- Text từ note đã lưu đúng account vẫn hiển thị.

Không nhất thiết phải assert số lần Composable bị recomposition là đúng một con số. Compose có thể recomposition nhiều lần hợp lệ; số lần đó không phải hợp đồng UX.

## 10. ActivityScenario.recreate và thử xoay thiết bị thật

Để kiểm tra Activity lifecycle, instrumented test có thể dùng `ActivityScenario.recreate()`. Điều này làm một phép thử **recreation cùng process**, có thể kiểm tra ViewModel retain, không giả vờ process chết.

### 10.1. Probe ViewModel cho phép đo instance

```kotlin
// src/androidTest/.../RecreateProbe.kt
package com.example.notes.testing

import androidx.activity.ComponentActivity
import androidx.lifecycle.ViewModel
import java.util.UUID

// Đăng ký RecreateProbeActivity trong manifest của target test
// phù hợp hoặc dùng Activity thật đã có trong app.
class RecreateProbeActivity : ComponentActivity()

class RecreateProbeViewModel : ViewModel() {
    val instanceId: String = UUID.randomUUID().toString()
}
```

### 10.2. Test chứng minh ViewModel được giữ khi Activity recreate

```kotlin
// src/androidTest/.../ActivityRecreationTest.kt
package com.example.notes.testing

import androidx.lifecycle.ViewModelProvider
import androidx.test.core.app.ActivityScenario
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test

class ActivityRecreationTest {
    @Test
    fun viewModelIsRetainedAcrossActivityRecreation() {
        val scenario =
            ActivityScenario.launch(RecreateProbeActivity::class.java)
        try {
            var firstVmId: String? = null
            scenario.onActivity { activity ->
                firstVmId = ViewModelProvider(activity)[
                    RecreateProbeViewModel::class.java
                ].instanceId
            }
            assertNotNull(firstVmId)

            scenario.recreate()

            scenario.onActivity { activity ->
                val secondVmId = ViewModelProvider(activity)[
                    RecreateProbeViewModel::class.java
                ].instanceId
                assertEquals(firstVmId, secondVmId)
            }
        } finally {
            scenario.close()
        }
    }
}
```

**Điều kiện test:** Activity probe phải khai báo đúng trong manifest cho instrumented launch, và ViewModelProvider phải dùng **cùng Activity owner/scope** trước/sau recreate. Nếu test dùng Navigation destination ViewModel, owner cần là đúng `NavBackStackEntry` tương ứng. Kết quả `firstVmId == secondVmId` cho thấy ViewModel được retain **trong cùng process**; đây **không** phải chứng cứ một ViewModel đã sống qua OS kill.

### 10.3. Test UI khi Activity recreation

Nếu app có Activity host `NotesActivity`, fixture đã seed `acct-A/note-42` và route mở note đó trước test:

```kotlin
// src/androidTest/.../NoteEditorRecreateTest.kt
package com.example.notes.ui

import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performTextReplacement
import org.junit.Rule
import org.junit.Test

class NoteEditorRecreateTest {
    // NotesActivity là Activity thật của app/test harness,
    // có cấu hình DI + fixture đúng account/note.
    @get:Rule val composeRule =
        createAndroidComposeRule<NotesActivity>()

    @Test
    fun editorDraftRemainsAfterRecreation() {
        composeRule.onNodeWithTag("note-body-input")
            .performTextReplacement("Họp nhóm lúc 10:00")

        composeRule.activityRule.scenario.recreate()

        composeRule.onNodeWithTag("note-body-input")
            .assertTextContains("Họp nhóm lúc 10:00")
        composeRule.onNodeWithTag("note-sync-status")
            .assertTextContains("Chờ đồng bộ")
    }
}
```

**Ví dụ cần tích hợp vào app:** `NotesActivity` là tên Activity **giả định**; bạn phải có Activity, navigation, DI, Room fixture và import tương ứng. `recreate()` kiểm tra điều kiện tương tự configuration recreation; **không** dùng test này để khẳng định Android đã kill process.

### 10.4. Kiểm tra xoay thật riêng với recreate

Khi kiểm thử orientation thực tế:

1. Dùng **emulator hoặc thiết bị test** hỗ trợ thay đổi orientation; ghi API level, kích thước màn và window mode.
2. Tắt cài đặt khóa xoay nếu cần, đặt Activity không xử lý orientation thông qua `configChanges` riêng khiến recreation bị bỏ qua.
3. Mở ghi chú `acct-A/note-42`, nhập draft, ghi `PID/Activity ID/ViewModel ID`.
4. Xoay từ **portrait sang landscape** qua emulator controls/thiết bị.
5. **Xác nhận orientation thực sự đổi** bằng `resources.configuration.orientation` hoặc một test-only label sử dụng `LocalConfiguration.current.orientation`; nếu hệ thống từ chối xoay, ghi INCONCLUSIVE.
6. Assert editor vẫn đúng text, không duplicate save/outbox, note từ Room vẫn thuộc A.
7. Xoay lại portrait; kiểm tra state được giữ theo policy và layout không tràn/cắt nút Save.
8. Reset orientation/device settings sau test để các ca tiếp theo không kế thừa môi trường bị thay đổi.

```kotlin
// Chỉ minh họa API thay hướng từ một Activity đang foreground.
// Có thể bị ignore trong multi-window/thiết bị áp policy khác.
activity.requestedOrientation =
    ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE

// Khi kiểm tra, dùng configuration thật:
val actualOrientation =
    activity.resources.configuration.orientation
val isLandscape =
    actualOrientation == Configuration.ORIENTATION_LANDSCAPE
```

Code trên cần import `android.content.pm.ActivityInfo` và `android.content.res.Configuration`. Nếu request không làm thay đổi configuration theo yêu cầu, **không đánh PASS** cho test landscape. Nên thử cả thiết bị phone nhỏ và thiết bị rộng/multi-window nếu app hỗ trợ, thay vì hard-code “landscape = two-pane”.

### 10.5. Không nhầm xoay với “kill Activity”

Activity có thể bị recreate do xoay hoặc thay đổi configuration. Nó cũng có thể bị destroyed vì user Back/finish hoặc tùy chọn Don't keep activities. Cùng thấy `onCreate()` mới vẫn **không đủ** để nói đây là config change.

Một test cần ghi:

- Trước/sau có configuration change thật hay không.
- PID/process instance có giữ nguyên không.
- Activity instance ID có đổi không.
- ViewModelStoreOwner có còn đúng scope không.
- Trạng thái saved UI và Room sau biến cố.

Với mục tiêu **so sánh** rotation và process death, test recreation còn giúp minh họa ranh giới: **giữ ViewModel ID** là hành vi có thể đúng sau recreation, nhưng là điều **không thể** sau khi cả process đã chết.

## 11. Test system kill process: hai pha trước và sau, có bằng chứng PID

Không thể chứng minh process death chỉ bằng một Compose test thông thường đang chạy cùng process với ứng dụng: nếu test trực tiếp kill process mà instrumentation cũng nằm trong process đó, **bộ chạy test có thể chết theo** trước khi ghi assertion. Vì vậy nên dùng **kịch bản hai pha có bộ điều khiển bên ngoài** (ADB/CI hoặc người kiểm thử), rồi đọc lại state trong **process mới** sau khi ứng dụng được khởi chạy hợp lệ.

### 11.1. Chuẩn bị thiết bị và dữ liệu

Chỉ thực hiện các lệnh sau trên **emulator/thiết bị do bạn quản lý**, với dữ liệu thử nghiệm. Không kill ứng dụng thật trên thiết bị sản xuất có dữ liệu chưa lưu.

Định nghĩa chứng cứ tối thiểu:

| Chứng cứ | Trước biến cố | Sau biến cố |
| --- | --- | --- |
| PID | PID cũ của `com.example.notes` | PID cũ biến mất; nếu app được mở lại, ghi PID/process ID mới |
| Room note | account A, note-42, revision 7, body 09:00 | Còn nguyên nếu không bấm Save mới |
| Room outbox | op-007, revision 7, PENDING | Còn op-007 nếu chưa có ACK |
| Draft chưa lưu | 10:00 trong ô TextField | Phục hồi có điều kiện; nếu không có saved state, về bản bền 09:00 |
| Session | acct-A đã xác thực | Tái kiểm tra phiên; không giả định RAM token còn |
| WorkManager | Một work đã schedule hoặc outbox còn chờ | Đối soát trạng thái, không suy WorkInfo = server ACK |

Khi thử process death, **cố định mạng/backend** sao cho op-007 không bị ACK bất ngờ trong lúc test: ví dụ sử dụng backend fake hoặc network constraint khiến worker chưa chạy. Nếu server đã ACK hợp lệ trong lúc app background, expected outbox phải điều chỉnh dựa trên bằng chứng backend; không đánh giá một trạng thái thay đổi hợp lệ là FAIL.

### 11.2. Pha 1 — seed fixture và đưa app xuống nền

1. Cài bản debug/test với cùng application ID/signed build phù hợp; **không xóa storage** giữa hai pha.
2. Mở `acct-A/note-42` và kiểm tra Room đã commit dữ liệu ban đầu (revision 7/op-007).
3. Nhập draft **10:00**, **chưa nhấn Save**, ghi rõ trạng thái draft.
4. Ghi PID/process instance, Activity/ViewModel instance ID.
5. Bấm **Home** để app xuống background; không bấm Back để chủ động đóng task.
6. Xác nhận process đủ điều kiện để hệ thống kill; app đang foreground/bound service có thể vẫn được bảo vệ.

Các lệnh ADB quan sát:

```bash
# Chọn đúng serial nếu có nhiều thiết bị bằng adb -s SERIAL.
adb devices
adb shell getprop ro.build.version.sdk

# Trả PID hoặc rỗng nếu package không có process đang chạy.
adb shell pidof com.example.notes

# Bấm Home trên thiết bị kiểm thử.
adb shell input keyevent KEYCODE_HOME

# Ghi PID lần nữa, kèm log diagnostics của test.
adb shell pidof com.example.notes
```

`KEYCODE_HOME` đưa Activity xuống nền; **không** tự kill process. Nếu log không còn Activity foreground, đó chỉ là điều kiện chuẩn bị để thử kill. Không kết luận process death từ việc màn app biến mất khỏi màn hình.

### 11.3. Pha 2 — yêu cầu kill nền, kiểm tra process thật đã chết

```bash
# Yêu cầu hệ thống dừng process nền của package
# nếu process đang ở trạng thái cho phép kill.
adb shell am kill com.example.notes

# PID cũ phải biến mất; nếu process khởi động lại hợp lệ,
# ghi PID mới và dấu thời gian để phân biệt.
adb shell pidof com.example.notes
```

**Cực kỳ quan trọng:** `am kill` **không phải lệnh bảo đảm giết process bất kể trạng thái**. Nó có thể không tác dụng nếu app đang foreground hoặc còn quan hệ làm hệ thống không chọn kill. Nếu PID vẫn là PID cũ, hoặc bạn không có bằng chứng process cũ biến mất, ghi **INCONCLUSIVE** cho phép thử process death — **không** tự đổi sang `am force-stop` rồi báo là cùng phép thử.

Nếu process cũ thực sự kết thúc:

1. Ghi thời điểm PID/process instance cũ không còn.
2. **Không** gọi `clear data`, `uninstall` hay cài lại app giữa hai pha.
3. Mở app lại **bằng thao tác người dùng hợp lệ**. Cách khởi động Activity/intent có thể ảnh hưởng task restoration, vì vậy ghi rõ bạn đã tap launcher, tap task trong Recents hay dùng ADB start; đừng mặc nhiên kỳ vọng về lại đúng màn note trong mọi cách mở.
4. Ghi PID mới và tạo instance mới của ViewModel/Application.
5. Đọc Room note và outbox, đối chiếu chính xác account, ID, nội dung, revision.
6. Kiểm tra UI có thể mở lại note-42. Draft 10:00 có thể xuất hiện nếu saved-state snapshot được cấp lại; **không** lấy sự xuất hiện của nó làm chứng cứ dữ liệu đã commit.
7. Kiểm tra WorkManager và backend ACK riêng, không suy rằng worker chạy xong chỉ vì UI đã tải.

**PASS:** process cũ đã chết, process mới đọc được dữ liệu Room đã commit và ứng dụng không gửi nhầm tài khoản. **FAIL:** app đã cam kết lưu mà Room mất bản ghi hoặc outbox dù storage không bị xóa. **INCONCLUSIVE:** kill không xảy ra, dữ liệu bị reset hoặc người kiểm thử đã thay đổi nhiều biến cố khiến kết quả không giải thích được.

### 11.4. Ví dụ đối chiếu dữ liệu bằng test-only diagnostics

Một màn diagnostics chỉ có trong debug build có thể xuất:

```text
TEST CASE: system-kill-001
PID: 12345
processInstance: 9e1c...
activityInstance: 67ad...
viewModelInstance: 00f7...
accountId: acct-A
noteId: note-42
Room.body: Họp nhóm lúc 09:00
Room.localRevision: 7
Room.acknowledgedRevision: 6
Room.pendingOperationIds: [op-007]
UI.draft: Họp nhóm lúc 10:00
```

Sau restart, PID/process/ViewModel ID phải phản ánh process mới, nhưng note/outbox đã commit phải còn. **Không in token đăng nhập, dữ liệu ghi chú riêng thật, email hoặc thông tin tài khoản thật vào logcat/CI.** Trong ứng dụng production, không expose một endpoint debug trả raw database nội dung.

### 11.5. Kịch bản bổ sung: Save trước khi kill

Để tách *durable save* và *best-effort draft restore*, làm một **ca độc lập**:

1. Reset về fixture revision 7, outbox op-007.
2. User gõ “Họp nhóm lúc 10:00” rồi **bấm Save**.
3. Chờ UI “Đã lưu trên thiết bị” và xác minh Room transaction đã commit revision **8** cùng một outbox operation **mới** cho revision 8 (ID phải được ghi nhận thực tế, không đoán).
4. Home → kill process nền, xác minh PID cũ chết.
5. Mở app/process mới, kiểm tra Room body 10:00, localRevision 8, ACK vẫn 6 nếu backend chưa ACK, và cả operation cần thiết còn pending.

**Khác với ca draft chưa lưu**, nội dung 10:00 trong ca này phải tồn tại trên disk sau kill. Nếu UI thông báo “Đã lưu” trước transaction commit rồi process chết khiến revision 8 biến mất, đó là **FAIL về tính nhất quán dữ liệu**, không phải “Android chưa restore đúng TextField”.

### 11.6. Vì sao không cần ép process chết trong cùng một test method?

Nếu instrumented test và app cùng process, kill sẽ loại cả test runner; không có callback thông báo cho test “process đã chết, tiếp tục assert”. Một kiến trúc test hợp lý gồm:

```text
External test driver (ADB/CI / human)
      │
      ├── Step 1: launch app, seed Room, capture evidence
      ├── Step 2: background app, kill only if eligible
      ├── Step 3: verify old PID is gone
      ├── Step 4: launch app again via documented path
      └── Step 5: separate instrumented/assertion phase
                reads Room + UI + WorkInfo
```

Khi dựng automated end-to-end harness, test driver có thể ở ngoài target process và dùng test-only IPC/diagnostics an toàn. **Không bắt buộc** mọi thứ phải chạy trong một JUnit `@Test` để có giá trị. Điều bắt buộc là bằng chứng trước/sau xác thực được, không tự thiết lập lại fixture giữa hai pha.

## 12. Những ca khác cần tách khỏi system kill

### 12.1. Force stop trong Settings

```bash
# Đây là một phép thử RIÊNG, không dùng thay cho am kill.
adb shell am force-stop com.example.notes
```

Force stop làm ứng dụng vào trạng thái stopped theo quy tắc Android. Không kỳ vọng Worker/broadcast tự bật app để vượt lựa chọn buộc dừng. Khi user chủ động mở app trở lại, Room đã commit thường còn nếu user không Clear storage/uninstall; nhưng **không đòi draft chưa commit qua saved state**. Sau đó app có thể đối soát outbox theo session và scheduler hợp lệ.

**Không báo PASS system-initiated process death** sau khi dùng lệnh này, vì bạn vừa thử một cơ chế khác.

### 12.2. Vuốt Recents

Vuốt task khỏi Recents thường là loại task khỏi back stack; tác động lên process/services phụ thuộc thiết bị và trạng thái. Nó không đồng nhất với Settings Force stop trên mọi Android/OEM. Cần quan sát PID, Activity lifecycle, `onTaskRemoved()` trong điều kiện Service phù hợp, Room state và cách user mở lại app. Không dùng thiếu `onTaskRemoved()` làm bằng chứng dữ liệu đã mất.

### 12.3. Don't keep activities

Khi bật trong Developer options rồi Home/quay lại:

- Test có thể thấy Activity bị destroy/tạo lại.
- ViewModel/singletons có thể khác với đường configuration change.
- Process không bị buộc phải chết, nên PID cũ có thể giữ nguyên.
- Đây là test **Activity lifecycle pressure**, hữu ích nhưng không thay system process death.

Ghi rõ đã bật setting nào và reset lại sau test. Không lẫn với **Background process limit** của Developer options; đó lại là một điều kiện tài nguyên khác, cần bằng chứng PID và không có bảo đảm mô phỏng giống low-memory trên mọi máy.

### 12.4. Task Manager Stop trên Android 13+ khi có foreground service

Nếu app có một foreground service hợp lệ, Android 13+ có giao diện **Active apps → Stop** và lệnh kiểm thử ở những thiết bị hỗ trợ:

```bash
adb shell cmd activity stop-app com.example.notes
```

Đây là **user-initiated stop với foreground service**, có quy tắc riêng cho process/back stack và scheduled jobs. Không áp kết luận “mọi scheduled jobs đã mất” hoặc “mọi jobs vẫn chạy” cho mọi loại job; user-initiated data transfer jobs còn có chính sách riêng. Bài học chính **không** sử dụng phép thử này thay cho rotation hay system kill.

### 12.5. Clear storage hoặc uninstall

`adb shell pm clear com.example.notes` hay thao tác Clear storage của Android có thể xóa Room/outbox trong vùng dữ liệu của ứng dụng. Nếu bạn dùng nó giữa hai pha system kill, việc ghi chú biến mất là kết quả **xóa storage**, không chứng minh SQLite không bền. Thử nghiệm data deletion phải là ca độc lập với expected khác.

### 12.6. Tình huống Android vẫn chưa giết process

Một phép thử đúng có thể kết thúc **INCONCLUSIVE**:

- PID không đổi dù đã chạy `am kill`.
- App còn foreground service/critical dependency, hệ thống không kill.
- Process bị restart trước khi thu bằng chứng và không có ID/trace phân biệt.
- Người kiểm thử mở app lại quá sớm hoặc khởi chạy một component khác trước khi đo.
- Chỉ thấy Activity `onCreate()` mới nhưng PID không được ghi.

Đừng che điều này bằng cách ghi “PASS vì UI vẫn hiện”; mục tiêu test là **đã tạo đúng biến cố chưa** rồi mới đánh giá dữ liệu/UI.

## 13. Ma trận kiểm thử hồi quy: UI, dữ liệu và đồng bộ

Một suite tốt không chỉ kiểm tra hai ảnh chụp màn hình trước/sau xoay. Nó cần có **assertion theo đúng tầng**: state nhỏ được restore có điều kiện, ghi chú đã lưu trong Room luôn bền qua process death, và outbox chưa ACK không tự mất hoặc tự được xác nhận.

### 13.1. Ma trận 26 ca kiểm thử

| ID | Biến cố / dữ liệu ban đầu | Kỳ vọng chính | Bằng chứng |
| --- | --- | --- | --- |
| U01 | Recomposition bình thường khi nhập draft | `remember` giữ state trong cùng composition. | TextField semantics; không gọi là recreation. |
| U02 | `StateRestorationTester` với `rememberSaveable` | Draft nhỏ được restore trong Compose test harness. | Giá trị TextField sau restore. |
| U03 | `StateRestorationTester` với chỉ `remember` | Không yêu cầu restore khi composition bị dựng lại. | Test đối chứng, không gọi là process kill. |
| U04 | `ActivityScenario.recreate()` | Activity mới nhưng ViewModel đúng scope có thể retain. | ViewModel instance ID trước/sau. |
| U05 | Xoay portrait → landscape thật | Orientation thực sự đổi; UI không mất draft theo policy. | Configuration orientation + testTag/text. |
| U06 | Xoay landscape → portrait | Editor/layout vẫn thao tác được. | Node hiển thị, keyboard/scroll và state. |
| U07 | Xoay với layout compact/expanded | Chọn nhánh theo usable width chứ không suy từ orientation. | Window width + layout semantics. |
| U08 | Xoay khi Compose đang hiển thị loading | Không tạo lại request HTTP/DB vô hạn. | Repository request IDs/số subscription. |
| U09 | Xoay ngay sau Room Save commit rev8 | Rev8 còn, không tạo op mới chỉ vì recreation. | Query Room note/outbox. |
| U10 | Xoay khi Save còn chạy | Không thông báo đã lưu nếu transaction chưa commit. | UI SaveStatus + Room result. |
| U11 | User nhấn Home | App chỉ background, không mặc nhiên process death. | PID còn/không; lifecycle log. |
| U12 | Don't keep activities | Activity có thể bị hủy; process không bắt buộc chết. | Activity ID/PID và mô tả setting. |
| U13 | `am kill` khi app background, PID cũ biến mất | Process mới tái tạo ViewModel, Room rev7 còn. | PID/process ID + Room on-disk. |
| U14 | `am kill` nhưng process không chết | Kết luận **INCONCLUSIVE** cho process-death test. | PID cũ vẫn có. |
| U15 | System kill sau khi gõ draft 10:00, **chưa Save** | Room vẫn rev7/body 09:00; draft restore có điều kiện. | DB query + saved state nếu có. |
| U16 | System kill sau khi **Save rev8** commit | Room body 10:00/rev8/outbox vẫn có. | DB query trên process mới. |
| U17 | Kill giữa Room transaction chưa commit | Không có trạng thái nửa note/nửa outbox. | DB transaction boundaries. |
| U18 | Kill sau commit nhưng trước enqueue WorkManager | Outbox còn; reconciliation có thể schedule lại hợp lệ. | Room operation ID + WorkInfo sau restart. |
| U19 | Kill sau HTTP server commit trước ACK local | Retry/đối soát cùng operationId, không tạo note trùng. | Backend operation ledger + Room ACK. |
| U20 | User logout A/login B sau restart | B không thấy/gửi ghi chú hoặc outbox A. | Session scope, Room query, backend authorization. |
| U21 | Force stop riêng | Package stopped, không mong app tự chạy nền; Room còn khi mở lại. | Lệnh/thao tác và dữ liệu sau user launch. |
| U22 | Vuốt khỏi Recents riêng | Không mặc nhiên là Force stop/system kill. | Task, PID và cách mở lại. |
| U23 | Android 13+ Task Manager Stop với FGS | Không chờ callback dọn bắt buộc; quy tắc job riêng. | Nút Stop/lệnh đúng, FGS/job type. |
| U24 | Clear storage | Room/app-private bị xóa theo chủ đích; **không** so với system kill. | Biến cố data clear được ghi rõ. |
| U25 | Đổi font scale/locale/night mode | UI layout/semantics phù hợp, không duplicate save. | Configuration thực + UI/data state. |
| U26 | Multi-window hoặc foldable | Xử lý width class/window size, không coi “landscape” là hai cột mặc định. | Window bounds + UI semantics. |

Các ca trên nên dùng **database/fixture test tách biệt** hoặc reset minh bạch. Nếu U16 đã lưu revision 8, không được lấy DB đó làm đầu vào mặc định cho U15 rồi assert revision 7 — đó là lỗi **setup**, không phải lỗi ứng dụng.

### 13.2. Unit test và Compose test phù hợp cho cái gì?

| Loại test | Phù hợp | Không chứng minh |
| --- | --- | --- |
| Kotlin JVM unit test với fake repo | Quy tắc state reducer, account scoping, snapshot khi Save, retry sau lỗi. | Android Activity lifecycle hoặc OS kill process. |
| Compose test + `StateRestorationTester` | State dùng `rememberSaveable` được khôi phục trong harness. | Dữ liệu đã bền trong SQLite sau kill. |
| `ActivityScenario.recreate()` | Activity recreation và ViewModel scope. | Rotation vật lý, process mới. |
| Real rotation instrumented/device test | Orientation và layout UI trên thiết bị. | System kill/process memory bị xóa. |
| Room disk reopen instrumented test | Dữ liệu đã commit tồn tại khi đóng/mở kết nối DB. | OS process death nếu không thực sự kill process. |
| ADB two-phase process-death test | Kill nền đã xác thực PID và khôi phục ở process mới. | Settings Force stop hay low-memory event thật nếu không tạo đúng điều kiện. |
| Backend/sync integration test | ACK/idempotency và quyền theo account. | Compose TextField có hiển thị đúng sau xoay hay không. |

### 13.3. Room disk reopen test — một bước nền tảng, chưa phải process kill

Test on-disk dưới đây đóng hẳn kết nối Room rồi mở lại để chứng minh note/outbox đã commit. **Nó vẫn chạy trong cùng process** nên không được ghi kết quả này thành PASS cho U13.

```kotlin
// src/androidTest/.../NotesDiskReopenTest.kt
package com.example.notes.data

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotesDiskReopenTest {
    @Test
    fun committedNoteAndOutboxSurviveDatabaseReopen() = runBlocking {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        val name = "ui-lifecycle-disk-test.db"
        context.deleteDatabase(name)
        try {
            val first = Room.databaseBuilder(
                context, NotesDatabase::class.java, name
            ).build()
            try {
                first.noteDao().insert(
                    NoteEntity(
                        accountId = "acct-A",
                        noteId = "note-42",
                        title = "Kế hoạch tuần",
                        body = "Họp nhóm lúc 09:00",
                        localRevision = 7L,
                        acknowledgedRevision = 6L
                    )
                )
                first.outboxDao().insert(
                    OutboxEntity(
                        accountId = "acct-A",
                        operationId = "op-007",
                        noteId = "note-42",
                        revision = 7L,
                        bodySnapshot = "Họp nhóm lúc 09:00"
                    )
                )
            } finally {
                first.close()
            }

            val reopened = Room.databaseBuilder(
                context, NotesDatabase::class.java, name
            ).build()
            try {
                val note = reopened.noteDao()
                    .find("acct-A", "note-42")
                assertNotNull(note)
                assertEquals("Họp nhóm lúc 09:00", note?.body)
                assertEquals(7L, note?.localRevision)
                assertEquals(6L, note?.acknowledgedRevision)

                val operation = reopened.outboxDao()
                    .find("acct-A", "op-007")
                assertNotNull(operation)
                assertEquals(7L, operation?.revision)
                assertEquals("PENDING", operation?.state)
            } finally {
                reopened.close()
            }
        } finally {
            context.deleteDatabase(name)
        }
    }
}
```

**Giới hạn quan trọng:** ví dụ insert trực tiếp cả note và outbox để chuẩn bị fixture, **không đo** tính nguyên tử của `LocalNotesRepository.saveBody()`. Test transaction nên tạo note ban đầu rồi gọi repository, chặn/làm lỗi giữa các thao tác trong điều kiện có kiểm soát và kiểm tra rollback; process-kill test hai pha vẫn cần riêng.

### 13.4. Phụ thuộc Gradle cho test

Ví dụ các nhóm dependency AndroidX (chọn phiên bản tương thích với dự án thực):

```kotlin
// app/build.gradle.kts — chỉ là trích đoạn cấu hình.
dependencies {
    implementation("androidx.activity:activity-compose:<activity-version>")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:<lifecycle-version>")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:<lifecycle-version>")
    implementation("androidx.room:room-runtime:<room-version>")
    implementation("androidx.room:room-ktx:<room-version>")
    ksp("androidx.room:room-compiler:<room-version>")

    androidTestImplementation("androidx.compose.ui:ui-test-junit4:<compose-version>")
    debugImplementation("androidx.compose.ui:ui-test-manifest:<compose-version>")
    androidTestImplementation("androidx.test:core:<core-version>")
    androidTestImplementation("androidx.test.ext:junit:<junit-version>")
    androidTestImplementation("androidx.test:runner:<runner-version>")
}
```

Các ký hiệu `<...-version>` là **placeholder có chủ đích**, phải thay theo BOM/AGP/Compose/Room mà dự án đang dùng; mã này không build nguyên văn. Nếu dùng Compose BOM, version của Compose artifacts có thể được quản lý qua BOM thay vì ghi riêng từng library. Một số test cần test manifest khai báo Activity probe và setup Room/DI fixture; không thể copy một class test vào project khác mà không có app Activity/route tương ứng rồi mong chạy ngay.

### 13.5. Độ ổn định test: tránh sleep cố định

Với Compose instrumented test, nên dùng:

- `composeRule.waitForIdle()` cho thao tác Compose đang ở trạng thái idling được theo dõi.
- `composeRule.waitUntil(timeoutMillis=...)` với điều kiện **observable, có deadline** khi đợi orientation/configuration cụ thể.
- Idling resource/test dispatcher cho repository/network fake có thể kiểm soát.
- Room assertion theo `Flow.first()` hoặc query sau khi thấy Save committed, thay vì đợi một khoảng thời gian đoán.

Tránh `Thread.sleep(3000)` rồi tuyên bố database đã commit; máy CI chậm/nhanh khác nhau và WorkManager có quota/constraints riêng. Khi test timeout, ghi là **không đạt điều kiện chờ** cùng log/WorkInfo/PID, không chữa bằng cách tăng sleep vô hạn.

### 13.6. Chạy test trên nhiều cấu hình hợp lý

Khi dự án có Android emulator/thiết bị test, một ma trận có ích:

| Loại thiết bị | Điều cần quan sát |
| --- | --- |
| Điện thoại nhỏ portrait/landscape | TextField không bị bàn phím che, nút Save vẫn thao tác được. |
| Máy rộng/tablet | Layout adaptive không làm duplicate ViewModel/subscription. |
| Multi-window/split-screen | Window width khác orientation, UI không suy sai breakpoint. |
| Android cũ hơn target chính | Saved-state/Activity behavior được test theo API hỗ trợ. |
| Android mới có background restrictions | Process kill/work scheduling có điều kiện, không hứa realtime. |
| Thiết bị ít RAM | Process death dễ gặp hơn; đo UI restore và Room I/O. |
| Thiết bị chạy chậm | Không khóa main thread khi đọc/ghi Room lúc Activity recreate. |

Một bộ test báo cáo đầy đủ phải ghi **Android API level, test build, thiết bị/emulator, orientation/window size, application ID và thao tác thực tế**. Không cần đo mọi thiết bị trên thế giới, nhưng cũng không thể suy từ một emulator duy nhất rằng mọi OEM giống nhau.

## 14. Lỗi thường gặp khi coi rotation là process death

| Sai lầm | Hậu quả đối với kết luận | Cách kiểm tra hoặc sửa |
| --- | --- | --- |
| Xoay màn rồi báo “đã thử OS kill”. | Process có thể chưa từng chết; ViewModel cũ vẫn ở RAM. | Test riêng Home → kill khi eligible → xác minh PID. |
| Gọi `ActivityScenario.recreate()` rồi báo app sống qua low-memory. | Chỉ thử recreation trong cùng process. | Ghi tên test đúng; thêm external process-death test. |
| Dùng `StateRestorationTester` làm bằng chứng đã lưu Room. | Chỉ thử saved state trong Compose harness. | Query Room on-disk và test transaction. |
| Thấy `onCreate()` chạy lại rồi suy process mới. | onCreate chạy khi Activity mới trong process cũ. | Log PID/process instance và Activity instance. |
| Không log PID trước khi thử. | Không biết process cũ có biến mất thật không. | Thu thập PID trước và sau, kiểm tra biến cố. |
| Chạy `am kill` khi app còn foreground. | Hệ thống có thể không kill; test giả PASS. | Home trước, xác nhận PID cũ mất; nếu không thì INCONCLUSIVE. |
| Thay `am kill` bằng `am force-stop` để chắc chắn process chết. | Đổi từ system-kill test sang package stopped test. | Giữ hai ca độc lập, ghi đúng lệnh/hành động. |
| Dùng Developer options Don't keep activities để mô phỏng OS kill. | Process và singleton có thể vẫn còn. | Test lifecycle Activity riêng; dùng PID để đo process death. |
| Vuốt Recents rồi mặc định bằng Force stop. | Chính sách task/process khác theo Android/OEM. | Ghi task action, PID, package state và cách restart. |
| Gọi `onDestroy()` để lưu ghi chú cuối. | Có thể không được gọi khi system kill. | Commit Room trước thông điệp “Đã lưu”. |
| Đặt toàn bộ draft trong `remember`. | Mất khi composition bị dựng lại. | `rememberSaveable`/SavedStateHandle cho state UI nhỏ; Room cho dữ liệu bền. |
| Nghĩ `rememberSaveable` giữ bản nháp qua mọi loại dừng. | Có thể không có saved-state snapshot. | Nếu draft bắt buộc bền, persist draft chủ đích vào DB. |
| Nghĩ ViewModel retained qua xoay tức là retained qua process death. | Mất mọi RAM ViewModel sau kill. | Tạo VM mới từ SavedStateHandle/Room rồi test. |
| Đẩy bitmap lớn vào SavedStateHandle. | Vượt giới hạn Bundle, lỗi/lãng phí bộ nhớ. | Lưu file nội bộ + Room metadata/URI quản lý đúng grant. |
| Gán `SavedLocally` ngay trong `onClick` trước transaction. | UI báo đã lưu nhưng process chết làm mất nội dung. | Trạng thái Saved chỉ sau transaction commit. |
| Bấm Save nhiều lần khi đang save. | Trùng revision/outbox, race backend. | Chặn double tap và thiết kế transaction/revision rõ. |
| ACK rev6 khiến rev7 hiển thị “Đã đồng bộ”. | Xóa sai trạng thái pending. | So sánh localRevision/acknowledgedRevision và outbox từng operation. |
| Xoay làm `LaunchedEffect(Unit)` gửi HTTP/INSERT mới. | Side effect bị lặp mỗi lần màn dựng lại. | Idempotency/repository gating, key có nghĩa và work phù hợp. |
| Test UI đọc fake repository trong RAM rồi gọi là durable. | Fake có thể giữ data nhờ cùng process. | Test Room on-disk qua process mới. |
| Đóng/mở database trong cùng process rồi gọi đó là process kill. | Chưa hề kết thúc process. | Ghi rõ disk-reopen test và tách external kill test. |
| Chỉ so sánh text trên màn sau reopen. | Text có thể đến từ saved state chứ không phải Room. | Query DB theo account/note/revision; đối chiếu UI riêng. |
| Bỏ qua accountId khi mở app mới. | Ghi chú/outbox A có thể xuất hiện ở B. | Session gating, query composite key, test logout/login. |
| Worker tự gửi lại cùng note bằng operationId mới sau kill. | Server có thể nhận hai thao tác. | Outbox operationId bền + server idempotency. |
| Coi WorkInfo SUCCEEDED là server đã ACK. | Worker có thể chỉ hoàn tất lượt kiểm tra. | Quan sát ACK bền đúng revision trong Room/backend. |
| Không phân biệt user hủy task với OS kill. | Đòi restore saved state trong trường hợp không hứa. | Ghi thao tác và kịch bản riêng. |
| Xoay thành landscape nhưng thiết bị không đổi orientation. | Test thực ra chưa thử landscape. | Assert orientation thực; nếu bị chặn thì INCONCLUSIVE. |
| Assert landscape luôn có hai cột. | Sai trên split-screen/width nhỏ. | Test responsive layout theo usable width. |
| Test click tọa độ pixel cố định. | Flaky khi xoay, font scale hoặc đổi density. | Dùng Compose semantics/testTag và điều kiện observable. |
| Dùng `Thread.sleep` thay chờ trạng thái. | Test chậm và flake. | Idling resources, waitUntil, assertion Room/Flow. |
| Đổi nhiều biến cùng lúc: kill + clear storage + logout. | Không biết nguyên nhân dữ liệu mất. | Mỗi ca một biến cố, fixture và timestamps riêng. |
| Chỉ chạy test một lần khi may mắn PASS. | Race/cancellation không được phát hiện. | Chạy lặp trên CI và điều kiện máy khác, log failure rõ. |

### 14.1. Phân tích thất bại theo đúng tầng

```text
Sau xoay mất text trong TextField
  → Kiểm tra remember/rememberSaveable,
    ViewModel scope, SavedStateHandle và navigation.

Sau xoay text còn nhưng tạo hai outbox rows
  → Lỗi side effect/duplicate save, KHÔNG phải lỗi state restore.

Sau process kill UI không ở màn note-42
  → Kiểm tra task/back stack/route restoration;
    chưa đủ để nói Room mất ghi chú.

Sau process kill Room không còn revision 8 đã báo Saved
  → Kiểm tra transaction commit, thời điểm báo Saved,
    data clear/reset và database path.

Sau kill Room còn rev8 nhưng UI hiện rev7
  → Kiểm tra Flow/subscription/cache/đọc nhầm account,
    không tự viết lại Room.

Sau kill Room rev8 nhưng WorkManager chưa chạy
  → Kiểm tra constraints/quota/scheduler và reconciliation,
    KHÔNG xóa outbox đang pending.

PID không đổi sau am kill
  → Biến cố process death chưa được chứng minh:
    INCONCLUSIVE, không báo PASS.
```

### 14.2. Cách viết báo cáo test có thể kiểm toán

Một báo cáo ngắn, có thể chuyển cho người khác tái lập, nên có:

- **Mã case** (ví dụ U05 real rotation hoặc U16 saved-then-killed).
- **Thiết bị/API/targetSdk/build** và trạng thái multi-window/rotation lock.
- **Fixture trước biến cố**: account, note, body, revision, outbox.
- **Thao tác đúng**: xoay vật lý, ActivityScenario.recreate, Home + am kill, Settings Force stop...
- **Bằng chứng biến cố xảy ra**: orientation đổi hay PID/process instance đổi.
- **Kết quả thực tế sau**: UI semantics, Room rows, WorkInfo/backend ACK.
- **Kết luận PASS/FAIL/INCONCLUSIVE** và lý do có thể kiểm tra.

Không cần thu thập ảnh chụp màn hình chứa dữ liệu cá nhân; dùng tài khoản/nội dung giả trong môi trường test. Nếu một ca thiếu PID hoặc chứng cứ Room, báo thiếu và bổ sung ở lần kiểm thử hợp lệ sau, không suy từ cảm giác rằng “app vẫn chạy”.

## 15. Bài thực hành: cùng một ghi chú, nhiều biến cố khác nhau

**Đề bài.** Bạn đang kiểm thử một màn Compose chỉnh sửa ghi chú trên ứng dụng Android dùng ViewModel, SavedStateHandle, Room và WorkManager. Ban đầu Room của `acct-A` có:

| Trường | Giá trị đầu ca |
| --- | --- |
| Note ID | `note-42` |
| Title | “Kế hoạch tuần” |
| Body đã commit | “Họp nhóm lúc 09:00” |
| localRevision | **7** |
| acknowledgedRevision | **6** |
| Outbox | `op-007`, revision **7**, `PENDING` |
| UI draft trước thao tác | “Họp nhóm lúc 10:00” (chưa Save) |
| Mạng/server | Chưa có ACK mới cho revision 7 |
| Account đang đăng nhập | `acct-A` |

**Quy ước:** các ca A–H **độc lập**, phải reset lại đúng fixture cho mỗi ca. Chỉ ca nào ghi “nhấn Save” mới thay đổi Room; khi Save thành công, repository tăng `localRevision` lên **8**, tạo một operation mới cho revision 8 và không tự tăng `acknowledgedRevision`. Nếu không có thông báo backend khác, ACK vẫn là **6**.

### 15.1. Ca A — Xoay màn hình, chưa bấm Save

User đang nhìn note-42, draft 10:00 có trong ViewModel/SavedStateHandle, phần “Chi tiết” đang mở bằng `rememberSaveable`. User xoay portrait sang landscape, Android recreate Activity trong **cùng process** và ViewModel vẫn đúng scope.

**Câu hỏi:**

1. Nên quan sát PID, Activity instance và ViewModel instance thay đổi thế nào?
2. Draft 10:00 có thể còn không? Vì sao?
3. Body trong Room đã thay đổi từ 09:00 sang 10:00 chưa?
4. localRevision/ACK/outbox phải có giá trị gì sau xoay?
5. Có được đánh dấu “system process death PASS” chỉ từ ca này không?
6. Tại sao test layout landscape cần xác minh orientation/window width thực?

### 15.2. Ca B — ActivityScenario.recreate chứ không xoay

Độc lập với A: test instrumented gọi `scenario.recreate()` nhưng thiết bị vẫn portrait, không có system kill.

**Câu hỏi:**

1. Test này chứng minh gì về lifecycle và ViewModel?
2. Nó có chứng minh UI đã chạy trên layout landscape không?
3. Nó có chứng minh process cũ bị hệ thống thu hồi không?
4. Ngoài `recreate()` cần một test nào nếu yêu cầu sản phẩm là “UI responsive khi xoay thật”?

### 15.3. Ca C — System kill sau khi Home, draft chưa Save

Độc lập với A/B: user nhập 10:00 nhưng **không Save**, bấm Home rồi test driver chạy `adb shell am kill com.example.notes` trong lúc app đủ điều kiện. PID cũ đã được xác minh **biến mất**. User mở app lại, process mới được tạo.

**Câu hỏi:**

1. ViewModel instance cũ có tồn tại trong process mới không?
2. Body/revision/outbox đã commit trong Room phải như thế nào?
3. Draft 10:00 bắt buộc được phục hồi không? Điều kiện nào có thể giúp restore nó?
4. Nếu app hiển thị body 09:00 sau restart, đó có nhất thiết là lỗi mất ghi chú không?
5. Vì sao không được nói “mọi thay đổi đã lưu” khi user chưa bấm Save?

### 15.4. Ca D — System kill sau khi Save revision 8 đã commit

Độc lập với A–C: user gõ 10:00 và bấm Save. UI đã nhận kết quả transaction và hiển thị **“Đã lưu trên thiết bị”**. Room có body 10:00, revision **8**, ACK vẫn **6** và outbox có operation mới cho revision 8. Sau đó Home → system kill nền, PID cũ biến mất.

**Câu hỏi:**

1. Body/revision trong Room phải là gì khi process mới mở lại?
2. Có được để ACK tự thành 8 vì UI hiện “Đã lưu” không?
3. WorkManager có được tạo operationId mới cho cùng request chỉ vì app restart không?
4. Nếu UI hiển thị rev7 nhưng Room chứa rev8, nghi ngờ tầng nào?
5. Nếu Room chỉ còn rev7 nhưng UI đã xác nhận commit rev8 trước kill, có phải FAIL không?

### 15.5. Ca E — ADB kill không thực sự giết process

Độc lập với A–D: user chạy `adb shell am kill` khi app vẫn foreground. Lệnh trả thành công về shell, nhưng PID của process **không thay đổi**. User bấm xoay, màn vẫn còn draft.

**Câu hỏi:**

1. Có được đánh dấu PASS cho process-death test không?
2. Lệnh ADB trả exit code 0 có đủ chứng minh Android kill process không?
3. Có nên chạy `am force-stop` ngay trong cùng case rồi đổi tên case thành system kill không?
4. Cần ghi kết quả gì và sửa setup ra sao ở một lần test hợp lệ khác?

### 15.6. Ca F — Force stop riêng với Room đã commit

Độc lập với A–E: app có revision 7 đã commit. Người dùng dùng **Settings Force stop**, không Clear storage, rồi chưa mở lại app.

**Câu hỏi:**

1. Có nên kỳ vọng WorkManager tự chạy ngay khi package vẫn stopped không?
2. SavedStateHandle của draft chưa commit có được bảo đảm phục hồi sau hành động này không?
3. Sau khi user mở app hợp lệ, dữ liệu Room đã commit phải còn không?
4. Vì sao không được báo đây là một test rotation hoặc system kill thông thường?
5. Khi khôi phục, app có được gửi note-42 bằng token của `acct-B` không?

### 15.7. Ca G — Dữ liệu đúng nhưng UI và WorkManager sai

Độc lập với A–F: sau system kill, Room vẫn có rev7/body 09:00 và op-007. Nhưng ViewModel mới hiển thị “Đã đồng bộ”, và worker tạo **op-008** với body 09:00 chỉ vì khởi động lại, trong khi backend chưa ACK rev7.

**Câu hỏi:**

1. Room có bị mất dữ liệu không?
2. UI “Đã đồng bộ” có chính xác không?
3. Operation mới có thể gây hậu quả gì nếu backend đã nhận op-007 trước kill nhưng client chưa biết?
4. Lỗi nằm chủ yếu ở Compose layout hay repository/sync policy?
5. Cần thêm assertions nào vào U19 để phát hiện?

### 15.8. Ca H — Đổi tài khoản sau khi process chết

Độc lập với A–G: sau system kill của một process có Room account A, user mở app và đăng nhập `acct-B`. Cả A và B đều có thể dùng `noteId="note-42"` nhưng nội dung khác nhau.

**Câu hỏi:**

1. DAO truy vấn theo chỉ `noteId` có rủi ro gì?
2. ViewModel nên lấy accountId từ đâu?
3. Có được dùng `SavedStateHandle["accountId"]` từ phiên A làm quyền truy cập sau khi B login không?
4. Outbox op-007 của A có được tự gửi với bearer token B không?
5. Nếu B thấy ghi chú A sau restart, test phải kết luận gì?

### 15.9. Gợi ý tự đối chiếu

| Ca | Kết luận mong đợi |
| --- | --- |
| A — Xoay thật | Thường PID và VM scope giữ, Activity/composition tạo lại; draft có thể còn theo VM/SavedStateHandle, details theo rememberSaveable. |
| A — Room | **09:00**, localRev **7**, ACK **6**, op-007 pending; chưa Save nên không đổi DB. |
| A — Không phải kill | Xoay cùng PID không chứng minh system process death. |
| A — Layout | Phải ghi orientation thật và usable width; landscape không bảo đảm expanded ở mọi thiết bị. |
| B — recreate | Kiểm tra lifecycle/VM retention trong cùng process; **không** thay orientation và **không** kill process. |
| B — cần thêm test | Xoay thiết bị thật + assert orientation/layout riêng. |
| C — process mới | ViewModel cũ mất; process mới tạo VM mới, đọc Room. |
| C — Room | Vẫn **09:00**, rev **7**, ACK **6**, op-007 pending. |
| C — Draft | 10:00 restore được nếu saved-state snapshot hợp lệ; **không bắt buộc** khi chưa commit. |
| D — Save rồi kill | Room phải còn **10:00**, rev **8**, ACK **6**, outbox rev8; không duplicate operation. |
| D — UI sai | Room rev8 nhưng UI rev7 → kiểm tra Flow/cache/session/snapshot trong ViewModel. |
| D — Mất commit | UI đã báo Saved sau commit mà Room mất rev8 (không Clear storage) → **FAIL**. |
| E — Kill không xảy ra | **INCONCLUSIVE**, vì PID cũ vẫn còn; không gọi force-stop để đổi tên test. |
| F — Force stop | Package stopped không tự được phục hồi bằng WorkManager/broadcast thông thường; saved state không bảo đảm. |
| F — Room | Đã commit vẫn còn khi user mở lại, miễn không Clear storage/uninstall; chỉ sync theo đúng account. |
| G — UI sync | ACK 6 thấp hơn localRev7 → “Chờ đồng bộ”, không “Đã đồng bộ”. |
| G — Duplicate op | Gửi request mới có thể tạo hiệu ứng trùng; retry/đối soát cùng operationId và backend idempotency. |
| H — Scope | DAO phải lọc `(accountId,noteId)` và session có xác minh; không tin accountId từ saved state cũ làm quyền. |
| H — Outbox A | Không gửi bằng token B; B thấy note A là **FAIL về cô lập dữ liệu**. |

### 15.10. Checklist kết thúc phép thử

1. Có **một mục tiêu rõ**: UI rotation, Activity recreation hay system process death.
2. Ghi đúng **biến cố thật** và thiết bị/Android API/build; không trộn Home, Recents, Force stop và OS kill.
3. Xác minh xoay bằng **orientation/configuration thực**, không chỉ nút “rotate” đã được bấm.
4. Xác minh process death bằng **PID/process instance**, không chỉ Activity onCreate chạy lại.
5. Phân biệt ViewModel retain qua config với ViewModel mới sau process kill.
6. Không dựa `onDestroy()` hoặc SavedStateHandle như cơ chế lưu dữ liệu duy nhất.
7. Chỉ báo “Đã lưu trên thiết bị” sau Room commit **note + outbox**.
8. Kiểm tra note body/revision/account và operation ID trong **Room on-disk** sau restart.
9. Nếu draft chưa Save, chỉ kỳ vọng restore **khi Android có saved state thích hợp**; muốn bảo đảm thì persist draft riêng.
10. Không coi WorkManager work đã enqueue hoặc SUCCEEDED là ACK server.
11. Chống duplicate HTTP operation và không gửi dữ liệu A với token B.
12. Dùng Compose semantics/testTag và điều kiện chờ xác định, tránh click tọa độ/sleep cố định.
13. Dùng fixture độc lập, không để ca lưu revision 8 ảnh hưởng ca kỳ vọng revision 7.
14. Ghi **PASS/FAIL/INCONCLUSIVE** theo bằng chứng, không báo PASS khi quá trình kill không xảy ra.
15. Không xóa app-private storage trong một phép thử cần chứng minh dữ liệu sống qua process death.

### 15.11. Tài liệu nền tảng để đối chiếu theo Android/Compose version

- [Android Developers — Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle): khác biệt lifecycle Activity và process.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): ViewModel, saved state và dữ liệu bền.
- [Android Developers — Compose state restoration](https://developer.android.com/develop/ui/compose/state): `remember`, `rememberSaveable` và state hoisting.
- [Android Developers — Test Compose UI](https://developer.android.com/develop/ui/compose/testing): semantics, ComposeTestRule và test setup.
- [Android Developers — ActivityScenario](https://developer.android.com/guide/components/activities/testing): test Activity lifecycle/recreation.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): database trên disk, transaction và Flow.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): scheduler/retry của công việc nền.
- [Android Developers — Processes and app lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle): khi hệ thống có thể loại process.

**Kết luận:** **xoay màn hình và hệ thống hủy tiến trình là hai phép thử khác nhau**. Xoay thông thường làm Activity và Compose UI được tạo lại trong cùng process, nên ViewModel vẫn có thể giữ draft trong RAM. System process death xóa ViewModel và mọi state chỉ ở RAM; app phải dựng lại UI từ saved state **khi được cung cấp** và từ dữ liệu **đã commit trong Room**. Vì vậy, hãy dùng `StateRestorationTester` và `ActivityScenario.recreate()` để thử restoration/recreation, dùng thiết bị xoay thật để thử orientation/layout, rồi dùng một kịch bản **hai pha có xác minh PID** để thử process death. Với ứng dụng sổ tay offline-first, kết quả quan trọng nhất không phải “màn vẫn hiện”, mà là **ghi chú, revision, outbox và quyền sở hữu tài khoản còn đúng**, không mất nội dung đã báo lưu và không tự xác nhận đồng bộ khi server chưa ACK.
