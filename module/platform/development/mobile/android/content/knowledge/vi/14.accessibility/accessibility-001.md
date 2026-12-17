# Mô tả vai trò, nhãn và trạng thái bằng semantics

Một màn hình **Jetpack Compose** có thể trông rõ ràng với người nhìn: biểu tượng thùng rác là nút xóa, công tắc được tô màu nghĩa là đã bật, vòng tiến độ thể hiện tác vụ đang chạy. Nhưng người sử dụng **TalkBack**, **Switch Access**, điều khiển bằng giọng nói hoặc công cụ kiểm thử không thể suy luận đầy đủ ý nghĩa của màu sắc và hình dạng. Ứng dụng phải cung cấp **ngữ nghĩa (semantics)** để diễn đạt: *đây là thành phần gì, tên gọi của nó là gì, trạng thái hiện tại ra sao và người dùng có thể làm gì với nó?*

Bài học thuộc chương **Khả năng tiếp cận** của mô-đun phát triển ứng dụng Android bằng **Kotlin và Jetpack Compose**. Tình huống xuyên suốt là ứng dụng học tập có danh sách ghi chú, chức năng ghim và xóa, màn sửa dùng **ViewModel/StateFlow**, ghi dữ liệu bằng **Room** và đồng bộ ngoại tuyến qua **WorkManager**. Chúng ta sẽ mô tả **vai trò, nhãn, trạng thái và hành động** bằng Compose semantics, sau đó kiểm thử cây semantics và thao tác thực tế với công nghệ hỗ trợ.

## 1. Semantics là gì?

**Semantics** là metadata mô tả ý nghĩa và khả năng tương tác của một thành phần giao diện. Compose tạo **semantics tree** từ các node có thông tin ngữ nghĩa; cây này không nhất thiết trùng với cây Composable hoặc cây layout.

Ví dụ trực quan:

~~~text
Trên màn hình:
┌─────────────────────────────────────┐
│ Ghi chú: Room offline               │
│ ● Đã lưu trên thiết bị              │
│                            [★ Ghim]│
└─────────────────────────────────────┘

Ý nghĩa cần truyền tới công nghệ hỗ trợ:
- "Room offline"           → tên ghi chú
- "Mở ghi chú"             → hành động của hàng
- "Đã lưu trên thiết bị"   → trạng thái lưu
- "Ghim ghi chú"           → tên thao tác
- "Đã ghim" / "Chưa ghim"  → trạng thái công tắc
~~~

Tùy cấu trúc tương tác, TalkBack có thể đọc một hàng như một phần tử hoặc đọc một nút ghim riêng. **Cách đọc chính xác, thứ tự và cách diễn đạt cuối cùng do dịch vụ hỗ trợ, ngôn ngữ và phiên bản thiết bị quyết định**; semantics cung cấp dữ liệu chứ không phải kịch bản phát âm cứng nhắc.

Một số thành phần Material và Foundation đã có semantics mặc định:

- `Text` đưa nội dung văn bản vào semantics.
- `Button` và `IconButton` có hành động click, nhận vai trò và thường gộp semantics của nội dung con.
- `Checkbox`, `Switch` và `RadioButton` cung cấp trạng thái lựa chọn phù hợp.
- `OutlinedTextField` cung cấp thông tin nhập liệu, giá trị và thao tác văn bản.
- Các chỉ báo tiến độ Material đã hỗ trợ metadata tiến độ theo thiết kế của thành phần.

