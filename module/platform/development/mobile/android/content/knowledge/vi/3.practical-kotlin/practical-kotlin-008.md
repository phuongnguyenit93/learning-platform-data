# Xử lý ngoại lệ mà vẫn giữ thông tin lỗi cần chẩn đoán

Trong quá trình xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, thao tác lưu một ghi chú có thể thất bại vì dữ liệu không hợp lệ, lỗi cơ sở dữ liệu Room, mất kết nối khi đồng bộ hoặc tác vụ bị hủy. Một ứng dụng tốt cần phản hồi rõ ràng cho người dùng; một ứng dụng dễ bảo trì còn phải giữ lại đủ thông tin kỹ thuật để lập trình viên tìm được **nguyên nhân gốc**.

Bài học thuộc phần **Kotlin thực hành**. Trọng tâm là cách dùng `try`/`catch`, tạo ngoại lệ có `cause`, ghi log với stack trace, bảo toàn tín hiệu hủy coroutine và phân loại lỗi khi chuyển dữ liệu giữa Repository, ViewModel và giao diện Compose. Những nguyên tắc này cũng hữu ích khi mở rộng ứng dụng với **Room**, hỗ trợ **ngoại tuyến**, đồng bộ qua **WorkManager**, kiểm thử trên thiết bị và theo dõi lỗi sau khi phát hành qua Google Play.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Phân biệt **thông báo lỗi cho người dùng** và **thông tin chẩn đoán cho nhà phát triển**.
- Đọc `message`, `stackTrace`, `cause` và `suppressed` của một `Throwable`.
- Xử lý ngoại lệ ở đúng tầng, bổ sung ngữ cảnh mà không làm mất ngoại lệ ban đầu.
- Dùng `Log.e(tag, message, throwable)` để ghi đầy đủ chuỗi nguyên nhân thay vì chỉ lưu chuỗi `message`.
- Không vô tình nuốt `CancellationException` trong coroutine.
- Trả lỗi có chủ đích về `ViewModel`, hiển thị thông báo an toàn trong Compose và xác minh hành vi bằng kiểm thử.

## 2. Hiểu phần thông tin cần giữ lại

Giả sử người dùng nhấn **Lưu ghi chú**, nhưng thao tác thêm bản ghi vào Room thất bại. Hai thông báo sau mang giá trị chẩn đoán rất khác nhau:

```text
Không lưu được ghi chú.
```

```text
NoteSaveException: Không thể lưu ghi chú
    at SaveNoteUseCase.execute(...)
Caused by: SQLiteConstraintException: UNIQUE constraint failed: notes.id
    at ...
```

Thông báo đầu giúp giao diện phản hồi cho người dùng, nhưng chưa cho biết lỗi đến từ đâu. Thông tin thứ hai còn cho thấy tầng gây lỗi và nguyên nhân liên quan đến ràng buộc dữ liệu.

Trong Kotlin/JVM, ngoại lệ thường kế thừa `Throwable`. Các thuộc tính đáng quan sát là:

| Thành phần | Cung cấp thông tin gì? | Cách dùng |
| --- | --- | --- |
| `message` | Mô tả ngắn lỗi; có thể là `null` | Giúp đọc nhanh, không đủ để thay thế stack trace |
| `stackTrace` | Chuỗi các vị trí gọi hàm dẫn đến lỗi | Xác định đường đi và vị trí ném lỗi |
| `cause` | Ngoại lệ gốc hoặc ngoại lệ ở tầng thấp hơn | Giữ được nguồn gốc khi một tầng bọc lỗi bằng ngoại lệ mới |
| `suppressed` | Ngoại lệ phụ được gắn vào lỗi chính, thường phát sinh lúc dọn tài nguyên | Tránh bỏ sót lỗi xảy ra khi đóng tài nguyên |
| Loại ngoại lệ | Ví dụ: `IllegalArgumentException`, `IOException`, `SQLiteException` | Phân loại cách phục hồi hoặc phản hồi |

**Nguyên tắc:** Nếu cần ném ngoại lệ mới để bổ sung ngữ cảnh, truyền ngoại lệ đã bắt làm **`cause`**. Nếu chỉ muốn chuyển tiếp chính lỗi đó, dùng `throw e` để giữ nguyên đối tượng và thông tin hiện có.

