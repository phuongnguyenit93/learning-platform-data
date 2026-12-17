# Xây màn danh sách ghi chú từ bộ dữ liệu giả

> **Chương:** Nền tảng Compose  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — phát triển ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức màn hình với ViewModel và luồng dữ liệu, lưu trữ với Room, đồng bộ khi mất mạng với WorkManager, kiểm thử và phát hành.

Một cách học Jetpack Compose hiệu quả là dựng trước một màn hình hoàn chỉnh bằng **dữ liệu giả (mock data)**. Chẳng hạn, ứng dụng ghi chú cần hiển thị tiêu đề, đoạn nội dung tóm tắt, thời điểm chỉnh sửa, trạng thái ghim và cho phép người dùng chạm vào từng ghi chú. Ta có thể hoàn thiện bố cục và kiểm tra trải nghiệm mà **chưa cần** triển khai cơ sở dữ liệu Room hoặc gọi API.

Bài học xây một màn hình có thanh tìm kiếm, số lượng ghi chú, danh sách cuộn bằng `LazyColumn`, thẻ `Card` và trạng thái rỗng. Dữ liệu được định nghĩa trong Kotlin. Đây là nền tảng để sau này thay nguồn dữ liệu bằng `ViewModel`, `StateFlow` và Room mà không phải viết lại toàn bộ giao diện.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tạo `data class` đại diện một ghi chú và bộ dữ liệu giả có ID duy nhất.
2. Chia màn hình thành composable hiển thị danh sách và composable thẻ ghi chú.
3. Dùng `LazyColumn`, `items` và `key` để hiển thị danh sách cuộn hiệu quả.
4. Quản lý chuỗi tìm kiếm với `rememberSaveable`, lọc dữ liệu mẫu và hiện thông báo khi không tìm thấy.
5. Truyền sự kiện chạm ghi chú ra ngoài composable bằng callback, giữ dữ liệu đầu vào một chiều.
6. Dùng `@Preview` và emulator/thiết bị để kiểm tra các trạng thái thường gặp.

## 1. Phân tích yêu cầu màn hình

Hãy giả định ứng dụng tên **Ghi chú của tôi** có ba tình huống chính:

| Trạng thái | Người dùng cần thấy | Cách biểu diễn trong Compose |
| --- | --- | --- |
| Có ghi chú | Tiêu đề màn hình, số lượng ghi chú, ô tìm kiếm, các thẻ có tiêu đề và nội dung. | `Column` chứa `OutlinedTextField` và `LazyColumn`. |
| Chưa có ghi chú | Thông điệp “Chưa có ghi chú” thay vì một vùng trống khó hiểu. | `if (notes.isEmpty())` cùng `Box` căn giữa. |
| Đang tìm kiếm nhưng không khớp | Thông điệp “Không tìm thấy ghi chú phù hợp”. | Cùng trạng thái rỗng, phân biệt bằng chuỗi tìm kiếm. |

Một thẻ ghi chú gồm **tên**, **nội dung xem trước tối đa hai dòng**, **thời gian chỉnh sửa hiển thị** và **nhãn Đã ghim** (nếu có). Khi chạm vào thẻ, giao diện báo ID ghi chú cho bên gọi. Trong bài, sự kiện được ghi Logcat để kiểm tra; điều hướng sang màn chi tiết sẽ là bước phát triển tiếp theo.

Sơ đồ dữ liệu:

```mermaid
flowchart TD
    A["Danh sách Note giả trong Kotlin"] --> B["NotesDemo giữ trạng thái tìm kiếm"]
    B --> C["Lọc và sắp xếp ghi chú"]
    C --> D["NotesScreen nhận List<Note>"]
    D --> E["LazyColumn hiển thị NoteCard"]
    E --> F["onNoteClick(id) báo sự kiện cho bên ngoài"]
```

Mục tiêu quan trọng là **giao diện nhận dữ liệu và sự kiện**, chứ không tự quyết định cách lưu dữ liệu. Khi chuyển sang Room, ta có thể thay nguồn `List<Note>` mà phần hiển thị vẫn hoạt động.

## 2. Chuẩn bị dự án Android dùng Jetpack Compose

Tạo dự án Android trong Android Studio bằng mẫu có hỗ trợ **Empty Activity với Jetpack Compose**, sử dụng Kotlin và Material 3. Bài giả định dự án đã cấu hình plugin Compose Compiler phù hợp với Kotlin, có `activity-compose`, Compose Foundation/UI, Material 3 và thư viện dành cho Preview.

