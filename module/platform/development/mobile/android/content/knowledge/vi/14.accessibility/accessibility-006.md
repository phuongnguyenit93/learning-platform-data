# Điều khiển sổ tay bằng bàn phím và thiết bị hỗ trợ

Một ứng dụng sổ tay Android không chỉ được sử dụng bằng thao tác chạm trên màn hình. Người dùng có thể kết nối **bàn phím vật lý**, dùng **D-pad/thiết bị điều khiển**, bật **TalkBack** để nghe giao diện, thao tác bằng **Switch Access**, hoặc dùng công cụ điều khiển bằng giọng nói. Một sổ tay có giao diện đẹp nhưng không thể đi tới nút **Lưu ghi chú** bằng phím Tab, không thông báo ghi chú đang được chọn hoặc làm mất vị trí focus sau khi chuyển màn hình sẽ gây khó khăn thực sự.

Bài này thuộc chương **Khả năng tiếp cận** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức ViewModel/luồng dữ liệu, lưu bằng Room, hỗ trợ ngoại tuyến, xử lý WorkManager và kiểm thử trên thiết bị. Nội dung tập trung vào cách thiết kế một **sổ tay có danh sách – chi tiết – trình soạn thảo** để điều khiển được bằng nhiều phương thức nhập, đồng thời phân biệt rõ **kiểm tra bố cục**, **điều hướng focus** và **trợ năng thật trên thiết bị**.

Mục đích không phải “gắn contentDescription vào mọi thứ”, mà là để người dùng **tìm được thành phần, hiểu trạng thái, thực hiện thao tác và nhận phản hồi** dù không dùng cách chạm trực tiếp thông thường.

## 1. Kết quả học tập

Hoàn thành bài, bạn có thể:

1. Phân biệt **keyboard focus** (đích nhận phím) và **accessibility focus** (đích mà dịch vụ hỗ trợ đang đọc/tương tác).
2. Mô tả đường thao tác sổ tay bằng Tab, Shift+Tab, Enter/Space, phím mũi tên, nút Back, bàn phím ảo và thiết bị hỗ trợ.
3. Xây các thành phần Compose Material 3 có semantics và hành động rõ ràng, không ẩn chức năng thiết yếu sau cử chỉ vuốt.
4. Đặt nhãn cho ô nhập tiêu đề/nội dung, thông báo lỗi, trạng thái đang lưu và ghi chú đang được chọn.
5. Xử lý việc chuyển giữa danh sách và chi tiết, hoặc giữa bố cục một ngăn/hai ngăn, mà không vô tình mất lựa chọn hoặc làm rối focus.
6. Thêm phím tắt tùy chọn như **Ctrl+S** để lưu mà không chặn các phím nhập liệu mặc định.
7. Sử dụng `FocusRequester`, `Modifier.focusable`, `Modifier.semantics` và các API keyboard event đúng mục đích.
8. Lập kế hoạch kiểm thử với bàn phím vật lý, TalkBack, Switch Access, font lớn, màn hình hẹp và ứng dụng chạy offline.

**Điều kiện:** Đã có dự án Kotlin/Jetpack Compose với Material 3; biết `@Composable`, `Modifier`, `LazyColumn`, ViewModel và xử lý state. Ví dụ giao diện dùng dữ liệu mẫu để dễ Preview; repository/Room được trình bày trong phần tích hợp.

## 2. “Điều khiển được” có nghĩa là gì?

Giả sử giao diện sổ tay gồm:

- Danh sách ghi chú: “Kế hoạch học Compose”, “Họp nhóm”, “Kiểm thử”.
- Màn hình chi tiết có hai trường **Tiêu đề** và **Nội dung**.
- Nút **Quay lại danh sách**, **Ghim ghi chú**, **Lưu ghi chú**.
- Thông báo trạng thái **Đang lưu**, **Đã lưu trên thiết bị**, **Lưu thất bại**.

Để sử dụng được bằng bàn phím và công nghệ hỗ trợ, mỗi nhiệm vụ phải có đường thực hiện rõ ràng.

| Nhiệm vụ | Bàn phím vật lý | TalkBack/Switch Access/Voice Access | Điều cần bảo đảm |
| --- | --- | --- | --- |
| Tìm ghi chú cần mở | Tab/Shift+Tab hoặc điều hướng phần tử theo hệ thống; có thể dùng D-pad phù hợp. | Duyệt các phần tử có tên, chọn hành động mở. | Mỗi mục có tên và tác vụ có thể kích hoạt. |
| Mở một ghi chú | Enter hoặc Space trên thành phần tương tác khi được hỗ trợ. | Kích hoạt hành động của mục đã chọn. | Hành động có semantics chuẩn, không cần double tap tùy biến. |
| Biết ghi chú nào đang chọn | Quan sát trạng thái được chọn bằng hình ảnh dễ nhận biết. | Nghe trạng thái “được chọn”/“đang mở” nếu được cung cấp. | Không chỉ đổi màu nền. |
| Sửa tiêu đề/nội dung | Di chuyển tới ô nhập, gõ, chọn văn bản, sử dụng IME. | Dịch vụ hỗ trợ nhận ra đây là trường có thể chỉnh sửa và có nhãn. | Text field có label, focus và nội dung hiện hành. |
| Lưu | Tab tới nút Lưu, Enter/Space; có thể dùng Ctrl+S nếu app thiết kế. | Kích hoạt nút có nhãn “Lưu ghi chú”. | Nút có khả năng truy cập, trạng thái disabled/loading hợp lý. |
| Nhận kết quả lưu | Thấy hoặc nghe thông báo. | Có thông báo trạng thái phù hợp, không phát lặp vô hạn. | Chỉ báo thành công sau khi repository thực sự lưu xong. |
| Trở về danh sách | Điều khiển Back/nút trở về. | Tìm và kích hoạt nút có nhãn rõ ràng. | Không để người dùng bị kẹt trong pane chi tiết. |

**Nguyên tắc:** Không yêu cầu người dùng phải “vuốt sang trái trên một dòng” để làm thao tác mà không có nút hay một accessibility action tương đương. Các hành động cốt lõi cần có đường truy cập qua nhiều phương thức nhập.

## 3. Phân biệt ba khái niệm focus

Trong Android/Compose, từ *focus* có thể chỉ các cơ chế liên quan nhưng không đồng nhất.

| Cơ chế | Mục đích | Ví dụ trong sổ tay |
| --- | --- | --- |
| **Keyboard/input focus** | Xác định phần tử nhận sự kiện phím và nơi nhập văn bản. | Ô “Nội dung” đang nhận ký tự từ bàn phím vật lý. |
| **Accessibility focus** | Dịch vụ như TalkBack dùng để đọc, mô tả và thực hiện hành động trên phần tử. | TalkBack đang đọc nút “Lưu ghi chú”, dù con trỏ văn bản ở nơi khác. |
| **Text cursor/selection** | Vị trí chèn hoặc vùng chọn ký tự bên trong trường văn bản. | Con trỏ đang ở cuối đoạn ghi chú. |

Các focus này có thể liên quan nhưng không phải luôn đi cùng nhau. Ví dụ TalkBack có thể đang đọc tên một ghi chú trong danh sách trong khi keyboard focus vẫn thuộc một trường khác.

- `FocusRequester` và `Modifier.focusable` chủ yếu phục vụ **input focus** trong Compose.
- `Modifier.semantics`, các role và action giúp tạo thông tin cho **cây accessibility semantics**.
- Việc một thành phần có keyboard focus **không chứng minh** rằng TalkBack sẽ đọc nó theo đúng thứ tự mong muốn.
- Việc thêm `contentDescription` cho một thành phần **không làm nó tự động thành điều khiển có thể nhận Tab**.

### 3.1. Focus không phải là trạng thái dữ liệu

Trong sổ tay còn có `selectedNoteId`: định danh ghi chú logic đang được mở. Nó khác với focus.

Ví dụ:

1. Người dùng mở `note-02`.
2. `selectedNoteId = "note-02"`.
3. Keyboard focus chuyển sang ô Nội dung.
4. Người dùng Tab tới nút Lưu.
5. `selectedNoteId` vẫn là `"note-02"`, dù focus chuyển nhiều lần.

Đừng dùng “mục đang có focus” làm nguồn sự thật để quyết định bản ghi nào được lưu; nếu focus di chuyển, bạn có thể lưu sai ghi chú. ViewModel/repository nên dùng **id ổn định**.

## 4. Bàn phím, D-pad và thiết bị hỗ trợ: hành vi nên dựa vào hệ thống

### 4.1. Bàn phím vật lý

Các thao tác thường gặp trên giao diện Android có thành phần hỗ trợ keyboard:

| Phím/tổ hợp | Kỳ vọng thông thường | Điều cần kiểm tra |
| --- | --- | --- |
| **Tab** | Chuyển tới mục có thể nhận focus tiếp theo. | Không bỏ sót nút quan trọng hoặc rơi vào vùng không thao tác được. |
| **Shift+Tab** | Trở về mục có thể nhận focus trước đó. | Không có bẫy focus (focus trap). |
| **Enter/Space** | Kích hoạt phần tử đang focus nếu thành phần hỗ trợ thao tác đó. | Dùng Button/Card có onClick chuẩn, không tự viết listener mơ hồ. |
| **Mũi tên/D-pad** | Điều hướng theo hành vi của widget và thiết bị; trong ô văn bản có thể di chuyển con trỏ. | Không lấy phím mũi tên khỏi `TextField` để điều hướng danh sách bừa bãi. |
| **Back** | Quay lại theo ngữ cảnh màn hình/điều hướng Android. | Một ngăn có thể trở về danh sách; hai ngăn cần chính sách khác. |
| **Ctrl+S / Meta+S** | Phím tắt do ứng dụng có thể bổ sung. | Chỉ chặn khi thật sự xử lý, không ảnh hưởng nhập chữ bình thường. |

Hành vi chi tiết của Enter, Space, Tab, D-pad phụ thuộc thành phần UI, hệ điều hành và thiết bị đầu vào. **Không giả định mọi thiết bị trợ năng luôn gửi cùng một chuỗi key event**. Thử nghiệm bằng thiết bị/giả lập phù hợp mới xác nhận được.

### 4.2. TalkBack

TalkBack là trình đọc màn hình trên Android. Người dùng có thể:

- Di chuyển accessibility focus qua những mục có nghĩa.
- Nghe nhãn, role, trạng thái và một số hướng dẫn hành động.
- Kích hoạt hành động của phần tử đã được focus.
- Điều hướng theo loại phần tử, ví dụ tiêu đề, thành phần tương tác, tùy cấu hình.

Với sổ tay, một hàng ghi chú nên được mô tả bằng **tiêu đề dễ hiểu**, có thể kèm tóm tắt ngắn. Không nên đặt một `contentDescription` dài chứa toàn bộ phần thân của một ghi chú nhiều trang — người dùng sẽ phải nghe rất lâu mới tới thao tác kế tiếp.

### 4.3. Switch Access và công cụ điều khiển bằng giọng nói

Người dùng Switch Access có thể quét tuần tự hoặc theo nhóm để chọn phần tử có thể thao tác. Công cụ điều khiển bằng giọng nói thường dựa vào nhãn hiển thị và các thông tin accessibility để xác định hành động.

Do đó:

- Sử dụng **các thành phần tương tác chuẩn** khi có thể.
- Dùng label rõ, không chỉ một biểu tượng không tên.
- Không làm một vùng chạm quá nhỏ hoặc che khuất bởi overlay.
- Hạn chế đặt hai hành động có nhãn giống hệt nhau mà không có ngữ cảnh phân biệt.
- Các chức năng qua kéo/thả hoặc vuốt phải có phương án thay thế (nút hoặc custom accessibility action).

### 4.4. Bàn phím ảo không phải bàn phím vật lý

Bàn phím ảo (IME) đưa văn bản vào `TextField` và cung cấp các nút **Next**, **Done**, **Search** tùy cấu hình. Nó không tương đương với đường Tab/Shift+Tab của bàn phím USB/Bluetooth.

Một màn hình hỗ trợ **IME Next** chưa chắc đã hỗ trợ **hardware keyboard traversal** tốt. Cần kiểm tra cả hai.

## 5. Semantic tree: thông tin dịch vụ hỗ trợ thực sự nhận

Compose xây dựng **cây semantics** từ các thành phần UI. Các thuộc tính và hành động trong cây này cung cấp thông tin cho trợ năng và thường được dùng trong Compose UI testing.

Những khái niệm chính:

| Semantics | Vai trò trong sổ tay | Ghi chú |
| --- | --- | --- |
| **Nhãn/content description** | Mô tả một biểu tượng không có chữ, ví dụ “Đóng trình soạn thảo”. | Không viết mô tả trùng lặp với văn bản đã hiển thị nếu component đã đủ ngữ nghĩa. |
| **Role** | Cho biết một phần tử là button, switch, checkbox… | Ưu tiên Material components cung cấp role phù hợp. |
| **Click action** | Cho phép người dùng kích hoạt bằng dịch vụ hỗ trợ. | Dùng `Button`, `Card(onClick)`, `Modifier.clickable`/`selectable` thay vì chỉ nghe touch thủ công. |
| **Selected/toggled state** | Cho biết ghi chú đang được mở hoặc mục đang bật. | Cần cả trạng thái ngữ nghĩa lẫn phản hồi thị giác. |
| **Heading** | Đánh dấu tiêu đề vùng danh sách hoặc chi tiết. | Hỗ trợ điều hướng theo tiêu đề ở dịch vụ phù hợp. |
| **Error** | Truyền thông tin trường nhập không hợp lệ. | `isError` chỉ là một phần; cần thông điệp rõ và semantics phù hợp. |
| **Live region** | Thông báo thay đổi trạng thái như “Đã lưu” mà không yêu cầu focus tới thông báo. | Dùng tiết chế, tránh phát liên tục. |
| **Custom action** | Tạo hành động trợ năng thay thế khi có thao tác đặc biệt. | Không biến hành động cốt lõi thành thứ chỉ tồn tại trong menu ẩn. |

### 5.1. Đừng gắn `contentDescription` vào mọi Text

Một `Text("Lưu ghi chú")` đã chứa chữ mà TalkBack có thể đọc khi nằm trong thành phần tương tác phù hợp. Việc đặt thêm `contentDescription = "Lưu ghi chú"` cho chính nút có thể gây trùng thông tin hoặc ghi đè cách mô tả mặc định.

Ví dụ đúng mục đích cho nút chỉ có biểu tượng:

```kotlin
IconButton(onClick = onClose) {
    Icon(
        imageVector = Icons.AutoMirrored.Filled.ArrowBack,
        contentDescription = "Quay lại danh sách ghi chú"
    )
}
```

Để dùng đoạn này, cần import `IconButton`, `Icon`, vector icons tương ứng và dependency biểu tượng phù hợp với bộ Compose của dự án. Bạn cũng có thể dùng `TextButton` chứa chữ “Quay lại danh sách ghi chú” nếu muốn tránh phụ thuộc icons trong bài thực hành.

Nếu một `Icon` chỉ để trang trí bên cạnh nhãn chữ đã đủ rõ, có thể dùng `contentDescription = null` để tránh đọc lặp.

### 5.2. Dùng tiêu đề ngữ nghĩa

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics

@Composable
fun NotebookHeading(text: String) {
    Text(
        text = text,
        modifier = Modifier.semantics { heading() }
    )
}
```

Một heading có ý nghĩa cấu trúc như “Danh sách ghi chú” hoặc “Chi tiết ghi chú” sẽ giúp người dùng đọc màn hình theo từng vùng. Không đánh dấu **mọi dòng** của ghi chú thành heading vì sẽ làm mất ý nghĩa phân cấp.

### 5.3. Đừng phá cấu trúc semantics mặc định

Hai modifier cần phân biệt:

- `semantics { ... }` **bổ sung** thông tin semantics.
- `clearAndSetSemantics { ... }` **thay thế/xóa thông tin semantics từ các phần tử con** theo phạm vi áp dụng.

`clearAndSetSemantics` hữu ích trong một số trường hợp gộp một điều khiển phức tạp thành một thành phần ngữ nghĩa, nhưng dùng tùy tiện có thể làm **ẩn TextField, Button hoặc hành động của các phần tử con** khỏi dịch vụ hỗ trợ. Ưu tiên cấu trúc Material chuẩn và chỉ ghi đè semantics khi có lý do kiểm chứng được.

## 6. Model UI dùng chung cho mọi phương thức điều khiển

Ví dụ dùng một danh sách ghi chú và id đang chọn. Các model này không gắn với thiết bị hoặc cách nhập.

```kotlin
data class NotebookNote(
    val id: String,
    val title: String,
    val body: String,
    val isPinned: Boolean = false
)

data class NotebookA11yState(
    val notes: List<NotebookNote> = emptyList(),
    val selectedNoteId: String? = null,
    val isSaving: Boolean = false,
    val titleError: String? = null,
    val bodyError: String? = null,
    val saveError: String? = null,
    val saveMessage: String? = null
) {
    val selectedNote: NotebookNote?
        get() = notes.firstOrNull { it.id == selectedNoteId }
}
```

**Nguồn sự thật**:

- `selectedNoteId`: ghi chú đang mở; không lấy từ focus.
- `notes`: dữ liệu mà UI hiển thị; trong app thật nên đến từ ViewModel/repository.
- `isSaving`: thao tác lưu đang chạy; nút Lưu có thể bị vô hiệu hóa tạm thời.
- `titleError` và `bodyError`: lỗi kiểm tra đầu vào cụ thể cho từng trường.
- `saveError`/`saveMessage`: phản hồi của thao tác lưu.

**Trường hợp thực tế quan trọng:** Nếu người dùng chỉ dùng bàn phím để sửa nội dung, state được cập nhật từ callback của `TextField` giống như thao tác chạm. Không cần hai luồng lưu khác nhau cho bàn phím và cảm ứng.

### 6.1. Dữ liệu giả cho Preview

```kotlin
object NotebookA11ySamples {
    val notes = listOf(
        NotebookNote(
            id = "note-01",
            title = "Kế hoạch học Compose",
            body = "Tạo giao diện sổ tay và kiểm tra keyboard focus."
        ),
        NotebookNote(
            id = "note-02",
            title = "Họp nhóm Android",
            body = "Kiểm thử TalkBack, bàn phím và chuyển màn hình.",
            isPinned = true
        ),
        NotebookNote(
            id = "note-03",
            title = "Ghi chú ngoại tuyến",
            body = "Lưu vào Room trước khi đồng bộ khi có mạng."
        )
    )

    val list = NotebookA11yState(notes = notes)
    val detail = NotebookA11yState(
        notes = notes,
        selectedNoteId = "note-02"
    )
    val error = detail.copy(
        saveError = "Lưu thất bại. Hãy thử lại."
    )
}
```

Dữ liệu giả ổn định giúp bạn xem giao diện ở nhiều kích thước mà không cần cấu hình Room, API hoặc WorkManager. Không dùng ghi chú có nội dung riêng tư thật làm dữ liệu mẫu hoặc log trong kiểm thử.

## 7. Danh sách ghi chú có thể chọn bằng nhiều phương thức

Cách đơn giản nhất để một hàng ghi chú có khả năng thao tác và mang ngữ nghĩa phù hợp là dùng **Material Card có onClick** hoặc một thành phần có `Modifier.selectable`. Tránh tự nhận `pointerInput` rồi bắt cử chỉ chạm nếu không bổ sung hành động tương đương cho keyboard và trợ năng.

Ví dụ dùng `Card(onClick)` và đánh dấu phần tử được chọn:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun AccessibleNoteList(
    notes: List<NotebookNote>,
    selectedNoteId: String?,
    onOpenNote: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    LazyColumn(
        modifier = modifier,
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        items(
            items = notes,
            key = { note -> note.id }
        ) { note ->
            val isSelected = note.id == selectedNoteId

            Card(
                onClick = { onOpenNote(note.id) },
                modifier = Modifier
                    .fillMaxWidth()
                    .semantics { selected = isSelected }
            ) {
                Column(Modifier.padding(16.dp)) {
                    Text(
                        text = note.title,
                        style = MaterialTheme.typography.titleMedium
                    )
                    Text(
                        text = if (note.isPinned) {
                            "Đã ghim"
                        } else {
                            "Ghi chú"
                        },
                        style = MaterialTheme.typography.labelMedium
                    )
                }
            }
        }
    }
}
```

**Vì sao cách này dễ tiếp cận hơn một `Box` bắt chạm tùy ý?**

