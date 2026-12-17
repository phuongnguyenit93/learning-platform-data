# Dùng rememberUpdatedState để cập nhật callback mà vẫn giữ hiệu ứng đang chạy

> **Học phần:** Trạng thái Compose  
> **Phạm vi:** Module `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức UI bằng ViewModel và luồng dữ liệu, lưu trữ Room, đồng bộ khi offline bằng WorkManager, kiểm thử trên thiết bị và đo hiệu năng. Bài này tập trung vào cơ chế cập nhật callback cho `LaunchedEffect` và `DisposableEffect` mà không phải khởi động lại hiệu ứng.

## 1. Bài toán: callback thay đổi trong lúc hiệu ứng đang chờ

Giả sử màn hình chào có bộ đếm ba giây trước khi chuyển sang màn hình tiếp theo. Một composable nhận callback `onTimeout` từ màn hình cha. Màn hình cha có thể **recompose** và truyền callback mới trong lúc bộ đếm vẫn đang chạy. Ta cần đồng thời thỏa mãn hai yêu cầu:

1. **Không đặt lại thời gian đếm** chỉ vì hàm callback được thay thế.
2. **Gọi callback mới nhất** khi hết thời gian, không gọi một hàm cũ đang giữ dữ liệu hoặc đối tượng điều hướng đã thay đổi.

Nếu đưa `onTimeout` vào key của `LaunchedEffect`, thay đổi callback có thể khiến coroutine cũ bị hủy và đếm lại từ đầu. Nếu dùng `LaunchedEffect(Unit)` nhưng trực tiếp gọi `onTimeout` trong coroutine, hiệu ứng không khởi động lại, song có thể giữ **callback cũ tại thời điểm khởi chạy**.

`rememberUpdatedState` giải quyết đúng trường hợp này: giữ một đối tượng `State` ổn định cho hiệu ứng đang chạy, còn `value` của đối tượng ấy được cập nhật khi composition nhận giá trị mới.

**Kết quả mong muốn:** hiệu ứng tiếp tục theo vòng đời và key của nó, nhưng tại thời điểm cần gọi callback sẽ đọc phiên bản mới nhất.

## 2. Ba khái niệm cần phân biệt

| Khái niệm | Vai trò | Điều dễ nhầm |
|---|---|---|
| **Recomposition** | Compose tính toán lại nội dung composable khi đầu vào/trạng thái thay đổi. | Recomposition không có nghĩa là hủy và chạy lại mọi hiệu ứng. |
| **Effect key** | Quyết định danh tính một `LaunchedEffect` hoặc `DisposableEffect`. | Key thay đổi thường dẫn đến hủy/dọn dẹp và khởi chạy hiệu ứng mới. |
| **`rememberUpdatedState(newValue)`** | Giữ một `State<T>` và cập nhật `value` khi composable nhận `newValue` mới. | Nó **không** thay key, không tự kích hoạt lại hiệu ứng và không biến callback thành một công việc mới. |

Một mô hình đơn giản:

```mermaid
sequenceDiagram
    participant Parent as Composable cha
    participant Child as Composable con
    participant Effect as LaunchedEffect cố định
    Parent->>Child: onTimeout = callback A
    Child->>Effect: Bắt đầu delay(3000)
    Parent->>Child: Recompose, onTimeout = callback B
    Note over Child: rememberUpdatedState.value = callback B
    Note over Effect: Coroutine tiếp tục chờ, không reset
    Effect->>Child: Đọc State.value sau delay
    Child-->>Parent: Gọi callback B
```

Sơ đồ thể hiện trường hợp **key không đổi và composable vẫn còn trong composition**. Nếu key thay đổi, composable rời composition hoặc scope chứa hiệu ứng bị hủy, một vòng đời hiệu ứng khác sẽ áp dụng.

## 3. API và cách hoạt động

API thường dùng:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.State
import androidx.compose.runtime.rememberUpdatedState

@Composable
fun <T> latestValue(value: T): State<T> =
    rememberUpdatedState(newValue = value)
```

