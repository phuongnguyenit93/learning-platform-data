# Thiết kế danh sách, biểu mẫu và nội dung cuộn

Trong ứng dụng di động, phần lớn thời gian người dùng dành cho ba hoạt động: **tìm một mục trong danh sách, nhập hoặc chỉnh sửa dữ liệu bằng biểu mẫu, rồi cuộn để xem nội dung vượt quá một màn hình**. Khi chuyển sang giao diện khai báo (*declarative UI*), những hoạt động này không còn được điều khiển chủ yếu bằng cách tìm một `View` rồi sửa trực tiếp từng thuộc tính. Thay vào đó, ứng dụng mô tả **giao diện cần trông như thế nào ứng với trạng thái hiện tại**, còn framework cập nhật phần hiển thị khi trạng thái thay đổi.

Bài thuộc chương **Giao diện khai báo** trong mô-đun `MOBILE_APPLICATION_DEVELOPMENT`, bao quát thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Nội dung tập trung vào hai công nghệ UI gốc: **Jetpack Compose trên Android** và **SwiftUI trên iOS**. Chúng có nhiều nguyên tắc giống nhau nhưng khác API, vòng đời, khả năng cuộn và cách quản lý trạng thái; không nên chuyển một đoạn code từ nền tảng này sang nền tảng kia theo cách máy móc.

**Thông điệp trọng tâm:** danh sách, biểu mẫu và vùng cuộn cần được thiết kế như **ba cách trình bày của một nguồn dữ liệu có trạng thái và danh tính ổn định**. Giao diện phải dùng được khi chưa có dữ liệu, đang tải, gặp lỗi, mất mạng, xoay máy, bàn phím mở, chữ lớn hoặc người dùng đang nhập dở.

## 1. Mục tiêu và tình huống thực hành

Sau bài học, người học có thể:

1. Phân biệt `LazyColumn`, `LazyRow`, `Column.verticalScroll` trong Compose với `List`, `ScrollView`, `LazyVStack` và `Form` trong SwiftUI.
2. Thiết kế danh sách có **ID ổn định**, các trạng thái empty/loading/error/content, thao tác trên từng hàng và khả năng khôi phục vị trí cuộn.
3. Xây biểu mẫu có state rõ ràng, xác thực dữ liệu, hiển thị lỗi cạnh trường nhập, quản lý bàn phím/focus và chống gửi lặp.
4. Chọn một hoặc nhiều vùng cuộn hợp lý; tránh lồng các container cuộn cùng chiều gây lỗi layout hoặc thao tác khó dự đoán.
5. Đưa trạng thái lên owner phù hợp (**state hoisting**), tách thao tác lưu dữ liệu khỏi việc render và không đặt side effect vào mỗi lần recomposition.
6. Kiểm thử offline, quyền truy cập, vòng đời, accessibility và hiệu năng trên thiết bị Android/iOS thật.

### Bài toán: Nhật ký công việc

Ứng dụng hiển thị danh sách công việc của một nhóm hiện trường. Dữ liệu mẫu dùng xuyên suốt:

| ID | Tiêu đề | Hoàn thành | Trạng thái đồng bộ |
|---|---|---|---|
| `CV-101` | Gọi khách hàng | Chưa | Đã lưu trên thiết bị |
| `CV-102` | Gửi báo cáo | Rồi | Đã đồng bộ |
| `CV-103` | Kiểm tra thiết bị | Chưa | Chờ đồng bộ |

Người dùng có thể tìm kiếm, mở chi tiết, tạo hoặc sửa công việc, đánh dấu hoàn thành và cuộn qua hàng trăm mục. Danh sách và biểu mẫu phải hoạt động khi **offline**. Nếu có ảnh đính kèm hoặc quyền thông báo, những tính năng ấy là nhánh phụ và cần kiểm tra quyền hệ điều hành riêng, không nên làm tê liệt thao tác thêm công việc cơ bản.

Các ví dụ code bên dưới là những **đoạn minh họa có hợp đồng rõ ràng**. Để chạy trong dự án, cần import, cấu hình Compose/SwiftUI và repository/view model tương ứng. Tên API có thể khác theo phiên bản SDK/thư viện: khi tích hợp, luôn kiểm tra deployment target và phiên bản dependency thực tế.

## 2. Tư duy khai báo: trạng thái sinh ra giao diện

Trong mô hình mệnh lệnh, code có thể làm `textView.text = ...`, `adapter.notifyDataSetChanged()` hoặc tìm một view để ẩn/hiện sau từng sự kiện. Trong mô hình khai báo:

1. **State** mô tả các dữ kiện UI cần biết.
2. **Render** tạo cây UI từ state đó.
3. **Event** mô tả ý định người dùng, ví dụ bấm “Hoàn thành” hoặc “Lưu”.
4. **Owner** (thường ViewModel hoặc thành phần điều phối) xử lý event, cập nhật dữ liệu và phát state mới.
5. Framework cập nhật màn hình theo sự thay đổi.

```mermaid
flowchart LR
    USER["Người dùng: nhấn Lưu/chọn mục"] --> EVENT["UI event"]
    EVENT --> MODEL["ViewModel / Use case"]
    MODEL --> STORE["Repository / dữ liệu local"]
    STORE --> STATE["UI state mới"]
    STATE --> VIEW["Compose / SwiftUI render"]
    VIEW --> USER
```

**Điểm cần tránh:** gọi lưu database, request mạng hoặc xin runtime permission ngay bên trong hàm dựng giao diện chỉ vì “màn hình đã render”. Compose có thể recomposition nhiều lần; SwiftUI có thể tính lại `body` nhiều lần. Render **không phải tín hiệu một lần** để thực hiện nghiệp vụ.

### 2.1. Phân tầng state

| Loại state | Ví dụ | Owner hợp lý |
|---|---|---|
| **UI tạm thời** | Menu đang mở, ô nào đang focus, animation, vị trí cuộn | Composition/SwiftUI view, hoặc owner điều hướng tùy nhu cầu |
| **Bản nháp biểu mẫu** | Tiêu đề người dùng đang nhập, trường bị lỗi | View state/Screen ViewModel, có chính sách khôi phục |
| **Screen state** | Danh sách, bộ lọc, loading/error, selected ID | ViewModel/observable model |
| **Dữ liệu nghiệp vụ** | Nội dung công việc đã lưu, trạng thái pending sync | Repository/database có khả năng lưu bền vững |
| **Tác vụ cần tiếp tục sau khi đóng màn hình** | Đồng bộ các bản ghi đang chờ | Android WorkManager hoặc cơ chế nền phù hợp của iOS, kết hợp kho trạng thái bền vững |

`remember`, `rememberSaveable`, `@State` hay một ViewModel chỉ giữ dữ liệu trong bộ nhớ **không thay thế database**. Nếu người dùng đã nhấn “Lưu”, thông điệp thành công phải gắn với giao dịch local thực sự hoàn tất, không phải chỉ với việc thay đổi text trong view.

### 2.2. Trạng thái danh sách cần thể hiện rõ

