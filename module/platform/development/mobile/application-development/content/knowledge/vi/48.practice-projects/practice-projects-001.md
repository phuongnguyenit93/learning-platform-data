# Xây dựng ứng dụng Android native với giao diện và điều hướng có trạng thái

> **Chương:** Dự án thực hành  
> **Phạm vi học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động trên Android và iOS; làm việc với SDK native, vòng đời ứng dụng, quyền truy cập, lưu trữ offline và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng.  
> **Mục tiêu:** Xây dựng một ứng dụng Android native có giao diện Compose, state ownership rõ ràng, điều hướng nhiều màn hình, lưu trạng thái qua cấu hình thay đổi/process recreation và dữ liệu bền qua process death. Biết kiểm thử navigation, Back, deep link, accessibility và các trạng thái lỗi.  
> **Công nghệ tham chiếu:** Kotlin, Jetpack Compose, ViewModel, StateFlow, Navigation Compose và Room. Cần đối chiếu API/dependency versions với Android Gradle Plugin, Kotlin và Compose BOM của project khi triển khai.

Trong dự án này, người học xây dựng **TaskFlow**, một ứng dụng quản lý công việc cá nhân chạy native trên Android. Người dùng xem danh sách công việc, tìm kiếm, lọc theo trạng thái, mở chi tiết, tạo/sửa/xóa và đánh dấu hoàn thành. Ứng dụng có hai khu vực điều hướng cấp cao: **Công việc** và **Cài đặt**. Khi người dùng mở chi tiết rồi quay lại, danh sách phải giữ bộ lọc, truy vấn và vị trí cuộn. Khi xoay màn hình hoặc process bị hệ điều hành tạo lại, giao diện phải phục hồi đúng. Khi process bị kill, dữ liệu công việc vẫn còn trong database.

Compose chịu trách nhiệm hiển thị UI; ViewModel sở hữu state của màn hình; Navigation quản lý back stack; Room là nguồn dữ liệu bền. Những phần này có vòng đời và nhiệm vụ khác nhau. Nếu đặt toàn bộ state trong composable, màn hình dễ mất dữ liệu khi lifecycle đổi. Nếu đặt mọi thứ trong singleton, các màn hình có thể chia sẻ state ngoài ý muốn. Nếu truyền cả object qua route, back stack phụ thuộc vào một bản sao có thể lỗi thời. Bài học sẽ thiết kế ranh giới trước rồi mới ghép giao diện.

## 1. Đặc tả dự án TaskFlow

### 1.1. Bài toán người dùng

Người dùng cần một nơi quản lý các việc nhỏ trong ngày mà không phải đăng nhập hoặc kết nối mạng. Họ có thể tạo một công việc nhanh, thêm mô tả và ngày đến hạn, đánh dấu hoàn thành, tìm lại công việc và xem chi tiết. Ứng dụng phải hoạt động offline, khởi động nhanh và giữ dữ liệu sau khi hệ điều hành đóng process.

### 1.2. Phạm vi phiên bản đầu

| Nhóm | Chức năng | Tiêu chí hoàn thành |
| --- | --- | --- |
| Danh sách | Hiển thị công việc theo cập nhật gần nhất | Loading, empty, content và error state rõ |
| Tìm kiếm | Tìm theo tiêu đề/mô tả | Không mất query khi mở chi tiết rồi Back |
| Lọc | Tất cả, đang làm, hoàn thành | Filter được giữ khi điều hướng |
| Tạo | Nhập tiêu đề, mô tả, ngày đến hạn | Validate và lưu bền |
| Chi tiết | Xem đầy đủ một công việc | Route chỉ mang ID; dữ liệu đọc từ repository |
| Sửa | Thay đổi trường và lưu | Hủy sửa không làm thay đổi bản gốc |
| Hoàn thành | Toggle trạng thái | UI cập nhật từ nguồn dữ liệu |
| Xóa | Xác nhận trước khi xóa | Back stack không còn mở detail đã xóa |
| Cài đặt | Chọn theme hệ thống/sáng/tối | Preference được lưu bền |

### 1.3. Ngoài phạm vi

Phiên bản đầu không có tài khoản, đồng bộ cloud, chia sẻ công việc, thông báo nhắc việc hoặc thanh toán. Không giả lập các tính năng này bằng dữ liệu cục bộ rồi mô tả như đã tích hợp backend. Có thể mở rộng sau khi các state và navigation contracts cơ bản ổn định.

### 1.4. User journeys

1. Mở app → xem danh sách → lọc “Đang làm” → mở một công việc → Back → vẫn ở filter cũ và vị trí cũ.
2. Nhấn nút thêm → nhập dữ liệu → Save → trở về danh sách và thấy công việc mới.
3. Mở chi tiết → Edit → thay tiêu đề → Save → chi tiết hiển thị dữ liệu mới.
4. Mở editor → sửa nội dung → Cancel → dữ liệu gốc không đổi.
5. Đang nhập editor → xoay thiết bị hoặc process recreation → draft được khôi phục.
6. Đánh dấu hoàn thành → chuyển filter → công việc xuất hiện đúng nhóm.
7. Xóa công việc → xác nhận → quay về danh sách; deep link cũ tới ID đó hiển thị not-found.
8. Đóng app hoàn toàn và mở lại → công việc và theme preference còn nguyên.

### 1.5. Functional requirements

- Mỗi công việc có ID ổn định, tiêu đề bắt buộc, mô tả tùy chọn, trạng thái, thời điểm tạo/cập nhật và ngày đến hạn tùy chọn.
- Tạo/sửa/xóa/hoàn thành là thao tác idempotent ở mức repository khi có thể.
- Danh sách được quan sát qua Flow; UI không tự giữ bản sao dữ liệu lâu dài.
- Query/filter là screen state; thay đổi query không làm thay đổi dữ liệu gốc.
- Detail/editor nhận ID qua route và lấy dữ liệu từ repository.
- Navigation Back tuân theo Android system Back và giữ state màn trước.
- Mọi hành động destructive cần xác nhận và có label rõ.

### 1.6. Non-functional requirements

- Không thực hiện disk/network I/O trên main thread.
- Không mất dữ liệu đã lưu khi Activity/process bị recreate.
- Không crash khi route ID không tồn tại hoặc record bị xóa.
- Hỗ trợ font scale, TalkBack, touch targets và theme hệ thống.
- Không lưu state nghiệp vụ duy nhất trong remember hoặc back stack arguments.
- UI phản hồi theo StateFlow/Flow và có trạng thái loading/empty/error.

### 1.7. Acceptance criteria cho navigation

Mỗi màn hình có route rõ và một nguồn state. Detail route chỉ chứa taskId, không serialize cả Task object. Editor route có thể có ID hoặc là route tạo mới. Back từ detail trở về đúng danh sách; Back từ editor xử lý draft theo hành vi đã chọn; top-level navigation giữ state tab. Route không hợp lệ có fallback thay vì crash.

### 1.8. Định nghĩa “stateful”

Trong bài này, stateful navigation nghĩa là điều hướng giữ đúng ngữ cảnh và state liên quan: destination/back stack, filter/query, scroll position, draft, selected tab và dữ liệu đã lưu. Không có nghĩa nhét toàn bộ state vào NavController. Mỗi loại state cần đúng owner và persistence level.

## 2. Thiết kế màn hình và navigation graph

### 2.1. Danh sách màn hình

| Màn hình | Route minh họa | Nhiệm vụ |
| --- | --- | --- |
| Danh sách công việc | tasks | Tìm kiếm, lọc, mở chi tiết, tạo mới |
| Chi tiết | task/{taskId} | Xem, hoàn thành, sửa, xóa |
| Tạo mới | task/new | Nhập draft mới |
| Chỉnh sửa | task/{taskId}/edit | Sửa bản ghi hiện có |
| Cài đặt | settings | Theme và tùy chọn hiển thị |

### 2.2. Sơ đồ điều hướng

~~~mermaid
flowchart TD
    A["TaskFlow app"] --> B["Tasks tab"]
    A --> C["Settings tab"]
    B --> D["Task list"]
    D --> E["Task detail"]
    D --> F["Create task"]
    E --> G["Edit task"]
    E --> H{"Delete?"}
    H -->|Confirm| D
    H -->|Cancel| E
    F -->|Save| D
    F -->|Cancel| D
    G -->|Save| E
    G -->|Cancel| E
    E -->|System Back| D
~~~

### 2.3. Quy tắc route

Route chỉ mang dữ liệu tối thiểu để xác định destination, thường là ID hoặc một enum nhỏ. Không truyền Task object, bitmap, file bytes hay nội dung draft dài trong route. Những dữ liệu đó có thể vượt giới hạn Bundle, lỗi khi schema thay đổi hoặc trở thành stale snapshot. Destination lấy dữ liệu mới nhất từ repository theo ID.

### 2.4. Back và Up

Android system Back rời destination hiện tại theo back stack; app bar Up điều hướng theo cấu trúc app. Trong TaskFlow, Back từ detail về list; Up cũng về list khi user đi từ list. Nếu deep link mở detail từ ngoài app và không có list trong back stack, app cần tạo parent destination hợp lệ hoặc cung cấp fallback. Không giả định mọi detail đều được mở từ list.

### 2.5. Tab state

Hai top-level tab có thể dùng saveState/restoreState trong Navigation Compose để giữ back stack của tab khi chuyển qua lại. Mỗi tab không nên tạo NavController mới mỗi lần click. Dùng một NavController cho graph; điều hướng top-level với launchSingleTop và popUpTo theo navigation pattern của phiên bản thư viện đang dùng.

### 2.6. Route ID và encoding

ID UUID không chứa slash, nhưng nếu dùng string ID tùy ý phải encode trước khi ghép vào route. Ở destination, lấy argument và validate; không tin route argument là authorization. Nếu sau này có backend, server vẫn kiểm quyền truy cập theo user/resource.

### 2.7. Xóa record khi detail đang mở

Sau khi xóa thành công, pop detail và quay về list. Nếu record bị xóa ở nơi khác trong lúc detail mở, detail state nhận null từ repository và hiển thị not-found với hành động quay lại. Không giữ một object cũ trong ViewModel rồi tiếp tục cho sửa record đã mất.

### 2.8. Navigation state và domain state

Back stack trả lời “đang ở đâu và quay lại đâu”; database trả lời “dữ liệu công việc hiện tại là gì”; ViewModel trả lời “màn hình này đang hiển thị gì”; SavedStateHandle hỗ trợ phục hồi một phần screen state. Phân biệt bốn câu hỏi này giúp tránh coupling.

## 3. Kiến trúc ứng dụng

### 3.1. Luồng dữ liệu một chiều

~~~mermaid
flowchart LR
    UI["Compose UI"] -->|User action| VM["ViewModel"]
    VM -->|Use case / repository call| REPO["Repository"]
    REPO --> DB["Room database"]
    DB -->|Flow data| REPO
    REPO -->|Domain models| VM
    VM -->|StateFlow UI state| UI
    UI -->|Navigation event| NAV["NavController"]
~~~

UI gửi action; ViewModel điều phối; repository thao tác dữ liệu; Flow phát state mới; UI render state. Navigation là side effect do host điều phối, không phải dữ liệu nghiệp vụ.

### 3.2. Các layer

| Layer | Trách nhiệm | Không nên làm |
| --- | --- | --- |
| Compose UI | Render, accessibility, nhận input | Truy cập DAO trực tiếp |
| ViewModel | Screen state, validation, orchestration | Giữ Activity/View reference |
| Domain/model | Quy tắc và kiểu dữ liệu nghiệp vụ | Phụ thuộc Compose |
| Repository | Nguồn dữ liệu và mapping | Biết NavController |
| Room/DAO | Persistence/query | Chứa UI navigation logic |
| Navigation host | Route/back stack | Là source of truth của Task |

### 3.3. Cấu trúc package tham khảo

~~~text
com.example.taskflow/
  app/
    TaskFlowApplication.kt
    TaskFlowApp.kt
    AppNavHost.kt
  data/
    local/
      TaskEntity.kt
      TaskDao.kt
      TaskDatabase.kt
    repository/
      DefaultTaskRepository.kt
  domain/
    model/
      Task.kt
      TaskFilter.kt
    repository/
      TaskRepository.kt
  feature/
    tasks/
      TaskListScreen.kt
      TaskListViewModel.kt
      TaskListUiState.kt
    detail/
      TaskDetailScreen.kt
      TaskDetailViewModel.kt
    editor/
      TaskEditorScreen.kt
      TaskEditorViewModel.kt
    settings/
      SettingsScreen.kt
      SettingsViewModel.kt
  ui/
    components/
    theme/
~~~

### 3.4. Dependency direction

Feature/ViewModel phụ thuộc interface repository. Data layer implement interface. Domain model không import Android UI classes. Nếu dùng Hilt, Koin hoặc manual DI, dependency graph được cấu hình ở composition root. Không tạo database/repository mới trong mỗi recomposition.

### 3.5. Một nguồn dữ liệu cho mỗi loại state

Task records đến từ Room; query/filter đến từ screen ViewModel; current destination/back stack đến từ NavController; theme preference đến từ DataStore; text field draft có thể ở editor ViewModel và SavedStateHandle. Nếu cùng một state được ghi độc lập ở hai nơi, cần một synchronization rule hoặc loại bỏ bản sao.

### 3.6. Repository là boundary

