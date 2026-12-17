# Xử lý nút Back, cử chỉ quay lại và cảnh báo bản nháp

Trong ứng dụng Android bằng **Kotlin và Jetpack Compose**, người dùng mở ghi chú, sửa tiêu đề, thêm nhiều đoạn nội dung rồi nhấn nút **Quay lại**. Nếu ứng dụng lập tức rời màn hình, những thay đổi chưa lưu có thể biến mất. Tình huống tương tự xảy ra khi người dùng dùng **nút Back hệ thống**, **cử chỉ vuốt quay lại** hoặc nút Quay lại trên thanh công cụ của ứng dụng.

Điều hướng đúng không chỉ là gọi `navController.popBackStack()`. Màn hình chỉnh sửa phải phân biệt **bản nháp đã thay đổi**, **dữ liệu đã lưu**, **thao tác lưu đang chạy** và **ý định hủy sửa**. Khi còn thay đổi chưa lưu, ứng dụng cần cho người dùng cơ hội **ở lại chỉnh sửa** hoặc **xác nhận bỏ thay đổi**; nếu có chức năng lưu trước khi rời màn hình, chỉ điều hướng sau khi lưu thực sự thành công.

Bài thuộc chương **Điều hướng** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức trạng thái qua ViewModel/Flow, lưu dữ liệu bằng Room, đồng bộ khi mất mạng qua WorkManager, kiểm thử trên thiết bị và phát hành qua Google Play. Ví dụ trọng tâm là **màn hình sửa ghi chú**, nhưng quy tắc áp dụng tương tự cho biểu mẫu cấu hình, soạn bài viết hay hồ sơ người dùng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **nút Back của hệ thống**, **cử chỉ Back**, **nút quay lại trong TopAppBar** và thao tác điều hướng do ứng dụng chủ động tạo.
2. Sử dụng `BackHandler` của AndroidX Activity Compose để chặn yêu cầu quay lại **khi thật sự cần bảo vệ bản nháp**.
3. Tính `hasUnsavedChanges` bằng cách so sánh bản nháp hiện tại với **bản đã lưu/baseline**, không chỉ dựa vào cờ “đã từng gõ”.
4. Hiển thị `AlertDialog` cho trường hợp bản nháp chưa lưu với hai hành động rõ nghĩa: **Tiếp tục sửa** và **Bỏ thay đổi**.
5. Giữ trách nhiệm điều hướng ở lớp Route/NavHost, không để ViewModel gọi trực tiếp `NavController`.
6. Phân biệt lưu thành công trong **Room** với đồng bộ thành công lên máy chủ bằng **WorkManager**.
7. Xử lý việc quay lại khi **đang lưu**, chống gọi lưu trùng và tránh điều hướng trước khi coroutine hoàn tất.
8. Hiểu giới hạn của `BackHandler` đối với **predictive back**, back stack, process death và các lối rời màn hình khác.
9. Viết bộ kiểm thử cho màn hình sạch, bản nháp bẩn, hủy cảnh báo, xác nhận bỏ và lỗi lưu.

## 2. Back là ý định điều hướng, không chỉ là một nút

Có nhiều cách người dùng yêu cầu quay lại:

| Nguồn thao tác | Ví dụ | Ai xử lý thông thường? |
| --- | --- | --- |
| Nút Back hệ thống | Phím Back trên thiết bị hoặc thanh điều hướng ba nút | Activity/Navigation/back dispatcher |
| Cử chỉ Back | Vuốt từ cạnh màn hình vào bên trong | Hệ thống Android và back dispatcher |
| Nút Quay lại trong app | Mũi tên trên `TopAppBar` | Callback của composable |
| Hành động khác của app | Bấm “Đóng”, đổi tab, rời trình chỉnh sửa | Logic điều hướng do app viết |
| Deep link hoặc điều hướng bên ngoài | Mở màn hình khác từ thông báo | Cấu trúc navigation/lifecycle của ứng dụng |

**Không phải nguồn nào cũng tự chạy cùng một callback.** `BackHandler` giúp xử lý Back qua cơ chế hệ thống; nút mũi tên trong TopAppBar **không tự kích hoạt `BackHandler`**. Nếu muốn cả hai có cùng quy tắc bảo vệ bản nháp, hãy chuyển chúng vào **một hàm yêu cầu thoát** do Route phối hợp.

Hành động đổi tab hoặc lệnh `navController.navigate(...)` từ nơi khác cũng không tự bị `BackHandler` chặn. Với những đường có thể rời biểu mẫu, cần đặt cùng chính sách ở nơi phát sinh điều hướng hoặc một điểm điều phối phù hợp.

### Đường đi mong muốn

```mermaid
flowchart TD
    A["Back hệ thống / Cử chỉ Back"] --> D["Yêu cầu rời màn hình"]
    B["Nút Quay lại trên TopAppBar"] --> D
    C["Hành động Đóng / đổi màn hình"] --> D
    D --> E{"Đang lưu?"}
    E -- "Có" --> F["Giữ màn hình; chờ kết quả lưu"]
    E -- "Không" --> G{"Có thay đổi chưa lưu?"}
    G -- "Không" --> H["Điều hướng quay lại"]
    G -- "Có" --> I["Hiện cảnh báo bản nháp"]
    I --> J{"Người dùng chọn"}
    J -- "Tiếp tục sửa" --> K["Đóng dialog, giữ bản nháp"]
    J -- "Bỏ thay đổi" --> H
```

Trong ví dụ, việc chọn **Bỏ thay đổi** có nghĩa **không ghi bản nháp mới xuống Room**. Nếu sản phẩm có autosave, phải định nghĩa lại chính xác “bỏ” là bỏ phần **chưa autosave** hay hoàn tác một phiên bản đã lưu.

## 3. Khi nào có “bản nháp chưa lưu”?

Một bản ghi có thể có hai bộ dữ liệu:

- **Baseline:** phiên bản đã được xác nhận lưu trong nguồn dữ liệu cục bộ (ví dụ Room).
- **Draft:** giá trị người dùng đang chỉnh sửa trên màn hình.

Trạng thái **dirty** xuất hiện khi các trường cần bảo vệ của draft khác baseline.

```kotlin
data class EditorUiState(
    val originalTitle: String = "",
    val originalBody: String = "",
    val title: String = "",
    val body: String = "",
    val isLoading: Boolean = true,
    val loadFailed: Boolean = false,
    val isSaving: Boolean = false,
    val showDiscardDialog: Boolean = false,
    val saveCompleted: Boolean = false,
    val errorMessage: String? = null
) {
    val hasUnsavedChanges: Boolean
        get() =
            title != originalTitle ||
            body != originalBody
}
```

Cách so sánh trên là **so sánh nguyên văn**. Nếu người dùng thêm một dấu cách rồi xóa đi, draft trở lại bằng baseline và `hasUnsavedChanges` sẽ là `false`. Chỉ đặt cờ “người dùng đã từng nhập” thành `true` sẽ không mô tả chính xác tình huống này.

### Vì sao không tự `trim()` mọi trường khi kiểm tra dirty?

Ví dụ, người dùng thêm xuống dòng cuối ghi chú. Nếu hệ thống âm thầm bỏ khoảng trắng/xuống dòng khi so sánh, ứng dụng có thể kết luận “không thay đổi” dù người dùng kỳ vọng văn bản được giữ. Hãy thống nhất chính sách chuẩn hóa đầu vào với dữ liệu sẽ lưu:

- Nếu sản phẩm bảo toàn văn bản, so sánh **giá trị nguyên văn**.
- Nếu tiêu đề luôn được chuẩn hóa bằng `trim()` trước khi lưu, baseline và draft phải tuân theo **cùng một quy tắc**.
- Nếu chỉnh sửa gồm ảnh đính kèm, nhãn, màu hoặc trạng thái ghim, các trường đó cũng cần tham gia kiểm tra dirty.

