# Xử lý thông báo kết quả mà không phát lặp sau xoay màn hình

> **Chương:** ViewModel và UI state  
> **Ngữ cảnh:** Ứng dụng Android viết bằng Kotlin và Jetpack Compose có màn hình tạo ghi chú. Khi nhấn **Lưu**, ứng dụng lưu dữ liệu rồi hiển thị thông báo kết quả bằng Snackbar. Người dùng có thể xoay thiết bị ngay sau khi lưu. Nếu một Snackbar đã được trình bày trước đó tự xuất hiện lại sau mỗi lần xoay, đó là dấu hiệu ứng dụng đang nhầm lẫn giữa **trạng thái màn hình** và **sự kiện giao diện ngắn hạn**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **UI state** cần tái hiện sau xoay màn hình với **UI event/effect** chỉ nhằm tạo phản hồi tức thời.
2. Giải thích vì sao **StateFlow** giữ giá trị cuối cùng và **LaunchedEffect** có thể khiến một thông báo thành công bị phát lại khi Activity được tạo mới.
3. Tổ chức luồng dữ liệu một chiều: **sự kiện từ Compose → ViewModel → repository → StateFlow/SharedFlow → Compose**.
4. Sử dụng **SharedFlow(replay = 0)** cho Snackbar không cần phát lại, cùng **StateFlow** để giữ thông tin kết quả mà người dùng vẫn phải nhìn thấy.
5. Thu thập sự kiện theo vòng đời với **repeatOnLifecycle(Lifecycle.State.STARTED)**, tránh hiển thị thông báo khi màn hình không còn ở trạng thái phù hợp.
6. Nhận biết giới hạn của thông báo không phát lại: sự kiện có thể không hiển thị nếu không có collector; với thông tin nghiệp vụ quan trọng, cần một trạng thái bền hơn.
7. Kiểm thử các trường hợp xoay sau khi lưu, xoay trong lúc lưu, nhấn Lưu nhiều lần, đưa ứng dụng xuống nền và tạo tiến trình mới.

**Kết quả mong đợi:** một thao tác lưu thành công chỉ tạo **một lần yêu cầu Snackbar**; xoay màn hình không tự tạo lại yêu cầu thông báo đã tiêu thụ. Trạng thái **“Đã lưu”** vẫn được trình bày rõ trong màn hình, và nội dung ghi chú đã lưu vẫn có thể lấy lại từ kho dữ liệu.

## 2. Tái hiện lỗi: thông báo thành công xuất hiện lần nữa sau xoay

Giả sử người dùng nhập “Ôn Kotlin”, nhấn **Lưu**, nhìn thấy Snackbar “Đã lưu ghi chú”, rồi xoay máy từ dọc sang ngang. Ứng dụng không hề lưu ghi chú một lần nữa, nhưng Snackbar lại xuất hiện.

Một nguyên nhân thường gặp là lập trình viên dùng trạng thái có khả năng phát lại giá trị cuối để biểu diễn yêu cầu hiển thị thông báo:

~~~kotlin
enum class SaveStatus { Idle, Saving, Success, Failure }

@Composable
fun ProblematicFeedback(
    status: SaveStatus,
    snackbarHostState: SnackbarHostState
) {
    LaunchedEffect(status) {
        if (status == SaveStatus.Success) {
            snackbarHostState.showSnackbar("Đã lưu ghi chú")
        }
    }
}
~~~

Đoạn trên là mã minh họa lỗi, giả định các import Compose và Material 3 tương ứng. Vì trạng thái **Success** được giữ trong ViewModel/StateFlow, Activity mới sau xoay tiếp tục quan sát **Success**. **LaunchedEffect** được tạo mới ở composition mới, nên khối hiệu ứng có thể chạy lại và yêu cầu Snackbar lần nữa.

**Điểm mấu chốt:** **LaunchedEffect(status)** không mang ý nghĩa “chỉ chạy một lần trong toàn đời ứng dụng”. Nó chạy khi được đưa vào composition và khi key thay đổi trong composition hiện tại. Khi màn hình bị hủy và tạo lại, composition cũng thay đổi.

Lỗi tương tự có thể xuất hiện nếu một composable gọi **save()** trong **LaunchedEffect(Unit)** mỗi lần màn hình được tạo:

~~~kotlin
// Sai khi lưu phải được kích hoạt bằng thao tác người dùng:
LaunchedEffect(Unit) {
    viewModel.save()
}
~~~

Nếu không có kiểm soát nghiệp vụ, xoay màn hình có thể khiến lệnh lưu được gọi thêm. Vì vậy, cần kiểm tra riêng hai vấn đề: **lặp lệnh nghiệp vụ** và **lặp hiệu ứng giao diện**.

## 3. UI state và UI event: khác nhau ở câu hỏi cần trả lời

**UI state** trả lời câu hỏi **“màn hình hiện đang ở trạng thái nào?”**. Khi Activity được tạo lại, UI thường cần nhận giá trị hiện tại để vẽ đúng.

**UI event/effect** trả lời câu hỏi **“cần thực hiện phản hồi một lần cho sự kiện vừa xảy ra không?”**. Ví dụ: hiển thị Snackbar, yêu cầu điều hướng, rung thông báo, mở một màn hình xác nhận hoặc phát một thông báo âm thanh.