Repository cung cấp API theo domain, không để UI biết Room entity. Điều này cho phép thay implementation, thêm cache/sync sau này và test ViewModel bằng fake repository. Với dự án nhỏ, không cần tạo nhiều use-case class chỉ để bọc một dòng; tách khi có quy tắc nghiệp vụ hoặc orchestration đáng kể.

### 3.7. Không over-engineer

Không cần microservices, multi-module phức tạp hoặc event bus cho ứng dụng local nhỏ. Chọn cấu trúc đủ tách UI/state/data để test được. Thêm layer khi nó bảo vệ một boundary có ý nghĩa, không chỉ để tăng số package.

## 4. Mô hình dữ liệu và persistence

### 4.1. Domain model

~~~kotlin
enum class TaskStatus {
    OPEN,
    DONE
}

data class Task(
    val id: String,
    val title: String,
    val description: String,
    val status: TaskStatus,
    val dueDateEpochDay: Long?,
    val createdAtEpochMillis: Long,
    val updatedAtEpochMillis: Long
)
~~~

Domain model không phụ thuộc Compose hoặc Room. Dùng epoch day cho ngày không có giờ nếu business semantics là ngày đến hạn; không lưu ngày-only thành timestamp local tùy tiện. Timestamp audit dùng epoch millis/Instant semantics rõ ràng.

### 4.2. Quy tắc dữ liệu

- ID không đổi khi sửa.
- Title trim khoảng trắng; không cho rỗng.
- Description có thể rỗng.
- Status chỉ nhận OPEN hoặc DONE.
- dueDate là nullable; không có ngày thì không dùng sentinel như 0.
- updatedAt thay đổi khi có mutation thực sự.
- createdAt giữ nguyên qua các lần edit.

### 4.3. Room entity

~~~kotlin
@Entity(tableName = "tasks")
data class TaskEntity(
    @PrimaryKey val id: String,
    val title: String,
    val description: String,
    val status: String,
    val dueDateEpochDay: Long?,
    val createdAtEpochMillis: Long,
    val updatedAtEpochMillis: Long
)
~~~

Lưu enum dạng string để đọc database dễ hơn; mapping phải xử lý unknown value khi schema/business evolve. Với production, cân nhắc migration nếu thay representation.

### 4.4. DAO

~~~kotlin
@Dao
interface TaskDao {
    @Query("SELECT * FROM tasks ORDER BY updatedAtEpochMillis DESC")
    fun observeAll(): Flow<List<TaskEntity>>

    @Query("SELECT * FROM tasks WHERE id = :id LIMIT 1")
    fun observeById(id: String): Flow<TaskEntity?>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(task: TaskEntity)

    @Query("DELETE FROM tasks WHERE id = :id")
    suspend fun deleteById(id: String)
}
~~~

DAO phát Flow để UI tự cập nhật khi dữ liệu đổi. Không trả LiveData/Flow cho UI rồi đồng thời giữ một MutableList riêng trong ViewModel làm bản sao có thể lệch.

### 4.5. Repository contract

~~~kotlin
interface TaskRepository {
    fun observeTasks(): Flow<List<Task>>
    fun observeTask(id: String): Flow<Task?>
    suspend fun save(task: Task)
    suspend fun delete(id: String)
    suspend fun setStatus(id: String, status: TaskStatus)
}
~~~

Contract thể hiện domain operations. Repository chịu mapping TaskEntity ↔ Task và quy tắc cập nhật timestamp. ViewModel không cần biết SQL hoặc entity.

### 4.6. Mapping an toàn

~~~kotlin
fun TaskEntity.toDomain(): Task = Task(
    id = id,
    title = title,
    description = description,
    status = runCatching { TaskStatus.valueOf(status) }
        .getOrDefault(TaskStatus.OPEN),
    dueDateEpochDay = dueDateEpochDay,
    createdAtEpochMillis = createdAtEpochMillis,
    updatedAtEpochMillis = updatedAtEpochMillis
)
~~~

Fallback enum trong ví dụ là một quyết định sản phẩm: unknown status có thể cần quarantine/migration thay vì mặc định OPEN. Trong production, không âm thầm biến dữ liệu hỏng thành trạng thái hợp lệ nếu điều đó làm thay đổi nghiệp vụ; ghi diagnostic và định nghĩa recovery.

### 4.7. Repository implementation

~~~kotlin
class DefaultTaskRepository(
    private val dao: TaskDao,
    private val clock: Clock
) : TaskRepository {
    override fun observeTasks(): Flow<List<Task>> =
        dao.observeAll().map { rows -> rows.map(TaskEntity::toDomain) }

    override fun observeTask(id: String): Flow<Task?> =
        dao.observeById(id).map { it?.toDomain() }

    override suspend fun save(task: Task) {
        dao.upsert(task.copy(
            updatedAtEpochMillis = clock.millis()
        ).toEntity())
    }

    override suspend fun delete(id: String) {
        dao.deleteById(id)
    }

    override suspend fun setStatus(id: String, status: TaskStatus) {
        val current = dao.observeById(id).first() ?: return
        dao.upsert(current.copy(
            status = status.name,
            updatedAtEpochMillis = clock.millis()
        ))
    }
}
~~~

Đây là khung minh họa; cần bổ sung mapper toEntity(), inject Clock hoặc abstraction thời gian và xác định dispatcher/transaction theo DAO/database. Với Room suspend DAO, Room quản lý I/O; không tự bọc IO dispatcher nếu không cần. Cập nhật status nên dùng DAO update query hoặc transaction để tránh read-modify-write race.

### 4.8. Database singleton

Tạo một TaskDatabase trong application scope bằng DI hoặc singleton được quản lý. Không gọi Room.databaseBuilder trong composable. Mở DB một lần, đóng theo lifecycle phù hợp và giữ migration strategy có kiểm thử.

### 4.9. Migration

Mỗi schema change cần tăng database version và migration có chủ đích. Test từ mọi schema version còn hỗ trợ, giữ dữ liệu và index. Không dùng destructive migration cho dữ liệu người dùng nếu không có product decision rõ. Process death giữa migration phải để DB ở trạng thái atomic/recoverable.

### 4.10. Room và nguồn dữ liệu bền

Sau khi Save hoàn tất, dữ liệu phải được commit xuống Room trước khi UI thông báo lưu thành công. Flow từ DAO phát bản ghi mới. ViewModel không nên tự append item vào list rồi coi đó là dữ liệu bền. Nếu cần optimistic UI, định nghĩa pending/error rollback rõ.

## 5. State ownership và vòng đời

### 5.1. Bốn cấp độ state

| State | Ví dụ | Owner phù hợp | Khôi phục |
| --- | --- | --- | --- |
| Ephemeral UI | Menu đang mở, ripple, focus | Compose remember | Không cần hoặc saveable |
| Screen state | Query, filter, validation, loading | ViewModel | SavedStateHandle nếu nhỏ |
| Navigation state | Destination, back stack, tab | NavController | Saved state của Navigation |
| Durable domain data | Task, theme preference | Room/DataStore | Đọc lại từ storage |

### 5.2. remember

remember giữ giá trị qua recomposition khi composable còn trong composition. Nó không đảm bảo sống qua configuration change, navigation removal hoặc process death. Dùng cho state thuần UI ngắn hạn như dropdown expanded hoặc tooltip.

### 5.3. rememberSaveable

rememberSaveable lưu state nhỏ có thể serialize vào saved instance state. Ví dụ selected tab nội bộ, scroll state hoặc text field tạm. Không dùng để lưu toàn bộ danh sách Task, bitmap lớn, token hoặc dữ liệu bền. Bundle có giới hạn; dữ liệu lớn có thể gây lỗi lưu/restore.

### 5.4. ViewModel

ViewModel tồn tại qua configuration change của owner và giữ screen state khi Activity recreate. Nó không tự tồn tại sau process death. ViewModel không được giữ Activity, View, Context dài hạn hoặc NavController. Dùng Application context qua dependency phù hợp khi thật sự cần.

### 5.5. SavedStateHandle

SavedStateHandle hỗ trợ lưu các giá trị nhỏ cần phục hồi sau process recreation, như taskId, query, filter và draft text. Nó không thay Room/DataStore. Khi process bị kill, OS có thể khôi phục saved state trong những trường hợp phù hợp, nhưng không được coi đây là durable database.

### 5.6. Room

Room giữ domain records qua process death/restart. Khi app mở lại, ViewModel subscribe Flow và UI render dữ liệu hiện có. Database không tự lưu navigation stack hoặc query state; hai thứ đó có owner khác.

### 5.7. DataStore

Theme preference hoặc tùy chọn nhỏ có thể lưu bằng Preferences DataStore/Proto DataStore. Không lưu settings quan trọng chỉ trong UI state nếu app cần consistency và migration. Không lưu Task list vào DataStore.

### 5.8. State hoisting

State được nâng lên owner chung thấp nhất có thể để các composables liên quan cùng đọc/cập nhật. Text field component nhận value và onValueChange; nó không tự mở database. Screen nhận UI state và callbacks; ViewModel giữ business/screen state. Không nâng mọi state lên root app nếu chỉ một control dùng.

### 5.9. Unidirectional data flow

UI render state bất biến và gửi user actions. ViewModel xử lý action, gọi repository và phát state mới. UI không tự sửa một list mutable dùng chung. Luồng một chiều giúp tái hiện bug và test reducer/ViewModel.

### 5.10. UI state là snapshot

Một data class mô tả toàn bộ những gì màn hình cần để render. Ví dụ list state chứa query, filter, items, loading, empty/error và operation state. UI không cần ghép nhiều StateFlows độc lập rồi tạo trạng thái mâu thuẫn.

### 5.11. Tránh boolean state mâu thuẫn

Nhiều boolean như isLoading, isEmpty, hasError, isSaving có thể đồng thời true không hợp lý. Dùng state model rõ ràng hoặc quy tắc precedence. Có thể dùng sealed state cho load state và field riêng cho operation state nếu chúng thực sự độc lập.

### 5.12. State restoration không phải event replay

Khôi phục query/filter/draft không có nghĩa phát lại mọi click/navigation event trước đó. Event one-shot như mở snackbar, yêu cầu permission hoặc điều hướng phải có semantics riêng để không chạy lặp sau restore. Lưu state cần phục hồi; không serialize callback/event queue tùy tiện.

### 5.13. Lifecycle-aware collection

Trong Compose Android, collect StateFlow bằng collectAsStateWithLifecycle để collection tôn trọng lifecycle. Khi app background, collection có thể dừng theo policy; ViewModel/repository vẫn quản lý nguồn dữ liệu. Tránh collect không lifecycle-aware trong composable nếu không có lý do.

### 5.14. Process death và durable operation

Nếu thao tác chỉ là thay filter, SavedStateHandle đủ. Nếu user Save một Task, Room phải commit. Nếu sau này upload/sync, operation cần durable outbox/work state và idempotency; không dựa vào coroutine trong ViewModel sống đủ lâu. Process death có thể hủy coroutine.

## 6. Xây dựng UI state cho danh sách

### 6.1. Filter và UI state

~~~kotlin
enum class TaskFilter {
    ALL,
    OPEN,
    DONE
}

data class TaskListUiState(
    val query: String = "",
    val filter: TaskFilter = TaskFilter.ALL,
    val tasks: List<Task> = emptyList(),
    val isLoading: Boolean = true,
    val errorMessage: String? = null
)
~~~

### 6.2. ViewModel với StateFlow

