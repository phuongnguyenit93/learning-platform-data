# Chạy hiệu ứng bằng LaunchedEffect với khóa phù hợp

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, giao diện được mô tả từ trạng thái. Mỗi lần trạng thái thay đổi, Compose có thể thực hiện *recomposition*: gọi lại các hàm `@Composable` cần thiết để xác định nội dung hiển thị. Vì vậy, nếu đặt lệnh gọi API, trì hoãn, điều hướng hoặc thay đổi hệ thống trực tiếp trong thân Composable, thao tác đó có thể chạy nhiều lần không mong muốn.

**`LaunchedEffect`** là API Compose dùng để khởi chạy một **coroutine gắn với vị trí của Composable trong composition**. Nó có thể thực hiện các thao tác suspend như chờ thời gian, quan sát một luồng sự kiện, cuộn danh sách hoặc hiển thị snackbar. Điểm quan trọng là **khóa (key) xác định khi nào coroutine cũ phải bị hủy và coroutine mới phải được khởi chạy**.

Bài học thuộc chương **Trạng thái Compose** của mô-đun phát triển ứng dụng Android. Ví dụ xuyên suốt là màn sửa ghi chú học tập, dùng **ViewModel và StateFlow** để trình bày trạng thái, **Room** làm nguồn dữ liệu cục bộ và **WorkManager** để đồng bộ khi thiết bị không có mạng. Mục tiêu là chọn khóa theo đúng **vòng đời của công việc**, tránh chạy lặp, dữ liệu cũ hoặc mất tác vụ quan trọng.

## 1. Phân biệt vẽ giao diện và thực hiện hiệu ứng

Hãy xem đoạn mã có vấn đề:

~~~kotlin
@Composable
fun BadNoteScreen(noteId: String, viewModel: NoteViewModel) {
    viewModel.trackOpened(noteId) // Sai vị trí nếu đây là một side effect.
    Text("Đang mở ghi chú: " + noteId)
}
~~~

Một lần recomposition có thể gọi lại `trackOpened`. Nếu hàm đó gửi analytics, phát sự kiện hoặc ghi Room, việc dựng giao diện đã vô tình gây lặp thao tác.

Thay bằng hiệu ứng có khóa:

~~~kotlin
@Composable
fun NoteScreen(noteId: String, viewModel: NoteViewModel) {
    LaunchedEffect(noteId, viewModel) {
        viewModel.trackOpened(noteId)
    }

    Text("Đang mở ghi chú: " + noteId)
}
~~~

Ở ví dụ này, `trackOpened` được giả định là hàm thông thường hoặc hàm `suspend` do ViewModel cung cấp. Hiệu ứng chạy khi khối Composable **vào composition**, và chạy lại nếu `noteId` hoặc tham chiếu `viewModel` được Compose nhận thấy đã đổi. Một recomposition thông thường với các khóa giữ nguyên sẽ **không** khởi chạy lại hiệu ứng.

**Đây không phải bảo đảm “chạy đúng một lần trong đời ứng dụng”.** Nếu màn hình rời composition rồi được tạo lại, `LaunchedEffect` chạy lại dù `noteId` vẫn bằng giá trị trước đó. Do đó, nghiệp vụ yêu cầu *exactly once* (ví dụ thanh toán hoặc một lần ghi dữ liệu quan trọng) phải có cơ chế idempotency/giao dịch bền vững ở tầng thích hợp; không giao trách nhiệm đó cho `LaunchedEffect`.

## 2. Vòng đời của LaunchedEffect và vai trò của key

Cú pháp cơ bản:

~~~kotlin
LaunchedEffect(key1 = noteId) {
    // Được thực hiện trong coroutine do Compose quản lý.
    // Có thể gọi delay, collect, animateScrollToItem...
}
~~~

### Những tình huống kích hoạt

| Tình huống | Điều xảy ra với hiệu ứng |
| --- | --- |
| Composable chứa `LaunchedEffect` **vào composition lần đầu** | Coroutine được khởi chạy với các khóa hiện tại. |
| Composable recomposition, **tất cả key vẫn bằng nhau** | Hiệu ứng đang chạy được giữ; không khởi chạy coroutine mới. |
| **Ít nhất một key thay đổi** | Coroutine cũ bị hủy; hiệu ứng được khởi chạy lại với key mới. |
| Composable **rời composition** | Coroutine do `LaunchedEffect` quản lý bị hủy. |
| Composable rời rồi **vào lại composition** | Hiệu ứng được chạy lại, kể cả khi khóa có cùng giá trị như lần trước. |
| Activity ở nền nhưng Composable **vẫn nằm trong composition** | `LaunchedEffect` không tự động bị hủy chỉ vì lifecycle xuống `STOPPED`; cần cơ chế lifecycle-aware nếu công việc phải dừng ở nền. |
| Tiến trình ứng dụng bị kết thúc | Coroutine trong bộ nhớ mất; không có bảo đảm công việc chạy tiếp. |

Compose dùng các khóa để nhận biết **định danh và vòng đời logic của hiệu ứng**. Về mặt sử dụng, hãy xem khóa được so sánh theo tính bằng nhau của giá trị (`==`). Vì thế, một chuỗi `noteId` ổn định thường phù hợp hơn một đối tượng UI thay đổi mỗi lần gõ.

