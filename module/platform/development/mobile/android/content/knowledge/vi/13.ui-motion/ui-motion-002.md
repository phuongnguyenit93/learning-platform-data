# Thực hiện chuyển tiếp khi mở và đóng phần sửa ghi chú

## Mục tiêu học tập

Trong ứng dụng Android dùng **Kotlin và Jetpack Compose**, người dùng thường xem một ghi chú ở trạng thái chỉ đọc rồi nhấn **Sửa** để mở biểu mẫu nhập tiêu đề, nội dung. Khi nhấn **Hủy**, **Đóng** hoặc lưu thành công, biểu mẫu thu lại và màn hình trở về chế độ xem. Nếu phần sửa xuất hiện và biến mất đột ngột, người dùng có thể khó nhận ra giao diện vừa thay đổi ở đâu. Một chuyển động ngắn, nhất quán giúp diễn đạt mối liên hệ giữa **thẻ ghi chú** và **vùng chỉnh sửa**.

Bài thuộc chương **Chuyển động giao diện** hướng dẫn thực hiện chính xác chuyển tiếp **mở và đóng phần sửa ghi chú**, từ quản lý trạng thái đến animation và kiểm thử. Nội dung gắn với kiến trúc Android: **ViewModel** nắm trạng thái nghiệp vụ, **Room** lưu dữ liệu, **WorkManager** đảm nhiệm đồng bộ khi mất mạng, còn composable phụ trách hiển thị chuyển động.

Sau bài học, bạn có thể:

- Phân biệt **trạng thái biên tập** với **tiến trình chuyển tiếp** và **trạng thái lưu dữ liệu**.
- Dùng **AnimatedVisibility** cùng **expandVertically/shrinkVertically** và **fadeIn/fadeOut** để hiện/ẩn vùng sửa ghi chú.
- Chọn **animateContentSize**, **AnimatedContent** hoặc **updateTransition** cho những kiểu chuyển đổi giao diện khác nhau.
- Hoist trạng thái mở/đóng và dữ liệu bản nháp lên chủ sở hữu phù hợp để phần UI tái sử dụng được.
- Điều phối **focus**, bàn phím ảo, validation và thao tác Lưu/Hủy mà không làm mất nội dung.
- Kiểm tra animation ở chế độ sáng/tối, cấu hình thiết bị, thiết lập giảm chuyển động và Compose UI test.
- Tránh các lỗi tạo hiệu ứng giật, thao tác bị kích hoạt hai lần, kết quả cũ ghi đè state và animation không kết thúc.

> **Bối cảnh minh họa:** Một thẻ ghi chú hiển thị tiêu đề và nội dung. Nhấn **Sửa** để mở biểu mẫu ngay bên dưới thẻ; nhấn **Hủy** để đóng không lưu; nhấn **Lưu** để gửi yêu cầu đến chủ sở hữu. Các giá trị thời lượng trong bài mang tính ví dụ thiết kế, không phải quy chuẩn bắt buộc cho mọi ứng dụng.

## 1. Xác định luồng tương tác trước khi viết animation

Trước hết hãy định nghĩa rõ **khi nào mở, khi nào đóng và sự kiện nào thay đổi dữ liệu**.

| Tình huống | Trạng thái giao diện cần có | Điều không nên làm |
|---|---|---|
| Mở ghi chú ở chế độ xem | Tóm tắt hiển thị, biểu mẫu chưa xuất hiện | Tự tạo coroutine chạy animation khi chưa có yêu cầu |
| Nhấn **Sửa** | Vùng nhập xuất hiện qua chuyển tiếp mở | Ghi thay đổi vào Room ngay khi mới mở |
| Đang nhập | Giá trị bản nháp cập nhật, vùng sửa vẫn mở | Reset bản nháp khi composable recomposition |
| Nhấn **Hủy** | Bỏ các thay đổi chưa lưu theo chính sách, vùng nhập thu lại | Vô tình ghi bản nháp vào Room |
| Nhấn **Lưu** với dữ liệu không hợp lệ | Giữ vùng nhập mở, hiện lỗi | Đóng trước rồi không cho người dùng sửa |
| Nhấn **Lưu** với dữ liệu hợp lệ | Hiện trạng thái đang lưu, chờ kết quả | Báo lưu thành công khi repository chưa trả về |
| Lưu thành công | Cập nhật ghi chú đã lưu và đóng vùng nhập | Hiển thị dữ liệu cũ trong lúc đóng |
| Lưu thất bại | Giữ bản nháp, thông báo lỗi và cho thử lại | Xóa bản nháp hoặc đóng form khi không lưu được |

Sơ đồ trạng thái đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> Viewing
    Viewing --> Editing: Nhấn Sửa
    Editing --> Viewing: Hủy
    Editing --> Saving: Lưu hợp lệ
    Editing --> Editing: Lưu không hợp lệ
    Saving --> Viewing: Lưu thành công
    Saving --> Editing: Lưu thất bại
~~~

**Animation không thay thế state machine.** Animation là cách **biểu diễn trực quan** quá trình từ Viewing đến Editing hoặc ngược lại; trạng thái dữ liệu cho biết người dùng thực sự đang ở chế độ nào. Nếu chỉ nhìn vào alpha đang bằng 0 hay chiều cao đang thu nhỏ để quyết định dữ liệu có được lưu hay không, logic nghiệp vụ sẽ lệ thuộc vào thời gian vẽ.

## 2. Một cách làm đột ngột và giới hạn của nó

Giả sử giao diện ban đầu viết:

~~~kotlin
@Composable
fun SimpleNoteEditor() {
    var editing by rememberSaveable { mutableStateOf(false) }

    Column {
        Text("Ghi chú Kotlin")
        Button(onClick = { editing = !editing }) {
            Text(if (editing) "Đóng" else "Sửa")
        }

        if (editing) {
            OutlinedTextField(
                value = "Nội dung mẫu",
                onValueChange = {},
                label = { Text("Nội dung") }
            )
        }
    }
}
~~~

**if (editing)** là một cách hợp lệ để hiển thị có điều kiện, nhưng khi trạng thái đổi, trường nhập xuất hiện hoặc biến mất gần như ngay lập tức, không có **chuyển tiếp vào/ra**. Ví dụ cũng cố định value và bỏ qua callback, nên **chưa phải biểu mẫu nhập liệu thật**.

Quan trọng hơn, nếu chỉ thay phần **if** bằng animation nhưng để giá trị bản nháp trong một composable bị xóa khỏi composition khi đóng, người dùng có thể mất nội dung trước khi xác nhận Lưu. Vì vậy, trước khi chọn animation, cần **xác định chủ sở hữu state**.

Mục tiêu của bài là thay đổi theo hướng:

~~~mermaid
flowchart LR
    A["editing = false<br/>Chỉ xem"] -->|"onEditClick"| B["editing = true<br/>Vùng nhập mở"]
    B -->|"onCancelClick"| A
    B -->|"onSaveClick"| C["saving = true<br/>Lưu dữ liệu"]
    C -->|"Thành công"| A
    C -->|"Thất bại"| B
~~~

## 3. AnimatedVisibility: công cụ chính để mở và đóng một vùng

**AnimatedVisibility** là lựa chọn trực tiếp khi một phần nội dung cần **xuất hiện** và **biến mất** theo một Boolean.

~~~kotlin
@Composable
fun ExpandableEditorDemo() {
    var editing by rememberSaveable {
        mutableStateOf(false)
    }

    Column {
        TextButton(onClick = { editing = !editing }) {
            Text(if (editing) "Đóng phần sửa" else "Mở phần sửa")
        }

        AnimatedVisibility(
            visible = editing,
            enter = fadeIn(
                animationSpec = tween(durationMillis = 180)
            ) + expandVertically(
                animationSpec = tween(durationMillis = 220),
                expandFrom = Alignment.Top
            ),
            exit = fadeOut(
                animationSpec = tween(durationMillis = 140)
            ) + shrinkVertically(
                animationSpec = tween(durationMillis = 180),
                shrinkTowards = Alignment.Top
            ),
            label = "noteEditorVisibility"
        ) {
            Text("Đây là phần sửa ghi chú.")
        }
    }
}
~~~

