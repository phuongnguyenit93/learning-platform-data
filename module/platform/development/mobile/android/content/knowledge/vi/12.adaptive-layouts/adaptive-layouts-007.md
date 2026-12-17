# Kiểm tra chiều ngang và cỡ chữ lớn trên màn hình nhỏ

Một ứng dụng Android có thể hiển thị đẹp ở điện thoại đặt dọc với cỡ chữ mặc định nhưng trở nên khó dùng khi **xoay ngang**, bật **cỡ chữ lớn** hoặc mở bàn phím. Thanh công cụ chiếm nhiều chiều cao hơn dự kiến, nút “Lưu” nằm ngoài vùng nhìn thấy, nội dung bị cắt, hoặc hai cột trở nên quá hẹp để đọc. Đây không chỉ là vấn đề thẩm mỹ: người dùng có thể không hoàn thành được một thao tác quan trọng.

Bài **“Kiểm tra chiều ngang và cỡ chữ lớn trên màn hình nhỏ”** thuộc chương **Bố cục thích ứng** của lộ trình **Android Application Development**. Chúng ta sẽ thiết kế và kiểm thử một màn hình chỉnh sửa ghi chú bằng **Kotlin, Jetpack Compose và Material 3**, với dữ liệu được quản lý trong **ViewModel**, lưu bằng **Room** và có thể đồng bộ offline-first qua **WorkManager**.

> **Nguyên tắc cốt lõi:** Đừng thiết kế giao diện dựa trên giả định “điện thoại luôn dọc” hoặc “font luôn bằng 100%”. Hãy sử dụng **không gian thực tế mà Composable được cấp**, bố cục có thể co giãn và cuộn, rồi kiểm tra cả **chiều rộng, chiều cao và cỡ chữ**. Mọi hành động quan trọng phải luôn tiếp cận được.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt kích thước vật lý, `px`, `dp`, `sp` và kích thước cửa sổ ứng dụng.
2. Giải thích vì sao **màn hình ngang trên điện thoại nhỏ** có thể có nhiều chiều rộng nhưng thiếu chiều cao.
3. Xác định các lỗi thường gặp khi bật cỡ chữ lớn: cắt văn bản, chồng lấn, mất nút thao tác, nội dung không cuộn tới được.
4. Thiết kế bố cục Compose thích ứng bằng `BoxWithConstraints`, `Modifier.weight`, `verticalScroll` và `LazyColumn` khi thích hợp.
5. Xử lý vùng đệm `Scaffold`, system bars, bàn phím (IME) và thay đổi cấu hình mà không đánh mất nội dung đang nhập.
6. Tạo tập kịch bản Preview, kiểm thử UI và thử nghiệm trên emulator hoặc thiết bị thật.
7. Kết nối bố cục với ViewModel/Flow mà không để Room hoặc WorkManager phụ thuộc kích thước màn hình.

## 2. Nhận diện bài toán bằng một tình huống thực tế

Giả sử màn hình **Chỉnh sửa ghi chú** có:

- Thanh công cụ chứa tiêu đề “Chỉnh sửa ghi chú” và nút quay lại.
- Trường nhập **Tiêu đề**.
- Trường nhập nhiều dòng **Nội dung**.
- Một phần mô tả trạng thái “Đã lưu trên thiết bị, chờ đồng bộ”.
- Nút **Lưu**.
- Bàn phím xuất hiện khi nhập văn bản.

Cùng một màn hình phải vận hành trong những trường hợp:

| Trường hợp | Điều kiện ví dụ | Rủi ro |
| --- | --- | --- |
| Điện thoại dọc, chữ mặc định | Vùng nội dung rộng khoảng 360 dp, cao khoảng 640 dp | Thường hiển thị đủ; dễ tạo cảm giác thiết kế đã hoàn chỉnh. |
| Điện thoại ngang, chữ mặc định | Khoảng 640 dp rộng, 360 dp cao | Chiều cao ít; app bar và bàn phím chiếm phần lớn vùng còn lại. |
| Điện thoại dọc, chữ lớn | Khoảng 360 dp rộng, 640 dp cao, font scale lớn | Nhãn và nút có thể chiếm hai hoặc nhiều dòng. |
| Điện thoại ngang, chữ lớn | Khoảng 640 dp rộng, 360 dp cao, font scale lớn | Vừa thấp vừa tăng chiều cao mỗi dòng; hành động chính dễ bị che. |
| Mở bàn phím ở form | IME xuất hiện, chiều cao khả dụng giảm | Trường đang focus hoặc nút Lưu có thể không cuộn tới được. |
| Tăng display size và font size | Mật độ hiển thị và cỡ chữ do người dùng điều chỉnh | Vùng giao diện đo bằng dp và cách bố trí có thể thay đổi. |

Các kích thước trên là **kịch bản minh họa**, không phải số đo cố định của mọi thiết bị. Thanh trạng thái, navigation bar, taskbar, vùng chia màn hình và cửa sổ ứng dụng có thể làm phần không gian thực tế của Compose nhỏ hơn.

Nếu bạn chỉ chụp ảnh màn hình ở chế độ dọc, font 100%, những lỗi còn lại rất dễ bị bỏ qua.

## 3. Hiểu kích thước: px, dp, sp và window size

### 3.1. Pixel không phải dp

- **px (pixel)** là đơn vị điểm ảnh của thiết bị.
- **dp (density-independent pixel)** là đơn vị bố cục độc lập tương đối với mật độ hiển thị; Compose sử dụng nhiều giá trị `Dp`.
- **sp (scale-independent pixel)** được dùng cho cỡ chữ, chịu ảnh hưởng của thiết lập font scale và cơ chế thay đổi cỡ chữ của hệ thống.
- **Window size** là không gian ứng dụng được cấp tại thời điểm hiển thị, không nhất thiết bằng toàn bộ kích thước màn hình vật lý.

Ví dụ, một điện thoại có độ phân giải vật lý nhiều pixel vẫn có thể cung cấp cửa sổ Compose chỉ rộng vài trăm **dp**. Việc xoay ngang không tạo thêm không gian theo cả hai chiều: thông thường chiều rộng tăng trong khi chiều cao giảm.

### 3.2. Cỡ chữ lớn không chỉ là “nhân đôi font”

Compose hỗ trợ kích thước văn bản qua `sp` và cấu hình của hệ thống. Trên Android 14 trở lên, Android có cơ chế **non-linear font scaling** khi tăng cỡ chữ lớn: các cỡ chữ khác nhau không nhất thiết cùng nhân với một hệ số tuyến tính. Vì vậy:

- Không suy kích thước thực tế của chữ bằng cách tự nhân `sp` với một `fontScale` giả định.
- Không cố định chiều cao container dựa trên một công thức “số dòng × chiều cao font” tự viết.
- Không dùng `dp` để mô phỏng kích thước văn bản cho mục đích tránh font scale.
- Kiểm tra thực tế trên phiên bản Android và cấu hình font phù hợp với người dùng mục tiêu.

Thông thường, bạn nên dùng `MaterialTheme.typography` hoặc `TextStyle` với `sp` và cho layout tự đo văn bản theo constraints.

### 3.3. Window size class hữu ích nhưng không phải điều kiện duy nhất

