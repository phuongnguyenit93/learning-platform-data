# Dùng sealed type để biểu diễn kết quả và trạng thái loại trừ nhau

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, có nhiều trường hợp một đối tượng chỉ được ở **một trong vài trạng thái hợp lệ** tại cùng một thời điểm: đang tải, tải thành công, không có dữ liệu hoặc gặp lỗi. Tương tự, một thao tác đồng bộ chỉ có thể kết thúc với kết quả thành công, cần thử lại hoặc thất bại không thể khôi phục. Kotlin cung cấp `sealed class` và `sealed interface` để mô hình hóa chính xác những lựa chọn này.

Bài học thuộc chương **Kotlin thực hành** của lộ trình **Phát triển ứng dụng Android**: xây dựng ứng dụng bằng Kotlin và Compose, quản lý màn hình với ViewModel và luồng dữ liệu, lưu trữ với Room, đồng bộ khi mất mạng và xử lý tác vụ nền với WorkManager. Mục tiêu là dùng hệ thống kiểu của Kotlin để làm cho các trạng thái hợp lệ rõ ràng, giảm kiểm tra thủ công và giúp giao diện xử lý đủ trường hợp.

## 1. Mục tiêu

Sau bài học, bạn có thể:

1. Nhận ra những biến độc lập có thể tạo ra tổ hợp trạng thái vô nghĩa.
2. Khai báo các lựa chọn loại trừ nhau bằng `sealed interface` hoặc `sealed class`.
3. Sử dụng biểu thức `when` để xử lý đầy đủ các nhánh của một kiểu sealed.
4. Phân biệt **kết quả một thao tác** với **trạng thái tồn tại theo thời gian**.
5. Đưa sealed state vào `StateFlow`, ViewModel và Compose.
6. Thiết kế trạng thái tương ứng cho Room, mạng và WorkManager mà không trộn lẫn các điều kiện độc lập.

## 2. Vì sao nhiều Boolean và giá trị nullable gây khó hiểu?

Xem một màn hình tải danh sách bài học:

~~~kotlin
data class LessonsScreenState(
    val isLoading: Boolean,
    val lessons: List<Lesson>?,
    val errorMessage: String?
)
~~~

Các trường độc lập cho phép nhiều tổ hợp khó diễn giải:

| `isLoading` | `lessons` | `errorMessage` | Vấn đề |
|---|---|---|---|
| `true` | `null` | `null` | Đang tải, hợp lý |
| `false` | Có dữ liệu | `null` | Thành công, hợp lý |
| `false` | `null` | Có lỗi | Lỗi, hợp lý |
| `true` | Có dữ liệu | Có lỗi | Không rõ nên vẽ loading, nội dung hay lỗi |
| `false` | `null` | `null` | Không rõ “rỗng”, “chưa bắt đầu” hay lỗi lập trình |

Ba trường đơn lẻ không thể biểu đạt quy tắc: *“Ở trạng thái lỗi thì phải có nguyên nhân; ở trạng thái có nội dung thì phải có danh sách; ở trạng thái đang tải thì không cần dữ liệu trả về.”*

Một cách sửa là gom các lựa chọn thành một kiểu:

~~~kotlin
sealed interface LessonsUiState {
    object Loading : LessonsUiState
    object Empty : LessonsUiState
    data class Content(val lessons: List<Lesson>) : LessonsUiState
    data class Error(val reason: String) : LessonsUiState
}
~~~

Ở một thời điểm, giá trị `LessonsUiState` được tạo ra theo **đúng một nhánh**. Dữ liệu đi kèm được xác định bởi nhánh đó: `Content` có `lessons`; `Error` có `reason`.

Không phải mọi tổ hợp biến đều sai. Ví dụ, “đang hiển thị danh sách” và “đang đồng bộ nền” có thể xảy ra đồng thời. Ta sẽ học cách giữ hai khía cạnh độc lập mà không biến mỗi tổ hợp thành một lớp riêng.

## 3. Cú pháp và ý nghĩa của sealed type

### 3.1. `sealed interface`

~~~kotlin
sealed interface LoginResult {
    data class Success(val userId: String) : LoginResult
    object InvalidCredentials : LoginResult
    object NetworkUnavailable : LoginResult
}
~~~

`LoginResult` có ba dạng kết quả. Đoạn mã bên ngoài không thể tùy tiện tạo thêm kiểu con trực tiếp ở module/package không được phép. Trình biên dịch biết tập nhánh con trực tiếp hợp lệ và có thể kiểm tra tính đầy đủ khi dùng `when`.

Các lựa chọn cú pháp:

- `object`: một trường hợp duy nhất, không cần dữ liệu riêng; ví dụ `Loading`.
- `data class`: trường hợp mang dữ liệu; ví dụ `Success(userId)`.
- `class`: trường hợp có logic hoặc trạng thái riêng nhưng không cần các tiện ích sinh tự động của `data class`.
- `data object`: biến thể có sẵn từ Kotlin 1.9 nếu dự án sử dụng phiên bản phù hợp; không bắt buộc cho mục tiêu của bài.

