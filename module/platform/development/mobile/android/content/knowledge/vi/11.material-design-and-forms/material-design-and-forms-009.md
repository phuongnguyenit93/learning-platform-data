# Giữ bản nháp khi người dùng rời biểu mẫu chưa hoàn tất

> **Chương:** Material và biểu mẫu  
> **Ngữ cảnh:** Ứng dụng Android được xây dựng bằng Kotlin và Jetpack Compose có biểu mẫu tạo ghi chú gồm tiêu đề và nội dung. Người dùng có thể nhấn Back, đổi màn hình, chuyển ứng dụng xuống nền hoặc gặp tình huống hệ thống tạo lại Activity. Bài học hướng dẫn thiết kế trải nghiệm giữ bản nháp, chọn cơ chế lưu phù hợp và kiểm tra rằng dữ liệu người dùng nhập không bị mất ngoài ý muốn.

## 1. Mục tiêu bài học

Sau bài thực hành, bạn có thể:

1. Phân biệt **giá trị đang nhập trong UI**, **bản nháp đã ghi xuống bộ nhớ** và **bản ghi đã gửi/đăng thành công**.
2. Giải thích giới hạn của **remember**, **rememberSaveable**, **ViewModel**, **SavedStateHandle**, **DataStore** và **Room** khi người dùng rời biểu mẫu.
3. Xây dựng biểu mẫu Material 3 với **OutlinedTextField**, trạng thái lưu nháp và hộp thoại xác nhận khi rời.
4. Tự động lưu nháp sau một khoảng ngừng nhập, đồng thời **ghi hoàn tất trước khi điều hướng** khi người dùng chọn “Lưu nháp và thoát”.
5. Tránh ghi đè bản nháp do quá trình khôi phục hoặc các thao tác lưu bất đồng bộ cạnh tranh.
6. Kiểm thử đổi cấu hình, nhấn Back, nhấn Home, vuốt khỏi Recents, tạo lại process và lỗi lưu dữ liệu; nêu rõ trường hợp nào không thể cam kết giữ mọi ký tự.

**Sản phẩm thực hành:** một màn hình tạo ghi chú chưa xuất bản, có thể nhập hai trường, tự lưu bản nháp nhỏ xuống **DataStore Preferences**, khôi phục khi mở lại, và cho phép lưu hoặc bỏ bản nháp khi rời biểu mẫu. Với ứng dụng nhiều biểu mẫu hoặc nhiều ghi chú, bài học cũng chỉ rõ khi nào chuyển sang **Room**.

## 2. Một biểu mẫu có ít nhất ba trạng thái dữ liệu

Khi người dùng đang gõ tiêu đề “Kế hoạch học Kotlin”, ba khái niệm dưới đây không đồng nhất:

| Trạng thái | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Đang nhập** (*editing state*) | Ô tiêu đề vừa được sửa thêm một ký tự. | Giá trị mới có trong UI state, chưa chắc đã được ghi xuống bộ nhớ. |
| **Đã lưu bản nháp** (*persisted draft*) | Tiêu đề và nội dung đã được DataStore/Room xác nhận lưu thành công. | Dữ liệu có thể tải lại khi tạo phiên giao diện mới; chưa phải ghi chú đã xuất bản. |
| **Đã hoàn tất biểu mẫu** (*submitted/published*) | Người dùng nhấn Tạo ghi chú và repository thêm bản ghi chính thức thành công. | Hoàn thành nghiệp vụ; lúc này mới nên xóa bản nháp tương ứng theo chính sách ứng dụng. |

Điều quan trọng nhất là **chỉ thông báo “Đã lưu” sau khi thao tác lưu bền vững thật sự hoàn tất**. Nếu vừa phát một coroutine để lưu mà chưa chờ kết quả, một thao tác thoát quá nhanh có thể khiến người dùng tưởng bản nháp đã an toàn.

### Tình huống dẫn đến mất dữ liệu

~~~text
Người dùng nhập biểu mẫu
            │
            ├── Chỉ có giá trị trong Compose state
            │       └── Rời task / process kết thúc
            │                └── Có thể mất nội dung
            │
            └── Dữ liệu đã lưu bằng DataStore/Room
                    └── Mở lại màn hình
                             └── Đọc bản nháp
                                      └── Tiếp tục nhập
~~~

**Rời biểu mẫu** không chỉ là một trường hợp. Nhấn nút điều hướng trong ứng dụng, nút Back hệ thống, Home, chuyển ứng dụng, đóng task ở Recents, xoay màn hình và hệ thống kết thúc tiến trình có cơ chế khác nhau. Một giải pháp đúng phải xác định những kịch bản muốn hỗ trợ, thay vì gắn việc lưu vào một callback tưởng là luôn chạy.

## 3. Chọn cơ chế giữ bản nháp theo vòng đời