| Trường hợp | Thể hiện bằng | Lý do |
| --- | --- | --- |
| Nội dung đang nhập trong TextField | UI state | Màn hình cần hiển thị lại giá trị. |
| Đang lưu hay không | UI state | Nút Lưu cần bật/tắt đúng sau xoay. |
| Ghi chú đã được lưu và mã bản ghi | UI state/kho dữ liệu | Là kết quả nghiệp vụ cần tra cứu, không chỉ là một thông báo. |
| Lỗi lưu cần người dùng sửa hoặc thử lại | UI state | Không được biến mất chỉ vì Snackbar bỏ lỡ sự kiện. |
| “Đã lưu ghi chú” dưới dạng Snackbar ngắn hạn | UI event/effect | Không cần tự hiển thị lại mỗi lần màn hình được tạo mới. |
| Yêu cầu điều hướng sau khi người dùng xác nhận | Hiệu ứng được điều phối rõ ràng hoặc state điều hướng | Không nên kích hoạt lại chỉ vì một StateFlow phát lại giá trị cuối. |

### Ba cấp độ tồn tại cần tách riêng

~~~text
1. Trạng thái trong giao diện
   TextField, trạng thái nút, thông báo kết quả hiện tại
            │
            ├── Compose + ViewModel + StateFlow
            │
2. Tín hiệu ngắn hạn
   "Hãy hiển thị Snackbar một lần"
            │
            ├── SharedFlow replay = 0, thu thập theo lifecycle
            │
3. Dữ liệu nghiệp vụ đã lưu
   Nội dung ghi chú, thời gian, trạng thái đồng bộ
            │
            └── Room/repository (hoặc file riêng trong bản demo)
~~~

**Không đưa toàn bộ kết quả nghiệp vụ vào Snackbar.** Nếu Snackbar bị bỏ lỡ do người dùng xoay máy hoặc đưa ứng dụng xuống nền, ghi chú vẫn phải được lưu đúng và người dùng vẫn có cách kiểm tra trạng thái.

## 4. Vì sao StateFlow và SharedFlow có hành vi khác nhau?

**StateFlow** giữ một **giá trị hiện tại**. Khi collector mới bắt đầu thu thập, nó nhận giá trị hiện tại đó. Đây là cơ chế đúng cho trạng thái màn hình nhưng dễ gây lặp nếu lấy một trường như **showSuccessSnackbar = true** làm tín hiệu sự kiện.

**SharedFlow** cho phép phát các giá trị đến collector mà không nhất thiết giữ trạng thái cuối. Với **replay = 0**, collector mới **không nhận lại các sự kiện cũ chỉ vì vừa bắt đầu thu thập**.

| Cơ chế | Khi màn hình/collector mới xuất hiện | Phù hợp với |
| --- | --- | --- |
| **StateFlow<EditorUiState>** | Nhận giá trị state hiện tại, ví dụ **saving = false**, **status = “Đã lưu”**. | Dữ liệu cần hiển thị nhất quán sau xoay. |
| **MutableSharedFlow<UiEvent>(replay = 0)** | Không nhận lại sự kiện cũ từ replay cache. | Snackbar best-effort hoặc hiệu ứng không cần phát lại. |
| **MutableSharedFlow<UiEvent>(replay = 1)** | Có thể nhận lại sự kiện mới nhất. | Thường **không phù hợp** với Snackbar không được lặp sau xoay. |
| **Channel.receiveAsFlow()** | Mỗi phần tử gửi được trao tới một collector nhận; không phải broadcast. | Có thể dùng cho hàng đợi một-consumer, nhưng cần xem xét hủy collector và sự kiện đã được nhận mà chưa xử lý. |

**Lưu ý:** SharedFlow không bảo đảm “chính xác một lần” cho toàn bộ hành trình thực tế từ ViewModel tới mắt người dùng. **replay = 0** chỉ loại bỏ **phát lại theo cơ chế replay**. Khi không có subscriber, một sự kiện được phát có thể bị bỏ qua; khi đã được nhận mà màn hình bị hủy trước lúc Snackbar hiển thị đủ, thông báo cũng có thể không còn thấy được.

Vì vậy, ta sẽ dùng **StateFlow** để thể hiện **kết quả lưu**, còn **SharedFlow(replay = 0)** chỉ bổ sung **phản hồi tức thời**.

## 5. Kiến trúc đề xuất cho màn hình tạo ghi chú

~~~text
Người dùng nhấn nút "Lưu"
             │
             ▼
       Compose onClick
             │
             ▼
       ViewModel.save()
             │
             ▼
       Repository.save()
             │
      ┌──────┴────────┐
      ▼               ▼
  Thành công        Thất bại
      │               │
      ▼               ▼
  UI state          UI state
  "Đã lưu"          "Lưu lỗi"
      │               │
      └──────┬────────┘
             │
       SharedFlow<UiEvent>
          replay = 0
             │
             ▼
    Compose collector STARTED
             │
             ▼
        Snackbar

Sau khi xoay màn hình:
  Activity/Composition mới
     ├── StateFlow: nhận kết quả hiện tại để dựng UI
     └── SharedFlow: không nhận lại Snackbar đã phát trước đó
~~~

Những quy tắc cần giữ:

1. **Nút** gửi sự kiện **save()**; không tự lưu vì một composable vừa được dựng lại.
2. ViewModel kiểm soát việc đang lưu để tránh nhiều lệnh lưu chạy chồng.
3. Repository xác nhận lưu thành công **trước khi** ViewModel chuyển trạng thái **Đã lưu**.
4. ViewModel phát một thông báo ngắn hạn cho mỗi **kết quả thao tác đã hoàn tất**, không phát lại khi màn hình chỉ tái tạo.
5. Màn hình thu thập event theo vòng đời và hiển thị Snackbar, nhưng **không lưu một cờ “đã xử lý” cục bộ bằng remember** rồi coi nó sống qua mọi lần tạo lại.

## 6. Ví dụ hoàn chỉnh với Kotlin, Compose, ViewModel và SharedFlow

Ví dụ dùng **Material 3**, **AndroidX Lifecycle ViewModel**, **Lifecycle Runtime Compose**, **Kotlin Coroutines** và một file riêng trong **filesDir** để thấy rõ dữ liệu lưu bền vững khác với thông báo. Tệp đơn giản chỉ lưu **ghi chú mới nhất**; ứng dụng nhiều ghi chú nên dùng Room như mục 9. Các dependency cần có trong dự án, với phiên bản phù hợp cấu hình Android Studio/Gradle hiện tại.

Tạo dự án **Empty Activity** dùng Compose, sau đó đặt mã dưới vào **MainActivity.kt** và thay **package** theo dự án.

~~~kotlin
package com.example.uifeedback

import android.content.Context
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.repeatOnLifecycle
import androidx.lifecycle.viewModelScope
import java.io.File
import java.io.IOException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

// Lưu một ghi chú cho bài demo; không cần quyền truy cập bộ nhớ ngoài.
class LocalNoteRepository(context: Context) {
    private val noteFile =
        File(context.applicationContext.filesDir, "last-note.txt")

    suspend fun read(): String? = withContext(Dispatchers.IO) {
        if (noteFile.exists()) {
            noteFile.readText(Charsets.UTF_8)
        } else {
            null
        }
    }

    suspend fun save(text: String) = withContext(Dispatchers.IO) {
        noteFile.writeText(text, Charsets.UTF_8)
    }
}

// State dùng để vẽ lại màn hình, không phải một hàng đợi Snackbar.
data class EditorUiState(
    val text: String = "",
    val loading: Boolean = true,
    val saving: Boolean = false,
    val status: String = "Đang tải ghi chú..."
)

// Hiệu ứng ngắn hạn, không cần replay cho collector mới.
sealed interface EditorEvent {
    data class ShowSnackbar(val message: String) : EditorEvent
}

class EditorViewModel(
    private val repository: LocalNoteRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(EditorUiState())
    val uiState: StateFlow<EditorUiState> = _uiState.asStateFlow()

    private val _events = MutableSharedFlow<EditorEvent>(replay = 0)
    val events: SharedFlow<EditorEvent> = _events.asSharedFlow()

    init {
        viewModelScope.launch {
            try {
                val restored = repository.read()
                _uiState.value = EditorUiState(
                    text = restored.orEmpty(),
                    loading = false,
                    status = if (restored == null) {
                        "Chưa có ghi chú được lưu."
                    } else {
                        "Đã khôi phục ghi chú trên thiết bị."
                    }
                )
            } catch (error: IOException) {
                _uiState.update {
                    it.copy(
                        loading = false,
                        status = "Không đọc được ghi chú cũ. " +
                            "Hãy kiểm tra bộ nhớ thiết bị."
                    )
                }
            }
        }
    }

    fun onTextChanged(value: String) {
        _uiState.update { current ->
            if (current.loading || current.saving) current
            else current.copy(
                text = value,
                status = "Bản nháp đang chỉnh sửa, chưa lưu."
            )
        }
    }

    fun save() {
        val current = _uiState.value
        if (current.loading || current.saving || current.text.isBlank()) {
            return
        }

        // Đánh dấu đang lưu trước khi launch: tránh double tap tạo hai job.
        val snapshot = current.text
        _uiState.value = current.copy(
            saving = true,
            status = "Đang lưu ghi chú..."
        )

        viewModelScope.launch {
            try {
                repository.save(snapshot)
                // Chỉ thông báo thành công sau khi lệnh ghi hoàn tất.
                _uiState.update {
                    it.copy(
                        saving = false,
                        status = "Đã lưu ghi chú vào thiết bị."
                    )
                }
                _events.emit(
                    EditorEvent.ShowSnackbar("Đã lưu ghi chú")
                )
            } catch (error: IOException) {
                _uiState.update {
                    it.copy(
                        saving = false,
                        status = "Lưu thất bại. Nội dung vẫn " +
                            "trong màn hình; hãy thử lại."
                    )
                }
                _events.emit(
                    EditorEvent.ShowSnackbar("Không lưu được ghi chú")
                )
            }
        }
    }
}

class EditorVmFactory(
    private val repository: LocalNoteRepository
) : ViewModelProvider.Factory {
    @Suppress("UNCHECKED_CAST")
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        require(modelClass.isAssignableFrom(EditorViewModel::class.java))
        return EditorViewModel(repository) as T
    }
}

class MainActivity : ComponentActivity() {
    private val editorViewModel: EditorViewModel by viewModels {
        EditorVmFactory(LocalNoteRepository(applicationContext))
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                EditorScreen(editorViewModel)
            }
        }
    }
}

