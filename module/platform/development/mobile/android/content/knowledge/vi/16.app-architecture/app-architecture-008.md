# Giữ Context và tài nguyên Android khỏi lớp logic không cần chúng

Trong một ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, `Context` là điểm truy cập quan trọng tới tài nguyên, hệ thống và các thành phần của nền tảng. Bạn cần nó để khởi tạo cơ sở dữ liệu Room, truy cập `ContentResolver`, đọc tài nguyên trong các thành phần Android, hoặc gọi một số API hệ thống. Nhưng điều đó **không có nghĩa mọi lớp đều cần nhận `Context`**.

Một lớp kiểm tra tiêu đề ghi chú có hợp lệ hay không không cần biết thiết bị đang chạy Android. Một lớp quyết định ghi chú có phải đồng bộ lại hay không không cần đọc chuỗi từ `R.string`. Nếu đưa `Context` và `Resources` vào khắp ViewModel, use case và lớp nghiệp vụ, ứng dụng dễ bị ràng buộc với nền tảng, khó viết unit test thuần Kotlin, dễ rò rỉ tham chiếu đến Activity và khó xử lý thay đổi ngôn ngữ/giao diện.

Bài này thuộc chương **Kiến trúc ứng dụng** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Chúng ta sẽ xây ví dụ ứng dụng sổ tay dùng **Compose → ViewModel/StateFlow → use case → repository → Room**, đồng thời chỉ rõ **lớp nào thực sự cần Android `Context`**, **lớp nào không**, cách hiển thị thông báo bằng resource đa ngôn ngữ, cách thiết lập dependency ở ranh giới ứng dụng và cách kiểm thử độc lập. Kiến trúc này cũng áp dụng khi bổ sung WorkManager, đồng bộ ngoại tuyến và phát hành Google Play.

## 1. Mục tiêu học tập

Khi hoàn thành bài, bạn có thể:

1. Giải thích `Context`, `Application`, `Activity` và `Resources` cung cấp những khả năng gì và vì sao phải phân biệt vòng đời của chúng.
2. Nhận diện những phụ thuộc Android **cần thiết** ở UI hoặc adapter hạ tầng, và những phụ thuộc **không cần thiết** trong domain/use case.
3. Thiết kế một use case kiểm tra và lưu ghi chú **không import `android.*`**, không dùng `R.string` và không giữ tham chiếu tới Activity.
4. Đưa dữ liệu, mã lỗi và sự kiện từ ViewModel ra UI; giải quyết chuỗi/biểu tượng màu sắc bằng `stringResource` và các API Compose ngay tại lớp trình bày.
5. Khởi tạo Room bằng **application context** tại composition root/DI container thay vì tạo database trong mỗi màn hình.
6. Tổ chức repository để giao diện và use case chỉ nhìn thấy **interface**, không nhìn thấy `Context` hoặc chi tiết Room khi không cần.
7. Giải thích khi nào một worker hoặc adapter **được phép dùng `Context`**, và vì sao nó không nên truyền đối tượng đó xuống toàn bộ nghiệp vụ.
8. Viết unit test thuần Kotlin cho validation/use case và kiểm thử riêng phần dùng tài nguyên Android.
9. Kiểm tra các nguy cơ như rò rỉ Activity, chuỗi bị cũ sau đổi ngôn ngữ và sai ngữ nghĩa “đã lưu trên thiết bị”/“đã đồng bộ”.

**Kiến thức trước bài:** Kotlin, coroutine, ViewModel, StateFlow, Compose Material 3, Repository và kiến thức cơ bản về Room. Những đoạn code tách theo trách nhiệm để bạn có thể đưa vào các package/module thích hợp; một số đoạn cần các cấu hình Android/Room tương ứng mới thành ứng dụng có thể chạy.

## 2. Hiểu đúng `Context` và vòng đời

`android.content.Context` là đối tượng cung cấp quyền truy cập nhiều dịch vụ, thông tin và tài nguyên gắn với môi trường Android. Những khả năng thường gặp:

| Nhu cầu | API/đối tượng Android thường dùng | Tầng nên thực hiện |
| --- | --- | --- |
| Lấy chuỗi đã dịch trong giao diện | `stringResource(R.string...)`, hoặc `Context.getString(...)` ở vị trí cần thiết | UI/Android adapter |
| Lấy màu, hình, theme | `MaterialTheme`, `painterResource`, resource và theme | UI |
| Tạo Room database | `Room.databaseBuilder(context, ...)` | Composition root/data infrastructure |
| Truy cập nội dung qua URI được cấp quyền | `ContentResolver` | Android adapter/data source |
| Đăng ký công việc nền | `WorkManager.getInstance(context)` | Infrastructure/điều phối background |
| Hiển thị Activity, xin quyền, mở picker | Activity/Activity Result API | UI/Android boundary |
| Kiểm tra tiêu đề ghi chú rỗng | Kotlin `trim`, `isBlank`, quy tắc độ dài | Domain/use case |
| Quyết định dữ liệu có cần đồng bộ | Phiên bản bản ghi, trạng thái dirty, thời điểm, chính sách | Domain/use case |
| Chuyển NoteEntity thành Note | Mapper Kotlin | Data |
| Hiển thị lỗi nhập tiêu đề | Mã lỗi từ logic + chuỗi đa ngôn ngữ từ resource | Domain phát mã; UI phát chữ |

Điều quan trọng là **trách nhiệm**, không phải câu khẩu hiệu “cấm dùng Context”:

- `Activity` là một `Context` gắn với màn hình, có lifecycle và thông tin theme/cấu hình giao diện.
- `Application` cũng là một `Context` có vòng đời ở phạm vi tiến trình ứng dụng.
- `applicationContext` có thể phù hợp để một thành phần hạ tầng sống lâu như singleton Room database sử dụng mà không giữ Activity.
- `Resources`, `Context.getString`, `R.string` vẫn là phần của **nền tảng Android**; đưa chúng vào lớp logic sẽ khiến lớp đó phụ thuộc Android.
- Ngay cả application context cũng **không nên được truyền khắp nơi** chỉ vì nó ít nguy cơ leak Activity hơn.

### 2.1. Vì sao không giữ Activity trong đối tượng sống lâu?

Giả sử repository được tạo một lần ở phạm vi ứng dụng nhưng nhận Activity:

```kotlin
// Không nên: singleton/repository giữ tham chiếu Activity.
class BadNotesRepository(
    private val activity: Activity
) {
    // ...
}
```

Khi xoay màn hình, Android có thể hủy Activity cũ và tạo Activity mới. Nếu đối tượng sống lâu còn giữ tham chiếu tới Activity cũ, các thành phần gắn với Activity (views, resources và những cấu trúc khác) có thể bị giữ lại ngoài vòng đời mong muốn.

Cách phù hợp hơn khi data source **thật sự** cần Android context để khởi tạo Room:

```kotlin
class AndroidDatabaseFactory(
    private val appContext: Context
) {
    // Dùng appContext để tạo Room.
    // Không giữ Activity ở đây.
}
```

Nhưng nếu một lớp chỉ nhận chuỗi, kiểm tra validation và trả về kết quả, thì giải pháp tốt nhất là **không có tham số Context nào cả**.

### 2.2. Application context không thay thế mọi context

Không nên sửa một anti-pattern bằng câu “thay mọi Activity Context thành applicationContext”.

Application context phù hợp với nhiều đối tượng hạ tầng, nhưng không tự mang toàn bộ ngữ cảnh của màn hình như theme riêng, một số hành vi UI, cửa sổ và luồng xin quyền. Ví dụ:

- Mở hộp thoại, hiển thị UI có theme và quản lý quyền cần thực hiện ở **UI/Activity boundary** theo API phù hợp.
- Một trường nhập Compose nên dùng `MaterialTheme`, `stringResource` trong composition, không nhờ repository tra màu theme.
- Nếu cần chuỗi tùy theo cấu hình ngôn ngữ hiện tại của UI, đừng lưu một chuỗi đã lấy từ application context vào ViewModel vĩnh viễn rồi giả định nó luôn cập nhật khi locale đổi.

**Câu hỏi quyết định:** Lớp này cần truy cập **khả năng Android nào**? Nếu không trả lời được cụ thể, có khả năng nó không nên nhận `Context`.

## 3. Sơ đồ phụ thuộc mong muốn

Một kiến trúc có thể tổ chức như sau:

```mermaid
flowchart TD
    UI["Compose UI\nstringResource, MaterialTheme,\nActivity Result"]
    VM["ViewModel\nStateFlow, sự kiện màn hình"]
    DOMAIN["Use case và domain\nKiểm tra, quyết định lưu, mã lỗi\nKhông import android.*"]
    CONTRACT["NotesRepository (interface)\nDữ liệu và thao tác thuần Kotlin"]
    DATA["RoomNotesRepository\nMapper, DAO"]
    ROOM["Room database/DAO\nAndroid infrastructure"]
    ROOT["Application / DI container\nWiring dependencies"]

    UI --> VM
    VM --> DOMAIN
    DOMAIN --> CONTRACT
    DATA -. "triển khai interface" .-> CONTRACT
    DATA --> ROOM
    ROOT --> DATA
    ROOT --> DOMAIN
    ROOT --> VM
```

