# Xử lý thao tác lặp khi hoạt ảnh chưa kết thúc

> **Chương:** Chuyển động giao diện  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; ViewModel và luồng dữ liệu, lưu trữ Room, đồng bộ offline bằng WorkManager, kiểm thử trên thiết bị và phát hành Google Play.

Người dùng chạm nút mở thẻ ghi chú, nhưng chưa kịp kết thúc hiệu ứng mở rộng thì họ chạm lần nữa. Cùng lúc, một nút “Lưu” có hiệu ứng nhấn cũng có thể bị nhấn liên tiếp, vô tình gửi nhiều yêu cầu đến database hoặc server. Hai tình huống nhìn giống nhau vì đều có **thao tác lặp trong lúc chuyển động**, nhưng phải xử lý khác nhau.

Với trạng thái giao diện có thể đảo ngược, thường nên **đáp ứng ý định mới nhất** và để hoạt ảnh chuyển từ vị trí hiện tại đến đích mới. Với tác vụ không nên chạy chồng (ví dụ một hiệu ứng chỉ được phát một lần tại một thời điểm), có thể **bỏ qua thao tác lặp hoặc khóa nút**. Với thao tác nghiệp vụ (lưu, thanh toán, xóa), phải chống thực thi trùng ở **tầng xử lý nghiệp vụ**, chứ không trông chờ thời gian chạy animation.

Bài học hướng dẫn chọn chính sách, viết mã Compose an toàn với `animate*AsState`, `AnimatedVisibility`, `Animatable` và coroutine, rồi kiểm tra trường hợp người dùng chạm nhanh liên tiếp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **trạng thái mong muốn** của UI, **giá trị hoạt ảnh hiện tại** và **kết quả nghiệp vụ**.
2. Chọn một trong ba chính sách: *latest wins*, *ignore while running* hoặc *queue/coalesce* tùy tính chất tương tác.
3. Xử lý nhấn lặp bằng các API Compose thích hợp, không dùng `delay()` để đoán thời điểm hoạt ảnh kết thúc.
4. Hiểu cách `LaunchedEffect` và `Animatable.animateTo()` xử lý hủy và khởi động animation mới.
5. Dùng state và coroutine scope đúng để ngăn hiệu ứng chạy chồng, đồng thời không nuốt `CancellationException`.
6. Viết kiểm thử cho nhấn nhanh, thay đổi trạng thái giữa chừng, rời màn hình và tác vụ lưu bất đồng bộ.

## 1. Xác định ý nghĩa của thao tác trước khi chọn cách xử lý

Hãy xét bốn tình huống Android phổ biến:

| Thao tác | Khi người dùng nhấn lần nữa giữa animation | Chính sách phù hợp |
| --- | --- | --- |
| Mở/đóng thẻ ghi chú | Ý định mới là đóng nếu thẻ đang được yêu cầu mở. | **Latest wins:** cập nhật `expanded`, animation hướng tới trạng thái mới. |
| Chọn tab A → B → C | Tab C là lựa chọn mới nhất; không cần đi hết hiệu ứng của B. | **Latest wins:** đổi `selectedTab` và chuyển tiếp từ trạng thái đang thấy. |
| Nút “Phát hiệu ứng xác nhận” thuần trang trí | Không cần xếp chồng ba lần nhấp thành ba hiệu ứng. | **Ignore while running:** chặn nhấp khi hiệu ứng đang chạy. |
| Nhấn “Lưu” hai lần | Không được ghi hai giao dịch chỉ vì animation nút còn chạy. | **Chống trùng ở ViewModel/repository**; có trạng thái `Saving` và kiểm soát idempotency khi cần. |
| Người dùng ra lệnh thêm ba mục thực sự khác nhau | Mỗi lệnh đều quan trọng và không nên bị mất. | **Queue hoặc mô hình sự kiện bền vững** theo thứ tự có kiểm soát. |

Không có một debounce cố định, chẳng hạn “bỏ mọi nhấp trong 300 ms”, áp dụng tốt cho mọi hành động. Nó có thể bỏ lỡ ý định hợp lệ của người dùng, trong khi animation có thể dài/ngắn hơn 300 ms tùy hệ thống và thiết kế. Phải chọn chính sách dựa trên **hợp đồng tương tác**, không phải dựa trên số mili giây thuận tiện.

### Ba loại trạng thái không nên trộn

- **Target state (đích):** người dùng đang muốn thẻ mở hay đóng, tab nào được chọn, vị trí mục nào.
- **Animated value (giá trị đang vẽ):** độ mờ, kích thước, vị trí, mức mở rộng ở khung hình hiện tại.
- **Business state (kết quả thực):** ghi chú đã lưu vào Room chưa, dữ liệu đã đồng bộ server chưa, yêu cầu có đang được thực thi không.

Một animation tới `1f` không có nghĩa database đã lưu thành công. Ngược lại, UI có thể chọn đích “mở” ngay khi nhận sự kiện, không cần đợi animation mở xong mới cập nhật ý định.

## 2. Sự cố thường gặp khi thao tác xảy ra trong lúc chuyển động

Một cách viết dễ gây lỗi:

```kotlin
// Không nên dùng để mô hình hóa nhấn lặp.
onClick = {
    scope.launch {
        delay(400)           // Đoán rằng animation đã kết thúc.
        expanded = !expanded // Đổi target quá muộn, phụ thuộc trạng thái lúc này.
    }
}
```

Nếu người dùng chạm ba lần trong 200 ms, ba coroutine có thể đồng thời chờ rồi cùng sửa `expanded`. Kết quả phụ thuộc thứ tự lập lịch và trạng thái tại thời điểm mỗi coroutine thức dậy. Hành vi trở nên khó đoán và vẫn sai nếu thiết lập thời lượng animation thay đổi.

Một cách viết khác:

```kotlin
// Dễ tạo nhiều coroutine chưa cần thiết và đổi state sai thời điểm.
onClick = {
    scope.launch {
        offset.animateTo(150f)
        navigateToDetails()
    }
}
```