| Trạng thái | Điều nên hiển thị | Điều cần tránh |
|---|---|---|
| **Loading lần đầu** | Progress indicator và mô tả dễ hiểu | Màn hình trắng không phản hồi hoặc spinner vô hạn không có cơ chế thoát |
| **Empty** | “Chưa có công việc”, CTA tạo mới | Để màn hình trống khiến người dùng tưởng app lỗi |
| **Content** | Danh sách ổn định, thao tác trên từng hàng, trạng thái sync | Lặp hàng hoặc thay đổi thứ tự bất ngờ |
| **Error không có cache** | Lỗi ngắn gọn, nút thử lại | Chỉ in stack trace hoặc tự gọi retry không giới hạn |
| **Error nhưng có dữ liệu cache** | Vẫn hiển thị dữ liệu local, báo chưa cập nhật/đồng bộ | Xóa danh sách đang có chỉ vì request mạng thất bại |
| **Saving** | Khóa thao tác gửi lặp, giữ nội dung nhập | Báo “Đã lưu” trước khi repository xác nhận |
| **Pending sync** | “Đã lưu trên thiết bị”, dấu hiệu chờ đồng bộ | Gắn nhãn “Đã đồng bộ” khi offline |

Với app offline-first, **“không có mạng” không nhất thiết là lỗi màn hình**: dữ liệu đã có trong local database vẫn dùng được. Tách trạng thái đọc dữ liệu local khỏi trạng thái fetch/sync để người dùng biết chính xác điều gì đã xảy ra.

## 3. Thiết kế danh sách: từ dữ liệu đến từng hàng

### 3.1. Danh tính ổn định là yêu cầu số một

Framework khai báo cần biết một hàng trước và sau khi dữ liệu thay đổi có còn là **cùng thực thể** hay không. Dùng ID nghiệp vụ bền vững như `CV-101`, không dùng vị trí của hàng hoặc một `UUID` tạo mới mỗi lần render.

Ví dụ người dùng đánh dấu `CV-102` hoàn thành, bộ lọc đưa mục này ra khỏi danh sách. Nếu key bằng **index**, các hàng dưới nó đổi vị trí và có thể mang nhầm state của hàng trước (focus, menu đang mở, trạng thái ảnh). Với key bằng ID, framework gắn state với đúng thực thể.

**Quy tắc ID:**

- Mỗi ID là duy nhất trong danh sách cùng cấp.
- ID không đổi chỉ vì mục di chuyển, được lọc hoặc cập nhật tiêu đề.
- Khi tạo offline, có ID local ổn định từ đầu; nếu server cấp ID khác sau sync thì cần có chiến lược ánh xạ để không làm mất danh tính hiển thị.
- Nếu dữ liệu có revision/version, có thể gắn revision vào **cache key của thumbnail**; không tự động thay identity của toàn bộ hàng chỉ vì ảnh đổi.

### 3.2. Chọn bố cục theo mật độ dữ liệu

| Cấu trúc UI | Khi nên dùng | Khi không nên dùng |
|---|---|---|
| **Danh sách dọc lazy** | Hàng chục đến hàng nghìn mục, độ dài thay đổi | Danh sách quá nhỏ chỉ 1–3 trường tĩnh; vẫn dùng được nhưng phức tạp hơn cần thiết |
| **Danh sách ngang lazy** | Bộ lọc, carousel thẻ có ngữ cảnh | Nơi thông tin cần đọc tuần tự dài, gây khó tiếp cận |
| **Form cuộn** | Nhiều trường có nhóm ý nghĩa, cần bàn phím | Vùng cuộn lồng nhau không giới hạn chiều cao |
| **Trang chi tiết cuộn đơn** | Nội dung có nhiều khối văn bản, ảnh, trạng thái | Tái tạo hàng trăm composable đắt đỏ ngay từ đầu |
| **Danh sách có header/footer trong cùng một vùng cuộn** | Thanh tóm tắt, bộ lọc, “Tải thêm”, giải thích kết quả | Bọc cả list trong một scroll dọc khác không có ràng buộc |

Giữ **thao tác chính** dễ tìm; nếu nút “Lưu”/“Tạo” được ghim ở đáy, phải tính safe area, bàn phím và khả năng hiển thị khi chữ lớn. Tránh đặt hành động không thể phục hồi sau thao tác vuốt mà không có xác nhận hoặc hoàn tác thích hợp.

## 4. Jetpack Compose: danh sách bằng `LazyColumn`

Trên Android, `LazyColumn` chỉ compose/đo các item cần thiết cho vùng hiển thị và một phạm vi liên quan, thích hợp cho danh sách dài. `Column(...verticalScroll(...))` thường tạo toàn bộ các child trong composition nên phù hợp hơn với trang có lượng nội dung nhỏ và biết trước.

### 4.1. Model riêng cho danh sách

```kotlin
data class TaskItemUi(
    val id: String,
    val title: String,
    val completed: Boolean,
    val pendingSync: Boolean
)

data class TaskListUiState(
    val items: List<TaskItemUi> = emptyList(),
    val isLoading: Boolean = false,
    val errorMessage: String? = null
)
```

Model UI không bắt buộc trùng entity database. Ví dụ `pendingSync` chỉ là giá trị cho UI; repository phải quản lý trạng thái thật. Trong hệ thống phức tạp hơn, nên dùng kiểu enum/sealed type thay cho nhiều Boolean có khả năng mâu thuẫn.

### 4.2. Danh sách có key và callback sự kiện

```kotlin
@Composable
fun TaskList(
    tasks: List<TaskItemUi>,
    onToggle: (id: String, completed: Boolean) -> Unit,
    onOpen: (id: String) -> Unit,
    modifier: Modifier = Modifier
) {
    val listState = rememberLazyListState()

    LazyColumn(
        modifier = modifier.fillMaxSize(),
        state = listState,
        contentPadding = PaddingValues(
            horizontal = 16.dp,
            vertical = 12.dp
        ),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        items(
            items = tasks,
            key = { task -> task.id }
        ) { task ->
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Checkbox(
                    checked = task.completed,
                    onCheckedChange = { checked ->
                        onToggle(task.id, checked)
                    }
                )

                Column(modifier = Modifier.weight(1f)) {
                    Text(text = task.title)
                    if (task.pendingSync) {
                        Text(
                            text = "Đã lưu trên thiết bị · Chờ đồng bộ",
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                }

                TextButton(onClick = { onOpen(task.id) }) {
                    Text("Mở")
                }
            }
        }
    }
}
```

Để dùng code, cần import `@Composable`, `LazyColumn`, extension `items`, `rememberLazyListState`, Material components và các modifier/đơn vị Compose liên quan. Phần trên **không tự ghi database**: `onToggle`/`onOpen` là callback do caller cung cấp. Khi checkbox được chạm, UI báo ý định; owner cập nhật repository và phát danh sách mới.

**Vì sao tốt hơn thao tác trực tiếp lên hàng?** Khi dữ liệu bị thay thế bởi kết quả query, người dùng lọc hoặc app hồi phục sau offline, UI dựa trên state mới chứ không giữ một checkbox “đã tick trong view” nhưng model chưa lưu.

### 4.3. Empty/loading/error với cùng một nguồn state

