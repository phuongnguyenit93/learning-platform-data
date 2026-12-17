# Lưu bản nháp bền vững để không phụ thuộc bộ nhớ tiến trình

Khi người dùng đang soạn ghi chú, điền biểu mẫu hoặc viết một nội dung dài trong ứng dụng Android, họ có thể chuyển sang ứng dụng khác, xoay màn hình, nhận cuộc gọi, hoặc để hệ điều hành thu hồi tiến trình vì thiếu bộ nhớ. Nếu bản nháp chỉ nằm trong biến của composable hay `ViewModel`, phần chưa được ghi xuống bộ nhớ bền vững có thể mất khi tiến trình bị hủy.

Trong chương **Vòng đời và phục hồi** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**, bài này hướng dẫn tổ chức dữ liệu bản nháp thành một phần của **tầng dữ liệu**, lưu cục bộ bằng **Room**, rồi khôi phục vào màn hình **Jetpack Compose** thông qua **ViewModel** và `StateFlow`. Cách thiết kế vẫn dùng được khi ứng dụng phát triển thêm tính năng ngoại tuyến, đồng bộ nền bằng WorkManager và phát hành qua Google Play.

Mục tiêu không chỉ là làm cho chữ còn hiển thị sau khi xoay màn hình. Mục tiêu là **một bản nháp đã được ghi thành công vẫn có thể đọc lại sau khi tiến trình ứng dụng đã biến mất**.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt trạng thái hiển thị trong Compose, trạng thái được giữ bởi `ViewModel`, trạng thái lưu trong `SavedStateHandle` và dữ liệu bền vững.
2. Giải thích vì sao chỉ dựa vào `rememberSaveable`, callback `onStop()` hoặc `ViewModel` không bảo đảm giữ bản nháp khi tiến trình bị hủy.
3. Xây dựng mẫu lưu và tải bản nháp bằng Room với khóa định danh ổn định.
4. Kết nối dữ liệu Room với màn hình Compose; có nút **Lưu ngay**, tự lưu khi người dùng tạm dừng nhập và trạng thái báo lưu thành công/thất bại.
5. Kiểm tra kết quả khi xoay màn hình, rời ứng dụng, hệ thống hủy tiến trình và mở ứng dụng trở lại.
6. Biết thời điểm cần dùng Room, DataStore, tệp riêng hoặc đồng bộ máy chủ, cũng như giới hạn của các cách lưu này.

**Điều kiện:** Android Studio, dự án Kotlin/Compose hoạt động, kiến thức cơ bản về coroutine, ViewModel và Room. Ví dụ bên dưới dùng một bản nháp nội dung văn bản. Bạn có thể mở rộng thành biểu mẫu nhiều trường, ghi chú nhiều trang hoặc bản nháp tin nhắn.

## 2. Vì sao mất bản nháp là một vấn đề vòng đời?

Hãy xét người dùng soạn nội dung sau:

> “Gửi báo cáo vào sáng mai, kiểm tra lại phần thống kê...”

Các tình huống có thể xảy ra:

| Tình huống | Điều gì có thể xảy ra với bộ nhớ? | Nếu chỉ dùng bộ nhớ tiến trình |
| --- | --- | --- |
| Composable được recomposition | Composable được gọi lại để cập nhật giao diện. | `remember` có thể giữ trạng thái qua recomposition khi composition vẫn tồn tại. |
| Xoay màn hình, Activity được tạo lại | Activity cũ có thể bị hủy rồi tạo mới. | `ViewModel` theo Activity thường được giữ qua thay đổi cấu hình; biến cục bộ trong Activity có thể mất. |
| Người dùng mở ứng dụng khác | Ứng dụng đi vào nền; sau đó Android có thể hủy tiến trình. | Dữ liệu chỉ trong RAM có thể mất. |
| Tiến trình bị hệ thống thu hồi khi ở nền | ViewModel và heap cũ không còn. | Không thể khôi phục từ biến Kotlin cũ. |
| Người dùng vuốt bỏ tác vụ hoặc dừng ứng dụng | Hành vi tùy phiên bản Android và thao tác; tiến trình có thể kết thúc. | Không nên kỳ vọng callback cuối đời luôn chạy để kịp lưu. |
| Ứng dụng gặp crash | Tiến trình có thể dừng bất ngờ. | Dữ liệu chưa ghi xuống đĩa có thể mất. |
| Khởi động lại thiết bị | RAM không tồn tại qua lần khởi động lại. | Chỉ dữ liệu đã lưu bền vững mới có cơ hội được khôi phục. |

Android có nhiều công cụ giữ trạng thái, nhưng chúng phục vụ những mức độ bền vững khác nhau:

| Cơ chế | Phù hợp cho | Không nên kỳ vọng |
| --- | --- | --- |
| `remember` | Trạng thái UI tạm thời khi composition còn sống. | Tồn tại sau khi Activity/composition bị hủy. |
| `rememberSaveable` | Trạng thái UI nhỏ, có thể lưu/khôi phục qua cơ chế saved instance state. | Lưu bản nháp dài, dữ liệu quan trọng hoặc tồn tại vĩnh viễn sau mọi kiểu dừng ứng dụng. |
| `ViewModel` | Trạng thái và logic màn hình, giữ qua thay đổi cấu hình khi scope phù hợp. | Sống tiếp sau khi tiến trình Android bị hủy. |
| `SavedStateHandle` | Trạng thái nhỏ, cần thiết để dựng lại màn hình sau quá trình khôi phục được hệ thống hỗ trợ; ví dụ `draftId`. | Là cơ sở dữ liệu bền vững cho nội dung dài hoặc bảo đảm giữ mọi ký tự ngay khi bị kill/crash. |
| **Room/SQLite** | Bản nháp nhiều trường, nhiều bản ghi, truy vấn, cập nhật giao dịch và migration. | Tự đồng bộ lên máy chủ hoặc bảo tồn dữ liệu qua gỡ app/xóa dữ liệu. |
| **DataStore** | Một số giá trị nhỏ, cấu hình hoặc dữ liệu dạng key-value/typed object. | Thay thế thuận tiện cho quan hệ nhiều bản nháp và truy vấn phức tạp. |
| **Tệp trong app storage** | Nội dung hoặc tệp lớn cần quản lý theo file. | Có sẵn transaction/truy vấn như cơ sở dữ liệu. |
| **Máy chủ** | Đồng bộ tài khoản, sử dụng đa thiết bị và lưu ngoài thiết bị. | Luôn truy cập được khi ngoại tuyến nếu không có bản sao cục bộ. |

