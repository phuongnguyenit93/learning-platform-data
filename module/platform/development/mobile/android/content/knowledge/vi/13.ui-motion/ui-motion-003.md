# Hoạt ảnh hóa kích thước hoặc vị trí mà không làm mất focus

Trong một ứng dụng Android học tập, người dùng có thể vừa gõ ghi chú vừa mở phần gợi ý, kéo rộng vùng nhập liệu, sắp xếp lại thẻ bài học hoặc chuyển giữa danh sách và bộ lọc. Các chuyển động này giúp giao diện dễ theo dõi, nhưng nếu thực hiện sai trong **Jetpack Compose**, một `TextField` đang nhập có thể mất focus, con trỏ biến mất, bàn phím đóng hoặc TalkBack nhảy sang một thành phần khác.

Bài học thuộc chương **Chuyển động giao diện**, trong lộ trình **phát triển ứng dụng Android bằng Kotlin và Jetpack Compose**. Trọng tâm là điều khiển kích thước và vị trí bằng các API animation phù hợp, giữ nguyên danh tính của thành phần đang tương tác, và tổ chức UI với ViewModel/StateFlow. Các ví dụ áp dụng cho màn ghi chú có dữ liệu từ Room, đồng bộ ngoại tuyến bằng WorkManager; trạng thái nghiệp vụ vẫn phải đúng dù màn hình đang chuyển động.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **recomposition**, **thay đổi bố cục**, **thay đổi vị trí vẽ** và **thay thế một node trong composition**.
2. Dùng `Modifier.animateContentSize()` để chuyển đổi kích thước khi nội dung thay đổi.
3. Dùng `animateDpAsState()` và `animateIntOffsetAsState()` để điều khiển kích thước hoặc độ lệch có chủ đích.
4. Chọn chuyển động vị trí phù hợp cho item trong `LazyColumn` với khóa ổn định.
5. Giữ nguyên identity của `TextField`, `FocusRequester` và state nhập liệu để tránh mất focus không cần thiết.
6. Giải thích vì sao `AnimatedVisibility` hay `AnimatedContent` đôi khi làm mất focus khi thay thế thành phần đang nhập.
7. Xử lý bàn phím ảo, vùng nhìn thấy được, chuyển động giảm thiểu và khả năng tiếp cận.
8. Kiểm thử rằng animation không làm mất nội dung, focus hoặc dữ liệu khi Room/WorkManager phát cập nhật.

## 2. Phân biệt focus, trạng thái nhập và vị trí trên màn hình

**Focus** là trạng thái tương tác cho biết thành phần nào đang nhận sự kiện nhập liệu từ bàn phím hoặc thiết bị điều khiển. Với `OutlinedTextField`, focus liên quan việc người dùng gõ, chọn văn bản và hiển thị bàn phím ảo.

Nhưng ba khái niệm khác nhau thường bị gộp làm một:

| Khái niệm | Ví dụ | Nếu mất thì sao? |
|---|---|---|
| **Dữ liệu văn bản** | Nội dung ghi chú đang gõ | Người dùng có thể mất phần chưa lưu |
| **Focus** | Ô ghi chú đang nhận bàn phím | Phải chạm lại vào ô mới tiếp tục nhập |
| **Vị trí/khung nhìn** | Ô nhập đang nằm ở vị trí nào trên màn hình | Có thể bị che bởi bàn phím hoặc bị đẩy ra khỏi vùng nhìn |

Giữ được chuỗi `text` bằng `rememberSaveable` **không đồng nghĩa** giữ được focus khi composable chứa ô nhập bị loại khỏi cây. Tương tự, một ô nhập vẫn có focus nhưng đã di chuyển ra sau bàn phím thì trải nghiệm vẫn kém.

Mục tiêu của bài là bảo vệ đồng thời:

- **Cùng một thành phần nhập liệu** tiếp tục tồn tại trong composition trong quá trình thay đổi.
- **State văn bản** được sở hữu ổn định, không khởi tạo lại ở mỗi nhánh.
- **Focus** không bị cưỡng ép chuyển sang đối tượng khác.
- **Vùng nhìn thấy** đủ chỗ cho ô nhập và nội dung đang chỉnh sửa.

## 3. Vì sao một animation có thể làm mất focus?

Trong Compose, UI được mô tả bằng cấu trúc hàm `@Composable`. Khi state đổi, Compose có thể gọi lại một số hàm. **Recomposition tự nó không làm mất focus** nếu node có danh tính và vị trí logic ổn định.

Tình huống rủi ro xuất hiện khi code **thay thế hoặc loại bỏ node đang giữ focus**. Ví dụ:

~~~kotlin
@Composable
fun EditorWithFocusProblem(expanded: Boolean) {
    if (expanded) {
        Column {
            OutlinedTextField(
                value = "",
                onValueChange = {},
                label = { Text("Ghi chú") }
            )
            Text("Gợi ý khi mở rộng")
        }
    } else {
        Row {
            OutlinedTextField(
                value = "",
                onValueChange = {},
                label = { Text("Ghi chú") }
            )
        }
    }
}
~~~

Đây là ví dụ **không nên dùng** cho một editor thật, vì:

1. Hai `OutlinedTextField` ở hai nhánh khác nhau, không phải một node duy nhất được mở rộng.
2. Khi `expanded` đổi, node ở nhánh cũ có thể bị loại bỏ, khiến focus gắn với nó không còn.
3. Giá trị văn bản được viết cố định là chuỗi rỗng, nên ô nhập cũng không lưu nội dung gõ.
4. Nếu mỗi nhánh tự tạo `remember { mutableStateOf(...) }`, state cục bộ có thể bị khởi tạo lại khi nhánh bị thay thế.

Cách khắc phục thường không phải “gọi `requestFocus()` liên tục”. Hãy **giữ một TextField ổn định** rồi hoạt ảnh hóa container, khoảng cách, padding hoặc vị trí đặt nó.

Một trường hợp khác:

~~~kotlin
AnimatedContent(targetState = expanded) { isExpanded ->
    if (isExpanded) {
        ExpandedEditor()
    } else {
        CompactEditor()
    }
}
~~~

`AnimatedContent` có thể giữ song song nội dung vào/ra trong quá trình chuyển tiếp, nhưng cuối cùng nội dung không còn là target sẽ bị loại khỏi composition. Nếu `ExpandedEditor` và `CompactEditor` mỗi bên tự tạo một trường nhập khác nhau, không có bảo đảm focus được chuyển xuyên suốt giữa hai trường đó.

**Kết luận:** muốn ô nhập vẫn giữ focus, ưu tiên **chuyển động xung quanh cùng node**, thay vì tạo hai node khác nhau rồi cố đồng bộ focus giữa chúng.

## 4. Chọn API animation theo điều gì thay đổi