~~~kotlin
@HiltViewModel
class TaskListViewModel @Inject constructor(
    repository: TaskRepository,
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {
    private val query = savedStateHandle.getStateFlow("query", "")
    private val filterName = savedStateHandle.getStateFlow(
        "filter", TaskFilter.ALL.name
    )

    val uiState: StateFlow<TaskListUiState> =
        combine(repository.observeTasks(), query, filterName) {
                tasks, text, filterValue ->
            val filter = runCatching {
                TaskFilter.valueOf(filterValue)
            }.getOrDefault(TaskFilter.ALL)
            val normalized = text.trim().lowercase(Locale.ROOT)
            val visible = tasks.filter { task ->
                val matchesText =
                    normalized.isBlank() ||
                    task.title.lowercase(Locale.ROOT).contains(normalized) ||
                    task.description.lowercase(Locale.ROOT).contains(normalized)
                val matchesFilter = when (filter) {
                    TaskFilter.ALL -> true
                    TaskFilter.OPEN -> task.status == TaskStatus.OPEN
                    TaskFilter.DONE -> task.status == TaskStatus.DONE
                }
                matchesText && matchesFilter
            }
            TaskListUiState(
                query = text,
                filter = filter,
                tasks = visible,
                isLoading = false
            )
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = TaskListUiState()
        )

    fun onQueryChanged(value: String) {
        savedStateHandle["query"] = value
    }

    fun onFilterSelected(value: TaskFilter) {
        savedStateHandle["filter"] = value.name
    }
}
~~~

Đây là ví dụ rút gọn. Production cần xử lý lỗi database, debounce query nếu dataset lớn, locale/search normalization phù hợp và giới hạn query length. Với dữ liệu lớn, lọc/tìm kiếm ở DAO thay vì tải toàn bộ list rồi filter trong memory. Hilt cần được cấu hình ở application/module; import có thể khác theo version.

### 6.3. State từ ViewModel đến Compose

~~~kotlin
@Composable
fun TaskListRoute(
    viewModel: TaskListViewModel = hiltViewModel(),
    onOpenTask: (String) -> Unit,
    onCreateTask: () -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    TaskListScreen(
        state = state,
        onQueryChanged = viewModel::onQueryChanged,
        onFilterSelected = viewModel::onFilterSelected,
        onOpenTask = onOpenTask,
        onCreateTask = onCreateTask
    )
}
~~~

Route composable kết nối ViewModel với screen. Screen thuần hơn, dễ preview và test; callback navigation được truyền từ NavHost để ViewModel không phụ thuộc NavController.

### 6.4. Stateless screen

~~~kotlin
@Composable
fun TaskListScreen(
    state: TaskListUiState,
    onQueryChanged: (String) -> Unit,
    onFilterSelected: (TaskFilter) -> Unit,
    onOpenTask: (String) -> Unit,
    onCreateTask: () -> Unit
) {
    Scaffold(
        floatingActionButton = {
            FloatingActionButton(onClick = onCreateTask) {
                Icon(Icons.Default.Add, contentDescription = "Tạo công việc")
            }
        }
    ) { padding ->
        Column(Modifier.padding(padding)) {
            OutlinedTextField(
                value = state.query,
                onValueChange = onQueryChanged,
                label = { Text("Tìm công việc") },
                modifier = Modifier.fillMaxWidth()
            )
            TaskFilterRow(
                selected = state.filter,
                onSelected = onFilterSelected
            )
            when {
                state.isLoading -> LoadingContent()
                state.errorMessage != null -> ErrorContent(state.errorMessage)
                state.tasks.isEmpty() -> EmptyTasksContent()
                else -> TaskListContent(state.tasks, onOpenTask)
            }
        }
    }
}
~~~

Một screen stateless không có nghĩa không có interaction. Nó nhận state hiện tại và gửi callback. Các control nội bộ như menu expanded vẫn có thể dùng remember trong component nhỏ.

### 6.5. LazyColumn và scroll state

~~~kotlin
@Composable
fun TaskListContent(
    tasks: List<Task>,
    onOpenTask: (String) -> Unit
) {
    val listState = rememberLazyListState()
    LazyColumn(state = listState) {
        items(
            items = tasks,
            key = { it.id }
        ) { task ->
            TaskRow(
                task = task,
                onClick = { onOpenTask(task.id) }
            )
        }
    }
}
~~~

Stable key theo ID giúp Compose giữ identity item khi list thay đổi. rememberLazyListState hỗ trợ save/restore vị trí trong saved state khi cùng composition/navigation entry được khôi phục. Nếu cần giữ list state qua tab switching, cấu hình Navigation save/restore và kiểm thử thực tế.

### 6.6. Search debounce

Với dataset nhỏ, filter local ngay khi gõ là đủ. Với dataset lớn, debounce input, query Room qua DAO hoặc paging. Debounce không được làm mất ký tự cuối khi user navigate nhanh; SavedStateHandle giữ raw query còn repository query stream có thể debounce riêng.

### 6.7. Empty state khác no-results

Không có Task nào trong database là empty state; có Task nhưng filter/query không match là no-results state. Hai trường hợp cần message/action khác nhau: tạo công việc mới so với xóa filter hoặc đổi từ khóa.

### 6.8. Error và retry

Lỗi đọc DB không nên hiển thị như danh sách rỗng. UI state phải phân biệt empty và error; retry gọi lại use case/repository hoặc re-subscribe theo cách phù hợp. Không bắt exception rồi trả emptyList vì sẽ che data loss/corruption.

### 6.9. Loading state

Room Flow có thể phát dữ liệu nhanh sau mở DB, nhưng vẫn nên định nghĩa initial loading. Với query/filter thay đổi, có thể giữ content cũ trong lúc query mới chạy hoặc hiển thị progress nhỏ; chọn semantics rõ, tránh flash empty state.

### 6.10. State update không mutate list

Domain models là immutable data classes. Repository phát list mới; ViewModel transform thành UI state mới. Không sửa thuộc tính của Task object đang được nhiều composables dùng. Immutable state giúp recomposition và test predictable.

## 7. Editor, validation và draft state

### 7.1. Tách draft khỏi persisted entity

Khi sửa một công việc, form draft không nên ghi từng ký tự vào Room nếu Cancel cần hủy thay đổi. Editor giữ draft riêng; chỉ Save mới gọi repository. Nếu sản phẩm muốn autosave, phải định nghĩa rõ và có undo/recovery semantics.

### 7.2. Editor UI state

~~~kotlin
data class TaskEditorUiState(
    val taskId: String? = null,
    val title: String = "",
    val description: String = "",
    val isLoading: Boolean = false,
    val isSaving: Boolean = false,
    val titleError: String? = null,
    val errorMessage: String? = null,
    val taskNotFound: Boolean = false,
    val saveCompleted: Boolean = false
)
~~~

### 7.3. Khôi phục draft

Lưu title/description nhỏ vào SavedStateHandle khi thay đổi, hoặc để ViewModel giữ qua configuration change và dùng SavedStateHandle cho process recreation. Không lưu text nhạy cảm vào saved state nếu policy không cho phép. Với form lớn hoặc file attachment, lưu draft bền có ID trong database/app storage.

### 7.4. Editor ViewModel

~~~kotlin
@HiltViewModel
class TaskEditorViewModel @Inject constructor(
    private val repository: TaskRepository,
    private val savedStateHandle: SavedStateHandle,
    private val clock: Clock
) : ViewModel() {
    private val taskId: String? = savedStateHandle["taskId"]
    private val draftId: String = savedStateHandle.get<String>("draftId")
        ?: UUID.randomUUID().toString().also {
            savedStateHandle["draftId"] = it
        }
    private val _uiState = MutableStateFlow(
        TaskEditorUiState(taskId = taskId, isLoading = taskId != null)
    )
    val uiState: StateFlow<TaskEditorUiState> = _uiState.asStateFlow()

    init {
        if (taskId != null) {
            loadExisting(taskId)
        } else {
            _uiState.update {
                it.copy(
                    title = savedStateHandle["title"] ?: "",
                    description = savedStateHandle["description"] ?: ""
                )
            }
        }
    }

    fun onTitleChanged(value: String) {
        savedStateHandle["title"] = value
        _uiState.update { it.copy(title = value, titleError = null) }
    }

    fun onDescriptionChanged(value: String) {
        savedStateHandle["description"] = value
        _uiState.update { it.copy(description = value) }
    }

    private fun loadExisting(id: String) {
        viewModelScope.launch {
            val task = repository.observeTask(id).first()
            if (task == null) {
                _uiState.update {
                    it.copy(isLoading = false, taskNotFound = true)
                }
            } else {
                _uiState.update {
                    it.copy(
                        taskId = id,
                        title = savedStateHandle["title"] ?: task.title,
                        description = savedStateHandle["description"]
                            ?: task.description,
                        isLoading = false
                    )
                }
            }
        }
    }

    fun save() {
        val current = _uiState.value
        if (current.isLoading || current.taskNotFound ||
            current.isSaving || current.saveCompleted
        ) return
        val title = current.title.trim()
        if (title.isEmpty()) {
            _uiState.update { it.copy(titleError = "Nhập tiêu đề") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isSaving = true) }
            val old = current.taskId?.let { repository.observeTask(it).first() }
            if (current.taskId != null && old == null) {
                _uiState.update {
                    it.copy(isSaving = false, taskNotFound = true)
                }
                return@launch
            }
            val now = clock.millis()
            val task = Task(
                id = old?.id ?: draftId,
                title = title,
                description = current.description.trim(),
                status = old?.status ?: TaskStatus.OPEN,
                dueDateEpochDay = old?.dueDateEpochDay,
                createdAtEpochMillis = old?.createdAtEpochMillis ?: now,
                updatedAtEpochMillis = now
            )
            try {
                repository.save(task)
                _uiState.update {
                    it.copy(isSaving = false, saveCompleted = true)
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        isSaving = false,
                        errorMessage = "Không thể lưu công việc. Hãy thử lại."
                    )
                }
            }
        }
    }
}
~~~

Đây là khung để thảo luận, chưa phải file hoàn chỉnh có thể copy chạy ngay. Ví dụ đã minh họa restore draft nhỏ qua SavedStateHandle, guard khi đang load/save, xử lý task đã bị xóa và giữ cùng draft ID qua retry trong saved-state lifecycle. Khi hoàn thiện production cần thêm conflict policy nếu record gốc đổi trong lúc editor mở, reset/namespace draft keys theo editor instance, error taxonomy và tests cho process recreation. SavedStateHandle không thay durable draft storage sau force stop hoặc khi OS không khôi phục saved state.

### 7.5. Validation ở domain boundary

UI có thể hiển thị lỗi sớm, nhưng repository/domain vẫn phải bảo vệ invariant. Title trim và không rỗng phải được kiểm trước commit. Nếu sau này có API, server cũng phải validate; client validation không phải security boundary.

### 7.6. Cancel semantics

Cancel rời editor mà không ghi draft vào Task entity. Nếu draft được persist để resume, Cancel có thể xóa draft theo policy hoặc giữ lại để user tiếp tục; phải nói rõ. Back gesture, app bar Up và nút Cancel cần cùng một policy khi dirty.

### 7.7. Dirty form guard

Nếu user đã thay đổi field, Back có thể hiển thị confirm discard. Không hiển thị confirm nếu form chưa dirty. Sau Save thành công, dirty=false. Nếu save đang chạy, ngăn double submit và định nghĩa Back behavior.

### 7.8. Save idempotency

Nút Save disabled khi đang lưu là UX guard; repository/database vẫn nên dùng ID ổn định để repeated calls không tạo duplicate. Với create, generate ID một lần cho draft trước save thay vì tạo UUID mới ở mỗi retry.

### 7.9. Date input

Ngày đến hạn là LocalDate-like value, không phải instant. Lưu epoch day hoặc ISO date theo contract; render theo locale. Nếu có giờ nhắc việc sau này, dùng instant/time zone semantics riêng. Không chuyển date-only qua UTC timestamp rồi vô tình lệch ngày ở timezone khác.

### 7.10. Keyboard và form navigation

Chọn keyboard type phù hợp, IME Next/Done, focus order và scroll-to-focused-field. Khi bàn phím mở, nút Save không bị che; kiểm edge-to-edge/insets. TalkBack đọc label, error và required status. Không chỉ dựa placeholder làm label.

## 8. Navigation Compose và back stack

### 8.1. Khởi tạo NavController

~~~kotlin
@Composable
fun TaskFlowApp() {
    val navController = rememberNavController()
    TaskFlowScaffold(
        navController = navController
    ) { innerPadding ->
        TaskFlowNavHost(
            navController = navController,
            modifier = Modifier.padding(innerPadding)
        )
    }
}
~~~

NavController được tạo ở composition root và truyền xuống nơi cần điều hướng. Không tạo controller trong từng row hoặc ViewModel. rememberNavController được Navigation Compose tích hợp với saved state; vẫn cần test process recreation và deep link theo version thực tế.

### 8.2. NavHost

~~~kotlin
@Composable
fun TaskFlowNavHost(
    navController: NavHostController,
    modifier: Modifier = Modifier
) {
    NavHost(
        navController = navController,
        startDestination = "tasks",
        modifier = modifier
    ) {
        composable("tasks") {
            val viewModel: TaskListViewModel = hiltViewModel()
            TaskListRoute(
                viewModel = viewModel,
                onOpenTask = { id ->
                    navController.navigate("task/" + Uri.encode(id))
                },
                onCreateTask = {
                    navController.navigate("task/new")
                }
            )
        }

        composable("task/new") {
            val viewModel: TaskEditorViewModel = hiltViewModel()
            TaskEditorRoute(
                viewModel = viewModel,
                onSaved = { navController.popBackStack() },
                onCancel = { navController.popBackStack() }
            )
        }

        composable(
            route = "task/{taskId}/edit",
            arguments = listOf(
                navArgument("taskId") { type = NavType.StringType }
            )
        ) {
            val viewModel: TaskEditorViewModel = hiltViewModel()
            TaskEditorRoute(
                viewModel = viewModel,
                onSaved = { navController.popBackStack() },
                onCancel = { navController.popBackStack() }
            )
        }

        composable(
            route = "task/{taskId}",
            arguments = listOf(
                navArgument("taskId") { type = NavType.StringType }
            )
        ) {
            val viewModel: TaskDetailViewModel = hiltViewModel()
            TaskDetailRoute(
                viewModel = viewModel,
                onEdit = { id ->
                    navController.navigate(
                        "task/" + Uri.encode(id) + "/edit"
                    )
                },
                onBack = { navController.popBackStack() },
                onDeleted = {
                    if (!navController.popBackStack("tasks", false)) {
                        navController.navigate("tasks") {
                            popUpTo("tasks") { inclusive = true }
                            launchSingleTop = true
                        }
                    }
                }
            )
        }

        composable("settings") {
            SettingsRoute()
        }
    }
}
~~~

Đây là cấu trúc minh họa. Cần khai báo Hilt bindings/ViewModel injection và imports theo project. Route task/new nên được khai báo trước route có parameter nếu phiên bản navigation/route matching của project có thể match rộng. Với typed routes ở phiên bản thư viện mới, có thể dùng serializable route types; không trộn hai cách trong cùng graph nếu chưa có migration plan.

### 8.3. Hilt và SavedStateHandle