## 3. Ba cách xử lý dễ làm mất thông tin

### Cách 1 — Nuốt lỗi bằng `catch` rỗng

```kotlin
try {
    repository.insert(note)
} catch (e: Exception) {
    // Bỏ qua
}
```

Luồng xử lý tiếp tục như thể thao tác lưu đã thành công, nhưng dữ liệu thực tế có thể chưa được ghi. Người dùng không nhận cảnh báo và lập trình viên thiếu bằng chứng để tìm lỗi.

### Cách 2 — Ném ngoại lệ mới nhưng bỏ `cause`

```kotlin
try {
    repository.insert(note)
} catch (e: Exception) {
    throw IllegalStateException("Không lưu được ghi chú")
}
```

Stack trace mới thường chỉ ra dòng tạo `IllegalStateException`; nguyên nhân Room hoặc nguồn dữ liệu ban đầu đã không còn được liên kết với ngoại lệ mới.

Sửa thành:

```kotlin
try {
    repository.insert(note)
} catch (e: Exception) {
    throw IllegalStateException("Không lưu được ghi chú", e)
}
```

Bây giờ chuỗi ngoại lệ có cả ngữ cảnh “không lưu được ghi chú” và `cause` chỉ về thất bại thực tế. Tuy nhiên, ví dụ này vẫn **bắt cả ngoại lệ hủy coroutine**; mục sau sẽ sửa điểm đó.

### Cách 3 — Chỉ ghi nội dung `e.message`

```kotlin
Log.e("Notes", "Lưu thất bại: ${e.message}")
```

Cách này bỏ mất stack trace và các `cause` liên quan. Ngoài ra, `message` của một số ngoại lệ có thể chứa truy vấn, dữ liệu người dùng hoặc chi tiết nhạy cảm.

Khi được phép ghi log chẩn đoán, hãy truyền trực tiếp ngoại lệ ở đối số thứ ba:

```kotlin
Log.e("Notes", "Thao tác lưu ghi chú thất bại", e)
```

Android Logcat có thể hiển thị stack trace và chuỗi `Caused by`. Mỗi tầng không cần ghi lại cùng một lỗi nhiều lần; nên xác định một ranh giới ghi log phù hợp để tránh log trùng lặp.

## 4. Ví dụ cốt lõi: bảo toàn nguyên nhân khi lưu ghi chú

Xét một tác vụ `SaveNoteUseCase` gọi repository. Mã sau tập trung vào cách xử lý ngoại lệ và có thể dùng với repository lưu bằng Room hoặc một nguồn dữ liệu khác.

```kotlin
import kotlinx.coroutines.CancellationException

data class Note(
    val title: String,
    val body: String
)

interface NotesRepository {
    suspend fun insert(note: Note): Long
}

class NoteSaveException(
    cause: Throwable
) : RuntimeException("Không thể lưu ghi chú", cause)

class SaveNoteUseCase(
    private val repository: NotesRepository
) {
    suspend fun execute(note: Note): Long {
        require(note.title.isNotBlank()) {
            "Tiêu đề ghi chú không được rỗng"
        }

        try {
            return repository.insert(note)
        } catch (e: CancellationException) {
            // Đây là tín hiệu hủy có chủ đích của coroutine.
            throw e
        } catch (e: Exception) {
            // Bổ sung ngữ cảnh và giữ lại lỗi gốc.
            throw NoteSaveException(cause = e)
        }
    }
}
```

Luồng này có ba nhánh:

1. **Dữ liệu không hợp lệ:** `require` ném `IllegalArgumentException` trước khi gọi repository. Đây là lỗi đầu vào mà UI có thể hướng dẫn người dùng sửa.
2. **Lưu thành công:** repository trả về ID; use case trả ID lên tầng gọi.
3. **Lưu thất bại:** ngoại lệ gốc được bọc bằng `NoteSaveException` và vẫn truy cập được qua `cause`. Nếu công việc bị hủy, `CancellationException` được ném tiếp ngay, không biến thành lỗi lưu ghi chú thông thường.

