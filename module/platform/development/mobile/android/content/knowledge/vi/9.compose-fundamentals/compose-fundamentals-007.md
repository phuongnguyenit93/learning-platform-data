# Dùng Preview với trạng thái có dữ liệu, trống và lỗi

Trong ứng dụng Android xây dựng bằng **Kotlin và Jetpack Compose**, một màn hình danh sách không chỉ có trường hợp hiển thị dữ liệu. Khi người dùng vừa cài ứng dụng, danh sách có thể **trống**; khi tải dữ liệu thất bại, màn hình cần một **trạng thái lỗi** cùng hướng xử lý. Nếu chỉ xem màn hình có ba dòng dữ liệu mẫu, bạn dễ bỏ sót thông báo bị cắt, nút thử lại nằm sai vị trí hoặc vùng trống thiếu hướng dẫn rõ ràng.

**Compose Preview** cho phép xem các hàm `@Composable` trong Android Studio ngay khi phát triển. Thay vì phải chạy ứng dụng, đăng nhập, xóa cơ sở dữ liệu hoặc cố tình ngắt mạng để tạo mỗi tình huống, bạn có thể cung cấp **trạng thái mẫu xác định trước** cho cùng một thành phần giao diện.

Bài học thuộc chương **Nền tảng Compose** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Bạn sẽ thiết kế một màn hình danh sách ghi chú có thể Preview với ba trạng thái **có dữ liệu, trống và lỗi**, bổ sung trạng thái **đang tải** và học cách tách ViewModel, Room, Flow và các thao tác nền ra khỏi phần UI được Preview.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Tạo một hàm `@Preview` và hiển thị kết quả trong Android Studio.
2. Phân biệt composable trình bày giao diện và composable kết nối dữ liệu thật.
3. Mô hình hóa ba trạng thái có dữ liệu, trống, lỗi bằng kiểu dữ liệu Kotlin rõ ràng.
4. Viết ba hàm Preview có tên riêng nhưng dùng **cùng một màn hình**, không nhân bản mã UI.
5. Sử dụng dữ liệu giả ổn định; không yêu cầu cơ sở dữ liệu, API, ViewModel hoặc WorkManager chạy trong Preview.
6. Dùng `PreviewParameterProvider` khi muốn sinh nhiều bản xem trước từ một danh sách trạng thái mẫu.
7. Kiểm tra cách hiển thị khi thay kích thước, chữ lớn, dark mode và chuỗi văn bản dài.
8. Phân biệt kiểm tra bố cục bằng Preview với kiểm thử hành vi và truy cập dữ liệu trên emulator/thiết bị.

**Điều kiện:** Dự án Android Studio đã cấu hình Jetpack Compose và Material 3, có Gradle Sync thành công. Kiến thức cơ bản về hàm `@Composable`, tham số Kotlin và `Modifier` là đủ cho phần chính; ViewModel/Flow và Room được dùng trong phần mở rộng.

## 2. Compose Preview là gì?

Một hàm `@Composable` mô tả UI từ dữ liệu đầu vào. Công cụ Preview trong Android Studio có thể dựng một composable được đánh dấu bằng `@Preview` trong vùng thiết kế, giúp người phát triển xem nhanh cách các thành phần được bố trí.

Ví dụ tối thiểu:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview

@Preview(showBackground = true)
@Composable
private fun WelcomePreview() {
    Text("Xin chào Jetpack Compose")
}
```

Ở phiên bản Android Studio có hỗ trợ Compose Preview, mở tệp Kotlin chứa hàm này rồi chọn chế độ **Split** hoặc **Design** của trình chỉnh sửa. Bạn có thể yêu cầu làm mới bản xem trước khi nội dung thay đổi.

**Preview giúp xem UI trong quá trình thiết kế**, nhưng không tương đương việc đã kiểm tra ứng dụng đầy đủ trên một thiết bị. Android Studio có thể cần Gradle Sync và biên dịch các thành phần liên quan để dựng Preview; Preview không có nghĩa là mọi API Android hoặc mọi luồng chạy nền đều hoạt động như trên điện thoại.

| Phần | Preview giúp kiểm tra | Cần chạy ứng dụng/kiểm thử riêng |
| --- | --- | --- |
| Text, icon, card, button, danh sách | Vị trí, khoảng cách, màu sắc, typography, độ dài văn bản. | Hành vi điều hướng và tương tác với dữ liệu thật. |
| Trạng thái có dữ liệu | Bố cục khi có nhiều bản ghi giả. | Kết quả đọc từ Room/API có đúng hay không. |
| Trạng thái trống | Hướng dẫn, nút tạo mới, khoảng trống thị giác. | Khi dữ liệu thật rỗng, luồng trạng thái có phát đúng không. |
| Trạng thái lỗi | Thông báo lỗi, vị trí và kích thước nút thử lại. | Xử lý exception, retry, mất mạng và vòng đời thật. |
| Chế độ tối, kích thước màn hình | So sánh giao diện ở các cấu hình Preview. | Tính tương thích và hiệu năng trên emulator/thiết bị. |

Một màn hình có Preview tốt thường dễ kiểm thử hơn vì phần UI đã được thiết kế để **nhận dữ liệu và callback như tham số**.

## 3. Điều kiện để Preview hoạt động

Dự án cần thiết lập Compose thông thường và các thư viện tooling phù hợp với bộ phiên bản đang sử dụng. Ví dụ phần dependency trong `app/build.gradle.kts` khi đã dùng Compose BOM:

```kotlin
dependencies {
    // Giữ các dependency Compose / Material 3 đang dùng của dự án.
    implementation(platform(libs.androidx.compose.bom))

    // API annotation @Preview:
    implementation("androidx.compose.ui:ui-tooling-preview")

    // Thành phần tooling phục vụ chế độ debug / xem trước:
    debugImplementation("androidx.compose.ui:ui-tooling")
}
```

Đây là **đoạn cấu hình minh họa**, không phải toàn bộ file Gradle có thể build độc lập. Ví dụ giả định catalog hiện có alias `libs.androidx.compose.bom`; tên alias thực tế có thể khác. Nếu dự án không dùng catalog/BOM, hãy khai báo phiên bản tương thích theo hướng dẫn cấu hình Compose của dự án. Không lặp lại các dependency đã được khai báo.

Để code ví dụ Material 3 trong bài hoạt động, module còn phải có dependency Material 3 và cơ chế Compose compiler phù hợp phiên bản Kotlin/AGP. Các hàm `@Preview` không yêu cầu ứng dụng phải cài trên emulator, nhưng cần môi trường Android Studio và công cụ Compose Preview hoạt động.

**Cách nhận diện lỗi ban đầu:**

- Không resolve được `androidx.compose.ui.tooling.preview.Preview`: kiểm tra dependency preview và Gradle Sync.
- Không thấy vùng Preview: kiểm tra tệp nằm trong module Android có Compose, annotation `@Preview` đã khai báo và chế độ hiển thị của IDE.
- Preview báo lỗi biên dịch: sửa lỗi Kotlin/Compose ở file hoặc module trước khi điều tra vấn đề giao diện.
- Preview báo không tải được hình ảnh/network hoặc không tạo được ViewModel: kiểm tra việc composable đã vô tình phụ thuộc tài nguyên runtime hay chưa.

## 4. Thiết kế màn hình từ các trạng thái rõ ràng

Giả sử màn hình “Ghi chú” lấy danh sách từ Room. Nếu có ít nhất một ghi chú, màn hình hiện các thẻ; nếu dữ liệu rỗng, hiển thị lời mời tạo ghi chú; nếu repository gặp lỗi, hiển thị thông báo và nút **Thử lại**.

Có thể mô hình hóa trạng thái như sau:

```kotlin
data class NoteCardUi(
    val id: String,
    val title: String,
    val excerpt: String,
    val updatedLabel: String
)