Điểm đáng chú ý là **hướng phụ thuộc của source code**:

1. UI biết ViewModel và các loại state để hiển thị.
2. ViewModel biết use case và các kiểu dữ liệu/mã lỗi thích hợp.
3. Use case biết repository **interface**, không biết Room hay Context.
4. Data layer hiện thực interface và biết DAO/Room.
5. Composition root/DI container biết các implementation cụ thể để nối chúng lại.

Về mặt cấu trúc package, bạn có thể có:

```text
domain/
    Note.kt
    NotesRepository.kt
    ValidateNote.kt
    SaveNote.kt

data/
    room/NoteEntity.kt
    room/NoteDao.kt
    room/NotesDatabase.kt
    RoomNotesRepository.kt

ui/editor/
    EditorUiState.kt
    EditorViewModel.kt
    EditorContent.kt
    EditorStrings.kt

app/
    NotesApplication.kt
    AppContainer.kt
```

Đây là **gợi ý tổ chức trách nhiệm**, không bắt buộc mỗi thư mục là một Gradle module. Dù dự án chỉ có một module `app`, bạn vẫn có thể giữ những ranh giới phụ thuộc này.

### 3.1. Phụ thuộc hướng vào trong

Lớp domain có thể được dùng từ app Android, bài kiểm thử JVM hoặc một ứng dụng khác mà không cần khởi tạo Activity. Tầng ngoài phụ thuộc tầng trong; tầng trong không nên buộc phải import thứ của tầng ngoài chỉ để làm công việc thuần Kotlin.

**Không nhầm** “domain cần repository” với “domain cần Room repository”: interface là **hợp đồng**, còn Room là **một implementation**.

## 4. Ví dụ sai: business logic tự lấy tài nguyên

Giả sử bạn muốn kiểm tra tiêu đề ghi chú và hiển thị lỗi “Vui lòng nhập tiêu đề”.

Mẫu thường gặp:

```kotlin
// Anti-pattern: logic bị gắn với Android Context.
class BadValidateNote(
    private val context: Context
) {
    fun errorFor(title: String): String? {
        return if (title.isBlank()) {
            context.getString(R.string.error_title_required)
        } else {
            null
        }
    }
}
```

Vấn đề không phải câu lệnh `isBlank()` sai, mà là lớp validation:

- Phụ thuộc `Context` và `R.string` dù chỉ kiểm tra một chuỗi.
- Khó chạy unit test thuần JVM nếu muốn cô lập hoàn toàn khỏi Android resources.
- Có thể giữ tham chiếu Android không cần thiết.
- Trộn **quy tắc nghiệp vụ** với **cách diễn đạt lỗi bằng ngôn ngữ**.
- Khi thông báo cho web/CLI hoặc một UI khác, phải viết lại hoặc giả lập Android context.

Một anti-pattern tương tự ở ViewModel:

```kotlin
// Không nên chỉ để dựng câu lỗi ở ViewModel.
class BadEditorViewModel(
    private val context: Context
) : ViewModel() {

    fun titleError(title: String): String? =
        if (title.isBlank()) {
            context.getString(R.string.error_title_required)
        } else {
            null
        }
}
```

Thay vì trả chuỗi Android ở tầng logic, trả một **mã lỗi có kiểu dữ liệu rõ** rồi để lớp trình bày chuyển mã đó thành văn bản.

## 5. Domain model và validation thuần Kotlin

Trước tiên, định nghĩa kiểu dữ liệu và quy tắc validation không import bất kỳ lớp Android nào.

```kotlin
data class Note(
    val id: String,
    val title: String,
    val body: String
)

enum class NoteIssue {
    TITLE_REQUIRED,
    TITLE_TOO_LONG,
    BODY_REQUIRED
}

sealed interface NoteValidation {
    data class Valid(
        val title: String,
        val body: String
    ) : NoteValidation

    data class Invalid(
        val issue: NoteIssue
    ) : NoteValidation
}

class ValidateNote {
    operator fun invoke(
        rawTitle: String,
        rawBody: String
    ): NoteValidation {
        val title = rawTitle.trim()
        val body = rawBody.trim()

        return when {
            title.isEmpty() ->
                NoteValidation.Invalid(NoteIssue.TITLE_REQUIRED)

            title.length > 80 ->
                NoteValidation.Invalid(NoteIssue.TITLE_TOO_LONG)

            body.isEmpty() ->
                NoteValidation.Invalid(NoteIssue.BODY_REQUIRED)

            else ->
                NoteValidation.Valid(title, body)
        }
    }
}
```

Giải thích:

- `NoteIssue` là **ý nghĩa của lỗi**, không phải văn bản tiếng Việt hoặc id tài nguyên.
- `ValidateNote` không truy cập Android, internet, database hay đồng hồ.
- `trim()` là quy tắc minh họa cho ứng dụng sổ tay. Nếu người dùng viết văn bản có định dạng/thụt dòng quan trọng, sản phẩm có thể chỉ dùng `isBlank()` để kiểm tra rỗng và **giữ nguyên nội dung body** khi lưu.
- `title.length` đếm số đơn vị UTF-16, không nhất thiết trùng số grapheme mà người dùng nhìn thấy. Với giới hạn theo số ký tự hiển thị, cần chính sách Unicode rõ ràng.

**Đây là một quy tắc nghiệp vụ cụ thể**, có thể được kiểm tra bằng JUnit thông thường mà không cần `Context`, `Resources` hay emulator.

### 5.1. Mã lỗi thay cho chuỗi có nghĩa gì?

So sánh hai kiểu kết quả:

```kotlin
// Trộn business logic với nội dung tiếng Việt:
fun validateTitle(title: String): String? =
// ...

// Giữ business logic độc lập với cách hiển thị:
fun validateTitle(title: String): NoteIssue? =
// ...
```

Ở ví dụ thứ hai, ứng dụng Android có thể hiển thị:

- Tiếng Việt: “Vui lòng nhập tiêu đề”.
- Tiếng Anh: “Enter a title”.
- Một giao diện khác: mã lỗi có cấu trúc phù hợp.

Tất cả đều xuất phát từ cùng một **`NoteIssue.TITLE_REQUIRED`**. Quy tắc không phụ thuộc việc câu lỗi sẽ được đọc bằng TalkBack, hiển thị trong `supportingText` hay ghi nhận trong test.

### 5.2. Validation và UI có thể có tiêu chí khác nhau

Một nghiệp vụ không cho tiêu đề trống, nhưng UI có thể quyết định:

- Chưa hiển thị lỗi khi mới mở form.
- Chỉ hiển thị lỗi sau khi bấm Lưu.
- Xóa thông báo lỗi khi người dùng sửa thành đúng.
- Đặt focus tới trường lỗi đầu tiên khi cần.

Những quyết định **khi nào và ở đâu hiển thị** thuộc UI/ViewModel. Quy tắc **đầu vào nào hợp lệ** vẫn thuộc validation.

## 6. Interface repository nằm ngoài Android infrastructure

Use case cần lưu ghi chú, nhưng không cần biết Room lưu bằng SQLite ra sao. Định nghĩa hợp đồng:

```kotlin
import kotlinx.coroutines.flow.Flow

interface NotesRepository {
    fun observeNotes(): Flow<List<Note>>

    suspend fun upsert(note: Note)
}
```

Những gì interface **không chứa**:

- Không có `Context`.
- Không yêu cầu truyền `Activity`.
- Không trả `NoteEntity` của Room.
- Không trả `android.content.res.Resources`.
- Không dùng `R.string` để biểu diễn thành công/thất bại.

Trong dự án nhỏ, interface này có thể nằm chung module, nhưng không nên đặt việc dựng database vào use case.

### 6.1. Viết use case SaveNote

```kotlin
sealed interface SaveNoteResult {
    object Saved : SaveNoteResult

    data class Rejected(
        val issue: NoteIssue
    ) : SaveNoteResult
}

class SaveNote(
    private val repository: NotesRepository,
    private val validateNote: ValidateNote
) {
    suspend operator fun invoke(
        noteId: String,
        title: String,
        body: String
    ): SaveNoteResult {
        return when (
            val result = validateNote(title, body)
        ) {
            is NoteValidation.Invalid -> {
                SaveNoteResult.Rejected(result.issue)
            }

            is NoteValidation.Valid -> {
                repository.upsert(
                    Note(
                        id = noteId,
                        title = result.title,
                        body = result.body
                    )
                )
                SaveNoteResult.Saved
            }
        }
    }
}
```

Tại sao đây là vị trí hợp lý?