Nếu mỗi lần chạm tạo một coroutine mới, `Animatable` sẽ ngắt animation trước để chạy tới đích mới; coroutine cũ có thể bị hủy trước `navigateToDetails()`. Nhưng nếu `navigateToDetails()` đã thực thi trước khi hủy, nhiều điều hướng vẫn có thể xảy ra. **Hủy hoạt ảnh không tự đảm bảo tính duy nhất của side effect nghiệp vụ.**

Tránh các dấu hiệu thiết kế sau:

- Biến `isAnimating` được tính dựa trên `delay(durationMillis)` thay vì vòng đời thật của animation.
- Mỗi `onClick` tự `launch` nhiều công việc mà không xác định việc nào được phép chạy.
- Bỏ qua `CancellationException` bằng `catch (Exception)` hoặc `runCatching` rồi tiếp tục cập nhật state.
- Dùng `GlobalScope.launch` để animation tiếp tục sau khi composable rời màn hình.
- Gọi hành động quan trọng trong callback kết thúc animation mà không kiểm tra đích hiện tại hoặc trạng thái nghiệp vụ.

## 3. Chính sách “ý định mới nhất thắng”: animation khai báo

Nếu người dùng bật/tắt một vùng thông tin, hãy lưu trạng thái **muốn hiển thị**. Compose có khả năng tự chuyển animation tới target mới khi state đổi; bạn không cần tự quản lý `Job` trong phần lớn trường hợp.

### Ví dụ 1 — AnimatedVisibility cho nội dung mở/đóng

```kotlin
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

@Composable
fun ExpandableNote() {
    var expanded by rememberSaveable { mutableStateOf(false) }

    Column {
        TextButton(onClick = { expanded = !expanded }) {
            Text(if (expanded) "Thu gọn" else "Xem chi tiết")
        }
        AnimatedVisibility(
            visible = expanded,
            enter = expandVertically() + fadeIn(),
            exit = shrinkVertically() + fadeOut()
        ) {
            Text("Ghi chú: hoàn thiện UI rồi mới nối dữ liệu Room.")
        }
    }
}
```

Thao tác nhấn **đổi `expanded` ngay**. Nếu animation đang mở mà người dùng đổi sang đóng, `AnimatedVisibility` chuyển theo đích mới; không phải xếp hàng “mở xong rồi mới đóng”. Nếu người dùng muốn mở lại ngay giữa quá trình đóng, `expanded` lại trở thành `true`.

**Điểm quan trọng:** đừng bọc `AnimatedVisibility` bằng một điều kiện `if (expanded)` bên ngoài rồi xóa nó ngay khi state thành false. `AnimatedVisibility` cần còn trong composition để chạy exit animation. Trong ví dụ, nó tự điều khiển vòng đời nội dung dựa trên tham số `visible`.

### Ví dụ 2 — animateFloatAsState

Nếu chỉ cần chuyển động một giá trị (alpha, kích thước, vị trí...), `animate*AsState` nhận target mới và tiếp tục chuyển từ giá trị đang vẽ:

```kotlin
var selected by rememberSaveable { mutableStateOf(false) }
val animatedOpacity by animateFloatAsState(
    targetValue = if (selected) 1f else 0.45f,
    animationSpec = tween(durationMillis = 300),
    label = "selectedAlpha"
)

Button(onClick = { selected = !selected }) {
    Text("Đổi trạng thái")
}
Box(
    modifier = Modifier
        .size(48.dp)
        .graphicsLayer { alpha = animatedOpacity }
        .background(MaterialTheme.colorScheme.primary)
)
```

Đoạn này thuộc thân một hàm `@Composable`, cần các import Compose cho `animateFloatAsState`, `tween`, `Button`, `Box`, `Modifier`, `graphicsLayer`, `background`, `size`, `dp` và `MaterialTheme`. Dùng tên `animatedOpacity` tách biệt với thuộc tính `alpha` của `graphicsLayer` để giá trị mới thực sự được áp dụng. Nếu dùng value animation khai báo, **không cần tự tạo coroutine hay tự hủy animation**.

Khi giá trị đích đổi, Compose có thể ngắt animation cũ và chuyển tiếp mượt từ giá trị hiện tại. Tuy nhiên “ý định mới nhất thắng” có nghĩa **trạng thái cuối cùng khớp ý định cuối**, không có nghĩa mọi nhấp ở giữa đều phải tạo ra một animation hoàn chỉnh.

## 4. Cần điều khiển chi tiết hơn: Animatable và LaunchedEffect

`Animatable` lưu giá trị hoạt ảnh có thể thay đổi theo thời gian và cung cấp các hàm suspend như `animateTo`, `snapTo`, `stop`. Khác với thao tác sửa biến thông thường, `Animatable.animateTo()` bảo đảm **không có hai animation độc lập cùng điều khiển một Animatable**: lệnh mới sẽ ngắt lệnh cũ, tiếp tục từ giá trị hiện tại.

Giải pháp phù hợp cho hiệu ứng di chuyển tới trái/phải theo lựa chọn gần nhất:

```kotlin
@Composable
fun SlidingMarker() {
    var right by rememberSaveable { mutableStateOf(false) }
    val progress = remember { Animatable(0f) }

    LaunchedEffect(right) {
        progress.animateTo(
            targetValue = if (right) 1f else 0f,
            animationSpec = tween(durationMillis = 500)
        )
    }

    Column {
        Box(
            Modifier
                .width(240.dp)
                .height(52.dp)
                .background(MaterialTheme.colorScheme.surfaceVariant)
        ) {
            Box(
                Modifier
                    .offset(x = (188f * progress.value).dp)
                    .size(52.dp)
                    .background(
                        color = MaterialTheme.colorScheme.primary,
                        shape = CircleShape
                    )
            )
        }
        Button(onClick = { right = !right }) {
            Text(if (right) "Chuyển về trái" else "Chuyển sang phải")
        }
    }
}
```

Ở đây thước có chiều rộng `240.dp`, marker rộng `52.dp` nên quãng dịch chuyển là **188 dp**. `progress` giữ giá trị 0..1; marker được vẽ tương ứng theo tiến độ. Khi nhấn đảo chiều giữa chừng, `LaunchedEffect(right)` đang chạy sẽ bị hủy rồi tạo hiệu ứng mới theo target hiện tại. Lệnh `animateTo` dùng chính giá trị tiến độ đang có, nên marker **không nhảy về điểm xuất phát**.

