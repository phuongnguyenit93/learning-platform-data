# Xử lý dữ liệu có thể null bằng toán tử và kiểm tra kiểu

> **Học phần:** Kotlin thực hành  
> **Phạm vi ứng dụng:** Phát triển Android bằng Kotlin và Jetpack Compose, tổ chức màn hình với ViewModel, xử lý dữ liệu từ Room, đầu vào khi đồng bộ ngoại tuyến và WorkManager. Bài tập trung vào cách kiểm tra dữ liệu có thể thiếu hoặc sai kiểu trước khi sử dụng.

## 1. Mục tiêu và tình huống thực tế

Trong ứng dụng ghi chú, mã định danh ghi chú có thể không được truyền từ màn hình trước; truy vấn Room có thể không tìm thấy bản ghi; nội dung ghi chú có thể được phép bỏ trống. Nếu tất cả tình huống này đều được xử lý bằng cách ép dữ liệu phải tồn tại, ứng dụng dễ phát sinh lỗi khi chạy.

Sau bài học, người học có thể:

1. Phân biệt **kiểu không nhận null** và **kiểu có thể null** trong Kotlin.
2. Dùng `?.`, `?:`, `?.let`, `as?` và các phép kiểm tra `== null`, `is` để xử lý dữ liệu đúng ngữ nghĩa.
3. Giải thích cơ chế **smart cast**, giới hạn của smart cast và rủi ro của `!!`.
4. Lọc, chuyển đổi dữ liệu nullable trong collection; phân biệt **không có giá trị**, **chuỗi rỗng**, **sai định dạng** và **chưa tải xong**.
5. Áp dụng null safety ở ranh giới Android: tham số điều hướng, truy vấn Room, ViewModel/Compose và dữ liệu đầu vào của WorkManager.

## 2. Nullability là một phần của kiểu dữ liệu

Kotlin phân biệt `String` với `String?` ngay khi biên dịch:

```kotlin
val title: String = "Ghi chú Kotlin"   // Không được gán null.
val description: String? = null        // Có thể chứa chuỗi hoặc null.

// val invalidTitle: String = null     // Lỗi biên dịch: String không nhận null.
// val size = description.length       // Lỗi: receiver có thể null.

val size: Int? = description?.length  // Kết quả là null.
```

Dấu `?` ở **khai báo kiểu** (`String?`) và dấu `?` trong **toán tử gọi an toàn** (`?.`) có vai trò khác nhau. `String?` có thể nhận `null`; `String` thông thường không thể. Kotlin thường yêu cầu kiểm tra hoặc xử lý giá trị nullable trước khi gọi thành viên của nó.

| Biểu thức | Kiểu suy luận | Ý nghĩa |
|---|---|---|
| `"Android"` | `String` | Luôn có chuỗi. |
| `null` | `Nothing?` | Giá trị null. |
| `val a: String? = null` | `String?` | Có thể thiếu. |
| `a?.length` | `Int?` | Thiếu chuỗi thì thiếu cả độ dài. |
| `a?.length ?: 0` | `Int` | Thiếu chuỗi thì lấy 0. |

**Không đồng nhất những giá trị sau:** `null` (không có dữ liệu), `""` (chuỗi rỗng), `"   "` (chỉ có khoảng trắng), `0` (một số hợp lệ) và `false` (một giá trị Boolean hợp lệ). Tùy bài toán, chúng có thể dẫn đến các nhánh xử lý khác nhau. Ví dụ, `quantity ?: 1` giữ nguyên `0`; toán tử Elvis chỉ lấy giá trị mặc định khi vế trái **null**, không phải khi vế trái bằng 0.

## 3. Toán tử gọi an toàn `?.` và chuỗi truy cập nullable

Khi receiver là null, `?.` bỏ qua lời gọi ở bên phải và trả về null; khi receiver có giá trị, lời gọi được thực hiện bình thường.

```kotlin
data class Address(val city: String?)
data class Profile(val displayName: String, val address: Address?)
data class Account(val profile: Profile?)

fun getCity(account: Account?): String? =
    account?.profile?.address?.city
```

Mỗi mắt xích `?.` có thể dừng chuỗi truy cập. Nếu `account`, `profile`, `address` hoặc `city` là null, kết quả cuối cùng là null và không cần lồng nhiều câu lệnh `if`.