Navigation Compose tích hợp ViewModel scope với NavBackStackEntry. Hilt có thể cung cấp repository và SavedStateHandle cho ViewModel. Route argument có key taskId sẽ có trong SavedStateHandle của destination. Nếu dùng manual DI, cần ViewModelProvider.Factory và SavedStateHandle support tương đương; không tự tạo ViewModel bằng constructor trong composable.

### 8.4. Back stack theo thao tác

| Thao tác | Stack trước | Stack sau |
| --- | --- | --- |
| Mở app | — | tasks |
| Mở detail | tasks | tasks → detail |
| Mở edit | tasks → detail | tasks → detail → edit |
| Save edit | … → edit | … → detail |
| Back detail | tasks → detail | tasks |
| Create | tasks | tasks → new |
| Save create | tasks → new | tasks |

### 8.5. Back từ editor

Back mặc định pop destination. Nếu editor dirty, dùng BackHandler/confirmation dialog để hỏi discard. Chỉ intercept khi có thay đổi chưa lưu; khi user chọn discard thì gọi callback pop. Nếu user chọn tiếp tục chỉnh sửa, đóng dialog và giữ draft. Không chặn Back vô điều kiện.

### 8.6. Predictive Back

Android predictive Back cần tương thích với target SDK, Navigation/Activity versions và custom Back handling. Không cài một OnBackPressed callback global chỉ để điều hướng về home. Dùng Navigation dispatcher và API hiện hành; nếu custom dirty-form guard, kiểm integration với predictive Back gesture và animation trên OS versions được hỗ trợ.

### 8.7. Top-level navigation

~~~kotlin
fun NavHostController.navigateTopLevel(route: String) {
    navigate(route) {
        popUpTo(graph.findStartDestination().id) {
            saveState = true
        }
        launchSingleTop = true
        restoreState = true
    }
}
~~~

Pattern này giữ state/back stack của top-level destinations theo Navigation Compose guidance. Kiểm behavior khi tab hiện tại có nested detail, khi deep link mở trực tiếp và khi process restore. Không gọi navigate lặp do recomposition; chỉ gọi trong user event/callback.

### 8.8. Bottom navigation

~~~kotlin
@Composable
fun TaskFlowBottomBar(
    navController: NavHostController
) {
    val entry by navController.currentBackStackEntryAsState()
    val currentRoute = entry?.destination?.route
    val tasksSelected =
        currentRoute == "tasks" || currentRoute?.startsWith("task/") == true
    NavigationBar {
        NavigationBarItem(
            selected = tasksSelected,
            onClick = { navController.navigateTopLevel("tasks") },
            icon = { Icon(Icons.Default.Checklist, null) },
            label = { Text("Công việc") }
        )
        NavigationBarItem(
            selected = currentRoute == "settings",
            onClick = { navController.navigateTopLevel("settings") },
            icon = { Icon(Icons.Default.Settings, null) },
            label = { Text("Cài đặt") }
        )
    }
}
~~~

Với nested destinations, selected state có thể cần kiểm hierarchy thay vì so route string trực tiếp. Ví dụ detail thuộc tab Công việc thì tab này vẫn được chọn. Có thể dùng destination hierarchy và route metadata để xác định top-level parent.

### 8.9. Không navigate từ body của composable

Không viết điều kiện trong composition rồi gọi navigate trực tiếp mỗi lần recomposition. Nếu cần điều hướng theo one-shot event từ ViewModel, collect event với lifecycle và consume đúng một lần. Với hành động trực tiếp như click row, callback từ UI gọi NavController ở host là đơn giản và dễ kiểm thử.

### 8.10. Navigation arguments

Khai báo argument type, nullable/default behavior và validation. ID thiếu/sai định dạng dẫn đến not-found hoặc invalid route state; không crash. Không nhét secrets hoặc dữ liệu nhạy cảm vào route vì route có thể xuất hiện trong logs/deep links.

### 8.11. Deep links

Deep link tới task detail cần parse URI, validate ID và kiểm record tồn tại. Nếu app được mở từ launcher hoặc external app, tạo back stack hợp lý theo navigation graph. Nếu không có parent history, Back có thể quay về app trước hoặc destination parent tùy deep link contract. Test cả cold start và warm start.

### 8.12. Back stack và dữ liệu đã xóa

Nếu detail route vẫn tồn tại sau khi record bị xóa, UI phải thể hiện not-found. Không crash khi repository Flow emit null. Nếu user bấm Edit từ not-found, không cho tạo một record mới vô tình với ID cũ.

### 8.13. Navigation event và snackbar

Save thành công có thể pop editor; lỗi lưu hiển thị snackbar/error state. Không vừa phát event navigate vừa set boolean saved=true mà không consume; process recreation có thể điều hướng lặp. Một cách đơn giản là để route callback xử lý save result sau khi ViewModel state báo completed và screen consume event đúng một lần.

### 8.14. Navigation tests

Test route stack, arguments, Back, Up, tab restore, deep link, invalid ID, deleted record và process recreation. Unit test ViewModel không chứng minh NavHost graph đúng; cần navigation/UI integration tests.

## 9. Chi tiết màn hình và component Compose

### 9.1. Scaffold và app structure

Dùng Scaffold cho top app bar, bottom bar và floating action button nếu phù hợp. Content nhận inner padding; tránh vẽ content dưới system bars hoặc padding hai lần. Với edge-to-edge, dùng WindowInsets APIs theo target SDK/Compose version.

### 9.2. Task row

Task row hiển thị title, status, due date nếu có và affordance mở detail. Toàn bộ row có semantics click; checkbox hoàn thành là action riêng, không để click checkbox cũng navigate detail. Touch target đủ lớn và label screen reader có context.

### 9.3. Filter chips

Filter chip thể hiện selected state và có content description/semantics. Thay filter chỉ cập nhật SavedStateHandle/ViewModel; không navigate sang route mới nếu filter là state của list. Nếu filter cần deep link/shareable, lúc đó mới cân nhắc route/query parameter.

### 9.4. Search field

TextField có label rõ, clear action có contentDescription, keyboard action phù hợp. Giữ cursor/selection khi state update; không reset TextField value khi Flow phát list mới. State query thuộc ViewModel nếu cần tồn tại khi rời screen.

### 9.5. Detail screen

Detail nhận Task? state từ ViewModel, có loading/error/not-found/content. Action Edit và Delete rõ ràng. Khi dữ liệu đổi từ Room, detail tự cập nhật qua Flow. Không dùng object truyền từ list làm bản dữ liệu duy nhất.

### 9.6. Editor screen

Editor có title, description, validation, due date, Save/Cancel và saving state. Form giữ focus/keyboard state phù hợp; Save disabled khi invalid/saving. Khi sửa existing task, hiển thị loading trong lúc đọc bản gốc; không cho Save trước khi load hoàn tất.

### 9.7. Delete confirmation

Dialog ghi rõ tên công việc sẽ xóa, nút Hủy và Xóa có semantics rõ. Sau confirm, ViewModel gọi repository; khi delete thành công mới điều hướng. Nếu lỗi, giữ detail và hiển thị error. Không pop trước rồi mới xóa nếu cần user thấy lỗi.

### 9.8. Loading, empty và error components

Tạo reusable components nhưng giữ nội dung phù hợp context. Loading dùng progress semantics; empty có action tạo task; no-results có action clear query/filter; error có retry và message an toàn. Không show raw exception.

### 9.9. Theme

Dùng Material 3 color scheme, typography và shape tokens. Theme preference lưu DataStore; UI collect state và áp theme ở app root. Hỗ trợ system dark mode, contrast và dynamic color nếu phù hợp. Không hardcode mọi màu ở từng screen.

### 9.10. Adaptive layout

Trên điện thoại, list → detail là navigation riêng. Trên màn hình lớn có thể dùng list-detail layout hoặc supporting pane. Domain/ViewModel state vẫn giữ; chỉ presentation/navigation layout thay đổi. Test resize, fold/unfold, landscape và window size classes.

### 9.11. Accessibility semantics

Dùng role/state/label/hint phù hợp. Icon-only button cần contentDescription; decorative icon có thể null. Focus order hợp lý, error được announce, touch target đủ lớn, không dùng màu làm tín hiệu duy nhất. Test TalkBack và font scale lớn.

### 9.12. Animation

Animation chuyển màn hình nên tôn trọng motion preferences và không cản Back. Không đặt logic nghiệp vụ trong animation completion callback. Nếu user điều hướng nhanh hoặc process restore, state cuối vẫn đúng.

### 9.13. Localization

Text dùng string resources, plural resources và date formatting theo locale. Không nối chuỗi thủ công để tạo câu; ngày/giờ không hardcode định dạng. Kiểm RTL và text expansion.

### 9.14. Error message

UI message hướng người dùng tới hành động tiếp theo. Log technical details trong diagnostics an toàn. Không show SQL, file path nội bộ, stack trace hoặc raw exception message.

## 10. Ghép ứng dụng và dependency injection

### 10.1. Application class

~~~kotlin
@HiltAndroidApp
class TaskFlowApplication : Application()
~~~

Nếu dùng Hilt, khai báo application class và manifest tương ứng. Nếu dùng manual DI, tạo AppContainer ở Application scope và cung cấp dependencies qua constructor. Không trộn nhiều DI containers.

### 10.2. Database

~~~kotlin
@Database(
    entities = [TaskEntity::class],
    version = 1,
    exportSchema = true
)
abstract class TaskDatabase : RoomDatabase() {
    abstract fun taskDao(): TaskDao
}
~~~

Export schema vào thư mục được cấu hình trong build để review/migration test. Version 1 chỉ là ví dụ; khi schema thay đổi, tăng version và thêm migration.

### 10.3. Hilt module

~~~kotlin
@Module
@InstallIn(SingletonComponent::class)
object TaskDataModule {
    @Provides
    @Singleton
    fun provideDatabase(
        @ApplicationContext context: Context
    ): TaskDatabase =
        Room.databaseBuilder(
            context,
            TaskDatabase::class.java,
            "taskflow.db"
        ).build()

    @Provides
    fun provideTaskDao(db: TaskDatabase): TaskDao = db.taskDao()

    @Provides
    @Singleton
    fun provideClock(): Clock = Clock.systemUTC()

    @Provides
    @Singleton
    fun provideTaskRepository(
        dao: TaskDao,
        clock: Clock
    ): TaskRepository =
        DefaultTaskRepository(dao, clock)
}
~~~

Ví dụ cần imports, Hilt/Room dependencies và mapper đã định nghĩa. Production nên inject Clock để test deterministic; database builder phải thêm migrations và callback phù hợp. Không dùng fallbackToDestructiveMigration cho dữ liệu người dùng nếu chưa có quyết định rõ.

### 10.4. MainActivity

~~~kotlin
@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            TaskFlowTheme {
                TaskFlowApp()
            }
        }
    }
}
~~~

Activity chỉ host Compose app và tích hợp edge-to-edge. Không đặt query/filter/task list trong Activity. Nếu app có intent/deep link, chuyển intent vào navigation entry point theo contract và validate.

### 10.5. Dependencies

Các nhóm dependency cần có:

| Nhóm | Thư viện/API |
| --- | --- |
| UI | Compose BOM, Material 3, Activity Compose |
| Lifecycle | lifecycle-runtime-compose, lifecycle-viewmodel-compose |
| Navigation | Navigation Compose |
| Persistence | Room runtime, KTX, compiler |
| Async | Kotlin coroutines, Flow |
| Preferences | DataStore Preferences nếu có theme settings |
| DI | Hilt Android + Hilt Navigation Compose, hoặc một DI approach khác |
| Test | JUnit, coroutine test, Room testing, Compose UI test |

Chọn version tương thích theo AndroidX release notes, Kotlin compiler/Compose compiler plugin và Gradle Plugin. Không sao chép một bảng version cũ mà không kiểm compatibility matrix.

### 10.6. Version catalog

Quản lý plugin/dependency versions trong version catalog để tránh khai báo rời rạc. Compose libraries nên dùng Compose BOM để đồng bộ versions trong cùng release train; Room, Navigation, Lifecycle và Hilt vẫn cần version riêng tương thích. Lock plugin versions và kiểm build reproducibility.

### 10.7. Manifest

Ứng dụng offline cơ bản không cần quyền internet, camera hay notification. Chỉ thêm permission khi tính năng thực sự cần. Nếu sau này thêm network sync, khai báo INTERNET; không xin runtime permission cho quyền normal này. Nếu thêm reminder, đánh giá notification permission theo Android version và user purpose.

### 10.8. Build variants

Có thể có debug và release; staging chỉ khi backend/config khác nhau thật. Mỗi variant cần application ID suffix/config rõ. Không đưa production API key/secret vào app. Experiment flags hoặc settings không phải security boundary.

### 10.9. Dependency injection trong ViewModel

Inject repository và SavedStateHandle qua constructor. Không gọi singleton service locator từ mọi method nếu có thể truyền dependency tường minh. Test có thể thay repository bằng fake và clock bằng fixed clock. ViewModel không tự khởi tạo Room.

### 10.10. Error handling ở repository

Room exceptions, disk full và migration failures cần được map thành data-layer error phù hợp. Không bắt mọi Throwable rồi bỏ qua. CancellationException phải được rethrow khi catch coroutine exceptions; cancellation là control flow. UI nhận safe message và retry policy phù hợp.

### 10.11. Database transaction