- `Card(onClick)` có hành động click chuẩn, thuận tiện hơn cho keyboard và dịch vụ hỗ trợ.
- `selected = isSelected` cung cấp một trạng thái ngữ nghĩa bên cạnh màu sắc/kiểu hiển thị.
- Mỗi item có **id ổn định** cho `LazyColumn`, hỗ trợ Compose quản lý các thành phần khi danh sách thay đổi.
- Tiêu đề và trạng thái ghim là chữ có nghĩa, không chỉ biểu tượng/màu.

Trong ứng dụng thực, bạn nên làm nổi bật mục đang chọn **bằng hình ảnh** (ví dụ màu container, viền hoặc biểu tượng) đồng thời giữ semantics `selected`. Nếu chức năng chọn ghi chú theo sản phẩm có ngữ nghĩa “tab” hoặc “radio”, hãy cân nhắc các thành phần/role phù hợp, thay vì ép mọi hàng thành một loại điều khiển không đúng ý nghĩa.

### 7.1. Có nên cho cả hàng và nút con đều clickable?

Nếu một Card có tác vụ “Mở ghi chú” và một nút con “Xóa”, người dùng keyboard/screen reader cần tìm và thực hiện **cả hai thao tác**. Hai vùng clickable lồng nhau phải có semantics rõ và tránh tình trạng một action lớn nuốt hành động con.

Với hành động phá hủy như **Xóa**, nên có nút được đặt tên rõ, hộp thoại xác nhận khi cần và cân nhắc không để người dùng vô tình kích hoạt khi chỉ định mở ghi chú. Đừng dựa hoàn toàn vào swipe-to-delete không có đường thay thế.

### 7.2. Khi danh sách rỗng hoặc đang tải

Trạng thái trống không phải một “danh sách không có gì để đọc”. Hiển thị thông điệp hướng dẫn và một nút tạo ghi chú, ví dụ “Chưa có ghi chú. Tạo ghi chú đầu tiên”. Nếu đang tải từ Room/API, trạng thái cũng cần được mô tả, tránh để dịch vụ trợ năng chỉ gặp một vùng trắng.

Mọi người dùng phải biết hệ thống đang **chưa có dữ liệu**, **đang tải** hay **tải thất bại**; đừng dùng cùng một spinner hoặc cùng một câu “Không có ghi chú” cho ba tình huống.

## 8. Trình soạn thảo có label, lỗi và phản hồi lưu

Material 3 `OutlinedTextField` đã cung cấp nhiều khả năng cơ bản cho văn bản có thể nhập: chỉnh sửa, vị trí con trỏ, selection, tương tác với IME và focus. Bạn cần cung cấp **label đúng**, chính sách validation và trạng thái.

```kotlin
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusDirection
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp

@Composable
fun AccessibleNoteEditor(
    note: NotebookNote,
    isSaving: Boolean,
    titleError: String?,
    bodyError: String?,
    saveError: String?,
    saveMessage: String?,
    showBackButton: Boolean,
    onBackToList: () -> Unit,
    onChangeTitle: (String, String) -> Unit,
    onChangeBody: (String, String) -> Unit,
    onSaveNote: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    val focusManager = LocalFocusManager.current

    Column(
        modifier = modifier
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        if (showBackButton) {
            TextButton(onClick = onBackToList) {
                Text("Quay lại danh sách ghi chú")
            }
        }

        NotebookHeading("Chi tiết ghi chú")

        OutlinedTextField(
            value = note.title,
            onValueChange = { onChangeTitle(note.id, it) },
            label = { Text("Tiêu đề ghi chú") },
            singleLine = true,
            enabled = !isSaving,
            isError = titleError != null,
            supportingText = {
                if (titleError != null) Text(titleError)
            },
            keyboardOptions = KeyboardOptions(
                imeAction = ImeAction.Next
            ),
            keyboardActions = KeyboardActions(
                onNext = {
                    focusManager.moveFocus(FocusDirection.Down)
                }
            ),
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = note.body,
            onValueChange = { onChangeBody(note.id, it) },
            label = { Text("Nội dung ghi chú") },
            minLines = 5,
            maxLines = 12,
            enabled = !isSaving,
            isError = bodyError != null,
            supportingText = {
                if (bodyError != null) Text(bodyError)
            },
            keyboardOptions = KeyboardOptions(
                imeAction = ImeAction.Default
            ),
            modifier = Modifier.fillMaxWidth()
        )

        if (saveError != null) {
            SaveFeedback(saveError, isError = true)
        }

        if (saveMessage != null) {
            SaveFeedback(saveMessage, isError = false)
        }

        Button(
            onClick = { onSaveNote(note.id) },
            enabled = !isSaving
        ) {
            Text(
                if (isSaving) "Đang lưu..."
                else "Lưu ghi chú"
            )
        }
    }
}
```

Ở đây `NoteEditor` dùng **controlled fields**: văn bản lấy từ `note.title` và `note.body`, sự kiện nhập gọi callback với id. Không tạo bản sao nội dung bằng `remember` bên trong pane rồi để nó biến mất khi thay đổi giao diện.

### 8.1. Label, placeholder và lỗi

- **Label** mô tả chính xác trường: “Tiêu đề ghi chú”, “Nội dung ghi chú”.
- **Placeholder** chỉ là gợi ý nhập; không thay label. Khi có văn bản, placeholder có thể biến mất.
- **`isError`** kích hoạt cách hiển thị lỗi của Material 3 nhưng **không tự thay thế lời giải thích bằng chữ**.
- **`supportingText`** giải thích người dùng cần sửa gì; các trường có lỗi khác nhau nên có thông điệp riêng.
- Trong ứng dụng thật, kiểm tra thêm semantics của thông báo lỗi bằng TalkBack; nếu component/phiên bản chưa truyền rõ mô tả lỗi, có thể bổ sung `Modifier.semantics { error(...) }` thích hợp.

Ví dụ minh họa riêng cho semantic error:

```kotlin
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.error
import androidx.compose.ui.semantics.semantics

val errorText = "Tiêu đề không được để trống."

val errorModifier = Modifier.semantics {
    error(errorText)
}
```

`errorModifier` có thể được gắn vào trường nhập cần mô tả lỗi (kết hợp với `isError` và supporting text). Đừng tự gắn lỗi cho toàn bộ màn hình hoặc đọc cùng một lỗi liên tục ở mọi Text, khiến dịch vụ hỗ trợ lặp thông tin.

### 8.2. Trường nội dung phải giữ chức năng nhập văn bản

Đừng gán phím mũi tên, Space hoặc Enter toàn cục cho hành động “chọn ghi chú trước/sau” khi focus đang ở `OutlinedTextField`. Những phím đó cần phục vụ di chuyển con trỏ, nhập dấu cách và xuống dòng.

Đối với nội dung nhiều dòng, việc thiết lập `imeAction = ImeAction.Done` hoặc bắt Enter để lưu có thể khiến người dùng **không nhập xuống dòng được**. Trong bài, nội dung dùng `ImeAction.Default`; hành động lưu có nút riêng hoặc phím tắt có modifier.

### 8.3. Trạng thái đang lưu không được công bố sai

Chỉ hiển thị “Đã lưu trên thiết bị” khi repository/Room **đã hoàn tất thành công** thao tác lưu tương ứng. Trước đó có thể thông báo “Đang lưu...”; nếu lỗi, hiển thị “Lưu thất bại. Hãy thử lại.”

Khi người dùng dùng TalkBack hoặc Switch Access, phản hồi này đặc biệt quan trọng vì họ không thể dựa vào một icon nhỏ đổi màu. Nếu có trạng thái “Đã đồng bộ”, phải phân biệt nó với “Đã lưu cục bộ” — WorkManager chưa chạy hoặc chưa nhận xác nhận server thì chưa thể khẳng định đồng bộ thành công.

## 9. Thông báo trạng thái qua live region

Một thông điệp lưu không nên chỉ tồn tại dưới dạng màu sắc. Trong Compose, bạn có thể đánh dấu vùng trạng thái thay đổi bằng `liveRegion`.

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics

@Composable
fun SaveFeedback(
    message: String,
    isError: Boolean,
    modifier: Modifier = Modifier
) {
    Text(
        text = message,
        color = if (isError) {
            MaterialTheme.colorScheme.error
        } else {
            MaterialTheme.colorScheme.onSurface
        },
        modifier = modifier.semantics {
            liveRegion = LiveRegionMode.Polite
        }
    )
}
```

`LiveRegionMode.Polite` đề nghị hệ thống trợ năng thông báo sự thay đổi mà không ngắt lập tức nội dung người dùng đang nghe. Nó **không phải lời đảm bảo** mọi dịch vụ hỗ trợ sẽ đọc cùng một cách hoặc đúng thời điểm.

### 9.1. Khi nào dùng polite và khi nào không?

- **Đã lưu** hoặc **Đang lưu**: thường phù hợp với một phản hồi không gây gián đoạn.
- **Lỗi lưu**: cần mô tả rõ; có thể dùng thông báo trực quan và live region với mức độ phù hợp, nhưng tránh spam.
- **Mỗi ký tự người dùng gõ**: không nên phát live announcement, vì sẽ gây nhiễu.
- **Số lượng ghi chú thay đổi liên tục từ Flow**: không tự động đọc toàn bộ danh sách lại khi chỉ có một item cập nhật.

Đối với lỗi khẩn cấp phải yêu cầu hành động ngay, cần đánh giá UX riêng thay vì mặc định dùng live region “mạnh” cho mọi thông báo.

### 9.2. Thông báo thành công phải gắn với đúng phiên bản dữ liệu

Giả sử người dùng đã lưu bản A, rồi sửa thêm B. Nếu ứng dụng vẫn phát “Đã lưu” như thể B cũng đã lưu, thông báo trợ năng gây hiểu nhầm. ViewModel cần đánh dấu **có thay đổi chưa lưu** khi nội dung đổi và chỉ phát trạng thái thành công sau khi commit mới hoàn tất.

Độ tin cậy của thông báo là một phần của accessibility, không chỉ là vấn đề mỹ thuật.

## 10. Ghim ghi chú: điều khiển có trạng thái

Trạng thái “Đã ghim” không nên chỉ biểu diễn bằng một ngôi sao màu vàng. Material 3 có `Switch`, `Checkbox` hoặc các điều khiển toggle phù hợp. Ví dụ dùng một hàng nhãn và switch như **một vùng thao tác**:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp

@Composable
fun PinNoteControl(
    pinned: Boolean,
    onPinnedChange: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .toggleable(
                value = pinned,
                role = Role.Switch,
                onValueChange = onPinnedChange
            )
            .padding(12.dp),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Text("Ghim ghi chú")

        // Không gắn onCheckedChange lần nữa ở Switch:
        // Row là một điều khiển duy nhất.
        Switch(
            checked = pinned,
            onCheckedChange = null
        )
    }
}
```