| Cơ chế | Phạm vi phù hợp | Có nên coi là bản nháp bền vững? |
| --- | --- | --- |
| **remember** | State chỉ cần khi composable còn trong composition. | **Không.** Khi composable bị loại, state có thể mất. |
| **rememberSaveable** | Chuỗi, lựa chọn và UI state nhỏ có thể lưu qua cơ chế saved instance state. | **Không.** Có thể khôi phục sau một số lần tái tạo Activity/process, nhưng không cam kết sau thao tác kết thúc task hay khi không có saved state thích hợp. |
| **ViewModel** | Quản lý state/sự kiện màn hình, sống qua một số thay đổi cấu hình. | **Không.** ViewModel không phải kho bền vững sau khi task/process bị hủy. |
| **SavedStateHandle** | State nhỏ của ViewModel cần hỗ trợ khôi phục theo saved instance state. | **Không.** Không thay cơ sở dữ liệu hoặc nơi lưu tệp bền vững. |
| **DataStore** | Một lượng nhỏ dữ liệu có cấu trúc đơn giản; ví dụ bản nháp văn bản của **một** biểu mẫu. | **Có thể.** Phù hợp ví dụ đơn giản, với việc kiểm tra và xử lý lỗi ghi. |
| **Room** | Nhiều bản nháp theo ID, quan hệ dữ liệu, truy vấn, nhiều màn hình và giao dịch. | **Có.** Phù hợp phần lớn ứng dụng ghi chú có dữ liệu nghiệp vụ phức tạp. |

**Quy tắc:** **rememberSaveable** và **SavedStateHandle** chủ yếu giúp **khôi phục UI**; **DataStore/Room** giúp **lưu dữ liệu người dùng**. Bạn có thể dùng cả hai nhóm: UI phản hồi ngay khi gõ, còn bản nháp được ghi xuống nơi lưu bền vững sau đó.

### Vì sao không lưu trong onDestroy()?

Android không bảo đảm **onDestroy()** được gọi trước khi tiến trình bị hệ thống kết thúc. Tương tự, **onStop()** không phải tín hiệu duy nhất hoặc đáng tin cậy để bắt đầu một tác vụ ghi kéo dài. **BackHandler** có thể chặn thao tác Back trong phạm vi Compose, nhưng **không chặn** Home, vuốt task khỏi Recents, ứng dụng bị crash hay tiến trình kết thúc đột ngột.

Vì vậy, nên kết hợp:

- **Lưu tự động trong lúc người dùng còn đang nhập** để giảm phần có nguy cơ mất.
- **Lưu và chờ hoàn tất trước khi điều hướng** đối với thao tác rời biểu mẫu mà ứng dụng kiểm soát được.
- **Khôi phục từ kho bền vững khi mở lại**, thay vì kỳ vọng ViewModel hoặc composition cũ còn tồn tại.

## 4. Thiết kế trải nghiệm Material 3 trước khi viết mã

Biểu mẫu tạo ghi chú có hai trường **Tiêu đề** và **Nội dung**. Ứng dụng nên thể hiện trạng thái lưu bằng chữ rõ ràng, gần phần thao tác:

~~~text
┌──────────────────────────────────────┐
│ Tạo ghi chú                          │
│                                      │
│ Tiêu đề                              │
│ ┌──────────────────────────────────┐ │
│ │ Kế hoạch học Android             │ │
│ └──────────────────────────────────┘ │
│                                      │
│ Nội dung                             │
│ ┌──────────────────────────────────┐ │
│ │ Ôn Compose và ViewModel...       │ │
│ └──────────────────────────────────┘ │
│                                      │
│ Có thay đổi chưa được lưu            │
│                                      │
│ [ Rời biểu mẫu ]                     │
└──────────────────────────────────────┘

Khi người dùng rời lúc chưa lưu xong:

┌──────────────────────────────────────┐
│ Rời biểu mẫu?                        │
│ Nội dung đang nhập có thể chưa       │
│ được ghi xuống thiết bị.             │
│                                      │
│ [Tiếp tục] [Bỏ nháp] [Lưu và thoát]  │
└──────────────────────────────────────┘
~~~

Lời nhắc cần tương ứng với dữ liệu thực tế. Nếu bản nháp đã lưu xong, điều hướng có thể diễn ra ngay mà không cần liên tục hỏi lại người dùng. Nếu lưu thất bại, cần giữ màn hình hiện tại và cho người dùng thử lại hoặc tự quyết định bỏ bản nháp.

**Tách hai hành động:** “Lưu nháp” chỉ ghi dữ liệu đang nhập; “Đăng/Tạo ghi chú” phải thực hiện kiểm tra nghiệp vụ, lưu bản ghi chính thức và xác nhận thành công. Không xóa bản nháp chỉ vì người dùng nhấn nút gửi mà lệnh gửi còn đang chạy.

## 5. Chuẩn bị dự án và mô hình dữ liệu

Tạo dự án **Empty Activity** với Kotlin, Jetpack Compose và Material 3 trên Android Studio. Giữ dependency Compose/Activity/Lifecycle phù hợp với mẫu của dự án và bổ sung thư viện **DataStore Preferences** cùng **Lifecycle Runtime Compose** để dùng **collectAsStateWithLifecycle()**. Không sao chép một số phiên bản thư viện cũ khi chưa so với cấu hình Android/Gradle hiện tại.

