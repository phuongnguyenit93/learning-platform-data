# Tích hợp Android Jetpack theo nhu cầu kiến trúc

## 1. Mục tiêu: chọn thành phần Jetpack vì một vấn đề cụ thể

**Android Jetpack** là tập hợp thư viện, công cụ và hướng dẫn hỗ trợ phát triển Android. Những thành phần quen thuộc gồm Lifecycle, ViewModel, Navigation, Room, DataStore, Paging, WorkManager và các thư viện hỗ trợ Jetpack Compose. Chúng giải quyết các vấn đề khác nhau: trạng thái giao diện, vòng đời, cơ sở dữ liệu, công việc có thể trì hoãn, phân trang hoặc tích hợp với API Android.

Tuy nhiên, **Jetpack không phải một bộ khung bắt buộc phải cài đầy đủ**. Cài mọi thư viện chỉ vì chúng cùng thuộc Jetpack khiến cây dependency nặng, tăng chi phí học và có thể làm kiến trúc khó hiểu. Kiến trúc tốt bắt đầu bằng **yêu cầu sản phẩm và ranh giới trách nhiệm**, rồi mới chọn thư viện thực hiện từng trách nhiệm.

Xét ứng dụng **Nhật ký công việc ngoại tuyến** trên Android:

- Người dùng tạo ghi chú, đánh dấu đã làm và xem danh sách.
- Khi mất mạng, ghi chú vẫn được lưu trên thiết bị và chờ đồng bộ.
- Màn hình có thể bị xoay, đưa xuống nền hoặc được hệ điều hành tạo lại.
- Đồng bộ cần được thực hiện khi điều kiện mạng cho phép, ngay cả khi màn hình đã đóng.
- Người dùng có thể đính kèm ảnh bằng trình chọn ảnh phù hợp.
- Đội phát triển cần unit test logic nghiệp vụ và integration test database/tác vụ nền.

Sau bài học, bạn có thể lập bản đồ **yêu cầu → thành phần Jetpack → vị trí trong kiến trúc → phép kiểm thử**, thay vì lựa chọn theo mức độ phổ biến của thư viện.

### Kết quả học tập

1. Giải thích vai trò và giới hạn của Lifecycle, ViewModel, Navigation, Room, DataStore, Paging, WorkManager, Hilt và CameraX.
2. Đặt thư viện đúng tầng UI, data, platform hoặc composition root để hạn chế phụ thuộc vòng.
3. Phân biệt trạng thái UI, trạng thái có thể khôi phục và dữ liệu nghiệp vụ phải lưu bền vững.
4. Kết hợp Jetpack với vòng đời Activity/Fragment, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền.
5. Chọn tập dependency tối thiểu theo nhu cầu, kiểm soát phiên bản và xác minh trên thiết bị Android thực.

## 2. Bản đồ nhu cầu kiến trúc và thành phần Jetpack

| Nhu cầu thực tế | Thành phần đáng cân nhắc | Vị trí chủ yếu | Lưu ý về giới hạn |
|---|---|---|---|
| Quan sát vòng đời Activity/Fragment, ngừng nhận cập nhật khi UI không hoạt động. | **Lifecycle**, lifecycle-aware APIs. | UI/platform. | Lifecycle không tự lưu dữ liệu nghiệp vụ. |
| Giữ trạng thái trình bày qua một số thay đổi cấu hình. | **ViewModel**. | Presentation. | ViewModel không bảo đảm tồn tại sau khi tiến trình bị kết thúc. |
| Khôi phục trạng thái UI nhỏ sau tái tạo được hỗ trợ. | **SavedStateHandle**, `rememberSaveable`. | Presentation/UI. | Không dành cho dữ liệu lớn, bí mật hoặc thay thế database. |
| Xây giao diện khai báo từ trạng thái. | **Jetpack Compose** và lifecycle-aware state collection. | UI. | Không bắt buộc khi dự án đang dùng Views/XML và chưa có lợi ích chuyển đổi rõ. |
| Điều hướng theo các màn hình và back stack. | **Navigation**, Navigation Compose nếu phù hợp. | UI/app. | Không đặt đối tượng nặng/nhạy cảm vào route argument. |
| Lưu dữ liệu có cấu trúc, quan hệ và truy vấn. | **Room** trên SQLite. | Data. | Cần schema, migration và test; không thay logic đồng bộ server. |
| Lưu cấu hình nhỏ có kiểu và cập nhật bất đồng bộ. | **DataStore**. | Data/settings. | Không thay thế database cho bảng ghi chú; không tự mã hóa bí mật. |
| Hiển thị danh sách lớn theo trang. | **Paging**. | Data + presentation. | Có chi phí quản lý key, loading, retry và tính nhất quán. |
| Công việc bền vững có thể trì hoãn, có ràng buộc mạng. | **WorkManager**. | Platform/background. | Không bảo đảm thực thi đúng thời điểm hoặc được chạy mãi. |
| Cấp implementation qua dependency injection. | **Hilt** hoặc DI tương đương. | Composition root và các điểm Android entry. | Không bắt buộc với dự án nhỏ; DI không sửa tự động kiến trúc phụ thuộc sai. |
| Tích hợp camera theo vòng đời có kiểm soát. | **CameraX** khi cần luồng camera riêng. | Platform feature. | Đặt quyền và release tài nguyên đúng vòng đời; không cần CameraX chỉ để chọn ảnh có sẵn. |
| Nhận kết quả từ hoạt động hệ thống như chọn ảnh hoặc yêu cầu quyền. | **Activity Result APIs**. | UI/platform. | Quy trình quyền thực tế phụ thuộc API và phiên bản Android. |
| Khởi tạo một số thành phần khi app bắt đầu. | **App Startup** khi có nhu cầu. | Application. | Khởi tạo quá nhiều làm tăng startup time; không phải mọi SDK đều cần dùng nó. |

**Quan trọng:** “AndroidX” là không gian phát hành nhiều thư viện Jetpack và thư viện hỗ trợ khác; không phải cứ có prefix `androidx.*` là phù hợp với mọi ứng dụng. Cần đọc mô tả, compatibility và trách nhiệm của từng thành phần.

## 3. Từ yêu cầu sản phẩm đến lựa chọn thư viện

Trước khi thêm dependency, hãy trả lời các câu hỏi:

1. **Vấn đề là gì?** Ví dụ màn hình mất dữ liệu sau xoay, lưu trữ trùng lặp, công việc đồng bộ bị dừng hoặc danh sách quá lớn.
2. **Phạm vi tồn tại của trạng thái là bao lâu?** Một lần render, một màn hình, một phiên làm việc, qua việc tiến trình bị hệ điều hành kết thúc hay qua các bản nâng cấp ứng dụng?
3. **Tính năng thuộc tầng nào?** View, ViewModel/state holder, use case, repository hay adapter Android?
4. **Có ràng buộc OS nào?** Permission, lifecycle, hạn chế chạy nền, storage access, minSdk/targetSdk và trạng thái thiết bị.
5. **Có thể xác minh thế nào?** Unit test, instrumented test, migration test, background test hoặc phép thử trên thiết bị thật.
6. **Chi phí tích hợp có đáng không?** Dependency bổ sung, version compatibility, thời gian học, tốc độ build và khả năng vận hành.