Android cung cấp khái niệm **window size classes** để phân loại không gian cửa sổ, thường theo độ rộng `compact`, `medium`, `expanded`, đồng thời có cách đánh giá chiều cao. Một hệ thống giao diện có thể chuyển từ một cột sang hai cột khi cửa sổ rộng hơn.

Tuy nhiên, **rộng hơn không đồng nghĩa đủ chỗ**. Điện thoại ngang có thể vượt ngưỡng độ rộng dành cho hai pane nhưng chiều cao chỉ còn vài trăm dp. Một form có bàn phím và chữ lớn vẫn cần cuộn, ngay cả khi chiều rộng thuộc nhóm medium.

Đối với component đơn lẻ, `BoxWithConstraints` giúp đọc **constraints thực tế của vùng được cấp**. Đối với cấu trúc điều hướng toàn ứng dụng, các API Material 3 Adaptive/window size class giúp chọn kiểu bố cục tổng thể.

## 4. Vì sao chiều ngang trên điện thoại nhỏ đặc biệt dễ lỗi?

Khi xoay màn hình, nhiều developer chỉ kiểm tra `width > height` rồi chuyển sang hai cột. Cách làm này bỏ qua:

1. **App bar** vẫn cần chiều cao riêng.
2. **System bars** có thể chiếm vùng đệm khác ở chế độ ngang.
3. **IME** khi mở có thể che phần còn lại của form hoặc làm vùng sử dụng thấp đi đáng kể.
4. **Font scale lớn** khiến tiêu đề, nhãn và thông báo chiếm thêm dòng.
5. **Cửa sổ có thể bị resize** trong multi-window hoặc trên thiết bị gập mà không tương ứng với thay đổi định hướng vật lý.

Với form trên màn hình nhỏ, chuyển sang hai cột chỉ vì độ rộng lớn thường không đủ. Một cách chọn đơn giản cho bài học:

```text
Nếu vùng content quá hẹp HOẶC quá thấp:
    → một cột, có cuộn dọc.
Nếu vừa đủ rộng VÀ đủ cao:
    → có thể bố trí hai pane;
      mỗi pane vẫn có cơ chế cuộn nếu nội dung dài.
```

Ngưỡng cụ thể như **600 dp chiều rộng** hoặc **480 dp chiều cao** trong ví dụ tiếp theo là **quy tắc thiết kế minh họa của màn hình ghi chú**, không phải tiêu chuẩn cứng áp dụng cho mọi ứng dụng. Hãy điều chỉnh theo nội dung, thành phần, font lớn và kiểm thử thiết bị.

## 5. Nhận diện anti-pattern trước khi viết code

### 5.1. Chiều cao cố định khiến nội dung bị cắt

```kotlin
// Không nên: chiều cao cố định cho form nhiều dòng.
Column(
    modifier = Modifier
        .fillMaxWidth()
        .height(280.dp)
) {
    Text("Chỉnh sửa ghi chú")
    OutlinedTextField(
        value = body,
        onValueChange = onBodyChange,
        label = { Text("Nội dung") }
    )
    Button(onClick = onSave) {
        Text("Lưu")
    }
}
```

Nếu văn bản hoặc nội dung dài hơn `280.dp`, bố cục có thể tràn hoặc làm nút Lưu không còn dễ sử dụng. Với một form, hãy ưu tiên chiều cao linh hoạt và **cuộn được**. Chiều cao cố định chỉ phù hợp khi phần tử thực sự cần kích thước cố định và đã kiểm tra font/thiết bị.

### 5.2. Ép tiêu đề chỉ một dòng

```kotlin
// Rủi ro nếu đây là nội dung bắt buộc đọc đầy đủ.
Text(
    text = "Đã lưu trên thiết bị, đang chờ đồng bộ",
    maxLines = 1,
    overflow = TextOverflow.Ellipsis
)
```

Với văn bản mang thông tin quan trọng, dấu ba chấm có thể che mất điều kiện “chờ đồng bộ”. Nên cho phép xuống dòng hoặc tách thông tin thành phần dễ đọc hơn. `maxLines = 1` chỉ nên dùng nếu nội dung có thể rút gọn một cách hợp lý và người dùng có đường khác để xem đầy đủ.

### 5.3. Cố chèn hai nút dài vào một hàng

```kotlin
// Hai nút chiếm nhiều không gian, dễ bị chèn ép ở 320 dp và font lớn.
Row {
    Button(onClick = onSave) {
        Text("Lưu ghi chú và quay lại danh sách")
    }
    OutlinedButton(onClick = onPreview) {
        Text("Xem trước")
    }
}
```

Trên cửa sổ hẹp hoặc font lớn, nên để chúng **xếp dọc**, hoặc dùng một thao tác chính và đưa thao tác phụ vào vị trí khác, tùy ưu tiên sản phẩm.

### 5.4. Lưu trạng thái form ở nơi dễ mất

Một form có thể bị Activity recreation khi đổi chiều. Nếu nội dung quan trọng chỉ nằm trong `remember { mutableStateOf(...) }` của Composable, nó có thể về giá trị ban đầu. `rememberSaveable` phù hợp với trạng thái UI nhỏ; nếu bản nháp quan trọng và dài, **Room hoặc tầng lưu bền vững** đáng tin cậy hơn khi cần giữ dữ liệu lâu dài.

Không nên giải quyết bài toán màn hình nhỏ bằng cách bắt Activity luôn chạy ở một hướng cố định. Việc khóa hướng có thể làm giảm khả năng sử dụng và không giải quyết font lớn/multi-window.

## 6. Quy tắc bố cục co giãn cho Compose

Một vài công cụ quan trọng:

| API / kỹ thuật | Công dụng | Lưu ý |
| --- | --- | --- |
| `Modifier.fillMaxWidth()` | Dùng chiều rộng khả dụng. | Không ép nội dung con vượt constraints. |
| `Modifier.weight(...)` trong `Row`/`Column` | Chia không gian giữa các phần tử. | Nếu văn bản vẫn dài, cần cho phép xuống dòng/cuộn. |
| `Modifier.widthIn(min = ..., max = ...)` | Giới hạn kích thước theo ngưỡng hợp lý. | Không dùng min quá lớn so với vùng hẹp. |
| `BoxWithConstraints` | Đọc `maxWidth` và `maxHeight` để chọn cấu trúc. | Đây là constraints của vùng composable, không phải toàn bộ thiết bị. |
| `Modifier.verticalScroll(rememberScrollState())` | Cho phép form vừa và nhỏ cuộn dọc. | Không đặt vùng cuộn dọc vô hạn bên trong một vùng cuộn cùng hướng mà thiếu constraints. |
| `LazyColumn` | Hiển thị danh sách dài hiệu quả. | Dùng key ổn định; áp dụng content padding. |
| `Modifier.imePadding()` | Thêm khoảng đệm theo bàn phím hiển thị khi cần. | Kết hợp có chủ đích với Scaffold và window insets để tránh padding đôi. |
| `MaterialTheme.typography` | Dùng text styles thích ứng với hệ thống. | Tránh tự vô hiệu hóa scaling. |
| `Scaffold` | Phân vùng app bar, content, FAB và insets. | Áp dụng `innerPadding`. |