Ví dụ này dùng **một bản nháp duy nhất**: nếu sản phẩm có nhiều ghi chú nháp theo mã, hãy dùng Room ở mục 9. Để tập trung vào vòng đời, chúng ta chưa kết nối API và chưa có chức năng xuất bản. Mã dưới đây đặt trong **MainActivity.kt** để dễ thực hành; khi phát triển thật, nên chia repository, ViewModel và UI thành các tệp riêng.

Mô hình giá trị:

~~~kotlin
data class DraftFields(
    val title: String = "",
    val body: String = ""
)

data class EditorUiState(
    val fields: DraftFields = DraftFields(),
    val loading: Boolean = true,
    val saving: Boolean = false,
    val saved: Boolean = true,
    val loadError: String? = null,
    val saveError: String? = null
)
~~~

- **fields** chứa giá trị màn hình đang hiển thị.
- **loading** giúp ngăn người dùng sửa dữ liệu trước khi khôi phục bản nháp. Nếu không chờ đọc, một giá trị mặc định rỗng có thể vô tình ghi đè dữ liệu cũ.
- **saved** cho biết các trường hiện tại đã được xác nhận ghi thành công hoặc không có thay đổi mới.
- **saving** dùng để khóa thao tác rời/lưu trùng trong lúc đang yêu cầu lưu có kiểm soát.
- **loadError** và **saveError** tách lỗi khôi phục khỏi lỗi ghi, để không xóa nhầm dữ liệu cũ khi đọc thất bại.

## 6. Ví dụ hoàn chỉnh: tự động lưu và khôi phục bản nháp

Thay dòng **package** dưới đây cho đúng package của dự án rồi đưa các phần mã trong khối này vào cùng **MainActivity.kt**. Trong dự án thực tế, Kotlin cho phép tách các lớp ra nhiều tệp trong cùng package mà không đổi cách hoạt động.

~~~kotlin
package com.example.notedraft

import android.content.Context
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import java.io.IOException
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

// Một DataStore được tạo qua delegate ở cấp tệp.
private val Context.noteDraftStore by preferencesDataStore(
    name = "note_draft"
)

data class DraftFields(
    val title: String = "",
    val body: String = ""
)

data class EditorUiState(
    val fields: DraftFields = DraftFields(),
    val loading: Boolean = true,
    val saving: Boolean = false,
    val saved: Boolean = true,
    val loadError: String? = null,
    val saveError: String? = null
)

private object DraftKeys {
    val title = stringPreferencesKey("draft_title")
    val body = stringPreferencesKey("draft_body")
}

class DraftRepository(context: Context) {
    private val appContext = context.applicationContext

    suspend fun read(): DraftFields {
        val preferences = appContext.noteDraftStore.data.first()
        return DraftFields(
            title = preferences[DraftKeys.title].orEmpty(),
            body = preferences[DraftKeys.body].orEmpty()
        )
    }

    suspend fun save(fields: DraftFields) {
        appContext.noteDraftStore.edit { preferences ->
            preferences[DraftKeys.title] = fields.title
            preferences[DraftKeys.body] = fields.body
        }
    }

    suspend fun clear() {
        appContext.noteDraftStore.edit { preferences ->
            preferences.remove(DraftKeys.title)
            preferences.remove(DraftKeys.body)
        }
    }
}

class DraftEditorViewModel(
    private val repository: DraftRepository
) : ViewModel() {
    private val _state = MutableStateFlow(EditorUiState())
    val state: StateFlow<EditorUiState> = _state.asStateFlow()

    private val writeMutex = Mutex()
    private var autoSaveJob: Job? = null

    init {
        reloadDraft()
    }

    fun reloadDraft() {
        // Chỉ dùng khi khởi tạo hoặc khi đọc lỗi;
        // không gọi giữa lúc người dùng đang sửa biểu mẫu.
        viewModelScope.launch {
            _state.update {
                it.copy(loading = true, loadError = null)
            }
            try {
                val restored = repository.read()
                _state.value = EditorUiState(
                    fields = restored,
                    loading = false,
                    saved = true
                )
            } catch (error: IOException) {
                _state.update {
                    it.copy(
                        loading = false,
                        loadError = "Không khôi phục được bản nháp."
                    )
                }
            }
        }
    }

    fun onTitleChanged(value: String) {
        updateFields { it.copy(title = value) }
    }

    fun onBodyChanged(value: String) {
        updateFields { it.copy(body = value) }
    }

    private fun updateFields(transform: (DraftFields) -> DraftFields) {
        val current = _state.value
        if (current.loading || current.loadError != null || current.saving) {
            return
        }

        val next = transform(current.fields)
        if (next == current.fields) return

        _state.value = current.copy(
            fields = next,
            saved = false,
            saveError = null
        )

        // Tránh ghi mỗi ký tự. Mỗi lần nhập mới hủy lịch cũ.
        autoSaveJob?.cancel()
        autoSaveJob = viewModelScope.launch {
            delay(650L)
            persistCurrent()
        }
    }

    // Khóa bảo đảm không có hai lệnh ghi của ViewModel chạy đồng thời.
    private suspend fun persistCurrent(): Boolean =
        writeMutex.withLock {
            val snapshot = _state.value.fields
            try {
                repository.save(snapshot)
                _state.update { current ->
                    if (current.fields == snapshot) {
                        current.copy(saved = true, saveError = null)
                    } else {
                        current.copy(saveError = null)
                    }
                }
                true
            } catch (error: IOException) {
                _state.update {
                    it.copy(
                        saved = false,
                        saveError = "Không lưu được. Hãy thử lại."
                    )
                }
                false
            }
        }

    fun saveAndLeave(onLeave: () -> Unit) {
        val current = _state.value
        if (current.loading || current.loadError != null || current.saving) {
            return
        }
        autoSaveJob?.cancel()
        viewModelScope.launch {
            _state.update { it.copy(saving = true) }
            val success = persistCurrent()
            _state.update { it.copy(saving = false) }
            if (success) onLeave()
        }
    }

    fun discardAndLeave(onLeave: () -> Unit) {
        val current = _state.value
        if (current.loading || current.loadError != null || current.saving) {
            return
        }
        autoSaveJob?.cancel()
        viewModelScope.launch {
            _state.update { it.copy(saving = true) }
            val success = writeMutex.withLock {
                try {
                    repository.clear()
                    true
                } catch (error: IOException) {
                    _state.update {
                        it.copy(saveError = "Không xóa được bản nháp.")
                    }
                    false
                }
            }
            _state.update { it.copy(saving = false) }
            if (success) onLeave()
        }
    }
}