Các API chính trong đoạn ví dụ thuộc **androidx.compose.animation** và **androidx.compose.animation.core**. Cần import **AnimatedVisibility**, **fadeIn**, **fadeOut**, **expandVertically**, **shrinkVertically**, **tween**, cùng các thành phần Compose UI như **Alignment**.

**Ý nghĩa từng hiệu ứng:**

- **fadeIn**: tăng độ mờ từ không nhìn thấy đến hiển thị.
- **expandVertically**: thay đổi chiều cao vùng nội dung từ kích thước khởi đầu đến kích thước cần thiết.
- **fadeOut**: giảm độ mờ khi đóng.
- **shrinkVertically**: thu chiều cao vùng về trạng thái ẩn.
- Toán tử **+** kết hợp nhiều **EnterTransition** hoặc nhiều **ExitTransition** của cùng loại, để chúng diễn ra như một chuyển tiếp.
- **label** cung cấp tên hữu ích khi quan sát animation trong công cụ kiểm tra.

**Thời lượng 180–220 ms** là ví dụ để thấy chuyển động vừa đủ rõ trên thiết bị. Thời lượng thực tế cần được thử nghiệm theo sản phẩm và thiết lập hỗ trợ tiếp cận; không có một con số đúng cho mọi tình huống.

### Tại sao không chỉ dùng alpha?

Nếu chỉ dùng **Modifier.alpha(if (editing) 1f else 0f)**, thành phần có thể **vẫn tồn tại trong layout và semantics**, vẫn chiếm chỗ hoặc nhận thao tác dù gần như trong suốt. **AnimatedVisibility** quản lý vòng đời nội dung có điều kiện: nó giữ nội dung trong composition khi cần thực hiện exit transition và loại khỏi composition sau khi exit hoàn tất.

Đây là khác biệt quan trọng đối với vùng sửa ghi chú có **TextField**, focus và nút bấm. Tuy nhiên, **trong thời gian exit đang chạy**, nội dung có thể vẫn còn trong composition; cần chủ động vô hiệu hóa tương tác không phù hợp và xử lý focus khi đóng.

## 4. Nội dung được giữ lại bao lâu khi đóng?

Giả sử người dùng nhấn Hủy và **editing** đổi thành false:

1. Compose nhận trạng thái mới.
2. **AnimatedVisibility** bắt đầu chạy **exit transition**.
3. Nội dung vùng sửa có thể còn được vẽ trong một khoảng thời gian để hoàn thành hiệu ứng thu nhỏ và mờ dần.
4. Sau khi các transition thuộc AnimatedVisibility kết thúc, nội dung được loại khỏi composition.

Vì thế cần phân biệt:

- **editing = false**: nghiệp vụ/điều khiển UI đã yêu cầu đóng.
- **Nội dung còn nhìn thấy trong 180 ms**: hiệu ứng đang thoát, không phải yêu cầu đóng bị bỏ qua.
- **Nội dung bị loại khỏi composition**: các state chỉ tạo bằng **remember** bên trong nội dung có thể mất.

Với văn bản bản nháp, nên giữ giá trị **ở chủ sở hữu bên ngoài vùng AnimatedVisibility** (cha chung hoặc ViewModel), không dựa vào những biến chỉ tồn tại trong nội dung có thể bị xóa.

~~~kotlin
@Composable
fun DraftOwnershipDemo() {
    var editing by rememberSaveable { mutableStateOf(false) }
    var draft by rememberSaveable { mutableStateOf("") }

    Column {
        TextButton(onClick = { editing = !editing }) {
            Text(if (editing) "Đóng" else "Sửa")
        }

        AnimatedVisibility(visible = editing) {
            OutlinedTextField(
                value = draft,
                onValueChange = { draft = it },
                label = { Text("Bản nháp") }
            )
        }
    }
}
~~~

Trong ví dụ, **draft** nằm ở **DraftOwnershipDemo**, không nằm bên trong AnimatedVisibility, nên vẫn có thể giữ khi vùng nhập đóng rồi mở lại trong cùng vòng đời của chủ sở hữu. Lưu hay bỏ bản nháp khi người dùng nhấn Hủy là **quy tắc sản phẩm**, không phải hành vi mặc định của AnimatedVisibility.

### Không dùng callback kết thúc animation để xác nhận lưu thành công

Lưu dữ liệu vào Room hoặc máy chủ có kết quả riêng. **Exit transition hoàn tất** chỉ nói rằng hiệu ứng đóng đã xong, **không nói rằng transaction database thành công**. Hãy đặt quyết định đóng trong state owner **sau khi thao tác lưu đã hoàn tất thành công**; animation chỉ hiển thị kết quả của quyết định đó.

## 5. Thiết kế API của vùng sửa có thể tái sử dụng

Ta mô tả một ghi chú và bản nháp bằng các kiểu dữ liệu thuần Kotlin:

~~~kotlin
data class Note(
    val id: Long,
    val title: String,
    val body: String
)

data class NoteDraft(
    val title: String,
    val body: String
)
~~~

Một vùng sửa có thể tái sử dụng nên nhận **state và callbacks**, thay vì tự gọi ViewModel:

~~~kotlin
@Composable
fun NoteEditorPanel(
    note: Note,
    editing: Boolean,
    draft: NoteDraft,
    saving: Boolean,
    errorMessage: String?,
    onEditClick: () -> Unit,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSaveClick: () -> Unit,
    onCancelClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    // Chỉ tổ chức UI và chuyển động.
}
~~~

**Vai trò các tham số:**

| Tham số | Ai thường sở hữu? | Ý nghĩa |
|---|---|---|
| **note** | Repository/Room được trình bày qua ViewModel | Phiên bản đã lưu |
| **editing** | Composable cha hoặc ViewModel | Vùng sửa cần mở hay đóng |
| **draft** | Cha hoặc ViewModel | Văn bản chưa xác nhận lưu |
| **saving** | ViewModel | Đang thực hiện thao tác ghi |
| **errorMessage** | ViewModel/owner | Lỗi validation hoặc lưu để UI hiển thị |
| **onEditClick** | Callback gửi lên chủ sở hữu | Bắt đầu phiên sửa |
| **onTitleChange/onBodyChange** | Callback gửi lên chủ sở hữu | Cập nhật bản nháp |
| **onSaveClick/onCancelClick** | Callback gửi lên chủ sở hữu | Yêu cầu lưu hoặc hủy |

**Không cần truyền nguyên ViewModel xuống component.** Làm vậy sẽ khiến component phụ thuộc trực tiếp vào một lớp nghiệp vụ, khó dùng lại ở Preview, màn hình khác hoặc Compose UI test.

## 6. Ví dụ chính: NoteEditorPanel có hiệu ứng mở và đóng

Đoạn dưới đây là một composable **stateless đối với dữ liệu ghi chú**. Nó có hai phần: **thông tin tóm tắt** luôn nhìn thấy và **vùng sửa** được AnimatedVisibility điều khiển.

