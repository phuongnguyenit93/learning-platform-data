# Hỗ trợ điều hướng bằng bàn phím hoặc công cụ trợ năng khi phù hợp

Một màn hình có thể trông rõ ràng khi chạm bằng ngón tay nhưng lại rất khó sử dụng khi người dùng kết nối bàn phím ngoài, bật TalkBack/VoiceOver, dùng công tắc điều khiển (*switch access*) hoặc phóng to chữ. Chẳng hạn, người dùng đang sửa công việc bằng bàn phím nhưng không biết tiêu điểm hiện ở đâu; nút “Lưu” chỉ hiện một biểu tượng không có tên; hoặc sau khi đóng hộp thoại đăng nhập, trình đọc màn hình quay về đầu danh sách thay vì trở về đúng công việc đang thao tác.

Bài thuộc chương **Thích ứng và tiếp cận** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, sử dụng SDK gốc, quản lý vòng đời, quyền truy cập, dữ liệu ngoại tuyến và công việc nền, đồng thời cân nhắc lựa chọn đa nền tảng. Trọng tâm ở đây không phải trang trí giao diện mà là **giữ luồng điều hướng có thể hiểu, có thể thao tác và có thể khôi phục với nhiều phương thức nhập**.

**Nguyên tắc quan trọng:** mọi thao tác nghiệp vụ thiết yếu phải có một đường thực hiện phù hợp với các phương thức tương tác được sản phẩm hỗ trợ. Không giả định tất cả người dùng nhìn thấy, chạm chính xác hoặc điều khiển UI theo cùng một thứ tự. Đồng thời, không tự ý chiếm các phím điều hướng tiêu chuẩn hay ép tiêu điểm khiến công cụ trợ năng hoạt động kém đi.

## 1. Mục tiêu và tình huống thực hành

Sau bài này, người học có thể:

1. Phân biệt **bàn phím ảo (IME)**, **bàn phím vật lý**, **keyboard focus**, **accessibility focus** và **con trỏ nhập liệu**.
2. Thiết kế thứ tự Tab/Shift+Tab, mũi tên hoặc D-pad khi phù hợp; xác định phần tử đang có focus bằng chỉ báo trực quan.
3. Cung cấp tên, vai trò, trạng thái và hành động có ý nghĩa cho TalkBack trên Android và VoiceOver trên iOS.
4. Dùng Jetpack Compose, Android Views, SwiftUI và UIKit để hỗ trợ biểu mẫu, danh sách, hộp thoại và điều hướng mà không tạo hai luồng focus mâu thuẫn.
5. Thiết kế phương án thay thế cho thao tác vuốt/kéo hoặc gesture khó sử dụng với Switch Access, Voice Control và bàn phím.
6. Kiểm thử hành vi khi chữ lớn, bàn phím mở, ứng dụng xoay, chuyển nền, mất mạng, quyền bị từ chối hoặc màn hình được tạo lại.
7. Viết biên bản kiểm thử có thiết bị, phương thức tương tác, điều kiện, expected/actual và bằng chứng phù hợp.

### Ứng dụng xuyên suốt: Nhật ký công việc

Ứng dụng “Nhật ký công việc” có ba màn hình: **Danh sách**, **Chi tiết** và **Tạo/sửa công việc**. Người dùng có thể xem dữ liệu đã lưu trên máy khi offline; có thể chọn ảnh đính kèm hoặc bật nhắc việc tùy quyền hệ điều hành. Dữ liệu ví dụ:

| ID | Tiêu đề | Trạng thái | Trạng thái lưu |
|---|---|---|---|
| `CV-101` | Gọi khách hàng | Chưa hoàn thành | Đã lưu trên thiết bị |
| `CV-102` | Gửi báo cáo | Hoàn thành | Đã đồng bộ |
| `CV-103` | Kiểm tra thiết bị | Chưa hoàn thành | Chờ đồng bộ |

**Luồng đích:** từ danh sách, người dùng chọn `CV-103`, mở chi tiết, chuyển tới form sửa tiêu đề, lưu, rồi quay lại danh sách. Với người dùng bàn phím, thao tác chính không yêu cầu chạm. Với người dùng TalkBack/VoiceOver, các hàng được đọc bằng tên và trạng thái, nút mở/sửa/lưu có nhãn rõ, và khi chuyển màn hình focus được đặt lại hợp lý. Với người dùng ngoại tuyến, thông báo “Đã lưu trên thiết bị” không bị đọc thành “Đã đồng bộ”.

Không phải mọi ứng dụng cần hỗ trợ tất cả loại bàn phím chuyên dụng, TV remote hoặc game controller. Tuy nhiên, **mức hỗ trợ đã công bố phải được kiểm chứng**; nếu ứng dụng phục vụ tablet, Chromebook, iPad kèm bàn phím hoặc người dùng công cụ trợ năng, các luồng nghiệp vụ chính cần được thiết kế tương ứng.

## 2. Những hình thức tương tác không được đánh đồng

| Hình thức | Người dùng thao tác ra sao? | Ứng dụng phải cung cấp gì? |
|---|---|---|
| **Chạm trực tiếp** | Chạm, vuốt, kéo trên màn hình | Vùng chạm đủ lớn, phản hồi rõ, thao tác không chỉ dựa vào gesture khó |
| **Bàn phím ảo (IME)** | Nhập text, phím Next/Done, gợi ý nhập | Trường đúng loại, thứ tự nhập, bàn phím không che nội dung |
| **Bàn phím vật lý** | Tab, Shift+Tab, Enter/Space, mũi tên, shortcut | Phần tử nhận focus, thứ tự hợp lý, trạng thái focus thấy được |
| **D-pad/remote** | Mũi tên và nút xác nhận, thường trên thiết bị không có touch | Lộ trình focus theo không gian, không có “ngõ cụt”, vùng chọn rõ |
| **TalkBack (Android)** | Chạm để khám phá, vuốt qua nút tiếp theo, kích hoạt mục được đọc | Accessibility tree có tên, vai trò, trạng thái, thứ tự và hành động |
| **VoiceOver (iOS)** | Duyệt bằng cử chỉ của screen reader, rotor, kích hoạt accessibility element | Label, traits, value, hint và điều hướng nhất quán |
| **Switch Access / Switch Control** | Quét lần lượt các mục rồi kích hoạt bằng công tắc | Phần tử có thể được chọn và kích hoạt, có cách thay thế gesture |
| **Voice Control** | Gọi tên hoặc số hiệu các phần tử theo khả năng nền tảng/ngôn ngữ | Tên hành động dễ phân biệt, controls được nhận diện chính xác |

Một nút có thể nhận **keyboard focus** nhưng TalkBack đang đặt **accessibility focus** vào một phần tử khác. Tương tự, ô text có con trỏ soạn thảo mà không có nghĩa screen reader đang duyệt đúng vị trí ấy. Khi lập trình, không dùng một lệnh `requestFocus()` cho bàn phím như bằng chứng chắc chắn đã di chuyển accessibility focus.

### 2.1. Ba khái niệm về “focus”

| Khái niệm | Mục đích | Ví dụ |
|---|---|---|
| **Input/keyboard focus** | Nhận phím từ bàn phím vật lý hoặc thao tác nhập | `TextField` đang nhận chữ, nút được chọn bằng Tab |
| **Accessibility focus** | Xác định element mà trình đọc màn hình đang mô tả | VoiceOver đang đọc tên nút “Mở CV-103” |
| **Editing selection/caret** | Vị trí con trỏ và vùng chọn trong văn bản | Con trỏ sau ký tự thứ 5 của tiêu đề |

**Hệ quả:** sau khi submit form, có thể cần focus quay về trường có lỗi để người dùng bàn phím sửa; với screen reader, lỗi phải có ngữ nghĩa và được đọc/điều hướng đến một cách dễ hiểu. Không giả định việc tô viền đỏ hoặc gọi `FocusRequester.requestFocus()` tự làm TalkBack đọc thông báo lỗi.

## 3. Thiết kế đường đi trước khi viết code

Đừng bắt đầu bằng danh sách `onKeyEvent` hoặc danh sách ID cần Tab qua. Trước tiên, vẽ **đường đi nghiệp vụ** và những điểm cần focus sau chuyển trạng thái.

```mermaid
flowchart TD
    LIST["Danh sách công việc"] --> ROW["Chọn CV-103 bằng chạm, phím hoặc trợ năng"]
    ROW --> DETAIL["Chi tiết CV-103"]
    DETAIL --> EDIT["Sửa công việc"]
    EDIT --> FIELD["Tên công việc / ghi chú"]
    FIELD --> VALID{"Dữ liệu hợp lệ?"}
    VALID -->|Không| ERROR["Hiện lỗi có tên + đưa focus phù hợp"]
    ERROR --> FIELD
    VALID -->|Có| SAVE["Lưu local qua repository"]
    SAVE --> RESULT{"Kết quả ghi?"}
    RESULT -->|Lỗi| RETRY["Giữ nháp, có Retry"]
    RESULT -->|Thành công| LIST
    RETRY --> EDIT
```

Với mỗi cạnh trong sơ đồ, trả lời:

1. Điều khiển nào khởi tạo thao tác? Nó có **tên và role** dễ hiểu không?
2. Nếu chỉ có bàn phím, người dùng có tới được phần tử ấy và kích hoạt bằng Enter/Space theo khả năng control không?
3. Nếu dùng screen reader, thứ tự duyệt có phù hợp thứ tự đọc và quan hệ nội dung không?
4. Sau khi mở/đóng dialog, lưu lỗi hoặc quay lại màn hình, tiêu điểm nên ở đâu?
5. Nếu người dùng đang offline hoặc thiếu quyền hệ điều hành, có đường fallback không làm mất dữ liệu?

**Không thay thế đường đi này bằng một “thứ tự Tab cứng” cho mọi kích thước màn hình.** UI thích ứng có thể chuyển từ một cột sang hai cột; thứ tự focus vẫn cần hợp logic trên cả hai layout, nhưng không nhất thiết phải đúng vị trí pixel giống nhau.

## 4. Các quy tắc cơ bản về ngữ nghĩa và thứ tự

### 4.1. Ưu tiên controls của nền tảng

Nút, checkbox, switch, slider, text field và các phần tử điều hướng của Compose, Android Views, SwiftUI hoặc UIKit thường đã có một phần hành vi focus, role, state và kích hoạt mặc định. Khi không có nhu cầu đặc thù, **dùng control chuẩn** thay vì vẽ một icon rồi gắn một gesture tùy ý.

| Thành phần | Người dùng cần được biết | Lỗi thường gặp |
|---|---|---|
| Nút | “Mở công việc CV-103”, “Lưu công việc” | Chỉ có icon không nhãn |
| Checkbox | Tên mục và trạng thái checked/unchecked | Chỉ dùng màu khác nhau để chỉ hoàn thành |
| Text field | Nhãn trường, giá trị, bắt buộc hay không, lỗi khi nhập sai | Chỉ có placeholder biến mất lúc gõ |
| Heading | Tiêu đề vùng/màn hình và cấp phân nhóm | Chữ to nhưng không có semantics heading |
| Thanh tiến trình | Đang làm gì, trạng thái/tiến độ khi có | Spinner không có thông tin hoặc kéo dài vô hạn |
| Error | Lỗi thuộc trường nào, cách sửa, retry có được không | Chỉ tô viền đỏ, không có text |
| Dialog | Tiêu đề, nội dung, nút xác nhận/hủy | Focus đi xuyên tới nội dung bị che phía sau |
| Danh sách | Tên từng mục, trạng thái, các hành động có thể làm | Hàng không có identity ổn định và focus bị “nhảy” |

Đừng ghi `contentDescription`/`accessibilityLabel` cho **mọi** Text một cách máy móc. Nội dung text thường đã tự được đọc; việc đặt nhãn tùy ý trên cả container có thể **ghi đè hoặc lặp lại** nội dung của các phần tử con. Chỉ bổ sung khi mặc định không diễn đạt được ý nghĩa.

### 4.2. Thứ tự nên theo cấu trúc tự nhiên

Một thứ tự thường dễ hiểu với màn hình “Danh sách công việc”:

```text
Tiêu đề "Danh sách công việc"
  -> Tìm kiếm
  -> Bộ lọc (nếu có)
  -> CV-101: Mở / Hoàn thành
  -> CV-102: Mở / Đánh dấu chưa hoàn thành
  -> CV-103: Mở / Hoàn thành
  -> Tạo công việc
```

Trên điện thoại, phần tử có thể ở một cột; trên tablet, danh sách và chi tiết có thể cùng xuất hiện. **Cấu trúc đọc tự nhiên** nên đi từ tổng quan đến nội dung và thao tác liên quan, không chỉ theo thứ tự tạo view ngẫu nhiên. Nếu cần đổi traversal order, chỉ đổi những phần thực sự sai và **kiểm thử cùng screen reader**, vì áp đặt thứ tự thủ công có thể xung đột với cập nhật layout.

### 4.3. Focus phải nhìn thấy được

Người dùng bàn phím cần thấy **phần tử đang được chọn**. Focus indicator phải nhận biết được trong theme sáng/tối và các kích thước màn hình; đừng dùng mỗi một thay đổi màu rất nhẹ. Kiểm tra cả trạng thái enabled/disabled, pressed, focused và selected. Tối thiểu, user phải biết:

- Phím Tab hoặc D-pad vừa đưa họ đến điều khiển nào.
- Enter/Space sẽ làm gì.
- Sau khi nhấn, ứng dụng đã thực hiện hay đang xử lý.
- Sau khi gặp lỗi, họ cần sửa trường nào hoặc bấm Retry ở đâu.

Với input bằng cảm ứng, không cần hiển thị viền bàn phím vĩnh viễn; việc hiển thị indicator có thể dựa vào loại tương tác theo hành vi framework, nhưng **không được ẩn focus indicator với người dùng thật sự điều hướng bằng bàn phím**.

### 4.4. Đừng chặn phím tiêu chuẩn

Tab, Shift+Tab, Enter/Space, Back/Escape và các phím mũi tên có ý nghĩa tùy control và nền tảng. Phần lớn trường hợp, để **hệ thống focus traversal mặc định** thực hiện là tốt nhất. Chỉ xử lý phím thủ công khi có yêu cầu rõ và không phá thao tác cơ bản.

- Không chặn **mọi** sự kiện Tab/Arrow ở một container lớn chỉ để tạo shortcut.
- Trong text field, phím mũi tên thường dùng để di chuyển con trỏ; đừng biến chúng thành navigation toàn trang vô điều kiện.
- Nếu ứng dụng có Ctrl+S hoặc Cmd+S, vẫn phải có **nút Lưu hiện rõ** để người dùng không biết shortcut vẫn thực hiện được.
- Không dùng shortcut một ký tự không kèm modifier trong ngữ cảnh người dùng đang nhập văn bản, trừ control được thiết kế chuyên biệt và có hướng dẫn.
- Có chính sách xử lý khi người dùng giữ phím, phím gửi sự kiện lặp hoặc shortcut được kích hoạt hai lần.

## 5. Android: Compose và các controls có sẵn

Jetpack Compose cung cấp cơ chế focus và semantics. Với Material `Button`, `Checkbox`, `TextField` hoặc `IconButton`, nhiều hành vi accessibility đã tích hợp sẵn. Tránh thêm `Modifier.focusable()` vào một control vốn đã focusable nếu việc đó tạo thêm node hoặc hành vi trùng không cần thiết.

### 5.1. Danh sách có nhãn và thao tác riêng

Model giao diện ví dụ:

```kotlin
data class TaskItemUi(
    val id: String,
    val title: String,
    val completed: Boolean,
    val pendingSync: Boolean
)
```

Một composable danh sách có thao tác không phụ thuộc gesture vuốt:

```kotlin
@Composable
fun AccessibleTaskList(
    tasks: List<TaskItemUi>,
    onOpen: (String) -> Unit,
    onToggle: (String, Boolean) -> Unit
) {
    LazyColumn(
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item(key = "list-heading") {
            Text(
                text = "Danh sách công việc",
                style = MaterialTheme.typography.titleLarge,
                modifier = Modifier.semantics { heading() }
            )
        }

        items(
            items = tasks,
            key = { task -> task.id }
        ) { task ->
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(task.title)
                    Text(
                        if (task.pendingSync) {
                            "Đã lưu trên thiết bị, chờ đồng bộ"
                        } else {
                            "Trạng thái lưu đã được cập nhật"
                        },
                        style = MaterialTheme.typography.bodySmall
                    )
                }

                Checkbox(
                    checked = task.completed,
                    onCheckedChange = { value ->
                        onToggle(task.id, value)
                    },
                    modifier = Modifier.semantics {
                        contentDescription = "Hoàn thành: " + task.title
                    }
                )

                TextButton(onClick = { onOpen(task.id) }) {
                    Text("Mở")
                }
            }
        }
    }
}
```

**Phạm vi của ví dụ:** cần các import Compose UI/Foundation/Material và extensions `items`, `semantics`, `heading`. `onOpen` và `onToggle` là callback của owner; phần này **không tự lưu dữ liệu**. Mỗi hàng có ID ổn định từ repository, không dùng chỉ số làm key khi người dùng lọc/sắp xếp.

**Điểm cần kiểm thử:** checkbox có tên gắn với công việc nào, state checked/unchecked có được TalkBack công bố đúng không, và nút “Mở” có đủ ngữ cảnh khi duyệt qua nhiều hàng. Ví dụ cố ý minh họa nhãn cho Checkbox nhưng **cần kiểm tra trên TalkBack thật**: nếu kết quả đọc bị dài/lặp, điều chỉnh semantics ở mức hàng hoặc nhãn. Với nút “Mở” xuất hiện ở mọi hàng, có thể dùng nhãn hành động cụ thể như “Mở CV-101 – Gọi khách hàng” thay vì chỉ “Mở” nếu control không được đọc cùng ngữ cảnh hàng.

Tránh làm toàn bộ `Row` vừa `clickable` vừa chứa các nút/checkbox không có quy tắc điều hướng; nếu làm hàng mở được khi chạm, cần kiểm tra **focus order và activation của các hành động con**. Một hàng có nhiều hành động nên có cách phân biệt rõ ràng với bàn phím và screen reader.