**Một cờ bẩn đúng cần phản ánh thay đổi có khả năng bị mất**, không chỉ thao tác bàn phím.

## 4. Ba tình huống Back cần phân biệt

| Trạng thái màn hình | Ví dụ | Hành vi đề xuất |
| --- | --- | --- |
| **Clean** | Mở ghi chú nhưng chưa sửa gì; hoặc sửa rồi hoàn tác trở lại baseline | Quay lại bình thường |
| **Dirty** | Đổi tiêu đề hoặc nội dung mà chưa lưu Room | Hiển thị dialog xác nhận trước khi rời |
| **Saving** | Đã nhấn Lưu, coroutine đang ghi dữ liệu | Không rời màn hình trước khi biết kết quả; có phản hồi “Đang lưu” |

### Thứ tự kiểm tra

Nên kiểm tra `isSaving` **trước** `hasUnsavedChanges`. Khi đang lưu, bản nháp vẫn khác baseline cho đến khi repository báo thành công. Nếu thấy dirty và mở cảnh báo “Bỏ thay đổi” trong lúc đang ghi, người dùng có thể xác nhận hủy nhưng dữ liệu vẫn được lưu bởi coroutine đang chạy.

Luồng an toàn hơn:

1. Khi `isSaving = true`, không cho phép tạo một thao tác rời màn hình không rõ kết quả.
2. Khi lưu hoàn tất, cập nhật baseline và trạng thái.
3. Khi lưu thất bại, giữ draft, giải thích lỗi và cho phép thử lại hoặc bỏ thay đổi.
4. Khi không đang lưu mà dirty, cho phép xác nhận bỏ.
5. Khi clean, quay lại.

**Không dùng `delay(500)` rồi giả định lưu đã xong.** Hoàn tất là kết quả từ repository/Room, không phải khoảng thời gian dự đoán.

## 5. Cài đặt điều hướng và Compose

Một ứng dụng thường sử dụng:

- `androidx.activity:activity-compose` cho `BackHandler`.
- `androidx.navigation:navigation-compose` cho `NavHost` và `NavController`.
- `androidx.lifecycle:lifecycle-runtime-compose` cho `collectAsStateWithLifecycle()`.
- `androidx.lifecycle:lifecycle-viewmodel-compose` nếu tạo ViewModel bằng `viewModel()`.
- `androidx.compose.material3:material3` cho `Scaffold`, `TopAppBar` và `AlertDialog`.

Ví dụ Gradle nếu dùng version catalog:

```kotlin
dependencies {
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.compose.material3)
}
```

Các alias trên **chỉ là ví dụ**; dự án phải định nghĩa chúng trong version catalog hoặc dùng tọa độ artifact và phiên bản tương thích. Không chép nguyên vào một dự án chưa khai báo `libs.androidx...` rồi kỳ vọng Gradle tự nhận ra.

Import cốt lõi của bài:

```kotlin
import androidx.activity.compose.BackHandler
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavHostController
```

Không cần tự đọc sự kiện phím Back bằng `KeyEvent` hoặc ghi đè `Activity.onBackPressed()` cho màn hình Compose thông thường. Những API/hành vi legacy cần được xử lý riêng khi tích hợp ứng dụng cũ.

## 6. `BackHandler` hoạt động như thế nào?

Ví dụ tối thiểu:

```kotlin
@Composable
fun EditorBackGuard(
    hasUnsavedChanges: Boolean,
    onRequestDiscard: () -> Unit
) {
    BackHandler(enabled = hasUnsavedChanges) {
        onRequestDiscard()
    }
}
```

Ý nghĩa:

- Khi `enabled = false`, handler này **không chặn** Back; Navigation/Activity có thể xử lý theo back stack bình thường.
- Khi `enabled = true`, Back được chuyển vào callback, nên nếu callback **không thực hiện điều hướng** thì người dùng vẫn ở màn hình.
- Nếu màn hình có nhiều handler đang enabled, thứ tự/ưu tiên phụ thuộc composition/back dispatcher; không nên tạo các handler cạnh tranh cho cùng thao tác mà thiếu thiết kế.
- Callback chỉ nên biểu thị **ý định** quay lại; nếu có bản nháp, nó có thể mở dialog thay vì gọi `popBackStack()` ngay.

### Không bật handler vô điều kiện khi không cần

Ví dụ dễ gây lỗi:

```kotlin
BackHandler(enabled = true) {
    // Không làm gì.
}
```

Lúc này Back hệ thống có thể bị nuốt, người dùng không thoát được khỏi màn hình. Một biến thể khác là dùng `BackHandler(enabled = true) { navController.popBackStack() }` ở mọi màn hình; điều đó có thể làm mất cơ chế xử lý Back mặc định của Navigation và gây vấn đề ở điểm đến gốc.

Đối với màn hình chỉnh sửa, cách thường dùng là **chỉ bật guard khi dirty hoặc saving**. Khi clean, để Navigation xử lý Back bình thường; với nút TopAppBar, gọi trực tiếp hàm quay lại của app vì đó không phải Back hệ thống.

## 7. Repository và Room: lưu khi nào mới tính là thành công?

Giả sử Room là nguồn dữ liệu bền vững của ứng dụng ghi chú. Một repository đơn giản có thể cung cấp:

```kotlin
data class NoteRecord(
    val id: Long,
    val title: String,
    val body: String
)

interface NoteEditorRepository {
    suspend fun load(noteId: Long): NoteRecord
    suspend fun save(note: NoteRecord)
}
```

Trong ứng dụng thật, `save` cần hoàn tất **sau khi thao tác ghi cục bộ được xác nhận**, hoặc ném lỗi nếu ghi thất bại. Với DAO Room:

```kotlin
@Dao
interface NoteDao {
    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    suspend fun findById(id: Long): NoteEntity?

    @Query(
        "UPDATE notes " +
        "SET title = :title, body = :body " +
        "WHERE id = :id"
    )
    suspend fun updateText(
        id: Long,
        title: String,
        body: String
    ): Int
}
```

Mã trên giả định bảng `notes` và `NoteEntity` đã được định nghĩa trong dự án. Một adapter repository có thể kiểm tra số hàng đã cập nhật:

```kotlin
class RoomNoteEditorRepository(
    private val dao: NoteDao
) : NoteEditorRepository {

    override suspend fun load(noteId: Long): NoteRecord {
        val entity = dao.findById(noteId)
            ?: error("Không tìm thấy ghi chú: $noteId")

        return NoteRecord(
            id = entity.id,
            title = entity.title,
            body = entity.body
        )
    }

    override suspend fun save(note: NoteRecord) {
        val updated = dao.updateText(
            id = note.id,
            title = note.title,
            body = note.body
        )

        check(updated == 1) {
            "Không thể cập nhật ghi chú: ${note.id}"
        }
    }
}
```

Hai hàm của repository chạy bất đồng bộ từ ViewModel. Nếu Room trả về lỗi, không được coi thao tác đã lưu thành công.

### Lưu trong Room khác đồng bộ qua mạng

Một ghi chú có thể **đã lưu thành công trên thiết bị** nhưng **chưa đồng bộ lên máy chủ**:

- **Đã lưu cục bộ**: nội dung tồn tại trong Room, có thể quay lại danh sách an toàn theo chính sách của app.
- **Đang chờ đồng bộ**: WorkManager sẽ thử đồng bộ khi điều kiện cho phép. Đây không tự động là “bản nháp chưa lưu”.
- **Lưu cục bộ thất bại**: draft vẫn cần được bảo vệ; không điều hướng như đã thành công.

Nếu sản phẩm đòi hỏi lưu cả ghi chú và công việc đồng bộ vào outbox một cách nguyên tử, hãy xử lý ở tầng repository/Room bằng transaction phù hợp. Không gắn vòng đời WorkManager trực tiếp với việc người dùng có còn đứng ở màn hình biên tập hay không.