| Nhu cầu | API Compose thường phù hợp | Lưu ý về focus |
|---|---|---|
| Container tự lớn/nhỏ theo nội dung | `Modifier.animateContentSize()` | Giữ node nhập liệu ngoài các nhánh bị loại bỏ |
| Điều khiển chiều cao hoặc chiều rộng theo state | `animateDpAsState()` + modifier kích thước | Giữ cùng TextField, chỉ đổi kích thước |
| Dịch một phần tử mà không đổi kích thước đo được của bố cục | `animateIntOffsetAsState()` + `Modifier.offset { ... }` | Không tạo TextField mới, kiểm tra chồng lấn và clipping |
| Chuyển đổi vị trí item khi danh sách sắp xếp lại | `Modifier.animateItem()` trong Lazy list hỗ trợ API này | `items(key = ...)` cần khóa ổn định và duy nhất |
| Xuất hiện/biến mất nội dung phụ | `AnimatedVisibility` | Node bên trong sẽ bị loại khi ẩn xong |
| Chuyển tiếp giữa các màn/hình thái nội dung | `AnimatedContent` | Không kỳ vọng một focus node trong subtree cũ sống xuyên suốt |
| Animation cần nhiều thuộc tính cùng đổi | `updateTransition()` hoặc transition thích hợp | Tập trung state, tránh node bị thay thế |
| Chỉ thay đổi alpha hoặc vị trí vẽ | `graphicsLayer` và animation giá trị | Không giải quyết bố cục/không gian được đo |

`animateContentSize` phù hợp khi kích thước của container thay đổi do nội dung hoặc ràng buộc con. `animateDpAsState` phù hợp khi bạn đã biết rõ kích thước mục tiêu. Với dịch chuyển vị trí, `offset` giúp giữ danh tính node nhưng có khác biệt quan trọng giữa *vị trí vẽ/đặt* và *không gian được parent cấp*.

**Không có một modifier nào bảo đảm giữ focus khi chính node đang focus bị xóa.** Cách cấu trúc cây Compose và vòng đời của các composable mới là yếu tố đầu tiên cần kiểm tra.

## 5. Ví dụ 1: mở rộng khu vực gợi ý bằng animateContentSize

Giả sử một màn sửa ghi chú có ô nhập nội dung, nút **Xem gợi ý** và vùng gợi ý có thể xuất hiện bên dưới. Ta muốn cả thẻ tăng/giảm chiều cao mượt mà nhưng người học vẫn tiếp tục gõ trong ô ghi chú.

~~~kotlin
import androidx.compose.animation.animateContentSize
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun FocusSafeNoteEditor() {
    var noteText by rememberSaveable {
        mutableStateOf("")
    }

    var showTips by rememberSaveable {
        mutableStateOf(false)
    }

    OutlinedCard(
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .animateContentSize()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            OutlinedTextField(
                value = noteText,
                onValueChange = { noteText = it },
                label = { Text("Nội dung ghi chú") },
                modifier = Modifier.fillMaxWidth(),
                minLines = 3
            )

            TextButton(onClick = { showTips = !showTips }) {
                Text(
                    if (showTips) "Ẩn gợi ý" else "Xem gợi ý"
                )
            }

            if (showTips) {
                Text(
                    "Gợi ý: tóm tắt ý chính bằng một hoặc hai câu."
                )
                Text(
                    "Có thể liên kết ghi chú với bài học hiện tại."
                )
            }
        }
    }
}
~~~

**Vì sao focus có thể được giữ?**

- Chỉ có **một** `OutlinedTextField` được khai báo ở cùng vị trí logic trong `Column`.
- `showTips` chỉ điều khiển các `Text` nằm **sau** trường nhập; nó không chọn giữa hai bản TextField.
- `animateContentSize()` làm container chuyển kích thước khi phần gợi ý xuất hiện/biến mất.
- `noteText` được giữ trong một state ổn định nên việc bấm nút không reset nội dung.

`rememberSaveable` ở ví dụ bảo toàn văn bản ngắn qua một số trường hợp khôi phục saved state; với ghi chú quan trọng, cần lưu dữ liệu bền vững vào Room hoặc hệ thống lưu nháp theo nghiệp vụ, không dựa hoàn toàn vào Bundle.

### 5.1. Lưu ý vị trí modifier

Thứ tự modifier trong Compose có thể ảnh hưởng cách layout được đo, giới hạn và hoạt ảnh hóa. Với `animateContentSize`, khi phối hợp modifier thay đổi kích thước rõ ràng như `height()` hoặc `size()`, cần đặt nó ở vị trí phù hợp để modifier có thể quan sát chênh lệch kích thước cần hoạt ảnh hóa. Tài liệu Compose thường khuyến nghị đặt `animateContentSize()` **trước** các modifier thay đổi kích thước mà bạn muốn nó hoạt ảnh hóa.

Ví dụ:

~~~kotlin
val targetHeight = if (expanded) 240.dp else 120.dp

Box(
    modifier = Modifier
        .animateContentSize()
        .height(targetHeight)
)
~~~

Đoạn trên là minh họa modifier, cần `expanded` từ state và import Compose tương ứng. Không dùng ví dụ này để **buộc** TextField cao 120 dp khi nội dung thực tế cần lớn hơn; khi có bàn phím và cỡ chữ lớn, kích thước cứng có thể cắt nội dung.

### 5.2. Giới hạn của animateContentSize

`animateContentSize` không tự tạo thêm chỗ trong toàn bộ màn hình. Nếu parent bị giới hạn chiều cao hoặc một `LazyColumn` đang cuộn, phần tử được mở rộng có thể cần cuộn để không bị khuất. Animation thay đổi đo đạc theo thời gian, nên với cây UI rất lớn có thể tạo thêm công việc layout mỗi frame; cần đo hiệu năng trên thiết bị thật.

## 6. Ví dụ 2: hoạt ảnh hóa chiều cao TextField

Một màn nhập ghi chú có thể cho người học chuyển giữa **một dòng tóm tắt** và **khu vực chỉnh sửa rộng**. Nếu muốn giữ focus, không cần hai TextField khác nhau. Chỉ cần thay đổi chiều cao của cùng một node:

~~~kotlin
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun ExpandableEditorHeight() {
    var text by rememberSaveable { mutableStateOf("") }
    var expanded by rememberSaveable { mutableStateOf(false) }

    val editorHeight by animateDpAsState(
        targetValue = if (expanded) 220.dp else 120.dp,
        animationSpec = tween(durationMillis = 260),
        label = "editor-height"
    )

    Column {
        OutlinedTextField(
            value = text,
            onValueChange = { text = it },
            label = { Text("Nội dung") },
            minLines = 2,
            modifier = Modifier
                .fillMaxWidth()
                .height(editorHeight)
        )

        Button(onClick = { expanded = !expanded }) {
            Text(if (expanded) "Thu gọn" else "Mở rộng")
        }
    }
}
~~~

`Column` cần import tương ứng khi đưa mã vào dự án. Ví dụ dùng ngưỡng 120/220 dp **chỉ để minh họa kỹ thuật**, không phải kích thước được khuyến nghị cho mọi thiết bị.

Các trạng thái `text` và `expanded` nằm bên ngoài các nhánh bố cục. Khi `editorHeight` thay đổi, chỉ kích thước được cập nhật; TextField không bị thay bằng một node khác.

**Đánh đổi:** kích thước cố định có thể không đủ cho font scale lớn, nội dung dài, bàn phím hoặc màn hình nhỏ. Nếu muốn kích thước tự theo nội dung, `animateContentSize()` và cách layout có ràng buộc linh hoạt có thể phù hợp hơn. Nếu ứng dụng muốn người học kéo thay đổi chiều cao bằng tay, cần xử lý tương tác và giới hạn kích thước riêng.