Một sơ đồ gợi ý:

~~~mermaid
flowchart TD
    A[Phát hiện nhu cầu kỹ thuật] --> B{Cần dữ liệu bền vững?}
    B -->|Có cấu trúc / truy vấn| R[Room + Repository]
    B -->|Cài đặt nhỏ| DS[DataStore]
    B -->|Không| C{Vấn đề thuộc UI / vòng đời?}
    C -->|Có| L[Lifecycle / ViewModel / Compose / Navigation theo nhu cầu]
    C -->|Không| D{Công việc phải tồn tại ngoài màn hình?}
    D -->|Có, được trì hoãn| W[WorkManager + repository]
    D -->|Không| E[API nền tảng / Kotlin đơn giản]
    R --> F[Kiểm tra dependency & thử nghiệm]
    DS --> F
    L --> F
    W --> F
    E --> F
~~~

Sơ đồ chỉ minh họa **một lối suy nghĩ**, không phải lựa chọn loại trừ nhau: ứng dụng có thể dùng Room và WorkManager cùng ViewModel khi có đủ nhu cầu. Quy tắc là **mỗi thư viện phải giải quyết một vấn đề được xác định**, không dùng thư viện này để làm nhiệm vụ của thư viện khác.

## 4. Ranh giới tầng và hướng phụ thuộc

Một thiết kế phổ biến cho ứng dụng Android có ba khu vực chính:

- **UI/presentation:** Activity hoặc màn hình Compose, các UI component, ViewModel/state holder; nhận tương tác và dựng giao diện từ state.
- **Domain:** entity, quy tắc nghiệp vụ và use case; ở dự án nhỏ có thể không cần một module domain riêng, nhưng trách nhiệm nghiệp vụ phải rõ.
- **Data + platform:** repository implementation, Room DAO, HTTP client, DataStore, adapter permission/camera, background worker và SDK gốc.

~~~mermaid
flowchart TB
    App[app / Composition root] --> UI[UI: Compose / Views]
    App --> Impl[Data: repository implementation]
    App --> BG[Platform: WorkManager worker]
    UI --> VM[ViewModel / UI state]
    VM --> Domain[Use case + repository contract]
    Impl --> Domain
    Impl --> DB[Room / DataStore / HTTP]
    BG --> Domain
    BG --> Scheduler[Android WorkManager APIs]
~~~

Mũi tên mô tả **phụ thuộc mã nguồn hoặc mối quan hệ trách nhiệm**, không phải luôn mô tả thứ tự gọi lúc chạy. Ở một triển khai dạng nhiều module, tầng app có thể cung cấp implementation cho interface ở domain qua composition root; UI không cần import DAO cụ thể.

**Đừng đưa Room entity vào mọi Composable, gọi WorkManager trực tiếp từ DAO hoặc lưu dữ liệu nghiệp vụ trong NavController.** Khi một phần mềm bị đặt sai tầng, các màn hình bắt đầu phụ thuộc chặt vào hạ tầng, khó unit test và khó thay thư viện.

### 4.1. Phân biệt việc “dùng Jetpack” với “có kiến trúc”

Ứng dụng có thể có ViewModel nhưng vẫn khó bảo trì nếu ViewModel trực tiếp tạo Room database, gọi mọi REST endpoint, xin permission và điều hướng. Tương tự, code có nhiều repository interface nhưng vẫn có phụ thuộc vòng nếu data import ngược UI.

Nguyên tắc cần giữ là **hợp đồng rõ, nguồn dữ liệu có thẩm quyền, vòng đời đúng và hiệu ứng bất đồng bộ được xử lý tại nơi phù hợp**. Thư viện chỉ hỗ trợ hiện thực nguyên tắc.

## 5. Lifecycle, ViewModel và khôi phục trạng thái

### 5.1. Vòng đời màn hình không phải vòng đời ứng dụng

Android có thể tạo lại Activity khi thay đổi cấu hình; Fragment có thêm vòng đời riêng cho **View** của nó. Màn hình cũng có thể tạm ngừng, dừng hoặc bị hệ điều hành loại bỏ tiến trình để giải phóng tài nguyên.

| Thành phần / cơ chế | Tồn tại theo phạm vi nào? | Nên giữ gì? |
|---|---|---|
| `remember` (Compose) | Trong composition đang được giữ. | Trạng thái UI cục bộ ngắn hạn. |
| `rememberSaveable` | Trạng thái nhỏ có thể lưu/khôi phục qua cơ chế saved instance state được hỗ trợ. | Giá trị nhập liệu nhỏ, lựa chọn UI đơn giản. |
| **ViewModel** | Theo `ViewModelStoreOwner` như Activity, Fragment hoặc navigation destination; thường sống qua thay đổi cấu hình của owner. | UI state, điều phối luồng dữ liệu và use case. |
| **SavedStateHandle** | Trạng thái nhỏ gắn với ViewModel để khôi phục trong những tình huống hệ thống hỗ trợ saved state. | Filter, ID đã chọn, draft ngắn nếu thích hợp. |
| **Room/DataStore/file** | Lưu trữ bền vững do ứng dụng quản lý. | Ghi chú đã lưu, tùy chọn và dữ liệu cần sống lâu hơn phiên UI. |

**Không dùng ViewModel làm database.** ViewModel sống qua một số thay đổi cấu hình nhưng không tồn tại vĩnh viễn nếu tiến trình bị kết thúc. Ngược lại, Room giữ được dữ liệu trên thiết bị theo chính sách ứng dụng nhưng không biết một nút loading nên hiển thị thế nào.

### 5.2. ViewModel công bố state, không giữ View cụ thể

ViewModel nên nhận repository/use case qua constructor, công bố `StateFlow` hoặc observable state và biến thao tác người dùng thành lệnh nghiệp vụ. View quan sát rồi render; ViewModel **không cần giữ tham chiếu Activity, Fragment hay View**, tránh rò rỉ vòng đời.

Ví dụ hợp đồng đơn giản (các import được lược bỏ):

~~~kotlin
data class Note(val id: String, val text: String)

interface NotesRepository {
    fun observeNotes(): Flow<List<Note>>
    suspend fun save(note: Note)
}

class NotesViewModel(
    private val notesRepository: NotesRepository
) : ViewModel() {
    val notes: StateFlow<List<Note>> =
        notesRepository.observeNotes().stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = emptyList()
        )

    fun saveNote(note: Note) {
        viewModelScope.launch {
            notesRepository.save(note)
        }
    }
}
~~~

Đây là **mẫu tối giản để thấy hướng phụ thuộc**. Code production phải xử lý lỗi, trạng thái đang lưu, kiểm tra dữ liệu, hủy thao tác và tránh nhấn Lưu hai lần. Chẳng hạn lỗi disk-full không được làm UI thông báo sai rằng dữ liệu đã đồng bộ.

**Không kết luận danh sách rỗng là đã tải xong:** `initialValue = emptyList()` có thể được hiển thị trước khi Room trả kết quả. Nếu sản phẩm cần phân biệt Loading và danh sách thực sự rỗng, dùng một `NotesUiState` có trường loading hoặc một sealed state thích hợp.

