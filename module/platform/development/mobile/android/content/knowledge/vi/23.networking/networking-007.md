# Xử lý phản hồi một phần khi nhiều nguồn tải độc lập

## Mục tiêu học tập

Trong chương **Kết nối mạng** của lộ trình xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, bài này hướng dẫn cách xử lý tình huống một màn hình phải tải **nhiều nguồn dữ liệu độc lập** và chỉ một phần trong số đó trả kết quả thành công. Ứng dụng cần hiển thị ngay nội dung đã có, giải thích nguồn nào chưa sẵn sàng, giữ nội dung cũ khi thích hợp và cho người học **thử lại đúng nguồn bị lỗi**.

Sau bài học, bạn có thể:

1. Phân biệt **thành công một phần ở cấp màn hình** với HTTP `206 Partial Content` và phản hồi API có các trường thiếu.
2. Mô hình hóa **Loading / Ready / Failed / NotRequested** **riêng cho từng nguồn**, không gom ba kết quả thành một `isLoading` hoặc `hasError` toàn màn hình.
3. Giải thích sự khác biệt giữa `coroutineScope`, `supervisorScope` và việc xử lý ngoại lệ trong các coroutine con; biết khi nào một lỗi có thể hủy các công việc khác.
4. Kết hợp Room/Flow, Retrofit và ViewModel để **nội dung cục bộ vẫn hoạt động khi API bên ngoài bị lỗi**.
5. Giữ **dữ liệu cũ** trong lúc làm mới hoặc gặp lỗi có kiểm soát, đồng thời đánh dấu nó là **chưa cập nhật** để không đánh lừa người dùng.
6. Tạo giao diện Compose với trạng thái và nút **Thử tải lại** độc lập cho từng phần; không chặn toàn bộ màn hình vì một mục tùy chọn đang tải.
7. Tránh các lỗi cancellation bị nuốt, response về sai thứ tự, bấm retry trùng, bộ đếm loading bị kẹt và xử lý lỗi HTTP quá chung chung.
8. Viết unit test cho lỗi một nguồn không ảnh hưởng nguồn khác, UI test hiển thị kết quả một phần và kiểm tra kịch bản mất mạng.

**Bối cảnh xuyên suốt:** ứng dụng học Android có màn hình **Tổng quan Sổ tay**. Màn hình này hiển thị ba phần độc lập:

- **Ghi chú gần đây:** lấy từ Room qua `Flow`, vẫn dùng được khi không có mạng.
- **Bài học gợi ý:** lấy từ API HTTP.
- **Thông báo học tập:** lấy từ một API HTTP khác.

Người học mở màn hình khi ghi chú đã có sẵn trên thiết bị, API gợi ý trả lỗi `503` và API thông báo vẫn đang tải. Yêu cầu UX là **đọc được ghi chú ngay**, thấy lỗi rõ ở phần gợi ý và **không phải tải lại tất cả** chỉ để thử riêng phần gợi ý.

---

## 1. Hiểu đúng “phản hồi một phần”

### 1.1. Thành công một phần ở cấp màn hình

Đối với màn hình có ba phần dữ liệu A/B/C, **thành công một phần** là kết quả như sau:

~~~text
TỔNG QUAN SỔ TAY
┌──────────────────────────────────────────────┐
│ Ghi chú gần đây                              │
│ ✓ Ôn Jetpack Compose                         │
│ ✓ Room và dữ liệu ngoại tuyến                │
├──────────────────────────────────────────────┤
│ Bài học gợi ý                                │
│ ! Chưa tải được gợi ý. [Thử tải lại gợi ý]    │
├──────────────────────────────────────────────┤
│ Thông báo học tập                            │
│ … Đang tải thông báo                          │
└──────────────────────────────────────────────┘
~~~

Ở thời điểm này:

- Nguồn Room đã có **dữ liệu hợp lệ**.
- Nguồn gợi ý **thất bại**.
- Nguồn thông báo **đang chờ kết quả**.
- **Màn hình không thất bại hoàn toàn.** Người học vẫn có thể mở ghi chú đang có.

Đây là **partial screen success** do ứng dụng tự tổng hợp từ các nguồn độc lập. Nó không hàm ý server đã trả một HTTP status đặc biệt.

### 1.2. Không nhầm với HTTP 206 Partial Content

`206 Partial Content` là mã HTTP thường gắn với **range request** khi client yêu cầu một phần byte của tài nguyên, ví dụ tải tiếp một đoạn tệp lớn:

~~~http
GET /downloads/video.mp4 HTTP/1.1
Range: bytes=0-1023
~~~

Server đáp ứng có thể trả `206` kèm `Content-Range`. Điều này **khác** với việc API bài học gợi ý bị lỗi còn API thông báo thành công. Một `GET /v1/recommendations` trả `200` có danh sách hợp lệ cũng không đồng nghĩa các API khác đã thành công.

| Khái niệm | Nơi xảy ra | Ví dụ | Cách xử lý |
|---|---|---|---|
| **Thành công một phần của màn hình** | Android tổng hợp nhiều request/Flow độc lập | Notes có, recommendations lỗi, announcements đang tải | Trạng thái từng khối riêng |
| **HTTP `206 Partial Content`** | Một HTTP response cho một range request | Server gửi byte 0–1023 của tệp | Theo protocol range và header |
| **Payload thiếu trường hoặc chưa đủ dữ liệu** | Bên trong một API response | JSON có `items=null` dù contract yêu cầu danh sách | Validate schema, phân loại lỗi dữ liệu |
| **Phân trang** | Nhiều trang từ một nguồn | API trả 20/100 phần tử | Page/load state riêng, không gộp thành lỗi |
| **GraphQL partial data** | Một response GraphQL có thể có `data` và `errors` | Field A thành công, field B lỗi | Giải thích lỗi theo field/path và nullability của schema |

**Bài học tập trung vào trường hợp đầu tiên:** ba luồng dữ liệu độc lập cùng hiển thị trên một màn hình Android.

### 1.3. Dữ liệu độc lập khác dữ liệu phụ thuộc

Các nguồn thật sự **độc lập** khi một nguồn hỏng không làm kết quả của nguồn kia trở nên vô nghĩa.

Ví dụ độc lập:

- Ghi chú đã lưu Room vẫn đọc được nếu API gợi ý hỏng.
- Thông báo có thể hiển thị dù gợi ý chưa tải.
- Thử lại gợi ý không yêu cầu xóa danh sách ghi chú.

Ví dụ **có quan hệ phụ thuộc**:

- API `getLessonDetail(id)` cần `id` trả về từ `searchLessons()` trước đó.
- API thông báo trả về thông tin chỉ có ý nghĩa sau khi xác thực tài khoản.
- Giá khuyến mãi được tính từ một giá cơ sở chưa được tải, không thể hiển thị như một giá cuối cùng khi giá cơ sở lỗi.

Đừng cố chạy song song và hiển thị “kết quả một phần” cho các dữ liệu thực ra cần **một giao dịch nhất quán**. Trong trường hợp phụ thuộc, cần chuỗi request hoặc mô hình lỗi tổng thể phù hợp với nghiệp vụ.

---

## 2. Chốt hợp đồng trải nghiệm trước khi code

### 2.1. Ma trận ba nguồn

Quy ước:

- **N:** ghi chú từ Room.
- **G:** bài học gợi ý từ HTTP.
- **T:** thông báo học tập từ HTTP.

| N | G | T | UI người học nên thấy |
|---|---|---|---|
| Thành công | Thành công | Thành công | Ba phần đều có dữ liệu hoặc trạng thái rỗng hợp lệ |
| Thành công | **Lỗi** | Thành công | Ghi chú + thông báo có thể dùng; riêng gợi ý báo lỗi và nút retry |
| Thành công | **Lỗi** | Đang tải | Ghi chú hiện ngay; lỗi gợi ý; thông báo còn spinner |
| Thành công | Rỗng hợp lệ | Rỗng hợp lệ | Ghi chú và hai lời nhắc “Chưa có …”; **không báo lỗi** |
| **Lỗi** | Thành công | Thành công | Hai phần HTTP vẫn hiển thị; Room có thông báo lỗi riêng |
| Đang tải | Thành công | Thành công | Gợi ý/thông báo không phải chờ Room xong |
| Thành công | Thành công từ cache cũ | Lỗi | Gợi ý cần nhãn **Dữ liệu lần trước**, thông báo có nút retry |
| **Lỗi** | **Lỗi** | **Lỗi** | Có thể hiển thị thông báo tổng thể, nhưng mỗi lỗi và cách xử lý vẫn rõ |

**Quy tắc:** một nguồn chưa tải xong **không được** ép các nguồn khác quay về `Loading`, trừ khi nghiệp vụ có dependency thực sự.

### 2.2. Phân biệt rỗng và lỗi

`emptyList()` có thể có hai nghĩa:

- API trả một danh sách **rỗng hợp lệ**: “Chưa có bài học gợi ý”.
- ViewModel tự dùng `emptyList()` thay cho việc request **thất bại**: người dùng thấy rỗng giả và không biết có lỗi.

Vì vậy không nên viết:

~~~kotlin
val suggestions = try {
    api.getSuggestions()
} catch (error: Exception) {
    emptyList() // Sai: che lỗi và biến lỗi thành dữ liệu rỗng.
}
~~~

Giải pháp là mô hình trạng thái **Ready(emptyList())** riêng với **Failed(error)**.

### 2.3. Phân biệt đang tải lần đầu và đang làm mới

Khi chưa từng có dữ liệu, hiển thị skeleton/progress và câu “Đang tải …” là phù hợp.

Khi màn hình **đã có danh sách gợi ý**, người dùng kéo để làm mới, đừng xóa sạch list trước khi response tới. Một trạng thái `Loading(previous = oldList)` cho phép tiếp tục đọc bản cũ trong khi request mới chạy.

Nếu refresh thất bại, `Failed(previous = oldList)` vẫn có thể cho xem dữ liệu cũ **kèm nhãn chưa cập nhật**. Không hiển thị nó như thể vừa được server xác nhận.

---

## 3. Luồng dữ liệu từ mạng tới từng phần UI

~~~mermaid
flowchart TD
    Room[(Room notes)] --> NotesRepo[NotesRepository.observeRecentNotes]
    NetworkA[API gợi ý] --> RecsRepo[RecommendationsSource]
    NetworkB[API thông báo] --> NoticesRepo[AnnouncementsSource]

    NotesRepo --> VM[DashboardViewModel]
    RecsRepo --> VM
    NoticesRepo --> VM

    VM --> N[LoadSlice Notes]
    VM --> R[LoadSlice Recommendations]
    VM --> A[LoadSlice Announcements]

    N --> Screen[DashboardScreen Compose]
    R --> Screen
    A --> Screen
    Screen --> NotePane[Ghi chú có thể mở]
    Screen --> RecsPane[Gợi ý + retry riêng]
    Screen --> NoticePane[Thông báo + retry riêng]