~~~kotlin
@Composable
fun NoteEditorPanel(
    note: Note,
    editing: Boolean,
    draft: NoteDraft,
    saving: Boolean,
    errorMessage: String?,
    onEditClick: () -> Unit,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSaveClick: () -> Unit,
    onCancelClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    val focusManager = LocalFocusManager.current
    val keyboardController =
        LocalSoftwareKeyboardController.current

    Column(
        modifier = modifier
            .fillMaxWidth()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = note.title,
                    style = MaterialTheme.typography.titleMedium
                )
                Text(
                    text = note.body,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
            }
            TextButton(
                onClick = onEditClick,
                enabled = !editing && !saving,
                modifier = Modifier.testTag("openEditor")
            ) {
                Text("Sửa")
            }
        }

        AnimatedVisibility(
            visible = editing,
            enter = fadeIn(
                animationSpec = tween(180)
            ) + expandVertically(
                animationSpec = tween(220),
                expandFrom = Alignment.Top
            ),
            exit = fadeOut(
                animationSpec = tween(140)
            ) + shrinkVertically(
                animationSpec = tween(180),
                shrinkTowards = Alignment.Top
            ),
            label = "noteEditor"
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("editorContent"),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                OutlinedTextField(
                    value = draft.title,
                    onValueChange = onTitleChange,
                    label = { Text("Tiêu đề") },
                    singleLine = true,
                    enabled = editing && !saving,
                    modifier = Modifier
                        .fillMaxWidth()
                        .testTag("draftTitle")
                )

                OutlinedTextField(
                    value = draft.body,
                    onValueChange = onBodyChange,
                    label = { Text("Nội dung") },
                    minLines = 3,
                    maxLines = 6,
                    enabled = editing && !saving,
                    modifier = Modifier
                        .fillMaxWidth()
                        .testTag("draftBody")
                )

                if (errorMessage != null) {
                    Text(
                        text = errorMessage,
                        color = MaterialTheme.colorScheme.error
                    )
                }

                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    OutlinedButton(
                        enabled = editing && !saving,
                        modifier = Modifier.testTag("cancelEdit"),
                        onClick = {
                            keyboardController?.hide()
                            focusManager.clearFocus()
                            onCancelClick()
                        }
                    ) {
                        Text("Hủy")
                    }

                    Button(
                        enabled = editing && !saving,
                        modifier = Modifier.testTag("saveEdit"),
                        onClick = onSaveClick
                    ) {
                        Text(if (saving) "Đang lưu..." else "Lưu")
                    }
                }
            }
        }
    }
}
~~~

Các import cần thiết bao gồm **AnimatedVisibility**, **fadeIn**, **fadeOut**, **expandVertically**, **shrinkVertically**, **tween**, **Alignment**, **Modifier**, các layout Compose, **MaterialTheme**, **TextOverflow**, **LocalFocusManager**, **LocalSoftwareKeyboardController** và **testTag**. Các lớp Note và NoteDraft đã định nghĩa ở mục 5.

### Giải thích cơ chế

1. Thẻ hiển thị **note.title** và **note.body** từ bản ghi đã lưu. Đây không phải bản nháp.
2. Nút Sửa có **onEditClick**. Khi chủ sở hữu đặt **editing = true**, vùng sửa mở dần.
3. Các trường nhận **draft.title/draft.body** và gửi thay đổi qua callbacks; form không giữ bản sao thứ hai của dữ liệu.
4. Khi nhấn Hủy, UI yêu cầu ẩn IME và bỏ focus rồi thông báo cho chủ sở hữu qua **onCancelClick**.
5. Khi nhấn Lưu, callback **onSaveClick** yêu cầu tầng nghiệp vụ thực hiện. Biến **saving** và thông báo lỗi sẽ được cập nhật từ chủ sở hữu.
6. Vì **AnimatedVisibility** có thể giữ content trong lúc đóng, các trường và nút được vô hiệu hóa khi **editing = false** hoặc **saving = true**, tránh kích hoạt tương tác từ nội dung đang thoát.

**Lưu ý về nút Sửa:** nó vẫn là một thành phần trong cây, nhưng bị disable khi vùng sửa mở. Với thiết kế khác, có thể thay bằng nút **Thu gọn** hoặc đặt thao tác Hủy ngoài vùng animated; khi đó cần xác định rõ ngữ nghĩa của đóng so với bỏ thay đổi.

**Lưu ý về nút Lưu:** ví dụ chỉ vô hiệu hóa nút khi đang đóng hoặc đang lưu; người dùng vẫn có thể nhấn Lưu với tiêu đề trống để nhận thông báo validation từ chủ sở hữu. **ViewModel/repository** chịu trách nhiệm xác thực dữ liệu, không dựa vào trạng thái enable của nút để bảo đảm tính hợp lệ.

### Vì sao không đóng vùng sửa ngay khi nhấn Lưu?

Một thao tác ghi Room có thể thất bại, nhất là khi lưu tệp, kiểm tra tính hợp lệ, quota hoặc trạng thái database thay đổi. Nếu **editing** được đặt false trước khi suspend DAO trả kết quả, người dùng có thể mất bản nháp hoặc không thấy lỗi.

Cách đúng ở ví dụ ứng dụng là: **onSaveClick → saving = true → repository.save() → success: editing = false**, còn khi thất bại **saving = false + errorMessage** và giữ editing = true. Sau đó animation đóng chạy tự nhiên theo state mới.

## 7. Wrapper demo để chạy mà không cần Room

Để xem animation và kiểm tra hành vi ngay trong Preview hoặc một màn hình mẫu, tạo chủ sở hữu state cục bộ. Đoạn demo dưới đây **chỉ cập nhật dữ liệu trong bộ nhớ**, không khẳng định đã ghi database.

~~~kotlin
@Composable
fun NoteEditorDemo(initialNote: Note) {
    var note by remember(initialNote.id) {
        mutableStateOf(initialNote)
    }
    var editing by rememberSaveable(initialNote.id) {
        mutableStateOf(false)
    }
    var draftTitle by rememberSaveable(initialNote.id) {
        mutableStateOf(initialNote.title)
    }
    var draftBody by rememberSaveable(initialNote.id) {
        mutableStateOf(initialNote.body)
    }
    var error by remember { mutableStateOf<String?>(null) }

    NoteEditorPanel(
        note = note,
        editing = editing,
        draft = NoteDraft(draftTitle, draftBody),
        saving = false,
        errorMessage = error,
        onEditClick = {
            draftTitle = note.title
            draftBody = note.body
            error = null
            editing = true
        },
        onTitleChange = { draftTitle = it },
        onBodyChange = { draftBody = it },
        onCancelClick = {
            error = null
            editing = false
        },
        onSaveClick = {
            val title = draftTitle.trim()
            if (title.isEmpty()) {
                error = "Tiêu đề không được để trống"
            } else {
                note = note.copy(
                    title = title,
                    body = draftBody
                )
                editing = false
                error = null
            }
        }
    )
}
~~~

**Điểm cần nhớ về demo:** bản ghi **note** được giữ bằng **remember**, không phải Room. Khi ứng dụng đổi cấu hình, bản ghi đã sửa trong bộ nhớ của demo có thể mất; việc **draftTitle/draftBody** được nhớ bằng rememberSaveable không đồng nghĩa dữ liệu đó đã được lưu bền vững. Trong ứng dụng thật, cần dùng ViewModel/repository và khôi phục đúng từ Room hoặc state đã lưu.

**Một chi tiết UX:** khi nhấn Hủy, demo giữ nguyên chuỗi draft trong bộ nhớ trong lúc hiệu ứng thu lại để văn bản **không bất ngờ nhảy về nội dung cũ khi đang fade out**; bản ghi **note** hoàn toàn không đổi. Khi người dùng nhấn Sửa lần sau, callback **onEditClick** khởi tạo lại draft từ bản ghi đã lưu, nên các thay đổi cũ thực sự bị bỏ. Nếu sản phẩm muốn nút Đóng chỉ thu gọn tạm thời nhưng **giữ bản nháp để sửa tiếp**, hãy định nghĩa callback khác; không mặc định Hủy và Thu gọn có cùng ý nghĩa.

## 8. animateContentSize: một giải pháp thay thế cho thay đổi kích thước

**Modifier.animateContentSize()** tự nội suy thay đổi kích thước của một layout khi nội dung bên trong thay đổi. Nó hữu ích khi bố cục mở rộng/thu gọn tự nhiên, không cần mô tả riêng enter và exit transition.

~~~kotlin
@Composable
fun NoteDetailsWithAnimatedSize() {
    var expanded by remember { mutableStateOf(false) }

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .animateContentSize()
            .clickable { expanded = !expanded }
            .padding(12.dp)
    ) {
        Text("Ghi chú Kotlin")
        if (expanded) {
            Text("Đoạn mô tả được mở rộng.")
            Text("Có thể chứa nhiều dòng nội dung hơn.")
        }
    }
}
~~~