## 7. Ví dụ 3: dịch chuyển vị trí TextField mà không tạo node mới

Khi mở bộ lọc hoặc bảng công cụ, ứng dụng có thể muốn dịch ô tìm kiếm sang phải một khoảng nhỏ. Nếu hai vị trí nằm trong cùng bố cục có không gian dự trữ, có thể dùng `Modifier.offset { ... }` với `animateIntOffsetAsState()`:

~~~kotlin
import androidx.compose.animation.core.animateIntOffsetAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.width
import androidx.compose.material3.OutlinedTextField
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp

@Composable
fun MovableSearchField(shifted: Boolean) {
    var query by rememberSaveable {
        mutableStateOf("")
    }

    val density = LocalDensity.current
    val targetOffset = with(density) {
        IntOffset(
            x = if (shifted) 40.dp.roundToPx() else 0,
            y = 0
        )
    }

    val animatedOffset by animateIntOffsetAsState(
        targetValue = targetOffset,
        animationSpec = tween(durationMillis = 240),
        label = "search-offset"
    )

    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(112.dp)
    ) {
        OutlinedTextField(
            value = query,
            onValueChange = { query = it },
            label = { Text("Tìm bài học") },
            modifier = Modifier
                .offset { animatedOffset }
                .width(260.dp)
        )
    }
}
~~~

Ví dụ minh họa việc dịch **40 dp** trong một `Box` được thiết kế có không gian đủ rộng. Có thể loại bỏ import `Offset` nếu không dùng; các thành phần Material Text và một số import bố cục phải được thêm khi ghép vào project.

Điều quan trọng:

- `shifted` chỉ thay đổi **giá trị offset mục tiêu**, không tạo hai nhánh TextField.
- `Modifier.offset { animatedOffset }` đọc tọa độ đã hoạt ảnh hóa trong quá trình layout/placement, hạn chế việc cần tái tính toàn bộ composition chỉ để cập nhật dịch chuyển.
- `offset` **không làm parent đo thêm không gian** cho vị trí mới. Nếu dịch sang phải quá xa, TextField có thể chồng lên thành phần khác hoặc bị cắt khỏi vùng nhìn.
- Focus thường vẫn được giữ vì node vẫn tồn tại, nhưng người dùng có thể **không nhìn thấy con trỏ** nếu ô nhập bị đẩy ra khỏi vùng có thể xem. Do đó phải kiểm tra cả viewport, clipping và bàn phím.

### 7.1. Offset không phải thay đổi cấu trúc layout

Giả sử hai ô nhập đặt trong `Row`. Nếu chỉ gọi `offset(x = 60.dp)` cho ô thứ nhất, `Row` vẫn phân bổ không gian cho ô đó theo kích thước chưa dịch. Ô thứ hai có thể bị che. Nếu sản phẩm cần hai ô **thực sự phân chia lại không gian**, hãy thay đổi padding, weight, kích thước hoặc cấu trúc layout phù hợp thay vì dùng offset để che vấn đề bố cục.

Đối với chuyển động kéo dài hoặc kích thước cửa sổ thay đổi, hãy đánh giá kỹ tác động đến layout measurement và hit target. Không xem `graphicsLayer.translationX` là cách mặc định khắc phục mọi chồng lấn; phép tịnh tiến ở pha vẽ có semantics khác với phép bố cục.

## 8. Giữ FocusRequester ổn định và chỉ yêu cầu focus khi có lý do

Một `FocusRequester` là công cụ để **chủ động yêu cầu focus** cho thành phần. Nó không tự động “giữ” focus nếu TextField bị xóa khỏi composition.

Nếu cần một nút **Quay lại ô nhập**, tạo FocusRequester một lần tại vị trí ổn định:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester

@Composable
fun NoteEditorWithFocusButton() {
    val focusRequester = remember { FocusRequester() }
    var content by rememberSaveable { mutableStateOf("") }

    Column {
        OutlinedTextField(
            value = content,
            onValueChange = { content = it },
            label = { Text("Ghi chú") },
            modifier = Modifier.focusRequester(focusRequester)
        )

        Button(onClick = { focusRequester.requestFocus() }) {
            Text("Quay lại ô nhập")
        }
    }
}
~~~

Khi người dùng nhấn nút, yêu cầu focus là một hành động có chủ đích. Nếu cần tự focus khi lần đầu mở một màn nhập mới, có thể gọi từ `LaunchedEffect` **sau khi** node được thêm vào composition, với một điều kiện thật sự phản ánh yêu cầu sản phẩm.

Không nên viết mã gọi `requestFocus()` trong thân Composable mỗi lần nó được vẽ lại. Recomposition có thể xảy ra liên tục; việc cứ giành lại focus sẽ gây khó chịu, làm rối điều hướng bằng bàn phím, TalkBack và thao tác chọn văn bản.

### 8.1. Đừng dùng requestFocus để che việc node bị thay thế

Nếu một `AnimatedContent` tạo hai bản TextField, gọi `requestFocus()` lên bản mới có thể phục hồi một phần trải nghiệm trong vài tình huống, nhưng không bảo đảm giữ con trỏ, vùng chọn, thao tác nhập dở hay trạng thái IME.

Ưu tiên sửa **cấu trúc**:

1. Có đúng một thành phần input với identity ổn định.
2. Dữ liệu text nằm ở owner state rõ ràng.
3. Phần chuyển động thực hiện trên container hay modifier của input đó.
4. Chỉ chủ động yêu cầu focus khi người dùng thật sự đổi đích tương tác.

## 9. AnimatedVisibility: phù hợp cho nội dung phụ, không phải luôn phù hợp cho editor

`AnimatedVisibility` giúp một phần nội dung xuất hiện hoặc biến mất có animation:

~~~kotlin
@Composable
fun EditorWithAnimatedTips() {
    var showTips by rememberSaveable { mutableStateOf(false) }
    var note by rememberSaveable { mutableStateOf("") }

    Column {
        OutlinedTextField(
            value = note,
            onValueChange = { note = it },
            label = { Text("Nội dung ghi chú") }
        )

        TextButton(onClick = { showTips = !showTips }) {
            Text("Gợi ý")
        }

        AnimatedVisibility(visible = showTips) {
            Text("Ghi lại ý chính của bài học.")
        }
    }
}
~~~

Điểm an toàn là **TextField nằm ngoài `AnimatedVisibility`**. Bật/tắt gợi ý không loại bỏ input khỏi composition.

Không nên dùng như sau khi bạn muốn bảo toàn focus của ô nhập:

~~~kotlin
AnimatedVisibility(visible = expanded) {
    OutlinedTextField(
        value = text,
        onValueChange = onTextChange
    )
}
~~~

Nếu `expanded` chuyển về `false`, nội dung bị loại khỏi composition sau animation thoát. Focus gắn với TextField đó sẽ không thể tồn tại khi node đã bị xóa.

**Trường hợp khác:** nếu yêu cầu nghiệp vụ thật sự là đóng hẳn form, mất focus là hợp lý. Khi đó hãy quyết định điểm focus tiếp theo, ví dụ nút **Mở biểu mẫu** hoặc mục còn nhìn thấy, thay vì cố giữ focus trên một đối tượng không còn tồn tại.

## 10. AnimatedContent và Crossfade: khác với resize cùng một node

