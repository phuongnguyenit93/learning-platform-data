# Đối chiếu sổ tay trên điện thoại, máy tính bảng và cửa sổ thu nhỏ

Một ứng dụng sổ tay Android có thể được sử dụng trên **điện thoại**, **máy tính bảng** hoặc trong **cửa sổ thu nhỏ** khi người dùng bật chế độ chia đôi màn hình, đa cửa sổ hoặc thay đổi kích thước cửa sổ trên thiết bị lớn. Nội dung ghi chú là một, nhưng không gian dành cho giao diện khác nhau đáng kể.

Trên điện thoại hẹp, người dùng thường xem **danh sách ghi chú**, chạm một ghi chú rồi chuyển sang **màn hình chi tiết**. Trên cửa sổ máy tính bảng đủ rộng, ứng dụng có thể đặt **danh sách bên trái và nội dung bên phải** để giảm số lần chuyển màn hình. Nếu cùng ứng dụng bị thu nhỏ lại, bố cục cần quay về một cột **mà không làm mất ghi chú đang được chọn hoặc nội dung chưa lưu**.

Bài này thuộc chương **Bố cục thích ứng** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT** — xây dựng Android bằng Kotlin, Jetpack Compose, ViewModel/Flow, lưu dữ liệu bằng Room và có thể đồng bộ ngoại tuyến qua WorkManager. Mục tiêu của bài là **đối chiếu cùng một chức năng sổ tay ở ba ngữ cảnh hiển thị**, thiết kế quy tắc chuyển bố cục dựa trên kích thước **cửa sổ hiện có**, và kiểm tra giao diện khi người dùng thay đổi kích thước liên tục.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **kích thước màn hình vật lý**, **kích thước cửa sổ ứng dụng** và **kích thước vùng có thể dùng**.
2. Đối chiếu màn hình sổ tay trên điện thoại, máy tính bảng và cửa sổ bị thu nhỏ theo nội dung, điều hướng và vùng tương tác.
3. Lựa chọn bố cục **một ngăn** hoặc **hai ngăn** theo chiều rộng khả dụng, không kiểm tra tên thiết bị.
4. Tạo một composable Compose dùng chung dữ liệu nhưng thay đổi cấu trúc khi cửa sổ rộng/hẹp.
5. Giữ `selectedNoteId` và bản nháp trong ViewModel/repository, tránh mất trạng thái khi thay đổi cấu hình hoặc kích thước.
6. Tạo Preview ở nhiều kích thước và lập ma trận kiểm thử resize, bàn phím, chế độ ngang, accessibility, process death.
7. Phân biệt ví dụ tự viết bằng `BoxWithConstraints` với các thư viện adaptive layout/list-detail chính thức khi xây dựng sản phẩm lớn.

**Điều kiện:** Đã biết Kotlin, `@Composable`, `Row`, `Column`, `LazyColumn`, `Modifier` và trạng thái trong ViewModel. Ví dụ bên dưới dùng Material 3. Để thực hành riêng bố cục, bạn chưa cần thiết lập Room hay mạng; dữ liệu giả được cung cấp sẵn.

## 2. Ba ngữ cảnh hiển thị cho cùng một sổ tay

Giả sử ứng dụng có danh sách gồm “Ý tưởng Compose”, “Kế hoạch kiểm thử”, “Lịch họp nhóm”. Mỗi ghi chú có id, tiêu đề, nội dung và thông tin lần sửa gần nhất.

| Khía cạnh | Điện thoại, cửa sổ hẹp | Máy tính bảng, cửa sổ rộng | Cửa sổ thu nhỏ trên tablet/desktop |
| --- | --- | --- | --- |
| **Không gian** | Chủ yếu một cột, chiều ngang hạn chế. | Có thể đủ chỗ cho danh sách và nội dung song song. | Có thể hẹp như điện thoại dù thiết bị là tablet. |
| **Danh sách** | Chiếm toàn bộ vùng nội dung khi chưa chọn ghi chú. | Hiển thị cố định trong một ngăn. | Trở lại một ngăn nếu chiều rộng không đủ. |
| **Chi tiết** | Mở thay cho danh sách; có điều khiển quay lại. | Hiển thị đồng thời với danh sách khi đã chọn. | Chiếm toàn bộ cửa sổ; cần cách về danh sách. |
| **Trạng thái chọn** | Xác định đang ở danh sách hay chi tiết. | Xác định ghi chú nào hiển thị ở ngăn phải. | Phải giữ lựa chọn khi chuyển từ hai ngăn về một ngăn. |
| **Bàn phím** | Dễ che nút Lưu và ô nhập dài. | Vẫn có thể làm chiều cao hữu dụng giảm mạnh. | Chiều ngang và chiều cao đều có thể bị hạn chế. |
| **Dữ liệu** | Cùng danh sách và cùng `noteId`. | Cùng nguồn Room/repository. | Không được tạo dữ liệu hoặc ViewModel khác chỉ vì resize. |

**Điểm cốt lõi:** “Máy tính bảng” không đồng nghĩa với “luôn dùng hai ngăn”. Một tablet đang chạy ứng dụng trong cửa sổ rất hẹp cần bố cục gọn. Một điện thoại mở ở chế độ màn hình ngoài hoặc màn hình gập cũng có thể có cửa sổ rất rộng.

### 2.1. Cùng một hành động, ba cách trình bày

Ví dụ người dùng chọn ghi chú `note-02`:

- **Điện thoại:** Danh sách biến mất khỏi vùng hiển thị chính; phần chi tiết của `note-02` xuất hiện và có nút “Danh sách”.
- **Cửa sổ rộng:** Danh sách vẫn hiện ở bên trái; `note-02` được làm nổi bật; phần chi tiết xuất hiện bên phải.
- **Cửa sổ bị thu nhỏ:** Nếu không đủ chỗ cho hai ngăn, bố cục quay lại kiểu một ngăn nhưng vẫn mở **đúng `note-02`**. Người dùng không phải chọn lại từ đầu.

Việc hiển thị lại theo chiều rộng phải là **thay đổi cách trình bày**; nó không nên tạo một “phiên chỉnh sửa mới” không liên quan tới dữ liệu trước đó.

## 3. Chọn bố cục theo cửa sổ, không theo loại thiết bị

Android có thể đưa ứng dụng vào nhiều cửa sổ trên cùng một màn hình. Những khái niệm cần phân biệt:

| Khái niệm | Diễn giải | Ví dụ |
| --- | --- | --- |
| **Physical display size** | Kích thước màn hình phần cứng. | Máy tính bảng có màn hình lớn. |
| **App window size** | Kích thước cửa sổ hiện tại cấp cho ứng dụng. | Cùng tablet nhưng app chỉ chiếm nửa màn hình. |
| **Content bounds / available size** | Vùng nội dung composable thực sự có thể dùng sau khi xét các ràng buộc/insets phù hợp. | Bàn phím xuất hiện làm giảm chiều cao hữu dụng. |
| **dp** | Đơn vị kích thước độc lập mật độ, phổ biến trong Compose. | `600.dp`, `840.dp`. |
| **Window size class** | Cách phân loại kích thước cửa sổ để chọn mô hình bố cục. | Compact, Medium, Expanded theo bộ ngưỡng của thư viện. |

Các ngưỡng chiều rộng thường được dùng để **giải thích** hướng chọn bố cục trong Material/Android adaptive UI:

| Chiều rộng cửa sổ | Nhóm thông dụng | Cách xử lý minh họa cho sổ tay |
| --- | --- | --- |
| Nhỏ hơn 600 dp | **Compact** | Một ngăn, danh sách hoặc chi tiết. |
| Từ 600 đến dưới 840 dp | **Medium** | Một ngăn có giới hạn chiều rộng đọc, hoặc hai ngăn nếu thiết kế đủ chỗ; bài chọn một ngăn. |
| Từ 840 dp trở lên | **Expanded trở lên** | Cân nhắc hai ngăn khi chiều cao và nội dung đủ phù hợp. |