```kotlin
@Composable
fun TaskListContent(
    state: TaskListUiState,
    onRetry: () -> Unit,
    onToggle: (String, Boolean) -> Unit,
    onOpen: (String) -> Unit
) {
    when {
        state.isLoading && state.items.isEmpty() -> {
            Box(
                modifier = Modifier.fillMaxSize(),
                contentAlignment = Alignment.Center
            ) {
                CircularProgressIndicator()
            }
        }

        state.items.isEmpty() && state.errorMessage != null -> {
            Column(modifier = Modifier.padding(16.dp)) {
                Text("Không tải được danh sách")
                Button(onClick = onRetry) { Text("Thử lại") }
            }
        }

        state.items.isEmpty() -> {
            Box(
                modifier = Modifier.fillMaxSize(),
                contentAlignment = Alignment.Center
            ) {
                Text("Chưa có công việc")
            }
        }

        else -> {
            Column {
                if (state.errorMessage != null) {
                    Text(
                        "Đang xem dữ liệu trên thiết bị; chưa cập nhật được",
                        modifier = Modifier.padding(8.dp)
                    )
                }
                TaskList(
                    tasks = state.items,
                    onToggle = onToggle,
                    onOpen = onOpen,
                    modifier = Modifier.weight(1f)
                )
            }
        }
    }
}
```

Đây là cách render **thể hiện trạng thái thật**: khi fetch lỗi nhưng còn dữ liệu, không giấu danh sách. Với ứng dụng thực, bổ sung nội dung lỗi hữu ích, accessibility labels, UI test và chính sách retry có giới hạn. Đừng phát request mới mỗi lần nhánh `error` được render; để `onRetry` thuộc một hành động rõ ràng.

### 4.4. Danh sách thay đổi và vị trí cuộn

`rememberLazyListState()` giúp quản lý scroll state trong vùng Compose thích hợp. Khi màn hình được tạo lại, cơ chế save/restore phụ thuộc owner và kiểu navigation; không giả định mọi tình huống process death luôn tự giữ chính xác vị trí nếu không kiểm thử. Với danh sách thường xuyên thêm/xóa/lọc mục, lưu một **ID anchor** của mục người dùng đang đọc có thể ổn định hơn chỉ lưu index.

Nếu cần cuộn đến một mục sau sự kiện một lần, gọi `listState.animateScrollToItem(index)` trong coroutine do một event/effect được quản lý, **không gọi trực tiếp tại mỗi lần recomposition**. Trước khi cuộn, kiểm tra index còn hợp lệ và tránh việc một cập nhật dữ liệu khiến app tự kéo màn hình khi người dùng đang đọc.

## 5. Jetpack Compose: biểu mẫu với state, validation và bàn phím

Một biểu mẫu tạo công việc tối thiểu cần:

- Trường tiêu đề bắt buộc, giới hạn ký tự theo nghiệp vụ.
- Nút Lưu có trạng thái đang xử lý để tránh chạm lặp.
- Lỗi ở vị trí người dùng hiểu được; không chỉ một snackbar biến mất quá nhanh.
- Khả năng cuộn khi bàn phím chiếm diện tích, và tương tác bằng keyboard action.
- Bảo toàn bản nháp khi xoay màn hình; với nháp quan trọng còn phải có chiến lược lưu lâu hơn vòng đời UI.

### 5.1. Form mẫu Compose

```kotlin
@Composable
fun TaskEditor(
    taskId: String,
    initialTitle: String,
    isSaving: Boolean,
    onSave: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    var title by rememberSaveable(taskId) {
        mutableStateOf(initialTitle)
    }
    var submitted by rememberSaveable(taskId) {
        mutableStateOf(false)
    }

    val cleanTitle = title.trim()
    val valid = cleanTitle.isNotEmpty() && cleanTitle.length <= 80

    fun submit() {
        submitted = true
        if (valid && !isSaving) {
            onSave(cleanTitle)
        }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            label = { Text("Tên công việc") },
            singleLine = true,
            isError = submitted && !valid,
            supportingText = {
                if (submitted && !valid) {
                    Text("Nhập từ 1 đến 80 ký tự")
                }
            },
            keyboardOptions = KeyboardOptions(
                imeAction = ImeAction.Done
            ),
            keyboardActions = KeyboardActions(
                onDone = { submit() }
            ),
            modifier = Modifier.fillMaxWidth()
        )

        Button(
            onClick = { submit() },
            enabled = !isSaving
        ) {
            Text(if (isSaving) "Đang lưu..." else "Lưu công việc")
        }
    }
}
```

Đây là form minh họa có `taskId` để phân biệt danh tính biểu mẫu. Phải có cấu hình Compose Material, runtime-saveable, keyboard APIs và imports tương ứng. Nếu IDE báo không cho khai báo hàm cục bộ trong hoàn cảnh composable hoặc muốn dễ test hơn, có thể trích `submit` thành callback/lambda hoặc chuyển validation vào ViewModel/use case; về bản chất, đây là **xử lý event**, không phải side effect của render.

**Ranh giới cần nắm:**

1. `rememberSaveable(taskId)` giữ state UI nhỏ qua các lần tái tạo được framework hỗ trợ, **không đảm bảo giữ bản nháp qua mọi trường hợp process chết hoặc dữ liệu rất lớn**. Với form quan trọng, lưu nháp vào repository và khôi phục có kiểm soát.
2. `initialTitle` chỉ nên được đưa vào sau khi dữ liệu cho đúng `taskId` đã sẵn sàng; nếu bất đồng bộ nạp lại cùng ID, không tự ghi đè nội dung người dùng đang nhập.
3. Khi đổi sang một công việc khác, owner/navigation phải cung cấp key đúng, không tái sử dụng nháp cũ chỉ vì hai mục có cùng tên.
4. Validation UI cho trải nghiệm nhanh; validation nghiệp vụ vẫn phải ở use case/repository hoặc backend khi có server.
5. `isSaving` do owner phát ra, bắt đầu trước thao tác ghi và kết thúc theo kết quả; **không được chuyển về false chỉ vì composable vừa recomposition**.
6. Nếu lưu lỗi, giữ nội dung nhập và hiển thị lỗi; nếu lưu thành công, chỉ điều hướng/đóng form sau khi dữ liệu local được commit.

### 5.2. Focus và khả năng hiển thị trường nhập

Khi bàn phím mở, vùng hữu dụng giảm. Trên Android, kiểm tra chế độ window insets/IME của ứng dụng; `imePadding()` là một công cụ hỗ trợ nhưng hiệu quả tùy cấu trúc cửa sổ, edge-to-edge và các modifier xung quanh. Đặt form trong một container cuộn dọc hợp lý để trường gần cuối không bị che.

Có thể dùng `FocusRequester`, `LocalFocusManager` và các `KeyboardActions` để chuyển focus hoặc kết thúc nhập, nhưng **không tự mở bàn phím ở mỗi lần render**. Lệnh yêu cầu focus là side effect có chủ đích, ví dụ sau hành động “Thêm công việc” hoặc khi trường lỗi cần được đưa vào tầm nhìn.

Không làm nút Lưu nhỏ hoặc chỉ có biểu tượng không nhãn; kết hợp text, trạng thái disabled và thông báo kết quả để cả người dùng chạm lẫn người dùng TalkBack hiểu được.

## 6. SwiftUI: `List` với danh tính ổn định