Ví dụ cố ý **không** nhúng nội dung ghi chú, mật khẩu, token hoặc SQL có dữ liệu cá nhân vào thông điệp của `NoteSaveException`. Ngữ cảnh hữu ích ở đây là **tên thao tác bị thất bại**, còn chi tiết kỹ thuật nằm trong ngoại lệ gốc và công cụ chẩn đoán có quyền truy cập phù hợp.

### Đọc chuỗi nguyên nhân

Giả sử `repository.insert(note)` ném một ngoại lệ Room. Đoạn sau cho biết cách tìm `cause`:

```kotlin
try {
    useCase.execute(Note(title = "Công việc", body = "Họp nhóm"))
} catch (e: CancellationException) {
    throw e
} catch (e: NoteSaveException) {
    val directCause = e.cause
    val rootCause = generateSequence(e as Throwable) { it.cause }.last()
    Log.e("Notes", "Không lưu được ghi chú", e)
    // directCause: lỗi do repository ném
    // rootCause: nguyên nhân sâu nhất trong chuỗi cause
}
```

Không nên mặc định `rootCause.message` luôn mô tả đúng cách khắc phục: một lỗi sâu hơn có thể chỉ là triệu chứng của một cấu hình sai ở tầng trên. Hãy đối chiếu **loại ngoại lệ**, **thời điểm**, **ngữ cảnh thao tác** và **stack trace**.

## 5. Chuyển lỗi đến ViewModel mà không để lộ chi tiết nội bộ

Trong ứng dụng Jetpack Compose, `ViewModel` có thể chuyển lỗi kỹ thuật thành trạng thái hiển thị. Ví dụ sau minh họa ranh giới giữa use case và UI; các `import` và cách tạo `ViewModel` bằng factory hoặc dependency injection phụ thuộc cấu trúc dự án.

```kotlin
import android.util.Log
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class EditorUiState(
    val isSaving: Boolean = false,
    val message: String? = null
)

class NoteEditorViewModel(
    private val saveNote: SaveNoteUseCase
) : ViewModel() {
    private val _state = MutableStateFlow(EditorUiState())
    val state: StateFlow<EditorUiState> = _state.asStateFlow()

    fun save(title: String, body: String) {
        viewModelScope.launch {
            _state.update { it.copy(isSaving = true, message = null) }

            try {
                saveNote.execute(Note(title = title, body = body))
                _state.update {
                    it.copy(message = "Đã lưu ghi chú")
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: IllegalArgumentException) {
                _state.update {
                    it.copy(message = "Hãy nhập tiêu đề ghi chú")
                }
            } catch (e: NoteSaveException) {
                Log.e("NoteEditor", "Thao tác lưu ghi chú thất bại", e)
                _state.update {
                    it.copy(message = "Chưa thể lưu. Hãy thử lại.")
                }
            } finally {
                _state.update { it.copy(isSaving = false) }
            }
        }
    }
}
```

**Tại sao tách riêng thông báo?**

- `Log.e(..., e)` giữ stack trace và chuỗi `cause` để lập trình viên kiểm tra.
- `message = "Chưa thể lưu. Hãy thử lại."` mô tả kết quả bằng ngôn ngữ người dùng có thể hiểu, không lộ đường dẫn lưu trữ, cấu trúc database hay dữ liệu riêng tư.
- `finally` chạy dù thành công, có ngoại lệ hoặc coroutine bị hủy; trong ví dụ này, nó đặt lại cờ trạng thái đồng bộ `isSaving`. Không dùng `finally` để giả định chắc chắn một thao tác bất đồng bộ hoặc lưu dữ liệu đã hoàn tất.
- `CancellationException` được ném tiếp để cơ chế hủy coroutine hoạt động đúng, đặc biệt khi `viewModelScope` bị hủy theo vòng đời ViewModel.

Một thành phần Compose có thể đọc trạng thái đó:

```kotlin
@Composable
fun EditorFeedback(viewModel: NoteEditorViewModel) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    if (state.isSaving) {
        CircularProgressIndicator()
    }

    state.message?.let { message ->
        Text(text = message)
    }
}
```

Đoạn Compose trên sử dụng `collectAsStateWithLifecycle` (thư viện `lifecycle-runtime-compose`) cùng các composable Material 3 và cơ chế ủy quyền `by` của Compose. Nút lưu thực tế sẽ gọi `viewModel.save(title, body)`. Với ứng dụng đa ngôn ngữ, nên đưa các thông báo hiển thị vào **string resources** thay vì viết trực tiếp trong code.