Dùng `LaunchedEffect(target)` giúp gắn vòng đời animation với composable và target. Khi composable rời composition, coroutine của hiệu ứng bị hủy, không còn một Job tự do chạy tiếp sau màn hình.

> **Cơ chế hủy:** `Animatable.animateTo` có thể ném `CancellationException` khi bị thay bằng `animateTo` khác, khi gọi `stop`/`snapTo`, hoặc khi coroutine chạy nó bị hủy. Điều này thường là bình thường, không phải một lỗi để hiển thị toast/snackbar. Đừng `catch (Exception)` rồi coi đó là animation thất bại và thực hiện side effect cũ.

Với animation kéo thả hoặc gesture, có thể cần phối hợp thêm thao tác `snapTo` khi người dùng bắt đầu kéo, `animateTo` khi họ buông tay và kiểm soát ưu tiên gesture. Chỉ mở rộng sang `pointerInput` khi thật sự cần cử chỉ phức tạp; bài này tập trung vào thao tác nhấn.

## 5. Ví dụ hoàn chỉnh: mới nhất thắng hoặc bỏ qua nhấn lặp

Phần dưới đây có thể đặt trong `MainActivity.kt` của một dự án Android **Empty Activity dùng Jetpack Compose Material 3**. Nó gồm hai khối:

- **Điểm trượt:** nút có thể được nhấn nhiều lần; marker chuyển hướng theo target cuối cùng, kể cả khi animation đang chạy.
- **Hiệu ứng nhấn một lần:** khi nút đang phóng to/thu nhỏ, các nhấn lặp bị bỏ qua để tránh xếp chồng cùng một hiệu ứng.

Mã giả định dự án có `activity-compose`, Compose Foundation, Animation Core, Material 3 và đúng cấu hình Compose Compiler với Kotlin.

```kotlin
package com.example.motiondemo

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(Modifier.fillMaxSize()) {
                    MotionPoliciesDemo()
                }
            }
        }
    }
}

@Composable
fun MotionPoliciesDemo() {
    Column(
        modifier = Modifier.padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(20.dp)
    ) {
        Text(
            "Thao tác lặp trong hoạt ảnh",
            style = MaterialTheme.typography.headlineSmall
        )
        LatestTargetMarker()
        SinglePulseButton()
    }
}

@Composable
private fun LatestTargetMarker() {
    var right by rememberSaveable { mutableStateOf(false) }
    val progress = remember { Animatable(0f) }

    LaunchedEffect(right) {
        progress.animateTo(
            targetValue = if (right) 1f else 0f,
            animationSpec = tween(durationMillis = 600)
        )
    }

    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("Chính sách: thao tác mới nhất thắng")
        Box(
            modifier = Modifier
                .width(240.dp)
                .height(52.dp)
                .background(MaterialTheme.colorScheme.surfaceVariant)
        ) {
            Box(
                modifier = Modifier
                    .offset(x = (188f * progress.value).dp)
                    .size(52.dp)
                    .background(
                        MaterialTheme.colorScheme.primary,
                        CircleShape
                    )
            )
        }
        Text(text = if (right) "Đích cuối: Phải" else "Đích cuối: Trái")
        Button(onClick = { right = !right }) {
            Text("Đảo hướng")
        }
    }
}

@Composable
private fun SinglePulseButton() {
    val scope = rememberCoroutineScope()
    val scale = remember { Animatable(1f) }
    var busy by remember { mutableStateOf(false) }

    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("Chính sách: bỏ qua nhấn trong khi hiệu ứng chạy")
        Button(
            enabled = !busy,
            modifier = Modifier.graphicsLayer {
                scaleX = scale.value
                scaleY = scale.value
            },
            onClick = {
                // Khóa đồng bộ ngay trong callback để tránh hai lần launch.
                if (!busy) {
                    busy = true
                    scope.launch {
                        try {
                            scale.animateTo(1.10f, tween(160))
                            scale.animateTo(1f, tween(240))
                        } finally {
                            // Đây là phép gán đồng bộ, không có suspend.
                            busy = false
                        }
                    }
                }
            }
        ) {
            Text(if (busy) "Đang phát hiệu ứng" else "Phát hiệu ứng")
        }
        Text("Khi nút bị khóa, lần nhấn lặp sẽ không tạo Job mới.")
    }
}

@Preview(showBackground = true)
@Composable
private fun MotionPoliciesPreview() {
    MaterialTheme {
        MotionPoliciesDemo()
    }
}
```

**Quan sát khác biệt:** nhấn “Đảo hướng” nhanh 3–4 lần trong thời gian marker chưa đến đích; nút vẫn tương tác và marker đổi hướng theo đích cuối. Với nút “Phát hiệu ứng”, một lần nhấn bắt đầu chuỗi phóng to – trở về, trong khi nút tạm thời bị vô hiệu hóa.

**Vì sao phải đặt `busy = true` ngay trong `onClick`?** Nếu chỉ đặt `busy = true` **bên trong** `scope.launch`, hai lần click rất sát nhau có thể tạo hai coroutine trước khi coroutine đầu tiên cập nhật state. Khóa sớm cộng với điều kiện `if (!busy)` bảo vệ cả trường hợp UI chưa kịp cập nhật trạng thái `enabled` trong khung hình tiếp theo.

**Vì sao có `finally`?** Nếu scope bị hủy khi composable rời màn hình hoặc animation dừng bằng ngoại lệ, đường thoát vẫn bỏ khóa. Tuy nhiên phép gán state trong `finally` là **đồng bộ**, không gọi suspend. Nếu cần dọn dẹp suspend, phải cân nhắc cơ chế cancellation riêng và chỉ dùng `NonCancellable` cho bước cleanup ngắn, thật cần thiết.

**Giới hạn của ví dụ:** `SinglePulseButton` chỉ khóa một hiệu ứng **thuần UI**, không đảm bảo chống ghi dữ liệu trùng nếu thao tác còn gọi Room/server. Đó là trách nhiệm riêng của ViewModel/repository (mục tiếp theo). `rememberCoroutineScope` cũng chỉ sống trong composition; không dùng scope này để giữ việc đồng bộ nền qua lúc người dùng rời màn hình.