SwiftUI sử dụng `List` để tạo danh sách theo phong cách hệ thống, hỗ trợ hiệu năng, thao tác tương tác và khả năng tiếp cận tùy phiên bản iOS. Nếu chỉ cần nội dung cuộn có các khối tùy biến, `ScrollView` kết hợp `LazyVStack` có thể thích hợp hơn, nhưng sẽ cần tự xử lý một số hành vi mà `List` cung cấp sẵn.

### 6.1. Model và danh sách SwiftUI

```swift
import SwiftUI

struct TaskRow: Identifiable, Equatable {
    let id: String
    let title: String
    let completed: Bool
    let pendingSync: Bool
}

struct TasksListView: View {
    let tasks: [TaskRow]
    let onToggle: (String, Bool) -> Void
    let onOpen: (String) -> Void

    var body: some View {
        List(tasks) { task in
            HStack(spacing: 12) {
                Button {
                    onToggle(task.id, !task.completed)
                } label: {
                    Image(
                        systemName: task.completed
                            ? "checkmark.circle.fill"
                            : "circle"
                    )
                    .accessibilityLabel(
                        task.completed
                            ? "Đánh dấu chưa hoàn thành"
                            : "Đánh dấu hoàn thành"
                    )
                }
                .buttonStyle(.borderless)

                VStack(alignment: .leading, spacing: 4) {
                    Text(task.title)
                    if task.pendingSync {
                        Text("Đã lưu trên thiết bị · Chờ đồng bộ")
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                    }
                }

                Spacer(minLength: 8)

                Button("Mở") {
                    onOpen(task.id)
                }
                .buttonStyle(.borderless)
            }
        }
        .navigationTitle("Nhật ký công việc")
    }
}
```

`TaskRow.id` phải đến từ repository hoặc dữ liệu mẫu được cố định, **không viết `var id: UUID { UUID() }`** vì ID sẽ đổi mỗi lần truy cập. Khi có nhiều button trong một hàng `List`, dùng button style và kiểm thử chạm thực tế để các thao tác không vô tình kích hoạt cùng lúc. Với danh sách có navigation, có thể thiết kế hàng bằng `NavigationLink` nếu đó là một hành động chính duy nhất.

**Một khác biệt về quản lý state:** SwiftUI cập nhật view khi state/observable model thay đổi, nhưng việc sửa một phần tử trong bản sao `let tasks` của view con không tự ghi dữ liệu. Callback đưa event đến owner; owner cập nhật repository và phát danh sách mới. Nếu dùng `@Observable`, `ObservableObject` hay `@StateObject`, chọn theo deployment target và cơ chế quan sát thực tế của dự án.

### 6.2. `List` hay `ScrollView + LazyVStack`?

| Tình huống | Ưu tiên xem xét | Lưu ý |
|---|---|---|
| Danh sách công việc theo hàng và section thông thường | `List` | Tận dụng cách bố trí và hành vi theo hệ thống |
| Nội dung dạng feed, card tùy biến và khoảng cách phức tạp | `ScrollView` + `LazyVStack` | Tự xử lý separator, selection, accessibility và một số hành vi hàng |
| Biểu mẫu nhiều trường/section | `Form` | Có hành vi bố cục hệ thống; kiểm tra khác biệt iOS/iPad |
| Trang chi tiết chỉ vài khối tĩnh | `ScrollView` + `VStack` | Không cần lazy cho một số ít phần tử |
| Danh sách lớn, cập nhật liên tục, ảnh nhiều | `List` hoặc lazy stack được đo trên thiết bị thật | ID ổn định, giới hạn công việc ảnh và thao tác nặng trong hàng |

“Lazy” không có nghĩa toàn bộ cấu trúc luôn chiếm đúng một số phần tử trong RAM. Framework có thể tạo và giữ các view quanh vùng nhìn thấy; đo hiệu năng thật và quản lý ảnh/loader riêng.

## 7. SwiftUI: `Form`, `@State`, validation và focus

`Form` nhóm các trường nhập theo dạng quen thuộc của iOS. `@State` thích hợp cho state cục bộ của một view có identity xác định. Nếu bản nháp phải tồn tại lâu hơn màn hình, hoặc người dùng có thể rời app giữa khi nhập, bổ sung observable model/repository lưu nháp theo nghiệp vụ.

```swift
import SwiftUI

struct TaskEditorView: View {
    let taskID: String
    let isSaving: Bool
    let onSave: (String) -> Void

    @State private var title: String
    @State private var attempted = false
    @FocusState private var titleFocused: Bool

    init(
        taskID: String,
        initialTitle: String,
        isSaving: Bool,
        onSave: @escaping (String) -> Void
    ) {
        self.taskID = taskID
        self.isSaving = isSaving
        self.onSave = onSave
        _title = State(initialValue: initialTitle)
    }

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
                    .focused($titleFocused)
                    .submitLabel(.done)
                    .accessibilityIdentifier("taskTitleField")

                if attempted && !valid {
                    Text("Nhập từ 1 đến 80 ký tự")
                        .foregroundStyle(.red)
                        .accessibilityIdentifier("titleError")
                }
            }

            Section {
                Button(isSaving ? "Đang lưu..." : "Lưu công việc") {
                    attempted = true
                    if valid && !isSaving {
                        onSave(cleanTitle)
                    } else if !valid {
                        titleFocused = true
                    }
                }
                .disabled(isSaving)
                .accessibilityIdentifier("saveTaskButton")
            }
        }
        .navigationTitle("Chỉnh sửa công việc")
    }
}
```

**Lưu ý về identity và dữ liệu khởi tạo:** `@State` trong init nhận giá trị ban đầu khi SwiftUI thiết lập state cho **identity của view**, không tự đặt lại mỗi lần truyền `initialTitle` mới vào cùng identity. Khi chuyển từ `CV-101` sang `CV-102`, màn hình điều hướng phải dùng identity phù hợp (chẳng hạn key theo `taskID`) hoặc owner phải quản lý bản nháp theo ID. Tránh cách “mỗi lần `body` chạy thì ghi lại title từ server”, vì người dùng đang gõ có thể bị mất nội dung.

`isSaving` là đầu vào từ owner và chỉ nên phản ánh giao dịch thực. Nút bị vô hiệu hóa khi đang ghi; nếu lỗi, hiển thị lỗi gần biểu mẫu và giữ lại nội dung. Nếu có ràng buộc server, UI validation vẫn không thay thế xác thực nghiệp vụ và kiểm tra quyền.

### 7.1. Bàn phím, điều hướng và Form dài

- Kiểm tra khả năng cuộn đến trường cuối khi bàn phím đang hiển thị, trên iPhone nhỏ và chế độ chữ lớn.
- Sử dụng `@FocusState` để di chuyển focus khi người dùng chọn trường lỗi; không lạm dụng focus tự động ở mọi lần cập nhật.
- `scrollDismissesKeyboard(...)` có thể điều khiển cách cuộn để ẩn bàn phím trong những phiên bản iOS hỗ trợ; chọn hành vi phù hợp với nhu cầu chỉnh sửa.
- Một nhãn placeholder không thay thế hoàn toàn chỉ dẫn hoặc thông báo lỗi: nếu placeholder biến mất khi nhập, người dùng cần còn nhận biết mục đích trường.
- Với biểu mẫu có nhiều bước, hãy phân nhóm bằng tiêu đề có nghĩa và giữ đường quay lại không làm mất bản nháp theo chính sách của app.