Ở ví dụ này:

- Toàn bộ hàng là vùng toggle, thuận tiện cho touch và Switch Access.
- Vai trò `Role.Switch` và giá trị `pinned` hỗ trợ mô tả trạng thái bật/tắt.
- `Switch(onCheckedChange = null)` nằm trong vùng toggle cha, tránh hai hành động toggle lồng nhau.
- Nhãn “Ghim ghi chú” cung cấp ngữ nghĩa; không cần người dùng suy đoán từ màu icon.

Cần xác minh bằng TalkBack trên thiết bị rằng điều khiển được đọc thành **một hành động có tên và trạng thái**, không thành hai điểm focus giống nhau. Cấu trúc semantics/merging có thể chịu ảnh hưởng của thư viện Material đang dùng.

### 10.1. Touch target và độ tương phản

Material thường hướng đến vùng thao tác tối thiểu khoảng **48 × 48 dp** cho tương tác cảm ứng. Nhiều Material components đã có hỗ trợ vùng thao tác phù hợp, nhưng không nên tự cho rằng một icon 18 dp trong một `Box` clickable tự đạt mục tiêu.

- Ưu tiên `IconButton`, `TextButton`, `Button`, `Switch` có hành vi Material chuẩn.
- Giữ khoảng cách để người dùng điều khiển công tắc hoặc đầu vào có độ chính xác thấp không chọn nhầm.
- Đừng truyền ý nghĩa “đã ghim”, “lỗi” hay “đang chọn” bằng **màu sắc duy nhất**; kết hợp nhãn, biểu tượng và semantics.
- Kiểm tra độ tương phản giữa chữ/nền và trạng thái focus/selected, đặc biệt ở dark mode và chế độ tương phản tăng cường.

## 11. Thêm phím tắt Ctrl+S mà không phá nhập liệu

Phím tắt có thể giúp người dùng keyboard thao tác nhanh hơn, nhưng **không được là đường duy nhất để lưu**. Vẫn phải có nút “Lưu ghi chú” nhận focus và có hành động accessibility.

Kotlin/Compose cung cấp `Modifier.onPreviewKeyEvent` và `Modifier.onKeyEvent`. Đối với một phím tắt cần bắt trước khi TextField xử lý, có thể gắn modifier ở **container của trình soạn thảo** và chỉ nhận tổ hợp cụ thể.

```kotlin
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.isCtrlPressed
import androidx.compose.ui.input.key.isMetaPressed
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.input.key.type

fun notebookSaveShortcut(
    enabled: Boolean,
    onSave: () -> Unit
): Modifier = Modifier.onPreviewKeyEvent { event ->
    val isSaveCombination =
        event.type == KeyEventType.KeyDown &&
        event.key == Key.S &&
        (event.isCtrlPressed || event.isMetaPressed)

    if (enabled && isSaveCombination) {
        onSave()
        true
    } else {
        false
    }
}
```

Dùng ở container đang chứa trình soạn thảo:

```kotlin
Column(
    modifier = Modifier
        .then(
            notebookSaveShortcut(
                enabled = !isSaving,
                onSave = { onSaveNote(note.id) }
            )
        )
) {
    // Các trường TextField và nút Lưu ở bên trong.
}
```

Đoạn tích hợp thứ hai giả định có sẵn `isSaving`, `note.id` và `onSaveNote` trong phạm vi composable; nó chỉ minh họa vị trí gắn modifier, không phải một hàm độc lập để biên dịch.

**Giải thích:**

1. Chỉ xử lý `KeyDown`, tránh lưu hai lần do cả KeyDown/KeyUp.
2. Chỉ bắt `Ctrl+S` hoặc `Meta+S`, không chặn ký tự `"s"` đơn lẻ.
3. Nếu không thể lưu, trả `false` để không tự nhận đã xử lý phím.
4. Chỉ áp dụng trong **vùng trình soạn thảo** có focus. Nếu focus nằm ở nơi khác không thuộc cây container, handler không nhất thiết nhận sự kiện.
5. Phím tắt gọi **cùng logic save** của nút; không tạo một đường lưu khác bỏ qua validation/repository.

### 11.1. Không cướp các phím tiêu chuẩn

Một anti-pattern:

```kotlin
Modifier.onPreviewKeyEvent { event ->
    // Cách sai: nhận mọi phím, kể cả Tab và phím chữ.
    true
}
```

Hậu quả: TextField có thể không nhận ký tự, Tab không chuyển focus, D-pad/IME hoạt động bất thường. Quy tắc an toàn: **chỉ trả `true` khi thực sự xử lý một sự kiện cụ thể**, còn lại trả `false`.

**Tránh** dùng `onPreviewKeyEvent` để tự thực hiện navigation cho mọi phím Tab, Shift+Tab và mũi tên nếu các thành phần Material đã hỗ trợ. Chỉ thêm điều khiển tùy biến khi có yêu cầu rõ và đã kiểm thử nhiều phương thức nhập.

### 11.2. Phím Escape và Back

Bàn phím vật lý có thể có Escape, nhưng hành vi quay lại trên Android còn liên quan tới Back hệ thống và IME. Đừng bắt Escape toàn cục để lập tức đóng chi tiết khi người dùng đang chỉnh sửa văn bản; có thể làm mất ý định thao tác với bàn phím.

Nếu muốn hỗ trợ Escape theo thiết kế, hãy kiểm tra **focus hiện tại, trạng thái đang sửa, bàn phím và back stack**. Một giải pháp cơ bản dễ tiếp cận vẫn là nút “Quay lại danh sách ghi chú” có nhãn rõ và điều hướng Back chuẩn.

## 12. Quản lý focus khi chuyển danh sách và chi tiết

Một sổ tay thường có hai cách bố trí:

- **Cửa sổ hẹp:** một ngăn; chọn ghi chú chuyển từ danh sách sang chi tiết.
- **Cửa sổ rộng:** hai ngăn; danh sách và chi tiết cùng xuất hiện.

Khi đổi bố cục hoặc chọn ghi chú, **dữ liệu chọn** và **vị trí focus** cần được xử lý riêng.

```mermaid
flowchart TD
    A["Người dùng focus vào note-02"] --> B["Kích hoạt Mở ghi chú"]
    B --> C["ViewModel: selectedNoteId = note-02"]
    C --> D{"Bố cục?"}
    D -- Một ngăn --> E["Hiển thị chi tiết, có nút Trở về"]
    D -- Hai ngăn --> F["Danh sách và chi tiết cùng hiển thị"]
    E --> G["Người dùng di chuyển focus bằng bàn phím / TalkBack"]
    F --> G
    G --> H["Gõ nội dung hoặc Lưu"]
    H --> I["Repository / Room"]
```

### 12.1. Khi mở chi tiết trong bố cục một ngăn

Người dùng đang focus hàng `note-02`, bấm Enter rồi danh sách biến mất. Nếu focus không được xử lý hợp lý, keyboard có thể rơi vào mục không còn tồn tại, hoặc TalkBack có thể đọc nội dung từ vị trí không mong đợi.

Hành vi nên cân nhắc:

1. Hiển thị tiêu đề “Chi tiết ghi chú” rõ ràng.
2. Cung cấp nút **Quay lại danh sách ghi chú** và các trường chỉnh sửa theo thứ tự hợp lý.
3. Tùy yêu cầu UX, sau một hành động mở có chủ đích có thể đặt input focus vào tiêu đề hoặc phần tử phù hợp, nhưng **không tự mở bàn phím mỗi lần resize/recomposition**.
4. Xác minh riêng hành vi accessibility focus của TalkBack trên thiết bị; `FocusRequester` chỉ điều khiển input focus.

### 12.2. `FocusRequester`: chỉ sử dụng khi có lý do

Ví dụ nút “Chuyển tới ô nội dung” cho người dùng chủ động di chuyển focus đến text field:

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester

@Composable
fun ExplicitFocusExample() {
    val bodyFocusRequester = remember { FocusRequester() }
    var body by remember { mutableStateOf("") }

    Column {
        TextButton(
            onClick = {
                bodyFocusRequester.requestFocus()
            }
        ) {
            Text("Chuyển tới ô nội dung")
        }

        OutlinedTextField(
            value = body,
            onValueChange = { body = it },
            label = { Text("Nội dung") },
            modifier = Modifier.focusRequester(bodyFocusRequester)
        )
    }
}
```

Đoạn này đặt focus **sau một hành động do người dùng chủ động chọn**. Vì đích TextField đã tồn tại trong composition khi nút được bấm, `requestFocus()` có cơ sở để thành công.

Không nên gọi `requestFocus()` không điều kiện ở mỗi lần composable được dựng lại. Nếu khi kéo cửa sổ hẹp/rộng, UI tự đặt focus vào ô nhập và bật bàn phím, người dùng keyboard/TalkBack có thể mất ngữ cảnh đang đọc danh sách.

### 12.3. Khi quay về danh sách

Nếu người dùng rời chi tiết để trở về danh sách, trải nghiệm tốt thường là giúp họ tìm lại ghi chú vừa mở thay vì bắt đầu từ đầu danh sách. Việc này đòi hỏi:

- Giữ `selectedNoteId` hoặc id nguồn để biết phần tử cần trở lại.
- Sử dụng khóa ổn định trong `LazyColumn`.
- Giữ/truy hồi vị trí cuộn nếu danh sách dài.
- Khi có yêu cầu accessibility cụ thể, quản lý focus vào phần tử hiện hữu tương ứng **sau khi composition mới sẵn sàng**, không yêu cầu focus đến một item đã bị loại khỏi cây UI.

Khi xử lý nhiều item động, có thể cần bản đồ `FocusRequester` theo id, state điều hướng và cơ chế khôi phục focus phù hợp phiên bản Compose. Không tạo một `FocusRequester` dùng chung rồi gắn vào mọi hàng của `LazyColumn`: nó khó xác định đích focus và có thể gây hành vi không mong muốn.

### 12.4. Khi chuyển bố cục một ngăn ↔ hai ngăn

Một thay đổi chiều rộng **không phải** sự kiện người dùng chủ động mở một ghi chú mới. Vì vậy:

- Giữ id ghi chú và bản nháp trong ViewModel/repository.
- Không tự động focus lại đầu màn hình hoặc mở bàn phím chỉ vì breakpoint thay đổi.
- Nếu phần tử đang focus bị loại khỏi composition, chọn một vùng focus mới có ý nghĩa và kiểm tra bằng thiết bị.
- Không giả định keyboard focus và TalkBack focus sẽ được hệ thống khôi phục giống nhau.
- Đảm bảo ở cả hai bố cục, nút Lưu và nút quay lại khi cần vẫn có đường truy cập.

## 13. Thứ tự focus, thứ tự đọc và các modifier cần thận trọng

### 13.1. Bắt đầu từ thứ tự bố cục tự nhiên

Với trình soạn thảo một ngăn, thứ tự hợp lý có thể là:

1. Quay lại danh sách (nếu có).
2. Tiêu đề vùng “Chi tiết ghi chú”.
3. Ô “Tiêu đề ghi chú”.
4. Ô “Nội dung ghi chú”.
5. Điều khiển “Ghim ghi chú”.
6. Nút “Lưu ghi chú”.
7. Thông báo lưu/lỗi khi xuất hiện.

Một số phần như heading không nhất thiết là **điểm dừng Tab** nhưng vẫn có thể là điểm điều hướng accessibility. Đây là lý do không nên coi **thứ tự Tab** bằng **thứ tự đọc của TalkBack**.

Với danh sách dài, từng hàng tương tác nên có tên và action rõ. Nếu một hàng chứa nhiều nút, cần thử nghiệm thực tế xem người dùng duyệt có phải đi qua quá nhiều điểm focus không.

### 13.2. Khi nào dùng `focusProperties`?

Compose có cơ chế tùy chỉnh focus thông qua `focusProperties` và các modifier liên quan. Chỉ nên can thiệp khi đường đi mặc định gây vấn đề thực tế, ví dụ một bố cục lưới phức tạp không có thứ tự hợp lý khi dùng D-pad.

**Không** dùng các ràng buộc focus tùy ý để “ép” Tab chạy theo thứ tự khác nhưng bỏ qua các thành phần quan trọng. Cũng không nên vô hiệu hóa focus của nút chính chỉ để giảm số điểm dừng Tab.

### 13.3. `traversalIndex` không phải thứ tự Tab

Compose semantics có các thuộc tính phục vụ cách dịch vụ hỗ trợ duyệt các phần tử, ví dụ thông tin nhóm/thứ tự traversal ở những cấu trúc đặc biệt. Nhưng **thay đổi thứ tự traversal cho accessibility không đồng nghĩa đã sửa thứ tự keyboard focus**.

Nếu dùng một số bố cục phức tạp làm TalkBack đọc sai thứ tự, cần điều tra semantics tree và cấu trúc UI. Sau đó kiểm tra riêng:

- Tab/Shift+Tab của bàn phím vật lý.
- D-pad điều hướng theo hướng.
- TalkBack đọc từ đầu tới cuối.
- Switch Access quét/nhóm các vùng tương tác.

Đừng cố giải mọi vấn đề bằng một modifier duy nhất.

## 14. Hành động tùy biến: chỉ thêm khi cần thiết

Một sổ tay có thể hỗ trợ cử chỉ vuốt để **Ghim**, **Lưu trữ** hoặc **Xóa** ghi chú. Nhưng nếu thao tác chỉ tồn tại dưới dạng swipe, người dùng keyboard hoặc Switch Access có thể không biết hoặc không thực hiện được.

Có hai hướng:

1. **Ưu tiên nút/overflow menu rõ ràng** có thể nhận focus và hành động.
2. Với trường hợp phù hợp, bổ sung **custom accessibility action** trên phần tử đại diện cho ghi chú.

Ví dụ về ý tưởng custom action:

```kotlin
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.semantics

fun Modifier.noteExtraActions(
    onPin: () -> Unit,
    onArchive: () -> Unit
): Modifier = semantics {
    customActions = listOf(
        CustomAccessibilityAction("Ghim ghi chú") {
            onPin()
            true
        },
        CustomAccessibilityAction("Lưu trữ ghi chú") {
            onArchive()
            true
        }
    )
}
```

Đây là **modifier bổ sung** có thể áp dụng cho một item phù hợp, không phải thay thế mọi Button hay hành vi mở ghi chú. Khi có custom actions, cần thử bằng TalkBack để biết dịch vụ có hiển thị chúng trong hành động khả dụng không.

**Đặc biệt với xóa dữ liệu:** Đừng giấu hành động xóa là một cử chỉ duy nhất. Một nút rõ ràng hoặc menu truy cập được, thông báo xác nhận và khả năng hoàn tác khi phù hợp sẽ dễ sử dụng hơn.

## 15. Compose, ViewModel, Room và vòng đời

Sổ tay của bài có thể dùng repository/Room làm nguồn dữ liệu. Cách tiếp cận hợp lý:

```mermaid
flowchart LR
    DAO[("Room DAO / ghi chú")] --> REP["Repository"]
    REP --> VM["NotebookViewModel"]
    VM --> S["StateFlow<NotebookA11yState>"]
    S --> ROUTE["NotebookRoute\ncollectAsStateWithLifecycle"]
    ROUTE --> UI["AccessibleNotebook UI"]
    UI -->|"chọn/sửa/lưu"| VM
    REP -. "đồng bộ khi phù hợp" .-> WM["WorkManager"]
```

Một route đơn giản, giả sử có `NotebookViewModel` phù hợp:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotebookRoute(
    viewModel: NotebookViewModel,
    wideWindow: Boolean
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    AccessibleNotebookScreen(
        state = state,
        wideWindow = wideWindow,
        onOpenNote = viewModel::openNote,
        onBackToList = viewModel::backToList,
        onChangeTitle = viewModel::editTitle,
        onChangeBody = viewModel::editBody,
        onSaveNote = viewModel::saveNote
    )
}
```

Đây là **đoạn minh họa vị trí kết nối**, giả định bạn tự viết `NotebookViewModel` và các hàm thao tác. Không nên coi nó là một tệp Kotlin độc lập có thể build nếu chưa có ViewModel, repository, Room và dependency thực tế.

### 15.1. Accessibility không yêu cầu luồng lưu riêng

Khi người dùng kích hoạt nút Lưu bằng:

- chạm tay,
- nhấn Enter khi button đang focus,
- TalkBack,
- Switch Access,
- hoặc Ctrl+S nếu bạn đã cài phím tắt,

tất cả nên gọi **cùng lệnh `saveNote(noteId)`** của ViewModel. Nhờ vậy validation, kiểm soát save lặp, xử lý lỗi và cập nhật Room diễn ra nhất quán.

Không viết một đường lưu trực tiếp vào Room chỉ dành riêng cho Ctrl+S, vì nó có thể bỏ qua quy tắc kiểm tra dữ liệu hoặc lỗi mạng.

### 15.2. Bản nháp và process death

Lưu nội dung nhập chỉ trong `remember` hoặc ViewModel có thể đủ để duy trì qua một số thay đổi UI, nhưng không bảo đảm sau khi Android hủy tiến trình. Với ghi chú quan trọng, cần:

1. Id ổn định.
2. Chính sách lưu bản nháp vào Room/nguồn bền vững.
3. Tải lại theo id khi ViewModel mới được tạo.
4. Thông báo chính xác “có thay đổi chưa lưu” và “đã lưu”.
5. Thử nghiệm khi ứng dụng bị hủy tiến trình ở nền.

Về accessibility, một thông báo “Đã lưu” thiếu trung thực còn gây hậu quả lớn hơn: người dùng có thể tin rằng văn bản đã an toàn và rời ứng dụng. Không đánh dấu thành công ngay lúc `viewModelScope.launch` bắt đầu.

### 15.3. Trạng thái ngoại tuyến

Nếu app dùng Room cục bộ:

- Không có mạng **không nhất thiết làm mất khả năng ghi vào sổ tay**.
- Sau khi ghi Room thành công, UI có thể thông báo “Đã lưu trên thiết bị”.
- Nếu đang đợi WorkManager đồng bộ, thông báo “Chờ đồng bộ” phải khác “Đã đồng bộ”.
- Những thông tin này cần xuất hiện dưới dạng chữ/semantics, không chỉ icon đám mây đổi màu.

Một ứng dụng hỗ trợ offline tốt vẫn cần cho người dùng bàn phím/trợ năng biết trạng thái dữ liệu mà không phải đoán từ hoạt ảnh.

## 16. Ghép danh sách và trình soạn thảo thành màn hình truy cập được

Ví dụ màn hình bên dưới sử dụng **cùng dữ liệu** cho một hoặc hai pane. Nó chỉ quyết định cách trình bày, không tự đọc Room và không tạo ViewModel mới khi thay đổi kích thước.

```kotlin
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.material3.Text
import androidx.compose.material3.VerticalDivider
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier

@Composable
fun AccessibleNotebookScreen(
    state: NotebookA11yState,
    wideWindow: Boolean,
    onOpenNote: (String) -> Unit,
    onBackToList: () -> Unit,
    onChangeTitle: (String, String) -> Unit,
    onChangeBody: (String, String) -> Unit,
    onSaveNote: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    val selected = state.selectedNote

    if (wideWindow) {
        Row(modifier = modifier.fillMaxSize()) {
            AccessibleNoteList(
                notes = state.notes,
                selectedNoteId = state.selectedNoteId,
                onOpenNote = onOpenNote,
                modifier = Modifier
                    .weight(0.4f)
                    .fillMaxHeight()
            )

            VerticalDivider()

            if (selected == null) {
                Box(
                    modifier = Modifier
                        .weight(0.6f)
                        .fillMaxHeight(),
                    contentAlignment = Alignment.Center
                ) {
                    Text("Chọn một ghi chú để xem chi tiết.")
                }
            } else {
                AccessibleNoteEditor(
                    note = selected,
                    isSaving = state.isSaving,
                    titleError = state.titleError,
                    bodyError = state.bodyError,
                    saveError = state.saveError,
                    saveMessage = state.saveMessage,
                    showBackButton = false,
                    onBackToList = onBackToList,
                    onChangeTitle = onChangeTitle,
                    onChangeBody = onChangeBody,
                    onSaveNote = onSaveNote,
                    modifier = Modifier
                        .weight(0.6f)
                        .fillMaxHeight()
                )
            }
        }
    } else {
        if (selected == null) {
            AccessibleNoteList(
                notes = state.notes,
                selectedNoteId = state.selectedNoteId,
                onOpenNote = onOpenNote,
                modifier = modifier.fillMaxSize()
            )
        } else {
            AccessibleNoteEditor(
                note = selected,
                isSaving = state.isSaving,
                titleError = state.titleError,
                bodyError = state.bodyError,
                saveError = state.saveError,
                saveMessage = state.saveMessage,
                showBackButton = true,
                onBackToList = onBackToList,
                onChangeTitle = onChangeTitle,
                onChangeBody = onChangeBody,
                onSaveNote = onSaveNote,
                modifier = modifier.fillMaxSize()
            )
        }
    }
}
```