Ở đây, nội dung vẫn được thêm/bỏ bằng **if**, còn **animateContentSize()** làm layout thay đổi kích thước mượt hơn. Nó **không tự tạo hiệu ứng fade** cho các child mới hoặc child bị xóa.

| Kỹ thuật | Khi nên dùng | Điều cần chú ý |
|---|---|---|
| **AnimatedVisibility** | Cần hiệu ứng xuất hiện/biến mất của cả vùng nhập | Giữ content trong exit; quản lý focus và state |
| **animateContentSize** | Chỉ cần chuyển chiều cao/kích thước mượt khi nội dung thay đổi | Không tự fade từng thành phần |
| **AnimatedContent** | Thay thế nội dung **chế độ xem ↔ chế độ sửa** trong cùng một vùng | Hai phiên bản nội dung có thể đồng thời tồn tại tạm thời khi transition |
| **updateTransition** | Nhiều thuộc tính cùng được điều khiển bởi một trạng thái chuyển tiếp | Tốn nhiều mã hơn; phù hợp khi cần phối hợp rõ |

**Không mặc định chồng animateContentSize lên AnimatedVisibility** cho cùng một thay đổi chiều cao. Hai cơ chế cùng điều chỉnh kích thước có thể tạo chuyển động ngoài dự kiến, đo layout nhiều lần hoặc gây giật. Hãy bắt đầu bằng một cơ chế chính, đo và thử nghiệm trước khi kết hợp.

## 9. AnimatedContent: thay toàn bộ chế độ xem bằng chế độ sửa

Trong một thiết kế khác, vùng **xem** và vùng **sửa** dùng chung một khu vực; khi nhấn Sửa, toàn bộ nội dung được thay bằng biểu mẫu. **AnimatedContent** thường diễn đạt loại chuyển trạng thái này tốt hơn AnimatedVisibility:

~~~kotlin
@Composable
fun NoteModeSwitcher(
    editing: Boolean,
    note: Note,
    draft: NoteDraft,
    onTitleChange: (String) -> Unit
) {
    AnimatedContent(
        targetState = editing,
        transitionSpec = {
            fadeIn(
                animationSpec = tween(200)
            ) togetherWith fadeOut(
                animationSpec = tween(150)
            )
        },
        label = "noteMode"
    ) { targetEditing ->
        if (targetEditing) {
            OutlinedTextField(
                value = draft.title,
                onValueChange = onTitleChange,
                label = { Text("Sửa tiêu đề") }
            )
        } else {
            Text(note.title)
        }
    }
}
~~~

**AnimatedContent** nhận **targetState** và tạo transition giữa nội dung tương ứng với trạng thái cũ/mới. Trong thời gian animation, nội dung của hai trạng thái có thể cùng tồn tại; không nên đặt hai form có thể tương tác và đang giữ focus mà không có chính sách rõ ràng.

**Điểm quyết định lựa chọn:**

- Nếu **tóm tắt ghi chú luôn hiện**, chỉ phần sửa xuất hiện bên dưới → **AnimatedVisibility** phù hợp.
- Nếu **vùng xem bị thay hoàn toàn bằng editor** → **AnimatedContent** thể hiện đúng chuyển đổi.
- Nếu chỉ muốn thẻ **nở cao dần** khi thông tin chi tiết xuất hiện → **animateContentSize** có thể đơn giản hơn.

Với AnimatedContent, **phải dùng tham số targetEditing trong nội dung lambda** để Compose biết nội dung ứng với trạng thái đích; tránh vô tình đọc một biến khác khiến chuyển tiếp không theo dõi đúng hai trạng thái.

## 10. updateTransition: phối hợp màu, alpha và độ lớn

Có sản phẩm muốn khi bắt đầu sửa, thẻ ghi chú đổi màu nền nhẹ, viền nổi bật và một biểu tượng chuyển động. Khi nhiều thuộc tính **phải cùng phản ứng theo một state**, có thể dùng **updateTransition**:

~~~kotlin
@Composable
fun EditingSurface(
    editing: Boolean,
    content: @Composable () -> Unit
) {
    val transition = updateTransition(
        targetState = editing,
        label = "editingSurface"
    )

    val containerColor by transition.animateColor(
        label = "backgroundColor",
        transitionSpec = { tween(200) }
    ) { isEditing ->
        if (isEditing) {
            MaterialTheme.colorScheme.primaryContainer
        } else {
            MaterialTheme.colorScheme.surface
        }
    }

    val elevation by transition.animateDp(
        label = "tonalElevation",
        transitionSpec = { tween(200) }
    ) { isEditing ->
        if (isEditing) 4.dp else 0.dp
    }

    Surface(
        color = containerColor,
        tonalElevation = elevation
    ) {
        content()
    }
}
~~~

**animateColor** và **animateDp** là các extension của Transition trong hệ thống animation Compose; thêm các import đúng với phiên bản Compose. Giá trị **containerColor/elevation** đều xuất phát từ **editing**, nên không cần hai Boolean độc lập có nguy cơ lệch nhau.

**Không nên đưa updateTransition vào tất cả tình huống** chỉ vì nó mạnh: một fade hoặc một vùng mở/đóng thường không cần cấu trúc phức tạp. Nếu chỉ một giá trị màu cần thay đổi, **animateColorAsState** có thể ngắn hơn.

### Khi nên dùng spring thay tween?

- **tween** mô tả chuyển tiếp theo một thời lượng và easing; dễ điều chỉnh cho vùng mở/đóng cần gọn.
- **spring** mô tả diễn tiến theo độ cứng và độ giảm chấn; thích hợp với những tương tác kéo/thả hoặc thành phần cần cảm giác vật lý.
- Không dùng hiệu ứng nảy mạnh cho **form nhập liệu** chỉ để trang trí: có thể làm con trỏ, khung hoặc văn bản chuyển động quá nhiều, gây khó chịu hoặc giảm khả năng theo dõi.

Thời lượng và spec phải phục vụ **ý nghĩa hành động**, không thay thế phản hồi về việc lưu thành công.

## 11. ViewModel quản lý chuyển chế độ nhưng không quản lý từng frame

Đối với ứng dụng Android thật, dữ liệu ghi chú cần có nguồn bền vững. Một ViewModel quản lý **trạng thái màn hình và thao tác lưu**, trong khi AnimateVisibility do Compose thực hiện.

Ví dụ mô hình UI state:

~~~kotlin
data class EditorUiState(
    val note: Note,
    val editing: Boolean = false,
    val draft: NoteDraft = NoteDraft(
        title = note.title,
        body = note.body
    ),
    val saving: Boolean = false,
    val errorMessage: String? = null
)
~~~

**Note** là kiểu dữ liệu bất biến của màn hình; trên dự án thật, ViewModel có thể dùng **null/loading** hoặc sealed UI state cho lúc ghi chú chưa tải xong từ Room.

Ví dụ ViewModel rút gọn, nơi repository có **suspend fun updateNote(id, title, body)**:

~~~kotlin
class NoteEditorViewModel(
    private val repository: NoteRepository,
    initialNote: Note
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        EditorUiState(note = initialNote)
    )
    val uiState: StateFlow<EditorUiState> =
        _uiState.asStateFlow()

    fun openEditor() {
        _uiState.update { state ->
            if (state.saving) state else state.copy(
                editing = true,
                draft = NoteDraft(
                    state.note.title,
                    state.note.body
                ),
                errorMessage = null
            )
        }
    }

    fun onTitleChanged(title: String) {
        _uiState.update { state ->
            state.copy(
                draft = state.draft.copy(title = title),
                errorMessage = null
            )
        }
    }

    fun onBodyChanged(body: String) {
        _uiState.update { state ->
            state.copy(
                draft = state.draft.copy(body = body),
                errorMessage = null
            )
        }
    }

    fun cancelEditor() {
        _uiState.update { state ->
            if (state.saving) state else state.copy(
                editing = false,
                errorMessage = null
            )
        }
    }

    fun save() {
        val current = _uiState.value
        if (!current.editing || current.saving) return

        val newTitle = current.draft.title.trim()
        val newBody = current.draft.body

        if (newTitle.isBlank()) {
            _uiState.update {
                it.copy(errorMessage = "Nhập tiêu đề ghi chú")
            }
            return
        }

        viewModelScope.launch {
            _uiState.update {
                it.copy(saving = true, errorMessage = null)
            }

            try {
                repository.updateNote(
                    id = current.note.id,
                    title = newTitle,
                    body = newBody
                )

                _uiState.update { state ->
                    state.copy(
                        note = state.note.copy(
                            title = newTitle,
                            body = newBody
                        ),
                        saving = false,
                        editing = false,
                        errorMessage = null
                    )
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        saving = false,
                        editing = true,
                        errorMessage = "Chưa lưu được. Hãy thử lại."
                    )
                }
            }
        }
    }
}
~~~