**Nguyên tắc:** ưu tiên dùng **thành phần Compose chuẩn** và semantics mặc định trước. Chỉ thêm `Modifier.semantics { ... }` khi thông tin còn thiếu hoặc một thành phần tùy biến cần hợp đồng riêng. Việc gắn thêm quá nhiều mô tả dễ dẫn tới nội dung trùng hoặc mâu thuẫn. Xem tài liệu [Android — Semantics](https://developer.android.com/develop/ui/compose/accessibility/semantics).

## 2. Bốn nhóm thông tin quan trọng

| Nhóm | Trả lời câu hỏi | API thường dùng | Ví dụ |
| --- | --- | --- | --- |
| **Vai trò (role)** | Đây là loại thành phần tương tác nào? | `Role.Button`, `Role.Switch`, `Role.Checkbox` qua `clickable`, `toggleable` hoặc `semantics` | “Nút”, “Công tắc” |
| **Nhãn/tên** | Thành phần này có ý nghĩa gì? | Văn bản của `Text`, `Icon.contentDescription`, `semantics { contentDescription = ... }` | “Mở ghi chú Room offline”, “Xóa ghi chú” |
| **Trạng thái (state)** | Thành phần đang bật/tắt, chọn, bận, hoàn thành ở mức nào? | `toggleable`, `selected`, `stateDescription`, `progressBarRangeInfo` | “Đã ghim”, “Chưa ghim”, “3 trên 5 bài” |
| **Hành động (action)** | Người dùng có thể thực hiện thao tác nào? | `clickable`, `toggleable`, `onClickLabel`, `customActions` | “Mở ghi chú”, “Yêu cầu xóa” |

Một thành phần **được đọc rõ** chưa chắc **có thể thao tác**. Gắn `role = Role.Button` vào một `Text` thuần chỉ bổ sung mô tả vai trò; nó **không tự tạo hành động click**. Cần có cơ chế tương tác thật như `Modifier.clickable` hoặc `Button(onClick = ...)`.

Ngược lại, một nút có hành động click nhưng chỉ chứa hình ảnh không có nhãn có thể được TalkBack nhận là nút **không biết làm gì**. Khi đó cần tên ngắn, chính xác và phù hợp ngữ cảnh.

## 3. Nhãn: nội dung có ý nghĩa, không đọc lại hình thức

### Nút có văn bản: tận dụng semantics sẵn có

~~~kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun SaveNoteButton(
    saving: Boolean,
    onSave: () -> Unit
) {
    Button(
        onClick = onSave,
        enabled = !saving
    ) {
        Text(if (saving) "Đang lưu..." else "Lưu ghi chú")
    }
}
~~~

`Button` đã có vai trò và hành động. `Text` đã cung cấp tên hiển thị. **Không cần** chèn thêm `contentDescription = "Nút Lưu ghi chú"` vì điều đó có thể trùng với văn bản và vai trò được dịch vụ hỗ trợ đọc.

Việc vô hiệu nút khi đang lưu giúp tránh chạm lặp, nhưng cần kiểm thử cả trạng thái **bị vô hiệu** và cách người dùng nhận biết nguyên nhân. Một nhãn trên màn chỉ là một phần: hệ thống cần hiển thị lỗi/lưu thành công ở một vị trí có thể tiếp cận.

### Nút chỉ có biểu tượng: cung cấp mô tả hành động

~~~kotlin
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.runtime.Composable

@Composable
fun DeleteNoteButton(onRequestDelete: () -> Unit) {
    IconButton(onClick = onRequestDelete) {
        Icon(
            imageVector = Icons.Default.Delete,
            contentDescription = "Xóa ghi chú"
        )
    }
}
~~~

Mô tả `"Xóa ghi chú"` nêu **hành động** thay vì mô tả hình ảnh “thùng rác màu đỏ”. `IconButton` có tương tác; `Icon` cung cấp tên và semantics con thường được gộp vào nút. Dự án cần phụ thuộc biểu tượng Material phù hợp với phiên bản Compose; trong bản phát hành, hãy chuyển chuỗi `"Xóa ghi chú"` sang `strings.xml` và dùng `stringResource` để hỗ trợ đa ngôn ngữ.

**Nếu icon là trang trí**, ví dụ biểu tượng ngôi sao bên cạnh văn bản `"Đã ghim"`, hãy đặt `contentDescription = null` cho icon. Như vậy người dùng không phải nghe “ngôi sao, đã ghim” khi hai thành phần truyền cùng một ý.

Đừng dùng một nhãn chung như `"Xóa"` cho nhiều nút khi ngữ cảnh không rõ. Ở danh sách gồm nhiều ghi chú, `"Xóa ghi chú Room offline"` có thể phù hợp hơn, nhất là khi hành động xuất hiện trong menu mà người dùng không nhìn thấy mục tương ứng.

## 4. Vai trò: Button, Switch, Checkbox và vai trò thực tế

Semantics `role` giúp công nghệ hỗ trợ hiểu kiểu tương tác, nhưng **không thay thế bản thân tương tác**.

Ví dụ một hàng tùy biến có hành động mở ghi chú:

~~~kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role

@Composable
fun OpenNoteRow(
    title: String,
    preview: String,
    onOpen: () -> Unit
) {
    Column(
        modifier = Modifier.clickable(
            role = Role.Button,
            onClickLabel = "Mở ghi chú",
            onClick = onOpen
        )
    ) {
        Text(title)
        Text(preview)
    }
}
~~~

`Modifier.clickable` thêm hành động và thường gộp semantics con để tạo một mục tương tác. `role = Role.Button` nói rõ rằng hành vi giống nút. `onClickLabel` mô tả hành động thực hiện khi kích hoạt; nó **không phải** nhãn nội dung thay thế toàn bộ tiêu đề và bản tóm tắt.

Một hàng có `Text` không nhất thiết phải là `Role.Button`: nếu hàng chỉ hiển thị dữ liệu và không nhận thao tác chạm thì hãy để nó là nội dung thuần. Nếu là tab, checkbox, menu item hoặc radio, chọn **role đúng với mô hình tương tác**, không gắn tất cả thành Button cho tiện.

### Đừng gắn role bằng tay cho một thành phần đã có role đúng

Ví dụ, `Switch` đã cung cấp vai trò và trạng thái. Việc thêm một `Modifier.semantics { role = Role.Switch }` bên ngoài có thể là dư thừa; tùy vị trí modifier còn có nguy cơ tạo nhiều semantics node hoặc ghi đè thông tin khác. Ưu tiên API tương tác đúng ngay từ đầu.

## 5. Trạng thái của một công tắc ghim ghi chú

Giả sử người học bật/tắt trạng thái ghim. Thành phần cần mô tả **nhãn**, **vai trò**, **giá trị hiện tại** và **thao tác đổi giá trị**.

~~~kotlin
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.dp

@Composable
fun PinNoteToggle(
    pinned: Boolean,
    onPinnedChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier
) {
    val status = if (pinned) "Đã ghim" else "Chưa ghim"

    Row(
        modifier = modifier
            .semantics {
                stateDescription = status
            }
            .toggleable(
                value = pinned,
                role = Role.Switch,
                onValueChange = onPinnedChange
            )
            .padding(12.dp)
    ) {
        Text("Ghim ghi chú")
    }
}
~~~

Ở đây:

- `Text("Ghim ghi chú")` cung cấp nhãn.
- `Role.Switch` cho biết đây là kiểu điều khiển bật/tắt.
- `toggleable(value = pinned, ...)` cung cấp trạng thái checked/on và hành động đổi giá trị.
- `stateDescription` dùng từ ngữ nghiệp vụ `"Đã ghim"` / `"Chưa ghim"` thay cho “Bật/Tắt” chung chung.

Đặt `stateDescription` ở semantics phù hợp với node tương tác để tránh một mục có hai trạng thái mâu thuẫn. Với một số thành phần Material, trạng thái On/Off đã được đọc chính xác theo ngôn ngữ thiết bị; chỉ ghi đè khi **diễn đạt chuyên biệt thực sự giúp hiểu hơn**. Chuỗi nhãn và trạng thái phải được bản địa hóa bằng `stringResource` khi đưa vào sản phẩm.

**Không thêm cả `Checkbox` hoặc `Switch` có thể chạm riêng vào bên trong một hàng đã `toggleable` mà không kiểm tra cây semantics.** Nếu hai vùng đều nhận click, người sử dụng TalkBack có thể gặp hai điểm focus hoặc hai cách bật cùng một trạng thái. Thiết kế nhất quán: hoặc dùng Switch trực tiếp có nhãn gắn phù hợp, hoặc làm toàn hàng thành mục toggle duy nhất.

### Phân biệt thông tin trạng thái và mệnh lệnh

`stateDescription = "Đã ghim"` mô tả **trạng thái hiện tại**. Nó không nên đổi thành `"Nhấn để bỏ ghim"` vì đó là **hướng dẫn thao tác**. Nếu cần mô tả cách kích hoạt, dùng nhãn hành động tương ứng và giữ trạng thái riêng. Công nghệ hỗ trợ có thể tự cung cấp chỉ dẫn “nhấn đúp để chuyển đổi” theo role và action.

## 6. Trạng thái chọn mục trong danh sách

Trên tablet, ứng dụng có thể hiển thị danh sách ghi chú bên trái và nội dung ghi chú đang chọn bên phải. Người học dùng TalkBack phải biết **mục nào đang được chọn**, không chỉ nhìn được màu nền.

~~~kotlin
import androidx.compose.foundation.clickable
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics

@Composable
fun SelectableNoteTitle(
    title: String,
    isSelected: Boolean,
    onSelect: () -> Unit
) {
    Text(
        text = title,
        modifier = Modifier
            .semantics { selected = isSelected }
            .clickable(
                role = Role.Button,
                onClickLabel = "Xem chi tiết",
                onClick = onSelect
            )
    )
}
~~~

`selected` cho biết trạng thái lựa chọn của item. Trong màn hình chi tiết, hãy tránh suy diễn “được chọn” nghĩa là “đã ghim” hoặc “đã đồng bộ”: đó là **ba loại trạng thái khác nhau**.

Với thành phần có mô hình selectable tích hợp, hãy ưu tiên `Modifier.selectable` hoặc Material component tương ứng thay vì cố tự dựng mọi semantics. Trên giao diện hai pane, lựa chọn nên phụ thuộc **noteId ổn định**, không phải vị trí dòng vì thứ tự danh sách có thể đổi khi Room cập nhật.

## 7. Mô tả trạng thái lưu và đồng bộ theo dữ liệu thật

Bản ghi ghi chú có thể ở các trạng thái:

| Giá trị trạng thái trong ViewModel | Ngữ nghĩa cần truyền | Điều không nên tuyên bố |
| --- | --- | --- |
| `Editing` | “Đang chỉnh sửa, chưa lưu” | Không nói “Đã lưu” khi người dùng mới gõ |
| `Saving` | “Đang lưu vào thiết bị” | Không báo “Đã đồng bộ” |
| `SavedOffline` | “Đã lưu trên thiết bị, chờ đồng bộ” | Không nói “Hoàn tất” theo nghĩa đã gửi server |
| `Syncing` | “Đang đồng bộ” | Không giả định WorkManager sẽ chạy ngay |
| `Synced` | “Đã đồng bộ” sau xác nhận phù hợp | Không dựa riêng vào việc enqueue thành công |
| `SaveFailed` | “Không lưu được, thử lại” | Không che lỗi hoặc chỉ dùng màu đỏ |

Nguồn sự thật phải là **trạng thái nghiệp vụ**: Room đã commit hay chưa, còn outbox chờ đồng bộ không, WorkManager/server đã xác nhận gì. Semantics không thể biến một tác vụ thất bại thành thành công, nó chỉ **công bố trạng thái** cho công nghệ hỗ trợ và kiểm thử.

Ví dụ một trạng thái tóm tắt:

~~~kotlin
enum class NoteSyncStatus {
    LOCAL_CHANGES,
    SAVING,
    SAVED_OFFLINE,
    SYNCING,
    SYNCED,
    FAILED
}

data class NoteRowUiState(
    val id: String,
    val title: String,
    val syncStatus: NoteSyncStatus
)
~~~

Màn Compose đọc `StateFlow` của ViewModel bằng `collectAsStateWithLifecycle()` rồi ánh xạ trạng thái sang chuỗi ngắn, có thể bản địa hóa.

~~~kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription

@Composable
fun AccessibleNoteRow(
    note: NoteRowUiState,
    onOpen: () -> Unit
) {
    val stateLabel = when (note.syncStatus) {
        NoteSyncStatus.LOCAL_CHANGES -> "Có thay đổi chưa lưu"
        NoteSyncStatus.SAVING -> "Đang lưu trên thiết bị"
        NoteSyncStatus.SAVED_OFFLINE -> "Đã lưu trên thiết bị, chờ đồng bộ"
        NoteSyncStatus.SYNCING -> "Đang đồng bộ"
        NoteSyncStatus.SYNCED -> "Đã đồng bộ"
        NoteSyncStatus.FAILED -> "Lưu hoặc đồng bộ chưa thành công"
    }

    Column(
        modifier = Modifier
            .semantics { stateDescription = stateLabel }
            .clickable(
                role = Role.Button,
                onClickLabel = "Mở ghi chú",
                onClick = onOpen
            )
    ) {
        Text(note.title)
        // Có thể hiển thị thêm trạng thái dưới dạng văn bản cho mọi người.
        // Nếu thêm Text(stateLabel), hãy kiểm tra TalkBack tránh đọc lặp.
    }
}
~~~

Trong ứng dụng thật, trạng thái lỗi **lưu** và lỗi **đồng bộ** nên tách rõ nếu hậu quả khác nhau. Ví dụ trên gom chúng trong enum để tập trung vào semantics; ViewModel/Repository cần định nghĩa trạng thái chính xác hơn theo kiến trúc.

**Không chỉ ghi trạng thái vào `contentDescription`** khi có thể dùng `stateDescription`. Nhãn chính (tên ghi chú) nên giữ ổn định; trạng thái là một thuộc tính bổ sung được cập nhật khi `StateFlow` thay đổi.

### Có cần tự động đọc mọi trạng thái mới?

Không nhất thiết. Nếu nhiều hàng cùng cập nhật “đang đồng bộ” vài lần mỗi giây, việc yêu cầu dịch vụ đọc mọi thay đổi có thể gây nhiễu. Thông tin trạng thái nên **luôn truy cập được khi focus**, nhưng **thông báo chủ động** chỉ dành cho các sự kiện quan trọng, không lặp lại quá thường xuyên.

## 8. Trạng thái tiến độ, lỗi và thông báo trực tiếp

### Tiến độ có giá trị số

Với `LinearProgressIndicator` và `CircularProgressIndicator` của Material, hãy dùng semantics mặc định khi đã đáp ứng yêu cầu. Khi vẽ **thanh tiến độ tùy biến** bằng Canvas hoặc Box, có thể cung cấp `progressBarRangeInfo`:

~~~kotlin
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.ProgressBarRangeInfo
import androidx.compose.ui.semantics.progressBarRangeInfo
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun CourseProgress(
    completed: Int,
    total: Int
) {
    if (total <= 0) {
        Text("Chưa có bài học để đo tiến độ")
        return
    }
    val safeCompleted = completed.coerceIn(0, total)

    Box(
        modifier = Modifier
            .size(160.dp, 32.dp)
            .semantics {
                progressBarRangeInfo = ProgressBarRangeInfo(
                    current = safeCompleted.toFloat(),
                    range = 0f..total.toFloat()
                )
            }
    ) {
        Text("Đã học " + safeCompleted + "/" + total + " bài")
    }
}
~~~

Ở ví dụ này, nội dung chỉ có `Text` để cho thấy semantics; trong sản phẩm thật có thể thay bằng thanh vẽ tùy biến. Nếu `total = 0`, thành phần hiển thị trạng thái **không có bài học** riêng, không khai báo tiến độ giả. Mốc trong `ProgressBarRangeInfo` và thông tin người dùng nghe phải **nhất quán**.

Khi tiến độ không xác định (`indeterminate`), đừng bịa phần trăm. Có thể dùng API chỉ báo không xác định của Material hoặc semantics trạng thái phù hợp. Nếu tiến độ nhảy quá thường xuyên, cần xem xét tần suất cập nhật để không tạo quá nhiều thông báo.

### Thông báo lỗi có ý nghĩa và có thể nhận ra

Ví dụ trường tiêu đề ghi chú bắt buộc nhập:

~~~kotlin
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.error
import androidx.compose.ui.semantics.semantics

@Composable
fun NoteTitleField(
    title: String,
    errorText: String?,
    onTitleChange: (String) -> Unit
) {
    OutlinedTextField(
        value = title,
        onValueChange = onTitleChange,
        label = { Text("Tiêu đề ghi chú") },
        isError = errorText != null,
        supportingText = {
            if (errorText != null) Text(errorText)
        },
        modifier = Modifier.semantics {
            if (errorText != null) error(errorText)
        }
    )
}
~~~

`isError` có thể làm thay đổi giao diện và một phần semantics của TextField tùy component; `error(...)` bổ sung nội dung lỗi cụ thể để công nghệ hỗ trợ biết cách khắc phục. Đừng chỉ tô viền đỏ. Nhãn `"Tiêu đề ghi chú"` không được biến mất khi lỗi xuất hiện.

Khi cùng một thông báo lỗi vừa ở supporting text vừa ở `error`, cần **kiểm tra bằng TalkBack để tránh đọc trùng**. Nếu component Material hiện hành đã cung cấp semantics lỗi cần thiết, có thể không cần tự thêm đầy đủ vào modifier ngoài.

### Vùng thông báo thay đổi

Đối với trạng thái quan trọng nhưng không cần chuyển focus, `liveRegion` có thể đề nghị công nghệ hỗ trợ thông báo khi nội dung thay đổi:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics

@Composable
fun SaveStatusMessage(message: String) {
    Text(
        text = message,
        modifier = Modifier.semantics {
            liveRegion = LiveRegionMode.Polite
        }
    )
}
~~~

`Polite` phù hợp cho thông báo không khẩn cấp như “Đã lưu trên thiết bị”. Nó **không bảo đảm** mọi dịch vụ sẽ đọc đúng một lần; cũng không phải hàng đợi thông báo đáng tin cậy. Chỉ áp dụng cho một vùng trạng thái ổn định, tránh cập nhật nội dung liên tục. Với lỗi nghiêm trọng cần người dùng quyết định, hiển thị một thông báo/đối thoại có thao tác rõ ràng và quản lý focus phù hợp.

## 9. Gộp semantics: một mục hay nhiều mục khi điều hướng?

Một hàng danh sách gồm tiêu đề, mô tả và mốc ngày có thể được TalkBack đọc thành ba mục riêng nếu không được gộp. Điều đó buộc người dùng phải vuốt qua quá nhiều mục.

Có thể nhóm các thành phần liên quan:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.semantics

@Composable
fun NoteSummary(
    title: String,
    lessonName: String,
    updatedLabel: String
) {
    Column(
        modifier = Modifier.semantics(
            mergeDescendants = true
        ) {}
    ) {
        Text(title)
        Text("Bài: " + lessonName)
        Text("Cập nhật: " + updatedLabel)
    }
}
~~~

Nhờ `mergeDescendants = true`, các thông tin thuộc cùng một mục có thể được trình bày thành một đơn vị ngữ nghĩa. Tuy nhiên, **không gộp vô điều kiện các điều khiển tương tác độc lập**. Nếu hàng có nút “Mở”, nút “Ghim” và nút “Xóa” với những hành động khác nhau, gộp toàn bộ có thể khiến một hoặc nhiều hành động khó truy cập. Một số descendant có `clickable` sẽ tự tạo ranh giới merge riêng, không phải lúc nào cũng bị nhập vào parent.

### Merged tree và unmerged tree

Compose cung cấp hai cách nhìn semantics:

- **Merged tree**: áp dụng quy tắc gộp, tiện để kiểm thử hành vi của thành phần như một mục duy nhất; framework kiểm thử Compose sử dụng cây này **theo mặc định**.
- **Unmerged tree**: giữ nhiều node con hơn để điều tra nguồn thông tin. Dịch vụ hỗ trợ có thể sử dụng cây và quy tắc gộp của riêng mình, nên kết quả TalkBack không nhất thiết giống nguyên văn bản in cây merged.

Trong UI test:

~~~kotlin
rule.onRoot().printToLog("MERGED_TREE")
rule.onRoot(useUnmergedTree = true).printToLog("UNMERGED_TREE")
~~~

`rule` ở đây là `ComposeTestRule` trong một bài kiểm thử UI. Nếu một matcher không tìm thấy `Text` con, trước tiên kiểm tra có phải semantics của nó đã được gộp vào nút cha hay không; không vội sửa UI chỉ vì test mặc định không tìm được node con.

## 10. clearAndSetSemantics và ẩn thông tin dư thừa

`Modifier.clearAndSetSemantics` cho phép **xóa/ghi đè** semantics của một nhánh. API này mạnh và phải dùng thận trọng: nó có thể che toàn bộ semantic properties của thành phần con đối với công nghệ hỗ trợ, autofill và công cụ kiểm thử.

Ví dụ một hình biểu diễn chỉ số học tập bằng các ký hiệu trang trí, không có thành phần tương tác bên trong:

~~~kotlin
import androidx.compose.foundation.layout.Row
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription

@Composable
fun FiveLessonProgress(completed: Int) {
    val normalized = completed.coerceIn(0, 5)

    Row(
        modifier = Modifier.clearAndSetSemantics {
            contentDescription =
                "Đã hoàn thành " + normalized + " trên 5 bài"
        }
    ) {
        repeat(5) { index ->
            Text(if (index < normalized) "■" else "□")
        }
    }
}
~~~

Người nhìn thấy năm biểu tượng; công nghệ hỗ trợ nhận **một mô tả có ý nghĩa** thay vì năm ký tự. Đây là trường hợp hợp lý vì nhánh bên trong **chỉ mang tính minh họa**. Không áp dụng `clearAndSetSemantics {}` rỗng lên cả form chứa TextField hoặc Button; làm vậy có thể xóa nhãn, trạng thái và hành động cần thiết.

Với phần tử **trang trí thuần túy**, lựa chọn đơn giản thường là `Icon(contentDescription = null)`. Ở các phiên bản Compose có API `hideFromAccessibility()`, có thể dùng `Modifier.semantics { hideFromAccessibility() }` khi cần loại một nội dung dư thừa khỏi dịch vụ hỗ trợ nhưng vẫn giữ semantics cho những mục đích khác như kiểm thử. Kiểm tra khả năng hỗ trợ của phiên bản Compose trong dự án.

## 11. Hành động tùy chỉnh: xóa bằng menu thay vì cử chỉ khó tiếp cận

Động tác vuốt để xóa một ghi chú có thể khó thực hiện bằng TalkBack, Switch Access hoặc thao tác điều khiển thay thế. Nếu ứng dụng có cử chỉ vuốt, hãy cung cấp **một đường thao tác tương đương** như nút xóa có nhãn hoặc `customActions` trên hàng.

~~~kotlin
import androidx.compose.foundation.clickable
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.semantics

@Composable
fun NoteRowWithActions(
    title: String,
    onOpen: () -> Unit,
    onRequestDelete: () -> Unit
) {
    Text(
        text = title,
        modifier = Modifier
            .clickable(
                role = Role.Button,
                onClickLabel = "Mở ghi chú",
                onClick = onOpen
            )
            .semantics {
                customActions = listOf(
                    CustomAccessibilityAction(
                        label = "Yêu cầu xóa ghi chú",
                        action = {
                            onRequestDelete()
                            true
                        }
                    )
                )
            }
    )
}
~~~

`CustomAccessibilityAction` thêm thao tác vào menu hành động của dịch vụ hỗ trợ. Giá trị trả về `true` báo rằng action đã được **tiếp nhận/xử lý theo hợp đồng tương tác**, không có nghĩa dữ liệu đã xóa khỏi Room. Với thao tác phá hủy, `onRequestDelete` nên mở xác nhận hoặc chuyển tới ViewModel xử lý có kiểm soát; không xóa dữ liệu từ một callback chỉ nhằm thông báo trạng thái.

Các hành động tùy chỉnh có thể bổ sung chức năng, nhưng không thay thế mọi cách tương tác dễ nhìn. Người dùng không bật công nghệ hỗ trợ cũng cần đường truy cập rõ ràng tới thao tác quan trọng, ví dụ nút hoặc menu hơn là chỉ vuốt ẩn.

## 12. Tiêu đề, vùng nội dung và thứ tự đọc

Một màn sửa ghi chú có cấu trúc tiêu đề, thông tin bài học, form và nút lưu. Công nghệ hỗ trợ cần giúp người dùng định hướng:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics

@Composable
fun NoteEditorHeading(noteTitle: String) {
    Column {
        Text(
            text = "Chỉnh sửa ghi chú",
            modifier = Modifier.semantics { heading() }
        )
        Text("Ghi chú: " + noteTitle)
    }
}
~~~

`heading()` đánh dấu tiêu đề có cấu trúc; một số dịch vụ hỗ trợ cho phép người dùng chuyển nhanh giữa các heading. Đừng đánh dấu mọi dòng to hoặc đậm thành heading nếu chúng không thật sự đóng vai trò chia khu vực nội dung.

Với màn rộng có **list pane và detail pane**, cần quan tâm **thứ tự điều hướng**. Mặc định thường theo cấu trúc giao diện, nhưng bố cục nhiều cột, chồng lớp hoặc nút nổi có thể làm thứ tự đọc khó đoán. Khi thật sự cần, Compose có `isTraversalGroup` và `traversalIndex` để định hướng thứ tự trong một nhóm. Ưu tiên bố cục có thứ tự logic trước; chỉ tự chỉnh chỉ số khi kiểm thử thực tế phát hiện vấn đề.

**Phân biệt accessibility focus và keyboard focus:** Thay đổi semantics order không tự đảm bảo focus bằng bàn phím/D-pad hợp lý. Nếu ứng dụng hỗ trợ bàn phím, cần thử riêng Tab/Shift+Tab, Enter/Space, vùng chạm và focus của TextField.

## 13. Dữ liệu Flow, Room và WorkManager phải phản ánh vào semantics

Một ứng dụng ghi chú offline-first có hai lớp thông tin:

- **State nghiệp vụ:** bản ghi đã được Room commit, còn thay đổi chờ đồng bộ, có lỗi lưu, WorkManager đã được lên lịch hay hoàn tất theo xác nhận.
- **State trình bày:** văn bản, icon, role và semantics để người dùng hiểu trạng thái nghiệp vụ đó.

~~~mermaid
flowchart TD
    A["Người dùng chọn Lưu"] --> B["ViewModel gọi Repository"]
    B --> C["Room lưu ghi chú và trạng thái chờ đồng bộ"]
    C --> D["Room Flow cập nhật"]
    D --> E["ViewModel StateFlow"]
    E --> F["Compose UI"]
    F --> G["Semantics: nhãn, role, stateDescription"]
    C --> H["WorkManager đọc hàng đợi bền vững"]
    H --> I["Server xác nhận hoặc lỗi"]
    I --> J["Repository cập nhật Room"]
    J --> D
~~~

Compose có thể thu thập luồng trạng thái theo vòng đời:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteSyncScreen(viewModel: NoteSyncViewModel) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    AccessibleNoteRow(
        note = uiState.note,
        onOpen = viewModel::openNote
    )

    Text("Trạng thái hiện tại: " + uiState.statusMessage)
}
~~~