### 5.2. Semantics là ý nghĩa, không phải nội dung thay thế tùy ý

Các API thường gặp:

| API Compose | Mục đích | Khi nào dùng |
|---|---|---|
| `Modifier.semantics { heading() }` | Đánh dấu heading cho duyệt cấu trúc | Tiêu đề màn hình hoặc section thực sự |
| `contentDescription` | Tên nội dung/hành động không rõ từ text | Icon-only button hoặc ảnh có ý nghĩa |
| `stateDescription` | Diễn đạt trạng thái tùy biến | Control custom mà state mặc định không đủ |
| `Modifier.clickable(onClickLabel = ...)` | Đặt tên cho hành động nhấp | Hàng hoặc vùng tương tác custom |
| `Modifier.toggleable` | Cung cấp semantics cho lựa chọn on/off tùy biến | Khi không dùng Checkbox/Switch hệ thống |
| `liveRegion = LiveRegionMode.Polite` | Đánh dấu nội dung thay đổi cần được chú ý | Thông điệp kết quả hoặc trạng thái cập nhật chọn lọc |
| `Modifier.focusGroup()` | Gom một cụm có quan hệ để hỗ trợ điều hướng focus | Bố cục phức tạp có thứ tự spatial traversal khó |
| `Modifier.focusProperties { ... }` | Chỉnh điều hướng focus cụ thể | Chỉ khi mặc định không hợp lý và đã kiểm thử |

**Không lạm dụng `clearAndSetSemantics`:** API này có thể loại bỏ semantics của các phần tử con đối với accessibility services. Chỉ dùng khi bạn chủ ý thay toàn bộ cách phần tử được diễn đạt và đã kiểm chứng hành động bên trong vẫn có thể truy cập.

### 5.3. Một hành động custom có tên

Khi một card tự vẽ chỉ có thao tác “Mở”, `clickable` có thể nêu rõ hành động:

```kotlin
@Composable
fun TaskOpenCard(
    task: TaskItemUi,
    onOpen: () -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(
                onClickLabel = "Mở công việc " + task.title,
                onClick = onOpen
            )
            .padding(16.dp)
    ) {
        Text(task.title)
    }
}
```

`clickable` tạo ngữ nghĩa tương tác và xử lý thao tác focus phù hợp; thường **không cần thêm `focusable()` lần nữa**. Nếu card còn các nút riêng, thiết kế lại semantics/focus của hàng thay vì chồng nhiều vùng click lên nhau.

## 6. Android: điều hướng biểu mẫu bằng bàn phím

Một form dễ dùng phải hỗ trợ cả **IME Next/Done** và **Tab/Shift+Tab từ bàn phím vật lý**, nhưng hai cơ chế không hoàn toàn giống nhau. `KeyboardOptions(imeAction = ...)` điều khiển gợi ý/hành động của bàn phím ảo; nó **không tự chứng minh thứ tự Tab bằng bàn phím ngoài** đã đúng.

### 6.1. Ví dụ `FocusRequester` và xác thực trường

```kotlin
@Composable
fun AccessibleTaskEditor(
    isSaving: Boolean,
    onSave: (title: String, note: String) -> Unit
) {
    var title by rememberSaveable { mutableStateOf("") }
    var note by rememberSaveable { mutableStateOf("") }
    var attempted by rememberSaveable { mutableStateOf(false) }

    val noteFocusRequester = remember { FocusRequester() }
    val titleFocusRequester = remember { FocusRequester() }
    val focusManager = LocalFocusManager.current
    val valid = title.trim().isNotEmpty() && title.trim().length <= 80

    Column(
        modifier = Modifier
            .fillMaxSize()
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            "Tạo công việc",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )

        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            label = { Text("Tên công việc") },
            singleLine = true,
            isError = attempted && !valid,
            supportingText = {
                if (attempted && !valid) {
                    Text("Nhập từ 1 đến 80 ký tự")
                }
            },
            modifier = Modifier
                .focusRequester(titleFocusRequester)
                .fillMaxWidth(),
            keyboardOptions = KeyboardOptions(
                imeAction = ImeAction.Next
            ),
            keyboardActions = KeyboardActions(
                onNext = { noteFocusRequester.requestFocus() }
            )
        )

        OutlinedTextField(
            value = note,
            onValueChange = { note = it },
            label = { Text("Ghi chú") },
            modifier = Modifier
                .focusRequester(noteFocusRequester)
                .fillMaxWidth(),
            keyboardOptions = KeyboardOptions(
                imeAction = ImeAction.Done
            ),
            keyboardActions = KeyboardActions(
                onDone = { focusManager.clearFocus() }
            )
        )

        Button(
            onClick = {
                attempted = true
                if (valid && !isSaving) {
                    onSave(title.trim(), note)
                } else if (!valid) {
                    titleFocusRequester.requestFocus()
                }
            },
            enabled = !isSaving
        ) {
            Text(if (isSaving) "Đang lưu..." else "Lưu công việc")
        }
    }
}
```

Các tên API thuộc Compose Material/Foundation/UI, `rememberSaveable`, `FocusRequester`, IME và focus extensions; cần import/dependency tương ứng. Đây là **form mẫu UI**, không phải implementation đầy đủ của repository. State `isSaving` phải đến từ owner xử lý thao tác Lưu; sau khi lưu lỗi, giữ nội dung nhập và thông báo lỗi. Nếu một thao tác Lưu kéo dài và người dùng nhấn Back, cần chính sách lưu nháp/giữ tác vụ phù hợp, không chỉ dựa vào `rememberSaveable`.

**Các điểm cần kiểm chứng:**

- Next trên IME đưa người dùng tới trường ghi chú. Tab/Shift+Tab trên bàn phím vật lý vẫn có thứ tự dễ dự đoán.
- Khi nhấn Lưu với tiêu đề trống, focus đi tới trường cần sửa; lỗi còn **text có nghĩa**, không chỉ đổi màu viền.
- TalkBack có đọc được nhãn “Tên công việc” và lỗi không? Việc gọi `requestFocus()` chỉ xử lý keyboard focus; nếu thông báo lỗi chưa được phát hiện, cần thiết kế thông báo/accessibility focus phù hợp.
- Nút Lưu không tự lưu trùng khi nhấn Enter nhiều lần hoặc khi view được render lại.
- Khi bàn phím che vùng cuối, form vẫn cuộn được; cách xử lý IME/window insets phải thống nhất với Activity cha.

### 6.2. Shortcut chỉ là đường bổ sung

Nếu sản phẩm có đối tượng người dùng thao tác nhiều bằng bàn phím, có thể bổ sung **Ctrl+S** cho hành động Lưu trên Android khi không xung đột với chức năng nền tảng hoặc phần nhập hiện tại:

```kotlin
@Composable
fun SaveShortcutArea(
    enabled: Boolean,
    onSaveRequested: () -> Unit,
    content: @Composable () -> Unit
) {
    Box(
        modifier = Modifier.onPreviewKeyEvent { event ->
            val isSaveShortcut =
                event.type == KeyEventType.KeyDown &&
                event.isCtrlPressed &&
                event.key == Key.S

            if (isSaveShortcut && enabled) {
                onSaveRequested()
                true
            } else {
                false
            }
        }
    ) {
        content()
    }
}
```

**Giới hạn:** muốn callback nhận phím, sự kiện phải đi qua phần focus/ancestor tương ứng; đoạn này không tạo một shortcut **toàn hệ thống**. Cần import `Key`, `KeyEventType`, `onPreviewKeyEvent`, `isCtrlPressed`; kiểm tra với bàn phím ngoài trên thiết bị hỗ trợ. Cần xử lý phím giữ lặp, trạng thái saving và khả năng shortcut bị bàn phím/phần mềm khác sử dụng. Không lấy `Ctrl+S` làm đường duy nhất để lưu. **Không chặn Tab, mũi tên và phím nhập text để xử lý shortcut này.**

## 7. Android: TalkBack, focus traversal và nội dung thay đổi

### 7.1. Accessibility focus khác `FocusRequester`

TalkBack có thể duyệt từng node bằng cử chỉ trên màn hình, trong khi keyboard focus vẫn ở một `TextField`. Vì vậy:

- Đừng dựa vào `focusRequester.requestFocus()` để khẳng định TalkBack đã đọc đúng node.
- Nếu cần điều hướng tới heading sau chuyển màn hình, ưu tiên cấu trúc semantic rõ, tiêu đề màn hình và điều hướng chuẩn trước khi dùng thao tác ép focus đặc biệt.
- Khi một dialog mở, nội dung bên dưới cần được quản lý accessibility đúng để người dùng không vô tình tương tác với nút bị che.
- Khi dialog đóng, đưa người dùng về ngữ cảnh hợp lý: nút đã mở dialog hoặc phần tử tương ứng còn tồn tại.
- Nếu một item bị xóa, focus không được trỏ đến một object đã bị hủy; chuyển tới item gần nhất/nơi thông báo kết quả phù hợp.

Các API dùng để thay đổi focus của công cụ trợ năng có thể khác keyboard focus API và thay đổi giữa Compose/Android Views hoặc phiên bản hệ điều hành. **Không cố “bắt mọi thông báo” bằng cách liên tục cưỡng ép accessibility focus**; điều này có thể khiến người dùng không thể tự duyệt.