Cần import **ViewModel**, **viewModelScope**, **MutableStateFlow**, **StateFlow**, **asStateFlow**, **update**, **launch** và **CancellationException** từ các thư viện AndroidX/Kotlin tương ứng. **NoteRepository** là giao diện nghiệp vụ do dự án định nghĩa; đoạn ví dụ không tự tạo DI/Room.

**Các bất biến cần giữ:**

- **editing = true** khi người dùng có quyền nhập bản nháp.
- **saving = true** trong lúc repository xử lý; UI có thể khóa thao tác tránh gửi trùng.
- Thành công thì cập nhật bản ghi đã lưu và đặt **editing = false**, kích hoạt exit animation.
- Thất bại thì **editing = true** và giữ **draft** để người dùng không mất dữ liệu.
- **CancellationException** được truyền lên, tránh coi việc ViewModel bị hủy là lỗi nghiệp vụ để hiển thị snackbar.
- **Không lưu giá trị animation frame** như alpha, chiều cao, tiến độ tween vào ViewModel hoặc Room; đó là chi tiết UI.

**Hủy và hiệu ứng đóng:** hàm **cancelEditor()** không ghi draft vào Room và không xóa draft ngay ở đầu exit transition, giúp văn bản còn hiện trong lúc thu nhỏ không bị đổi đột ngột. **openEditor()** luôn lấy lại tiêu đề/nội dung từ **state.note**, vì vậy lần mở sau không dùng bản nháp đã Hủy. Nếu chủ sở hữu cần xóa bản nháp khỏi bộ nhớ sau khi animation hoàn tất, phải có cơ chế riêng, nhưng không được dùng kết thúc animation làm điều kiện lưu dữ liệu.

**Cần tinh chỉnh trong ứng dụng thật:** nếu repository trả kết quả ghi chậm và người dùng có thể sửa thêm giữa lúc đang lưu, phải định nghĩa chính sách khóa hoặc phiên bản bản nháp. Ví dụ trên khóa trường nhập khi saving, nên bản nháp không bị thay qua UI sau khi bắt đầu lưu. Repository có thể có ràng buộc phiên bản bản ghi và cơ chế giải quyết xung đột riêng.

### Route kết nối StateFlow với component

~~~kotlin
@Composable
fun NoteEditorRoute(
    viewModel: NoteEditorViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NoteEditorPanel(
        note = state.note,
        editing = state.editing,
        draft = state.draft,
        saving = state.saving,
        errorMessage = state.errorMessage,
        onEditClick = viewModel::openEditor,
        onTitleChange = viewModel::onTitleChanged,
        onBodyChange = viewModel::onBodyChanged,
        onSaveClick = viewModel::save,
        onCancelClick = viewModel::cancelEditor
    )
}
~~~

**NoteEditorPanel** chỉ biết giá trị và callbacks nên có thể được dùng trong Preview/UI test mà không cần ViewModel; ViewModel không cần biết AnimatedVisibility chạy 180 ms hay 220 ms.

### Room và đồng bộ WorkManager

Trong kiến trúc offline-first, **Room** là nguồn dữ liệu bền vững. Sau khi repository ghi vào Room thành công, có thể đánh dấu bản ghi cần đồng bộ và sử dụng **WorkManager** để lên lịch gửi lên server khi có mạng. Việc đóng phần sửa **không cần đợi server phản hồi** nếu sản phẩm định nghĩa “Lưu” là **đã lưu cục bộ**; trạng thái đồng bộ mạng được hiển thị riêng.

Nếu yêu cầu sản phẩm bắt buộc server xác nhận trước khi đóng, quy tắc nghiệp vụ phải được định nghĩa rõ; không để thời gian animation quyết định đã đồng bộ hay chưa. WorkManager có thể chạy lại work, vì vậy yêu cầu đồng bộ phải có định danh bản ghi và xử lý retry phù hợp.

## 12. Quản lý focus và bàn phím khi mở/đóng

**Vùng sửa ghi chú** thường chứa TextField. Chuyển động khung và trạng thái bàn phím cần phối hợp để không gây ra một ô nhập đã gần như biến mất nhưng vẫn giữ con trỏ hoặc bàn phím.

### Khi mở editor

Có hai lựa chọn UX:

1. **Không tự động focus**: vùng sửa mở ra, người dùng chạm vào trường muốn nhập. Thường nhẹ nhàng hơn và không làm IME che nội dung ngay.
2. **Tự động focus tiêu đề**: phù hợp khi hành động Sửa rõ ràng đồng nghĩa bắt đầu nhập ngay.

Nếu tự động focus, đặt FocusRequester **bên trong nội dung được hiển thị** và gửi yêu cầu qua **LaunchedEffect**, không gọi requestFocus trong thân Composable:

~~~kotlin
AnimatedVisibility(visible = editing) {
    val titleRequester = remember { FocusRequester() }

    LaunchedEffect(Unit) {
        titleRequester.requestFocus()
    }

    OutlinedTextField(
        value = draft.title,
        onValueChange = onTitleChange,
        label = { Text("Tiêu đề") },
        modifier = Modifier.focusRequester(titleRequester)
    )
}
~~~

Đây là đoạn minh họa **tùy chọn** thay cho phần TextField trong editor chính; không chèn thêm vào code hoàn chỉnh nếu thiết kế không yêu cầu tự focus. Sau khi content được tham gia composition, FocusRequester phải có node mục tiêu được gắn mới hoạt động đúng. Trong những tình huống điều hướng/drawer/phần tử chưa sẵn sàng, cần kiểm thử thời điểm focus, không thêm delay cố định theo cảm tính.

### Khi đóng editor

Trong NoteEditorPanel ở mục 6, nhấn Hủy thực hiện:

~~~kotlin
keyboardController?.hide()
focusManager.clearFocus()
onCancelClick()
~~~

- **hide()** gửi yêu cầu ẩn bàn phím ảo, không bảo đảm IME lập tức biến mất trên mọi thiết bị.
- **clearFocus()** bỏ focus của TextField, tránh một editor đang rời UI tiếp tục giữ focus.
- **onCancelClick()** cập nhật trạng thái chủ sở hữu; AnimatedVisibility bắt đầu exit transition.

Nếu **đóng sau khi Lưu thành công** do ViewModel đổi **editing = false**, sự kiện không nhất thiết đi qua nút Hủy, nên cần xử lý focus/IME cho đường đóng do state thay đổi. Có thể làm ở lớp UI:

~~~kotlin
@Composable
fun NoteEditorFocusCleanup(editing: Boolean) {
    val focusManager = LocalFocusManager.current
    val keyboard = LocalSoftwareKeyboardController.current

    LaunchedEffect(editing) {
        if (!editing) {
            keyboard?.hide()
            focusManager.clearFocus()
        }
    }
}
~~~

Khi dùng, đặt **NoteEditorFocusCleanup(editing = state.editing)** trong route gần editor và cân nhắc tác động đến focus của thành phần khác trong màn hình. Đây là ví dụ đơn giản: không nên tự clear focus toàn màn hình khi một ô tìm kiếm ngoài editor đang được dùng. Thiết kế có thể theo dõi focus thuộc editor rồi mới clear hoặc gửi sự kiện đóng có mục đích.

### Bàn phím che biểu mẫu đang mở