@Composable
private fun EditorScreen(viewModel: EditorViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val snackbarHostState = remember { SnackbarHostState() }
    val lifecycleOwner = LocalLifecycleOwner.current

    // Chỉ nhận sự kiện khi màn hình STARTED trở lên.
    // Sau xoay, collector mới KHÔNG nhận lại SharedFlow event cũ.
    LaunchedEffect(viewModel, lifecycleOwner, snackbarHostState) {
        lifecycleOwner.lifecycle.repeatOnLifecycle(
            Lifecycle.State.STARTED
        ) {
            viewModel.events.collect { event ->
                when (event) {
                    is EditorEvent.ShowSnackbar -> {
                        snackbarHostState.showSnackbar(event.message)
                    }
                }
            }
        }
    }

    Scaffold(
        snackbarHost = { SnackbarHost(snackbarHostState) }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Ghi chú của tôi",
                style = MaterialTheme.typography.headlineSmall
            )

            OutlinedTextField(
                value = state.text,
                onValueChange = viewModel::onTextChanged,
                label = { Text("Nội dung ghi chú") },
                enabled = !state.loading && !state.saving,
                minLines = 3,
                modifier = Modifier.fillMaxWidth()
            )

            Button(
                onClick = viewModel::save,
                enabled = !state.loading &&
                    !state.saving &&
                    state.text.isNotBlank()
            ) {
                Text(if (state.saving) "Đang lưu..." else "Lưu ghi chú")
            }

            if (state.saving) {
                CircularProgressIndicator()
            }

            // Dòng trạng thái là thông tin có thể xem lại sau xoay,
            // không phải lệnh yêu cầu hiển thị Snackbar.
            Text(text = state.status)
        }
    }
}
~~~

### 6.1. Repository: dữ liệu nằm trong file, không nằm trong Snackbar

**LocalNoteRepository** đọc/ghi vào **filesDir** trên **Dispatchers.IO**. Mục đích là cho phép mở lại ứng dụng và thấy dữ liệu đã ghi, dù ViewModel trước đó không còn. Khi thay bằng **Room**, repository có thể dùng DAO để thực hiện giao dịch, rồi ViewModel quan sát dữ liệu qua Flow.

**Giới hạn demo:** **File.writeText** không cung cấp cơ chế cập nhật nguyên tử trong tình huống process bị dừng đúng lúc đang ghi. Với dữ liệu nghiệp vụ thực tế, dùng Room/giao dịch hoặc cơ chế ghi file an toàn thích hợp; không coi việc chỉ gửi một Snackbar là bằng chứng dữ liệu đã được lưu bền vững.

### 6.2. ViewModel: kết quả nghiệp vụ đi vào state trước

Trong **save()**, ViewModel chặn lệnh lưu mới khi **saving = true**, giữ một snapshot nội dung và gọi repository. Nếu lưu hoàn tất, **uiState.status** chuyển sang **Đã lưu ghi chú vào thiết bị**, sau đó mới phát **ShowSnackbar**. Nếu thao tác ghi bị lỗi I/O, UI state ghi nhận lỗi và cũng có thể phát Snackbar cảnh báo.

**ViewModel** được giữ qua tái tạo Activity do thay đổi cấu hình theo cơ chế thông thường của Android. Vì vậy một lệnh **save()** đã khởi chạy không cần tự chạy lại do xoay. Tuy nhiên, ViewModel **không sống mãi** qua việc task kết thúc hoặc tiến trình bị kill; dữ liệu quan trọng phải được lưu bền vững.

Khi màn hình nhập đang gửi lệnh lưu, ví dụ tạm **khóa TextField** để tránh việc trạng thái “Đã lưu” nói về bản snapshot cũ trong khi người dùng đã sửa tiếp. Với ứng dụng cần cho phép tiếp tục gõ lúc đang lưu, phải quản lý phiên bản bản nháp, trạng thái dirty và thứ tự ghi có chủ đích.

### 6.3. StateFlow: sau xoay vẫn vẽ đúng trạng thái

**collectAsStateWithLifecycle()** chuyển state từ ViewModel thành dữ liệu Compose quan sát theo vòng đời. Khi Activity mới được tạo sau xoay, UI có thể nhận **loading**, **saving**, **text** và **status** hiện tại.

Điều này **không được coi là phát lặp sự kiện**. Dòng văn bản **Đã lưu ghi chú vào thiết bị** tồn tại trong UI là **trạng thái hữu ích**, không phải một yêu cầu trình bày Snackbar mới.

### 6.4. SharedFlow(replay = 0): không phát lại sự kiện cũ

Sau khi Snackbar đã được phát qua **events**, collector mới tạo sau xoay **không nhận lại** event đó từ replay cache. Mỗi request hiển thị kết quả chỉ được gửi từ hàm **save()** sau khi lệnh nghiệp vụ hoàn tất.

Nếu kết quả lưu được phát **đúng lúc màn hình đang STOPPED/không có collector**, SharedFlow với **replay = 0** có thể **không trình bày Snackbar**. Đây là đặc tính có chủ ý: **state.status** vẫn tồn tại để người dùng kiểm tra kết quả khi quay lại. Không tăng **replay = 1** chỉ để tránh mất sự kiện, vì làm như vậy có thể tạo lại vấn đề thông báo lặp.

### 6.5. repeatOnLifecycle: chỉ thu thập khi giao diện phù hợp