## 8. ViewModel làm chủ trạng thái bản nháp

Mẫu sau giữ baseline và draft trong `StateFlow`. ViewModel không giữ `NavController` hay Activity.

### 8.1. Tạo và tải ghi chú

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class EditNoteViewModel(
    private val noteId: Long,
    private val repository: NoteEditorRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(EditorUiState())
    val uiState: StateFlow<EditorUiState> =
        _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            try {
                val note = repository.load(noteId)
                _uiState.update {
                    it.copy(
                        title = note.title,
                        body = note.body,
                        originalTitle = note.title,
                        originalBody = note.body,
                        isLoading = false,
                        errorMessage = null
                    )
                }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        loadFailed = true,
                        errorMessage = "Không tải được ghi chú"
                    )
                }
            }
        }
    }

    fun onTitleChanged(text: String) {
        _uiState.update { current ->
            if (current.isLoading ||
                current.loadFailed ||
                current.isSaving
            ) current
            else current.copy(
                title = text,
                errorMessage = null
            )
        }
    }

    fun onBodyChanged(text: String) {
        _uiState.update { current ->
            if (current.isLoading ||
                current.loadFailed ||
                current.isSaving
            ) current
            else current.copy(
                body = text,
                errorMessage = null
            )
        }
    }
}
```

Thuộc tính `loadFailed` đã được khai báo trong `EditorUiState` ở mục 3. Khi tải lỗi, biểu mẫu không cho chỉnh sửa một bản ghi chưa nạp thành công; người dùng vẫn có thể dùng Back để rời màn hình.

**Vì sao chặn chỉnh sửa khi đang load/save?** Nếu dữ liệu Room tải chậm nhưng người dùng nhập trước khi baseline được thiết lập, dữ liệu nạp về có thể ghi đè bản nháp. Trong phiên bản bài học, trường nhập bị khóa cho đến khi tải xong; khi lưu cũng khóa để snapshot ghi xuống Room không bị chỉnh tiếp giữa chừng. Những ứng dụng cần cho phép nhập trong lúc autosave phải có mô hình phiên bản/phối hợp dữ liệu phức tạp hơn.

### 8.2. Quyết định cho phép rời màn hình

Đoạn sau là các **phương thức bổ sung bên trong `EditNoteViewModel`** ở trên:

```kotlin
fun requestExit(): Boolean {
    val current = _uiState.value

    if (current.isSaving) {
        // Không rời khi kết quả lưu chưa được xác nhận.
        return false
    }

    if (current.hasUnsavedChanges) {
        _uiState.update {
            it.copy(showDiscardDialog = true)
        }
        return false
    }

    // Clean hoặc đang load nhưng chưa có bản nháp để mất.
    return true
}

fun keepEditing() {
    _uiState.update {
        it.copy(showDiscardDialog = false)
    }
}

fun dismissDiscardAfterConfirmation() {
    _uiState.update {
        it.copy(showDiscardDialog = false)
    }
}
```

`requestExit()` có hai loại tác dụng:

- Trả `true` nếu người gọi **được phép thực hiện điều hướng**.
- Trả `false` nếu ViewModel muốn giữ màn hình; trường hợp dirty nó cập nhật state để Compose hiện dialog.

ViewModel **không tự gọi `popBackStack()`**. Đây là ranh giới quan trọng để unit test được quy tắc bảo vệ mà không cần dựng NavHost.

Ở ví dụ đơn giản này, khi đang lưu và người dùng nhấn Back, màn hình chỉ ở lại. UI cần hiển thị `isSaving` và thông điệp như “Đang lưu…” để người dùng hiểu vì sao Back chưa thực hiện. Với tác vụ rất lâu, cần thêm chính sách timeout/thử lại hoặc hủy có kiểm soát; không để người dùng bị khóa vô hạn.

### 8.3. Lưu xong mới phát tín hiệu quay lại

Đoạn sau cũng được thêm **bên trong ViewModel**:

```kotlin
fun save() {
    val current = _uiState.value

    if (current.isLoading ||
        current.loadFailed ||
        current.isSaving ||
        current.saveCompleted
    ) return

    if (current.title.isBlank()) {
        _uiState.update {
            it.copy(errorMessage = "Tiêu đề không được để trống")
        }
        return
    }

    // Khóa form trước khi launch để chặn nhấn Lưu hai lần.
    _uiState.update {
        it.copy(
            isSaving = true,
            errorMessage = null
        )
    }

    viewModelScope.launch {
        try {
            repository.save(
                NoteRecord(
                    id = noteId,
                    title = current.title,
                    body = current.body
                )
            )

            // Chỉ tới đây khi repository.save hoàn tất.
            _uiState.update {
                it.copy(
                    originalTitle = current.title,
                    originalBody = current.body,
                    isSaving = false,
                    saveCompleted = true
                )
            }
        } catch (error: CancellationException) {
            throw error
        } catch (error: Exception) {
            _uiState.update {
                it.copy(
                    isSaving = false,
                    errorMessage = "Lưu ghi chú thất bại. Thử lại."
                )
            }
        }
    }
}