~~~mermaid
flowchart TD
    A["Composable vào composition"] --> B["Khởi chạy LaunchedEffect(key)"]
    B --> C["Coroutine đang chạy"]
    C --> D{"Composable còn ở composition?"}
    D -->|Không| E["Hủy coroutine"]
    D -->|Có| F{"Key thay đổi?"}
    F -->|Không| C
    F -->|Có| G["Hủy coroutine cũ"]
    G --> H["Khởi chạy coroutine với key mới"]
    H --> C
~~~

**Quan trọng về cancellation:** Hủy coroutine là yêu cầu hủy có tính hợp tác. `delay`, các hàm suspend của coroutine và nhiều API Flow phản hồi hủy; một thư viện tự tạo luồng riêng hoặc chạy tác vụ blocking không hỗ trợ hủy có thể vẫn tiếp tục. Do đó, key thay đổi **không tự hủy** công việc đã được tách sang `viewModelScope`, một executor bên ngoài, dịch vụ hoặc WorkManager.

## 3. Chọn key theo công việc cần chạy lại

Câu hỏi đầu tiên nên đặt ra: **“Khi giá trị nào đổi thì công việc trước không còn phù hợp và phải thay thế?”**

| Công việc | Key nên cân nhắc | Vì sao? |
| --- | --- | --- |
| Đưa focus vào ô tiêu đề khi mở **một ghi chú khác** | `noteId` | Cùng ghi chú thì recomposition không cần request focus lại; đổi ID mới cần hiệu ứng mới. |
| Chờ 300 ms sau khi người dùng sửa từ khóa tìm kiếm | `query` | Mỗi từ khóa mới thay thế lần chờ trước. |
| Đếm thời gian cho một phiên luyện tập cụ thể | `sessionId` | Đổi phiên thì hủy timer cũ và khởi tạo timer mới. |
| Quan sát một luồng sự kiện thuộc về ViewModel | `viewModel` (và đối tượng liên quan nếu có thể thay đổi) | Thay ViewModel thì phải ngừng quan sát luồng cũ. |
| Cuộn danh sách khi có yêu cầu chọn mục mới | Mã yêu cầu hoặc `selectedNoteId` | Cần cuộn theo mục đích mới, không theo mọi thay đổi nhỏ của cả danh sách. |
| Một timer chỉ cần bắt đầu khi khối UI cụ thể vào composition | `Unit` | Không có dữ liệu ngoài nào cần làm timer khởi động lại khi recomposition. |
| Quan sát biến động cuộn liên tục bằng `snapshotFlow` | `LazyListState` | Thu thập một lần cho đối tượng list state; xử lý các thay đổi trong luồng. |

Có thể truyền nhiều khóa nếu chúng cùng quyết định tính hợp lệ của công việc:

~~~kotlin
LaunchedEffect(courseId, noteId) {
    // Tác vụ phải khởi động lại nếu đổi khóa học hoặc đổi ghi chú.
}
~~~

Nhưng **không thêm khóa chỉ vì biến đó được đọc trong khối**. Thêm một giá trị thay đổi liên tục sẽ khiến coroutine bị hủy và chạy lại liên tục.

### Trường hợp không nên dùng object toàn bộ làm key

~~~kotlin
data class NoteDraft(
    val id: String,
    val title: String,
    val content: String
)

// Mỗi ký tự nhập có thể tạo một NoteDraft mới.
LaunchedEffect(noteDraft) {
    // Coroutine bị khởi chạy lại khi title/content thay đổi.
}
~~~

Nếu công việc chỉ phụ thuộc **đang chỉnh sửa ghi chú nào**, hãy dùng:

~~~kotlin
LaunchedEffect(noteDraft.id) {
    // Chỉ đổi khi id thay đổi, không theo từng ký tự đang gõ.
}
~~~

Ngược lại, nếu công việc chủ ý phụ thuộc chính `title` hoặc `content`, việc đặt key tương ứng là hợp lý. Key phải phản ánh **yêu cầu nghiệp vụ**, không có một danh sách khóa luôn đúng cho mọi màn hình.

**Không nên dùng đối tượng mutable làm key chỉ rồi sửa nội dung nó tại chỗ.** Nếu object vẫn là một tham chiếu và việc so sánh không phản ánh phần đã thay đổi, hiệu ứng có thể không restart dù dữ liệu bên trong khác. Ưu tiên ID bất biến hoặc những giá trị bất biến, có phép `equals` phù hợp.

## 4. Ví dụ 1: requestFocus đúng lúc mở ghi chú

Ứng dụng học tập có màn sửa ghi chú. Khi bản ghi từ Room đã tải xong, người dùng có thể muốn con trỏ ở ô tiêu đề. Tuy nhiên, **recomposition do nhập nội dung không được giật focus về ô tiêu đề**.

Ví dụ Composable nhận một snapshot `Ready` từ ViewModel:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester

data class ReadyNoteUiState(
    val noteId: String,
    val title: String,
    val content: String
)

@Composable
fun ReadyNoteEditor(
    state: ReadyNoteUiState,
    onTitleChange: (String) -> Unit,
    onContentChange: (String) -> Unit
) {
    val focusRequester = remember(state.noteId) { FocusRequester() }

    LaunchedEffect(state.noteId) {
        focusRequester.requestFocus()
    }

    Column {
        OutlinedTextField(
            value = state.title,
            onValueChange = onTitleChange,
            modifier = Modifier
                .fillMaxWidth()
                .focusRequester(focusRequester),
            label = { Text("Tiêu đề") }
        )

        OutlinedTextField(
            value = state.content,
            onValueChange = onContentChange,
            modifier = Modifier.fillMaxWidth(),
            label = { Text("Nội dung") }
        )
    }
}
~~~

