# Chọn chuyển động để giải thích thay đổi trạng thái

Trong ứng dụng Android xây dựng bằng **Kotlin và Jetpack Compose**, một ghi chú có thể được mở rộng, ghim, lưu xuống Room, đồng bộ lên máy chủ hoặc xóa khỏi danh sách. Những thay đổi này không chỉ làm giao diện khác đi: chúng còn cần giúp người dùng hiểu **điều gì vừa xảy ra và kết quả hiện tại là gì**. Chuyển động (*motion*) hữu ích khi nó giải thích sự liên tục giữa hai trạng thái, thu hút sự chú ý đúng lúc hoặc giảm cảm giác nội dung đổi đột ngột.

Tuy nhiên, không phải thay đổi state nào cũng nên có animation. Chuyển động quá nhiều, kéo dài hoặc không có ý nghĩa có thể làm người dùng khó tập trung, gây khó chịu cho người nhạy cảm với chuyển động và khiến lỗi dữ liệu bị che khuất. Bài học thuộc chương **Chuyển động giao diện** này hướng dẫn chọn hiệu ứng dựa trên **ngữ nghĩa của trạng thái**, rồi triển khai bằng các API Compose phù hợp. Kiến trúc ví dụ giữ ViewModel/`StateFlow` quản lý UI state, Room lưu dữ liệu cục bộ và WorkManager xử lý đồng bộ nền khi cần.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao animation nên truyền đạt một thay đổi trạng thái thay vì chỉ trang trí giao diện.
2. Chọn giữa `AnimatedVisibility`, `animateContentSize`, `animate*AsState`, `AnimatedContent`, `Crossfade` và animation của danh sách theo mục đích sử dụng.
3. Tách **trạng thái nghiệp vụ** khỏi **trạng thái trình bày** và kích hoạt animation từ state thay vì từ side effect chạy trong body Composable.
4. Thiết kế chuyển động có thể hiểu được cho ghi chú đang mở rộng, được ghim, đang lưu, lưu thành công/lỗi và danh sách đổi thứ tự.
5. Kiểm tra animation ở nhiều trạng thái, với cỡ chữ lớn, hiệu năng thiết bị thực và người dùng muốn giảm chuyển động.

**Giả định:** ví dụ dùng Jetpack Compose, Material 3, các API animation/foundation tương ứng và một ứng dụng ghi chú. Thời lượng trong bài là **giá trị minh họa cần thử nghiệm**, không phải quy tắc cứng của Material Design hay yêu cầu bắt buộc cho mọi thiết bị.

## 2. Bắt đầu từ câu hỏi “người dùng cần hiểu điều gì?”

Một animation tốt có thể thực hiện một hoặc nhiều nhiệm vụ:

- **Chỉ ra quan hệ nhân quả:** người dùng nhấn “Xem thêm”, phần mô tả mở rộng ngay dưới tiêu đề thay vì xuất hiện từ vị trí không liên quan.
- **Duy trì sự liên tục:** một thẻ ghi chú thay đổi chiều cao, các thẻ phía dưới dịch chuyển mượt để người dùng không mất vị trí đọc.
- **Nhấn mạnh trạng thái mới:** màu nền hoặc dấu ghim thay đổi nhẹ để cho thấy ghi chú đã được ghim.
- **Giải thích thay thế nội dung:** nhãn “Đang lưu” chuyển thành “Đã lưu trên thiết bị” khi Room xác nhận lưu thành công.
- **Giữ định hướng:** khi danh sách đổi thứ tự, các mục dịch chuyển để người dùng vẫn nhận ra ghi chú trước đó.

Ngược lại, hiệu ứng phóng to/thu nhỏ liên tục chỉ để gây chú ý không giải thích thêm trạng thái; một vòng quay không có điểm kết thúc cũng không phải bằng chứng công việc đang tiến triển. Chuyển động cần đi kèm **nhãn trạng thái hoặc tín hiệu phi chuyển động**, đặc biệt đối với loading và lỗi.

| Tình huống trong app ghi chú | Thông điệp muốn truyền đạt | Chuyển động nên cân nhắc | Khi nào không cần |
| --- | --- | --- | --- |
| Nhấn “Xem thêm” để hiện nội dung | Phần mới thuộc cùng thẻ ghi chú. | Mở/đóng theo trục dọc, fade nhẹ hoặc kích thước thay đổi. | Nội dung ngắn, không có nguy cơ gây giật bố cục; hiển thị tức thì vẫn rõ ràng. |
| Bật/tắt ghim | Thuộc tính của cùng ghi chú đã đổi. | Nội suy màu nền/icon trong thời gian ngắn. | Trạng thái mới đã được biểu thị rõ bằng nhãn, nhất là khi người dùng giảm chuyển động. |
| Bắt đầu lưu → đã lưu/lỗi | Hệ thống đã đổi trạng thái công việc. | Thay nhãn theo fade ngắn; loading indicator khi thật sự có chờ. | Lưu gần như tức thì: không tạo delay giả để ép hiện spinner. |
| Ghi chú xuất hiện/biến mất | Một mục đã vào hoặc ra vùng hiển thị. | `AnimatedVisibility` nếu phần tử vẫn được giữ trong composition đủ để chạy exit; animation item phù hợp của Lazy list. | Dữ liệu bị xóa lập tức khỏi nguồn danh sách: không có phần tử để chạy exit như mong đợi. |
| Sắp xếp ghi chú đã ghim lên đầu | Các mục **đổi vị trí**, không biến thành mục mới. | Animation vị trí trong `LazyColumn` với key ổn định. | Danh sách nhỏ hoặc thay đổi cần phản ánh ngay, không gây mất định hướng. |
| Xóa quan trọng hoặc đồng bộ thất bại | Có kết quả cần quyết định tiếp theo. | Snackbar/hộp thoại hoặc thông điệp lỗi rõ ràng; animation chỉ hỗ trợ. | Không dùng animation thay cho cơ chế hoàn tác, xác nhận và lưu dữ liệu. |

