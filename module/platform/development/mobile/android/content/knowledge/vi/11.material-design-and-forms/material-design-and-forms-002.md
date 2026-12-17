# Tạo thanh công cụ và hành động chính theo ngữ cảnh trong Material 3

Một ứng dụng ghi chú Android cần hiển thị những thao tác khác nhau tùy người dùng đang làm gì. Ở **màn hình danh sách**, thao tác chính có thể là tạo ghi chú. Khi người dùng **chọn nhiều ghi chú**, thanh công cụ chuyển sang chế độ lựa chọn và cung cấp thao tác xóa hoặc bỏ chọn. Trong **màn hình biên tập**, thao tác quan trọng nhất lại là lưu nội dung, với điều kiện biểu mẫu đã hợp lệ.

Bài học **“Tạo thanh công cụ và hành động chính theo ngữ cảnh”** thuộc chương **Material và biểu mẫu** của lộ trình **Android Application Development**. Ta sẽ xây dựng giao diện với **Kotlin, Jetpack Compose và Material 3**, dùng `Scaffold`, `TopAppBar`, `FloatingActionButton`, `TextButton`, `IconButton`, menu phụ và biểu mẫu. Sau đó, ta kết nối các trạng thái màn hình với **ViewModel, Flow, Room** và tác vụ đồng bộ bằng **WorkManager** mà không trộn logic nghiệp vụ vào thanh công cụ.

> **Nguyên tắc thiết kế:** Hành động chính phải dễ nhận ra và khớp với **mục tiêu hiện tại của người dùng**. Khi ngữ cảnh thay đổi, danh sách hành động và trạng thái khả dụng cũng thay đổi. Giao diện chỉ phát sự kiện; ViewModel và tầng dữ liệu quyết định cách thực thi.

## 1. Mục tiêu bài học

Sau bài này, bạn có thể:

1. Phân biệt thanh công cụ `TopAppBar` với hành động chính dạng `FloatingActionButton` và nút thao tác trong biểu mẫu.
2. Chọn **hành động chính**, **hành động phụ** và menu overflow theo nội dung màn hình.
3. Tạo một `Scaffold` chứa app bar, FAB và nội dung có áp dụng `innerPadding`.
4. Chuyển sang **contextual top app bar** khi người dùng chọn một hoặc nhiều phần tử.
5. Tắt hành động khi điều kiện nghiệp vụ chưa thỏa mãn, xử lý thao tác phá hủy bằng xác nhận phù hợp.
6. Thiết kế API Compose nhận `UiState` và callback từ ViewModel để dễ kiểm thử.
7. Kiểm tra nhãn truy cập, trạng thái focus, màn hình nhỏ, bàn phím và các tình huống offline.

## 2. Hiểu vai trò của thanh công cụ và hành động chính

Một giao diện có thể có nhiều thao tác, nhưng người dùng không nên phải đoán thao tác nào quan trọng nhất.

| Thành phần Material 3 | Vai trò | Ví dụ trong ứng dụng ghi chú |
| --- | --- | --- |
| **Top app bar** | Thể hiện vị trí/mục tiêu màn hình, điều hướng và một số thao tác thường dùng. | “Ghi chú”, nút đồng bộ, menu tùy chọn. |
| **Navigation icon** | Quay lại, đóng hoặc mở navigation drawer tùy cấu trúc điều hướng. | Quay về danh sách từ trang biên tập. |
| **Action trong app bar** | Thao tác gần với ngữ cảnh của màn hình. | Tìm kiếm, lưu, chia sẻ, xóa mục đã chọn. |
| **Overflow menu** | Thao tác ít thường xuyên hoặc thứ cấp. | Cài đặt, sắp xếp, trợ giúp. |
| **Floating action button (FAB)** | Hành động được nhấn mạnh trong màn hình khi hình thức này thích hợp. | Tạo ghi chú mới ở danh sách. |
| **Button trong nội dung** | Thao tác gắn với một nhóm nội dung hay biểu mẫu. | “Thử lại”, “Đăng nhập”, “Lưu bản nháp”. |
| **Contextual top app bar** | Hành động áp dụng lên **các mục đang được chọn**. | “2 đã chọn”, xóa, bỏ chọn. |

Trong Material 3, không phải màn hình nào cũng cần FAB. Một biểu mẫu có nhiều bước có thể dùng nút “Tiếp tục” ở cuối, một màn hình xác nhận có thể dùng nút chính trong nội dung, còn một màn hình chỉ đọc có thể không có hành động nổi bật.

### 2.1. Chọn hành động theo trạng thái màn hình

Ví dụ một ứng dụng ghi chú có các trạng thái:

| Ngữ cảnh | Tiêu đề thanh công cụ | Hành động chính | Hành động phụ |
| --- | --- | --- | --- |
| Danh sách bình thường | “Ghi chú” | FAB **Tạo ghi chú** | Đồng bộ, menu cài đặt. |
| Đã chọn hai ghi chú | “2 đã chọn” | Thao tác **Xóa** trong app bar theo ngữ cảnh | Bỏ chọn; có thể thêm Chia sẻ/Di chuyển nếu sản phẩm cần. |
| Biên tập ghi chú hợp lệ | “Chỉnh sửa ghi chú” | **Lưu** | Quay lại, có thể thêm tùy chọn. |
| Biên tập chưa hợp lệ | “Chỉnh sửa ghi chú” | **Lưu** ở trạng thái disabled | Quay lại, hiển thị hướng dẫn nhập. |
| Đang lưu | “Chỉnh sửa ghi chú” | **Lưu** tạm disabled, có tiến trình | Tránh gửi thao tác lặp. |
| Đang hiển thị lỗi tải dữ liệu | “Ghi chú” | Tùy mức độ lỗi | **Thử lại** trong nội dung, không nhất thiết dùng FAB. |

Nguyên tắc là thể hiện **trạng thái thực tế**: nếu chưa có mục nào được chọn thì không có hành động “Xóa lựa chọn”; nếu dữ liệu chưa hợp lệ thì nút “Lưu” không nên thực hiện thao tác.

## 3. Tổ chức màn hình bằng Scaffold

`Scaffold` là component bố cục Material 3 cung cấp các vị trí (*slot*) cho app bar, FAB, bottom bar, snackbar và nội dung màn hình.