Nếu dự án có `gradle/libs.versions.toml`, khai báo các dependency tương ứng bằng alias theo đúng tên dự án đang dùng. Để hiểu vai trò từng thư viện, xem bảng:

| Phụ thuộc | Được dùng để |
| --- | --- |
| `androidx.activity:activity-compose` | Gọi `setContent` trong `ComponentActivity`. |
| `androidx.compose.foundation:foundation` | `LazyColumn`, `items` và các layout cơ bản. |
| `androidx.compose.material3:material3` | `Card`, `Text`, `OutlinedTextField`, `MaterialTheme`. |
| `androidx.compose.ui:ui-tooling-preview` | `@Preview` trong Android Studio. |
| `androidx.compose.ui:ui-tooling` (thường ở `debugImplementation`) | Hỗ trợ công cụ xem trước khi phát triển. |

Thông thường template Compose đã chứa phần lớn các dependency này. Nếu tự cấu hình, kiểm tra phiên bản Android Gradle Plugin, Kotlin, Compose Compiler và Compose BOM phù hợp trước khi đồng bộ Gradle. Bài không cố định số phiên bản vì chúng phụ thuộc dự án; sử dụng cấu hình đang được nhóm chấp nhận.

Mã nguồn dưới đây được trình bày trong **một tệp `MainActivity.kt`** để dễ chạy thử. Trong sản phẩm thật, bạn có thể tách `Note.kt`, dữ liệu mẫu, `NotesScreen.kt` và Activity thành các tệp khác nhau.

## 3. Định nghĩa Note và bộ dữ liệu giả

Đầu tiên tạo mô hình dữ liệu thuần Kotlin:

```kotlin
data class Note(
    val id: Long,
    val title: String,
    val content: String,
    val updatedAtText: String,
    val isPinned: Boolean = false
)
```

| Thuộc tính | Ý nghĩa | Vì sao cần? |
| --- | --- | --- |
| `id` | ID ổn định, duy nhất cho một ghi chú. | Định danh khi nhấn và làm `key` trong `LazyColumn`. |
| `title` | Tiêu đề ngắn. | Văn bản nổi bật trên thẻ. |
| `content` | Nội dung ghi chú. | Hiển thị phần tóm tắt bằng `maxLines`. |
| `updatedAtText` | Chuỗi thời gian đã định dạng sẵn. | Giúp mock UI nhanh, chưa phải kiểu thời gian dành cho lưu trữ. |
| `isPinned` | Ghi chú có được ghim hay không. | Hiện nhãn và ưu tiên sắp xếp trong ví dụ. |

Tạo danh sách bất biến để giao diện có dữ liệu ngay:

```kotlin
private val sampleNotes = listOf(
    Note(
        id = 101L,
        title = "Kế hoạch học Compose",
        content = "Hoàn thành màn danh sách, sau đó học điều hướng và state.",
        updatedAtText = "Hôm nay, 09:30",
        isPinned = true
    ),
    Note(
        id = 102L,
        title = "Danh sách mua sắm",
        content = "Sữa, trứng, bánh mì, cà phê và một cuốn sổ tay.",
        updatedAtText = "Hôm qua, 18:20"
    ),
    Note(
        id = 103L,
        title = "Ý tưởng ứng dụng",
        content = "Ghi chú offline bằng Room và đồng bộ nền bằng WorkManager.",
        updatedAtText = "12/12, 14:05"
    ),
    Note(
        id = 104L,
        title = "Câu hỏi khi kiểm thử",
        content = "Kiểm tra màn hình rỗng, văn bản dài và thiết bị màn hình nhỏ.",
        updatedAtText = "10/12, 20:15"
    )
)
```

Các mốc thời gian là **văn bản mô phỏng**, không phải thời gian hệ thống. Không sử dụng chúng để tính thứ tự thời gian thực hoặc để thiết kế schema Room. Khi dùng dữ liệu thật, nên lưu thời điểm có thể so sánh được (chẳng hạn epoch milliseconds) rồi định dạng cho UI ở tầng phù hợp.

Dữ liệu giả giúp thử các trường hợp chưa cần backend: một ghi chú ghim, một ghi chú có tên dài, nội dung dài, danh sách trống hoặc rất nhiều ghi chú. **Giữ ID duy nhất**; hai phần tử trùng `id` có thể gây lỗi hoặc khiến Compose nhận nhầm trạng thái phần tử khi dùng `key`.