Ví dụ giả định ViewModel của dự án khai báo `uiState` có `note: NoteRowUiState`, `statusMessage: String` và hàm `openNote()`. Hãy xem đây là hợp đồng tích hợp, không phải class ViewModel đã được xây dựng trong bài. `collectAsStateWithLifecycle` yêu cầu thư viện `androidx.lifecycle:lifecycle-runtime-compose`.

**Trạng thái thay đổi là đầu vào của semantics**, nên khi ViewModel đổi từ `SavedOffline` sang `Synced`, `stateDescription` tương ứng được tạo lại. Nhưng TalkBack không nhất thiết phải đọc mọi lần cập nhật tự động, và điều đó thường không nên xảy ra khi có nhiều worker đồng bộ ngắn. Người dùng phải có khả năng **focus vào mục và nghe lại trạng thái hiện tại** khi cần.

Không đưa mã truy cập, token, ghi chú riêng tư hoặc nội dung nhạy cảm vào log semantics/test log không kiểm soát; nhiều công cụ hỗ trợ/kiểm thử có thể đọc các nội dung này theo chính quyền truy cập của chúng. Thông tin cần thiết cho người dùng vẫn phải được hiển thị theo đúng phân quyền ứng dụng.

## 14. Kiểm thử semantics tự động với Compose UI Test