Những giá trị này là **ngưỡng minh họa phù hợp cho bài thực hành**, không phải định luật áp cho mọi sản phẩm hoặc mọi đời thư viện. Các API adaptive của Android có thể cung cấp nhiều lớp kích thước hơn; một số thiết kế sử dụng thêm trạng thái của bản lề, tư thế gập, kích thước chiều cao hoặc vùng tránh vật cản.

**Không kiểm tra** “nếu `isTablet` thì có hai ngăn”. Điều đó sẽ sai khi tablet bị thu nhỏ cửa sổ, đồng thời bỏ qua điện thoại màn hình gập hoặc màn hình ngoài.

### 3.1. Vì sao cần xét cả chiều cao?

Một cửa sổ có thể **rộng nhưng rất thấp** khi điện thoại xoay ngang hoặc nằm trong chế độ chia màn hình. Hai ngăn song song có thể đủ chiều ngang nhưng mỗi ngăn bị hạn chế chiều cao, trong khi bàn phím có thể che phần còn lại.

Trong ví dụ ở mục 7, hai ngăn chỉ được bật khi:

```kotlin
val useTwoPane = maxWidth >= 840.dp && maxHeight >= 480.dp
```

Đây là một **chính sách demo**. Khi ứng dụng thực tế có thanh công cụ, bảng điều hướng, nhiều loại nội dung hoặc IME, bạn cần điều chỉnh theo diện tích còn lại, vật cản và trải nghiệm thực tế; có thể chọn Navigation/Pane Scaffold của thư viện adaptive thay vì tự đo mọi thứ.

### 3.2. WindowSizeClass và `BoxWithConstraints`

Có hai cấp độ giải pháp:

- **Phân loại kích thước cửa sổ qua API adaptive/WindowSizeClass:** phù hợp khi cả ứng dụng cần chiến lược điều hướng và bố cục nhất quán; có thể kết hợp thông tin tư thế gập và quy tắc pane.
- **`BoxWithConstraints`:** một composable quan sát các constraint tại **vị trí nó được đặt**, dùng `maxWidth`/`maxHeight` để quyết định bố cục tại chỗ. Phù hợp cho ví dụ minh họa hoặc một vùng UI độc lập.

Nếu `BoxWithConstraints` nằm trong một cột con chỉ rộng 400 dp thì nó đo **400 dp của vùng con**, không phải tự động đo toàn bộ màn hình vật lý. Bài đặt nó ở gốc vùng nội dung sổ tay và truyền vào `Modifier.fillMaxSize()` để minh họa rõ.

Với sản phẩm cần xử lý màn hình gập, vùng bản lề, tablet, ChromeOS, bàn phím và navigation adaptive, hãy xem các thành phần **Material 3 Adaptive** trong tài liệu chính thức và chọn API thích hợp với phiên bản thư viện đang dùng. Không tự suy diễn một API cụ thể đã có mặt ở tất cả phiên bản Gradle/Compose.

## 4. Hành vi mong đợi khi chuyển một ngăn và hai ngăn

Một kiến trúc đúng nên giữ **cùng một khóa ghi chú** cho dù cách hiển thị thay đổi. Ta có thể mô tả bằng bảng trạng thái:

| `selectedNoteId` | Một ngăn (compact/medium) | Hai ngăn (expanded) |
| --- | --- | --- |
| `null` | Hiển thị danh sách ghi chú. | Danh sách bên trái; vùng chi tiết hiển thị lời mời chọn ghi chú. |
| `"note-01"` | Hiển thị chi tiết `note-01` và nút quay lại danh sách. | Làm nổi bật `note-01` bên trái; chi tiết bên phải. |
| `"note-02"` | Hiển thị chi tiết `note-02` và nút quay lại danh sách. | Làm nổi bật `note-02` bên trái; chi tiết bên phải. |
| Id không tìm thấy trong dữ liệu | Cần xử lý fallback rõ ràng (xóa chọn, báo đã xóa hoặc tải lại). | Không cố vẽ chi tiết từ đối tượng `null`; hiển thị placeholder/phản hồi phù hợp. |

**Chuyển kích thước không đồng nghĩa với đổi lựa chọn.** Nếu người dùng đang sửa `note-02` ở hai ngăn, kéo cửa sổ nhỏ lại, rồi phóng to, trạng thái `selectedNoteId` nên vẫn là `"note-02"` cho đến khi người dùng điều hướng hoặc dữ liệu thay đổi.

Các yếu tố nên được **giữ ổn định**:

1. Id của ghi chú đang chọn.
2. Nội dung đang chỉnh sửa hoặc bản nháp đã được đưa vào nguồn dữ liệu phù hợp.
3. Trạng thái lưu và lỗi liên quan tới ghi chú.
4. Vị trí điều hướng có ý nghĩa với người dùng.
5. Nếu cần, vị trí cuộn được bảo toàn trong từng pane theo khóa ổn định.

Những yếu tố có thể **thay đổi**:

1. Số ngăn hiển thị.
2. Chiều rộng pane danh sách và pane chi tiết.
3. Cách đặt nút quay lại hoặc điều hướng.
4. Khoảng cách, chiều dài dòng đọc, kiểu bố trí toolbar.
5. Cách hiển thị loading, empty, error ở từng pane.

## 5. Thiết kế nguồn dữ liệu UI cho sổ tay

Tạo model tối thiểu phục vụ ví dụ. Các type này biểu diễn **dữ liệu dành cho giao diện**, không buộc phải là Room Entity.

```kotlin
data class NotebookNote(
    val id: String,
    val title: String,
    val body: String,
    val editedLabel: String
)

data class NotebookUiState(
    val notes: List<NotebookNote> = emptyList(),
    val selectedNoteId: String? = null,
    val isSaving: Boolean = false,
    val errorMessage: String? = null
) {
    val selectedNote: NotebookNote?
        get() = notes.firstOrNull { it.id == selectedNoteId }
}
```

Một số quy tắc:

- `id` là định danh ổn định để chọn, sửa và lưu ghi chú. Không dùng chỉ số `index` của `LazyColumn` làm id khi danh sách có thể sắp xếp/lọc.
- `selectedNoteId` đại diện cho **lựa chọn logic**, không đại diện cho “tablet” hay “điện thoại”.
- `body` trong ví dụ là văn bản đang hiển thị. Ở ứng dụng thật, cần quy định khi nào nội dung được ghi Room và cách phục hồi bản nháp nếu tiến trình bị hủy.
- `isSaving` và `errorMessage` phục vụ phản hồi hoạt động lưu; app lớn có thể có trạng thái theo từng note thay vì toàn màn hình.

### 5.1. Mẫu dữ liệu cố định để Preview

```kotlin
object NotebookSamples {
    val state = NotebookUiState(
        notes = listOf(
            NotebookNote(
                id = "note-01",
                title = "Ý tưởng Jetpack Compose",
                body = "Thiết kế danh sách và chi tiết ghi chú.\n" +
                    "Kiểm tra giao diện trên nhiều kích thước cửa sổ.",
                editedLabel = "Đã sửa hôm nay"
            ),
            NotebookNote(
                id = "note-02",
                title = "Kế hoạch kiểm thử",
                body = "1. Điện thoại hẹp.\n" +
                    "2. Máy tính bảng rộng.\n" +
                    "3. Cửa sổ thu nhỏ.\n" +
                    "4. Bàn phím và chuyển kích thước.",
                editedLabel = "Đã sửa hôm qua"
            ),
            NotebookNote(
                id = "note-03",
                title = "Ghi chú ngoại tuyến",
                body = "Room giữ dữ liệu trên thiết bị. " +
                    "WorkManager có thể hỗ trợ đồng bộ khi đủ điều kiện.",
                editedLabel = "Đã sửa trong tuần"
            )
        )
    )
}
```

Đây là **dữ liệu giả** để hiển thị Preview. Không truy vấn database trong hàm `@Preview`. Khi nối Room thật, ViewModel chuyển kết quả DAO thành `NotebookUiState` theo cùng một hợp đồng giao diện.

## 6. Dựng một ngăn danh sách và một ngăn chi tiết riêng biệt

Trước khi quyết định phone/tablet, hãy xây hai thành phần đơn giản, **không phụ thuộc kích thước thiết bị**:

- `NotebookListPane` nhận danh sách, id đang chọn và callback chọn một note.
- `NotebookDetailPane` nhận note, callback sửa nội dung, callback Lưu và cờ hiển thị nút trở về danh sách.

Việc tách pane giúp cùng một thành phần xuất hiện được ở cả **bố cục một ngăn** và **hai ngăn**. Số ngăn được quyết định **ở cấp composable cha**, không phải được hardcode trong từng pane.

### 6.1. Thành phần danh sách

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotebookListPane(
    notes: List<NotebookNote>,
    selectedNoteId: String?,
    onSelectNote: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.padding(16.dp)
    ) {
        Text(
            text = "Sổ tay",
            style = MaterialTheme.typography.headlineMedium
        )
        Spacer(Modifier.height(16.dp))

        if (notes.isEmpty()) {
            Text(
                text = "Chưa có ghi chú. " +
                    "Hãy tạo ghi chú đầu tiên."
            )
        } else {
            LazyColumn(
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                items(
                    items = notes,
                    key = { it.id }
                ) { note ->
                    val selected = note.id == selectedNoteId

                    Card(
                        onClick = { onSelectNote(note.id) },
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.cardColors(
                            containerColor = if (selected) {
                                MaterialTheme.colorScheme.secondaryContainer
                            } else {
                                MaterialTheme.colorScheme.surfaceVariant
                            }
                        )
                    ) {
                        Column(
                            modifier = Modifier.padding(14.dp),
                            verticalArrangement =
                                Arrangement.spacedBy(4.dp)
                        ) {
                            Text(
                                text = note.title,
                                style = MaterialTheme.typography.titleMedium
                            )
                            Text(
                                text = note.editedLabel,
                                style = MaterialTheme.typography.labelMedium
                            )
                        }
                    }
                }
            }
        }
    }
}
```

**Điểm cần kiểm tra:** Mỗi item dùng `note.id` làm khóa ổn định; khi đổi thứ tự danh sách, khóa vẫn đại diện cho cùng một ghi chú. Trên tablet hai ngăn, `selectedNoteId` giúp làm nổi bật ghi chú đang xem. Trên điện thoại, danh sách chỉ xuất hiện khi không mở chi tiết, nhưng vẫn dùng đúng component này.

### 6.2. Thành phần chi tiết

```kotlin
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotebookDetailPane(
    note: NotebookNote,
    isSaving: Boolean,
    errorMessage: String?,
    showBack: Boolean,
    onCloseNote: () -> Unit,
    onBodyChange: (String, String) -> Unit,
    onSave: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        if (showBack) {
            TextButton(onClick = onCloseNote) {
                Text("Danh sách ghi chú")
            }
        }

        Text(
            text = note.title,
            style = MaterialTheme.typography.headlineSmall
        )

        OutlinedTextField(
            value = note.body,
            onValueChange = { text ->
                onBodyChange(note.id, text)
            },
            label = { Text("Nội dung") },
            minLines = 6,
            maxLines = 14,
            enabled = !isSaving,
            modifier = Modifier.fillMaxWidth()
        )

        if (errorMessage != null) {
            Text(
                text = errorMessage,
                color = MaterialTheme.colorScheme.error
            )
        }

        Button(
            onClick = { onSave(note.id) },
            enabled = !isSaving
        ) {
            Text(if (isSaving) "Đang lưu..." else "Lưu ghi chú")
        }
    }
}
```

`onBodyChange` nhận cả **id** và **nội dung mới**, giúp ViewModel biết đang sửa ghi chú nào. Composable không trực tiếp gọi Room hoặc tự tạo một bản ghi mới khi cửa sổ thay đổi kích thước. Ứng dụng thực tế nên có thêm trạng thái dirty/saved và chính sách lưu bản nháp cho dữ liệu quan trọng.

`showBack` được truyền từ composable cha. Trong chế độ một ngăn, cần nút quay lại danh sách; trong chế độ hai ngăn, danh sách đã luôn xuất hiện nên có thể bỏ nút này. Có thể bổ sung xử lý nút Back hệ thống theo kiến trúc điều hướng mà bạn chọn.

### 6.3. Placeholder cho phần chi tiết chưa được chọn

```kotlin
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier

@Composable
fun NotebookNoSelection(
    modifier: Modifier = Modifier
) {
    Box(
        modifier = modifier.fillMaxSize(),
        contentAlignment = Alignment.Center
    ) {
        Text("Chọn một ghi chú từ danh sách.")
    }
}
```

Khi ở tablet hai ngăn mà chưa chọn ghi chú, nên hiển thị hướng dẫn thay vì một vùng trắng khó hiểu. Nếu danh sách rỗng, sản phẩm có thể hiển thị hướng dẫn “Tạo ghi chú” và nút hành động rõ ràng.

## 7. Viết bố cục thích ứng bằng `BoxWithConstraints`

Bây giờ kết hợp hai pane. Đây là ví dụ minh họa **độc lập với thư viện navigation adaptive**: dùng kích thước vùng `BoxWithConstraints` và cùng một `NotebookUiState`.

```kotlin
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.VerticalDivider
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun AdaptiveNotebookScreen(
    state: NotebookUiState,
    onSelectNote: (String) -> Unit,
    onCloseNote: () -> Unit,
    onBodyChange: (String, String) -> Unit,
    onSave: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    BoxWithConstraints(modifier = modifier.fillMaxSize()) {
        val useTwoPane =
            maxWidth >= 840.dp && maxHeight >= 480.dp

        val selectedNote = state.selectedNote

        if (useTwoPane) {
            Row(Modifier.fillMaxSize()) {
                NotebookListPane(
                    notes = state.notes,
                    selectedNoteId = state.selectedNoteId,
                    onSelectNote = onSelectNote,
                    modifier = Modifier
                        .width(320.dp)
                        .fillMaxHeight()
                )

                VerticalDivider()

                if (selectedNote != null) {
                    NotebookDetailPane(
                        note = selectedNote,
                        isSaving = state.isSaving,
                        errorMessage = state.errorMessage,
                        showBack = false,
                        onCloseNote = onCloseNote,
                        onBodyChange = onBodyChange,
                        onSave = onSave,
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxHeight()
                    )
                } else {
                    NotebookNoSelection(
                        modifier = Modifier.weight(1f)
                    )
                }
            }
        } else {
            // Medium vẫn dùng một pane, nhưng giới hạn
            // độ dài dòng đọc để nội dung không quá trải rộng.
            Box(
                modifier = Modifier.fillMaxSize(),
                contentAlignment = Alignment.TopCenter
            ) {
                val paneModifier = Modifier
                    .widthIn(max = 720.dp)
                    .fillMaxWidth()
                    .fillMaxHeight()

                if (selectedNote == null) {
                    NotebookListPane(
                        notes = state.notes,
                        selectedNoteId = state.selectedNoteId,
                        onSelectNote = onSelectNote,
                        modifier = paneModifier
                    )
                } else {
                    NotebookDetailPane(
                        note = selectedNote,
                        isSaving = state.isSaving,
                        errorMessage = state.errorMessage,
                        showBack = true,
                        onCloseNote = onCloseNote,
                        onBodyChange = onBodyChange,
                        onSave = onSave,
                        modifier = paneModifier
                    )
                }
            }
        }
    }
}
```

### 7.1. Tại sao gọi là bố cục thích ứng?

Cùng một `AdaptiveNotebookScreen` có thể nhận dữ liệu của cùng ghi chú `note-02` trong ba cửa sổ:

- `360 × 780 dp`: `useTwoPane = false`, hiện chi tiết `note-02` với nút trở về danh sách.
- `1100 × 760 dp`: `useTwoPane = true`, hiện danh sách bên trái rộng 320 dp và chi tiết `note-02` ở phần còn lại.
- `480 × 600 dp`: `useTwoPane = false`, dù cửa sổ có thể đang ở trên tablet; vẫn hiện chi tiết `note-02` với nút trở về.

**Nguồn dữ liệu không đổi**, chỉ thay cách bố trí. Nếu cửa sổ đổi từ 1100 dp thành 480 dp khi note đang được chọn, `selectedNote` vẫn được tra theo cùng `selectedNoteId`.

### 7.2. Những gì ví dụ chưa tự giải quyết

Đây là demo để nhìn rõ nguyên tắc, không phải một hệ thống adaptive navigation hoàn chỉnh:

- Pane danh sách cố định rộng 320 dp; sản phẩm thực tế có thể cần tính tỉ lệ, min/max width và lưu kích thước pane.
- Hai ngăn được bật theo ngưỡng số; chưa xét bản lề hoặc vùng cản của màn hình gập.
- Khi ghi chú được xóa, `selectedNoteId` có thể không còn khớp bản ghi. Mẫu hiển thị placeholder, nhưng ViewModel nên xử lý lựa chọn đã hết hiệu lực.
- Nút Back hệ thống, deep link, route và back stack chưa được cài đặt; đây là trách nhiệm của tầng điều hướng hoặc `BackHandler` phù hợp.
- Vị trí cuộn có thể được tạo lại khi đổi nhánh layout. Nếu cần giữ chính xác, cung cấp state/khóa cuộn ổn định, kiểm thử với dữ liệu thật.
- Bàn phím làm thay đổi chiều cao còn lại; cần kiểm thử trên thiết bị, đặc biệt khi resize đồng thời với IME.
- Phần nội dung đang sửa hiện đến từ `state.notes`; ViewModel cần cập nhật giá trị theo `onBodyChange` để field không bị “đóng băng”.

**Không tạo ViewModel mới riêng cho nhánh một ngăn và nhánh hai ngăn.** Cả hai phải tiêu thụ cùng trạng thái đã được hoist.

## 8. Nối sự kiện với ViewModel mà không làm mất nội dung

Với Compose, nên tách:

1. **Container/route**: thu thập `StateFlow` từ ViewModel và cung cấp callback.
2. **Adaptive UI**: quyết định số ngăn từ không gian hiện có.
3. **Pane con**: hiển thị danh sách hoặc chi tiết từ tham số.
4. **Repository**: lưu và tải dữ liệu, thường dùng Room cho nội dung ghi chú cục bộ.

```mermaid
flowchart LR
    R[("Room / repository")] --> VM["NotebookViewModel\nStateFlow<NotebookUiState>"]
    VM --> UI["NotebookRoute"]
    UI --> AD["AdaptiveNotebookScreen"]
    AD --> L["NotebookListPane"]
    AD --> D["NotebookDetailPane"]
    L -->|"chọn id"| VM
    D -->|"sửa body / lưu id"| VM