### 7.2. Báo thay đổi trạng thái có chọn lọc

Khi lưu offline thành công, một thông báo ngắn như **“Đã lưu trên thiết bị; chờ đồng bộ”** hữu ích hơn spinner im lặng. Có thể dùng semantics live region:

```kotlin
@Composable
fun SaveStatusMessage(message: String) {
    Text(
        text = message,
        modifier = Modifier.semantics {
            liveRegion = LiveRegionMode.Polite
        }
    )
}
```

**Không dùng live region cho đồng hồ đếm giây hoặc danh sách cập nhật liên tục**: screen reader có thể bị ngắt liên miên. Một live region polite là **gợi ý mức độ ưu tiên**, không bảo đảm mọi thiết bị sẽ đọc đúng vào một thời điểm cố định. Cần thử TalkBack thật và cân nhắc tránh thông báo trùng lặp giữa snackbar, toast và live region.

### 7.3. Custom accessibility actions

Nếu sản phẩm cho phép **vuốt hàng sang trái để đánh dấu hoàn thành**, phải có cách khác để thực hiện với TalkBack/keyboard/Switch Access. Có thể thêm nút hiện rõ, menu hoặc custom accessibility action. Với Compose:

```kotlin
@Composable
fun TaskWithAccessibleAction(
    task: TaskItemUi,
    onToggle: () -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .semantics {
                customActions = listOf(
                    CustomAccessibilityAction(
                        label = if (task.completed) {
                            "Đánh dấu chưa hoàn thành"
                        } else {
                            "Đánh dấu hoàn thành"
                        },
                        action = {
                            onToggle()
                            true
                        }
                    )
                )
            }
            .padding(16.dp)
    ) {
        Text(task.title)
    }
}
```

Đây là ví dụ **ngữ nghĩa hành động bổ sung**, không phải bằng chứng rằng mọi công cụ trợ năng hoặc người dùng bàn phím ngoài sẽ tìm thấy hành động ngay. Với hành động thiết yếu, vẫn nên có nút hoặc menu hiển thị. Khi có cả custom action và nút, kiểm tra chúng không làm thao tác bị kích hoạt hai lần bởi cùng sự kiện.

## 8. Android Views và màn hình lai Compose–View

Dự án Android có sẵn `EditText`, `RecyclerView`, `Fragment` và `ComposeView` cần giữ một **accessibility tree** có thứ tự dễ hiểu xuyên qua hai hệ UI.

### 8.1. Android Views: dùng thuộc tính đúng vai trò

Ví dụ XML cho một nút chỉ có icon:

```xml
<ImageButton
    android:id="@+id/openTaskButton"
    android:layout_width="48dp"
    android:layout_height="48dp"
    android:contentDescription="@string/open_task_description"
    android:src="@drawable/ic_open_task" />
```

`@string/open_task_description` cần có nội dung có nghĩa theo ngữ cảnh. Nếu danh sách có nhiều nút cùng biểu tượng, xem xét mô tả theo tên công việc trong code hoặc nhóm semantics hợp lý; không để tất cả đều được đọc là “Nút”. Kích thước ví dụ 48dp giúp người dùng có vùng chạm; **không dùng một kích thước duy nhất như bằng chứng mọi control đã đạt chuẩn về spacing và khả năng tiếp cận**.

Các API Android Views nên biết:

| API/thuộc tính | Tác dụng | Cảnh báo |
|---|---|---|
| `contentDescription` | Nhãn cho phần tử không có text phù hợp | Không đặt trùng với text đã được đọc |
| `importantForAccessibility` | Điều khiển sự xuất hiện trong accessibility tree | Ẩn nhầm node cha có thể làm mất toàn bộ phần tử con |
| `ViewCompat.setAccessibilityHeading` | Xác định heading | Chỉ dùng cho heading thực sự |
| `nextFocusForward` và các hướng focus liên quan | Điều chỉnh keyboard/D-pad focus khi mặc định sai | Đừng tạo vòng lặp hoặc hướng đến View đã ẩn |
| `requestFocus()` | Chuyển input focus | Không đồng nghĩa chuyển TalkBack accessibility focus |
| `AccessibilityNodeInfo` và custom delegate | Tùy chỉnh semantics/hành động cho View phức tạp | Cần test trên đúng phiên bản, tránh xóa actions mặc định |
| `ViewCompat.setAccessibilityPaneTitle` | Mô tả một vùng UI mới xuất hiện khi phù hợp | Không thay thế việc đặt tiêu đề và focus hợp lý |

### 8.2. RecyclerView và Compose LazyColumn

Khi danh sách tái sử dụng row:

- Dùng ID nghiệp vụ ổn định; tránh reset focus/selection dựa vào index vừa thay đổi sau lọc.
- Khi `RecyclerView` rebind, cập nhật nội dung/checked state từ model, không giữ state của item cũ.
- Với `LazyColumn`, dùng `items(..., key = { it.id })`; không tạo ID ngẫu nhiên trong composable.
- Nếu một item vừa biến mất, thông báo kết quả rồi cho focus tới item gần nhất hoặc thanh bộ lọc, theo UX.
- Không tự cuộn về đầu khi mỗi lần `StateFlow` phát một bản danh sách mới; người dùng bàn phím/screen reader sẽ bị mất ngữ cảnh.

### 8.3. `ComposeView` trong Fragment

Khi dùng `ComposeView` trong Fragment, composition nên được quản lý theo vòng đời **view của Fragment**, ví dụ chọn `ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed` trong bối cảnh phù hợp. Nếu Fragment đã hủy view cũ nhưng một observer vẫn cập nhật TextView/Compose state ở view cũ, người dùng có thể gặp crash, focus ở phần tử không còn sống hoặc rò bộ nhớ.

Giữ state dài hạn ở ViewModel/repository và thu thập theo lifecycle của UI. Thử Tab/TalkBack đi từ **toolbar XML → Compose list → nút XML**; điều này giúp phát hiện thứ tự bị đảo hoặc một trong hai vùng UI bị ẩn nhầm khỏi accessibility tree.

## 9. iOS SwiftUI: VoiceOver và bàn phím ngoài

Trên iOS/iPadOS, SwiftUI có các modifier hỗ trợ accessibility, `@FocusState` cho input focus và `keyboardShortcut` cho một số thao tác bàn phím. **VoiceOver focus là một khái niệm khác với `@FocusState`**.

### 9.1. Form SwiftUI với keyboard focus và lỗi có nghĩa

```swift
import SwiftUI

struct AccessibleTaskEditorView: View {
    private enum Field: Hashable {
        case title
        case note
    }

    let isSaving: Bool
    let onSave: (String, String) -> Void

    @State private var title = ""
    @State private var note = ""
    @State private var attempted = false
    @FocusState private var focusedField: Field?

    private var cleanTitle: String {
        title.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var valid: Bool {
        !cleanTitle.isEmpty && cleanTitle.count <= 80
    }

    var body: some View {
        Form {
            Section("Thông tin công việc") {
                TextField("Tên công việc", text: $title)
                    .focused($focusedField, equals: .title)
                    .submitLabel(.next)
                    .onSubmit { focusedField = .note }
                    .accessibilityIdentifier("taskTitleField")

                if attempted && !valid {
                    Text("Tên công việc: nhập từ 1 đến 80 ký tự")
                        .foregroundStyle(.red)
                        .accessibilityIdentifier("titleError")
                }

                TextField("Ghi chú", text: $note)
                    .focused($focusedField, equals: .note)
                    .submitLabel(.done)
                    .onSubmit { focusedField = nil }
                    .accessibilityIdentifier("taskNoteField")
            }

            Section {
                Button(isSaving ? "Đang lưu..." : "Lưu công việc") {
                    attempted = true
                    if valid && !isSaving {
                        onSave(cleanTitle, note)
                    } else if !valid {
                        focusedField = .title
                    }
                }
                .disabled(isSaving)
                .keyboardShortcut("s", modifiers: [.command])
                .accessibilityIdentifier("saveTaskButton")
            }
        }
        .navigationTitle("Tạo công việc")
    }
}
```

Đây là code SwiftUI minh họa cho các phiên bản iOS hỗ trợ `Form`, `@FocusState` và những modifier đã dùng; kiểm tra **deployment target** của dự án. `Cmd+S` là **shortcut bổ sung**, cần thử bằng bàn phím vật lý trên thiết bị có hỗ trợ, không thay thế nút Lưu. Trong ứng dụng thật, trạng thái `isSaving` phải đến từ model/repository; nếu ghi thất bại, giữ nội dung, thông báo lỗi và cho Retry. Bản nháp cần bền vững qua process death phải được lưu ở owner/kho dữ liệu phù hợp, không chỉ ở `@State`.

**Điểm cần lưu ý về VoiceOver:** câu `focusedField = .title` chuyển **focus của trường nhập**, không bảo đảm VoiceOver sẽ đọc thông báo lỗi ngay. Cần kiểm tra accessibility tree, lời đọc lỗi, vị trí dialog và khả năng người dùng quay về trường để sửa.

### 9.2. Nhãn, hint, traits và heading

Ví dụ một nút icon-only và một heading:

```swift
struct AccessibleHeader: View {
    let onCreate: () -> Void

    var body: some View {
        HStack {
            Text("Danh sách công việc")
                .font(.title2)
                .accessibilityAddTraits(.isHeader)

            Spacer()

            Button(action: onCreate) {
                Image(systemName: "plus")
            }
            .accessibilityLabel("Tạo công việc")
            .accessibilityHint("Mở biểu mẫu tạo công việc mới")
        }
    }
}
```

Phân biệt:

- **Label:** phần tử là gì hoặc có tác dụng gì.
- **Value/state:** trạng thái hiện tại, ví dụ đã hoàn thành/chưa hoàn thành, on/off.
- **Hint:** thông tin bổ sung cần thiết nhưng không lặp label và role.
- **Traits:** giúp hệ thống hiểu đây là button, heading, selected item hoặc loại phần tử khác.
- **Identifier:** hỗ trợ UI automation; **không tự thay thế label được đọc cho người dùng**.

Không thêm hint rất dài vào mọi nút hoặc chép nguyên mô tả nút vào cả label lẫn hint: VoiceOver sẽ trở nên khó nghe. Khi chỉ có văn bản `Text`, không nhất thiết phải gắn `accessibilityLabel` trùng nội dung.

### 9.3. Danh sách và hành động thay thế cho vuốt

Nếu dùng `swipeActions` để đánh dấu hoàn thành, người dùng VoiceOver hoặc công tắc có thể cần cách thao tác khác. Ví dụ một **nút nhìn thấy được** cạnh tên công việc:

```swift
struct TaskRowView: View {
    let id: String
    let title: String
    let completed: Bool
    let onOpen: () -> Void
    let onToggle: () -> Void

    var body: some View {
        HStack {
            Button(action: onOpen) {
                Text(title)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            .accessibilityHint("Mở chi tiết công việc")

            Button(action: onToggle) {
                Image(
                    systemName: completed
                        ? "checkmark.circle.fill"
                        : "circle"
                )
            }
            .accessibilityLabel(
                completed
                    ? "Đánh dấu chưa hoàn thành: " + title
                    : "Đánh dấu hoàn thành: " + title
            )
        }
    }
}
```

Như vậy, một hàng có **đường mở** và **đường đổi trạng thái** tách biệt. Nếu thay bằng một custom accessibility action trên row, vẫn cần xác minh hành động đó được người dùng mục tiêu tìm thấy; không dựa vào một cử chỉ swipe-only. Với danh sách có nhiều item, ID phải ổn định để sau khi sort/filter, focus và hành động tiếp tục áp dụng đúng công việc.

### 9.4. iPad và Full Keyboard Access

Khi app hỗ trợ iPad với bàn phím ngoài, kiểm tra:

- Tab/Shift+Tab và các chế độ **Full Keyboard Access** mà iPadOS hỗ trợ có đến được control cần thiết không?
- Các lệnh Enter/Space/arrow hoạt động theo control và cấu hình hệ thống hiện có không?
- Cmd+S hoặc shortcut khác có hiển thị/được giải thích đủ, không xung đột với thao tác hệ thống không?
- Ở chế độ Split View/Stage Manager hoặc kích thước cửa sổ khác (nếu môi trường hỗ trợ), thứ tự focus có còn hợp lý không?
- Khi bàn phím ngoài bị ngắt, app vẫn thao tác được bằng chạm và VoiceOver không?

**Không lấy kết quả Simulator trên Mac làm bằng chứng đầy đủ cho iPad có bàn phím vật lý.** Nhiều thao tác phím, focus ring, VoiceOver và hệ thống accessibility phụ thuộc thiết bị, cấu hình và phiên bản iPadOS thực tế.

## 10. UIKit: hỗ trợ bàn phím và accessibility trong dự án có sẵn

Với màn hình UIKit cũ, dùng `UIButton`, `UITextField`, `UITableView` cùng UIKit accessibility APIs; không cần viết lại bằng SwiftUI chỉ để có keyboard support.

### 10.1. Accessibility cho UIView

```swift
import UIKit

func configureOpenTaskButton(
    _ button: UIButton,
    taskTitle: String
) {
    button.isAccessibilityElement = true
    button.accessibilityLabel = "Mở công việc " + taskTitle
    button.accessibilityHint = "Hiển thị chi tiết công việc"
    button.accessibilityTraits.insert(.button)
}
```

Trong app thực, `UIButton` thường đã có trait button; không cần gắn lại nếu control mặc định chính xác. Ví dụ chỉ minh họa kiểm tra tên và hành động. Với `UILabel` có text phù hợp, không ghi đè accessibility label chỉ để lặp lại nội dung đã được đọc.

Khi thay đổi màn hình hoặc đưa một modal lên foreground, UIKit có cơ chế thông báo accessibility như `UIAccessibility.post(notification:argument:)` trong trường hợp phù hợp. **Không gửi announcement cho từng ký tự khi user gõ**, và không coi mỗi lần cập nhật dữ liệu đều phải giành accessibility focus.

### 10.2. Phím tắt với `UIKeyCommand`

Trong một `UIViewController` phù hợp, có thể khai báo phím tắt bổ sung:

```swift
import UIKit

final class TaskEditorViewController: UIViewController {
    override var keyCommands: [UIKeyCommand]? {
        [
            UIKeyCommand(
                title: "Lưu công việc",
                action: #selector(saveShortcut),
                input: "s",
                modifierFlags: .command
            )
        ]
    }

    @objc private func saveShortcut(_ command: UIKeyCommand) {
        // Gọi cùng validation và use case với nút Lưu trên màn hình.
        // Không thực hiện lưu trùng nếu đang xử lý.
    }
}
```

Hành vi phụ thuộc vào responder chain, trạng thái của View Controller và thiết bị/bàn phím tương ứng. Trong dự án thật, cần liên kết hàm với use case có trạng thái `isSaving`, permission/auth và xử lý lỗi. Không tự kích hoạt action khi màn hình không còn phù hợp hoặc đang mở một dialog cần chặn thao tác.

## 11. Dialog, danh sách cuộn và điều hướng quay lại

### 11.1. Khi mở dialog

Một hộp thoại “Xóa công việc?” hoặc “Cần quyền camera” là một **ngữ cảnh tạm**. Khi nó xuất hiện:

1. Nội dung có tiêu đề giải thích ngắn, các hành động đặt tên rõ.
2. Focus/traversal đi qua những phần tử có thể thao tác **trong dialog** theo framework/hệ điều hành; không cho người dùng Tab ra nút ở trang sau khi dialog che.
3. Escape/Back/dismiss hoạt động theo chính sách xác định; thao tác phá hủy cần xác nhận rõ.
4. Nếu đóng, focus trở về **nút đã mở dialog** hoặc nơi người dùng có thể tiếp tục công việc.
5. Nếu dialog gây thay đổi dữ liệu (xóa CV-103), focus chuyển tới item gần nhất hoặc thông báo kết quả thay vì một node đã bị xóa.

Không ép `requestFocus` ở mọi lần recomposition, vì một lần mở dialog có thể kéo dài và người dùng cần tự điều hướng trong nó. Với screen reader, tiêu đề/ngữ cảnh dialog cần được thông báo có nghĩa; hành vi chính xác phụ thuộc hệ thống và API đang dùng.

### 11.2. Khi trở lại từ đăng nhập hoặc cấp quyền

Người dùng đang nhập form rồi bị yêu cầu đăng nhập lại hoặc phải cấp quyền camera. Sau khi trở về:

- Khôi phục **ngữ cảnh nghiệp vụ** và bản nháp theo chính sách; không tự xóa form.
- Chỉ đưa focus về vùng liên quan khi view còn tồn tại và điều hướng đã hoàn tất.
- Nếu permission bị từ chối, có thông báo rõ và đường tiếp tục không dùng camera khi tính năng tùy chọn.
- Không hiển thị hoặc cho screen reader đọc dữ liệu tài khoản cũ nếu người dùng đã đổi tài khoản.
- Không tự phát lại hành động gây side effect chỉ vì callback đăng nhập thành công.

**Focus state không phải authentication state.** Một route khôi phục đúng về mặt điều hướng vẫn phải xác thực và phân quyền dữ liệu hiện tại; khôi phục UI không tự cấp quyền xem CV-103.

### 11.3. Khi danh sách dài được lọc hoặc thay đổi

Với danh sách lazy, người dùng có thể đang đọc mục số 70:

- Nếu họ mở rồi quay lại chi tiết, nên giữ **mục đang đọc hoặc anchor ID** theo chính sách, không tự cuộn lên đầu.
- Nếu bộ lọc làm mục hiện tại biến mất, chọn vị trí tiếp theo rõ ràng và thông báo số kết quả phù hợp.
- Không đặt focus vào item đã bị xóa/recycled; với `RecyclerView` và Compose LazyColumn, ID ổn định là điều kiện cần.
- Nếu đang tải thêm trang, chỉ báo tiến trình không được tạo một vòng focus vô tận.
- Khi lỗi mạng nhưng có dữ liệu local, giữ danh sách và thông báo “Chưa đồng bộ” thay vì xóa nội dung khỏi accessibility tree.

## 12. Nội dung thích ứng ảnh hưởng đến keyboard và trợ năng

### 12.1. Chữ lớn, thu phóng và chia cột