1. Xác thực trước khi ghi dữ liệu.
2. Không cho phép một form sai gọi repository.
3. Trả về mã lỗi có kiểu dữ liệu rõ, không gọi `getString`.
4. Trả `Saved` **chỉ sau khi `repository.upsert` hoàn tất bình thường**.
5. Có thể dùng fake repository để kiểm tra.
6. Không có phụ thuộc Android nào trong use case.

Một exception của repository vẫn có thể xảy ra do I/O. Use case ví dụ **không nuốt** lỗi hạ tầng; ViewModel hoặc một lớp xử lý kết quả ở ranh giới phù hợp sẽ chuyển ngoại lệ thành trạng thái UI. Với ứng dụng lớn, repository có thể trả `Result`/error type có cấu trúc thay vì để ngoại lệ tự đi lên; điều quan trọng là phân biệt **dữ liệu không hợp lệ** với **ghi dữ liệu thất bại**.

## 7. Chuyển mã lỗi thành tài nguyên ở tầng trình bày

Tài nguyên đa ngôn ngữ là nhu cầu rất thật của Android. Chúng không cần bị loại bỏ; chỉ cần được giải quyết **ở đúng tầng**.

Ví dụ khai báo một số chuỗi trong `res/values/strings.xml`:

```xml
<resources>
    <string name="editor_title">Soạn ghi chú</string>
    <string name="note_title_label">Tiêu đề</string>
    <string name="note_body_label">Nội dung</string>
    <string name="save_note">Lưu ghi chú</string>
    <string name="saving_note">Đang lưu...</string>
    <string name="saved_locally">Đã lưu trên thiết bị.</string>
    <string name="save_failed">Không thể lưu ghi chú. Hãy thử lại.</string>
    <string name="error_title_required">Vui lòng nhập tiêu đề.</string>
    <string name="error_title_too_long">Tiêu đề quá dài.</string>
    <string name="error_body_required">Vui lòng nhập nội dung.</string>
</resources>
```

Đây là **ví dụ nội dung resource**, không phải chỉ thị tạo hoặc sửa tệp XML trong nhiệm vụ STEP 4 này. Trong dự án thật, tạo bản dịch tương ứng trong các thư mục resource theo locale như `values-en` theo yêu cầu sản phẩm.

### 7.1. Mapping từ mã lỗi sang resource ID

Đặt hàm ánh xạ này trong package **UI/presentation**, nơi được phép biết `R` và `@StringRes`:

```kotlin
import androidx.annotation.StringRes

@StringRes
fun NoteIssue.messageRes(): Int = when (this) {
    NoteIssue.TITLE_REQUIRED ->
        R.string.error_title_required

    NoteIssue.TITLE_TOO_LONG ->
        R.string.error_title_too_long

    NoteIssue.BODY_REQUIRED ->
        R.string.error_body_required
}
```

Giờ Compose có thể hiển thị chuỗi theo cấu hình giao diện:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource

@Composable
fun ValidationMessage(issue: NoteIssue?) {
    if (issue != null) {
        Text(text = stringResource(issue.messageRes()))
    }
}
```

**Ranh giới đã được giữ:**

- Domain trả `NoteIssue.TITLE_REQUIRED`.
- ViewModel truyền mã lỗi trong state.
- UI ánh xạ mã lỗi sang `R.string`.
- `stringResource` lấy chuỗi theo resource/configuration của Compose tại thời điểm hiển thị.

Domain không cần phụ thuộc `androidx.annotation.StringRes`; annotation đó được sử dụng **ở presentation mapping**, không làm rò rỉ loại dữ liệu Android vào hợp đồng domain.

### 7.2. Vì sao không trả `R.string.error_title_required` từ domain?

Vì `R.string` là một số nguyên gắn với resource của ứng dụng Android. Nếu domain trả trực tiếp nó, use case phải biết resource ID và cấu trúc module UI. Trong khi đó, domain có thể cần tái sử dụng trong test JVM hoặc một nguồn hiển thị khác.

Dùng enum/sealed error type giữ ý nghĩa, còn resource ID chỉ là **một phương thức trình bày**.

### 7.3. Thông báo có đối số động

Giả sử sản phẩm hiển thị:

```text
Tiêu đề không được vượt quá 80 ký tự.
```

Không nên để domain gọi `getString(R.string..., 80)`. Nó có thể trả thông tin có cấu trúc, chẳng hạn `NoteIssue.TitleTooLong(maxLength = 80)` nếu kiểu lỗi được mở rộng thành sealed hierarchy. Tầng UI dùng `stringResource(R.string.error_title_too_long, maxLength)` với resource có placeholder hợp lệ.

Việc **diễn giải lỗi** nằm ở domain; việc **chọn ngôn ngữ và định dạng văn bản** nằm ở presentation.

## 8. ViewModel giữ state, không cần `Context` để hiện chuỗi

ViewModel nên nhận những collaborator đủ hẹp: use case, repository interface, hoặc một loại cấu hình không phụ thuộc Android nếu thật sự cần.

Ví dụ state cho form:

```kotlin
enum class EditorStatus {
    SAVED_LOCALLY,
    SAVE_FAILED
}

data class EditorUiState(
    val title: String = "",
    val body: String = "",
    val isSaving: Boolean = false,
    val issue: NoteIssue? = null,
    val status: EditorStatus? = null
)
```

State **không lưu một chuỗi lỗi đã được dịch**; nó lưu mã lỗi và trạng thái có ý nghĩa. Compose chuyển chúng thành resource tương ứng.

### 8.1. ViewModel mẫu

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class EditorViewModel(
    private val saveNote: SaveNote,
    private val noteId: String
) : ViewModel() {

    private val _uiState = MutableStateFlow(EditorUiState())
    val uiState: StateFlow<EditorUiState> =
        _uiState.asStateFlow()

    fun onTitleChanged(value: String) {
        _uiState.update { current ->
            if (current.isSaving) current
            else current.copy(
                title = value,
                issue = null,
                status = null
            )
        }
    }

    fun onBodyChanged(value: String) {
        _uiState.update { current ->
            if (current.isSaving) current
            else current.copy(
                body = value,
                issue = null,
                status = null
            )
        }
    }

    fun save() {
        val snapshot = _uiState.value
        if (snapshot.isSaving) return

        // Giả định các callback UI được xử lý tuần tự trên Main.
        // Đánh dấu đang lưu trước khi khởi chạy coroutine.
        _uiState.update {
            it.copy(
                isSaving = true,
                issue = null,
                status = null
            )
        }

        viewModelScope.launch {
            try {
                when (
                    val result = saveNote(
                        noteId = noteId,
                        title = snapshot.title,
                        body = snapshot.body
                    )
                ) {
                    SaveNoteResult.Saved -> {
                        _uiState.update {
                            it.copy(
                                isSaving = false,
                                status = EditorStatus.SAVED_LOCALLY
                            )
                        }
                    }

                    is SaveNoteResult.Rejected -> {
                        _uiState.update {
                            it.copy(
                                isSaving = false,
                                issue = result.issue
                            )
                        }
                    }
                }
            } catch (cancel: CancellationException) {
                _uiState.update {
                    it.copy(isSaving = false)
                }
                throw cancel
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        isSaving = false,
                        status = EditorStatus.SAVE_FAILED
                    )
                }
            }
        }
    }
}
```

Trong code trên:

- ViewModel không yêu cầu `Activity`, `Context`, `Resources` hay `R.string`.
- Lỗi validation vẫn được giữ như `NoteIssue`, sẵn cho UI ánh xạ.
- ViewModel quyết định thời điểm báo lưu cục bộ thành công và chặn submit lặp **trong một luồng sự kiện UI**.
- Khi người dùng sửa nội dung sau khi lưu, `status` được xóa để không tuyên bố bản mới đã lưu.
- `CancellationException` được ném lại, tránh biến hủy coroutine thành lỗi I/O bình thường.
- Bản chụp `snapshot` bảo đảm đang lưu một phiên bản xác định. Ví dụ cũng khóa nhập khi `isSaving` để giảm tình huống text thay đổi trong lúc ghi.

**Giới hạn:** Đây là ViewModel minh họa cho một form, giả định sự kiện được gọi từ UI trên main thread. Với nhiều nguồn submit đồng thời, cần cơ chế đồng bộ/idempotency và kiểm soát phiên bản ở tầng nghiệp vụ/dữ liệu. `noteId` phải ổn định qua các lần retry; muốn phục hồi sau process death cần chiến lược `SavedStateHandle`/bản nháp bền vững thay vì tạo id mới mỗi lần compose.

### 8.2. Khi nào ViewModel thực sự cần Android API?

Một số trường hợp ViewModel dùng `SavedStateHandle` để giữ id điều hướng hoặc dữ liệu UI nhỏ; đây là thành phần Jetpack chuyên dụng, **không có nghĩa cần đưa `Context` vào mọi ViewModel**.