**Nguyên tắc:** Trạng thái UI có thể mất và được dựng lại. Bản nháp đã lưu phải được đặt vào một nơi **không phụ thuộc sự sống của Activity, ViewModel hoặc tiến trình**.

### 2.1. “Process death” khác “configuration change”

Khi xoay màn hình, Android có thể tái tạo Activity nhưng vẫn giữ tiến trình và ViewModel. Nếu bạn chỉ kiểm tra bằng cách xoay, chưa thể kết luận bản nháp bền vững.

Khi tiến trình bị hủy, toàn bộ instance `ViewModel` và biến trong heap biến mất. Lần khởi chạy tiếp theo sẽ tạo ViewModel mới. ViewModel mới cần có **khóa của bản nháp** để tải dữ liệu từ Room.

Ngay cả `SavedStateHandle` cũng có giới hạn: việc trạng thái được hệ thống lưu và khôi phục tùy thuộc thời điểm, đường đi vòng đời và cơ chế saved state. Không sử dụng nó như nguồn dữ liệu chính cho nội dung bản nháp quan trọng.

## 3. Xác định “đã lưu” và “được phục hồi” như thế nào?

Trước khi viết code, cần thống nhất hành vi mong đợi:

- Khi người dùng nhập chữ, UI cập nhật ngay, không đợi cơ sở dữ liệu.
- Khi hoàn tất một lần ghi Room, ứng dụng mới có thể hiển thị trạng thái **đã lưu trên thiết bị** tương ứng với phiên bản nội dung vừa ghi.
- Khi mở lại màn hình, ViewModel đọc theo **`draftId` ổn định** và điền nội dung vào UI.
- Nếu ghi thất bại, màn hình báo lỗi và cho phép thử lại; không tự nhận đã lưu.
- Nếu người dùng tiếp tục nhập trong lúc một lần ghi đang chạy, trạng thái vẫn phải nhận biết **có thay đổi mới chưa được lưu**.
- Khi không có mạng, bản nháp vẫn được lưu cục bộ; việc đồng bộ máy chủ là quy trình riêng.

Một đặc điểm phải nói rõ: **lưu bất đồng bộ không thể bảo đảm không mất ký tự vừa gõ nếu tiến trình chết trước khi giao dịch ghi hoàn tất**. Tự lưu theo khoảng dừng gõ còn tạo thêm một cửa sổ thời gian trước khi bắt đầu ghi. Ta có thể giảm rủi ro bằng tần suất phù hợp, nút lưu rõ ràng và hiển thị trạng thái chính xác; không thể biến sự kiện `onStop` thành một lời bảo đảm tuyệt đối.

Ví dụ:

1. Người dùng gõ “Nội dung A”.
2. Room ghi thành công “Nội dung A”, UI hiển thị “Đã lưu”.
3. Người dùng gõ thêm “ B” nhưng ứng dụng bị kill ngay trước khi ghi mới hoàn tất.
4. Sau khi mở lại, ứng dụng có thể chỉ phục hồi “Nội dung A”.

Đó là giới hạn được thiết kế và công bố. Với dữ liệu có giá trị cao, cần rút ngắn cửa sổ chưa lưu và cân nhắc chính sách ghi chặt chẽ hơn.

## 4. Thiết kế luồng dữ liệu cho bản nháp

Mẫu tổ chức đơn giản:

```mermaid
flowchart TD
    A["Người dùng nhập trong Compose"] --> B["ViewModel: DraftUiState"]
    B --> C["Tự lưu / Lưu ngay"]
    C --> D["Room DAO: upsert"]
    D --> E[("SQLite trong bộ nhớ ứng dụng")]
    E --> F["DAO đọc theo draftId khi tạo màn hình mới"]
    F --> B
    B --> G["Compose hiển thị nội dung đã khôi phục"]
    E -. "Tùy chọn sau này" .-> H["WorkManager đồng bộ khi có mạng"]
    H -.-> I["API máy chủ"]
```

Có ba loại dữ liệu cần phân biệt:

| Loại | Ví dụ | Chủ sở hữu |
| --- | --- | --- |
| **Dữ liệu bền vững** | `draftId`, nội dung, thời điểm lưu. | Repository/Room. |
| **Trạng thái UI** | Nội dung đang hiển thị, đang tải, đang lưu, lỗi, thay đổi chưa ghi. | ViewModel. |
| **Thông tin điều hướng nhỏ** | `draftId` hiện tại. | Navigation arguments, hoặc `SavedStateHandle` khi thích hợp. |

Khi tiến trình chết, UI state biến mất nhưng dữ liệu Room đã commit vẫn nằm trong storage riêng của ứng dụng. Khi ViewModel mới được tạo, nó đọc lại dữ liệu bằng cùng `draftId`.

### 4.1. Vì sao `draftId` phải ổn định?

Giả sử mỗi lần vào màn hình bạn chạy `UUID.randomUUID()` để tạo id mới. Khi khởi động lại sau process death, id mới khác id của bản nháp cũ; câu truy vấn sẽ không tìm thấy nội dung đã lưu.

Vì thế:

- Với bản nháp đã tồn tại, dùng id được lưu và truyền qua route/navigation.
- Với bản nháp mới, tạo id **một lần** và giữ lại qua vòng đời cần thiết, ví dụ lưu vào danh sách bản nháp hoặc trạng thái điều hướng đã được khôi phục.
- Trong bài thực hành chỉ có một bản nháp, ta dùng id cố định `"demo-draft"` để tập trung vào cơ chế phục hồi.

Đối với ứng dụng thật có nhiều người dùng hoặc nhiều tài khoản, id và phạm vi dữ liệu cần đủ để tránh mở nhầm bản nháp của người khác. Một mã tĩnh cho mọi người chỉ phù hợp cho demo độc lập.

## 5. Cấu hình Room và thư viện cần thiết

Dự án cần một bản Room hỗ trợ processor KSP nếu bạn dùng KSP. Ví dụ **phần thêm vào** `app/build.gradle.kts` khi dự án đã có Android/Kotlin/Compose:

```kotlin
plugins {
    // Giữ nguyên các plugin Android/Kotlin/Compose hiện có.
    id("com.google.devtools.ksp")
}

dependencies {
    implementation("androidx.room:room-runtime:<ROOM_VERSION>")
    ksp("androidx.room:room-compiler:<ROOM_VERSION>")

    // Để Compose quan sát Flow theo vòng đời:
    implementation("androidx.lifecycle:lifecycle-runtime-compose:<LIFECYCLE_VERSION>")
    // Nếu chưa có dependency ViewModel Compose:
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:<LIFECYCLE_VERSION>")
}
```

Đây là đoạn minh họa. `<ROOM_VERSION>` và `<LIFECYCLE_VERSION>` là chỗ giữ chỗ, **không** phải chuỗi phiên bản hợp lệ. Cần chọn các phiên bản tương thích với Kotlin, KSP, AGP và Gradle của dự án. Phiên bản plugin KSP phải được khai báo hoặc quản lý theo cách dự án sử dụng (ví dụ Version Catalog hoặc root plugin declaration).

Nếu dự án sử dụng Version Catalog, hãy bổ sung alias thư viện/plugin tương ứng thay vì khai báo phiên bản chồng chéo. Nếu Room Gradle plugin được dùng để xuất schema, có thể cấu hình `room { schemaDirectory(...) }` theo tài liệu phiên bản Room đã chọn.

Trong các ví dụ Kotlin bên dưới, giả sử import, cấu hình plugin và các dependency này đã được thêm đầy đủ. `Flow` và coroutine là các API từ `kotlinx.coroutines`, thường đã có sẵn trong dự án Compose/ViewModel nhưng bạn cần kiểm tra dependency thực tế.

## 6. Tạo nguồn dữ liệu bền vững với Room

Ví dụ lưu một bản nháp dạng văn bản. Tạo các lớp trong module sở hữu database, có thể là `:app` hoặc một module `:core:database`.

### 6.1. Entity

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "drafts")
data class DraftEntity(
    @PrimaryKey val draftId: String,
    val body: String,
    val savedAtMillis: Long
)
```

Khóa chính `draftId` quyết định bản nháp được cập nhật. `body` là nội dung. `savedAtMillis` là mốc thời gian phục vụ UI/ghi nhật ký cục bộ; nó **không tự động giải quyết xung đột** giữa nhiều thiết bị.

Với biểu mẫu nhiều trường, có thể thêm `title`, `description`, `category` hoặc các cột trạng thái khác. Những thay đổi schema về sau cần migration Room khi tăng version database.

### 6.2. DAO

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert

@Dao
interface DraftDao {
    @Query("SELECT * FROM drafts WHERE draftId = :id LIMIT 1")
    suspend fun find(id: String): DraftEntity?

    @Upsert
    suspend fun upsert(draft: DraftEntity)

    @Query("DELETE FROM drafts WHERE draftId = :id")
    suspend fun delete(id: String)
}
```

`find` trả về bản nháp đã lưu hoặc `null` nếu chưa có. `upsert` tạo mới nếu chưa tồn tại và cập nhật nếu đã có cùng khóa chính. `delete` phục vụ hành động xóa bản nháp có chủ đích.

Room thực thi câu lệnh tương ứng theo cơ chế bất đồng bộ với `suspend`, và thao tác ghi của Room sử dụng giao dịch thích hợp. Không viết câu lệnh SQL trực tiếp trong composable.

**Không cần dùng `REPLACE` để thay thế tất cả bản ghi** cho tình huống này; `@Upsert` diễn đạt rõ ý định tạo hoặc cập nhật. API và hành vi cụ thể phụ thuộc phiên bản Room được chọn.

### 6.3. Database

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [DraftEntity::class],
    version = 1,
    exportSchema = true
)
abstract class DraftDatabase : RoomDatabase() {
    abstract fun draftDao(): DraftDao
}
```

Bản ghi Room nằm trong cơ sở dữ liệu của ứng dụng, **không gắn với instance ViewModel**. Sau khi ứng dụng mở lại, Room kết nối đến file database và lấy lại dữ liệu.

### 6.4. Tạo database theo vòng đời ứng dụng

Có thể dùng một `Application` đơn giản cho bài thực hành:

```kotlin
import android.app.Application
import androidx.room.Room

class DemoApplication : Application() {
    val database: DraftDatabase by lazy {
        Room.databaseBuilder(
            applicationContext,
            DraftDatabase::class.java,
            "demo-drafts.db"
        ).build()
    }
}
```

Với dự án mẫu, khai báo `DemoApplication` trong `AndroidManifest.xml` bằng thuộc tính `android:name` của thẻ `application`:

```xml
<application
    android:name=".DemoApplication"
    ... >
    <!-- Các Activity khác giữ nguyên -->