## 4. Ví dụ hoàn chỉnh: MainActivity, danh sách và Preview

Mã sau là ví dụ **tự chứa** của màn hình, đặt trong `MainActivity.kt`. Thay dòng `package` theo package ứng dụng thực tế. Nó có thể dùng riêng với Compose Material 3 và các dependency đã nêu ở mục 2.

```kotlin
package com.example.notesdemo

import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp

data class Note(
    val id: Long,
    val title: String,
    val content: String,
    val updatedAtText: String,
    val isPinned: Boolean = false
)

private val sampleNotes = listOf(
    Note(101L, "Kế hoạch học Compose",
        "Hoàn thành màn danh sách, sau đó học điều hướng và state.",
        "Hôm nay, 09:30", isPinned = true),
    Note(102L, "Danh sách mua sắm",
        "Sữa, trứng, bánh mì, cà phê và một cuốn sổ tay.",
        "Hôm qua, 18:20"),
    Note(103L, "Ý tưởng ứng dụng",
        "Ghi chú offline bằng Room và đồng bộ nền bằng WorkManager.",
        "12/12, 14:05"),
    Note(104L, "Câu hỏi khi kiểm thử",
        "Kiểm tra màn hình rỗng, văn bản dài và thiết bị nhỏ.",
        "10/12, 20:15")
)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    NotesDemo(
                        onNoteClick = { id ->
                            Log.d("NotesDemo", "Đã chọn ghi chú id=$id")
                        }
                    )
                }
            }
        }
    }
}

@Composable
private fun NotesDemo(onNoteClick: (Long) -> Unit = {}) {
    var query by rememberSaveable { mutableStateOf("") }

    // Chỉ lọc/sắp xếp một danh sách giả nhỏ cho mục đích học tập.
    val visibleNotes = sampleNotes
        .filter { note ->
            note.title.contains(query, ignoreCase = true) ||
                note.content.contains(query, ignoreCase = true)
        }
        .sortedWith(
            compareByDescending<Note> { it.isPinned }
                .thenByDescending { it.id }
        )

    NotesScreen(
        notes = visibleNotes,
        searchQuery = query,
        onSearchQueryChange = { query = it },
        onNoteClick = onNoteClick
    )
}

@Composable
fun NotesScreen(
    notes: List<Note>,
    searchQuery: String,
    onSearchQueryChange: (String) -> Unit,
    onNoteClick: (Long) -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp, vertical = 16.dp)
    ) {
        Text(
            text = "Ghi chú của tôi",
            style = MaterialTheme.typography.headlineSmall
        )
        Spacer(modifier = Modifier.height(4.dp))
        Text(
            text = "${notes.size} ghi chú",
            style = MaterialTheme.typography.bodyMedium
        )
        Spacer(modifier = Modifier.height(12.dp))
        OutlinedTextField(
            value = searchQuery,
            onValueChange = onSearchQueryChange,
            label = { Text("Tìm ghi chú") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth()
        )
        Spacer(modifier = Modifier.height(12.dp))

        if (notes.isEmpty()) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f),
                contentAlignment = Alignment.Center
            ) {
                Text(
                    text = if (searchQuery.isBlank()) {
                        "Chưa có ghi chú"
                    } else {
                        "Không tìm thấy ghi chú phù hợp"
                    }
                )
            }
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(bottom = 20.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                items(
                    items = notes,
                    key = { note -> note.id }
                ) { note ->
                    NoteCard(
                        note = note,
                        onClick = { onNoteClick(note.id) }
                    )
                }
            }
        }
    }
}

@Composable
private fun NoteCard(
    note: Note,
    onClick: () -> Unit
) {
    Card(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            if (note.isPinned) {
                Text(
                    text = "Đã ghim",
                    style = MaterialTheme.typography.labelMedium
                )
                Spacer(modifier = Modifier.height(6.dp))
            }
            Text(
                text = note.title,
                style = MaterialTheme.typography.titleMedium,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis
            )
            Spacer(modifier = Modifier.height(6.dp))
            Text(
                text = note.content,
                style = MaterialTheme.typography.bodyMedium,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis
            )
            Spacer(modifier = Modifier.height(8.dp))
            Text(
                text = note.updatedAtText,
                style = MaterialTheme.typography.labelSmall
            )
        }
    }
}

@Preview(name = "Có ghi chú", showBackground = true)
@Composable
private fun NotesPreview() {
    MaterialTheme {
        NotesDemo()
    }
}

@Preview(name = "Danh sách rỗng", showBackground = true)
@Composable
private fun EmptyNotesPreview() {
    MaterialTheme {
        NotesScreen(
            notes = emptyList(),
            searchQuery = "",
            onSearchQueryChange = {},
            onNoteClick = {}
        )
    }
}
```

