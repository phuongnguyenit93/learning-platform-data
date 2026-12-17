# Truyền mã tài khoản và mã ghi chú thay vì đối tượng dữ liệu lớn

Khi người học chạm vào một ghi chú trong ứng dụng Android, màn danh sách cần mở màn chi tiết hoặc màn chỉnh sửa. Một cách làm có vẻ tiện là truyền toàn bộ đối tượng `Note` — gồm tiêu đề, nội dung, tệp đính kèm, trạng thái đồng bộ và dữ liệu chủ sở hữu — qua navigation argument. Nhưng cách này tạo nhiều rủi ro: đối tượng có thể rất lớn, bản sao trên route nhanh chóng cũ so với Room, khôi phục sau khi tiến trình bị hủy trở nên khó hơn và URL deep link không thể mang một đối tượng bộ nhớ bất kỳ.

**Cách thiết kế nên ưu tiên là truyền những khóa nhỏ, ổn định**, chẳng hạn `accountId` và `noteId`, rồi để màn đích dùng repository truy xuất dữ liệu theo đúng quyền truy cập. Nếu nội dung ghi chú thay đổi trong Room hoặc được WorkManager đồng bộ từ máy chủ, màn đích sẽ quan sát nguồn dữ liệu hiện tại thay vì sống với một bản sao do màn trước truyền sang.

Bài học thuộc chương **Điều hướng** trong lộ trình **phát triển ứng dụng Android bằng Kotlin và Jetpack Compose**. Chúng ta sẽ thiết kế navigation graph, ViewModel, UI state, truy vấn Room theo khóa, xử lý offline và deep link, đồng thời kiểm thử việc chuyển tài khoản và khôi phục màn hình. Trọng tâm không phải “truyền được bao nhiêu dữ liệu”, mà là **truyền đủ thông tin để màn đích tìm đúng dữ liệu và luôn xác minh quyền**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao không nên truyền cả `Note`, danh sách ghi chú, ảnh hoặc tệp lớn qua route.
2. Thiết kế tham số điều hướng chỉ gồm `accountId` và `noteId`, với kiểu dữ liệu phù hợp và định danh ổn định.
3. Sử dụng **type-safe routes** của Navigation Compose với `@Serializable`, `composable<T>()` và `navigate(T(...))`.
4. Đọc argument từ `NavBackStackEntry.toRoute<T>()` hoặc `SavedStateHandle.toRoute<T>()` trong ViewModel.
5. Dùng Room DAO/Repository quan sát ghi chú dựa trên cả ID chủ sở hữu và ID ghi chú.
6. Xử lý `Loading`, `Content`, `NotFound`, `Forbidden` và `Error` mà không giả định note luôn tồn tại.
7. Hiểu rằng `accountId` từ route **không chứng minh người dùng có quyền truy cập**.
8. Xây dựng hành vi khi mở deep link, đổi tài khoản, mất mạng, ghi chú bị xóa hoặc tiến trình bị hệ thống hủy.
9. Tách dữ liệu nguồn trong Room và công việc nền của WorkManager khỏi dữ liệu cần mang theo trong back stack.
10. Viết các ca kiểm thử route, repository, quyền truy cập, phục hồi và cập nhật dữ liệu.

## 2. Bối cảnh: từ danh sách đến chi tiết ghi chú

Giả sử một ứng dụng học tập hỗ trợ hai tài khoản A và B trên cùng thiết bị. Trong mỗi tài khoản, người học có thể xem danh sách bài giảng, thêm ghi chú, ghim ghi chú và sửa nội dung khi offline.

Một ghi chú có thể chứa:

~~~kotlin
data class Note(
    val id: Long,
    val ownerId: String,
    val lessonId: Long,
    val title: String,
    val content: String,
    val isPinned: Boolean,
    val pendingSync: Boolean,
    val attachmentPaths: List<String>,
    val updatedAtMillis: Long
)
~~~

Mô hình ở trên dùng để minh họa miền dữ liệu; không phải mọi trường đều được phép hoặc cần xuất hiện trong navigation arguments.

Người học đang ở danh sách của tài khoản A, chọn ghi chú `id=42`. **Những thông tin tối thiểu để mở chi tiết** có thể là:

~~~text
accountId = "A"
noteId = 42
~~~

Màn đích sử dụng cặp khóa đó để truy vấn Room và xác minh phiên đang đăng nhập. Nếu người học đổi sang B trước khi truy vấn hoàn thành, màn hình không được âm thầm hiển thị ghi chú A.

Sơ đồ dữ liệu:

~~~mermaid
flowchart LR
    List["Danh sách ghi chú<br/>tài khoản A"] -->|"navigate(accountId=A, noteId=42)"| Route["Navigation route<br/>hai khóa nhỏ"]
    Route --> VM["NoteDetailViewModel"]
    VM --> Auth["Kiểm tra phiên<br/>và quyền truy cập"]
    VM --> Repo["NotesRepository"]
    Auth --> Repo
    Repo --> Room["Room DAO<br/>truy vấn theo ownerId + noteId"]
    Room -->|"Flow dữ liệu hiện tại"| VM
    VM -->|"StateFlow UiState"| UI["Chi tiết ghi chú Compose"]
    Worker["WorkManager<br/>đồng bộ nền"] --> Room
~~~

Điều hướng chỉ quyết định **muốn mở bản ghi nào**. Repository và cơ chế xác thực mới quyết định **có thể mở bản ghi đó hay không**.

## 3. Vì sao không truyền toàn bộ đối tượng Note?

Một ví dụ thường gặp:

~~~kotlin
// Không nên dùng làm phương án mặc định:
navController.navigate(
    NoteDetailRoute(
        accountId = note.ownerId,
        noteId = note.id,
        title = note.title,
        content = note.content,
        attachments = note.attachmentPaths
    )
)
~~~

Ví dụ này giả định có lớp route chứa toàn bộ dữ liệu; đó là phương án **cần tránh**, không phải lớp route sẽ xây ở phần tiếp theo.

### 3.1. Navigation arguments phục vụ điều hướng, không phải kho dữ liệu

Arguments và thông tin back stack cần có khả năng được hệ thống giữ hoặc khôi phục khi Activity/tiến trình được tái tạo trong các trường hợp được hỗ trợ. Android có giới hạn đối với saved state và dữ liệu chuyển giữa các thành phần. Danh sách lớn, ảnh bitmap hoặc payload JSON dài có thể khiến việc lưu/khôi phục nặng nề, thậm chí gây các lỗi liên quan kích thước dữ liệu.

**Kể cả một object có thể được `Parcelable` hoặc serialize**, điều đó không có nghĩa nó nên được đưa qua navigation. “Có thể truyền” và “nên truyền” là hai câu hỏi khác nhau.

### 3.2. Bản sao dễ cũ so với nguồn sự thật

Màn danh sách đọc `Note(title="Flow cơ bản")`. Sau khi điều hướng, một Worker đồng bộ từ server và đổi tiêu đề thành “Flow nâng cao”.

Nếu màn chi tiết chỉ sử dụng đối tượng `Note` cũ nhận từ route, nó có thể tiếp tục hiển thị tiêu đề đã lỗi thời. Nếu màn chi tiết quan sát Room qua `noteId`, các thay đổi cục bộ có thể được phát tới UI khi bản ghi thay đổi.

### 3.3. Object lớn làm tăng liên kết giữa hai màn

Màn danh sách biết quá nhiều chi tiết của màn sửa: kiểu đính kèm, trạng thái lưu, cấu trúc mạng, cách serialize v.v. Khi `Note` đổi cấu trúc, cả navigation graph có thể phải cập nhật dù mục đích điều hướng vẫn chỉ là mở note 42.

Truyền khóa nhỏ giữ hợp đồng đơn giản:

~~~kotlin
data class NoteDetailArguments(
    val accountId: String,
    val noteId: Long
)
~~~

Đây là mô hình khái niệm; trong Navigation Compose hiện đại ta sẽ tạo một route `@Serializable` trực tiếp.