Nếu một ứng dụng có lý do rất cụ thể để ViewModel sử dụng một API Android, hãy cân nhắc:

1. Có thể chuyển trách nhiệm sang Android-facing adapter không?
2. Có thể cung cấp interface hoặc value thuần Kotlin thay thế không?
3. Phạm vi lifetime của Android object có an toàn không?
4. Có thể viết test mà không tạo Activity thật không?

`AndroidViewModel` tồn tại cho nhu cầu nhận `Application`, nhưng **không phải lựa chọn mặc định** cho mọi ViewModel. Đưa app context vào ViewModel chỉ để gọi `getString` thường là dấu hiệu cần chuyển việc định dạng văn bản sang UI.

## 9. Compose giải quyết tài nguyên ở nơi hiển thị

Compose là nơi thích hợp để quyết định màu, font, icon, văn bản, semantics và cách trình bày thông báo.

```kotlin
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp

@Composable
fun EditorContent(
    state: EditorUiState,
    onTitleChanged: (String) -> Unit,
    onBodyChanged: (String) -> Unit,
    onSave: () -> Unit,
    modifier: Modifier = Modifier
) {
    val titleIssue = state.issue?.takeIf {
        it == NoteIssue.TITLE_REQUIRED ||
            it == NoteIssue.TITLE_TOO_LONG
    }
    val bodyIssue = state.issue?.takeIf {
        it == NoteIssue.BODY_REQUIRED
    }

    Column(
        modifier = modifier
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = stringResource(R.string.editor_title),
            style = MaterialTheme.typography.headlineSmall
        )

        OutlinedTextField(
            value = state.title,
            onValueChange = onTitleChanged,
            label = {
                Text(stringResource(R.string.note_title_label))
            },
            enabled = !state.isSaving,
            isError = titleIssue != null,
            supportingText = {
                if (titleIssue != null) {
                    Text(stringResource(titleIssue.messageRes()))
                }
            },
            singleLine = true,
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = state.body,
            onValueChange = onBodyChanged,
            label = {
                Text(stringResource(R.string.note_body_label))
            },
            enabled = !state.isSaving,
            isError = bodyIssue != null,
            supportingText = {
                if (bodyIssue != null) {
                    Text(stringResource(bodyIssue.messageRes()))
                }
            },
            minLines = 5,
            modifier = Modifier.fillMaxWidth()
        )

        when (state.status) {
            EditorStatus.SAVED_LOCALLY ->
                Text(stringResource(R.string.saved_locally))

            EditorStatus.SAVE_FAILED ->
                Text(
                    text = stringResource(R.string.save_failed),
                    color = MaterialTheme.colorScheme.error
                )

            null -> Unit
        }

        Button(
            onClick = onSave,
            enabled = !state.isSaving
        ) {
            Text(
                stringResource(
                    if (state.isSaving) R.string.saving_note
                    else R.string.save_note
                )
            )
        }
    }
}
```

Tất cả lệnh `stringResource(...)` nằm **trong composable** và không “chảy ngược” xuống use case. `MaterialTheme` được dùng để lấy màu và typography theo giao diện, không đặt màu lỗi trong lớp domain.

### 9.1. Route đọc ViewModel

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun EditorRoute(viewModel: EditorViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    EditorContent(
        state = state,
        onTitleChanged = viewModel::onTitleChanged,
        onBodyChanged = viewModel::onBodyChanged,
        onSave = viewModel::save
    )
}
```

Cách chia vai trò:

- **Route** biết ViewModel và vòng đời thu thập StateFlow.
- **Content** chỉ nhận state/callback, sử dụng resource và theme.
- **ViewModel** chỉ nhận use case và id, không biết Activity hoặc màu sắc.
- **Use case** chỉ nhận repository interface và validation.

Điều này giúp tạo Compose Preview cho trạng thái thiếu tiêu đề, đang lưu hoặc lỗi lưu mà không cần khởi tạo Room.

### 9.2. Đừng lưu `Context` từ `LocalContext.current` vào ViewModel

Một số composable có thể truy cập `LocalContext.current` khi thực sự cần gọi Android API liên quan đến UI. Nhưng đây không phải lý do để truyền nó vào ViewModel rồi lưu trong một field:

```kotlin
// Không nên dùng như lối tắt kiến trúc:
@Composable
fun BadEditorRoute(viewModel: SomeViewModel) {
    val context = LocalContext.current
    // viewModel.rememberContext(context) // Không nên.
}
```

Composables có thể được tạo lại; Activity/context hiển thị cũng có thể thay đổi. Nếu muốn lấy chuỗi, **dùng `stringResource` ngay tại UI**. Nếu muốn mở picker/permission, dùng Activity Result API và adapter cần thiết. Nếu muốn Room, tạo database ở composition root bằng application context.

## 10. Vì sao `Context.getString` trong ViewModel dễ gây sai khi đổi ngôn ngữ?

Giả sử người dùng chuyển ngôn ngữ giao diện trong lúc biểu mẫu đang mở:

1. Trước đó ViewModel đã gọi `context.getString(R.string.save_failed)` và lưu giá trị `"Không thể lưu ghi chú."` trong `uiState.message`.
2. Người dùng đổi ngôn ngữ ứng dụng sang tiếng Anh.
3. Compose có thể được tái tạo hoặc cấu hình resource thay đổi, nhưng giá trị `message` là **chuỗi đã xử lý từ trước**.
4. Nếu state không được cập nhật, giao diện vẫn hiển thị chuỗi tiếng Việt cũ dù các nhãn khác đã dùng resource mới.

Khi state chỉ lưu `EditorStatus.SAVE_FAILED` và Compose dùng `stringResource(R.string.save_failed)`, chuỗi được quyết định theo resource/configuration của UI tại thời điểm hiển thị.

Tương tự với màu theme: nếu ViewModel lưu một màu lấy từ theme cũ, dark mode hoặc thay đổi theme có thể không được phản ánh đúng. Nên giữ giá trị nghiệp vụ như `isError`, `isSelected` rồi để UI quyết định màu.

**Phân biệt:** Một chuỗi do người dùng tự nhập (tiêu đề/nội dung ghi chú) đương nhiên phải được giữ như dữ liệu. Không phải **mọi `String` trong ViewModel đều sai**; điều cần tránh là đưa **chuỗi hiển thị phụ thuộc cấu hình Android** vào logic không có trách nhiệm trình bày.

## 11. Triển khai repository bằng Room trong data layer

Room là một trường hợp chính đáng cần Android context **ở ranh giới khởi tạo database**, không phải trong từng use case.

Ví dụ entity và DAO:

```kotlin
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.RoomDatabase
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val body: String
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY title")
    fun observeAll(): Flow<List<NoteEntity>>

    @Upsert
    suspend fun upsert(note: NoteEntity)
}

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

**Các lớp trên thuộc Android data infrastructure**. `NoteEntity` có annotation Room, nên nó **không phải** model domain `Note`.

Adapter hiện thực hợp đồng thuần Kotlin:

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class RoomNotesRepository(
    private val dao: NoteDao
) : NotesRepository {

    override fun observeNotes(): Flow<List<Note>> {
        return dao.observeAll().map { entities ->
            entities.map { entity ->
                Note(
                    id = entity.id,
                    title = entity.title,
                    body = entity.body
                )
            }
        }
    }

    override suspend fun upsert(note: Note) {
        dao.upsert(
            NoteEntity(
                id = note.id,
                title = note.title,
                body = note.body
            )
        )
    }
}
```

**Một chi tiết có giá trị:** `RoomNotesRepository` chỉ nhận `NoteDao` — nó **không tự nhận `Context`** bởi vì nhu cầu tạo database đã được giải quyết ở nơi khác. Nếu một implementation thực sự cần một system service khác, nó có thể nhận một adapter có phạm vi hẹp; không mặc định thêm `Context` vào interface domain.

### 11.1. Room entity không nên “đi xuyên” qua domain/UI

Nếu domain nhận `NoteEntity` thì các use case phụ thuộc annotation, schema và cấu trúc lưu trữ. Khi đổi Room sang nguồn dữ liệu khác, thay đổi có thể lan tới logic.

Trong ứng dụng nhỏ có thể lựa chọn chia sẻ một model vì lý do đơn giản, nhưng nếu mục tiêu là kiểm thử độc lập và tách phụ thuộc, **mapper giữa data model và domain model** là cách rõ ràng.

### 11.2. Room sử dụng application context ở đâu?

Khi tạo database:

```kotlin
val database = Room.databaseBuilder(
    context.applicationContext,
    NotesDatabase::class.java,
    "notes.db"
).build()
```

Đây là code của composition root/data setup, **không đặt trong `onValueChange` của TextField**, không tạo lại mỗi lần composable recomposition và không xây mỗi database riêng cho từng ViewModel.

Room có thể dùng `Flow` để quan sát thay đổi và `suspend` DAO để ghi; lớp domain vẫn chỉ biết `Flow<List<Note>>` và `suspend fun upsert(note)`.

## 12. Composition root: tạo dependency tại ranh giới Android

Lớp cao nhất của ứng dụng có thể biết Android, Room, các concrete implementation và cách lắp ghép chúng. Ví dụ manual dependency injection rất nhỏ:

```kotlin
import android.content.Context
import androidx.room.Room