Hàm `rememberUpdatedState` trả về `State<T>`. Khi composable được gọi lại với `newValue` khác, **đối tượng State đã nhớ được giữ lại trong cùng vị trí composition**, và nội dung của nó được cập nhật. Hiệu ứng lâu sống có thể giữ tham chiếu đến State đó rồi đọc `state.value` tại thời điểm cần sử dụng.

Có hai cách truy cập thông dụng:

```kotlin
// Dạng giữ đối tượng State: rõ thời điểm đọc value.
val latestCallback = rememberUpdatedState(onTimeout)
LaunchedEffect(Unit) {
    delay(3_000)
    latestCallback.value()
}

// Dạng delegate: ngắn gọn, cùng bản chất.
val currentOnTimeout by rememberUpdatedState(onTimeout)
LaunchedEffect(Unit) {
    delay(3_000)
    currentOnTimeout()
}
```

Các đoạn trên giả định nằm trong thân `@Composable` và đã import `LaunchedEffect`, `delay` cùng `getValue` nếu dùng cú pháp `by`. Dạng `latestCallback.value()` thường dễ giải thích hơn vì thấy rõ callback được **đọc khi gọi**.

Điểm quan trọng: `rememberUpdatedState` không làm callback luôn mang cùng một identity. Nó lưu **giá trị callback mới** trong một đối tượng State có danh tính ổn định. Không dùng nó để ngăn mọi recomposition hoặc để che giấu thay đổi dữ liệu đáng lẽ phải khởi động lại hiệu ứng.

## 4. Hai cách viết tưởng hợp lý nhưng sai yêu cầu

### 4.1. Đưa callback vào key: có thể đếm lại từ đầu

```kotlin
@Composable
fun RestartingTimeout(onTimeout: () -> Unit) {
    LaunchedEffect(onTimeout) {
        delay(3_000)
        onTimeout()
    }
}
```

`LaunchedEffect(onTimeout)` dùng chính callback làm key. Khi giá trị key đổi theo phép so sánh của Compose, hiệu ứng cũ bị hủy và hiệu ứng mới bắt đầu đếm lại. Với callback lambda được tạo mới từ cha, điều này có thể xảy ra trong những lần recomposition.

**Chỉ dùng cách này nếu nghiệp vụ thực sự muốn đặt lại thời gian khi callback đổi.** Chẳng hạn callback là tín hiệu thay đổi **định danh tác vụ**, và khởi động lại là hành vi mong muốn. Khi chỉ thay thế phần xử lý sau khi đếm, callback không nên là key.

### 4.2. Key cố định nhưng giữ callback cũ

```kotlin
@Composable
fun PotentiallyStaleTimeout(onTimeout: () -> Unit) {
    LaunchedEffect(Unit) {
        delay(3_000)
        onTimeout() // Có thể là callback ở lần effect bắt đầu.
    }
}
```

`LaunchedEffect(Unit)` không được khởi động lại chỉ vì recomposition, nhưng coroutine vẫn có thể dùng giá trị `onTimeout` mà nó đã capture khi bắt đầu. Nếu callback đóng trên dữ liệu từ cha, kết quả có thể không còn đúng với UI đang hiển thị.

Một cách sửa thiếu hiệu quả là “thêm mọi tham số vào key”. Hướng đó giải quyết callback cũ bằng cách **hủy công việc đang chạy**, trái với yêu cầu giữ hiệu ứng.

### 4.3. Cách đúng cho bộ đếm không được reset

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.rememberUpdatedState
import kotlinx.coroutines.delay