## 6. Khi nào bắt, khi nào ném tiếp và khi nào để lỗi lan ra?

Không phải mọi ngoại lệ đều nên được biến thành một thông báo “thử lại”.

| Nhóm lỗi | Ví dụ | Cách xử lý thường phù hợp |
| --- | --- | --- |
| Đầu vào sai, người dùng có thể sửa | Tiêu đề rỗng, định dạng không hợp lệ | Thông báo cụ thể; không thử lại tự động cùng dữ liệu |
| Lỗi tạm thời có khả năng phục hồi | Mạng tạm mất, timeout khi đồng bộ | Giữ nguyên nhân, cân nhắc retry có giới hạn và backoff |
| Lỗi ràng buộc dữ liệu | `SQLiteConstraintException` khi vi phạm UNIQUE | Xác định bản ghi trùng/quy tắc dữ liệu; không retry vô hạn |
| Lỗi lập trình | `NullPointerException` hoặc trạng thái không hợp lệ bất ngờ | Ghi nhận để sửa code; tránh che giấu bằng giá trị mặc định giả thành công |
| Hủy tác vụ | `CancellationException` | Ném tiếp; không báo như lỗi nghiệp vụ |
| Lỗi nghiêm trọng ngoài `Exception` | Một số `Error` của JVM | Không dùng `catch (t: Throwable)` để tùy tiện nuốt chúng |

**Bắt lỗi tại nơi có quyết định phục hồi cụ thể.** Repository có thể nhận biết lỗi lưu dữ liệu; use case bổ sung ngữ cảnh nghiệp vụ; ViewModel quyết định trạng thái UI. Nếu tầng hiện tại không thể phục hồi nhưng cần bổ sung ngữ cảnh, hãy bọc lỗi với `cause` rồi ném tiếp.

Để tránh nhiễu, không nhất thiết mỗi tầng đều cần `Log.e`. Trong ví dụ, use case bọc lỗi, còn ViewModel ghi log một lần tại điểm chuyển lỗi thành trạng thái UI. Với ứng dụng có hệ thống telemetry, có thể tập trung ghi nhận tại một lớp xử lý lỗi chung.

## 7. Ngoại lệ và coroutine: tránh nuốt tín hiệu hủy

Coroutine có thể bị hủy khi người dùng rời màn hình, ViewModel bị dọn, hoặc tác vụ nền được yêu cầu dừng. `CancellationException` là cơ chế điều khiển luồng, vì vậy không được coi nó giống lỗi mạng hoặc lỗi database thông thường.

Mẫu **có vấn đề**:

```kotlin
suspend fun save(note: Note): Boolean {
    return try {
        repository.insert(note)
        true
    } catch (e: Exception) {
        false
    }
}
```

`catch (e: Exception)` cũng bắt được `CancellationException`. Kết quả `false` khiến nơi gọi có thể hiểu rằng “đã xử lý xong một lần lưu lỗi” trong khi tác vụ đang bị hủy.

Mẫu phù hợp hơn:

```kotlin
suspend fun save(note: Note): Boolean {
    return try {
        repository.insert(note)
        true
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        Log.e("Notes", "Lưu ghi chú thất bại", e)
        false
    }
}
```

Đoạn này chỉ trả `false` cho ngoại lệ lưu dữ liệu thuộc `Exception` không phải hủy. Trong dự án thật, một kiểu `Result` có phân loại nguyên nhân thường rõ ràng hơn một giá trị Boolean đơn lẻ.

### Cẩn thận với `runCatching`

`runCatching { ... }` bắt `Throwable`, bao gồm cả `CancellationException`. Vì vậy, khi đặt quanh một thao tác `suspend` có thể bị hủy, cần đảm bảo tín hiệu hủy được ném tiếp.

Có thể viết một hàm trả về `Result` mà vẫn giữ lỗi gốc:

```kotlin
suspend fun saveAsResult(
    repository: NotesRepository,
    note: Note
): Result<Long> =
    try {
        Result.success(repository.insert(note))
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        Result.failure(e)
    }
```