**Giả định:** `ReadyNoteEditor` chỉ được đưa vào composition khi ghi chú đã được tải và cả hai ô nhập đã có mặt. `LaunchedEffect` chạy sau khi composition được áp dụng, khi `FocusRequester` gắn với phần tử có thể nhận focus. Nếu giao diện hiển thị trạng thái Loading trước đó, hãy đặt hiệu ứng trong nhánh Ready, không chạy nó khi ô nhập vẫn chưa tồn tại.

Khi `title` hoặc `content` thay đổi nhưng `noteId` vẫn vậy, Compose có thể recomposition các trường, nhưng hiệu ứng focus **không khởi chạy lại**. Khi chuyển sang một ghi chú có ID mới trong cùng vị trí composition, `FocusRequester` và hiệu ứng được gắn với ID đó để focus đúng ô mới.

Nếu yêu cầu sản phẩm chỉ focus **lần mở đầu tiên của màn**, không focus lại khi chuyển ID nội bộ, phải thiết kế lại theo định danh của *lượt mở màn* thay vì mặc định dùng `noteId`.

## 5. Ví dụ 2: debounce tìm kiếm, hủy công việc theo query

Màn tìm ghi chú cho phép người dùng gõ nhanh; nếu tìm kiếm sau mỗi ký tự, ứng dụng có thể gửi quá nhiều truy vấn. `LaunchedEffect(query)` giúp thay thế lần chờ cũ bằng lần chờ cho chuỗi mới:

~~~kotlin
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.saveable.rememberSaveable
import kotlinx.coroutines.delay

@Composable
fun NoteSearchBox(
    onQueryReady: suspend (String) -> Unit
) {
    var query by rememberSaveable { mutableStateOf("") }
    val latestCallback by rememberUpdatedState(onQueryReady)

    LaunchedEffect(query) {
        if (query.isBlank()) {
            latestCallback("") // Xóa bộ lọc khi input trống.
        } else {
            delay(300)
            latestCallback(query)
        }
    }

    OutlinedTextField(
        value = query,
        onValueChange = { query = it },
        label = { Text("Tìm ghi chú") }
    )
}
~~~

Diễn biến nếu gõ `K`, `Ko`, `Kot` trong vòng 300 ms:

1. `query = "K"`: tạo coroutine chờ 300 ms.
2. `query = "Ko"` trước hạn: hủy coroutine trước, tạo coroutine mới.
3. `query = "Kot"` trước hạn tiếp theo: lại hủy lần cũ, chờ 300 ms tính từ giá trị mới.
4. Nếu người dùng ngừng gõ đủ lâu, gọi `onQueryReady("Kot")`.

`rememberUpdatedState(onQueryReady)` cho phép hiệu ứng sử dụng callback mới nhất sau recomposition mà **không** phải thêm chính callback vào key và vô tình khởi động lại timer khi tham chiếu hàm thay đổi.

**Giới hạn quan trọng:** Ví dụ đúng khi `onQueryReady` là một **hàm suspend hợp tác hủy** hoặc cập nhật một nguồn truy vấn ở ViewModel. Nếu callback tự gọi `viewModelScope.launch { api.search(query) }` và trả về ngay, hủy coroutine `LaunchedEffect` **không hủy** tác vụ mạng đã khởi chạy ở scope khác; kết quả truy vấn cũ vẫn có thể về sau kết quả mới. Trong sản phẩm thật, một lựa chọn hợp lý là để ViewModel giữ `StateFlow<String>` query và dùng `debounce` + `distinctUntilChanged` + `flatMapLatest` ở tầng dữ liệu để hủy/đổi truy vấn theo vòng đời ViewModel.

Nếu truy vấn Room được thực hiện từ ViewModel/Repository, giao diện nên đọc kết quả bằng `collectAsStateWithLifecycle`; đừng dùng `LaunchedEffect` để sao chép liên tục mọi snapshot Repository sang một state UI thứ hai chỉ vì có thể.

## 6. Ví dụ 3: callback đổi nhưng không muốn restart timer

Giả sử màn có hướng dẫn ngắn xuất hiện sau ba giây kể từ lúc ô trợ giúp vào composition. Sau recomposition, hàm callback có thể là instance mới, nhưng timer vẫn cần tiếp tục tính từ lần mở ô trợ giúp:

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import kotlinx.coroutines.delay

@Composable
fun TimedHelpMessage(onTimeout: () -> Unit) {
    val currentOnTimeout by rememberUpdatedState(onTimeout)

    LaunchedEffect(Unit) {
        delay(3_000)
        currentOnTimeout()
    }
}
~~~

Ở đây `Unit` là khóa hằng trong phạm vi vị trí gọi `LaunchedEffect`. Nếu callback `onTimeout` thay đổi do recomposition, timer **không bắt đầu lại**, nhưng khi đủ ba giây nó gọi **callback mới nhất**.