class AppContainer(context: Context) {
    private val database: NotesDatabase =
        Room.databaseBuilder(
            context.applicationContext,
            NotesDatabase::class.java,
            "notes.db"
        ).build()

    val notesRepository: NotesRepository =
        RoomNotesRepository(database.noteDao())

    val validateNote = ValidateNote()

    val saveNote = SaveNote(
        repository = notesRepository,
        validateNote = validateNote
    )
}
```

Điều quan trọng ở đây là **phạm vi lưu trữ dependency**:

- AppContainer được tạo một lần trong mỗi tiến trình ứng dụng.
- Room database có phạm vi dài phù hợp, không giữ Activity.
- `SaveNote` chỉ nhận `NotesRepository` và `ValidateNote`; không cần biết đối tượng `Context` được dùng để tạo Room ở đâu.
- Khi kiểm thử use case, tạo `SaveNote(FakeNotesRepository(), ValidateNote())` mà không cần AppContainer hay Room.

### 12.1. Application tạo container

```kotlin
import android.app.Application

class NotesApplication : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(applicationContext)
    }
}
```

Cấu hình `AndroidManifest.xml` (đoạn minh họa):

```xml
<application
    android:name=".NotesApplication"
    ... >
    <!-- Activities/other app declarations -->
</application>
```

Bạn phải khai báo đúng tên package/class và cấu hình manifest thực tế trong dự án. `AppContainer` không bắt buộc phải là giải pháp cuối cùng: với ứng dụng lớn có thể dùng Hilt hoặc một DI framework phù hợp để tạo và cung cấp dependencies. **Nguyên tắc ranh giới không thay đổi** — use case không nên nhận Activity/Resources chỉ vì DI container có thể cấp chúng.

### 12.2. Vì sao không tạo Room trong mỗi Activity?

Một Activity có thể được tái tạo khi cấu hình thay đổi; nếu tạo database ở đó và không quản lý lifecycle/caching đúng cách, bạn có thể tốn tài nguyên, nhân bản các dependency hoặc vô tình giữ tham chiếu Activity.

Một DB instance ở phạm vi application theo khuyến nghị kiến trúc thường phù hợp hơn. Tuy nhiên, việc chia sẻ một instance không có nghĩa bạn có thể bỏ qua migration, schema export, backup và kiểm thử dữ liệu ở bản phát hành.

### 12.3. `Activity` vẫn là nơi xử lý quyền và điều hướng

Không cần đẩy mọi hoạt động Android vào AppContainer. Chẳng hạn:

- Quyền chọn tệp/ảnh và nhận kết quả: Activity/Compose Activity Result APIs.
- Điều hướng màn hình: UI/navigation.
- Kích hoạt một tác vụ nền theo thao tác người dùng: gửi lệnh qua abstraction hoặc coordinator thích hợp, với adapter WorkManager tại boundary.
- Hiển thị thông báo thành công/lỗi: Compose UI, dùng resource.

Một ứng dụng có thể có **nhiều Android-facing boundary**: Activity, worker, receiver, content provider, DAO. Domain logic ở giữa không cần biết chúng.

## 13. Khởi tạo ViewModel mà không truyền Context

ViewModel cần `SaveNote` và `noteId`. Một factory đơn giản có thể nhận hai giá trị đó từ composition root/route:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider

class EditorViewModelFactory(
    private val saveNote: SaveNote,
    private val noteId: String
) : ViewModelProvider.Factory {

    override fun <T : ViewModel> create(
        modelClass: Class<T>
    ): T {
        require(
            modelClass.isAssignableFrom(
                EditorViewModel::class.java
            )
        ) {
            "Không hỗ trợ ViewModel: $modelClass"
        }

        @Suppress("UNCHECKED_CAST")
        return EditorViewModel(
            saveNote = saveNote,
            noteId = noteId
        ) as T
    }
}
```

Một điểm gọi trong UI có thể dùng:

```kotlin
// Đoạn tích hợp: container và noteId đã được cung cấp
// bởi Application / route điều hướng tương ứng.
val factory = EditorViewModelFactory(
    saveNote = container.saveNote,
    noteId = noteId
)

// Trong composable có đúng ViewModelStoreOwner:
val viewModel: EditorViewModel = viewModel(factory = factory)

EditorRoute(viewModel)
```

Đây là **đoạn tích hợp**, không phải code độc lập có đủ thông tin route/Activity. Cần import `androidx.lifecycle.viewmodel.compose.viewModel` nếu dùng Compose ViewModel API, giữ `noteId` ổn định, và cung cấp ViewModel trong scope phù hợp. Với Hilt, các bước wiring thay đổi nhưng ViewModel vẫn có thể chỉ yêu cầu use case.

### 13.1. Id phải ổn định qua thay đổi cấu hình

Không tạo id mới **mỗi lần recomposition** hoặc mỗi lần bấm Lưu. Với ghi chú đang chỉnh sửa, id thường là tham số của navigation destination. Với ghi chú mới, có thể cấp id một lần theo quá trình tạo bản nháp và quản lý qua `SavedStateHandle`/nguồn dữ liệu thích hợp.

Nếu Activity bị tái tạo và bạn truyền một id khác cho cùng một `ViewModelStoreOwner`, factory mới **không tự bảo đảm** instance ViewModel đang tồn tại nhận tham số mới. Cần thiết kế scope và navigation sao cho id của destination được quản lý nhất quán.

### 13.2. Có cần `SavedStateHandle` không?

`SavedStateHandle` giúp ViewModel nhận và lưu một lượng nhỏ trạng thái có thể phục hồi theo cơ chế Android, ví dụ id ghi chú. Điều đó khác với việc truyền toàn bộ `Context` vào ViewModel.

Dù có SavedStateHandle, **văn bản ghi chú quan trọng và các bản nháp dài** thường cần lưu xuống Room hoặc nguồn bền vững theo chính sách sản phẩm. Không coi SavedStateHandle là cơ sở dữ liệu thay thế.

## 14. Khi nào lớp data hoặc service thực sự được phép dùng Context?

Không nên hiểu bài này như quy tắc “mọi class phải thuần Kotlin”. Có những adapter được viết **chính để truy cập Android**. Dùng Context tại đúng adapter là hợp lý.

### 14.1. Room và DataStore

- Room database builder cần context để xác định vị trí lưu trữ và tích hợp Android.
- Một DataStore Android implementation có thể cần application context hoặc phần mở rộng gắn với Context để khởi tạo nguồn lưu.
- Lớp domain chỉ nên nhìn thấy interface thao tác dữ liệu, ví dụ `UserPreferencesRepository` hoặc `NotesRepository`.

Nếu một repository thật sự thực hiện Android-specific I/O, nó được phép phụ thuộc Android trong **implementation**, nhưng không nhất thiết phơi phụ thuộc đó vào interface hoặc use case.

### 14.2. ContentResolver và URI quyền truy cập

Khi người dùng đính kèm ảnh/tệp vào ghi chú, Android-facing adapter có thể cần `ContentResolver` để mở nội dung theo URI được cấp quyền. Domain có thể nhận **dữ liệu đã được trích xuất** hoặc một interface như `AttachmentReader` thay vì trực tiếp gọi `context.contentResolver`.

Ví dụ hợp đồng phía logic:

```kotlin
data class AttachmentData(
    val name: String,
    val bytes: ByteArray
)

interface AttachmentReader {
    suspend fun read(attachmentId: String): AttachmentData
}
```

Đây chỉ là một hợp đồng minh họa. Với tệp lớn, **không nên luôn đọc toàn bộ vào ByteArray**; cân nhắc stream/file abstraction, giới hạn kích thước và cách quản lý quyền URI. Việc yêu cầu người dùng chọn tệp và xin quyền thuộc Android boundary.

### 14.3. Notification, alarm và WorkManager

Nếu cần tạo thông báo hệ thống, lên lịch việc nền hoặc đọc một system service, adapter sẽ làm việc với Android Context. Nhưng một use case như “danh sách ghi chú nào cần đồng bộ?” có thể thuần Kotlin.

Tách **quyết định nghiệp vụ** khỏi **cơ chế triển khai Android** thường làm cả hai phần dễ kiểm tra hơn.

### 14.4. Context ngắn hạn không nhất thiết phải được lưu giữ

Ngay trong UI, đôi khi bạn cần đọc Context tạm thời để gọi API không có Compose wrapper. Điều cần tránh là **lưu giữ một tham chiếu Activity quá vòng đời của nó**, ví dụ trong singleton, coroutine sống lâu hoặc biến static.