## 6. Chặn thao tác nghiệp vụ trùng tại ViewModel, không chỉ khóa hiệu ứng

Một nút “Lưu ghi chú” có thể phát hiệu ứng phóng to khi chạm, nhưng mục tiêu nghiệp vụ là **chỉ thực hiện một thao tác lưu tại một thời điểm**. Nếu khóa nút chỉ theo `busy` của animation dài 400 ms, hai thao tác lưu có thể vẫn chồng nhau khi request mất vài giây. Ngược lại, nếu animation chỉ kéo dài 200 ms thì không nên bắt người dùng chờ 3 giây chỉ để nhìn hiệu ứng.

**Tách hai loại tiến trình:**

| Tiến trình | Chủ sở hữu phù hợp | Điều kiện kết thúc |
| --- | --- | --- |
| Hiệu ứng nhấn | Composable, `rememberCoroutineScope`/`LaunchedEffect` | Animation chạy xong, bị thay target hoặc rời composition. |
| Đang lưu ghi chú | ViewModel và repository | Repository báo thành công/thất bại hoặc công việc bị hủy theo vòng đời. |
| Đồng bộ offline với server | WorkManager/repository | Work được điều phối, hoàn tất hoặc cần thử lại; không phụ thuộc việc Activity còn mở. |

Ví dụ trạng thái và guard trong ViewModel (mã minh họa cấu trúc; cần khai báo repository của dự án):

```kotlin
import android.database.sqlite.SQLiteException
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class SaveUiState(
    val isSaving: Boolean = false,
    val message: String? = null
)

interface NotesRepository {
    suspend fun saveNote(title: String)
}

class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {
    private val _uiState = MutableStateFlow(SaveUiState())
    val uiState = _uiState.asStateFlow()

    fun saveNote(title: String) {
        // Kiểm tra và đặt cờ ngay, trước khi launch.
        if (_uiState.value.isSaving) return
        _uiState.value = SaveUiState(isSaving = true)

        viewModelScope.launch {
            try {
                repository.saveNote(title)
                _uiState.value = SaveUiState(
                    message = "Đã lưu trên thiết bị"
                )
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (e: SQLiteException) {
                _uiState.value = SaveUiState(
                    message = "Lưu chưa thành công"
                )
            } finally {
                _uiState.value = _uiState.value.copy(
                    isSaving = false
                )
            }
        }
    }
}
```

Mã minh họa trên giả định lời gọi ViewModel đến từ luồng UI chính và repository ném `SQLiteException` khi lỗi database thuộc nhóm này. Với kiến trúc thực tế, cần xử lý **đúng lỗi mà repository định nghĩa** (không phải mọi lỗi ghi Room đều là một loại ngoại lệ), kiểm tra đầu vào, quản lý trạng thái sau hủy và phối hợp yêu cầu từ nhiều nguồn.

Chỉ kiểm tra một cờ trong ViewModel **không bảo đảm “chỉ một lần” trên nhiều process, nhiều thiết bị hoặc khi retry mạng**. Với thao tác phải có tính duy nhất ở backend, cân nhắc **idempotency key**, transaction, unique constraint hoặc giao thức kiểm soát trùng ở repository/server. Đặc biệt, có thể xảy ra trường hợp request đã được server thực hiện nhưng client mất kết nối trước khi nhận phản hồi.

Trong Compose, giao diện có thể dùng:

```kotlin
val uiState by viewModel.uiState.collectAsStateWithLifecycle()

Button(
    enabled = !uiState.isSaving,
    onClick = { viewModel.saveNote(title) }
) {
    Text(if (uiState.isSaving) "Đang lưu..." else "Lưu ghi chú")
}
```

Mã này thuộc một `@Composable` có `viewModel` và `title` được truyền vào, cùng dependency `lifecycle-runtime-compose` và import tương ứng. **`enabled = !isSaving` cung cấp phản hồi UI**, còn guard trong `saveNote()` mới giúp chống nhấn lặp trong cùng ViewModel kể cả trước khung hình Compose tiếp theo.

Trong ví dụ, `Saved` được phản ánh bằng `message`. Khi cần snackbar một lần, tránh phát lại liên tục chỉ vì trạng thái `message` còn tồn tại qua việc tái tạo màn hình. Thiết kế kênh sự kiện ngắn phù hợp hoặc trạng thái đã xử lý để không hiện thành công cũ mỗi lần quay lại.

## 7. Khi cần hoàn tất từng thao tác: queue, coalesce hoặc debounce

“Latest wins” bỏ các chuyển động trung gian không còn cần thiết; “ignore while running” bỏ thao tác đến trong khoảng bận. Nhưng đôi khi người dùng thật sự tạo **nhiều lệnh độc lập cần được xử lý** — ví dụ ghi lại ba lần thay đổi khác nhau theo quy tắc nghiệp vụ.

| Chính sách | Nhận yêu cầu mới khi đang chạy | Ví dụ thích hợp | Rủi ro nếu chọn sai |
| --- | --- | --- | --- |
| **Latest wins** | Thay target hiện tại bằng target mới. | Chuyển tab, mở/đóng mục, chuyển màu theo trạng thái. | Bỏ các bước trung gian nếu chúng là nghiệp vụ thật. |
| **Ignore while running** | Bỏ yêu cầu mới, UI phản ánh đang bận. | Một hiệu ứng xác nhận đơn lẻ. | Làm người dùng nghĩ nhấn không ăn nếu không có phản hồi. |
| **Queue all** | Lưu từng lệnh và thực hiện lần lượt. | Công việc có số lượng/thứ tự cần bảo toàn. | Hàng đợi dài, thao tác cũ thành không liên quan. |
| **Coalesce** | Gộp các lệnh tương đương, chỉ giữ một việc cần làm. | Nhiều yêu cầu refresh trùng nhau. | Có thể làm mất thông tin nếu lệnh thực chất khác nhau. |
| **Debounce** | Chờ một khoảng yên lặng rồi xử lý giá trị gần nhất. | Người dùng gõ ô tìm kiếm, gợi ý truy vấn. | Không thích hợp để bảo đảm mỗi lệnh nhấn Lưu đều có hiệu lực. |