Nếu thay `LaunchedEffect(onTimeout)`, hiệu ứng có thể bị hủy và khởi động lại chỉ vì tham chiếu lambda đổi. Ngược lại, nếu viết `LaunchedEffect(Unit)` rồi trực tiếp giữ một giá trị có thể thay đổi mà không dùng `rememberUpdatedState`, coroutine có thể sử dụng dữ liệu đã bị cũ. Với những giá trị **phải** làm công việc chạy lại, hãy đưa chúng thành key; với giá trị **chỉ cần đọc phiên bản mới nhất trong một công việc đang tiếp tục**, cân nhắc `rememberUpdatedState`.

**Đừng hiểu `LaunchedEffect(Unit)` là “chạy một lần mãi mãi”.** Khi `TimedHelpMessage` rời composition rồi được thêm vào lại, timer mới vẫn khởi chạy. Điều này đúng với hiệu ứng có vòng đời gắn với việc hiển thị thông báo.

## 7. LaunchedEffect và thu thập Flow trong ứng dụng Android

ViewModel thường công bố dữ liệu giao diện bằng `StateFlow`. Compose có sẵn cách thu thập trạng thái theo lifecycle:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteCountScreen(viewModel: NoteListViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    Text("Ghi chú đã lưu: " + state.noteCount)
}
~~~

Ở ví dụ này, giả định ViewModel của dự án có `uiState: StateFlow<NoteListUiState>` và `noteCount`. Giao diện không cần tự tạo `LaunchedEffect` chỉ để gọi `collect` và copy giá trị sang một `mutableStateOf` khác.

### Với sự kiện UI cần suspend

Một luồng thông báo tạm có thể được thu thập trong `LaunchedEffect`:

~~~kotlin
import androidx.compose.material3.SnackbarHostState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.flow.collect

@Composable
fun NoteMessages(
    viewModel: NoteEditorViewModel,
    snackbarHostState: SnackbarHostState
) {
    val lifecycleOwner: LifecycleOwner = LocalLifecycleOwner.current

    LaunchedEffect(viewModel, snackbarHostState, lifecycleOwner) {
        lifecycleOwner.lifecycle.repeatOnLifecycle(
            Lifecycle.State.STARTED
        ) {
            viewModel.messages.collect { text ->
                snackbarHostState.showSnackbar(text)
            }
        }
    }
}
~~~

Đoạn này giả định `viewModel.messages` là `Flow<String>` (chẳng hạn `SharedFlow`) chuyên gửi thông báo, và `SnackbarHostState` được quản lý ổn định bởi màn hình chứa `SnackbarHost`. Khi lifecycle xuống dưới `STARTED`, `repeatOnLifecycle` hủy block collect; khi trở lại `STARTED`, block thu thập được khởi động lại. Khóa bao gồm những đối tượng mà nếu thay đổi thì collector cũ không còn đúng: ViewModel, snackbar host và lifecycle owner.

**Chú ý khác biệt:** Bản thân `LaunchedEffect` gắn với *composition*, không tự ngừng tại `STOPPED`. `repeatOnLifecycle` mới điều khiển việc collect theo trạng thái lifecycle ở ví dụ trên. Với dữ liệu liên tục tạo UI, `collectAsStateWithLifecycle` đơn giản và phù hợp hơn.

**Sự kiện có thể bị mất lúc màn ngừng thu thập:** Nếu `messages` là `MutableSharedFlow(replay = 0)`, thông báo phát khi màn dưới `STARTED` có thể không được nhận. Điều đó có thể chấp nhận cho một snackbar tạm thời. Nhưng nếu thông báo biểu diễn kết quả Save bắt buộc người học biết, hãy đưa kết quả vào **UI state bền hơn** (ví dụ `SaveStatus` được đọc từ Repository/Room) hoặc thiết kế cơ chế ACK. Không biến snackbar hay SharedFlow thành nguồn sự thật cho công việc lưu.

### LaunchedEffect và ViewModel có cùng nhiệm vụ không?

| Nhiệm vụ | Nơi phù hợp |
| --- | --- |
| Yêu cầu focus khi một Composable cụ thể xuất hiện | `LaunchedEffect(noteId)` |
| Đợi một thời gian ngắn để cập nhật UI | `LaunchedEffect(query)` hoặc xử lý ở ViewModel theo nhu cầu |
| Quan sát `StateFlow` để vẽ màn | `collectAsStateWithLifecycle` |
| Đọc ghi chú từ Room theo ID, giữ state qua xoay màn | Repository và ViewModel |
| Lưu ghi chú khi người dùng nhấn nút | Hàm ViewModel gọi Repository; không phụ thuộc recomposition |
| Đồng bộ thay đổi khi không có mạng | Room/outbox và WorkManager |
| Đăng ký listener với API cần thao tác dọn dẹp | `DisposableEffect` hoặc thành phần lifecycle-aware phù hợp |
| Phát tác vụ suspend do người dùng nhấn nút UI | `rememberCoroutineScope` hoặc ViewModel, tùy trách nhiệm |

Các tác vụ **bắt buộc hoàn thành kể cả khi composable bị hủy** không được đặt hoàn toàn trong coroutine `LaunchedEffect`. Ví dụ ghi Room có thể được bắt đầu qua ViewModel/Repository khi nhấn Save, còn trạng thái chờ đồng bộ cần lưu bền vững để WorkManager tiếp tục xử lý.

## 8. LaunchedEffect với rememberCoroutineScope, DisposableEffect và SideEffect

Chúng đều là API xử lý tác dụng ngoài việc dựng UI, nhưng có phạm vi và cách kích hoạt khác nhau.