fun consumeSaveCompleted() {
    _uiState.update {
        it.copy(saveCompleted = false)
    }
}
```

**Điểm cần nắm:**

1. `current` là bản nháp chụp tại thời điểm nhấn Lưu.
2. `isSaving = true` được phát trước khi coroutine bắt đầu, tránh double tap.
3. Chỉ khi `repository.save(...)` trả thành công mới cập nhật baseline và `saveCompleted = true`.
4. Nếu lưu lỗi, `isSaving` trở lại `false`, bản nháp vẫn giữ nguyên và `hasUnsavedChanges` vẫn là `true`.
5. `saveCompleted` là tín hiệu để Route điều hướng **sau khi lưu**, không phải thông báo được gửi trước khi coroutine hoàn tất.
6. `consumeSaveCompleted()` cho phép đánh dấu rằng tín hiệu đã được Route xử lý, tránh dùng mãi trạng thái hoàn tất như một lệnh mới.

**Giới hạn giáo dục:** mã trên chọn mô hình một màn hình biên tập độc quyền và lưu tuần tự. Nếu cùng một ghi chú bị cập nhật từ thiết bị khác trong lúc đang chỉnh sửa, cần chiến lược phiên bản, conflict resolution hoặc kiểm tra optimistic concurrency ở repository. Cảnh báo Back **không giải quyết xung đột đồng bộ dữ liệu**.

## 9. Tách Route điều hướng khỏi Screen biểu mẫu

Mục tiêu là để:

- `ViewModel` quản lý dữ liệu và quyết định dirty/saving.
- `Route` phối hợp Back hệ thống, mũi tên trên thanh công cụ và callback điều hướng.
- `Screen` nhận state/callback, hiển thị trường nhập và dialog; không biết NavController.

### 9.1. Route thu thập StateFlow theo lifecycle

```kotlin
import androidx.activity.compose.BackHandler
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun EditNoteRoute(
    viewModel: EditNoteViewModel,
    onExit: () -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val currentOnExit by rememberUpdatedState(onExit)

    fun requestExit() {
        if (viewModel.requestExit()) {
            currentOnExit()
        }
    }

    // Khi clean, Navigation xử lý Back hệ thống theo back stack.
    // Khi dirty hoặc saving, Route chặn để bảo vệ phiên sửa.
    BackHandler(
        enabled = state.hasUnsavedChanges || state.isSaving
    ) {
        requestExit()
    }

    LaunchedEffect(state.saveCompleted) {
        if (state.saveCompleted) {
            viewModel.consumeSaveCompleted()
            currentOnExit()
        }
    }

    EditNoteScreen(
        state = state,
        onTitleChanged = viewModel::onTitleChanged,
        onBodyChanged = viewModel::onBodyChanged,
        onBackClick = ::requestExit,
        onSaveClick = viewModel::save,
        onKeepEditing = viewModel::keepEditing,
        onDiscardConfirmed = {
            viewModel.dismissDiscardAfterConfirmation()
            currentOnExit()
        }
    )
}
```

**Phân tích:**

- `BackHandler(enabled = state.hasUnsavedChanges || state.isSaving)` chỉ chặn Back hệ thống khi cần bảo vệ dữ liệu hoặc thao tác lưu.
- Với màn hình **clean**, handler disabled, nên `NavHost`/Activity xử lý Back bình thường. Điều này đặc biệt quan trọng nếu màn hình đang ở **điểm đến gốc** của back stack.
- Nút Quay lại trong `TopAppBar` gọi `onBackClick = ::requestExit`, nên kiểm tra cùng quy tắc như Back hệ thống.
- Dialog không cần biết NavController; khi xác nhận bỏ, callback Route gọi `onExit`.
- `LaunchedEffect(state.saveCompleted)` chỉ điều hướng sau khi ViewModel đã báo lưu thành công. `rememberUpdatedState(onExit)` giữ callback điều hướng hiện hành nếu môi trường Compose cập nhật callback.

**Không để cả `BackHandler` và một handler bên ngoài cùng thực hiện `popBackStack()` cho cùng một lần Back**. Với phần back stack bình thường, để Navigation làm việc; handler chỉ chặn lúc có dữ liệu cần bảo vệ.

### Khi dialog đang mở và người dùng nhấn Back lần nữa

`AlertDialog` của Compose chạy trong một dialog window và có `onDismissRequest`. Ở mẫu dưới đây, yêu cầu đóng dialog qua Back/chạm ngoài dialog chỉ chọn **“Tiếp tục sửa”**, **không mặc định bỏ bản nháp**.

Không nên dùng dialog có `onDismissRequest = onDiscardConfirmed`: như vậy chạm ngoài hoặc nhấn Back khi dialog đang mở có thể xóa bản nháp mà người dùng chưa xác nhận.

## 10. Screen có biểu mẫu và cảnh báo bản nháp

`EditNoteScreen` sau chỉ nhận giá trị và callback. Nó không sở hữu repository hay NavController.

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun EditNoteScreen(
    state: EditorUiState,
    onTitleChanged: (String) -> Unit,
    onBodyChanged: (String) -> Unit,
    onBackClick: () -> Unit,
    onSaveClick: () -> Unit,
    onKeepEditing: () -> Unit,
    onDiscardConfirmed: () -> Unit
) {
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Sửa ghi chú") },
                navigationIcon = {
                    TextButton(onClick = onBackClick) {
                        Text("Quay lại")
                    }
                }
            )
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .consumeWindowInsets(innerPadding)
                .imePadding()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            when {
                state.isLoading -> {
                    CircularProgressIndicator()
                    Text("Đang tải ghi chú...")
                }

                state.loadFailed -> {
                    Text(
                        state.errorMessage ?: "Không tải được ghi chú"
                    )
                }

                else -> {
                    OutlinedTextField(
                        value = state.title,
                        onValueChange = onTitleChanged,
                        enabled = !state.isSaving,
                        label = { Text("Tiêu đề") },
                        modifier = Modifier.fillMaxWidth()
                    )

                    OutlinedTextField(
                        value = state.body,
                        onValueChange = onBodyChanged,
                        enabled = !state.isSaving,
                        label = { Text("Nội dung") },
                        minLines = 5,
                        modifier = Modifier.fillMaxWidth()
                    )

                    if (state.hasUnsavedChanges) {
                        Text("Có thay đổi chưa lưu")
                    }

                    state.errorMessage?.let { error ->
                        Text(error)
                    }

                    Button(
                        onClick = onSaveClick,
                        enabled = !state.isSaving &&
                            state.title.isNotBlank(),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            if (state.isSaving) "Đang lưu..."
                            else "Lưu ghi chú"
                        )
                    }
                }
            }
        }
    }

    if (state.showDiscardDialog) {
        AlertDialog(
            onDismissRequest = onKeepEditing,
            title = {
                Text("Bỏ thay đổi chưa lưu?")
            },
            text = {
                Text(
                    "Những chỉnh sửa chưa lưu vào ghi chú " +
                    "sẽ bị mất nếu bạn rời màn hình."
                )
            },
            confirmButton = {
                TextButton(onClick = onDiscardConfirmed) {
                    Text("Bỏ thay đổi")
                }
            },
            dismissButton = {
                TextButton(onClick = onKeepEditing) {
                    Text("Tiếp tục sửa")
                }
            }
        )
    }
}
```

### Vì sao dialog có hai lựa chọn tách bạch?

- **Tiếp tục sửa**: đóng dialog, giữ nguyên `title`/`body`; không thay đổi baseline và không điều hướng.
- **Bỏ thay đổi**: người dùng xác nhận mất phần chưa lưu; Route điều hướng về danh sách. ViewModel sẽ được giải phóng khi back stack entry bị pop theo cấu trúc navigation đang dùng.
- **Lưu ghi chú**: là hành động **ở form**, không phải tự động “bỏ thay đổi”; chỉ quay lại khi repository báo thành công.

Với sản phẩm muốn cho người dùng **Lưu và thoát** ngay trong dialog, đó là nhánh thứ ba: gọi `save()`, giữ màn hình trong lúc saving, sau đó điều hướng như logic ở `LaunchedEffect`. Không gọi `onExit()` ngay sau `viewModel.save()` vì save chỉ mới **khởi chạy** coroutine.

### Bảo vệ trải nghiệm nhập liệu

`imePadding()` và `verticalScroll()` giúp form tiếp tục sử dụng khi bàn phím ảo chiếm chiều cao màn hình. Đây là ví dụ bố cục cơ bản; cần kiểm tra edge-to-edge/system bars và font scale lớn trên thiết bị thực tế. Cảnh báo bản nháp phải đọc được bằng TalkBack và có vùng chạm đủ lớn cho “Bỏ thay đổi” lẫn “Tiếp tục sửa”.

Các chuỗi giao diện trong ví dụ được hard-code để tập trung vào điều hướng. Khi phát hành, chuyển chúng sang `strings.xml` để bản địa hóa và duy trì khả năng tiếp cận.

## 11. Gắn Route vào Navigation Compose

Ở ứng dụng dùng `NavHost`, màn hình danh sách thường dẫn đến màn hình chỉnh sửa thông qua ID ghi chú:

```text
notes                   ← danh sách
notes/42/edit           ← chỉnh sửa ghi chú ID 42
```

Ví dụ minh họa:

```kotlin
NavHost(
    navController = navController,
    startDestination = "notes"
) {
    composable("notes") {
        NotesListRoute(
            onEditNote = { noteId ->
                navController.navigate("notes/$noteId/edit")
            }
        )
    }

    composable("notes/{noteId}/edit") { entry ->
        val noteId = entry.arguments
            ?.getString("noteId")
            ?.toLongOrNull()

        if (noteId == null) {
            Text("Đường dẫn ghi chú không hợp lệ")
        } else {
            val vm: EditNoteViewModel =
                viewModel(factory = editorFactory(noteId))

            EditNoteRoute(
                viewModel = vm,
                onExit = {
                    navController.popBackStack()
                }
            )
        }
    }
}
```

Đây là **đoạn ghép kiến trúc**. `NotesListRoute`, `editorFactory(noteId)` và `navController` là các thành phần bạn phải cung cấp từ ứng dụng thực, ví dụ `ViewModelProvider.Factory` hoặc dependency injection. Đừng mặc định rằng `viewModel()` tự biết cách xây `EditNoteViewModel(noteId, repository)` khi chưa có factory.