`AnimatedContent` và `Crossfade` thích hợp khi cần **thay đổi nội dung** qua các trạng thái có chuyển tiếp. Ví dụ:

~~~kotlin
AnimatedContent(
    targetState = isEditing,
    label = "editor-mode"
) { editing ->
    if (editing) {
        EditMode()
    } else {
        ReadOnlyMode()
    }
}
~~~

Trong trường hợp này, `EditMode()` và `ReadOnlyMode()` là hai cây UI khác nhau. Việc chuyển trạng thái có thể **cố ý** khiến focus rời khỏi TextField vì chế độ chỉ đọc không còn ô nhập.

Nếu thiết kế yêu cầu người học **vẫn đang nhập khi panel phụ thay đổi**, không nên đặt chính TextField trong phần subtree được thay theo `targetState`. Đặt trường nhập ở vị trí chung, còn những phần phụ được chuyển đổi riêng.

Một cấu trúc ổn định hơn:

~~~kotlin
Column {
    StableNoteTextField(
        value = text,
        onValueChange = onTextChange
    )

    AnimatedContent(
        targetState = panelMode,
        label = "panel-mode"
    ) { mode ->
        PanelForMode(mode)
    }
}
~~~

Các hàm `StableNoteTextField` và `PanelForMode` chỉ là tên tượng trưng cho component ứng dụng; đoạn này minh họa **vị trí đặt** animation chứ không phải file Kotlin có thể biên dịch độc lập.

Ở ví dụ trên, panel phụ có thể bị thay, nhưng TextField vẫn nằm ngoài nhánh chuyển tiếp. Khi panel ảnh hưởng độ cao của container, kết hợp `animateContentSize()` ở container ngoài nếu cần cảm giác mở rộng mượt.

## 11. LazyColumn: hoạt ảnh di chuyển item với khóa ổn định

Trong ứng dụng ghi chú, người dùng có thể ghim một ghi chú và hệ thống sắp xếp nó lên đầu danh sách. Ta muốn item **di chuyển mượt** mà không làm lẫn state hoặc focus giữa hai ghi chú.

~~~kotlin
data class NoteRowModel(
    val id: Long,
    val title: String,
    val pinned: Boolean
)
~~~

Ví dụ danh sách:

~~~kotlin
@Composable
fun NotesList(
    notes: List<NoteRowModel>
) {
    LazyColumn {
        items(
            items = notes,
            key = { note -> note.id }
        ) { note ->
            NoteRow(
                note = note,
                modifier = Modifier.animateItem()
            )
        }
    }
}

@Composable
fun NoteRow(
    note: NoteRowModel,
    modifier: Modifier = Modifier
) {
    Row(modifier = modifier) {
        Text(note.title)
        if (note.pinned) {
            Text("Đã ghim")
        }
    }
}
~~~

Đoạn này giả định các import `LazyColumn`, `items`, `Row`, `Text` và các API Foundation/Compose tương ứng. `Modifier.animateItem()` có trong các phiên bản Compose Foundation hỗ trợ API này; với dự án dùng thư viện cũ, cần kiểm tra phiên bản và API thay thế, ví dụ `animateItemPlacement` ở các bản cũ. Mỗi item cần **khóa duy nhất, ổn định**.

### 11.1. Vì sao khóa là điều kiện quan trọng?

Nếu chỉ dùng vị trí item trong danh sách, việc ghi chú A chuyển từ dòng 5 lên dòng 1 có thể khiến Compose coi các trạng thái tại từng vị trí như một phần tử khác. Hệ quả có thể là:

- Ô nhập trong item A mất focus hoặc trạng thái focus gắn sai với B.
- `remember` state của item A xuất hiện ở item B.
- Animation mô tả thay thế item thay vì di chuyển item.
- Các thao tác chọn văn bản hoặc mở rộng thẻ bị nhảy không đúng dữ liệu.

`key = { note.id }` giúp Compose nhận biết danh tính item khi danh sách đổi thứ tự. Nếu ID chỉ duy nhất trong một tài khoản, không được để hai tài khoản dùng chung danh tính item trong một container tồn tại qua đổi phiên; cân nhắc khóa ghép owner ID hoặc thay scope UI theo phiên.

### 11.2. Khi item bị loại khỏi danh sách

Nếu bộ lọc mới khiến ghi chú đang được nhập **không còn xuất hiện**, item đó bị loại khỏi composition sau quá trình thay đổi. Không thể giữ focus trên một TextField đã biến mất. Có thể chọn một trong các hành vi sản phẩm:

1. Giữ ghi chú đang sửa ở một editor độc lập, còn danh sách chỉ dùng để chọn mục.
2. Hoãn áp dụng bộ lọc làm ẩn item đang sửa và giải thích cho người dùng.
3. Hoàn tất/giữ bản nháp rồi chuyển focus có chủ đích sang ô tìm kiếm hoặc item tiếp theo.

Không cố “giữ focus” cho một phần tử không còn trong giao diện; thay vào đó phải quyết định **mục tiêu focus hợp lệ tiếp theo**.

## 12. Giữ state nhập liệu và selection khi layout thay đổi

Một state `String` thường đủ cho ô nhập đơn giản:

~~~kotlin
var text by rememberSaveable { mutableStateOf("") }

OutlinedTextField(
    value = text,
    onValueChange = { text = it }
)
~~~

Tuy nhiên, khi ứng dụng cần giữ **vùng chọn văn bản, vị trí con trỏ hoặc trạng thái composing** trong các tình huống UI phức tạp, có thể cân nhắc `TextFieldValue` hoặc API state-based text field phù hợp với phiên bản Compose đang sử dụng.

Ví dụ với `TextFieldValue`:

~~~kotlin
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.text.input.TextFieldValue

var fieldValue by rememberSaveable(
    stateSaver = TextFieldValue.Saver
) {
    mutableStateOf(TextFieldValue(""))
}

OutlinedTextField(
    value = fieldValue,
    onValueChange = { fieldValue = it }
)
~~~

Đoạn ví dụ cần đặt trong một Composable và bổ sung import cho `OutlinedTextField`. `TextFieldValue` có saver phù hợp để khôi phục thông tin văn bản/vùng chọn theo cơ chế saved state.

**Lưu ý:** state văn bản được khôi phục không tự bảo đảm focus được khôi phục sau Activity recreation. Người dùng có thể có văn bản và vị trí con trỏ được lưu nhưng cần chạm lại vào ô để tiếp tục nhập tùy hành vi hệ thống.

Trên màn ghi chú quan trọng, nội dung bản nháp phải được quản lý bền vững ở Room hoặc cơ chế lưu phù hợp; không dùng `rememberSaveable` như một cơ sở dữ liệu cho cả bản ghi dài.

## 13. Focus và bàn phím ảo khi vùng nhập di chuyển

Bàn phím ảo (IME) làm giảm vùng nội dung có thể nhìn thấy. Một animation di chuyển TextField xuống dưới có thể đẩy con trỏ ra sau bàn phím, dù focus không mất.

Cách tổ chức thường gặp:

~~~kotlin
@Composable
fun NoteEditorWithImeSpace() {
    var note by rememberSaveable { mutableStateOf("") }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp)
    ) {
        OutlinedTextField(
            value = note,
            onValueChange = { note = it },
            label = { Text("Nội dung ghi chú") },
            modifier = Modifier.fillMaxWidth(),
            minLines = 4
        )
    }
}
~~~