```mermaid
flowchart TD
    A[Scaffold] --> B[topBar: TopAppBar]
    A --> C[floatingActionButton: FAB]
    A --> D[content: nội dung + innerPadding]
    A --> E[bottomBar / snackbarHost khi cần]
    B --> F[title + navigationIcon + actions]
    D --> G[Danh sách / biểu mẫu / trạng thái rỗng]
```

Ví dụ tối giản:

```kotlin
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.material3.ExperimentalMaterial3Api

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SimpleNotesScreen(
    onAddNote: () -> Unit
) {
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Ghi chú") }
            )
        },
        floatingActionButton = {
            FloatingActionButton(onClick = onAddNote) {
                Text("+")
            }
        }
    ) { innerPadding ->
        Text(
            text = "Danh sách ghi chú",
            modifier = Modifier.padding(innerPadding)
        )
    }
}
```

Đây là ví dụ làm rõ các vị trí trong bố cục. Với ứng dụng thật, FAB nên có icon cùng nhãn truy cập thích hợp; phần tiếp theo sẽ dùng `Icon` và `contentDescription`.

### 3.1. Vì sao phải dùng innerPadding?

`Scaffold` cung cấp `PaddingValues` cho content slot để nội dung không nằm ngoài vùng được dành cho app bar và các thành phần bố cục khác. Nếu quên áp dụng padding, danh sách có thể bị thanh trên/ dưới che.

Khi nội dung là `LazyColumn`, bạn có thể truyền padding trực tiếp:

```kotlin
Scaffold(
    topBar = {
        TopAppBar(title = { Text("Ghi chú") })
    }
) { innerPadding ->
    LazyColumn(
        contentPadding = innerPadding
    ) {
        // items(...) hoặc item { ... }
    }
}
```

Trong các bố cục phức tạp, kết hợp window insets, edge-to-edge và Modifier cần xem xét cách tiêu thụ insets để tránh padding bị áp dụng hai lần. Không tự cộng thêm một khoảng giả định cho status bar nếu hệ thống Scaffold đã xử lý phần đó.

### 3.2. Một vài kiểu thanh công cụ

Material 3 có nhiều dạng top app bar như `TopAppBar`, `CenterAlignedTopAppBar` và các biến thể dành cho tiêu đề lớn/cuộn. Chọn theo cấu trúc nội dung và hành vi cuộn, không chỉ theo sở thích thẩm mỹ.

| Tình huống | Cách bố trí thường phù hợp |
| --- | --- |
| Danh sách có nhiều item | Small top app bar + cuộn nội dung. |
| Màn hình chính cần tiêu đề nổi bật | Biến thể top app bar tiêu đề lớn hoặc linh hoạt, nếu thiết kế yêu cầu. |
| Màn hình biên tập | Top app bar có Back và Save. |
| Danh sách đang chọn | Contextual top app bar với số lượng đã chọn. |
| Giao diện rộng (tablet/foldable) | Có thể phối hợp navigation rail/drawer và bố cục nhiều pane. |

API cụ thể của một số biến thể và scroll behavior có thể thay đổi theo phiên bản Material 3. Ví dụ trong bài dùng `TopAppBar` ổn định về ý tưởng; khi nâng thư viện, kiểm tra chữ ký API và release notes đang áp dụng.

## 4. Navigation icon, action và overflow menu

Một thanh công cụ tốt có thứ tự ưu tiên rõ: tên trang, điều hướng, hành động thường dùng, rồi các tùy chọn ít dùng.

### 4.1. Thanh công cụ cho danh sách ghi chú

```kotlin
import androidx.compose.foundation.layout.Box
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NotesTopBar(
    isSyncing: Boolean,
    onSync: () -> Unit,
    onSettings: () -> Unit
) {
    var menuExpanded by remember { mutableStateOf(false) }

    TopAppBar(
        title = { Text("Ghi chú") },
        actions = {
            TextButton(
                onClick = onSync,
                enabled = !isSyncing
            ) {
                Text(if (isSyncing) "Đang đồng bộ" else "Đồng bộ")
            }

            Box {
                IconButton(
                    onClick = { menuExpanded = true }
                ) {
                    Icon(
                        imageVector = Icons.Default.MoreVert,
                        contentDescription = "Tùy chọn khác"
                    )
                }

                DropdownMenu(
                    expanded = menuExpanded,
                    onDismissRequest = { menuExpanded = false }
                ) {
                    DropdownMenuItem(
                        text = { Text("Cài đặt") },
                        onClick = {
                            menuExpanded = false
                            onSettings()
                        }
                    )
                }
            }
        }
    )
}
```

Component nhận trạng thái `isSyncing` và callback, nên không biết WorkManager được tổ chức ra sao. Menu có state cục bộ `menuExpanded` vì đây chỉ là trạng thái mở/đóng trực quan; khi màn hình cần khôi phục menu qua recreation, có thể cân nhắc `rememberSaveable` nếu thật sự cần.

Bộ biểu tượng ở ví dụ dùng Material Icons; dự án cần dependency và import tương ứng với các icon được chọn (một số biểu tượng cần gói `material-icons-extended`). Bạn cũng có thể dùng biểu tượng vector trong tài nguyên riêng.

### 4.2. Đặt hành động nào trực tiếp trong app bar?

Ưu tiên thao tác được dùng thường xuyên, liên quan trực tiếp đến ngữ cảnh và dễ giải thích. Tránh đặt quá nhiều icon chen chúc hoặc dùng icon mơ hồ không có nhãn hỗ trợ.

- **Đồng bộ**: có thể đặt trực tiếp khi người dùng thường xuyên cần chủ động làm mới, dù ứng dụng vẫn đồng bộ tự động.
- **Cài đặt**: thường phù hợp trong overflow menu.
- **Tìm kiếm**: khi là tác vụ quan trọng của danh sách, có thể là nút tìm kiếm trong app bar; nếu đang mở ô tìm kiếm, app bar có thể chuyển sang trạng thái tìm kiếm.
- **Xóa**: chỉ xuất hiện trong ngữ cảnh có lựa chọn hoặc trên trang chi tiết cụ thể; nếu thao tác không thể hoàn tác, nên có xác nhận hoặc Undo thích hợp.

Không nên đồng thời biểu diễn cùng một hành động chính bằng FAB, nút trên app bar và một nút lớn trong nội dung nếu không có lý do rõ ràng. Càng nhiều lối vào cùng một thao tác, người dùng càng khó nhận ra thứ tự ưu tiên.

## 5. FAB: khi nào dùng và khi nào ẩn?