### Vì sao không gọi `finish()` thay cho `popBackStack()`?

Khi màn hình chỉnh sửa chỉ là một điểm đến trong một Activity có nhiều màn hình, `finish()` sẽ kết thúc Activity, không đơn giản quay về danh sách ghi chú. `NavController.popBackStack()` là thao tác phù hợp khi muốn trở lại điểm đến trước trong cùng back stack.

**Đừng luôn tin `popBackStack()` trả về `true`.** Nếu màn hình được mở trực tiếp từ deep link hoặc đang là điểm đến gốc, có thể không còn nơi để pop. Ứng dụng phải định nghĩa chính sách ở cấp host: quay về màn hình danh sách, đóng Activity hay điều hướng ra nơi thích hợp. Không tự tạo một vòng pop không kết thúc.

### Tránh nhiều lần điều hướng liên tiếp

Nếu một nút Quay lại, Back hệ thống và sự kiện lưu thành công cùng được kích hoạt rất sát nhau, cần tránh pop hai lần. Các dấu hiệu như `isSaving` và `saveCompleted` cùng cơ chế đánh dấu đã xử lý đã giảm rủi ro. Ở app lớn, có thể thiết kế điều phối điều hướng một lần trong host và kiểm tra điểm đến hiện tại trước khi thực hiện.

Không đặt nhiều `LaunchedEffect` khác nhau cùng theo dõi một flag “exit” rồi mỗi effect tự gọi `popBackStack()`.

## 12. Cử chỉ Back và predictive back trên Android hiện đại

Cử chỉ vuốt từ cạnh để quay lại là một cách phát lệnh Back của hệ thống. Với AndroidX Activity Compose, `BackHandler` có thể nhận **sự kiện Back đã được cam kết** và gọi callback để hiện dialog khi bản nháp chưa lưu.

**Predictive back** bổ sung khả năng hiển thị tiến độ cử chỉ và preview màn hình/đích quay lại trước khi người dùng hoàn tất động tác. Cần phân biệt:

- **Xử lý Back thông thường:** quyết định có thoát hay mở dialog khi hành động Back xảy ra.
- **Hiển thị animation predictive back:** cung cấp tiến độ kéo, xử lý người dùng hủy gesture và chuyển tiếp khi hoàn tất.
- **Điều hướng thực tế:** cập nhật back stack hoặc thực hiện luồng xác nhận, không phải chỉ chạy animation.

### `BackHandler` có đủ không?

Với mục tiêu **không mất bản nháp** và **hiện cảnh báo sau khi người dùng yêu cầu Back**, `BackHandler` là điểm bắt đầu phù hợp. Tuy nhiên, một handler tùy biến có thể ảnh hưởng đến cách Navigation hoặc hệ thống hiển thị **predictive-back preview/animation**. Không được khẳng định rằng thêm `BackHandler` sẽ tự có animation dự đoán hoàn chỉnh.

Nếu ứng dụng có yêu cầu predictive back nâng cao:

1. Kiểm tra phiên bản AndroidX Activity/Navigation đang dùng và chính sách predictive back của dự án.
2. Cân nhắc `PredictiveBackHandler` trong Activity Compose khi API và phiên bản thư viện hỗ trợ.
3. Theo dõi tiến độ kéo để render preview; nếu gesture bị hủy, **khôi phục giao diện** chứ không thay đổi draft.
4. **Chỉ yêu cầu xác nhận bỏ bản nháp khi gesture đã hoàn tất**, không mở dialog giữa lúc người dùng chỉ mới kéo thử.
5. Tránh vừa đăng ký `BackHandler` vừa đăng ký predictive handler có cùng điều kiện enabled khiến hai cơ chế cạnh tranh.

Một số API predictive-back vẫn có thay đổi theo phiên bản AndroidX; phần này trình bày **nguyên tắc tích hợp**, không cung cấp đoạn mã dự đoán animation có thể sai trên phiên bản cụ thể. Đối với bài toán bảo vệ bản nháp, ưu tiên kiểm thử đúng quy tắc không mất dữ liệu trước.

### Hành vi quan trọng của cử chỉ bị hủy

Người dùng có thể bắt đầu vuốt Back rồi **thả ngược lại** để hủy. Nếu màn hình tự đặt `hasUnsavedChanges = false` hoặc bỏ bản nháp ngay khi phát hiện bắt đầu gesture, dữ liệu sẽ bị mất dù điều hướng không diễn ra.

Quy tắc: **bắt đầu preview không đồng nghĩa xác nhận điều hướng**. Mọi quyết định hủy bỏ dữ liệu phải diễn ra sau thao tác Back được xác nhận và sau khi người dùng chọn rõ ràng “Bỏ thay đổi”.

## 13. Dialog có phải là “rời màn hình” không?

`AlertDialog` là một giao diện tạm thời nằm trên màn hình chỉnh sửa. Khi người dùng nhấn Back trong lúc dialog đang mở, hành vi mặc định thường là **đóng dialog**, không phải tự động pop điểm đến phía dưới. Với `onDismissRequest = onKeepEditing` ở ví dụ:

- Nhấn Back trên dialog: đóng cảnh báo, giữ draft.
- Chạm ngoài dialog (nếu cho phép dismiss): đóng cảnh báo, giữ draft.
- Nhấn “Tiếp tục sửa”: đóng cảnh báo, giữ draft.
- Nhấn “Bỏ thay đổi”: rời màn hình sau hành động xác nhận.

Điều quan trọng là `onDismissRequest` **không phải callback xác nhận thao tác nguy hiểm**. Không viết:

```kotlin
// Sai: dismiss dialog có thể xóa bản nháp ngoài ý muốn.
AlertDialog(
    onDismissRequest = onDiscardConfirmed,
    // ...
)
```

Nếu xây dialog tùy biến thay vì `AlertDialog`, hãy tự kiểm tra focus, semantic heading, thứ tự TalkBack, khả năng thoát, hiển thị với font scale lớn và tương tác của Back.

## 14. Các lối rời màn hình khác Back

`BackHandler` không chặn mọi sự kiện điều hướng trên hệ thống.

| Trường hợp | `BackHandler` có tự giải quyết không? | Cần làm gì? |
| --- | --- | --- |
| Back hệ thống / cử chỉ Back | Có thể chặn khi enabled | Dùng guard dirty/saving phù hợp |
| Mũi tên TopAppBar | Không | Gọi chung hàm `requestExit()` |
| Nút “Đóng” trong form | Không | Dùng cùng chính sách bảo vệ bản nháp |
| Đổi tab/bottom navigation | Không tự động | Chặn/điều phối thay đổi destination nếu cần |
| Navigation gọi `navigate(...)` từ nơi khác | Không tự động | Kiểm tra lối đi này hoặc tập trung navigation intent |
| Điện thoại bị khóa/màn hình app vào nền | Không phải lệnh Back | Cân nhắc saved state/autosave phù hợp |
| Hệ thống hủy tiến trình | Không thể hiện dialog xác nhận vào thời điểm đó | Phục hồi từ Room/saved state theo chính sách |
| Force stop từ cài đặt | Không phải Back, không bảo đảm callback | Dữ liệu quan trọng phải lưu bền vững trước đó |
| Deep link mở điểm đến mới | Không chắc đi qua guard hiện tại | Thiết kế navigation graph và khôi phục state |
| App bị crash | Không thể hỏi người dùng | Kiểm thử lưu/khôi phục và tránh mất dữ liệu quan trọng |

**Không hứa “cảnh báo trước mọi trường hợp mất dữ liệu”.** Android có thể hủy tiến trình khi không có tương tác để hiển thị dialog. Với bản nháp quan trọng, sản phẩm nên có chính sách **autosave** hoặc lưu dữ liệu chỉnh sửa theo chu kỳ/sự kiện phù hợp, ngoài cảnh báo Back.