sealed interface NotesUiState {
    data class Data(val notes: List<NoteCardUi>) : NotesUiState

    object Empty : NotesUiState

    data class Error(val message: String) : NotesUiState

    object Loading : NotesUiState
}
```

Đây là kiểu dữ liệu của **tầng UI**, không phải Room `@Entity` hoặc response API. UI có thể hiển thị mà không biết dữ liệu đến từ cơ sở dữ liệu, mạng hay bộ dữ liệu giả.

**Vì sao dùng các trạng thái riêng?**

- Với `Data`, giao diện nhận danh sách có thể hiển thị.
- Với `Empty`, giao diện hướng dẫn người dùng làm gì tiếp theo.
- Với `Error`, giao diện trình bày vấn đề và hành động thử lại.
- Với `Loading`, giao diện báo chưa có kết quả đọc dữ liệu.

Các trường hợp được biểu diễn bằng `sealed interface` giúp `when` kiểm tra đủ nhánh ở thời điểm biên dịch. Bài này quy ước `Data` chỉ dùng khi danh sách có ít nhất một phần tử; nếu repository trả danh sách rỗng, tầng chuyển đổi trạng thái nên trả `Empty`. Đây là **quy ước cần được giữ nhất quán**, vì bản thân Kotlin không cấm tạo `Data(emptyList())`.

### 4.1. Trạng thái không đồng nghĩa với thao tác

Dữ liệu trạng thái nên mô tả **màn hình đang là gì**. Một hành động như nhấn nút “Thử lại” hay chọn ghi chú nên được đưa ra ngoài dưới dạng callback:

- `onRetry: () -> Unit`: người dùng muốn đọc lại dữ liệu.
- `onCreate: () -> Unit`: người dùng muốn tạo ghi chú.
- `onNoteClick: (String) -> Unit`: người dùng chọn ghi chú theo id.

Preview có thể truyền các callback rỗng `{}` chỉ để dựng UI. Trong ứng dụng thật, màn hình gọi logic ở ViewModel hoặc lớp điều hướng. Vì thế **Preview không phải giả vờ có kết nối mạng hoặc Room**.

## 5. Xây dựng composable trình bày dùng chung

Tạo một tệp Kotlin trong source set giao diện của module. Đoạn dưới đây là ví dụ màn hình tự chứa: một composable tiêu đề, danh sách thẻ và thông điệp cho từng trạng thái.

```kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotesScreen(
    state: NotesUiState,
    onNoteClick: (String) -> Unit,
    onCreate: () -> Unit,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .fillMaxSize()
            .padding(16.dp)
    ) {
        Text(
            text = "Ghi chú",
            style = MaterialTheme.typography.headlineMedium
        )
        Spacer(modifier = Modifier.height(16.dp))

        when (state) {
            is NotesUiState.Data -> {
                LazyColumn(
                    modifier = Modifier.fillMaxSize(),
                    verticalArrangement =
                        Arrangement.spacedBy(12.dp)
                ) {
                    items(
                        items = state.notes,
                        key = { note -> note.id }
                    ) { note ->
                        Card(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clickable { onNoteClick(note.id) }
                        ) {
                            Column(
                                modifier = Modifier.padding(16.dp),
                                verticalArrangement =
                                    Arrangement.spacedBy(6.dp)
                            ) {
                                Text(
                                    text = note.title,
                                    style = MaterialTheme.typography.titleMedium
                                )
                                Text(
                                    text = note.excerpt,
                                    style = MaterialTheme.typography.bodyMedium
                                )
                                Text(
                                    text = note.updatedLabel,
                                    style = MaterialTheme.typography.labelSmall
                                )
                            }
                        }
                    }
                }
            }

            NotesUiState.Empty -> {
                NotesFeedback(
                    title = "Chưa có ghi chú",
                    message = "Tạo ghi chú đầu tiên để bắt đầu.",
                    actionLabel = "Tạo ghi chú",
                    onAction = onCreate,
                    modifier = Modifier.weight(1f)
                )
            }

            is NotesUiState.Error -> {
                NotesFeedback(
                    title = "Không thể tải ghi chú",
                    message = state.message,
                    actionLabel = "Thử lại",
                    onAction = onRetry,
                    modifier = Modifier.weight(1f)
                )
            }

            NotesUiState.Loading -> {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .weight(1f),
                    verticalArrangement = Arrangement.Center,
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    CircularProgressIndicator()
                    Spacer(modifier = Modifier.height(12.dp))
                    Text("Đang tải ghi chú...")
                }
            }
        }
    }
}