</application>
```

Phần `...` là ký hiệu lược bỏ thuộc tính sẵn có; không sao chép nguyên văn vào manifest. Nếu dự án đang có lớp `Application` riêng, hãy tích hợp provider database vào lớp hiện có thay vì tạo thêm một `Application` cạnh tranh.

Trong ứng dụng lớn, bạn có thể cung cấp `DraftDatabase` và `DraftDao` qua dependency injection. Mục tiêu ở đây là có **một nơi sở hữu database** cho toàn ứng dụng, không tạo connection/database mới mỗi lần composable được gọi lại.

## 7. ViewModel: đọc dữ liệu sau khi tạo lại tiến trình

Đây là phần kết nối giữa dữ liệu bền vững và UI. Mẫu ViewModel dưới đây:

- Đọc Room một lần lúc ViewModel mới được tạo.
- Không cho sửa nội dung trước khi hoàn tất tải, tránh ghi đè bản nháp cũ bằng chuỗi rỗng.
- Giữ nội dung đang gõ trong `StateFlow` để Compose hiển thị ngay.
- Tự lưu sau khi người dùng ngừng nhập khoảng 800 mili giây; có nút **Lưu ngay**.
- Dùng `Mutex` để mỗi lần ghi được thực hiện có thứ tự trong phạm vi một ViewModel.
- Chỉ đánh dấu hết thay đổi chưa lưu nếu nội dung hiện hành bằng nội dung vừa ghi thành công.
- Giữ thông báo lỗi nếu ghi thất bại.

### 7.1. Mô hình trạng thái UI

```kotlin
data class DraftUiState(
    val body: String = "",
    val isLoading: Boolean = true,
    val loadFailed: Boolean = false,
    val isDirty: Boolean = false,
    val isSaving: Boolean = false,
    val lastSavedAt: Long? = null,
    val error: String? = null
)
```

Ý nghĩa:

- `isLoading`: chưa biết bản nháp hiện có là gì, nên chưa cho phép chỉnh sửa.
- `loadFailed`: không đọc được dữ liệu; cần thử tải lại trước khi chấp nhận sửa.
- `isDirty`: nội dung hiện tại có thay đổi chưa được ghi thành công.
- `isSaving`: đang thực hiện một lần ghi xuống Room.
- `lastSavedAt`: mốc ghi thành công gần nhất, chỉ phục vụ hiển thị.
- `error`: thông báo lỗi đã kiểm soát. Ứng dụng thực tế nên quản lý message phù hợp localization.

### 7.2. ViewModel có tự lưu và lưu ngay

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class DraftViewModel(
    private val dao: DraftDao,
    private val draftId: String
) : ViewModel() {

    private val _state = MutableStateFlow(DraftUiState())
    val state: StateFlow<DraftUiState> = _state.asStateFlow()

    private val saveMutex = Mutex()
    private var autoSaveJob: Job? = null

    init {
        loadDraft()
    }

    private fun loadDraft() {
        viewModelScope.launch {
            _state.value = DraftUiState(isLoading = true)
            try {
                val stored = dao.find(draftId)
                _state.value = DraftUiState(
                    body = stored?.body.orEmpty(),
                    isLoading = false,
                    lastSavedAt = stored?.savedAtMillis
                )
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _state.value = DraftUiState(
                    isLoading = false,
                    loadFailed = true,
                    error = "Không thể tải bản nháp."
                )
            }
        }
    }

    fun retryLoad() {
        if (_state.value.loadFailed) loadDraft()
    }

    fun onBodyChanged(text: String) {
        val current = _state.value
        if (current.isLoading || current.loadFailed) return
        if (text == current.body) return

        _state.update {
            it.copy(body = text, isDirty = true, error = null)
        }

        autoSaveJob?.cancel()
        autoSaveJob = viewModelScope.launch {
            delay(800L) // Chờ người dùng tạm dừng nhập.
            persistCurrentDraft()
        }
    }

    fun saveNow() {
        autoSaveJob?.cancel()
        viewModelScope.launch {
            persistCurrentDraft()
        }
    }

    private suspend fun persistCurrentDraft() {
        saveMutex.withLock {
            val snapshot = _state.value
            if (snapshot.isLoading || snapshot.loadFailed ||
                !snapshot.isDirty
            ) return@withLock

            _state.update { it.copy(isSaving = true, error = null) }

            try {
                val persisted = DraftEntity(
                    draftId = draftId,
                    body = snapshot.body,
                    savedAtMillis = System.currentTimeMillis()
                )

                dao.upsert(persisted)

                _state.update { latest ->
                    latest.copy(
                        isSaving = false,
                        isDirty = latest.body != snapshot.body,
                        lastSavedAt = persisted.savedAtMillis,
                        error = null
                    )
                }
            } catch (e: CancellationException) {
                _state.update { it.copy(isSaving = false) }
                throw e
            } catch (e: Exception) {
                _state.update {
                    it.copy(
                        isSaving = false,
                        isDirty = true,
                        error = "Lưu thất bại. Hãy thử lại."
                    )
                }
            }
        }
    }

    companion object {
        fun factory(
            dao: DraftDao,
            draftId: String
        ): ViewModelProvider.Factory =
            object : ViewModelProvider.Factory {
                @Suppress("UNCHECKED_CAST")
                override fun <T : ViewModel> create(
                    modelClass: Class<T>
                ): T {
                    require(
                        modelClass.isAssignableFrom(
                            DraftViewModel::class.java
                        )
                    )
                    return DraftViewModel(dao, draftId) as T
                }
            }
    }
}
```

**Lưu ý khi sử dụng:** Đây là mẫu hướng dẫn thực hành để minh họa luồng lưu/khôi phục, không phải cơ chế đảm bảo không mất ký tự trong mọi tình huống. Khi `viewModelScope` bị hủy, `autoSaveJob` có thể bị hủy trước khi ghi. `Mutex` giúp tuần tự hóa các lần ghi của **ViewModel hiện tại**, nhưng nó không giải quyết tranh chấp giữa **hai ViewModel/thiết bị khác nhau** cùng sửa một bản nháp.

Điểm đáng chú ý trong hàm `persistCurrentDraft` là chụp `snapshot.body` **khi đã giữ mutex**. Sau khi Room ghi thành công, so sánh lại với nội dung mới nhất. Nếu người dùng gõ thêm trong lúc ghi, `isDirty` vẫn là `true`; UI sẽ không thông báo sai rằng **toàn bộ nội dung hiện tại** đã được lưu.

**Giới hạn của debounce:** 800 mili giây là giá trị minh họa, không phải khuyến nghị bắt buộc. Giảm thời gian chờ giúp giảm khoảng mất dữ liệu chưa lưu nhưng tăng số lần ghi. Với ghi chú dài, biểu mẫu nhạy cảm hoặc yêu cầu phục hồi nghiêm ngặt, cần thiết kế chính sách lưu và kiểm thử riêng.

### 7.3. Khi nào nên dùng `SavedStateHandle`?

Ta đang truyền `draftId` qua constructor. Với navigation thực tế, `draftId` có thể lấy từ tham số route và `SavedStateHandle`. Bản thân **id nhỏ** là dữ liệu thích hợp để phục hồi qua saved state khi điều hướng; **nội dung dài** vẫn nên nạp từ Room.

Ví dụ ý tưởng:

```text
SavedStateHandle / route -> draftId
draftId -> DraftDao.find(draftId)
DraftEntity -> ViewModel UI state
UI state -> Compose
```

Cần bảo đảm tham số id được cung cấp từ route/nguồn đáng tin cậy và thực sự tồn tại sau khi màn hình được dựng lại. Không tạo id mới tùy ý mỗi lần Activity chạy `onCreate`.