```

Ví dụ phần route, giả sử dự án đã có `NotebookViewModel` với các hàm tương ứng:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotebookRoute(viewModel: NotebookViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    AdaptiveNotebookScreen(
        state = state,
        onSelectNote = viewModel::selectNote,
        onCloseNote = viewModel::closeNote,
        onBodyChange = viewModel::editBody,
        onSave = viewModel::saveNote
    )
}
```

**Đây là đoạn tích hợp**, không phải tệp có thể biên dịch độc lập vì `NotebookViewModel` chưa được định nghĩa trong ví dụ. Phần `AdaptiveNotebookScreen` và các pane trước đó chỉ cần nhận `NotebookUiState` cùng callback.

### 8.1. Ý tưởng state update trong ViewModel

Khi người dùng chọn ghi chú:

```kotlin
fun selectNote(id: String) {
    _uiState.update { current ->
        current.copy(selectedNoteId = id)
    }
}

fun closeNote() {
    _uiState.update { current ->
        current.copy(selectedNoteId = null)
    }
}

fun editBody(id: String, text: String) {
    _uiState.update { current ->
        current.copy(
            notes = current.notes.map { note ->
                if (note.id == id) note.copy(body = text)
                else note
            }
        )
    }
}
```

Đoạn này là **ví dụ trong phạm vi một ViewModel** với `_uiState: MutableStateFlow<NotebookUiState>`, cần import `kotlinx.coroutines.flow.update`. Nó chỉ cập nhật bộ nhớ hiển thị, **chưa lưu Room**. ViewModel thực tế phải giữ chính sách lưu (nút Lưu, autosave hoặc cả hai) và xử lý lỗi khi ghi.

Nếu bạn dùng repository phát danh sách Room liên tục, đừng để một emission mới từ Room ghi đè nội dung đang sửa nhưng chưa lưu. Có thể tách `DraftEditorState` theo id và hợp nhất với dữ liệu Room theo chính sách rõ ràng. Đây là vấn đề **đồng bộ trạng thái**, không phải lỗi của `Row` hoặc `BoxWithConstraints`.

### 8.2. Phục hồi sau xoay màn hình và process death

- `ViewModel` theo scope thích hợp thường giữ state qua thay đổi cấu hình của Activity.
- Khi tiến trình bị hủy, instance ViewModel và biến RAM biến mất. `selectedNoteId` có thể được lưu dưới dạng thông tin nhỏ trong `SavedStateHandle` hoặc route điều hướng, nhưng **nội dung quan trọng chưa lưu** phải có giải pháp bền vững.
- Room lưu ghi chú trên thiết bị. Sau khi ứng dụng mở lại, ViewModel mới nên tải lại danh sách và nội dung theo id.
- Một lần resize hoặc thay đổi pane **không phải** lời hứa rằng dữ liệu đã được ghi bền vững.

Với người dùng viết ghi chú dài, cân nhắc lưu bản nháp định kỳ, có nút Lưu và trạng thái “Đã lưu trên thiết bị” thật sự sau khi thao tác Room hoàn tất. Không đợi `onDestroy()` rồi mới lưu.

## 9. Preview điện thoại, tablet và cửa sổ thu nhỏ

Vì composable trình bày nhận state từ tham số, ta có thể xem trước nhiều kích thước với dữ liệu mẫu mà không khởi tạo Room, ViewModel hoặc mạng.

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview

@Composable
private fun NotebookPreviewFrame(
    state: NotebookUiState
) {
    MaterialTheme {
        AdaptiveNotebookScreen(
            state = state,
            onSelectNote = {},
            onCloseNote = {},
            onBodyChange = { _, _ -> },
            onSave = {}
        )
    }
}

@Preview(
    name = "01 - Điện thoại: danh sách",
    widthDp = 360,
    heightDp = 780,
    showBackground = true
)
@Composable
private fun PhoneListPreview() {
    NotebookPreviewFrame(NotebookSamples.state)
}

@Preview(
    name = "02 - Điện thoại: chi tiết",
    widthDp = 360,
    heightDp = 780,
    showBackground = true
)
@Composable
private fun PhoneDetailPreview() {
    NotebookPreviewFrame(
        NotebookSamples.state.copy(selectedNoteId = "note-02")
    )
}

@Preview(
    name = "03 - Tablet: hai ngăn",
    widthDp = 1100,
    heightDp = 760,
    showBackground = true
)
@Composable
private fun TabletTwoPanePreview() {
    NotebookPreviewFrame(
        NotebookSamples.state.copy(selectedNoteId = "note-02")
    )
}

@Preview(
    name = "04 - Cửa sổ thu nhỏ",
    widthDp = 480,
    heightDp = 600,
    showBackground = true
)
@Composable
private fun FloatingWindowPreview() {
    NotebookPreviewFrame(
        NotebookSamples.state.copy(selectedNoteId = "note-02")
    )
}