~~~

Ở kiến trúc này:

1. **Repository/data source** hiểu Room, Retrofit và lỗi kỹ thuật.
2. **ViewModel** quản lý state riêng từng nguồn, biến lỗi thành mã UI phù hợp.
3. **Compose** hiển thị ba khối, mỗi khối có trạng thái của riêng mình.
4. **WorkManager** phụ trách đồng bộ bền vững khi cần, không dùng để thay coroutine ngắn của request gợi ý/thông báo.
5. Chỉ các **sự kiện thực** (mở màn hình, người dùng thử lại, refresh hợp lệ) phát request. Recomposition của Compose không được tự tạo request mới.

### 3.1. Vì sao không để ba API nằm trong Composable?

Sai:

~~~kotlin
@Composable
fun DashboardBad(
    suggestionsSource: RecommendationsSource
) {
    // Sai: suspend/API side effect không đặt trực tiếp như thế
    // trong thân Composable mỗi lần recompose.
    // val suggestions = suggestionsSource.load()
}
~~~

Recomposition có thể xảy ra nhiều lần do text, màn hình xoay, thay đổi state hoặc animation. Nơi điều phối tác vụ là ViewModel/repository; Composable chỉ thu thập `StateFlow` và vẽ UI.

---

## 4. Một mô hình trạng thái có thể dùng lại cho nhiều nguồn

### 4.1. Trạng thái tổng quát

~~~kotlin
enum class DataOrigin {
    LOCAL,
    NETWORK
}

enum class LoadProblem {
    CONNECTION,
    SERVER,
    RATE_LIMIT,
    UNAUTHORIZED,
    FORBIDDEN,
    NOT_FOUND,
    UNEXPECTED
}

sealed interface LoadSlice<out T> {
    data object NotRequested : LoadSlice<Nothing>

    // Có thể chưa có dữ liệu hoặc đang làm mới dữ liệu cũ.
    data class Loading<T>(
        val previous: T? = null
    ) : LoadSlice<T>

    // Dữ liệu hợp lệ, kể cả List rỗng.
    data class Ready<T>(
        val value: T,
        val origin: DataOrigin
    ) : LoadSlice<T>

    // Lỗi của chính nguồn này, có thể giữ bản lần trước.
    data class Failed<T>(
        val problem: LoadProblem,
        val previous: T? = null
    ) : LoadSlice<T>
}
~~~

Sử dụng `sealed interface` giúp `when` bao phủ đầy đủ các nhánh trạng thái. `out T` cho phép `NotRequested` (với `Nothing`) được dùng ở mọi `LoadSlice<T>`.

**Không nhầm `origin = LOCAL` với “dữ liệu đã đồng bộ”.** Trong bài này nó chỉ có nghĩa dữ liệu được đọc từ Room. Ghi chú vẫn có thể đang chờ gửi lên server.

### 4.2. Hàm lấy dữ liệu còn có thể hiển thị

~~~kotlin
fun <T> LoadSlice<T>.visibleValueOrNull(): T? =
    when (this) {
        is LoadSlice.Ready -> value
        is LoadSlice.Loading -> previous
        is LoadSlice.Failed -> previous
        LoadSlice.NotRequested -> null
    }
~~~

Nếu `visibleValueOrNull() == null`, nghĩa là **không có snapshot để hiển thị**. Nếu nó trả `emptyList()`, nghĩa là **có một snapshot hợp lệ nhưng rỗng**; không được coi hai trường hợp như nhau.

### 4.3. Model của ba phần

~~~kotlin
data class NoteRow(
    val id: Long,
    val title: String
)

data class LessonSuggestion(
    val lessonId: Long,
    val title: String
)

data class LearningAnnouncement(
    val id: Long,
    val message: String
)

data class DashboardUiState(
    val notes: LoadSlice<List<NoteRow>> =
        LoadSlice.Loading(),

    val recommendations: LoadSlice<List<LessonSuggestion>> =
        LoadSlice.Loading(),

    val announcements: LoadSlice<List<LearningAnnouncement>> =
        LoadSlice.Loading()
)
~~~

Dùng **một DashboardUiState có ba field độc lập** là một nguồn state tổng hợp; nó **không** đồng nghĩa có một trạng thái loading duy nhất. Có thể thay bằng ba `StateFlow` riêng và `combine` nếu phù hợp, nhưng không được quên giữ các nhánh kết quả độc lập.

### 4.4. Vì sao không dùng ba cờ Boolean toàn màn hình?

Mẫu khó mở rộng:

~~~kotlin
data class BadDashboardState(
    val isLoading: Boolean,
    val hasError: Boolean,
    val items: List<NoteRow>
)
~~~

Ở đây `hasError = true` không biết lỗi ở nguồn nào, còn `isLoading = false` không thể diễn đạt một API đã xong, API khác đang tải. Những tổ hợp như `isLoading=true, hasError=true` cũng mơ hồ: có lỗi cũ đang được retry hay một nguồn hoàn toàn khác lỗi?

Mô hình `LoadSlice` cho phép mỗi phần rõ nghĩa và kiểm thử được.

---

## 5. Retrofit: định nghĩa hai nguồn HTTP độc lập

### 5.1. Interface của tầng UI/data

~~~kotlin
import kotlinx.coroutines.flow.Flow

interface NotesRepository {
    fun observeRecentNotes(): Flow<List<NoteRow>>
}

interface RecommendationsSource {
    suspend fun load(): List<LessonSuggestion>
}

interface AnnouncementsSource {
    suspend fun load(): List<LearningAnnouncement>
}
~~~

`NotesRepository` lấy dữ liệu từ Room/DAO với Flow; hai source còn lại gọi API. Dù ở chung màn hình, chúng **không gọi phụ thuộc nhau**.

### 5.2. Hợp đồng HTTP minh họa

~~~http
GET /v1/learning/recommendations HTTP/1.1
Accept: application/json
~~~

Response:

~~~json
{
  "items": [
    {"lessonId": 101, "title": "State trong Jetpack Compose"},
    {"lessonId": 102, "title": "Luồng dữ liệu với Room"}
  ]
}
~~~

Một endpoint độc lập khác:

~~~http
GET /v1/learning/announcements HTTP/1.1
Accept: application/json
~~~

Response:

~~~json
{
  "items": [
    {"id": 501, "message": "Đã có bài thực hành mới."}
  ]
}
~~~

**Quy ước contract:** nếu HTTP `200` có `items: []`, đó là kết quả **Ready(emptyList())**. Nếu response `200` nhưng không có trường `items` bắt buộc hoặc body không đúng schema, đó là **lỗi protocol/dữ liệu**, không được tự đổi thành danh sách rỗng mà không có chủ đích.

### 5.3. Retrofit DTO và API

~~~kotlin
import retrofit2.Response
import retrofit2.http.GET

data class LessonSuggestionDto(
    val lessonId: Long,
    val title: String
)

data class LearningAnnouncementDto(
    val id: Long,
    val message: String
)

data class SuggestionsEnvelope(
    val items: List<LessonSuggestionDto>?
)

data class AnnouncementsEnvelope(
    val items: List<LearningAnnouncementDto>?
)

interface LearningHttpApi {
    @GET("v1/learning/recommendations")
    suspend fun getSuggestions(): Response<SuggestionsEnvelope>

    @GET("v1/learning/announcements")
    suspend fun getAnnouncements(): Response<AnnouncementsEnvelope>
}
~~~

Khai báo `items` nullable trong DTO **để phát hiện JSON không đủ dữ liệu**, không phải để “null thì coi như trống”. Cần cấu hình Retrofit converter (Moshi, Gson hoặc Kotlin Serialization) phù hợp với dự án.

### 5.4. Adapter data source kiểm tra response riêng

~~~kotlin
import retrofit2.HttpException

class HttpRecommendationsSource(
    private val api: LearningHttpApi
) : RecommendationsSource {

    override suspend fun load(): List<LessonSuggestion> {
        val response = api.getSuggestions()
        if (!response.isSuccessful) {
            throw HttpException(response)
        }

        val rows = requireNotNull(response.body()?.items) {
            "Recommendations response missing items"
        }

        return rows.map { dto ->
            LessonSuggestion(
                lessonId = dto.lessonId,
                title = dto.title
            )
        }
    }
}

class HttpAnnouncementsSource(
    private val api: LearningHttpApi
) : AnnouncementsSource {

    override suspend fun load(): List<LearningAnnouncement> {
        val response = api.getAnnouncements()
        if (!response.isSuccessful) {
            throw HttpException(response)
        }

        val rows = requireNotNull(response.body()?.items) {
            "Announcements response missing items"
        }

        return rows.map { dto ->
            LearningAnnouncement(
                id = dto.id,
                message = dto.message
            )
        }
    }
}
~~~

`requireNotNull` tạo lỗi rõ ở data layer khi response trái contract. UI không cần hiển thị nguyên văn exception; nó ánh xạ thành mã `UNEXPECTED`, hiển thị thông điệp dễ hiểu, đồng thời hệ thống log/monitoring có thể ghi sự cố an toàn.

**Lưu ý:** hai request có thể dùng chung một `Retrofit`/`OkHttpClient` và cơ chế auth, nhưng **kết quả của chúng độc lập**. Nếu cùng lỗi `401`, ứng dụng có thể cần kích hoạt luồng đăng nhập lại ở cấp app; điều đó không buộc bỏ những ghi chú Room có thể đọc ngoại tuyến.

---

## 6. Phân loại lỗi đúng trước khi hiển thị

Một lỗi mạng không đồng nghĩa thiết bị chắc chắn “đang ngoại tuyến”. `IOException` có thể do DNS, timeout, lỗi TLS, kết nối bị cắt hoặc các vấn đề transport khác.

### 6.1. Ánh xạ lỗi kỹ thuật sang mã UI

~~~kotlin
import java.io.IOException
import retrofit2.HttpException

fun classifyLoadProblem(error: Throwable): LoadProblem =
    when (error) {
        is HttpException -> when (error.code()) {
            401 -> LoadProblem.UNAUTHORIZED
            403 -> LoadProblem.FORBIDDEN
            404 -> LoadProblem.NOT_FOUND
            429 -> LoadProblem.RATE_LIMIT
            in 500..599 -> LoadProblem.SERVER
            else -> LoadProblem.UNEXPECTED
        }

        is IOException -> LoadProblem.CONNECTION
        else -> LoadProblem.UNEXPECTED
    }
~~~