### 5.3. Quan sát theo vòng đời

Trong Jetpack Compose, có thể dùng `collectAsStateWithLifecycle()` cho `Flow`/`StateFlow` từ ViewModel. Trong UI dựa trên Views, có thể thu thập Flow qua `repeatOnLifecycle` khi owner đạt trạng thái mong muốn và dừng thu thập khi không còn ở trạng thái đó.

~~~kotlin
// Bên trong một @Composable có ViewModel đã được cấp đúng scope.
val notes by viewModel.notes.collectAsStateWithLifecycle()

LazyColumn {
    items(notes, key = { note -> note.id }) { note ->
        Text(note.text)
    }
}
~~~

Ví dụ dùng `androidx.lifecycle:lifecycle-runtime-compose` và các import Compose phù hợp. Với Fragment có View riêng, cần chọn `viewLifecycleOwner` khi quan sát UI theo vòng đời View để tránh cập nhật View đã bị hủy.

## 6. Compose và Navigation: đưa sự kiện vào, state đi ra

**Jetpack Compose** là toolkit giao diện khai báo. Thay vì lặp lệnh “đổi chữ ở TextView”, Composable biểu diễn giao diện từ **state hiện tại**. Dữ liệu có thể chảy một chiều:

~~~mermaid
flowchart LR
    User[Người dùng] --> View[Composable]
    View -->|onSave / onSearch| VM[ViewModel]
    VM -->|Gọi use case| Repo[Repository]
    Repo -->|Flow / kết quả| VM
    VM -->|UiState| View
~~~

### 6.1. State hoisting và side effect

Nếu nhiều Composable cần biết cùng một trạng thái, có thể **đưa state lên cấp sở hữu hợp lý** (state hoisting), truyền dữ liệu xuống và callback lên. Không cần chuyển mọi biến cục bộ sang ViewModel: trạng thái mở/đóng một menu chỉ dùng trong Composable có thể ở UI, trong khi danh sách ghi chú từ database nên do tầng data cung cấp qua ViewModel.

Compose có cơ chế effect như `LaunchedEffect` để phối hợp công việc gắn với composition. Tuy vậy, **không khởi chạy sync nền bền vững chỉ trong `LaunchedEffect`**, bởi effect có thể bị hủy khi Composable rời cây UI. Việc cần chạy độc lập khỏi màn hình phải được chuyển đến tầng dữ liệu/công việc nền phù hợp.

Không gọi repository hoặc khởi động các side effect không kiểm soát trực tiếp trong thân Composable, vì **recomposition có thể xảy ra nhiều lần**.

### 6.2. Navigation có trách nhiệm gì?

Navigation/Navigation Compose quản lý destination và back stack khi ứng dụng có nhiều màn hình. Hạn chế truyền object dữ liệu lớn hoặc nhạy cảm qua route; thông thường chỉ truyền **ID ổn định**, sau đó màn hình đích dùng repository tải lại dữ liệu từ nguồn có thẩm quyền.

Không xem NavController là nơi sở hữu toàn bộ trạng thái nghiệp vụ. ViewModel có scope theo màn hình hoặc navigation graph khi có nhu cầu chia sẻ state; cần hiểu khi một destination bị pop, ViewModel thuộc scope đó cũng có thể bị dọn.

Nếu ứng dụng chỉ có một màn hình đơn giản, chưa chắc cần Navigation. Nếu đã có nhiều luồng điều hướng phức tạp, thư viện có thể giúp quản lý back stack và deep link nhất quán hơn so với việc mọi View tự khởi chạy Activity tùy tiện.

## 7. Room: nguồn dữ liệu cục bộ cho ứng dụng offline-first

**Room** tạo lớp trừu tượng có kiểm tra ở thời điểm biên dịch trên SQLite, thông qua `Entity`, `DAO` và `RoomDatabase`. Trong ứng dụng ghi chú, nguồn dữ liệu cục bộ có thể là **nguồn có thẩm quyền cho những gì người dùng thấy đã được lưu trên thiết bị**, còn mạng đồng bộ là quá trình cập nhật nó.

### 7.1. Entity, DAO và database

Ví dụ Kotlin đơn giản (các import và cấu hình Gradle được lược bỏ):

~~~kotlin
@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: String,
    val text: String,
    val localRevision: Long,
    val pendingSync: Boolean
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY id")
    fun observeAll(): Flow<List<NoteEntity>>

    @Query("SELECT * FROM notes WHERE pendingSync = 1")
    suspend fun pending(): List<NoteEntity>

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        "UPDATE notes SET pendingSync = 0 " +
        "WHERE id = :id AND localRevision = :revision"
    )
    suspend fun markSynced(id: String, revision: Long): Int
}

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
~~~

Ở đây `localRevision` minh họa một số phiên bản của bản ghi trên thiết bị; **quy tắc sinh phiên bản cần được thiết kế khi ghi** để tăng đơn điệu cho cùng bản ghi. `markSynced` chỉ đánh dấu đồng bộ nếu phiên bản hiện tại vẫn trùng với phiên bản đã gửi; nếu người dùng sửa trong lúc request đang chạy, callback của lần gửi cũ không được xóa nhầm cờ chờ đồng bộ. Trường hợp xung đột giữa các thiết bị còn cần quy tắc server riêng; một số revision cục bộ **không tự giải quyết xung đột phân tán**.

**`version = 1` chỉ là ví dụ cơ sở ban đầu.** Khi schema thay đổi trong app đã phát hành, phải định nghĩa và kiểm thử migration tương ứng. Đừng chọn xóa database khi migration thiếu nếu dữ liệu người dùng phải được giữ.

### 7.2. Repository che chi tiết Room khỏi UI

~~~kotlin
class RoomNotesRepository(
    private val dao: NoteDao
) : NotesRepository {
    override fun observeNotes(): Flow<List<Note>> =
        dao.observeAll().map { entities ->
            entities.map { entity ->
                Note(id = entity.id, text = entity.text)
            }
        }

    override suspend fun save(note: Note) {
        require(note.text.isNotBlank())
        // Minh họa: transaction tính revision và ghi dữ liệu
        // phải được triển khai thật tại tầng data để tránh race.
        dao.upsert(
            NoteEntity(
                id = note.id,
                text = note.text,
                localRevision = 1L,
                pendingSync = true
            )
        )
    }
}
~~~

**Giới hạn cố ý của ví dụ:** `localRevision = 1L` chỉ thể hiện bản ghi đầu tiên; dùng nguyên logic này để sửa ghi chú nhiều lần sẽ không còn bảo đảm phát hiện kết quả đồng bộ cũ. Implementation production cần tăng revision có tính nguyên tử trong transaction, hoặc thiết kế mã thay đổi/idempotency key phù hợp. Nên kiểm thử tình huống **chỉnh sửa trong khi đang đồng bộ**.

Repository thực tế nên trả trạng thái lưu/lỗi rõ ràng và điều phối thay đổi dữ liệu bằng transaction khi cần. Các lớp UI chỉ biết `Note` hoặc `NotesUiState`, không biết câu SQL, tên bảng và cách sinh khóa.