@Preview(
    name = "05 - Cửa sổ medium",
    widthDp = 700,
    heightDp = 820,
    showBackground = true
)
@Composable
private fun MediumWindowPreview() {
    NotebookPreviewFrame(
        NotebookSamples.state.copy(selectedNoteId = "note-02")
    )
}
```

Kết quả kỳ vọng:

| Preview | Kích thước mẫu | Bố cục | Chi tiết hiển thị |
| --- | --- | --- | --- |
| `PhoneListPreview` | 360 × 780 dp | Một ngăn | Danh sách, chưa chọn note. |
| `PhoneDetailPreview` | 360 × 780 dp | Một ngăn | Chi tiết `note-02`, có nút danh sách. |
| `TabletTwoPanePreview` | 1100 × 760 dp | Hai ngăn | Danh sách và chi tiết `note-02` song song. |
| `FloatingWindowPreview` | 480 × 600 dp | Một ngăn | Chi tiết `note-02`, có nút danh sách. |
| `MediumWindowPreview` | 700 × 820 dp | Một ngăn được giới hạn bề rộng đọc | Chi tiết `note-02` với khoảng trắng hai bên nếu đủ chỗ. |

**Preview ở các kích thước không tương đương với kiểm thử resize thật.** Nó chụp các trạng thái tĩnh. Để xác minh chuyển từ hai ngăn sang một ngăn khi kéo cửa sổ, cần chạy ứng dụng trong môi trường hỗ trợ thay đổi kích thước và quan sát cùng state trên một phiên đang hoạt động.

### 9.1. Vì sao cung cấp Preview cả danh sách và chi tiết trên điện thoại?

Với thiết kế một ngăn, hai trang này **không hiện đồng thời**. Nếu chỉ chụp Preview khi đã chọn ghi chú, bạn có thể bỏ sót lỗi danh sách; nếu chỉ chụp danh sách, bạn chưa biết nút quay lại và ô nhập sẽ hoạt động thế nào khi mở chi tiết.

Cần kiểm tra cả hai trạng thái vì người dùng đi qua **hai bước điều hướng** trong cùng chức năng sổ tay.

### 9.2. Preview chữ lớn và màn hình thấp

Một cửa sổ cao thấp hoặc phông chữ lớn có thể làm nút Lưu bị đẩy xuống ngoài vùng nhìn thấy. Thêm một Preview:

```kotlin
@Preview(
    name = "Cửa sổ thấp - chữ lớn",
    widthDp = 500,
    heightDp = 420,
    fontScale = 1.5f,
    showBackground = true
)
@Composable
private fun ShortLargeTextPreview() {
    NotebookPreviewFrame(
        NotebookSamples.state.copy(selectedNoteId = "note-02")
    )
}
```

Ví dụ `NotebookDetailPane` hỗ trợ `verticalScroll` để người dùng có thể cuộn tới nội dung và nút Lưu, nhưng cần kiểm tra thêm trên emulator/thiết bị khi bàn phím hiện ra và với cỡ chữ hệ thống thực tế.

## 10. Đối chiếu điều hướng và nút Back khi đổi bố cục

Một khác biệt rõ giữa giao diện một ngăn và hai ngăn là cách quay lại.

### 10.1. Một ngăn

- Ở danh sách: chạm ghi chú `note-02` để chuyển đến chi tiết.
- Ở chi tiết: nút “Danh sách ghi chú” hoặc Back đưa người dùng trở về danh sách.
- Nếu nội dung đang sửa chưa lưu, cần quyết định có hộp thoại cảnh báo, tự lưu bản nháp hay giữ lại state khi quay về.

### 10.2. Hai ngăn

- Danh sách luôn hiển thị; chọn ghi chú khác cập nhật pane bên phải.
- Thường không cần nút “Trở về danh sách” trong pane chi tiết vì danh sách đã ở cạnh.
- Back hệ thống có thể dùng để thoát khỏi màn hình sổ tay hoặc quay tới route trước, tùy kiến trúc điều hướng; không nên tự động xóa lựa chọn trong mọi trường hợp.

Ví dụ logic `BackHandler` có điều kiện chỉ khi đang ở một ngăn và có note được chọn:

```kotlin
// Đoạn gợi ý tích hợp ở cấp route, chỉ khi
// route có state và biết đang là một ngăn:
BackHandler(
    enabled = isSinglePane && state.selectedNoteId != null
) {
    viewModel.closeNote()
}
```

Cần import `androidx.activity.compose.BackHandler` và tự xác định `isSinglePane` từ hệ thống điều hướng/bố cục của ứng dụng; đây không phải đoạn độc lập có thể dán ở ngoài composable. Nếu ứng dụng dùng Navigation Compose hoặc **ListDetailPaneScaffold** hỗ trợ navigation/back stack, nên phối hợp với navigator tương ứng để tránh hai cơ chế Back cạnh tranh nhau.

**Không suy ra logic Back chỉ từ thiết bị là tablet.** Cần biết hiện tại có bao nhiêu pane, ghi chú nào đang mở và route nào sở hữu điều hướng.

### 10.3. Deep link đến ghi chú

Nếu một thông báo mở trực tiếp `note-03`:

- Trên điện thoại: hiện chi tiết `note-03`; Back cần có đường đi hợp lý về danh sách hoặc nơi gọi.
- Trên tablet: hiện `note-03` ở pane phải và làm nổi bật item trong danh sách.
- Khi người dùng resize về hẹp: vẫn hiển thị đúng `note-03`.

Điều này dễ thực hiện hơn khi **id** là trạng thái nguồn sự thật và không lưu lựa chọn thành các cờ tách biệt như `showDetailOnTablet`, `showDetailOnPhone`.

## 11. Bố cục rộng không đồng nghĩa với kéo giãn mọi thứ

Ngay khi có nhiều chỗ, một số lỗi thường gặp là:

- Đặt văn bản nội dung quá dài theo một hàng, khiến người đọc khó theo dõi.
- Dùng toàn bộ chiều ngang cho một `OutlinedTextField` trên màn hình rất rộng mà không có giới hạn bề ngang đọc.
- Thu nhỏ list pane đến mức tiêu đề bị cắt, hoặc mở rộng list pane chiếm gần hết vùng detail.
- Căn nút Lưu ở vị trí quá xa nội dung chỉnh sửa.
- Dùng padding cố định quá lớn làm cửa sổ medium mất diện tích hiển thị.

Bài minh họa chọn list pane 320 dp và detail chiếm phần còn lại khi cửa sổ rộng. Trong sản phẩm thực tế, khi cửa sổ cực rộng có thể đặt **chiều rộng tối đa cho vùng đọc chi tiết** và căn giữa nội dung để dòng văn bản không quá dài.

Ví dụ một vùng nội dung giới hạn bề ngang:

```kotlin
// Dùng trong Box có contentAlignment = Alignment.TopCenter:
Modifier
    .widthIn(max = 760.dp)
    .fillMaxWidth()