class DraftEditorFactory(
    private val repository: DraftRepository
) : ViewModelProvider.Factory {
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        require(modelClass.isAssignableFrom(DraftEditorViewModel::class.java))
        @Suppress("UNCHECKED_CAST")
        return DraftEditorViewModel(repository) as T
    }
}

class MainActivity : ComponentActivity() {
    private val editorViewModel: DraftEditorViewModel by viewModels {
        DraftEditorFactory(DraftRepository(applicationContext))
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                DraftEditorScreen(
                    viewModel = editorViewModel,
                    onLeave = { finish() }
                )
            }
        }
    }
}

@Composable
fun DraftEditorScreen(
    viewModel: DraftEditorViewModel,
    onLeave: () -> Unit
) {
    val ui by viewModel.state.collectAsStateWithLifecycle()
    var showExitDialog by rememberSaveable { mutableStateOf(false) }

    if (ui.loading) {
        CircularProgressIndicator()
        return
    }

    val loadError = ui.loadError
    if (loadError != null) {
        Column(Modifier.padding(16.dp)) {
            Text(loadError)
            Button(onClick = viewModel::reloadDraft) {
                Text("Thử đọc lại")
            }
        }
        return
    }

    fun requestLeave() {
        if (ui.saved) {
            onLeave()
        } else {
            showExitDialog = true
        }
    }

    BackHandler {
        // Giữ chặn Back trong lúc thao tác ghi đang diễn ra;
        // nếu tắt BackHandler, Back mặc định có thể đóng Activity.
        if (!ui.saving) requestLeave()
    }

    Scaffold { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Tạo ghi chú",
                style = MaterialTheme.typography.headlineSmall
            )

            OutlinedTextField(
                value = ui.fields.title,
                onValueChange = viewModel::onTitleChanged,
                label = { Text("Tiêu đề") },
                supportingText = {
                    Text("Tiêu đề: " + ui.fields.title.length + "/80")
                },
                isError = ui.fields.title.length > 80,
                enabled = !ui.saving,
                singleLine = true,
                modifier = Modifier.fillMaxWidth()
            )

            OutlinedTextField(
                value = ui.fields.body,
                onValueChange = viewModel::onBodyChanged,
                label = { Text("Nội dung") },
                minLines = 4,
                enabled = !ui.saving,
                modifier = Modifier.fillMaxWidth()
            )

            Text(
                text = when {
                    ui.saving -> "Đang ghi bản nháp..."
                    ui.saveError != null -> ui.saveError.orEmpty()
                    ui.saved -> "Không có thay đổi chưa lưu."
                    else -> "Có thay đổi chưa được ghi xuống thiết bị."
                },
                color = if (ui.saveError != null) {
                    MaterialTheme.colorScheme.error
                } else {
                    MaterialTheme.colorScheme.onSurface
                }
            )

            Button(
                enabled = !ui.saving,
                onClick = { requestLeave() }
            ) {
                Text("Rời biểu mẫu")
            }
        }
    }

    if (showExitDialog) {
        AlertDialog(
            onDismissRequest = { showExitDialog = false },
            title = { Text("Rời biểu mẫu?") },
            text = {
                Text(
                    ui.saveError
                        ?: "Bạn có thay đổi chưa ghi xong. " +
                            "Hãy lưu bản nháp hoặc chọn bỏ bản nháp."
                )
            },
            confirmButton = {
                TextButton(
                    enabled = !ui.saving,
                    onClick = { viewModel.saveAndLeave(onLeave) }
                ) {
                    Text("Lưu nháp và thoát")
                }
            },
            dismissButton = {
                Row {
                    TextButton(
                        enabled = !ui.saving,
                        onClick = { showExitDialog = false }
                    ) {
                        Text("Tiếp tục")
                    }
                    TextButton(
                        enabled = !ui.saving,
                        onClick = { viewModel.discardAndLeave(onLeave) }
                    ) {
                        Text("Bỏ nháp")
                    }
                }
            }
        )
    }
}
~~~