### 3.4. Dữ liệu nhạy cảm không nên nằm trong route

Không đặt nội dung ghi chú riêng tư, access token, mật khẩu, email nhạy cảm hoặc URL có secret trong route. Route/deep link có thể xuất hiện trong log, lịch sử điều hướng hoặc được bên khác tạo ra. Khóa `accountId` và `noteId` cũng có thể là dữ liệu có ý nghĩa riêng tư, nên cần cân nhắc định danh công khai/khó đoán khi tạo link ngoài; **khóa nhỏ không đồng nghĩa không cần bảo mật**.

## 4. Phân biệt route argument, UiState và nguồn sự thật

| Thành phần | Chứa gì? | Thời gian sống/vai trò |
|---|---|---|
| **Route arguments** | `accountId`, `noteId` | Chỉ định destination và bản ghi muốn mở |
| **SavedStateHandle** | Các tham số route, một ít state UI cần khôi phục | Gắn với ViewModel/back stack entry |
| **ViewModel UiState** | Loading/Ready/NotFound/Error, nội dung đang hiển thị | Dữ liệu trình bày hiện tại |
| **Room** | Bản ghi ghi chú và cờ `pendingSync` | Nguồn sự thật cục bộ có lưu trữ bền vững |
| **Repository** | API đọc/ghi theo khóa, quyền và logic đồng bộ | Tầng điều phối dữ liệu |
| **WorkManager** | Công việc đồng bộ nền, retry theo ràng buộc | Không phụ thuộc việc màn chi tiết đang mở |
| **Backend** | Bản ghi máy chủ và xác minh quyền | Nguồn xác thực/quy tắc server |

Một route chỉ biết **A/42** chưa chứng minh Note A/42 tồn tại hoặc được phép xem. Sau khi đích được mở, UiState mới trải qua quá trình xác thực, tải và hiển thị.

### 4.1. Một ID không phải nội dung của bản ghi

`noteId = 42` là **định danh**, không chứa tiêu đề hoặc nội dung. Điều này là chủ đích: màn chi tiết truy vấn bản ghi từ tầng dữ liệu. Nếu bản ghi bị xóa, UI sẽ hiển thị `NotFound`, không dựng một object giả từ dữ liệu trước đó.

### 4.2. Account ID có thể là phạm vi truy vấn

Nếu cùng một `noteId=42` có thể tồn tại trong hai tài khoản, chỉ truyền `noteId` là chưa đủ để biết bản ghi nào cần mở. Cặp `(accountId, noteId)` giúp xác định bản ghi theo phạm vi.

Nếu hệ thống bảo đảm Note ID duy nhất toàn cục, `noteId` có thể đủ để định vị và accountId được xác định từ phiên xác thực. Dù vậy, khi yêu cầu bài học muốn truyền cả hai ID, ta sẽ mô hình hóa cả hai nhưng **không xem ID trên route là bằng chứng phân quyền**.

## 5. Định nghĩa type-safe routes trong Navigation Compose

Navigation Compose hiện đại hỗ trợ route dựa trên Kotlin type được đánh dấu `@Serializable`. API type-safe có trong **Jetpack Navigation 2.8.0 trở lên**; dự án cần cấu hình plugin Kotlin Serialization và dependency Navigation Compose tương thích.

~~~kotlin
import kotlinx.serialization.Serializable

@Serializable
data object AccountsRoute

@Serializable
data class NotesListRoute(
    val accountId: String
)

@Serializable
data class NoteDetailRoute(
    val accountId: String,
    val noteId: Long
)
~~~

Ba destination có trách nhiệm:

- `AccountsRoute`: danh sách tài khoản hoặc điểm vào phù hợp.
- `NotesListRoute(accountId)`: ghi chú thuộc phạm vi tài khoản đã chọn.
- `NoteDetailRoute(accountId, noteId)`: chi tiết một ghi chú.

Type-safe route cho phép compiler kiểm tra kiểu đối số. Ví dụ `noteId` là `Long` nên không thể truyền một chuỗi bất kỳ thay thế mà không có bước chuyển kiểu có chủ đích.

**Lưu ý:** `@Serializable` ở đây dành cho lớp **route nhỏ**, không phải lý do để serialize toàn bộ `Note` vào route. Kotlin Serialization plugin cần được bật trong module xây dựng ứng dụng, bên cạnh `androidx.navigation:navigation-compose`.

### 5.1. Vì sao chọn Long hay String cho noteId?

- `Long`: thích hợp nếu cơ sở dữ liệu dùng khóa số nguyên và API/navigation đã thống nhất ý nghĩa.
- `String`: thích hợp với UUID, định danh opaque, hoặc mã server không phải số.
- Không đổi kiểu chỉ vì thuận tiện nối chuỗi route.
- Không dùng title làm ID: tiêu đề có thể trùng hoặc đổi.

Nếu `noteId` đến từ server là UUID, ví dụ `"d54c..."`, route có thể khai báo `val noteId: String`. Điều quan trọng là định danh **ổn định và có hợp đồng rõ**, không phải số hay chuỗi “tốt hơn” một cách tuyệt đối.

## 6. Xây dựng NavHost và truyền đúng hai mã

Dưới đây là một graph sử dụng Navigation Compose:

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.toRoute

@Composable
fun LearningNavigation() {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = AccountsRoute
    ) {
        composable<AccountsRoute> {
            AccountsScreen(
                onAccountSelected = { accountId ->
                    navController.navigate(
                        NotesListRoute(accountId)
                    )
                }
            )
        }

        composable<NotesListRoute> { entry ->
            val route = entry.toRoute<NotesListRoute>()

            NotesListScreen(
                accountId = route.accountId,
                onNoteSelected = { noteId ->
                    navController.navigate(
                        NoteDetailRoute(
                            accountId = route.accountId,
                            noteId = noteId
                        )
                    )
                }
            )
        }

        composable<NoteDetailRoute> { entry ->
            val route = entry.toRoute<NoteDetailRoute>()

            NoteDetailScreenRoute(
                accountId = route.accountId,
                noteId = route.noteId,
                onBack = { navController.popBackStack() }
            )
        }
    }
}
~~~

`AccountsScreen`, `NotesListScreen` và `NoteDetailScreenRoute` là các composable thuộc ứng dụng, cần triển khai riêng; đoạn code nhằm minh họa **graph và cách gọi navigate**. Nó không tự xử lý trạng thái đăng nhập hoặc quyền truy cập.

Một lớp route không chứa `Note`, `List<Note>`, `Bitmap` hoặc toàn bộ JSON response. Màn chi tiết lấy hai khóa và tự tải dữ liệu qua ViewModel.

### 6.1. Chỉ điều hướng khi người dùng có ý định

Đặt lời gọi `navigate()` trong callback tương tác hoặc luồng hiệu ứng được kiểm soát, không trong thân Composable:

~~~kotlin
// Tốt: gọi từ sự kiện người dùng.
onNoteSelected = { id ->
    navController.navigate(NoteDetailRoute(accountId, id))
}
~~~

Không viết:

~~~kotlin
@Composable
fun WrongScreen(openDetail: Boolean) {
    if (openDetail) {
        navController.navigate(NoteDetailRoute(accountId, noteId))
    }
}
~~~

Composable có thể recomposition nhiều lần; side effect điều hướng trực tiếp trong thân hàm có thể tạo entry trùng, chạy sai vòng đời hoặc phụ thuộc việc render.

### 6.2. Giữ NavController ở lớp điều phối

Thay vì chuyền `NavController` sâu xuống từng `NoteCard`, truyền callback như `onNoteSelected: (Long) -> Unit`. Màn danh sách chỉ cần biết hành động người dùng muốn thực hiện; nơi dựng graph quyết định đích điều hướng.

Lợi ích: dễ unit/UI test màn danh sách không cần NavController thật và tránh gắn UI component với cấu trúc route của toàn ứng dụng.

## 7. Màn chi tiết lấy khóa qua SavedStateHandle

Trong ViewModel, `SavedStateHandle` có thể cung cấp các navigation arguments của destination hiện tại. Với type-safe route, dùng `toRoute<NoteDetailRoute>()`:

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.navigation.toRoute