## 3. State thay đổi trước, motion diễn giải sau

Trong Compose, motion thường được mô tả bằng **giá trị đích** thay vì lập trình từng frame. Người dùng phát sự kiện, nơi sở hữu state quyết định trạng thái mới, Compose quan sát state rồi animation nội suy giữa trạng thái cũ và mới.

```text
Người dùng nhấn Ghim
        │ onPinRequested(noteId)
        ▼
ViewModel / Repository xác định trạng thái mới
        │
        ├── Room lưu isPinned (nếu theo chính sách lưu của app)
        │
        └── StateFlow<NotesUiState> phát danh sách ghi chú mới
                        │
                        ▼
               Compose recompose
                        │
                        ▼
             màu nền/icon chuyển nhẹ
                        │
                        ▼
       UI cuối cùng phản ánh state mới
```

**Không dùng hoàn tất animation làm bằng chứng ghi dữ liệu thành công.** Nếu bật ghim có yêu cầu lưu, một animation đạt màu đích không đảm bảo Room hay máy chủ đã commit. Cần chọn chính sách cụ thể: UI chỉ đổi sau khi lưu được xác nhận, hoặc UI đổi lạc quan (*optimistic update*) nhưng có cơ chế báo lỗi/hoàn tác khi lưu thất bại. Nếu có WorkManager đồng bộ khi offline, trạng thái **đã lưu trên thiết bị** và **đã đồng bộ lên server** phải được phân biệt.

### 3.1. Hai nhóm state không có cùng chủ sở hữu

| State | Ví dụ | Nơi sở hữu hợp lý |
| --- | --- | --- |
| **Nghiệp vụ, có thể cần lưu bền** | Ghi chú được ghim, nội dung đã lưu, trạng thái chờ đồng bộ. | Repository/Room và ViewModel trình bày qua UI state. |
| **Trình bày, tạm thời** | Thẻ đang mở rộng, tooltip có hiện không, có bật hiệu ứng không. | `remember`/`rememberSaveable` ở Composable hoặc state được hoist lên màn hình khi cần phối hợp. |
| **Trạng thái giao dịch** | Đang lưu, lưu thành công/lỗi. | ViewModel/repository theo kết quả thực; UI chỉ hiển thị và diễn giải. |

Không sao chép `isPinned` từ ViewModel sang `remember { mutableStateOf(isPinned) }` rồi chỉ animate bản sao: nếu Room phát kết quả mới, hai giá trị có thể lệch nhau. Với hiệu ứng thuộc tính, thường chỉ cần `animate*AsState(targetValue = ...)` đọc trực tiếp từ `isPinned` hiện tại; Compose giữ giá trị nội suy bên trong animation mà không tạo nguồn sự thật nghiệp vụ thứ hai.

## 4. Chọn API Compose theo loại thay đổi

### 4.1. `animate*AsState`: một thuộc tính đổi giá trị

Khi màu, độ trong suốt, kích thước, khoảng cách hoặc góc xoay có **một giá trị đích** phụ thuộc state, các hàm như `animateColorAsState`, `animateFloatAsState`, `animateDpAsState` thường đủ dùng:

```kotlin
@Composable
fun PinStateColor(isPinned: Boolean) {
    val background by animateColorAsState(
        targetValue = if (isPinned) {
            MaterialTheme.colorScheme.secondaryContainer
        } else {
            MaterialTheme.colorScheme.surfaceVariant
        },
        animationSpec = tween(durationMillis = 180),
        label = "pinBackground"
    )

    Surface(color = background) {
        Text(if (isPinned) "Đã ghim" else "Chưa ghim")
    }
}
```

Khi `isPinned` đổi, Compose nội suy từ màu đang hiển thị tới màu mới. Nếu người dùng đổi liên tiếp, animation có thể chuyển sang target mới từ giá trị nội suy hiện thời. Trạng thái thật vẫn là boolean do caller cung cấp. Với thuộc tính quan trọng, không chỉ dựa vào màu sắc: nhãn **“Đã ghim”/“Chưa ghim”** giúp người dùng không phân biệt màu vẫn hiểu kết quả.