@Composable
fun DelayedNavigation(onTimeout: () -> Unit) {
    val latestOnTimeout = rememberUpdatedState(onTimeout)

    LaunchedEffect(Unit) {
        delay(3_000)
        latestOnTimeout.value()
    }
}
```

Với cùng một lần xuất hiện trong composition:

- Lần đầu: `latestOnTimeout.value` là callback A; coroutine bắt đầu delay.
- Sau 1 giây: cha recompose với callback B; `State.value` được cập nhật.
- Đến giây thứ 3: coroutine đọc `latestOnTimeout.value` và gọi B.
- Không tạo lại bộ đếm chỉ để cập nhật callback.

Trong thực tế, `LaunchedEffect(Unit)` **vẫn bị hủy khi composable rời composition** và sẽ chạy lại nếu composable xuất hiện trở lại. “Giữ hiệu ứng đang chạy” nghĩa là **không reset vì thay đổi callback**, không có nghĩa chạy vĩnh viễn.

## 5. Chọn effect key theo danh tính của công việc

Ví dụ ứng dụng học Android có màn hình đọc một bài học. Khi người dùng ở màn hình 30 giây, app cần phát sự kiện `onReadingTimeReached(lessonId)`. Callback có thể được cha thay thế khi điều hướng thay đổi, nhưng đổi **bài học** phải đặt lại đồng hồ.

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.rememberUpdatedState
import kotlinx.coroutines.delay

@Composable
fun ReadingMilestone(
    lessonId: Long,
    onReadingTimeReached: (Long) -> Unit
) {
    val latestOnReached = rememberUpdatedState(onReadingTimeReached)

    LaunchedEffect(lessonId) {
        delay(30_000)
        latestOnReached.value(lessonId)
    }
}
```

**Vì sao key là `lessonId`?** Công việc “đếm thời gian xem bài” thuộc về **một bài cụ thể**. Khi đổi ID, Compose hủy effect cũ, khởi chạy effect mới và đếm lại từ đầu. Trong khi đó, thay callback nhưng giữ ID không làm mất thời gian đã chờ.

Bảng ra quyết định:

| Điều thay đổi | Hành vi yêu cầu | Đưa vào key? |
|---|---|---|
| `lessonId` đổi | Bắt đầu đếm cho bài mới. | Có. |
| `onReadingTimeReached` đổi | Giữ mốc 30 giây nhưng dùng handler mới nhất. | Không; dùng `rememberUpdatedState`. |
| Thời lượng mốc `durationMillis` đổi và sản phẩm muốn đếm lại | Đếm lại theo thời lượng mới. | Có, thêm `durationMillis`. |
| Thời lượng mốc đổi nhưng sản phẩm muốn giữ hạn chót ban đầu | Không reset bộ đếm đã lập. | Phải xác định rõ semantics trước khi chọn key/giá trị cập nhật. |
| Composable bị xóa khỏi UI | Hủy hiệu ứng gắn với UI. | Compose tự hủy, bất kể callback. |

Nguyên tắc: **key biểu diễn thứ làm thay đổi danh tính hoặc vòng đời công việc**; `rememberUpdatedState` dùng cho **tham số mới nhất phải đọc khi công việc vẫn tiếp tục**.

### Đừng dùng key cố định để che giấu một thay đổi quan trọng

Nếu source `lessonId` đổi mà vẫn viết `LaunchedEffect(Unit)`, bộ đếm có thể tiếp tục cho bài cũ và gọi callback với ID cũ. `rememberUpdatedState(lessonId)` chỉ cho phép đọc ID mới, nhưng **không tự quyết định có cần reset thời gian**. Với yêu cầu tính thời gian theo từng bài, key phải đổi theo ID.

## 6. Ví dụ DisposableEffect: cập nhật callback mà không đăng ký listener lại

`LaunchedEffect` thường chạy coroutine. `DisposableEffect` được dùng khi cần **đăng ký tài nguyên/listener** và dọn dẹp ở thời điểm key đổi hoặc composable rời composition.

Giả sử muốn theo dõi `ON_RESUME` của lifecycle owner. Callback `onResume` có thể thay đổi trong các lần recomposition, nhưng lifecycle observer không cần bị gỡ và đăng ký lại chỉ vì callback thay đổi.

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.rememberUpdatedState
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner

@Composable
fun ReportResume(onResume: () -> Unit) {
    val lifecycleOwner = LocalLifecycleOwner.current
    val latestOnResume = rememberUpdatedState(onResume)

    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME) {
                latestOnResume.value()
            }
        }

        lifecycleOwner.lifecycle.addObserver(observer)

        onDispose {
            lifecycleOwner.lifecycle.removeObserver(observer)
        }
    }
}
```

**Giải thích:**

1. `lifecycleOwner` là **key có ý nghĩa**: nếu owner thay đổi, phải chuyển việc đăng ký observer sang owner mới.
2. `latestOnResume` giữ tham chiếu đến callback gần nhất sau khi cha recompose.
3. `DisposableEffect` không gỡ/đăng ký lại listener vì callback đổi; observer cũ gọi `latestOnResume.value()` vào đúng thời điểm phát sự kiện.
4. Khi composable rời composition hoặc `lifecycleOwner` đổi, `onDispose` gỡ observer để tránh giữ tham chiếu hoặc gọi callback sau khi listener không còn thuộc màn hình.

Đừng gắn callback thành key theo thói quen:

```kotlin
// Không tối ưu nếu chỉ muốn thay handler mà không thay listener.
DisposableEffect(lifecycleOwner, onResume) {
    val observer = LifecycleEventObserver { _, event ->
        if (event == Lifecycle.Event.ON_RESUME) onResume()
    }
    lifecycleOwner.lifecycle.addObserver(observer)
    onDispose { lifecycleOwner.lifecycle.removeObserver(observer) }
}
```

Mã này **không tự sai**: việc thay callback dẫn tới gỡ observer cũ và đăng ký observer mới là đúng cơ chế của `DisposableEffect`. Tuy nhiên, nếu việc đăng ký tốn tài nguyên hoặc có tác động phụ, dùng `rememberUpdatedState` sẽ giữ ổn định registration trong khi cập nhật phần xử lý.

## 7. Với Flow: giữ subscription, đổi callback nhận dữ liệu

Một màn hình có thể quan sát một `Flow` phát tín hiệu thời gian thực trong suốt thời gian xuất hiện. Nếu đối tượng nguồn không đổi, nhưng callback nhận sự kiện từ cha đổi, ta thường muốn giữ subscription hiện tại.

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.rememberUpdatedState
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.collect

data class LessonUpdate(val lessonId: Long, val completed: Boolean)

@Composable
fun ObserveLessonUpdates(
    updates: Flow<LessonUpdate>,
    onUpdate: (LessonUpdate) -> Unit
) {
    val latestOnUpdate = rememberUpdatedState(onUpdate)

    LaunchedEffect(updates) {
        updates.collect { update ->
            latestOnUpdate.value(update)
        }
    }
}
```

Khi `onUpdate` đổi nhưng `updates` (key) không đổi, collector vẫn được duy trì và gọi callback mới khi Flow phát sự kiện tiếp theo. Khi **nguồn Flow đổi**, `LaunchedEffect(updates)` hủy collector cũ và collect nguồn mới.

Đây là ví dụ dành cho một hiệu ứng cần **thực thi callback ngoài UI theo sự kiện của nguồn**. Nếu mục đích là **hiển thị trạng thái Flow** trên Compose, nên thu thập qua `collectAsStateWithLifecycle()` (với `StateFlow` hoặc Flow phù hợp), rồi truyền state xuống UI. Không dùng một callback effect chỉ để sao chép dữ liệu `Flow` vào một `mutableStateOf` khác nếu không có lý do kiến trúc.

Nếu nhiều composable cần chung một cold Flow upstream tốn kém, cân nhắc chia sẻ trong ViewModel bằng `stateIn` với scope và `SharingStarted` phù hợp. `rememberUpdatedState` chỉ cập nhật giá trị callback cho hiệu ứng, **không chia sẻ nguồn Flow**.

## 8. Mối quan hệ với ViewModel, Room và WorkManager

Trong ứng dụng Android, ba khái niệm này phục vụ các tầng khác nhau:

| Thành phần | Vai trò | Liên hệ với rememberUpdatedState |
|---|---|---|
| `rememberUpdatedState` | Giúp effect trong composition đọc callback/giá trị hiện tại. | Đúng khi effect sống qua nhiều recomposition. |
| `LaunchedEffect` | Chạy coroutine gắn với một vị trí composition và các key. | Có thể đọc callback mới qua State mà không restart. |
| `DisposableEffect` | Đăng ký/dọn dẹp listener, resource gắn với composition. | Observer ổn định vẫn gọi handler mới. |
| `ViewModel` + `viewModelScope` | Điều phối nghiệp vụ và trạng thái màn hình qua vòng đời ViewModel. | Không cần chuyển công việc nghiệp vụ dài hạn vào một effect chỉ để cập nhật callback. |
| `Room` | Lưu và truy vấn dữ liệu bền vững, có DAO `suspend`/`Flow`. | Không thay đổi vì callback UI; trạng thái từ Room đi qua repository/ViewModel. |
| `WorkManager` | Lên lịch công việc nền đáp ứng điều kiện, retry khi cần. | Không thay thế bằng `LaunchedEffect` nếu việc phải tiếp tục sau khi màn hình biến mất. |