Trên Android, kiểm tra font scaling và kích thước màn hình; trên iOS, kiểm tra Dynamic Type. Dù bài tập tập trung bàn phím/screen reader, các yếu tố sau liên quan trực tiếp tới **khả năng tới được control**:

- Nút nằm ngoài vùng nhìn thấy khi text phóng to có thể không được cuộn tới.
- Màn hình hai cột trên tablet phải có thứ tự traversal hợp logic, không nhảy trái–phải vô cớ.
- Toolbar cố định hoặc bottom action bar không được che nội dung khi IME xuất hiện.
- Trên iPad đa cửa sổ hoặc Android multi-window, thay đổi kích thước phải giữ thông tin đang nhập và vị trí đọc hợp lý.
- Không giảm cỡ chữ cố định chỉ để giữ hình ảnh đẹp; cần kiểm tra wrapping và khả năng cuộn.

### 12.2. Khả năng phân biệt trạng thái

Thông báo “Đã lưu trên thiết bị”, “Chờ đồng bộ”, “Đã đồng bộ”, “Không có quyền” cần thể hiện bằng text/semantics, không chỉ màu icon. Điều này quan trọng với người dùng screen reader và người khó phân biệt màu; nó cũng giúp người dùng bàn phím biết liệu nhấn Lưu đã có hiệu lực chưa.

Vùng chạm cũng tác động tới Switch Control/Voice Control: một nút quá nhỏ, sát nút khác hoặc thiếu tên dễ khiến thao tác khó chính xác. Trên Android thường dùng **ít nhất 48dp** làm tham chiếu cho touch target của control tương tác; trên iOS thường dùng **khoảng 44pt** làm tham chiếu thiết kế. Đây là giá trị hướng dẫn cần đối chiếu guideline và bối cảnh, **không phải toàn bộ tiêu chí accessibility**.

### 12.3. Không khóa phương thức nhập không cần thiết

Một app hỗ trợ keyboard không nên vô hiệu hóa touch; một app hỗ trợ TalkBack không nên thay toàn bộ text bằng lời đọc tùy chỉnh. Hãy cho các phương thức tương tác **cùng gọi use case nghiệp vụ**, rồi để framework cung cấp ngữ nghĩa/behavior phù hợp.

## 13. Quyền, dữ liệu offline và tác vụ nền

### 13.1. Hỏi quyền ở đúng ngữ cảnh

Trên Android và iOS, permission của camera, ảnh, vị trí hoặc thông báo có quy tắc riêng theo nền tảng/phiên bản. Một nút “Đính kèm ảnh” nên:

1. Có nhãn dễ hiểu và nhận được keyboard/accessibility activation.
2. Mở API/picker phù hợp, chỉ yêu cầu quyền thật sự cần.
3. Xử lý trạng thái **chọn, hủy, từ chối, quyền bị thu hồi** mà không làm mất công việc.
4. Khi quay về, focus/ngữ cảnh và trạng thái bản nháp phải được khôi phục đúng owner.
5. Không mở lại permission prompt vô hạn chỉ vì màn hình recomposition hoặc lifecycle callback chạy lại.

Đối với ảnh người dùng chủ động chọn, các photo picker hệ thống có thể giảm nhu cầu xin quyền thư viện rộng. Camera trực tiếp có yêu cầu khác; không suy từ việc UI hiển thị nút mà thiết bị đã cấp permission.

### 13.2. Tách lưu local và đồng bộ

Khi người dùng bàn phím nhấn `Ctrl+S`, iPad nhấn `Cmd+S` hoặc người dùng TalkBack kích hoạt nút Lưu, **cả ba phải gọi cùng use case**:

```text
Event Lưu từ keyboard / touch / accessibility
    -> Validate input
    -> Repository ghi local với ID ổn định
    -> Nếu thành công: "Đã lưu trên thiết bị"
    -> Nếu có backend: pending sync độc lập UI
    -> Chỉ sau backend ACK: "Đã đồng bộ"
```

Không cho một keyboard shortcut bỏ qua validation hoặc gọi hai lần vì nhận cả Enter và sự kiện Click cho cùng thao tác. Khi đồng bộ dùng công việc nền, Android và iOS có cơ chế khác nhau; **không ràng buộc dữ liệu bền vững vào một TextField, một screen reader announcement hoặc một composable effect**.

## 14. Kiểm thử: tự động hóa không thay thiết bị và người dùng thật

### 14.1. Các nhóm công cụ

| Nền tảng | Công cụ kiểm tra | Giá trị | Giới hạn |
|---|---|---|---|
| Android | Compose UI tests, Espresso, instrumentation | Thấy text/semantics, kích hoạt actions và kiểm tra state | Không thay trải nghiệm TalkBack với thiết bị thật |
| Android | Accessibility Scanner, Layout Inspector/Compose semantics | Gợi ý thiếu nhãn, touch target, cấu trúc | Một báo cáo “không lỗi” không chứng minh UX phù hợp |
| Android | TalkBack và bàn phím vật lý/Bluetooth/USB | Thử đúng hành vi người dùng | Phải ghi bản Android, phiên bản trợ năng và phần cứng |
| Android | Switch Access/thiết bị điều khiển phù hợp | Kiểm tra khả năng tiếp cận thao tác thay thế | Tính năng hỗ trợ tùy OS/thiết bị và cấu hình |
| iOS | XCUITest, Accessibility Inspector | Kiểm tra identifiers, labels, actions và UI state | Không thay vòng duyệt VoiceOver thực tế |
| iOS | VoiceOver, Full Keyboard Access, Switch Control, Voice Control | Kiểm tra điều hướng và activation trên iPhone/iPad | Khả năng, ngôn ngữ, cài đặt có thể khác theo iOS |
| Cả hai | Manual testing với người dùng công cụ trợ năng khi có thể | Tìm lỗi quy trình, độ rõ và mệt mỏi khi thao tác | Cần sự đồng ý và cách làm bảo vệ quyền riêng tư |

**Không có một thiết bị duy nhất đại diện cho tất cả.** Trong phạm vi một dự án học tập, chọn ít nhất một Android emulator/device cho kiểm thử keyboard/TalkBack và một iOS Simulator/iPhone/iPad cho VoiceOver/keyboard nếu sản phẩm có cả hai nền tảng. Những ca phụ thuộc phím vật lý, D-pad, cảm ứng, Switch Control hoặc camera phải có bằng chứng đúng nguồn nhập.

### 14.2. Ví dụ kiểm tra UI text và nút trên Compose

Giả sử dự án đã có một composable biểu mẫu với text “Lưu công việc”, thư viện Compose UI testing và JUnit được cấu hình:

```kotlin
class TaskEditorAccessibilitySmokeTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun saveButtonHasReadableLabel() {
        composeRule.setContent {
            AccessibleTaskEditor(
                isSaving = false,
                onSave = { _, _ -> }
            )
        }

        composeRule.onNodeWithText("Lưu công việc")
            .assertIsDisplayed()
    }
}
```

Test trên xác minh nút có text và được render, **không chứng minh TalkBack đã đọc đúng hoặc Tab focus đúng**. Với keyboard traversal, cần thêm instrumentation phím phù hợp, quan sát focus indicator trên thiết bị thật và kiểm chứng các trường sau khi nhập.

### 14.3. Ví dụ kiểm tra identifier trên iOS

Giả định XCUITest đã điều hướng tới `AccessibleTaskEditorView`:

```swift
import XCTest

final class AccessibleTaskEditorUITests: XCTestCase {
    func testTitleFieldAndSaveButtonExist() {
        let app = XCUIApplication()
        app.launch()

        // Test setup phải mở biểu mẫu trước khi tìm control.
        let titleField = app.textFields["taskTitleField"]
        let saveButton = app.buttons["saveTaskButton"]

        XCTAssertTrue(titleField.waitForExistence(timeout: 5))
        XCTAssertTrue(saveButton.exists)
    }
}
```

Một test XCUITest PASS về `accessibilityIdentifier` **không phải** bằng chứng label/hint đã được VoiceOver công bố đúng. Cần thử VoiceOver và bàn phím ngoài thật theo phạm vi sản phẩm. Nếu app dùng một navigation path khác khi khởi chạy, test harness phải mở đúng form, không cắt bỏ bước điều hướng rồi báo PASS cho luồng E2E.

## 15. Ma trận kiểm thử bàn phím và công cụ trợ năng

Dữ liệu bài thực hành là `CV-101`, `CV-102`, `CV-103`; trạng thái lưu và hoàn thành theo bảng đầu bài. Với mỗi ca, ghi phương thức nhập **chạm, IME, bàn phím ngoài, TalkBack, VoiceOver, Switch Control hoặc Voice Control**; không mặc định một kết quả bao phủ tất cả.