## 8. Jetpack Compose: hiển thị và chỉnh sửa bản nháp

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun DraftEditorScreen(viewModel: DraftViewModel) {
    val ui by viewModel.state.collectAsStateWithLifecycle()

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text("Bản nháp trên thiết bị")

        if (ui.loadFailed) {
            Text(ui.error ?: "Không thể đọc bản nháp.")
            Button(onClick = viewModel::retryLoad) {
                Text("Thử tải lại")
            }
        } else {
            OutlinedTextField(
                value = ui.body,
                onValueChange = viewModel::onBodyChanged,
                label = { Text("Nội dung bản nháp") },
                enabled = !ui.isLoading,
                minLines = 5,
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f)
            )

            Button(
                onClick = viewModel::saveNow,
                enabled = !ui.isLoading && ui.isDirty
            ) {
                Text("Lưu ngay")
            }

            val saveStatus = when {
                ui.isLoading -> "Đang tải bản nháp..."
                ui.isSaving -> "Đang lưu trên thiết bị..."
                ui.isDirty -> "Có thay đổi chưa lưu"
                ui.lastSavedAt != null -> "Đã lưu trên thiết bị"
                else -> "Chưa có bản nháp được lưu"
            }
            Text(saveStatus)
            ui.error?.let { Text(it) }
        }
    }
}
```

Hàm `collectAsStateWithLifecycle()` thu thập `StateFlow` theo vòng đời của UI, giúp tránh thu thập khi màn hình ở trạng thái không hoạt động theo cơ chế lifecycle-aware. Nó **không tự ghi dữ liệu** xuống Room và cũng không làm cho dữ liệu trong `StateFlow` trở nên bền vững.

Vì nội dung đang gõ là một phần của trạng thái ViewModel, khi màn hình recomposition, Compose chỉ vẽ lại giá trị mới. Sau process death, ViewModel mới nạp giá trị đã lưu từ DAO; Compose không cần có logic đọc SQLite riêng.

### 8.1. Gắn ViewModel vào Activity

Với lớp `DemoApplication` đã khai báo, có thể hiển thị màn hình này trong Activity demo:

```kotlin
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme
import androidx.lifecycle.viewmodel.compose.viewModel

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val dao = (application as DemoApplication).database.draftDao()
        val draftId = "demo-draft"

        setContent {
            val model: DraftViewModel = viewModel(
                key = "editor:$draftId",
                factory = DraftViewModel.factory(dao, draftId)
            )
            MaterialTheme {
                DraftEditorScreen(model)
            }
        }
    }
}
```

**Điểm mấu chốt:** Sau khi tiến trình bị hủy rồi ứng dụng mở lại, `MainActivity`, ViewModel và Compose đều là instance mới. Tuy nhiên, `draftId` vẫn là `"demo-draft"`; ViewModel dùng DAO đọc lại bản ghi đã lưu. Đây là bằng chứng thiết kế **không phụ thuộc vào ViewModel cũ còn sống**.

Nếu app của bạn có nhiều bản nháp, truyền `draftId` theo màn hình và dùng `key` ViewModel tách biệt; không dùng `"demo-draft"` cho tất cả nội dung. Với Navigation Compose, lấy id từ back stack entry/route và tích hợp ViewModel theo scope màn hình.

## 9. Tự lưu, nút lưu và điểm rủi ro khi tiến trình bị hủy

Có ba cách kích hoạt lưu thường gặp:

| Chiến lược | Ưu điểm | Giới hạn |
| --- | --- | --- |
| **Lưu ngay khi nhấn nút** | Người dùng biết mốc họ chủ động lưu; dễ thông báo thành công/thất bại. | Dữ liệu gõ sau lần nhấn cuối có thể mất nếu người dùng quên lưu. |
| **Tự lưu sau khi ngừng gõ (debounce)** | Giảm số lần ghi so với mỗi phím, trải nghiệm thuận tiện. | Có một khoảng chờ; tiến trình chết trước khi ghi sẽ mất phần chưa lưu. |
| **Lưu theo từng thay đổi** | Thu hẹp cửa sổ nội dung chưa được ghi. | Tạo nhiều thao tác ghi, vẫn bất đồng bộ và không bảo đảm giao dịch cuối đã kịp commit trước crash/kill. |

Mẫu `DraftViewModel` ở mục 7 kết hợp tự lưu sau khi tạm dừng gõ với nút **Lưu ngay**. Nút lưu cho phép bỏ qua khoảng chờ, nhưng lời xác nhận “Đã lưu” phải được đưa ra **sau khi DAO trả về thành công**.

Nếu app bị kill ở thời điểm không thuận lợi, trạng thái có thể chỉ được phục hồi đến lần commit gần nhất. Điều đó không đồng nghĩa Room làm mất dữ liệu: dữ liệu **chưa được commit** chưa trở thành bản nháp bền vững.

### 9.1. Không phụ thuộc vào callback cuối vòng đời

Một thiết kế dễ mắc lỗi:

```kotlin
override fun onStop() {
    super.onStop()
    // Chỉ đến lúc này mới bắt đầu lưu toàn bộ bản nháp.
}
```

Cách này yếu vì:

- Android không cam kết mọi tình huống thoát/crash/kill đều gọi đúng callback để chờ công việc lưu hoàn thành.
- Một lệnh gọi DAO bất đồng bộ khởi chạy trong callback có thể chưa hoàn tất thì tiến trình biến mất.
- Dùng I/O đồng bộ nặng trên main thread ở `onStop` có thể khiến giao diện giật hoặc không phản hồi.
- Khi người dùng chuyển qua lại nhanh, thứ tự các thao tác lưu và cập nhật có thể không đơn giản.

Có thể dùng sự kiện rời màn hình làm **tín hiệu bổ sung** để flush thay đổi theo thiết kế phù hợp, nhưng vẫn cần tự lưu trong quá trình nhập và chấp nhận các giới hạn thời điểm. Với bản nháp quan trọng, ưu tiên làm rõ mô hình lưu/khôi phục trong tầng dữ liệu và kiểm thử điều kiện kill thực tế.

### 9.2. Độ bền dữ liệu và trạng thái hiển thị

Đừng dùng chuỗi “Đã lưu” chỉ vì:

- Giá trị mới đã được đưa vào `MutableStateFlow`;
- một coroutine ghi đã được khởi chạy;
- một timer debounce đã được đặt;
- một callback vòng đời đã chạy;
- composable hiện đang hiển thị giá trị mới.

Chỉ sau khi thao tác ghi trả về thành công mới cập nhật mốc ghi thành công. Nếu có thay đổi mới trong lúc ghi, phải tiếp tục đánh dấu **có thay đổi chưa lưu** cho đến khi nội dung mới nhất được lưu.

Trong ứng dụng sản xuất, có thể dùng **revision** tăng dần để đối chiếu mốc nội dung đã commit thay vì chỉ so sánh chuỗi, đặc biệt khi dữ liệu có nhiều trường hoặc nhiều tác vụ ghi.

## 10. Kiểm thử phục hồi: tách đúng các trường hợp

Thử nghiệm nên dùng một nội dung có thể phân biệt rõ phiên bản đã lưu và phiên bản chưa lưu. Ví dụ:

- Nội dung đã lưu: `"Bản nháp A - đã xác nhận lưu"`.
- Nội dung mới chưa lưu: `"Bản nháp A - đã xác nhận lưu - thêm B"`.

**Quy trình cơ bản:**

1. Mở app, nhập nội dung A và bấm **Lưu ngay**.
2. Đợi nhãn trạng thái xác nhận **Đã lưu trên thiết bị**.
3. Xoay màn hình và xác nhận A còn nguyên.
4. Nhấn Home đưa app vào nền, sau đó mở lại và xác nhận A còn nguyên.
5. Thực hiện thử nghiệm hủy **tiến trình nền** (mục 10.1), khởi chạy lại và xác nhận A được đọc từ Room.
6. Nhập thêm B nhưng chưa đợi tự lưu; tạo tình huống tiến trình kết thúc đột ngột. Quan sát dữ liệu khôi phục có thể dừng ở A, từ đó hiểu giới hạn cửa sổ chưa commit.
7. Tắt mạng, nhập C, đợi lưu thành công; mở lại và xác nhận dữ liệu cục bộ vẫn tồn tại.

### 10.1. Mô phỏng process death cẩn thận

Trong Android Emulator hoặc thiết bị kiểm thử, bạn có thể:

- Đưa ứng dụng vào nền bằng nút Home; tùy hệ điều hành có thể dùng Android Studio/ADB để kết thúc **tiến trình nền**, rồi khởi chạy lại.
- Kiểm tra tiến trình còn tồn tại không bằng `adb shell pidof <applicationId>` nếu thiết bị và quyền hỗ trợ.
- Thử lệnh `adb shell am kill <applicationId>` khi ứng dụng đang ở nền. Lệnh này yêu cầu hệ thống kill các tiến trình nền phù hợp; **không phải mọi lần gọi đều buộc tiến trình chết**. Hãy xác nhận PID đã thay đổi hoặc tiến trình đã không còn trước khi kết luận.
- Có thể dùng chế độ nhà phát triển **Don't keep activities** để phát hiện vấn đề tái tạo Activity, nhưng chế độ đó **không tương đương đầy đủ với việc tiến trình bị hủy**.

Ví dụ:

```bash
adb shell pidof com.example.draftdemo
adb shell am kill com.example.draftdemo
adb shell pidof com.example.draftdemo
```

Thay `com.example.draftdemo` bằng application id thực tế, không phải namespace hoặc package Kotlin được suy đoán. Chỉ chạy trong môi trường kiểm thử. Dùng `force-stop` để quan sát dữ liệu lưu trên đĩa cũng được, nhưng **force-stop là một điều kiện vận hành khác** và có thể ảnh hưởng việc chạy công việc nền; không đánh đồng với việc Android tự thu hồi tiến trình nền.

**Lưu ý:** Thao tác dừng app bằng nút **Stop** trong IDE có thể có ngữ nghĩa khác với việc thu hồi tiến trình theo vòng đời thông thường. Để kiểm chứng khả năng phục hồi, hãy xác minh điều kiện thử nghiệm thay vì dựa duy nhất vào một nút.

### 10.2. Ma trận kết quả cần ghi

| Ca kiểm thử | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| C1 | Nhập A, lưu thành công, xoay màn hình. | A vẫn hiển thị. |
| C2 | Nhập A, lưu thành công, mở app lại sau khi tiến trình nền bị kill. | ViewModel mới đọc A từ Room. |
| C3 | Nhập A, không lưu, kill ngay. | Có thể mất phần chưa commit; UI không được khẳng định đã lưu. |
| C4 | Tắt mạng, nhập A, lưu thành công, khởi chạy lại. | A vẫn tồn tại vì Room lưu cục bộ. |
| C5 | Ghi Room thất bại (theo tình huống test có kiểm soát). | UI hiển thị lỗi; không chuyển sai sang “Đã lưu”. |
| C6 | Gõ thêm khi một lần lưu đang chạy. | Thay đổi mới vẫn được đánh dấu chưa lưu đến lần ghi thành công tiếp theo. |
| C7 | Xóa dữ liệu ứng dụng trong Settings. | Bản nháp cục bộ không còn, trừ khi có nguồn khôi phục ngoài app. |
| C8 | Gỡ ứng dụng rồi cài lại. | Không mặc định còn bản nháp cục bộ; phụ thuộc chính sách backup/restore đã cấu hình. |

**Không nên coi C7 và C8 là lỗi của Room.** Dữ liệu trong storage riêng của ứng dụng có vòng đời gắn với dữ liệu cài đặt; việc sao lưu/khôi phục từ Android Backup hay dịch vụ khác phụ thuộc chính sách và tình huống. Nếu sản phẩm đòi hỏi sử dụng qua nhiều thiết bị hoặc sau khi gỡ app, cần lớp đồng bộ/backup độc lập.

## 11. Khi nào dùng DataStore hoặc tệp thay Room?

Room phù hợp khi:

- Có nhiều bản nháp, mỗi bản có id, nội dung, thời điểm sửa và trạng thái.
- Cần danh sách bản nháp, tìm kiếm, sắp xếp hoặc xóa theo id.
- Muốn cập nhật nhiều trường trong một giao dịch và phát triển schema/migration.
- Muốn kết hợp với repository để đồng bộ với máy chủ về sau.

**DataStore** phù hợp hơn khi dữ liệu đơn giản, ví dụ chỉ có một giá trị nhỏ như lựa chọn ngôn ngữ, thiết lập màn hình hoặc một chuỗi nháp rất nhỏ không cần truy vấn phức tạp. Cần chú ý DataStore không tự mang ngữ nghĩa “mỗi trường là một bản nháp” hay cung cấp truy vấn SQL.

**Lưu tệp** có thể phù hợp với nội dung dài, ảnh, file đính kèm hoặc dạng tài liệu lớn. Khi đó cần giải quyết vấn đề đặt tên, ghi an toàn (ví dụ file tạm rồi thay thế), xử lý lỗi I/O, quản lý dung lượng và dữ liệu liên quan.

Không nên nhồi nội dung lớn vào `SavedStateHandle` hoặc `rememberSaveable`. Các cơ chế này thường gắn với **Bundle/saved instance state**, không phải giải pháp lưu bền vững cho bản nháp dài hoặc nhiều bản ghi.

## 12. Mở rộng sang ứng dụng offline-first và WorkManager

Khi app có tài khoản và máy chủ, lưu bản nháp cục bộ chỉ là **bước đầu**. Một cách tổ chức dễ kiểm soát:

1. Người dùng chỉnh sửa; UI cập nhật ngay.
2. Repository ghi bản nháp vào Room, đánh dấu trạng thái chưa đồng bộ.
3. ViewModel đọc bản nháp từ nguồn dữ liệu cục bộ.
4. WorkManager có thể lên lịch công việc đồng bộ khi điều kiện mạng phù hợp; worker đọc dữ liệu cần đồng bộ từ Room.
5. Sau khi server xác nhận, repository cập nhật trạng thái đồng bộ; UI hiển thị trạng thái mới.
6. Nếu mạng mất hoặc worker thất bại tạm thời, dữ liệu địa phương còn nguyên và có thể thử lại theo chính sách.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Compose/ViewModel
    participant DB as Room
    participant W as WorkManager
    participant API as Máy chủ
    U->>UI: Chỉnh sửa nội dung
    UI->>DB: Ghi bản nháp
    DB-->>UI: Ghi thành công
    UI-->>U: Đã lưu trên thiết bị
    DB-->>W: Có dữ liệu chờ đồng bộ
    W->>API: Gửi khi đủ điều kiện
    API-->>W: Xác nhận / lỗi
    W->>DB: Cập nhật trạng thái đồng bộ
```