@Composable
private fun NotesFeedback(
    title: String,
    message: String,
    actionLabel: String,
    onAction: () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text(
            text = title,
            style = MaterialTheme.typography.titleLarge
        )
        Spacer(modifier = Modifier.height(8.dp))
        Text(
            text = message,
            style = MaterialTheme.typography.bodyMedium
        )
        Spacer(modifier = Modifier.height(16.dp))
        Button(onClick = onAction) {
            Text(actionLabel)
        }
    }
}
```

**Đặc điểm cốt lõi:** `NotesScreen` nhận một `NotesUiState` và các callback. Hàm không tự khởi tạo ViewModel, không gọi DAO Room và không tạo HTTP request. Đây là cách tách **UI trình bày** khỏi **UI lấy dữ liệu**, giúp truyền bất kỳ trạng thái mẫu nào vào Preview.

### 5.1. Đọc từng nhánh giao diện

| Nhánh của `when` | Người dùng nhìn thấy | Điều cần kiểm tra trong Preview |
| --- | --- | --- |
| `Data` | Tiêu đề và các thẻ ghi chú. | Có bị cắt chữ, card giãn bất hợp lý, danh sách dài có cuộn không? |
| `Empty` | Lời giải thích và nút tạo ghi chú. | Trạng thái trống có rõ nghĩa và có hành động tiếp theo không? |
| `Error` | Thông điệp lỗi và nút thử lại. | Nội dung có dễ đọc, nút có đủ rõ và không bị che ở màn hình nhỏ không? |
| `Loading` | Thanh tiến trình và nhãn đang tải. | Có bố cục dễ hiểu khi chưa biết kết quả không? |

`LazyColumn` thích hợp cho danh sách nhiều bản ghi; `key = { note.id }` sử dụng id ổn định để Compose quản lý danh sách. `Modifier.weight(1f)` trên các màn hình phản hồi giúp đưa nội dung chính vào không gian còn lại sau tiêu đề.

**Giới hạn của ví dụ:** Các dòng giao diện ở đây cố ý ngắn gọn. Trong sản phẩm thực, bổ sung accessibility semantics, độ tương phản, chuỗi dịch từ resource, định dạng ngày giờ theo locale và hành vi điều hướng phù hợp. Các nút chỉ gọi callback; code phía trên không xác định hành động tiếp theo.

## 6. Chuẩn bị dữ liệu mẫu xác định trước

Để ba bản xem trước có ý nghĩa, hãy dùng dữ liệu mẫu thể hiện các tình huống khác nhau. Không tạo giá trị ngẫu nhiên hoặc gọi đồng hồ/mạng mỗi lần Preview chạy.

```kotlin
object NotesPreviewSamples {
    val populated = NotesUiState.Data(
        notes = listOf(
            NoteCardUi(
                id = "note-01",
                title = "Ý tưởng ứng dụng Compose",
                excerpt = "Tách màn hình khỏi ViewModel để dễ xem Preview.",
                updatedLabel = "Đã sửa hôm nay"
            ),
            NoteCardUi(
                id = "note-02",
                title = "Danh sách việc cần làm",
                excerpt = "Thêm Room để lưu và đọc ghi chú khi không có mạng.",
                updatedLabel = "Đã sửa hôm qua"
            ),
            NoteCardUi(
                id = "note-03",
                title = "Kế hoạch kiểm thử",
                excerpt = "Kiểm tra trạng thái có dữ liệu, trống và lỗi.",
                updatedLabel = "Đã sửa trong tuần"
            )
        )
    )

    val empty: NotesUiState = NotesUiState.Empty

    val error: NotesUiState = NotesUiState.Error(
        message = "Kết nối gián đoạn. Vui lòng thử lại."
    )

    val loading: NotesUiState = NotesUiState.Loading
}
```

Bộ dữ liệu cố định đem lại ba lợi ích:

1. Các thành viên trong nhóm xem **cùng một nội dung** khi mở Preview.
2. Khi bố cục thay đổi, có thể so sánh kết quả cũ và mới nhất quán.
3. Dữ liệu không phụ thuộc trạng thái đăng nhập, cơ sở dữ liệu cục bộ, mạng hay đồng hồ.

Dữ liệu giả cũng cần **thực tế**: tiêu đề ngắn, tiêu đề dài, dấu tiếng Việt, nội dung nhiều dòng và các giá trị mép. Tránh chỉ dùng một từ `"Test"` vì chữ thật có thể khiến bố cục thay đổi.

**Không dùng dữ liệu người dùng thật hoặc thông tin nhạy cảm** làm nội dung mẫu của Preview được lưu trong mã nguồn.

## 7. Tạo ba Preview độc lập, có tên rõ ràng

Thêm các hàm `@Preview` trong tệp Kotlin cùng package với `NotesScreen`. Ta dùng một hàm `NotesPreviewFrame` để thống nhất theme và vùng nền, sau đó tạo ba Preview với ba input khác nhau.

```kotlin
import android.content.res.Configuration
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.tooling.preview.Preview

@Composable
private fun NotesPreviewFrame(
    state: NotesUiState,
    onRetry: () -> Unit = {}
) {
    val colors =
        if (isSystemInDarkTheme()) darkColorScheme()
        else lightColorScheme()

    MaterialTheme(colorScheme = colors) {
        Surface(modifier = Modifier.fillMaxSize()) {
            NotesScreen(
                state = state,
                onNoteClick = {},
                onCreate = {},
                onRetry = onRetry
            )
        }
    }
}

@Preview(
    name = "01 - Có dữ liệu",
    showBackground = true
)
@Composable
private fun NotesDataPreview() {
    NotesPreviewFrame(NotesPreviewSamples.populated)
}

@Preview(
    name = "02 - Trống",
    showBackground = true
)
@Composable
private fun NotesEmptyPreview() {
    NotesPreviewFrame(NotesPreviewSamples.empty)
}

@Preview(
    name = "03 - Lỗi",
    showBackground = true
)
@Composable
private fun NotesErrorPreview() {
    NotesPreviewFrame(NotesPreviewSamples.error)
}