Tuy API có thể quy định `404` đồng nghĩa “không có gợi ý”, mặc định **không** đổi mọi HTTP 404 thành `Ready(emptyList())`. Hợp đồng phải nói rõ khi 404 tương đương tập kết quả rỗng; thông thường với endpoint collection, `200` + `items: []` rõ ràng hơn.

### 6.2. Chính sách lỗi theo loại

| Mã lỗi | Thông điệp người dùng | Có nên thử lại ngay? |
|---|---|---|
| `CONNECTION` | “Không kết nối được để tải nội dung mới.” | Có thể, khi người dùng muốn |
| `SERVER` | “Máy chủ chưa phản hồi bình thường.” | Có, nhưng có backoff và giới hạn |
| `RATE_LIMIT` | “Đang có quá nhiều yêu cầu. Hãy thử lại sau.” | Không spam; tôn trọng `Retry-After` nếu API có |
| `UNAUTHORIZED` | “Phiên đăng nhập cần được xác thực lại.” | Chuyển luồng đăng nhập, không lặp vô hạn |
| `FORBIDDEN` | “Bạn không có quyền xem nội dung này.” | Không tự retry bằng cùng quyền |
| `NOT_FOUND` | “Nguồn nội dung không còn khả dụng.” | Kiểm tra URL/hợp đồng, không retry mù |
| `UNEXPECTED` | “Nội dung trả về chưa hợp lệ hoặc có lỗi khác.” | Cho thử lại thận trọng, ghi nhận lỗi |

**Không hiển thị** `error.message` chứa URL nội bộ, token hoặc chi tiết stack trace cho người học. Thông điệp ở UI cần cụ thể về phần bị ảnh hưởng và hành động tiếp theo.

---

## 7. Coroutine: một request lỗi không nên hủy các nguồn còn lại

### 7.1. Mẫu dễ sai: chờ cả ba rồi mới cập nhật UI

~~~kotlin
// Minh họa mẫu không phù hợp cho ba nguồn độc lập.
suspend fun loadBothBad(
    recommendations: RecommendationsSource,
    announcements: AnnouncementsSource
): Pair<List<LessonSuggestion>, List<LearningAnnouncement>> =
    kotlinx.coroutines.coroutineScope {
        val first = async { recommendations.load() }
        val second = async { announcements.load() }

        // Nếu một async ném ngoại lệ trong coroutineScope thông thường,
        // scope có thể hủy công việc con còn lại.
        first.await() to second.await()
    }
~~~

Bên cạnh lỗi hủy sibling, cách trả về một `Pair` **chỉ sau khi cả hai hoàn tất** làm người học chờ thông báo dù API gợi ý đã trả kết quả. Nếu muốn **hiện nội dung ngay khi từng nguồn về**, cần phát state của từng nguồn độc lập.

### 7.2. Mẫu song song với kết quả độc lập

Có những use case cần lấy hai kết quả cùng lúc rồi tổng hợp. Khi đó `supervisorScope` có thể cho phép mỗi nhánh trả `Result` độc lập **nếu** bạn chủ động bắt lỗi tại từng nhánh.

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.async
import kotlinx.coroutines.supervisorScope

suspend fun <T> requestAsResult(
    block: suspend () -> T
): Result<T> = try {
    Result.success(block())
} catch (cancelled: CancellationException) {
    throw cancelled
} catch (error: Exception) {
    Result.failure(error)
}

suspend fun loadRemoteSectionsTogether(
    recommendations: RecommendationsSource,
    announcements: AnnouncementsSource
): Pair<
    Result<List<LessonSuggestion>>,
    Result<List<LearningAnnouncement>>
> = supervisorScope {
    val recJob = async {
        requestAsResult { recommendations.load() }
    }
    val annJob = async {
        requestAsResult { announcements.load() }
    }

    recJob.await() to annJob.await()
}
~~~

Ở đây:

- `supervisorScope` cô lập lỗi của child phù hợp với trường hợp độc lập.
- `requestAsResult` chuyển **lỗi thông thường** thành kết quả `Result.failure`, giúp một nhánh không làm mất nhánh kia.
- `CancellationException` **được ném tiếp**. Khi người dùng rời màn hình và coroutine cha bị hủy, các request con phải được hủy theo structured concurrency.
- Hàm vẫn trả `Pair` **sau khi cả hai đã hoàn tất**. Nó hữu ích cho tác vụ tổng hợp, nhưng **không phải** mẫu tốt nhất để hiển thị từng phần ngay khi có kết quả.

**Cẩn trọng:** `supervisorScope` không có nghĩa “mọi ngoại lệ đều bị bỏ qua”. Nếu bạn gọi `await()` và để exception của `Deferred` thoát ra, chính scope chứa biểu thức đó vẫn có thể thất bại. Hãy nêu rõ **ai bắt lỗi, ở đâu**, thay vì chỉ thêm từ khóa `supervisorScope` và tin mọi thứ ổn.

### 7.3. Vì sao không dùng runCatching() vô điều kiện?

`runCatching { ... }` bắt `Throwable`; khi bao quanh mã suspend, nó cũng có thể bắt `CancellationException` nếu không kiểm tra. Điều này phá hành vi hủy tự nhiên và gây hiện lỗi giả khi màn hình đang đóng.

Với coroutine, dùng `try/catch` như `requestAsResult`, ném tiếp `CancellationException` rồi chỉ ánh xạ các `Exception` thực sự cần xử lý.

### 7.4. Lựa chọn tốt cho màn hình: mỗi nguồn cập nhật state riêng

Một ViewModel có thể chạy các công việc khác nhau trong `viewModelScope`:

~~~text
viewModelScope
  ├─ Job A: observe Room notes Flow → notesSlice
  ├─ Job B: fetch suggestions    → recommendationsSlice
  └─ Job C: fetch announcements  → announcementsSlice
~~~

Khi B lỗi, B ghi `Failed` **của B**, không đụng `notesSlice` hoặc `announcementsSlice`. Phần kế tiếp triển khai mô hình này.

---

## 8. ViewModel hoàn chỉnh: ba nguồn, ba nhánh độc lập