### Cảnh báo có thay thế autosave không?

Không. Cảnh báo Back giúp ngăn **một hành động rời màn hình có chủ đích** gây mất dữ liệu. Autosave giúp giảm rủi ro khi ứng dụng rơi vào nền, tiến trình bị hủy hoặc người dùng quên nhấn Lưu.

Tuy nhiên, nếu autosave liên tục xuống Room, phải mô tả rõ “Bỏ thay đổi” có thật sự hoàn tác được không. Khi bản nháp đã tự động ghi vào Room, việc quay lại baseline cần cơ chế version/revert riêng; không thể chỉ đóng màn hình rồi coi dữ liệu cũ còn nguyên.

## 15. `rememberSaveable`, `SavedStateHandle` và Room khác nhau ra sao?

Một số người nghĩ rằng cứ gọi `rememberSaveable` là không cần cảnh báo draft. Điều đó không chính xác.

| Công cụ | Giữ được loại trạng thái nào? | Hạn chế liên quan bản nháp |
| --- | --- | --- |
| `remember` | UI state gắn với composition | Có thể mất khi rời composition |
| `rememberSaveable` | UI state nhỏ theo cơ chế saved instance state phù hợp | Không phải lưu trữ bền vững; không phù hợp tài liệu dài |
| `SavedStateHandle` | Khóa trạng thái ViewModel nhỏ cần phục hồi trong điều kiện hệ thống hỗ trợ | Không thay thế dữ liệu nghiệp vụ được lưu bền vững |
| `ViewModel + StateFlow` | Draft và logic màn hình xuyên một số thay đổi cấu hình | ViewModel không tự tồn tại qua process death |
| **Room** | Bản ghi ghi chú hoặc bản nháp đã được lưu thực sự | Cần chính sách lưu/revert/đồng bộ rõ ràng |
| **WorkManager** | Công việc nền cần retry và quản lý qua vòng đời tiến trình | Không phải nơi giữ trạng thái TextField cho UI |

Nếu bản nháp gồm nhiều trang văn bản hoặc tài liệu quan trọng, cân nhắc lưu thành **draft record riêng trong Room**, có `draftId`, `updatedAt` và trạng thái phiên bản. Khi đó, cảnh báo rời màn hình có thể trở thành lựa chọn **Giữ bản nháp / Bỏ bản nháp**, dựa trên dữ liệu thật.

**Phân biệt mức an toàn:** dữ liệu được viết thành công vào Room mới được coi là đã lưu cục bộ theo hợp đồng repository. Một giá trị nằm trong `StateFlow` hoặc `SavedStateHandle` chưa phải bảo đảm dữ liệu sẽ tồn tại sau Force stop, gỡ cài đặt hoặc xóa dữ liệu ứng dụng.

## 16. Không nhầm điều hướng với trạng thái đồng bộ mạng

Ứng dụng offline-first cần cho phép người dùng hoàn thành thao tác ngay cả khi không có mạng, nếu quy tắc nghiệp vụ cho phép.

Giả sử:

1. Người dùng sửa tiêu đề và bấm Lưu.
2. Repository ghi nội dung mới vào Room.
3. Công việc đồng bộ được lên lịch hoặc outbox đánh dấu `PENDING`.
4. ViewModel nhận lưu cục bộ thành công và cho phép trở về danh sách.
5. WorkManager gửi dữ liệu lên máy chủ khi có kết nối, có thể retry.

Ở bước 4, nếu ứng dụng hứa **“Đã lưu trên thiết bị”**, đó là phát biểu đúng. Không nên hiển thị **“Đã đồng bộ lên máy chủ”** cho đến khi có tín hiệu thực sự từ đồng bộ.

Ngược lại, nếu sản phẩm có yêu cầu bắt buộc xác nhận ghi trên server trước khi cho rời màn hình, phải thiết kế trạng thái nghiệp vụ và các tình huống lỗi mạng riêng. Đừng bắt người dùng chờ WorkManager vô hạn chỉ vì màn hình chưa thể pop.

### Sơ đồ lưu cục bộ và đồng bộ

```mermaid
flowchart LR
    A["Người dùng nhấn Lưu"] --> B["ViewModel: isSaving=true"]
    B --> C["Repository lưu Room"]
    C -- "Thành công" --> D["ViewModel: saveCompleted=true"]
    D --> E["Route: popBackStack"]
    C -- "Thất bại" --> F["Giữ draft + hiện lỗi"]
    C -- "Lưu outbox" --> G["WorkManager đồng bộ sau"]
    G --> H["Room cập nhật trạng thái SYNCED"]
```

Nếu enqueue công việc không nằm trong cùng transaction với dữ liệu lưu, cần xử lý nguy cơ app bị dừng giữa hai bước. Một outbox lưu bền vững và worker đọc outbox là hướng giải quyết thường dùng, nhưng thuộc bài kiến trúc đồng bộ riêng.

## 17. Quy tắc về lỗi khi lưu và Back trong lúc saving

### Tình huống 1: Người dùng nhấn Back ngay sau khi nhấn Lưu

- `save()` đặt `isSaving = true` trước khi launch coroutine.
- `BackHandler` được bật theo trạng thái saving.
- Yêu cầu Back trong lúc này **không pop**, giữ màn hình.
- Khi repository thành công, `saveCompleted` được phát và Route gọi `onExit()`.
- Khi repository thất bại, draft vẫn dirty và người dùng có thể retry hoặc chọn bỏ thay đổi.

### Tình huống 2: Người dùng nhấn Lưu hai lần

Trong mẫu, `save()` kiểm tra `current.isSaving` và chuyển sang `true` trước khi bắt đầu xử lý bất đồng bộ, nên một lần gọi tiếp theo sẽ được bỏ qua. Tuy nhiên, **chặn double tap ở UI không thay thế idempotency của tầng dữ liệu/API**; WorkManager có thể retry và tiến trình có thể khởi tạo lại.

### Tình huống 3: Người dùng sửa thêm nội dung khi đang lưu

Ví dụ khóa `OutlinedTextField(enabled = !state.isSaving)` và cả ViewModel từ chối thay đổi khi saving. Điều đó giữ snapshot được lưu nhất quán với những gì UI đang hiển thị. Nếu sản phẩm phải cho người dùng gõ trong lúc autosave, cần phân biệt **đợt lưu đang xử lý** với **đợt sửa mới**, và chỉ đánh dấu clean sau khi baseline đã thực sự khớp với draft mới nhất.

### Tình huống 4: Lưu thất bại

Không đóng màn hình chỉ vì nút “Lưu” đã được nhấn. Không reset `originalTitle`/`originalBody` trước khi repository báo thành công. Nếu làm vậy, `hasUnsavedChanges` có thể chuyển `false` và Back không còn cảnh báo, làm mất bản nháp chưa lưu.

## 18. Kiểm thử logic ViewModel

Tách quy tắc guard khỏi NavController giúp test các trường hợp chính.

### Ca kiểm thử quyết định Back

| Tình huống | State đầu vào | Kết quả `requestExit()` | Dialog |
| --- | --- | --- | --- |
| Vừa tải xong, chưa sửa | `title == originalTitle`, `body == originalBody` | `true` | Không |
| Sửa tiêu đề | `title != originalTitle` | `false` | Hiện |
| Sửa rồi khôi phục như cũ | Draft bằng baseline | `true` | Không |
| Đang lưu | `isSaving = true` | `false` | Không tạo xác nhận bỏ |
| Lưu thất bại, draft còn bẩn | `isSaving = false`, dirty | `false` | Hiện |
| Loading chưa có thay đổi | `isLoading = true`, không dirty | `true` theo chính sách mẫu | Không |

Đối với trường hợp dirty, test cần xác minh **nội dung bản nháp vẫn giữ nguyên** sau khi nhấn “Tiếp tục sửa”.