Một `sealed interface` có thể được triển khai bởi nhiều loại khác nhau, còn một lớp Kotlin chỉ có một lớp cha. Vì thế interface thuận tiện khi một biến thể cần thực hiện nhiều hợp đồng.

### 3.2. `sealed class`

~~~kotlin
sealed class DownloadState {
    object Idle : DownloadState()
    object Downloading : DownloadState()
    data class Complete(val localPath: String) : DownloadState()
    data class Failed(val message: String) : DownloadState()
}
~~~

`sealed class` phù hợp khi các nhánh cần chia sẻ mã hoặc thuộc tính được quản lý từ lớp cha. Với lớp, các nhánh kế thừa dùng cặp ngoặc `()` sau tên lớp cha; triển khai interface thì không.

Các lớp con **trực tiếp** của sealed class/interface cần tuân theo giới hạn của Kotlin, thông thường nằm trong **cùng package và cùng module**; không khai báo lớp con trực tiếp là lớp local hoặc anonymous. Trường hợp Kotlin Multiplatform có thêm các quy tắc về source set. Điều quan trọng trong ứng dụng Android là tập nhánh không bị mở rộng tùy ý từ mã bên ngoài module.

Từ `sealed` **không có nghĩa chỉ được khởi tạo một đối tượng**: các `data class` con có thể có nhiều instance khác nhau. Nó cũng không tự cấm các giá trị không hợp lệ *bên trong một nhánh*. Ví dụ, `Content(emptyList())` vẫn tạo được nếu bạn không đặt thêm bất biến.

### 3.3. So sánh với `enum class` và `Boolean`

~~~kotlin
enum class Tab {
    HOME, DOWNLOADS, PROFILE
}
~~~

Dùng `enum` khi mỗi lựa chọn là một hằng cố định và không cần mỗi trường hợp mang kiểu dữ liệu khác nhau. Khi mỗi trường hợp cần payload riêng, sealed type thường biểu đạt rõ hơn:

~~~kotlin
sealed interface NavigationDestination {
    object Home : NavigationDestination
    data class LessonDetail(val lessonId: Long) : NavigationDestination
    data class Search(val query: String) : NavigationDestination
}
~~~

Không nên dùng sealed type chỉ để thay thế mọi Boolean. Ví dụ `isFavorite` là một tính chất độc lập có đúng hai giá trị, Boolean có thể đã đủ. Sealed type hữu ích khi bạn thực sự đang mô hình hóa **các phương án khác nhau** mà dữ liệu và hành vi phụ thuộc vào phương án được chọn.

## 4. `when` đầy đủ nhánh: lợi ích lớn nhất ở thời điểm biên dịch

Với `LoginResult` đã khai báo:

~~~kotlin
fun messageFor(result: LoginResult): String =
    when (result) {
        is LoginResult.Success ->
            "Đăng nhập thành công: " + result.userId

        LoginResult.InvalidCredentials ->
            "Tài khoản hoặc mật khẩu không đúng"

        LoginResult.NetworkUnavailable ->
            "Không thể kết nối. Hãy thử lại."
    }
~~~

Ở đây `when` là **biểu thức** trả về `String`; trình biên dịch kiểm tra mọi lựa chọn của `LoginResult` đã được bao phủ. Với kiểu sealed, nếu sau này thêm:

~~~kotlin
data class RequiresVerification(val challengeId: String) : LoginResult
~~~

thì các biểu thức `when` chưa xử lý nhánh mới có thể báo lỗi biên dịch. Đây là tín hiệu hữu ích: nơi nào cần bổ sung hiển thị, nơi nào cần bổ sung logic nghiệp vụ.

Không nên thêm `else` chỉ để “dập” lỗi. Nhánh `else` khiến trình biên dịch khó nhắc bạn cập nhật logic khi hệ thống có thêm trường hợp mới. Chỉ dùng khi nghiệp vụ thực sự có một hành vi mặc định có chủ ý.

Nhớ phân biệt hai cách khớp nhánh:

~~~kotlin
when (result) {
    is LoginResult.Success -> /* result.userId truy cập được ở đây */ Unit
    LoginResult.InvalidCredentials -> Unit
    LoginResult.NetworkUnavailable -> Unit
}
~~~

Nhánh `data class` dùng `is` để kiểm tra kiểu và smart cast; nhánh `object` có thể so sánh trực tiếp bằng tên đối tượng singleton.

## 5. Mô hình hóa kết quả của một thao tác

**Kết quả** là thông tin trả về sau khi một thao tác kết thúc: lấy danh sách bài học thành công hoặc thất bại. Kết quả được xác định tại một lần gọi, khác với trạng thái “đang tải” vốn tồn tại trong lúc thao tác diễn ra.