Một nguyên tắc giúp tránh lỗi tràn bố cục: **nếu nội dung có thể lớn hơn vùng nhìn thấy, phải có một đường tiếp cận phần nằm ngoài màn hình** (cuộn, điều hướng theo bước hoặc bố cục khác), thay vì giả định mọi thứ đều vừa.

## 7. Ví dụ xuyên suốt: màn hình chỉnh sửa ghi chú thích ứng

Ta xây một màn hình có cùng state và callback nhưng thay **bố cục** theo constraints. Nó không biết dữ liệu được đọc từ Room hay WorkManager có đang chạy; những tầng đó cung cấp thông tin cho ViewModel.

### 7.1. State và hành động

```kotlin
data class NoteEditorUiState(
    val title: String = "",
    val body: String = "",
    val syncMessage: String = "Đã lưu trên thiết bị",
    val titleError: String? = null,
    val isSaving: Boolean = false
) {
    val canSave: Boolean
        get() = title.isNotBlank() &&
            titleError == null &&
            !isSaving
}
```

`canSave` là giá trị suy ra từ dữ liệu đã nhập và trạng thái lưu, không cần một biến mutable thứ hai để đồng bộ thủ công.

Hợp đồng của màn hình:

```kotlin
@Composable
fun AdaptiveNoteEditor(
    state: NoteEditorUiState,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSave: () -> Unit,
    onNavigateUp: () -> Unit,
    modifier: Modifier = Modifier
)
```

Đây là **stateless UI**: một component có thể được gọi với state từ ViewModel hoặc dữ liệu giả trong Preview/test.

### 7.2. Phần trường nhập dùng chung cho cả hai kiểu bố cục

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
private fun NoteEditorFields(
    state: NoteEditorUiState,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit
) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        OutlinedTextField(
            value = state.title,
            onValueChange = onTitleChange,
            label = { Text("Tiêu đề") },
            isError = state.titleError != null,
            supportingText = {
                state.titleError?.let { message ->
                    Text(message)
                }
            },
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = state.body,
            onValueChange = onBodyChange,
            label = { Text("Nội dung") },
            modifier = Modifier.fillMaxWidth(),
            minLines = 4
        )
    }
}
```

Không áp `height(56.dp)` cứng lên toàn bộ trường nhập hay `maxLines = 1` cho nội dung cần có nhiều dòng. Material 3 TextField tự xử lý nhiều hành vi nhập và hiển thị, nhưng vẫn cần bố trí đủ chỗ từ component cha.

### 7.3. Vùng thông báo và hành động

```kotlin
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier

@Composable
private fun NoteEditorActions(
    state: NoteEditorUiState,
    onSave: () -> Unit
) {
    Text(
        text = state.syncMessage,
        style = MaterialTheme.typography.bodyMedium
    )

    Button(
        onClick = onSave,
        enabled = state.canSave,
        modifier = Modifier.fillMaxWidth()
    ) {
        Text(if (state.isSaving) "Đang lưu" else "Lưu ghi chú")
    }

    if (state.isSaving) {
        CircularProgressIndicator()
    }
}
```

Ví dụ cần import `MaterialTheme`. Nút sử dụng `fillMaxWidth` trong vùng bố cục được cấp, không có chiều cao cố định hay chữ buộc một dòng. Trạng thái disabled phản ánh việc form không hợp lệ/đang lưu; phần hỗ trợ lỗi của TextField giúp giải thích tại sao người dùng chưa thể lưu.

### 7.4. Chọn một hoặc hai pane bằng cả chiều rộng và chiều cao

```kotlin
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AdaptiveNoteEditor(
    state: NoteEditorUiState,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSave: () -> Unit,
    onNavigateUp: () -> Unit,
    modifier: Modifier = Modifier
) {
    Scaffold(
        modifier = modifier,
        topBar = {
            TopAppBar(
                title = { Text("Chỉnh sửa ghi chú") },
                navigationIcon = {
                    TextButton(onClick = onNavigateUp) {
                        Text("Quay lại")
                    }
                }
            )
        }
    ) { innerPadding ->
        BoxWithConstraints(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .imePadding()
        ) {
            // Ngưỡng minh họa của form này, không phải chuẩn
            // cố định cho mọi ứng dụng Android.
            val onePane =
                maxWidth < 600.dp || maxHeight < 480.dp

            if (onePane) {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .verticalScroll(rememberScrollState())
                        .padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    NoteEditorFields(
                        state = state,
                        onTitleChange = onTitleChange,
                        onBodyChange = onBodyChange
                    )
                    NoteEditorActions(
                        state = state,
                        onSave = onSave
                    )
                }
            } else {
                Row(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(16.dp),
                    horizontalArrangement = Arrangement.spacedBy(20.dp)
                ) {
                    Column(
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxHeight()
                            .verticalScroll(rememberScrollState())
                    ) {
                        NoteEditorFields(
                            state = state,
                            onTitleChange = onTitleChange,
                            onBodyChange = onBodyChange
                        )
                    }

                    Column(
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxHeight()
                            .verticalScroll(rememberScrollState()),
                        verticalArrangement = Arrangement.spacedBy(16.dp)
                    ) {
                        NoteEditorActions(
                            state = state,
                            onSave = onSave
                        )
                    }
                }
            }
        }
    }
}
```

Đây là một ví dụ thiết kế có thể đưa vào dự án Material 3 sau khi bổ sung các import tương ứng (đặc biệt `ExperimentalMaterial3Api`, `TextButton`, `MaterialTheme`) và dependency Compose phù hợp. Các import `spacedBy` không phải import độc lập trong các phiên bản Compose thông thường: `Arrangement.spacedBy(...)` được dùng qua `Arrangement` (xem phần chú ý bên dưới).

**Đọc thuật toán:**

1. `Scaffold` đặt app bar và cung cấp `innerPadding` cho content.
2. `BoxWithConstraints` tính `maxWidth`, `maxHeight` của **vùng content hiện tại** sau các modifier bố cục.
3. Nếu vùng hẹp hoặc thấp, dùng **một cột cuộn dọc**. Đây là chiến lược tốt cho landscape trên điện thoại thấp.
4. Nếu đủ rộng và đủ cao, bố trí hai pane bằng `Row`; mỗi pane vẫn cuộn riêng vì nội dung có thể cao khi font lớn.
5. `imePadding()` dành vùng cho bàn phím khi cần. Trong dự án có thiết lập edge-to-edge/insets khác, hãy kiểm tra không áp IME padding hai lần ở các cấp bố cục.
6. `NoteEditorFields` và `NoteEditorActions` là các phần chung, nên chuyển bố cục không phải sao chép logic nhập/lưu.
7. Toàn bộ state và callback không đổi khi chuyển từ một pane sang hai pane.

**Quan trọng:** Đây là **ví dụ hướng dẫn**, chưa phải một màn hình production hoàn chỉnh. Khi chuyển giữa hai nhánh bố cục, state cuộn nội bộ, focus và vị trí con trỏ có thể phải được giữ/khôi phục có chủ đích. Dữ liệu đã nhập nên có nơi sở hữu ổn định (ViewModel hoặc state được save) để không mất khi Activity được tái tạo. Đặc biệt, phải kiểm thử khi IME đang mở vì kích thước khả dụng thay đổi.

## 8. Chọn ngưỡng theo nội dung, không chỉ theo orientation

Trong ví dụ có điều kiện:

```kotlin
val onePane = maxWidth < 600.dp || maxHeight < 480.dp
```

Điều này có chủ đích khác với:

```kotlin
val isLandscape = maxWidth > maxHeight
```

**`isLandscape` không trả lời đủ** câu hỏi liệu form có dùng được hay không:

- Thiết bị ngang có thể rộng 640 dp nhưng chỉ cao 340 dp. Hai pane không làm các TextField và nút Lưu có đủ chiều cao.
- Một cửa sổ ứng dụng trên tablet có thể bị thu nhỏ hẹp dù thiết bị vẫn đặt ngang.
- Foldable và multi-window có thể đổi kích thước vùng hiển thị mà không xoay thiết bị.
- Font lớn khiến một nội dung vốn vừa ở 480 dp chiều cao trở nên dài hơn.

Các breakpoint từ window size classes là điểm khởi đầu cho cấu trúc màn hình, nhưng **thử nghiệm thực tế với nội dung dài** mới giúp xác nhận quyết định. Với danh sách–chi tiết, việc chuyển một pane sang hai pane còn phụ thuộc khả năng điều hướng và chọn mục, không chỉ ngưỡng độ rộng.

### 8.1. Đừng dùng kích thước màn hình vật lý làm nguồn sự thật

Tránh đọc `DisplayMetrics.widthPixels` một lần rồi cố định layout dựa trên số đó. Trong ứng dụng hiện đại, vùng window có thể đổi khi chia màn hình, thay đổi kích thước, mở bàn phím hoặc di chuyển cửa sổ. `BoxWithConstraints` và window size class được tính theo vùng hiện tại giúp ứng dụng phản ứng tốt hơn.

### 8.2. Khi nào chuyển bố cục thành nhiều pane?

Chỉ chuyển khi:

- Mỗi pane vẫn có **chiều rộng đủ** cho dữ liệu của nó.
- Có **chiều cao hoặc vùng cuộn đủ** cho nội dung.
- Các thao tác chính tiếp cận được mà không cần cuộn qua quá nhiều nội dung không liên quan.
- Việc chuyển pane không khiến dữ liệu nhập, focus hoặc lựa chọn bị mất.
- Giao diện vẫn ổn ở font lớn và ngôn ngữ có chuỗi dài.

Nếu không đạt, giữ một pane và cuộn là lựa chọn đúng. Adaptive layout không có nghĩa cứ rộng hơn một chút là phải tạo nhiều cột.

## 9. Thanh công cụ trên màn hình thấp và cỡ chữ lớn

Top app bar chiếm không gian chiều cao đáng kể. Khi màn hình chỉ còn một vài trăm dp, hãy giữ thanh công cụ **gọn và có thứ bậc**.

Ví dụ cần tránh:

```kotlin
Row {
    Text("Chỉnh sửa ghi chú có nhiều thay đổi chưa đồng bộ")
    TextButton(onClick = onSave) {
        Text("Lưu toàn bộ thay đổi và trở lại danh sách")
    }
    TextButton(onClick = onPreview) {
        Text("Xem trước")
    }
}
```

Với màn hình hẹp, các thành phần có thể tranh nhau chiều rộng và mất khả năng hiển thị. Cách cải thiện có thể là:

- Dùng tiêu đề ngắn **“Chỉnh sửa ghi chú”**.
- Để hành động chính **“Lưu”** có nhãn ngắn, ý nghĩa rõ ràng.
- Chuyển hành động phụ vào overflow menu hoặc nội dung nếu không dùng thường xuyên.
- Cho phép tiêu đề cần thiết xuống dòng, nhưng tránh cố nhồi quá nhiều chữ vào app bar.
- Đảm bảo vùng chạm cho icon/button đủ lớn, thường hướng tới tối thiểu **48 × 48 dp** theo khuyến nghị về touch target.

Nếu một thông điệp quan trọng như “Chưa đồng bộ” quá dài để đặt trong app bar, hãy chuyển xuống phần content có thể cuộn thay vì cắt mất ý nghĩa.

### 9.1. Hàng công cụ linh hoạt

Nếu muốn hiển thị một nút cạnh tiêu đề bên trong vùng content, `Modifier.weight` giúp phần chữ chỉ sử dụng không gian còn lại:

```kotlin
@Composable
fun FlexibleHeader(
    title: String,
    onAction: () -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            text = title,
            modifier = Modifier.weight(1f)
        )

        TextButton(onClick = onAction) {
            Text("Mở")
        }
    }
}
```

Đoạn trên cho phép `Text` xuống dòng nếu cần. Tuy nhiên, nó **không bảo đảm mọi chuỗi đều vừa** ở cỡ chữ cực lớn; nếu hai phần vẫn chiếm quá nhiều diện tích, hãy chuyển sang `Column` theo constraints hoặc rút gọn nội dung.

## 10. Trạng thái form khi xoay màn hình và đổi kích thước

Một ứng dụng Android dùng Compose cần phân biệt:

| Loại state | Nên đặt ở đâu | Ví dụ |
| --- | --- | --- |
| Trạng thái nhỏ chỉ phục vụ trình bày | `rememberSaveable` khi cần khôi phục qua recreation | Tab đang chọn, mục đang mở. |
| State màn hình và validation | ViewModel, thường là `StateFlow` | Tiêu đề, lỗi nhập, trạng thái đang lưu. |
| Bản nháp dài quan trọng | Room hoặc lưu trữ bền vững khác | Nội dung ghi chú chưa hoàn tất nhưng cần giữ chắc chắn. |
| Dữ liệu đã commit | Room/repository | Ghi chú và trạng thái đồng bộ. |
| Công việc đồng bộ nền | WorkManager và tầng dữ liệu | Work request, retry, tiến độ đã được quản lý. |

`ViewModel` thường sống qua thay đổi cấu hình nhưng không sống sót qua **system-initiated process death**. Nếu người dùng cần giữ một bản nháp dài ngay cả khi task bị hủy hoặc tiến trình biến mất, nên có quy tắc lưu bản nháp vào Room. `SavedStateHandle` có thể giữ **ID bản nháp** hoặc vài tham số nhỏ để tải lại nội dung, thay vì lưu toàn bộ chuỗi và danh sách đối tượng lớn trong saved state.

### 10.1. ViewModel sở hữu form state

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

interface NoteRepository {
    suspend fun saveLocal(title: String, body: String)
}

class NoteEditorViewModel(
    private val repository: NoteRepository
) : ViewModel() {

    private val _uiState =
        MutableStateFlow(NoteEditorUiState())

    val uiState: StateFlow<NoteEditorUiState> =
        _uiState.asStateFlow()

    fun updateTitle(value: String) {
        _uiState.update { state ->
            state.copy(
                title = value,
                titleError = null
            )
        }
    }

    fun updateBody(value: String) {
        _uiState.update { state ->
            state.copy(body = value)
        }
    }

    fun save() {
        if (!_uiState.value.canSave) return

        val snapshot = _uiState.value

        viewModelScope.launch {
            _uiState.update { it.copy(isSaving = true) }

            try {
                repository.saveLocal(
                    title = snapshot.title,
                    body = snapshot.body
                )

                _uiState.update {
                    it.copy(
                        isSaving = false,
                        syncMessage =
                            "Đã lưu trên thiết bị, chờ đồng bộ"
                    )
                }
            } catch (cancelled: CancellationException) {
                // Coroutine bị hủy phải tiếp tục hủy đúng vòng đời.
                throw cancelled
            } catch (error: Exception) {
                // Lỗi I/O và retry cần chính sách cụ thể.
                _uiState.update {
                    it.copy(
                        isSaving = false,
                        syncMessage = "Chưa lưu được ghi chú"
                    )
                }
            }
        }
    }
}
```