### rememberCoroutineScope: hiệu ứng theo sự kiện người dùng

Khi người dùng **nhấn một nút** để hiện snackbar, nên chạy coroutine ngay trong callback:

~~~kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.rememberCoroutineScope
import kotlinx.coroutines.launch

@Composable
fun PreviewButton(snackbarHostState: SnackbarHostState) {
    val scope = rememberCoroutineScope()

    Button(
        onClick = {
            scope.launch {
                snackbarHostState.showSnackbar("Đã mở bản xem trước")
            }
        }
    ) {
        Text("Xem trước")
    }
}
~~~

`rememberCoroutineScope` tạo scope phù hợp với vòng đời của vị trí gọi trong composition; công việc của nó bị hủy khi scope rời composition. Trong khi đó, `LaunchedEffect` **tự** khởi chạy ngay khi vào composition hoặc key thay đổi. Đừng thêm một biến cờ `clicked` làm key rồi đặt hành động click vào `LaunchedEffect(clicked)` nếu có thể chạy thẳng trong callback.

### DisposableEffect: đăng ký và gỡ listener

Khi cần `addObserver`/`removeObserver` hoặc đăng ký và hủy một tài nguyên bên ngoài, `DisposableEffect(key)` cung cấp `onDispose` để cleanup. `LaunchedEffect` thích hợp cho coroutine suspend; `DisposableEffect` phù hợp khi API yêu cầu cặp thao tác **đăng ký / hủy đăng ký** đồng bộ.

### SideEffect: công bố giá trị sau composition thành công

`SideEffect` chạy sau **mỗi lần composition thành công** để đồng bộ một giá trị sang đối tượng ngoài Compose không tự quan sát snapshot state. Nó không có coroutine và không có chính sách key như `LaunchedEffect`; không dùng `SideEffect` cho truy vấn mạng hoặc các công việc suspend dài.

### rememberUpdatedState: đọc giá trị mới mà không khởi động lại

`rememberUpdatedState` không tự tạo side effect; nó chỉ cung cấp một State đọc được giá trị mới nhất. Dùng nó trong một effect đang chạy khi key mô tả **vòng đời công việc**, còn callback hay nhãn hiển thị có thể đổi mà không cần hủy coroutine.

## 9. Theo dõi cuộn danh sách với snapshotFlow

Một lỗi thường gặp là dùng giá trị cuộn thay đổi liên tục làm key:

~~~kotlin
// Không phù hợp nếu mục tiêu là quan sát lâu dài:
LaunchedEffect(listState.firstVisibleItemIndex) {
    // Mỗi khi vị trí đầu tiên thay đổi, coroutine bị hủy/tạo lại.
}
~~~

Thay vào đó, giữ `LazyListState` làm key ổn định và quan sát trạng thái Compose bên trong coroutine bằng `snapshotFlow`:

~~~kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.snapshotFlow
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.distinctUntilChanged

@Composable
fun NotesList(
    noteIds: List<String>,
    onScrolledAwayFromTop: (Boolean) -> Unit
) {
    val listState = rememberLazyListState()
    val latestCallback by rememberUpdatedState(onScrolledAwayFromTop)

    LaunchedEffect(listState) {
        snapshotFlow { listState.firstVisibleItemIndex > 0 }
            .distinctUntilChanged()
            .collect { awayFromTop ->
                latestCallback(awayFromTop)
            }
    }

    LazyColumn(state = listState) {
        items(items = noteIds, key = { it }) { id ->
            androidx.compose.material3.Text("Ghi chú: " + id)
        }
    }
}
~~~

`snapshotFlow` tạo Flow từ các trạng thái snapshot được đọc trong block và phát lại khi kết quả thay đổi theo cơ chế quan sát snapshot. `distinctUntilChanged` tránh xử lý cùng cờ boolean liên tiếp. Khi cuộn, coroutine **tiếp tục chạy**; chỉ các giá trị được xử lý bên trong nó thay đổi. Nếu chính đối tượng `listState` được thay, khóa cho phép dừng collector cũ và dùng state mới.

**Ghi nhớ:** `snapshotFlow` phản ánh thay đổi giá trị quan sát, không phải hệ thống ghi lại mọi pixel cuộn. Với nút “Cuộn lên đầu”, mục tiêu thường là biết **đang ở đầu hay đã rời đầu**, không cần nhận tất cả vị trí trung gian.

## 10. Hủy hiệu ứng không đồng nghĩa hủy mọi công việc

Giả sử màn ghi chú có `noteId = "note-A"` và người học chuyển sang `"note-B"`:

~~~kotlin
LaunchedEffect(noteId) {
    val note = repository.fetchNote(noteId)
    // Chỉ cập nhật đúng màn nếu coroutine vẫn còn hoạt động.
    showPreview(note)
}
~~~

Mẫu này giả định `fetchNote` là hàm suspend hợp tác hủy và `showPreview` chỉ cập nhật trạng thái UI thuộc màn. Khi `noteId` đổi, coroutine cũ bị hủy; việc trả về dữ liệu ghi chú A có thể được ngăn trước khi xử lý B.