**Lưu ý khi chép mã:** Các phần `data class Note` và `sampleNotes` ở mục 3 được lặp lại **để mã hoàn chỉnh trong một tệp**. Trong dự án, chỉ giữ **một định nghĩa** mỗi thành phần; nếu đã tạo `Note.kt` riêng, xóa bản trùng ở `MainActivity.kt` và import class đúng package. Code mẫu không tạo database hay điều hướng đến màn chi tiết.

Khi chạy, màn hình dự kiến có tên **Ghi chú của tôi**, dòng đếm bốn ghi chú, ô tìm kiếm và bốn thẻ. Ghi chú được ghim xuất hiện trước; các thẻ còn lại được xếp theo ID giảm dần trong demo. Nhấn một thẻ sẽ ghi một dòng `NotesDemo` trong Logcat chứa ID, đủ để kiểm tra callback.

## 5. Hiểu cách LazyColumn dựng danh sách

`LazyColumn` là layout cuộn dọc chỉ tạo và bố trí các phần tử cần thiết cho vùng nhìn thấy (và vùng đệm theo cơ chế layout), phù hợp với danh sách có nhiều ghi chú hơn so với việc tự tạo hàng trăm `Card` trong `Column` thông thường.

Phần trọng tâm:

```kotlin
LazyColumn(
    verticalArrangement = Arrangement.spacedBy(12.dp),
    contentPadding = PaddingValues(bottom = 20.dp)
) {
    items(
        items = notes,
        key = { note -> note.id }
    ) { note ->
        NoteCard(note = note, onClick = { onNoteClick(note.id) })
    }
}
```

| Cấu trúc | Giải thích |
| --- | --- |
| `LazyColumn { ... }` | Khai báo danh sách cuộn dọc, lấy phần tử từ DSL. |
| `items(items = notes)` | Tạo một mục UI từ mỗi đối tượng `Note`. |
| `key = { it.id }` | Xác định danh tính ổn định của phần tử ngay cả khi sắp xếp/thêm/xóa. |
| `Arrangement.spacedBy(12.dp)` | Khoảng cách dọc giữa các thẻ. |
| `contentPadding` | Chừa phần đệm đầu/cuối danh sách cuộn; khác với padding quanh cả màn hình. |
| `NoteCard(...)` | Composable con chỉ vẽ một ghi chú, không tự truy vấn dữ liệu. |

### Vì sao key quan trọng?

Khi không cung cấp `key`, nhiều lazy layout nhận diện item theo vị trí. Nếu một ghi chú được ghim và di chuyển từ cuối lên đầu, trạng thái `remember` gắn với vị trí có thể không theo đúng ghi chú. `key = { note.id }` giúp Compose giữ danh tính mỗi item ổn định khi thứ tự thay đổi.

Một `key` cần **duy nhất trong danh sách** và có kiểu được lưu qua `Bundle` nếu muốn phục hồi trạng thái item bằng `rememberSaveable`. `Long` phù hợp. Đừng dùng chỉ số `index` làm khóa cho một danh sách có thể sắp xếp/thêm/xóa; đừng tạo key ngẫu nhiên mới mỗi lần recomposition.

### Mối quan hệ giữa LazyColumn và Card

`Card` trong Material 3 đóng vai trò một bề mặt chứa nội dung. Tham số `onClick` đặt tương tác ở **toàn bộ thẻ**, dễ chạm hơn việc chỉ đặt `clickable` lên dòng chữ. `TextOverflow.Ellipsis` cắt văn bản dài theo số dòng đã quy định, giúp các thẻ không kéo dài bất thường. Trong ứng dụng thực, cân nhắc tương phản màu, cỡ chữ hệ thống, TalkBack và kích thước vùng chạm khi thiết kế.

## 6. Tách trạng thái, dữ liệu và sự kiện

Ba thành phần trong ví dụ có trách nhiệm riêng:

- `sampleNotes` là **nguồn dữ liệu giả**, không lưu vào máy và không thay đổi khi người dùng gõ tìm kiếm.
- `NotesDemo` sở hữu **trạng thái ô tìm kiếm** và tạo danh sách hiển thị từ nguồn dữ liệu.
- `NotesScreen` chỉ nhận `notes`, `searchQuery` và các callback rồi vẽ giao diện.