```kotlin
val account: Account? = Account(Profile("An", Address(null)))
val city = getCity(account)   // null
```

Lời gọi an toàn không tự tạo giá trị thay thế. Khi cần một chuỗi hiển thị, hãy kết hợp với `?:` hoặc xử lý trạng thái thiếu dữ liệu rõ ràng.

## 4. Toán tử Elvis `?:`: giá trị mặc định, return và throw

Toán tử **Elvis** trả về vế trái nếu **khác null**, ngược lại đánh giá và trả về vế phải:

```kotlin
val rawNickname: String? = null
val nickname = rawNickname ?: "Khách" // "Khách"

val blankNickname: String? = ""
val stillBlank = blankNickname ?: "Khách" // Vẫn là "".
```

Nếu nghiệp vụ coi chuỗi rỗng hoặc chỉ có khoảng trắng là không hợp lệ, cần thêm kiểm tra:

```kotlin
fun displayNickname(value: String?): String =
    value
        ?.trim()
        ?.takeIf { it.isNotEmpty() }
        ?: "Chưa đặt tên"
```

Kotlin cho phép dùng `return` hoặc `throw` ở bên phải Elvis. Cách này giúp kiểm tra đầu vào ngay từ đầu:

```kotlin
fun parsePositiveId(raw: String?): Long? =
    raw?.trim()?.toLongOrNull()?.takeIf { it > 0L }

fun describeRequestedId(raw: String?): String {
    val id = parsePositiveId(raw) ?: return "ID không hợp lệ"
    return "Yêu cầu tải ghi chú $id"
}

fun requirePositiveId(raw: String?): Long =
    parsePositiveId(raw) ?: throw IllegalArgumentException("ID không hợp lệ")
```

`toLongOrNull()` trả về null nếu chuỗi không biểu diễn được một số `Long` (kể cả khi vượt miền giá trị), còn `takeIf { it > 0L }` loại các ID bằng 0 hoặc âm. `describeRequestedId` minh họa cách `return` sớm khi dữ liệu không hợp lệ; không tự gán một ID giả để tiếp tục truy vấn.

Một cách phổ biến khác là dừng sớm trong một hàm có kết quả nullable:

```kotlin
fun normalizedEmail(raw: String?): String? {
    val email = raw?.trim()?.lowercase() ?: return null
    return email.takeIf { it.isNotBlank() && '@' in it }
}
```

Đây chỉ là kiểm tra **sơ bộ** cho ví dụ, không phải bộ xác thực địa chỉ email đầy đủ.

## 5. Kiểm tra null bằng `if` và smart cast

Sau khi Kotlin chứng minh một giá trị ổn định không còn null, trình biên dịch có thể **smart cast** nó từ `String?` sang `String` trong nhánh tương ứng:

```kotlin
fun greet(name: String?): String {
    if (name == null) return "Xin chào, khách"
    // Ở đây name được coi như String không null.
    return "Xin chào, ${name.uppercase()}"
}
```

Có thể dùng `!= null`, `== null`, `when`, `&&` hoặc `||` phù hợp với logic. Ví dụ:

```kotlin
fun getInitial(text: String?): Char? {
    if (text != null && text.isNotEmpty()) {
        return text.first()
    }
    return null
}
```

**Smart cast cần một giá trị đủ ổn định.** Với thuộc tính `var` của đối tượng, trình biên dịch không nhất thiết cho phép smart cast vì giá trị có thể bị thay đổi giữa lần kiểm tra và lần sử dụng:

```kotlin
class EditableProfile(var nickname: String?)

fun nicknameLength(profile: EditableProfile): Int {
    // Không nên dựa vào check profile.nickname != null
    // rồi truy cập profile.nickname.length như một String chắc chắn.
    val snapshot = profile.nickname // Lưu vào val cục bộ.
    return if (snapshot != null) snapshot.length else 0
}
```

Khi dùng nhiều thread hoặc callback bất đồng bộ, snapshot cũng giúp xác định chính xác giá trị đang được xử lý. Tuy nhiên, snapshot không tự giải quyết việc đồng bộ các cấu trúc dữ liệu có thể thay đổi đồng thời.

## 6. `let` và `?.let` khi chỉ xử lý giá trị hiện hữu

`?.let { ... }` chỉ thực thi lambda khi receiver khác null. Tham số `it` trong lambda có kiểu không nullable nếu receiver là `String?`:

```kotlin
fun formatPhone(rawPhone: String?): String {
    val normalized: String? = rawPhone
        ?.trim()
        ?.takeIf { it.isNotEmpty() }
        ?.let { phone -> "Số liên hệ: $phone" }

    return normalized ?: "Chưa có số liên hệ"
}
```

So sánh:

- `value.let { ... }`: lambda **vẫn chạy** kể cả khi `value` là null, nếu kiểu `value` cho phép null.
- `value?.let { ... }`: lambda **không chạy** khi `value` là null.

Không nên dùng máy móc `value?.let { nullableResult() } ?: otherBranch()` như một cấu trúc `if/else`: nếu lambda chạy nhưng trả về null, nhánh Elvis **vẫn được đánh giá**. Khi cần hai nhánh riêng biệt, `if (value != null) { ... } else { ... }` thường chính xác và dễ đọc hơn.

## 7. Kiểm tra kiểu bằng `is`, `!is` và `when`

Android thường nhận dữ liệu từ ranh giới động như Java API, payload bên ngoài hoặc dữ liệu đã giải mã. Một biến `Any?` có thể nhận nhiều loại giá trị, kể cả null. Dùng `is` để kiểm tra kiểu lúc chạy:

```kotlin
fun describe(value: Any?): String = when (value) {
    null -> "Không có dữ liệu"
    is String -> "Chuỗi có ${value.length} ký tự"
    is Int -> "Số nguyên ${value + 1}"
    is Boolean -> if (value) "Bật" else "Tắt"
    else -> "Kiểu dữ liệu chưa hỗ trợ"
}
```

Ở nhánh `is String`, Kotlin smart cast `value` sang `String`; nhánh `is Int` cho phép thực hiện phép cộng. `null is String` là **false**; `null !is String` là **true**.

Hàm thực hành nhận ID từ nhiều kiểu nguồn và chuẩn hóa về `Long?`:

```kotlin
fun normalizeNoteId(value: Any?): Long? {
    val number: Long = when (value) {
        is Long -> value
        is Int -> value.toLong()
        is String -> value.trim().toLongOrNull() ?: return null
        else -> return null // Bao gồm null và kiểu không được hỗ trợ.
    }
    return number.takeIf { it > 0L }
}
```

Kết quả:

| Đầu vào | `normalizeNoteId(...)` | Giải thích |
|---|---:|---|
| `15L` | `15L` | Đúng kiểu và ID dương. |
| `15` | `15L` | `Int` được chuyển sang `Long`. |
| `" 15 "` | `15L` | Cắt khoảng trắng rồi phân tích số. |
| `"abc"` | `null` | Sai định dạng. |
| `0L` | `null` | Không đạt quy tắc ID dương. |
| `null` | `null` | Không có dữ liệu. |

**Lưu ý:** Khi bạn cần biết vì sao ID bị từ chối (thiếu, sai kiểu, sai định dạng, ngoài miền giá trị), chỉ trả về `null` làm mất chi tiết lỗi. Khi đó, dùng một kiểu kết quả riêng như `sealed interface ParseResult` sẽ phù hợp hơn.

## 8. Ép kiểu an toàn `as?` và rủi ro của `as`

Hai toán tử ép kiểu có hành vi khác nhau:

- `value as String` là ép kiểu bắt buộc: có thể ném ngoại lệ nếu giá trị không có kiểu tương thích; với giá trị null, ép sang kiểu không nullable cũng không hợp lệ.
- `value as? String` là **safe cast**: trả về `String?`; sai kiểu hoặc null thì trả về null.

```kotlin
fun showRole(rawRole: Any?): String {
    val role = rawRole as? String
    return role?.takeIf { it.isNotBlank() } ?: "guest"
}

showRole("editor") // "editor"
showRole(123)      // "guest"
showRole(null)     // "guest"
```

Nếu cần thao tác với cấu trúc thuộc một kiểu cụ thể, `if (raw is String)` hoặc `when (raw)` thường dễ hiểu hơn việc ép kiểu rồi dùng tiếp. `as?` hữu ích khi ranh giới dữ liệu thực sự cho phép nhiều kiểu và bạn muốn kết quả nullable.