Nếu dùng `PhotosPicker` để chọn ảnh đính kèm, việc mở picker là **event người dùng**. Quyền ảnh/camera và thao tác chọn/hủy do iOS quản lý theo API tương ứng; không được dùng một flag hiển thị để bỏ qua kiểm tra quyền hoặc gửi tệp vào thư mục tạm có thể mất dữ liệu trước khi lưu.

## 8. Cuộn nội dung: một chủ sở hữu scroll chính

### 8.1. Tránh lồng hai vùng cuộn dọc cùng chiều không có giới hạn

Trên Compose, một sai lầm điển hình:

```kotlin
// PHẢN VÍ DỤ: LazyColumn bên trong Column cuộn dọc không có chiều cao.
Column(modifier = Modifier.verticalScroll(rememberScrollState())) {
    Text("Danh sách công việc")
    LazyColumn {
        items(tasks) { task ->
            Text(task.title)
        }
    }
}
```

Cấu trúc này có thể gây **ràng buộc chiều cao vô hạn** cho lazy list, gây lỗi layout hoặc trải nghiệm scroll khó dự đoán. Khi cần tiêu đề, danh sách và cuối trang cuộn cùng nhau, dùng **một LazyColumn** làm owner của scroll:

```kotlin
LazyColumn(
    contentPadding = PaddingValues(16.dp),
    verticalArrangement = Arrangement.spacedBy(8.dp)
) {
    item(key = "header") {
        Text("Danh sách công việc")
    }

    items(
        items = tasks,
        key = { task -> task.id }
    ) { task ->
        Text(task.title)
    }

    item(key = "footer") {
        Text("Hết danh sách")
    }
}
```

Nếu UI có thanh tìm kiếm hoặc nút cố định ở ngoài danh sách, có thể đặt chúng trong một `Column` **không tự cuộn**, rồi cho `LazyColumn(modifier = Modifier.weight(1f))` chiếm phần không gian còn lại. Các vùng cuộn lồng khác chiều, ví dụ danh sách thẻ ngang trong một feed dọc, có thể hợp lệ nhưng cần kiểm thử gesture và TalkBack.

### 8.2. SwiftUI: chọn `List` hoặc một `ScrollView` dọc

Một trang tin có header, các card và footer:

```swift
struct TasksFeedView: View {
    let tasks: [TaskRow]

    var body: some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 12) {
                Text("Công việc gần đây")
                    .font(.title2)

                ForEach(tasks) { task in
                    Text(task.title)
                        .padding()
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .background(.quaternary)
                }

                Text("Hết danh sách")
                    .font(.footnote)
            }
            .padding()
        }
    }
}
```

Đừng bọc một `List` cuộn toàn trang bên trong `ScrollView` dọc khác chỉ để thêm header: cân nhắc đưa header thành section/header của `List`, hoặc dùng một `ScrollView + LazyVStack` thống nhất. Khi cần hai vùng cuộn có chủ đích, mỗi vùng phải có kích thước/điều khiển gesture rõ, đặc biệt trên iPad và với VoiceOver.

### 8.3. Vị trí cuộn, lọc và điều hướng trở lại

Một người đang xem mục thứ 70, mở chi tiết rồi quay về, thường mong danh sách còn gần vị trí cũ. Trên Compose, quản lý `LazyListState` theo đúng owner navigation; trên SwiftUI có thể dùng `ScrollViewReader` hoặc API quản lý scroll tương ứng phiên bản iOS. Cần xác định:

- Khôi phục theo **item ID** hay index? Nếu bộ lọc/độ ưu tiên thay đổi, index cũ có thể trỏ sang công việc khác.
- Khi người dùng nhập từ khóa mới, nên tự về đầu danh sách hay giữ anchor? Thông báo hành vi một cách nhất quán.
- Nếu deep link mở một công việc, không tự cuộn danh sách lên đầu khi người dùng quay về.
- Không dùng một effect chạy sau mỗi render để gọi `scrollTo`; chỉ thực hiện khi có **event khôi phục/điều hướng** và danh sách đã sẵn sàng.

Với tìm kiếm, sử dụng debounce phù hợp ở tầng owner để tránh gửi request cho từng ký tự; các truy vấn cũ cần có cách hủy hoặc loại kết quả đến muộn để không ghi đè kết quả truy vấn mới. Nếu đang offline, tìm kiếm trên local database có thể trả kết quả ngay mà không cần backend.

## 9. Nội dung lớn: phân trang, hình ảnh và hiệu năng

“Lazy” giúp tránh dựng toàn bộ UI trong một lần, nhưng **không tự giải quyết** việc đọc 100.000 bản ghi vào RAM, decode ảnh gốc, gọi network ở mỗi row hoặc tạo state trùng lặp.

### 9.1. Phân trang phải gắn với trạng thái dữ liệu

Nếu repository có nhiều nghìn công việc:

1. Đọc theo trang/đoạn qua repository hoặc query local có giới hạn.
2. Phân biệt `initial loading` với `append loading`; khi tải thêm lỗi, giữ các hàng đã có.
3. Dùng ID bền vững cho từng hàng; không tự động thay key bằng chỉ số trang.
4. Khi người dùng kéo đến gần cuối, phát sự kiện tải thêm **có kiểm soát**, không tạo request lặp theo mỗi lần composable render.
5. Nếu hỗ trợ pull-to-refresh, giữ trạng thái offline/dữ liệu cache và thể hiện kết quả cập nhật minh bạch.

Trên Android, có thể xem xét thư viện Paging kết hợp Compose; trên iOS có thể dùng pagination trong observable model và `List`/lazy stack. API và phiên bản cụ thể tùy thư viện/dự án; điều quan trọng là **source of truth và contract retry**.

### 9.2. Ảnh và bộ nhớ

Một ảnh JPEG nén nhỏ trên đĩa có thể giải mã thành bitmap lớn trong RAM. Dùng thumbnail đúng kích thước vùng hiển thị; cache có giới hạn; hủy tải trước khi hàng không còn cần; tránh mỗi hàng tạo một client mạng riêng. Với offline-first, phân biệt **tệp ảnh nguồn cần giữ** và **thumbnail có thể tạo lại**.

Trong Compose, có thể dùng một thư viện image loading phù hợp dự án hoặc pipeline nội bộ; trong SwiftUI, `AsyncImage` thuận tiện cho trường hợp đơn giản nhưng **không nên giả định bản thân nó đảm bảo cache offline, phân trang hoặc quản lý ảnh phức tạp**. Khi cần dùng ảnh đã lưu local và chính sách cache rõ, xây image provider có owner và test.

### 9.3. Tránh recomposition/update quá tốn kém