Ví dụ dùng sealed interface cho kết quả tải dữ liệu:

~~~kotlin
data class Lesson(
    val id: Long,
    val title: String
)

sealed interface LoadFailure {
    object Offline : LoadFailure
    object Unauthorized : LoadFailure
    object Unexpected : LoadFailure
}

sealed interface LoadLessonsResult {
    data class Success(
        val lessons: List<Lesson>
    ) : LoadLessonsResult

    data class Failure(
        val reason: LoadFailure
    ) : LoadLessonsResult
}

interface LessonsRepository {
    suspend fun loadLessons(): LoadLessonsResult
}
~~~

Kết quả này có hai nhánh ở cấp cao nhất: `Success` hoặc `Failure`. Riêng nguyên nhân lỗi có ba nhánh riêng. Định nghĩa có cấu trúc như vậy giúp người gọi không phải phân tích chuỗi lỗi mong manh kiểu `message.contains("timeout")`.

Ví dụ xử lý:

~~~kotlin
fun outcomeMessage(result: LoadLessonsResult): String =
    when (result) {
        is LoadLessonsResult.Success ->
            "Đã tải " + result.lessons.size + " bài"

        is LoadLessonsResult.Failure ->
            when (result.reason) {
                LoadFailure.Offline ->
                    "Đang ngoại tuyến"

                LoadFailure.Unauthorized ->
                    "Cần đăng nhập lại"

                LoadFailure.Unexpected ->
                    "Có lỗi xảy ra, vui lòng thử lại"
            }
    }
~~~

Tại tầng mạng/repository, cần ánh xạ mã lỗi và exception cụ thể vào `LoadFailure` nhất quán. Ví dụ: HTTP 401 có thể là `Unauthorized`; lỗi không thể kết nối có thể là `Offline`. Việc ánh xạ phải dựa vào nguyên nhân thực tế, không suy ra “mọi IOException đều chứng minh thiết bị không có Internet”.

### 5.1. Phân biệt ngoại lệ và kết quả nghiệp vụ

Không phải mọi trường hợp thất bại đều là lỗi lập trình. Mật khẩu sai, dữ liệu trống, mất mạng hoặc người dùng hủy thao tác là kết quả thường gặp và có thể mô hình hóa bằng kiểu dữ liệu. Một exception bất ngờ vẫn cần được ghi log, giám sát và xử lý phù hợp.

Khi triển khai hàm `suspend`, không được biến việc **hủy coroutine** thành lỗi nghiệp vụ chung:

~~~kotlin
import kotlinx.coroutines.CancellationException
import java.io.IOException