@Preview(
    name = "04 - Đang tải",
    showBackground = true
)
@Composable
private fun NotesLoadingPreview() {
    NotesPreviewFrame(NotesPreviewSamples.loading)
}
```

Trong phần import ở ví dụ trên, `Configuration` được dùng ở phần mở rộng dark mode phía sau; nếu chỉ sao chép đúng khối này mà không dùng Preview dark mode, bạn có thể bỏ import đó. Không cần tạo ba phiên bản `NotesScreenData`, `NotesScreenEmpty` và `NotesScreenError` chỉ để Preview. **Một composable trình bày nhận state** sẽ được dùng trong cả ba tình huống.

Nếu dự án đã có theme riêng, ví dụ `AppTheme`, nên dùng theme ứng dụng thay cho `MaterialTheme(colorScheme = ...)` trong `NotesPreviewFrame`. Việc tự tạo light/dark color scheme ở đây nhằm giữ đoạn minh họa độc lập với tên theme của một dự án cụ thể.

### 7.1. Vì sao đặt tên cho từng Preview?

Tên như `01 - Có dữ liệu`, `02 - Trống` và `03 - Lỗi` giúp người đọc phân biệt mục đích các bản dựng. Khi thêm các điều kiện thiết bị, tên rõ ràng giúp tránh nhầm giữa “lỗi do mạng” và “màn hình điện thoại hẹp”.

Cũng nên giữ tên hàm Kotlin ổn định, ví dụ `NotesDataPreview`. Bản Preview không phải entry point chính của ứng dụng, không nên dựa vào nó để thay thế test trên thiết bị.

### 7.2. Có được khai báo nhiều Preview cho cùng một composable không?

Bạn có thể tạo nhiều wrapper `@Preview` độc lập như ví dụ, hoặc đặt nhiều annotation `@Preview` lên cùng một hàm **không tham số** để xem các cấu hình màn hình khác nhau. Hai cách đáp ứng nhu cầu khác nhau:

- **Các hàm Preview riêng:** phù hợp khi mỗi Preview cần **state khác nhau**.
- **Nhiều annotation trên một hàm:** phù hợp khi muốn xem **cùng state** ở nhiều thiết bị, chế độ tối hoặc cỡ chữ.

Với dữ liệu nhiều trường hợp, `PreviewParameterProvider` ở mục 10 là cách thứ ba giúp tập trung bộ dữ liệu đầu vào.

## 8. So sánh ba Preview: cần quan sát điều gì?

Khi Android Studio đã hiển thị ba bản xem trước, hãy quan sát theo checklist:

| Tiêu chí | Có dữ liệu | Trống | Lỗi |
| --- | --- | --- | --- |
| Tiêu đề màn hình | “Ghi chú” rõ ràng, không chiếm hết vùng hiển thị. | Vẫn xuất hiện để giữ ngữ cảnh. | Vẫn xuất hiện để người dùng hiểu đang ở đâu. |
| Nội dung chính | Các thẻ có thứ tự, khoảng cách dễ đọc. | Giải thích vì sao chưa có dữ liệu. | Mô tả vấn đề bằng ngôn ngữ dễ hiểu. |
| Hành động | Chọn thẻ bằng callback. | Có nút “Tạo ghi chú”. | Có nút “Thử lại”. |
| Văn bản dài | Không tràn viền hoặc che thẻ khác. | Hướng dẫn có thể xuống dòng. | Lỗi dài không che nút. |
| Khả năng mở rộng | Danh sách có thể cuộn. | Vùng trống không mất cân đối. | Nội dung lỗi không bị cắt ở màn hình hẹp. |

Trong bản có dữ liệu, thử thêm ghi chú với tiêu đề rất dài. Trong bản trống, thử lời giải thích dài hai hoặc ba dòng. Trong bản lỗi, thử cả thông báo ngắn và thông báo dài; nếu nút thử lại bị đẩy ra khỏi vùng hiển thị ở chiều cao nhỏ, cần sửa bố cục hoặc hỗ trợ cuộn.

**Bản xem trước hiển thị đẹp chưa chứng minh rằng callback hoạt động đúng.** Với nút “Thử lại”, Preview hiện nút và xác minh vị trí của nút; còn việc ViewModel thực sự gọi lại repository vẫn phải được kiểm tra riêng.

## 9. Dùng Preview ở kích thước màn hình và cỡ chữ khác nhau

Một bản Preview ở kích thước mặc định có thể che giấu lỗi bố cục. Bạn có thể thêm cấu hình `widthDp`, `heightDp` và `fontScale`:

```kotlin
@Preview(
    name = "Lỗi - màn hình hẹp",
    widthDp = 320,
    heightDp = 568,
    showBackground = true
)
@Composable
private fun NotesErrorSmallPreview() {
    NotesPreviewFrame(
        NotesUiState.Error(
            "Không tải được ghi chú. " +
                "Kiểm tra kết nối và thử lại sau."
        )
    )
}