### Test mẫu cho hàm đánh giá dirty

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class EditorUiStateTest {

    @Test
    fun changingThenRestoringTitleIsClean() {
        val baseline = EditorUiState(
            isLoading = false,
            originalTitle = "Mua sữa",
            originalBody = "Hai hộp",
            title = "Mua sữa",
            body = "Hai hộp"
        )

        assertFalse(baseline.hasUnsavedChanges)

        val edited = baseline.copy(title = "Mua sữa và bánh")
        assertTrue(edited.hasUnsavedChanges)

        val restored = edited.copy(title = "Mua sữa")
        assertFalse(restored.hasUnsavedChanges)
    }

    @Test
    fun bodyChangeMustAlsoTriggerDirtyState() {
        val state = EditorUiState(
            isLoading = false,
            originalTitle = "Họp",
            originalBody = "9:00",
            title = "Họp",
            body = "9:30"
        )

        assertTrue(state.hasUnsavedChanges)
    }
}
```

Đây là unit test thuần Kotlin, không cần khởi chạy Android. Nó kiểm tra **cách tính dirty**, chưa kiểm tra điều hướng hoặc đồng bộ.

### Test ViewModel bất đồng bộ cần gì?

Vì `viewModelScope` dùng Main dispatcher, các unit test JVM cho ViewModel thường cần:

- `Dispatchers.setMain`/`resetMain` hoặc một **MainDispatcherRule** được dự án định nghĩa.
- `kotlinx-coroutines-test.runTest` và test scheduler phù hợp.
- Fake `NoteEditorRepository` có thể chặn/làm thất bại `save` theo kịch bản.
- Kiểm tra rằng không có tín hiệu điều hướng khi repository chưa hoàn tất.
- Kiểm tra `saveCompleted = true` **chỉ khi** repository hoàn tất thành công.
- Kiểm tra lỗi lưu giữ nguyên draft và `hasUnsavedChanges`.

Không nên tạo test dùng `Thread.sleep(1000)` rồi suy ra lưu thành công hay thất bại. Thời gian thực làm test chậm và dễ không ổn định.

## 19. Kiểm thử Compose UI với dialog

Vì `EditNoteScreen` nhận state/callback độc lập với ViewModel, ta kiểm thử dialog mà không cần Room thật.

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class EditNoteScreenDialogTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun keepEditingDoesNotDiscardDraft() {
        var stayCount = 0
        var discardCount = 0

        composeRule.setContent {
            MaterialTheme {
                EditNoteScreen(
                    state = EditorUiState(
                        isLoading = false,
                        title = "Bản nháp mới",
                        body = "Nội dung đang sửa",
                        originalTitle = "Tiêu đề cũ",
                        originalBody = "Nội dung cũ",
                        showDiscardDialog = true
                    ),
                    onTitleChanged = {},
                    onBodyChanged = {},
                    onBackClick = {},
                    onSaveClick = {},
                    onKeepEditing = { stayCount++ },
                    onDiscardConfirmed = { discardCount++ }
                )
            }
        }

        composeRule
            .onNodeWithText("Bỏ thay đổi chưa lưu?")
            .assertIsDisplayed()

        composeRule
            .onNodeWithText("Tiếp tục sửa")
            .performClick()

        composeRule.runOnIdle {
            assertEquals(1, stayCount)
            assertEquals(0, discardCount)
        }
    }
}
```

Test này kiểm tra **callback lựa chọn**, không tự xác minh ViewModel đã đổi `showDiscardDialog` thành `false`, vì trong test `state` là một snapshot cố định. Để kiểm tra đóng dialog hoàn chỉnh, hãy dùng state test có thể thay đổi hoặc test Route với fake ViewModel phù hợp.

### Test những tình huống quan trọng hơn

1. **Clean + system Back**: Navigation phải quay về danh sách, không có dialog.
2. **Dirty + mũi tên trên app bar**: hiện dialog, chưa pop.
3. **Dirty + hệ thống Back/cử chỉ**: cùng hành vi bảo vệ.
4. **Dirty + chọn Tiếp tục sửa**: ở lại; dữ liệu nhập còn nguyên.
5. **Dirty + chọn Bỏ thay đổi**: chỉ pop một lần.
6. **Dialog + nhấn Back hoặc chạm ngoài**: đóng dialog, không bỏ draft.
7. **Nhấn Lưu + repository chậm**: Back không làm rời màn hình, save không gọi hai lần.
8. **Lưu thành công**: pop một lần sau kết quả Room.
9. **Lưu thất bại**: hiển thị lỗi và vẫn cảnh báo khi quay lại.
10. **Điều hướng bằng deep link/đổi tab**: tuân theo chính sách bảo vệ phù hợp, không bỏ qua guard.

Đối với kiểm thử system Back, có thể dùng instrumentation test và công cụ điều khiển nút Back thực tế của thiết bị/emulator. Test gọi trực tiếp callback TopAppBar chỉ kiểm chứng **nút trong app**, không chứng minh cử chỉ Back hệ thống hoạt động giống vậy.

## 20. Kiểm thử predictive back trên thiết bị

Cần thử trên phiên bản Android và cấu hình Navigation/AndroidX thực sự được ứng dụng sử dụng.

| Tình huống | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Clean | Vuốt Back và hoàn tất | Quay về điểm đến trước theo Navigation |
| Dirty | Vuốt Back và hoàn tất | Không bỏ dữ liệu ngay; hiện cảnh báo |
| Dirty | Bắt đầu vuốt rồi hủy | Giữ nguyên màn hình, nội dung và trạng thái |
| Dirty + dialog | Nhấn Back trên dialog | Đóng dialog hoặc ở lại chỉnh sửa, **không** tự xác nhận bỏ |
| Saving | Vuốt Back trong lúc repository đang lưu | Không pop trước khi có kết quả lưu |
| Save failed | Vuốt Back sau khi báo lỗi | Hiện cảnh báo vì dữ liệu vẫn chưa được lưu |
| Root destination | Nhấn Back khi không có destination trước | Ứng dụng xử lý theo chính sách root, không mắc kẹt |
| TalkBack | Điều hướng đến nút Quay lại/điều khiển dialog | Nhãn rõ ràng, kích hoạt được, focus hợp lý |

**Chỉ nhìn thấy animation predictive back không chứng minh dữ liệu được bảo vệ.** Test quan trọng nhất là thao tác hủy gesture hoặc xác nhận bỏ phải dẫn tới kết quả dữ liệu đúng, kể cả khi người dùng thao tác nhanh.

Khi có animation tùy biến, hãy kiểm tra thêm khả năng hồi phục giao diện khi cử chỉ bị hủy và khi màn hình chuyển sang trạng thái STOPPED trong lúc đang có tác vụ lưu.