Nếu một callback dùng Context trong phạm vi tương tác màn hình và không giữ nó ngoài đời sống màn hình, rủi ro khác với việc repository singleton giữ cùng đối tượng mãi mãi. Cần đánh giá bằng **thời gian sống** và **trách nhiệm**.

## 15. WorkManager: Context ở worker, logic ở use case

WorkManager là thành phần Android dành cho công việc nền có yêu cầu duy trì và điều kiện chạy phù hợp, ví dụ đồng bộ các ghi chú đã lưu offline khi có mạng.

Một `CoroutineWorker` nhận `Context` và `WorkerParameters` theo API Android. Đây là **lớp hạ tầng phù hợp để dùng Context**. Nhưng chính sách xác định bản ghi nào cần đồng bộ, xử lý phiên bản và xung đột nên được đặt ở collaborator chuyên trách.

Ví dụ hợp đồng độc lập Android:

```kotlin
interface SyncNotes {
    suspend operator fun invoke()
}
```

Ví dụ worker nhận collaborator qua constructor:

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.io.IOException

class NotesSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val syncNotes: SyncNotes
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        return try {
            syncNotes()
            Result.success()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (io: IOException) {
            Result.retry()
        } catch (error: Exception) {
            Result.failure()
        }
    }
}
```

**Lưu ý bắt buộc khi tích hợp:** WorkManager **không tự khởi tạo** constructor ba tham số này bằng factory mặc định. Bạn cần **custom WorkerFactory** hoặc cơ chế tích hợp DI (ví dụ Hilt WorkManager integration) để cung cấp `SyncNotes`. Đoạn code chỉ minh họa **ranh giới worker/use case**, không phải worker có thể đăng ký chạy ngay nếu chưa cấu hình injection và scheduling.

### 15.1. Vì sao cần phân biệt lỗi?

Trong ví dụ, `IOException` được xem là lý do có thể thử lại, còn lỗi khác được xem là thất bại. Đây là chính sách **minh họa**, không áp cho mọi API:

- HTTP 401 do hết phiên đăng nhập có thể cần đăng nhập lại, không retry mãi.
- HTTP 429/rate limit cần chính sách backoff thích hợp.
- Xung đột dữ liệu có thể cần merge/giải quyết phiên bản.
- `CancellationException` phải được truyền tiếp để WorkManager/coroutine kiểm soát hủy.
- Khi công việc đã hoàn tất, cần tránh gửi lại ghi chú trùng với thao tác không idempotent.

Có thể kiểm thử `SyncNotes` bằng fake repository/server trước khi chạy instrumentation test cho WorkerFactory và WorkManager.

### 15.2. Không truyền Context từ worker xuyên qua mọi tầng

Một cách không nên:

```kotlin
// Anti-pattern: domain cần Context dù chỉ quyết định dữ liệu.
suspend fun syncNotes(
    context: Context,
    repository: NotesRepository
) {
    // ...
}
```

Worker đã có Context; hãy dùng nó **để cấu hình adapter Android** nếu cần. Logic đồng bộ có thể chỉ nhận `NotesRepository`, API client abstraction, clock hoặc các thông số liên quan đến nghiệp vụ.

## 16. Dùng resource cho thông báo, icon và dữ liệu định dạng

Không chỉ chuỗi lỗi mới có thể bị truyền nhầm vào logic. Các kiểu tài nguyên thường gặp:

| Thứ cần hiển thị | Không nên đưa vào domain | Thiết kế thay thế |
| --- | --- | --- |
| Lỗi tiêu đề rỗng | `R.string.error_title_required` hoặc kết quả `context.getString`. | `NoteIssue.TITLE_REQUIRED`. |
| Ghi chú được ghim | `R.drawable.ic_pin_filled` hoặc màu vàng từ resources. | `isPinned: Boolean`. UI quyết định icon/màu. |
| Tình trạng đồng bộ | Chuỗi “Đã đồng bộ” hoặc icon đám mây trực tiếp. | `SyncState.PENDING/SYNCED/FAILED`. |
| Ngày giờ đã sửa | Chuỗi ngày được định dạng theo locale rồi lưu vào entity. | Timestamp/Instant phù hợp; UI formatter định dạng theo locale. |
| Trạng thái tải | `R.color.loading_yellow`. | `isLoading` hoặc trạng thái có kiểu; UI dùng theme. |
| Lỗi mạng | `context.getString(R.string.no_connection)` trong use case. | Lỗi có kiểu như `Offline`/`Timeout` để UI diễn giải. |

### 16.1. Không lưu văn bản đã định dạng vào Room nếu đó chỉ là presentation

Ví dụ, Room nên lưu một timestamp cập nhật ghi chú (như `updatedAtMillis`), không lưu “Đã sửa hôm qua” như nguồn dữ liệu gốc, vì:

- “Hôm qua” thay đổi theo thời gian.
- Ngày giờ phụ thuộc timezone/locale.
- Ứng dụng có thể chuyển ngôn ngữ.
- Các màn hình có thể dùng nhiều cách biểu diễn ngày giờ.

Tầng data/domain lưu **giá trị có ý nghĩa**, tầng UI quyết định **cách hiển thị**.

### 16.2. Chuỗi do máy chủ trả về thì sao?

Nếu máy chủ trả về thông báo đã dịch và cần hiển thị đúng nguyên văn theo hợp đồng sản phẩm, UI có thể nhận chuỗi đó như dữ liệu. Không phải chuỗi nào cũng bắt buộc chuyển thành resource ID.

Nhưng với các mã lỗi đã biết do ứng dụng sở hữu, ánh xạ lỗi → resource ở presentation thường giúp:

- Dễ bản địa hóa.
- Dễ kiểm tra hành vi/semantics.
- Tránh logic phụ thuộc Android.
- Không giữ nội dung lỗi từ locale cũ sau khi cấu hình thay đổi.

### 16.3. Trợ năng và resource

TalkBack cần nhãn và trạng thái có thể hiểu, ví dụ “Lưu ghi chú”, “Đã lưu trên thiết bị”, “Ghim ghi chú: bật”. Những nhãn này nên lấy từ UI resource theo ngôn ngữ hiện tại; domain trả `isPinned`, `isSaving`, `SaveNoteResult`, không điều khiển giọng đọc hay content description.

Một `Icon` chỉ để trang trí cạnh chữ có thể dùng `contentDescription = null`. Nút icon-only cần content description có nghĩa, được khai báo ở UI. Không để use case trả trực tiếp `R.string.accessibility_save_button`.

## 17. Vì sao DI không tự tạo ra kiến trúc đúng?

Nếu dùng Hilt, Koin hoặc một DI container tự viết, bạn có thể dễ dàng cung cấp `Context` ở nhiều nơi. Điều đó **không có nghĩa nên làm**.

So sánh:

```kotlin
// Phụ thuộc rộng không cần thiết:
class BadSaveNote @Inject constructor(
    @ApplicationContext context: Context
) {
    // Chỉ dùng context để lấy chuỗi lỗi.
}
```

với:

```kotlin
// Phụ thuộc thể hiện đúng nhu cầu:
class SaveNote(
    private val repository: NotesRepository,
    private val validateNote: ValidateNote
)
```

Một DI framework giúp **lắp ghép** đối tượng; nó không quyết định class có đang làm quá nhiều trách nhiệm hoặc phụ thuộc sai hướng hay không. Quy tắc thiết kế vẫn cần con người kiểm tra.

### 17.1. Không biến Application thành service locator dùng ở mọi nơi

Manual `AppContainer` ở mục 12 là nơi tạo các dependency. Nếu mọi domain class tự làm:

```kotlin
// Anti-pattern: mọi logic tự đi tìm dependency qua Application.
val repository =
    (context.applicationContext as NotesApplication)
        .container.notesRepository
```

thì những class này lại phải biết Android Context và cơ chế wiring, mất lợi ích injection. Thay vào đó, **composition root lấy collaborator rồi truyền qua constructor**.

Một Activity, WorkerFactory hoặc Android boundary có thể sử dụng container để nối dependencies; domain use case không nên tự tìm container từ Application.

### 17.2. Constructor injection hỗ trợ test thế nào?

Bạn có thể tạo use case bằng một fake repository trong bài kiểm thử, không cần khởi chạy Application:

```kotlin
val repository = FakeNotesRepository()
val saveNote = SaveNote(
    repository = repository,
    validateNote = ValidateNote()
)
```

Cách này cũng giúp đổi implementation Room sang network/cache hoặc kết hợp nguồn dữ liệu mà không cần sửa validation.

## 18. Kiểm thử logic hoàn toàn không cần Android

Lợi ích lớn của việc không đưa Context vào use case là kiểm thử thuần Kotlin/JVM trở nên đơn giản.

### 18.1. Test validation

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ValidateNoteTest {

    private val validate = ValidateNote()

    @Test
    fun blankTitleReturnsDomainIssue() {
        val result = validate("   ", "Nội dung hợp lệ")

        assertEquals(
            NoteValidation.Invalid(NoteIssue.TITLE_REQUIRED),
            result
        )
    }

    @Test
    fun titleTooLongReturnsDomainIssue() {
        val result = validate("A".repeat(81), "Có nội dung")

        assertEquals(
            NoteValidation.Invalid(NoteIssue.TITLE_TOO_LONG),
            result
        )
    }

    @Test
    fun validInputIsNormalized() {
        val result = validate(
            "  Kế hoạch Compose  ",
            "  Viết một bản demo  "
        )

        assertTrue(result is NoteValidation.Valid)
        assertEquals(
            NoteValidation.Valid(
                title = "Kế hoạch Compose",
                body = "Viết một bản demo"
            ),
            result
        )
    }
}
```