**repeatOnLifecycle(STARTED)** khởi chạy phần thu thập khi lifecycle đạt STARTED và hủy collector khi xuống dưới mức đó. Điều này giúp không dùng Snackbar để phát phản hồi trong khi màn hình ở nền.

Khi thiết bị xoay, Activity cũ dừng/hủy, collector cũ bị hủy; Activity mới bắt đầu collector mới. **SharedFlow không có replay** nên không tự gửi lại thông báo thành công cũ. **SnackbarHostState** mới cũng không có hàng đợi hiển thị của composition cũ.

**Lưu ý kỹ thuật:** **SnackbarHostState.showSnackbar()** là lời gọi suspend và có thể bị hủy khi lifecycle ngừng. Người dùng có thể chỉ kịp thấy một phần thời lượng Snackbar trước lúc xoay. Mẫu này ưu tiên **không lặp thông báo** thay vì hứa rằng mọi Snackbar đều được xem đủ thời lượng.

## 7. Chạy và kiểm thử trên thiết bị

### 7.1. Lần lưu thông thường

1. Chạy ứng dụng bằng Android Studio trên thiết bị hoặc Android Emulator.
2. Nhập **“Ôn ViewModel và Flow”**, nhấn **Lưu ghi chú**.
3. Quan sát nút đổi trạng thái trong lúc lưu.
4. Sau khi lệnh ghi thành công, dòng kết quả dưới nút đổi thành **“Đã lưu ghi chú vào thiết bị.”**
5. Snackbar **“Đã lưu ghi chú”** được yêu cầu hiển thị một lần cho thao tác này nếu màn hình đang thu thập event.

### 7.2. Xoay sau khi thông báo đã hiển thị

1. Nhấn Lưu và chờ thấy Snackbar.
2. Xoay thiết bị dọc → ngang → dọc.
3. Kiểm tra nội dung TextField và dòng trạng thái.
4. Xác nhận **không có yêu cầu Snackbar mới chỉ do xoay**.
5. Không nhấn Lưu lần nữa trong quá trình này; nếu nhấn, đó là một thao tác nghiệp vụ mới và có thể tạo thông báo mới hợp lệ.

### 7.3. Xoay trong lúc đang lưu

Để dễ tạo tình huống này, **chỉ trong bản thử nghiệm**, có thể thêm một khoảng trì hoãn trước thao tác lưu ở repository:

~~~kotlin
// Thêm import kotlinx.coroutines.delay, chỉ dùng khi thử nghiệm.
suspend fun save(text: String) = withContext(Dispatchers.IO) {
    delay(2_000L)
    noteFile.writeText(text, Charsets.UTF_8)
}
~~~

Với mã thử này:

1. Nhấn **Lưu ghi chú**.
2. Xoay khi UI đang hiển thị **Đang lưu...**.
3. Đợi thao tác hoàn tất.
4. Nếu Activity mới đã ở trạng thái STARTED vào thời điểm event phát, Snackbar có thể xuất hiện một lần trên màn hình mới.
5. Nếu event được phát trong khoảng không có collector, Snackbar có thể không xuất hiện, **nhưng dòng status phải phản ánh kết quả**.

Đừng dùng việc “không thấy Snackbar” làm kết luận lưu thất bại. Kiểm tra lại ghi chú từ repository hoặc đóng/mở ứng dụng sau khi lưu hoàn tất.

### 7.4. Nhấn Lưu liên tục

Thử nhấn nút Lưu nhiều lần nhanh. ViewModel đặt **saving = true** trước khi tạo coroutine, và Compose vô hiệu nút lúc đang lưu. Vì vậy các lần nhấn trong khi một lần lưu đang thực hiện không nên tạo thêm những lệnh ghi chồng nhau.

Sau khi lưu hoàn tất, nếu người dùng **chủ động nhấn Lưu thêm lần nữa**, đó là một yêu cầu mới. Việc thông báo kết quả cho yêu cầu mới **không phải lỗi replay do xoay**. Ứng dụng thật có thể chọn không cho lưu lại khi bản nháp không đổi hoặc dùng ID giao dịch để bỏ yêu cầu trùng.

### 7.5. Nhấn Home, quay lại và khởi động phiên mới

Nhấn Home rồi quay lại sau khi lưu: Snackbar có thể đã hết thời lượng hoặc bị hủy theo lifecycle, còn dòng trạng thái vẫn cho biết kết quả cuối.

Vuốt ứng dụng khỏi Recents hoặc kết thúc process rồi mở lại: ViewModel mới được tạo và repository đọc file ghi chú; giá trị dữ liệu được khôi phục, **không có lý do phát lại Snackbar của phiên cũ**. Đừng nhầm thao tác này với xoay màn hình; ViewModel không được bảo đảm tồn tại sau khi task/process kết thúc.

## 8. Bảng kiểm kết quả và các cạnh tranh thời gian