### 8.1. ViewModel và state tổng hợp

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class DashboardViewModel(
    private val notesRepository: NotesRepository,
    private val recommendationsSource: RecommendationsSource,
    private val announcementsSource: AnnouncementsSource
) : ViewModel() {

    private val _uiState = MutableStateFlow(DashboardUiState())
    val uiState: StateFlow<DashboardUiState> =
        _uiState.asStateFlow()

    private var notesJob: Job? = null
    private var recommendationsJob: Job? = null
    private var announcementsJob: Job? = null

    init {
        observeNotes()
        retryRecommendations()
        retryAnnouncements()
    }

    fun observeNotes() {
        // Nếu phải khởi động lại Flow do lỗi, hủy collector cũ.
        notesJob?.cancel()

        notesJob = viewModelScope.launch {
            val retained = _uiState.value.notes.visibleValueOrNull()

            _uiState.update { current ->
                current.copy(
                    notes = LoadSlice.Loading(previous = retained)
                )
            }

            notesRepository.observeRecentNotes()
                .catch { error ->
                    if (error is CancellationException) throw error

                    _uiState.update { current ->
                        current.copy(
                            notes = LoadSlice.Failed(
                                problem = classifyLoadProblem(error),
                                previous = current.notes.visibleValueOrNull()
                            )
                        )
                    }
                }
                .collect { rows ->
                    _uiState.update { current ->
                        current.copy(
                            notes = LoadSlice.Ready(
                                value = rows,
                                origin = DataOrigin.LOCAL
                            )
                        )
                    }
                }
        }
    }

    fun retryRecommendations() {
        // Một nguồn đang tải rồi thì không khởi tạo lần thứ hai.
        if (recommendationsJob?.isActive == true) return

        recommendationsJob = viewModelScope.launch {
            val retained =
                _uiState.value.recommendations.visibleValueOrNull()

            _uiState.update { current ->
                current.copy(
                    recommendations = LoadSlice.Loading(retained)
                )
            }

            try {
                val suggestions = recommendationsSource.load()
                _uiState.update { current ->
                    current.copy(
                        recommendations = LoadSlice.Ready(
                            value = suggestions,
                            origin = DataOrigin.NETWORK
                        )
                    )
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _uiState.update { current ->
                    current.copy(
                        recommendations = LoadSlice.Failed(
                            problem = classifyLoadProblem(error),
                            previous = current.recommendations
                                .visibleValueOrNull()
                        )
                    )
                }
            }
        }
    }

    fun retryAnnouncements() {
        if (announcementsJob?.isActive == true) return

        announcementsJob = viewModelScope.launch {
            val retained =
                _uiState.value.announcements.visibleValueOrNull()

            _uiState.update { current ->
                current.copy(
                    announcements = LoadSlice.Loading(retained)
                )
            }

            try {
                val announcements = announcementsSource.load()
                _uiState.update { current ->
                    current.copy(
                        announcements = LoadSlice.Ready(
                            value = announcements,
                            origin = DataOrigin.NETWORK
                        )
                    )
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _uiState.update { current ->
                    current.copy(
                        announcements = LoadSlice.Failed(
                            problem = classifyLoadProblem(error),
                            previous = current.announcements
                                .visibleValueOrNull()
                        )
                    )
                }
            }
        }
    }

    fun refreshAll() {
        // Đây là yêu cầu refresh có chủ đích, không phải recomposition.
        observeNotes()
        retryRecommendations()
        retryAnnouncements()
    }
}
~~~

**Điểm thiết kế cần đọc kỹ:**

1. Mỗi nguồn chỉ cập nhật **field của mình** bằng `_uiState.update { current.copy(...) }`. Cách cập nhật này tránh việc một coroutine đọc state cũ rồi ghi đè toàn bộ kết quả mới từ coroutine khác.
2. `MutableStateFlow.update` áp dụng biến đổi nguyên tử theo API Flow; nhiều coroutine có thể cập nhật các field mà không vô tình xóa trạng thái nguồn khác.
3. `notesJob` quản lý Flow Room, có thể sống lâu để nhận thay đổi local. `recommendationsJob` và `announcementsJob` là những công việc HTTP ngắn.
4. `catch` trên Flow Room ánh xạ lỗi upstream nhưng **không tự động retry**. Sau khi Flow kết thúc vì lỗi, người dùng có thể gọi `observeNotes()` để đăng ký lại.
5. Hai request HTTP khởi chạy độc lập; mỗi `try/catch` của một request chỉ đặt `Failed` cho nguồn đó.
6. Các coroutine thuộc `viewModelScope` nên bị hủy khi ViewModel bị clear. `CancellationException` không bị biến thành trạng thái lỗi giả.
7. `retryRecommendations()` không gọi `retryAnnouncements()`. Người dùng chọn retry gợi ý sẽ **không xóa hoặc làm tải lại** thông báo.
8. `refreshAll()` vẫn gọi cả ba **khi người dùng chủ động yêu cầu**, nhưng nếu một HTTP job đang chạy thì ví dụ bỏ qua lần gọi trùng của nguồn đó. Sản phẩm cần chọn rõ giữa bỏ qua, hủy rồi tải mới hoặc đưa vào hàng đợi.

### 8.2. Một điểm giới hạn của ví dụ ViewModel

Trong đoạn mã trên, nếu repository Flow Room kết thúc **bình thường** mà không phát dữ liệu, `notes` có thể ở `Loading` lâu hơn mong đợi. Repository dùng Room thường phát giá trị từ query, nhưng hợp đồng tổng quát cần giải quyết trường hợp hoàn thành mà không có emission nếu điều đó có thể xảy ra.

Tương tự, request HTTP bị hủy do navigation không tạo `Failed` — đây là hành vi đúng của cancellation, nhưng khi một màn hình giữ cùng ViewModel và cần chủ động hủy rồi bắt đầu lại, nên có hành động/chu trình state rõ ràng để tránh giữ nhãn Loading cũ mãi.

### 8.3. Nếu màn hình cần cache lâu hơn vòng đời ViewModel

Ví dụ hiện tại giữ `previous` trong RAM của ViewModel. Sau khi hệ thống hủy tiến trình hoặc người học đóng app, dữ liệu gợi ý/thông báo trước đó **không tự còn**.

Nếu sản phẩm yêu cầu **offline-first cho cả gợi ý**, lưu cache có tuổi/thời điểm vào Room; repository nên phát dữ liệu cache và sau đó làm mới qua network. Dữ liệu gợi ý lấy từ HTTP lần trước chỉ được ghi “Dữ liệu lần trước” khi cache thật còn và chưa xác nhận được độ mới.

Đừng nhầm `StateFlow`/`SavedStateHandle` với cơ chế cache bền vững thay cho Room.

---

## 9. Compose: vẽ từng khối không chặn màn hình

### 9.1. Cấu trúc Route và Screen

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun DashboardRoute(
    viewModel: DashboardViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    DashboardScreen(
        state = state,
        onRetryNotes = viewModel::observeNotes,
        onRetryRecommendations = viewModel::retryRecommendations,
        onRetryAnnouncements = viewModel::retryAnnouncements
    )
}
~~~

`collectAsStateWithLifecycle()` thu thập có xét lifecycle; ViewModel vẫn giữ state, không cần phát request trong thân Composable. UI có thể recompose khi **bất cứ** field nào thay đổi, nhưng request chỉ chạy từ `init` hoặc callback.

### 9.2. Hàm đọc thông điệp lỗi

~~~kotlin
fun readableProblem(problem: LoadProblem): String =
    when (problem) {
        LoadProblem.CONNECTION ->
            "Không kết nối được để tải nội dung mới."

        LoadProblem.SERVER ->
            "Máy chủ tạm thời gặp sự cố."

        LoadProblem.RATE_LIMIT ->
            "Có quá nhiều yêu cầu. Hãy thử lại sau."

        LoadProblem.UNAUTHORIZED ->
            "Bạn cần đăng nhập lại để xem phần này."

        LoadProblem.FORBIDDEN ->
            "Bạn chưa có quyền xem phần này."

        LoadProblem.NOT_FOUND ->
            "Nguồn nội dung không còn khả dụng."

        LoadProblem.UNEXPECTED ->
            "Nội dung chưa tải được do lỗi khác."
    }
~~~

Đây là phiên bản tối giản dùng chuỗi tiếng Việt trực tiếp. Trong app thực, chuyển những câu UI sang `strings.xml` và chọn thông điệp theo resources/locale để hỗ trợ bản địa hóa.

### 9.3. Component chung cho một phần dữ liệu

~~~kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun <T> SourceSection(
    title: String,
    tag: String,
    state: LoadSlice<T>,
    emptyMessage: String,
    isEmpty: (T) -> Boolean,
    onRetry: () -> Unit,
    content: @Composable (T) -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .testTag("section-$tag"),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Text(
            text = title,
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() }
        )

        when (state) {
            LoadSlice.NotRequested -> {
                Text("Chưa yêu cầu tải nội dung này.")
            }

            is LoadSlice.Loading -> {
                Text(
                    text = "Đang tải $title…",
                    modifier = Modifier.semantics {
                        liveRegion = LiveRegionMode.Polite
                    }
                )

                val previous = state.previous
                if (previous == null) {
                    CircularProgressIndicator()
                } else {
                    Text("Đang cập nhật. Đây là dữ liệu lần trước.")
                    if (isEmpty(previous)) {
                        Text(emptyMessage)
                    } else {
                        content(previous)
                    }
                }
            }

            is LoadSlice.Ready -> {
                if (state.origin == DataOrigin.LOCAL) {
                    Text("Nội dung đang có trên thiết bị.")
                }

                if (isEmpty(state.value)) {
                    Text(emptyMessage)
                } else {
                    content(state.value)
                }
            }

            is LoadSlice.Failed -> {
                Text(
                    text = readableProblem(state.problem),
                    color = MaterialTheme.colorScheme.error,
                    modifier = Modifier
                        .testTag("error-$tag")
                        .semantics {
                            liveRegion = LiveRegionMode.Polite
                        }
                )

                val requiresAccountAction =
                    state.problem == LoadProblem.UNAUTHORIZED ||
                    state.problem == LoadProblem.FORBIDDEN

                if (!requiresAccountAction) {
                    TextButton(
                        onClick = onRetry,
                        modifier = Modifier.testTag("retry-$tag")
                    ) {
                        Text("Thử tải lại $title")
                    }
                }

                state.previous?.let { previous ->
                    Text("Nội dung lần trước — chưa cập nhật.")
                    if (isEmpty(previous)) {
                        Text(emptyMessage)
                    } else {
                        content(previous)
                    }
                }
            }
        }
    }
}
~~~

**Giải thích UX và accessibility:**

- Phần `Ready` **không** bao gồm một spinner chỉ vì phần khác còn `Loading`.
- `Ready(emptyList())` hiển thị thông điệp rỗng, không hiển thị lỗi giả.
- `Failed(previous)` hiển thị lỗi **và** nội dung cũ có nhãn độ mới, tránh làm mất công việc đang đọc.
- Nút retry có tên nguồn cụ thể: **“Thử tải lại Bài học gợi ý”** khác **“Thử tải lại Thông báo học tập”**.
- `LiveRegionMode.Polite` chỉ gắn vào **dòng trạng thái**, không gắn vào cả danh sách dài khiến TalkBack phải đọc lại mọi item khi nguồn thay đổi.
- Với lỗi xác thực/quyền, ví dụ không hiển thị retry mù. Sản phẩm có thể thêm nút “Đăng nhập lại” hoặc đường xin quyền tương ứng.
- `MaterialTheme.colorScheme.error` là dấu hiệu hỗ trợ, **không phải dấu hiệu duy nhất**; văn bản mô tả lỗi vẫn rõ ngay cả khi người dùng không phân biệt màu.

### 9.4. Vẽ ba phần cụ thể

~~~kotlin
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

@Composable
fun DashboardScreen(
    state: DashboardUiState,
    onRetryNotes: () -> Unit,
    onRetryRecommendations: () -> Unit,
    onRetryAnnouncements: () -> Unit
) {
    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .testTag("dashboard-list"),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(20.dp)
    ) {
        item(key = "notes") {
            SourceSection(
                title = "Ghi chú gần đây",
                tag = "notes",
                state = state.notes,
                emptyMessage = "Chưa có ghi chú trên thiết bị.",
                isEmpty = { it.isEmpty() },
                onRetry = onRetryNotes
            ) { rows ->
                Column {
                    rows.take(5).forEach { row ->
                        Text("${row.id} — ${row.title}")
                    }
                }
            }
        }

        item(key = "recommendations") {
            HorizontalDivider()
            SourceSection(
                title = "Bài học gợi ý",
                tag = "recommendations",
                state = state.recommendations,
                emptyMessage = "Chưa có bài học gợi ý.",
                isEmpty = { it.isEmpty() },
                onRetry = onRetryRecommendations
            ) { rows ->
                Column {
                    rows.take(5).forEach { lesson ->
                        Text(lesson.title)
                    }
                }
            }
        }

        item(key = "announcements") {
            HorizontalDivider()
            SourceSection(
                title = "Thông báo học tập",
                tag = "announcements",
                state = state.announcements,
                emptyMessage = "Chưa có thông báo học tập.",
                isEmpty = { it.isEmpty() },
                onRetry = onRetryAnnouncements
            ) { rows ->
                Column {
                    rows.take(5).forEach { announcement ->
                        Text(announcement.message)
                    }
                }
            }
        }
    }
}
~~~

**Đây là giao diện học tập.** Một màn hình sản phẩm thường dùng `Card`, hàng có thể nhấn, icon, mục tiêu tối thiểu 48dp cho vùng chạm và điều hướng sang chi tiết; bài này cố ý giữ đơn giản để thấy cơ chế partial success.

`LazyColumn` có ba `item` theo khối; bên trong mỗi khối hiển thị nhiều nhất năm dòng `Text`, nên không có một danh sách lớn lồng bên trong không giới hạn. Với hàng trăm dữ liệu ở từng nguồn, cần thiết kế `LazyColumn` phẳng hoặc component riêng với constraints phù hợp, không cuộn dọc vô hạn trong một LazyColumn.

### 9.5. Một quy tắc giao diện quan trọng

Không dùng một `if (state.anyLoading) { FullScreenSpinner() }` đặt ở ngoài toàn bộ Dashboard. Làm như vậy có thể khiến người học không đọc được ghi chú Room chỉ vì API thông báo đang chờ 15 giây.

Nếu cần thông điệp tổng quan, dùng một dòng nhỏ như “Một số nội dung chưa tải được”, **nhưng không thay thế** lỗi có nhãn nguồn cụ thể.

---

## 10. Giữ dữ liệu cũ khi làm mới: stale-while-revalidate có điều kiện

### 10.1. Trạng thái đi qua từng mốc

Một nguồn gợi ý có thể đi theo trình tự:

~~~mermaid
stateDiagram-v2
    [*] --> LoadingEmpty: Mở màn hình
    LoadingEmpty --> Ready: API thành công
    LoadingEmpty --> FailedEmpty: API lỗi
    Ready --> RefreshingOld: Người dùng làm mới
    RefreshingOld --> Ready: API có dữ liệu mới
    RefreshingOld --> FailedWithOld: API lỗi
    FailedEmpty --> LoadingEmpty: Thử lại
    FailedWithOld --> RefreshingOld: Thử lại