**Không dùng ép kiểu để biến dữ liệu sai kiểu thành đúng:** `"42" as? Int` trả về null vì đây là một `String`; muốn chuyển giá trị văn bản thành số phải dùng `"42".toIntOrNull()`. Safe cast kiểm tra **kiểu**, còn `toIntOrNull` kiểm tra **khả năng phân tích nội dung**.

## 9. `!!`, `requireNotNull` và `checkNotNull`

Toán tử `!!` bảo trình biên dịch coi biểu thức nullable là không null; nếu giá trị thực sự null, ứng dụng ném `NullPointerException`:

```kotlin
val imageUrl: String? = null
// val length = imageUrl!!.length // Ném ngoại lệ lúc chạy.
```

Không nên dùng `!!` chỉ để vượt qua lỗi biên dịch. Thường có ba phương án rõ nghĩa hơn:

1. Dữ liệu **có thể thiếu và được phép thiếu**: dùng `?.`, `?:` hoặc trạng thái thiếu dữ liệu.
2. Dữ liệu là **đầu vào bắt buộc**: kiểm tra bằng `requireNotNull(value) { "..." }`, ném `IllegalArgumentException` nếu không thỏa.
3. Dữ liệu **phải đã được khởi tạo theo trạng thái nội bộ**: dùng `checkNotNull(value) { "..." }`, ném `IllegalStateException` nếu không thỏa.

```kotlin
fun submit(title: String?) {
    val nonNullTitle = requireNotNull(title) { "Thiếu tiêu đề" }
    require(nonNullTitle.isNotBlank()) { "Tiêu đề không được trống" }
    // nonNullTitle giờ có kiểu String.
}
```

`requireNotNull` và `checkNotNull` vẫn là **kiểm tra thất bại bằng ngoại lệ**, không phải giải pháp tự khôi phục dữ liệu từ null. `lateinit var` cũng không thay thế kiểm tra null: đó là khai báo thuộc tính không nullable nhưng trì hoãn khởi tạo, có thể ném `UninitializedPropertyAccessException` nếu dùng trước khi gán.

## 10. Nullable trong danh sách và phép biến đổi dữ liệu

Các API Kotlin thường dùng với collection:

| API | Mục đích | Điểm cần nhớ |
|---|---|---|
| `filterNotNull()` | Bỏ phần tử null khỏi collection. | Không tự loại chuỗi rỗng hoặc sai định dạng. |
| `mapNotNull { ... }` | Biến đổi và chỉ giữ kết quả khác null. | Phù hợp để lọc dữ liệu parse thất bại. |
| `firstOrNull()` | Phần tử đầu tiên hoặc null nếu rỗng. | Tránh lỗi khi danh sách trống. |
| `getOrNull(index)` | Phần tử ở chỉ số hợp lệ hoặc null. | Không ném lỗi khi chỉ số ngoài phạm vi. |
| `singleOrNull()` | Phần tử duy nhất, hoặc null nếu không đúng một phần tử. | Null cũng có thể nghĩa là nhiều hơn một phần tử. |

Ví dụ đọc các giá trị số dạng văn bản:

```kotlin
val rawIds: List<String?> = listOf("12", null, "abc", "5", "")

val ids: List<Int> = rawIds.mapNotNull { text ->
    text?.toIntOrNull()
}

println(ids)  // [12, 5]
```

Với dữ liệu thuộc domain quan trọng, **không nên âm thầm bỏ mọi giá trị lỗi**. Nếu phải báo cho người dùng những dòng nhập thất bại, hãy trả về cả danh sách hợp lệ và thông tin lỗi. `mapNotNull` phù hợp khi nghiệp vụ cho phép bỏ giá trị không sử dụng được.

Một bẫy thường gặp với nullable Boolean:

```kotlin
val notificationsEnabled: Boolean? = null
if (notificationsEnabled == true) {
    // Chỉ chạy khi đúng là true.
}
// false và null không đồng nghĩa: false là tắt, null có thể là chưa biết.
```

## 11. Ví dụ Android: tham số màn hình, Room, ViewModel và Compose

Xét màn hình chi tiết ghi chú nhận một ID ở dạng chuỗi. ID có thể thiếu hoặc sai định dạng; bản ghi cũng có thể không tồn tại trong Room. Cần hiển thị trạng thái tương ứng thay vì gọi `!!` trên kết quả.