@Preview(
    name = "Trống - chữ lớn",
    widthDp = 360,
    heightDp = 640,
    fontScale = 1.5f,
    showBackground = true
)
@Composable
private fun NotesEmptyLargeFontPreview() {
    NotesPreviewFrame(NotesPreviewSamples.empty)
}
```

**Các phép thử đáng làm:**

- Màn hình hẹp: kiểm tra khoảng cách giữa nút, thông điệp, viền và các thẻ.
- Cỡ chữ lớn: kiểm tra tiêu đề và phần mô tả có xuống dòng đúng không; không dùng kích thước cố định làm cắt chữ.
- Màn hình rộng: quan sát danh sách có quá trải dài hoặc khoảng trống quá lớn không.
- Chế độ ngang: kiểm tra vùng khả dụng thấp hơn có gây cắt nút hay không.
- Hướng hiển thị với hệ thống font/locale khác: xem cách hiển thị tiếng Việt, tên dài và ký tự đặc biệt.

`widthDp` và `heightDp` ở đây đặt vùng xem trước theo **dp**, phù hợp để kiểm tra layout Compose. Chúng không có nghĩa là đã kiểm tra hiệu năng, cảm ứng, bàn phím hoặc mọi thanh hệ thống của một thiết bị thật.

### 9.1. Preview chế độ tối

Có thể dùng tham số `uiMode` của `@Preview`:

```kotlin
@Preview(
    name = "Lỗi - dark mode",
    uiMode = Configuration.UI_MODE_NIGHT_YES,
    showBackground = true
)
@Composable
private fun NotesErrorDarkPreview() {
    NotesPreviewFrame(NotesPreviewSamples.error)
}
```

`NotesPreviewFrame` trong mục 7 chọn `darkColorScheme()` khi `isSystemInDarkTheme()` là `true`. Nếu bạn dùng theme ứng dụng thật, theme cần phản hồi đúng dark mode cho bản xem trước có ý nghĩa. **Chỉ đổi `uiMode` mà luôn dùng một color scheme cố định sẽ không tự biến toàn bộ màu giao diện thành dark mode.**

Khi kiểm tra, chú ý độ tương phản của chữ phụ, nền thẻ, nút và thông điệp lỗi. Hạn chế tô màu trực tiếp không theo theme nếu ứng dụng cần hỗ trợ nhiều chế độ.

### 9.2. Locale và nội dung hiển thị

Tham số `locale` trong `@Preview` có thể mô phỏng cấu hình ngôn ngữ. Tuy nhiên, chuỗi **viết cố định trong Kotlin** sẽ không tự chuyển ngôn ngữ khi đổi locale. Để kiểm tra bản dịch thực tế, sử dụng string resources (`stringResource(...)`) đã được bản địa hóa trong ứng dụng.

Ví dụ ý tưởng:

```kotlin
@Preview(
    name = "Giao diện tiếng Việt",
    locale = "vi",
    showBackground = true
)
@Composable
private fun NotesVietnamesePreview() {
    NotesPreviewFrame(NotesPreviewSamples.empty)
}
```

Ví dụ chính có chuỗi tiếng Việt viết trực tiếp nhằm tập trung vào Preview và trạng thái. Trong dự án phát hành Google Play đa ngôn ngữ, nên thay bằng resources và kiểm tra văn bản dịch ở các locale hỗ trợ.

## 10. Khi có nhiều trạng thái: `PreviewParameterProvider`

Nếu có nhiều hơn ba trạng thái hoặc nhiều dữ liệu biên, việc viết quá nhiều hàm Preview có thể làm tệp dài. Compose có cơ chế `PreviewParameterProvider` cung cấp một `Sequence` dữ liệu cho hàm Preview.

Ví dụ:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.tooling.preview.PreviewParameter
import androidx.compose.ui.tooling.preview.PreviewParameterProvider

class NotesStatePreviewProvider :
    PreviewParameterProvider<NotesUiState> {

    override val values: Sequence<NotesUiState>
        get() = sequenceOf(
            NotesPreviewSamples.populated,
            NotesPreviewSamples.empty,
            NotesPreviewSamples.error,
            NotesPreviewSamples.loading
        )
}

@Preview(showBackground = true)
@Composable
private fun NotesStatesPreview(
    @PreviewParameter(NotesStatePreviewProvider::class)
    state: NotesUiState
) {
    NotesPreviewFrame(state)
}
```

Android Studio có thể tạo các bản xem trước cho các giá trị mà provider trả về. Mỗi phần tử trong `values` được dùng làm `state` cho cùng một composable Preview.

**So sánh:**

| Cách làm | Ưu điểm | Phù hợp khi |
| --- | --- | --- |
| Ba hoặc bốn hàm `@Preview` có tên riêng | Mỗi trạng thái được đặt tên và dễ tìm. | Bài học này, một màn hình có ít trạng thái chính. |
| `PreviewParameterProvider` | Dữ liệu tập trung, thêm biến thể mà không tạo nhiều hàm wrapper. | Nhiều biến thể trạng thái, dữ liệu dài/ngắn hoặc trường hợp đặc biệt. |
| Nhiều annotation `@Preview` trên một hàm | So sánh kích thước/chế độ với **cùng dữ liệu**. | Kiểm tra responsive layout, fontScale, dark mode. |

**Lưu ý:** Provider chỉ cung cấp mẫu. Đừng thiết kế nó để thực hiện network request, truy vấn Room hoặc đọc thông tin tài khoản nhằm lấy dữ liệu Preview. Một provider càng đơn giản, càng dễ tái lập và ít gây lỗi công cụ.

## 11. Vì sao không nên lấy ViewModel trực tiếp trong Preview?

Trong ứng dụng thực, ViewModel có thể đọc dữ liệu từ Room, cung cấp `StateFlow`, gọi API, khởi chạy coroutine và điều phối WorkManager. Một hàm Preview có dạng sau rất dễ thất bại:

```kotlin
// Minh họa cách gắn chặt Preview với runtime; không nên dùng.
@Preview
@Composable
fun BadPreview() {
    val viewModel: NotesViewModel = viewModel()
    NotesRoute(viewModel)
}
```

Trong môi trường Preview, các thành phần phụ thuộc DI, SavedStateHandle, database, network hoặc lifecycle thực có thể không được thiết lập đầy đủ. Hơn nữa, để xem trạng thái lỗi, người phát triển phải tìm cách **làm cho repository thật lỗi** thay vì chỉ truyền một giá trị mẫu.

**Giải pháp:** Tách hai mức composable:

- **Route/container**: nhận ViewModel hoặc repository, thu thập `StateFlow` theo vòng đời, xử lý điều hướng, retry, tạo mới.
- **Screen/content**: nhận `NotesUiState` và các callback; vẽ giao diện thuần từ tham số; phù hợp cho Preview.

```mermaid
flowchart TD
    A["Room / API / WorkManager"] --> B["Repository"]
    B --> C["ViewModel: StateFlow<NotesUiState>"]
    C --> D["NotesRoute: collectAsStateWithLifecycle"]
    D --> E["NotesScreen(state, callbacks)"]
    F["@Preview với NotesPreviewSamples"] --> E
```

Hai đường đi cùng tới `NotesScreen`. Việc Preview dùng dữ liệu giả **không ảnh hưởng** cách ứng dụng đọc dữ liệu thật; nó chỉ giúp kiểm tra UI độc lập.

### 11.1. Ví dụ route kết nối với ViewModel

Giả sử bạn đã có một `NotesViewModel` xuất `uiState` và các hàm thao tác phù hợp, route có thể được viết:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