| Lỗi thường gặp | Dấu hiệu | Hướng chỉnh |
|---|---|---|
| Tạo ID ngẫu nhiên cho hàng mỗi lần render | Hàng mất focus/animation, nháy khi cập nhật | Dùng ID nghiệp vụ cố định |
| Sort/filter toàn bộ danh sách bằng phép toán nặng trong UI mỗi lần render | Gõ một ký tự làm khựng màn hình | Tính ở repository/ViewModel, memoize khi có căn cứ và đo |
| Gọi fetch trong `body`/composable trực tiếp | Cập nhật làm request lặp vô hạn | Chuyển sang lifecycle-aware effect/ViewModel hoặc event chủ đích |
| Nạp ảnh gốc cho thumbnail | Cuộn giật, RAM tăng | Downsample, cache/limit prefetch |
| Đặt tất cả form + danh sách dài trong một scroll eager | Khởi tạo chậm, khung hình tụt | Dùng lazy container hoặc chia cấu trúc |
| Lồng scroll dọc không kiểm soát | Scroll xung đột, lỗi constraint | Chọn một owner scroll chính |
| Gửi bản sao toàn bộ dữ liệu vào mỗi row | Cập nhật lan rộng và khó debug | Row nhận dữ liệu tối thiểu, callback theo ID |
| Lưu trạng thái checkbox chỉ trong view | Mở lại dữ liệu sai | Repository phát source of truth mới |

Đo hiệu năng trên **thiết bị thật**: Android Studio Profiler/Compose tooling và Xcode Instruments phù hợp. Emulator/Simulator hữu ích để lặp test nhưng không đại diện đầy đủ cho pin, GPU, cảm ứng và giới hạn bộ nhớ của thiết bị cuối.

## 10. Accessibility, bàn phím và nội dung thích ứng

Danh sách/biểu mẫu cần vận hành được khi người dùng bật chữ lớn, TalkBack/VoiceOver, bàn phím ngoài, chế độ giảm chuyển động hoặc chỉ có một tay để thao tác.

| Tình huống | Điều phải kiểm tra | Gợi ý giải quyết |
|---|---|---|
| **Chữ lớn** | Tiêu đề hàng dài có làm che nút không? | Cho phép text xuống dòng, tránh chiều cao cứng quá nhỏ |
| **Bàn phím mở** | Trường cuối/nút Lưu có bị che không? | Cuộn đến trường cần thiết, xử lý IME/safe area |
| **Screen reader** | Đọc được tên công việc, trạng thái, hành động? | Semantics/accessibility label rõ nghĩa |
| **Checkbox/switch** | Screen reader có biết checked/unchecked và kết quả? | Dùng control hệ thống, trạng thái từ source of truth |
| **Trạng thái đồng bộ** | Người dùng phân biệt local/synced/offline không? | Dùng chữ + biểu tượng/phản hồi, không chỉ màu |
| **Empty/error** | Có lời giải thích và hành động tiếp theo? | Text có nghĩa, Retry/New Task rõ ràng |
| **Vùng chạm** | Nút “Mở”, “Hoàn thành”, “Lưu” dễ thao tác? | Dùng kích thước khuyến nghị theo nền tảng và thử trên máy thật |
| **Thao tác vuốt** | Có cách thay thế cho người không thể vuốt không? | Cung cấp menu/nút tương đương |

Không giả định design giống hệt trên Android và iOS mới là nhất quán. **Ngữ nghĩa nghiệp vụ** phải thống nhất (ví dụ “Đã lưu” khác “Đã đồng bộ”), trong khi widget, điều hướng, cuộn và keyboard behavior có thể theo convention từng hệ điều hành.

## 11. Quyền, offline và vòng đời trong UI khai báo

### 11.1. Quyền truy cập không phát sinh từ việc widget hiển thị

Một nút “Đính kèm ảnh” không cấp quyền camera/thư viện. Sự kiện chọn ảnh cần gọi API phù hợp của Android/iOS và xử lý người dùng hủy hoặc từ chối. Nếu mở photo picker không cần quyền đọc toàn thư viện theo API đang dùng, đừng xin thêm quyền rộng không cần thiết. Nếu feature thực sự cần camera, hãy xử lý runtime permission/usage description tương ứng.

**Gắn permission request với hành động có ngữ cảnh**, không xin quyền ở mọi lần màn hình recomposition hoặc mỗi lần danh sách xuất hiện.

### 11.2. Vòng đời khi rời form

Trường nhập chỉ nằm trong state của composable/SwiftUI view có thể bị mất khi view rời composition, NavigationStack thay đổi hoặc process bị hệ thống kết thúc. Định nghĩa rõ:

- Nháp chưa lưu có cần hỏi xác nhận khi Back không?
- Có cơ chế auto-save draft không, và khi nào được báo đã ghi bền vững?
- Khi API lưu local vẫn đang chạy mà người dùng rời màn hình, ai sở hữu tác vụ và điều gì xảy ra nếu owner bị hủy?
- Sau khi thành công, danh sách đọc lại từ repository hay tự chèn một hàng có nguy cơ tạo trùng?

Trên Compose, `viewModelScope` thường phù hợp cho thao tác screen-level; `repeatOnLifecycle` phù hợp cho collector UI; WorkManager dành cho công việc Android cần độc lập UI khi phù hợp. Trên SwiftUI, chọn model/scope tác vụ có owner tương ứng và lưu trữ bền vững; `Task` gắn view không tự đảm bảo tiếp tục khi view biến mất.

### 11.3. Lưu offline và đồng bộ là hai bước

Luồng “Thêm công việc” nên có hợp đồng:

```text
Người dùng nhập và nhấn Lưu
  -> validate input
  -> ghi công việc + ID local vào database
  -> xác nhận: "Đã lưu trên thiết bị"
  -> đánh dấu pending sync (nếu có backend)
  -> khi kết nối và được hệ thống cho chạy: gửi đồng bộ
  -> khi server xác nhận: "Đã đồng bộ"
  -> nếu sync lỗi: giữ bản local và thông báo trạng thái
```

Không chuyển một lỗi mạng thành “không có công việc” nếu dữ liệu local vẫn còn. Không dùng animation cho hiệu ứng “đã lưu” làm bằng chứng giao dịch đã commit. Nếu có thay đổi schema hoặc tác vụ nền, test cả lần nâng cấp app và việc tạm ngừng giữa chừng.

## 12. Quy trình thiết kế và bàn giao cho nhóm

Để tránh “mỗi màn hình xử lý state theo một cách”, nhóm có thể đi theo trình tự:

1. **Liệt kê dữ liệu và hành động:** ID, tiêu đề, hoàn thành, trạng thái sync, filter, tạo/sửa.
2. **Vẽ trạng thái:** loading, empty, content, error, form draft, saving, saved, pending sync.
3. **Chọn owner:** UI transient, ViewModel/observable model, repository và work queue.
4. **Vẽ thông tin ưu tiên:** tiêu đề, checkbox, trạng thái sync, CTA, thứ tự tab/focus.
5. **Chọn container:** lazy list cho dữ liệu lớn, Form cho trường nhập, một vùng cuộn chính.
6. **Thiết kế sự kiện:** click row, toggle, search, save, retry, scroll-to-item; xử lý một lần ở owner.
7. **Thiết kế dữ liệu lỗi:** item bị xóa, task ID không tồn tại, dữ liệu đến muộn, ảnh lỗi, người dùng offline.
8. **Thêm kiểm thử:** row identity, nhập liệu, keyboard, accessibility, rotation/background, rollback khi sync lỗi.
9. **Đo thực tế:** kiểm tra memory và smoothness trên thiết bị đại diện, sửa điểm nghẽn thay vì tối ưu mù quáng.
10. **Bàn giao:** ghi version/build, thiết bị, dữ liệu mẫu, expected/actual, hạn chế chưa kiểm chứng.