Ví dụ cần import `kotlinx.coroutines.CancellationException` (hoặc lớp cancellation tương đương). Đây là đoạn minh họa logic state, chưa triển khai chính sách tự lưu bản nháp, lỗi chi tiết hoặc xử lý đồng thời toàn diện. Trong production, cần một cơ chế chặn lưu trùng chắc chắn ở tầng nghiệp vụ. ViewModel chịu trách nhiệm validation và ghi dữ liệu; nó không cần biết điện thoại đang dọc hay ngang.

### 10.2. Compose quan sát state theo lifecycle

```kotlin
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.compose.runtime.getValue

@Composable
fun NoteEditorRoute(
    viewModel: NoteEditorViewModel,
    onNavigateUp: () -> Unit
) {
    val state by viewModel.uiState
        .collectAsStateWithLifecycle()

    AdaptiveNoteEditor(
        state = state,
        onTitleChange = viewModel::updateTitle,
        onBodyChange = viewModel::updateBody,
        onSave = viewModel::save,
        onNavigateUp = onNavigateUp
    )
}
```

`collectAsStateWithLifecycle` giúp giao diện chỉ thu thập theo vòng đời phù hợp. Khi đổi định hướng, Activity có thể được tạo lại nhưng ViewModel vẫn giữ state nếu nó còn cùng scope của owner. Khi dữ liệu đến từ Room/Flow, UI được cập nhật từ nguồn thay vì giữ bản sao trong các Composable bố cục.

Không tạo `NoteEditorViewModel(...)` trực tiếp trong body Composable ở mỗi recomposition. Dùng ViewModel factory hoặc dependency injection theo vòng đời đúng.

## 11. Bàn phím (IME), edge-to-edge và vùng nhìn thấy

IME thường là yếu tố khiến layout ngang trên điện thoại nhỏ hỏng nặng nhất. Màn hình có thể cao 360 dp, nhưng sau app bar, system bars và bàn phím, vùng còn lại để nhập liệu có thể rất ít.

### 11.1. Kiểm tra đúng hành vi khi bàn phím xuất hiện

Thử tuần tự:

1. Đặt điện thoại ở chế độ ngang.
2. Bật cỡ chữ lớn.
3. Chạm trường **Nội dung** gần phía dưới.
4. Mở bàn phím.
5. Cuộn tới phần cuối nội dung và nút **Lưu**.
6. Đóng bàn phím, kiểm tra UI trở lại bình thường.
7. Xoay dọc/ngang khi nội dung đã nhập và xác nhận không bị mất.

Nếu nút Lưu bị che bởi IME và không thể cuộn tới, đó là lỗi sử dụng ngay cả khi giao diện nhìn vẫn đẹp khi bàn phím đóng.

### 11.2. Áp dụng insets có chủ đích

`Scaffold` trả `innerPadding` cho content; `Modifier.imePadding()` có thể dùng để tránh phần bàn phím khi hệ thống resize hoặc báo insets phù hợp. Tuy nhiên:

- Nếu parent đã áp dụng IME padding, con không nên cộng lại một cách vô ý.
- System bars và navigation bars có thể được tiêu thụ ở tầng khác.
- Có trường hợp dùng `contentPadding` của Lazy list thay vì `padding(innerPadding)` để phần cuối danh sách vẫn cuộn đến được.
- Khi dùng edge-to-edge, kiểm tra vùng chạm không bị che dưới các thanh hệ thống.
- Ứng dụng có thể chạy trên Android với chế độ resize/IME khác nhau; cần xác minh thực tế.

Vì vậy, **đừng “sửa” một lỗi bàn phím bằng cách cộng một số dp cố định**. Kiểm tra nguồn insets và bố cục đang nhận chúng.

### 11.3. Khi nào cần scroll?

- Biểu mẫu có nhiều trường: thường dùng `Column.verticalScroll` cho form nhỏ/vừa.
- Danh sách dài: dùng `LazyColumn`; không dựng hàng trăm item trong một `Column`.
- Bố cục hai pane: có thể cần vùng cuộn riêng từng pane.
- Màn hình quá thấp: ít nhất phải có cách đến được mọi nút và trường nhập, hoặc chuyển sang luồng nhiều bước.

**Không dùng hai vùng scroll cùng hướng lồng nhau** nếu không có giới hạn kích thước rõ ràng; điều đó có thể gây lỗi đo layout hoặc thao tác cuộn khó dự đoán.

## 12. Kiểm tra cỡ chữ lớn như một phần của accessibility

Cỡ chữ lớn không chỉ là một cấu hình có tính thẩm mỹ. Người dùng có thị lực hạn chế hoặc muốn đọc rõ cần nhìn đủ nội dung.

### 12.1. Điều gì phải bảo toàn?

- **Nội dung quan trọng:** nhãn trường, thông báo validation, trạng thái offline/chờ đồng bộ, nút Lưu.
- **Khả năng tương tác:** vùng nhấn không chồng lấn, phần tử có thể focus hoặc cuộn tới.
- **Thứ tự đọc:** khi đổi thành một cột, nội dung nên có thứ tự hợp lý với TalkBack và bàn phím.
- **Ngữ cảnh:** không thể chỉ dùng màu để thể hiện trạng thái lỗi hoặc thành công.
- **Bản địa hóa:** chuỗi tiếng Việt có dấu, từ dài, chuỗi đa ngôn ngữ phải được thử ở font lớn.

### 12.2. Những thiết kế thường chống accessibility

- Đặt `fontScale = 1f` hoặc ép chữ bằng `dp` để “giữ bố cục”.
- Đặt `maxLines = 1` và `TextOverflow.Clip` cho thông điệp bắt buộc đọc.
- Dùng hình ảnh có chữ nhúng sẵn thay cho `Text`, khiến font scale không có tác dụng.
- Cố định chiều cao tất cả các hàng form mà không xét supporting text.
- Dựa hoàn toàn vào icon mà không có nhãn `contentDescription` hoặc semantics.
- Thiết kế vùng nhấn quá nhỏ hoặc đặt hai vùng chạm sát nhau trên màn hình hẹp.

**Đừng giảm font của người dùng khi thấy layout tràn.** Hãy sửa cấu trúc: thêm cuộn, đổi hàng thành cột, bớt action thứ cấp, chuyển nội dung xuống dưới hoặc dùng dòng mới.

### 12.3. Test bằng nội dung dài thật

Một chuỗi ngắn như “Lưu” có thể luôn vừa, nhưng câu “Đã lưu trên thiết bị và sẽ đồng bộ khi có kết nối mạng” dễ bị cắt. Dùng dữ liệu tiếng Việt có dấu và dữ liệu thật được phép dùng để phát hiện lỗi. Nếu ứng dụng hỗ trợ nhiều ngôn ngữ, thử cả bản dịch dài hơn.