## 21. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Nhấn Back làm mất ghi chú chưa lưu | Không có guard theo dirty | So sánh draft/baseline và mở dialog |
| Có nút Quay lại cảnh báo nhưng cử chỉ Back không cảnh báo | Chỉ xử lý `TopAppBar.onClick` | Dùng `BackHandler` cho system Back |
| Cử chỉ Back cảnh báo nhưng nút app bar bỏ qua | Chỉ đăng ký `BackHandler` | Dùng hàm requestExit chung trong Route |
| Back không hoạt động khi không sửa gì | `BackHandler(enabled=true)` nuốt sự kiện | Chỉ enable khi dirty/saving; để Navigation xử lý clean |
| Nhấn Back lúc saving vẫn pop | Handler chỉ bật khi dirty hoặc thứ tự cập nhật state không đúng | Guard cả saving, khóa form trước khi launch |
| Đã nhấn Lưu nhưng mất dữ liệu | Navigate ngay sau `save()`, chưa chờ repository | Chỉ pop sau tín hiệu lưu thành công |
| Lưu thất bại nhưng dialog không xuất hiện | Cập nhật baseline trước khi lưu thành công | Giữ baseline cũ, phát error |
| Chạm ngoài dialog làm mất draft | `onDismissRequest` gọi hàm discard | Dismiss nghĩa là “Tiếp tục sửa”, không phải bỏ |
| Sửa rồi xóa trở lại như cũ vẫn bị cảnh báo | Dùng cờ “đã từng gõ” vĩnh viễn | Tính dirty từ snapshot hiện tại và baseline |
| Thông báo “Đã đồng bộ” dù offline | Nhầm lưu Room với đồng bộ WorkManager | Tách local saved và remote synced |
| Back ở deep link bị kẹt | `popBackStack()` không có destination để pop | Có chính sách điều hướng khi ở root/deep link |
| UI test pass nhưng predictive gesture bỏ draft | Chỉ test onClick, không thử gesture thật | Thêm test trên thiết bị, có cả cử chỉ bị hủy |
| Dialog mở lặp hoặc pop nhiều lần | Nhiều handler/effect xử lý cùng cờ | Chỉ một điểm điều phối, đánh dấu event đã xử lý |
| Process death làm mất bản nháp | Chỉ giữ trong ViewModel | Có lưu draft Room hoặc saved state phù hợp |
| Điều hướng đổi tab làm mất draft | Guard chỉ bảo vệ system Back | Áp dụng chính sách cho mọi lối rời màn hình thuộc app |

## 22. Bài thực hành

### Bài 1 — Chọn hành vi Back

Một màn hình chỉnh sửa đã tải ghi chú:

```text
Baseline: title = "Mua sữa", body = "Hai hộp"
Draft:    title = "Mua sữa", body = "Hai hộp"
isSaving = false
```

Người dùng nhấn Back. Hãy xác định có cần dialog không. Sau đó họ đổi body thành “Ba hộp”, nhấn Back thêm lần nữa; hành vi phải thay đổi ra sao?

### Bài 2 — Sửa đoạn code mất dữ liệu

```kotlin
fun onSaveAndBack() {
    viewModel.save()
    navController.popBackStack()
}
```

Hãy giải thích lỗi khi `save()` khởi chạy coroutine lưu Room rồi trả về ngay. Đề xuất cách phát và tiêu thụ trạng thái `saveCompleted` ở Route để chỉ điều hướng khi repository báo thành công.

### Bài 3 — Xử lý nút Quay lại và system Back nhất quán

Một màn hình có `BackHandler` mở dialog nếu dirty, nhưng nút mũi tên trên TopAppBar luôn gọi `navController.popBackStack()`.

Hãy tổ chức một hàm `requestExit()` dùng chung để cả hai đều gọi. Nêu điều kiện bật `BackHandler` sao cho màn hình clean vẫn được Navigation xử lý bình thường.

### Bài 4 — Phân biệt lỗi lưu và trạng thái đồng bộ

Ứng dụng offline-first đã lưu thay đổi thành công vào Room nhưng WorkManager chưa đồng bộ vì mất mạng. Người dùng nhấn Back. Có nên hiện dialog “Bỏ thay đổi chưa lưu” không? Phân biệt cảnh báo draft chưa lưu với thông báo “Đang chờ đồng bộ”.

### Bài 5 — Cử chỉ Back bị hủy

Người dùng kéo từ mép màn hình để preview màn hình trước nhưng **không hoàn tất cử chỉ**. Hãy giải thích vì sao không được reset draft lúc bắt đầu kéo và điều kiện nào mới được phép mở dialog xác nhận bỏ.

### Bài 6 — Test trạng thái đang lưu

Fake repository giữ `save()` chưa hoàn tất. Người dùng sửa title, bấm Lưu hai lần rồi nhấn Back. Thiết kế test chứng minh:

- `repository.save` chỉ được gọi một lần.
- UI ở lại khi `isSaving = true`.
- Nếu fake trả lỗi, draft vẫn dirty.
- Nếu fake trả thành công, mới phát tín hiệu điều hướng một lần.

### Bài 7 — Hoàn thiện kiến trúc phục hồi bản nháp

Hiện ứng dụng chỉ giữ toàn bộ bản nháp trong `ViewModel + StateFlow`. Người dùng rời app bằng Home, hệ thống hủy tiến trình; khi mở lại, nội dung chưa lưu có thể mất.

Hãy phân biệt cách giải quyết ở tầng UI (saved state nhỏ) và tầng dữ liệu (draft record Room), đồng thời đề xuất chính sách nút Back để không mâu thuẫn với autosave.

### Tự đối chiếu

- **Bài 1:** Không thay đổi thì Back bình thường. Khi body khác baseline, `hasUnsavedChanges = true`; Back mở cảnh báo và chỉ rời khi người dùng xác nhận bỏ hoặc lưu thành công.
- **Bài 2:** `save()` bất đồng bộ, gọi pop ngay có thể hủy ViewModel trước khi lưu hoàn tất hoặc rời màn hình khi lưu thất bại. ViewModel chỉ phát `saveCompleted` sau khi repository trả thành công; Route quan sát và điều hướng một lần, rồi đánh dấu đã xử lý.
- **Bài 3:** Hàm Route gọi `viewModel.requestExit()`, chỉ `onExit()` khi kết quả cho phép. Nút app bar gọi hàm này; `BackHandler(enabled = dirty || saving)` cũng gọi nó. Khi clean, Navigation tự xử lý Back hệ thống.
- **Bài 4:** Nếu dữ liệu đã được lưu bền vững cục bộ, không phải bản nháp chưa lưu. Có thể quay về; UI cần hiển thị trạng thái `PENDING` hoặc “Chờ đồng bộ” theo nghiệp vụ. Không coi offline đồng nghĩa lưu thất bại.
- **Bài 5:** Predictive gesture có thể hủy trước khi cam kết. Chỉ sau khi hành động Back được thực hiện mới đánh giá dirty và mở dialog; ngay cả khi đó, chỉ bỏ draft sau xác nhận rõ ràng.
- **Bài 6:** Fake lưu có thể dùng `CompletableDeferred`/test scheduler để chặn và điều khiển kết quả; xác minh guard saving, số lần gọi và trạng thái trước/sau. Dùng `runTest` và dispatcher test cho ViewModel.
- **Bài 7:** `SavedStateHandle`/`rememberSaveable` phù hợp dữ liệu UI nhỏ và khôi phục có điều kiện, không bảo đảm dữ liệu tài liệu lớn. Room có thể lưu bản nháp bền vững; nếu autosave, cảnh báo Back cần diễn đạt đúng phần nào sẽ bị bỏ, có cần revert không.

## 23. Ghi nhớ

**Back hệ thống, cử chỉ Back và nút Quay lại trong ứng dụng là những đường vào khác nhau của cùng một quyết định: người dùng có thể rời màn hình mà không mất dữ liệu hay không?** Trong Jetpack Compose, dùng `BackHandler` để bảo vệ màn hình khi **dirty/saving**, còn nút TopAppBar gọi cùng hàm yêu cầu thoát. `AlertDialog` cho người dùng lựa chọn rõ **“Tiếp tục sửa”** hoặc **“Bỏ thay đổi”**; dismiss dialog không được tự xóa draft.

Giữ baseline và draft trong **ViewModel + StateFlow**, nhưng chỉ xem dữ liệu đã lưu khi repository/Room báo thành công. Route điều phối `NavController.popBackStack()` sau quyết định hợp lệ; WorkManager có thể tiếp tục đồng bộ khi không có mạng, độc lập với vòng đời màn hình. Cuối cùng, hãy kiểm thử **nút Back, cử chỉ, predictive-back bị hủy, saving/error, deep link và phục hồi bản nháp** trên thiết bị thực tế để bảo đảm điều hướng đúng mà không gây mất nội dung người dùng.