**Dùng khi:** một vài thuộc tính độc lập thay đổi; không cần tạo/hủy vùng nội dung. **Tránh:** khởi chạy timer hoặc coroutine riêng chỉ để cập nhật mỗi frame.

### 4.2. `AnimatedVisibility`: phần nội dung xuất hiện hoặc biến mất

Khi bấm “Xem thêm” để hiện đoạn mô tả, `AnimatedVisibility` phù hợp vì trạng thái chính là **có/không hiển thị một khối**:

```kotlin
@Composable
fun ExpandableExcerpt(expanded: Boolean, text: String) {
    AnimatedVisibility(
        visible = expanded,
        enter = fadeIn(animationSpec = tween(140)) + expandVertically(),
        exit = shrinkVertically() + fadeOut(animationSpec = tween(120)),
        label = "noteExcerpt"
    ) {
        Text(text)
    }
}
```

`AnimatedVisibility` giữ nội dung đủ để chạy exit khi đổi `visible` từ `true` sang `false`, rồi loại khỏi composition khi hiệu ứng kết thúc. Điều kiện này **không còn đúng** nếu chính parent xóa hẳn `ExpandableExcerpt` khỏi cây Compose cùng lúc: composable và trạng thái chuyển tiếp của nó đã bị tháo ra.

**Dùng khi:** một khối thông tin có ngữ nghĩa hiện/ẩn. Với nội dung cực ngắn hoặc khi cần giảm chuyển động, hiển thị điều kiện `if (expanded) { Text(...) }` vẫn có thể là lựa chọn đúng.

### 4.3. `Modifier.animateContentSize()`: chiều cao/chiều rộng của vùng đổi

Đôi khi chỉ cần làm dịu việc thẻ thay đổi kích thước. Có thể đặt `animateContentSize()` trên **container có kích thước thay đổi**:

```kotlin
@Composable
fun SizeAnimatingNote(title: String, excerpt: String, expanded: Boolean) {
    Column(
        modifier = Modifier.animateContentSize(),
        verticalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        Text(title, style = MaterialTheme.typography.titleMedium)
        if (expanded) {
            Text(excerpt)
        }
    }
}
```

Giới hạn kích thước từ parent vẫn có hiệu lực; animation không thể làm container vượt bố cục vô hạn theo ý muốn. Với `animateContentSize`, **thứ tự modifier** có thể ảnh hưởng vùng được đo và animated; nên đặt nó trước những modifier kích thước cố định theo khuyến nghị sử dụng API khi mục tiêu là animate thay đổi kích thước nội dung.

**Dùng khi:** nội dung đổi khiến kích thước container thay đổi và bạn cần phần tử xung quanh dịch chuyển êm. **Tránh:** áp nhiều animation kích thước chồng lên cùng một khối (ví dụ vừa `expandVertically` vừa `animateContentSize` ở nhiều cấp) nếu không có lợi ích trực quan rõ ràng; kiểm tra bố cục bằng mắt trên thiết bị.

### 4.4. `AnimatedContent` và `Crossfade`: một vùng thay nội dung khác

Khi vùng trạng thái lưu chuyển giữa `Idle`, `Saving`, `Saved`, `Error`, nên cho người dùng thấy **nội dung đang được thay thế**, không phải một mảng chữ nhảy không rõ nguyên nhân. `AnimatedContent` cho phép tùy chỉnh enter/exit và kích thước; `Crossfade` đơn giản hơn nếu chỉ cần nội dung cũ mờ đi, nội dung mới hiện lên:

```kotlin
@Composable
fun SaveStatusLabel(status: SaveStatus) {
    AnimatedContent(
        targetState = status,
        transitionSpec = {
            fadeIn(animationSpec = tween(180)) togetherWith
                fadeOut(animationSpec = tween(100))
        },
        label = "saveStatus"
    ) { targetStatus ->
        // Dùng targetStatus trong nội dung để transition gắn với state đích.
        Text(targetStatus.label())
    }
}

@Composable
fun CompactSaveStatus(status: SaveStatus) {
    Crossfade(targetState = status, label = "saveStatusCrossfade") { targetStatus ->
        Text(targetStatus.label())
    }
}
```

Điểm quan trọng với `AnimatedContent`: trong lambda nội dung, hãy sử dụng **`targetStatus` mà API cung cấp**; nếu luôn đọc một biến state ngoài lambda và bỏ qua `targetStatus`, animation có thể không giữ đúng nội dung cũ và mới khi chuyển trạng thái.

**Dùng khi:** cùng một vùng hiển thị các nội dung loại trừ nhau. `Crossfade` thường là lựa chọn đơn giản, ít chuyển động hơn; `AnimatedContent` phù hợp khi cần thêm hướng trượt hoặc cách biến đổi riêng. Tránh tổ hợp trượt/zoom mạnh cho thông báo lưu/lỗi chỉ vì API cho phép.

### 4.5. `updateTransition`: nhiều thuộc tính gắn với một trạng thái