Đây là một dạng **state hoisting**: giá trị chảy xuống, sự kiện chảy lên.

```mermaid
flowchart LR
    A["NotesDemo: query"] --> B["NotesScreen: searchQuery"]
    B --> C["OutlinedTextField"]
    C -->|"onValueChange(text)"| A
    D["sampleNotes"] --> E["Lọc + sắp xếp"]
    A --> E
    E --> B
    B --> F["NoteCard"]
    F -->|"onNoteClick(id)"| G["Activity / điều hướng sau này"]
```

### Vì sao rememberSaveable?

`rememberSaveable { mutableStateOf("") }` giữ chuỗi tìm kiếm trong các lần recomposition và cố gắng khôi phục nó qua những lần Activity được hệ thống tái tạo, ví dụ xoay màn hình. Dữ liệu `String` được hệ thống lưu dễ dàng. Nó **không phải cơ chế lưu lâu dài** cho ghi chú, cũng không bảo đảm phục hồi sau khi người dùng xóa hẳn ứng dụng khỏi tác vụ gần đây hoặc khi trạng thái đã bị loại bỏ.

Người học thường gặp nhầm lẫn:

```kotlin
// Không tạo state quan sát được:
var query = ""

// Không nên tạo state mới tại mỗi lần recompose:
var query by mutableStateOf("")

// Phù hợp với trạng thái UI đơn giản trong composable:
var query by rememberSaveable { mutableStateOf("") }
```

Ở bài mẫu, `query` thay đổi khiến `NotesDemo` tính lại danh sách kết quả và Compose hiển thị UI tương ứng. Với bộ dữ liệu vài phần tử, lọc trực tiếp trong composable là phù hợp để học. Khi dữ liệu lớn hoặc cần truy vấn Room, hãy đưa tìm kiếm/sắp xếp sang ViewModel/repository, dùng Flow có chiến lược debounce khi cần; tránh làm việc nặng trên main thread.

### Vì sao callback chỉ nhận ID?

`onNoteClick: (Long) -> Unit` thông báo **người dùng đã chọn ghi chú nào**. Composable không cần biết việc tiếp theo là mở màn chi tiết, hiện dialog hay ghi log. Sau này, thành phần điều hướng có thể nhận ID để tải đúng ghi chú.

Đừng đặt logic Room hoặc `WorkManager.enqueue(...)` trực tiếp trong mỗi `NoteCard`. Card nên là phần hiển thị có thể tái sử dụng và kiểm thử bằng dữ liệu bất kỳ.

## 7. Trạng thái rỗng, dữ liệu dài và các trường hợp biên

Một màn danh sách không hoàn chỉnh nếu chỉ chạy đúng với bốn ghi chú mẫu. Kiểm tra ít nhất các tình huống:

| Tình huống | Dữ liệu thử | Kỳ vọng |
| --- | --- | --- |
| Không có ghi chú | `emptyList()`, truy vấn rỗng. | Hiện “Chưa có ghi chú”, không crash. |
| Không tìm thấy | Nhập “Không tồn tại” vào tìm kiếm. | Hiện “Không tìm thấy ghi chú phù hợp”. |
| Tên rất dài | Tiêu đề hơn hai dòng. | Tiêu đề giới hạn hai dòng, có dấu ba chấm nếu cần. |
| Nội dung dài | Đoạn văn nhiều dòng. | Phần tóm tắt không đẩy thẻ cao vô hạn. |
| Ghi chú ghim | Một hoặc nhiều `isPinned = true`. | Các ghi chú ghim hiện trước nhờ bước sắp xếp trong `NotesDemo`. |
| Nhiều mục | Tạo danh sách 50–100 bản ghi giả với ID khác nhau. | Cuộn mượt, không có duplicate key. |
| Xoay thiết bị | Đang nhập từ khóa, xoay màn hình. | Từ khóa được khôi phục qua `rememberSaveable` khi hệ thống lưu trạng thái. |
| Chế độ tối / chữ lớn | Bật Dark Theme hoặc tăng cỡ chữ. | Văn bản dễ đọc và bố cục không bị chồng lấn. |

Cách tạo dữ liệu giả để thử tải danh sách dài:

```kotlin
val manyNotes = (1L..100L).map { id ->
    Note(
        id = id,
        title = "Ghi chú số $id",
        content = "Nội dung minh họa cho dòng danh sách $id.",
        updatedAtText = "Dữ liệu mẫu"
    )
}
```

Bạn có thể truyền `manyNotes` cho `NotesScreen(notes = manyNotes, ...)` trong Preview riêng hoặc trong bài kiểm thử. Đừng để đoạn dữ liệu này chạy đồng thời với `sampleNotes` như thể là hai nguồn sự thật của màn hình.

Nếu danh sách tương lai có nhiều loại mục như tiêu đề nhóm, banner và ghi chú, `LazyColumn` có thể dùng thêm `item { ... }` và `items(...)`. Khi dataset thay đổi nhanh, cần theo dõi các key, phép biến đổi và đo hiệu năng thay vì cho rằng mọi trường hợp danh sách đều tự động tối ưu.

## 8. Preview và kiểm thử trên emulator

Trong Android Studio, mở tệp có hàm `@Preview` rồi chọn chế độ **Split** hoặc **Design** để xem trước. Bài có hai Preview: có dữ liệu và danh sách rỗng. Preview hỗ trợ phản hồi nhanh khi chỉnh padding, typography, màu sắc; nhưng **không thay thế việc chạy thiết bị**, đặc biệt với bàn phím, TalkBack, tương tác thật và hiệu năng.

Để thử tìm kiếm trong Preview, dùng Preview của `NotesDemo` ở chế độ **Interactive** khi khả dụng. Ở Preview rỗng, callback `onSearchQueryChange = {}` cố ý không thay đổi trạng thái, vì chỉ minh họa bố cục rỗng. Muốn thử thao tác tìm kiếm đầy đủ, dùng Preview của `NotesDemo` hoặc chạy ứng dụng trên emulator.

Quy trình kiểm tra thực tế:

1. Chạy ứng dụng Debug lên Android Emulator hoặc thiết bị thật; xác nhận bốn ghi chú xuất hiện, ghi chú ghim ở trước.
2. Cuộn danh sách; kiểm tra thẻ không chồng nhau, danh sách không vượt lề màn hình.
3. Nhập “Room”: chỉ ghi chú có từ khóa trong tiêu đề/nội dung còn hiển thị. Xóa từ khóa để thấy lại danh sách.
4. Nhập chuỗi không khớp: thông báo rỗng thay thế danh sách. Xóa chuỗi để phục hồi.
5. Chạm thẻ “Ý tưởng ứng dụng”; tìm log với tag `NotesDemo` trong Logcat, xác nhận ID đúng.
6. Xoay màn hình với một từ khóa đang nhập; kiểm tra ô tìm kiếm và danh sách lọc sau khi tái tạo Activity.
7. Mở Preview trạng thái rỗng, tăng cỡ chữ hoặc chọn màn hình nhỏ để phát hiện thiếu không gian.

Có thể thêm **Compose UI test** nếu dự án đã cấu hình `androidx.compose.ui:ui-test-junit4` và test runner Android:

```kotlin
@get:Rule
val rule = createAndroidComposeRule<MainActivity>()

@Test
fun notesTitleAndSearchAreVisible() {
    rule.onNodeWithText("Ghi chú của tôi").assertIsDisplayed()
    rule.onNodeWithText("Tìm ghi chú").assertIsDisplayed()
    rule.onNodeWithText("Kế hoạch học Compose").assertIsDisplayed()
}
```

Đây là **phần thân minh họa của lớp test**, giả sử đã import `org.junit.Rule`, `org.junit.Test`, `androidx.compose.ui.test.assertIsDisplayed`, `androidx.compose.ui.test.onNodeWithText` và `createAndroidComposeRule`. Để chạy thành test hoàn chỉnh, đặt code trong `androidTest` với test rule và cấu hình dependency thích hợp. Không cần viết test này chỉ để được xem là đã hoàn thành bài tạo UI; chạy trực tiếp trên thiết bị và kiểm tra kết quả là bước tối thiểu.

## 9. Lỗi phổ biến khi xây danh sách bằng Compose