Một cách hiểu cho UI animation theo lượt:

```text
Lệnh: sang phải ─ sang trái ─ sang phải
       |          |          |
       v          v          v
Latest wins: đổi target, animation đi từ vị trí hiện tại tới đích mới
Ignore:      nhận lệnh đầu; lệnh tới trong lúc chạy bị bỏ
Queue all:   phải đi hết ba chặng (chỉ khi quy tắc thực sự yêu cầu)
```

**Queue không mặc định tốt hơn.** Một hàng đợi không giới hạn cho nhấn nút có thể khiến giao diện tiếp tục chạy các hoạt ảnh không còn phù hợp nhiều giây sau khi người dùng đã đổi ý. Nếu phải bảo toàn lệnh nghiệp vụ, queue phải có chủ sở hữu và chiến lược giới hạn dung lượng, hủy, retry hoặc lưu bền vững khi cần.

### Khi dùng Flow cho trạng thái lựa chọn

Trong ViewModel, một luồng giá trị mục tiêu có thể được xử lý theo nguyên tắc “mới nhất thắng”. Chẳng hạn:

```kotlin
val selectedTab = MutableStateFlow("home")

fun selectTab(tab: String) {
    selectedTab.value = tab
}
```

Phía Compose có thể chuyển `selectedTab` thành State bằng `collectAsStateWithLifecycle()` rồi dùng `AnimatedContent(targetState = tab, ...)` hoặc animation giá trị tương ứng. Đây là **trạng thái hiện tại**, không phải một danh sách các thao tác buộc phải phát lại. `StateFlow` có tính chất conflation, vì vậy người thu thập chậm có thể không nhìn thấy mọi giá trị trung gian — phù hợp cho tab được chọn, không phù hợp cho giao dịch đếm mọi nhấn.

Đừng dùng `debounce(300)` để giải quyết mọi tình huống nhấn nút: debounce hữu ích cho **dòng nhập liệu**, không thay thế guard xử lý save/checkout.

## 8. Thời điểm animation kết thúc và việc hủy coroutine

Khi dùng animation tùy biến, cần phân biệt **đã đến đích**, **đang chuyển**, **bị thay đích** và **bị hủy vì màn hình không còn tồn tại**.

Với `Animatable.animateTo()`:

- Hàm suspend chỉ trả về `AnimationResult` khi animation kết thúc bình thường hoặc chạm giới hạn được thiết lập.
- Nếu animation bị ngắt bởi một animation mới/`stop`/`snapTo` hoặc coroutine bị hủy, lời gọi cũ có thể ném `CancellationException`.
- Khi `LaunchedEffect(target)` đổi key, effect cũ bị hủy và effect mới chạy theo đích hiện tại.
- Công việc phía sau `animateTo` trong coroutine cũ **không phải callback đáng tin cậy cho mọi lần nhấn**, vì lần chạy đó có thể bị hủy.

Ví dụ cập nhật trạng thái kết thúc của một animation **mà không thực hiện nghiệp vụ**:

```kotlin
var destination by rememberSaveable { mutableStateOf(false) }
var reached by remember { mutableStateOf(false) }
val progress = remember { Animatable(0f) }

LaunchedEffect(destination) {
    reached = false
    progress.animateTo(
        targetValue = if (destination) 1f else 0f,
        animationSpec = tween(500)
    )
    reached = true
}
```

Khi có target mới, effect trước có thể bị hủy trước dòng `reached = true`; effect mới đặt lại `reached`. Đặt side effect như `chargeCustomer()` hoặc `deleteItem()` ngay sau `animateTo` là không phù hợp: một animation bị hủy sẽ không gọi nó, còn animation chạy đủ không tự chứng minh nghiệp vụ đúng. Hãy thực hiện nghiệp vụ theo **sự kiện và trạng thái nghiệp vụ** với cơ chế kiểm soát riêng.

### Không nuốt CancellationException

Ví dụ không nên dùng:

```kotlin
// Sai: ngoại lệ hủy bị gộp thành "lỗi" và còn tiếp tục side effect.
try {
    progress.animateTo(1f)
} catch (e: Exception) {
    showError = true
}
```

Nếu phải xử lý ngoại lệ rộng, ưu tiên bắt `CancellationException` rồi ném lại:

```kotlin
try {
    progress.animateTo(1f)
} catch (cancelled: CancellationException) {
    throw cancelled
} catch (e: Exception) {
    // Chỉ xử lý lỗi thực sự phù hợp với bối cảnh.
    reportUnexpectedError(e)
}
```

Hai đoạn này minh họa một phần thân coroutine; `showError` và `reportUnexpectedError` là giá trị/hàm giả định do ứng dụng cung cấp. Với animation Compose thông thường, **không cần bắt Exception chỉ để chống thao tác lặp**. `runCatching { progress.animateTo(...) }` cũng bắt `Throwable` (gồm ngoại lệ hủy); tránh dùng trực tiếp nếu sau đó biến hủy thành kết quả bình thường.

### Tránh “finally của lượt cũ” mở khóa lượt mới

Nếu thiết kế dùng **hủy Job cũ rồi launch Job mới**, đoạn `finally { busy = false }` của Job cũ có thể chạy **sau** khi Job mới đã đặt `busy = true`, dẫn đến mở khóa quá sớm. Cần theo dõi chủ sở hữu trạng thái, ví dụ dùng mã yêu cầu tăng dần và chỉ cho lượt mới nhất đổi cờ:

```kotlin
var requestId by remember { mutableIntStateOf(0) }
var busy by remember { mutableStateOf(false) }

fun launchNewAnimation() {
    requestId += 1
    val mine = requestId
    busy = true
    previousJob?.cancel()
    previousJob = scope.launch {
        try {
            animatable.animateTo(targetValue)
        } finally {
            if (requestId == mine) busy = false
        }
    }
}
```