Kiểm thử tự động nên xác minh **cây semantics thực tế**, không chỉ vị trí pixel. Dùng `createComposeRule`, `onNode...` và matcher theo `SemanticsProperties`.

### Kiểm thử vai trò và trạng thái của PinNoteToggle

Đầu tiên, ở call site, thêm `testTag` **chỉ để định vị node trong test**:

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

@Composable
fun TaggedPinToggle(
    pinned: Boolean,
    onPinnedChange: (Boolean) -> Unit
) {
    PinNoteToggle(
        pinned = pinned,
        onPinnedChange = onPinnedChange,
        modifier = Modifier.testTag("pin_note_toggle")
    )
}
~~~

`testTag` giúp test tìm node, **không thay thế** nhãn dành cho TalkBack. Một ID kỹ thuật như `"pin_note_toggle"` không có nghĩa là tên chức năng phải đọc cho người dùng.

~~~kotlin
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.SemanticsMatcher
import org.junit.Rule
import org.junit.Test

class PinNoteSemanticsTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun toggleHasRoleStateAndAction() {
        var pinned by mutableStateOf(false)

        rule.setContent {
            TaggedPinToggle(
                pinned = pinned,
                onPinnedChange = { pinned = it }
            )
        }

        val toggle = rule.onNodeWithTag("pin_note_toggle")
        toggle
            .assert(
                SemanticsMatcher.expectValue(
                    SemanticsProperties.Role,
                    Role.Switch
                )
            )
            .assert(
                SemanticsMatcher.expectValue(
                    SemanticsProperties.StateDescription,
                    "Chưa ghim"
                )
            )
            .assertIsOff()