Ví dụ: người dùng hoàn thành bài học, ViewModel lưu tiến độ vào Room; WorkManager đồng bộ khi mạng trở lại. Một hiệu ứng trên Compose có thể báo **đã đọc đủ thời gian** thông qua callback mới nhất, nhưng việc **ghi nhận sự kiện chính xác một lần, lưu dữ liệu và đồng bộ bền vững** phải được xử lý trong tầng nghiệp vụ.

Một callback dùng trong UI có thể gọi ViewModel:

```kotlin
@Composable
fun ReadingScreen(
    lessonId: Long,
    viewModel: ReadingViewModel
) {
    ReadingMilestone(
        lessonId = lessonId,
        onReadingTimeReached = { reachedId ->
            viewModel.markTimeReached(reachedId)
        }
    )
}
```

Ở ví dụ này, `ReadingViewModel` được giả định có hàm `markTimeReached(id: Long)` thực hiện cập nhật trạng thái phù hợp; việc xử lý Room/WorkManager được triển khai ở repository và worker. Callback có thể được tái tạo qua recomposition, nhưng timer trong `ReadingMilestone` không reset chỉ vì callback ấy đổi.

**Quan trọng:** nếu sự kiện “đã đọc đủ thời gian” cần được tính chính xác kể cả khi ứng dụng về nền, màn hình bị hủy hoặc tiến trình bị kill, một bộ đếm trong `LaunchedEffect` không cung cấp bảo đảm đó. Cần thiết kế dựa trên thời gian thực tế, lưu mốc bền vững và các thành phần nền phù hợp với yêu cầu, chứ không chỉ dựa vào `rememberUpdatedState`.

## 9. Không phải chỗ nào có callback cũng cần rememberUpdatedState

Ví dụ thông thường:

```kotlin
@Composable
fun SaveButton(onSave: () -> Unit) {
    Button(onClick = onSave) {
        Text("Lưu")
    }
}
```

Trong trường hợp này, Compose cập nhật tham số callback khi recompose; không có **coroutine/listener lâu sống** cần giữ một State chứa callback mới nhất. Thêm `rememberUpdatedState` chỉ làm mã dài và khó hiểu.

Mẫu `rememberUpdatedState` hữu ích khi **tất cả** đặc điểm sau có mặt:

- Có một **hiệu ứng dài hơn một lần composition** đang chờ, thu thập hoặc đăng ký callback.
- Thay đổi tham số/callback **không phải** lý do để hủy và chạy lại hiệu ứng.
- Hiệu ứng cần **đọc giá trị mới** tại thời điểm thực hiện công việc, thay vì dùng snapshot ban đầu.

Nếu logic thật sự phải chạy lại khi dữ liệu đổi, dùng **effect key**. Nếu dữ liệu chỉ là state được trình bày trên UI, đọc state như bình thường. Nếu công việc phải sống ngoài vòng đời composable, cân nhắc ViewModel/WorkManager.

## 10. Những giới hạn và hiểu lầm thường gặp

### 10.1. Không làm việc ngoài vòng đời effect

`rememberUpdatedState` không giữ `LaunchedEffect` sống sau khi composable rời composition. Khi effect bị hủy, các hàm suspend có hỗ trợ cancellation như `delay` thường dừng; listener trong `DisposableEffect` được gỡ khi `onDispose` chạy.

Nếu dùng `GlobalScope` hoặc thread tùy tiện ngoài composition, việc đọc State không tự tạo hành vi cleanup và lifecycle đúng. Không dùng một callback được cập nhật để hợp thức hóa công việc không có scope sở hữu.

### 10.2. Callback mới nhất chỉ được biết khi composition cập nhật