Ví dụ cần import các API Compose layout, scroll và `imePadding`. Việc xử lý IME còn phụ thuộc cấu hình window insets của Activity và bố cục tổng thể. `imePadding()` không phải phép bảo đảm mọi TextField sẽ luôn nằm trên bàn phím; màn hình nhiều vùng lồng nhau vẫn cần kiểm tra thật trên thiết bị.

### 13.1. Dùng BringIntoViewRequester khi cần cuộn tới ô đang focus

Nếu editor nằm trong container cuộn, có thể yêu cầu đưa vùng nhập đang focus vào vùng nhìn thấy:

~~~kotlin
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.onFocusChanged

@Composable
fun BringFocusedFieldIntoView(
    value: String,
    onValueChange: (String) -> Unit
) {
    val requester = remember { BringIntoViewRequester() }
    var hasFocus by remember { mutableStateOf(false) }

    LaunchedEffect(hasFocus) {
        if (hasFocus) {
            requester.bringIntoView()
        }
    }

    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        label = { Text("Ghi chú") },
        modifier = Modifier
            .bringIntoViewRequester(requester)
            .onFocusChanged { hasFocus = it.isFocused }
    )
}
~~~

Ở một số phiên bản Compose Foundation, các API liên quan đến việc đưa vùng nhìn vào viewport có thể yêu cầu opt-in hoặc có khác biệt về chữ ký; hãy kiểm tra phiên bản dependency của dự án. `ExperimentalFoundationApi` chỉ là ví dụ import khi cần, không phải annotation bắt buộc cho mọi phiên bản.

Ở đây `LaunchedEffect(hasFocus)` chỉ chạy khi focus thay đổi. Nếu kích thước/position còn tiếp tục thay đổi sau đó, một lần gọi `bringIntoView()` ban đầu có thể chưa đủ. Có thể phối hợp yêu cầu đưa vào vùng nhìn khi chuyển động quan trọng hoàn tất hoặc khi viewport thực sự đổi, nhưng **không được gọi liên tục mỗi frame** mà không cần thiết.

### 13.2. Không tự động mở bàn phím sau mọi recomposition

Không kết hợp `FocusRequester.requestFocus()` với thao tác show keyboard trong thân Composable theo trạng thái `isExpanded` mà không có quy tắc rõ. Việc mở panel phụ không nhất thiết mang ý nghĩa người dùng muốn bắt đầu nhập lại.

Khi người dùng chủ động chuyển từ chế độ đọc sang chế độ sửa, việc request focus một lần có thể hợp lý. Còn khi chỉ mở bộ lọc hay gợi ý, focus nên tiếp tục thuộc ô đang nhập nếu nó vẫn tồn tại.

## 14. Animated layout và chi phí hiệu năng

Có hai hướng thay đổi thường gặp:

1. **Layout animation:** thay đổi kích thước hoặc vị trí được layout tính lại, ví dụ `animateContentSize` hoặc một chiều cao được điều khiển bằng `animateDpAsState`.
2. **Draw/placement animation:** thay đổi hiệu ứng thể hiện hoặc vị trí hiển thị mà không nhất thiết yêu cầu bố cục toàn bộ con cháu đo lại theo từng frame, ví dụ một số dạng `offset { ... }` hay `graphicsLayer`.

Với màn hình chứa danh sách lớn, hình ảnh từ mạng và nhiều vùng nhập liệu, animation layout có thể tốn tài nguyên. Tránh thực hiện truy vấn Room, gọi API mạng hoặc chuyển đổi dữ liệu nặng trực tiếp trong Composable chỉ vì mỗi frame đang thay đổi kích thước.

### 14.1. Chọn thông số chuyển động

Ví dụ:

~~~kotlin
val height by animateDpAsState(
    targetValue = if (expanded) 220.dp else 120.dp,
    animationSpec = tween(
        durationMillis = 250
    ),
    label = "details-height"
)
~~~

Các thông số 120/220 dp và 250 ms chỉ là ví dụ. Không cần gắn một duration cố định vào mọi chuyển động của ứng dụng; ưu tiên tính nhất quán của hệ thống thiết kế và kiểm thử trên nhiều màn hình.

Với chuyển động mang cảm giác tương tác trực tiếp, `spring` có thể phù hợp:

~~~kotlin
val offset by animateIntOffsetAsState(
    targetValue = target,
    animationSpec = spring(
        dampingRatio = Spring.DampingRatioNoBouncy
    ),
    label = "note-placement"
)
~~~

Các biến và import `target`, `spring`, `Spring` cần được cung cấp trong code thật. Không dùng spring bồng bềnh cho thao tác có độ chính xác cao chỉ vì nhìn bắt mắt; chuyển động gây rung, overshoot hoặc kéo dài có thể làm khó nhập liệu.

### 14.2. Tách dữ liệu nghiệp vụ khỏi frame animation

Trong một ứng dụng ghi chú:

- `NoteEditorViewModel` xử lý bản nháp, validation, trạng thái lưu và kết quả repository.
- Room phát thay đổi ghi chú cục bộ.
- WorkManager xử lý đồng bộ nền theo điều kiện mạng.
- Compose hiển thị `UiState` và điều khiển animation cho một số thay đổi trình bày.

Một frame animation **không nên** phát lệnh lưu Room hay cập nhật WorkManager. Nếu `animateContentSize` làm Composable hoạt động lại theo cách nào đó, mã gọi lưu trong thân Composable có thể bị lặp ngoài ý muốn. Dùng callback người dùng, ViewModel hoặc effect có key/vòng đời rõ ràng.

### 14.3. Nếu có giật khung hình

Kiểm tra bằng Android Studio Profiler/System Trace và các phép đo trên thiết bị thật. Quan sát:

- Công việc đo layout mỗi frame.
- Thao tác I/O hoặc CPU nặng chạy trên main thread.
- Recomposition không cần thiết do state được đọc ở cấp quá rộng.
- Hình ảnh lớn phải decode hoặc tải lại khi thay đổi bố cục.
- Danh sách có nhiều item không dùng key ổn định.
- Animation đang đồng thời đổi kích thước và tạo/xóa một subtree lớn.

Đừng kết luận một modifier “nhanh” hay “chậm” chỉ dựa vào một đoạn code; cần đo theo thiết bị và kích thước dữ liệu thực tế.

## 15. Accessibility: chuyển động phải có thể hiểu và không gây khó chịu

Hoạt ảnh không chỉ dành cho thị giác; nó ảnh hưởng người dùng sử dụng TalkBack, bàn phím vật lý, công tắc hỗ trợ và người có nhu cầu giảm chuyển động.

### 15.1. Giữ focus theo thứ tự tương tác hợp lý

Khi người học đang gõ, đừng tự chuyển focus sang nút gợi ý chỉ vì panel vừa xuất hiện. Nếu mở một `Dialog` thật sự mang tính modal, việc quản lý focus theo dialog là cần thiết: focus có thể chuyển vào dialog và phải có đường quay lại hợp lý khi đóng.

Nếu ẩn một nút đang focus, cần xác định thành phần còn tương tác tiếp theo. Giữ focus ở nơi không còn hiển thị không phải trải nghiệm tốt.