        toggle.performClick()

        rule.onNodeWithTag("pin_note_toggle")
            .assertIsOn()
            .assert(
                SemanticsMatcher.expectValue(
                    SemanticsProperties.StateDescription,
                    "Đã ghim"
                )
            )
    }
}
~~~

Test này kiểm tra **vai trò công tắc**, **mô tả trạng thái trước/sau** và **hành động chuyển đổi**. Trường hợp thực tế phải kiểm thử các chuỗi lấy từ resource theo ngôn ngữ test; nếu ứng dụng dùng tiếng Việt nhưng thiết bị chạy tiếng Anh, điều kiện assert văn bản phải tương ứng với locale được thiết lập trong test.

### Kiểm thử nút xóa có mô tả

~~~kotlin
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import org.junit.Rule
import org.junit.Test

class DeleteNoteSemanticsTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun deleteButtonIsNamedAndClickable() {
        rule.setContent {
            DeleteNoteButton(onRequestDelete = {})
        }

        rule.onNodeWithContentDescription("Xóa ghi chú")
            .assertHasClickAction()
    }
}
~~~

Đoạn kiểm thử dựa trên hành vi **gộp semantics** thông thường của `IconButton` và `Icon`. Nếu một test không tìm được node ở merged tree, kiểm tra `onRoot().printToLog(...)` và `useUnmergedTree = true` trước khi thay đổi matcher. Không nên gắn `contentDescription` lặp ở cả cha và con chỉ để làm test xanh.