**Bước 1 — Biên dữ liệu từ Android.** Ví dụ khi mở màn hình bằng Intent:

```kotlin
// Trong Activity nhận Intent:
val rawNoteId: String? = intent.getStringExtra("note_id")
// Có thể chuyển rawNoteId tới lớp xử lý màn hình/ViewModel.
```

Hàm `getStringExtra()` có thể trả về null khi không có giá trị thích hợp. Nếu ứng dụng dùng Navigation thay cho Intent, nguyên tắc vẫn là xác nhận tham số trước khi truy vấn dữ liệu.

**Bước 2 — DAO trả về nullable khi không thấy bản ghi.** Giả sử project đã thêm Room và có entity `NoteEntity`:

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String,
    val content: String?
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    suspend fun findById(id: Long): NoteEntity?
}
```

`NoteEntity?` biểu diễn **không tìm thấy bản ghi**; `content: String?` biểu diễn **đã có ghi chú nhưng nội dung có thể thiếu**. Hai ý nghĩa này khác nhau. Một hàm truy vấn `suspend` của Room được Room điều phối phù hợp, nên không cần mặc định bọc nó trong `withContext(Dispatchers.IO)` chỉ vì có thao tác đọc cơ sở dữ liệu.

**Bước 3 — ViewModel phân biệt tải, thiếu bản ghi và lỗi.** Ví dụ minh họa, giả sử `NoteDao` được truyền vào ViewModel từ tầng khởi tạo/DI:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed interface NoteUiState {
    object Loading : NoteUiState
    object NotFound : NoteUiState
    data class Ready(val note: NoteEntity) : NoteUiState
    data class Error(val message: String) : NoteUiState
}

class NoteViewModel(private val dao: NoteDao) : ViewModel() {
    private val _uiState = MutableStateFlow<NoteUiState>(NoteUiState.Loading)
    val uiState = _uiState.asStateFlow()

    fun load(rawId: String?) {
        val id = rawId?.trim()?.toLongOrNull()?.takeIf { it > 0L }
        if (id == null) {
            _uiState.value = NoteUiState.Error("Mã ghi chú không hợp lệ")
            return
        }

        viewModelScope.launch {
            _uiState.value = NoteUiState.Loading
            try {
                val note: NoteEntity? = dao.findById(id)
                _uiState.value = if (note == null) {
                    NoteUiState.NotFound
                } else {
                    NoteUiState.Ready(note)
                }
            } catch (cancelled: CancellationException) {
                throw cancelled // Giữ đúng cơ chế hủy coroutine.
            } catch (failure: Exception) {
                _uiState.value = NoteUiState.Error("Không thể tải ghi chú")
            }
        }
    }
}
```

Ở đây, `null` từ bước parse được xem là **lỗi đầu vào**, còn `null` từ `dao.findById` được xem là **không tìm thấy dữ liệu**. Dù cùng dùng kiểu nullable, hai trường hợp dẫn đến hai trạng thái giao diện khác nhau. Trong ứng dụng sản xuất, nếu `load` có thể được gọi nhiều lần liên tiếp, cần thêm chính sách hủy/đảm bảo kết quả truy vấn cũ không ghi đè trạng thái mới; ví dụ này giả định mỗi lần chỉ có một yêu cầu tải hiệu lực.

**Bước 4 — Compose hiển thị theo trạng thái.** Giả sử project đã dùng Material 3, `lifecycle-runtime-compose` và ViewModel do tầng ngoài cung cấp; các import UI được lược bớt:

```kotlin
@Composable
fun NoteScreen(vm: NoteViewModel, rawId: String?) {
    val state by vm.uiState.collectAsStateWithLifecycle()

    LaunchedEffect(vm, rawId) {
        vm.load(rawId)
    }

    when (val current = state) {
        NoteUiState.Loading -> CircularProgressIndicator()
        NoteUiState.NotFound -> Text("Không tìm thấy ghi chú")
        is NoteUiState.Error -> Text(current.message)
        is NoteUiState.Ready -> {
            Column {
                Text(current.note.title)
                Text(
                    current.note.content
                        ?.takeIf { it.isNotBlank() }
                        ?: "Chưa có nội dung"
                )
            }
        }
    }
}
```