| Tình huống | Kết quả nghiệp vụ | Snackbar | Điều cần kiểm chứng |
| --- | --- | --- | --- |
| Một lần nhấn Lưu, màn hình đang STARTED | Lưu thành công/thất bại theo repository. | Có thể xuất hiện một lần. | Không có hai yêu cầu phát cho cùng một kết quả. |
| Xoay **sau** khi Snackbar đã được phát | Không tự lưu thêm. | **Không replay** do Collector mới. | State vẫn đúng, không phát lại event cũ. |
| Xoay **trước** khi lưu hoàn tất | Job của ViewModel có thể tiếp tục qua đổi cấu hình. | Có thể có hoặc không, tùy lúc collector hoạt động. | Kết quả lưu vẫn hiện trong state. |
| Màn hình đang STOPPED khi lưu xong | Repository có kết quả. | Có thể không được nhận. | Khi quay lại, status không biến mất. |
| Nhấn Lưu liên tục khi đang saving | Chỉ một lệnh tại thời điểm đang lưu. | Không sinh do những lần nhấn bị chặn. | ViewModel có guard, nút bị khóa. |
| Chủ động nhấn Lưu lần thứ hai sau khi kết thúc | Có lệnh nghiệp vụ mới. | Có thông báo mới là hợp lệ. | Phân biệt tương tác thật với replay. |
| Process bị kết thúc sau khi ghi | Dữ liệu đã ghi trong file/Room còn theo cơ chế lưu. | Không khôi phục thông báo cũ. | Repository đọc được dữ liệu, ViewModel cũ không còn. |
| Ghi lỗi I/O | Không được báo đã lưu thành công. | Có thể có thông báo lỗi; nếu mất thì vẫn còn status lỗi. | Nội dung đang nhập và khả năng thử lại. |

**Kết luận kiểm thử phải dựa trên sự kiện thực tế:** số lần gọi **save()** khác với số lần Compose recompose; số lần phát **SharedFlow** khác với thời lượng Snackbar được nhìn thấy. Khi cần ghi log, dùng dữ liệu thử nghiệm, log mã hành động/trạng thái chứ không đưa nội dung ghi chú cá nhân vào log phát hành.

## 9. Kết hợp Room, Flow và WorkManager trong ứng dụng sổ tay thật

Ví dụ trên ghi một file để dễ kiểm tra. Trong ứng dụng dùng **Room**, repository thường có DAO cho ghi chú:

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val text: String
)

@Dao
interface NoteDao {
    @Insert
    suspend fun insert(note: NoteEntity): Long

    @Query("SELECT * FROM notes ORDER BY id DESC")
    fun observeNotes(): Flow<List<NoteEntity>>
}
~~~

Đây là DAO minh họa; để chạy cần cấu hình **RoomDatabase**, dependencies và phần sinh mã Room thích hợp. Repository có thể gọi **insert()**, nhận ID, sau đó ViewModel cập nhật state kết quả.

~~~text
Compose onClick
      │
      ▼
ViewModel.save()
      │
      ▼
Repository → Room.insert()
      │
      ├── Thành công
      │      ├── StateFlow cập nhật: noteId, "Đã lưu"
      │      └── SharedFlow: ShowSnackbar
      │
      └── Thất bại
             ├── StateFlow cập nhật: lỗi, có thể thử lại
             └── SharedFlow: ShowSnackbar lỗi (best-effort)

Room.observeNotes() → Flow → ViewModel → danh sách Compose
~~~

**Room/Flow** không trực tiếp sinh Snackbar. Flow dữ liệu có thể phát lại danh sách khi Activity quay lại; điều đó là **phát lại state dữ liệu hợp lệ**, không phải tín hiệu tự phát một thông báo “Đã lưu” mới. Đừng đặt **showSnackbar("Đã lưu")** bên trong mỗi lần collect danh sách từ Room.

### Công việc đồng bộ nền với WorkManager

Một WorkManager Worker có thể đồng bộ các ghi chú đã lưu khi có mạng. Trạng thái **ENQUEUED/RUNNING/SUCCEEDED/FAILED** của công việc là **dữ liệu trạng thái công việc**; màn hình có thể quan sát nó qua API phù hợp.

Nếu muốn **chỉ thông báo khi một công việc chuyển trạng thái lần đầu**, bạn phải nhận diện **ID công việc và lần chuyển trạng thái đã xử lý**, không chỉ hiển thị Snackbar mỗi lần mở màn hình mà thấy trạng thái **SUCCEEDED**. Với thông tin đồng bộ quan trọng, hãy giữ một kết quả trong repository/UI state hoặc cơ chế lưu nhận trạng thái bền vững; snackbar chỉ là phản hồi phụ.

**Không đồng nhất “màn hình không nhận Snackbar” với “Worker không chạy”.** Background work và UI event có vòng đời khác nhau.

## 10. Những lựa chọn khác và đánh đổi

### 10.1. Nếu ứng dụng bắt buộc trình bày thông báo sau khi quay lại?

Một thông báo quan trọng như **“Cần xác nhận thay đổi tài khoản”** không nên bị bỏ lỡ chỉ vì không có collector ở thời điểm phát. Khi đó **SharedFlow(replay = 0)** không phải cơ chế duy nhất phù hợp.

Có thể mô hình hóa một **pending notice** trong UI state:

~~~kotlin
data class PendingNotice(
    val id: Long,
    val message: String
)

data class SomeUiState(
    val pendingNotice: PendingNotice? = null
)

// ViewModel cung cấp:
// fun markNoticeHandled(id: Long)
// UI nhận notice, xử lý và gọi markNoticeHandled đúng ID.
~~~

Khi trạng thái có **pendingNotice**, màn hình mới vẫn thấy nội dung chưa được xử lý. Sau khi UI xác nhận bằng ID, ViewModel xóa nó khỏi state. Điều này cho phép ứng dụng lựa chọn rõ ràng chính sách:

- **Đánh dấu đã nhận trước khi trình bày Snackbar:** giảm nguy cơ phát lặp sau xoay nhưng có thể mất thông báo nếu màn hình bị hủy ngay sau đánh dấu.
- **Đánh dấu sau khi Snackbar hoàn tất:** giảm nguy cơ bỏ sót nhưng có thể phát lại khi xoay trong lúc Snackbar đang hiển thị.
- **Đặt nội dung quan trọng thành một thông báo hiển thị lâu dài hoặc một màn hình yêu cầu xác nhận:** phù hợp hơn nếu người dùng **bắt buộc** phải nhận và phản hồi.

Không có một cờ Boolean trong Compose bảo đảm đồng thời **“không bao giờ lặp”** và **“không bao giờ mất”** dưới mọi gián đoạn vòng đời. Muốn tính chất mạnh hơn, cần thiết kế quy trình xác nhận bền vững, ID sự kiện và chính sách xử lý nhất quán.

### 10.2. Channel có giải quyết hoàn toàn không?

Một số mã dùng:

~~~kotlin
private val events = Channel<UiEvent>(Channel.BUFFERED)
val eventFlow = events.receiveAsFlow()
~~~

Đây là mô hình **hàng đợi** khác với SharedFlow broadcast. Nó có thể hữu ích cho một consumer nhưng không tự bảo đảm UI đã **thật sự hiển thị** thông báo chỉ vì một collector đã nhận phần tử. Collector có thể bị hủy ngay sau khi nhận, trước lúc hiệu ứng được thực hiện.

Do đó **Channel không phải thuốc chữa tuyệt đối** cho bài toán giao một thông báo chính xác một lần qua vòng đời UI. Hãy chọn công cụ dựa trên hành vi mong muốn và luôn giữ dữ liệu nghiệp vụ ở state/kho lưu trữ phù hợp.

### 10.3. Tại sao không dùng SharedFlow replay = 1 rồi resetReplayCache?

Khi dùng **replay = 1**, collector mới sau xoay có thể nhận lại event thành công cũ trước khi cache được xóa. Xóa cache thủ công thêm một quy trình tiêu thụ và cạnh tranh thời gian, dễ làm phức tạp luồng code. Nếu mục tiêu chỉ là Snackbar không phát lại, **replay = 0** đơn giản hơn; nếu yêu cầu giữ thông báo chưa xử lý, hãy mô hình hóa rõ ràng như **pendingNotice**.

## 11. Các sai lầm phổ biến

### Sai lầm 1 — Dùng Boolean thành công làm lệnh Snackbar

~~~kotlin
data class UiState(
    val showSuccessSnackbar: Boolean = false
)
~~~

Nếu cờ vẫn true sau khi thông báo đã xuất hiện, màn hình mới có thể tiếp tục xử lý nó như yêu cầu mới. **Sửa:** phân biệt **status đã lưu** với **event hiển thị Snackbar**, hoặc định nghĩa một cơ chế acknowledge cho lệnh chưa xử lý.

### Sai lầm 2 — Reset toàn bộ state khi muốn tắt Snackbar

Đặt lại UI state thành **Idle** chỉ để không lặp Snackbar có thể làm mất trạng thái **đã lưu**, lỗi cần xử lý hoặc dữ liệu màn hình. **Sửa:** tiêu thụ riêng event; giữ kết quả nghiệp vụ cần thiết.

### Sai lầm 3 — Đặt lệnh lưu trong thân @Composable

~~~kotlin
@Composable
fun IncorrectEditor(viewModel: EditorViewModel) {
    viewModel.save() // Có thể gọi lại khi composition thực thi.
}
~~~

**Sửa:** gọi qua callback **onClick** hoặc một thao tác nghiệp vụ được điều phối rõ. Recomposition không phải sự kiện người dùng đồng ý lưu lần nữa.

### Sai lầm 4 — Thu thập event không theo lifecycle

Nếu một collector vẫn xử lý hiệu ứng khi giao diện không còn thích hợp, Snackbar có thể bị tiêu thụ lúc ở nền. **Sửa:** thu thập theo lifecycle, ví dụ **repeatOnLifecycle(STARTED)**; chấp nhận rằng event không replay có thể bị bỏ qua và giữ trạng thái kết quả ở nguồn phù hợp.

### Sai lầm 5 — Đổi replay thành 1 để “không mất thông báo”

Với SharedFlow replay = 1, collector mới nhận event trước đó, nên bạn có thể đưa lỗi phát lặp quay trở lại. **Sửa:** xác định yêu cầu sản phẩm là **best-effort transient feedback** hay **durable pending notification**.

### Sai lầm 6 — Snackbar được dùng thay cho xác nhận lưu

Nếu repository chưa ghi xong mà ViewModel đã phát **“Đã lưu”**, một tiến trình bị kết thúc ngay sau đó có thể làm mất dữ liệu. **Sửa:** chuyển status sang thành công và phát sự kiện **sau** khi lệnh lưu hoàn thành; với thao tác ghi quan trọng, dùng cơ chế giao dịch phù hợp.

### Sai lầm 7 — Nhầm số lần collect với số lần thao tác

StateFlow phát trạng thái hiện tại khi một collector mới bắt đầu không có nghĩa người dùng đã nhấn Lưu thêm. **Sửa:** chỉ kích hoạt thao tác ghi khi có sự kiện rõ ràng, theo dõi ID lệnh nếu cần và thử xoay màn hình trong lúc xử lý.