Đây là **pseudocode ở tầng composable**: giả định có `previousJob`, `scope`, `animatable` và `targetValue` phù hợp, đồng thời cần import `mutableIntStateOf`. Không chép trực tiếp làm ví dụ chạy độc lập. Thay vì tự quản lý hai Job và thế hệ yêu cầu, **nên ưu tiên `LaunchedEffect(target)` hoặc `animate*AsState`** nếu chỉ đang chuyển một giá trị giao diện. Với chính sách “bỏ qua khi bận” trong mục 5, không hủy Job cũ để launch Job mới nên không gặp vấn đề hai `finally` tranh nhau mở khóa.

## 9. Trường hợp điều hướng, danh sách và công việc nền

### Nhấn liên tục vào thẻ để mở màn chi tiết

Một callback điều hướng có thể bị gọi hai lần nếu người dùng nhấn nhanh. Animation thẻ nhỏ lại không thể tự bảo đảm chỉ điều hướng một lần. Các lựa chọn:

- Vô hiệu hóa việc nhấn trong lúc **đang thực hiện điều hướng**, theo một state rõ ràng và được đặt ngay ở nơi nhận sự kiện.
- Kiểm tra destination hiện tại hoặc trạng thái điều hướng ở tầng navigation.
- Không đặt điều hướng trong nhiều coroutine `animateTo` được khởi chạy tự do từ các nhấp liên tiếp.
- Không dựa vào `delay(300)` cố định để đoán lúc màn hình mới đã xuất hiện.

Khi người dùng chạm vào các thẻ **khác nhau** liên tiếp, phải quyết định có mở thẻ cuối cùng hay bỏ nhấn trong lúc điều hướng, tránh xếp hàng hàng loạt các đích mới không được mong đợi.

### Xóa mục khỏi LazyColumn có exit animation

Nếu cần phát exit animation trước khi phần tử biến mất, không nên xóa phần tử khỏi danh sách UI ngay nếu animation đang được dùng để vẽ trạng thái biến mất. Bạn có thể giữ mô hình **phần tử đang thoát** trong state hiển thị, đổi target visibility và chỉ loại phần tử khỏi **danh sách hiển thị** sau khi exit hoàn tất. Nhưng với dữ liệu thật, quyết định xóa khỏi Room/repository phải được thiết kế độc lập: việc hoàn tác, dữ liệu quan trọng và xóa vĩnh viễn không thể phụ thuộc vào hoàn tất animation vốn có thể bị hủy khi màn hình đóng.

Dùng `key` ổn định trong `LazyColumn`, ví dụ `items(notes, key = { it.id })`, để tránh trạng thái của item này gắn nhầm vào item khác khi chèn, xóa hoặc đổi thứ tự. Đối với thay đổi vị trí đơn giản, cân nhắc các API animation item của lazy list thay vì tự xếp Job cho từng phần tử.

### Đồng bộ Room và WorkManager

Một màn hình Android có thể hiển thị spinner hoặc hiệu ứng hoàn tất trong khi Room ghi dữ liệu và WorkManager đồng bộ khi có mạng. Khi người dùng nhấn nhiều lần:

- Việc lưu/xóa một bản ghi phải được kiểm soát bởi repository hoặc transaction, không phụ thuộc spinner.
- WorkManager có cơ chế tổ chức công việc như **unique work** để xử lý trường hợp muốn thay thế, giữ hoặc xếp chuỗi công việc tùy chính sách; chọn theo bản chất đồng bộ.
- Việc Activity rời màn hình có thể hủy animation hoặc collector Flow, nhưng **không đồng nghĩa yêu cầu WorkManager phải bị hủy**.
- UI chỉ nói “Đã lưu trên thiết bị” khi ghi cục bộ hoàn tất; chỉ nói “Đã đồng bộ” khi kết quả đồng bộ thực sự hoàn tất.

## 10. Hiệu năng, khả năng tiếp cận và cảm giác tương tác

Chống thao tác lặp không nên làm ứng dụng có cảm giác “nuốt nhấn” một cách bí ẩn.

**Phản hồi rõ ràng:** Khi tạm khóa nút, hiển thị trạng thái “Đang xử lý” hoặc thay đổi hình thức nút phù hợp. Với nút chỉ phát hiệu ứng trang trí, khóa dưới một giây có thể chấp nhận trong demo; với việc chờ mạng, cần giải thích tiến trình và tạo cách hủy/thử lại khi thích hợp.

**Chuyển động vẫn phải có mục đích:** Animation giúp biểu diễn thay đổi trạng thái, không phải là điều kiện bắt buộc để dữ liệu được lưu hoặc thao tác truy cập được. Nếu người dùng giảm/tắt hoạt ảnh trong cài đặt hệ thống, luồng nghiệp vụ vẫn phải đúng khi animation chạy rất nhanh hoặc bị rút ngắn.

**Đừng chặn UI thread:** Tránh `Thread.sleep()`, xử lý CPU nặng hoặc gọi I/O đồng bộ trong `onClick`/`LaunchedEffect`. Dùng coroutine và dispatcher đúng cho nhiệm vụ có chi phí, giữ thao tác thay target UI nhanh.

**Quan tâm đến khung hình:** Với animation nhẹ, `animate*AsState` và `AnimatedVisibility` thường đủ. Khi animation phức tạp, tránh thực hiện phép lọc/sắp xếp danh sách lớn hoặc truy vấn database mỗi khung hình. Dùng Android Studio Profiler, Perfetto hoặc công cụ đo hiệu năng phù hợp để tìm đúng nguyên nhân jank thay vì đoán.

**Khả năng tiếp cận:** Nút `enabled = false` cần có nhãn/trạng thái dễ hiểu. Không dùng duy nhất chuyển động để thông báo trạng thái quan trọng. Kiểm tra với TalkBack, cỡ chữ lớn và các thiết lập giảm chuyển động; tránh hiệu ứng rung lắc/chớp liên tục khi người dùng nhấn lặp.

## 11. Kiểm thử thao tác lặp khi animation đang chạy

Chỉ nhìn thấy animation đẹp khi chạm một lần là chưa đủ. Cần kiểm tra **nhiều nhấn trong cùng khoảng thời gian chuyển động** và các tình huống vòng đời.