### 15.2. Tôn trọng tùy chọn giảm chuyển động

Người dùng có thể giảm hoặc tắt animation trong cài đặt thiết bị hay có nhu cầu giảm chuyển động vì khả năng tiếp cận. Những API Compose có cơ chế tích hợp với hệ thống sẽ có hành vi tương ứng theo phiên bản và môi trường, nhưng ứng dụng vẫn phải **kiểm thử**.

Nếu sản phẩm cung cấp lựa chọn giảm chuyển động riêng, có thể điều chỉnh animation spec:

~~~kotlin
val animationSpec = if (reduceMotion) {
    snap()
} else {
    tween<Dp>(durationMillis = 260)
}

val panelHeight by animateDpAsState(
    targetValue = targetHeight,
    animationSpec = animationSpec,
    label = "panel-height"
)
~~~

Đoạn này cần biến `reduceMotion`, `targetHeight` và import `snap`/`tween`. Khi giảm chuyển động, **trạng thái cuối vẫn phải đúng**; chỉ điều chỉnh cách chuyển tiếp, không bỏ hành động chính.

### 15.3. Đừng dùng chuyển động làm tín hiệu duy nhất

Nếu nút **Lưu** đổi kích thước hoặc di chuyển sang vị trí “đã lưu”, màn hình vẫn cần văn bản hoặc semantics rõ rằng dữ liệu đã lưu. Một animation không thay thế `SaveStatus.Saving`/`Saved`/`Failed` từ ViewModel.

Thông báo hỗ trợ TalkBack nên đủ ổn định, tránh phát lại liên tục trên mỗi frame. Với focus, test bằng bàn phím vật lý hoặc TalkBack có thể phát hiện những vấn đề mà thao tác chạm thông thường không thấy.

## 16. Ví dụ tổng hợp: editor giữ focus khi hiện thanh công cụ

Giả sử người học chỉnh sửa ghi chú, bấm một nút để mở phần công cụ bổ sung. Ô nhập vẫn nằm ở vị trí chung; container thay đổi chiều cao. Trạng thái lưu do ViewModel quản lý, nhưng state **mở thanh công cụ** là state trình bày cục bộ.

~~~kotlin
@Composable
fun NoteEditorWithToolbar(
    noteText: String,
    onNoteChange: (String) -> Unit,
    isSaving: Boolean
) {
    var toolsExpanded by rememberSaveable {
        mutableStateOf(false)
    }

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .animateContentSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        OutlinedTextField(
            value = noteText,
            onValueChange = onNoteChange,
            enabled = !isSaving,
            label = { Text("Ghi chú bài học") },
            modifier = Modifier.fillMaxWidth(),
            minLines = 3
        )

        TextButton(
            onClick = { toolsExpanded = !toolsExpanded }
        ) {
            Text(
                if (toolsExpanded) {
                    "Ẩn công cụ"
                } else {
                    "Hiện công cụ"
                }
            )
        }

        if (toolsExpanded) {
            Text("Công cụ: thêm liên kết bài học, đánh dấu ý chính.")
        }

        if (isSaving) {
            LinearProgressIndicator(
                modifier = Modifier.fillMaxWidth()
            )
            Text("Đang lưu trên thiết bị...")
        }
    }
}
~~~

Đoạn này cần import các API Compose Material, layout, animation và state tương ứng. Nó minh họa cách giữ **một TextField** trong khi các phần khác xuất hiện/biến mất.

### 16.1. Tại sao có thể mất focus khi bấm nút mà không phải do animation?

Khi người học **chạm vào nút** hoặc dùng bàn phím để kích hoạt nó, hệ thống focus có thể chuyển theo tương tác thực tế của nút, tùy nền tảng và cách điều hướng. Điều đó khác với mất focus do node TextField bị xóa khỏi composition.

Mục tiêu kiểm thử nên được diễn đạt chính xác:

- **Thay đổi kích thước/vị trí do state hoặc dữ liệu khác** không tự làm mất focus của TextField đang tồn tại.
- **Người dùng chủ động chuyển focus** sang thành phần khác thì focus có thể đổi hợp lý.
- Nếu yêu cầu sản phẩm muốn sau khi bấm công cụ focus quay lại vùng nhập, cần thực hiện **một lần** theo hành động và quy tắc cụ thể, không dựa vào việc animation tự khôi phục focus.

Để kiểm thử thuần việc chuyển động không làm mất focus, nên có một state điều khiển từ bên ngoài hoặc event không giành focus, thay vì lấy việc bấm `TextButton` làm bằng chứng tuyệt đối.

### 16.2. Trạng thái Room và WorkManager không quyết định identity của editor

Khi Room phát ghi chú mới, ViewModel nên hòa giải với bản nháp đang nhập theo chính sách nghiệp vụ. Không tạo hai nhánh:

~~~kotlin
if (syncing) {
    LoadingEditor()
} else {
    ReadyEditor()
}
~~~

nếu mỗi nhánh tự tạo TextField khác nhau mà vẫn muốn giữ focus xuyên suốt việc đồng bộ. Thay vào đó, giữ cùng editor:

~~~kotlin
Column {
    NoteEditor(
        value = draft,
        onValueChange = onDraftChanged
    )

    if (syncing) {
        Text("Đang đồng bộ...")
    }
}
~~~

`NoteEditor` là composable do ứng dụng định nghĩa. Khi chỉ badge/trạng thái nền thay đổi, editor không bị thay; tương tác nhập liệu không cần khởi động lại.

### 16.3. Phân biệt trạng thái UI thoáng qua và dữ liệu bền vững

- `toolsExpanded` có thể dùng `remember` hoặc `rememberSaveable` tùy mong muốn khi màn hình tạo lại.
- `draft` quan trọng nên được quản lý trong ViewModel và lưu bền vững theo chiến lược sản phẩm.
- Ghi chú đã lưu được quan sát qua Room.
- WorkManager xử lý đồng bộ và phát trạng thái qua repository/Room.
- Chuyển động Compose chỉ phản ánh sự thay đổi layout, không tự kết luận dữ liệu đã lưu thành công.

## 17. Chiến lược kiểm thử focus và animation

Chỉ kiểm tra bằng mắt sẽ dễ bỏ sót lỗi mất focus thoáng qua, nhất là khi animation nhanh. Cần mô phỏng thay đổi layout và kiểm tra semantics focus của node nhập.

### 17.1. Ma trận kiểm thử

| Trường hợp | Thao tác | Kết quả mong đợi |
|---|---|---|
| Mở rộng nội dung phụ | Focus vào TextField, thay đổi `expanded` từ bên ngoài | TextField vẫn tồn tại và còn focus |
| Thu gọn panel | Đang nhập, panel phụ biến mất | Nội dung và vùng nhập không bị reset |
| Đổi chiều cao | 120 → 220 dp rồi ngược lại | Không tạo TextField mới, focus vẫn ở node hiện hữu |
| Dịch vị trí | Offset x từ 0 → 40 dp | TextField không bị che/cắt, con trỏ còn nhìn thấy |
| Đổi thứ tự ghi chú | Ghim một mục trong LazyColumn | Item dùng key ổn định, không lẫn state |
| Lọc mất item đang sửa | Bật bộ lọc khiến item bị loại | Chuyển focus theo quy tắc sản phẩm, không cố giữ node đã xóa |
| Bật bàn phím | Focus ô nhập khi panel mở rộng | Con trỏ không bị che bởi IME |
| Thay đổi cấu hình | Xoay máy hoặc resize cửa sổ | Dữ liệu nhập vẫn đúng; layout thích ứng |
| Đồng bộ Room/WorkManager | Nền cập nhật cờ `pendingSync` | Editor không bị thay bởi một cây khác |
| Giảm chuyển động | Bật lựa chọn reduce-motion của sản phẩm/thiết bị | Trạng thái cuối đúng, không phụ thuộc animation để hiểu UI |
| TalkBack / bàn phím ngoài | Điều hướng giữa ô nhập và công cụ | Thứ tự focus có ý nghĩa, không nhảy bất ngờ |