**WorkManager không giữ hộ dữ liệu chưa ghi trong ViewModel.** Nếu chưa có bản nháp trong Room, việc đặt một worker trong tương lai không làm cho ký tự đang nằm trong RAM trở thành bền vững. Worker cần có đầu vào hoặc chỉ dấu bền vững để đọc nội dung khi chạy lại.

### 12.1. “Đã lưu” và “đã đồng bộ” là hai trạng thái khác nhau

Nên đặt nhãn UI minh bạch:

| Trạng thái | Diễn giải |
| --- | --- |
| **Chưa lưu** | Nội dung mới đang nằm ở UI, chưa được commit vào Room. |
| **Đang lưu trên thiết bị** | Giao dịch ghi cục bộ đang thực hiện. |
| **Đã lưu trên thiết bị** | Nội dung tương ứng đã được ghi thành công vào Room. |
| **Chờ đồng bộ** | Nội dung cục bộ đã có nhưng chưa được máy chủ xác nhận. |
| **Đã đồng bộ** | Server đã xác nhận phiên bản nội dung được gửi. |
| **Đồng bộ lỗi** | Bản nháp cục bộ vẫn tồn tại; cần thử lại hoặc xử lý xung đột. |

Nếu nhiều thiết bị có thể sửa cùng bản nháp, cần **revision/ETag/version** hoặc cơ chế giải quyết xung đột. Dùng thời gian `System.currentTimeMillis()` từ hai thiết bị để quyết định “bản nào mới hơn” là không đủ tin cậy vì đồng hồ có thể lệch.