```

Cần lưu ý thứ tự modifier và constraint cha. Nếu bạn đã áp dụng `fillMaxWidth` ở bên ngoài khiến constraint tối thiểu ép full width, `widthIn` có thể không đạt tác dụng mong muốn. Hãy kiểm tra kích thước đo thực tế bằng Layout Inspector/Preview và điều chỉnh thứ tự hoặc dùng container căn giữa rõ ràng.

### 11.1. Tránh giả định hướng màn hình

Một điện thoại ở chế độ landscape có thể rộng hơn nhiều so với portrait nhưng **rất thấp**. Một máy tính bảng xoay portrait vẫn có thể rộng hơn điện thoại. Hãy dựa vào kích thước vùng khả dụng, chiều dài dòng đọc và hành vi bàn phím, không dùng riêng điều kiện `orientation == landscape` để chọn hai ngăn.

### 11.2. Chừa vùng an toàn cho hệ thống

Ứng dụng Android hiện đại thường cần xử lý edge-to-edge, thanh hệ thống, cutout và insets phù hợp. Trong code demo, `imePadding` được đặt ở pane chi tiết; với ứng dụng thật, container Activity/scaffold còn phải xử lý system bars/insets để nội dung không nằm dưới thanh điều hướng hoặc camera cutout.

**Không áp dụng nhiều lần cùng một inset ở cha và con** nếu điều đó gây khoảng trống gấp đôi. Kiểm tra khi bàn phím mở/đóng, chế độ cử chỉ điều hướng và khi đổi kích thước cửa sổ.

## 12. Cửa sổ thu nhỏ: bài kiểm tra quan trọng nhất

Khi chạy trên màn hình lớn, người dùng có thể kéo cạnh cửa sổ để thay đổi kích thước. Điều này đặt ra các yêu cầu khác một bản Preview tĩnh:

1. **Khi rộng:** hai pane được hiển thị; note `note-02` đang được chọn.
2. **Kéo hẹp dần:** khi không đủ chỗ, chuyển về một pane, vẫn ở chi tiết `note-02`.
3. **Kéo rộng trở lại:** hai pane xuất hiện, ghi chú vẫn được chọn.
4. **Đang nhập nội dung:** văn bản chưa lưu không bị reset chỉ vì một composable thay đổi nhánh.
5. **Bàn phím đang mở:** ô nhập và nút Lưu vẫn truy cập được sau resize.
6. **Ngừng và mở lại ứng dụng:** dữ liệu đã ghi xuống Room được tải lại.

Có hai loại thay đổi có thể xảy ra:

- **Recomposition** vì constraint thay đổi: Compose dựng lại nhánh layout trong cùng tiến trình.
- **Activity recreation** vì cấu hình thay đổi: Android có thể tạo lại Activity tùy điều kiện và thiết lập ứng dụng.

Cả hai trường hợp cần cách quản lý trạng thái nhất quán. Không dựa vào một `remember { mutableStateOf(...) }` chỉ tồn tại **bên trong pane có thể biến mất khỏi composition** để sở hữu bản nháp quan trọng.

### 12.1. Điều gì xảy ra với nội dung chưa lưu?

Nếu bạn để `var body by remember { mutableStateOf(note.body) }` bên trong `NotebookDetailPane`, khi chuyển từ nhánh hai ngăn sang một ngăn, composable cũ có thể bị loại khỏi composition và trạng thái local bị mất. Nếu ViewModel không cập nhật dữ liệu mới, text có thể trở về giá trị trước đó.

Trong ví dụ, `NotebookDetailPane` **không giữ bản sao local**; nó nhận `note.body` và phát `onBodyChange(note.id, text)`. ViewModel/repository sở hữu giá trị đang nhập. Điều này giúp tránh mất text chỉ vì pane được tạo lại.

Tuy nhiên, nếu ViewModel chỉ giữ text trong RAM, dữ liệu vẫn có thể mất sau **process death**. Lưu bền vững là vấn đề riêng: dùng Room và chính sách ghi bản nháp phù hợp.

### 12.2. Trường hợp id đã bị xóa

Nếu một ghi chú bị xóa từ danh sách Room trong lúc đang chọn, `state.selectedNote` có thể thành `null` dù `selectedNoteId` vẫn khác `null`. Sản phẩm cần quyết định:

- Đưa về danh sách và thông báo “Ghi chú không còn tồn tại”;
- Hoặc hiển thị placeholder có hành động quay lại;
- Hoặc cung cấp trạng thái lỗi nếu repository chưa tải được ghi chú.

Đừng suy ra lỗi này là do thay đổi breakpoint; cần phân biệt **nguồn dữ liệu thay đổi** và **bố cục thay đổi**.

## 13. Khi nào dùng Material 3 Adaptive thay vì tự chọn ngưỡng?

Mẫu `BoxWithConstraints` ở trên phù hợp để học nguyên lý hoặc làm một màn hình đơn giản. Nhưng với ứng dụng lớn, thư viện **Material 3 Adaptive** và các thành phần kiểu **list–detail pane scaffold** có thể giúp quản lý:

- Các pane và cách phân chia không gian.
- Thông tin cửa sổ, thay đổi kích thước và một số ngữ cảnh thiết bị gập.
- Điều hướng giữa danh sách/chi tiết và hành vi back theo số pane.
- Cách pane xuất hiện, biến mất hoặc đổi ưu tiên theo chiến lược thích ứng.

Tên API, artifact và cách tích hợp thay đổi theo **phiên bản thư viện**; cần xem hướng dẫn chính thức cho phiên bản AndroidX Adaptive mà dự án đang dùng. Ví dụ những khái niệm bạn có thể tìm trong tài liệu là `ListDetailPaneScaffold`, `ThreePaneScaffoldNavigator` và thông tin thích ứng của cửa sổ. Đây là các **khái niệm định hướng** chứ không phải cam kết rằng một import hay một hàm cụ thể sẽ chạy trên mọi phiên bản.

Lựa chọn công cụ dựa trên yêu cầu:

| Yêu cầu | Giải pháp cân nhắc |
| --- | --- |
| Một màn hình sổ tay rất đơn giản | `BoxWithConstraints` và layout hoisted state. |
| Danh sách–chi tiết có navigation, back và nhiều kích thước | Material 3 Adaptive list-detail scaffold/navigator. |
| Thiết bị gập có bản lề chia vùng hiển thị | Adaptive APIs xem xét thông tin folding posture/hinge. |
| Pane phức tạp, nhiều cửa sổ, sâu route | Kết hợp thư viện adaptive với hệ thống Navigation và kiến trúc state rõ ràng. |

**Không lấy kích thước tablet cố định làm điều kiện để bỏ qua các trường hợp multi-window/foldable.** Khi dùng adaptive scaffold, vẫn cần kiểm tra đường đi sự kiện, dữ liệu, process death và các ca thiết bị thực.

## 14. Kết nối Room, Flow và đồng bộ ngoại tuyến

Lớp bố cục không nên biết dữ liệu đến từ đâu. Với sổ tay có Room:

1. DAO đọc danh sách ghi chú, có thể phát qua `Flow`.
2. Repository biến đổi entity thành model phù hợp UI.
3. ViewModel thu thập, giữ `selectedNoteId` và trạng thái chỉnh sửa.
4. Compose hiển thị danh sách/chi tiết tùy vùng cửa sổ.
5. Khi lưu, ViewModel gọi repository; repository ghi Room.
6. Nếu sản phẩm đồng bộ máy chủ, WorkManager có thể đọc thay đổi đã lưu cục bộ và gửi khi đáp ứng điều kiện.

Ví dụ một DAO tối thiểu, giả sử đã có `NoteEntity` và Room database:

```kotlin
@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY updatedAtMillis DESC")
    fun observeNotes(): Flow<List<NoteEntity>>

    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    suspend fun findNote(id: String): NoteEntity?

    @Upsert
    suspend fun upsert(note: NoteEntity)
}
```

Cần import tương ứng `androidx.room.Dao`, `Query`, `Upsert` và `kotlinx.coroutines.flow.Flow`; `NoteEntity` phải có các cột được nhắc tới, và module cần cấu hình Room compiler/processor phù hợp. Ví dụ DAO minh họa **nguồn dữ liệu**, không phải bản Room hoàn chỉnh của bài.

### 14.1. Đừng thu thập Room ở mỗi nhánh layout

Nếu bạn tự đọc database riêng trong nhánh tablet và riêng trong nhánh phone, khi chuyển breakpoint có thể tạo lại collector, reset trạng thái hoặc gây xử lý lặp.

Tốt hơn là ViewModel cung cấp **một nguồn state** cho composable ở cả hai nhánh. Route dùng `collectAsStateWithLifecycle` để thu thập Flow phù hợp vòng đời. Phần layout chỉ nhận `state` và callback.

### 14.2. “Đã lưu cục bộ” khác “đã đồng bộ”

Khi người dùng nhấn Lưu trong cửa sổ nhỏ, dữ liệu phải được xử lý như khi họ nhấn Lưu trong cửa sổ tablet. Kích thước cửa sổ **không đổi ngữ nghĩa lưu**.

- `Room upsert` thành công: có thể báo “Đã lưu trên thiết bị”.
- WorkManager chưa chạy hoặc chưa có mạng: trạng thái có thể là “Chờ đồng bộ”.
- Server xác nhận phiên bản dữ liệu: khi đó có thể báo “Đã đồng bộ”.

**Không để resize làm khởi động lại công việc đồng bộ** chỉ vì composable đổi nhánh. Lịch đồng bộ nên được điều phối ở tầng dữ liệu/worker theo nhu cầu nghiệp vụ, có chính sách retry và idempotency rõ ràng.

## 15. Ma trận kiểm thử trên thiết bị và cửa sổ thực

Để đối chiếu đầy đủ, cần kiểm thử **cùng một dữ liệu** và **cùng một lần chọn** qua nhiều chế độ.

| Mã | Môi trường | Kích thước/thao tác | Kỳ vọng |
| --- | --- | --- | --- |
| A1 | Điện thoại portrait | Cửa sổ khoảng 360 dp chiều rộng | Chỉ có một ngăn; ban đầu hiển thị danh sách. |
| A2 | Điện thoại portrait | Chọn `note-02` | Chỉ có chi tiết `note-02`; nút “Danh sách ghi chú” nhìn thấy. |
| B1 | Tablet cửa sổ rộng | Vùng nội dung khoảng 1100 × 760 dp | Danh sách bên trái và chi tiết bên phải. |
| B2 | Tablet cửa sổ rộng | Chọn `note-03` | Pane trái đổi highlight; pane phải hiển thị `note-03`, không đổi màn hình toàn phần. |
| C1 | Tablet multi-window | Thu cửa sổ còn khoảng 480 dp rộng | Chuyển về một ngăn; ghi chú đang chọn vẫn đúng. |
| C2 | Tablet multi-window | Phóng to lại trên 840 dp, đủ cao | Hai ngăn trở lại; giữ `selectedNoteId`. |
| C3 | Cửa sổ rất thấp | Rộng ≥840 dp nhưng cao dưới 480 dp | Theo chính sách demo chuyển một ngăn; nút Lưu tiếp cận được bằng cuộn. |
| D1 | Thiết bị bất kỳ | Mở bàn phím khi đang sửa | Field và nút Lưu vẫn sử dụng được; không có vùng che nghiêm trọng. |
| D2 | Thiết bị bất kỳ | Font lớn, chuỗi dài tiếng Việt | Tiêu đề/text xuống dòng hợp lý; không mất thông tin thao tác. |
| E1 | Resize liên tục | Gõ vào `note-02`, kéo hẹp rồi rộng | Nội dung đang gõ không bị reset do thay nhánh layout. |
| E2 | Kill/restart process | Đã lưu `note-02` xuống Room rồi mở lại | Tải được nội dung đã commit; không nhầm với RAM state. |
| E3 | Ngắt mạng | Lưu vào Room khi offline | Ghi chú được lưu cục bộ; không báo sai đã đồng bộ. |
| F1 | Danh sách rỗng | Không có ghi chú | Có thông điệp trống; không crash khi selection null. |
| F2 | Note bị xóa | `selectedNoteId` không còn trong danh sách | Có placeholder hoặc fallback rõ, không dùng đối tượng null. |
| F3 | Activity recreation | Xoay hoặc thay cấu hình | Lựa chọn và nội dung được phục hồi theo chính sách state. |

### 15.1. Trình tự kiểm tra thực tế

1. Chạy ứng dụng trên emulator/thiết bị có khả năng thay đổi kích thước hoặc multi-window.
2. Khởi đầu ở chế độ rộng, mở `note-02` và nhập thêm nội dung.
3. Đưa ứng dụng sang cửa sổ hẹp, **không** đóng app.
4. Quan sát phần chi tiết vẫn cùng nội dung và nút quay lại hợp lý.
5. Phóng rộng lại, đối chiếu selection và text.
6. Mở bàn phím, thay đổi kích thước cửa sổ, cuộn đến nút Lưu.
7. Thực hiện lưu Room, đưa app vào nền rồi khởi chạy lại; kiểm tra nội dung đã commit.
8. Quan sát Logcat và Layout Inspector nếu có lỗi ràng buộc/ngoại lệ. Không log nội dung ghi chú thật vào công cụ phân tích theo mặc định.

**Chú ý:** Một số môi trường mô phỏng không hỗ trợ kéo thay đổi kích thước theo cách giống ChromeOS/tablet. Khi không có resize trực tiếp, có thể dùng Preview cho các mốc tĩnh, nhưng vẫn cần ít nhất một thử nghiệm runtime phù hợp trước khi tuyên bố chuyển bố cục đã ổn định.

### 15.2. Phân biệt test giao diện và test dữ liệu

- **Compose Preview:** xác nhận bố cục ở các kích thước định trước.
- **Compose UI test:** xác nhận hiển thị, click, nhập và các semantics theo trạng thái.
- **Instrumentation test:** xác nhận vòng đời, bàn phím, multi-window/thiết bị phù hợp.
- **Repository/Room test:** xác nhận dữ liệu theo id, lưu/đọc, migration và lỗi.
- **WorkManager test:** xác nhận công việc đồng bộ nền và các điều kiện chạy.

Một screenshot đẹp của tablet **không xác nhận** rằng resize giữ được bản nháp hoặc rằng API lưu dữ liệu hoạt động.

## 16. Lỗi phổ biến trong bố cục thích ứng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Tablet đang chia đôi màn hình vẫn bị ép hai pane | Kiểm tra loại thiết bị thay vì kích thước cửa sổ. | Dựa vào width/height khả dụng hoặc WindowSizeClass. |
| Khi kéo hẹp, đang ở ghi chú `note-02` lại về danh sách | `selectedNoteId` chỉ lưu trong pane tablet và bị reset. | Hoist selection lên ViewModel/route; hai layout nhận cùng state. |
| Nội dung gõ biến mất khi resize | Trạng thái `remember` nằm trong composable bị loại khỏi composition. | Giữ editing state bên ngoài pane, dùng draft persistence khi cần. |
| Chỉ màn hình lớn hiển thị dữ liệu mới từ Room | Mỗi nhánh layout có repository/collector riêng. | Một ViewModel/repository phát state cho cả hai nhánh. |
| Ở tablet pane danh sách quá hẹp | Cố định tỉ lệ/padding không phù hợp với không gian. | Dùng giới hạn min/max và test nhiều width. |
| Ở cửa sổ rất rộng text kéo dài hết hàng | Không giới hạn bề ngang đọc. | Căn nội dung trong container có max width. |
| Khi mở bàn phím không thấy nút Lưu | Không xử lý IME insets hoặc scroll. | Test `imePadding`/insets và verticalScroll trên thiết bị. |
| Back đóng cả màn hình dù đang xem chi tiết một ngăn | Không phân biệt one-pane và two-pane navigation. | Tích hợp back với state/Navigation hoặc adaptive navigator. |
| Khi resize màn hình gập, nội dung nằm dưới bản lề | Chỉ xét width, bỏ qua folding posture/hinge. | Dùng Android adaptive/window APIs có thông tin vùng cản. |
| Ghi chú đã xóa làm chi tiết crash | Dùng non-null assertion cho selection không còn tồn tại. | Đối chiếu `selectedNoteId` với list, tạo fallback. |
| Nhấn Lưu tạo nhiều bản ghi khác nhau | Tạo id mới khi layout thay đổi hoặc mỗi lần save. | Dùng id ghi chú ổn định, update/upsert đúng đối tượng. |
| Chuyển sang two-pane tạo request mạng mới | Side effect nằm trực tiếp trong nhánh UI. | Gọi I/O từ ViewModel/repository, không dựa vào bố cục. |

### 16.1. Cách chẩn đoán theo lớp

Khi thấy lỗi trên thiết bị lớn hoặc cửa sổ thu nhỏ, kiểm tra tuần tự:

1. `maxWidth`/`maxHeight` tại **container thực sự** bằng bao nhiêu? Có đang đo vùng con thay vì toàn cửa sổ?
2. Ngưỡng chuyển bố cục có phản ánh đủ vùng sử dụng và chiều cao không?
3. `selectedNoteId` có còn giống nhau trước và sau resize?
4. `state.notes` có bị thay thế bởi list mẫu hoặc emission cũ không?
5. Composable editor có giữ state riêng dễ mất khi đổi nhánh không?
6. Nội dung đã ghi bền vững và nội dung đang gõ có được phân biệt không?
7. Nút Back ở một pane có xử lý đúng route không?
8. IME/system insets và khả năng cuộn có đang che nội dung không?
9. Với foldable, đã xét vùng bản lề hoặc tư thế gập chưa?
10. Lỗi do giao diện hay do Room/repository/worker? Không sửa breakpoint để che lỗi dữ liệu.

## 17. Bài thực hành: đối chiếu một sổ tay trên ba cửa sổ

**Tình huống:** Nhóm đang phát triển ứng dụng ghi chú Android. Sản phẩm chạy trên điện thoại, tablet và trong cửa sổ thu nhỏ. Cùng một người dùng muốn tiếp tục xem/sửa ghi chú khi chuyển từ tablet hai ngăn sang cửa sổ một ngăn mà không mất dữ liệu.

**Đầu vào:** Dự án Android Kotlin/Jetpack Compose hoạt động; có Material 3 và dữ liệu `NotebookSamples` ở mục 5. Không yêu cầu backend để hoàn thành phần bố cục. Nếu muốn kiểm tra lưu dữ liệu thực, có thể nối repository Room theo mục 14.

### 17.1. Yêu cầu

1. Xây dựng `NotebookListPane` và `NotebookDetailPane` là các composable chỉ nhận state và callback.
2. Giữ `selectedNoteId` ở `NotebookUiState`; không đặt trong một pane riêng.
3. Với cửa sổ nhỏ hơn 840 dp hoặc quá thấp theo chính sách demo: chỉ hiển thị danh sách **hoặc** chi tiết.
4. Với cửa sổ ít nhất 840 dp rộng và đủ cao: hiển thị hai ngăn, danh sách bên trái và chi tiết bên phải.
5. Chọn `note-02`, kiểm tra cách hiển thị ở cả ba ngữ cảnh.
6. Tạo Preview khoảng 360 dp, 1100 dp và 480 dp chiều rộng.
7. Đổi kích thước cửa sổ trong runtime, quan sát selection có được giữ.
8. Khi sửa `note-02`, thử chuyển rộng/hẹp; nội dung không được mất do thay nhánh layout.
9. Khi có Room, lưu rồi đọc lại theo id để kiểm chứng tính bền vững độc lập với layout.
10. Ghi lại các lỗi ở màn hình hẹp, bàn phím mở, chế độ ngang và chữ lớn.

### 17.2. Bảng đối chiếu

| Kiểm tra | Điện thoại 360 dp | Tablet 1100 dp | Cửa sổ nhỏ 480 dp |
| --- | --- | --- | --- |
| Số pane | [Ghi nhận] | [Ghi nhận] | [Ghi nhận] |
| Mở `note-02` | [Ghi nhận] | [Ghi nhận] | [Ghi nhận] |
| Có cần nút về danh sách? | [Có/Không] | [Có/Không] | [Có/Không] |
| Tiêu đề có bị cắt không? | [Quan sát] | [Quan sát] | [Quan sát] |
| Nội dung nhập có còn khi resize? | [Quan sát] | [Quan sát] | [Quan sát] |
| Nút Lưu có thể truy cập? | [Quan sát] | [Quan sát] | [Quan sát] |
| Dữ liệu đã lưu Room có đọc lại? | [Quan sát] | [Quan sát] | [Quan sát] |
| Kết luận | [PASS/FAIL] | [PASS/FAIL] | [PASS/FAIL] |

### 17.3. Tiêu chí hoàn thành

- Một nguồn state dùng được ở các kích thước; không sao chép dữ liệu và logic nghiệp vụ cho từng thiết bị.
- Cửa sổ hẹp dùng một ngăn; cửa sổ rộng đủ điều kiện dùng hai ngăn.
- `note-02` vẫn được chọn khi resize rộng → hẹp → rộng, trừ khi người dùng chủ động quay lại.
- Nội dung đang chỉnh sửa không biến mất chỉ vì layout chuyển nhánh.
- Dữ liệu đã commit vào Room (nếu đã tích hợp) có thể đọc lại sau khi ứng dụng khởi động lại.
- Không trộn việc đo layout với việc gọi API/Room hoặc lịch WorkManager.
- Có kết quả kiểm thử bằng Preview và runtime; biết giới hạn của từng cách.

### 17.4. Câu hỏi tự kiểm tra

1. Vì sao một tablet có thể cần giao diện một ngăn?
2. Có nên đặt `if (isTablet)` làm điều kiện duy nhất cho hai ngăn không?
3. Sự khác nhau giữa `BoxWithConstraints.maxWidth` và chiều rộng màn hình phần cứng là gì?
4. Vì sao phải giữ `selectedNoteId` ở nơi không phụ thuộc pane?
5. Khi chuyển từ hai pane sang một pane, nên hiển thị gì nếu `selectedNoteId` khác null?
6. Nếu màn hình rất rộng nhưng thấp do landscape hoặc IME, có nên luôn hiển thị hai ngăn không?
7. `rememberSaveable` hoặc ViewModel có bảo đảm nội dung chưa lưu vẫn còn sau mọi kiểu process death không?
8. Vì sao một giao diện Preview 1100 dp không chứng minh việc resize runtime hoạt động?
9. WorkManager có nên được khởi chạy chỉ vì cửa sổ chuyển từ một sang hai ngăn?
10. Nếu ghi chú đang chọn bị xóa trong Room, giao diện cần làm gì?

### 17.5. Gợi ý tự đối chiếu

1. Vì app có thể chạy split-screen hoặc cửa sổ thu nhỏ nên vùng hiện tại bị hẹp.
2. Không. Chọn theo kích thước cửa sổ/khả năng hiển thị thực tế và ngữ cảnh adaptive.
3. Nó là constraint tại vị trí composable trong cây UI, có thể nhỏ hơn màn hình vật lý.
4. Pane có thể biến mất/tạo lại khi đổi breakpoint; selection phải sống cùng logic màn hình.
5. Hiển thị chi tiết ghi chú đó trong một ngăn, có hành động quay về danh sách.
6. Không bắt buộc; còn phải xét chiều cao và khả năng thao tác.
7. Không. Dữ liệu quan trọng cần được lưu bền vững qua repository/Room theo chính sách rõ.
8. Preview là một trạng thái tĩnh; resize runtime có thể gây recomposition, tái tạo Activity hoặc lỗi giữ state.
9. Không. Đồng bộ là trách nhiệm tầng dữ liệu/tác vụ nền theo nghiệp vụ, không phụ thuộc số pane.
10. Xử lý selection không hợp lệ, hiển thị placeholder/thông báo hoặc trở về danh sách; không crash.

## 18. Ghi nhớ

- **Bố cục thích ứng dựa trên vùng cửa sổ**, không dựa vào tên điện thoại hay máy tính bảng.
- **Một ngăn** phù hợp cửa sổ hẹp; **hai ngăn** thuận tiện cho list–detail khi không gian đủ rộng và cao.
- Giữ `selectedNoteId` và bản nháp ở **nguồn trạng thái dùng chung**, không cất riêng trong composable bị loại khi chuyển breakpoint.
- **Compose Preview** giúp đối chiếu các ảnh chụp bố cục; **resize trên thiết bị** mới xác nhận chuyển đổi động và bảo toàn trạng thái.
- `BoxWithConstraints` là cách học nguyên tắc tại chỗ; ứng dụng phức tạp nên cân nhắc **WindowSizeClass/Material 3 Adaptive** và navigation phù hợp.
- Khi mở bàn phím, chia màn hình hoặc thiết bị gập, cần xét **chiều cao, insets và vùng bản lề**, không chỉ chiều rộng.
- Room/Flow và WorkManager phục vụ **dữ liệu và đồng bộ**, không phải điều kiện để chọn số pane. Dữ liệu đã lưu cục bộ khác bản nháp còn trong RAM hoặc dữ liệu đã đồng bộ máy chủ.

### Tài liệu tham khảo chính thức

- [Android Developers — Adaptive layouts](https://developer.android.com/develop/ui/compose/layouts/adaptive).
- [Android Developers — Window size classes](https://developer.android.com/develop/ui/compose/layouts/adaptive/window-size-classes).
- [Android Developers — Material 3 Adaptive](https://developer.android.com/develop/ui/compose/layouts/adaptive/build-adaptive-apps).
- [Android Developers — Support multi-window mode](https://developer.android.com/guide/topics/large-screens/multi-window-support).
- [Android Developers — Compose state](https://developer.android.com/develop/ui/compose/state).
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room).
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