class NoteDetailViewModel(
    savedStateHandle: SavedStateHandle,
    private val repository: NotesRepository
) : ViewModel() {

    private val route =
        savedStateHandle.toRoute<NoteDetailRoute>()

    private val requestedAccountId = route.accountId
    private val requestedNoteId = route.noteId
}
~~~

Để ViewModel nhận được arguments, nó phải được tạo **đúng owner của destination** với factory/DI tích hợp Navigation và SavedStateHandle. Một constructor Kotlin đơn lẻ không tự tạo được SavedStateHandle hay repository. Có thể dùng Hilt hoặc một ViewModel factory thích hợp.

**Hai cách đọc route thường gặp:**

| Nơi đọc | API | Khi nào dùng |
|---|---|---|
| Destination builder | `entry.toRoute<NoteDetailRoute>()` | Đích cần truyền ID xuống Composable hoặc làm quyết định UI ngắn |
| ViewModel | `savedStateHandle.toRoute<NoteDetailRoute>()` | ViewModel trực tiếp dùng ID để quan sát repository |

Thông thường không cần sao chép hai mã vào một singleton hoặc biến global. Destination có back stack entry và ViewModel owner riêng để phục hồi arguments tương ứng.

### 7.1. SavedStateHandle không phải database

Nếu Android tái tạo destination sau system-initiated process death với navigation state được khôi phục, các tham số route nhỏ có cơ hội được dựng lại để ViewModel tải dữ liệu tiếp từ Room.

Tuy nhiên `SavedStateHandle` và saved instance state **không bảo đảm** tồn tại sau mọi cách đóng ứng dụng như force-stop hoặc xóa dữ liệu. Giá trị quan trọng phải được lưu ở tầng dữ liệu thích hợp. Truyền ID thay vì object chỉ giúp cơ chế lưu/khôi phục **nhỏ và dễ ổn định hơn**, không biến back stack thành cơ sở dữ liệu.

## 8. Thiết kế Room để tra ghi chú theo cả tài khoản và ID

Một thực thể Room đơn giản có thể dùng khóa ghép nếu note ID chỉ duy nhất trong từng tài khoản:

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Query

@Entity(
    tableName = "notes",
    primaryKeys = ["ownerId", "noteId"]
)
data class NoteEntity(
    val ownerId: String,
    val noteId: Long,
    val title: String,
    val content: String,
    val isPinned: Boolean,
    val pendingSync: Boolean
)

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes " +
        "WHERE ownerId = :accountId " +
        "AND noteId = :noteId LIMIT 1"
    )
    fun observeNote(
        accountId: String,
        noteId: Long
    ): Flow<NoteEntity?>
}
~~~

Ví dụ này giả định tệp đã có các import coroutines Flow và khai báo RoomDatabase phù hợp. `Flow<NoteEntity?>` là lựa chọn hữu ích: khi không có bản ghi, DAO có thể phát `null` thay vì buộc UI tưởng có lỗi mạng.

**Chú ý:** Nếu hệ thống của bạn dùng ID duy nhất toàn cục, có thể khai báo `@PrimaryKey val noteId: Long`. Nhưng vẫn cần ràng buộc `ownerId` trong truy vấn và xác minh phiên truy cập khi dữ liệu có nhiều chủ sở hữu.

### 8.1. Không truy vấn bằng ID đơn lẻ nếu phạm vi chưa đủ

Một truy vấn đáng nghi trong database nhiều tài khoản:

~~~kotlin
@Query("SELECT * FROM notes WHERE noteId = :noteId LIMIT 1")
fun observeById(noteId: Long): Flow<NoteEntity?>
~~~

Nếu A và B đều có `noteId=42`, query có thể lấy một bản ghi không đúng người. Ngay cả khi ID toàn cục duy nhất, việc kiểm tra owner vẫn giúp thể hiện ranh giới truy cập.

Truy vấn `WHERE ownerId = :accountId AND noteId = :noteId` không thay thế xác thực, nhưng giảm rủi ro lấy nhầm bản ghi giữa các tài khoản ở tầng local storage.

### 8.2. Khóa ghép cần nhất quán khi ghi và đồng bộ

Nếu Worker hoặc repository dùng `upsert`, phải dùng đúng cặp khóa và tránh biến note A/42 thành B/42. Với đồng bộ hai chiều, việc bản ghi được xác định theo owner/ID còn liên quan:

- Nhận diện bản ghi mới so với bản cập nhật.
- Chống ghi đè ghi chú tài khoản khác.
- Xử lý bản ghi bị xóa từ xa.
- Bảo toàn trạng thái pending và revision.
- Kiểm thử trường hợp ID số lặp giữa A và B.

Mô hình khóa ghép là một lựa chọn thiết kế; cần đồng bộ với schema thực tế và hợp đồng API.

## 9. Repository là nơi tìm dữ liệu theo khóa và kiểm soát quyền

Màn chi tiết không nên tự gọi `dao.observeNote()` rồi kết luận cứ có entity là được xem. Repository cần xác minh **chủ sở hữu được phép** và trả kết quả theo hợp đồng.

Một giao diện minh họa:

~~~kotlin
interface NotesRepository {
    fun observeAccessibleNote(
        requestedAccountId: String,
        noteId: Long
    ): Flow<NoteLookup>
}

sealed interface NoteLookup {
    data class Found(val note: Note) : NoteLookup
    object Missing : NoteLookup
    object AccessDenied : NoteLookup
}
~~~

`Note` là domain model của tầng dữ liệu, không phải navigation argument. Hàm `observeAccessibleNote()` mang ý nghĩa *đã xác minh người gọi được phép xem* trước khi phát `Found`.

Một repository thực tế có thể kết hợp:

- Phiên xác thực hiện hành và trạng thái account.
- Truy vấn Room có điều kiện owner.
- Kiểm tra chính sách dữ liệu ngoại tuyến.
- Kết quả từ server có xác thực, khi cần tải từ xa.
- Quy tắc vô hiệu hóa cache khi đăng xuất/đổi tài khoản.

**Không xây bảo mật chỉ bằng** việc so sánh một `accountId` do client tự gửi với một chuỗi trong route. API máy chủ phải lấy danh tính từ cơ chế xác thực, kiểm tra quyền với bản ghi và không tin route ID là bằng chứng người gọi được phép truy cập.

### 9.1. Phân biệt Missing và AccessDenied

Hai tình huống có thể giống nhau với người dùng nhưng có lý do khác nhau:

- `Missing`: không còn bản ghi tương ứng trong dữ liệu mà người dùng được phép truy cập.
- `AccessDenied`: yêu cầu không thuộc phạm vi phiên hoặc thiếu quyền.

Với API công khai, sản phẩm có thể **cố ý không phân biệt** “không tồn tại” và “không có quyền” trong thông điệp để tránh làm lộ sự tồn tại của tài nguyên. Tầng domain vẫn cần mô hình đủ rõ để xử lý nghiệp vụ đúng theo chính sách bảo mật.

### 9.2. Đừng đưa token vào route để giải quyết quyền

Một thiết kế không nên dùng:

~~~text
notes/{accountId}/{noteId}?token={accessToken}
~~~

URL, deep link và navigation arguments không phải nơi giữ access token. Phiên xác thực nên được quản lý ở tầng bảo mật và truyền vào API request qua cơ chế được thiết kế cho token, không phát tán vào route hoặc analytics.

## 10. UiState của màn chi tiết phải mô tả cả trường hợp không tìm thấy

Màn đích nhận ID nhưng chưa chắc có dữ liệu tương ứng. Tạo UiState đầy đủ:

~~~kotlin
sealed interface NoteDetailUiState {
    object Loading : NoteDetailUiState

    data class Content(
        val note: Note
    ) : NoteDetailUiState

    object NotFound : NoteDetailUiState
    object AccessDenied : NoteDetailUiState

    data class Error(
        val retryable: Boolean
    ) : NoteDetailUiState
}
~~~