| Vấn đề | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `Unresolved reference: LazyColumn` hoặc `items` | Thiếu import `androidx.compose.foundation.lazy.*` hoặc dependency Foundation. | Kiểm tra thư viện và import chính xác. |
| `Card(onClick = ...)` không nhận tham số | Đang dùng nhầm Card/import cũ hoặc phiên bản Material 3 không hỗ trợ overload tương ứng. | Kiểm tra import `androidx.compose.material3.Card`, BOM/phiên bản tương thích. |
| Danh sách có khoảng trống/không cuộn | Đặt `LazyColumn` trong layout có ràng buộc chiều cao vô hạn hoặc danh sách khác cuộn lồng nhau. | Cấp không gian có giới hạn, tránh ghép `LazyColumn` với `Column.verticalScroll()` cùng hướng. |
| Ghim/sắp xếp làm trạng thái từng thẻ bị “nhảy” | Dùng key mặc định theo vị trí hoặc key không ổn định. | Dùng `items(notes, key = { it.id })` và ID duy nhất. |
| Chỉnh một phần tử nhưng UI không đổi | Sửa trực tiếp trường của đối tượng/list mutable thông thường không được Compose quan sát. | Tạo state mới bất biến hoặc đưa danh sách vào `StateFlow`/state holder phù hợp. |
| Ô tìm kiếm mất chữ khi xoay màn hình | Để biến thường trong composable hoặc chỉ dựa vào logic không lưu state. | Dùng `rememberSaveable` cho chuỗi tìm kiếm đơn giản. |
| Preview không hiện hoặc crash | Thiếu tooling, truyền dependency runtime như database/network trực tiếp vào Preview. | Tách composable nhận dữ liệu qua tham số, cấp mock data cho Preview. |
| Chạm thẻ nhưng không mở màn chi tiết | Ví dụ chỉ ghi Logcat bằng callback, chưa có điều hướng. | Bổ sung navigation ở tầng sở hữu màn hình khi làm chức năng tiếp theo. |
| Giao diện giật với dữ liệu rất lớn | Lọc/sắp xếp nặng ở UI thread hoặc tạo lại dữ liệu khổng lồ liên tục. | Đưa biến đổi tốn chi phí ra ViewModel/repository và đo hiệu năng. |

Lưu ý: `LazyColumn` hỗ trợ hiển thị danh sách hiệu quả, nhưng hiệu năng thực tế còn phụ thuộc bố cục item, thay đổi dữ liệu, ảnh và các thao tác nặng trong quá trình composition. Đo hiệu năng trên thiết bị trước khi tối ưu những chỗ không có bằng chứng.

## 10. Từ dữ liệu giả đến ViewModel, Flow và Room

Khi màn hình đã đạt yêu cầu, luồng dữ liệu có thể chuyển dần từ `sampleNotes` sang nguồn thực:

```mermaid
flowchart LR
    A["Room DAO: Flow<List<NoteEntity>>"] --> B["Repository"]
    B --> C["ViewModel: StateFlow<NotesUiState>"]
    C --> D["Compose: collectAsStateWithLifecycle"]
    D --> E["NotesScreen(notes, callbacks)"]
    E -->|"onNoteClick(id)"| F["Điều hướng / xử lý sự kiện"]
```

Ví dụ cách gọi từ ViewModel trong một bước học sau:

```kotlin
@Composable
fun NotesRoute(
    viewModel: NotesViewModel,
    onOpenNote: (Long) -> Unit
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    NotesScreen(
        notes = uiState.notes,
        searchQuery = uiState.query,
        onSearchQueryChange = viewModel::updateQuery,
        onNoteClick = onOpenNote
    )
}
```

Đoạn này **minh họa hướng tích hợp**, chưa biên dịch độc lập vì cần định nghĩa `NotesViewModel` và `NotesUiState`, cùng import `collectAsStateWithLifecycle`. Tại đây giao diện `NotesScreen` không phải thay đổi. Trong sản phẩm thật, cần trạng thái loading/error, xử lý dữ liệu bất đồng bộ, kiểm thử, quyền truy cập dữ liệu nếu có và chiến lược offline. `WorkManager` có thể đảm nhận công việc đồng bộ bền vững ngoài vòng đời màn hình; không nên đưa tác vụ đó vào `NoteCard`.

## 11. Bài thực hành: biến đổi dữ liệu mẫu và kiểm tra hành vi

**Bối cảnh:** Bạn đã dựng màn danh sách ghi chú theo ví dụ. Người dùng muốn ưu tiên nội dung ghim, tìm kiếm không phân biệt chữ hoa/thường và xem trạng thái khi danh sách rỗng. Chưa có yêu cầu lưu dữ liệu vào Room; mọi dữ kiện đều nằm trong `List<Note>` giả.

**Yêu cầu:**