Nếu cùng một state `expanded/collapsed` chi phối đồng thời độ cao vùng, độ trong suốt và màu nền, có thể dùng `updateTransition(targetState = ...)` để tổ chức các giá trị animation dựa trên **một target state**. Chỉ tăng độ phức tạp khi bạn thật sự cần các thuộc tính thay đổi phối hợp; nếu một màu nền đổi là đủ, `animateColorAsState` dễ đọc hơn.

### 4.6. Các item trong `LazyColumn` thay đổi vị trí

Với danh sách ghi chú, `LazyColumn` nên có **key ổn định**:

```kotlin
LazyColumn {
    items(items = notes, key = { it.id }) { note ->
        NoteRow(note = note)
    }
}
```

Key là **danh tính của ghi chú**, không phải vị trí trong danh sách. Khi một ghi chú được ghim và chuyển lên đầu, cùng ID giúp Compose nhận diện nó là **cùng mục đã đổi vị trí**. Các phiên bản Compose Foundation hỗ trợ API animation item như `Modifier.animateItem()`; tùy phiên bản thư viện, API hoặc tên cũ có thể khác. Chỉ dùng khi dự án có phiên bản hỗ trợ và kiểm tra cả thao tác thêm/xóa/sắp xếp; **không coi animation item là phương án lưu dữ liệu**.

Nếu bản ghi bị xóa lập tức khỏi list do Room phát state mới, `AnimatedVisibility` nằm **bên trong item vừa bị loại** không còn cơ hội chạy exit như dự kiến. Muốn biểu diễn xóa, có thể dùng animation item được hỗ trợ, hoặc thiết kế một trạng thái UI trung gian cho mục đang rời đi. Nhưng **không trì hoãn/rollback nghiệp vụ chỉ dựa vào việc animation hoàn tất**, vì animation có thể bị hủy khi màn hình bị tháo hoặc process bị dừng.

## 5. Chọn thời lượng và kiểu nội suy (*easing*) theo ý nghĩa

Không có một số mili giây áp dụng đúng cho mọi animation. Hãy chọn thời lượng theo mức thay đổi và khả năng đọc của người dùng:

| Biến đổi | Điểm xuất phát để thử nghiệm | Vì sao |
| --- | --- | --- |
| Màu/nhãn ghim | Khoảng 120–220 ms | Cần thấy phản hồi mà không làm chậm thao tác. |
| Hiện/ẩn mô tả ngắn | Khoảng 150–250 ms | Làm rõ quan hệ giữa dòng tiêu đề và mô tả. |
| Chuyển nhãn trạng thái lưu | Khoảng 100–200 ms | Đủ phân biệt trạng thái cũ/mới, không che thông báo. |
| Thay đổi kích thước thẻ | Khoảng 180–300 ms | Giữ liên tục vị trí khi các thẻ xung quanh dịch chuyển. |

Những khoảng trên là **giá trị minh họa cho bài tập**, không phải tiêu chuẩn cứng; thiết bị, kích thước nội dung, refresh rate và nhu cầu accessibility có thể khiến giá trị khác phù hợp hơn. Dùng `tween(durationMillis = ..., easing = ...)` khi muốn thời gian dự đoán được; `spring(...)` hữu ích với chuyển động cần phản ứng tự nhiên khi target thay đổi liên tiếp, nhưng cần thử để tránh cảm giác bật nảy quá mạnh.

Đặc biệt, **thời lượng animation không phải thời gian xử lý dữ liệu**. Đừng giả lập “đang đồng bộ” 500 ms bằng `delay` khi trạng thái WorkManager còn chưa biết; cũng đừng kéo dài quá trình lưu chỉ để chờ một transition hoàn tất.

## 6. Ví dụ Kotlin/Compose hoàn chỉnh: một thẻ ghi chú, nhiều ý nghĩa motion

Ví dụ dưới đây chạy **độc lập với Room và mạng** để quan sát chuyển động. Giao diện có nút mở rộng, ghim và bốn nút **mô phỏng** trạng thái lưu. Không có nút nào thực hiện `save()` thật; điều này giúp kiểm tra API animation trước khi ghép dữ liệu nghiệp vụ từ ViewModel.