Khi `current is NoteUiState.Ready`, smart cast cho phép truy cập `current.note` mà không cần `as` hay `!!`. `content` vẫn có thể null dù `note` chắc chắn tồn tại. `LaunchedEffect` được dùng để phát lệnh tải theo thay đổi của `rawId`, tránh gọi `vm.load(...)` trực tiếp trong thân composable mỗi lần recomposition.

Lưu ý: `Loading`, `NotFound` và `Error` là **trạng thái nghiệp vụ**; không nên nhét cả ba vào một `NoteEntity?` duy nhất. Khi màn hình bị tạo lại, ViewModel có thể giữ trạng thái trong phạm vi vòng đời thích hợp; khi tiến trình bị hệ thống kết thúc, dữ liệu quan trọng phải phục hồi từ Room hoặc cơ chế lưu trữ bền vững.

## 12. Nullable trong đồng bộ ngoại tuyến và WorkManager

Tác vụ nền cũng phải kiểm tra dữ liệu ở đầu vào. `Data.getString(key)` của WorkManager có thể trả về null, chẳng hạn khi công việc chưa được gán khóa tương ứng. Ta có thể viết một hàm xác thực độc lập:

```kotlin
import androidx.work.Data

fun readNoteId(inputData: Data): Long? =
    inputData.getString("note_id")
        ?.trim()
        ?.toLongOrNull()
        ?.takeIf { it > 0L }
```

Khi viết `CoroutineWorker`, có thể dùng kết quả kiểm tra để quyết định luồng xử lý:

```kotlin
// Đặt bên trong override suspend fun doWork(): Result
val noteId = readNoteId(inputData) ?: return Result.failure()
// Từ đây noteId là Long không null; dùng để gọi repository đồng bộ dữ liệu.
// Trả Result.success() sau khi hoàn tất; cân nhắc Result.retry() cho lỗi tạm thời.
```

Đoạn này **chỉ minh họa xác thực đầu vào**, chưa phải triển khai worker đầy đủ. Nếu ID bị thiếu hoặc sai định dạng thì thử lại với chính đầu vào ấy thường không giúp ích; lỗi mạng tạm thời mới là ví dụ điển hình để xem xét `Result.retry()` cùng ràng buộc kết nối. WorkManager giải quyết lập lịch và retry của công việc nền, còn `?.`/`?:` giải quyết tính hợp lệ của dữ liệu mà công việc nhận được.

## 13. Những lỗi thường gặp và cách đọc triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `Only safe (?.) or non-null asserted (!!.) calls...` | Truy cập thuộc tính trên `T?`. | Kiểm tra null, `?.`, hoặc dùng `?:` nếu có mặc định hợp lý. |
| `NullPointerException` tại `!!` | Giả định giá trị không null nhưng thực tế null. | Bỏ `!!`, làm rõ hợp đồng dữ liệu và nhánh khi thiếu. |
| `ClassCastException` từ `as` | Giá trị không mang kiểu kỳ vọng. | Dùng `is`, `when`, hoặc `as?` nếu có thể phục hồi. |
| `NumberFormatException` từ `toLong()` | Chuỗi không phải số hợp lệ. | Dùng `toLongOrNull()` rồi xử lý null. |
| Kotlin không smart cast được `profile.nickname` | Thuộc tính mutable hoặc không bảo đảm ổn định. | Chép vào một `val` cục bộ, sau đó kiểm tra. |
| Màn hình hiển thị “Không có ghi chú” lúc đang tải | Dùng một nullable entity để biểu diễn cả loading lẫn not-found. | Dùng trạng thái UI rõ ràng như `Loading` và `NotFound`. |

Khi dùng API Java, có thể gặp **platform type** (thường ký hiệu `String!` trong thông báo công cụ), nơi thông tin nullability chưa đầy đủ. Kotlin có thể không buộc kiểm tra null ở mọi vị trí, nhưng giá trị từ Java **vẫn có thể là null lúc chạy**. Ưu tiên khai báo nullable rõ ràng khi tiếp nhận dữ liệu chưa bảo đảm, tôn trọng annotation nullability của API, và xác thực ngay tại ranh giới.

## 14. Bài tập tự thực hành

**Bài 1 — Dự đoán kết quả.** Không chạy mã trước khi trả lời:

```kotlin
val a: String? = null
val b: String? = ""
val c: String? = "  Compose  "

println(a?.length ?: -1)
println(b?.length ?: -1)
println(c?.trim()?.length ?: -1)
```