### 17.2. Compose UI test với state thay đổi từ bên ngoài

Ví dụ test tạo một container có kích thước thay đổi, nhưng vẫn dùng **cùng một ô nhập**:

~~~kotlin
@get:Rule
val composeRule = createComposeRule()

@Test
fun expandingPanelDoesNotRemoveFocusedTextField() {
    val expanded = mutableStateOf(false)

    composeRule.setContent {
        var text by remember { mutableStateOf("") }

        Column(
            modifier = Modifier.animateContentSize()
        ) {
            OutlinedTextField(
                value = text,
                onValueChange = { text = it },
                modifier = Modifier.testTag("note_input")
            )

            if (expanded.value) {
                Text("Thông tin phụ")
            }
        }
    }

    composeRule.onNodeWithTag("note_input")
        .performClick()
    composeRule.onNodeWithTag("note_input")
        .performTextInput("Kotlin")

    composeRule.onNodeWithTag("note_input")
        .assertIsFocused()

    composeRule.runOnIdle {
        expanded.value = true
    }

    composeRule.waitForIdle()

    composeRule.onNodeWithTag("note_input")
        .assertIsFocused()

    composeRule.onNodeWithTag("note_input")
        .assertTextContains("Kotlin")
}
~~~

Đây là ví dụ Compose UI test; cần các import JUnit, `createComposeRule`, semantics matcher, test actions, state và modifier tương ứng. Test không nhấn nút khác giữa chừng, nên nó kiểm tra đúng yêu cầu **layout đổi nhưng TextField không bị thay và không tự mất focus**.

Test đơn lẻ chưa bao phủ tất cả phiên bản IME, màn hình, TalkBack hoặc thay đổi cấu hình thực tế. Nên kiểm tra trên emulator và thiết bị thật, đặc biệt với bàn phím đang mở và một editor cuộn dài.

### 17.3. Kiểm tra không sinh TextField thứ hai

Một test hữu ích có thể gắn `testTag("note_input")` vào ô nhập. Sau khi toggle, xác nhận chỉ có **một** node tương ứng trong UI hiện hành. Nếu kiến trúc vô tình tạo hai bản editor trong thời gian AnimatedContent crossfade, cần thiết kế lại hoặc đánh giá cách chuyển focus giữa hai node có thật.

**Chú ý:** số node trong UI test không luôn trùng hoàn toàn với số object nội bộ trong composition; kết hợp kiểm tra semantics, hành vi và cấu trúc code để đánh giá chính xác.

### 17.4. Đo độ mượt

Dùng Android Studio Profiler/System Trace, Frame Timeline và các công cụ benchmark phù hợp với phiên bản Android để đo việc mở/đóng panel trên các thiết bị đại diện. Đừng chỉ dựa vào emulator hiệu năng cao; thiết bị có CPU/RAM yếu, font scale lớn và nội dung dài dễ bộc lộ vấn đề.

## 18. Những lỗi thường gặp

### 18.1. Dùng if/else tạo hai TextField

Khi điều kiện chuyển, node cũ bị thay, làm mất focus hoặc trạng thái nhập. Đặt TextField ở vị trí chung, animation chỉ thay đổi modifier hoặc phần phụ.

### 18.2. Cho TextField nằm trong AnimatedVisibility bị ẩn

Sau animation thoát, node không còn, vì vậy không thể giữ focus trên nó. Nếu việc ẩn là có chủ đích, chuyển focus sang đối tượng còn lại và lưu nháp nếu cần.

### 18.3. Gọi FocusRequester trong mỗi recomposition

Việc giành lại focus liên tục làm người dùng khó chuyển đến control khác. Chỉ gọi khi có event cụ thể, sau khi node được gắn vào composition.

### 18.4. Dùng offset để giải quyết layout thiếu chỗ

Offset có thể gây chồng lấn vì parent vẫn đo vị trí gốc. Với bố cục cần phân bổ lại vùng màn hình, thay đổi layout constraints hoặc dùng adaptive layout.

### 18.5. Quên stable key trong LazyColumn

Khi sắp xếp lại item, state gắn theo vị trí có thể đi nhầm sang item khác. Dùng khóa duy nhất, ổn định theo bản ghi, đặc biệt khi có TextField bên trong item.

### 18.6. Tưởng rememberSaveable giữ focus vô điều kiện

State văn bản và saved instance state khác với focus node đang tồn tại. Sau Activity recreation, văn bản có thể khôi phục nhưng focus cần tuân thủ lifecycle và yêu cầu UX.

### 18.7. Đổi toàn bộ editor sang Loading khi đang đồng bộ

Nếu mỗi pha trạng thái tạo một editor mới, focus bị ngắt dù dữ liệu chưa mất. Giữ editor ổn định và hiển thị tiến trình dưới dạng thông tin phụ khi có thể.

### 18.8. Không kiểm tra IME và font scale

Một trường nhập có thể vẫn focus nhưng bị bàn phím che hoặc cắt do chiều cao animation. Test resize, insets, cuộn và kích thước chữ.

### 18.9. Animation là nguồn gây side effect nghiệp vụ

Gọi DAO, network hoặc lên lịch WorkManager từ một Composable đang hoạt ảnh hóa có thể tạo thao tác trùng khi recomposition. Tách logic nghiệp vụ vào ViewModel/repository và dùng event đúng vòng đời.

### 18.10. Chỉ tối ưu cảm giác mà bỏ qua khả năng tiếp cận

Chuyển động có thể gây khó chịu cho người dùng nhạy cảm với animation hoặc khiến TalkBack mất ngữ cảnh. Thiết kế trạng thái cuối đủ rõ ràng và cung cấp cách giảm chuyển động khi cần.

## 19. Bài thực hành: chỉnh sửa ghi chú khi mở bảng gợi ý

**Bối cảnh giả định.** Ứng dụng Android bằng Kotlin/Jetpack Compose cho phép người học sửa nội dung ghi chú của bài giảng. Trên màn có `OutlinedTextField`, một nút **Hiện/Ẩn gợi ý**, danh sách từ khóa liên quan từ Room và một nhãn trạng thái đồng bộ của WorkManager.

Khi bật gợi ý, panel bên dưới mở rộng mượt. Người học đang gõ **không được mất nội dung chỉ vì animation**. Nếu trạng thái đồng bộ đổi từ **Chờ gửi** sang **Đã đồng bộ**, editor vẫn phải tồn tại. Trong danh sách từ khóa, item được sắp xếp lại theo mức độ liên quan.