```kotlin
package com.example.notes.ui

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.animation.togetherWith
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.tween
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

enum class SaveStatus { Idle, Saving, Saved, Error }

private fun SaveStatus.label(): String = when (this) {
    SaveStatus.Idle -> "Chưa lưu"
    SaveStatus.Saving -> "Đang lưu trên thiết bị"
    SaveStatus.Saved -> "Đã lưu trên thiết bị"
    SaveStatus.Error -> "Lưu lỗi — cần thử lại"
}

@Composable
fun MotionNoteCard(
    title: String,
    excerpt: String,
    pinned: Boolean,
    expanded: Boolean,
    saveStatus: SaveStatus,
    onPinnedChange: (Boolean) -> Unit,
    onExpandedChange: (Boolean) -> Unit,
    motionEnabled: Boolean,
    modifier: Modifier = Modifier
) {
    val cardColor by animateColorAsState(
        targetValue = if (pinned) MaterialTheme.colorScheme.secondaryContainer
                      else MaterialTheme.colorScheme.surfaceVariant,
        animationSpec = if (motionEnabled) tween(180) else snap(),
        label = "notePinnedColor"
    )

    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        color = cardColor
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text(title, style = MaterialTheme.typography.titleMedium)

            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TextButton(onClick = { onExpandedChange(!expanded) }) {
                    Text(if (expanded) "Thu gọn" else "Xem thêm")
                }
                TextButton(onClick = { onPinnedChange(!pinned) }) {
                    Text(if (pinned) "Bỏ ghim" else "Ghim")
                }
            }

            if (motionEnabled) {
                AnimatedVisibility(
                    visible = expanded,
                    enter = fadeIn(tween(140)) + expandVertically(),
                    exit = shrinkVertically() + fadeOut(tween(120)),
                    label = "noteDetailsVisibility"
                ) {
                    Text(excerpt, style = MaterialTheme.typography.bodyMedium)
                }
            } else if (expanded) {
                Text(excerpt, style = MaterialTheme.typography.bodyMedium)
            }

            if (motionEnabled) {
                AnimatedContent(
                    targetState = saveStatus,
                    transitionSpec = {
                        fadeIn(tween(180)) togetherWith fadeOut(tween(100))
                    },
                    label = "noteSaveStatus"
                ) { target ->
                    Text(target.label(), style = MaterialTheme.typography.labelMedium)
                }
            } else {
                Text(saveStatus.label(), style = MaterialTheme.typography.labelMedium)
            }
        }
    }
}

@Composable
fun NoteMotionDemo() {
    var pinned by remember { mutableStateOf(false) }
    var expanded by remember { mutableStateOf(false) }
    var saveStatus by remember { mutableStateOf(SaveStatus.Idle) }
    var motionEnabled by remember { mutableStateOf(true) }

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Hiệu ứng chuyển động")
            Switch(checked = motionEnabled, onCheckedChange = { motionEnabled = it })
        }

        MotionNoteCard(
            title = "Kế hoạch đồng bộ ghi chú",
            excerpt = "Dữ liệu lưu trong Room, WorkManager đồng bộ khi có mạng.",
            pinned = pinned,
            expanded = expanded,
            saveStatus = saveStatus,
            onPinnedChange = { pinned = it },
            onExpandedChange = { expanded = it },
            motionEnabled = motionEnabled
        )

        Text("Mô phỏng trạng thái; chưa lưu dữ liệu thật:")
        Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            Button(onClick = { saveStatus = SaveStatus.Saving }) { Text("Đang lưu") }
            Button(onClick = { saveStatus = SaveStatus.Saved }) { Text("Đã lưu") }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            Button(onClick = { saveStatus = SaveStatus.Error }) { Text("Lỗi") }
            Button(onClick = { saveStatus = SaveStatus.Idle }) { Text("Đặt lại") }
        }
    }
}
```

Bạn có thể gọi `NoteMotionDemo()` bên trong `setContent { MaterialTheme { NoteMotionDemo() } }` của một Activity Compose. Ví dụ cần các phụ thuộc Compose Animation/Foundation/Material 3 tương thích trong dự án. `Crossfade` được giới thiệu ở phần so sánh API nhưng **không đồng thời dùng với `AnimatedContent` cho chính nhãn lưu** để tránh lặp chuyển động.

### 6.1. Quan sát từng chuyển động có ý nghĩa gì

1. **Nhấn “Ghim”:** giá trị `pinned` đổi, nền thẻ nội suy tới màu đích. Nhãn nút chuyển thành “Bỏ ghim”, nên vẫn hiểu được trạng thái khi không phân biệt màu.
2. **Nhấn “Xem thêm”:** `expanded` đổi. Phần mô tả xuất hiện gần tiêu đề; khi thu gọn, nội dung biến mất theo chuyển động ngắn.
3. **Nhấn “Đang lưu” rồi “Đã lưu”:** `AnimatedContent` giúp người dùng nhận ra vùng thông báo trạng thái thay đổi. Mã demo **không tự chứng minh** thao tác lưu thật thành công.
4. **Tắt “Hiệu ứng chuyển động”:** màu chuyển tức thì qua `snap()`, nội dung hiện/ẩn và nhãn lưu đổi trực tiếp. Cùng một state nghiệp vụ vẫn được biểu diễn đầy đủ.

Ở bố cục rất hẹp hoặc khi tăng font scale, các `Row` chứa nhiều nút có thể thiếu chỗ. Đây là ví dụ tập trung vào motion, nên khi dùng trong sản phẩm hãy chuyển các nút sang `Column` hoặc bố cục tự thích ứng. **Không thu nhỏ chữ chỉ để giữ animation.**

### 6.2. Gắn vào ViewModel: giữ một nguồn sự thật

Trong app thật, `SaveStatus` nên do `NotesViewModel` tạo ra sau kết quả repository thay vì các nút mô phỏng. Ví dụ luồng dữ liệu:

```text
Người dùng nhấn Lưu
     │ onSaveRequested()
     ▼
NotesViewModel: state.saveStatus = Saving
     │ repository.saveLocally(note)  → Room
     ├── thành công → saveStatus = Saved
     └── lỗi        → saveStatus = Error

Compose collect StateFlow → MotionNoteCard(saveStatus = state.saveStatus)
                                     │
                                     ▼
                           AnimatedContent nội suy nhãn
```

Nếu `StateFlow` phát `Saving → Saved` quá nhanh, UI có thể bỏ qua frame `Saving` do cách thu thập và lập lịch render. Điều đó **không phải lỗi cần thêm `delay` giả**: nên ưu tiên thông điệp cuối đúng. Nếu cần biểu diễn đồng bộ mạng sau lưu Room, dùng trạng thái riêng như `QueuedForSync`, `Syncing`, `Synced`, `SyncError`, dựa trên repository/WorkManager chứ không làm chữ “Đã lưu trên thiết bị” mang nghĩa “Đã đồng bộ”.

Trong code production, tách component hiển thị như `MotionNoteCard` khỏi route biết ViewModel. Các callback `onPinnedChange`/`onExpandedChange` báo **ý định của người dùng**; nơi sở hữu state quyết định giá trị mới. Vòng đời của một animation không thay thế hợp đồng lưu dữ liệu hay khả năng phục hồi sau process death.

## 7. Khi chuyển động không được làm hỏng tương tác

### 7.1. Giảm chuyển động và tính dễ tiếp cận

Một số người dùng nhạy cảm với chuyển động, chóng mặt khi nội dung trượt nhiều hoặc khó theo dõi hiệu ứng liên tục. Khi thiết kế:

- Ưu tiên **fade nhẹ hoặc thay đổi trực tiếp** cho những trạng thái quan trọng thay vì trượt xa, zoom liên tục hay rung lắc.
- Không mã hóa thành công/lỗi **chỉ bằng animation**: dùng nhãn, icon, thông điệp có nghĩa và ngữ nghĩa accessibility.
- Tôn trọng các cơ chế giảm/tắt animation mà hệ thống và phiên bản Compose hiện tại hỗ trợ. Nếu sản phẩm cần một tùy chọn riêng, cung cấp đường hiển thị **không animation** như `motionEnabled` trong ví dụ; đừng tự suy đoán chính sách của toàn hệ thống chỉ từ một giá trị không được kiểm chứng.
- Dùng TalkBack và các cỡ chữ lớn để kiểm tra sự thay đổi nội dung có đọc được hay không; với thông báo quan trọng, xem xét thông báo accessibility phù hợp thay vì bắt người dùng nhìn hiệu ứng.

`motionEnabled` trong demo là **tùy chọn nội bộ của ví dụ**, không phải API tự động đọc cài đặt giảm chuyển động của Android. Khi triển khai thật, kiểm tra cách phiên bản Android/Compose và thư viện ứng dụng xử lý *animation duration scale* và các tùy chọn accessibility; bảo đảm có cách hiển thị chức năng đầy đủ khi animation bị vô hiệu hóa.

### 7.2. Bảo toàn khả năng thao tác khi animation đang chạy

Hiệu ứng không được vô tình khiến người dùng bấm nhầm vào phần tử di chuyển hoặc chặn nút cần thiết quá lâu. Ví dụ trong danh sách, các hàng đổi vị trí khi ghim có thể làm người dùng mất điểm chạm. Hãy:

1. Giữ animation ngắn, tránh di chuyển quá lớn khi người dùng đang thao tác liên tục.
2. Giữ vùng chạm hợp lý và nhãn rõ, ngay cả khi một hàng đang chuyển động.
3. Không dùng animation đang chạy làm lý do bỏ qua dữ liệu từ ViewModel; trạng thái cuối từ nguồn sự thật phải được hiển thị.
4. Với thao tác phá hủy như xóa, dùng xác nhận/Hoàn tác có cơ chế dữ liệu thực sự; **không coi exit animation là cách hoàn tác**.

### 7.3. Tránh animation vô hạn khi không cần thiết

Loading indicator có thể lặp khi công việc đang chờ thật; nhưng không nên để loop vĩnh viễn khi state đã `Saved` hoặc `Error`. Một chuyển động kéo dài làm CPU/GPU hoạt động thường xuyên có thể ảnh hưởng pin và trải nghiệm, nhất là trên thiết bị yếu.

## 8. Hiệu năng: giữ hiệu ứng vừa đủ và đo đúng

Motion có chi phí tính toán khác nhau tùy thuộc vào thuộc tính thay đổi. Animation về **vẽ** (ví dụ màu, alpha) có thể ít ảnh hưởng tới việc đo bố cục hơn animation làm **đổi kích thước** và khiến các phần tử khác phải được đo/đặt lại. Tuy nhiên, không có quy tắc rằng mọi hiệu ứng màu đều miễn phí: hãy đo trong UI thực tế.

Những điểm nên xem khi thẻ ghi chú có nhiều item:

- Không animate toàn bộ danh sách bằng cùng một animation chỉ để phản hồi trạng thái của một ghi chú.
- Dùng key ổn định trong `LazyColumn`, hạn chế tạo/huỷ các đối tượng nặng trong mỗi lần recomposition.
- Chỉ dùng một hoặc vài hiệu ứng liên quan đến thông điệp cần truyền đạt; tránh chồng `AnimatedVisibility` + `animateContentSize` + `AnimatedContent` vô cớ trên cùng phần tử.
- Kiểm tra UI trên thiết bị thật và khi người dùng cuộn nhanh, ghim liên tiếp, nhập text, chuyển ứng dụng về nền rồi quay lại.
- Sử dụng **Layout Inspector**, công cụ đo frame/jank của Android Studio hoặc profiling phù hợp. Tối ưu theo dấu hiệu và kết quả đo, không chỉ theo cảm giác nhìn mượt trên máy phát triển.

Nếu animation đang chạy khi state mới đến (ví dụ `Saving → Error` gần như ngay lập tức), ưu tiên để API chuyển về target mới và trình bày kết quả đúng. Đừng bắt buộc phát hết một chuỗi animation cũ trước khi báo lỗi quan trọng.

## 9. Lỗi phổ biến khi chọn chuyển động

| Dấu hiệu | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Nhấn ghim nhưng màu đổi rồi Room lưu thất bại mà UI không báo gì. | Animation bị hiểu nhầm là xác nhận nghiệp vụ. | Dùng state từ ViewModel/repository; nếu cập nhật lạc quan, có xử lý lỗi và phục hồi. |
| Mở rộng ghi chú khiến các thẻ bên dưới nhảy đột ngột. | Kích thước thay đổi mà không có diễn giải hoặc thiếu bố cục thích hợp. | Thử `animateContentSize` hoặc `AnimatedVisibility` đúng vị trí; tránh chồng hiệu ứng quá mức. |
| Nội dung cũ không được animate khi dùng `AnimatedContent`. | Lambda bỏ qua state đích được cung cấp. | Hiển thị theo `targetState` của lambda (`targetStatus`), phân biệt đúng trạng thái trước/sau. |
| Exit animation không chạy khi xóa item. | Item bị xóa ngay khỏi danh sách/Composition. | Dùng API list animation phù hợp hoặc trạng thái UI trung gian; không phụ thuộc animation để commit dữ liệu. |
| Danh sách đổi thứ tự làm UI nhảy nhầm item. | Dùng index làm key thay vì ID ghi chú. | Truyền `key = { it.id }` ổn định cho `LazyColumn`. |
| Spinner còn quay dù đã lưu lỗi. | UI giữ trạng thái loading không được kết thúc khi có lỗi. | Model trạng thái `Idle/Saving/Saved/Error` rõ ràng và cập nhật theo kết quả. |
| Animation diễn ra ngay ở lần hiển thị đầu nhưng không có lý do. | Khởi tạo state/transition gây hiệu ứng không cần thiết. | Xác định có cần animation khi vào màn hình hay chỉ khi người dùng thao tác. |
| Animation làm người dùng chóng mặt hoặc khó đọc. | Trượt/zoom quá mạnh, không có tùy chọn giảm chuyển động. | Ưu tiên fade ngắn, hỗ trợ hiển thị không motion và kiểm thử accessibility. |
| UI cố đợi 500 ms rồi mới hiện “Đã lưu”. | Coi animation timing là độ trễ nghiệp vụ. | Hiển thị kết quả ngay khi state xác nhận, không thêm delay trang trí. |
| Đặt database/network call trong body Composable mỗi khi recompose. | Nhầm logic nghiệp vụ với logic hiển thị. | Gửi sự kiện tới ViewModel; repo/Room/WorkManager xử lý phần dữ liệu. |

## 10. Kiểm thử thay đổi trạng thái bằng tình huống cụ thể

Một bài kiểm thử animation phải kiểm tra **kết quả UI cuối cùng** và mức dễ hiểu của chuyển động, không chỉ kiểm tra có gọi API animation hay không:

| Ca | Trạng thái ban đầu → hành động | Kỳ vọng về UI và motion |
| --- | --- | --- |
| A — Mở rộng | `expanded=false` → nhấn “Xem thêm”. | Mô tả xuất hiện bên dưới tiêu đề; các phần khác không chồng lấp; tắt motion vẫn hiển thị đúng. |
| B — Ghim | `pinned=false` → nhấn Ghim. | Màu/nhãn phản ánh cùng state; đổi nhanh nhiều lần vẫn đạt giá trị cuối. |
| C — Lưu | `Idle → Saving → Saved`. | Nhãn thể hiện giai đoạn; không phát “Đã lưu” trước kết quả repository. |
| D — Lỗi lưu | `Saving → Error`. | Lỗi được thông báo rõ, không còn spinner mãi; có hướng xử lý/thử lại. |
| E — Ghim và sắp xếp lại | Item `id=42` chuyển từ giữa lên đầu. | Danh tính item giữ nguyên nhờ key ổn định; không tráo nội dung ghi chú. |
| F — Xóa | `ACTIVE → PENDING_DELETE`, UI ẩn item. | Animation không làm mất quyền Hoàn tác và không thay thế trạng thái Room. |
| G — Giảm chuyển động | Tắt motion hoặc thiết bị có thiết lập giảm hiệu ứng. | Nội dung, trạng thái và hành động vẫn đủ và đúng dù không có animation. |
| H — Font lớn/khung hẹp | Tăng font scale, xoay màn hình/chia đôi cửa sổ. | Không cắt mất nhãn quan trọng, bố cục không chồng lấp, animation không gây mất vị trí thao tác. |