### 16.1. Các nguyên tắc accessibility trong bố cục thích ứng

- Khi chỉ có một pane, phần chi tiết có nút **Quay lại danh sách ghi chú**.
- Khi có hai pane, danh sách vẫn hiển thị, nên nút quay lại có thể không cần trong pane phải.
- Cả hai pane dùng cùng một `selectedNoteId`; không lưu selection bằng focus.
- Nếu ghi chú đang chọn bị xóa, `selectedNote` có thể thành `null`; cần fallback rõ thay vì crash.
- Với trình soạn thảo, không có bản sao text cục bộ trong pane; ViewModel giữ giá trị sửa và repository lưu bền vững theo chính sách.
- Khi thay đổi kích thước, không tự động chuyển input focus sang nội dung hoặc phát live announcement “Đã lưu”.
- Với TalkBack, kiểm tra thứ tự các vùng khi có hai pane: danh sách trước hay chi tiết trước theo nhiệm vụ, có heading dễ nhận biết không.

**Giới hạn của ví dụ:** `wideWindow` được truyền từ container; đây không phải thuật toán WindowSizeClass hoàn chỉnh. Ứng dụng thật cần tính từ không gian cửa sổ hiện tại, xem xét chế độ đa cửa sổ, màn hình gập, bàn phím và điều hướng. Bài tập ở đây chỉ cần dùng state thật và đảm bảo đường truy cập khi pane thay đổi.

## 17. Preview ba trạng thái để kiểm tra trước trên thiết bị

Sổ tay ở mục 16 phù hợp để xem nhanh với dữ liệu giả vì không yêu cầu ViewModel hoặc Room:

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview

@Composable
private fun NotebookA11yPreviewFrame(
    state: NotebookA11yState,
    wideWindow: Boolean
) {
    MaterialTheme {
        AccessibleNotebookScreen(
            state = state,
            wideWindow = wideWindow,
            onOpenNote = {},
            onBackToList = {},
            onChangeTitle = { _, _ -> },
            onChangeBody = { _, _ -> },
            onSaveNote = {}
        )
    }
}

@Preview(
    name = "Điện thoại - danh sách",
    widthDp = 360,
    heightDp = 760,
    showBackground = true
)
@Composable
private fun NotebookListPhonePreview() {
    NotebookA11yPreviewFrame(
        state = NotebookA11ySamples.list,
        wideWindow = false
    )
}

@Preview(
    name = "Điện thoại - trình soạn thảo",
    widthDp = 360,
    heightDp = 760,
    fontScale = 1.5f,
    showBackground = true
)
@Composable
private fun NotebookEditorLargeTextPreview() {
    NotebookA11yPreviewFrame(
        state = NotebookA11ySamples.detail,
        wideWindow = false
    )
}

@Preview(
    name = "Tablet - danh sách và chi tiết",
    widthDp = 1100,
    heightDp = 760,
    showBackground = true
)
@Composable
private fun NotebookTabletPreview() {
    NotebookA11yPreviewFrame(
        state = NotebookA11ySamples.detail,
        wideWindow = true
    )
}