Nếu `fetchNote` tự sinh một coroutine mới trong `GlobalScope` hoặc một scope riêng không liên kết rồi trả về, việc hủy `LaunchedEffect` **không tự hủy** coroutine mới đó. Tương tự, nếu callback `viewModel.loadNote(noteId)` chỉ gọi `viewModelScope.launch`, việc đổi khóa sẽ không hủy công việc đã khởi chạy trong ViewModel trừ khi ViewModel quản lý việc hủy theo ID. Với màn lấy dữ liệu Room, phương án thường đáng tin cậy là để ViewModel nhận `noteId` và quan sát `Flow` theo ID với `flatMapLatest` hoặc API Repository thích hợp.

### Tránh vô tình nuốt CancellationException

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay

suspend fun fetchWithHandling(): Result<String> {
    return try {
        delay(200)
        Result.success("OK")
    } catch (cancelled: CancellationException) {
        throw cancelled // Cho phép coroutine kết thúc khi key đổi.
    } catch (error: Exception) {
        Result.failure(error)
    }
}
~~~

Nếu bắt mọi `Exception` rồi coi hủy coroutine là lỗi thông thường, công việc cũ có thể tiếp tục xử lý hoặc giao diện hiện thông báo lỗi giả. Với tác vụ blocking không phản hồi hủy, phải dùng API và chiến lược hủy phù hợp thay vì mặc định `LaunchedEffect` giải quyết hết.

**Không tự động ghi Room/đẩy mạng trong `LaunchedEffect(noteId)` chỉ vì màn xuất hiện.** Vào lại màn, quay lại từ back stack hoặc process recreation có thể làm effect chạy lại. Những hành động ghi dữ liệu quan trọng cần xuất phát từ sự kiện nghiệp vụ rõ ràng và được Repository xử lý bền vững.

## 11. Tác động của configuration change, Navigation và process death

| Sự kiện | Điều cần kiểm tra với LaunchedEffect |
| --- | --- |
| Recomposition khi một TextField đổi nội dung | Nếu key chỉ là `noteId`, effect không chạy lại; nếu key là cả object draft, có thể chạy lại mỗi lần gõ. |
| Xoay thiết bị và Activity bị tạo lại | Composition mới có thể khiến effect chạy lại, dù ViewModel đúng scope còn tồn tại. |
| Chuyển sang đích khác của Navigation | Nếu Composable cũ rời composition, effect bị hủy; điều kiện rời/vào thực tế phụ thuộc cấu trúc NavHost. |
| Trở lại màn qua back stack | Nếu khối `LaunchedEffect` được đưa lại vào composition, nó khởi chạy lại. |
| Đổi `noteId` trong cùng vị trí composition | Coroutine cũ hủy, coroutine mới chạy theo ID mới. |
| Activity xuống `STOPPED` nhưng Compose vẫn còn trong composition | `LaunchedEffect` vẫn có thể chạy; nếu cần dừng theo lifecycle, dùng `repeatOnLifecycle` hoặc API lifecycle-aware. |
| Process death | Mọi coroutine Compose cũ mất. Màn mới dựng lại dữ liệu từ SavedStateHandle/Room; effect chạy nếu Composable mới vào composition. |

**Một key hằng không giải quyết việc mất tiến độ sau process death.** Ghi chú đã lưu cần lấy lại từ Room, trạng thái màn cần được tái tạo qua ViewModel, còn việc đồng bộ ngoại tuyến phải dựa vào dữ liệu bền vững và WorkManager.

## 12. Kiểm thử effect có chạy lại khi key thay đổi hay không

Đừng chỉ nhìn log để đoán số lần chạy. Với Compose UI test, có thể kiểm tra **số lần effect thực sự được khởi chạy** theo các tình huống được điều khiển.

Ví dụ dùng `androidx.compose.ui.test.junit4.createComposeRule` và JUnit4 (cần cấu hình dependency androidTest và Android test runner phù hợp):

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class LaunchedEffectKeyTest {

    @get:Rule
    val rule = createComposeRule()

    @Test
    fun effectRunsAgainOnlyWhenKeyChangesOrReenters() {
        var noteId by mutableStateOf("note-1")
        var unrelatedCounter by mutableStateOf(0)
        val launches = mutableListOf<String>()

        rule.setContent {
            Text("Số lần cập nhật UI: " + unrelatedCounter)
            LaunchedEffect(noteId) {
                launches.add(noteId)
            }
        }

        rule.waitForIdle()
        rule.runOnIdle {
            assertEquals(listOf("note-1"), launches)
            unrelatedCounter = 1 // Buộc recomposition; key vẫn giữ nguyên.
        }

        rule.waitForIdle()
        rule.runOnIdle {
            assertEquals(listOf("note-1"), launches)
            noteId = "note-2"
        }

        rule.waitForIdle()
        rule.runOnIdle {
            assertEquals(listOf("note-1", "note-2"), launches)
        }
    }
}
~~~

Mẫu test này xác minh:

1. Vào composition lần đầu với `note-1` → effect chạy một lần.
2. Recomposition chỉ do `unrelatedCounter` → effect không chạy lại.
3. Thay `noteId` thành `note-2` → effect khởi chạy lần thứ hai.

Đây là test **theo lịch được điều khiển**, không chứng minh mọi xử lý bất đồng bộ/network đã hoàn tất. Nếu effect chạy vô hạn hoặc dùng animation, hãy có điều kiện dừng/hủy phù hợp; không dựa vào `waitForIdle` để chờ mãi một tác vụ không kết thúc.

### Kiểm thử rời rồi vào composition