Kiểm thử Compose có thể cấp trực tiếp state vào Composable **stateless** và ghi nhận callback của nút; dùng fake ViewModel/repository để kiểm tra chuỗi `Saving/Saved/Error`. Với kiểm thử animation cần kiểm soát thời gian, dùng hạ tầng kiểm thử Compose để điều khiển main clock khi phù hợp, rồi kiểm tra trạng thái trung gian/đích. Một assertion “đã đến state cuối” không tự chứng minh chuyển động mượt; kiểm tra trực quan và profiling vẫn cần thiết cho chất lượng trải nghiệm.

## 11. Bài thực hành: thiết kế motion cho màn hình ghi chú

**Đề bài.** Một ứng dụng ghi chú Jetpack Compose có màn hình `NotesScreen`, lấy danh sách qua `NotesViewModel.uiState: StateFlow<NotesUiState>` và repository/Room. Mỗi ghi chú có `id`, `title`, `excerpt`, `isPinned`. Khi người dùng nhấn Lưu, ViewModel có thể phát `SaveStatus.Saving`, rồi `Saved` hoặc `Error`. WorkManager có thể đồng bộ với server sau khi ghi cục bộ thành công.

Hãy giải quyết các yêu cầu:

1. Chọn **một hiệu ứng phù hợp** cho từng thay đổi: (a) mở/thu gọn đoạn trích, (b) ghim/bỏ ghim, (c) `Saving → Saved/Error`, (d) thay đổi vị trí sau khi ghim. Giải thích **ý nghĩa thông báo**, không chỉ tên API.
2. Viết Composable nhận `expanded` và callback `onExpandedChange`, dùng `AnimatedVisibility` **hoặc** `animateContentSize` để diễn giải phần mở rộng. Chọn một cách trước, chỉ kết hợp nếu kiểm tra thực tế thấy có lợi.
3. Thiết kế trạng thái lưu gồm `Idle/Saving/Saved/Error`. Chỉ cho phép xuất hiện thông điệp “Đã lưu trên thiết bị” khi repository xác nhận thành công. Giải thích vì sao motion không được tự nâng trạng thái thành “Đã đồng bộ”.
4. Vẽ luồng `ViewModel/StateFlow → Composable → animation`. Chỉ ra phần nào là state nghiệp vụ, phần nào là state trình bày và nơi lưu dữ liệu bền vững.
5. Đề xuất cách hỗ trợ người dùng muốn **giảm chuyển động** nhưng vẫn giữ khả năng đọc/hiểu trạng thái. Chọn một kịch bản kiểm thử trên thiết bị thật và nêu điều kiện pass.

### Gợi ý tự đối chiếu

| Vấn đề | Hướng trả lời đúng |
| --- | --- |
| Mở/thu gọn | `AnimatedVisibility` cho khối hiện/ẩn hoặc `animateContentSize` khi kích thước container đổi; chuyển động cho biết phần chữ thuộc cùng ghi chú. |
| Ghim | `animateColorAsState`/animation thuộc tính ngắn kèm nhãn “Đã ghim”, không chỉ màu. |
| Trạng thái lưu | `AnimatedContent`/`Crossfade` để thay nhãn; kết quả đến từ repository và ViewModel, không từ đồng hồ animation. |
| Đổi vị trí | `LazyColumn` có `key = { it.id }`; dùng item animation nếu phiên bản Compose hỗ trợ và cần thiết. |
| State nghiệp vụ | `isPinned`, dữ liệu ghi chú, kết quả lưu/đồng bộ đến từ ViewModel/Room/repository. |
| State trình bày | `expanded` có thể ở Compose hoặc parent phù hợp; animation tự nội suy tới target từ state. |
| Khả năng tiếp cận | Motion nhẹ/giảm/tắt được, nhãn đúng, không yêu cầu người dùng nhìn chuyển động để hiểu thao tác. |

**Kết luận:** Hãy chọn chuyển động bằng câu hỏi **“nó giúp người dùng hiểu sự thay đổi trạng thái nào?”**. `AnimatedVisibility` giải thích hiện/ẩn, `animateContentSize` giúp duy trì liên tục về kích thước, `animate*AsState` diễn đạt đổi thuộc tính, còn `AnimatedContent`/`Crossfade` giúp nhận ra nội dung trạng thái được thay thế. Trong ứng dụng Android đáng tin cậy, animation đi theo state thật từ Compose/ViewModel/Room/WorkManager — **không tự thay thế việc lưu, đồng bộ, xử lý lỗi hoặc hoàn tác nghiệp vụ**.