@Preview(
    name = "Báo lỗi lưu",
    widthDp = 360,
    heightDp = 760,
    showBackground = true
)
@Composable
private fun NotebookSaveErrorPreview() {
    NotebookA11yPreviewFrame(
        state = NotebookA11ySamples.error,
        wideWindow = false
    )
}
```

**Preview có ích để phát hiện:**

- Label bị cắt khi tăng cỡ chữ.
- Nút Lưu bị đẩy ra ngoài vùng hiển thị.
- Thông báo lỗi dài khó đọc.
- Danh sách và chi tiết quá chật trên màn hình hẹp.
- Khoảng cách giữa các phần tử tương tác quá nhỏ.

**Preview không thể thay thế:**

- Kiểm tra thứ tự Tab/Shift+Tab với bàn phím thật.
- Nghe cách TalkBack phát âm nhãn, trạng thái và lỗi.
- Thử Switch Access/Voice Access.
- Kiểm tra vị trí focus sau Back hoặc resize runtime.
- Kiểm tra thao tác lưu Room và thông báo đúng sau khi commit.

## 18. Hướng dẫn kiểm thử bằng bàn phím vật lý

Chuẩn bị emulator/thiết bị Android có bàn phím Bluetooth/USB hoặc cấu hình phù hợp để gửi phím vật lý. Đừng chỉ dùng bàn phím ảo trên máy tính điều khiển emulator rồi mặc định nó mô phỏng đầy đủ bàn phím vật lý.

### 18.1. Kịch bản K1 — chỉ dùng bàn phím, không chạm

1. Mở màn hình danh sách sổ tay.
2. Dùng **Tab** tới ghi chú “Họp nhóm Android”.
3. Dùng **Enter** hoặc **Space** theo khả năng của thành phần để mở.
4. Kiểm tra heading “Chi tiết ghi chú” và tìm nút trở về (nếu một pane).
5. Dùng Tab tới ô “Tiêu đề ghi chú”; sửa một đoạn.
6. Dùng Tab tới “Nội dung ghi chú”; nhập thêm một dòng.
7. Dùng Tab tới nút “Lưu ghi chú”; kích hoạt.
8. Xác minh trạng thái **Đang lưu** rồi **Đã lưu trên thiết bị** hoặc thông báo lỗi.
9. Quay lại danh sách và xác nhận vẫn tìm được ghi chú vừa chỉnh sửa.

**Kết quả đạt:** Mọi hành động cốt lõi thực hiện được mà không chạm màn hình. Không có vùng bị kẹt focus, không phải dùng phím bí mật để thoát một TextField.

### 18.2. Kịch bản K2 — Shift+Tab và sửa nhiều dòng

1. Focus nút Lưu.
2. Nhấn Shift+Tab lần lượt quay lại ô Nội dung và Tiêu đề.
3. Trong ô Nội dung, dùng phím mũi tên và Enter để chỉnh sửa.
4. Xác nhận sự kiện mũi tên không tự chuyển ghi chú hoặc xóa focus.
5. Di chuyển focus qua các trường một lần nữa.

**Kết quả đạt:** Con trỏ văn bản hoạt động tự nhiên; thứ tự di chuyển ngược hợp lý.

### 18.3. Kịch bản K3 — phím tắt Ctrl+S

Nếu đã cài phím tắt của mục 11:

1. Focus ô Nội dung và nhập chữ `"s"` bình thường.
2. Xác nhận chữ `"s"` vẫn được nhập; app không tự lưu.
3. Nhấn Ctrl+S (hoặc Meta+S theo thiết bị/hệ điều hành), xác nhận app gọi thao tác lưu.
4. Nhấn lại khi đang lưu, xác nhận ứng dụng không gửi các thao tác lưu chồng nhau.
5. Sau khi lỗi lưu, thử lại bằng nút Lưu và cùng đường xử lý trong ViewModel.

Nếu không hỗ trợ tổ hợp phím trên thiết bị cụ thể, ghi nhận hạn chế và đảm bảo nút Lưu chuẩn vẫn hoạt động.

### 18.4. Kịch bản K4 — cửa sổ thu nhỏ

1. Trên thiết bị hỗ trợ multi-window, mở ghi chú ở bố cục hai pane.
2. Dùng bàn phím di chuyển focus tới phần chi tiết.
3. Thu nhỏ cửa sổ để ứng dụng chuyển sang một pane.
4. Dùng Tab xác nhận các phần tử còn có thể truy cập, không focus vào pane đã biến mất.
5. Mở rộng lại, kiểm tra ghi chú đang chọn và nội dung chưa lưu không đổi.
6. Kiểm tra Back ở bố cục một pane.

**Không kết luận PASS chỉ từ một ảnh Preview**: đây là kiểm thử chuyển trạng thái **động** trên thiết bị.

## 19. Hướng dẫn kiểm thử bằng TalkBack và thiết bị hỗ trợ

### 19.1. Bật dịch vụ hỗ trợ

Trên thiết bị Android, đường dẫn thiết lập có thể khác nhau theo hãng/phiên bản. Thông thường, mở **Cài đặt → Hỗ trợ tiếp cận (Accessibility)** để bật TalkBack hoặc công cụ phù hợp. Với Switch Access/Voice Access, kiểm tra trước tính khả dụng và hướng dẫn của chính thiết bị.

Nếu bạn sử dụng emulator, bảo đảm dịch vụ hỗ trợ đang được cài đặt và hỗ trợ trong môi trường đó. Thử trên ít nhất một thiết bị thật khi có điều kiện vì hành vi âm thanh, phím ngoài và dịch vụ có thể khác emulator.

### 19.2. Kịch bản T1 — danh sách ghi chú

1. Vào sổ tay với TalkBack.
2. Di chuyển accessibility focus qua các phần tử.
3. Nghe heading hoặc nhãn khu vực “Sổ tay”.
4. Kiểm tra từng item đọc được **tên ghi chú** và có hành động mở.
5. Với ghi chú đang chọn, kiểm tra trạng thái được chọn có thể nhận biết.
6. Kích hoạt mở ghi chú mà không cần chạm trực tiếp vào vị trí item.

**Đạt:** Không có hàng “nút chưa đặt tên” hoặc chỉ đọc “ảnh, nút” mà thiếu ngữ cảnh. Ghi chú dài không bị đọc toàn bộ phần thân bắt buộc chỉ để lựa chọn một mục.

### 19.3. Kịch bản T2 — nhập liệu

1. Vào chi tiết ghi chú.
2. Nghe nhãn “Tiêu đề ghi chú” và “Nội dung ghi chú”.
3. Dùng phương thức tương tác được hỗ trợ để focus vào field.
4. Sửa văn bản, di chuyển qua các trường và tới nút Lưu.
5. Tạo một lỗi validation (ví dụ tiêu đề rỗng), xác minh thông báo lỗi có thể được tiếp cận/nghe.
6. Sửa lỗi rồi lưu thành công.

**Đạt:** Người dùng biết trường nào đang chỉnh sửa và lỗi nào cần xử lý; không phải đoán chỉ từ viền đỏ.

### 19.4. Kịch bản T3 — thông báo lưu

1. Gõ nội dung hợp lệ.
2. Kích hoạt Lưu.
3. Quan sát/nghe thông báo trạng thái, ví dụ “Đang lưu...” rồi “Đã lưu trên thiết bị”.
4. Mô phỏng repository lỗi trong môi trường test.
5. Xác nhận thông báo “Lưu thất bại. Hãy thử lại.” xuất hiện và có thể tiếp cận.
6. Thử lưu lại mà không mất nội dung.

**Đạt:** Live region không gây phát lại liên tục khi UI recomposition; thông báo không tuyên bố đã lưu trước khi Room commit.

### 19.5. Kịch bản T4 — Switch Access và giọng nói

Dùng các công cụ khả dụng trên thiết bị để:

- Quét tới một hàng ghi chú và mở.
- Chuyển tới trường nhập và thực hiện thao tác có hỗ trợ.
- Tìm nút Lưu bằng tên hoặc điểm quét.
- Đóng chi tiết/trở về danh sách.
- Ghim ghi chú qua điều khiển có trạng thái.
- Thử một thao tác thay thế cho cử chỉ vuốt nếu app hỗ trợ lưu trữ/xóa.

**Đạt:** Không có nhiệm vụ cốt lõi chỉ thực hiện được bằng cử chỉ chạm nhanh, chính xác hoặc kéo/giữ mà không có phương án khác.

## 20. Kiểm thử tự động và công cụ kiểm tra

Compose UI testing có thể kiểm tra một số thành phần của **semantics tree** và hành động UI. Nhưng nó **không thay thế** việc nghe TalkBack hoặc thao tác thiết bị thật.

Ví dụ **đoạn kiểm thử minh họa** khi test đã khởi tạo `composeTestRule` và màn hình dùng dữ liệu mẫu:

```kotlin
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class NotebookAccessibilityUiTest {
    @get:Rule
    val composeTestRule = createComposeRule()

    @Test
    fun listItemCanOpenDetail() {
        var openedId: String? = null

        composeTestRule.setContent {
            AccessibleNoteList(
                notes = NotebookA11ySamples.notes,
                selectedNoteId = null,
                onOpenNote = { openedId = it }
            )
        }

        composeTestRule
            .onNodeWithText("Họp nhóm Android")
            .assertExists()
            .performClick()

        composeTestRule.runOnIdle {
            assertEquals("note-02", openedId)
        }
    }
}
```

Để ví dụ test đầy đủ, module cần `androidTestImplementation` của Compose UI testing, JUnit và cấu hình instrumented test thích hợp. Có thể thay phép `assert` bằng assertion JUnit tùy quy ước dự án. Đây là test **hành động và semantics có thể truy vấn**, không xác nhận TalkBack đã phát âm đúng.

### 20.1. Nên tự động kiểm tra điều gì?

- Một nút “Lưu ghi chú” có thể tìm thấy và có hành động click.
- Các field có thể tìm theo nhãn/semantics đã thiết kế.
- Một hàng note có thể click và thay đổi state chọn.
- Nhấn Lưu khi dữ liệu sai hiển thị lỗi phù hợp.
- Khi repository báo lỗi, màn hình có thông điệp.
- Sau khi thay đổi bố cục, note đang chọn vẫn là cùng id.
- Khi tăng fontScale/giảm kích thước, các điều khiển vẫn hiển thị/tiếp cận được theo UI test thích hợp.

Test tự động có thể dùng semantics matcher thay vì dựa hoàn toàn vào tọa độ pixel. Tuy vậy, **traversal của TalkBack và keyboard focus thực tế** vẫn cần kiểm thử manual/instrumentation bổ sung.

### 20.2. Công cụ hỗ trợ rà soát

Có thể sử dụng:

- **Android Accessibility Scanner** nếu hỗ trợ trên thiết bị: gợi ý các vấn đề thường gặp về nhãn, vùng chạm và tương phản.
- **Layout Inspector / Compose tooling**: kiểm tra cây UI/semantics phù hợp với khả năng IDE.
- **Compose UI tests**: xác minh một số thuộc tính semantics và hành động.
- **TalkBack, Switch Access, Voice Access**: đánh giá khả năng hoàn thành nhiệm vụ thật.
- **Thiết bị có bàn phím vật lý/D-pad**: xác minh thứ tự input focus và xử lý phím.
- **Android Emulator nhiều cấu hình**: thử màn hình hẹp, font lớn, bàn phím và thay đổi cấu hình.

Không công cụ đơn lẻ nào chứng nhận một màn hình đạt mọi yêu cầu trợ năng. Chẳng hạn, accessibility scanner có thể không phát hiện tình huống người dùng Tab bị kẹt trong một vùng tùy biến.

## 21. Kiểm tra font lớn, tương phản và diện tích tương tác

Bàn phím và dịch vụ hỗ trợ không phải các yêu cầu độc lập với hình ảnh. Người dùng có thể vừa dùng bàn phím vừa tăng fontScale, hoặc bật TalkBack trong chế độ màn hình hẹp.

### 21.1. Font lớn và nội dung dài

- Dùng layout có khả năng co giãn/scroll.
- Tránh ép chiều cao cố định cho một đoạn văn dài khiến ký tự bị cắt.
- Cho label và supporting text xuống dòng khi cần.
- Test với tiếng Việt, dấu và tên ghi chú dài.
- Đảm bảo nút Lưu nằm trong vùng có thể cuộn tới khi bàn phím mở.

Trong ví dụ `AccessibleNoteEditor`, `verticalScroll` kết hợp `imePadding` giúp người dùng tới các thành phần ở cuối form. Đây là nền tảng, không thay thế thử trên màn hình thấp và keyboard thật.

### 21.2. Không chỉ dùng màu

Bên cạnh màu highlight, hàng đang chọn nên có semantics `selected` hoặc một mô tả trạng thái phù hợp. Bên cạnh màu lỗi, trường nhập cần thông báo lỗi cụ thể. Bên cạnh icon ghim, cần trạng thái và action có tên.

Với dark mode và chế độ tương phản cao, kiểm tra trạng thái bình thường, focus, disabled, error, selected và loading. Một nút quá mờ khi disabled có thể khiến người dùng không hiểu vì sao không nhấn được; cần lý do và trạng thái rõ ràng.

### 21.3. Vùng thao tác

Đảm bảo các phần tử như nút quay lại, mở menu, ghim và lưu có vùng bấm/tương tác phù hợp — trong nhiều hướng dẫn Android/Material, mục tiêu tối thiểu thường khoảng **48 × 48 dp** cho touch target. Vùng hiển thị của icon có thể nhỏ hơn vùng tương tác; sử dụng thành phần chuẩn sẽ an toàn hơn tự dựng `Box.clickable` rất nhỏ.

Đừng gộp quá nhiều điều khiển cạnh nhau trên cửa sổ 320 dp rồi khiến người dùng nhấn nhầm. Cần thử với cả ngón tay và Switch Access.

## 22. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Có thể chạm mở ghi chú nhưng Tab không tới được | Dùng `pointerInput` hoặc listener chạm tùy biến mà không tạo semantics/focus chuẩn. | Dùng `Card(onClick)`, `Button`, `Modifier.clickable`/`selectable` phù hợp. |
| TalkBack chỉ nói “nút” mà không có tên | Icon-only control thiếu label/contentDescription. | Bổ sung nhãn ngữ nghĩa chính xác; không ghi đè chữ hiện có không cần thiết. |
| TalkBack không biết mục đang được chọn | Chỉ đổi màu background cho item active. | Thêm trạng thái `selected` hoặc mô hình selection phù hợp. |
| Mỗi phím chữ bị chặn trong editor | `onPreviewKeyEvent` luôn trả `true` hoặc bắt phím quá rộng. | Chỉ chặn tổ hợp cần thiết; các event khác trả `false`. |
| Tab/Shift+Tab bị kẹt | Tự can thiệp thứ tự focus sai hoặc tạo vùng focus không có đường ra. | Bắt đầu từ thứ tự tự nhiên; chỉ dùng `focusProperties` khi có bằng chứng cần. |
| Nút Lưu không thể tới khi bàn phím mở | Không xử lý insets/scroll hoặc giao diện có kích thước cứng. | Thử `imePadding`, scroll và kiểm tra trên thiết bị. |
| TalkBack không đọc lỗi field | Chỉ dùng viền đỏ, không có message/semantics. | Thêm supportingText và semantics error phù hợp. |
| Trạng thái “Đang lưu” đọc liên tục | Live region cập nhật quá nhiều hoặc bị tái tạo liên tục. | Dùng polite, giảm số lần phát, chỉ thông báo sự kiện có ý nghĩa. |
| Nhấn Ctrl+S tạo nhiều ghi chú | Phím tắt dùng đường lưu khác hoặc tạo id mới mỗi lần. | Dùng cùng ViewModel save, id ổn định, chặn submit lặp. |
| Khi resize tablet → phone, focus biến mất | Phần tử đang focus bị loại khỏi composition. | Hoist state; thiết kế phục hồi focus cho target mới có nghĩa. |
| Đang gõ trong editor mà đổi pane làm mất chữ | Lưu bản nháp trong `remember` thuộc pane bị loại. | Giữ editing state ở ViewModel và lưu bền vững khi cần. |
| Chức năng Xóa chỉ có swipe | Không có nút, menu hoặc custom accessibility action. | Thêm đường thao tác có thể focus/kích hoạt, xác nhận phù hợp. |
| UI test pass nhưng người dùng vẫn không dùng TalkBack được | Test chỉ kiểm tra click/text; chưa thử thứ tự đọc hoặc thao tác thực tế. | Kiểm thử thủ công có TalkBack/Switch Access và bàn phím. |
| Ghi chú đã lưu trên Room nhưng UI báo “Đã đồng bộ” | Gộp trạng thái local và server. | Thông báo riêng: đã lưu trên thiết bị, chờ đồng bộ, đã đồng bộ. |
| Nhiều ghi chú dài khiến TalkBack đọc quá nhiều | Nội dung toàn bộ body bị nhồi vào `contentDescription` của item. | Nhãn item ngắn gọn, cho mở để đọc chi tiết. |

### 22.1. Chẩn đoán theo từng tầng

Khi một thao tác không hoạt động:

1. Thành phần có được xây bằng API tương tác chuẩn (Button/Card/TextField) không?
2. Có label dễ hiểu và role/action semantics phù hợp không?
3. Phần tử có nhận **input focus** bằng bàn phím không?
4. Dịch vụ hỗ trợ có thể đặt **accessibility focus** và kích hoạt không?
5. Có modifier đang chặn mọi phím hoặc xóa semantics con không?
6. Nếu hành động chuyển màn hình, target focus mới có tồn tại trong composition không?
7. ViewModel có dùng đúng id và cập nhật state không?
8. Repository/Room có thực sự lưu thành công không?
9. UI có thông báo kết quả bằng cách trợ năng nhận biết được không?
10. Với resize/IME/font lớn, phần tử có bị che hoặc không thể cuộn tới không?

Đừng sửa lỗi semantics bằng cách thêm contentDescription cho toàn bộ màn hình, vì có thể làm mất các trường và action con.

## 23. Bài thực hành: điều khiển sổ tay không chạm màn hình

**Bối cảnh:** Nhóm đang xây dựng ứng dụng ghi chú Android bằng Kotlin và Jetpack Compose. Sổ tay có danh sách ghi chú, trình soạn thảo tiêu đề/nội dung, nút lưu và trạng thái ghim. Ứng dụng cần hoạt động được trên điện thoại và tablet, kể cả khi người dùng dùng bàn phím ngoài hoặc dịch vụ hỗ trợ.

**Dữ liệu thực hành:** Sử dụng ba ghi chú `note-01`, `note-02`, `note-03` ở mục 6. Mỗi ca kiểm thử độc lập; không yêu cầu đồng bộ server để hoàn thành phần cơ bản.

### 23.1. Nhiệm vụ cần thực hiện

1. Tạo `NotebookA11yState` và dữ liệu mẫu ở mục 6.
2. Viết `AccessibleNoteList` có hành động mở chuẩn và trạng thái được chọn dễ nhận biết.
3. Viết `AccessibleNoteEditor` với hai `OutlinedTextField` có label và nút Lưu.
4. Với nút/biểu tượng chỉ có icon, thêm nhãn ngữ nghĩa phù hợp. Không thêm contentDescription trùng lặp vào mọi Text.
5. Tạo điều khiển ghim bằng `Switch` hoặc điều khiển toggle có state được diễn giải.
6. Khi validation sai, hiển thị lỗi tại trường tương ứng, không chỉ đổi viền.
7. Khi lưu, phát trạng thái đang lưu/thành công/thất bại; thêm `SaveFeedback` có live region polite.
8. Thêm phím tắt **Ctrl+S** nếu môi trường kiểm thử hỗ trợ, nhưng giữ nút Lưu chuẩn và không chặn phím nhập ký tự.
9. Dùng bàn phím vật lý để đi từ danh sách tới chi tiết, nhập nội dung, lưu và trở về.
10. Dùng TalkBack để nghe tên ghi chú, trường nhập, trạng thái chọn, lỗi và kết quả lưu.
11. Thử resize một pane/hai pane, mở bàn phím, tăng fontScale và đối chiếu đường focus.
12. Nếu đã tích hợp Room, kiểm tra nội dung sau khi lưu có thể đọc lại, không phụ thuộc nguồn thao tác là chuột, touch hay bàn phím.

### 23.2. Ma trận tự đánh giá

| Mã | Công cụ | Thao tác | Kết quả mong đợi | Kết quả thực tế |
| --- | --- | --- | --- | --- |
| A1 | Bàn phím | Tab qua các item ghi chú. | Mỗi item tương tác quan trọng có thể tới. | [Điền] |
| A2 | Bàn phím | Enter/Space mở `note-02`. | Chi tiết đúng ghi chú. | [Điền] |
| A3 | Bàn phím | Shift+Tab từ nút Lưu về ô nhập. | Focus di chuyển ngược hợp lý. | [Điền] |
| A4 | Bàn phím | Nhập chữ `s` trong nội dung. | Nhập chữ, không kích hoạt lưu. | [Điền] |
| A5 | Bàn phím | Ctrl+S khi đã cài phím tắt. | Gọi cùng logic Lưu của nút. | [Điền] |
| B1 | TalkBack | Duyệt danh sách. | Nghe tên ghi chú và trạng thái chọn. | [Điền] |
| B2 | TalkBack | Mở chi tiết, nhập/sửa. | Nghe label đúng, đi tới nút Lưu. | [Điền] |
| B3 | TalkBack | Gây lỗi field. | Nghe/tiếp cận thông báo lỗi cụ thể. | [Điền] |
| B4 | TalkBack | Lưu thành công/lỗi. | Phản hồi rõ, không phát thông báo thừa. | [Điền] |
| C1 | Switch Access | Tìm và kích hoạt Lưu. | Hoàn thành được thao tác. | [Điền] |
| C2 | Switch/giọng nói | Đổi trạng thái ghim. | Điều khiển có tên và trạng thái. | [Điền] |
| D1 | Resize | Tablet rộng → cửa sổ hẹp. | Ghi chú đang mở vẫn đúng, focus có đường tiếp tục. | [Điền] |
| D2 | Font/IME | Font lớn + mở bàn phím. | Không mất nút Lưu; cuộn tới được. | [Điền] |
| E1 | Room | Lưu rồi mở lại ứng dụng. | Dữ liệu đã commit được phục hồi. | [Điền] |

**Tiêu chí hoàn thành:** Không cần thao tác chạm chính xác để mở, chỉnh sửa và lưu ghi chú; nhãn/role/state/action ngữ nghĩa rõ; lỗi và trạng thái lưu được truyền bằng chữ; không có focus trap; không mất id/nội dung vì resize; dữ liệu lưu thật được kiểm tra riêng.

### 23.3. Câu hỏi tự kiểm tra

1. Keyboard focus và accessibility focus có luôn là cùng một phần tử không?
2. Một hàng ghi chú dùng `pointerInput` để bắt chạm có chắc hoạt động bằng Enter/TalkBack không?
3. Khi ghi chú đang chọn được tô màu, vì sao còn cần `selected` semantics?
4. Vì sao không nên đặt `contentDescription` bằng toàn bộ phần thân ghi chú lên item danh sách?
5. `FocusRequester.requestFocus()` có tự điều khiển accessibility focus của TalkBack không?
6. Vì sao không được chặn toàn bộ key events ở màn hình soạn thảo?
7. Khi người dùng đang nhập nội dung nhiều dòng, bắt Enter để Lưu có rủi ro gì?
8. Khi resize từ hai pane sang một pane, vì sao không nên đưa focus vào TextField một cách vô điều kiện?
9. Khi nút Lưu chỉ đổi icon xanh, người dùng TalkBack cần gì thêm?
10. Nếu app lưu dữ liệu Room thành công nhưng WorkManager chưa đồng bộ, UI nên nói gì?
11. Vì sao test semantics tự động không chứng minh hoàn toàn hành vi TalkBack thực tế?
12. Một hành động “Xóa ghi chú” chỉ có cử chỉ swipe có đáp ứng tốt nhu cầu Switch Access không?

### 23.4. Gợi ý tự đối chiếu

1. Không. Input focus phục vụ bàn phím; accessibility focus phục vụ dịch vụ hỗ trợ.
2. Không. Cần hành động tương tác/semantics và focus phù hợp.
3. Màu sắc không đủ để truyền trạng thái cho mọi người dùng/phương thức nhập.
4. Sẽ dài, gây khó tìm item và có thể làm lộ nội dung riêng tư không cần thiết.
5. Không. Nó chủ yếu tác động input focus, không thay thế việc kiểm tra TalkBack.
6. Tab/mũi tên/phím chữ/IME có thể bị mất hành vi mặc định.
7. Người dùng không thể xuống dòng như mong muốn.
8. Resize không phải yêu cầu chỉnh sửa mới; focus cưỡng bức có thể mở bàn phím và làm mất ngữ cảnh.
9. Thông báo bằng chữ/semantics có thể tiếp cận, ví dụ “Đã lưu trên thiết bị”.
10. “Đã lưu trên thiết bị” hoặc “Chờ đồng bộ”, không báo đã đồng bộ.
11. Test chỉ xác nhận một số thuộc tính/hành động của semantics tree, còn trải nghiệm đọc/quét/focus cần kiểm thử thực.
12. Không nên. Cần nút, menu hoặc custom action thay thế có thể tiếp cận.

## 24. Ghi nhớ

- **Trợ năng là khả năng hoàn thành nhiệm vụ**, không chỉ thêm nhãn cho icon.
- **Keyboard focus và accessibility focus khác nhau**. Hãy kiểm tra bằng bàn phím vật lý và TalkBack riêng biệt.
- Ưu tiên **Material components có role và hành động chuẩn**; tránh xây toàn bộ tương tác chỉ bằng cử chỉ chạm thủ công.
- Các mục ghi chú cần có **tên, hành động và trạng thái chọn**; ô nhập cần label và thông báo lỗi có thể tiếp cận.
- **Không cướp phím Tab, Enter, Space, mũi tên** khi chúng phục vụ hành vi mặc định; phím tắt như Ctrl+S phải có điều kiện rõ.
- Chỉ dùng `FocusRequester` khi có lý do, không tự đặt focus liên tục mỗi lần recomposition hoặc resize.
- Thông báo lưu qua UI/semantics phải **đúng sự thật**; lưu Room khác đồng bộ server qua WorkManager.
- Preview và UI test tự động hữu ích, nhưng cần kiểm thử trực tiếp với **TalkBack, Switch Access, bàn phím, font lớn và cửa sổ thay đổi kích thước**.

### Tài liệu tham khảo chính thức

- [Android Developers — Accessibility in Jetpack Compose](https://developer.android.com/develop/ui/compose/accessibility).
- [Android Developers — Semantics in Compose](https://developer.android.com/develop/ui/compose/accessibility/semantics).
- [Android Developers — Focus in Compose](https://developer.android.com/develop/ui/compose/touch-input/focus).
- [Android Developers — Keyboard input in Compose](https://developer.android.com/develop/ui/compose/touch-input/keyboard-input).
- [Android Developers — Accessibility testing](https://developer.android.com/guide/topics/ui/accessibility/testing).
- [Android Developers — Compose UI testing](https://developer.android.com/develop/ui/compose/testing).
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room).