Không cần `InstrumentationRegistry`, Activity, Context hoặc resource XML để chạy các test logic này.

### 18.2. Fake repository cho use case

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import org.junit.Assert.assertEquals
import org.junit.Test
import kotlinx.coroutines.test.runTest

class FakeNotesRepository : NotesRepository {
    private val state =
        MutableStateFlow<List<Note>>(emptyList())

    val savedNotes = mutableListOf<Note>()

    override fun observeNotes(): Flow<List<Note>> = state

    override suspend fun upsert(note: Note) {
        savedNotes.add(note)
        state.value = state.value
            .filterNot { it.id == note.id } + note
    }
}

class SaveNoteTest {

    @Test
    fun invalidNoteNeverCallsRepository() = runTest {
        val fake = FakeNotesRepository()
        val useCase = SaveNote(fake, ValidateNote())

        val result = useCase(
            noteId = "note-01",
            title = "  ",
            body = "Nội dung"
        )

        assertEquals(
            SaveNoteResult.Rejected(
                NoteIssue.TITLE_REQUIRED
            ),
            result
        )
        assertTrue(fake.savedNotes.isEmpty())
    }

    @Test
    fun validNoteCallsRepositoryOnce() = runTest {
        val fake = FakeNotesRepository()
        val useCase = SaveNote(fake, ValidateNote())

        val result = useCase(
            noteId = "note-01",
            title = "  Ghi chú Android  ",
            body = "  Đã học Compose  "
        )

        assertEquals(SaveNoteResult.Saved, result)
        assertEquals(
            listOf(
                Note(
                    id = "note-01",
                    title = "Ghi chú Android",
                    body = "Đã học Compose"
                )
            ),
            fake.savedNotes
        )
    }
}
```

Các test cần dependency JUnit và `kotlinx-coroutines-test` thích hợp. Chúng không biết Room được khởi tạo như thế nào, nên khi bạn thay cách lưu dữ liệu, **validation và use case vẫn giữ cùng bài kiểm tra**.

**Đừng nhầm:** Fake repository kiểm tra việc use case gọi hợp đồng đúng, **không chứng minh Room DAO/schema/migration đúng**. Phần sau cần test riêng với Room và môi trường Android phù hợp.

### 18.3. Phân biệt lớp nào cần loại test nào

| Phần cần kiểm tra | Test thích hợp | Có cần Android runtime? |
| --- | --- | --- |
| `ValidateNote` | Unit test Kotlin/JVM | Không. |
| `SaveNote` + fake repository | Unit test coroutine/JVM | Không. |
| `EditorViewModel` + fake use case/repo | Unit test với test dispatcher | Không nhất thiết; cần cấu hình Main dispatcher của coroutines-test. |
| `NoteIssue.messageRes()` | Kiểm tra mapping resource id; test theo cấu hình phù hợp | Mapping có `R`, cần build Android resource; có thể kiểm tra qua Android test/Roboletric theo dự án. |
| `EditorContent` dùng `stringResource` | Compose Preview/UI test | Phụ thuộc công cụ/Android resource phù hợp. |
| Room DAO/database | Room integration/instrumentation test | Thường dùng môi trường Android/in-memory Room hoặc giải pháp test phù hợp. |
| WorkManager/WorkerFactory | WorkManager testing/instrumentation | Cần môi trường Android test thích hợp. |
| Đổi ngôn ngữ, TalkBack, theme | Test trên thiết bị/emulator | Có. |

Nên chọn mức kiểm thử theo trách nhiệm của lớp, thay vì đưa Context vào mọi test rồi nghĩ rằng đó là điều kiện bắt buộc của Android app.

## 19. Lỗi phổ biến khi truyền Android dependency không cần thiết

| Dấu hiệu | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| `ValidateNote(context)` chỉ để lấy lỗi “Tiêu đề rỗng”. | Domain trộn quy tắc với văn bản. | Trả `NoteIssue`; ánh xạ sang resource ở UI. |
| ViewModel giữ `Activity`. | Truyền context màn hình vào object sống lâu. | Chuyển API UI về Activity/Compose; inject collaborator thích hợp. |
| Repository singleton nhận Activity context để tạo Room. | Sai lifetime. | Room database khởi tạo một lần với application context ở composition root. |
| Mọi repository đều nhận Context “cho tiện”. | Phụ thuộc quá rộng. | Chỉ data source thực sự dùng Android API mới nhận boundary hẹp. |
| Domain import `R.string`. | Domain phụ thuộc module/resource UI. | Lưu error code và arguments thuần Kotlin. |
| Dark mode đổi nhưng màu/chuỗi lỗi cũ vẫn hiện. | ViewModel giữ giá trị trình bày đã resolve. | Compose dùng `MaterialTheme`/`stringResource` theo cấu hình. |
| Tạo database trong một composable. | Trộn rendering với hạ tầng, có thể tái tạo vì recomposition. | Lắp DB tại application/DI container. |
| Unit test validation cần Activity. | Logic bị kéo phụ thuộc Android. | Tách pure function, dùng kiểu dữ liệu thuần. |
| Worker constructor ba tham số không chạy. | WorkManager factory mặc định không biết collaborator mới. | Cấu hình WorkerFactory/Hilt WorkManager integration. |
| “Đã đồng bộ” xuất hiện ngay sau Room save. | Trộn trạng thái local và server. | Phân biệt `SAVED_LOCALLY`, `PENDING_SYNC`, `SYNCED`. |
| Sau xoay màn hình, ghi chú mới có id khác. | Id sinh lại ở UI/Activity recreation. | Quản lý id ổn định ở route, SavedStateHandle hoặc nguồn bền vững. |
| Bản nháp mất khi process death. | Chỉ lưu trong ViewModel/RAM. | Lưu bản nháp vào Room/nguồn bền vững theo chính sách. |
| Activity cần quyền truy cập nhưng repository đang xin quyền. | Quyền/Activity Result được đặt sai tầng. | Xin quyền ở UI/Android boundary; data source dùng quyền đã cấp. |
| Test fake PASS nhưng data thật lỗi. | Mới kiểm thử hợp đồng, chưa kiểm thử adapter. | Test thêm Room DAO, migration, WorkManager và UI. |

### 19.1. Một số câu hỏi gỡ lỗi

Khi một lớp có tham số `context: Context`, hãy hỏi:

1. Lớp thực sự gọi API Android nào? Có dòng code dùng Context hay chỉ truyền tiếp?
2. Nếu cần context, có phải đang giữ một `Activity` hoặc `View` quá vòng đời?
3. Có thể chuyển phần Android-specific thành adapter/constructor dependency nhỏ hơn không?
4. Lớp này thuộc **domain**, **ViewModel**, **UI** hay **infrastructure**?
5. Nó có đang trả resource id hoặc thông điệp đã dịch ra ngoài phạm vi UI không?
6. Nếu thay Room bằng fake, phần validation/save logic có chạy được không?
7. Nếu đổi locale/dark mode, giá trị hiển thị đã cache có bị cũ không?
8. Nếu app bị hủy tiến trình, dữ liệu quan trọng đang ở RAM hay đã được lưu bền vững?

Không cần xóa mọi Context một cách máy móc; cần chuyển chúng **tới nơi có trách nhiệm truy cập Android**.

## 20. Bài thực hành: refactor một màn hình ghi chú đang phụ thuộc Context

**Tình huống:** Bạn đang cải tiến ứng dụng ghi chú Kotlin/Compose. Màn hình tạo ghi chú có hai ô nhập và một nút Lưu. Repository đang sử dụng Room, app sẽ có khả năng đồng bộ ngoại tuyến trong giai đoạn tiếp theo. Phiên bản cũ tạo một ViewModel cần `Activity Context` chỉ để đọc lỗi validation; đồng thời use case có import `R.string`.

### 20.1. Đoạn code đầu vào cần cải thiện

```kotlin
// Anti-pattern minh họa; không dùng làm code sản xuất.
class OldSaveNote(
    private val context: Context,
    private val dao: NoteDao
) {
    suspend fun save(
        id: String,
        title: String,
        body: String
    ): String? {
        if (title.isBlank()) {
            return context.getString(
                R.string.error_title_required
            )
        }

        dao.upsert(
            NoteEntity(
                id = id,
                title = title,
                body = body
            )
        )
        return null
    }
}
```

Những vấn đề cần chỉ ra:

- Dùng `Context` chỉ để lấy chuỗi lỗi.
- Use case phụ thuộc trực tiếp DAO và entity của Room.
- Trả `String?` không phân biệt rõ mã lỗi, lỗi I/O và thành công.
- Chưa kiểm tra nội dung rỗng hoặc giới hạn tiêu đề.
- Nếu truyền Activity context cho đối tượng sống lâu có nguy cơ rò rỉ vòng đời.
- Khi đổi ngôn ngữ, thông báo đã tạo có thể bị giữ ở cấu hình cũ nếu được cache trong state.

### 20.2. Yêu cầu refactor

1. Tạo `Note`, `NoteIssue` và `ValidateNote` không import `android.*`.
2. Định nghĩa `NotesRepository` interface không chứa `Context` hoặc `NoteEntity`.
3. Viết `SaveNote` nhận interface + validator qua constructor.
4. Tạo `RoomNotesRepository` để ánh xạ `Note` ↔ `NoteEntity` và gọi DAO.
5. Khởi tạo Room bằng application context trong AppContainer/Application hoặc DI component tương ứng.
6. ViewModel nhận `SaveNote` và id ổn định, không nhận Activity context chỉ để hiển thị lỗi.
7. ViewModel phát `NoteIssue`/`EditorStatus` thay vì văn bản đã resolve.
8. UI Compose dùng `stringResource`, `MaterialTheme` để hiển thị lỗi/trạng thái.
9. Viết unit test kiểm tra title blank, title quá dài, body blank và save thành công với fake repository.
10. Chạy màn hình Android, đổi ngôn ngữ hoặc cấu hình UI nếu app hỗ trợ, kiểm tra lỗi đúng bản dịch.
11. Nếu tích hợp WorkManager, giải thích Context dừng ở đâu và logic đồng bộ được inject ra sao.
12. Kiểm tra thao tác lưu trong chế độ offline: ghi Room thành công phải báo “Đã lưu trên thiết bị”, không nói “Đã đồng bộ” khi chưa có xác nhận server.

### 20.3. Ma trận kiểm tra sau refactor

| Mã | Tình huống | Kỳ vọng | Kết quả thực tế |
| --- | --- | --- | --- |
| T1 | Gõ tiêu đề toàn khoảng trắng. | `NoteIssue.TITLE_REQUIRED`; repository không được gọi. | [Điền] |
| T2 | Gõ tiêu đề 81 đơn vị độ dài. | `NoteIssue.TITLE_TOO_LONG`. | [Điền] |
| T3 | Bỏ trống nội dung. | `NoteIssue.BODY_REQUIRED`. | [Điền] |
| T4 | Nhập tiêu đề/nội dung hợp lệ. | Repository nhận note chuẩn hóa và id ổn định. | [Điền] |
| T5 | Dùng fake repo trong test JVM. | Unit test chạy không cần Android Context. | [Điền] |
| T6 | Dùng Room repository. | Ghi và đọc lại đúng bản ghi. | [Điền] |
| T7 | Đổi locale sau khi xuất hiện lỗi. | UI hiển thị theo resource của cấu hình hiện tại. | [Điền] |
| T8 | Xoay màn hình. | Không tạo Room database mới trên mỗi Activity recreation. | [Điền] |
| T9 | Lưu khi offline. | Ghi Room cục bộ; trạng thái đồng bộ độc lập. | [Điền] |
| T10 | ViewModel/repository sống lâu hơn Activity. | Không giữ Activity context vô tình. | [Điền] |

**Tiêu chí hoàn thành:** Logic validation/save không phụ thuộc `Context`/`R.string`/Room entity; Room chỉ xuất hiện ở adapter/data setup; Compose hiển thị các thông điệp qua resource; fake repository chạy test thuần JVM; kết quả lưu và đồng bộ không bị đánh đồng.

### 20.4. Câu hỏi tự kiểm tra

1. Vì sao `Context` có ích trong Android nhưng không nên tự động truyền vào mọi use case?
2. Một repository dùng Room có luôn phải giữ field `context: Context` không?
3. Vì sao `context.getString` trong ViewModel có thể gây vấn đề khi người dùng đổi ngôn ngữ?
4. `R.string.error_title_required` thuộc lớp logic hay lớp trình bày trong thiết kế của bài?
5. Điểm khác nhau giữa trả `NoteIssue.TITLE_REQUIRED` và trả chuỗi tiếng Việt trực tiếp là gì?
6. Nếu domain trả `NoteEntity` cho UI, điều gì xảy ra khi thay đổi schema Room?
7. Vì sao AppContainer được phép biết cả Room và use case trong khi `SaveNote` không nên biết Room?
8. Application context có phù hợp để hiển thị mọi UI theo theme của Activity không?
9. Có phải mọi class nhận Context đều gây memory leak không?
10. Vì sao fake repository test PASS không chứng minh DAO Room được cấu hình đúng?
11. Khi worker cần Context, vì sao `SyncNotes` vẫn có thể là interface thuần Kotlin?
12. Room đã ghi ghi chú thành công nhưng WorkManager chưa chạy; thông báo nào đúng?
13. Một id ghi chú mới có nên sinh lại sau mỗi lần recomposition không?
14. Có nên lưu một chuỗi “Đã sửa hôm qua” vào database làm nguồn dữ liệu thời gian không?

### 20.5. Gợi ý tự đối chiếu

1. Context cấp quyền truy cập nền tảng; nghiệp vụ không sử dụng API Android cụ thể thì không cần phụ thuộc đó.
2. Không. Adapter có thể nhận DAO đã được tạo bởi AppContainer; bản thân nó không cần Context.
3. Chuỗi đã resolve có thể bị cache theo locale cũ; UI nên dùng `stringResource` theo cấu hình hiển thị.
4. UI/presentation mapping. Domain phát lỗi có kiểu dữ liệu.
5. Mã lỗi thể hiện ý nghĩa độc lập ngôn ngữ và dễ test/định dạng đa nền tảng.
6. Chi tiết Room thay đổi có thể lan sang UI/domain; nên ánh xạ sang model phù hợp.
7. Composition root có trách nhiệm lắp ghép; use case chỉ cần hợp đồng hành vi.
8. Không mặc định; UI context/theme và application context có đặc điểm khác nhau.
9. Không. Nguy cơ phụ thuộc loại Context, lifetime và cách giữ tham chiếu; vấn đề còn là testability/coupling.
10. Fake chỉ kiểm tra use case với interface; Room cần kiểm thử adapter, schema và migration riêng.
11. Worker/Factory giải quyết Android wiring; `SyncNotes` chỉ nhận collaborator/giá trị nghiệp vụ.
12. “Đã lưu trên thiết bị” hoặc “Chờ đồng bộ”, chưa được báo “Đã đồng bộ”.
13. Không. Cần id ổn định theo ghi chú/route để tránh bản ghi trùng.
14. Không. Nên lưu timestamp và định dạng tương đối ở UI theo thời gian, timezone và locale.

## 21. Ghi nhớ

- `Context` **không xấu**, nhưng là một phụ thuộc nền tảng có trách nhiệm và vòng đời riêng.
- **Domain/use case thuần Kotlin** nên dùng dữ liệu, interface và mã lỗi có nghĩa; không cần `Context`/`Resources`/`R.string` để kiểm tra hoặc quyết định nghiệp vụ.
- **UI Compose** chịu trách nhiệm định dạng văn bản, màu, icon, accessibility labels, theme và resource dựa trên cấu hình hiện tại.
- **ViewModel** quản lý state và gọi use case; chỉ nhận Android dependency khi có lý do rõ, không dùng Context như cách lấy mọi thứ.
- **Room, WorkManager và ContentResolver** là ví dụ hợp lệ về Android infrastructure; chúng nên nằm sau adapter/rành giới phù hợp.
- **Application/composition root hoặc DI** lắp ghép implementation cụ thể, thường tạo Room bằng application context thay vì giữ Activity trong singleton.
- Một interface repository hẹp giúp **fake/JVM test** các luật nghiệp vụ; vẫn phải kiểm thử Room/Worker/UI thật ở tầng tương ứng.
- **Lưu thành công trên thiết bị khác với đồng bộ thành công lên máy chủ**; trạng thái có kiểu dữ liệu sẽ giúp UI thông báo đúng và hỗ trợ người dùng ngoại tuyến.

### Tài liệu tham khảo chính thức

- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture).
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer).
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer).
- [Android Developers — Dependency injection in Android](https://developer.android.com/training/dependency-injection).
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel).
- [Android Developers — Resources in Compose](https://developer.android.com/develop/ui/compose/resources).
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room).
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
- [Android Developers — Testing your app](https://developer.android.com/training/testing).