~~~kotlin
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class LaunchedEffectReentryTest {

    @get:Rule
    val rule = createComposeRule()

    @Test
    fun unitKeyStillRunsAgainAfterReentry() {
        var visible by mutableStateOf(true)
        var launchCount = 0

        rule.setContent {
            if (visible) {
                LaunchedEffect(Unit) {
                    launchCount++
                }
            }
        }

        rule.waitForIdle()
        rule.runOnIdle {
            assertEquals(1, launchCount)
            visible = false
        }

        rule.waitForIdle()
        rule.runOnIdle { visible = true }

        rule.waitForIdle()
        rule.runOnIdle { assertEquals(2, launchCount) }
    }
}
~~~

Test thứ hai cho thấy `LaunchedEffect(Unit)` chỉ giữ một lượt chạy **trong một lần tồn tại của vị trí Composable**, không bảo đảm chạy một lần tuyệt đối trong đời Activity hay ứng dụng.

### Những kiểm thử bổ sung có giá trị

| Kịch bản | Cách kiểm tra | Kỳ vọng |
| --- | --- | --- |
| Key giống nhau, UI recomposition liên tục | Đổi state không thuộc key | Không khởi tạo coroutine mới |
| Key thay đổi khi tác vụ cũ đang `delay` | Đổi key trước khi hết thời gian | Coroutine cũ bị hủy; chỉ kết quả mới hợp lệ |
| Callback thay nhưng key giữ nguyên | Dùng `rememberUpdatedState` với timer | Không reset timer, nhưng dùng callback mới |
| Composable bị gỡ khỏi cây | Chuyển `visible` về false | Coroutine do LaunchedEffect quản lý bị hủy |
| Màn rời foreground | Lifecycle chuyển xuống dưới STARTED | `repeatOnLifecycle` ngừng collect nếu được dùng; không ngầm suy ra LaunchedEffect tự hủy |
| UI ghép dữ liệu Room | Ghi bản ghi rồi đọc qua Repository/StateFlow | Màn được cập nhật theo dữ liệu bền vững, không cần effect để giữ lịch sử |
| Lưu offline rồi đóng màn | Commit Room, enqueue đồng bộ | Không mất tiến độ vì LaunchedEffect bị hủy |

Khi thử hiệu ứng suspend có `delay`, có thể dùng `runTest` cho logic coroutine thuần Kotlin và đồng hồ kiểm thử của Compose cho UI test. Không nên trộn hai bộ scheduler khác nhau rồi suy luận rằng chúng chia sẻ thời gian ảo. Với tác vụ liên quan Android lifecycle, thiết bị/emulator vẫn cần thiết để xác minh tình huống nền, xoay máy và quay lại màn.

## 13. Những lỗi dễ gặp

| Lỗi | Hệ quả | Cách chọn lại |
| --- | --- | --- |
| `LaunchedEffect(Unit)` đọc `noteId` có thể thay đổi | Đổi ghi chú nhưng effect không restart, dữ liệu cũ có thể còn | Dùng `LaunchedEffect(noteId)` nếu công việc phụ thuộc ID |
| `LaunchedEffect(noteDraft)` cho công việc chỉ cần ID | Gõ mỗi ký tự có thể hủy và khởi động lại | Chọn `noteDraft.id` |
| `LaunchedEffect(onTimeout)` cho timer | Lambda mới có thể reset thời gian | Dùng `LaunchedEffect(Unit)` và `rememberUpdatedState(onTimeout)` |
| Đặt `LaunchedEffect(counter) { counter++ }` | Có thể tạo vòng lặp restart liên tục | Không dùng chính state bị effect thay đổi làm key nếu không có điều kiện dừng |
| Nghĩ `LaunchedEffect(Unit)` chạy duy nhất một lần | Re-entry lại kích hoạt effect | Chọn đúng phạm vi; lưu cờ nghiệp vụ bền vững nếu cần |
| Gọi `viewModelScope.launch` bên trong effect rồi cho rằng đổi key hủy hết | Công việc ViewModel có thể chạy tiếp, trả dữ liệu cũ | Quản lý hủy/đổi query ở ViewModel, dùng `flatMapLatest` hoặc suspend có cấu trúc |
| Collect `SharedFlow(replay=0)` để giữ mọi kết quả Save | Thông báo có thể mất lúc không có collector | Dùng Room/UI state cho kết quả quan trọng |
| Bật timer dài trong `LaunchedEffect` để giữ công việc khi app đóng | Coroutine bị hủy khi rời composition/process death | Dùng Repository/WorkManager cho công việc bền vững |
| Dùng `LaunchedEffect` để đăng ký listener mà không cleanup | Rò tài nguyên hoặc nhận callback lặp | Dùng `DisposableEffect` với `onDispose` |
| Gọi hàm ghi dữ liệu trực tiếp trong thân `@Composable` | Recomposition có thể ghi lặp | Đặt trong callback sự kiện/Use Case/ViewModel theo hợp đồng nghiệp vụ |

## 14. Bài thực hành: chọn key cho màn học ghi chú

**Tình huống:** Ứng dụng học ngoại tuyến có màn `NoteEditorScreen` nhận `noteId`, các trường `title` và `content` từ ViewModel/Room. Người học có thể gõ từ khóa trong ô tìm kiếm, chuyển giữa hai ghi chú và rời ứng dụng khi WorkManager đang chờ mạng.

Các yêu cầu độc lập:

1. Khi ghi chú **mới** được hiển thị và TextField đã sẵn sàng, đưa focus vào tiêu đề. Gõ nội dung không được giật focus.
2. Khi chuỗi tìm kiếm thay đổi, sau **300 ms không gõ tiếp** mới gọi API tìm kiếm có thể hủy. Mỗi truy vấn mới thay thế lần chờ cũ.
3. Khi một thông báo trợ giúp xuất hiện, đợi **3.000 ms** rồi gọi callback mới nhất. Recomposition làm thay callback không được reset timer.
4. Khi người dùng nhấn **Lưu**, Repository phải ghi Room; nếu offline, dữ liệu chờ đồng bộ tồn tại khi màn đóng.
5. Khi Compose rời `STARTED`, màn không cần tiếp tục thu thập luồng snackbar tạm; khi quay lại chỉ cần hiển thị ghi chú mới nhất trong Room.

**Câu hỏi:**

- Hãy chọn `LaunchedEffect(noteId)`, `LaunchedEffect(query)` hoặc `LaunchedEffect(Unit)` cho ba hiệu ứng UI đầu tiên. Trường hợp nào cần `rememberUpdatedState`?
- Nên đặt lệnh Save trong `LaunchedEffect` hay hàm ViewModel được gọi từ callback nút bấm?
- Cơ chế nào giúp kết quả Save và trạng thái đồng bộ không mất khi không còn Composable?
- Nếu một test đổi `content` ba lần nhưng giữ `noteId`, hiệu ứng focus phải chạy lại bao nhiêu lần?
- Nếu Composable chứa `LaunchedEffect(Unit)` bị bỏ khỏi composition rồi tạo lại, timer có chạy lại không?

### Gợi ý tự đối chiếu

| Yêu cầu | Lựa chọn | Lý do |
| --- | --- | --- |
| Focus theo ghi chú | `LaunchedEffect(noteId)` | Đổi ID thì request focus cho bản mới; thay title/content không đổi key |
| Chờ tìm kiếm | `LaunchedEffect(query)` | Đổi query hủy lần chờ trước; callback thay riêng thì dùng `rememberUpdatedState` |
| Timer trợ giúp | `LaunchedEffect(Unit)` + `rememberUpdatedState(onTimeout)` | Giữ timer trong cùng một lần vào composition và gọi callback mới |
| Save ghi chú | `Button(onClick = viewModel::save)` và Repository | Công việc gắn sự kiện Save, cần trạng thái lỗi/thành công rõ ràng và dữ liệu bền vững |
| Đồng bộ khi không có mạng | Room/outbox và WorkManager | Coroutine UI không được bảo đảm tồn tại sau khi màn đóng |
| Thu thập dữ liệu cho Compose | `collectAsStateWithLifecycle` | Quan sát StateFlow theo lifecycle, phục hồi state từ Repository khi quay lại |

Nếu `content` đổi liên tục nhưng `noteId` không đổi, effect focus **không chạy lại chỉ vì nội dung đổi**. Nếu khối timer rời rồi vào composition, `LaunchedEffect(Unit)` **chạy lại từ đầu**. Một callback được cập nhật bằng `rememberUpdatedState` không làm timer reset.

### Tự mở rộng

Hãy sửa mã tìm kiếm để xử lý trường hợp callback thực hiện `viewModelScope.launch` và truy vấn cũ trả về sau truy vấn mới. Đề xuất một pipeline ViewModel với `MutableStateFlow` cho query, `debounce(300)`, `distinctUntilChanged()` và `flatMapLatest`. Giải thích vì sao việc quản lý công việc tìm kiếm trong một pipeline có cấu trúc đáng tin hơn việc chỉ hủy hiệu ứng UI đã tạo ra những Job độc lập.

## 15. Tài liệu đọc thêm

Ưu tiên tham khảo tài liệu chính thức của Android và Kotlin khi triển khai với phiên bản Compose, Lifecycle và coroutine thực tế của dự án:

1. [Android Developers — Side-effects in Compose](https://developer.android.com/develop/ui/compose/side-effects): `LaunchedEffect`, key, `rememberUpdatedState`, `DisposableEffect`, `SideEffect` và `snapshotFlow`.
2. [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): quản lý trạng thái, `remember` và `rememberSaveable`.
3. [Android Developers — Lifecycle of composables](https://developer.android.com/develop/ui/compose/lifecycle): vị trí composition, recomposition và các yếu tố ảnh hưởng vòng đời.
4. [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): luồng trạng thái và sự kiện trong ứng dụng Android.
5. [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines): `repeatOnLifecycle` và thu thập dữ liệu theo lifecycle.
6. [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing): chạy UI test và điều khiển trạng thái màn.
7. [Kotlin — Coroutine cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): hủy coroutine có tính hợp tác và `CancellationException`.
8. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room làm dữ liệu cục bộ và WorkManager điều phối đồng bộ nền.

**Điểm cần nhớ:** `LaunchedEffect` quản lý **coroutine theo vòng đời của một vị trí trong composition**, còn **key** xác định khi nào công việc cũ phải bị hủy và khởi chạy lại. Chọn key là **định danh thực sự làm thay đổi mục đích công việc**, dùng `rememberUpdatedState` cho callback mới mà không cần restart, và để những thao tác phải sống lâu hơn màn hình cho **ViewModel, Repository, Room hoặc WorkManager** quản lý theo trách nhiệm riêng.