Một nghiệp vụ cập nhật nhiều bảng cần transaction. Với TaskFlow đơn giản, upsert một row có thể đủ. Nếu thêm labels/attachments, thao tác create task + relation cần atomicity để không tạo record nửa chừng. DAO transaction hoặc @Transaction đặt ở boundary đúng.

### 10.12. Threading

Room suspend DAO/Flow thực thi database work qua executor nội bộ. Nếu repository làm CPU-heavy mapping/search, chuyển sang dispatcher phù hợp; không tự dispatch tất cả sang IO theo thói quen. UI state update an toàn với StateFlow; không chặn main thread bằng runBlocking.

## 11. Kiểm thử theo layer

### 11.1. Test pyramid

~~~mermaid
flowchart TD
    A["Device / end-to-end tests"] --> B["Compose UI and navigation tests"]
    B --> C["ViewModel and repository tests"]
    C --> D["Domain/model tests"]
    D --> E["Static analysis and build checks"]
~~~

Unit tests chạy nhanh và cô lập logic; UI/navigation tests kiểm behavior thật; device tests xác minh lifecycle, keyboard, Back và accessibility. Không cần mọi rule đều kiểm qua UI test.

### 11.2. Domain tests

Kiểm title validation, status transitions, sorting/filtering và date semantics. Dùng fixed Clock để test timestamp. Test empty title, whitespace-only, due date null và unknown enum handling.

### 11.3. Repository tests

Dùng in-memory Room database cho tests; kiểm observeAll emits after upsert, observeById emits null after delete, status update giữ createdAt và thay updatedAt. Test transaction/migration riêng. Không dùng production database path.

### 11.4. ViewModel tests

Fake repository phát Flow có thể điều khiển; test query/filter, loading, error, save validation, duplicate save guard và task-not-found. Dùng kotlinx-coroutines-test TestDispatcher và test scheduler; không dùng delay/sleep dài.

### 11.5. Compose UI tests

Kiểm text/semantics, click row, filter chip, search, FAB, validation message, dialog confirm/cancel và loading/empty/error state. Test bằng semantics selectors ổn định thay vì phụ thuộc vị trí pixel.

### 11.6. Navigation tests

Kiểm mở detail với ID đúng, edit rồi save quay về detail, Back quay về list, top-level tab restore, invalid deep link và deleted record. Assert destination/back stack behavior qua NavController test harness hoặc Compose integration.

### 11.7. State restoration tests

Kiểm query/filter/scroll sau rotation/configuration change; editor draft sau recreation; navigation stack sau activity recreation. Process death cần test framework/device scenario phù hợp, không chỉ recreate Activity trong cùng process.

### 11.8. Persistence tests

Save task, đóng/reopen database và xác nhận dữ liệu còn. Kill/restart app process và xác nhận records còn. Test migration từ schema version cũ có fixture; xác minh không mất data.

### 11.9. Accessibility tests

Kiểm semantics tree, contentDescription, labels, selected state, touch targets, focus traversal, font scale và TalkBack. Compose test có thể assert semantics nhưng vẫn cần device/manual assistive tech checks cho hành vi thực.

### 11.10. Screenshot tests

Dùng screenshot/golden tests cho visual regressions ở light/dark, font scale, locale và screen sizes. Screenshot không chứng minh navigation, persistence hoặc accessibility; cần functional tests bổ sung.

### 11.11. Test double

Fake repository phù hợp cho ViewModel/Compose screen tests; Room in-memory phù hợp repository tests. Mock không nên giả lập quá sâu mọi DAO call khiến test chỉ xác nhận implementation details. Test observable behavior và contracts.

### 11.12. Flaky tests

Tránh sleep cứng, random IDs không kiểm soát và dựa vào animation timing. Dùng test clock/dispatcher, await idle và deterministic fixture. Nếu test phụ thuộc network/OS service, phân loại integration test và chuẩn bị environment rõ.

### 11.13. Test data

Mỗi test tạo dữ liệu độc lập với ID riêng, reset database hoặc dùng isolated database. Không dùng một database shared giữa tests song song. Test ngày tháng theo fixed clock/timezone.

### 11.14. Release build verification

Chạy test/build trên release variant, kiểm R8/minification nếu bật, manifest merge, signing config và startup. Không lưu keystore/private signing keys trong repository. Build debug pass không đủ để phát hành.

## 12. Lifecycle, process recreation và phục hồi

### 12.1. Recomposition

Compose có thể gọi lại composable nhiều lần. Không tạo side effect như insert database, navigate hoặc gửi analytics trực tiếp trong body. Dùng callbacks, LaunchedEffect/DisposableEffect theo key/lifecycle phù hợp và đảm bảo effect không chạy lặp ngoài ý muốn.

### 12.2. Configuration change

Rotation, font scale, locale và window size có thể recreate Activity hoặc thay composition. ViewModel giữ screen state qua configuration change; rememberSaveable giữ state nhỏ; Room giữ domain data. Test từng loại state thay vì giả tất cả tự phục hồi.

### 12.3. Process death

Android có thể kill process khi app ở background. ViewModel và in-memory repository mất. Room giữ task records; SavedStateHandle có thể khôi phục screen state nhỏ nếu OS saved instance state. Khi app cold-start lại, không phụ thuộc object memory cũ.

### 12.4. Force stop và task removal

Force stop, user swipe app khỏi recent tasks và process kill không có cùng semantics trên mọi OS/version. Không hứa mọi transient UI state sẽ phục hồi. Dữ liệu đã Save phải bền; draft chỉ phục hồi nếu đã persist hoặc saved state được OS giữ trong trường hợp đó.

### 12.5. Navigation restoration

rememberNavController tích hợp saved state của Navigation. Tuy nhiên deep link, nested graph, top-level save/restore và destination arguments cần kiểm thử với version thư viện thực tế. Không tự serialize toàn bộ back stack vào Room.

### 12.6. Scroll restoration

rememberLazyListState có saver để phục hồi vị trí. Nếu dataset/filter thay đổi, index có thể không còn trỏ cùng item; dùng stable keys và cân nhắc lưu first visible item ID nếu cần semantics mạnh hơn. Sau delete, clamp vị trí hợp lệ.

### 12.7. Editor draft restoration

SavedStateHandle lưu field text nhỏ. Khi edit, cần biết draft thuộc taskId nào và version/base record nào. Nếu record gốc thay đổi trong lúc editor mở, xác định conflict policy: reload, merge hoặc báo stale edit. Không ghi đè silently.

### 12.8. Background work

TaskFlow v1 không có background worker. Nếu sau này thêm reminder/sync, dùng WorkManager cho persistent deferrable work phù hợp; không dùng coroutine của ViewModel cho công việc cần sống qua process death. Reminder thời điểm chính xác cần xem AlarmManager/notification policy; WorkManager không đảm bảo chạy đúng giây.

### 12.9. Notification deep link

Nếu reminder mở task detail, notification payload mang taskId và route intent. Khi tap, validate record tồn tại và build navigation stack đúng. Không đưa full task data hoặc private description vào notification payload/lock screen nếu không cần.

### 12.10. Multi-window và foldables

Một app có thể có nhiều Activity instances hoặc windows; singleton mutable screen state dễ bị chia sẻ sai. Scope ViewModel theo navigation entry/Activity owner. Test resize, multi-window và fold/unfold; không giả chỉ có một screen instance.

### 12.11. Locale và timezone change

Ngày đến hạn là date-only nên hiển thị theo locale nhưng không đổi ngày do timezone. Nếu user đổi locale khi app đang mở, UI format lại; stored value không đổi. Nếu có reminder instant, timezone changes cần recalculation policy.

### 12.12. Memory pressure

Không giữ bitmap lớn hoặc danh sách vô hạn trong ViewModel. LazyColumn chỉ compose phần cần thiết; Room query/paging khi data lớn. Khi app trở lại sau process death, reload từ durable source.

### 12.13. Lifecycle-aware subscriptions

UI collection dừng/tiếp tục theo lifecycle. Repository Flow không nên giữ Activity reference. Đóng resource đúng owner; nếu DAO Flow, Room quản lý subscription khi collector cancel.

### 12.14. Idempotent restoration

Restore không được tự tạo Task mới, gửi lại Save hoặc navigate duplicate. Mọi mutation có operation identity/guard; one-shot events được consume. Test cold start sau khi Save đã commit nhưng trước khi UI pop.

## 13. Hoàn thiện feature và các boundary còn lại

### 13.1. Detail UI state

~~~kotlin
data class TaskDetailUiState(
    val task: Task? = null,
    val isLoading: Boolean = true,
    val notFound: Boolean = false,
    val errorMessage: String? = null,
    val isDeleting: Boolean = false
)
~~~

Detail state phải phân biệt loading, not-found, error và content. Không dùng task=null cho cả bốn trạng thái vì UI không thể biết đang tải hay record đã bị xóa.

### 13.2. Detail ViewModel

~~~kotlin
@HiltViewModel
class TaskDetailViewModel @Inject constructor(
    repository: TaskRepository,
    savedStateHandle: SavedStateHandle
) : ViewModel() {
    private val taskId: String =
        checkNotNull(savedStateHandle["taskId"])

    val uiState: StateFlow<TaskDetailUiState> =
        repository.observeTask(taskId)
            .map { task ->
                TaskDetailUiState(
                    task = task,
                    isLoading = false,
                    notFound = task == null
                )
            }
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                TaskDetailUiState()
            )
}
~~~

Ví dụ rút gọn; repository error cần được catch/map thành error state. checkNotNull chỉ phù hợp nếu route contract bắt buộc taskId; nếu deep link có thể thiếu ID, validate ở navigation boundary và hiển thị invalid destination thay vì crash.

### 13.3. Delete flow

ViewModel cần expose delete operation state, gọi repository.delete(taskId), và chỉ báo deleteCompleted sau khi database operation thành công. UI mở confirmation dialog, đóng dialog sau khi user xác nhận, hiển thị progress và gọi callback onDeleted khi operation hoàn tất. Nếu lỗi, giữ detail và cho retry.

### 13.4. DAO update query

~~~kotlin
@Query("""
    UPDATE tasks
    SET status = :status, updatedAtEpochMillis = :updatedAt
    WHERE id = :id
""")
suspend fun updateStatus(
    id: String,
    status: String,
    updatedAt: Long
): Int
~~~

DAO trả số row được cập nhật. Nếu bằng 0, record không còn tồn tại; ViewModel có thể phát not-found. Query update tránh read-modify-write race trong ví dụ repository trước.

### 13.5. Mapper hai chiều

~~~kotlin
fun Task.toEntity(): TaskEntity = TaskEntity(
    id = id,
    title = title,
    description = description,
    status = status.name,
    dueDateEpochDay = dueDateEpochDay,
    createdAtEpochMillis = createdAtEpochMillis,
    updatedAtEpochMillis = updatedAtEpochMillis
)
~~~

Mapper phải có unit tests cho mọi field; không bỏ sót dueDate, createdAt hoặc status khi edit. Nếu entity schema có field mới, cập nhật mapper và migration đồng thời.

### 13.6. Settings state

Theme có thể là enum SYSTEM/LIGHT/DARK. DataStore Flow là source of truth; SettingsViewModel map sang UI state; app root collect theme preference và áp theme. Không lưu theme riêng ở mỗi screen. Nếu user đổi theme, Compose recomposition cập nhật palette mà không làm mất task state.

### 13.7. Empty database seed

Demo data có thể được thêm trong debug build hoặc test fixture. Không tự seed mỗi app launch nếu user đã xóa hết tasks. Seed phải idempotent và chỉ chạy theo explicit setup/migration policy.

### 13.8. Search query lớn

Nếu danh sách hàng chục nghìn records, query bằng DAO với LIKE/FTS và paging. Giới hạn query input, index các cột cần tìm và đo query plan. Không load toàn bộ DB vào memory mỗi lần ký tự thay đổi.

### 13.9. Sorting và stable order

Thứ tự danh sách phải deterministic khi updatedAt trùng; thêm tie-breaker như ID. Nếu sort theo due date, xử lý null rõ ràng. Test sorting theo fixed clock để không flaky.

### 13.10. Concurrent edits

Nếu hai screen/editor cùng sửa một task (multi-window), có thể stale overwrite. Thêm version/updatedAt check hoặc optimistic concurrency policy khi cần. Nếu v1 chỉ hỗ trợ một editor, vẫn phải xử lý record đã bị xóa/đổi trước Save.

### 13.11. Error state và retry contract

Mỗi lỗi cần phân loại: validation, not found, storage full, database unavailable, migration failure, cancelled và unexpected. Retry chỉ phù hợp lỗi transient. Không cho retry validation error nếu input chưa đổi; không retry delete khi record đã bị xóa mà không xử lý idempotent.

### 13.12. Logging và diagnostics

Ghi event metadata cần thiết như screen, action, app build và error category; không ghi title/description của Task nếu không có basis. Dùng structured logging có redaction. Trong app local, không cần analytics backend để hoàn thành bài thực hành.

### 13.13. Security boundary

TaskFlow không có account/backend nên database local không phải cơ chế authorization. Nếu mở rộng thành multi-user/cloud, mọi API phải enforce access ở server; route ID không phải quyền truy cập. File/database protection phụ thuộc threat model và Android storage APIs.

### 13.14. Handoff contract giữa UI và ViewModel