~~~

Trong model của bài:

- `LoadingEmpty` tương ứng `LoadSlice.Loading(previous = null)`.
- `RefreshingOld` tương ứng `LoadSlice.Loading(previous = oldData)`.
- `Ready` tương ứng `LoadSlice.Ready(value, origin)`.
- `FailedEmpty` tương ứng `LoadSlice.Failed(problem, previous = null)`.
- `FailedWithOld` tương ứng `LoadSlice.Failed(problem, previous = oldData)`.

Không cần định nghĩa một enum khác chỉ để vẽ sơ đồ.

### 10.2. Kịch bản Refresh thất bại

~~~text
T0: API gợi ý trả 2 bài       -> Ready(2 bài)
T1: Người dùng kéo Refresh    -> Loading(previous=2 bài)
T2: API trả HTTP 503          -> Failed(SERVER, previous=2 bài)
T3: UI vẫn hiển thị 2 bài, kèm "Dữ liệu lần trước — chưa cập nhật"
T4: Người dùng nhấn retry     -> Loading(previous=2 bài)
T5: API trả 3 bài             -> Ready(3 bài mới)
~~~

Không đột ngột xóa hai gợi ý đang đọc khi bắt đầu refresh. Tuy nhiên, nếu dữ liệu có tính thời hạn hoặc an toàn cao (ví dụ quyền truy cập đã bị thu hồi, thông báo khẩn cấp có hiệu lực), không nhất thiết cho dùng bản cache như dữ liệu hiện hành. Chính sách stale phải dựa vào **loại dữ liệu**.

### 10.3. Dữ liệu rỗng cũ vẫn là dữ liệu

Nếu lần trước server trả `items=[]`, `Loading(previous=emptyList())` có nghĩa **đã có kết quả rỗng hợp lệ từ trước**, không phải chưa từng có response. Hãy giữ tính khác biệt giữa `previous=null` và `previous=emptyList()` khi dựng UI.

### 10.4. Ghi lại độ mới khi sản phẩm yêu cầu

Model trong bài chỉ giữ giá trị cũ; app thực nên có metadata:

~~~kotlin
data class CachedPayload<T>(
    val data: T,
    val fetchedAtEpochMillis: Long,
    val source: DataOrigin
)
~~~

Dựa vào timestamp đáng tin và thời hạn được hợp đồng định nghĩa, UI có thể ghi “Cập nhật lần cuối …”. Không tự hiển thị “Vừa cập nhật” khi chỉ đang lấy data từ cache Room hoặc khi request mới đã thất bại.

---

## 11. Retry đúng nguồn, không biến nút thử lại thành bão request

### 11.1. Quy tắc hành động

Trong màn hình ví dụ:

- Nhấn **Thử tải lại Bài học gợi ý** → chỉ gọi `retryRecommendations()`.
- Nhấn **Thử tải lại Thông báo học tập** → chỉ gọi `retryAnnouncements()`.
- Nhấn **Thử tải lại Ghi chú gần đây** → đăng ký lại Flow local nếu nó đã lỗi.
- Pull-to-refresh toàn màn hình → có thể gọi `refreshAll()` theo chính sách, nhưng vẫn giữ ba trạng thái độc lập trong quá trình thực thi.

### 11.2. Retry kỹ thuật và retry người dùng

Không phải mọi lỗi được tự retry giống nhau:

| Lỗi | Chiến lược |
|---|---|
| Timeout, DNS/network tạm thời | Retry có giới hạn; có thể chờ kết nối hoặc để user thử |
| HTTP `503` | Backoff và giới hạn số lần, tránh dồn request |
| HTTP `429` | Tôn trọng `Retry-After` nếu hợp đồng có; không spam |
| HTTP `401` | Xác thực lại/token refresh hợp lệ; không lặp vô hạn |
| HTTP `403` | Đường xin quyền hoặc giải thích; retry cùng quyền thường vô ích |
| Payload thiếu field | Báo lỗi protocol, theo dõi backend; không âm thầm hiện rỗng |
| Room Flow lỗi | Hiển thị lỗi local; kiểm tra DB/repository, cho đăng ký lại có kiểm soát |

**Cẩn trọng:** WorkManager có backoff và constraint cho **công việc bền vững** như đồng bộ dữ liệu offline. Không đưa mọi request hiển thị gợi ý vào WorkManager nếu nó chỉ cần chạy khi người dùng mở màn hình; dùng coroutine gắn với ViewModel và cache/repository phù hợp.

### 11.3. Khi nhiều nút retry được nhấn nhanh

Trong ViewModel mẫu, mỗi nguồn có một `Job`:

~~~kotlin
if (recommendationsJob?.isActive == true) return
~~~

Điều đó tránh khởi tạo đồng thời nhiều request gợi ý do nhấn liên tục. Với UX khác, bạn có thể chọn **cancel-and-restart** thay vì bỏ qua, nhưng phải làm nhất quán và không cho một response từ request cũ ghi đè kết quả mới.

Không chỉ disable nút trong Compose rồi tin tuyệt đối không bao giờ có request trùng: callback có thể được kích hoạt từ test, notification hoặc logic khác. Tầng ViewModel/repository vẫn nên bảo vệ tính nhất quán.

---

## 12. Phản hồi về sai thứ tự và thay đổi tham số tìm kiếm

### 12.1. Một rủi ro khác với “một nguồn thất bại”

Giả sử phần gợi ý phụ thuộc vào ID khóa học đang chọn:

~~~text
T0: Chọn khóa A, gửi request recommendations(A)
T1: Chọn khóa B, gửi request recommendations(B)
T2: Response B về trước -> UI hiển thị gợi ý B
T3: Response A về sau  -> nếu không kiểm tra, UI bị ghi đè thành gợi ý A
~~~

Đây là lỗi **stale response / out-of-order completion**, có thể xảy ra dù cả hai HTTP request đều thành công.

### 12.2. Mẫu hủy request cũ và kiểm tra generation

Một ViewModel có lọc theo khóa học có thể dùng:

~~~kotlin
private var suggestionsGeneration = 0L
private var suggestionsQueryJob: Job? = null