| Trường hợp | Cách thực hiện | Kết quả cần xác minh |
| --- | --- | --- |
| Đảo hướng liên tiếp | Nhấn “Đảo hướng” 3 lần trước khi marker đến đích. | Target cuối là **phải**, marker không nhảy về vị trí ban đầu mỗi lần đổi đích. |
| Đảo hướng số lần chẵn | Nhấn 4 lần rất nhanh. | Target cuối là **trái**, không xếp hàng bốn animation hoàn chỉnh. |
| Nhấn nút hiệu ứng hai lần | Nhấn “Phát hiệu ứng”, nhấn tiếp trong 100–200 ms. | Chỉ một chuỗi phóng to/thu nhỏ diễn ra; nút tạm bị vô hiệu hóa. |
| Nhấn sau khi hiệu ứng hoàn tất | Chờ nút trở lại khả dụng, nhấn lần nữa. | Một lượt animation mới chạy bình thường, không bị khóa mãi. |
| Rời màn hình giữa animation | Điều hướng ra ngoài khi marker hoặc nút đang chuyển động. | Coroutine liên quan composition được hủy; không cập nhật màn hình đã bị loại bỏ. |
| Nhấn “Lưu” liên tục | Tạo repository giả xử lý chậm, nhấn liên tiếp. | Chỉ một yêu cầu hợp lệ được nhận trong giai đoạn `Saving`; không dựa vào thời gian animation. |
| Bất ngờ đổi trạng thái dữ liệu | Repository trả lỗi, UI bị hủy, hoặc kết nối mạng mất. | Không báo lưu thành công giả; guard nghiệp vụ được dọn phù hợp. |
| Chữ lớn / giảm chuyển động | Tăng kích thước chữ, thay thiết lập animation của hệ thống. | Nội dung vẫn truy cập được, việc nhấn/ghi dữ liệu vẫn chính xác. |

### Compose UI test và đồng hồ ảo

`ComposeTestRule.mainClock` cho phép điều khiển thời gian của animation để kiểm tra việc nhấn khi hiệu ứng còn đang chạy. Khi đặt `autoAdvance = false`, phép kiểm thử có thể chủ động gọi `advanceTimeByFrame()` hoặc `advanceTimeBy(...)`.

Ví dụ một lớp kiểm thử giao diện cho **mã `MotionPoliciesDemo` ở mục 5**:

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Rule
import org.junit.Test

class MotionPoliciesTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun newestTargetWinsDuringAnimation() {
        rule.mainClock.autoAdvance = false
        rule.setContent {
            MaterialTheme { MotionPoliciesDemo() }
        }

        repeat(3) {
            rule.onNodeWithText("Đảo hướng").performClick()
            rule.mainClock.advanceTimeByFrame()
        }

        rule.mainClock.advanceTimeBy(1_200)
        rule.onNodeWithText("Đích cuối: Phải").assertIsDisplayed()
    }

    @Test
    fun pulseButtonIsTemporarilyDisabled() {
        rule.mainClock.autoAdvance = false
        rule.setContent {
            MaterialTheme { MotionPoliciesDemo() }
        }

        rule.onNodeWithText("Phát hiệu ứng").performClick()
        rule.mainClock.advanceTimeByFrame()
        rule.onNodeWithText("Đang phát hiệu ứng")
            .assertIsNotEnabled()

        rule.mainClock.advanceTimeBy(1_200)
        rule.onNodeWithText("Phát hiệu ứng")
            .assertIsEnabled()
    }
}
```

Đặt lớp trong `androidTest` và bảo đảm dự án có Compose UI Test JUnit4, test runner và cấu hình Gradle phù hợp. Một số bài test hoạt ảnh cần điều chỉnh cách chờ đồng bộ theo Compose/thiết bị; `advanceTimeBy` tiến theo **khung hình**, không nhất thiết đúng chính xác từng mili giây. Các phép khẳng định bên trên ưu tiên **target cuối và tính khả dụng của nút**, không phụ thuộc giá trị vị trí pixel ở thời điểm tùy ý.

Nếu muốn kiểm tra chính xác giá trị vị trí ở giữa animation, hãy đặt semantics/test tag có thể đọc được hoặc kiểm tra state được hoist ra ngoài. Không nên kiểm tra bằng `Thread.sleep` để chờ một khoảng thời gian thực — cách đó vừa chậm, vừa dễ thất bại ngẫu nhiên trên máy CI.

### Gỡ lỗi khi kết quả sai

Quan sát các dữ kiện sau thay vì chỉ ghi “nút bị nhấn hai lần”:

1. Log **ID thao tác** và target mới mỗi lần `onClick` chạy.
2. Log animation bắt đầu/kết thúc, có bị hủy giữa chừng hay không.
3. Kiểm tra số lần repository thực sự nhận lệnh lưu hoặc xóa; **số lần hiệu ứng phát không phải số lần lệnh nghiệp vụ chạy**.
4. Kiểm tra màn hình vẫn còn trong composition, coroutine scope có bị hủy do điều hướng hay không.
5. Nếu animation giật, dùng công cụ đo khung hình/Jank và xem có tác vụ nặng trên UI thread không.

## 12. Bài thực hành: chọn chính sách và sửa code

**Bối cảnh:** Ứng dụng ghi chú Kotlin/Jetpack Compose có một thẻ mở rộng và một nút lưu vào Room. Người dùng có thể nhấn mở/đóng liên tục khi animation đang chạy. Việc ghi vào Room mất một khoảng thời gian thay đổi tùy thiết bị. Giao diện có thêm trạng thái đồng bộ offline do WorkManager quản lý.

### Đề bài

Một bạn trong nhóm viết đoạn mở rộng thẻ như sau:

```kotlin
var expanded by remember { mutableStateOf(false) }