Callbacks nên có tên mô tả intent: onQueryChanged, onFilterSelected, onTaskClicked, onSaveClicked, onDeleteConfirmed. Không truyền NavController vào TaskListScreen. Screen không biết repository; ViewModel không biết pixel layout.

## 14. Build, chạy và debug dự án

### 14.1. Tạo project

Tạo Android project Kotlin với Compose support, min SDK phù hợp yêu cầu và Material 3. Cấu hình Gradle/Kotlin/Compose plugin tương thích theo Android Studio/AGP hiện tại. Tạo package structure trước khi thêm feature.

### 14.2. Thứ tự triển khai

1. Khai báo domain model và repository interface.
2. Tạo Room entity, DAO, database và migration baseline.
3. Viết repository implementation/mappers.
4. Cấu hình DI và inject repository vào ViewModel.
5. Xây TaskListUiState và TaskListViewModel.
6. Làm list UI stateless, filter/search và list item.
7. Thêm NavHost, detail route và Back behavior.
8. Thêm editor create/edit, validation và dirty form guard.
9. Thêm DataStore theme và settings screen.
10. Thêm tests, accessibility, release build và device verification.

### 14.3. Chạy trên emulator

Kiểm screen sizes, navigation, rotation, font scale và theme. Emulator tiện cho test nhanh nhưng không đại diện mọi physical device, keyboard, OEM behavior hoặc memory pressure.

### 14.4. Chạy trên thiết bị thật

Test system Back gesture/3-button, keyboard, TalkBack, edge-to-edge, font scale, rotation, process background/kill và app update. Thiết bị thật cần cho các hành vi phụ thuộc OS/device. Không yêu cầu quyền nhạy cảm nếu project không dùng.

### 14.5. Compose Preview

Tạo Preview cho list content, empty, error, detail, editor validation và dark theme. Dùng fake state, không mở database hoặc gọi network trong Preview. Preview hỗ trợ visual design, không thay runtime test.

### 14.6. Layout Inspector

Dùng Layout Inspector/Compose tooling để xem composition, semantics và recomposition khi cần. Recomposition tự nó không phải bug; tìm expensive work hoặc state loop có thể gây performance issue.

### 14.7. Logcat

Filter theo package/process và log tag. Không ghi toàn bộ object Task chứa user text. Khi crash, lấy exception stack, exact app build, OS/device và reproduction steps. Nếu release minified, giữ mapping/symbol artifacts đúng build.

### 14.8. Database Inspector

Kiểm Room tables, rows, schema và query trong debug. Không sửa production data qua inspector. Test migrations bằng exported schema và fixture; database hiện tại mở được không chứng minh upgrade từ version cũ an toàn.

### 14.9. Performance

Đo startup, frame jank, recomposition, database query và memory với workload đại diện. LazyColumn dùng stable keys; tránh nested scroll không cần thiết và load ảnh/file lớn đồng bộ. Không tối ưu dựa trên cảm giác khi chưa đo.

### 14.10. Crash triage

Phân biệt crash, ANR, exception bị catch và UI state stuck. Với crash, xem stack/symbols; với ANR, xem main-thread stack; với spinner, trace state transitions/repository operation. Không sửa bằng cách swallow exception.

### 14.11. Release build

Tạo signed release bằng keystore quản lý an toàn, bật minification nếu dự án dùng, kiểm mapping files và test trên thiết bị. Không commit signing keys. Kiểm versionCode tăng và versionName đúng; giữ build artifacts theo release.

### 14.12. CI

CI có thể chạy lint, unit tests, instrumentation tests phù hợp, assemble debug/release và dependency checks. Cache build không được làm dependency resolution trôi nổi. Lưu test reports và mapping/symbol files của release artifacts theo access policy.

### 14.13. Dependency updates

Nâng từng nhóm thư viện có kế hoạch, đọc release notes và chạy regression suite. Compose, Kotlin, AGP, Navigation, Lifecycle, Room và Hilt có compatibility constraints. Không thay tất cả versions cùng lúc khi đang debug một lỗi.

### 14.14. Definition of Done

Feature hoàn thành khi user journey pass, state ownership rõ, navigation/back đúng, data bền, errors có fallback, accessibility được kiểm, tests có evidence, release-like build chạy được và known limitations được ghi. “Build thành công” chỉ là một điều kiện.

## 15. Thiết kế kiểm thử navigation và state

### 15.1. State transition table

| Event | State trước | State sau | Side effect |
| --- | --- | --- | --- |
| Query changed | query cũ | query mới | Filter list |
| Filter selected | ALL | OPEN | Recompute visible items |
| Task clicked | List | Detail route | Observe task ID |
| Save clicked | Draft valid | Saving | Repository upsert |
| Save success | Saving | Saved | Pop editor |
| Save failed | Saving | Error | Giữ draft, retry |
| Delete confirmed | Detail | Deleting | Repository delete |
| Delete success | Deleting | Deleted | Pop detail |
| Back dirty | Editor dirty | Confirm discard | Không tự save |

### 15.2. Navigation contract

Mỗi route có input contract, owner, expected back destination và not-found behavior. Ví dụ detail nhận taskId bắt buộc, không nhận Task object. Editor route create không có taskId; edit route có taskId. Deep link route phải khai báo URI pattern và parent/back behavior.

### 15.3. State contract

Query/filter sống qua navigation và process recreation theo SavedStateHandle. Scroll state sống qua composition/navigation restore. Task records sống qua process death nhờ Room. Theme sống qua restart nhờ DataStore. Draft sống qua process death nếu được save state hoặc persist theo policy.

### 15.4. Back contract

Back từ detail về list giữ query/filter/scroll. Back từ editor clean pop ngay. Back từ editor dirty hỏi discard. Back từ dialog đóng dialog trước. Back ở root đi theo Android system behavior. Up có thể khác Back khi destination được mở từ deep link.

### 15.5. Test cold/warm navigation

Cold start mở app từ launcher/deep link; warm start mở app đã có task stack. Kiểm current route, arguments, parent stack, duplicate destination và Back. Deep link tới task đã xóa hiển thị not-found.

### 15.6. Test multiple taps

Double tap row không tạo hai detail destinations nếu không mong muốn; double tap Save không tạo duplicate task; double tap Delete không gây crash. UI disable action pending nhưng repository/DB vẫn phải an toàn.

### 15.7. Test asynchronous ordering

Query A bắt đầu, query B bắt đầu sau, response A về muộn. UI phải hiển thị kết quả query B. Repository/DAO Flow giúp state cập nhật, nhưng network search sau này cần cancellation/generation guard.

### 15.8. Test error recovery

Database read error, disk full khi save, task not found, invalid route và migration error có UI fallback. Không biến error thành empty state. Sau retry thành công, screen state chuyển về content và không giữ stale error.

### 15.9. Test process recreation

Dùng developer option “Don’t keep activities” chỉ để quan sát Activity recreation, không coi đó là mô phỏng process death đầy đủ. Dùng instrumentation/device test để kiểm state restore; xác minh Room data sau khi process thực sự kết thúc và app mở lại.

### 15.10. Test accessibility navigation

TalkBack có thể focus từng item/action; heading/labels có thứ tự; dialog focus được quản lý; Back/Close có label. Keyboard navigation/external keyboard và switch access cần alternative cho gestures.

### 15.11. Test responsive navigation

Phone compact dùng list/detail navigation; tablet có thể show list và detail đồng thời. Back semantics trên expanded layout cần rõ: đóng detail pane hay rời screen. Navigation model và UI layout phải phối hợp, không tạo hai nguồn selected item.

### 15.12. Regression after library upgrade

Sau Navigation/Compose/Lifecycle update, chạy tests Back, predictive Back, tab save/restore, deep link, process restore và semantics. Không chỉ snapshot test.

## 16. Ma trận 60 ca kiểm thử độc lập T01–T60

**T01–T60 là kế hoạch kiểm thử, chưa được chạy trên ứng dụng hoặc thiết bị.** Mỗi ca dùng fixture riêng, reset database/navigation state trước khi chạy. Không cộng dồn kết quả giữa các ca. Khi thực thi, ghi app build, Android version/device, precondition, action, expected, actual, evidence và status. Chỉ ghi PASS khi có actual evidence; chưa chạy là NOT RUN; N/A cần lý do.

### 16.1. T01–T10 — Data và repository

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **T01** | Lưu Task với title hợp lệ. | Row tồn tại trong Room với ID ổn định. |
| **T02** | Lưu title chỉ có whitespace. | Validation từ chối, không insert. |
| **T03** | Sửa title của Task hiện có. | ID/createdAt giữ nguyên; updatedAt đổi. |
| **T04** | Xóa một Task tồn tại. | DAO xóa đúng ID; Flow emit list mới. |
| **T05** | Xóa ID không tồn tại. | Không crash; kết quả no-op/not-found rõ. |
| **T06** | Toggle status OPEN → DONE. | Status đổi và updatedAt cập nhật. |
| **T07** | Lưu dueDate null. | Database giữ null, không dùng sentinel. |
| **T08** | Đọc record có status không nhận diện. | Recovery/error policy được áp dụng rõ, không crash. |
| **T09** | Observe Task rồi delete record. | Flow emit null. |
| **T10** | Mở database sau app restart. | Tasks đã commit vẫn còn. |

### 16.2. T11–T20 — List, query và filter

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **T11** | Database rỗng, mở list. | Empty state và action tạo mới xuất hiện. |
| **T12** | Có records nhưng query không match. | No-results state, không hiển thị empty database state. |
| **T13** | Gõ query khớp title. | Chỉ các item phù hợp hiển thị. |
| **T14** | Gõ query khớp description. | Item phù hợp được tìm thấy. |
| **T15** | Query có chữ hoa/thường khác nhau. | Matching theo normalization đã định nghĩa. |
| **T16** | Chọn filter OPEN. | Chỉ task OPEN hiển thị. |
| **T17** | Chọn filter DONE. | Chỉ task DONE hiển thị. |
| **T18** | Đổi query trong filter OPEN. | Cả hai điều kiện được áp dụng đồng thời. |
| **T19** | Clear query. | Query rỗng và list phản ánh filter hiện tại. |
| **T20** | DAO emit list mới sau insert. | UI cập nhật từ Flow mà không cần manual refresh. |

### 16.3. T21–T30 — Navigation và Back

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **T21** | Tap một Task row. | Detail mở với đúng taskId. |
| **T22** | System Back từ detail. | Trở về list đúng back stack. |
| **T23** | App bar Up từ detail đi từ list. | Trở về list theo hierarchy. |
| **T24** | Mở create từ list. | Editor create mở, không có taskId. |
| **T25** | Save create thành công. | Pop editor, task mới xuất hiện. |
| **T26** | Cancel create khi clean. | Pop editor, không insert record. |
| **T27** | Mở edit từ detail. | Editor nhận taskId đúng. |
| **T28** | Save edit thành công. | Quay detail và thấy data mới từ repository. |
| **T29** | Back từ editor dirty. | Hiển thị discard confirmation. |
| **T30** | Cancel discard confirmation. | Vẫn ở editor, draft còn nguyên. |

### 16.4. T31–T40 — State restoration và lifecycle

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **T31** | List query rồi mở detail/Back. | Query được giữ. |
| **T32** | Chọn filter OPEN rồi mở detail/Back. | Filter được giữ. |
| **T33** | Scroll list, mở detail/Back. | Scroll position được restore theo policy. |
| **T34** | Rotate ở list. | Query/filter/list state không mất. |
| **T35** | Rotate ở editor dirty. | Draft được giữ. |
| **T36** | Activity recreate ở detail. | taskId và detail state được phục hồi. |
| **T37** | Process death sau Task đã commit. | Task vẫn còn sau cold start. |
| **T38** | Process death khi editor draft chưa persisted. | Behavior đúng giới hạn/policy đã nêu; không giả durable. |
| **T39** | App background rồi resume. | Không tạo navigation destination duplicate. |
| **T40** | Mở/đóng tab Settings nhiều lần. | Tasks tab state/back stack được giữ theo pattern. |

### 16.5. T41–T50 — Error, delete và deep link

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **T41** | Mở detail với ID không tồn tại. | Not-found state, không crash. |
| **T42** | Task bị xóa khi detail đang mở. | Detail chuyển not-found. |
| **T43** | Delete confirm. | Repository delete; sau success quay list. |
| **T44** | Delete cancel. | Record còn nguyên, dialog đóng. |
| **T45** | Delete repository failure. | Giữ detail, hiển thị error/retry. |
| **T46** | Deep link cold-start tới valid task. | Detail mở và Back behavior hợp lệ. |
| **T47** | Deep link tới deleted task. | Not-found fallback. |
| **T48** | Deep link ID có ký tự cần encode. | Route parse đúng ID hoặc reject an toàn. |
| **T49** | Save repository throws storage error. | Draft còn; error message safe. |
| **T50** | Query database throws. | Error state, không giả list rỗng. |

### 16.6. T51–T60 — Accessibility, responsive và release

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **T51** | TalkBack đọc Task row. | Title/status/action context rõ. |
| **T52** | Icon-only Add button. | Có content description. |
| **T53** | Font scale lớn. | Text không clip; controls còn dùng được. |
| **T54** | Dark theme. | Contrast và selected states đủ rõ. |
| **T55** | RTL locale. | Layout/text direction đúng. |
| **T56** | Keyboard mở trong editor. | Focus và Save action không bị che. |
| **T57** | Landscape/tablet resize. | Layout thích ứng, state không reset ngoài ý muốn. |
| **T58** | Predictive Back trên supported OS. | Gesture/animation và dirty guard hoạt động đúng. |
| **T59** | Release build minified. | App khởi động và navigation/data hoạt động. |
| **T60** | Upgrade từ database schema cũ. | Migration giữ nguyên records và mở app được. |