### Giải thích những điểm quan trọng

**Khôi phục trước khi cho nhập.** ViewModel khởi đầu với **loading = true**; UI chỉ cho sửa sau khi DataStore trả về bản nháp. Nếu đọc lỗi, màn hình hiển thị nút thử lại. Việc không tự coi một lần đọc lỗi là “không có bản nháp” tránh ghi đè dữ liệu người dùng bằng chuỗi mặc định rỗng.

**Tự động lưu có trì hoãn (debounce).** Khi người dùng nhập, **updateFields()** cập nhật UI state ngay, đánh dấu chưa lưu và hẹn ghi sau **650 ms** không có thay đổi mới. Khoảng này là lựa chọn minh họa để giảm số lần ghi, **không phải thời gian bảo đảm bản nháp luôn an toàn**. Người dùng đóng ứng dụng hoặc process kết thúc trong khoảng chờ vẫn có thể mất những ký tự chưa được ghi.

**Chỉ hoàn tất điều hướng sau khi ghi thành công.** Khi người dùng bấm Back lúc còn thay đổi chưa lưu, **BackHandler** hiển thị **AlertDialog**. Hành động **Lưu nháp và thoát** hủy lịch ghi tự động đang chờ, ghi ngay dữ liệu hiện tại rồi mới gọi **onLeave** nếu thành công. Nếu gặp lỗi I/O, màn hình vẫn ở lại để thử tiếp.

**Không cho các lệnh ghi cùng lúc cạnh tranh.** **Mutex** tuần tự hóa thao tác ghi của ViewModel. Việc tạo snapshot của **fields** trong vùng khóa và chỉ đánh dấu **saved = true** khi state đang hiển thị khớp snapshot giúp tránh thông báo đã lưu một phiên bản cũ.

**Hủy coroutine đúng cách.** Mã chỉ bắt **IOException** cho những lỗi I/O có thể xử lý; không bắt chung rồi nuốt **CancellationException** khi một job bị hủy do có lần nhập mới hoặc ViewModel kết thúc.

**Bỏ nháp là thao tác phá hủy có chủ ý.** Chỉ xóa dữ liệu lưu trữ khi người dùng chọn **Bỏ nháp**. Mã hủy lịch ghi đang chờ và ghi/xóa có kiểm soát qua cùng mutex, để tránh một bản lưu cũ tạo lại bản nháp sau thao tác xóa.

> **Phạm vi bảo đảm:** Ví dụ bảo vệ thao tác rời biểu mẫu **do màn hình kiểm soát** và thường tự lưu sau khi người dùng ngừng nhập. Nó **không cam kết bảo toàn mọi ký tự vừa gõ khi tiến trình bị giết đúng lúc**. Để giảm cửa sổ rủi ro hơn nữa, có thể thiết kế ghi bền vững thường xuyên hơn hoặc một cơ chế lưu tại thời điểm người dùng hoàn tất thay đổi quan trọng; điều đó cần cân nhắc chi phí I/O và kiểm thử trên thiết bị.

## 7. Vì sao cần cả trạng thái UI và nguồn dữ liệu bền vững?

Luồng xử lý trong ví dụ:

~~~text
Người dùng sửa TextField
          │
          ▼
onValueChange → ViewModel.updateFields()
          │
          ├── UI state mới → Compose hiển thị ngay
          │
          └── Hẹn tự lưu sau 650 ms không nhập thêm
                         │
                         ▼
                  Repository.save()
                         │
                         ▼
                  DataStore.edit()
                         │
                         ▼
               Hoàn tất: saved = true

Nhấn Back khi còn thay đổi:
          │
          ▼
       AlertDialog
          │
          ├── Tiếp tục → vẫn ở biểu mẫu
          ├── Bỏ nháp → DataStore.clear() → rời
          └── Lưu nháp → DataStore.save() thành công → rời

Mở màn hình mới:
          │
          ▼
        ViewModel mới → DataStore.read()
          │
          ▼
      UI state khôi phục → TextField hiển thị nội dung cũ
~~~

**TextField là thành phần giao diện có điều khiển**: giá trị hiển thị đến từ **ui.fields**, còn **onValueChange** báo sự thay đổi về ViewModel. UI không cần trực tiếp mở DataStore mỗi lần recomposition; ViewModel là nơi điều phối sự kiện, repository chịu trách nhiệm lưu.

Mã ví dụ dùng ViewModel sống theo Activity; nếu triển khai trong một màn hình thuộc **NavHost**, bạn nên scope ViewModel theo đúng destination/back stack entry phù hợp. Khi rời route, hãy chỉ gọi **popBackStack()** sau khi lưu hoàn tất. Tránh dùng callback được gọi sau khi destination đã bị hủy để thực hiện công việc quan trọng.