`Result.failure(e)` giữ đối tượng ngoại lệ gốc. Nếu nơi nhận kết quả định chuyển thành ngoại lệ mới, tiếp tục dùng constructor có đối số `cause`.

## 8. Trường hợp Room, ngoại tuyến và WorkManager

### Lưu bằng Room

Khi ghi dữ liệu với `@Insert`, Room có thể phát sinh ngoại lệ liên quan đến SQLite hoặc luồng thực thi. Đặt điểm kiểm tra tại repository/DAO, ghi rõ **loại thao tác** (`insert`, `update` hoặc `delete`) và giữ lại nguyên nhân bằng `cause`.

Ví dụ, khi một ghi chú vi phạm ràng buộc UNIQUE, việc thực thi lại `insert` với **cùng dữ liệu** sẽ không giải quyết được vấn đề. Thay vào đó, cần kiểm tra quy tắc dữ liệu, xử lý trùng lặp hoặc dùng chính sách xung đột phù hợp với yêu cầu nghiệp vụ.

Đừng báo “Lưu thành công” nếu chỉ mới thêm yêu cầu vào hàng đợi mà giao dịch thật sự chưa hoàn tất. Nếu ứng dụng áp dụng chiến lược offline-first, hãy phân biệt rõ **đã lưu cục bộ** và **đã đồng bộ lên máy chủ**.

### Đồng bộ khi mất mạng

Một thay đổi được lưu cục bộ bằng Room vẫn có thể chờ đồng bộ. Lỗi kết nối thường không nên làm mất bản ghi cục bộ và cũng không nhất thiết phải hiển thị như “không lưu được”.

Ví dụ cách phân biệt:

```text
Lưu cục bộ thành công:
    "Đã lưu trên thiết bị. Sẽ đồng bộ khi có kết nối."

Đồng bộ thất bại:
    log: operation=syncPendingNotes, throwable=<ngoại lệ thật>
    UI: "Chưa đồng bộ. Dữ liệu vẫn còn trên thiết bị."
```

Không ghi nội dung ghi chú, token xác thực, header hoặc thông tin nhạy cảm vào log. Đối với bản phát hành, hãy cân nhắc cơ chế thu thập lỗi có chính sách kiểm soát dữ liệu, giới hạn lưu trữ và truy cập thích hợp.

### WorkManager: retry đúng loại lỗi

Trong `CoroutineWorker`, `doWork()` trả một trong các kết quả `Result.success()`, `Result.retry()` hoặc `Result.failure()`. Phần thân hàm sau là ví dụ để tích hợp vào một worker đã được cấu hình repository (qua factory hoặc dependency injection):

```kotlin
override suspend fun doWork(): Result {
    return try {
        syncRepository.syncPendingNotes()
        Result.success()
    } catch (e: CancellationException) {
        throw e
    } catch (e: UnknownHostException) {
        Log.w("NotesSync", "Không phân giải được máy chủ đồng bộ", e)
        Result.retry()
    } catch (e: SocketTimeoutException) {
        Log.w("NotesSync", "Kết nối đồng bộ hết thời gian chờ", e)
        Result.retry()
    } catch (e: Exception) {
        Log.e("NotesSync", "Đồng bộ thất bại", e)
        Result.failure()
    }
}
```

Ở ví dụ này, `UnknownHostException` và `SocketTimeoutException` được giả định là lỗi kết nối **có thể tạm thời**, nên worker yêu cầu retry. Trong hệ thống thực tế, cần phối hợp **network constraints**, **backoff** và giới hạn thử lại theo nghiệp vụ; DNS sai cấu hình hoặc máy chủ không còn tồn tại sẽ không tự hết lỗi nhờ thử mãi. `Result.failure()` chỉ phù hợp khi chính sách của công việc xác định lỗi không nên retry tự động.

Khi một bước đồng bộ có thể chạy lại, thao tác lên máy chủ nên có khả năng **idempotent** hoặc có cơ chế chống tạo dữ liệu trùng. Giữ stack trace để chẩn đoán không thay thế được thiết kế retry an toàn.

## 9. Giữ lỗi chính khi giải phóng tài nguyên