### Cần kiểm tra gì ngoài test code?

| Hạng mục | Kiểm chứng |
| --- | --- |
| Label | Nút biểu tượng có tên hiểu được; icon trang trí không bị đọc dư |
| Role | Nút, switch, checkbox, tab đúng kiểu tương tác |
| State | Ghim/bỏ ghim, chọn/chưa chọn, lưu offline/chờ đồng bộ đúng dữ liệu |
| Action | Có thể kích hoạt bằng công nghệ hỗ trợ, không chỉ nhờ cử chỉ vuốt |
| Merge | Một hàng được đọc gọn, không che các nút độc lập |
| Heading | Có thể điều hướng giữa các tiêu đề thực sự |
| Error | Có thông báo lỗi cụ thể, không chỉ màu sắc |
| Dynamic update | Trạng thái sau Save hoặc sync được focus và đọc lại |
| Locale | Chuỗi dễ hiểu bằng tiếng Việt/ngôn ngữ đang chọn |
| Responsive | Trên màn rộng, thứ tự list–detail vẫn logic |

**Không chỉ tin vào test framework.** Cây semantics cho test và cách dịch vụ hỗ trợ trình bày không hoàn toàn giống nhau. Test tự động xác nhận thuộc tính, còn kiểm thử TalkBack thật xác nhận **trải nghiệm đọc và thao tác**.