FAB là điểm nhấn cho một hành động nổi bật trong màn hình, thường là tạo nội dung mới. Trong danh sách ghi chú, **Tạo ghi chú** phù hợp.

```kotlin
import androidx.compose.material.icons.filled.Add
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.Icon

@Composable
fun AddNoteFab(
    onCreateNote: () -> Unit
) {
    FloatingActionButton(
        onClick = onCreateNote
    ) {
        Icon(
            imageVector = Icons.Default.Add,
            contentDescription = "Tạo ghi chú"
        )
    }
}
```

Một FAB đơn giản với icon có thể phù hợp khi hành động dễ hiểu. Nếu màn hình có nhiều thao tác mới hoặc người dùng chưa quen, bạn có thể cân nhắc `ExtendedFloatingActionButton` với văn bản rõ nghĩa, nhưng phải xét không gian hiển thị và thiết kế responsive.

**Ẩn FAB khi hành động đó không còn là trọng tâm**. Ví dụ: người dùng đang chọn ba ghi chú để xóa; lúc này hiển thị FAB “Tạo ghi chú” có thể gây nhiễu. Khi màn hình đang ở chế độ chỉnh sửa, thao tác chính là **Lưu** hơn là tạo ghi chú mới.

## 6. Contextual top app bar khi chọn nhiều mục

Một thanh công cụ theo ngữ cảnh phản ánh **đối tượng người dùng đang tác động lên**. Trong màn hình danh sách, ngữ cảnh thường thay đổi khi chọn một hoặc nhiều item.

```mermaid
flowchart TD
    A[Không có mục nào được chọn] --> B[TopAppBar: Ghi chú]
    B --> C[FAB: Tạo ghi chú]
    A -- Chọn hoặc nhấn giữ một mục --> D[Selection mode]
    D --> E[Contextual TopAppBar: N đã chọn]
    E --> F[Bỏ chọn]
    E --> G[Xóa lựa chọn]
    D -- Bỏ chọn hết hoặc hoàn tất --> A
```

### 6.1. Mô hình state

Một trạng thái màn hình đơn giản:

```kotlin
data class NoteRowUi(
    val id: Long,
    val title: String
)

data class NotesUiState(
    val notes: List<NoteRowUi> = emptyList(),
    val selectedIds: Set<Long> = emptySet(),
    val isSyncing: Boolean = false
) {
    val isSelectionMode: Boolean
        get() = selectedIds.isNotEmpty()
}
```

`selectedIds` chứa **ID**, không cần sao chép toàn bộ đối tượng ghi chú đang chọn. Khi mở danh sách trên nhiều màn hình, ViewModel có thể hoist `selectedIds` lên state màn hình, còn các hàng chỉ nhận `isSelected` và callback.

### 6.2. App bar cho chế độ lựa chọn

```kotlin
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Delete

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SelectionTopBar(
    selectedCount: Int,
    onClearSelection: () -> Unit,
    onRequestDelete: () -> Unit
) {
    TopAppBar(
        title = {
            Text("Đã chọn: " + selectedCount)
        },
        navigationIcon = {
            IconButton(onClick = onClearSelection) {
                Icon(
                    imageVector = Icons.Default.Close,
                    contentDescription = "Bỏ lựa chọn"
                )
            }
        },
        actions = {
            IconButton(
                onClick = onRequestDelete,
                enabled = selectedCount > 0
            ) {
                Icon(
                    imageVector = Icons.Default.Delete,
                    contentDescription = "Xóa ghi chú đã chọn"
                )
            }
        }
    )
}
```

Nút xóa trên thanh này áp dụng cho **tất cả ID hiện đang chọn**. Giao diện không tự quyết định cách xóa dữ liệu ở Room; nó chỉ phát yêu cầu để ViewModel/repository xử lý.

**Lưu ý thao tác phá hủy:** Nếu dữ liệu bị xóa vĩnh viễn, nên xác nhận trước. Nếu ứng dụng có cơ chế Undo đảm bảo khôi phục được, có thể dùng Snackbar Undo với chính sách rõ ràng. Tùy mức độ rủi ro mà chọn cách phù hợp; không nên xóa ngay chỉ vì icon nằm trong app bar.

## 7. Ví dụ xuyên suốt: màn hình danh sách có hai thanh công cụ

Đoạn sau kết hợp `Scaffold`, app bar bình thường, app bar theo ngữ cảnh, FAB, danh sách và hộp thoại xác nhận xóa. Màn hình là **stateless**: nhận dữ liệu và callback từ bên ngoài, để dễ dùng trong Preview, Compose UI test và ViewModel.

### 7.1. API màn hình

```kotlin
@Composable
fun NotesScreenContent(
    state: NotesUiState,
    onCreateNote: () -> Unit,
    onOpenNote: (Long) -> Unit,
    onToggleSelected: (Long) -> Unit,
    onClearSelection: () -> Unit,
    onDeleteSelected: () -> Unit,
    onSync: () -> Unit,
    onSettings: () -> Unit,
    modifier: Modifier = Modifier
)
```

Đây chỉ là chữ ký để xác định trách nhiệm. `onDeleteSelected` chưa được gọi khi nhấn icon xóa: người dùng sẽ xác nhận qua hộp thoại trước.

### 7.2. Triển khai màn hình