Đôi khi thao tác đọc dữ liệu thất bại, rồi việc đóng stream cũng phát sinh ngoại lệ. Nếu viết mã dọn dẹp thiếu cẩn thận, lỗi từ `close()` có thể che mất lỗi đọc ban đầu.

Với tài nguyên thuộc `Closeable` trên JVM/Android, ưu tiên dùng `use`:

```kotlin
fun readFirstLine(input: java.io.InputStream): String? {
    return input.bufferedReader().use { reader ->
        reader.readLine()
    }
}
```

`use` đóng tài nguyên sau khối xử lý, kể cả khi gặp ngoại lệ. Nếu thao tác chính và đóng tài nguyên đều thất bại, cơ chế `use` của Kotlin/JVM có thể ghi ngoại lệ đóng tài nguyên vào danh sách **suppressed** của ngoại lệ chính. Khi cần chẩn đoán sâu, xem `e.suppressed` bên cạnh `e.cause`.

Không dùng `finally` để ném một ngoại lệ mới tùy ý khi đang có lỗi khác, vì làm vậy dễ che khuất nguyên nhân quan trọng hơn.

## 10. Quy trình tìm nguyên nhân trên thiết bị

Khi không thể lưu hoặc đồng bộ một ghi chú, có thể lần theo trình tự sau:

1. **Tái hiện:** ghi nhận thao tác chính xác, trạng thái kết nối và cách khởi động ứng dụng; tránh đưa dữ liệu cá nhân vào báo cáo lỗi.
2. **Kiểm tra Logcat:** lọc theo tag (`NoteEditor`, `NotesSync`) hoặc theo ngoại lệ; xem cả các dòng `Caused by`, không chỉ dòng thông báo đầu.
3. **Đặt breakpoint:** tại `catch` của ViewModel, tại `catch`/`throw` của use case và tại lời gọi repository. Dùng **Variables** để mở `e`, `e.cause` và nếu cần `e.suppressed`.
4. **Xác định ranh giới thất bại:** lỗi xảy ra trước khi gọi Room, trong thao tác lưu, lúc phát luồng dữ liệu hay khi đồng bộ qua mạng?
5. **Kiểm tra đường phục hồi:** màn hình có nói đúng rằng dữ liệu đã lưu cục bộ hoặc chưa được lưu không? Có trả về thành công giả hoặc retry vô hạn không?
6. **Đối chiếu lần chạy tiếp theo:** giữ nguyên tình huống tái hiện để xác minh lỗi đã được sửa và thông tin chẩn đoán vẫn có khi lỗi khác xảy ra.

Nếu stack trace cho thấy lỗi ở một coroutine khác, hãy xem đúng **thread/stack frame** và ngữ cảnh bất đồng bộ trong debugger. Một lần **Step Over** ở chỗ khởi chạy coroutine không đồng nghĩa công việc bên trong đã hoàn thành.

## 11. Kiểm thử việc giữ nguyên `cause`

Không chỉ kiểm tra có hiển thị lỗi hay không; hãy kiểm tra ngoại lệ ban đầu còn truy cập được sau khi đi qua use case.

Ví dụ kiểm thử với JUnit 4 và `kotlinx-coroutines-test`:

```kotlin
import java.io.IOException
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertSame
import org.junit.Test

class SaveNoteUseCaseTest {
    @Test
    fun preservesOriginalCause() = runTest {
        val original = IOException("Simulated storage failure")
        val failingRepository = object : NotesRepository {
            override suspend fun insert(note: Note): Long {
                throw original
            }
        }
        val useCase = SaveNoteUseCase(failingRepository)

        var caught: NoteSaveException? = null
        try {
            useCase.execute(Note(title = "Test", body = ""))
        } catch (e: NoteSaveException) {
            caught = e
        }

        assertNotNull(caught)
        assertSame(original, caught?.cause)
    }
}
```

`assertSame` kiểm tra `cause` chính là **cùng đối tượng ngoại lệ**, không chỉ có thông điệp giống nhau. Đây là bằng chứng rằng việc bọc lỗi đã giữ lại nguồn gốc.

Ngoài ra, nên có kiểm thử cho:

- **Input rỗng:** ném `IllegalArgumentException` trước khi gọi repository.
- **Hủy coroutine:** `CancellationException` được ném lại, không biến thành `NoteSaveException` hoặc `Result.failure`.
- **UI khi thất bại:** trạng thái báo lưu không thành công, `isSaving` trở về `false` và không phát tín hiệu thành công giả.
- **Worker gặp lỗi mạng tạm thời:** trả `Result.retry()`; lỗi được xác định là không thể phục hồi trả `Result.failure()` theo chính sách ứng dụng.

## 12. Thực hành

### Bài 1 — Tìm nguyên nhân gốc

Một người dùng báo “nhấn lưu nhưng không thấy ghi chú”. Developer chỉ thấy log:

```text
E/Notes: Không lưu được ghi chú
```

Hãy giải thích thông tin còn thiếu và chỉnh cách ghi log để nhìn được stack trace cùng chuỗi `cause`. Nêu những dữ liệu không được đưa vào log.

### Bài 2 — Sửa đoạn xử lý lỗi

Tìm ít nhất **ba vấn đề** trong đoạn code:

```kotlin
suspend fun saveDraft(note: Note): Boolean {
    return try {
        repository.insert(note)
        true
    } catch (e: Exception) {
        Log.e("Notes", e.message ?: "error")
        throw IllegalStateException("save failed")
    }
}
```

Hãy sửa để người đọc log biết thao tác nào lỗi, ngoại lệ nào là nguyên nhân ban đầu và tín hiệu hủy coroutine vẫn được giữ.

### Bài 3 — Phân biệt lưu và đồng bộ

Ứng dụng ghi ghi chú vào Room thành công rồi đưa dữ liệu vào hàng đợi đồng bộ WorkManager. Mạng mất trong lúc worker chạy.

Hãy viết hai thông báo: một thông báo về **trạng thái dữ liệu trên thiết bị** và một thông báo về **trạng thái đồng bộ**. Giải thích vì sao worker có thể trả `Result.retry()` mà giao diện vẫn coi lần lưu cục bộ là thành công.

### Đối chiếu

**Bài 1:** Cần ghi ngoại lệ gốc dưới dạng `Throwable`, chẳng hạn `Log.e("Notes", "Thao tác lưu ghi chú thất bại", e)`, rồi đọc các dòng `Caused by` trong Logcat. Không ghi nội dung ghi chú, mã truy cập, token, mật khẩu hoặc thông tin cá nhân nhạy cảm.

**Bài 2:** (1) `catch (Exception)` có thể nuốt `CancellationException`; (2) `Log.e` chỉ nhận một thông điệp, không nhận `Throwable` để in stack trace; (3) ngoại lệ mới không giữ `cause`. Sửa nhánh hủy bằng `catch (e: CancellationException) { throw e }` trước nhánh tổng quát, đổi log thành `Log.e("Notes", "saveDraft thất bại", e)` tại điểm ghi log phù hợp và ném `IllegalStateException("saveDraft thất bại", e)`. Trong triển khai thực tế, hạn chế log trùng ở nhiều tầng.

**Bài 3:** Có thể hiển thị “**Đã lưu trên thiết bị**” và “**Chưa đồng bộ; sẽ thử lại khi có kết nối**”. Lần ghi vào Room và lần đồng bộ máy chủ là hai trạng thái riêng. WorkManager được phép thử lại bước đồng bộ mà không phủ nhận giao dịch Room đã thành công.

## 13. Ghi nhớ

Xử lý ngoại lệ tốt cần đủ **ba kết quả**: người dùng hiểu điều gì đã xảy ra, ứng dụng phục hồi đúng khi có thể và lập trình viên có thông tin để tìm nguyên nhân. Trong Kotlin, cách làm cốt lõi là **giữ `cause` khi bọc ngoại lệ, truyền `Throwable` khi ghi log, không nuốt `CancellationException` và chỉ bắt lỗi tại nơi có thể đưa ra quyết định xử lý rõ ràng**.

Khi triển khai ứng dụng Android sử dụng Compose, ViewModel, Room và WorkManager, hãy luôn phân biệt lỗi **nhập liệu**, **lưu cục bộ** và **đồng bộ nền**. Phân biệt đúng ranh giới giúp UI phản hồi chính xác và giữ lại đường truy vết cần thiết cho kiểm thử, gỡ lỗi trên thiết bị và vận hành ứng dụng sau khi phát hành.