Các nhánh có ý nghĩa:

| Nhánh | Nguyên nhân thường gặp | Hướng trình bày |
|---|---|---|
| `Loading` | Chưa nhận dữ liệu đầu tiên | Spinner/skeleton, chưa kết luận có note |
| `Content` | Repository đã xác minh và trả note | Chi tiết, thao tác sửa/ghim |
| `NotFound` | Ghi chú bị xóa/ID không hợp lệ/không có trong phạm vi hiện hành | Thông báo rõ, quay về danh sách |
| `AccessDenied` | Phiên không khớp hoặc quyền không đủ | Đăng nhập lại hoặc quay về |
| `Error` | Tác vụ đọc dữ liệu thực sự thất bại | Lỗi, retry nếu phù hợp |

**Không coi `note == null` luôn là “lỗi mạng”.** Ở Room, null có thể đơn giản nghĩa là bản ghi không tồn tại. Trong ứng dụng ngoại tuyến, cũng cần xác định một ghi chú “chưa được cache” khác “đã xác nhận bị xóa” nếu sản phẩm cần phân biệt; mô hình có thể mở rộng thêm `NotCached` và trạng thái tải từ xa theo hợp đồng.

### 10.1. Không lấy thông tin hiển thị từ route làm Content

Không nên tạo:

~~~kotlin
NoteDetailUiState.Content(
    note = Note(
        id = route.noteId,
        title = route.title,
        // ...
    )
)
~~~

Vì route chỉ nên giữ định danh. UI phải chờ nguồn dữ liệu phù hợp phát snapshot hợp lệ, hoặc hiển thị một cache đã được xác minh rõ ràng theo kiến trúc.

## 11. ViewModel quan sát ghi chú bằng hai ID và StateFlow

Một ví dụ với repository đã chịu trách nhiệm xác thực và scope dữ liệu:

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.navigation.toRoute
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn

class NoteDetailViewModel(
    savedStateHandle: SavedStateHandle,
    private val repository: NotesRepository
) : ViewModel() {

    private val route =
        savedStateHandle.toRoute<NoteDetailRoute>()

    val uiState: StateFlow<NoteDetailUiState> =
        repository.observeAccessibleNote(
            requestedAccountId = route.accountId,
            noteId = route.noteId
        )
            .map<NoteLookup, NoteDetailUiState> { lookup ->
                when (lookup) {
                    is NoteLookup.Found ->
                        NoteDetailUiState.Content(lookup.note)

                    NoteLookup.Missing ->
                        NoteDetailUiState.NotFound

                    NoteLookup.AccessDenied ->
                        NoteDetailUiState.AccessDenied
                }
            }
            .onStart {
                emit(NoteDetailUiState.Loading)
            }
            .catch { error ->
                if (error is CancellationException) {
                    throw error
                }

                emit(
                    NoteDetailUiState.Error(
                        retryable = true
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NoteDetailUiState.Loading
            )
}
~~~

Các interface và model đã được định nghĩa ở các mục trước; ví dụ không bao gồm dependency injection/factory, import `Note` hay xử lý phân loại lỗi thực tế. Nếu DAO hoặc server trả lỗi phân quyền, repository nên chuyển thành `AccessDenied` theo hợp đồng, không bắt mọi exception rồi luôn chuyển sang `retryable = true` như một quyết định nghiệp vụ cố định.

**Đặc biệt:** hàm `observeAccessibleNote()` phải theo dõi hoặc chịu sự điều phối của **phiên xác thực hiện hành**. Nếu account đổi từ A sang B mà route vẫn trỏ A/42, repository không được tiếp tục phát `Found(A/42)` như thể phiên A vẫn hợp lệ.

### 11.1. Vì sao StateFlow không nên giữ toàn bộ object của màn trước?

ViewModel có thể giữ snapshot `Note` hiện tại từ Room dưới dạng `UiState.Content` — đó là chuyện bình thường. Điều cần tránh là **serialize snapshot lớn vào route** hoặc coi nó là nguồn dữ liệu không thay đổi. Khi Room phát cập nhật, StateFlow có thể có Content mới.

### 11.2. StateIn và collector

`stateIn(SharingStarted.WhileSubscribed(5_000), Loading)` chia sẻ Flow trong phạm vi ViewModel. Khi UI tạm dừng thu thập, StateFlow vẫn giữ giá trị gần nhất; khi thu thập lại, nó có thể phát snapshot đang lưu trước khi upstream chạy lại.

Với dữ liệu riêng tư, đừng dựa vào việc dừng collector để tự động xóa Content của tài khoản cũ. Cần **chính sách vô hiệu hóa state theo phiên** ở repository/ViewModel/điều phối ứng dụng, và bảo đảm route của tài khoản cũ không còn được hiển thị sau đăng xuất.

### 11.3. Cancellation là chuyển đổi vòng đời

Khi ViewModel bị xóa hoặc luồng bị chuyển do account đổi, coroutine có thể bị hủy. Không chuyển `CancellationException` thành “Không tải được ghi chú”; đó có thể là hành vi bình thường. Với Flow/coroutine, tôn trọng cancellation giúp tránh kết quả cũ ghi vào màn mới.

## 12. Compose lấy UiState và phát event

Màn chi tiết có thể tách Route và Screen để test độc lập.

~~~kotlin
@Composable
fun NoteDetailRouteScreen(
    viewModel: NoteDetailViewModel,
    onBack: () -> Unit,
    onEdit: (Long) -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NoteDetailScreen(
        state = state,
        onBack = onBack,
        onEdit = onEdit
    )
}
~~~

Đoạn trên cần ViewModel được cung cấp qua factory/DI của destination. Trong ví dụ graph trước, `NoteDetailScreenRoute(accountId, noteId, onBack)` là một composable điều phối khác có thể khởi tạo hoặc lấy ViewModel đúng owner, không cần tự tải `Note` trong NavHost.

### 12.1. Component hiển thị theo nhánh

~~~kotlin
@Composable
fun NoteDetailScreen(
    state: NoteDetailUiState,
    onBack: () -> Unit,
    onEdit: (Long) -> Unit
) {
    when (state) {
        NoteDetailUiState.Loading ->
            CircularProgressIndicator()

        NoteDetailUiState.NotFound -> {
            Column {
                Text("Ghi chú không còn tồn tại")
                Button(onClick = onBack) {
                    Text("Quay lại")
                }
            }
        }

        NoteDetailUiState.AccessDenied -> {
            Text("Bạn không có quyền xem ghi chú này")
        }

        is NoteDetailUiState.Error -> {
            Text("Không tải được ghi chú")
            // Cần bổ sung callback Thử lại nếu retryable.
        }

        is NoteDetailUiState.Content -> {
            Column {
                Text(state.note.title)
                Text(state.note.content)

                Button(onClick = {
                    onEdit(state.note.id)
                }) {
                    Text("Chỉnh sửa")
                }
            }
        }
    }
}
~~~

Các lời `Text` trong ví dụ là tiếng Việt hard-code để tập trung vào navigation; ứng dụng hỗ trợ đa ngôn ngữ cần đưa nhãn vào `strings.xml`. `Content` chỉ được phát sau khi repository xác minh quyền và dữ liệu.

### 12.2. Route không phải owner của bản nháp sửa

Nếu người học mở màn sửa note 42, nội dung đang nhập có thể rất dài. Không chuyển `draft.content` về màn danh sách qua `navigate()` hoặc `popBackStack()`. Hãy để ViewModel của màn sửa giữ state nhập và có cơ chế lưu nháp/ghi Room theo chính sách. Sau khi lưu, màn danh sách quan sát Room sẽ cập nhật.

### 12.3. Không truyền NavController vào model của màn hình

UiState nên chứa những thông tin để vẽ; `NavController` là hạ tầng điều hướng, không thuộc `NoteDetailUiState`. Truyền `onEdit` và `onBack` giúp Screen có thể được test mà không cần NavHost thật.

## 13. Deep link: đường dẫn chỉ gồm khóa, không phải quyền truy cập

Một deep link như:

~~~text
https://learn.example.org/notes/A/42
~~~

chỉ giúp ứng dụng biết người dùng muốn mở ghi chú 42 trong phạm vi A. Nó **không chứng minh người mở link có quyền xem**.

Với type-safe routes, Navigation Compose có thể định nghĩa deep link từ route:

~~~kotlin
@Serializable
data class NoteDetailRoute(
    val accountId: String,
    val noteId: Long
)

composable<NoteDetailRoute>(
    deepLinks = listOf(
        navDeepLink<NoteDetailRoute>(
            basePath = "https://learn.example.org/notes"
        )
    )
) { entry ->
    val route = entry.toRoute<NoteDetailRoute>()

    NoteDetailScreenRoute(
        accountId = route.accountId,
        noteId = route.noteId,
        onBack = { /* Điều hướng theo back stack */ }
    )
}
~~~

Đây là **phương án thay thế** cho declaration `composable<NoteDetailRoute>` ở graph mục 6, không thêm hai destination cùng kiểu route vào một graph. URL và domain là ví dụ giả định của bài học.

Cú pháp `navDeepLink<T>(basePath = ...)` đòi hỏi phiên bản Navigation Compose hỗ trợ typed deep links. Trong triển khai thật, xác nhận version API, các import Navigation và khả năng hệ điều hành mở link bên ngoài.

### 13.1. Khai báo liên kết ngoài trong AndroidManifest

Nếu muốn cho ứng dụng nhận URL qua Intent từ trình duyệt/ứng dụng khác, ngoài khai báo deep link trong navigation graph còn cần intent-filter phù hợp trong manifest. Ví dụ khái niệm:

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true">

    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="learn.example.org"
            android:pathPrefix="/notes" />
    </intent-filter>
</activity>
~~~

Đây không phải manifest đầy đủ của một dự án. Android App Links đã xác minh còn yêu cầu cấu hình liên kết giữa domain và ứng dụng, chẳng hạn `assetlinks.json`, fingerprint signing certificate và những điều kiện nền tảng tương ứng. Không coi việc đặt `autoVerify="true"` là đã xác minh thành công.

### 13.2. Không cho deep link đi qua bảo vệ quyền

Một người có thể sửa URL từ `/notes/A/42` thành `/notes/B/42`. Vì vậy quy trình phải là:

~~~text
Nhận deep link
    -> Parse accountId/noteId
    -> Kiểm tra phiên hiện hành
    -> Xác minh quyền xem note trong account đó
    -> Truy vấn nguồn dữ liệu
    -> Hiển thị Content hoặc AccessDenied/NotFound
~~~

Không để Compose “mở nhanh” toàn bộ bản ghi từ cache A khi chưa xác minh phiên sau khi người dùng đã chuyển sang B. Với tài nguyên nhạy cảm, backend cần kiểm soát quyền ở mọi API, kể cả khi local UI đã có logic kiểm tra.

### 13.3. ID trên URL nên được thiết kế theo chính sách chia sẻ

Định danh `42` có thể dễ đoán. Nếu sản phẩm tạo link chia sẻ công khai, cần cơ chế xác thực hoặc token chia sẻ **được thiết kế riêng với phạm vi/hạn dùng/quyền truy cập**, thay vì dựa vào tính khó đoán của note ID. Không đưa access token đăng nhập bình thường vào query parameter của deep link.

## 14. Đổi tài khoản khi màn chi tiết còn trên back stack

Một vấn đề đặc biệt quan trọng: người học đang ở A/42, đăng xuất rồi đăng nhập B. Nếu người dùng bấm Back hoặc app khôi phục back stack, destination A/42 có thể vẫn hiện diện.

Một chiến lược điều phối hợp lý:

1. Sự kiện đăng xuất khiến lớp session/repository vô hiệu hóa quyền xem nội dung của A.
2. Những ViewModel gắn với dữ liệu A chuyển sang nhánh cần đăng nhập/không có quyền, hoặc bị hủy theo cấu trúc graph.
3. Navigation graph đưa người dùng về luồng xác thực/tài khoản, đồng thời dọn các destination riêng tư cũ theo chính sách.
4. Khi B đăng nhập, các màn dành cho B chỉ lấy dữ liệu từ scope B.
5. WorkManager hoặc cache của A không được làm UI của B hiển thị ghi chú A.

Một mô tả khái niệm:

~~~mermaid
sequenceDiagram
    participant User as Người học
    participant Nav as NavHost
    participant Session as SessionRepository
    participant VM as DetailViewModel A/42
    participant DB as Room
    User->>Nav: Mở A/42
    Nav->>VM: Route A/42
    VM->>DB: Quan sát note A/42
    DB-->>VM: Snapshot A/42
    VM-->>User: Hiển thị ghi chú A
    User->>Session: Đăng xuất A
    Session-->>VM: Quyền A không còn hợp lệ
    VM-->>User: Không hiển thị Content A
    Session-->>Nav: Chuyển về luồng xác thực
    User->>Nav: Đăng nhập B
    Nav->>DB: Chỉ query theo scope B
~~~

**Đừng chỉ xóa `accountId` trong màn danh sách** mà bỏ những ViewModel/back-stack entries của màn chi tiết. Chúng cũng có thể giữ `UiState.Content` cũ.

### 14.1. Cặp ID không tự giải quyết cross-account security

Truyền `accountId` cùng `noteId` giúp định vị đúng tài nguyên, nhưng đồng thời cho phép người dùng **thay** ID ở route. Vì vậy ứng dụng phải lấy session hiện hành làm nguồn thẩm quyền.

Một repository có thể thực hiện:

~~~kotlin
suspend fun requireAccess(
    requestedAccountId: String,
    currentAccountId: String
) {
    if (requestedAccountId != currentAccountId) {
        throw AccessDeniedException()
    }
}
~~~

Đoạn trên chỉ minh họa kiểm tra **cơ bản phía client**; nó không đủ bảo mật nếu session token, chính sách chia sẻ hoặc server permissions không được xác minh. Kiểm tra tại backend vẫn bắt buộc cho dữ liệu từ xa.

### 14.2. Chuyển tài khoản cần xử lý trạng thái riêng tư ngay

`stateIn` giữ snapshot cuối khi không có collector; việc chỉ dùng `flatMapLatest` trên một Flow không bảo đảm data cũ bị xóa ngay trong mọi thời điểm màn hình không thu thập. Nếu ứng dụng yêu cầu bảo vệ nghiêm ngặt, cần thiết kế session boundary ở root UI hoặc điều phối nav, clear cache cũ và ngăn render dữ liệu thuộc owner không hợp lệ ngay khi phiên đổi.

## 15. Ghi chú bị xóa hoặc không còn trong cache

Một route hợp lệ về cú pháp không bảo đảm bản ghi còn tồn tại. Ghi chú có thể:

- Được người dùng xóa trong màn danh sách.
- Được xóa bởi thiết bị khác rồi đồng bộ về.
- Chưa được tải vào Room trên thiết bị mới.
- Bị di chuyển theo quy tắc nghiệp vụ.
- Thuộc một account đã bị khóa hoặc phiên hết hạn.

Vì vậy cần quyết định **sự vắng mặt** có nghĩa gì:

| Tình huống | Nguồn xác nhận | UI đề xuất |
|---|---|---|
| Room chưa phát dữ liệu | Đang thu thập/query | Loading |
| Room trả null nhưng sản phẩm chỉ hiển thị dữ liệu đã cache | Không có dữ liệu cục bộ | NotCached hoặc trạng thái yêu cầu tải khi có mạng |
| Server xác nhận note đã xóa | Kết quả có thẩm quyền | NotFound |
| Không có quyền | Session/backend | AccessDenied hoặc thông báo chung theo chính sách |
| Database lỗi | Exception từ DAO/repository | Error và retry phù hợp |

Không nên tự động coi null từ một cache không đầy đủ là “note đã bị xóa vĩnh viễn”. Lớp repository cần định nghĩa chính xác hợp đồng `Missing`: là **không có trong nguồn cục bộ** hay **đã xác nhận không tồn tại**.

### 15.1. Nếu WorkManager cập nhật note đang xem

Khi WorkManager đồng bộ bản mới và ghi vào Room, `Flow` DAO có thể phát entity mới. Màn chi tiết dùng `observeAccessibleNote(accountId, noteId)` nhận snapshot mới mà không cần navigation lại và không cần truyền Note lớn từ Worker.

Ngược lại, nếu Worker đánh dấu note đã bị xóa hoặc đổi owner, repository phải phát trạng thái phù hợp để UI không tiếp tục hiển thị dữ liệu đã mất quyền truy cập.

## 16. Tương tác với WorkManager: ID nhỏ, dữ liệu bền vững

Tư tưởng “truyền khóa nhỏ và truy dữ liệu từ nguồn sự thật” cũng hữu ích với tác vụ nền, nhưng **navigation arguments và WorkManager Data là hai cơ chế khác nhau**.

Với một Worker cần đồng bộ một ghi chú, đầu vào có thể gồm mã chủ sở hữu và mã ghi chú:

~~~kotlin
val inputData = workDataOf(
    "account_id" to accountId,
    "note_id" to noteId
)

val request = OneTimeWorkRequestBuilder<SyncNoteWorker>()
    .setInputData(inputData)
    .build()
~~~

Tất cả các import WorkManager và lớp `SyncNoteWorker` phải được bổ sung trong dự án. Ví dụ không có token hoặc nội dung ghi chú dài trong `Data`.

Khi Worker chạy, nó **truy vấn Room theo ID**, kiểm tra phiên/quyền/token phù hợp, gửi dữ liệu và cập nhật trạng thái `pendingSync` sau khi server xác nhận theo hợp đồng. WorkManager có giới hạn cho dữ liệu đầu vào; không nên đưa ảnh hoặc danh sách ghi chú lớn vào `Data`.

**Lưu ý về độ bền:** WorkManager có thể chạy sau khi người dùng đổi tài khoản. Worker không được lấy token của B rồi gửi nội dung A như thuộc B. Phải gắn công việc và bản ghi với đúng owner/phiên, hoặc hủy/tách công việc khi phiên thay đổi theo chính sách sản phẩm.

### 16.1. Trạng thái “đã lưu cục bộ” khác “đã đồng bộ”

Một `Note` có thể tồn tại trong Room với `pendingSync=true` khi thiết bị offline. Màn chi tiết vẫn được phép hiển thị nội dung nếu phiên hợp lệ, cùng nhãn **Đã lưu trên thiết bị — chờ đồng bộ**.

Không chuyển toàn bộ màn hình thành `Error` chỉ vì chưa có mạng, nếu Room vẫn có dữ liệu có thể đọc. WorkManager xử lý retry, còn UiState phản ánh các chiều trạng thái phù hợp.

## 17. Tình huống offline-first và sự thay đổi dữ liệu

Một quy trình điển hình:

~~~mermaid
sequenceDiagram
    participant UI as Compose
    participant VM as NoteDetailViewModel
    participant Repo as Repository
    participant Room as Room
    participant Work as WorkManager
    participant API as Máy chủ
    UI->>VM: Mở route (A,42)
    VM->>Repo: observeAccessibleNote(A,42)
    Repo->>Room: Query theo ownerId + noteId
    Room-->>VM: Note A/42 cục bộ
    VM-->>UI: Content
    UI->>VM: Lưu chỉnh sửa
    VM->>Room: Ghi A/42, pendingSync=true
    Room-->>UI: Content cập nhật cục bộ
    Work->>Room: Đọc bản ghi A/42 chờ đồng bộ
    Work->>API: Gửi A/42 sau kiểm tra quyền
    API-->>Work: Xác nhận
    Work->>Room: Đánh dấu pendingSync=false
    Room-->>UI: Content phiên bản mới
~~~

Route không thay đổi trong suốt luồng này: `accountId="A"`, `noteId=42` vẫn là đích. Điều thay đổi là **nội dung** lấy từ Room, nhờ đó UI không cần giữ một bản sao cũ trong back stack.

### 17.1. Nếu người dùng sửa nội dung trong lúc nhận dữ liệu mới

Repository/Room có thể phát bản ghi vừa đồng bộ trong khi màn sửa đang có **bản nháp chưa lưu**. Không được tự động lấy bản ghi mới từ Room và ghi đè toàn bộ `TextField` đang nhập.

Cần phân biệt:

- `persistedNote`: snapshot đã lưu/đồng bộ theo nguồn dữ liệu.
- `draft`: nội dung đang được người học chỉnh sửa.
- `hasUnsavedChanges` và revision: bản nháp có khác snapshot đã lưu hay không.

Chính sách hợp nhất xung đột là nghiệp vụ riêng. Điểm quan trọng ở đây: **ID trên route không phải bản nháp**, và việc tải lại theo ID cần bảo toàn chỉnh sửa chưa lưu theo hợp đồng màn sửa.

## 18. Đổi hướng thiết bị, process recreation và back stack

Một ứng dụng Android có thể trải qua:

1. Recomposition khi state Compose thay đổi.
2. Activity recreation do thay đổi cấu hình như xoay màn hình.
3. System-initiated process death khi ứng dụng ở nền và sau đó khôi phục Activity với saved state.
4. Người dùng chủ động kết thúc task hoặc force-stop.

**Điều hướng bằng ID nhỏ** giúp trường hợp 2 và một số trường hợp 3 dễ khôi phục hơn: framework không cần serialize `Note` lớn, chỉ cần bảo toàn route/arguments rồi ViewModel đọc lại Room.

Nhưng không nên khẳng định `SavedStateHandle` **luôn** tồn tại trong tất cả bốn trường hợp. Hệ thống không hứa khôi phục saved state sau mọi kiểu đóng ứng dụng. Dữ liệu nghiệp vụ phải nằm trong Room/nguồn bền vững; những draft quan trọng cần chiến lược lưu riêng.

### 18.1. Navigation graph và back stack là trạng thái điều hướng

Khi người dùng ở `NoteDetailRoute("A", 42)`, back stack ghi nhận destination và arguments. Quay lại danh sách dùng `popBackStack()` hoặc cơ chế Back của Navigation.

Không cần truyền nguyên `Note` ngược về danh sách để “cập nhật item”: nếu danh sách quan sát Room, thao tác lưu trong màn sửa cập nhật Room rồi danh sách nhận snapshot mới.

### 18.2. SavedStateHandle chỉ nên giữ tham số UI nhỏ

Ví dụ màn chi tiết có tab đang chọn:

~~~kotlin
val selectedTab = savedStateHandle.getStateFlow(
    key = "detail_selected_tab",
    initialValue = 0
)
~~~

Giá trị nhỏ này có thể được khôi phục theo cơ chế saved state. Nội dung dài của note vẫn tải từ Room. Không dùng SavedStateHandle làm kho chứa danh sách ghi chú, ảnh hoặc byte array lớn.

## 19. Tránh route chuỗi thủ công khi đã có typed routes

Một dạng navigation cũ thường viết:

~~~kotlin
navController.navigate(
    "accounts/" + accountId + "/notes/" + noteId
)
~~~

Vấn đề:

- Có thể viết sai tên tham số hoặc vị trí.
- Nếu ID chứa ký tự đặc biệt như `/`, `?`, `#`, route string cần xử lý encode/decode đúng.
- Việc đổi kiểu `noteId` không được compiler bảo vệ nhiều bằng typed routes.
- Rất dễ ghép thêm thông tin không nên nằm trong route.

Dùng:

~~~kotlin
navController.navigate(
    NoteDetailRoute(
        accountId = accountId,
        noteId = noteId
    )
)
~~~

Type-safe routes giảm lỗi do gõ route string và xử lý đối số theo hợp đồng đã khai báo. Tuy vậy, nó **không bảo đảm** ID tồn tại hoặc caller có quyền xem — đó vẫn là việc của repository/backend.

### 19.1. Nếu dự án chưa dùng Navigation 2.8+

Với dự án dùng API route string, có thể khai báo pattern và arguments rõ ràng:

~~~kotlin
composable(
    route = "accounts/{accountId}/notes/{noteId}",
    arguments = listOf(
        navArgument("accountId") {
            type = NavType.StringType
        },
        navArgument("noteId") {
            type = NavType.LongType
        }
    )
) { entry ->
    val accountId =
        requireNotNull(entry.arguments?.getString("accountId"))

    val noteId =
        requireNotNull(entry.arguments?.getLong("noteId"))

    NoteDetailScreenRoute(
        accountId = accountId,
        noteId = noteId,
        onBack = {}
    )
}
~~~

Đoạn này cần import `NavType`, `navArgument` và code điều phối thực. Khi tự xây URL để `navigate()`, cần encode đúng từng path segment/argument và parse theo hợp đồng; đừng nối raw input từ người dùng trực tiếp vào route.

**Không trộn tùy tiện** typed routes và string-pattern routes cho cùng một destination chỉ vì muốn hỗ trợ cả hai. Chọn API phù hợp với phiên bản thư viện, thống nhất một graph và chuyển đổi có kế hoạch.

### 19.2. Truyền JSON/Parcelable có thể hoạt động nhưng không phải mặc định

Navigation hỗ trợ những cơ chế argument khác nhau tùy API, bao gồm một số custom type. Chúng có ích cho tình huống phù hợp, nhưng nếu màn đích có thể tra bản ghi theo ID, việc serializing cả entity để tránh một query cục bộ thường tạo thêm vấn đề: dữ liệu cũ, kích thước, khôi phục, bảo mật và coupling.

## 20. Kiểm thử: route đúng chưa đủ, dữ liệu và quyền phải đúng

Cần kiểm thử nhiều tầng thay vì chỉ xác nhận khi bấm item thì route thay đổi.

### 20.1. Ma trận kiểm thử

| Kịch bản | Hành động | Kết quả mong đợi |
|---|---|---|
| Chọn ghi chú A/42 | Bấm item trong danh sách A | Destination nhận đúng hai khóa |
| A/42 tồn tại và phiên A hợp lệ | Repo phát Found | UI hiển thị Content A/42 |
| A/42 không tồn tại | Repo phát Missing | Hiện NotFound/NotCached đúng hợp đồng |
| ID khác phạm vi tài khoản | Route B/42 khi session A | Không hiển thị B/42; AccessDenied hoặc hướng xác thực |
| B/42 cũng tồn tại | Tạo A/42 và B/42 | Không lẫn dữ liệu dù noteId bằng nhau |
| Deep link bị sửa ID | Thay A/42 thành B/42 | Kiểm tra quyền, không lộ ghi chú |
| Đổi tài khoản | Đang ở A/42, đăng xuất rồi vào B | A/42 không còn được xem |
| Xoay thiết bị | Đang ở A/42 rồi rotate | Route ID khôi phục, nội dung lấy lại từ Room |
| System process recreation có saved state | Hệ thống tái tạo Activity | Màn đích tải lại theo ID, không cần serialized Note |
| Ghi chú bị xóa ở nơi khác | Room phát null/tombstone | UI cập nhật NotFound theo hợp đồng |
| Đang offline | A/42 đã cache trong Room | Vẫn xem được nội dung cục bộ |
| Worker đồng bộ | Room đổi nội dung hoặc pending | UI thay đổi không cần navigate lại |
| Chỉnh sửa rồi Back | Room ghi thành công | Danh sách nhận dữ liệu mới |
| Lỗi đọc Room | Repository phát exception | Error và retry phù hợp, không coi là Missing |
| Chọn liên tục hai item | A/42 → A/43 nhanh | Màn đích hiện đúng item hiện hành, không lẫn snapshot |
| ID chứa ký tự đặc biệt | Dùng String noteId nếu cần | Encode/parse đúng, không vỡ route |

### 20.2. Unit test cho cặp khóa

Nếu `noteId` chỉ duy nhất theo tài khoản, test repository với hai bản ghi có cùng ID:

~~~kotlin
@Test
fun findNoteIsScopedByAccount() = runTest {
    val aNote = NoteEntity(
        ownerId = "A",
        noteId = 42L,
        title = "Ghi chú A",
        content = "Nội dung riêng A",
        isPinned = false,
        pendingSync = false
    )

    val bNote = aNote.copy(
        ownerId = "B",
        title = "Ghi chú B",
        content = "Nội dung riêng B"
    )

    // Chèn cả aNote và bNote trong Room test database.
    // Sau đó thu thập DAO.observeNote("A", 42) và
    // DAO.observeNote("B", 42), xác nhận nội dung khác nhau.
}
~~~

Đây là dàn ý test; cần Room in-memory test database, hàm insert và coroutine test setup của dự án. Bài kiểm tra chính là **khóa ghép ownerId/noteId**, không chỉ số lượng bản ghi.

### 20.3. Navigation Compose test

Navigation cung cấp công cụ kiểm thử, ví dụ `TestNavHostController` trong dependency navigation-testing để kiểm tra destination và back stack. Với typed routes, có thể dùng `hasRoute<T>()` để xác nhận kiểu destination:

~~~kotlin
assertTrue(
    navController.currentBackStackEntry
        ?.destination
        ?.hasRoute<NoteDetailRoute>() == true
)
~~~

Để xác nhận **giá trị accountId/noteId**, cần đọc arguments từ back stack entry bằng `toRoute<NoteDetailRoute>()` và so sánh với dữ liệu kỳ vọng.

~~~kotlin
val route = requireNotNull(
    navController.currentBackStackEntry
).toRoute<NoteDetailRoute>()

assertEquals("A", route.accountId)
assertEquals(42L, route.noteId)
~~~

Ví dụ cần test nav controller được thiết lập với graph, `assertTrue`/`assertEquals` và import Navigation tương ứng. Test chỉ kiểm tra route **không đủ** để khẳng định kiểm tra quyền đúng; bổ sung repository/ViewModel tests cho `AccessDenied`.

### 20.4. Fake repository cho ViewModel

Một fake có thể trả:

~~~kotlin
class FakeNotesRepository : NotesRepository {
    val result = MutableStateFlow<NoteLookup>(
        NoteLookup.Missing
    )

    override fun observeAccessibleNote(
        requestedAccountId: String,
        noteId: Long
    ): Flow<NoteLookup> = result
}
~~~

Đây là một fake tối giản cho một cặp khóa. Một fake đầy đủ nên lưu cả cặp yêu cầu, kiểm tra account và mô phỏng session đổi. Khi kiểm thử `stateIn(WhileSubscribed)`, phải có collector hoạt động; nếu không, test có thể chỉ thấy giá trị `Loading` ban đầu.

### 20.5. Kiểm thử deep link như đầu vào không tin cậy

Tạo Intent/URL có các cặp ID hợp lệ và không hợp lệ:

- Thiếu noteId.
- noteId sai định dạng.
- accountId khác phiên.
- noteId không tồn tại.
- Người dùng chưa đăng nhập.
- URL thuộc domain/path không được ứng dụng khai báo.
- Bản ghi bị xóa sau khi URL được mở.

Không để parser exception làm ứng dụng crash khi có đầu vào bên ngoài bị sai. Lớp navigation và xử lý intent cần dự kiến những trường hợp không match; repository phải xác minh quyền **sau khi parse thành công**.

## 21. Bài thực hành: danh sách ghi chú đến chi tiết theo ID

**Bối cảnh.** Bạn xây dựng ứng dụng học tập Android bằng Kotlin và Jetpack Compose. Người dùng có thể đăng nhập hai tài khoản A và B. Mỗi tài khoản có ghi chú lưu trong Room, hoạt động offline và có trạng thái chờ đồng bộ bằng WorkManager. Mỗi ghi chú có `ownerId: String` và `noteId: Long`; noteId **chỉ cần duy nhất trong phạm vi một tài khoản**.

Dữ liệu minh họa gồm các bản ghi độc lập:

| ownerId | noteId | title | pendingSync |
|---|---:|---|---|
| A | 42 | Coroutine cơ bản | false |
| A | 43 | StateFlow | true |
| B | 42 | Room thực hành | true |

Tài khoản B cũng có noteId 42 nhưng không được nhìn thấy nội dung A/42.

### Yêu cầu

1. Tạo ba type-safe routes: danh sách tài khoản, danh sách ghi chú theo account, chi tiết note theo `accountId` và `noteId`.
2. Tạo NavHost để từ tài khoản A vào danh sách A, từ đó mở ghi chú A/42 chỉ bằng hai ID.
3. Giải thích vì sao truyền toàn bộ entity `Note` vào `NoteDetailRoute` không phù hợp.
4. Khai báo Room entity có khóa ghép `(ownerId, noteId)` và DAO quan sát ghi chú theo cả hai mã.
5. Dùng `SavedStateHandle.toRoute<NoteDetailRoute>()` trong ViewModel để lấy khóa, gọi repository và công khai `StateFlow<NoteDetailUiState>`.
6. Thiết kế trạng thái `Loading`, `Content`, `NotFound`, `AccessDenied`, `Error`.
7. Đưa ra hành vi khi route yêu cầu A/42 nhưng session hiện tại là B.
8. Thử mở ghi chú khi offline: dữ liệu đã lưu Room có thể hiển thị ra sao, WorkManager cập nhật `pendingSync` như thế nào?
9. Kiểm tra khi Android tái tạo Activity: phải khôi phục route và truy lại Room, không dựa vào bản sao Note trên back stack.
10. Viết ít nhất tám trường hợp kiểm thử bao gồm hai bản ghi cùng noteId, account đổi, deep link không hợp lệ và ghi chú bị xóa.

### Hướng tự đối chiếu

Một route đúng hướng:

~~~kotlin
@Serializable
data class NoteDetailRoute(
    val accountId: String,
    val noteId: Long
)
~~~

Một nơi mở màn hình:

~~~kotlin
navController.navigate(
    NoteDetailRoute(
        accountId = selectedAccountId,
        noteId = selectedNoteId
    )
)
~~~

Một truy vấn phù hợp cho database nhiều account:

~~~kotlin
@Query(
    "SELECT * FROM notes " +
    "WHERE ownerId = :accountId AND noteId = :noteId LIMIT 1"
)
fun observeNote(
    accountId: String,
    noteId: Long
): Flow<NoteEntity?>
~~~

Các điểm cần tự kiểm tra:

- `NoteDetailRoute` không chứa nội dung, ảnh, file hoặc token.
- `SavedStateHandle` có thể phục hồi hai ID trong những tình huống được hỗ trợ; dữ liệu nguồn lấy lại từ Room.
- Nếu query `A/42` và `B/42` cho cùng một nội dung dù dữ liệu khác nhau, triển khai đã có lỗi scope.
- Màn đích phải xác minh session/quyền; việc có ID **không chứng minh quyền sở hữu**.
- Nếu Note bị xóa, UI có trạng thái hợp lệ thay vì crash vì ép non-null.
- Nếu WorkManager cập nhật ghi chú trong Room, màn chi tiết nhận bản mới qua Flow mà không điều hướng lại.

### Câu hỏi mở rộng

Giả sử ứng dụng cho phép mở `https://learn.example.org/notes/A/42` từ trình duyệt. Người dùng đổi link thành B/42 rồi gửi cho tài khoản A. Bạn sẽ thiết kế hệ thống **xác thực, phân quyền, deep link và fallback** thế nào để không lộ thông tin của B? Nếu trong lúc mở link máy đang offline, Room có bản A/42 nhưng chưa có B/42, giao diện có thể kết luận chắc chắn điều gì và chưa được phép kết luận điều gì?

## 22. Checklist đưa vào dự án

- [ ] Route chỉ giữ ID/khóa nhỏ và những tham số điều hướng thật sự cần thiết.
- [ ] Không serialize toàn bộ Note, danh sách, ảnh, token hoặc nội dung riêng tư vào navigation arguments.
- [ ] ID có kiểu dữ liệu và phạm vi duy nhất rõ ràng: toàn cục hay theo account.
- [ ] Với schema nhiều tài khoản, truy vấn Room dùng `ownerId` cùng `noteId` khi cần.
- [ ] `accountId` trên route không được dùng làm bằng chứng quyền xem.
- [ ] Repository/backend xác minh session, owner và policy trước khi phát nội dung riêng tư.
- [ ] Màn chi tiết có UiState cho loading, content, không tìm thấy, không có quyền và lỗi.
- [ ] Màn đích tự lấy dữ liệu theo ID; không sống dựa vào snapshot của màn danh sách.
- [ ] Type-safe routes được dùng nhất quán với phiên bản Navigation Compose tương thích.
- [ ] Callback điều hướng được phát từ sự kiện, không thực thi lặp trong thân Composable.
- [ ] Destination ViewModel được tạo đúng owner và đọc route từ SavedStateHandle.
- [ ] Đổi account/đăng xuất khiến dữ liệu và back stack riêng tư được xử lý theo chính sách.
- [ ] Deep link được xem là đầu vào không tin cậy và cần kiểm tra quyền sau khi parse.
- [ ] Khi note bị xóa hoặc không có trong cache, UI có trạng thái riêng hợp lý.
- [ ] Room làm nguồn sự thật cục bộ; WorkManager đồng bộ nền theo ID đúng chủ sở hữu.
- [ ] Draft sửa chưa lưu được bảo vệ riêng, không truyền qua route.
- [ ] Đã kiểm thử khôi phục, bản ghi trùng ID ở hai tài khoản, offline và refresh.
- [ ] Không có dữ liệu cá nhân hoặc token được ghi vào log URL/route ngoài chủ đích.
- [ ] Đã kiểm tra accessibility, thao tác Back, màn hình nhỏ và lỗi navigation.

## 23. Tài liệu tham khảo

- [Android Developers — Pass data between destinations](https://developer.android.com/guide/navigation/use-graph/pass-data): ưu tiên truyền lượng dữ liệu tối thiểu và tra bản ghi qua khóa.
- [Android Developers — Type safety in Navigation Compose](https://developer.android.com/guide/navigation/design/type-safety): `@Serializable`, type-safe route, `composable<T>()` và `SavedStateHandle.toRoute<T>()`.
- [Android Developers — Migrating to type-safe Navigation](https://developer.android.com/guide/navigation/type-safe-destinations): điều kiện thư viện và di chuyển khỏi route strings.
- [Android Developers — Design your navigation graph](https://developer.android.com/guide/navigation/design): trách nhiệm destination, graph và navigation arguments.
- [Android Developers — Deep links](https://developer.android.com/guide/navigation/design/deep-link): deep link trong Navigation, URI và cấu hình ngoài ứng dụng.
- [Android Developers — Navigation Compose](https://developer.android.com/develop/ui/compose/navigation): điều hướng giữa các Composable.
- [Android Developers — SavedStateHandle](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate): lưu/khôi phục tham số UI nhỏ trong ViewModel.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): DAO/Flow và dữ liệu cục bộ.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): quản lý state và vòng đời màn hình.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền và đồng bộ bền vững.
- [Android Developers — App Links](https://developer.android.com/training/app-links/verify-android-applinks): xác minh domain và liên kết ngoài.

**Ghi nhớ:** điều hướng tới chi tiết ghi chú bằng **cặp khóa nhỏ `accountId` và `noteId`**, không phải bằng cách chuyển cả `Note` lớn qua back stack. Màn đích lấy các ID từ route/SavedStateHandle, xác minh phiên và quyền truy cập, quan sát Room qua repository, rồi phát UiState cho Compose. Khi WorkManager đồng bộ hoặc ghi chú được sửa/xóa, màn hình nhận trạng thái dữ liệu mới từ nguồn sự thật; nó không cần truyền lại object qua navigation. Cách làm này giúp route gọn, dễ khôi phục, giảm phụ thuộc giữa màn hình và tránh xem ID như cơ chế bảo mật.