```kotlin
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Checkbox
import androidx.compose.material3.ListItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier

@OptIn(ExperimentalFoundationApi::class, ExperimentalMaterial3Api::class)
@Composable
fun NotesScreenContent(
    state: NotesUiState,
    onCreateNote: () -> Unit,
    onOpenNote: (Long) -> Unit,
    onToggleSelected: (Long) -> Unit,
    onClearSelection: () -> Unit,
    onDeleteSelected: () -> Unit,
    onSync: () -> Unit,
    onSettings: () -> Unit,
    modifier: Modifier = Modifier
) {
    var confirmDeletion by rememberSaveable {
        mutableStateOf(false)
    }

    val selectionMode = state.isSelectionMode

    Scaffold(
        modifier = modifier,
        topBar = {
            if (selectionMode) {
                SelectionTopBar(
                    selectedCount = state.selectedIds.size,
                    onClearSelection = onClearSelection,
                    onRequestDelete = {
                        confirmDeletion = true
                    }
                )
            } else {
                NotesTopBar(
                    isSyncing = state.isSyncing,
                    onSync = onSync,
                    onSettings = onSettings
                )
            }
        },
        floatingActionButton = {
            if (!selectionMode) {
                AddNoteFab(onCreateNote = onCreateNote)
            }
        }
    ) { innerPadding ->
        if (state.notes.isEmpty()) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(innerPadding)
            ) {
                Text("Chưa có ghi chú")
            }
        } else {
            LazyColumn(
                contentPadding = innerPadding
            ) {
                items(state.notes, key = { it.id }) { note ->
                    val isSelected = note.id in state.selectedIds

                    ListItem(
                        headlineContent = { Text(note.title) },
                        modifier = Modifier.combinedClickable(
                            onClick = {
                                if (selectionMode) {
                                    onToggleSelected(note.id)
                                } else {
                                    onOpenNote(note.id)
                                }
                            },
                            onLongClick = {
                                onToggleSelected(note.id)
                            }
                        ),
                        trailingContent = {
                            if (selectionMode) {
                                Checkbox(
                                    checked = isSelected,
                                    onCheckedChange = {
                                        onToggleSelected(note.id)
                                    }
                                )
                            }
                        }
                    )
                }
            }
        }
    }

    if (confirmDeletion) {
        AlertDialog(
            onDismissRequest = { confirmDeletion = false },
            title = { Text("Xóa ghi chú?") },
            text = {
                Text(
                    "Bạn đang chọn " +
                        state.selectedIds.size +
                        " ghi chú. Hãy xác nhận trước khi xóa."
                )
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        confirmDeletion = false
                        onDeleteSelected()
                    },
                    enabled = state.selectedIds.isNotEmpty()
                ) {
                    Text("Xóa")
                }
            },
            dismissButton = {
                TextButton(
                    onClick = { confirmDeletion = false }
                ) {
                    Text("Hủy")
                }
            }
        )
    }
}
```

**Cách đọc đoạn mã:**

1. `state.isSelectionMode` xác định thanh công cụ nào đang xuất hiện.
2. Khi **không có lựa chọn**, app bar hiển thị tiêu đề/đồng bộ/menu; FAB cho tạo ghi chú.
3. Khi **đang chọn**, app bar chuyển sang số mục đã chọn và thao tác xóa; FAB biến mất.
4. Nhấn thông thường vào item khi chưa chọn thì mở chi tiết; nhấn giữ bắt đầu chọn. Khi đã chọn, nhấn item sẽ bật/tắt lựa chọn.
5. `LazyColumn` sử dụng `key = { it.id }` để Compose nhận diện item ổn định khi danh sách đổi.
6. Nút “Xóa” mở `AlertDialog`; chỉ sau xác nhận mới gọi callback `onDeleteSelected`.
7. `confirmDeletion` là state trình bày cục bộ. Dữ liệu thật và tập ID được chọn do caller/ViewModel sở hữu.

Ví dụ ưu tiên giải thích bố cục và luồng sự kiện. Khi hoàn thiện sản phẩm, cần kiểm tra hành vi touch và accessibility của hàng chứa cả `combinedClickable` và `Checkbox` (hai vùng tương tác có thể được công cụ trợ năng nhận diện riêng). Tùy yêu cầu, có thể đổi sang một vùng chọn có semantics rõ ràng và kiểm thử bằng TalkBack; không mặc định nhấn giữ là đường duy nhất để vào chế độ chọn.

### 7.3. Nếu chọn mục nhưng dữ liệu cập nhật từ Room

Giả sử người dùng chọn ID `42L`, rồi WorkManager đồng bộ khiến ghi chú đó bị xóa từ nguồn dữ liệu. ViewModel nên lọc lại `selectedIds` theo các ID còn tồn tại hoặc xử lý giao dịch xóa không tồn tại một cách an toàn. Thanh công cụ không được hiển thị lựa chọn ma.

Đó là lý do nên lưu các ID và để tầng quản lý state chịu trách nhiệm về **tính nhất quán**, thay vì tự giữ bản sao các `NoteRowUi` trong thanh công cụ.

## 8. Thanh công cụ cho biểu mẫu: hành động Lưu có điều kiện

Trong màn hình tạo/chỉnh sửa ghi chú, thao tác chính chuyển thành **Lưu**. Nó chỉ được phép thực hiện khi biểu mẫu hợp lệ và chưa có thao tác lưu đang chạy.

### 8.1. State biểu mẫu và điều kiện cho phép lưu

```kotlin
data class EditNoteUiState(
    val title: String = "",
    val body: String = "",
    val isSaving: Boolean = false,
    val titleError: String? = null
) {
    val canSave: Boolean
        get() = title.isNotBlank() &&
            titleError == null &&
            !isSaving
}
```

`canSave` là giá trị dẫn xuất từ state, không nên lưu trong một biến mutable độc lập rồi cố cập nhật song song. Một ứng dụng phức tạp có thể thêm kiểm tra độ dài, tính hợp lệ của nội dung hoặc quyền sửa; điều kiện sẽ được quyết định ở tầng sở hữu form state.

### 8.2. Top app bar có Save

```kotlin
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun EditNoteTopBar(
    canSave: Boolean,
    onNavigateUp: () -> Unit,
    onSave: () -> Unit
) {
    TopAppBar(
        title = { Text("Chỉnh sửa ghi chú") },
        navigationIcon = {
            IconButton(onClick = onNavigateUp) {
                Icon(
                    imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                    contentDescription = "Quay lại"
                )
            }
        },
        actions = {
            TextButton(
                onClick = onSave,
                enabled = canSave
            ) {
                Text("Lưu")
            }
        }
    )
}
```

`Icons.AutoMirrored.Filled.ArrowBack` hỗ trợ hướng hiển thị phù hợp với bố cục từ phải sang trái khi cần. API và import Material Icons cần phụ thuộc tương ứng.

Khi có nội dung chưa lưu, nút quay lại có thể cần xác nhận bỏ thay đổi hoặc cơ chế tự lưu bản nháp. `onNavigateUp` do route/navigation layer cung cấp, vì component top bar không tự quyết định có được bỏ bản nháp hay không.

### 8.3. Màn hình EditNote nhận state và callback

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.OutlinedTextField