Trong form, đừng bỏ qua `supportingText`: nội dung validation có thể biến TextField một dòng thành component cao nhiều dòng.

## 13. Xây ma trận kiểm thử có thể lặp lại

Chỉ kiểm thử một ảnh chụp dọc là không đủ. Với bài toán này, nên có một ma trận tối thiểu:

| Kịch bản | Kích thước cửa sổ / điều kiện ví dụ | Font | IME | Kỳ vọng |
| --- | --- | --- | --- | --- |
| A | 360 × 640 dp, dọc | Mặc định | Đóng | Form dễ đọc, Lưu nhìn thấy hoặc cuộn tới được. |
| B | 640 × 360 dp, ngang | Mặc định | Đóng | Không ép hai pane quá thấp; Lưu tiếp cận được. |
| C | 360 × 640 dp, dọc | 200% nếu thiết bị hỗ trợ | Đóng | Không mất nhãn/trạng thái; có cuộn khi cần. |
| D | 640 × 360 dp, ngang | 200% nếu hỗ trợ | Đóng | Không cắt nội dung; có đường tới nút Lưu. |
| E | 640 × 360 dp, ngang | 200% nếu hỗ trợ | Mở | Trường đang focus và nút hành động vẫn sử dụng được. |
| F | 320 × 568 dp, dọc | Lớn | Mở | Form không bị chặn vĩnh viễn bởi bàn phím. |
| G | Cửa sổ thay đổi kích thước | Lớn | Đóng/mở | Dữ liệu đang nhập và state màn hình còn đúng. |
| H | Bản dịch dài + lỗi validation | Lớn | Mở | Nội dung lỗi đọc được; vùng chạm không chồng nhau. |

Kích thước dp được nêu là **môi trường thử nghiệm giả lập**, không cam kết độ phân giải vật lý hoặc dp chính xác của một model điện thoại. Với Android 14+, cách scale có thể phi tuyến, nên “200%” trong cài đặt không đồng nghĩa mọi dòng chữ được đo thành đúng gấp đôi.

### 13.1. Quy tắc PASS/FAIL quan sát được

Đánh dấu **PASS** khi:

1. Người dùng đọc được toàn bộ thông tin bắt buộc hoặc có đường rõ ràng để xem đầy đủ.
2. Nút Lưu và các hành động chính không bị che vĩnh viễn; có thể cuộn và nhấn.
3. Không có text/component chồng lấn nhau.
4. Chuyển dọc/ngang không xóa dữ liệu đang nhập chưa được phép xóa.
5. Khi mở/đóng bàn phím, focus không bị kẹt ở vùng không thể thấy.
6. TalkBack hoặc điều hướng bàn phím có thể tiếp cận các trường và thao tác.
7. Trạng thái loading, validation error và offline-sync đều hiển thị đúng khi font lớn.

Đánh dấu **FAIL** nếu bất kỳ thao tác bắt buộc nào không thể hoàn thành do bố cục, dù app không crash.

### 13.2. Kiểm tra cả trạng thái dữ liệu

Không chỉ kiểm tra layout khi form trống:

- Tiêu đề dài 80–120 ký tự.
- Nội dung nhiều đoạn và xuống dòng.
- Lỗi validation với hai hoặc ba dòng chữ.
- Trạng thái đang lưu với progress indicator.
- Thông báo “Đã lưu trên thiết bị, chờ đồng bộ”.
- Dữ liệu lấy từ Room chưa kịp hiển thị hoặc trả về lỗi.
- Người dùng xoay màn hình khi vừa nhập xong nhưng chưa bấm Lưu.

Điều này giúp phát hiện các lỗi bị che khi Preview chỉ hiển thị những chuỗi ngắn.

## 14. Preview trong Android Studio: phát hiện sớm trước khi chạy thiết bị

Jetpack Compose hỗ trợ `@Preview` để kiểm tra bố cục với kích thước/font khác nhau. Tạo những Preview riêng biệt:

```kotlin
import androidx.compose.ui.tooling.preview.Preview

@Preview(
    name = "Dọc - chữ mặc định",
    widthDp = 360,
    heightDp = 640,
    showBackground = true
)
@Preview(
    name = "Dọc - chữ lớn",
    widthDp = 360,
    heightDp = 640,
    fontScale = 2f,
    showBackground = true
)
@Preview(
    name = "Ngang - chữ lớn",
    widthDp = 640,
    heightDp = 360,
    fontScale = 2f,
    showBackground = true
)
@Composable
private fun AdaptiveNoteEditorPreview() {
    MaterialTheme {
        AdaptiveNoteEditor(
            state = NoteEditorUiState(
                title = "Ghi chú kiểm thử chiều ngang và cỡ chữ lớn",
                body = "Đoạn một: thử xuống dòng.\n" +
                    "Đoạn hai: thêm nội dung dài để kiểm tra cuộn.",
                syncMessage =
                    "Đã lưu trên thiết bị, chờ đồng bộ khi có mạng",
                titleError = null
            ),
            onTitleChange = {},
            onBodyChange = {},
            onSave = {},
            onNavigateUp = {}
        )
    }
}
```

Kích thước Preview cho phép so sánh cách Compose đo layout với cùng dữ liệu đầu vào; `fontScale = 2f` là một cấu hình mô phỏng giúp kiểm tra. **Preview không thay thế hệ thống bàn phím, window insets và vòng đời thật trên thiết bị**. Một số thay đổi về font scaling hoặc behavior phụ thuộc phiên bản Android trong runtime, vì vậy cần tiếp tục kiểm tra emulator/thiết bị tương ứng.

Đừng kết luận bố cục đạt yêu cầu chỉ vì trong Preview mọi chữ còn nhìn thấy ở vùng chụp. Cần kiểm tra nội dung cuộn cuối trang và hành động tương tác.

## 15. Compose UI test: khẳng định hành động còn tiếp cận được

Một kiểm thử Compose có thể đặt component trong môi trường có kích thước giới hạn rồi kiểm tra các node quan trọng.

### 15.1. Test vùng hẹp và thấp

```kotlin
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.width
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.unit.dp
import org.junit.Rule
import org.junit.Test

class AdaptiveNoteEditorTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun saveActionIsReachableInShortWindow() {
        rule.setContent {
            MaterialTheme {
                Box(
                    modifier = Modifier
                        .width(360.dp)
                        .height(320.dp)
                ) {
                    AdaptiveNoteEditor(
                        state = NoteEditorUiState(
                            title = "Một ghi chú",
                            body = "Nội dung dài để kiểm tra cuộn.",
                            syncMessage =
                                "Đã lưu trên thiết bị, chờ đồng bộ"
                        ),
                        onTitleChange = {},
                        onBodyChange = {},
                        onSave = {},
                        onNavigateUp = {}
                    )
                }
            }
        }

        rule.onNodeWithText("Lưu ghi chú")
            .performScrollTo()
            .assertExists()
    }
}
```

Ví dụ cần `androidx.compose.ui:ui-test-junit4` và cấu hình `androidTest` tương ứng. `performScrollTo()` yêu cầu một tổ tiên có semantics cuộn; nếu bố cục hoặc cây semantics thay đổi, test có thể cần xác định node và container chính xác hơn. `assertExists` xác nhận node hiện diện trong cây semantics; muốn đảm bảo **thật sự đang nhìn thấy và nhấn được**, hãy kiểm tra thêm `assertIsDisplayed()` sau cuộn và `performClick()`, cũng như chạy UI test trên thiết bị với font lớn.