Khi phần sửa nở cao, IME làm không gian còn lại ngắn hơn. Đặt **verticalScroll** trên vùng thích hợp và xử lý **imePadding** ở tầng bố cục:

~~~kotlin
Column(
    modifier = Modifier
        .fillMaxSize()
        .imePadding()
        .verticalScroll(rememberScrollState())
) {
    // Thẻ ghi chú và vùng sửa AnimatedVisibility.
}
~~~

Ở màn hình thật, hệ thống WindowInsets/edge-to-edge và bố cục cha quyết định cách xử lý insets; cần tránh lặp imePadding không chủ đích. Nếu một trường cụ thể vẫn bị che, cân nhắc **BringIntoViewRequester** và thử trên Emulator/thiết bị.

## 13. Khả năng tiếp cận và tùy chọn giảm chuyển động

Animation phải giúp định hướng, **không trở thành rào cản**. Trong một form nhập văn bản, người dùng cần tập trung vào nội dung, không phải theo dõi hiệu ứng dài.

Các nguyên tắc:

- **Chuyển động có ý nghĩa:** mở vùng sửa làm rõ nơi thao tác; đóng cho thấy phần sửa đã kết thúc. Không dùng hiệu ứng lặp vô hạn cho một form tĩnh.
- **Không đặt dữ liệu quan trọng chỉ trong animation:** thông báo đã lưu, lỗi validation và nội dung ghi chú phải còn có thể đọc sau khi hiệu ứng dừng hoặc bị tắt.
- **Bàn phím và TalkBack:** khi editor mở, nhãn TextField và nút Lưu/Hủy phải có semantics rõ; khi editor đóng, không để một phần tử vô hình còn có thể được kích hoạt. Trong thời gian exit, vô hiệu hóa tương tác như ví dụ ở mục 6.
- **Giảm chuyển động:** kiểm tra ứng dụng khi người dùng bật các thiết lập Android liên quan đến loại bỏ/giảm animation hoặc đổi tỷ lệ thời lượng; đừng buộc thông tin quan trọng chỉ xuất hiện sau một tween.
- **Đừng lạm dụng scale/slide mạnh:** vùng văn bản nảy hoặc trượt quá xa có thể làm người dùng mất phương hướng, nhất là khi đang chỉnh sửa nhiều dòng.
- **Thời gian phản hồi:** callback thay đổi state nên diễn ra ngay; animation chỉ thay đổi cách biểu diễn, không trì hoãn việc khóa nút hoặc xử lý validation.
- **Màu và tương phản:** thử theme sáng/tối; dùng các vai trò màu của **MaterialTheme.colorScheme** thay vì màu cứng có nguy cơ thiếu tương phản.

Một lựa chọn dành cho trải nghiệm cần ít chuyển động là dùng **fade nhẹ** thay vì đồng thời dịch chuyển lớn và thay đổi kích thước. Nếu yêu cầu sản phẩm phải tùy biến thêm, có thể truyền một tham số **reduceMotion** từ tầng chính sách/thiết lập UI rồi chọn **EnterTransition.None/ExitTransition.None** hoặc cấu hình chuyển tiếp phù hợp. Nên xác định chính xác cách ứng dụng nhận thiết lập giảm chuyển động, không tự giả định có một API Compose phổ quát tự xử lý tất cả trường hợp.

~~~kotlin
@Composable
fun MotionAwareEditor(
    editing: Boolean,
    reduceMotion: Boolean,
    content: @Composable () -> Unit
) {
    AnimatedVisibility(
        visible = editing,
        enter = if (reduceMotion) {
            EnterTransition.None
        } else {
            fadeIn(tween(180)) + expandVertically(tween(220))
        },
        exit = if (reduceMotion) {
            ExitTransition.None
        } else {
            fadeOut(tween(140)) + shrinkVertically(tween(180))
        }
    ) {
        content()
    }
}
~~~

Đây là mẫu chọn animation bằng **tham số do chủ sở hữu cung cấp**. Phần truy xuất tùy chọn reduceMotion là nhiệm vụ riêng của ứng dụng; không nên tự đặt reduceMotion=true/false theo phỏng đoán khi chưa có yêu cầu hoặc cơ chế phát hiện rõ.

## 14. Hiệu năng: tránh recompose và remeasure không cần thiết

Animation của vùng nhập có thể thay đổi **chiều cao** theo mỗi khung hình. Điều này ảnh hưởng quá trình đo và bố trí thành phần, nhất là khi vùng editor nằm trong một danh sách dài.

Các lưu ý thực hành:

1. **Giữ phạm vi animation nhỏ.** Nếu chỉ một thẻ được mở, chỉ nên animate thẻ đó, không đặt nhiều animation thừa ở tất cả item.
2. **Dùng key ổn định trong LazyColumn**, chẳng hạn **key = { it.id }**, để Compose nhận biết item khi danh sách thay đổi.
3. **Không tạo trạng thái animation cho mỗi phép gán text** nếu không có lý do. Gõ vào TextField không nên khiến toàn bộ danh sách chuyển động.
4. **Không thực hiện I/O hoặc tính toán nặng trong callback animation**; ViewModel/repository đảm nhiệm việc đó.
5. **Không tự tạo vòng lặp delay** để thay cho API animation chuyên dụng; dùng AnimatedVisibility/updateTransition để Compose quản lý frame.
6. **Giảm lớp animation lồng nhau** khi nhiều thành phần cùng animate chiều cao; điều này có thể gây remeasure và khó dự đoán.
7. **Đo trên thiết bị cấu hình thấp**, không chỉ xem Preview. Quan sát frame time, giật khung và thao tác khi bàn phím mở.

Ví dụ danh sách ghi chú:

~~~kotlin
LazyColumn {
    items(
        items = notes,
        key = { note -> note.id }
    ) { note ->
        NoteEditorPanel(
            note = note,
            editing = editingNoteId == note.id,
            draft = draftFor(note),
            saving = savingNoteId == note.id,
            errorMessage = errorFor(note),
            onEditClick = { onEditNote(note.id) },
            onTitleChange = onTitleChange,
            onBodyChange = onBodyChange,
            onSaveClick = onSaveNote,
            onCancelClick = onCancelNote
        )
    }
}
~~~

Đoạn trên chỉ minh họa **cách gắn key và chọn một item đang sửa**. Các hàm **draftFor/errorFor** và callbacks phải được chủ sở hữu định nghĩa; nếu dùng chung một bản nháp cho nhiều item, phải xác định chính sách khi chuyển từ ghi chú A sang B.

### Khi đang mở editor mà danh sách thay đổi

Một bản ghi mới đến từ Room hoặc WorkManager có thể khiến item đổi vị trí. Với key ổn định, Compose có cơ sở giữ danh tính item tốt hơn. Tuy nhiên, **đừng đặt state bản nháp trong một item không ổn định rồi hy vọng nó luôn còn** khi danh sách cuộn/đổi dữ liệu. Bản nháp đang sửa nên có chủ sở hữu rõ ràng theo **note.id**, ví dụ ViewModel hoặc state holder màn hình.

## 15. Kiểm thử Compose UI: mở, đóng và giữ dữ liệu

Test cần xác nhận **hành vi** chứ không chỉ chụp một khung hình đẹp. Với **createComposeRule()**, có thể kiểm tra nút Sửa, sự hiện diện của editor và việc đóng sau khi exit animation kết thúc.

~~~kotlin
import androidx.compose.runtime.*
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Rule
import org.junit.Test

class NoteEditorMotionTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun opensAndClosesEditor() {
        composeRule.setContent {
            var editing by remember { mutableStateOf(false) }
            var title by remember { mutableStateOf("Ghi chú Kotlin") }
            var body by remember { mutableStateOf("Nội dung") }

            NoteEditorPanel(
                note = Note(
                    id = 1L,
                    title = "Ghi chú Kotlin",
                    body = "Nội dung"
                ),
                editing = editing,
                draft = NoteDraft(title, body),
                saving = false,
                errorMessage = null,
                onEditClick = { editing = true },
                onTitleChange = { title = it },
                onBodyChange = { body = it },
                onSaveClick = {},
                onCancelClick = { editing = false }
            )
        }