@Composable
fun EditNoteScreenContent(
    state: EditNoteUiState,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSave: () -> Unit,
    onNavigateUp: () -> Unit
) {
    Scaffold(
        topBar = {
            EditNoteTopBar(
                canSave = state.canSave,
                onNavigateUp = onNavigateUp,
                onSave = onSave
            )
        }
    ) { innerPadding ->
        Column(Modifier.padding(innerPadding)) {
            if (state.isSaving) {
                LinearProgressIndicator(
                    modifier = Modifier.fillMaxWidth()
                )
            }

            OutlinedTextField(
                value = state.title,
                onValueChange = onTitleChange,
                label = { Text("Tiêu đề") },
                isError = state.titleError != null,
                supportingText = {
                    state.titleError?.let { error ->
                        Text(error)
                    }
                },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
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
}
```

Cần import các API Compose và Material 3 được dùng. Khi bàn phím mở, nên kiểm tra bố cục với IME insets, kích thước màn hình nhỏ và khả năng cuộn tới trường đang focus. Có thể thêm `verticalScroll(rememberScrollState())` hoặc bố cục thích hợp nếu biểu mẫu dài.

**Khi người dùng nhấn Lưu liên tục**, UI disabled trong lúc `isSaving = true` là một lớp bảo vệ; ViewModel/repository cũng phải ngăn gửi thao tác không hợp lệ hoặc trùng lặp. Không chỉ dựa vào trạng thái enabled của nút để đảm bảo tính đúng đắn của dữ liệu.

## 9. Kết nối UI state với ViewModel, Flow và Room

Đến đây, `NotesScreenContent` và `EditNoteScreenContent` đều chỉ nhận dữ liệu + callback. Tầng sở hữu màn hình cần cung cấp state và xử lý hành vi.

### 9.1. Mẫu repository cho dữ liệu ghi chú

```kotlin
import kotlinx.coroutines.flow.Flow

data class Note(
    val id: Long,
    val title: String
)

interface NotesRepository {
    fun observeNotes(): Flow<List<Note>>
    suspend fun deleteNotes(ids: Set<Long>)
}
```

Trong ứng dụng thật, `NotesRepository` có thể được triển khai bằng Room DAO để hỗ trợ offline-first. Phương thức `deleteNotes` cần xử lý đúng transaction hoặc điều kiện nghiệp vụ, tùy yêu cầu xóa nhiều bản ghi.

### 9.2. ViewModel sở hữu lựa chọn

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NotesViewModel(
    private val repository: NotesRepository,
    syncStatus: Flow<Boolean>
) : ViewModel() {

    private val selectedIds = MutableStateFlow<Set<Long>>(emptySet())

    val uiState: StateFlow<NotesUiState> =
        combine(
            repository.observeNotes(),
            selectedIds,
            syncStatus
        ) { notes, selection, syncing ->
            val existing = notes.mapTo(mutableSetOf()) { it.id }

            NotesUiState(
                notes = notes.map { NoteRowUi(it.id, it.title) },
                selectedIds = selection.intersect(existing),
                isSyncing = syncing
            )
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = NotesUiState()
        )

    fun toggleSelection(id: Long) {
        selectedIds.update { current ->
            if (id in current) current - id else current + id
        }
    }

    fun clearSelection() {
        selectedIds.value = emptySet()
    }

    fun deleteSelected() {
        val ids = selectedIds.value
        if (ids.isEmpty()) return

        viewModelScope.launch {
            repository.deleteNotes(ids)
            selectedIds.value = emptySet()
        }
    }
}
```

Giải thích:

- `repository.observeNotes()` có thể là Flow từ Room.
- `selectedIds` giữ ID được chọn, không giữ bản sao đối tượng lớn.
- `syncStatus` là Flow báo trạng thái đồng bộ, có thể do repository/adapter WorkManager cung cấp.
- `combine` xây `NotesUiState` khi dữ liệu, lựa chọn hoặc đồng bộ thay đổi.
- `selection.intersect(existing)` tránh hiển thị ID không còn trong danh sách mới; với sản phẩm thật cần xử lý thêm các quy tắc chọn khi phân trang/lọc.
- `stateIn` cung cấp trạng thái cho Compose theo vòng đời ViewModel.

Ví dụ tập trung vào luồng dữ liệu. Phần xử lý lỗi, loading và kết quả xóa cần bổ sung trong ứng dụng thật. Trong trường hợp xóa thất bại, không nên thông báo “đã xóa” hoặc xóa lựa chọn trước khi biết kết quả; hãy đưa lỗi lên UI và cho người dùng thử lại nếu phù hợp.

### 9.3. Route kết nối ViewModel và navigation

```kotlin
@Composable
fun NotesRoute(
    viewModel: NotesViewModel,
    onCreateNote: () -> Unit,
    onOpenNote: (Long) -> Unit,
    onSync: () -> Unit,
    onSettings: () -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesScreenContent(
        state = state,
        onCreateNote = onCreateNote,
        onOpenNote = onOpenNote,
        onToggleSelected = viewModel::toggleSelection,
        onClearSelection = viewModel::clearSelection,
        onDeleteSelected = viewModel::deleteSelected,
        onSync = onSync,
        onSettings = onSettings
    )
}
```

`collectAsStateWithLifecycle` cần thư viện Lifecycle Compose tương ứng. Trong ứng dụng thật, ViewModel được tạo bởi factory hoặc dependency injection theo đúng scope. Những callback điều hướng và đồng bộ được route/caller cung cấp; composable không tự tạo `NavController` hay `WorkManager`.

### 9.4. WorkManager nằm sau callback đồng bộ

Một callback `onSync` có thể gọi ViewModel/scheduler đã được inject để enqueue một công việc WorkManager. Với yêu cầu offline-first:

1. Người dùng bấm “Đồng bộ”.
2. UI phát `onSync()`.
3. ViewModel hoặc use case gửi yêu cầu tới scheduler.
4. WorkManager thực thi công việc theo điều kiện mạng và chính sách retry.
5. Worker cập nhật Room/repository; `Flow` phát dữ liệu mới.
6. ViewModel phát trạng thái mới; app bar có thể đổi thành “Đang đồng bộ” khi nguồn trạng thái xác nhận.

```mermaid
flowchart TD
    A[TopAppBar: nhấn Đồng bộ] --> B[Callback onSync]
    B --> C[ViewModel / SyncScheduler]
    C --> D[WorkManager]
    D --> E[Repository và Room]
    E --> F[Flow và StateFlow]
    F --> G[Compose: cập nhật toolbar và danh sách]
```

**Không gọi `WorkManager.enqueue(...)` ngay trong phần thân Composable**, vì recomposition có thể xảy ra nhiều lần. Việc gửi tác vụ nên nằm trong callback do người dùng thực sự kích hoạt hoặc logic được quản lý đúng vòng đời.

Để tránh enqueue trùng, scheduler nên dùng chính sách unique work hoặc kiểm soát công việc theo nghiệp vụ. Trạng thái “Đang đồng bộ” phải được lấy từ nguồn có ý nghĩa thật; không giữ một cờ tạm trong app bar rồi mặc định công việc đã hoàn thành.

## 10. Hành động chính theo ngữ cảnh với biểu mẫu dài

Trong một số biểu mẫu, nút “Lưu” trên app bar có thể không dễ nhận ra bằng nút cố định ở cuối màn hình. Cách chọn tùy nhiệm vụ:

- **Top app bar Save** phù hợp với màn hình chỉnh sửa quen thuộc, nơi lưu là một trong số ít hành động.
- **Button ở cuối form** phù hợp với luồng có nhiều trường và thao tác “Tiếp tục” hoặc “Gửi” mang ý nghĩa hoàn tất bước.
- **Bottom app bar** có thể hữu ích khi sản phẩm cần một vùng hành động ở đáy, nhưng phải kiểm tra với bàn phím và navigation bar.
- **FAB** thường không phải lựa chọn ưu tiên để “Lưu biểu mẫu” nếu thiếu nhãn, nếu form có lỗi hoặc có nhiều hành động liên quan.

Tránh cùng lúc đặt ba nút “Lưu” tương đương ở app bar, FAB và cuối biểu mẫu. Nếu cần nút sticky để cải thiện khả năng tiếp cận, cân nhắc điều chỉnh bố cục tổng thể và giữ thứ bậc rõ ràng.

### 10.1. Disabled không thay thế thông báo lỗi

Một nút Save bị disabled mà không giải thích có thể khiến người dùng bối rối. Dùng `isError`, `supportingText` hoặc nội dung trợ giúp gần trường nhập để giải thích cần sửa gì.

```kotlin
OutlinedTextField(
    value = state.title,
    onValueChange = onTitleChange,
    label = { Text("Tiêu đề") },
    isError = state.titleError != null,
    supportingText = {
        state.titleError?.let { Text(it) }
    }
)
```

Không nên hiển thị lỗi ngay khi người dùng chưa có cơ hội nhập nếu sản phẩm không yêu cầu; xác định rõ thời điểm validate (khi rời trường, khi bấm lưu hoặc sau tương tác). State hiện tại phải phân biệt `isSaving`, `isValid` và lỗi nghiệp vụ từ server/database.

### 10.2. Bảo vệ hành động khi đang chạy

Sau khi nhấn “Lưu”, một số hành vi cần được phối hợp:

- Ngăn gửi yêu cầu trùng.
- Cung cấp tín hiệu đang xử lý, ví dụ `LinearProgressIndicator`.
- Duy trì nội dung form cho tới khi xác nhận lưu thành công hoặc có chính sách autosave.
- Nếu thất bại, giữ nội dung và hiển thị lỗi để thử lại.
- Nếu mất mạng, phân biệt **đã lưu cục bộ** với **đã đồng bộ lên máy chủ**.

Trong ứng dụng dùng Room và WorkManager, câu “Đã lưu” có thể chỉ có nghĩa dữ liệu đã được ghi vào Room. Nếu chưa gửi lên máy chủ, giao diện cần thể hiện rõ “Đã lưu trên thiết bị, chờ đồng bộ” nếu đó là thông tin người dùng cần biết.

## 11. Accessibility và khả năng sử dụng

Thanh công cụ chứa nhiều icon nhỏ, nên khả năng nhận biết và truy cập đặc biệt quan trọng.

| Điểm cần kiểm tra | Cách xử lý |
| --- | --- |
| Nút chỉ có icon | Cung cấp `contentDescription` mô tả hành động, ví dụ “Tạo ghi chú”, “Xóa ghi chú đã chọn”. |
| Nút disabled | Có thể hiện lý do không khả dụng qua thông báo phụ trợ hoặc trạng thái form. |
| Nhiều ghi chú được chọn | Tiêu đề biểu đạt rõ số lượng, vùng tương tác có semantics được kiểm tra. |
| Chỉ vào lựa chọn bằng nhấn giữ | Cung cấp cách chọn thay thế dễ khám phá, phù hợp TalkBack và thao tác bằng bàn phím. |
| Nội dung dài hoặc font lớn | Cho phép text co giãn, tránh cắt nhãn hành động quan trọng. |
| Trên màn hình nhỏ | Đưa thao tác ít thường dùng vào overflow thay vì ép nhiều icon lên app bar. |
| Giao diện dùng ngôn ngữ khác | Dùng `stringResource(...)` và kiểm tra độ dài bản dịch. |
| Màu thể hiện trạng thái | Không dùng màu là tín hiệu duy nhất; bổ sung văn bản/icon/semantics. |
| Chế độ tương phản và dark theme | Dùng màu vai trò từ `MaterialTheme.colorScheme` khi phù hợp. |
| Thiết bị tablet/foldable | Đánh giá navigation và vị trí hành động theo không gian có sẵn. |

### 11.1. Chuỗi giao diện nên đặt trong tài nguyên

Ví dụ:

```xml
<resources>
    <string name="notes_title">Ghi chú</string>
    <string name="add_note">Tạo ghi chú</string>
    <string name="delete_selected">Xóa ghi chú đã chọn</string>
    <string name="save_note">Lưu</string>
</resources>
```

Trong Compose:

```kotlin
Icon(
    imageVector = Icons.Default.Add,
    contentDescription = stringResource(R.string.add_note)
)
```

Điều này hỗ trợ đa ngôn ngữ và tránh hardcode chuỗi trong nhiều component. Nếu icon thuần trang trí nằm cạnh văn bản đã mô tả đầy đủ cùng thao tác, có thể dùng `contentDescription = null` để tránh lặp thông báo trợ năng; nhưng với nút chỉ có icon, phải có tên hành động rõ nghĩa.

### 11.2. Đừng chỉ kiểm tra bằng mắt

Dùng TalkBack, phóng to font, điều hướng bàn phím và test trên thiết bị có màn hình hẹp. Một app bar nhìn cân đối ở bản Preview mặc định có thể khó sử dụng với font lớn hoặc bản dịch dài.

## 12. Kiểm thử thanh công cụ và hành động chính

Với thành phần stateless, kiểm thử UI có thể cung cấp dữ liệu giả và callback thay vì khởi tạo Room/WorkManager thật. Đây là lợi ích rõ ràng của việc tách `NotesScreenContent` khỏi `NotesViewModel`.

### 12.1. Kiểm tra FAB ở chế độ bình thường

Ví dụ Compose UI test:

```kotlin
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class NotesScreenTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun normalModeShowsCreateAction() {
        var createClicks = 0

        rule.setContent {
            MaterialTheme {
                NotesScreenContent(
                    state = NotesUiState(
                        notes = listOf(
                            NoteRowUi(1L, "Ghi chú A")
                        )
                    ),
                    onCreateNote = { createClicks++ },
                    onOpenNote = {},
                    onToggleSelected = {},
                    onClearSelection = {},
                    onDeleteSelected = {},
                    onSync = {},
                    onSettings = {}
                )
            }
        }

        rule.onNodeWithContentDescription(
            "Tạo ghi chú"
        ).assertExists().performClick()

        assertEquals(1, createClicks)
    }
}
```

Test giả định có Material3, các import Compose UI test, `MaterialTheme` và cấu hình `androidTest` tương ứng. Có thể test bằng `testTag` hoặc semantics phù hợp nếu dự án sử dụng nhiều biểu tượng giống nhau.

### 12.2. Kiểm tra thay đổi khi chọn mục

```kotlin
@Test
fun selectionModeReplacesCreateAction() {
    rule.setContent {
        MaterialTheme {
            NotesScreenContent(
                state = NotesUiState(
                    notes = listOf(
                        NoteRowUi(1L, "Ghi chú A"),
                        NoteRowUi(2L, "Ghi chú B")
                    ),
                    selectedIds = setOf(1L, 2L)
                ),
                onCreateNote = {},
                onOpenNote = {},
                onToggleSelected = {},
                onClearSelection = {},
                onDeleteSelected = {},
                onSync = {},
                onSettings = {}
            )
        }
    }

    rule.onNodeWithText("Đã chọn: 2").assertExists()

    rule.onNodeWithContentDescription(
        "Xóa ghi chú đã chọn"
    ).assertExists()

    rule.onNodeWithContentDescription(
        "Tạo ghi chú"
    ).assertDoesNotExist()
}
```

Đoạn test này thuộc cùng `NotesScreenTest` với `rule`; cần thêm import `onNodeWithText` và `assertDoesNotExist`. Khi nhấn icon xóa, kiểm tra hộp thoại hiện ra rồi chỉ sau xác nhận callback xóa mới được gọi.

### 12.3. Kiểm tra hành động Save theo trạng thái form

```kotlin
@Test
fun saveIsDisabledWhenTitleIsBlank() {
    rule.setContent {
        MaterialTheme {
            EditNoteScreenContent(
                state = EditNoteUiState(title = ""),
                onTitleChange = {},
                onBodyChange = {},
                onSave = {},
                onNavigateUp = {}
            )
        }
    }

    rule.onNodeWithText("Lưu").assertIsNotEnabled()
}
```

Cần import `assertIsNotEnabled`; ở những layout có nhiều node “Lưu”, nên dùng semantics hoặc tag để định vị đúng nút.

Các kiểm thử quan trọng khác:

1. Nhấn “Đồng bộ” thực sự gọi callback, và disabled khi `isSyncing = true`.
2. Thay đổi số mục chọn cập nhật tiêu đề và trạng thái xóa.
3. Xác nhận xóa chỉ phát callback **sau khi** nhấn nút trong AlertDialog.
4. Bỏ chọn hết trả về app bar bình thường và hiển thị FAB.
5. Biểu mẫu hợp lệ cho phép lưu; khi `isSaving`, nút không gọi lại.
6. Xem trên thiết bị thật/emulator ở kích thước nhỏ, dark theme, cỡ chữ lớn và với TalkBack.

Kiểm thử UI của toolbar không chứng minh Room đã ghi/xóa thành công hay WorkManager đã đồng bộ đúng. Những hành vi đó cần unit/integration test ở tầng dữ liệu và thử nghiệm môi trường phù hợp.

## 13. Bài thực hành: thiết kế toolbar cho ứng dụng việc cần làm

Bạn đang xây ứng dụng việc cần làm bằng Kotlin/Jetpack Compose, dữ liệu lưu trong Room và đồng bộ nền qua WorkManager. Hệ thống có ba ngữ cảnh:

| Ngữ cảnh | Trạng thái đầu vào | Yêu cầu |
| --- | --- | --- |
| Danh sách việc | Không chọn mục, có 8 công việc | App bar “Công việc”, FAB “Thêm công việc”, menu “Sắp xếp”. |
| Chọn nhiều việc | Chọn ID `11L` và `12L` | Toolbar “Đã chọn: 2”, hành động “Hoàn thành” và “Bỏ chọn”; ẩn FAB. |
| Biên tập | Tiêu đề trống, chưa lưu | App bar “Chỉnh sửa”, Save disabled; khi nhập tiêu đề hợp lệ thì Save enabled. |

**Nhiệm vụ:**

1. Định nghĩa `TaskUiState` chứa danh sách công việc và tập ID đang chọn.
2. Tạo hai thanh công cụ tương ứng danh sách bình thường và chế độ lựa chọn.
3. Đảm bảo hành động “Thêm công việc” chỉ hiện khi chưa chọn item.
4. Tạo `EditTaskUiState` với `canSave` suy ra từ tiêu đề và trạng thái đang lưu.
5. Viết callback `onCreateTask`, `onCompleteSelected`, `onClearSelection`, `onSaveTask` để gửi sự kiện lên caller; không gọi Room/WorkManager từ thân Composable.
6. Kiểm tra UI khi chọn hai mục, sau đó bỏ chọn hết và quay lại trạng thái thường.
7. Đề xuất vị trí đặt hành động “Đồng bộ ngay” nếu tính năng này không phải thao tác thường dùng.
8. Nêu ít nhất hai vấn đề accessibility cần kiểm tra với app bar có các icon thao tác.

### Tự đối chiếu

<details>
<summary>Gợi ý lời giải và các quyết định quan trọng</summary>

Một mô hình state tối giản:

```kotlin
data class TaskRowUi(
    val id: Long,
    val title: String
)

data class TaskUiState(
    val tasks: List<TaskRowUi> = emptyList(),
    val selectedIds: Set<Long> = emptySet()
) {
    val isSelecting: Boolean
        get() = selectedIds.isNotEmpty()
}

data class EditTaskUiState(
    val title: String = "",
    val isSaving: Boolean = false
) {
    val canSave: Boolean
        get() = title.isNotBlank() && !isSaving
}
```

Trong `Scaffold`:

```kotlin
topBar = {
    if (state.isSelecting) {
        // Thanh theo ngữ cảnh: "Đã chọn: " + selectedIds.size
        // và nút Hoàn thành, Bỏ chọn.
    } else {
        // Thanh bình thường: Công việc, Sắp xếp.
    }
},
floatingActionButton = {
    if (!state.isSelecting) {
        FloatingActionButton(onClick = onCreateTask) {
            Text("+")
        }
    }
}
```

Màn hình chỉnh sửa có nút Save với `enabled = editState.canSave`. Nếu “Đồng bộ ngay” ít được dùng, đưa vào overflow menu; khi người dùng kích hoạt, callback chuyển tới ViewModel/scheduler WorkManager. Khi hành động “Hoàn thành” thay đổi nhiều bản ghi, ViewModel/repository nên xử lý nhất quán và báo lỗi nếu giao dịch không thành công.

**Accessibility:** mọi icon button có nhãn `contentDescription` rõ nghĩa; cung cấp cách chọn không phụ thuộc duy nhất vào long press; kiểm tra focus, cỡ chữ lớn và TalkBack.

</details>

## 14. Các lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Luôn hiện FAB dù đã chọn nhiều mục | Phân tán chú ý, dễ bấm nhầm. | Ẩn FAB trong selection mode; hiển thị hành động theo lựa chọn. |
| Đặt tất cả thao tác vào app bar | Icon quá dày, khó dùng trên thiết bị nhỏ. | Ưu tiên vài hành động thường dùng, phần còn lại đưa vào overflow. |
| Dùng một icon không có nhãn | Người dùng TalkBack không hiểu nút. | Bổ sung `contentDescription` và semantics. |
| Xóa dữ liệu ngay khi nhấn icon | Dễ gây mất dữ liệu ngoài ý muốn. | Xác nhận xóa hoặc thiết kế Undo phù hợp. |
| Gọi WorkManager trực tiếp trong composition | Có nguy cơ lên lịch nhiều lần khi recompose. | Gọi qua event callback/ViewModel/scheduler. |
| Không cập nhật toolbar khi dữ liệu Room đổi | Số mục chọn không còn đúng với danh sách. | ViewModel đối chiếu ID và phát `UiState` mới. |
| Chỉ disable Save mà không báo lỗi | Người dùng không biết cần sửa trường nào. | Hiển thị validation ở trường biểu mẫu. |
| Cho Composable chung sở hữu DAO/NavController | Khó tái sử dụng và kiểm thử. | Truyền dữ liệu thuần và callback từ route. |
| Không dùng `innerPadding` của Scaffold | Nội dung có thể bị che. | Áp dụng padding lên nội dung hoặc LazyColumn. |
| Chỉ biểu diễn trạng thái bằng màu | Thiếu thông tin cho người dùng trợ năng. | Kết hợp văn bản, icon và semantics. |
| Nút Save enabled khi đang xử lý | Có thể gửi yêu cầu lặp. | Đồng bộ `isSaving` và bảo vệ ở tầng nghiệp vụ. |

## 15. Checklist trước khi hoàn thiện màn hình

- [ ] App bar có tiêu đề đúng và biểu tượng điều hướng có ý nghĩa.
- [ ] Đã xác định rõ hành động **chính** cho từng trạng thái màn hình.
- [ ] Overflow chứa những thao tác ít quan trọng nhưng vẫn cần truy cập được.
- [ ] FAB xuất hiện khi phù hợp và biến mất khi ngữ cảnh lựa chọn thay đổi.
- [ ] Contextual top app bar hiển thị số mục chọn và thao tác đúng tập mục.
- [ ] Thao tác phá hủy có cơ chế xác nhận/Undo phù hợp.
- [ ] Save/Submit disabled khi form chưa hợp lệ hoặc đang xử lý.
- [ ] Lỗi form và tiến trình được thể hiện rõ.
- [ ] Component nhận UiState/callback, không tự truy cập DAO hoặc lên lịch WorkManager.
- [ ] State được cập nhật qua ViewModel và Flow khi Room thay đổi.
- [ ] Đã áp dụng `innerPadding` đúng với Scaffold và kiểm tra window insets.
- [ ] Icon-only button có nhãn accessibility; UI dùng chuỗi có thể dịch.
- [ ] Đã thử trạng thái rỗng, loading, lỗi, nhiều mục chọn và mất mạng.
- [ ] Đã thử trên màn hình nhỏ, font lớn và môi trường dùng TalkBack.
- [ ] Đã kiểm thử sự kiện nút cùng hành vi ở tầng dữ liệu theo phạm vi phù hợp.

## 16. Tài liệu chính thức tham khảo

- [Material 3 — Top app bars trong Jetpack Compose](https://developer.android.com/develop/ui/compose/components/app-bars): kiểu top app bar, actions và ví dụ API.
- [Material 3 — Scaffold](https://developer.android.com/develop/ui/compose/components/scaffold): slot, bố cục và insets.
- [Material 3 — Floating action button](https://developer.android.com/develop/ui/compose/components/fab): FAB, extended FAB và trường hợp sử dụng.
- [Material 3 — Buttons](https://developer.android.com/develop/ui/compose/components/button): các loại nút và thứ bậc hành động.
- [Material 3 — Text fields](https://developer.android.com/develop/ui/compose/text/user-input): nhập liệu và quản lý trạng thái biểu mẫu.
- [State hoisting trong Compose](https://developer.android.com/develop/ui/compose/state-hoisting): state và callback cho UI tái sử dụng.
- [Accessibility trong Compose](https://developer.android.com/develop/ui/compose/accessibility): semantics, mô tả và khả năng truy cập.
- [Compose UI testing](https://developer.android.com/develop/ui/compose/testing): kiểm thử hiển thị và tương tác.
- [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền bền vững và chính sách lập lịch.

**Ghi nhớ:** Một màn hình Material 3 nên trình bày **đúng hành động cho đúng ngữ cảnh**: danh sách có thể dùng FAB tạo mới, chế độ lựa chọn dùng thanh công cụ theo ngữ cảnh, còn biểu mẫu có nút Lưu phụ thuộc tính hợp lệ của dữ liệu. Trong Compose, hãy để `Scaffold` tổ chức các vị trí UI, để ViewModel/Flow cung cấp trạng thái, và dùng callback để chuyển yêu cầu tới Room/repository hoặc WorkManager ở đúng tầng.