suspend fun loadFromServer(): LoadLessonsResult {
    return try {
        val lessons = fetchLessonsFromApi()
        LoadLessonsResult.Success(lessons)
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (networkError: IOException) {
        LoadLessonsResult.Failure(LoadFailure.Offline)
    } catch (unexpected: Exception) {
        LoadLessonsResult.Failure(LoadFailure.Unexpected)
    }
}
~~~

`fetchLessonsFromApi()` là hàm giả định của ứng dụng trả về `List<Lesson>`; đoạn mã minh họa cách ánh xạ exception, chưa gồm triển khai HTTP và ghi log. Cần tiếp tục phân biệt lỗi HTTP với lỗi transport theo thư viện mạng đang dùng. Giữ `CancellationException` được ném lên để cấu trúc coroutine có thể hủy tác vụ đúng cách.

### 5.2. Kotlin cũng có `Result<T>`

Kotlin chuẩn cung cấp `Result<T>`, cùng `runCatching`, `getOrElse`, `onSuccess`, `onFailure`:

~~~kotlin
fun parseLessonId(raw: String): Result<Long> =
    runCatching {
        raw.toLong()
    }

val message = parseLessonId("abc").fold(
    onSuccess = { id -> "Mã bài: " + id },
    onFailure = { "Mã bài không hợp lệ" }
)
~~~

Dùng `Result<T>` khi giao diện “giá trị hoặc exception” đã đáp ứng nhu cầu. Chọn sealed result riêng khi miền nghiệp vụ cần **nhiều nguyên nhân hoặc kết quả được đặt tên**, ví dụ `Unauthorized`, `NeedsUserAction`, `Retryable`. Không gọi `getOrNull() == null` là “thất bại” nếu kiểu thành công có thể mang `null`.

**Lưu ý với coroutine:** `runCatching` bắt cả `CancellationException` nếu exception này được ném trong block. Khi dùng với tác vụ `suspend`, cần bảo đảm cancellation được truyền tiếp; đừng vô tình biến việc hủy thành kết quả thất bại thông thường.

## 6. Mô hình hóa trạng thái màn hình theo thời gian

Một màn hình trải qua nhiều mốc: bắt đầu tải → tải xong → hiện nội dung hoặc rỗng hoặc lỗi. Ta có thể mô hình hóa bằng một sealed state:

~~~kotlin
sealed interface LessonsUiState {
    object Loading : LessonsUiState

    object Empty : LessonsUiState

    data class Content(
        val lessons: List<Lesson>
    ) : LessonsUiState

    data class Error(
        val failure: LoadFailure
    ) : LessonsUiState
}
~~~

Mỗi lần phát giá trị mới trong `StateFlow<LessonsUiState>`, màn hình ở **một** trong bốn nhánh. Ta không cần ba biến `loading`, `data`, `error` rồi liên tục kiểm tra chúng có đồng bộ với nhau hay không.

Trong ví dụ, `Empty` có ý nghĩa *đã tải thành công nhưng chưa có bài học*. Không được coi dữ liệu rỗng là lỗi mạng. Nếu sản phẩm muốn phân biệt “chưa tải gì” với “danh sách hợp lệ có 0 phần tử”, nhánh `Empty` là một lựa chọn rõ ràng.

### 6.1. Chuyển result thành state trong ViewModel

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class LessonsViewModel(
    private val repository: LessonsRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow<LessonsUiState>(
        LessonsUiState.Loading
    )

    val uiState: StateFlow<LessonsUiState> = _uiState.asStateFlow()

    private var loadJob: Job? = null

    init {
        refresh()
    }

    fun refresh() {
        loadJob?.cancel()

        loadJob = viewModelScope.launch {
            _uiState.value = LessonsUiState.Loading

            _uiState.value = when (val result = repository.loadLessons()) {
                is LoadLessonsResult.Success -> {
                    if (result.lessons.isEmpty()) {
                        LessonsUiState.Empty
                    } else {
                        LessonsUiState.Content(result.lessons)
                    }
                }

                is LoadLessonsResult.Failure -> {
                    LessonsUiState.Error(result.reason)
                }
            }
        }
    }
}
~~~

Đoạn ViewModel minh họa các nguyên tắc:

1. `_uiState` được ghi nội bộ; bên ngoài chỉ thấy `StateFlow` để quan sát.
2. Kết quả từ repository được ánh xạ thành **một** trạng thái UI.
3. `when` xử lý đầy đủ các kết quả của repository.
4. Khi nhấn tải lại, job trước được hủy để giảm nguy cơ kết quả cũ ghi đè kết quả mới. Repository phải tôn trọng cancellation.

Đây là mẫu **tải lại toàn bộ màn hình**, nên giá trị `Loading` thay thế nội dung cũ ngay khi tải lại. Với ứng dụng học tập cần duy trì dữ liệu đã đọc từ Room khi tải lại qua mạng, nên sử dụng chiến lược “giữ nội dung cũ, hiển thị đang đồng bộ” hoặc hiển thị `Flow` dữ liệu cục bộ làm nguồn sự thật; phần thiết kế kết hợp ở mục 8.

### 6.2. Hiển thị đầy đủ nhánh trong Compose

~~~kotlin
@Composable
fun LessonsScreen(
    state: LessonsUiState,
    onRetry: () -> Unit
) {
    when (state) {
        LessonsUiState.Loading -> {
            CircularProgressIndicator()
        }

        LessonsUiState.Empty -> {
            Text("Chưa có bài học nào.")
        }

        is LessonsUiState.Content -> {
            LazyColumn {
                items(
                    items = state.lessons,
                    key = { lesson -> lesson.id }
                ) { lesson ->
                    Text(lesson.title)
                }
            }
        }

        is LessonsUiState.Error -> {
            Column {
                Text(
                    when (state.failure) {
                        LoadFailure.Offline ->
                            "Không thể kết nối mạng."
                        LoadFailure.Unauthorized ->
                            "Hãy đăng nhập lại."
                        LoadFailure.Unexpected ->
                            "Không tải được bài học."
                    }
                )

                Button(onClick = onRetry) {
                    Text("Thử lại")
                }
            }
        }
    }
}
~~~

Ví dụ lược bỏ các dòng import Compose. `LazyColumn` sử dụng hàm `items` thuộc `androidx.compose.foundation.lazy.items`. Màn hình chỉ nhận dữ liệu và callback; việc gọi API và ánh xạ kết quả được thực hiện ở tầng ViewModel/repository.

Khi nối `StateFlow` với Compose, thường dùng API thu thập có nhận biết lifecycle:

~~~kotlin
@Composable
fun LessonsRoute(
    viewModel: LessonsViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    LessonsScreen(
        state = state,
        onRetry = viewModel::refresh
    )
}
~~~

`collectAsStateWithLifecycle()` đến từ AndroidX lifecycle-compose. ViewModel cần được tạo/cung cấp theo cơ chế của ứng dụng (ví dụ DI hoặc ViewModel factory), chứ không tự khởi tạo lại trong mỗi lần recomposition.

## 7. Chọn đúng nhánh cho trạng thái lỗi và quyền truy cập

Sai lầm phổ biến là biến mọi lỗi thành một chuỗi:

~~~kotlin
data class Error(val message: String) : LessonsUiState
~~~

Cách này đủ cho màn hình rất đơn giản, nhưng nếu mỗi lỗi dẫn tới một hành động khác nhau thì **nguyên nhân cần có kiểu**:

~~~kotlin
sealed interface LessonFailure {
    object Offline : LessonFailure
    object Unauthorized : LessonFailure
    data class ServerIssue(val retryAfterSeconds: Int?) : LessonFailure
    object Unknown : LessonFailure
}
~~~

Mô hình này cho phép mã quyết định:

- `Offline`: hiển thị bản đã tải nếu có, cung cấp thử lại.
- `Unauthorized`: gợi ý đăng nhập lại khi phù hợp.
- `ServerIssue`: hiện thông báo tạm thời, có thể hiển thị thời gian thử lại nếu máy chủ có cung cấp.
- `Unknown`: đưa thông báo an toàn, giữ dấu vết lỗi kỹ thuật tại tầng log.

Không đưa trực tiếp exception chi tiết, token, nội dung phản hồi nhạy cảm hoặc stack trace vào giao diện người học. Sealed type làm rõ nhánh nghiệp vụ nhưng không tự quyết định chính sách bảo mật hoặc thông điệp hiển thị.

### Tránh nhầm trạng thái dài hạn với sự kiện một lần

Các giá trị như `Loading` và `Content` thích hợp cho `StateFlow` vì UI cần vẽ lại theo trạng thái hiện tại.

Một lệnh “hiện snackbar thành công” hoặc “đi tới màn hình đăng nhập” thường là **hiệu ứng một lần**. Nếu nhét tất cả vào state và Compose thu thập lại sau xoay màn hình, thông báo hoặc thao tác điều hướng có thể lặp ngoài ý muốn. Khi cần, hãy mô hình hóa sự kiện riêng (ví dụ sealed `UiEffect` gửi qua luồng sự kiện được thiết kế đúng lifecycle), và chỉ phát hiệu ứng khi thực sự có thao tác.

Không có một cơ chế event nào phù hợp cho mọi ứng dụng: với sự kiện phải tồn tại sau khi tiến trình bị hủy, lưu trạng thái/ý định xử lý vào nơi bền vững, thay vì dựa hoàn toàn vào event bộ nhớ.

## 8. Khi các điều kiện *có thể cùng tồn tại*, đừng tạo sealed state khổng lồ

Sealed type được dùng để loại trừ **những tình huống thực sự không thể cùng đúng**. Nhưng nhiều thông tin là các chiều độc lập:

- Đang hiển thị dữ liệu bài học.
- Đang gửi thay đổi lên máy chủ.
- Có hoặc không có kết nối mạng.
- Người học đang chọn một bộ lọc.

Một màn hình vẫn có thể hiển thị danh sách bài học trong khi đồng bộ diễn ra. Nếu bạn tạo mỗi tổ hợp thành một kiểu riêng — `ContentOnlineSyncing`, `ContentOfflineIdle`, `ContentOnlineIdle`... — số lượng nhánh sẽ tăng nhanh và khó duy trì.

Kết hợp sealed state chính với thuộc tính hoặc sealed state phụ:

~~~kotlin
sealed interface SyncState {
    object Idle : SyncState
    object Syncing : SyncState
    object Pending : SyncState
    data class Failed(val reason: SyncFailure) : SyncState
}

sealed interface SyncFailure {
    object Offline : SyncFailure
    object ServerUnavailable : SyncFailure
}

sealed interface LessonsUiState {
    object Loading : LessonsUiState
    object Empty : LessonsUiState

    data class Content(
        val lessons: List<Lesson>,
        val syncState: SyncState
    ) : LessonsUiState

    data class Error(val reason: LoadFailure) : LessonsUiState
}
~~~

Ở đây, `Content` và `Error` vẫn loại trừ nhau ở cấp màn hình. Khi đang ở `Content`, trạng thái đồng bộ có thể thay đổi mà không làm mất danh sách bài học.

**Lưu ý về ví dụ:** đoạn khai báo trong mục này là **một phương án thay thế** cho `LessonsUiState` ở mục 6; không sao chép cả hai định nghĩa cùng tên vào một file Kotlin. Trên thực tế, chọn một mô hình phù hợp với yêu cầu giữ dữ liệu khi đồng bộ.

Thiết kế cũng cần giữ bất biến cục bộ. Nếu nhánh `Content` có nghĩa danh sách không rỗng, hãy bảo đảm chỉ tạo nó với danh sách có phần tử (ví dụ qua factory hoặc reducer); kiểu sealed tự nó không kiểm tra được nội dung danh sách.

## 9. Áp dụng cho Room và đồng bộ ngoại tuyến

Xét ứng dụng học tập: người dùng làm xong bài tập khi mất Internet. Dữ liệu được ghi vào Room; WorkManager gửi lên máy chủ khi điều kiện cho phép.

Hai khái niệm nên tách riêng:

1. **Trạng thái dữ liệu cục bộ**: bài làm đã tồn tại trong Room hay chưa, có chờ đồng bộ hay không.
2. **Kết quả một lần đồng bộ**: đã gửi xong, tạm thời chưa gửi được hoặc bị từ chối vĩnh viễn.

### 9.1. Trạng thái kết quả đồng bộ

~~~kotlin
sealed interface SyncOutcome {
    object Synced : SyncOutcome
    object RetryLater : SyncOutcome

    data class Rejected(
        val reason: String
    ) : SyncOutcome
}
~~~

Giả sử repository có hàm:

~~~kotlin
interface SyncRepository {
    suspend fun syncPending(): SyncOutcome
}
~~~

Repository quyết định `RetryLater` khi lỗi có khả năng khôi phục (ví dụ mất kết nối hoặc máy chủ tạm thời không sẵn có), và `Rejected` cho lỗi dữ liệu/nghiệp vụ không thể giải quyết chỉ bằng thử lại. `Synced` có thể có nghĩa tất cả bản ghi chờ gửi đã được máy chủ xác nhận; kết quả cụ thể cần được định nghĩa nhất quán trong hợp đồng repository.

### 9.2. Ánh xạ sang kết quả của WorkManager

WorkManager có kiểu kết quả riêng là `ListenableWorker.Result` với ba lựa chọn `success()`, `retry()` và `failure()`:

~~~kotlin
override suspend fun doWork(): Result {
    return when (val outcome = syncRepository.syncPending()) {
        SyncOutcome.Synced -> Result.success()
        SyncOutcome.RetryLater -> Result.retry()
        is SyncOutcome.Rejected -> Result.failure()
    }
}
~~~

Đoạn mã trên là **phần thân của một CoroutineWorker**, trong đó `syncRepository` đã được cung cấp qua cơ chế tạo Worker của ứng dụng. Nó chưa phải một Worker độc lập có thể chạy ngay. `Result` ở đây là kiểu của WorkManager, **khác với `kotlin.Result<T>`**.

Hệ quả từng nhánh:

| `SyncOutcome` | WorkManager | Ý nghĩa |
|---|---|---|
| `Synced` | `Result.success()` | Hoàn tất lần chạy theo hợp đồng đồng bộ |
| `RetryLater` | `Result.retry()` | WorkManager có thể chạy lại theo chính sách backoff và ràng buộc |
| `Rejected` | `Result.failure()` | Đánh dấu lần làm việc thất bại, không tự thử lại bằng nhánh này |

**Không** xóa tiến độ cục bộ chỉ vì `Result.retry()`. Khi xử lý thành công, nên ghi nhận trạng thái đã đồng bộ **sau khi máy chủ xác nhận**, và bảo đảm giao thức đồng bộ có khả năng chống gửi trùng nếu job chạy lại. Nếu dữ liệu bị từ chối vĩnh viễn, cần lưu nguyên nhân để người dùng hoặc hệ thống có thể xử lý; không âm thầm bỏ bài làm.

Room hỗ trợ `Flow` để UI quan sát thay đổi dữ liệu. WorkManager có thể chạy muộn hơn vì pin, mạng hoặc giới hạn hệ thống; do đó trạng thái “đã lưu trên máy” phải được hiển thị riêng với “đã gửi lên máy chủ”. Việc dùng sealed type không tự bảo đảm đồng bộ chính xác: tầng lưu trữ và mạng vẫn cần transaction, tính idempotent, xử lý xung đột và chiến lược retry.

## 10. Thiết kế bất biến và giữ quy tắc nghiệp vụ

Một sealed type loại trừ các nhánh với nhau nhưng vẫn có thể chứa dữ liệu vô nghĩa:

~~~kotlin
data class Content(
    val lessons: List<Lesson>
) : LessonsUiState
~~~

Nếu `Content` được định nghĩa là “đã có bài”, `Content(emptyList())` là một đối tượng trái ý nghĩa. Có thể xử lý tại điểm tạo:

~~~kotlin
fun lessonsStateFrom(items: List<Lesson>): LessonsUiState =
    if (items.isEmpty()) {
        LessonsUiState.Empty
    } else {
        LessonsUiState.Content(items)
    }
~~~

Khi các trạng thái có nhiều quy tắc chuyển đổi, tạo một **reducer** thuần hoặc hàm chuyển trạng thái tập trung:

~~~kotlin
sealed interface LessonsAction {
    object StartLoad : LessonsAction
    data class LoadSucceeded(
        val items: List<Lesson>
    ) : LessonsAction
    data class LoadFailed(
        val failure: LoadFailure
    ) : LessonsAction
}

fun reduce(
    current: LessonsUiState,
    action: LessonsAction
): LessonsUiState =
    when (action) {
        LessonsAction.StartLoad -> LessonsUiState.Loading

        is LessonsAction.LoadSucceeded ->
            lessonsStateFrom(action.items)

        is LessonsAction.LoadFailed ->
            LessonsUiState.Error(action.failure)
    }
~~~

Tham số `current` hiện chưa được dùng vì ví dụ cho phép mọi hành động từ mọi trạng thái. Trong sản phẩm có quy tắc nghiêm ngặt (ví dụ: chỉ được gửi kết quả sau khi lưu), reducer sẽ dùng `current` để kiểm tra chuyển trạng thái hợp lệ. Không đưa reducer vào mọi màn hình chỉ vì có thể: với luồng đơn giản, ánh xạ trực tiếp trong ViewModel dễ đọc hơn.

Để tránh bất biến bị phá vỡ qua nhiều điểm tạo, nên dùng một hàm dựng tập trung hoặc giới hạn khả năng khởi tạo nhánh cụ thể nếu kiến trúc cần điều đó.

## 11. Các lỗi thường gặp

### 11.1. Dùng `else` cho mọi `when`

Viết `else -> ...` khiến mã không cảnh báo khi thêm nhánh mới. Với sealed type được kiểm soát trong dự án, ưu tiên biểu thức `when` xử lý tất cả lựa chọn.

### 11.2. Trộn Loading vào một kiểu *kết quả cuối cùng*

Một thao tác `suspend` trả về đúng một kết quả khi kết thúc. `Loading` thường là **trạng thái trước kết quả** hoặc thông tin tiến trình qua `Flow`. Việc tạo `OperationResult.Loading` không luôn sai, nhưng phải xác định rõ API thực sự trả một giá trị hay phát chuỗi giá trị theo thời gian.

### 11.3. Lồng quá nhiều sealed type

Nếu màn hình chỉ cần hiển thị “đã bật/tắt âm thanh”, dùng Boolean hoặc enum có thể đủ. Sealed hierarchy nhiều tầng khiến API khó học và khó bảo trì nếu không có lợi ích rõ ràng về ràng buộc trạng thái.

### 11.4. Lẫn lộn “không có dữ liệu” và “lỗi”

Trả `Failure` khi truy vấn Room thành công nhưng danh sách rỗng làm UI hiển thị sai. `Empty` hoặc `Success(emptyList())` thường chính xác hơn, tùy hợp đồng.

### 11.5. Nuốt cancellation hoặc mọi lỗi thành `Unknown`

Nếu coroutine bị hủy, phải cho phép hủy lan truyền. Với lỗi mạng, quyền truy cập và mã lỗi máy chủ, phân loại vừa đủ để ứng dụng có thể đưa ra hành động đúng. Không dùng một chuỗi error message để quyết định logic nghiệp vụ.

### 11.6. Nhầm sealed state với bảo đảm toàn vẹn dữ liệu

Sealed state ngăn một số cấu hình sai ngay trong mã. Nó không tự giải quyết race condition, lỗi phát sinh từ API, kết quả trả về trễ, đồng bộ ngoại tuyến, hoặc bất biến sâu của dữ liệu. Cần phối hợp với structured concurrency, transaction Room và kiểm thử nghiệp vụ.

## 12. Bài thực hành: kết quả nộp bài và trạng thái đồng bộ

**Bối cảnh giả định.** Ứng dụng học tập cần nộp câu trả lời của người học. Trước tiên ứng dụng lưu câu trả lời vào Room; sau đó mới gửi lên máy chủ. Có ba kết quả của lần gửi: máy chủ xác nhận thành công, lỗi mạng tạm thời có thể thử lại, hoặc máy chủ từ chối vì câu trả lời không hợp lệ. Màn hình cần hiển thị bản đã lưu dù đang gửi.

**Yêu cầu:**

1. Khai báo một `sealed interface SubmitOutcome` với ba nhánh mang đúng ý nghĩa trên. Nhánh từ chối phải mang lý do đã được chuẩn hóa để UI hiển thị an toàn.
2. Viết biểu thức `when` biến `SubmitOutcome` thành quyết định “hoàn tất”, “thử lại”, “cần người dùng sửa dữ liệu”. Không dùng `else`.
3. Đề xuất `UiState` cho màn hình sao cho danh sách câu trả lời đã lưu có thể cùng tồn tại với trạng thái “đang đồng bộ”.
4. Nêu thời điểm nào dữ liệu trong Room được đánh dấu `synced`, và vì sao không được xóa dữ liệu khi WorkManager trả `retry()`.
5. Xác định hành vi khi coroutine đồng bộ bị hủy; giải thích vì sao không nên đổi nó thành `SubmitOutcome.Retryable` bên trong một hàm bắt lỗi tổng quát.

### Gợi ý tự đối chiếu

Một mô hình có thể là:

~~~kotlin
sealed interface SubmitOutcome {
    object Accepted : SubmitOutcome
    object Retryable : SubmitOutcome

    data class Rejected(
        val validationCode: String
    ) : SubmitOutcome
}

enum class SubmitDecision {
    COMPLETE, RETRY, NEEDS_EDIT
}

fun decide(outcome: SubmitOutcome): SubmitDecision =
    when (outcome) {
        SubmitOutcome.Accepted -> SubmitDecision.COMPLETE
        SubmitOutcome.Retryable -> SubmitDecision.RETRY
        is SubmitOutcome.Rejected -> SubmitDecision.NEEDS_EDIT
    }
~~~

Trong bài làm hoàn chỉnh, `validationCode` nên được giới hạn bằng kiểu/enum đã định nghĩa nếu mã lỗi có tập giá trị cố định. Dữ liệu câu trả lời phải được lưu trước và chỉ đánh dấu đồng bộ khi máy chủ xác nhận; WorkManager thử lại không được làm mất dữ liệu. Với Compose, có thể giữ nhánh `Content(answers, syncState)`, trong đó `syncState` mô tả `Idle / Syncing / Pending / Failed`.

### Câu hỏi mở rộng

Nếu sản phẩm thêm trạng thái “câu trả lời cần người hướng dẫn duyệt”, bạn sẽ bổ sung nhánh nào? Những biểu thức `when` nào nên được trình biên dịch buộc bạn cập nhật? Có nên đưa “đang tải lên” vào `SubmitOutcome` trả về từ hàm `suspend`, hay vào `UiState` theo thời gian? Hãy giải thích theo hợp đồng API.

## 13. Tóm tắt quyết định thiết kế

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Một trong vài trường hợp, mỗi trường hợp có dữ liệu khác nhau | Sealed interface/class | Gắn dữ liệu đúng nhánh và kiểm tra `when` đầy đủ |
| Một trong vài hằng số, không có payload riêng theo nhánh | Enum | Ngắn gọn, dễ so sánh và lưu trữ |
| Thuộc tính đúng/sai độc lập | Boolean | Diễn đạt trực tiếp |
| Kết quả “giá trị hoặc exception” đơn giản | `kotlin.Result<T>` | Tiện ích xử lý kết quả có sẵn |
| Kết quả nghiệp vụ với các trường hợp lỗi cụ thể | Sealed result riêng | Nhánh nghiệp vụ rõ ràng, không phân tích message |
| Màn hình qua các giai đoạn tải dữ liệu | Sealed `UiState` + `StateFlow` | ViewModel phát trạng thái, Compose vẽ theo nhánh |
| Nội dung đang hiển thị đồng thời với đồng bộ nền | Sealed state chính + trạng thái phụ độc lập | Giữ dữ liệu và tránh nổ số lượng nhánh |
| Công việc nền hoàn tất, thử lại hoặc thất bại | Sealed outcome → WorkManager `Result` | Ánh xạ quyết định nghiệp vụ sang cơ chế tác vụ nền |

## 14. Tham khảo

- [Kotlin — Sealed classes and interfaces](https://kotlinlang.org/docs/sealed-classes.html): cú pháp, phạm vi kế thừa và kiểm tra `when`.
- [Kotlin — Control flow: when](https://kotlinlang.org/docs/control-flow.html#when-expressions-and-statements): biểu thức điều kiện và tính đầy đủ.
- [Kotlin — Result](https://kotlinlang.org/api/core/kotlin-stdlib/kotlin/-result/): kiểu kết quả chuẩn của Kotlin.
- [Android — State in ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): quản lý và cung cấp trạng thái cho UI.
- [Android — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): dòng trạng thái bất đồng bộ.
- [Android — Collect flows in Compose](https://developer.android.com/develop/ui/compose/state#collectAsStateWithLifecycle): thu thập dữ liệu có ý thức lifecycle.
- [Android — Room](https://developer.android.com/training/data-storage/room): lưu trữ cục bộ và theo dõi dữ liệu.
- [Android — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền, retry và ràng buộc thực thi.

**Điểm cốt lõi:** hãy dùng sealed type cho những lựa chọn **loại trừ nhau** thực sự. Từng nhánh nên mang đúng dữ liệu cần thiết; `when` nên xử lý hết nhánh; các khía cạnh có thể đồng thời tồn tại phải được mô hình hóa riêng. Kết hợp cách này với StateFlow, ViewModel, Compose, Room và WorkManager giúp luồng Android dễ đọc, dễ kiểm thử và ít trạng thái mâu thuẫn.