Khi người dùng nhấn **Gửi** hoặc **Xuất bản**, không xóa bản nháp trước khi nhận xác nhận cần thiết từ tầng dữ liệu/server, trừ khi chính sách sản phẩm cho phép. Có thể dùng trạng thái gửi và cơ chế retry để tránh mất nội dung.

## 13. Độ an toàn và chất lượng bản nháp

Một số vấn đề phát sinh khi app đưa tính năng này vào sản phẩm:

### 13.1. Tránh ghi đè dữ liệu khi khởi tạo

Nếu UI ban đầu có `body = ""` rồi tự động lưu ngay khi màn hình mở, bạn có thể vô tình ghi đè bản nháp cũ bằng chuỗi rỗng **trước khi Room trả dữ liệu**. Mẫu ViewModel trong bài chặn chỉnh sửa trong lúc `isLoading` và chỉ lên lịch lưu sau sự kiện người dùng thay đổi nội dung.

Với ứng dụng lớn, trạng thái loading có thể được biểu diễn bằng sealed UI states hoặc mô hình rõ ràng hơn; điều quan trọng là **không nhầm “chưa tải” với “bản nháp rỗng”**.

### 13.2. Tránh ghi đè giữa nhiều màn hình

`Mutex` trong ViewModel ví dụ chỉ bảo vệ các lần lưu trong **một instance ViewModel**. Nếu hai cửa sổ/màn hình hoặc hai tiến trình cùng ghi `draftId`, cách ghi sau có thể đè nội dung của cách ghi trước.

Các giải pháp có thể gồm:

- Thiết kế một repository làm điểm điều phối chung trong tiến trình.
- Dùng số phiên bản bản ghi và cập nhật có điều kiện để phát hiện stale write.
- Giao dịch Room phù hợp khi nhiều cập nhật liên quan phải cùng thành công.
- Có màn hình thông báo xung đột hoặc chính sách merge nếu nhiều thiết bị cùng sửa.

Bài mẫu cố tình dùng **một trình soạn thảo cho một draftId** để tập trung vào việc phục hồi sau process death.

### 13.3. Dữ liệu riêng tư, backup và xóa bản nháp

Room nằm trong vùng dữ liệu ứng dụng nhưng điều đó không tự giải quyết mọi yêu cầu bảo mật. Với bản nháp nhạy cảm, cần đánh giá chính sách backup, kiểm soát quyền truy cập thiết bị, khả năng mã hóa theo mô hình đe dọa, thời gian lưu giữ và cách người dùng xóa bản nháp.

Một nút **Xóa bản nháp** nên gọi `DraftDao.delete(draftId)` qua repository/ViewModel và cập nhật UI sau khi thao tác thành công. Nếu đã đồng bộ lên server, xóa cục bộ chưa chắc xóa bản sao server; chính sách xóa/khôi phục phải được thiết kế nhất quán.

**Không ghi nội dung bản nháp thật vào Logcat hoặc analytics theo mặc định.** Log phục vụ gỡ lỗi nên ghi thông tin kỹ thuật tối thiểu, tránh chứa dữ liệu cá nhân.

### 13.4. Migration khi cấu trúc thay đổi