### 7.3. Khi nào Room đáng dùng?

Room có ích khi dữ liệu có quan hệ, cần truy vấn/lọc, transaction, quan sát bằng Flow và migration qua các phiên bản ứng dụng. Nếu chỉ lưu một lựa chọn theme hoặc một lá cờ onboarding, Room có thể là chi phí không cần thiết; DataStore phù hợp hơn.

Ngược lại, Room **không phải giải pháp đồng bộ server**: vẫn cần HTTP client, hợp đồng API, xử lý retry, token hết hạn, idempotency, thứ tự sự kiện và xung đột.

## 8. DataStore, SavedStateHandle và dữ liệu nhạy cảm

### 8.1. Chọn đúng nơi lưu

| Loại dữ liệu | Chọn cân nhắc | Vì sao |
|---|---|---|
| Trạng thái menu đang mở, con trỏ trong ô nhập. | `remember` hoặc `rememberSaveable` khi cần khôi phục. | Thuộc UI ngắn hạn, không cần SQL. |
| Filter đang chọn hoặc draft nhỏ có thể khôi phục khi hệ thống tái tạo. | `SavedStateHandle` hoặc state-saving API phù hợp. | Cần vượt qua tái tạo UI; không thay thế lưu dữ liệu lâu dài. |
| Theme, tùy chọn sắp xếp, cài đặt người dùng nhỏ. | **DataStore**. | Dữ liệu cấu hình nhỏ có thể quan sát/cập nhật bất đồng bộ. |
| Hàng trăm ghi chú, quan hệ ảnh, lịch sử đồng bộ. | **Room**. | Truy vấn, transaction và migration là nhu cầu thực. |
| Ảnh, tệp lớn hoặc media cache. | File storage/MediaStore và metadata thích hợp. | Không nên nhét toàn bộ tệp lớn vào DataStore. |
| Credential người dùng cần bảo vệ. | Thiết kế lưu trữ bảo mật phù hợp dựa trên **Android Keystore** hoặc giải pháp đã đánh giá. | DataStore thường **không tự mã hóa** và không biến secret client thành an toàn tuyệt đối. |

**DataStore** có các lựa chọn như Preferences DataStore và typed data storage theo serializer/schema phù hợp. Dữ liệu lớn, quan hệ nhiều bảng và cập nhật transaction phức tạp thường không thuộc phạm vi DataStore. Với một setting như chế độ tối, có thể công bố Flow từ repository và cho ViewModel quan sát.

Ví dụ ý tưởng lưu theme:

~~~kotlin
interface SettingsRepository {
    val darkModeEnabled: Flow<Boolean>
    suspend fun setDarkModeEnabled(enabled: Boolean)
}
~~~

Implementation DataStore thuộc tầng data; domain/presentation chỉ phụ thuộc interface. Với app đa thiết bị, một lựa chọn cục bộ không nhất thiết phải được đồng bộ: quyết định nào **thuộc thiết bị** và nào **thuộc tài khoản** là quy tắc sản phẩm.

### 8.2. Bảo mật và lưu trữ không được đánh đồng

Android Keystore là cơ chế quản lý khóa mã hóa, không phải một database tùy ý. Không đưa mật khẩu backend hoặc private key dùng chung vào `BuildConfig`, DataStore, Room hay resource của app. Nếu app cần gọi dịch vụ đặc quyền, backend phải giữ credential và xác minh quyền người dùng. Token đăng nhập của người dùng có thể cần lưu theo chính sách bảo vệ, hết hạn và thu hồi phù hợp; ngay cả khi lưu mã hóa trên thiết bị, nó vẫn không thể được coi là bí mật tuyệt đối trên một thiết bị bị kiểm soát.

## 9. WorkManager: công việc có thể trì hoãn, không gắn với màn hình

### 9.1. Đặt đúng vấn đề

Người dùng sửa ghi chú trong lúc offline. Ứng dụng đã lưu bản ghi xuống Room và muốn gửi thay đổi lên server khi mạng trở lại, kể cả khi màn hình chỉnh sửa đã đóng. Đây là bài toán **persistent, deferrable background work** đáng cân nhắc **WorkManager**.

WorkManager phối hợp với các cơ chế hệ thống để lên lịch tác vụ có thể trì hoãn, hỗ trợ constraint và retry; nó **không bảo đảm tác vụ chạy đúng một thời điểm đồng hồ** hoặc được thực thi bất chấp mọi hạn chế của OS. Việc người dùng force-stop ứng dụng, các chính sách nền, pin, mạng hoặc trạng thái thiết bị có thể ảnh hưởng thời điểm chạy. Không dùng WorkManager thay thế một tác vụ cần chạy tức thời gắn chặt với phiên UI, hay thay foreground service trong mọi trường hợp không phân biệt.

### 9.2. Ranh giới đề xuất

- **UI:** người dùng nhấn Lưu; ViewModel điều phối việc lưu cục bộ.
- **Repository/Room:** ghi dữ liệu và cờ `pendingSync` theo transaction thích hợp.
- **SyncScheduler:** interface phát yêu cầu đồng bộ, có thể có implementation dùng WorkManager.
- **Worker:** khi được hệ điều hành chạy, gọi use case `SyncPendingNotes` qua DI, lấy bản ghi chờ, gửi HTTP và cập nhật Room.
- **Màn hình:** quan sát trạng thái trong Room; không nhận callback trực tiếp từ Worker để giữ một View đã hết vòng đời.

~~~mermaid
flowchart TD
    U[Người dùng lưu ghi chú] --> Local[Repository ghi Room]
    Local --> Pending[Bản ghi pendingSync]
    Local --> Scheduler[SyncScheduler / WorkManager]
    Scheduler -->|Điều kiện mạng thỏa mãn| Worker[Worker]
    Worker --> API[Backend đã xác thực]
    API -->|Thành công / lỗi| Worker
    Worker -->|Cập nhật trạng thái| Pending
    Pending -->|Flow| Screen[UI state quan sát Room]
~~~

Ví dụ adapter lập lịch một công việc duy nhất (import được lược bỏ):

~~~kotlin
interface SyncScheduler {
    fun schedule()
}