## 12. Bài tập thực hành

### Bài 1 — Tìm lỗi phát lặp

Một ViewModel có **StateFlow<SaveStatus>**, cập nhật **Success** sau khi lưu. Composable dùng:

~~~kotlin
LaunchedEffect(status) {
    if (status == SaveStatus.Success) {
        snackbarHostState.showSnackbar("Đã lưu")
    }
}
~~~

Hãy giải thích tại sao xoay màn hình có thể làm Snackbar xuất hiện lại, dù **save()** không chạy lần nữa. Nêu hai hướng sửa: một hướng cho thông báo ngắn hạn, một hướng cho thông báo quan trọng không được bỏ lỡ.

### Bài 2 — Chọn state hay event

Phân loại các dữ liệu độc lập: **nội dung đang nhập**, **đang lưu**, **mã ghi chú đã lưu**, **Snackbar thành công**, **lỗi xác thực cần xử lý**, **yêu cầu mở màn hình chi tiết khi nhấn một nút**. Nêu dữ liệu nào phải còn ý nghĩa sau khi Activity được tạo lại.

### Bài 3 — Thử ba mốc xoay

Thêm trì hoãn demo 2 giây trước khi lưu. Kiểm thử:

1. Xoay trước khi lệnh lưu hoàn tất.
2. Xoay đúng lúc Snackbar vừa xuất hiện.
3. Xoay sau khi Snackbar biến mất.

Với mỗi trường hợp, ghi lại **status**, số lần thao tác lưu và số lần Snackbar được yêu cầu hiển thị. Giải thích tại sao có thể có một trường hợp **không thấy Snackbar nhưng state vẫn báo đã lưu**.

### Bài 4 — Thiết kế WorkManager completion

Ứng dụng đồng bộ ngoại tuyến bằng WorkManager; khi mở lại màn hình, công việc đã có trạng thái **SUCCEEDED**. Nếu cứ thấy SUCCEEDED là hiện Snackbar “Đã đồng bộ”, điều gì xảy ra sau mỗi lần xoay? Hãy đề xuất một cách nhận diện sự kiện hoàn tất mới, hoặc một cách trình bày trạng thái đồng bộ mà không cần Snackbar.

### Bài 5 — Quy tắc “đúng một lần”

Sản phẩm yêu cầu: **“Thông báo bảo mật phải được người dùng xác nhận, không thể mất vì xoay hoặc đóng ứng dụng.”** SharedFlow(replay = 0) có đủ không? Nếu không, hãy phác thảo một mô hình notice có ID, được lưu bền vững và chỉ đánh dấu hoàn tất sau xác nhận của người dùng.

### Gợi ý tự đối chiếu

- **Bài 1:** StateFlow giữ **Success**; khi composition mới xuất hiện, **LaunchedEffect** khởi chạy lại. Đối với Snackbar best-effort, dùng **SharedFlow(replay=0)** và collector theo lifecycle. Đối với notice quan trọng, dùng state/pending notice có acknowledge.
- **Bài 2:** nội dung, saving, mã bản ghi và lỗi cần xử lý thuộc state/nguồn dữ liệu. Snackbar là effect ngắn hạn. Điều hướng cần được điều phối theo yêu cầu người dùng và phải tránh phát lặp hoặc mất thao tác.
- **Bài 3:** lệnh lưu có thể tiếp tục qua xoay nhờ ViewModel; SharedFlow mới không replay event cũ. Trong khoảng không có collector, Snackbar có thể không được hiển thị; **status** là nơi xem kết quả.
- **Bài 4:** quan sát WorkInfo như state không đồng nghĩa yêu cầu thông báo một lần. Có thể lưu mốc trạng thái/ID công việc đã được thông báo, hoặc hiển thị dòng **Đã đồng bộ** không phải sự kiện.
- **Bài 5:** không. Thông báo bắt buộc phải xác nhận cần dữ liệu bền vững và cơ chế acknowledge có ID; Snackbar chỉ là cách thông báo bổ trợ, không phải bằng chứng đã xác nhận.

## 13. Ghi nhớ

**Kết quả của một thao tác và yêu cầu thông báo về kết quả là hai loại thông tin khác nhau.** **StateFlow** rất phù hợp để Compose dựng lại trạng thái sau xoay; chính đặc điểm giữ giá trị hiện tại này khiến nó không nên được coi là hàng đợi Snackbar chưa có chính sách tiêu thụ. **SharedFlow(replay = 0)** là một lựa chọn rõ ràng cho thông báo ngắn hạn không cần phát lại; đổi lại, sự kiện có thể bị bỏ lỡ khi không có collector.

Trong ứng dụng Kotlin và Jetpack Compose, hãy để ViewModel điều phối nghiệp vụ, repository/Room lưu dữ liệu, Flow cung cấp state, và Compose thu thập event phù hợp vòng đời. Khi có WorkManager đồng bộ lúc mất mạng, trạng thái đồng bộ cũng cần được quản lý riêng với phản hồi Snackbar. Kiểm thử xoay màn hình, nền/foreground, lỗi I/O và thời điểm hoàn tất bất đồng bộ trước khi đánh giá hiệu năng, khả năng phục hồi và phát hành ứng dụng qua Google Play.