Khi cha truyền callback mới và Compose thực hiện recomposition, `rememberUpdatedState` cập nhật State tương ứng. Nếu một giá trị bên ngoài thay đổi mà **không dẫn đến composition nhận giá trị mới**, State của `rememberUpdatedState` không tự biết thay đổi đó.

Nếu callback đang thực thi rồi mới có callback khác, thay đổi đến sau **không quay ngược** lời gọi đã thực hiện. Mục đích là đọc giá trị mới tại thời điểm gọi trong hiệu ứng, không cung cấp cơ chế thu hồi lời gọi.

### 10.3. Đừng chụp snapshot quá sớm trong coroutine

```kotlin
@Composable
fun WrongSnapshot(onTimeout: () -> Unit) {
    val latest = rememberUpdatedState(onTimeout)
    LaunchedEffect(Unit) {
        val captured = latest.value // Đọc quá sớm!
        delay(3_000)
        captured()                 // Có thể gọi callback cũ.
    }
}
```

Việc đọc `latest.value` **trước** delay đã biến nó thành biến cục bộ chỉ chứa callback lúc đầu. Hãy đọc **sau** khi chờ:

```kotlin
@Composable
fun CorrectRead(onTimeout: () -> Unit) {
    val latest = rememberUpdatedState(onTimeout)
    LaunchedEffect(Unit) {
        delay(3_000)
        latest.value() // Đọc vào đúng thời điểm cần dùng.
    }
}
```

Tương tự, nếu một listener cần giữ reference đến State, hãy để callback bên trong listener đọc `latest.value` mỗi lần sự kiện đến.

### 10.4. Không dùng để giấu việc thay đổi nguồn công việc

Nếu tham số `userId` thay đổi, mà effect phải hủy tác vụ tải người cũ và tải người mới, `LaunchedEffect(userId)` là đúng. Thay bằng `rememberUpdatedState(userId)` với `LaunchedEffect(Unit)` có thể khiến tác vụ cũ tiếp tục làm sai người dùng.

### 10.5. Không phải công cụ đồng bộ đa luồng

`rememberUpdatedState` là API trạng thái thuộc hệ thống snapshot của Compose. Nó không phải hàng đợi sự kiện, khóa thread, transaction hay công cụ đảm bảo thứ tự của các callback từ những nguồn tùy ý. Việc quan sát và gọi API UI phải tuân thủ quy tắc luồng của thư viện và lifecycle Android.

## 11. Kiểm thử hành vi khi callback thay đổi

Để tránh một kiểm thử chỉ xác nhận ví dụ đơn giản chạy được, hãy kiểm tra **cả tính không restart và việc gọi callback mới nhất**.

Giả sử `DelayedNavigation` dùng `delay(3_000)`:

| Kịch bản | Hành động | Kết quả mong đợi |
|---|---|---|
| Không thay đổi callback | Mở composable và chờ đủ 3 giây. | Callback A được gọi đúng một lần. |
| Thay callback ở giây thứ 1 | Cha recompose, truyền callback B. | Đến mốc khoảng 3 giây từ khi bắt đầu, gọi **B**, không gọi A. |
| Thay callback ở giây thứ 2,5 | Truyền callback C mà key không đổi. | Không đếm lại ba giây; gọi C ở mốc ban đầu. |
| Đổi `lessonId` ở giây thứ 1 | Dùng `ReadingMilestone(lessonId, ...)`. | Timer cũ bị hủy, timer mới bắt đầu cho ID mới. |
| Rời composition trước khi hết thời gian | Điều hướng khỏi màn hình. | Coroutine delay bị hủy; callback không được gọi bởi effect đã rời. |
| Recomposition không thay gì | Cha recompose nhiều lần. | Không tự sinh thêm timer hay callback. |
| Lifecycle owner đổi | Dùng `ReportResume`. | Observer cũ được tháo, observer mới được đăng ký vào owner mới. |

Với Compose UI test, có thể dùng `createComposeRule()` và đồng hồ kiểm thử (`mainClock`) để điều khiển thời gian hoạt ảnh/frame, kết hợp `waitForIdle()` hoặc cơ chế kiểm soát dispatcher tương ứng để xác nhận cả recomposition và việc hoàn tất coroutine. Việc `delay` được kiểm soát theo đồng hồ nào phụ thuộc môi trường test và dispatcher; cần cấu hình đồng bộ thay vì giả định mọi `delay` đều tự động chạy theo cùng một đồng hồ ảo.