**Bài 2 — Viết hàm an toàn.** Viết `fun parsePage(raw: String?): Int?` chỉ chấp nhận số nguyên từ 1 đến 100. Dữ liệu có thể null, có khoảng trắng, không phải số hoặc vượt miền giá trị `Int`. Không dùng `!!` và không để lỗi định dạng ném ngoại lệ.

**Bài 3 — Kiểm tra kiểu.** Cho `val input: Any? = "27"`. Giải thích vì sao `input as? Int` không cho kết quả `27`; viết biểu thức kiểm tra kiểu rồi phân tích chuỗi thành số nguyên theo cách an toàn.

**Bài 4 — Dữ liệu ghi chú.** DAO trả `NoteEntity?`, trong khi `NoteEntity.content` cũng có kiểu `String?`. Hãy phân biệt 3 trường hợp: (a) không tìm thấy note; (b) có note nhưng content null; (c) có note và content bằng chuỗi rỗng. Bạn sẽ hiển thị thông điệp nào cho từng trường hợp?

**Bài 5 — Tìm lỗi.** Đoạn mã sau có an toàn không? Hãy viết lại để xử lý các giá trị null:

```kotlin
fun avatarText(name: String?): String =
    name!!.trim().first().uppercase()
```

### Gợi ý tự đối chiếu

1. **Bài 1:** lần lượt là `-1`, `0` và `7`. `""` khác null nên `length` là 0; `"Compose"` có 7 ký tự.
2. **Bài 2:** một đáp án là:

   ```kotlin
   fun parsePage(raw: String?): Int? =
       raw?.trim()?.toIntOrNull()?.takeIf { it in 1..100 }
   ```

3. **Bài 3:** `as?` kiểm tra kiểu thực tế: `"27"` là `String`, không phải `Int`. Có thể dùng `(input as? String)?.toIntOrNull()`, kết quả `27`.
4. **Bài 4:** (a) trạng thái `NotFound`; (b) ghi chú tồn tại nhưng hiển thị “Chưa có nội dung”; (c) tùy nghiệp vụ, chuỗi rỗng có thể được hiển thị như rỗng hoặc cũng thay bằng “Chưa có nội dung” sau khi kiểm tra `isNotBlank()`. Không đánh đồng (a) với (b).
5. **Bài 5:** `!!` có thể ném `NullPointerException`; `first()` có thể ném `NoSuchElementException` với chuỗi rỗng. Một đáp án là:

   ```kotlin
   fun avatarText(name: String?): String =
       name?.trim()?.firstOrNull()?.uppercase() ?: "?"
   ```

## 15. Tổng kết thực hành

| Khi gặp | Công cụ nên cân nhắc | Câu hỏi phải trả lời |
|---|---|---|
| Đối tượng có thể null | `?.`, `if (x != null)` | Có cần bỏ qua thao tác khi thiếu dữ liệu không? |
| Cần giá trị thay thế | `?:`, `takeIf` | Chỉ null mới được thay, hay cả rỗng/không hợp lệ? |
| Chỉ xử lý khi có giá trị | `?.let` | Lambda có thể trả về null nữa không? |
| Nguồn dữ liệu nhiều kiểu | `is`, `when`, `as?` | Đang kiểm tra kiểu hay phân tích nội dung? |
| Bắt buộc có giá trị | `requireNotNull`, `checkNotNull` | Thiếu dữ liệu là lỗi đầu vào hay lỗi trạng thái nội bộ? |
| Danh sách chứa null | `filterNotNull`, `mapNotNull` | Có được phép bỏ dữ liệu lỗi mà không báo không? |
| Giao diện tải dữ liệu | Kiểu trạng thái riêng và `StateFlow` | Null là “chưa tải”, “không tìm thấy” hay một thuộc tính tùy chọn? |

Trong ứng dụng Android, null safety có hiệu quả nhất khi được áp dụng **ngay ở ranh giới dữ liệu** và khi ý nghĩa của mỗi giá trị thiếu được quy định rõ. Kết hợp toán tử Kotlin với kiểm tra kiểu, trạng thái ViewModel, truy vấn Room và kiểm tra đầu vào WorkManager sẽ giúp màn hình Compose và tác vụ nền xử lý trường hợp bất thường có chủ đích.