// Đoạn tích hợp minh họa: giả định NotesViewModel và các hàm
// reload(), createNote(), openNote(id) đã có trong dự án.
@Composable
fun NotesRoute(viewModel: NotesViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesScreen(
        state = state,
        onNoteClick = viewModel::openNote,
        onCreate = viewModel::createNote,
        onRetry = viewModel::reload
    )
}
```

Đoạn trên **không độc lập để biên dịch** nếu chưa có `NotesViewModel` và ba hàm giả định. Phần mã màn hình ở mục 5 và các hàm Preview ở mục 7 là phần có thể dùng độc lập khi thêm đúng import/dependency trong một project Compose.

Trong ứng dụng thật, điều hướng thường nên đi qua callback hoặc navigation coordinator thay vì để ViewModel giữ đối tượng `NavController` trực tiếp; ví dụ chỉ minh họa vị trí của phần kết nối runtime.

### 11.2. Chuyển dữ liệu Room/Flow thành state cho UI

Một repository có thể phát danh sách ghi chú qua `Flow`. ViewModel chuyển danh sách sang `NotesUiState`; nếu dữ liệu rỗng, phát `Empty`, còn dữ liệu có phần tử thì phát `Data`.

```kotlin
// Ý tưởng chuyển trạng thái, không bao gồm toàn bộ ViewModel:
fun toNotesState(notes: List<NoteCardUi>): NotesUiState =
    if (notes.isEmpty()) {
        NotesUiState.Empty
    } else {
        NotesUiState.Data(notes)
    }
```

Phần repository/ViewModel cần thêm trạng thái loading, lỗi và xử lý retry thích hợp. Trong bài này, mục tiêu là để Preview mô phỏng **đầu ra của ViewModel** mà không cần chạy DAO, mạng hoặc công việc nền.

Ví dụ Room trả Flow có thể phát danh sách rỗng khi chưa có ghi chú. **Không suy ra đó là lỗi mạng**; trạng thái `Empty` là kết quả dữ liệu hợp lệ. Nếu repository ném ngoại lệ, ViewModel nên chuyển thành `Error`, tách khỏi `Empty`.

## 12. Tương tác trong Preview và giới hạn

Một số phiên bản Android Studio có chế độ **Interactive Preview**, cho phép chạm nút và tương tác với state Compose nội bộ khi công cụ hỗ trợ. Nếu callback truyền vào là `{}` như trong ba Preview chính, bấm nút sẽ không làm gì vì ta chủ đích không nối tác vụ thật.

Muốn minh họa thay đổi trạng thái **ngay trong Preview**, có thể tạo state cục bộ trong wrapper:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.tooling.preview.Preview

@Preview(name = "Lỗi có thể thử lại", showBackground = true)
@Composable
private fun InteractiveNotesPreview() {
    var state by remember {
        mutableStateOf<NotesUiState>(NotesPreviewSamples.error)
    }

    NotesPreviewFrame(
        state = state,
        onRetry = {
            state = NotesPreviewSamples.populated
        }
    )
}
```

Nếu Android Studio có hỗ trợ tương tác với Preview này, bấm **Thử lại** có thể đưa màn hình từ `Error` sang `Data` ngay trong wrapper. Đây là **mô phỏng state cục bộ** để thử UI; nó **không xác nhận** rằng ViewModel thật đã gọi retry và lấy dữ liệu thành công từ Room/API.

Cần chạy ứng dụng hoặc test riêng cho các phần sau:

- DI khởi tạo ViewModel, repository, Room và API.
- Nút gọi đúng hành động điều hướng hoặc retry.
- Vòng đời Activity, thay đổi cấu hình, process death.
- Bàn phím hệ thống, TalkBack, phím điều hướng và nội dung scroll thật.
- Tác vụ nền WorkManager, đồng bộ khi không có mạng.
- Hiệu năng trên thiết bị, tạo APK/AAB và các kiểm tra phát hành.

Preview là công cụ hỗ trợ **kiểm tra giao diện sớm**, không thay thế bài kiểm thử tích hợp.

## 13. Các trạng thái biên quan trọng khác

Ba trạng thái chính chỉ là khởi đầu. Khi xây dựng giao diện Android hoàn chỉnh, bạn nên xem xét thêm trường hợp:

| Biến thể | Ví dụ dữ liệu mẫu | Vấn đề cần quan sát |
| --- | --- | --- |
| Đang tải | `NotesUiState.Loading` | Có chỉ báo rõ ràng trong lúc chờ không? |
| Dữ liệu rất dài | 20 ghi chú với tiêu đề dài. | LazyColumn có cuộn; item có bị cắt không? |
| Văn bản dài và có dấu | “Kế hoạch phát triển ứng dụng Android bằng Kotlin và Jetpack Compose...” | Khả năng xuống dòng và giữ khoảng cách. |
| Lỗi nhiều dòng | Một thông báo lỗi chi tiết, dễ hiểu. | Nút thử lại có vẫn nhìn thấy được không? |
| Chế độ tối | `uiMode = Configuration.UI_MODE_NIGHT_YES` | Màu text và nền có đủ tương phản? |
| Chữ lớn | `fontScale = 1.5f` hoặc lớn hơn. | Nội dung có tràn hoặc mất tương tác không? |
| Màn hình hẹp | `widthDp = 320`. | Card, button, tiêu đề có còn dùng được? |
| Thiết bị rộng | Tablet hoặc một vùng Preview rộng. | Mật độ nội dung có hợp lý không? |
| Trạng thái offline | Dữ liệu lưu từ Room, nhãn “Đang ngoại tuyến” nếu có. | Người dùng có hiểu dữ liệu đang ở trên thiết bị không? |

Đối với dữ liệu Room và ứng dụng offline-first, **“trống”** và **“lỗi đồng bộ”** có thể xuất hiện đồng thời trong mô hình thực tế. Một màn hình có thể có dữ liệu cục bộ nhưng đồng bộ máy chủ thất bại. Khi sản phẩm có yêu cầu đó, mô hình state có thể phải tách **nội dung chính** và **thông báo đồng bộ** thay vì ép mọi điều kiện vào một nhánh loại trừ nhau. Preview rất hữu ích để xem các tổ hợp này trước khi thực hiện logic đồng bộ.

Tuy nhiên, bài thực hành này chỉ yêu cầu ba trạng thái cơ bản nhằm giúp bạn nắm vững cách truyền state mẫu.