### 16.7. Mẫu actual test record

~~~text
Case ID:
App version / versionCode / build ID:
Android version / API level / device:
Precondition and fixture:
Steps:
Expected:
Actual:
Evidence (test report / screenshot / log):
Status: PASS / FAIL / NOT RUN / N/A
Defect ID / owner / retest:
~~~

### 16.8. Test evidence

Unit test report phù hợp cho domain/ViewModel; Room migration test cho persistence; Compose semantics/UI test cho interaction; device evidence cho lifecycle/Back/keyboard/TalkBack. Screenshot không thay thế test behavior. Không đánh PASS chỉ vì build thành công.

## 17. Bài thực hành TaskFlow A–M

### 17.1. Quy tắc làm bài

Mỗi bài A–M là tình huống độc lập. Tạo fixture và navigation state mới cho từng bài; không cộng dồn số Task hoặc giả định trạng thái từ bài trước. Với mỗi bài, nêu: symptom/requirement, state owner, route/back behavior, persistence contract, expected UI và test chứng minh. Nếu cần thay đổi kiến trúc, giải thích vì sao.

### 17.2. Phần A — Giữ filter và scroll

Danh sách có 80 Task. User chọn filter OPEN, gõ query “báo cáo”, cuộn tới item thứ 25 rồi mở detail. Sau khi Back, query bị reset và list về đầu. Xác định state nào thuộc ViewModel, state nào thuộc LazyListState, cách Navigation giữ back stack và các test cần viết.

### 17.3. Phần B — Route truyền cả object

Một developer serialize toàn bộ Task vào route để detail render nhanh. User mở detail, một background update thay đổi status trong Room, nhưng detail vẫn hiển thị status cũ. Giải thích nguyên nhân và thiết kế route/repository flow để detail phản ánh source of truth.

### 17.4. Phần C — Dirty editor

User mở edit, đổi title, rồi dùng system Back. Product yêu cầu hỏi có bỏ thay đổi không. Đề xuất dirty state, BackHandler/dialog behavior, Save/Cancel semantics và cách tránh dialog xuất hiện lặp sau rotation.

### 17.5. Phần D — Process death

User tạo Task, nhấn Save, database commit thành công nhưng app bị kill trước khi navigation pop. Khi mở lại, user thấy Task đã có và editor không tự tạo duplicate. Nêu source of truth, operation identity/ID, restoration và regression test.

### 17.6. Phần E — Deep link tới task

Notification mở URI taskflow://task/{id}. Nếu app cold-start, cần mở detail; Back phải có behavior hợp lý. Nếu task đã bị xóa, app hiển thị not-found. Thiết kế route, URI validation, parent stack và tests.

### 17.7. Phần F — Hai top-level tabs

User ở Tasks tab với filter DONE và scroll position, chuyển Settings, đổi theme rồi quay lại Tasks. State list phải được giữ. Thiết kế top-level navigation save/restore và chỉ ra điều gì cần lưu riêng ở ViewModel/Room/DataStore.

### 17.8. Phần G — Double tap Save

User nhấn Save hai lần nhanh, tạo hai Task giống nhau. Đề xuất UI pending state, stable draft ID, repository idempotency và test concurrency. Giải thích vì sao chỉ disable button chưa đủ.

### 17.9. Phần H — Response đến sai thứ tự

Sau này app có remote search. Query “a” gửi trước, query “ab” gửi sau; response “ab” về trước, response “a” về sau. UI cuối cùng hiển thị kết quả query cũ. Đề xuất cancellation/generation guard và test deterministic.

### 17.10. Phần I — Migration

Phiên bản 1 có Task title/description. Phiên bản 2 thêm priority và due date. User đang ở v1 nâng cấp app; dữ liệu cũ phải được giữ và field mới có default hợp lệ. Thiết kế migration, schema export và test fixture.

### 17.11. Phần J — Tablet list-detail

Trên điện thoại, list và detail là hai destination. Trên tablet, muốn hiển thị list và detail cùng lúc. Đề xuất state selectedTaskId, responsive layout, Back behavior và cách tránh hai nguồn selected state.

### 17.12. Phần K — Accessibility

Task row có checkbox hoàn thành, click mở detail và icon menu. TalkBack đọc “button” nhưng không nêu title; user không phân biệt checkbox với row action. Đề xuất semantics/labels/roles/focus order và tests.

### 17.13. Phần L — Query chậm

Database có 50.000 Task. ViewModel tải tất cả rồi filter mỗi ký tự; typing bị lag và memory tăng. Đề xuất DAO query, index/FTS, debounce, Paging và performance evidence.

### 17.14. Phần M — Release regression

Debug build pass, release build minified crash khi mở detail từ notification. Nêu build metadata, mapping/symbol artifacts, deep link/back stack checks, test release-like artifact và quy trình triage.

## 18. Đáp án tự đối chiếu TaskFlow A–M

### 18.1. Đáp án A — State ownership

Query/filter thuộc TaskListViewModel và có thể persist qua SavedStateHandle. Scroll thuộc LazyListState, được rememberSaveable; stable keys theo Task ID. Navigation entry của list phải được giữ khi mở detail và restore đúng khi Back. Test query/filter/scroll trước-sau navigation, rotation và top-level tab switching; không tự tạo list destination mới mỗi lần mở detail.

### 18.2. Đáp án B — Route chỉ mang ID

Task object trong route là snapshot cũ, không subscribe thay đổi từ Room. Route nên là task/{taskId}; detail ViewModel đọc repository.observeTask(taskId) và map Flow thành UI state. Khi Room update, detail nhận status mới. Nếu task không tồn tại, not-found. Không truyền object lớn hoặc coi route args là source of truth.

### 18.3. Đáp án C — Dirty guard

Editor giữ original snapshot và draft; dirty = draft khác normalized original. Back khi clean pop ngay; Back khi dirty mở confirmation. Discard mới pop; Continue giữ draft. Confirmation visibility là transient UI state và không cần phục hồi sau process death nếu app restore lại editor thì có thể hỏi lại theo policy. Không lưu dialog event vào SavedStateHandle như one-shot event không được consume.

### 18.4. Đáp án D — Commit trước navigation

Room là source of truth. Tạo ID một lần cho draft trước Save; upsert với ID ổn định. Khi process khởi động lại, list Flow đọc record đã commit. Navigation stack có thể restore editor; ViewModel cần reconcile ID đã save và chuyển về detail/list hoặc hiển thị saved state mà không insert lại. Test kill sau DB commit trước pop và double Save.

### 18.5. Đáp án E — Deep link

Khai báo URI pattern và parse task ID, validate format. Nếu cold start, Navigation tạo destination detail; parent stack có thể được tạo bằng deep link/task stack policy hoặc Back fallback theo product. Repository kiểm record; not-found nếu đã xóa. Không coi ID trong URI là authorization nếu sau này có private backend data.

### 18.6. Đáp án F — Top-level tabs

Dùng một NavController, top-level navigation với popUpTo(startDestination){saveState=true}, launchSingleTop và restoreState=true theo Navigation Compose pattern. Query/filter ở list ViewModel/SavedStateHandle; scroll ở LazyListState; theme ở DataStore. Không tạo NavController mới khi đổi tab hoặc lưu toàn bộ state trong một global singleton.

### 18.7. Đáp án G — Double Save

UI set isSaving ngay khi nhận action và disable CTA; ViewModel guard nếu operation đang pending. Draft có stable ID trước lần lưu đầu; repository upsert theo ID và DB primary key ngăn duplicate. Nếu retry sau uncertain outcome, cùng ID được dùng. Test concurrent taps và process death. Button disable là UX guard nhưng không thay idempotent data contract.

### 18.8. Đáp án H — Out-of-order response

Mỗi query có generation/request ID; khi response về, chỉ apply nếu generation vẫn là current. Cancel request cũ nếu transport hỗ trợ; cancellation không luôn đảm bảo server dừng. Dùng fake network/completer để kiểm soát thứ tự response; assert query “ab” vẫn hiển thị sau khi “a” trả muộn.

### 18.9. Đáp án I — Migration

Tăng Room database version, thêm priority/dueDate columns với default/nullable phù hợp. Viết Migration(1,2) và export schema. Dùng MigrationTestHelper tạo DB v1 có fixture, migrate lên v2 và xác nhận title/description giữ nguyên, priority default, dueDate null. Không destructive migration nếu user data cần giữ.

### 18.10. Đáp án J — Adaptive layout

Một state owner selectedTaskId trong screen ViewModel/parent navigation scope. Compact layout navigate detail; expanded layout render detail pane theo selected ID. Back compact pop; expanded có thể clear selection/close pane theo design. Không duy trì selected ID độc lập ở list và detail khiến chúng lệch nhau. Test resize/fold/unfold và rotation.

### 18.11. Đáp án K — Accessibility

Task row label cần chứa title và status; checkbox có role/label riêng như “Đánh dấu [title] hoàn thành”; row action là mở chi tiết. Menu button có label “Tùy chọn cho [title]”. Focus order row → checkbox → menu; không gộp nhiều hành động thành một semantics node không thể thao tác riêng. Test TalkBack/semantics tree.

### 18.12. Đáp án L — Query performance

Chuyển filter/search xuống DAO; index theo các trường lọc/sort, cân nhắc FTS cho text search và Paging cho dataset lớn. Debounce input để giảm query churn; cancel query cũ. Đo query latency, frame time, memory và scroll performance với dataset 50.000 rows. Không load tất cả rows vào memory mỗi keystroke.

### 18.13. Đáp án M — Release regression

Lấy exact versionCode/build ID, Android version/API, device, deep link URI, R8 mapping và native symbols đúng build. Symbolicate crash trước khi suy root cause. So debug/release manifest, minification, navigation graph/deep link config, dependency versions và task stack. Test signed release-like artifact trên physical device; không kết luận từ debug pass.

### 18.14. Rubric tự chấm

| Tiêu chí | Đạt khi |
| --- | --- |
| State ownership | Phân biệt remember, ViewModel, SavedStateHandle, NavController, Room/DataStore |
| Navigation | Route tối thiểu, Back/Up/deep link đúng |
| Persistence | Room là source of truth, migration an toàn |
| UI | Stateless screen, one-way data flow, accessibility |
| Lifecycle | Rotation/process death được xử lý theo đúng durability |
| Testing | Unit, repository, UI, navigation và device evidence |
| Release | Exact artifact, symbols/mappings và release regression |

Không đạt nếu truyền object làm route source of truth, lưu task list trong remember, điều hướng từ composable body hoặc đánh PASS khi chưa có actual evidence.

## 19. Runbooks xử lý lỗi thường gặp

### 19.1. Runbook A — Back quay sai màn hình

~~~text
1. Record current route and complete back stack.
2. Identify entry point: list tap, notification, deep link or external intent.
3. Check navigate/popUpTo/launchSingleTop/restoreState options.
4. Confirm whether a parent destination exists in the stack.
5. Verify app bar Up separately from system Back.
6. Reproduce cold-start and warm-start paths.
7. Add navigation regression tests for each entry point.
~~~

Không thêm navigate("tasks") vào mọi Back handler; điều đó có thể tạo duplicate list destinations và phá history hợp lệ.

### 19.2. Runbook B — Filter/query bị reset

Kiểm ViewModel scope và NavBackStackEntry owner; xác định list destination có bị tạo mới hay không. Kiểm SavedStateHandle key, ViewModel factory/Hilt scope và top-level save/restore. Xác minh query/filter có bị reset trong init hoặc mỗi lần recomposition. Thêm test mở detail/Back và tab switching.

### 19.3. Runbook C — Scroll position về đầu

Kiểm rememberLazyListState có nằm trong list destination còn sống không, stable item keys, conditional composition và Navigation restoreState. Nếu list bị tạo mới do route/graph, sửa back stack/scope. Nếu dataset/filter đổi, xác định item anchor semantics; index cũ có thể không còn hợp lệ.

### 19.4. Runbook D — Duplicate navigation destination

Kiểm navigate có được gọi trong composable body/LaunchedEffect key không ổn định hay không. Ghi user event và current route; dùng launchSingleTop/popUpTo đúng mục đích. One-shot event cần consume. Không dùng debounce click làm giải pháp duy nhất nếu logic event có thể phát lặp.

### 19.5. Runbook E — Deep link crash

Kiểm URI pattern, route argument type, URL encoding, null/malformed ID, cold/warm start và parent stack. Kiểm record tồn tại trước khi render detail. Không force unwrap argument hoặc record. Tạo not-found/invalid destination state và test URI với ký tự đặc biệt.

### 19.6. Runbook F — Save báo thành công nhưng mất dữ liệu

Kiểm DAO commit/result, repository mapping, database path, transaction và exception handling. Xác minh Room row sau operation và sau process restart. Không chỉ kiểm UI list đã append item. Kiểm code không tạo ID mới ở mỗi retry và Save success chỉ phát sau commit.

### 19.7. Runbook G — Editor draft mất