class WorkManagerSyncScheduler(
    private val appContext: Context
) : SyncScheduler {
    override fun schedule() {
        val network = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()

        val request = OneTimeWorkRequestBuilder<SyncNotesWorker>()
            .setConstraints(network)
            .build()

        WorkManager.getInstance(appContext).enqueueUniqueWork(
            "notes-pending-sync",
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
~~~

`SyncNotesWorker` là class `CoroutineWorker` phải được **triển khai và đăng ký theo cơ chế tạo Worker của dự án**; nếu nó cần repository qua Hilt, cần cấu hình integration Hilt–WorkManager và WorkerFactory thích hợp. Ví dụ chỉ thể hiện điểm lập lịch, không phải toàn bộ chức năng sync.

**Hệ quả của `ExistingWorkPolicy.KEEP`:** khi đã có công việc cùng tên đang chờ/chạy, việc thêm công việc mới có thể không tạo yêu cầu tiếp theo. Nếu người dùng sửa ghi chú trong lúc Worker đang đồng bộ, ứng dụng vẫn phải bảo đảm **bản ghi pending mới sẽ được xử lý**: thiết kế Worker đọc hàng đợi nhất quán, kiểm tra còn pending trước khi kết thúc hoặc có cơ chế yêu cầu đợt tiếp theo. Không coi một lần gọi `enqueueUniqueWork` là bảo đảm mọi thay đổi tương lai đã được gửi.

### 9.3. Retry, dữ liệu thay đổi và auth

WorkManager hỗ trợ báo thành công, thất bại hoặc yêu cầu thử lại. Tuy nhiên, chiến lược đồng bộ cần **phân loại lỗi**:

| Kết quả | Hướng xử lý minh họa |
|---|---|
| Mất mạng hoặc lỗi server tạm thời. | Giữ bản ghi chờ và lên lịch retry có backoff phù hợp. |
| Token hết hạn, server trả `401`. | Chỉ refresh khi cơ chế auth cho phép; nếu cần đăng nhập lại, dừng retry vô hạn và phản ánh trạng thái chờ xác thực. |
| Dữ liệu vi phạm quy tắc server. | Ghi lại lỗi có thể xử lý; không thử lại vô hạn một payload sai cố định. |
| Đồng bộ thành công nhưng người dùng đã sửa bản ghi lần nữa. | Chỉ cập nhật trạng thái đã đồng bộ của **revision đã gửi**, không xóa cờ của revision mới. |
| Request gửi lặp vì retry hoặc app bị dừng giữa chừng. | Backend cần idempotency key, upsert hoặc cách bảo vệ khỏi tạo bản ghi trùng. |

Lựa chọn một công việc **định kỳ** cũng không biến tác vụ thành lịch chính xác; Android áp dụng các điều kiện, khoảng tối thiểu và tối ưu hóa nền. Nếu yêu cầu kinh doanh là thực hiện vào đúng phút trong mọi tình huống, cần xem lại yêu cầu và lựa chọn giải pháp hệ thống/server phù hợp thay vì hứa WorkManager có thể vượt giới hạn OS.

## 10. Paging: khi danh sách đủ lớn để cần phân trang

Nếu màn hình ghi chú chỉ có vài chục bản ghi, tải một danh sách Flow từ Room có thể đã đủ. **Paging** đáng cân nhắc khi danh sách rất dài hoặc dữ liệu đến từ API phân trang; nó quản lý yêu cầu theo trang, trạng thái tải và một số hành vi tải thêm.

Ví dụ DAO với PagingSource:

~~~kotlin
@Dao
interface PagedNoteDao {
    @Query("SELECT * FROM notes ORDER BY id DESC")
    fun pagingSource(): PagingSource<Int, NoteEntity>
}
~~~

Tầng repository có thể tạo `Pager`, cấp `PagingSource` và công bố `Flow<PagingData<Note>>` sau mapping phù hợp. Màn hình Compose có thể dùng `paging-compose` để hiển thị LazyColumn với `LazyPagingItems` và xử lý `loadState` (đang tải, lỗi, retry).

Nếu ứng dụng **offline-first** vừa có Room vừa có API phân trang, `RemoteMediator` là một lựa chọn để điều phối việc tải dữ liệu từ mạng vào database; UI tiếp tục quan sát dữ liệu cục bộ. Đổi lại, cần thiết kế remote key, transaction, xử lý kết thúc trang, invalidate và quy tắc làm mới. **Không thêm Paging chỉ vì mọi danh sách đều nên dùng Paging**; chi phí quản lý có thể cao hơn lợi ích với tập dữ liệu nhỏ.

## 11. Hilt: dependency injection tại ranh giới Android

**Hilt** hỗ trợ tạo và cấp dependency theo graph và scope của ứng dụng Android; nó giúp nối repository implementation, DAO, use case và ViewModel mà không phải tự truyền tay qua quá nhiều Activity. Hilt dựa trên Dagger và có tích hợp với một số thành phần Jetpack.

Ví dụ một cấu hình cấp database và repository (các import và khai báo plugin/compiler dependency được lược bỏ):

~~~kotlin
@Module
@InstallIn(SingletonComponent::class)
object NotesDataModule {
    @Provides
    @Singleton
    fun provideDatabase(
        @ApplicationContext context: Context
    ): NotesDatabase =
        Room.databaseBuilder(
            context,
            NotesDatabase::class.java,
            "notes.db"
        ).build()

    @Provides
    fun provideDao(database: NotesDatabase): NoteDao =
        database.noteDao()

    @Provides
    fun provideRepository(dao: NoteDao): NotesRepository =
        RoomNotesRepository(dao)
}
~~~

Với Hilt, ứng dụng cần thiết lập `@HiltAndroidApp`, entry point `@AndroidEntryPoint` và ViewModel dùng `@HiltViewModel` với constructor có `@Inject` theo hướng dẫn tương ứng. Không thể chép riêng module trên rồi giả định Hilt hoạt động nếu thiếu plugin, processor và cấu hình app.

**Phân biệt scope:** `@Singleton` có ý nghĩa theo Hilt component được sử dụng, không phải cho phép giữ tham chiếu Activity trong một singleton. Database thường sống theo ứng dụng; trạng thái của màn hình nên theo ViewModel; các adapter sử dụng Context dài hạn nên nhận application context khi phù hợp.

### Khi không cần Hilt

Ứng dụng nhỏ có một repository và hai màn hình có thể nối dependency bằng constructor/factory thủ công. Điều này dễ hiểu và dễ kiểm thử. Nếu đội chưa cần quản lý graph phức tạp, Hilt có thể tạo thêm chi phí cấu hình annotation, generated code và thời gian build. **Dùng DI thủ công tốt vẫn có thể đạt tính testable**.

Ngược lại, với hàng chục feature, nhiều variant và Worker cần dependency, việc có một quy ước Hilt nhất quán có thể giảm số điểm khởi tạo rời rạc. Không sử dụng service locator toàn cục trong use case để “giải quyết nhanh” việc thiếu dependency, vì điều đó che đầu vào thật của mã nghiệp vụ.

## 12. CameraX, quyền truy cập và Activity Result API

### 12.1. Chọn ảnh có sẵn khác với tạo luồng camera

Ứng dụng ghi chú cần **chọn một ảnh sẵn có** thường nên xem xét **Android Photo Picker** hoặc Activity Result API tương ứng trước khi tự xây luồng camera. Photo Picker cho phép người dùng chủ động chọn nội dung, giúp giảm yêu cầu quyền truy cập thư viện ảnh trong nhiều trường hợp.

Nếu sản phẩm cần **khung xem camera trực tiếp, chụp ảnh có điều khiển, phân tích khung hình hoặc xử lý mã vạch**, CameraX là lựa chọn phù hợp hơn. CameraX cung cấp use case như Preview, ImageCapture và ImageAnalysis, đồng thời hỗ trợ tích hợp lifecycle.

| Yêu cầu | Hướng lựa chọn | Kiểm tra bắt buộc |
|---|---|---|
| Người dùng chọn một ảnh đã lưu. | Photo Picker/Activity Result API. | Hủy chọn, URI hợp lệ, quyền truy cập URI sau khi app tạo lại. |
| Chụp ảnh đơn giản bằng ứng dụng khác. | Activity Result contract hoặc intent phù hợp, kèm cách lưu kết quả. | Cấp quyền URI, kích thước ảnh, ứng dụng camera không có sẵn hoặc bị hủy. |
| Camera preview và phân tích hình theo thời gian thực. | CameraX. | Permission camera, lifecycle, thiết bị yếu, ngắt và giải phóng camera. |
| Chụp/xử lý ảnh dài hạn khi app đang nền. | Đánh giá API và chính sách hệ điều hành riêng. | Không giả định CameraX hoặc WorkManager có thể duy trì camera tùy ý khi app bị đình chỉ. |

### 12.2. Gắn kết quả và permission đúng vòng đời

Activity Result APIs cho phép đăng ký handler và nhận kết quả có hợp đồng rõ hơn so với các callback kết quả cũ. Trong Compose, có thể dùng `rememberLauncherForActivityResult`. Với permission runtime, cần kiểm tra trạng thái hiện tại, hiển thị lời giải thích phù hợp trước khi yêu cầu khi cần, và xử lý trường hợp người dùng từ chối hoặc không muốn được hỏi lại.

Không xin mọi quyền ngay khi mở ứng dụng chỉ vì một SDK đã được thêm; hãy xin **theo tác vụ người dùng đang thực hiện**. Đối với Photo Picker, ưu tiên khả năng hệ thống cấp quyền chọn nội dung thay vì yêu cầu quyền đọc toàn thư viện khi không cần.

Một URI ảnh được trả về **không đồng nghĩa quyền đọc sẽ tồn tại mãi mãi**. Nếu ảnh cần dùng lâu dài trong hàng đợi đồng bộ ngoại tuyến, cần chọn cách duy trì quyền truy cập được API hỗ trợ hoặc sao chép nội dung cần thiết vào lưu trữ do ứng dụng quản lý; test sau khi đóng/mở app và thiết bị khởi động lại.

## 13. Thêm dependency Jetpack và quản trị phiên bản

Việc dùng Jetpack là quyết định **kiến trúc lẫn build**. Cần kiểm tra sự tương thích giữa Android Gradle Plugin, Kotlin, Compose compiler, thư viện AndroidX, minSdk và targetSdk của dự án.

### 13.1. Khai báo trong module cần sử dụng

Ví dụ **mang tính định hướng**, alias phải được định nghĩa trước trong version catalog và các plugin phải được cấu hình tương ứng:

~~~kotlin
// app/build.gradle.kts hoặc module UI
dependencies {
    implementation(libs.androidx.lifecycle.viewmodel.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.navigation.compose)
}

// data/build.gradle.kts - phần dependencies của module khác
dependencies {
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)
}
~~~

**Hai khối trên thuộc hai file/module khác nhau**, không phải một file build độc lập hoàn chỉnh. Với Compose UI, còn cần các dependency Compose phù hợp; với WorkManager, Hilt, CameraX và Paging, chỉ thêm khi tính năng tương ứng thực sự dùng. Các alias trong đoạn này là ví dụ tên đặt trong version catalog, không phải tên alias bắt buộc.

Không nên cho mọi module dùng `api` của Gradle chỉ để dễ import SDK. Phân biệt `implementation` cho phụ thuộc nội bộ với `api` khi một thư viện thực sự là thành phần hợp đồng công khai của module. Để domain giữ độc lập Android SDK, hạn chế kéo Room entity, Activity và Context vào interface nghiệp vụ.

### 13.2. Compose BOM và compatibility không phải một việc

Compose cung cấp **Bill of Materials (BOM)** để giúp phối hợp phiên bản một số thư viện Compose thuộc phạm vi BOM. Tuy nhiên, BOM **không tự đồng bộ phiên bản cho toàn bộ Jetpack**, Android Gradle Plugin, Kotlin, WorkManager hoặc mọi thư viện AndroidX. Cần kiểm tra compatibility matrix của nhóm thư viện, đặc biệt khi thay Kotlin/Compose compiler.

Quản lý phiên bản qua `libs.versions.toml` giúp review tập trung, nhưng **version catalog không tự khóa dependency bắc cầu**. Nếu sản phẩm yêu cầu build tái tạo được, xem xét dependency locking/verification, Gradle Wrapper, repository tin cậy và kết quả kiểm thử CI trên đúng build variant.

Không điền một số phiên bản “mới nhất” theo suy đoán. Quy trình đúng là kiểm tra bản công bố được hỗ trợ, nâng có kiểm soát và chạy test bản release trên các thiết bị/OS mục tiêu.

## 14. Kịch bản triển khai: chọn Jetpack theo từng giai đoạn

Đội phát triển ứng dụng Nhật ký công việc có 3 giai đoạn phát triển. Bảng sau minh họa **chọn ít trước, mở rộng theo bằng chứng**:

| Giai đoạn | Nhu cầu được xác nhận | Jetpack nên xét | Thành phần chưa nhất thiết cần |
|---|---|---|---|
| **MVP:** một màn hình nhập và danh sách nhỏ, cần lưu ngay khi offline. | State UI, thay đổi cấu hình, database cục bộ. | Lifecycle, ViewModel, Compose hoặc Views tùy dự án, Room. | Paging, WorkManager nếu chưa có sync bền vững, CameraX nếu chưa dùng camera. |
| **Có tài khoản và đồng bộ:** đóng app rồi quay lại, nhiều bản ghi chờ gửi. | Xác thực, retry, trạng thái offline/online rõ. | Room + repository; WorkManager cho việc cần trì hoãn; DataStore nếu có cài đặt nhỏ. | CameraX nếu chỉ chọn ảnh; Paging nếu danh sách chưa lớn. |
| **Mở rộng:** hàng chục nghìn ghi chú, nhiều màn hình và đội ngũ lớn. | Phân trang, điều hướng phức tạp, nhiều dependency, tăng kiểm thử. | Paging, Navigation, Hilt nếu graph lớn; các thành phần đã chọn từ trước. | Không cài thêm mọi thư viện AndroidX không có nhu cầu. |

**Quyết định trên không phải thứ tự bắt buộc.** Nếu app ngay từ đầu cần chụp ảnh tùy biến hoặc đồng bộ nền, CameraX/WorkManager có thể xuất hiện ở MVP. Tiêu chí là yêu cầu, giới hạn OS và khả năng vận hành thực tế.

### 14.1. Tình huống: “Lưu xong nhưng chưa đồng bộ”

Người dùng tạo ghi chú khi không có mạng, rời app, sau đó mạng trở lại. Với kiến trúc offline-first:

1. ViewModel nhận lệnh lưu và gọi use case/repository.
2. Repository ghi Room cùng trạng thái **PENDING_SYNC** bằng transaction thích hợp.
3. UI đọc Room qua Flow và hiển thị “Đã lưu trên thiết bị, đang chờ đồng bộ”.
4. Scheduler đặt công việc WorkManager với điều kiện có mạng; worker không giữ tham chiếu ViewModel hoặc Activity.
5. Khi worker chạy, nó lấy các revision pending, xác thực theo cơ chế cho phép và gửi lên backend với yêu cầu có thể xử lý lặp an toàn.
6. Sau kết quả thành công, repository chỉ đánh dấu **revision được server chấp nhận** là đã đồng bộ; kết quả thất bại giữ trạng thái rõ.
7. Khi người dùng mở lại màn hình, UI quan sát Room và hiển thị trạng thái mới, không phụ thuộc vào callback cũ.

Nếu chỉ dùng ViewModel và một coroutine trong `viewModelScope` để bảo đảm bước 4–6, công việc có thể bị hủy khi scope kết thúc. Nếu chỉ dùng WorkManager mà không lưu pending bền vững, ứng dụng có thể không biết phải đồng bộ những gì sau khi tiến trình bị kết thúc.

### 14.2. Chọn component theo cost–benefit

Một bảng rà soát nội bộ có thể có các trường: **vấn đề**, **ràng buộc OS**, **component đề xuất**, **dependency mới**, **độ phức tạp thêm**, **test tối thiểu**, **người sở hữu**. Trước khi approve, yêu cầu người đề xuất chứng minh component đó giải quyết một tình huống mà code hiện có chưa xử lý đáng tin.

Ví dụ, thêm Paging chỉ vì danh sách hiện có 15 ghi chú không chứng minh được lợi ích. Ngược lại, danh sách có 100.000 bản ghi và filter qua mạng có thể cần phân trang để tránh giữ toàn bộ dữ liệu trong bộ nhớ.

## 15. Kiểm thử các ranh giới Jetpack

| Tầng/component | Loại kiểm thử phù hợp | Tình huống nên bao phủ |
|---|---|---|
| **Use case/domain** | Unit test JVM với fake repository. | Dữ liệu hợp lệ, lỗi validation, retry logic thuần và quy tắc đồng bộ. |
| **ViewModel/state holder** | Unit test với coroutine test dispatcher, fake Flow/repository. | Loading, success, error, sự kiện đến sai thứ tự, hủy task. |
| **Room** | Integration/instrumented test hoặc môi trường database test được hỗ trợ. | DAO, transaction, concurrent update, schema migration từ phiên bản cũ. |
| **DataStore** | Test repository và serializer/setting thực phù hợp. | Giá trị mặc định, update, dữ liệu không hợp lệ và khôi phục. |
| **Compose/Navigation** | Compose UI test và integration test. | UI phản ánh state, nhập liệu, route, back stack, vòng đời. |
| **WorkManager** | WorkManager testing APIs và phép thử trên thiết bị thực. | Constraints, retry, unique work, app bị dừng, mất mạng/tái kết nối. |
| **Hilt** | Test graph, module replacement/test binding. | Feature nhận đúng implementation; fake được thay thế tại ranh giới. |
| **CameraX/permission** | Instrumented + thử thiết bị mục tiêu. | Cho/từ chối quyền, camera bị chiếm, background, dừng/khôi phục và URI. |

Test Room bằng fake DAO có thể kiểm tra use case nhưng **không chứng minh SQL hoặc migration đúng**. Tương tự, test Worker bằng fake repository không chứng minh hệ điều hành sẽ chạy nó đúng lúc; cần kết hợp kiểm thử trên thiết bị với giới hạn thật.

### 15.1. Ví dụ test ViewModel có trạng thái thay đổi bất đồng bộ

Giả sử người dùng thay đổi từ khóa tìm kiếm từ A sang B; kết quả B về trước A. Nếu ViewModel luôn chấp nhận kết quả mới nhận, màn hình sẽ hiển thị A dù người dùng đã nhập B. Một thiết kế có thể kiểm thử cần áp dụng `flatMapLatest`, hủy tác vụ cũ hoặc so `requestId` để loại phản hồi lỗi thời; viết test điều khiển thứ tự callback đảo ngược.

**ViewModel + StateFlow không tự loại bỏ race condition.** WorkManager, Room và Flow cũng có thể tạo luồng sự kiện đến khác thứ tự dự đoán. Cần nêu hợp đồng thứ tự, transaction, phiên bản dữ liệu và idempotency rõ ràng.

### 15.2. Kiểm thử nâng cấp ứng dụng

Với người dùng đã cài bản cũ, cần test nâng cấp từ **schema thực từng được phát hành**, không chỉ cài mới. Xác nhận ghi chú, attachment, pending sync và tùy chọn trong DataStore không mất. Trước khi nâng version Room hoặc đổi loại storage, nhóm cần có phương án migration và rollback phù hợp với dữ liệu người dùng; “xóa toàn bộ dữ liệu rồi tạo lại” hiếm khi là câu trả lời chấp nhận được với ứng dụng lưu offline.

## 16. Lỗi phổ biến khi tích hợp Jetpack

| Sai lầm | Hậu quả | Điều chỉnh |
|---|---|---|
| Cài mọi thư viện Jetpack từ lúc tạo project. | Build nặng, graph phức tạp, nhiều API chưa cần. | Bắt đầu từ nhu cầu, thêm theo tính năng thực. |
| Cho ViewModel giữ Activity hoặc View. | Có thể rò rỉ tham chiếu và cập nhật UI sau vòng đời. | UI observe state, truyền event; giới hạn scope đúng. |
| Dùng SavedStateHandle để lưu hàng nghìn ghi chú. | Dữ liệu lớn, khôi phục không bền vững và sai trách nhiệm. | Room cho nghiệp vụ; state-saving cho dữ liệu UI nhỏ. |
| Cho Composable gọi API mạng trực tiếp khi render. | Recomposition gây lặp side effect, khó test. | Đưa thao tác qua ViewModel/repository và effect đúng vòng đời. |
| Đồng bộ nền chỉ bằng `viewModelScope.launch`. | Bị hủy khi màn hình kết thúc; không có hàng đợi bền vững. | Lưu pending trong Room + scheduler/worker khi cần. |
| Dùng WorkManager để bảo đảm thực thi chính xác giờ. | Không đáp ứng hạn chế OS và tối ưu pin. | Diễn đạt nhu cầu được trì hoãn, constraint và retry thực tế. |
| Dùng DataStore thay Room cho toàn bộ dữ liệu quan hệ. | Truy vấn và cập nhật phức tạp, khó quản lý dữ liệu lớn. | Chọn database cho dữ liệu có cấu trúc. |
| Cho UI biết `NoteEntity` và DAO. | Thay database kéo theo nhiều màn hình, khó unit test. | Repository và domain model tách riêng. |
| Bật CameraX chỉ để chọn ảnh có sẵn. | Thừa quyền và vòng đời camera không cần thiết. | Ưu tiên Photo Picker khi đủ chức năng. |
| Cài Hilt nhưng vẫn tạo singleton service locator tùy tiện. | Dependency bị che giấu, khó mock, scope sai. | Constructor injection và composition root rõ. |
| Tin rằng Compose BOM đồng bộ mọi thư viện AndroidX. | Xung đột plugin/Kotlin/AndroidX khi nâng cấp. | Kiểm tra compatibility từng nhóm và chạy CI. |
| Chỉ thử app trên emulator cài mới. | Bỏ sót migration, quyền, camera, pin, background thực. | Test nâng cấp và thiết bị vật lý đại diện. |

## 17. Checklist thiết kế và tích hợp

- [ ] Mỗi dependency Jetpack được gắn với **một yêu cầu và phép kiểm thử cụ thể**.
- [ ] Mũi tên phụ thuộc giữa UI, domain, data và platform hợp lý; không có data import ngược màn hình.
- [ ] ViewModel không giữ View/Activity; trạng thái cục bộ, saved state và dữ liệu bền vững được phân biệt.
- [ ] UI quan sát Flow/StateFlow theo lifecycle và xử lý loading/error/empty đúng ngữ nghĩa.
- [ ] Room có repository, transaction khi cần và migration test từ phiên bản đã phát hành.
- [ ] DataStore chỉ dùng cho cấu hình/dữ liệu nhỏ phù hợp, không xem là nơi tự động mã hóa secret.
- [ ] Nếu dùng WorkManager, công việc có thể trì hoãn, có constraint/retry/idempotency và không phụ thuộc UI sống.
- [ ] Nếu dùng Paging, số lượng dữ liệu và nhu cầu phân trang đủ lớn để biện minh chi phí.
- [ ] Nếu dùng Hilt, scope/graph rõ ràng; test có thể thay implementation bằng fake.
- [ ] Camera/ảnh và runtime permission tuân theo Android API, lifecycle và nhu cầu tối thiểu.
- [ ] Dependency AndroidX/Compose/Kotlin/AGP tương thích; build debug/release và CI được kiểm chứng.
- [ ] Đã test trên emulator và thiết bị thật với mất mạng, từ chối quyền, thay đổi cấu hình và app khởi động lại.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Màn hình danh sách mất dữ liệu sau khi xoay nhưng các ghi chú đã lưu trong Room. Bạn nên kiểm tra vai trò của ViewModel, SavedStateHandle và Room như thế nào?

**Câu 2.** Một nhóm cài Room, Paging và WorkManager cho màn hình có 12 ghi chú, chưa có sync server. Thành phần nào chưa có bằng chứng cần thiết? Hãy giải thích.

**Câu 3.** Người dùng bấm Lưu khi offline. Ứng dụng báo “Đã đồng bộ” ngay sau khi DAO ghi xong. Sai ở đâu, và Jetpack nào hỗ trợ sửa quy trình?

**Câu 4.** Tại sao ViewModel không nên giữ `Context` của Activity dài hạn? Khi cần tạo Room database nên cấp Context nào và tại tầng nào?

**Câu 5.** Một job `ExistingWorkPolicy.KEEP` đang chạy, người dùng sửa ghi chú mới. WorkManager có tự bảo đảm thay đổi mới nhất được gửi sau job hiện tại không? Cần làm gì?

**Câu 6.** Ứng dụng cần cho người dùng chọn một ảnh đã có trên điện thoại; nhóm định xin quyền đọc toàn thư viện và thêm CameraX. Có lựa chọn nào đơn giản hơn?

**Câu 7.** Nhóm cập nhật Compose BOM và cho rằng tất cả phiên bản WorkManager, Room, Kotlin compiler đều đã tự tương thích. Điều gì cần được kiểm tra bổ sung?

**Câu 8.** Unit test ViewModel xanh nhưng bản mới không đọc được ghi chú của phiên bản app cũ. Loại test nào cần bổ sung và vì sao?

### Gợi ý tự đối chiếu

1. ViewModel giữ state trình bày qua thay đổi cấu hình được hỗ trợ; SavedStateHandle chỉ chứa state UI nhỏ để khôi phục; Room là nơi bền vững cho ghi chú. Cần tái quan sát Room khi UI được tạo lại.
2. Room hợp lý nếu cần dữ liệu có cấu trúc và lưu offline. Paging chưa cần cho danh sách rất nhỏ; WorkManager chưa cần nếu chưa có công việc bền vững phải trì hoãn.
3. **Lưu cục bộ không phải đồng bộ server.** Room giữ pending, WorkManager lên lịch khi có mạng, repository/worker cập nhật trạng thái khi server chấp nhận; UI quan sát trạng thái đúng.
4. Giữ Activity qua vòng đời có nguy cơ leak. Database thường được tạo bằng application context ở tầng data/composition root và cấp qua DI hoặc factory phù hợp.
5. Không. `KEEP` có thể bỏ qua yêu cầu mới khi work cùng tên đã tồn tại. Cần thiết kế hàng đợi bền vững, kiểm tra bản ghi mới và cơ chế lên lịch lại, kết hợp version/idempotency.
6. Cân nhắc Android Photo Picker/Activity Result API: chọn nội dung người dùng chỉ định, giảm nhu cầu xin quyền toàn thư viện; chỉ dùng CameraX khi cần trải nghiệm camera tự xây.
7. Kiểm tra compatibility theo AGP, Kotlin/Compose compiler và từng thư viện AndroidX ngoài phạm vi BOM; chạy build/test trên variant và OS mục tiêu.
8. Integration test/migration test với schema và dữ liệu thực đại diện từ phiên bản cũ; fake repository không chạy migration SQL thật.

## 19. Tài liệu kỹ thuật tham khảo

- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer)
- [Android Developers — Lifecycle](https://developer.android.com/topic/libraries/architecture/lifecycle)
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — Jetpack Compose](https://developer.android.com/develop/ui/compose)
- [Android Developers — Navigation](https://developer.android.com/guide/navigation)
- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore)
- [Android Developers — Paging](https://developer.android.com/topic/libraries/architecture/paging/v3-overview)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Dependency injection with Hilt](https://developer.android.com/training/dependency-injection/hilt-android)
- [Android Developers — CameraX](https://developer.android.com/media/camera/camerax)
- [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result)
- [Android Developers — Test your app](https://developer.android.com/studio/test)

Tất cả ví dụ thư viện, mã Kotlin và cấu hình trong bài là **mẫu giảng dạy**; đoạn code có thể lược bỏ import, plugin/processor, factory, quyền và xử lý lỗi để tập trung vào trách nhiệm kiến trúc. Khi triển khai dự án thực, cần đối chiếu tài liệu cho **phiên bản Android SDK, Kotlin, Compose và thư viện Jetpack đang sử dụng**, kiểm thử trên cấu hình thiết bị mục tiêu, thay vì mặc định mã minh họa là một ứng dụng production hoàn chỉnh.

**Kết luận:** tích hợp Jetpack đúng cách không phải là cài nhiều thành phần nhất, mà là chọn **đúng công cụ cho đúng ranh giới**. Lifecycle/ViewModel hỗ trợ UI thích ứng vòng đời; Room/DataStore giải quyết hai loại lưu trữ khác nhau; WorkManager điều phối công việc có thể trì hoãn; Paging, Navigation, Hilt và CameraX chỉ bổ sung khi nhu cầu tương ứng xuất hiện. Việc phát triển, kiểm thử và phát hành Android an toàn đòi hỏi giữ trạng thái có nguồn có thẩm quyền, xử lý quyền và chạy nền theo chính sách OS, bảo vệ dữ liệu offline và kiểm chứng mọi thay đổi dependency qua CI lẫn thiết bị thực.