| Mã | Kịch bản | Kết quả mong đợi | Bằng chứng phù hợp |
|---|---|---|---|
| **A11Y-01** | Tab qua các control danh sách trên bàn phím ngoài | Focus đến các action chính, không bị mắc kẹt | Video/ghi focus trên thiết bị |
| **A11Y-02** | Shift+Tab duyệt ngược | Thứ tự ngược hợp lý, không bỏ nút quan trọng | Video/biên bản |
| **A11Y-03** | Enter/Space kích hoạt nút mở CV-103 | Mở đúng công việc **một lần** | Navigation log |
| **A11Y-04** | Bấm Tab khi đang ở TextField | Có thể chuyển trường; không chặn phím thành shortcut | Thiết bị có bàn phím |
| **A11Y-05** | IME Next/Done trên Android/iOS | Focus chuyển trường hoặc kết thúc nhập hợp lý | Emulator/Simulator + máy thật |
| **A11Y-06** | Keyboard/D-pad focus qua màn hình hai cột/tablet | Thứ tự dễ đoán, không có ngõ cụt | Tablet/Chromebook/thiết bị phù hợp |
| **A11Y-07** | Chuyển theme sáng/tối và điều hướng bàn phím | Focus indicator luôn nhìn thấy được | Ảnh/video hai theme |
| **A11Y-08** | TalkBack duyệt danh sách | Đọc tên, trạng thái và hành động của CV-101..103 | Android có TalkBack |
| **A11Y-09** | VoiceOver duyệt danh sách | Đọc đúng role, label và state, không lặp rối | iPhone/iPad có VoiceOver |
| **A11Y-10** | Duyệt theo headings/rotor khi có | Heading có cấu trúc, không đánh dấu sai mọi text | TalkBack/VoiceOver |
| **A11Y-11** | Dùng công tắc/Voice Control thực hiện “Hoàn thành” | Không phải dùng gesture vuốt độc quyền | Thiết bị có tính năng hỗ trợ |
| **A11Y-12** | Bấm Lưu khi tiêu đề rỗng | Thấy/đọc được lỗi và trở lại trường cần sửa | UI test + screen reader |
| **A11Y-13** | Đang lưu, bấm/nhấn shortcut liên tiếp | Không tạo bản ghi trùng; thông điệp trạng thái rõ | Repository mock + UI |
| **A11Y-14** | Lưu local offline thành công | Nội dung ghi “Đã lưu trên thiết bị”, không nói đã sync | Offline integration |
| **A11Y-15** | Dialog xác nhận mở rồi đóng | Focus nằm trong dialog; sau đóng trở về ngữ cảnh | Keyboard + TalkBack/VoiceOver |
| **A11Y-16** | Xóa một hàng đang có focus | Focus sang item hợp lệ và thông báo kết quả | UI/navigation |
| **A11Y-17** | Cuộn qua hàng trăm công việc, lọc/sắp xếp | Focus giữ đúng ID, không lạc sang hàng khác | UI + profiling |
| **A11Y-18** | Bật cỡ chữ lớn, mở bàn phím ở form cuối trang | Nội dung cuộn được, trường/nút không bị che | Điện thoại màn hình nhỏ |
| **A11Y-19** | Xoay máy, chuyển nền và quay lại khi đang nhập | Nháp giữ theo chính sách; focus không lỗi hoặc nhảy vô cớ | Lifecycle test |
| **A11Y-20** | Từ chối quyền camera khi đang sửa | Không mất form; có đường tiếp tục không cần camera | Thiết bị thật khi có feature |
| **A11Y-21** | Chuyển từ màn hình login trở lại công việc | Chỉ mở nội dung sau authorization; focus vào ngữ cảnh mới | Auth/navigation test |
| **A11Y-22** | Bật screen reader khi thông báo lưu thay đổi liên tục | Không bị spam announcement; trạng thái quan trọng vẫn tìm được | TalkBack/VoiceOver |
| **A11Y-23** | Dùng iPad keyboard shortcut Cmd+S hoặc Android Ctrl+S | Gọi đúng use case như nút Lưu, không xung đột | Bàn phím ngoài được hỗ trợ |
| **A11Y-24** | Chuyển từ bàn phím ngoài sang chạm và ngược lại | Không kẹt focus, không mất dữ liệu | Thiết bị thật |
| **A11Y-25** | Chạy bản release và cấu hình trợ năng thực tế | Nhãn, quyền, navigation và lưu dữ liệu hoạt động | Build ID + thiết bị/OS |

Với ca chỉ thuộc nền tảng hoặc thiết bị đặc thù, dùng `N/A` có lý do; nếu thiết bị hoặc bộ đọc màn hình cần thiết không sẵn có, dùng `BLOCKED`, **không đánh dấu PASS**. Thử nghiệm mô phỏng bằng tool không phải bằng chứng một người dùng screen reader đã thao tác thành công trên thiết bị thật.

### 15.1. Mẫu biên bản một ca

```text
Case: A11Y-15
App/build: [version/build thực tế; Debug hay Release]
Nền tảng: Android / iOS; OS/API version
Thiết bị: [model hoặc profile Simulator]
Phương thức nhập: bàn phím ngoài / TalkBack / VoiceOver / Switch Control
Thiết lập hỗ trợ: [font scale, Full Keyboard Access, v.v.]
Nguồn dữ liệu: database local / fixture đã xác định
Steps:
  1. Focus vào nút "Xóa CV-103".
  2. Mở dialog xác nhận.
  3. Duyệt các lựa chọn, chọn Hủy.
  4. Tiếp tục thao tác trên màn hình trước.
Expected: focus trong dialog; sau Hủy trở lại ngữ cảnh trước.
Actual: [kết quả thật]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [ảnh/video/log đã xóa dữ liệu cá nhân]
```

Không ghi mật khẩu, token, nội dung công việc cá nhân, ảnh riêng tư hoặc thông tin định danh nhạy cảm vào bằng chứng. Nếu mời người dùng công cụ trợ năng tham gia test, cần sự đồng ý, giới hạn thu thập và bảo vệ dữ liệu phù hợp.

## 16. Xử lý lỗi và các bẫy thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng chỉnh |
|---|---|---|
| Dùng Tab nhưng không biết đang chọn gì | Focus indicator bị ẩn hoặc contrast quá yếu | Giữ indicator rõ, test theme/kích thước |
| Nút chỉ được đọc là “Button” | Icon-only không có label | Thêm label mô tả hành động và đối tượng |
| Screen reader đọc tên hai lần | Gắn label trùng Text trên container và phần tử con | Xem semantics/accessibility tree, bỏ mô tả thừa |
| Vuốt để xóa nhưng dùng bàn phím không xóa được | Chỉ có gesture thao tác | Thêm nút/menu hoặc action trợ năng phù hợp |
| Chạy shortcut khi đang nhập chữ | Bắt phím không xét modifier/focus | Chỉ định tổ hợp và điều kiện, không chặn text |
| Tab bị kẹt trong một card | Chặn phím mặc định hoặc custom focus tạo vòng lặp | Bỏ custom handling không cần; test traversal |
| Focus nhảy sang hàng khác khi lọc | Key bằng index, item bị tái sử dụng | ID ổn định, giữ anchor/selected item |
| TalkBack không đọc lỗi form | Lỗi chỉ biểu thị bằng màu | Viết lỗi text có nghĩa và cơ chế tiếp cận |
| Sau modal focus vào nền phía sau | Dialog không quản lý traversal đúng hoặc node bị ẩn sai | Dùng dialog hệ thống/framework, test focus restore |
| Lưu thành công bị đọc liên tục | Live region/announcement bị phát theo mỗi lần render | Chỉ phát khi trạng thái nghiệp vụ thay đổi |
| Bàn phím che nút Lưu | Không xử lý insets/scroll hoặc hardcode chiều cao | Form cuộn, IME/safe area đúng owner |
| `requestFocus()` đã gọi nhưng VoiceOver không đổi | Nhầm input focus với accessibility focus | Test với VoiceOver, dùng cấu trúc/semantics API đúng |
| Switch Control bỏ qua vùng tự vẽ | View thiếu semantics/action hoặc không focusable | Dùng control chuẩn hoặc thêm action thích hợp |
| Focus quay về màn hình cũ sau login | Navigation/back stack và lifecycle sai owner | Khôi phục route an toàn, focus theo màn hình mới |
| App offline bị screen reader đọc “Đã đồng bộ” | Trạng thái UI không phản ánh repository | Tách saved-local và synced-server |
| UI test xanh nhưng người dùng bàn phím vẫn kẹt | Test chỉ kiểm tra text/identifier | Thêm phím thật và test với công cụ trợ năng |

## 17. Quy trình triển khai cho một dự án đang chạy

**Bước 1 — Xác định người dùng và nền tảng hỗ trợ.** App dùng trên điện thoại cảm ứng, tablet với bàn phím, Chromebook, iPad, kiosk hay thiết bị có D-pad? Xác định phạm vi thực tế và các tác vụ **bắt buộc**.

**Bước 2 — Kiểm kê màn hình và hành động.** Danh sách công việc, tìm kiếm, mở chi tiết, tạo/sửa, Lưu, Retry, permission, dialog và Back. Xác định hành động hiện chỉ có swipe/drag hoặc icon không nhãn.

**Bước 3 — Vẽ thứ tự đọc và focus.** Từ heading đến từng cụm, từ dữ liệu tới hành động. Chọn một thứ tự mặc định dễ hiểu trước khi sửa bằng API focus tùy biến.

**Bước 4 — Chuẩn hóa controls và semantics.** Thay custom clickable không cần thiết bằng Button/Checkbox/TextField tương ứng; thêm label, role/state, heading, hint khi cần.