**Cách kiểm thử callback bị thay:**

1. Tạo state ở cha quyết định callback A/B và một biến ghi nhận callback đã gọi.
2. Render `DelayedNavigation` với callback A.
3. Đưa thời gian tiến gần mốc gọi nhưng chưa kết thúc, rồi cập nhật state cha để callback chuyển sang B.
4. Đảm bảo recomposition đã được xử lý.
5. Tiếp tục thời gian đủ đến mốc ban đầu; xác nhận chỉ B được gọi **một lần**.
6. Nếu phiên bản dùng `LaunchedEffect(onTimeout)` đếm lại từ đầu, phép thử mốc ban đầu sẽ phát hiện lỗi.

Khi đo hiệu năng trên thiết bị, có thể ghi log thời điểm tạo và `onDispose` của observer hoặc thời điểm bắt đầu/hủy coroutine để tìm những lần đăng ký lại không cần thiết. Không log dữ liệu cá nhân, token hay thông tin nhạy cảm từ callback.

## 12. Những lỗi dễ gặp

| Hiện tượng | Nguyên nhân | Cách giải quyết |
|---|---|---|
| Timer cứ bắt đầu lại khi cha cập nhật UI | Callback hoặc state không liên quan được đưa vào key của `LaunchedEffect`. | Chỉ dùng key mang danh tính tác vụ; lưu callback qua `rememberUpdatedState`. |
| Timer không reset nhưng gọi handler cũ | `LaunchedEffect(Unit)` capture callback từ lần đầu. | Đọc `rememberUpdatedState(...).value` tại lúc gọi handler. |
| Có `rememberUpdatedState` nhưng vẫn gọi handler cũ | Coroutine chép `state.value` ra biến cục bộ **trước** delay. | Đọc `state.value` **sau** delay. |
| Khi đổi bài, timer vẫn dùng thời gian của bài trước | Key cố định dù ID mang danh tính tác vụ đã đổi. | Đặt `lessonId` vào key. |
| Observer được đăng ký nhiều lần không cần thiết | `DisposableEffect` dùng callback thay đổi liên tục làm key. | Giữ key là nguồn/listener owner, callback qua `rememberUpdatedState`. |
| Observer không được gỡ khi rời màn hình | Thiếu `onDispose` hoặc đăng ký ngoài effect có quản lý. | Cleanup đúng trong `DisposableEffect`. |
| Màn hình đóng mà công việc vẫn chạy ngoài ý muốn | Tạo scope không gắn với lifecycle. | Dùng `LaunchedEffect`/`viewModelScope` phù hợp với mục đích. |
| Mất tác vụ sau process death | Nhầm hiệu ứng Compose với bộ lập lịch nền bền vững. | Room lưu dữ liệu; WorkManager cho công việc trì hoãn có yêu cầu duy trì. |
| Dùng rememberUpdatedState trên mọi nút | Không có long-lived effect cần đọc handler mới. | Truyền callback bình thường cho `Button(onClick = ...)`. |

## 13. Bài tập tự thực hành

### Bài 1 — Dự đoán callback được gọi

Một composable sử dụng:

```kotlin
@Composable
fun Countdown(onFinished: () -> Unit) {
    val latest = rememberUpdatedState(onFinished)
    LaunchedEffect(Unit) {
        delay(2_000)
        latest.value()
    }
}
```

Tại giây thứ 0, cha truyền A; tại giây thứ 0,8, cha recompose với B; tại giây thứ 1,5, cha recompose với C. Giả sử composable vẫn ở cùng vị trí composition và effect không bị hủy. Callback nào được gọi và vào thời điểm nào?

### Bài 2 — Chọn key

Màn hình có `taskId: String`, `pollIntervalMillis: Long`, callback `onStatus: (Status) -> Unit`. Yêu cầu: đổi task hoặc khoảng lặp thì **khởi động lại polling**, nhưng đổi callback thì **không được** ngắt polling. Hãy phác thảo `LaunchedEffect` cùng `rememberUpdatedState` đúng yêu cầu.