## 8. Khi cần Room thay vì một DataStore duy nhất

DataStore Preferences ở ví dụ chỉ lưu **một cặp chuỗi title/body** cho một biểu mẫu. Đây không phải giải pháp để quản lý đồng thời hàng trăm bản nháp, lọc theo trạng thái, liên kết ảnh đính kèm hoặc đồng bộ nhiều ghi chú.

Với ứng dụng sổ tay thực tế, có thể thiết kế bảng riêng:

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "note_drafts")
data class NoteDraftEntity(
    @PrimaryKey val draftId: String,
    val title: String,
    val body: String,
    val updatedAtMillis: Long
)

@Dao
interface NoteDraftDao {
    @Query("SELECT * FROM note_drafts WHERE draftId = :id LIMIT 1")
    suspend fun find(id: String): NoteDraftEntity?

    @Query("SELECT * FROM note_drafts ORDER BY updatedAtMillis DESC")
    fun observeDrafts(): Flow<List<NoteDraftEntity>>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(draft: NoteDraftEntity)

    @Query("DELETE FROM note_drafts WHERE draftId = :id")
    suspend fun delete(id: String)
}
~~~

Đoạn này minh họa entity và DAO; để chạy cần cấu hình Room, **RoomDatabase**, phần sinh mã Room và repository phù hợp với dự án. Khi nhiều màn hình cùng sửa một bản nháp, cần thêm quy tắc **xác định phiên bản/cập nhật đồng thời** để tránh ghi đè dữ liệu mới bằng snapshot cũ; chỉ thêm **Mutex** trong một ViewModel không giải quyết được đồng bộ giữa nhiều process, ViewModel hoặc thiết bị.

Mỗi biểu mẫu nên có **draftId ổn định**. Tạo mã ngay lúc bắt đầu phiên soạn mới, giữ mã đó khi chuyển màn hình và mở lại đúng bản nháp khi người dùng tiếp tục. Cần quyết định cụ thể khi nào một bản nháp cũ được dọn dẹp, khi nào chuyển trạng thái thành ghi chú chính thức, và cách phục hồi các mục chưa đăng.

### Xuất bản xong mới xóa bản nháp

Ví dụ luồng nghiệp vụ:

~~~text
Nhấn "Tạo ghi chú"
        │
        ▼
Kiểm tra dữ liệu đầu vào
        │
        ▼
Repository ghi ghi chú chính thức
        │
        ├── Thất bại → giữ nguyên bản nháp, hiển thị lỗi
        │
        └── Thành công → xóa hoặc đánh dấu hoàn tất bản nháp
                         │
                         ▼
                     Điều hướng
~~~

Nếu ghi chú chính thức và bản nháp đều nằm trong Room, có thể thiết kế một **transaction** để ghi bản chính thức và xóa/đổi trạng thái bản nháp cùng nhau, tránh trạng thái nửa hoàn tất. Nếu kết quả được gửi lên máy chủ, timeout có thể xảy ra **sau khi server đã nhận dữ liệu**; cần idempotency và đối soát theo hợp đồng API trước khi gửi lại để tránh tạo bản ghi trùng.

Khi hỗ trợ ngoại tuyến, lưu bản nháp và bản ghi trên Room trước, sau đó dùng **WorkManager** để đồng bộ khi điều kiện mạng phù hợp. WorkManager không phải nơi chứa nội dung biểu mẫu và không thay thế việc ghi bền vững trước khi rời màn hình.

## 9. Những tình huống vòng đời phải kiểm thử

Thử với một chuỗi dễ nhận biết, chẳng hạn tiêu đề **“Bản nháp học Compose A”** và nội dung **“Ôn ViewModel lúc 20:00”**. Chú ý phân biệt dữ liệu đã được **xác nhận lưu** với dữ liệu đang nằm trong cửa sổ trì hoãn 650 ms.