fun loadSuggestionsForCourse(courseId: Long) {
    val myGeneration = ++suggestionsGeneration

    suggestionsQueryJob?.cancel()
    suggestionsQueryJob = viewModelScope.launch {
        _uiState.update { current ->
            current.copy(
                recommendations = LoadSlice.Loading()
            )
        }

        try {
            val rows = recommendationsSource.loadForCourse(courseId)

            if (myGeneration != suggestionsGeneration) {
                return@launch
            }

            _uiState.update { current ->
                current.copy(
                    recommendations = LoadSlice.Ready(
                        value = rows,
                        origin = DataOrigin.NETWORK
                    )
                )
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            if (myGeneration != suggestionsGeneration) {
                return@launch
            }

            _uiState.update { current ->
                current.copy(
                    recommendations = LoadSlice.Failed(
                        problem = classifyLoadProblem(error)
                    )
                )
            }
        }
    }
}
~~~

**Đây là biến thể khi API có tham số khóa học**, không phải method của interface `RecommendationsSource` ở phần 5. Muốn dùng trong dự án thật, mở rộng interface với `suspend fun loadForCourse(courseId: Long)` hoặc một repository chuyên biệt.

Hai lớp bảo vệ:

1. `cancel()` yêu cầu hủy công việc cũ.
2. `generation` bảo vệ khi một callback/nguồn dữ liệu không hợp tác hoàn toàn với cancellation hoặc khi response đến trễ.

**Không lưu cache nguồn A như cache đang xem của nguồn B.** Nếu `previous` chứa gợi ý khóa A nhưng người dùng chuyển sang khóa B, phải clear hoặc key cache theo `courseId`; không được hiển thị gợi ý A dưới tiêu đề B như dữ liệu B cũ.

### 12.3. Flow cho truy vấn thay đổi liên tục

Khi input là search query hoặc ID khóa học dạng Flow, có thể dùng `flatMapLatest`/`mapLatest` ở tầng phù hợp để hủy phép tải trước khi tham số mới đến. Tuy nhiên, vẫn cần xử lý lỗi và trạng thái rỗng/đang tải theo **mỗi truy vấn**, không dùng một Boolean global.

---

## 13. Khi nhiều nguồn có kết quả từng phần bên trong một API

Dù bài này tập trung vào nhiều nguồn độc lập, cần biết một API đơn lẻ cũng có thể có dữ liệu chưa hoàn chỉnh.

### 13.1. HTTP 200 với một số field null

Giả sử response:

~~~json
{
  "profile": {"id": 7, "displayName": "Người học"},
  "recommendedLessons": null,
  "notifications": []
}
~~~

Có ba trường hợp khác nhau:

- `notifications: []`: **rỗng hợp lệ** nếu contract cho phép.
- `recommendedLessons: null`: có thể là “không tải được” hoặc “không có dữ liệu”, **phải đọc hợp đồng API**; không tự đoán.
- `profile` có dữ liệu: vẫn có thể dùng nếu không phụ thuộc vào hai trường trên.

Nếu API cung cấp `errors` theo từng field (ví dụ GraphQL), client cần ánh xạ lỗi theo path/field và nullability. Không coi mọi response `200` là toàn bộ field đã thành công nếu schema nói khác.

### 13.2. Một endpoint tổng hợp so với ba endpoint độc lập

| Thiết kế | Ưu điểm | Nhược điểm cần xử lý |
|---|---|---|
| Ba endpoint độc lập | Tải/cập nhật/retry từng phần, lỗi cô lập dễ | Nhiều request, cần quản lý auth và đồng bộ state |
| Một endpoint trả ba nguồn | Ít round-trip, server phối hợp được | Server cần contract partial/error theo field; client không được hiểu `200` là tất cả thành công |
| Aggregation ở repository/domain | Có thể xây API UI state rõ ràng | Tránh biến aggregation thành “all or nothing” nếu nghiệp vụ không yêu cầu |

Đừng dùng HTTP `207 Multi-Status` như một mã “thành công từng phần” chung cho mọi REST API nếu không có contract rõ; `207` có nguồn gốc ngữ nghĩa trong WebDAV. Đối với màn hình của bài, UI state theo nguồn là đủ để biểu diễn kết quả một phần mà không cần một HTTP status đặc biệt.

### 13.3. API phân trang cũng có “một phần”

Nếu recommendations là danh sách phân trang, tải được trang đầu nhưng trang sau lỗi thì:

- Giữ các item của trang đầu.
- Hiển thị lỗi **ở phần load-more**, không nhất thiết thay toàn bộ gợi ý bằng lỗi toàn màn hình.
- Nút retry gọi tải lại đúng trang/token thất bại.
- Không xóa item đã tải thành công.
- Cân nhắc Paging 3 với `LoadState`/`CombinedLoadStates` thay vì tự tạo toàn bộ cơ chế paging.

Đây là **mức phân đoạn bên trong một nguồn**, khác với ba nguồn gốc N/G/T trên Dashboard.

---

## 14. Một bảng tổng hợp trạng thái có ý nghĩa, không thay chi tiết

Đôi khi màn hình cần thông báo tổng thể. Có thể tính từ ba `LoadSlice` để biết có ít nhất một nguồn lỗi:

~~~kotlin
fun DashboardUiState.hasAnyFailure(): Boolean =
    notes is LoadSlice.Failed ||
    recommendations is LoadSlice.Failed ||
    announcements is LoadSlice.Failed

fun DashboardUiState.hasAnyUsableData(): Boolean =
    notes.visibleValueOrNull() != null ||
    recommendations.visibleValueOrNull() != null ||
    announcements.visibleValueOrNull() != null
~~~

Nếu có dữ liệu từ một nguồn và một nguồn lỗi, dòng tổng quan có thể viết **“Một số nội dung chưa cập nhật”**. Nhưng nó không thay thế dòng **“Không tải được Bài học gợi ý”** ở đúng phần lỗi và nút retry tương ứng.

### 14.1. Không nhầm có data với có item

`Ready(emptyList())` là **một kết quả dùng được** theo nghĩa không lỗi và có thể nói “Chưa có dữ liệu”; hàm `hasAnyUsableData()` vẫn trả true. Nếu UX cần biết có ít nhất một **item thực**, phải tính riêng từ kích thước list và nói rõ điều kiện.

### 14.2. Nguồn bắt buộc và nguồn tùy chọn

Một ứng dụng có thể cần **thông tin đăng nhập/quyền** trước khi mở bất cứ dữ liệu riêng tư nào. Nếu phần bắt buộc đó lỗi, có thể có **global error/auth gate** và không hiển thị các khu vực chứa dữ liệu nhạy cảm.

Trong ví dụ:

- Room notes có dữ liệu cục bộ đã được phép hiển thị cho user hiện tại.
- Recommendations và announcements được coi là **phần bổ sung**.
- Một lỗi recommendations không được khóa toàn bộ màn hình.

Đánh giá “độc lập” phải dựa vào **nghiệp vụ và bảo mật**, không chỉ vì có ba phương thức trong code.

---

## 15. Kiểm thử coroutine: một nguồn lỗi, nguồn còn lại vẫn thành công

### 15.1. Test hàm supervisorScope

Dùng `kotlinx-coroutines-test` và JUnit để kiểm tra helper `loadRemoteSectionsTogether` hoặc `requestAsResult`. Test gốc đơn giản:

~~~kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class IndependentLoadTest {
    @Test
    fun oneFailure_doesNotRemoveOtherResult() = runTest {
        val failedSource = object : RecommendationsSource {
            override suspend fun load(): List<LessonSuggestion> {
                error("Recommendations API unavailable")
            }
        }

        val successfulSource = object : AnnouncementsSource {
            override suspend fun load(): List<LearningAnnouncement> {
                return listOf(
                    LearningAnnouncement(
                        id = 501L,
                        message = "Đã có bài thực hành mới."
                    )
                )
            }
        }

        val (recommendations, announcements) =
            loadRemoteSectionsTogether(
                recommendations = failedSource,
                announcements = successfulSource
            )

        assertTrue(recommendations.isFailure)
        assertTrue(announcements.isSuccess)
        assertEquals(
            1,
            announcements.getOrThrow().size
        )
    }
}
~~~

Test này chứng minh hai kết quả **được giữ riêng** trong helper. Nó chưa chứng minh UI hiển thị kết quả của nguồn nhanh **trước khi** nguồn chậm hoàn tất, bởi helper trả về `Pair` sau cả hai; hành vi phát riêng được kiểm tra ở ViewModel/Compose.

### 15.2. Test cancellation không trở thành Failure

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.test.runTest
import org.junit.Assert.fail

@Test
fun cancellationMustPropagate() = runTest {
    try {
        requestAsResult<List<String>> {
            throw CancellationException("Route closed")
        }
        fail("CancellationException must be rethrown")
    } catch (expected: CancellationException) {
        // PASS: requestAsResult không chuyển cancellation thành Result.failure.
    }
}
~~~

Có thể đặt method này trong cùng `IndependentLoadTest`. Một test thực tế hơn sử dụng `Job.cancel()` để chắc chắn request không tiếp tục cập nhật UI sau khi ViewModel/route kết thúc.

### 15.3. Test ViewModel có fake theo thời điểm

Với ViewModel của phần 8, nên dùng fake:

- `FakeNotesRepository` phát `MutableStateFlow<List<NoteRow>>`.
- `FakeRecommendationsSource` có thể suspend chờ một `CompletableDeferred` để test lỗi hoặc thành công đến muộn.
- `FakeAnnouncementsSource` trả list ngay hoặc chờ độc lập.
- `MainDispatcherRule` với `StandardTestDispatcher`/`runTest` để kiểm soát thời gian và vòng đời coroutine.

Các kiểm tra quan trọng:

1. **Ngay sau Room emission:** `notes` là `Ready`, dù recommendations chưa trả.
2. **Recommendations ném lỗi:** `recommendations` trở thành `Failed`; `notes` và `announcements` không bị reset.
3. **Announcements thành công sau khi recs lỗi:** announcements vẫn thành `Ready`.
4. **Chỉ retry recs:** số lần gọi announcements **không tăng**, Room không bị xóa.
5. **Refresh recs lỗi sau lần thành công:** `Failed(previous=oldSuggestions)` giữ được dữ liệu cũ.
6. **Hai lần retry recs liên tiếp trong lúc job active:** không phát hai request trùng.
7. **Đóng ViewModel/hủy coroutine:** không biến cancellation thành lỗi UI.
8. **Đổi khóa học từ A sang B:** response A đến muộn không thay kết quả B.

### 15.4. Không dùng Thread.sleep để “chờ request”

Trong coroutine test, ưu tiên `runCurrent()`, `advanceUntilIdle()` hoặc hoàn tất fake deferred có kiểm soát. Trên UI instrumentation test, dùng IdlingResource/cơ chế đồng bộ ổn định của test runner. `Thread.sleep(500)` làm test chậm và dễ flaky khi thiết bị tải nặng.

---

## 16. Compose UI Test: màn hình vẫn hữu dụng khi chỉ một phần thành công

### 16.1. Test case một nguồn lỗi nhưng hai nguồn vẫn có nội dung

~~~kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performScrollToNode
import org.junit.Rule
import org.junit.Test

class DashboardPartialSuccessTest {

    @get:Rule
    val rule = createComposeRule()

    @Test
    fun recommendationFailure_keepsOtherSections() {
        val state = DashboardUiState(
            notes = LoadSlice.Ready(
                value = listOf(
                    NoteRow(42L, "Ôn Jetpack Compose")
                ),
                origin = DataOrigin.LOCAL
            ),
            recommendations = LoadSlice.Failed(
                problem = LoadProblem.SERVER
            ),
            announcements = LoadSlice.Ready(
                value = listOf(
                    LearningAnnouncement(
                        501L,
                        "Đã có bài thực hành mới."
                    )
                ),
                origin = DataOrigin.NETWORK
            )
        )

        rule.setContent {
            MaterialTheme {
                DashboardScreen(
                    state = state,
                    onRetryNotes = {},
                    onRetryRecommendations = {},
                    onRetryAnnouncements = {}
                )
            }
        }

        rule.onNodeWithText(
            "42 — Ôn Jetpack Compose"
        ).assertExists()

        rule.onNodeWithText(
            "Máy chủ tạm thời gặp sự cố."
        ).assertExists()

        rule.onNodeWithTag(
            "retry-recommendations"
        ).assertExists()

        rule.onNodeWithTag(
            "retry-announcements"
        ).assertDoesNotExist()

        // LazyColumn chỉ compose phần đang hiển thị; cuộn tới
        // phần announcements trước khi xác minh text của nó.
        rule.onNodeWithTag("dashboard-list").performScrollToNode(
            hasText("Đã có bài thực hành mới.")
        )

        rule.onNodeWithText(
            "Đã có bài thực hành mới."
        ).assertExists()
    }
}
~~~

Test xác nhận phần notes và announcements **vẫn được render** khi recommendations lỗi. Nó không chứng minh kết nối mạng thật, vì data đã được đưa trực tiếp vào UI.

### 16.2. Test nút retry chỉ tác động đúng nguồn

Thêm test trong cùng lớp:

~~~kotlin
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals

@Test
fun retryRecommendations_usesOnlyItsCallback() {
    var retryNotes = 0
    var retryRecommendations = 0
    var retryAnnouncements = 0

    rule.setContent {
        MaterialTheme {
            DashboardScreen(
                state = DashboardUiState(
                    notes = LoadSlice.Ready(
                        listOf(NoteRow(42L, "Ôn Compose")),
                        DataOrigin.LOCAL
                    ),
                    recommendations = LoadSlice.Failed(
                        LoadProblem.CONNECTION
                    ),
                    announcements = LoadSlice.Ready(
                        emptyList<LearningAnnouncement>(),
                        DataOrigin.NETWORK
                    )
                ),
                onRetryNotes = { retryNotes++ },
                onRetryRecommendations = {
                    retryRecommendations++
                },
                onRetryAnnouncements = {
                    retryAnnouncements++
                }
            )
        }
    }

    rule.onNodeWithTag("retry-recommendations").performClick()
    rule.runOnIdle {
        assertEquals(0, retryNotes)
        assertEquals(1, retryRecommendations)
        assertEquals(0, retryAnnouncements)
    }
}
~~~

Trong ViewModel thật, callback có nhiệm vụ khởi chạy request; Compose test ở trên chỉ xác nhận **đúng callback** được gọi.

### 16.3. Test rỗng hợp lệ không biến thành lỗi

~~~kotlin
@Test
fun readyEmptySuggestions_showsEmptyNotError() {
    rule.setContent {
        MaterialTheme {
            DashboardScreen(
                state = DashboardUiState(
                    notes = LoadSlice.Ready(
                        emptyList<NoteRow>(),
                        DataOrigin.LOCAL
                    ),
                    recommendations = LoadSlice.Ready(
                        emptyList<LessonSuggestion>(),
                        DataOrigin.NETWORK
                    ),
                    announcements = LoadSlice.Loading()
                ),
                onRetryNotes = {},
                onRetryRecommendations = {},
                onRetryAnnouncements = {}
            )
        }
    }

    rule.onNodeWithText(
        "Chưa có bài học gợi ý."
    ).assertExists()

    rule.onNodeWithTag(
        "error-recommendations"
    ).assertDoesNotExist()
}
~~~

Test này đặc biệt hữu ích vì nhầm `emptyList` với lỗi là một trong những nguyên nhân khiến “partial response” không được truyền đạt chính xác.

### 16.4. Kiểm tra riêng semantics và TalkBack

- Dùng Compose UI Test để assert text lỗi, tag retry và `LiveRegionMode.Polite` ở dòng trạng thái nếu cần.
- Chạy TalkBack trên thiết bị để xác định thông báo có dễ hiểu, không lặp lại cả danh sách khi một phần đổi.
- Tăng font scale/giảm chiều rộng cửa sổ; nút retry không bị che, text có thể xuống dòng.
- Một UI test thành công **không thay thế** kiểm tra vòng đời ViewModel, Retrofit và Room.

---

## 17. Kiểm thử thủ công và tình huống mạng thực tế

### 17.1. Chuẩn bị môi trường kiểm thử

Dùng dữ liệu giả lập, không cần tài khoản cá nhân:

- Room có ghi chú `42` “Ôn Compose” và `43` “Ôn Room”.
- API gợi ý có thể trả `200`, `503`, `401` hoặc timeout có kiểm soát.
- API thông báo trả `200` ngay hoặc phản hồi chậm.
- Có khả năng bật/tắt mạng trên thiết bị/emulator.
- App có trạng thái Loading/Ready/Failed riêng và log request theo nguồn (không ghi token/PII).

### 17.2. Ca NET-01 — Gợi ý lỗi, ghi chú và thông báo vẫn thành công

1. Mở màn hình, Room phát hai ghi chú.
2. API gợi ý trả `503`.
3. API thông báo trả một thông báo hợp lệ.
4. **Mong đợi:** ghi chú và thông báo hiển thị; gợi ý báo lỗi server và có retry; không có full-screen loading/error chặn thao tác mở ghi chú.

### 17.3. Ca NET-02 — Một nguồn còn chậm

1. Room phát danh sách ngay.
2. API gợi ý trả hai bài sau khoảng trễ ngắn.
3. API thông báo cố ý chậm.
4. **Mong đợi:** notes và suggestions được hiển thị mà không chờ announcements; spinner chỉ thuộc announcements.
5. Sau khi announcements trả về, riêng khối đó chuyển sang Ready.

### 17.4. Ca NET-03 — Mất mạng hoàn toàn

1. Đưa thiết bị offline.
2. Mở Dashboard.
3. Room vẫn phát notes, hai API ngoài có thể thất bại do kết nối.
4. **Mong đợi:** notes vẫn đọc được; mỗi HTTP section báo lỗi riêng.
5. Khi có mạng, nhấn retry từng phần; không xóa ghi chú local.

Không suy luận “mất mạng” chỉ từ một `IOException`; nếu app có cơ chế xác định kết nối, vẫn cần phân biệt kết nối tồn tại với việc server có thể truy cập.

### 17.5. Ca NET-04 — Kết quả rỗng thực sự

1. API trả HTTP `200` với `items=[]`.
2. **Mong đợi:** “Chưa có bài học gợi ý”, không hiện “Máy chủ lỗi”, không tự retry liên tục.
3. So sánh trường hợp API trả `200` nhưng thiếu `items` (vi phạm contract) → thông điệp lỗi protocol, không được giả làm Ready(empty).

### 17.6. Ca NET-05 — Retry đúng nguồn

1. Gợi ý lỗi, thông báo đang Ready.
2. Nhấn retry gợi ý ba lần thật nhanh.
3. **Mong đợi:** request gợi ý không bị nhân ba trong cùng thời điểm; request thông báo không tăng.
4. Nếu retry thành công, gợi ý thành Ready và thông báo giữ nguyên.

### 17.7. Ca NET-06 — Refresh thất bại khi đang có dữ liệu cũ

1. Tải gợi ý thành công, ghi nhận hai bài.
2. Chặn API và yêu cầu refresh.
3. **Mong đợi:** hai bài vẫn đọc được với nhãn “Đang cập nhật” rồi “Dữ liệu lần trước — chưa cập nhật”.
4. Sau retry thành công, nhãn stale biến mất và hiển thị snapshot mới.

### 17.8. Ca NET-07 — Đổi tham số trong lúc request đang chạy

1. Chọn khóa học A, bắt đầu tải gợi ý.
2. Chuyển sang khóa học B trước khi A trả về.
3. B trả thành công rồi A mới trả.
4. **Mong đợi:** vẫn hiển thị gợi ý B; không dùng cache/gợi ý A dưới tiêu đề B.

### 17.9. Ca NET-08 — Activity recreation và lifecycle

1. Một API đang tải, một nguồn đã Ready.
2. Xoay hoặc thay kích thước cửa sổ.
3. Kiểm tra `DashboardViewModel` giữ state khi scope phù hợp qua configuration change và UI mới tiếp tục hiển thị dữ liệu đã có.
4. Nếu destination bị pop và ViewModel bị clear, các coroutine phải bị hủy; request không được tạo UI update cho màn hình đã đóng.

ViewModel không đảm bảo cache tồn tại sau mọi lần process death. Nếu sản phẩm cần dữ liệu HTTP lâu dài, dùng Room/cache repository.

### 17.10. Ca NET-09 — Xác thực lỗi ở hai API

1. Notes có dữ liệu offline được phép đọc.
2. Hai API trả `401`.
3. **Mong đợi:** app hiển thị nhu cầu đăng nhập lại hoặc luồng xác thực phù hợp, không spam retry bằng token hết hạn.
4. Sau đăng nhập thành công, chỉ gọi lại request cần thiết và đảm bảo account-scoped data không lẫn tài khoản.

### 17.11. Ca NET-10 — UI khả năng tiếp cận

1. Bật TalkBack.
2. Truy cập lần lượt tiêu đề các phần, nội dung có sẵn và nút thử lại.
3. Gây lỗi API gợi ý trong lúc đang đọc ghi chú.
4. **Mong đợi:** TalkBack không bị buộc đọc lại toàn bộ Dashboard; có thể khám phá lỗi và nút retry đúng phần.
5. Tăng font scale, kiểm tra các nhãn dài không tràn hoặc mất vùng chạm.

---

## 18. Ma trận kiểm thử nghiệm thu

| Mã | Nguồn Room | API gợi ý | API thông báo | Kỳ vọng |
|---|---|---|---|---|
| P-01 | Ready 2 | Ready 2 | Ready 1 | Ba khối usable |
| P-02 | Ready 2 | Failed 503 | Ready 1 | Lỗi cục bộ gợi ý; ghi chú/thông báo vẫn hiện |
| P-03 | Ready 2 | Failed 503 | Loading | Ghi chú hiện; retry gợi ý; thông báo spinner |
| P-04 | Loading | Ready 2 | Ready 1 | Không chặn kết quả HTTP |
| P-05 | Ready empty | Ready empty | Ready empty | Ba trạng thái rỗng hợp lệ, không báo lỗi |
| P-06 | Failed local | Ready 2 | Ready 1 | Không xóa hai kết quả HTTP |
| P-07 | Ready 2 | Loading(previous 2) | Ready 1 | Có nhãn dữ liệu trước khi làm mới |
| P-08 | Ready 2 | Failed(previous 2) | Ready 1 | Giữ hai gợi ý cũ với cảnh báo stale |
| P-09 | Ready 2 | Failed 401 | Ready 1 | Thông báo xác thực, không retry mù |
| P-10 | Ready 2 | Failed 429 | Ready 1 | Không spam; chờ Retry-After theo contract |
| P-11 | Ready 2 | HTTP 200 nhưng JSON sai | Ready 1 | Lỗi protocol gợi ý, không Ready(empty) |
| P-12 | Ready 2 | Ready 2 | Delayed | Gợi ý và notes hiện trước thông báo |
| P-13 | Ready 2 | Retry success | Ready 1 | Retry gợi ý không reload thông báo |
| P-14 | Ready 2 | Cancelled do thoát route | Ready 1 | Không biến cancellation thành lỗi giả |
| P-15 | Ready 2 | Request A rồi B, A về muộn | Ready 1 | Chỉ kết quả B được phép áp dụng |
| P-16 | Ready 2 | Ready 2 với cache persisted | Failed | Thông báo lỗi nhưng cache gợi ý không bị xóa |

Một test framework chỉ chạy trên JVM có thể xác minh state/cancellation. Muốn xác nhận Retrofit mapping/HTTP status thì dùng fake HTTP server như **MockWebServer**. Muốn xác nhận Compose hiển thị và thao tác retry thì dùng instrumentation UI test. Mỗi tầng bảo vệ một loại lỗi riêng.

---

## 19. Các sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Một cờ `isLoading` cho cả ba API | Một phần còn chậm thì toàn màn hình không usable | Loading riêng cho từng nguồn |
| Một lỗi HTTP làm hiển thị full-screen error | Người học mất cả ghi chú Room hợp lệ | Lỗi tại section, không che kết quả khác |
| Catch exception rồi trả `emptyList()` | Lỗi biến thành “không có dữ liệu” | `Failed(error)` khác `Ready(empty)` |
| `coroutineScope` + `async` không bắt lỗi từng child | Một request lỗi có thể hủy sibling | Independent jobs với catch riêng, hoặc supervisorScope + Result |
| Dùng `runCatching` không xét cancellation | Hủy route thành thông báo lỗi giả | Ném tiếp `CancellationException` |
| Chờ `awaitAll` tất cả mới set UI | Nguồn nhanh không được hiển thị sớm | Phát state từng nguồn ngay khi kết quả tới |
| Retry một phần nhưng gọi `refreshAll` | Request thừa, xóa/nhảy dữ liệu phần khác | Callback retry theo source |
| Ghi `_uiState.value = old.copy(...)` từ state cũ | Coroutine B ghi đè cập nhật mới của A | `MutableStateFlow.update { current.copy(...) }` |
| Xóa list khi bắt đầu refresh | Nháy màn hình, mất vị trí đọc | Giữ `previous` và nhãn stale |
| Hiển thị cache cũ như dữ liệu mới | Người dùng tin thông tin hết hạn | Đánh dấu “Dữ liệu lần trước” |
| Dựa `IOException` để tuyên bố chắc chắn offline | Chẩn đoán sai timeout/DNS/TLS | Dùng nhãn “Không kết nối được” |
| Lỗi `401` được retry mãi | Vòng lặp request, pin yếu | Auth flow/refresh token có giới hạn |
| API trả `items=null` bị coi là `[]` | Che lỗi contract | Validate required fields |
| Request khóa A về muộn ghi đè khóa B | Nội dung không đúng ngữ cảnh | Cancel + generation/key |
| Tạo request trong thân Composable | Recomposition phát nhiều request | ViewModel/repository và event |
| Mỗi khối có live region trên toàn bộ danh sách | TalkBack bị đọc trùng hàng loạt | Chỉ thông báo các mốc trạng thái |
| Dùng WorkManager cho mọi GET khi mở màn hình | Overhead và semantics không đúng | Coroutine ViewModel cho request ngắn |
| Dữ liệu local và tài khoản thay đổi nhưng cache chưa phân tách | Có thể lẫn dữ liệu tài khoản | Cache key/account scope, clear/revalidate |
| Chỉ kiểm tra giao diện lỗi cuối cùng | Không chứng minh kết quả đến sớm có thể hiển thị | Test timeline với nguồn nhanh/chậm |

---

## 20. Bài thực hành: tổng quan sổ tay có ba kết quả độc lập

### 20.1. Dữ kiện ban đầu

Người học mở màn hình lúc `T0`. Ba nguồn:

| Nguồn | Kết quả | Thời điểm |
|---|---|---|
| Room notes | ID `42` “Ôn Compose”, ID `43` “Ôn Room” | `T0 + 100 ms` |
| API recommendations | HTTP `503 Service Unavailable` | `T0 + 500 ms` |
| API announcements | Một thông báo “Đã có bài thực hành mới” | `T0 + 1.500 ms` |

Sau đó:

- `T0 + 3.000 ms`: người học nhấn **Thử tải lại Bài học gợi ý**.
- API gợi ý lần hai trả hai bài `101`, `102` ở `T0 + 3.700 ms`.
- Thông báo không có thay đổi.
- `T0 + 5.000 ms`: người học nhấn **Làm mới gợi ý** lần nữa; API `503`, nhưng dữ liệu gợi ý lần trước **vẫn còn trong RAM ViewModel**.

### 20.2. Đề bài

1. Ở `T0 + 200 ms`, phần nào được hiển thị và phần nào còn Loading?
2. Ở `T0 + 700 ms`, phần gợi ý phải hiện gì? Có được che mất ghi chú Room không?
3. Ở `T0 + 1.600 ms`, nêu state của cả ba phần.
4. Sau khi nhấn retry ở `T0 + 3.000 ms`, có được bắt buộc tải lại announcements không?
5. Ở `T0 + 3.800 ms`, gợi ý ở state nào, có mấy item?
6. Khi refresh ở `T0 + 5.000 ms` trả `503`, UI có được xóa hai gợi ý cũ không? Nhãn nên ghi gì?
7. Nếu server lần đầu trả `200` với `items=[]` thay vì `503`, state phải khác như thế nào?
8. Vì sao `runCatching` bọc coroutine request mà không xử lý cancellation có thể gây lỗi?
9. Nếu người dùng chuyển từ khóa học A sang B giữa hai request, cần làm gì để response A đến muộn không ghi đè B?
10. Thiết kế ba test: partial success, retry đúng source và refresh thất bại vẫn giữ dữ liệu trước.

### 20.3. Lời giải theo dòng thời gian

| Mốc | Notes | Recommendations | Announcements | Giao diện |
|---|---|---|---|---|
| `T0` | Loading | Loading | Loading | Ba section báo đang tải |
| `T0 + 200ms` | Ready(2) | Loading | Loading | Hai ghi chú hiện; gợi ý/thông báo đang tải |
| `T0 + 700ms` | Ready(2) | Failed(SERVER) | Loading | Gợi ý báo lỗi riêng + retry; ghi chú không bị che |
| `T0 + 1.600ms` | Ready(2) | Failed(SERVER) | Ready(1) | Ghi chú và thông báo hiện; gợi ý lỗi |
| `T0 + 3.000ms` | Ready(2) | Loading | Ready(1) | Chỉ gợi ý đang thử lại |
| `T0 + 3.800ms` | Ready(2) | Ready(2) | Ready(1) | Cả ba usable |
| Sau refresh gợi ý lần ba lỗi | Ready(2) | Failed(SERVER, previous=2) | Ready(1) | Gợi ý cũ còn, có nhãn chưa cập nhật |

Các mốc thời gian là **dữ kiện giả định của bài tập**, không phải bảo đảm thời gian thực của mạng Android.

### 20.4. Đáp án cho câu hỏi hành vi

- `T0 + 700ms`: ghi chú vẫn có thể mở, recommendations có text lỗi + nút retry. Toàn màn hình không được bị khóa bởi HTTP `503` của một nguồn tùy chọn.
- Nhấn retry recommendations **chỉ** khởi động lại request gợi ý; announcements vẫn giữ state/data cũ.
- `T0 + 3.800ms`: gợi ý `Ready` với đúng 2 item và đã có response mới.
- Khi refresh tiếp theo thất bại, `Failed(previous=oldSuggestions)` cho xem hai item cũ, kèm chữ **“Dữ liệu lần trước — chưa cập nhật”**.
- Nếu response lần đầu là `200` với `items=[]`, kết quả là `Ready(emptyList())` và UI ghi “Chưa có bài học gợi ý”, **không** có lỗi server.
- Cancellation phải được ném tiếp để job dừng đúng với vòng đời. Một `Result.failure(CancellationException)` thường là biểu diễn sai việc user rời màn hình.
- Khi khóa A → B, hủy request A và/hoặc dùng generation/key check. Cache gợi ý A không phải previous của B nếu không được phân tách.

### 20.5. Bài tập mở rộng: thêm nguồn thứ tư

Thêm nguồn “Tiến độ đồng bộ ghi chú” lấy từ WorkManager/Room:

- Đã lưu trên máy, đang chờ mạng.
- Đang đồng bộ.
- Đồng bộ hoàn tất.
- Đồng bộ gặp lỗi.

Hãy quyết định:

1. Có nên chặn phần gợi ý khi WorkManager lỗi? **Không**, nếu chúng độc lập về nghiệp vụ.
2. `WorkInfo.State.ENQUEUED` có chứng minh không có mạng không? **Không**, nó có thể chờ backoff hoặc constraint khác.
3. Có được báo “Đã đồng bộ” chỉ vì đã enqueue work? **Không**, cần ACK máy chủ đúng dữ liệu.
4. Nếu đồng bộ thất bại, ghi chú Room có bị xóa không? **Không**, dữ liệu local đã lưu vẫn có thể đọc được.
5. Một nguồn trạng thái nền có nên dùng cùng `LoadSlice` với HTTP? **Có thể**, nhưng thường cần model domain chuyên biệt vì WorkManager có trạng thái `ENQUEUED`/`RUNNING`/`FAILED` khác “đang tải dữ liệu”. Tái sử dụng abstraction chỉ khi không làm sai ý nghĩa.

---

## 21. Checklist hoàn thành và tiêu chí nghiệm thu

- [ ] Nhận diện đúng nguồn nào độc lập và nguồn nào cần dữ liệu/ủy quyền từ nguồn khác.
- [ ] Không đồng nhất “màn hình có kết quả một phần” với HTTP `206 Partial Content`.
- [ ] Có `Loading`/`Ready`/`Failed` riêng cho từng phần dữ liệu.
- [ ] Phân biệt `Ready(emptyList())` với `Failed` hoặc `Loading(previous=null)`.
- [ ] Một request lỗi không hủy/đặt lại state hợp lệ của request khác.
- [ ] Dữ liệu Room vẫn có thể dùng khi API gợi ý/thông báo mất mạng.
- [ ] Kết quả nguồn nhanh được hiển thị ngay, không phải chờ nguồn chậm.
- [ ] Dùng coroutine có xử lý lỗi riêng và bảo toàn `CancellationException`.
- [ ] Không dựa vào `supervisorScope` mà bỏ quên vị trí bắt ngoại lệ.
- [ ] Mỗi section có tên, thông báo lỗi rõ, trạng thái rỗng hợp lệ và retry riêng.
- [ ] Không hiển thị spinner/error toàn màn hình chỉ vì một nguồn tùy chọn chưa sẵn sàng.
- [ ] Có chính sách cache/stale rõ, không biến dữ liệu cũ thành dữ liệu vừa được xác nhận.
- [ ] `MutableStateFlow.update` dùng để tránh ghi đè field mới từ coroutine khác.
- [ ] Retry ngắn có giới hạn, 429/503 có backoff phù hợp, lỗi auth có hướng xử lý riêng.
- [ ] Đổi tham số truy vấn hủy/loại response cũ và key cache theo nguồn/ngữ cảnh.
- [ ] API payload được validate; field bắt buộc null không tự thành list rỗng.
- [ ] WorkManager chỉ giữ vai trò background/persistent task phù hợp, không dùng thay một GET ngắn của màn hình.
- [ ] UI truyền đạt trạng thái bằng chữ và semantics hợp lý; TalkBack không bị spam.
- [ ] Có test partial success, source-specific retry, empty-success, cancellation và out-of-order responses.
- [ ] Đã thử mất mạng, HTTP lỗi, API chậm, Activity recreation và dữ liệu cache cũ trên emulator/thiết bị.

**Kết luận:** xử lý phản hồi một phần không phải chọn giữa **“cả màn hình thành công”** và **“cả màn hình thất bại”**. Khi các nguồn tải thực sự độc lập, ứng dụng nên giữ một **trạng thái riêng cho mỗi nguồn**, phát kết quả ngay khi có, giữ dữ liệu local/cache theo hợp đồng và cho retry đúng phần lỗi. Kết hợp Room, Retrofit, ViewModel, coroutine có xử lý lỗi đúng và Jetpack Compose sẽ giúp người học tiếp tục sử dụng Sổ tay ngay cả khi một dịch vụ mạng đang chậm hoặc gián đoạn.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Android app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer)
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — State holders and UI state](https://developer.android.com/topic/architecture/ui-layer/stateholders)
- [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — Kotlin coroutines on Android](https://developer.android.com/kotlin/coroutines)
- [Android Developers — Kotlin Flow on Android](https://developer.android.com/kotlin/flow)
- [Android Developers — Collect Flow with lifecycle](https://developer.android.com/topic/libraries/architecture/coroutines#lifecycle-aware)
- [Android Developers — State in Jetpack Compose](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Testing Compose](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Kotlin — Exception handling in coroutines](https://kotlinlang.org/docs/exception-handling.html)
- [Kotlin — SharedFlow and StateFlow](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-state-flow/)
- [Kotlin — supervisorScope](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/supervisor-scope.html)
- [Retrofit — Declarations of HTTP API](https://square.github.io/retrofit/)
- [IETF RFC 9110 — HTTP 206 Partial Content](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.7)
- [Android Developers — Paging 3](https://developer.android.com/topic/libraries/architecture/paging/v3-overview)