## 15. Kiểm thử thủ công với TalkBack và công cụ tiếp cận

Trên thiết bị hoặc emulator có TalkBack và các dịch vụ hỗ trợ cần thiết:

1. Bật **TalkBack** trong Settings → Accessibility (tên mục thay đổi theo phiên bản Android). Mở danh sách ghi chú.
2. Vuốt để chuyển accessibility focus qua các mục; kiểm tra **tên**, **vai trò**, **trạng thái** và hướng dẫn hành động. Một hàng được gộp không nên đọc trùng nội dung.
3. Mở một ghi chú bằng thao tác TalkBack, không chỉ bằng chạm trực tiếp.
4. Chuyển trạng thái ghim. Xác minh hệ thống cho biết đã ghim/chưa ghim và thao tác đảo trạng thái vẫn hoạt động.
5. Yêu cầu xóa một ghi chú. Kiểm tra có đường thao tác tương đương cử chỉ vuốt và hộp thoại xác nhận không bị bỏ qua.
6. Sửa rồi Save khi offline. Xác minh trạng thái **“Đã lưu trên thiết bị, chờ đồng bộ”** khác **“Đã đồng bộ”**; khi mạng trở lại và Repository xác nhận thành công, đọc lại trạng thái.
7. Thử trường nhập tiêu đề rỗng; kiểm tra cách người dùng tiếp cận nội dung lỗi và có thể sửa lỗi mà không phải đoán màu đỏ.
8. Thử chữ phóng lớn, thay đổi kích thước cửa sổ và chế độ hai pane. Kiểm tra thứ tự đọc, focus và các nút không bị che hoặc biến mất.

Bổ sung **Switch Access**, **Voice Access** và bàn phím vật lý nếu ứng dụng hướng đến những nhóm sử dụng tương ứng. Các công cụ có thể có chiến lược focus/giọng đọc khác nhau. Dùng **Accessibility Scanner** và **Layout Inspector** làm nguồn phát hiện vấn đề, nhưng chúng không thay thế thử nghiệm luồng người dùng thực tế. Thêm kiểm tra **kích thước vùng chạm, tương phản và scaling chữ**: semantics tốt không bù được nút quá nhỏ hoặc giao diện bị cắt.

## 16. Lỗi thường gặp

| Lỗi | Vì sao ảnh hưởng người dùng | Cách sửa |
| --- | --- | --- |
| `Icon(contentDescription = null)` trên nút chỉ có icon | Không có tên cho thao tác | Gắn mô tả hành động có ý nghĩa cho icon hoặc button đúng cách |
| Đặt mô tả “Hình thùng rác” thay vì “Xóa ghi chú” | Diễn đạt hình thức, không giải thích thao tác | Viết mô tả theo chức năng |
| Ghi `contentDescription` trên Button đã có Text giống hệt | Dễ trùng hoặc ghi đè nhãn phù hợp | Dùng semantics mặc định khi đủ |
| Đặt `role = Button` lên Text nhưng không có click | Được mô tả là nút nhưng không thực sự kích hoạt | Dùng `clickable`/`Button` có hành động |
| Chỉ đổi màu switch khi bật | Không có thông tin trạng thái qua semantics | Dùng `toggleable`/`Switch` và trạng thái phù hợp |
| Dùng `stateDescription = "Nhấn để ghim"` | Nhầm hướng dẫn với trạng thái hiện tại | Mô tả “Đã ghim/Chưa ghim”, để action biểu diễn thao tác |
| Mọi mục đều `mergeDescendants = true` | Có thể che hoặc làm khó tiếp cận nút con | Chỉ gộp những thành phần tạo một đơn vị logic |
| `clearAndSetSemantics {}` trên cả form | Xóa nhãn, giá trị, lỗi và action của input | Dùng rất hạn chế, không che thành phần tương tác |
| Chỉ cho phép vuốt để xóa | Một số người dùng không thực hiện được cử chỉ | Cung cấp nút/menu hoặc `customActions` |
| Đọc mọi cập nhật tiến độ thành live region | Phát âm liên tục, gây nhiễu | Giới hạn thông báo tự động; giữ trạng thái có thể truy cập khi focus |
| Dùng `testTag` làm tên người dùng | ID kỹ thuật khó hiểu, không bản địa hóa | Dùng nhãn thực tế và string resources |
| Báo “Đã đồng bộ” khi mới enqueue WorkManager | Thông tin sai, người dùng tin dữ liệu đã lên server | Phân biệt lưu Room, chờ mạng và xác nhận server |
| Chỉ chạy unit test semantics | Không kiểm chứng TalkBack/Voice Access thực | Test tự động kết hợp kiểm thử hỗ trợ thủ công |