### Quy tắc review pull request

| Câu hỏi | Bằng chứng nên thấy |
|---|---|
| Danh sách có key/ID ổn định không? | Test khi reorder/filter/delete |
| Tất cả state đều có màn hình tương ứng? | Screenshot hoặc UI test loading/empty/error/content |
| Form có validation và trạng thái saving? | Test bấm Lưu lặp và lỗi ghi |
| View có gây side effect tại mỗi render? | Event/owner rõ, không request trong `body` |
| Vùng cuộn và bàn phím có hoạt động trên màn hình nhỏ? | Test mở keyboard, Dynamic Type / font scale |
| Dữ liệu local có giữ qua đóng app? | Persistence test, offline test |
| Ảnh và danh sách dài có giới hạn tài nguyên? | Thiết kế cache/thumbnail, profiling |
| Accessibility có hành động thay thế cho swipe? | TalkBack/VoiceOver test |

## 13. Ma trận kiểm thử danh sách, biểu mẫu và cuộn

Đề xuất dùng một bản Android Compose và một bản SwiftUI (nếu cả hai đã được triển khai) với cùng dữ liệu mẫu. Trên các ca chỉ có một nền tảng, ghi rõ phạm vi; **không đánh dấu PASS cho iOS chỉ vì Android đã chạy đúng**, hoặc ngược lại.

| Mã | Thao tác / dữ kiện | Kỳ vọng | Nơi kiểm chứng |
|---|---|---|---|
| **DUI-01** | Mở app lần đầu, repository đang tải | Có loading rõ, không kích hoạt nhiều fetch từ render | UI test + log |
| **DUI-02** | Repository trả danh sách rỗng | Hiển thị “Chưa có công việc”, có đường tạo mới | Compose/SwiftUI |
| **DUI-03** | Có `CV-101`, `CV-102`, `CV-103` | Hiển thị đúng tiêu đề, checkbox, sync state | Compose/SwiftUI |
| **DUI-04** | Đánh dấu `CV-101` hoàn thành rồi lọc “Chưa xong” | Hàng biến mất khỏi bộ lọc, không mang nhầm state sang hàng khác | UI test |
| **DUI-05** | Đổi thứ tự 100 hàng hoặc chèn mục đầu danh sách | ID/key ổn định; hàng còn đúng trạng thái | UI test |
| **DUI-06** | Cuộn đến mục thứ 70, mở chi tiết rồi quay lại | Vị trí đọc được giữ theo chính sách, không tự nhảy lên đầu vô cớ | Emulator/Simulator và máy thật |
| **DUI-07** | Mở form, nhấn Lưu khi tiêu đề trống | Hiển thị lỗi rõ và đưa focus hợp lý | Compose/SwiftUI |
| **DUI-08** | Nhập tiêu đề 81 ký tự | Không lưu khi vượt giới hạn 80 ký tự | Unit + UI |
| **DUI-09** | Nhập hợp lệ và nhấn Lưu nhiều lần khi đang xử lý | Không tạo bản ghi trùng; trạng thái saving đúng | Repository + UI |
| **DUI-10** | Lưu local thành công khi offline | App báo đã lưu trên thiết bị, không báo synced giả | Thiết bị thật |
| **DUI-11** | Lưu thất bại (ví dụ repository giả lập báo lỗi) | Giữ nháp, báo lỗi và cho thử lại có kiểm soát | Test doubles + UI |
| **DUI-12** | Bật bàn phím khi đang nhập trường cuối | Trường nhập/nút Lưu vẫn tiếp cận được bằng cuộn | Máy nhỏ; IME/keyboard |
| **DUI-13** | Bật cỡ chữ lớn và screen reader | Trật tự đọc đúng, vùng chạm dễ dùng, không cắt nội dung | TalkBack/VoiceOver |
| **DUI-14** | Chạy danh sách hàng trăm mục có thumbnail | Scroll không giật bất thường, ảnh đúng, không giữ ảnh gốc tràn RAM | Profiling trên máy thật |
| **DUI-15** | Query đến muộn sau khi người dùng đổi từ khóa | Kết quả cũ không ghi đè kết quả mới | ViewModel/model test |
| **DUI-16** | Fetch từ mạng lỗi nhưng có dữ liệu local | Vẫn hiển thị dữ liệu cũ, thông báo chưa cập nhật | Offline/integration |
| **DUI-17** | Xoay màn hình hoặc app vào nền khi đang nhập form | Nháp được giữ theo chính sách và không sinh save/fetch lặp | Lifecycle test |
| **DUI-18** | Thử nút đính kèm ảnh và hủy picker | Không mất nháp, không xin quyền quá rộng và không crash | Android/iPhone thật khi có feature |
| **DUI-19** | Danh sách lớn tải thêm trang nhưng trang mới lỗi | Các hàng cũ còn nguyên, có retry cho trang lỗi | Integration/UI |
| **DUI-20** | Điều hướng liên tục giữa danh sách và biểu mẫu | Không tạo nhiều collectors/tasks thừa, không giữ view cũ | Profiling + lifecycle logs |

Mỗi ca có thể được gắn `PASS`, `FAIL`, `BLOCKED` hoặc `N/A`. **PASS** chỉ khi đã chạy thật với dữ liệu và artifact ghi nhận; **BLOCKED** nếu thiếu thiết bị/quyền; **N/A** nếu tính năng không thuộc phạm vi và đã giải thích rõ.

### 13.1. Ví dụ Compose UI test cho empty state

Giả định dự án có `TaskListContent` như mục 4, thư viện kiểm thử Compose và JUnit phù hợp:

```kotlin
class TaskListContentTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun emptyListShowsGuidance() {
        rule.setContent {
            TaskListContent(
                state = TaskListUiState(),
                onRetry = {},
                onToggle = { _, _ -> },
                onOpen = {}
            )
        }

        rule.onNodeWithText("Chưa có công việc")
            .assertIsDisplayed()
    }
}
```

Test này chỉ xác nhận **một trạng thái UI**. Cần test tiếp repository, thao tác save, danh tính hàng khi reorder và offline. Nếu thiết kế app có navigation graph hoặc theme riêng, wrap test content tương ứng; test case vẫn phải có dữ kiện và expected rõ.

### 13.2. Ví dụ kiểm tra SwiftUI qua XCUITest

Ở mục 7, trường tên và nút lưu có `accessibilityIdentifier` ổn định, giúp UI test tìm đúng control thay vì phụ thuộc vị trí pixel:

```swift
import XCTest

final class TaskEditorUITests: XCTestCase {
    func testEmptyTitleShowsError() {
        let app = XCUIApplication()
        app.launch()

        // Ví dụ này giả định test setup đã điều hướng đến TaskEditorView.
        let titleField = app.textFields["taskTitleField"]
        XCTAssertTrue(titleField.waitForExistence(timeout: 5))

        titleField.tap()
        titleField.typeText(" ")
        app.buttons["saveTaskButton"].tap()

        XCTAssertTrue(app.staticTexts["titleError"].exists)
    }
}
```

Để chạy đúng, test harness phải mở form trước khi assert, bảo đảm bàn phím và button có thể tương tác trên simulator/device. Nếu `tap()` vào nút khi bị bàn phím che, lỗi thuộc **khả năng tiếp cận form/scroll**, không nên lách bằng cách gửi event trực tiếp rồi báo UI PASS.