| Kịch bản | Các bước | Kết quả mong đợi |
| --- | --- | --- |
| Rời bằng nút điều hướng ứng dụng | Nhập dữ liệu, lập tức chọn **Rời biểu mẫu**, chọn **Lưu nháp và thoát**. | Chỉ rời sau khi ghi thành công. Mở lại thấy đúng tiêu đề và nội dung. |
| Rời bằng Back hệ thống | Nhập, nhấn Back trước khi auto-save hoàn thành. | Có hộp thoại khi còn thay đổi chưa lưu. Chọn **Tiếp tục** không làm mất dữ liệu đang nhập. |
| Tự động lưu | Nhập dữ liệu, ngừng gõ và quan sát trạng thái. | Sau khi DataStore hoàn tất ghi, UI không còn báo thay đổi chưa lưu. Mở lại đọc đúng bản nháp. |
| Bỏ bản nháp | Nhập rồi chọn **Bỏ nháp** trong hộp thoại. | Khi xóa bền vững hoàn tất, rời. Mở lại không thấy dữ liệu đã bỏ. |
| Xoay màn hình | Nhập xong, chờ lưu, xoay máy. | ViewModel/hoặc DataStore cấp lại dữ liệu; không mất bản nháp đã ghi. |
| Nhấn Home rồi quay lại | Nhập, chờ trạng thái lưu; nhấn Home và quay lại. | Nội dung đã lưu còn. Nếu UI vẫn sống, giá trị đang nhập có thể còn ngay trong ViewModel. |
| Vuốt thẻ ứng dụng khỏi Recents | Nhập, **chờ xác nhận lưu**, vuốt rồi mở lại bằng launcher. | DataStore khôi phục bản nháp đã ghi. Không phụ thuộc vào việc onDestroy có chạy hay không. |
| Kết thúc process đột ngột | Dùng môi trường kiểm thử phù hợp sau khi đã ghi thành công, mở lại. | Nội dung đã hoàn tất ghi từ DataStore được tải lại, trừ khi dữ liệu ứng dụng bị xóa/hỏng hoặc có điều kiện đặc biệt. |
| Lỗi I/O hoặc hết dung lượng | Gây lỗi trên thiết bị thử nghiệm nếu có thể. | Không hiển thị “Đã lưu” sai; giữ nội dung đang nhập và cho người dùng xử lý/thử lại. |
| Xóa dữ liệu ứng dụng | Dùng **Clear storage** trong Settings trên máy thử. | Dữ liệu DataStore riêng của ứng dụng có thể bị xóa; đây là hành động khác với vuốt Recents. |

Không được lấy trường hợp **Home** làm bằng chứng rằng vuốt Recents cũng giữ toàn bộ UI state, và không coi **Force stop** tương đương với thao tác Back của biểu mẫu. Android có thể kết thúc process mà không gọi callback dọn dẹp cuối cùng.

### Bằng chứng cần lưu khi kiểm thử

- Trạng thái UI **chưa lưu / đang lưu / không còn thay đổi chưa lưu** trước khi rời.
- Thời điểm người dùng chọn rời và thời điểm tác vụ lưu thực sự hoàn tất.
- Nội dung đọc lại sau khi tạo màn hình mới.
- Nếu có lỗi, loại lỗi và hành vi retry hoặc giữ biểu mẫu; không ghi nội dung ghi chú riêng tư vào log phát hành.

## 10. Những lỗi thường gặp

### Lỗi 1 — Chỉ dùng rememberSaveable rồi gọi đó là lưu nháp

~~~kotlin
var title by rememberSaveable { mutableStateOf("") }
~~~

Biến này hữu ích cho việc phục hồi UI trong một số trường hợp, nhưng không có hợp đồng tồn tại sau khi task kết thúc hoặc khi người dùng đóng ứng dụng và mở một phiên soạn mới. Nếu nội dung cần giữ lâu dài, hãy ghi vào DataStore/Room theo chính sách rõ ràng.

### Lỗi 2 — Tự lưu trong onDestroy

Nếu chỉ bắt đầu lưu khi Activity bị hủy, có thể không có callback hoặc không đủ thời gian để công việc bất đồng bộ hoàn tất. Hãy lưu khi người dùng sửa và xác nhận hoàn thành trước thao tác điều hướng do ứng dụng kiểm soát.

### Lỗi 3 — Ghi đè nháp cũ bằng chuỗi rỗng lúc mở màn hình

Nếu UI khởi tạo giá trị trống rồi lập tức gọi hàm auto-save trước khi dữ liệu lưu được khôi phục, bạn có thể ghi đè bản nháp thật. Cần có trạng thái **loading** và chỉ bật input/auto-save sau khi đã đọc đúng giá trị lưu trữ.

### Lỗi 4 — Cập nhật dòng “Đã lưu” ngay khi launch coroutine

~~~kotlin
viewModelScope.launch {
    repository.save(draft)
}
status = "Đã lưu" // Chưa có xác nhận kết quả.
~~~

Giao diện trên có thể báo sai nếu lệnh ghi bị hủy hoặc thất bại. Chỉ cập nhật trạng thái thành công **sau khi lệnh suspend save hoàn tất** và kiểm tra rằng snapshot được lưu đúng với phiên bản trường đang hiển thị.

### Lỗi 5 — Lưu đè do hai coroutine hoàn tất đảo thứ tự

Người dùng sửa liên tục, hai job tự lưu lấy hai snapshot cũ/mới. Nếu không điều phối, bản cũ có thể hoàn tất ghi sau bản mới. Dùng một luồng ghi có thứ tự, mutex/kênh sự kiện hoặc cơ chế phiên bản phù hợp. Với nhiều thiết bị, cần chiến lược đồng bộ và xung đột ở tầng dữ liệu.

### Lỗi 6 — Xóa nháp ngay khi người dùng bấm Gửi

Đối với lệnh gửi bất đồng bộ, “đã bấm nút” khác “đã lưu/đăng thành công”. Khi mạng lỗi hoặc máy chủ chưa xác nhận, nên giữ bản nháp để không mất công sức nhập liệu.

### Lỗi 7 — Không phân biệt lỗi validation và quyền được lưu nháp