### 15.2. Không nhầm “tồn tại” với “sử dụng được”

Một nút có thể tồn tại trong Compose semantics nhưng vẫn nằm ngoài viewport hoặc bị che. Vì vậy cần kết hợp:

- `assertExists()`: node có mặt.
- `performScrollTo()`: cuộn tới node khi có ancestor hỗ trợ cuộn.
- `assertIsDisplayed()`: xác nhận nhìn thấy theo semantics test.
- `performClick()`: xác nhận tương tác được và callback chạy.

Nếu nút trong form chỉ enabled khi có tiêu đề, đảm bảo test cung cấp `title` hợp lệ. Khi test lỗi validation, kiểm tra thông báo cũng có thể cuộn tới và đọc được.

### 15.3. Test screenshot/regression

Bộ ảnh chuẩn có thể gồm các trường hợp dọc/ngang/font lớn/trạng thái lỗi. Khi thay đổi Material 3, padding hoặc kiểu chữ, đối chiếu ảnh giúp phát hiện lỗi hình học. Tuy nhiên screenshot chỉ kiểm tra một trạng thái, nên cần UI test và thử thủ công cho thao tác cuộn, IME và TalkBack.

### 15.4. Chạy trên emulator và thiết bị thật

Hãy thử ít nhất:

1. Một máy ảo màn hình nhỏ, hỗ trợ xoay ngang.
2. Cài đặt **Display size and text → Font size** ở mức lớn được thiết bị hỗ trợ.
3. Thử font lớn cả khi đặt ngang và dọc.
4. Mở bàn phím thật trong emulator hoặc thiết bị, nhập nhiều dòng rồi cuộn tới Lưu.
5. Bật TalkBack hoặc công cụ trợ năng tương đương để kiểm tra tên, thứ tự và vùng nhấn.
6. Đổi chiều màn hình khi đang nhập; xác nhận state/Room không sai lệch.

Tên mục cài đặt font size có thể khác theo nhà sản xuất và phiên bản Android. Sau khi kiểm thử, khôi phục cài đặt nếu bạn đang dùng thiết bị chung.

## 16. Liên hệ với Room, WorkManager và offline-first

Điều chỉnh bố cục không nên làm thay đổi nghiệp vụ lưu/đồng bộ ghi chú.

```mermaid
flowchart TD
    UI[Adaptive Compose UI] --> VM[NoteEditorViewModel]
    VM --> REPO[Repository]
    REPO --> DB[(Room: dữ liệu cục bộ)]
    WM[WorkManager: đồng bộ nền] --> REPO
    REPO --> API[API từ xa]
    DB --> VM
```

Nguyên tắc phân vai:

- `AdaptiveNoteEditor` nhận `NoteEditorUiState` và callback; không gọi DAO hoặc WorkManager trực tiếp.
- `ViewModel` giữ state nhập liệu, validation, loading, lỗi và cung cấp `StateFlow` cho Compose.
- `Room` lưu ghi chú hoặc bản nháp quan trọng, có thể phát dữ liệu qua `Flow`.
- `WorkManager` thực hiện công việc nền có yêu cầu bền vững, ví dụ đồng bộ khi kết nối trở lại.
- Khi dữ liệu đồng bộ thay đổi, ViewModel cập nhật `syncMessage`; UI hiển thị nó theo constraints hiện có, có thể xuống dòng và cuộn.

Điều quan trọng là **không đồng nhất “đã lưu trên thiết bị” với “đã đồng bộ lên máy chủ”**. Khi một thông báo thay đổi và dài hơn, layout phải tiếp nhận mà không làm mất hành động Lưu. Đây cũng là lý do phải test state offline trong kịch bản chữ lớn.

Sau khi bố cục đã hoạt động, kiểm thử dữ liệu và công việc nền vẫn cần thực hiện riêng. Một màn hình hiển thị đúng không chứng minh Room migration, retry hoặc chính sách đồng bộ là đúng.

## 17. Bài thực hành: sửa màn hình không dùng được ở chế độ ngang

### 17.1. Tình huống

Ứng dụng việc cần làm có một form **Tạo công việc**:

- Trường `title`: “Chuẩn bị bản phát hành Android”.
- Trường `description`: “Kiểm tra Compose, Room, WorkManager và các điều kiện phát hành lên Google Play”.
- Thông báo validation: “Tiêu đề bắt buộc và không được dài hơn giới hạn do sản phẩm quy định”.
- Nút `"Lưu công việc"`.
- Trạng thái offline: “Đã lưu trên thiết bị; sẽ đồng bộ khi có mạng”.

Developer đã cố định form:

```kotlin
Column(
    modifier = Modifier
        .fillMaxWidth()
        .height(300.dp)
) {
    // Hai TextField, thông báo lỗi, trạng thái sync và Button.
}
```

Ở điện thoại dọc với cỡ chữ mặc định form có vẻ vừa. Khi xoay ngang và tăng font size, nút lưu không còn nhìn thấy hoặc nhấn được.

### 17.2. Nhiệm vụ

1. Nêu ít nhất **ba lý do** vì sao `height(300.dp)` dễ gây lỗi trong ngữ cảnh này.
2. Thiết kế lại vùng content để các trường và nút có thể **cuộn dọc**.
3. Dùng `BoxWithConstraints` để chọn một cột khi không gian thấp, kể cả khi chiều rộng tương đối lớn.
4. Không khóa orientation và không tự giảm font scale do người dùng chọn.
5. Giữ trạng thái biểu mẫu trong ViewModel hoặc cơ chế phù hợp để xoay màn hình không xóa nội dung.
6. Khi hiển thị trạng thái “Chờ đồng bộ”, đảm bảo câu này đọc được đầy đủ ở font lớn.
7. Thử trường hợp bàn phím mở; kiểm tra nút Lưu vẫn có đường tiếp cận.
8. Đề xuất một ma trận tối thiểu gồm **dọc/ngang × font thường/lớn**, và thêm ít nhất một ca IME mở.
9. Nêu các bài kiểm thử phải bổ sung cho ứng dụng thật sau khi UI đạt yêu cầu.

### 17.3. Gợi ý tự đối chiếu

<details>
<summary>Mở hướng tiếp cận và lời giải minh họa</summary>

**Vì sao layout cũ lỗi:** (1) chiều cao container không tăng khi TextField thêm supporting text; (2) font lớn làm nội dung chiếm nhiều dòng hơn; (3) landscape và bàn phím giảm chiều cao khả dụng; (4) không có đường cuộn cho phần nằm ngoài viewport.

**Cách tổ chức mới:** Đưa form vào `Column(Modifier.verticalScroll(rememberScrollState()))`; dùng `Scaffold` và `innerPadding`; xử lý IME insets có chủ đích. Chỉ tạo hai pane nếu đủ **cả** chiều rộng lẫn chiều cao và vẫn có scrolling cho nội dung dài.