## 17. Bài thực hành: ghi chú có ghim và đồng bộ ngoại tuyến

**Tình huống:** Ứng dụng học Android có một hàng trong danh sách ghi chú:

- `id = "note-24"`, tiêu đề **“Room và WorkManager”**.
- `pinned = false` lúc mở màn.
- Trạng thái lưu ban đầu là **SavedOffline**: bản ghi đã lưu trong Room nhưng chưa xác nhận đồng bộ server.
- Hàng có hành động **Mở ghi chú**; người học có thể **Ghim/Bỏ ghim** và **Yêu cầu xóa**.
- Khi WorkManager và Repository xác nhận đồng bộ xong, trạng thái đổi thành **Synced**.
- Ứng dụng hỗ trợ TalkBack và giao diện tiếng Việt.

**Yêu cầu:**

1. Xác định **role, nhãn, trạng thái và action** cho hàng ghi chú, công tắc ghim và hành động xóa.
2. Viết hoặc sửa một Composable dùng `Modifier.toggleable` để trạng thái ghim được đọc là “Chưa ghim” rồi “Đã ghim”.
3. Khi hàng có tiêu đề và trạng thái đồng bộ, chọn nơi dùng `stateDescription`. Không lặp thông tin nhãn.
4. Nếu người dùng chỉ có cách **vuốt trái để xóa**, đề xuất đường thao tác tương đương.
5. Sau khi chuyển `SavedOffline → Synced`, kiểm tra UI và TalkBack thấy hai trạng thái khác nhau. Có nên thông báo chủ động mọi bước WorkManager chạy không?
6. Viết ít nhất **hai phép kiểm thử**: một test toggle ghim và một test nút xóa có mô tả hành động.

### Tự đối chiếu

| Thành phần | Vai trò | Nhãn | Trạng thái | Hành động |
| --- | --- | --- | --- | --- |
| Hàng ghi chú | Button nếu toàn hàng mở chi tiết | “Room và WorkManager” | “Đã lưu trên thiết bị, chờ đồng bộ” | Mở ghi chú |
| Công tắc ghim | Switch | “Ghim ghi chú” | “Chưa ghim” → “Đã ghim” | Đổi trạng thái ghim |
| Xóa | Button hoặc custom accessibility action | “Yêu cầu xóa ghi chú Room và WorkManager” | Không cần trạng thái bật/tắt | Mở xác nhận xóa |
| Sau đồng bộ | Giữ vai trò/nhãn hàng | Tiêu đề vẫn vậy | “Đã đồng bộ” | Mở ghi chú |

Dùng `PinNoteToggle` ở mục 5 và test ở mục 14 để xác minh role/trạng thái. Dùng `DeleteNoteButton` hoặc `CustomAccessibilityAction` để cung cấp thao tác xóa ngoài vuốt. Trạng thái đồng bộ lấy từ **Room/Repository → StateFlow → Compose**, không đặt cố định `"Đã đồng bộ"` khi mới gọi enqueue WorkManager. **Không cần** đọc lên mọi phần trăm hoặc mỗi lần retry; để người dùng có thể focus và nghe lại trạng thái hiện tại, thông báo chủ động chỉ khi có giá trị thực tế.

**Bài mở rộng:** Khi chuyển từ một khung danh sách sang hai khung danh sách–chi tiết trên tablet, hãy kiểm tra thứ tự focus và nhãn hàng đang chọn. Thiết kế bộ kiểm thử đảm bảo TalkBack không bị buộc đi qua mọi ký tự trang trí hoặc đi vào các thành phần chi tiết đã bị ẩn.

## 18. Tài liệu chính thức

- [Android Developers — Semantics](https://developer.android.com/develop/ui/compose/accessibility/semantics): `Role`, `stateDescription`, tiêu đề, tiến độ, lỗi và custom actions.
- [Android Developers — API defaults for accessibility](https://developer.android.com/develop/ui/compose/accessibility/api-defaults): semantics mặc định của Material/Foundation.
- [Android Developers — Merging and clearing](https://developer.android.com/develop/ui/compose/accessibility/merging-clearing): `mergeDescendants`, `clearAndSetSemantics` và ẩn thông tin trang trí.
- [Android Developers — Custom accessibility actions](https://developer.android.com/develop/ui/compose/accessibility/semantics#custom-actions): cung cấp hành động tương đương thao tác khó.
- [Android Developers — Modify traversal order](https://developer.android.com/develop/ui/compose/accessibility/traversal): nhóm điều hướng và thứ tự đọc.
- [Android Developers — Principles for improving app accessibility](https://developer.android.com/guide/topics/ui/accessibility/principles): tên thành phần, tương tác và hỗ trợ công nghệ tiếp cận.
- [Android Developers — Accessibility in Jetpack Compose codelab](https://developer.android.com/codelabs/jetpack-compose-accessibility): bài thực hành quan sát TalkBack/semantics.
- [Android Developers — Compose testing](https://developer.android.com/develop/ui/compose/testing): UI tests và semantics matcher.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): cập nhật trạng thái giao diện qua luồng.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): lưu Room và đồng bộ bền vững bằng WorkManager.

**Ghi nhớ:** Một giao diện tiếp cận được phải truyền đúng **loại thành phần**, **tên có ý nghĩa**, **trạng thái thực tế** và **hành động khả dụng**. Compose Material/Foundation đã cung cấp nhiều semantics mặc định; hãy bổ sung `contentDescription`, `stateDescription` và `Modifier.semantics` có chủ đích, gộp hoặc xóa semantics thật cẩn trọng, rồi **kiểm tra cả cây semantics lẫn trải nghiệm TalkBack thật**. Với trạng thái ghi chú offline, semantics phải phản ánh dữ liệu từ **Room/ViewModel/StateFlow** và xác nhận đồng bộ thật của **WorkManager/server**, không chỉ phản ánh màu sắc hay kỳ vọng của lập trình viên.