**Bước 5 — Thêm keyboard behavior đúng ngữ cảnh.** Xác định Tab/Shift+Tab, IME Next/Done, D-pad và shortcut phụ nếu có. Không chiếm các phím hệ thống hoặc cản nhập text.

**Bước 6 — Quản lý trạng thái và vòng đời.** Lưu nháp theo yêu cầu, dùng ID ổn định trong list, không điều hướng/lưu trong mỗi lần render. Sau modal/permission/login, khôi phục ngữ cảnh và focus hợp lý.

**Bước 7 — Kiểm tra trên thiết bị.** Thử TalkBack/VoiceOver, một bàn phím ngoài và phương thức khác phù hợp. Dùng Accessibility Inspector/Scanner để tìm gợi ý, nhưng không thay manual traversal.

**Bước 8 — Hoàn thiện lỗi và hồi quy.** Test empty/error/loading/offline, chữ lớn, nút disabled, scroll, quyền từ chối, deep link và process recreation.

**Bước 9 — Ghi bằng chứng có phạm vi.** Với từng ca, ghi thiết bị, version, input mode, trạng thái hệ thống, expected/actual; những điều chưa được kiểm chứng phải được công bố.

## 18. Bài thực hành: hoàn thiện điều hướng bàn phím và screen reader

### Đề bài

Ứng dụng “Nhật ký công việc” hiện có danh sách ba công việc `CV-101`, `CV-102`, `CV-103`. Form tạo/sửa có **Tên công việc** (bắt buộc 1–80 ký tự), **Ghi chú** (tùy chọn) và nút **Lưu**. Màn hình có một nút icon-only “Tạo”, thao tác vuốt “Hoàn thành” và dialog “Xóa công việc?”. Khi offline, ứng dụng có thể lưu dữ liệu trên thiết bị, còn đồng bộ backend sẽ được thực hiện sau nếu tính năng có sẵn.

Thiết bị kiểm thử:

- Một Android emulator hoặc máy Android có Compose/Views theo triển khai; nếu có bàn phím vật lý và TalkBack, sử dụng đúng phương thức đó.
- Một iOS Simulator hoặc iPhone/iPad chạy SwiftUI/UIKit nếu triển khai iOS; nếu có iPad kèm bàn phím ngoài/VoiceOver, kiểm tra phím tắt và thứ tự focus tương ứng.
- Không tự giả định đã có camera, Switch Control hoặc Voice Control ở mọi thiết bị: đánh dấu ca không thể thực thi theo lý do thật.

**Nhiệm vụ:**

1. Vẽ lộ trình duyệt từ tiêu đề danh sách đến nút tạo mới; đánh dấu focus của phím Tab và thứ tự screen reader. Chỉ ra những phần khác biệt khi màn hình chuyển thành hai cột.
2. Gắn nhãn có nghĩa cho icon-only “Tạo” và hai thao tác “Mở”/“Hoàn thành” ở từng hàng, bảo đảm người dùng biết đang thao tác với ID/tiêu đề nào.
3. Xây form có nhãn, validation, lỗi text, trạng thái đang lưu và khả năng cuộn khi bàn phím mở. Mô tả sự khác nhau giữa IME Next và Tab vật lý.
4. Nếu chọn Compose, dùng `FocusRequester` có chủ đích và `heading()`/semantics; nếu chọn SwiftUI, dùng `@FocusState` và accessibility modifiers phù hợp.
5. Bổ sung đường thay thế cho thao tác vuốt hoàn thành, có thể là nút/menu hiện rõ hoặc action trợ năng; không bắt người dùng ghi nhớ gesture.
6. Thiết kế dialog Xóa có focus/traversal hợp lý; sau Hủy quay lại ngữ cảnh, sau Xóa focus tới item hợp lệ và báo kết quả.
7. Đảm bảo các phương thức nhập **gọi cùng use case Lưu**, không bỏ qua validation hoặc tạo thao tác trùng; khi offline, trạng thái được đọc là “Đã lưu trên thiết bị”/“Chờ đồng bộ”.
8. Kiểm tra tối thiểu `A11Y-01`, `A11Y-02`, `A11Y-03`, `A11Y-08`, `A11Y-09`, `A11Y-12`, `A11Y-15`, `A11Y-18` và `A11Y-20` **trong phạm vi nền tảng/tính năng có thể thử**. Đánh dấu `N/A` hoặc `BLOCKED` cho ca không phù hợp/chưa có thiết bị, không tự ghi PASS.
9. Nộp bảng biên bản có app build, OS, phương thức nhập, expected/actual, lỗi phát hiện và ít nhất một đề xuất cải thiện sau khi quan sát thực tế.

### Bảng tự đối chiếu

| Hạng mục | Kết quả thiết kế nên có | Chưa đạt nếu |
|---|---|---|
| Danh sách | ID ổn định, từng action có tên/ngữ cảnh | Focus nhầm hàng khi sort/filter |
| Form | Nhãn, lỗi rõ, Next/Done hợp lý, lưu không trùng | Lỗi chỉ đỏ, nút Lưu bị bàn phím che |
| Keyboard | Tab/Shift+Tab và shortcut bổ sung không cản thao tác chuẩn | Phải chạm mới tới được nút thiết yếu |
| Screen reader | Tên, role, trạng thái, heading và thứ tự đọc phù hợp | Icon chỉ được đọc là “button” |
| Dialog | Có modal focus và đường trở về | Focus đi xuyên nội dung che hoặc mất hoàn toàn |
| Offline | Lưu local đúng và báo đúng trạng thái | Báo đã đồng bộ khi chưa có backend ACK |
| Quyền truy cập | Permission hỏi đúng sự kiện, có fallback | Mất nháp khi từ chối hoặc hỏi lại vô hạn |
| Bằng chứng | Thiết bị/phương thức/actual có ghi thật | Chỉ screenshot tĩnh rồi đánh dấu mọi ca PASS |

### Checklist tự đánh giá

- [ ] Phân biệt keyboard focus, accessibility focus và con trỏ nhập liệu.
- [ ] Có lộ trình keyboard cho mọi hành động thiết yếu trong phạm vi nền tảng hỗ trợ.
- [ ] Không chiếm Tab/Shift+Tab/mũi tên không cần thiết; có focus indicator nhìn thấy.
- [ ] Control có nhãn, vai trò, trạng thái; heading và lỗi form đọc được bằng screen reader.
- [ ] Hành động swipe-only có cách thay thế; Switch Access/Voice Control được thử nếu thuộc phạm vi.
- [ ] Dialog, Back, login và permission không để focus ở phần tử đã biến mất.
- [ ] Form không mất nháp do xoay máy/chuyển nền trái yêu cầu; lỗi lưu có thể sửa.
- [ ] Lưu offline khác với đồng bộ; mọi phương thức nhập dùng cùng use case.
- [ ] Có kết quả kiểm thử trên thiết bị và công cụ trợ năng thật hoặc ghi rõ `BLOCKED`.
- [ ] Báo cáo không chứa dữ liệu cá nhân, thông tin đăng nhập hay ảnh nhạy cảm.

### Câu hỏi tự kiểm tra

1. Vì sao `FocusRequester.requestFocus()` trong Compose hoặc `@FocusState` trong SwiftUI không tự chứng minh TalkBack/VoiceOver đã chuyển accessibility focus?
2. Một icon-only button cần những thông tin gì để người dùng VoiceOver/TalkBack hiểu nó?
3. Vì sao `KeyboardOptions(imeAction = ImeAction.Next)` không đủ để tuyên bố Tab vật lý đã hoạt động?
4. Khi danh sách sắp xếp lại, tại sao dùng index làm identity có thể khiến focus vào sai công việc?
5. Người dùng chỉ dùng Switch Control có thể đánh dấu một công việc hoàn thành nếu app chỉ cung cấp swipe action không?
6. Sau khi một dialog xác nhận Xóa đóng lại, focus nên đi đâu nếu người dùng Hủy? Nếu họ Xóa thì sao?
7. Khi ứng dụng báo lưu thành công bằng live region liên tục, người dùng screen reader có thể gặp vấn đề gì?
8. Vì sao một UI test tìm được `accessibilityIdentifier` không đủ chứng minh label/hint đã được người dùng nghe hiểu?
9. Nếu bàn phím ngoài ngắt kết nối giữa phiên chỉnh sửa, app có phải tiếp tục dùng được bằng touch và trợ năng không?
10. Khi lưu công việc offline, vì sao screen reader phải đọc “Đã lưu trên thiết bị” thay vì “Đã đồng bộ”?

**Kết luận:** hỗ trợ điều hướng bằng bàn phím và công cụ trợ năng là **thiết kế luồng thao tác có cấu trúc**, không chỉ thêm vài `contentDescription` hoặc phím tắt. Hãy bắt đầu từ nhiệm vụ người dùng, ưu tiên controls chuẩn, giữ tên–vai trò–trạng thái và thứ tự focus có nghĩa, không chặn phím hệ thống, bảo toàn ngữ cảnh sau modal/đăng nhập/permission, rồi kiểm chứng bằng bàn phím và screen reader thực tế. Một ứng dụng Android/iOS đáng tin cậy phải cho người dùng hoàn thành công việc dù họ không thể hoặc không muốn dùng cùng cách chạm như người thiết kế.