        composeRule.onNodeWithTag("editorContent")
            .assertDoesNotExist()

        composeRule.onNodeWithTag("openEditor")
            .performClick()

        composeRule.waitForIdle()
        composeRule.onNodeWithTag("editorContent")
            .assertExists()

        composeRule.onNodeWithTag("cancelEdit")
            .performClick()

        composeRule.waitForIdle()
        composeRule.onNodeWithTag("editorContent")
            .assertDoesNotExist()
    }
}
~~~

Với **mainClock.autoAdvance** mặc định được bật, **waitForIdle()** có thể tiến thời gian kiểm thử để xử lý các animation thuộc Compose. Nếu test dùng chế độ đồng hồ thủ công, hãy điều khiển **mainClock.advanceTimeBy(...)** phù hợp và xét thời gian/độ trễ cụ thể của animation; không dùng **Thread.sleep()** để chờ một khoảng ngẫu nhiên.

**Lưu ý:** Test này chỉ chứng minh nội dung xuất hiện sau mở và bị xóa sau đóng. Nó **không** tự đo chất lượng easing, không khẳng định mọi thiết bị hiển thị 60 FPS và không xác nhận việc lưu vào Room.

### Kiểm tra dữ liệu bản nháp không bị xóa bởi recomposition

~~~kotlin
@Test
fun draftIsOwnedOutsideAnimatedVisibility() {
    composeRule.setContent {
        var editing by remember { mutableStateOf(true) }
        var title by remember { mutableStateOf("Ban đầu") }

        Column {
            Button(onClick = { editing = !editing }) {
                Text("Chuyển chế độ")
            }
            AnimatedVisibility(visible = editing) {
                OutlinedTextField(
                    value = title,
                    onValueChange = { title = it },
                    modifier = Modifier.testTag("titleField")
                )
            }
            Text(
                text = title,
                modifier = Modifier.testTag("draftPreview")
            )
        }
    }

    composeRule.onNodeWithTag("titleField")
        .performTextReplacement("Bản nháp mới")

    composeRule.onNodeWithTag("draftPreview")
        .assertTextEquals("Bản nháp mới")

    composeRule.onNodeWithText("Chuyển chế độ")
        .performClick()
    composeRule.waitForIdle()

    composeRule.onNodeWithText("Chuyển chế độ")
        .performClick()
    composeRule.waitForIdle()

    composeRule.onNodeWithTag("titleField")
        .assertTextEquals("Bản nháp mới")
}
~~~

Đoạn test thứ hai minh họa một **phương thức @Test đặt bên trong class có composeRule** như ví dụ test ngay phía trên; cần import **Button**, **Column**, **Text**, **OutlinedTextField**, **AnimatedVisibility**, **Modifier.testTag** và API Compose test tương ứng. Nó kiểm tra quyền sở hữu bản nháp ở cha, **không** áp đặt chính sách Hủy: trong sản phẩm thật, Hủy có thể chủ động reset draft.

### Các tình huống test nên có

| Mã | Hành động | Kỳ vọng |
|---|---|---|
| M01 | Mở thẻ ghi chú ở chế độ xem | Nội dung tóm tắt hiển thị, editor chưa tồn tại |
| M02 | Nhấn Sửa | Editor mở qua transition, các TextField có thể nhập |
| M03 | Đang mở, nhập tiêu đề rồi recomposition | Nội dung không tự reset |
| M04 | Nhấn Hủy | Editor đóng, không lưu Room theo chính sách |
| M05 | Nhấn Lưu hợp lệ; repository trả thành công | Cập nhật bản ghi và đóng editor |
| M06 | Nhấn Lưu; repository trả lỗi | Giữ editor và bản nháp, hiển thị lỗi |
| M07 | Nhấn Lưu nhiều lần rất nhanh | Không gửi nhiều yêu cầu ghi trùng |
| M08 | Đóng khi TextField đang focus | Bàn phím/focus xử lý hợp lý, không giữ một input vô hình |
| M09 | Mở/đóng khi IME đang hiện trên màn hình nhỏ | Có thể cuộn đến vùng nhập và các nút |
| M10 | Bật giảm animation/thay đổi tỷ lệ thời lượng | Trạng thái vẫn đúng, không phụ thuộc frame animation |
| M11 | Lật màn hình/khôi phục state | Quy tắc giữ hoặc bỏ bản nháp được đáp ứng |
| M12 | TalkBack/keyboard navigation | Thứ tự focus, nhãn nút và trạng thái hiển thị dễ hiểu |

Mỗi ca là **một tình huống kiểm thử riêng**, không cộng dồn số thao tác hoặc kết quả từ ca trước.

## 16. Bài thực hành: xây dựng editor mở/đóng trên thẻ ghi chú

### Đề bài

Một ứng dụng ghi chú ngoại tuyến có ba ghi chú trong Room:

| ID | Tiêu đề | Nội dung ngắn |
|---|---|---|
| 1 | Kotlin Flow | Theo dõi dữ liệu |
| 2 | Jetpack Compose | Giao diện khai báo |
| 3 | Room Database | Lưu dữ liệu cục bộ |

Người dùng đang xem ghi chú **ID 2**. Bạn cần làm một vùng sửa nằm **ngay bên dưới** tiêu đề và nội dung tóm tắt.

Yêu cầu:

1. Khi **editing = false**, chỉ xem ghi chú và nút **Sửa**.
2. Nhấn Sửa mở editor bằng **AnimatedVisibility** kết hợp **fadeIn + expandVertically**. Không mở editor bằng cách viết cứng giá trị alpha và vẫn để vùng nhập chiếm chỗ.
3. Editor có trường **Tiêu đề** một dòng, **Nội dung** nhiều dòng, nút **Hủy** và **Lưu**.
4. Khi đóng, dùng **fadeOut + shrinkVertically**. Bản nháp phải được sở hữu **bên ngoài AnimatedVisibility**.
5. Hủy bỏ thay đổi chưa lưu. Lưu với title rỗng phải giữ editor và hiển thị lỗi. Lưu hợp lệ chỉ đóng **sau khi repository xác nhận đã lưu cục bộ vào Room**.
6. Khi đang lưu, không cho nhấn Lưu liên tiếp; khi lỗi lưu, giữ bản nháp và cho thử lại.
7. Kiểm tra việc đóng editor khi bàn phím đang mở, đồng thời hỗ trợ thiết lập cần ít chuyển động.
8. Viết ít nhất hai test: mở/đóng editor và bảo toàn bản nháp trong các lần recomposition.

**Giả định thực hành:** dữ liệu ID 1 và ID 3 chỉ tạo bối cảnh danh sách; bài này chỉ sửa **ID 2**. Không tự gộp ba ghi chú thành một bản ghi hoặc thay đổi chúng khi kiểm tra hành vi của ID 2.

### Gợi ý tự đối chiếu

Tạo một route thu thập StateFlow từ ViewModel, rồi truyền vào NoteEditorPanel:

~~~kotlin
@Composable
fun EditNoteTwoRoute(
    viewModel: NoteEditorViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NoteEditorPanel(
        note = state.note,
        editing = state.editing,
        draft = state.draft,
        saving = state.saving,
        errorMessage = state.errorMessage,
        onEditClick = viewModel::openEditor,
        onTitleChange = viewModel::onTitleChanged,
        onBodyChange = viewModel::onBodyChanged,
        onSaveClick = viewModel::save,
        onCancelClick = viewModel::cancelEditor
    )
}
~~~

Khi bắt đầu bài tập, cần bảo đảm ViewModel được khởi tạo với ghi chú **ID 2** bằng repository/định danh bản ghi theo kiến trúc thực tế. Ví dụ về ViewModel ở mục 11 chỉ minh họa cách tổ chức state, không thay thế cấu hình DI, navigation hay xử lý bản ghi không tồn tại.

**Các kết quả mong đợi:**