Phân biệt configuration change, process death, navigation pop và user Cancel. Xác định draft nằm trong ViewModel, SavedStateHandle hay durable draft table. Kiểm keys/restore ordering và taskId association. Nếu yêu cầu phục hồi qua force stop/restart, dùng durable storage; SavedStateHandle không bảo đảm điều đó.

### 19.8. Runbook H — Record biến mất sau migration

Giữ database fixture/log; kiểm old/new schema, migration path, default values và transaction. Reproduce từ version cũ; kiểm exported schemas và MigrationTestHelper. Không xóa database hoặc dùng destructive migration để làm test pass.

### 19.9. Runbook I — Compose UI không cập nhật

Kiểm UI đang collect StateFlow/Flow lifecycle-aware; ViewModel có phát state mới; repository Flow có query đúng; model có immutable equality semantics. Tránh mutate list/object in place. Kiểm collector scope và state hoisting.

### 19.10. Runbook J — Keyboard che Save

Kiểm window soft input/insets, scroll container, focus target, IME action và edge-to-edge. Test portrait/landscape, font scale, external keyboard và numeric keyboard. Không thêm fixed dp spacer; dùng WindowInsets/Compose layout APIs và scroll-to-focused-field.

### 19.11. Runbook K — TalkBack không hiểu action

Kiểm semantics tree, role, label, state, contentDescription và merged/unmerged semantics. Đảm bảo row navigation, checkbox và menu là actions phân biệt. Test focus order và announcement trên device; không dựa screenshot.

### 19.12. Runbook L — List lag với dataset lớn

Profile query/database, Compose frame timing, allocations và recomposition. Chuyển filtering/sorting xuống DAO, index/FTS/Paging, stable keys và debounce. Kiểm không thực hiện disk I/O trên main thread. Đo trước/sau bằng dataset tái lập.

### 19.13. Runbook M — Release-only crash

Ghi versionCode/build ID, OS/API, device, exact route/intent và dependency versions. Kiểm R8 mapping/native symbols, manifest merge, deep link config, DI registration và minification. Symbolicate đúng artifact; test signed release trên physical device.

### 19.14. Runbook N — Activity recreation tạo state duplicate

Kiểm side effects trong composable body, init block của ViewModel và event collection. Không insert/navigation chỉ vì composable xuất hiện. Dùng explicit user action và idempotent repository operation. Test rotation khi save pending và process restore.

### 19.15. Runbook O — Database/DI initialization lỗi

Kiểm Application annotation/manifest, Hilt modules, scope, database singleton, DAO bindings và migration. Đảm bảo không tạo database nhiều lần hoặc inject Activity context vào singleton. Xem startup stack và test Application graph.

### 19.16. Runbook P — Đóng defect

~~~text
Defect ID / owner:
Affected route / feature:
App build / Android version / device:
Observed behavior / expected behavior:
State owner and last known good boundary:
Root cause and evidence:
Fix / fallback:
Regression test IDs and actual results:
Release artifact / mapping files:
Known limitations / follow-up:
~~~

Đóng defect khi root cause có evidence, regression test có actual result và release artifact đã được xác minh. Nếu chưa tái hiện được, ghi Unknown/Not reproduced thay vì tự kết luận đã sửa.

## 20. Checklist nghiệm thu TaskFlow

### 20.1. Product và UX

- [ ] User journeys A–H trong phạm vi v1 hoạt động.
- [ ] Empty, no-results, loading, error và not-found được phân biệt.
- [ ] Create/edit/delete/complete có semantics rõ.
- [ ] Dirty editor có discard guard.
- [ ] Date-only semantics và localization chính xác.
- [ ] Không có feature ngoài phạm vi được mô tả như đã tích hợp.

### 20.2. Architecture và state

- [ ] UI không truy cập DAO trực tiếp.
- [ ] ViewModel không giữ Activity/View/NavController.
- [ ] Repository là boundary cho data source.
- [ ] Task records có source of truth trong Room.
- [ ] Theme preference có source of truth trong DataStore.
- [ ] Query/filter thuộc screen state và có restoration policy.
- [ ] Scroll state dùng saveable state và stable keys.
- [ ] Draft không ghi đè persisted entity trước Save.
- [ ] One-shot events không phát lặp sau recreation.

### 20.3. Navigation

- [ ] Mỗi destination có route/argument contract.
- [ ] Route truyền ID, không truyền object/domain payload lớn.
- [ ] Back và Up được kiểm riêng.
- [ ] Back từ detail giữ filter/query/scroll.
- [ ] Top-level tab giữ state theo Navigation pattern.
- [ ] Dirty editor Back hỏi discard.
- [ ] Deep link cold/warm start có parent/fallback hợp lý.
- [ ] Invalid/deleted ID hiển thị not-found.
- [ ] Không navigate trực tiếp trong composable body.
- [ ] Predictive Back được kiểm trên supported OS/library versions.

### 20.4. Persistence và lifecycle

- [ ] Room commit trước khi báo Save success.
- [ ] Database singleton/application scoped.
- [ ] Migration có version và tests.
- [ ] Process death không làm mất committed Task.
- [ ] Configuration change giữ screen state cần thiết.
- [ ] Force stop/restart không dựa vào ViewModel memory.
- [ ] Background work (nếu thêm) dùng scheduler phù hợp và durable state.

### 20.5. UI và accessibility

- [ ] Material 3 theme tokens được dùng nhất quán.
- [ ] Touch targets đủ lớn.
- [ ] Icon-only controls có labels.
- [ ] TalkBack đọc title/status/actions đúng.
- [ ] Font scale lớn không clip/overlap.
- [ ] Keyboard/insets không che form action.
- [ ] Light/dark, RTL và localization được kiểm.
- [ ] Tablet/foldable/resize có behavior rõ.

### 20.6. Quality và release

- [ ] Domain/repository/ViewModel unit tests pass.
- [ ] Compose UI/navigation tests pass.
- [ ] Room migration tests pass.
- [ ] Device tests cho Back/lifecycle/keyboard/TalkBack có evidence.
- [ ] Release-like build được cài và chạy.
- [ ] Mapping/symbol artifacts được giữ nếu minify/native code dùng.
- [ ] Crash/error paths có safe fallback.
- [ ] Dependency versions và build config được ghi.

### 20.7. Mẫu nghiệm thu cuối

~~~text
Project build ID:
Git commit:
Android Studio / AGP / Kotlin / Compose versions:
Navigation / Lifecycle / Room / Hilt versions:
Device and Android API matrix:
Test IDs executed:
PASS / FAIL / NOT RUN / N/A:
Accessibility evidence:
Migration evidence:
Release artifact and signing status:
Known limitations:
Reviewer / date:
~~~

## 21. Tài liệu tham khảo và kết luận

### 21.1. Android app architecture và lifecycle

- [Guide to app architecture](https://developer.android.com/topic/architecture): UI, data layer, state holders và unidirectional data flow.
- [ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel): screen state và lifecycle.
- [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): rememberSaveable, SavedStateHandle và state restoration.
- [Lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/lifecycle): lifecycle handling và collection.

### 21.2. Jetpack Compose

- [Compose state](https://developer.android.com/develop/ui/compose/state): state hoisting, remember và rememberSaveable.
- [State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): state model và UI updates.
- [Compose navigation](https://developer.android.com/develop/ui/compose/navigation): NavHost, routes, arguments và deep links.
- [Material 3 in Compose](https://developer.android.com/develop/ui/compose/designsystems/material3): Material components/theme.
- [Compose accessibility](https://developer.android.com/develop/ui/compose/accessibility): semantics và assistive technologies.

### 21.3. Persistence và preferences

- [Room](https://developer.android.com/training/data-storage/room): entities, DAO, database và Flow.
- [Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): schema evolution và migration.
- [DataStore](https://developer.android.com/topic/libraries/architecture/datastore): preferences/proto persistence.

### 21.4. Navigation và Back

- [Navigation](https://developer.android.com/guide/navigation): back stack, deep links và navigation principles.
- [Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): Compose navigation integration.
- [Predictive Back](https://developer.android.com/guide/navigation/custom-back/predictive-back-gesture): system Back gesture integration.
- [Window insets and edge-to-edge](https://developer.android.com/develop/ui/views/layout/edge-to-edge): system bars and content insets.

### 21.5. Testing

- [Testing in Android](https://developer.android.com/training/testing): unit, integration và instrumented tests.
- [Testing Compose layouts](https://developer.android.com/develop/ui/compose/testing): semantics-based UI tests.
- [Room testing](https://developer.android.com/training/data-storage/room/testing-db): database and DAO tests.
- [Test navigation](https://developer.android.com/guide/navigation/testing): navigation graph testing.

Các tài liệu AndroidX có thể cập nhật theo library versions; đối chiếu release notes và API availability với min/target SDK của project. Code snippets trong bài là mẫu kiến trúc/đoạn minh họa, không phải một repository hoàn chỉnh đã được build.

### 21.6. Decision tree chọn owner cho state

~~~mermaid
flowchart TD
    A["Cần giữ state nào?"] --> B{"Chỉ phục vụ control tạm thời?"}
    B -->|Yes| C["remember"]
    B -->|No| D{"Cần qua recreation nhỏ?"}
    D -->|Yes| E["rememberSaveable / SavedStateHandle"]
    D -->|No| F{"Là screen state?"}
    F -->|Yes| G["ViewModel + StateFlow"]
    F -->|No| H{"Là navigation location/back stack?"}
    H -->|Yes| I["NavController"]
    H -->|No| J{"Cần tồn tại qua process death?"}
    J -->|Yes| K["Room / DataStore / durable storage"]
    J -->|No| G
~~~

Chọn owner theo lifetime và semantics, không theo nơi code dễ viết nhất. Một field có thể được phản ánh ở UI state nhưng source of truth vẫn là database; UI state là projection, không phải bản sao có quyền ghi độc lập.

### 21.7. Những ngộ nhận thường gặp

~~~text
"ViewModel survives process death."                   -> FALSE
"rememberSaveable is a database."                     -> FALSE
"Navigation arguments should carry the whole object."-> FALSE
"A route ID proves authorization."                    -> FALSE
"Back and Up always have identical behavior."         -> FALSE
"A successful recomposition means data was saved."   -> FALSE
"Disabling Save prevents every duplicate write."      -> FALSE
"A screenshot proves state restoration."              -> FALSE
"Room migration can be destructive by default."      -> FALSE
"Debug build success proves release behavior."       -> FALSE
~~~

Các ngộ nhận này dẫn tới mất draft, stale detail, duplicate destinations, data loss và lỗi chỉ xuất hiện ở release. Hãy xác định state owner, route contract, persistence boundary và lifecycle trước khi thêm callback hoặc singleton.

### 21.8. Lộ trình triển khai dự án

1. Chốt user journeys, screen map và acceptance criteria.
2. Thiết kế domain model, Room schema và repository contract.
3. Xây ViewModel/UI state và stateless Compose screens.
4. Tạo Navigation graph, route arguments, Back/Up và tab save/restore.
5. Hoàn thiện editor draft, validation, delete confirmation và error states.
6. Thêm DataStore theme, accessibility và adaptive layout.
7. Viết unit/repository/UI/navigation/migration tests.
8. Kiểm lifecycle, process death, deep links, release build và device behavior.
9. Ghi known limitations, test evidence và build metadata.

### 21.9. Giới hạn của bài học

- Các đoạn Kotlin/Compose/Room/Hilt là ví dụ tham chiếu; **chưa được compile hoặc chạy** trong một project cụ thể.
- Các ca **T01–T60** là kế hoạch kiểm thử, chưa phải kết quả thực thi.
- TaskFlow v1 là ứng dụng local; cloud sync, account authorization, reminders và billing nằm ngoài phạm vi.
- Dependency versions và Navigation APIs cần được chọn theo AndroidX/AGP/Kotlin versions thực tế.
- STEP 4 hoàn tất khi Markdown được ghi/readback và YAML status cập nhật; STEP 6 academic/content QA là bước độc lập chưa thực hiện.

### 21.10. Kết luận

**Xây dựng ứng dụng Android native với giao diện và điều hướng có trạng thái** là bài thực hành kết hợp UI, state ownership, navigation, persistence và lifecycle. Compose giúp mô tả UI theo state; ViewModel giữ screen state; Navigation quản lý destination/back stack; SavedStateHandle hỗ trợ phục hồi dữ liệu nhỏ; Room và DataStore giữ dữ liệu bền. Mỗi thành phần giải quyết một lifetime khác nhau. Khi ranh giới rõ, app có thể giữ query/filter/scroll khi quay lại, phục hồi draft khi cấu hình thay đổi và giữ Task đã lưu sau process death.

Navigation không chỉ là chuyển màn hình. Route cần mang dữ liệu tối thiểu, Back và Up phải theo đúng entry path, deep link phải có parent/fallback hợp lý, và detail phải đọc source of truth thay vì render object snapshot cũ. Một screen stateless với callbacks rõ ràng giúp test dễ; một repository contract giúp thay data source; migration và release tests bảo vệ dữ liệu người dùng qua các phiên bản.

Ma trận **T01–T60**, FieldNotes **A–M**, runbooks và checklist biến các tình huống thường gặp thành yêu cầu có thể kiểm chứng. Mục tiêu cuối cùng là một ứng dụng native dễ hiểu, phản hồi tốt, giữ dữ liệu đáng tin cậy, hỗ trợ Back/accessibility đúng chuẩn Android và có thể mở rộng mà không làm state/navigation trở thành một mạng lưới khó kiểm soát.