1. Thêm một ghi chú mới có `id = 105L`, tiêu đề “Lịch tập thể dục”, phần nội dung tùy chọn, mốc thời gian mô phỏng và `isPinned = true`.
2. Cho biết thứ tự các ID khi ứng dụng sắp xếp ghi chú ghim trước và trong cùng nhóm sắp ID giảm dần. Vì sao ID không phải lựa chọn đúng để sắp xếp thời gian cập nhật trong ứng dụng thật?
3. Tìm kiếm “room” (chữ thường). Ghi chú nào vẫn xuất hiện theo bộ dữ liệu mẫu ban đầu? Giải thích vai trò `ignoreCase = true`.
4. Thử `notes = emptyList()` với tìm kiếm rỗng và với từ khóa “Compose”; mô tả hai thông điệp UI khác nhau.
5. Chỉ ra sửa đổi cần làm nếu muốn mở màn chi tiết khi nhấn thẻ, và giải thích vì sao nên giữ `NotesScreen` độc lập với Navigation/Room.
6. Xây một Preview thứ ba cho tiêu đề rất dài và kiểm tra `maxLines` cùng `TextOverflow.Ellipsis`.

### Tự đối chiếu sau khi tự làm

**1. Thêm ghi chú:**

```kotlin
Note(
    id = 105L,
    title = "Lịch tập thể dục",
    content = "Đi bộ và tập giãn cơ vào buổi chiều.",
    updatedAtText = "Hôm nay, 10:15",
    isPinned = true
)
```

**2. Thứ tự sau khi thêm:** với `sortedWith(compareByDescending<Note> { it.isPinned }.thenByDescending { it.id })`, các ID theo thứ tự **105, 101, 104, 103, 102**. ID chỉ là định danh, không bắt buộc tăng cùng thời điểm cập nhật; dữ liệu thật nên có trường thời gian riêng.

**3. Tìm kiếm:** ghi chú ID **103** có từ “Room” trong nội dung nên khớp truy vấn “room”. Bộ lọc kiểm tra cả tiêu đề lẫn nội dung, không phân biệt chữ hoa/thường.

**4. Trạng thái rỗng:** nếu `notes = emptyList()` và `searchQuery = ""`, hiển thị “Chưa có ghi chú”. Nếu `notes = emptyList()` và `searchQuery = "Compose"`, hiển thị “Không tìm thấy ghi chú phù hợp”.

**5. Điều hướng:** thay callback được truyền từ Activity bằng hành động của NavController hoặc navigator ở tầng bên ngoài màn hình, ví dụ nhận `noteId` và mở destination chi tiết tương ứng. `NoteCard`/`NotesScreen` chỉ phát sự kiện, không cần phụ thuộc database.

**6. Preview:** đưa `Note(title = "Tiêu đề rất dài ...")` vào `NotesScreen` với các callback rỗng. Kiểm tra tên hiển thị không quá hai dòng, nội dung không quá hai dòng và màn hình vẫn cuộn/căn lề đúng.

## Ghi nhớ

Một màn hình danh sách Compose có thể được xây và kiểm thử bằng **dữ liệu giả bất biến**, chưa cần Room hay API. Định nghĩa model rõ ràng, truyền `List<Note>` vào composable, dùng `LazyColumn` với **key ổn định**, hiển thị từng `Card` và xử lý trạng thái rỗng. Với tìm kiếm cục bộ, giữ trạng thái đơn giản bằng `rememberSaveable`, truyền callback để phát sự kiện thay vì thao tác dữ liệu ngay trong thẻ. Khi chuyển sang ViewModel/Flow/Room, trách nhiệm giao diện vẫn giữ nguyên.

### Tài liệu tham khảo chính thức

- [Android Developers — Lazy lists and lazy grids](https://developer.android.com/develop/ui/compose/lists): `LazyColumn`, `items`, `key`, khoảng cách và lưu ý hiệu năng.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): trạng thái, `remember` và `rememberSaveable`.
- [Android Developers — Where to hoist state](https://developer.android.com/develop/ui/compose/state-hoisting): vị trí sở hữu state và dòng dữ liệu một chiều.
- [Android Developers — Preview your UI with composable previews](https://developer.android.com/develop/ui/compose/tooling/previews): `@Preview`, nhiều trạng thái và chế độ tương tác.
- [Android Developers — Testing your Compose layout](https://developer.android.com/develop/ui/compose/testing): truy vấn node và kiểm tra giao diện trên thiết bị.