## 14. Những lỗi thường gặp khi dùng Compose Preview

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy Preview | Chưa có `@Preview`, cấu hình Compose/tooling thiếu, chưa Sync hoặc IDE chưa bật chế độ xem. | Kiểm tra import `Preview`, dependency, Gradle Sync và cửa sổ Preview. |
| Preview không render vì thiếu ViewModel | Preview cố lấy ViewModel/Hilt hoặc tham số runtime mà công cụ không cung cấp. | Tạo màn hình trình bày nhận `state` và callback; dùng dữ liệu mẫu. |
| Preview lỗi mạng hoặc không đọc được Room | Logic gọi I/O khi Compose dựng màn hình. | Chuyển I/O sang repository/ViewModel; Preview chỉ truyền state đã chuẩn bị. |
| Cả ba Preview đều giống nhau | Các wrapper truyền cùng một state hoặc đang gọi sai hàm. | Đối chiếu `NotesPreviewSamples.populated`, `empty`, `error`. |
| Trạng thái Empty không xuất hiện | Tầng mapping luôn tạo `Data(emptyList())`. | Chuyển danh sách rỗng sang `Empty` theo quy ước của màn hình. |
| Không thể nhấn “Thử lại” trong Preview | Callback truyền `{}` hoặc Preview đang ở chế độ tĩnh. | Dùng Interactive Preview nếu có và tạo state cục bộ; hành vi thật kiểm thử riêng. |
| Dark Preview vẫn sáng | Theme không thay đổi theo `uiMode`. | Kiểm tra theme, `isSystemInDarkTheme` và color scheme. |
| Thay locale nhưng chữ không đổi | Các chuỗi UI hardcode trong Kotlin. | Sử dụng string resources đa ngôn ngữ. |
| Text tràn ở fontScale lớn | Layout cố định hoặc không cho văn bản xuống dòng/hỗ trợ cuộn. | Kiểm tra constraints, modifier, kích thước và khả năng cuộn. |
| Preview Parameter không tạo đủ tình huống | Provider trả thiếu state hoặc cách dùng annotation chưa đúng. | Kiểm tra `values` và tham số `@PreviewParameter`. |
| Preview có kết quả đẹp nhưng app lỗi | Chỉ kiểm tra dữ liệu giả, chưa kiểm tra runtime. | Chạy trên emulator/thiết bị, test logic và tương tác. |

### 14.1. Một anti-pattern: Preview tự tạo dữ liệu bằng request

Ví dụ không nên dùng:

```kotlin
// Minh họa anti-pattern, không phải code nên chạy:
@Preview
@Composable
fun BadNetworkPreview() {
    // Gọi API hoặc Room ở đây để có danh sách xem trước.
}
```

Hệ quả: Preview phụ thuộc mạng/tài khoản/trạng thái database, khó tái lập và dễ lỗi khi chưa cấp các dependency runtime. Tốt hơn, tạo `NotesPreviewSamples` và truyền thẳng cho `NotesScreen`.

### 14.2. Một anti-pattern khác: sao chép nguyên màn hình ba lần

Không nên xây dựng ba composable hoàn toàn riêng chỉ để thay đổi nội dung trạng thái. Sau này bạn đổi padding ở màn hình có dữ liệu nhưng quên đổi ở màn hình lỗi, khiến sản phẩm thiếu nhất quán.

Hãy tạo **một nguồn giao diện** và nhiều **giá trị input**. Nguyên tắc này phù hợp với mô hình unidirectional data flow của Compose: trạng thái đi vào composable, sự kiện đi ra qua callback.

## 15. Thực hành: tạo bộ Preview cho danh sách ghi chú

**Bối cảnh:** Ứng dụng Android Kotlin/Compose đang được phát triển thành một app ghi chú có Room và ViewModel. Hiện bạn cần duyệt UI trước khi kết nối truy vấn và đồng bộ dữ liệu. Nhóm yêu cầu xem được màn hình có nội dung, chưa có nội dung và lỗi đọc dữ liệu.

**Dữ liệu bắt buộc cho bài thực hành:**

- **Có dữ liệu:** ba ghi chú `note-01`, `note-02`, `note-03` từ mục 6.
- **Trống:** không có ghi chú; hiển thị “Chưa có ghi chú” và nút “Tạo ghi chú”.
- **Lỗi:** thông báo “Kết nối gián đoạn. Vui lòng thử lại.” và nút “Thử lại”.

### 15.1. Các bước

1. Tạo `NoteCardUi` và `NotesUiState` theo mục 4.
2. Viết `NotesScreen` có `when` xử lý đủ ba trạng thái chính, thêm Loading nếu muốn.
3. Đặt các callback hành động thành tham số; không gọi repository/DAO trong composable trình bày.
4. Tạo `NotesPreviewSamples` với dữ liệu mẫu cố định.
5. Tạo `NotesPreviewFrame` dùng theme ứng dụng hoặc Material 3.
6. Tạo ba hàm `@Preview` có tên `NotesDataPreview`, `NotesEmptyPreview`, `NotesErrorPreview`.
7. Mở Android Studio Preview; quan sát ba màn hình. Nếu có lỗi bố cục, chỉnh `NotesScreen` thay vì sửa riêng từng Preview.
8. Thêm ít nhất một Preview chữ lớn hoặc màn hình hẹp cho trạng thái lỗi.
9. Thử `PreviewParameterProvider` để hiển thị các trạng thái từ cùng một hàm.
10. Ghi kết quả vào bảng bên dưới và giải thích giới hạn của Preview.

### 15.2. Bảng ghi nhận

| Bản xem trước | Dữ liệu đã truyền | Điều cần xuất hiện | Kết quả quan sát | Kết luận |
| --- | --- | --- | --- | --- |
| Có dữ liệu | `NotesPreviewSamples.populated` | Ba card và các nội dung mẫu. | [Điền sau khi xem] | PASS/FAIL |
| Trống | `NotesPreviewSamples.empty` | Thông báo trống và nút tạo. | [Điền sau khi xem] | PASS/FAIL |
| Lỗi | `NotesPreviewSamples.error` | Thông báo lỗi và nút thử lại. | [Điền sau khi xem] | PASS/FAIL |
| Lỗi, màn hình hẹp | `Error` với chuỗi dài | Text xuống dòng, nút không bị cắt. | [Điền sau khi xem] | PASS/FAIL |
| Trống, chữ lớn | `Empty` với `fontScale = 1.5f` | Nội dung rõ, nút vẫn dễ thao tác. | [Điền sau khi xem] | PASS/FAIL |