Một bản nháp **có thể chưa hợp lệ để xuất bản**: tiêu đề đang trống, nội dung chưa hoàn thành hoặc độ dài vượt giới hạn. Đừng ngăn lưu nháp chỉ vì các quy tắc bắt buộc dành cho hành động xuất bản chưa đạt. Trên màn hình ví dụ, tiêu đề dài hơn 80 ký tự được đánh dấu lỗi, nhưng việc lưu nháp vẫn được cho phép.

### Lỗi 8 — Tạo thông báo thoát liên tục dù dữ liệu đã được ghi

Nếu UI xác nhận không còn thay đổi chưa lưu, cứ hiện cảnh báo “Bạn sẽ mất dữ liệu” khi Back sẽ khiến người dùng khó tin vào trạng thái lưu. Hãy dựa vào tình trạng ghi thực tế, cho phép tiếp tục hoặc rời đi nhất quán.

## 11. Bài tập tự luyện

**Bài 1 — Phân biệt trách nhiệm.** Nêu cơ chế phù hợp để giữ (a) ô đang có focus, (b) tiêu đề chưa lưu khi xoay màn hình, (c) bản nháp phải khôi phục sau vuốt Recents, (d) 20 bản nháp của 20 ghi chú khác nhau.

**Bài 2 — Kịch bản nhanh.** Người dùng nhập chữ cuối rồi nhấn Back sau **100 ms**, trong khi auto-save đặt **650 ms**. Với mã mẫu, điều gì xảy ra nếu chọn **Lưu nháp và thoát**? Nếu không có bước ghi ngay trước khi rời thì rủi ro là gì?

**Bài 3 — Khôi phục lỗi.** DataStore phát sinh **IOException** lúc đọc bản nháp. Vì sao không được tự điền biểu mẫu rỗng rồi tiếp tục auto-save? Đề xuất hành vi giao diện giúp người dùng thử lại.

**Bài 4 — Biểu mẫu có nhiều bước.** Một quy trình đăng ký gồm ba màn hình nhập thông tin, người dùng có thể quay lui giữa các bước. Hãy thiết kế **draftId**, nơi lưu mỗi phần và điều kiện xóa bản nháp sau khi hoàn tất, tránh lưu thông tin nhạy cảm không cần thiết.

**Bài 5 — Gắn với Room và WorkManager.** Ứng dụng sổ tay cho phép chỉnh sửa ghi chú ngoại tuyến, sau đó đồng bộ khi có Internet. Hãy vẽ đường đi dữ liệu từ TextField đến ViewModel, Room, Flow, WorkManager và máy chủ. Khi gửi bị timeout, có nên xóa bản nháp đang lưu không?

### Gợi ý tự đối chiếu

- **Bài 1:** focus là UI state ngắn hạn; state nhỏ qua xoay màn hình có thể dùng rememberSaveable/SavedStateHandle; dữ liệu phải giữ qua phiên mới dùng DataStore/Room; nhiều nháp có ID và truy vấn nên dùng Room.
- **Bài 2:** auto-save chờ 650 ms chưa hoàn tất; chọn **Lưu nháp và thoát** hủy lịch ghi, ghi snapshot hiện tại ngay rồi chỉ điều hướng sau khi ghi thành công. Nếu thoát ngay, phần mới nhập có nguy cơ mất.
- **Bài 3:** không xem lỗi đọc là dữ liệu rỗng; hiển thị lỗi, chặn cập nhật ghi và cho phép thử lại mà không xóa bản lưu.
- **Bài 4:** mỗi phiên có draftId ổn định, dữ liệu nhiều bước lưu theo ID trong Room; chỉ xóa/chuyển trạng thái sau khi giao dịch tạo bản ghi chính thức thành công. Phân loại và hạn chế dữ liệu cần lưu.
- **Bài 5:** TextField → sự kiện → ViewModel → repository → Room → Flow → UI; Worker lấy dữ liệu đã lưu và đồng bộ theo điều kiện mạng. Timeout không chứng minh server chưa xử lý; giữ bản nháp/dữ liệu cục bộ và đối soát theo quy tắc idempotency.

## 12. Ghi nhớ

Giữ bản nháp khi người dùng rời biểu mẫu là một **hợp đồng về dữ liệu và trải nghiệm**, không chỉ là lựa chọn giữa hai hàm Compose. **remember/rememberSaveable** phục vụ vòng đời UI; **ViewModel** tổ chức sự kiện và state; **DataStore/Room** cung cấp nơi lưu bền vững; **Material 3** thể hiện trường nhập, trạng thái lưu và quyết định khi rời biểu mẫu.

Hãy khôi phục dữ liệu trước khi cho sửa, tự lưu có kiểm soát, thông báo thành công sau khi ghi hoàn tất, giữ bản nháp khi xuất bản thất bại và kiểm thử trên thiết bị theo các kịch bản thoát khác nhau. Khi ứng dụng dùng Room, Flow và WorkManager để hỗ trợ ngoại tuyến, dữ liệu ghi chú sẽ có thể được phục hồi và đồng bộ mà không phụ thuộc vào tuổi thọ của một màn hình Compose. Những kiểm tra này là nền tảng quan trọng trước khi đo hiệu năng và phát hành ứng dụng Android qua Google Play.