Button(
    onClick = {
        scope.launch {
            delay(400)
            expanded = !expanded
        }
    }
) {
    Text("Mở/đóng")
}
```

Và xử lý nút lưu:

```kotlin
Button(
    onClick = {
        scope.launch {
            playSaveAnimation()
            repository.saveNote(title)
        }
    }
) {
    Text("Lưu")
}
```

`playSaveAnimation()` và `repository.saveNote(title)` là các hàm suspend giả định. Yêu cầu:

1. Chỉ ra ít nhất **hai lỗi thiết kế** của đoạn mở/đóng và giải thích vì sao `delay(400)` không bảo đảm đúng.
2. Viết lại việc mở/đóng bằng `AnimatedVisibility` hoặc `animateFloatAsState` để thao tác mới nhất định hướng giao diện, không phải chờ hết animation cũ.
3. Nếu nút chỉ phát hiệu ứng trang trí, viết quy tắc để **bỏ qua nhấn trong lúc đang phát**, đồng thời bảo đảm khóa được dọn khi coroutine bị hủy.
4. Nếu nút thật sự ghi Room, nêu cách chống ghi trùng ở ViewModel/repository và thời điểm hợp lệ để báo “Đã lưu”.
5. Giả sử người dùng nhấn tab theo thứ tự A → B → C trong một giây: chọn latest wins hay queue all? Giải thích.
6. Với một yêu cầu đồng bộ WorkManager đang chạy, nếu người dùng rời màn hình trong khi animation nút quay vẫn chạy, việc animation bị hủy có nên mặc nhiên hủy Worker không?
7. Nêu ba phép kiểm tra để chứng minh bản sửa đúng khi người dùng nhấn nhanh và có lỗi I/O.

### Tự đối chiếu

**1. Hai lỗi:** Mỗi nhấn tạo coroutine chờ 400 ms nên có thể nhiều coroutine cùng sửa state. Việc đảo `expanded` xảy ra **muộn**, không phản ánh ý định tại thời điểm nhấn, và thời gian 400 ms không gắn với trạng thái thực của animation. Đồng thời `scope` của UI có thể bị hủy khi màn hình đóng, làm các lần đảo state chưa kịp thực hiện.

**2. Dùng target state ngay trong callback:**

```kotlin
var expanded by rememberSaveable { mutableStateOf(false) }

Column {
    Button(onClick = { expanded = !expanded }) {
        Text(if (expanded) "Thu gọn" else "Mở rộng")
    }
    AnimatedVisibility(visible = expanded) {
        Text("Nội dung ghi chú")
    }
}
```

Khi chạm lặp, `expanded` đổi ngay, còn `AnimatedVisibility` phụ trách chuyển động tới target mới. Không cần `delay`, `Job` riêng hoặc hàng đợi thao tác mở/đóng.

**3. Khóa hiệu ứng thuần UI:** dùng một cờ `busy`, kiểm tra `if (!busy)`, đặt `busy = true` **ngay trong onClick** trước khi `launch`, rồi đặt lại trong `finally`. Đặt `enabled = !busy` để người dùng thấy nút đang bận. Mẫu đầy đủ ở `SinglePulseButton` của mục 5.

**4. Guard lưu dữ liệu:** ViewModel kiểm tra trạng thái `isSaving` và cập nhật trạng thái ngay khi nhận sự kiện; coroutine gọi repository lưu. UI khóa nút theo state và chỉ thông báo thành công khi repository trả về thành công. Nếu server có thể nhận retry trùng, bảo vệ thêm ở tầng dữ liệu bằng idempotency/transaction. **Không coi animation hoàn tất là bằng chứng đã lưu.**

**5. Chọn tab:** **latest wins** — C là lựa chọn cuối cùng; không cần hoạt ảnh đi hết A→B rồi B→C. Nếu từng lựa chọn tab có tác vụ nghiệp vụ độc lập, phải phân tách những tác vụ đó khỏi animation hiển thị.

**6. Đồng bộ nền:** **Không.** WorkManager có vòng đời và chính sách thực thi riêng. Hủy animation do composable rời màn hình không đồng nghĩa công việc đồng bộ cần bị dừng. UI nên đọc lại trạng thái Worker khi người dùng trở lại.

**7. Kiểm tra:** (a) nhấn mở/đóng nhiều lần và xác nhận target cuối chính xác, không nhảy giật về đầu; (b) nhấn lưu liên tiếp trong lúc repository giả chậm và xác nhận chỉ một lệnh được tiếp nhận; (c) giả lập lỗi lưu/hủy màn hình, xác nhận không hiện thông báo “Đã lưu” giả và không giữ khóa vô hạn.

## Ghi nhớ

**Đừng xử lý mọi thao tác lặp bằng cách chờ một khoảng thời gian cố định.** Với chuyển động biểu diễn trạng thái, hãy cập nhật **target mới nhất** và để Compose chuyển từ giá trị hiện tại bằng `AnimatedVisibility`, `animate*AsState` hoặc `Animatable` với `LaunchedEffect`. Với hiệu ứng không được chạy chồng, có thể khóa ngay trong callback và dùng `finally` để dọn cờ. Với dữ liệu Room hoặc tác vụ WorkManager, cần **chống trùng và quản lý kết quả ở tầng nghiệp vụ**, không dựa vào thời lượng animation.

### Tài liệu tham khảo chính thức

- [Android Developers — Value-based animations](https://developer.android.com/develop/ui/compose/animation/value-based): `animate*AsState` và `Animatable`, chuyển target trong lúc animation đang chạy.
- [Android Developers — Animation modifiers and composables](https://developer.android.com/develop/ui/compose/animation/composables-modifiers): `AnimatedVisibility`, `AnimatedContent`, xử lý chuyển trạng thái.
- [Android Developers — Animatable API](https://developer.android.com/reference/kotlin/androidx/compose/animation/core/Animatable): `animateTo`, `snapTo`, độc quyền animation, hủy bằng `CancellationException`.
- [Android Developers — Advanced animation: gestures](https://developer.android.com/develop/ui/compose/animation/advanced): xử lý tương tác ưu tiên mới khi animation còn đang chạy.
- [Android Developers — Test animations](https://developer.android.com/develop/ui/compose/animation/testing): `ComposeTestRule.mainClock`, điều khiển khung hình và kiểm thử chuyển động.
- [Android Developers — Side-effects in Compose](https://developer.android.com/develop/ui/compose/side-effects): `LaunchedEffect`, `rememberCoroutineScope` và vòng đời tác vụ.
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): hủy hợp tác và giữ nguyên tín hiệu hủy trong coroutine.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): state, recomposition và quản lý trạng thái UI.