- Trước khi nhấn Sửa, ghi chú ID 2 có title **Jetpack Compose** và nội dung tóm tắt **Giao diện khai báo**.
- Nhấn Sửa, editor xuất hiện; title/body ban đầu có giá trị tương ứng bản ghi đã lưu.
- Thay title thành **Jetpack Compose nâng cao** rồi nhấn Hủy, quay về bản đã lưu với title cũ.
- Mở lại, thay title thành **Jetpack Compose nâng cao** rồi Lưu; khi repository báo thành công, chế độ xem hiện title mới và editor đóng.
- Nếu repository báo thất bại, không được tuyên bố title đã lưu chỉ vì editor đã chạy exit animation.
- Nếu người dùng chuyển sang ID ghi chú khác trong danh sách, phải xác định bản nháp đang sửa gắn với **ID 2** và chính sách chuyển lựa chọn.

### Câu hỏi giải thích

1. Vì sao **if (editing) { Form() }** và **AnimatedVisibility(visible = editing) { Form() }** có vòng đời nội dung khác nhau trong lúc đóng?
2. Nếu đặt **var draft by remember { ... }** bên trong Form, điều gì có thể xảy ra sau khi exit kết thúc?
3. Tại sao không nên gọi **repository.save()** trong callback báo một animation đã đạt alpha 0?
4. Nếu người dùng nhấn Lưu khi WorkManager chưa đồng bộ lên server, khi nào có thể đóng editor trong ứng dụng offline-first?
5. Khi user bật chế độ giảm chuyển động, điều gì vẫn phải đúng ngay cả khi animation bị loại bỏ?

### Đáp án gợi ý

1. **if** loại nội dung khỏi composition ngay khi điều kiện false; **AnimatedVisibility** có thể giữ nội dung để hoàn tất exit transition rồi mới loại.
2. State nội bộ có thể bị hủy cùng composition, khiến bản nháp mất nếu không có chủ sở hữu phù hợp.
3. Vì độ mờ của UI không nói lên kết quả ghi Room; nghiệp vụ lưu cần được xử lý theo callback và kết quả repository.
4. Nếu chính sách “Lưu” nghĩa là **đã ghi cục bộ thành công**, có thể đóng khi Room xác nhận, còn đồng bộ qua WorkManager có trạng thái độc lập.
5. Chế độ xem/chỉnh sửa, dữ liệu bản nháp, validation, nút thao tác và khả năng tiếp cận phải hoạt động đúng không phụ thuộc vào các frame animation.

## 17. Sai lầm phổ biến khi làm chuyển tiếp editor

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng **Modifier.alpha** để thay cho việc hiện/ẩn editor | Thành phần trong suốt vẫn có thể chiếm layout hoặc nhận tương tác | Dùng **AnimatedVisibility** hoặc điều kiện composition thích hợp |
| Đặt bản nháp chỉ trong vùng AnimatedVisibility | Đóng xong có thể mất dữ liệu chưa lưu | Hoist draft lên cha hoặc ViewModel |
| Đóng editor ngay sau nhấn Lưu, trước kết quả Room | Khi lưu lỗi khó quay lại bản nháp | Chỉ đóng sau thành công; lỗi giữ editor |
| Vẫn cho nhấn Lưu trong lúc saving | Có thể tạo nhiều yêu cầu ghi | Dùng state saving khóa thao tác, idempotency ở tầng dữ liệu khi cần |
| Không clear focus/IME khi editor đóng | Bàn phím còn mở hoặc focus ở trường đang biến mất | Xử lý đường đóng theo sự kiện và vòng đời UI |
| Giả định exit bắt đầu là nội dung bị xóa lập tức | Thao tác trong vùng đang thoát vẫn có thể xảy ra | Vô hiệu hóa tương tác khi editing=false |
| Chồng nhiều hiệu ứng thay đổi chiều cao trên cùng node | Remeasure/giật hoặc thời gian khó kiểm soát | Chọn cơ chế chính trước, đo sau |
| Dùng thời gian animation để xác định saving | Gắn nghiệp vụ với tốc độ máy và duration scale | Nghiệp vụ theo kết quả repository |
| Tạo animation state mới ở mỗi recomposition | Chuyển động nhảy hoặc khởi động lại không cần thiết | Dùng API Compose state-aware và chủ sở hữu ổn định |
| Bỏ qua key của item trong LazyColumn | State hiển thị có thể gắn nhầm item sau khi danh sách đổi | Dùng key ổn định, chủ sở hữu theo note ID |
| Chỉ thử Preview | Không thấy lỗi IME, hiệu năng và accessibility thực tế | Thử Emulator, thiết bị, font scale và bàn phím |
| Dùng hiệu ứng nảy mạnh cho text editor | Khó theo dõi con trỏ và nội dung | Chuyển động ngắn, tiết chế, có lựa chọn ít chuyển động |

## 18. Checklist nghiệm thu

- [ ] Đã có trạng thái rõ ràng **Viewing/Editing/Saving** hoặc các Boolean tương đương có bất biến nhất quán.
- [ ] **AnimatedVisibility** dùng **fade + expand** khi mở và **fade + shrink** khi đóng nếu thiết kế là editor nằm dưới thẻ.
- [ ] Bản nháp không bị xóa chỉ vì vùng animated bị loại khỏi composition; Hủy có quy tắc riêng.
- [ ] Tầng UI nhận **state + callbacks**, không trực tiếp gọi Room hoặc WorkManager trong composable dùng lại.
- [ ] Editor còn mở khi dữ liệu không hợp lệ hoặc lưu thất bại; đóng sau kết quả lưu thành công theo chính sách.
- [ ] Nút Lưu/Hủy được khóa khi cần, không thể thực hiện trùng thao tác trong khoảng exit animation.
- [ ] Focus và IME được xử lý khi cả nhấn Hủy lẫn đóng vì Lưu thành công.
- [ ] Giao diện cuộn và xử lý insets để editor không bị bàn phím che.
- [ ] Không dùng animation để thay thế thông điệp lỗi, trạng thái đồng bộ hoặc xác nhận lưu.
- [ ] Test mở/đóng, lỗi lưu, giữ bản nháp, màn hình nhỏ, dark mode, TalkBack và giảm chuyển động.
- [ ] Trên danh sách, item có key ổn định và state bản nháp gắn với đúng note ID.
- [ ] Đã quan sát hiệu năng trên thiết bị thích hợp trước khi phát hành.

## 19. Tổng kết

Khi mở và đóng **phần sửa ghi chú**, điểm quan trọng không chỉ là chọn animation đẹp mà là **chuyển đúng trạng thái**. Dùng **AnimatedVisibility** cho vùng nhập xuất hiện/biến mất bên dưới nội dung; dùng **animateContentSize** khi chỉ cần bố cục thay đổi kích thước; dùng **AnimatedContent** khi thay cả nội dung xem bằng nội dung sửa; dùng **updateTransition** khi nhiều thuộc tính cần phối hợp.

Trong ứng dụng Android bằng Kotlin và Jetpack Compose, **ViewModel** quyết định khi nào mở, khi nào lưu và khi nào có thể đóng; **Room** ghi dữ liệu bền vững, **WorkManager** tiếp tục đồng bộ theo điều kiện mạng; UI biểu diễn state bằng chuyển động ngắn, rõ nghĩa và kiểm thử được. Tách biệt này giúp biểu mẫu có thể dùng lại, tránh mất bản nháp và hoạt động nhất quán khi người dùng thao tác nhanh hoặc thiết bị thay đổi cấu hình.

### Tài liệu chính thức

- [Android Developers — Animation in Compose](https://developer.android.com/develop/ui/compose/animation/introduction)
- [Android Developers — AnimatedVisibility and AnimatedContent](https://developer.android.com/develop/ui/compose/animation/composables-modifiers)
- [Android Developers — Animate value as state](https://developer.android.com/develop/ui/compose/animation/value-based)
- [Android Developers — Quick guide to animations in Compose](https://developer.android.com/develop/ui/compose/animation/quick-guide)
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — State hoisting](https://developer.android.com/develop/ui/compose/state-hoisting)
- [Android Developers — Text input in Compose](https://developer.android.com/develop/ui/compose/text/user-input)
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)