### Bài 3 — Tìm lỗi capture cũ

Vì sao đoạn sau vẫn có thể dùng callback cũ?

```kotlin
val latest = rememberUpdatedState(onComplete)
LaunchedEffect(Unit) {
    val action = latest.value
    delay(1_000)
    action()
}
```

Hãy sửa một dòng để callback mới được đọc đúng lúc, và nêu tình huống cần thay key thay vì chỉ đọc giá trị mới.

### Bài 4 — Lifecycle observer

Một `DisposableEffect(owner, onActive)` đăng ký `LifecycleEventObserver`. Callback `onActive` được cha tạo mới sau mỗi thay đổi trạng thái màn hình. Giải thích việc đăng ký có thể xảy ra thế nào và viết lại theo pattern observer ổn định, handler cập nhật.

### Bài 5 — Phân loại nghiệp vụ

Ứng dụng lưu ghi chú bằng Room, dùng WorkManager đồng bộ khi có mạng. Màn hình có callback thông báo người dùng đã đọc hướng dẫn đủ 15 giây. Phần nào thích hợp đặt trong `LaunchedEffect` và `rememberUpdatedState`? Phần nào phải đi qua ViewModel, repository và WorkManager? Nếu yêu cầu tăng thành “đủ 15 giây tính cả thời gian app bị kill”, bạn cần thay đổi kiến trúc ra sao?

### Gợi ý tự đối chiếu

**Bài 1.** Callback **C** được gọi ở khoảng giây thứ **2** tính từ lúc hiệu ứng bắt đầu. Thay callback không reset timer; kết luận dựa trên giả định composition đã nhận và áp dụng cập nhật trước khi coroutine gọi.

**Bài 2.** Dùng `LaunchedEffect(taskId, pollIntervalMillis)`, còn callback `onStatus` được giữ bằng `val latestOnStatus = rememberUpdatedState(onStatus)`. Trong vòng polling, gọi `latestOnStatus.value(status)` khi có dữ liệu. Cần xét cancellation và tránh polling khi UI không còn quan sát.

**Bài 3.** `val action = latest.value` lấy snapshot quá sớm; thay `action()` sau delay bằng `latest.value()` và bỏ biến `action`. Nếu ID của tác vụ thay đổi khiến công việc phải khởi động lại, đưa ID đó vào key.

**Bài 4.** Callback đổi có thể làm `DisposableEffect(owner, onActive)` bị dispose rồi đăng ký lại. Dùng `val latest = rememberUpdatedState(onActive)`, `DisposableEffect(owner)` đăng ký observer chỉ theo owner; trong observer gọi `latest.value()` và trong `onDispose` gỡ listener.

**Bài 5.** Bộ đếm 15 giây **khi màn hình còn hiện** có thể dùng `LaunchedEffect(lessonId)` và callback từ `rememberUpdatedState`. ViewModel/repository chịu trách nhiệm xác thực sự kiện và lưu tiến độ vào Room; WorkManager đồng bộ với server. Nếu phải tính thời gian qua process death, cần mốc thời gian được lưu bền vững và quy tắc xác định thời gian hợp lệ, không thể chỉ dựa vào delay của effect.

## 14. Ghi nhớ

`rememberUpdatedState` phù hợp khi **hiệu ứng phải tiếp tục** còn **callback phải được cập nhật**. Nó lưu callback mới nhất trong `State` để coroutine hoặc listener đang tồn tại đọc vào **thời điểm sử dụng**. Đổi callback không làm effect restart nếu các key không đổi; đổi key theo danh tính công việc vẫn phải khiến Compose khởi tạo một effect mới.

Trong Android với Kotlin và Jetpack Compose, hãy để **effect key** mô tả vòng đời công việc UI, **ViewModel và StateFlow** điều phối trạng thái màn hình, **Room** lưu bền vững và **WorkManager** xử lý đồng bộ nền đúng nhu cầu. Việc phân biệt các tầng này giúp tránh timer reset ngoài ý muốn, callback cũ và những công việc sống sai vòng đời.