### Yêu cầu

1. Tạo `FocusSafeNoteEditor` với đúng một `OutlinedTextField`, state văn bản ổn định và cờ mở panel.
2. Dùng `animateContentSize()` để container mở rộng/thu gọn. Giải thích vì sao không nên đặt TextField vào hai nhánh `if/else` khác nhau.
3. Tạo phiên bản thay đổi chiều cao TextField từ 120 dp lên 220 dp bằng `animateDpAsState()`; ghi rõ giới hạn của kích thước cố định.
4. Tạo ví dụ dịch ô tìm kiếm 40 dp bằng `animateIntOffsetAsState()`; chỉ ra vì sao cần chừa không gian cho vị trí mới.
5. Với danh sách từ khóa, dùng `LazyColumn` và `key` ổn định theo ID. Giải thích khi nào `animateItem()` có ích.
6. Thử focus vào ô nhập rồi thay đổi `showTips` **từ state bên ngoài**, không bấm sang control khác. Xác minh ô nhập vẫn focus và văn bản giữ nguyên.
7. Thử cùng kịch bản với bàn phím ảo đang mở, font scale lớn và cửa sổ hẹp. Cần làm gì nếu ô nhập bị che?
8. Đảm bảo việc WorkManager cập nhật `SyncStatus` không tạo một TextField mới hoặc tự lưu dữ liệu ở mỗi frame animation.
9. Nếu người dùng lọc khiến item ghi chú đang sửa biến khỏi danh sách, đề xuất hành vi focus mới hợp lý và cách giữ bản nháp.

### Gợi ý tự đối chiếu

Một cấu trúc cơ bản:

~~~kotlin
@Composable
fun NoteEditorBody(
    text: String,
    onTextChanged: (String) -> Unit,
    showTips: Boolean,
    syncMessage: String
) {
    Column(
        modifier = Modifier.animateContentSize()
    ) {
        OutlinedTextField(
            value = text,
            onValueChange = onTextChanged,
            label = { Text("Nội dung ghi chú") }
        )

        if (showTips) {
            Text("Gợi ý học tập")
        }

        Text(syncMessage)
    }
}
~~~

Các tham số đầu vào được cung cấp bởi owner state phù hợp: ViewModel quản lý bản nháp/đồng bộ, Compose hoặc ViewModel quản lý trạng thái panel theo nhu cầu. Chỉ có một `OutlinedTextField` được viết ở vị trí chung; nội dung phụ có thể đổi mà không loại input.

Để giữ focus ổn định:

- Không tạo bản TextField thứ hai trong nhánh riêng khi mở rộng.
- Không reset `text` chỉ vì `showTips` đổi.
- Không gọi `requestFocus()` lặp mỗi lần recomposition.
- Kiểm tra bàn phím, viewport và vùng cuộn sau khi kích thước thay đổi.
- Khi một item thực sự bị xóa khỏi UI, chuyển focus theo quy tắc nghiệp vụ thay vì cố giữ node không còn.

### Câu hỏi mở rộng

Ứng dụng chuyển từ editor dạng thẻ nhỏ sang editor toàn màn hình bằng `AnimatedContent`. Cả hai nhánh đều chứa một `OutlinedTextField`, nhưng focus bị mất đúng lúc bắt đầu chuyển tiếp. Bạn sẽ thiết kế lại như thế nào để **cùng một editor tồn tại liên tục**? Khi nào việc cố giữ focus lại **không phù hợp**, ví dụ người học chủ động đóng form? Hãy nêu ít nhất hai ca kiểm thử phân biệt focus bị mất do thay node và focus chuyển do tương tác hợp lệ.

## 20. Checklist áp dụng vào dự án

- [ ] Tôi đã xác định chuyển động cần **đổi kích thước**, **đổi vị trí** hay **thay nội dung**.
- [ ] TextField đang focus vẫn là **cùng một node logic** trong quá trình thay đổi nếu yêu cầu UX cần giữ focus.
- [ ] Giá trị text/draft được giữ ở owner state phù hợp, không khởi tạo trong nhánh bị xóa.
- [ ] `animateContentSize()` được đặt ở vị trí modifier phù hợp với kích thước cần hoạt ảnh hóa.
- [ ] `animateDpAsState()` được dùng khi kích thước mục tiêu được điều khiển rõ bởi state.
- [ ] `offset` không làm che hoặc cắt nội dung vì parent thiếu chỗ.
- [ ] Lazy list dùng khóa ổn định khi item có state/focus hoặc cần animation placement.
- [ ] `FocusRequester` được tạo ổn định, chỉ gọi `requestFocus()` khi có ý định tương tác rõ.
- [ ] Khi item thực sự bị ẩn/xóa, tôi đã xác định mục tiêu focus tiếp theo thay vì giữ focus trên node không còn.
- [ ] Layout đáp ứng IME, font scale, screen size và đa cửa sổ.
- [ ] Tùy chọn giảm chuyển động và TalkBack được kiểm tra; animation không truyền tải trạng thái duy nhất.
- [ ] ViewModel, Room và WorkManager không bị gọi lặp do recomposition/frame animation.
- [ ] Có kiểm thử focus, văn bản, sắp xếp item, cancellation và trạng thái đồng bộ.
- [ ] Đã đo độ mượt trên thiết bị đại diện, không chỉ xem Preview.

## 21. Tài liệu tham khảo

- [Android Developers — Animation in Compose](https://developer.android.com/develop/ui/compose/animation/introduction): tổng quan API animation.
- [Android Developers — Animate composable size changes](https://developer.android.com/develop/ui/compose/animation/composables-modifiers): `animateContentSize`, `AnimatedVisibility` và `AnimatedContent`.
- [Android Developers — Animate values with animate*AsState](https://developer.android.com/develop/ui/compose/animation/value-based): hoạt ảnh hóa giá trị kích thước và vị trí.
- [Android Developers — Focus in Compose](https://developer.android.com/develop/ui/compose/touch-input/focus): focus, FocusRequester và điều khiển bàn phím.
- [Android Developers — Lists and grids in Compose](https://developer.android.com/develop/ui/compose/lists): khóa item, cấu trúc Lazy list và animation.
- [Android Developers — Keyboard input](https://developer.android.com/develop/ui/compose/text/user-input): tương tác nhập liệu trong Compose.
- [Android Developers — Window insets](https://developer.android.com/develop/ui/compose/system/insets): xử lý IME và vùng khả dụng.
- [Android Developers — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility): semantics và điều hướng hỗ trợ tiếp cận.
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing): kiểm thử state và hành vi giao diện.
- [Android Developers — Performance](https://developer.android.com/topic/performance): công cụ phân tích độ mượt, khung hình và hiệu năng Android.

**Ghi nhớ:** muốn hoạt ảnh hóa kích thước hoặc vị trí **mà không làm mất focus**, trước hết hãy giữ nguyên **danh tính của ô nhập đang focus**. Dùng `animateContentSize` hoặc `animate*AsState` để thay đổi kích thước/vị trí, không thay TextField bằng một node khác chỉ để đổi bố cục. Sau đó kiểm tra thêm bàn phím, viewport, stable key trong danh sách và trạng thái nghiệp vụ từ ViewModel/Room/WorkManager để chuyển động vừa mượt vừa đúng.