### 13.3. Mẫu biên bản cho ca có vòng đời

```text
Case: DUI-17
Nền tảng: Android Compose / SwiftUI
App version/build: [giá trị thật]
Thiết bị/OS: [model, API level hoặc iOS version]
Nguồn dữ liệu: local database / test double
Trạng thái ban đầu: đang sửa CV-101, chưa lưu
Steps:
  1. Nhập tiêu đề "Gọi khách hàng - bản nháp"
  2. Xoay máy hoặc đưa app về background theo kịch bản
  3. Quay lại màn hình và quan sát form
Expected: nháp còn theo chính sách đã chốt, không tự tạo bản ghi mới
Actual: [ghi kết quả thật]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [ảnh/log đã ẩn dữ liệu riêng tư]
```

## 14. Bài thực hành tổng hợp

### Đề bài

Bạn nhận một màn hình **Danh sách công việc** đang được viết lại bằng UI khai báo. Repository cung cấp các mục `CV-101`, `CV-102`, `CV-103` như phần mở đầu. Ứng dụng hỗ trợ:

- Danh sách có thể vượt quá một màn hình và thay đổi thứ tự khi lọc.
- Biểu mẫu tạo/sửa chỉ có tiêu đề bắt buộc (1–80 ký tự) và checkbox hoàn thành.
- Người dùng có thể làm việc offline; sau lưu local, mục được đánh dấu chờ đồng bộ.
- Màn hình có thể bị tạo lại khi xoay máy; người dùng có thể quay về từ chi tiết.
- Quyền chọn ảnh là tính năng tùy chọn; nếu chưa triển khai, không cần giả lập một hệ thống permission.

**Yêu cầu nộp sản phẩm:**

1. Vẽ state diagram từ `loading/empty/content/error` đến `editing/saving/saved/pending sync`, chỉ ra owner và event chuyển trạng thái.
2. Trên Android **hoặc** iOS theo môi trường bạn có, xây danh sách lazy có ID ổn định và thao tác mở/đánh dấu hoàn thành. Nếu làm cả hai, mô tả khác biệt Compose và SwiftUI.
3. Xây biểu mẫu có validation trường rỗng/quá dài, trạng thái đang lưu, giữ nháp và hiển thị lỗi lưu.
4. Chọn một scroll container chính; thiết kế header/footer và thử khi bàn phím mở. Giải thích vì sao không lồng danh sách cuộn dọc vô hạn vào một trang cuộn dọc khác.
5. Thêm tìm kiếm/lọc; khi thứ tự thay đổi, hàng và state không được “đổi chủ” vì key dùng index.
6. Xây trường hợp offline: lưu local, nhìn thấy dòng “Chờ đồng bộ”, mở lại vẫn có bản ghi; **không** giả định đã sync server.
7. Kiểm tra ít nhất `DUI-02`, `DUI-04`, `DUI-05`, `DUI-07`, `DUI-09`, `DUI-12`, `DUI-16` và `DUI-17` trong phạm vi ứng dụng có thể chạy. Nếu không có iPhone/Android thật, ghi `BLOCKED` cho phần tương ứng.
8. Lập một bảng bằng chứng gồm build, OS, thiết bị, expected/actual và ít nhất một lỗi từng xảy ra hoặc một giới hạn kiểm thử chưa khép lại.

### Gợi ý tự đối chiếu kiến trúc

| Thành phần | Owner | Dữ liệu phải giữ |
|---|---|---|
| Vị trí cuộn | Screen UI/navigation state | Chỉ cần qua vòng đời màn hình theo chính sách |
| Focus và lỗi trường nhập | Form UI state | Trong phiên chỉnh sửa, có thể khôi phục một phần |
| Danh sách đã lọc | ViewModel/observable model | Có thể tính lại từ repository |
| ID và nội dung công việc | Repository/database | Bền vững, còn sau đóng app/process death |
| Trạng thái pending sync | Repository/work queue | Bền vững, độc lập UI |
| Ảnh thumbnail | Cache có giới hạn | Có thể tái tạo từ ảnh nguồn được giữ phù hợp |

### Checklist tự đánh giá

- [ ] Danh sách dùng ID ổn định, không dùng index/UUID tạo lại làm identity.
- [ ] Có empty/loading/error/content, trong đó lỗi mạng không che dữ liệu local còn dùng được.
- [ ] Biểu mẫu có validation, nút Lưu không gửi lặp, và giữ nội dung khi ghi thất bại.
- [ ] Bàn phím, chữ lớn, focus và vùng chạm được kiểm thử trên màn hình nhỏ.
- [ ] Một vùng cuộn chính có kích thước/owner rõ; không lồng scroll vô hạn cùng chiều.
- [ ] Không đặt request, lưu database hoặc permission prompt trong hàm render.
- [ ] Xoay máy/điều hướng không khiến row state, vị trí đọc hoặc nháp bị mất ngoài chính sách.
- [ ] Đã phân biệt lưu local với xác nhận đồng bộ backend.
- [ ] Tải thumbnail/đọc dữ liệu lớn có giới hạn; không giữ full-size ảnh trong tất cả hàng.
- [ ] Có kết quả test thật hoặc ghi rõ `BLOCKED`, không tự nhận đã kiểm thử iOS/Android khi chưa thực hiện.

### Câu hỏi tự kiểm tra

1. Vì sao dùng chỉ số của item làm key có thể gây nhầm checkbox/focus khi lọc danh sách?
2. Khi nào dùng `Column.verticalScroll` thay cho `LazyColumn`? Vì sao cuộn dọc lồng nhau không giới hạn dễ có vấn đề?
3. `rememberSaveable` và `@State` có bảo đảm công việc người dùng đã nhấn “Lưu” còn sau process death không? Thành phần nào phải chịu trách nhiệm?
4. Vì sao gọi API từ `SwiftUI.body` hoặc composable mỗi lần render là một thiết kế rủi ro?
5. Nếu dữ liệu local còn nhưng backend offline, màn hình nên hiển thị gì để tránh gây hiểu nhầm?
6. Vì sao `List` và `ScrollView + LazyVStack` trên iOS không hoàn toàn tương đương, dù đều có thể cuộn các hàng?
7. Khi bản nháp chưa lưu và người dùng xoay máy, chuyển nền hoặc đổi `taskId`, ứng dụng cần dựa vào identity/owner nào?
8. Một danh sách chỉ có 100 hàng nhưng mỗi hàng giải mã một ảnh 4K vẫn có thể chậm. Vì sao “dùng lazy list” không đủ?

**Kết luận:** thiết kế danh sách, biểu mẫu và nội dung cuộn bằng Compose hoặc SwiftUI bắt đầu từ **danh tính dữ liệu ổn định, trạng thái có owner, sự kiện rõ và một chiến lược cuộn hợp lý**. Khi kết hợp validation, keyboard, accessibility, hiệu năng ảnh, lưu trữ ngoại tuyến và vòng đời, giao diện không chỉ đẹp lúc demo mà còn đáng tin cậy khi người dùng thao tác nhanh, chuyển màn hình, mất mạng hoặc quay lại sau khi ứng dụng bị hệ điều hành kết thúc.