```kotlin
@Composable
fun TaskFormBody(
    title: String,
    description: String,
    onTitleChange: (String) -> Unit,
    onDescriptionChange: (String) -> Unit,
    onSave: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = title,
            onValueChange = onTitleChange,
            label = { Text("Tiêu đề") },
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = description,
            onValueChange = onDescriptionChange,
            label = { Text("Mô tả") },
            minLines = 4,
            modifier = Modifier.fillMaxWidth()
        )

        Text(
            "Đã lưu trên thiết bị; sẽ đồng bộ khi có mạng"
        )

        Button(
            onClick = onSave,
            enabled = title.isNotBlank(),
            modifier = Modifier.fillMaxWidth()
        ) {
            Text("Lưu công việc")
        }
    }
}
```

Đây là **phần thân form**; khi đặt vào cửa sổ thật, parent cần cấp **chiều cao hữu hạn**, áp dụng insets và cho phép cuộn. Validation và quá trình lưu thật phải được quản lý ở ViewModel/repository; không chỉ chặn bằng `enabled` của Button.

**Ma trận tối thiểu:** dọc + font thường; ngang + font thường; dọc + font lớn; ngang + font lớn; ngang + font lớn + IME. Thêm thông báo validation dài và dữ liệu nhiều dòng để kiểm tra phần tử tràn.

**Kiểm thử ngoài UI:** kiểm tra bản nháp/ghi dữ liệu Room, xử lý lỗi lưu, WorkManager đồng bộ khi có mạng và logic retry. Các kiểm thử này độc lập với việc layout đã hiển thị đúng.

</details>

## 18. Lỗi thường gặp và cách phòng tránh

| Sai lầm | Kết quả dễ gặp | Cách sửa |
| --- | --- | --- |
| Chỉ test portrait, font mặc định | Lỗi landscape/font lớn không được phát hiện. | Lập ma trận thử theo orientation và font. |
| Cố định chiều cao cả form | Nút và thông báo bị cắt. | Dùng layout linh hoạt và cuộn. |
| Chỉ dựa trên `width > height` | Điện thoại ngang nhưng form hai pane quá thấp. | Xem cả constraints chiều rộng và chiều cao. |
| Dùng kích thước màn hình vật lý thay vì window | Multi-window và resize tạo bố cục sai. | Dùng window metrics/`BoxWithConstraints` phù hợp. |
| Ép chữ một dòng cho thông tin quan trọng | Mất nội dung cần hiểu. | Cho xuống dòng hoặc bố trí lại nội dung. |
| Đưa quá nhiều action lên app bar | Icon/text chồng lấn ở cửa sổ hẹp. | Giữ hành động quan trọng, đưa phụ vào menu. |
| Quên padding từ `Scaffold` | Nội dung nằm dưới app bar/system bars. | Áp dụng `innerPadding` đúng nơi. |
| IME che nút Lưu | Không thể hoàn tất form. | Kiểm tra insets, vùng cuộn và focus. |
| Áp `imePadding()` ở nhiều parent | Khoảng trắng dư, nội dung bị đẩy quá cao. | Có một chiến lược tiêu thụ IME insets rõ ràng. |
| Lưu bản nháp dài chỉ trong `remember` | Dữ liệu mất khi tạo lại Activity hoặc process death. | ViewModel và lưu Room/draft ID theo nhu cầu bền vững. |
| Dùng font `dp` để tránh tăng cỡ chữ | Không tôn trọng thiết lập trợ năng. | Dùng `sp`/Material typography, sửa bố cục. |
| Chỉ dùng `assertExists` cho nút | Nút có thể tồn tại nhưng ở ngoài viewport. | Cuộn, xác minh hiển thị và nhấn được. |
| Chỉ nhìn Preview | Bỏ qua IME, insets và hành vi runtime. | Test emulator/thiết bị thật, nhiều phiên bản Android. |
| Để UI gọi Room/WorkManager | Bố cục gắn với nghiệp vụ, khó kiểm thử. | Hoist state/callback và xử lý ở tầng thích hợp. |

## 19. Checklist trước khi hoàn thành giao diện

- [ ] Đã thử màn hình **dọc và ngang** trên điện thoại nhỏ.
- [ ] Đã thử cỡ chữ lớn, gồm mức lớn nhất thiết bị hỗ trợ khi khả thi.
- [ ] Không dùng chiều cao cố định cho vùng có nội dung dài và thay đổi.
- [ ] Thông tin bắt buộc không bị cắt mà không có đường truy cập.
- [ ] Trường nhập và hành động Lưu vẫn dùng được khi **IME mở**.
- [ ] Đã xét `innerPadding`, system bars, navigation bars và keyboard insets.
- [ ] Không áp padding IME/system bars trùng lặp.
- [ ] Breakpoint dựa trên vùng khả dụng và nhu cầu nội dung, không chỉ orientation.
- [ ] Các phần tử dài có đường cuộn thích hợp.
- [ ] Bố cục rộng không làm hai pane trở nên quá thấp hoặc quá hẹp.
- [ ] State form không mất chỉ vì đổi chiều; bản nháp quan trọng được lưu bền vững.
- [ ] Validation, loading, error và offline status đều được thử ở font lớn.
- [ ] Nút chỉ có biểu tượng có nhãn trợ năng; vùng chạm đủ lớn.
- [ ] Đã chạy Preview và thử trên emulator/thiết bị thực tế.
- [ ] Đã kiểm tra cả việc **nhìn thấy** lẫn **nhấn được** hành động, không chỉ node tồn tại.
- [ ] Đã kiểm thử riêng luồng dữ liệu Room và WorkManager theo yêu cầu nghiệp vụ.

## 20. Tài liệu chính thức tham khảo

- [Android Developers — Build adaptive apps](https://developer.android.com/develop/ui/compose/layouts/adaptive): thiết kế bố cục thích ứng theo kích thước cửa sổ.
- [Android Developers — Window size classes](https://developer.android.com/develop/ui/compose/layouts/adaptive/use-window-size-classes): phân loại vùng hiển thị.
- [Android Developers — Compose layouts and constraints](https://developer.android.com/develop/ui/compose/layouts/constraints-modifiers): constraints, đo layout và Modifier.
- [Android Developers — Compose insets](https://developer.android.com/develop/ui/compose/system/insets): system bars, edge-to-edge và bàn phím.
- [Android Developers — Compose previews](https://developer.android.com/develop/ui/compose/tooling/previews): cấu hình Preview với kích thước và font scale.
- [Android Developers — Compose testing](https://developer.android.com/develop/ui/compose/testing): kiểm tra Semantics và tương tác.
- [Android 14 — Non-linear font scaling](https://developer.android.com/about/versions/14/features#non-linear-font-scaling): cơ chế thay đổi font lớn.
- [Android Developers — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility): semantics, vùng chạm và trải nghiệm trợ năng.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): state hoisting, rememberSaveable và luồng cập nhật UI.

**Ghi nhớ:** Một bố cục Android chỉ thật sự thích ứng khi nội dung và hành động **vẫn có thể sử dụng** ở không gian hẹp hoặc thấp, với cỡ chữ do người dùng chọn. Đặc biệt trong **landscape trên điện thoại nhỏ**, hãy kiểm tra chiều cao cùng với chiều rộng, cho phép form cuộn, xử lý IME/insets, giữ state ở đúng tầng và thử nghiệm cả Preview lẫn thiết bị thật. Với Compose, ViewModel, Room và WorkManager, bố cục có thể thay đổi mà logic dữ liệu vẫn ổn định.