Hôm nay `DraftEntity` có `body`; ngày mai bạn thêm `title`, `attachments`, `syncState`. Room cần migration phù hợp khi tăng version database. Không sử dụng `fallbackToDestructiveMigration()` một cách tùy tiện cho dữ liệu bản nháp quan trọng, vì cấu hình destructive fallback có thể làm mất dữ liệu cũ khi Room không có đường migration.

Kiểm thử migration với database ở version cũ và dữ liệu bản nháp thực tế. Việc lên Google Play đưa phiên bản app mới đến người dùng đang có dữ liệu cũ, nên tương thích schema là một phần của chất lượng phát hành.

## 14. Bài thực hành: phục hồi bản nháp sau khi ứng dụng bị kill

**Bối cảnh:** Bạn đang xây dựng chức năng soạn ghi chú trong app Kotlin/Compose. Người dùng thường rời app khi đang viết và mong nội dung đã lưu vẫn có sau khi mở lại. Thiết bị có thể không có mạng.

**Đầu vào:** Dự án Android chạy được; một Room database và DAO như mục 6; UI và ViewModel như mục 7–8; một emulator hoặc điện thoại thử nghiệm. Bài không cần server.

**Yêu cầu thực hiện:**

1. Tạo bảng `drafts` với `draftId`, `body`, `savedAtMillis`.
2. Dùng `draftId = "demo-draft"` cho bản nháp demo, hoặc truyền một id ổn định từ navigation nếu đã có danh sách nháp.
3. Kết nối `DraftEditorScreen` với ViewModel và DAO.
4. Nhập chuỗi **“Ghi chú A đã lưu”**, nhấn **Lưu ngay**, đợi trạng thái xác nhận.
5. Xoay thiết bị, chuyển app vào nền, kết thúc tiến trình nền theo cách có thể xác minh, rồi khởi chạy lại app.
6. Ghi lại nội dung sau khi khôi phục; quan sát rằng ViewModel mới đọc từ Room.
7. Thử nhập thêm **“ - B chưa lưu”** rồi gây dừng bất ngờ trước khi trạng thái lưu thành công; ghi nhận giới hạn của cơ chế lưu.
8. Tắt mạng và lặp lại ca lưu thành công; xác nhận bản nháp cục bộ vẫn tồn tại.
9. Mô tả cách áp dụng lại thiết kế nếu tương lai mỗi ghi chú có id riêng và cần đồng bộ bằng WorkManager.

**Bảng nhật ký gợi ý:**

| Ca | Nội dung đã xác nhận lưu | Thao tác gây thay đổi vòng đời | Nội dung sau mở lại | Kết luận |
| --- | --- | --- | --- | --- |
| A | “Ghi chú A đã lưu” | Xoay màn hình | [Điền thực tế] | PASS/FAIL |
| B | “Ghi chú A đã lưu” | Kill tiến trình nền và mở lại | [Điền thực tế] | PASS/FAIL |
| C | “Ghi chú A đã lưu” | Gõ thêm B, kết thúc trước khi ghi hoàn tất | [Điền thực tế] | Quan sát cửa sổ chưa lưu |
| D | “Ghi chú A đã lưu” | Tắt mạng, ghi C và mở lại | [Điền thực tế] | PASS/FAIL |

**Tiêu chí hoàn thành:**

- Bản nháp đã commit vào Room đọc lại được sau khi tiến trình bị hủy.
- UI hiển thị chính xác khác biệt giữa “đang lưu”, “có thay đổi chưa lưu” và “đã lưu”.
- Có xử lý lỗi đọc/ghi và đường thử lại hợp lý.
- Dữ liệu không bị ghi đè bởi trạng thái rỗng lúc ViewModel mới khởi tạo.
- Người học giải thích được vì sao `rememberSaveable`, `SavedStateHandle` và `ViewModel` không thay thế Room trong bài toán này.

### Câu hỏi tự kiểm tra

1. Một màn hình giữ được văn bản sau khi xoay. Điều đó đã chứng minh tính bền vững trước process death chưa?
2. Vì sao không nên tự lưu chuỗi rỗng trước khi kết quả tải bản nháp từ Room trở về?
3. Nếu UI báo “Đã lưu” ngay khi coroutine bắt đầu, có thể xảy ra tình huống sai lệch nào?
4. WorkManager có thể tự phục hồi những ký tự chưa từng được ghi vào nguồn dữ liệu bền vững không?
5. Vì sao mỗi bản nháp cần id ổn định và vì sao `lastSavedAt` chưa đủ để giải quyết xung đột đa thiết bị?
6. Tắt mạng rồi mở lại app có làm bản nháp Room biến mất không? Trường hợp nào dữ liệu cục bộ có thể bị xóa?

**Gợi ý tự đối chiếu:** (1) Chưa; cần kiểm tra tiến trình bị hủy. (2) Vì chưa biết dữ liệu cũ và có thể ghi đè nhầm. (3) Ghi thất bại hoặc chưa hoàn tất nhưng UI báo thành công. (4) Không; worker cần dữ liệu/đầu vào đã được lưu bền vững. (5) Id dùng để tìm lại đúng bản nháp; timestamp cục bộ không thay thế revision và chính sách conflict. (6) Room dùng storage cục bộ nên không cần mạng; dữ liệu có thể mất khi ứng dụng bị xóa dữ liệu/gỡ cài đặt hoặc do migration sai chính sách.

## 15. Ghi nhớ

- **ViewModel giữ trạng thái màn hình trong RAM; Room giữ dữ liệu bản nháp trên storage cục bộ.** Một ViewModel mới phải có cách nạp lại dữ liệu đã lưu.
- **`SavedStateHandle` phù hợp cho thông tin nhỏ như `draftId`**, không phải nơi chính để lưu nội dung quan trọng hoặc dài.
- **Lưu bất đồng bộ có cửa sổ mất dữ liệu trước khi commit.** Tự lưu và nút lưu giúp giảm rủi ro, nhưng phải hiển thị trạng thái thật.
- **Không trông đợi `onStop`/`onDestroy` là cơ hội duy nhất để ghi bản nháp.**
- **Dữ liệu bền vững cục bộ khác dữ liệu đồng bộ máy chủ.** WorkManager có thể hỗ trợ đồng bộ sau khi dữ liệu đã được lưu, nhưng không thay thế bước ghi Room.
- Kiểm thử **process death**, lỗi ghi, khôi phục theo id, migration và chế độ offline trước khi coi trải nghiệm bản nháp là đáng tin cậy.

### Tài liệu tham khảo chính thức

- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states).
- [Android Developers — Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving).
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room).
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first).
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