**Tiêu chí hoàn thành:**

- Ba Preview hoạt động với ba trạng thái khác nhau, có tên để phân biệt.
- Cùng một `NotesScreen` được sử dụng trong cả ba Preview.
- Preview không cần Room, ViewModel, API hay WorkManager để lấy dữ liệu.
- Có kiểm tra ít nhất một điều kiện biên về kích thước/chữ lớn.
- Phân biệt rõ điều đã xem bằng Preview với điều cần kiểm thử trên thiết bị.

### 15.3. Câu hỏi tự kiểm tra

1. Vì sao một `NotesScreen` nhận `NotesUiState` dễ Preview hơn một composable tự khởi tạo ViewModel?
2. Nếu repository trả danh sách rỗng, màn hình nên hiển thị `Data(emptyList())` hay `Empty` theo quy ước của bài?
3. Nếu Preview có nút “Thử lại” nhưng callback là `{}`, bấm nút có chứng minh được logic retry thật hoạt động không?
4. Khi dùng `@PreviewParameter`, phần tử trong `values` có được lấy tự động từ Room không?
5. Vì sao Preview với `fontScale = 1.5f` thường phát hiện lỗi mà Preview mặc định không thấy?
6. Thay `locale = "vi"` có tự dịch các chuỗi hardcode hay không?
7. Màn hình dữ liệu đẹp trong Preview đã chứng minh coroutine, Flow và WorkManager hoạt động chưa?
8. Khi thêm trạng thái lỗi mới, nên thay đổi dữ liệu giả và hàm Preview hay sao chép lại toàn bộ UI?

**Gợi ý tự đối chiếu:**

1. UI không cần dependency runtime để dựng trạng thái; việc truyền state mẫu rất đơn giản.
2. `Empty`, nếu giữ quy ước `Data` chỉ có danh sách không rỗng.
3. Không. Preview đó chỉ kiểm tra việc hiển thị nút.
4. Không. `PreviewParameterProvider` dùng dữ liệu do bạn cung cấp.
5. Text có thể cần thêm dòng, làm lộ các kích thước cứng và vùng bị cắt.
6. Không. Cần string resources đã dịch.
7. Chưa. Preview không thay thế kiểm thử runtime.
8. Thêm trạng thái mẫu/Preview thích hợp và giữ một implementation của màn hình.

## 16. Mở rộng: dùng Preview trong quá trình phát triển ứng dụng thực

Khi dự án Android mở rộng, Preview có thể trở thành một phần của quy trình làm việc:

1. **Thiết kế UI:** tạo data class/state cho các trạng thái cần hiển thị.
2. **Dựng giao diện:** viết các composable trình bày nhận state và callback.
3. **Duyệt Preview:** xem dữ liệu, trống, lỗi, loading và một số điều kiện biên.
4. **Kết nối kiến trúc:** tạo ViewModel, Repository, Room, Flow và các cơ chế retry.
5. **Kiểm thử runtime:** mở app trên emulator/thiết bị, kiểm tra các sự kiện và trạng thái thật.
6. **Kiểm thử hồi quy:** thêm UI tests hoặc screenshot tests nếu dự án có công cụ phù hợp.
7. **Phát hành:** kiểm tra hiệu năng, khả năng tiếp cận và hành vi ở bản release trước khi đưa lên Google Play.

Với WorkManager, Preview có thể mô phỏng trạng thái “Đang đồng bộ”, “Đã đồng bộ” hoặc “Đồng bộ lỗi” thông qua dữ liệu UI giả. Việc worker có chạy đúng điều kiện mạng, retry hay không là trách nhiệm của kiểm thử tích hợp và kiểm thử hệ thống.

### 16.1. Preview có thể thay screenshot test không?

Một số công cụ và phiên bản Android Studio/Compose cho phép tích hợp screenshot testing cho các composable hoặc Preview. Nhưng chỉ **nhìn bằng mắt** vào Preview không tương đương với test tự động có ảnh chuẩn và điều kiện so sánh.

Nếu ứng dụng cần tránh hồi quy màu sắc, khoảng cách và font, hãy cân nhắc screenshot tests được cấu hình trong pipeline build của dự án. Giữ dữ liệu Preview xác định trước cũng giúp ảnh chụp nhất quán, giảm hiện tượng test sai do thời gian, dữ liệu ngẫu nhiên hoặc mạng.

### 16.2. Preview và accessibility

Preview giúp thấy được nhiều lỗi liên quan đến cỡ chữ nhưng không đánh giá đầy đủ TalkBack, thứ tự focus, kích thước vùng chạm hay hành vi bàn phím. Với các nút quan trọng như “Thử lại”, cần kiểm thử khả năng đọc và thao tác trên thiết bị thực. Một UI có màu đẹp vẫn có thể thiếu độ tương phản hoặc semantics phù hợp.

## 17. Ghi nhớ

- **`@Preview`** dùng để xem composable trong Android Studio; có thể chỉ định tên, kích thước, fontScale và uiMode.
- **Một composable trình bày nhận state + callback** giúp xem lại cùng một UI với dữ liệu mẫu khác nhau.
- Với màn hình danh sách, nên chuẩn bị ít nhất ba bản Preview: **có dữ liệu, trống và lỗi**. Loading và dữ liệu biên là các trường hợp bổ sung hữu ích.
- **`PreviewParameterProvider`** cho phép cung cấp nhiều trạng thái mẫu vào một hàm Preview.
- **Không dựa vào ViewModel, Room, API hoặc WorkManager trong Preview** để dựng dữ liệu; kết nối runtime nằm ở route/container.
- Preview làm rõ bố cục và trạng thái; **hành vi thật, vòng đời, accessibility và hiệu năng** vẫn cần kiểm thử trên emulator/thiết bị.

### Tài liệu tham khảo chính thức

- [Android Developers — Compose Preview](https://developer.android.com/develop/ui/compose/tooling/previews).
- [Android Developers — Compose tooling](https://developer.android.com/develop/ui/compose/tooling).
- [Android Developers — Kiến trúc Compose](https://developer.android.com/develop/ui/compose/architecture).
- [Android Developers — State và Jetpack Compose](https://developer.android.com/develop/ui/compose/state).
- [Android Developers — Kiểm thử Compose UI](https://developer.android.com/develop/ui/compose/testing).
