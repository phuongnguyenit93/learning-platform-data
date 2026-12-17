# Dùng Database Inspector để đối chiếu trạng thái trước và sau lưu

> **Chương:** Room  
> **Bối cảnh:** Ứng dụng Android phát triển bằng Kotlin và Jetpack Compose có màn hình soạn ghi chú. ViewModel quản lý trạng thái nhập liệu, Room lưu dữ liệu cục bộ, Flow thông báo các thay đổi và WorkManager có thể đồng bộ khi có mạng. Khi người dùng bấm **Lưu**, UI hiển thị “Đã lưu” chưa phải là bằng chứng duy nhất rằng bản ghi thực sự tồn tại trên ổ đĩa. Bài này hướng dẫn dùng **Database Inspector** của Android Studio để kiểm tra trực tiếp cơ sở dữ liệu trước và sau thao tác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **giá trị TextField**, **UI state của ViewModel**, **bản ghi Room/SQLite** và **dữ liệu đã đồng bộ với server**.
2. Kết nối **Database Inspector** tới tiến trình ứng dụng đang chạy trên thiết bị hoặc emulator được hỗ trợ.
3. Xác định đúng database, bảng, khóa chính và cột cần kiểm tra; chạy **SELECT** để chụp trạng thái trước thao tác.
4. Thực hiện các thao tác **INSERT**, **UPDATE**, **DELETE** qua giao diện ứng dụng và chạy lại cùng truy vấn để so sánh kết quả sau commit.
5. Đọc các trường như **id**, **body**, **updatedAtMillis**, **syncState** và kiểm tra số hàng để phát hiện lưu thiếu, lưu trùng hoặc cập nhật nhầm bản ghi.
6. Phân biệt **Live updates**, **Refresh table** và **Run query**, tránh kết luận sai khi màn hình Inspector chưa được làm mới.
7. Hiểu giới hạn của Inspector khi có **transaction chưa commit**, kết nối SQLite, nhiều database/process, phiên debug, Room Flow và công việc nền.
8. Tạo bảng bằng chứng kiểm thử trước/sau lưu, kiểm tra thêm bằng DAO/instrumented test và không để lộ nội dung ghi chú cá nhân.

**Kết quả mong đợi:** Với ghi chú mẫu **id = 42**, bạn có thể chứng minh bằng truy vấn rằng trước khi lưu không có hàng, sau khi tạo có đúng một hàng, sau khi sửa cột nội dung thay đổi, sau khi đánh dấu đồng bộ trạng thái cập nhật và sau khi xóa không còn hàng tương ứng.

## 2. Vì sao “UI báo đã lưu” có thể chưa đủ?

Trong ứng dụng ghi chú offline-first, dữ liệu đi qua nhiều lớp:

~~~text
Người dùng nhập vào TextField
          │
          ▼
Compose onValueChange
          │
          ▼
ViewModel UI state
          │
          ▼
Repository / Room DAO
          │
          ▼
SQLite transaction được commit
          │
          ▼
Room Flow phát dữ liệu hiện tại
          │
          ▼
Compose vẽ lại dữ liệu đã lưu

Khi có mạng:
Room → WorkManager → API server → trạng thái đồng bộ được cập nhật
~~~

Một chuỗi **“Đã lưu”** trong ViewModel có thể do lập trình viên đặt quá sớm, ví dụ trước khi DAO hoàn tất. Một TextField hiển thị bản nháp không có nghĩa bản nháp đã được ghi. Tương tự, **lưu thành công vào Room** chưa đồng nghĩa **đã đồng bộ thành công với máy chủ**.

| Lớp quan sát | Có thể xác nhận điều gì? | Chưa đủ để xác nhận điều gì? |
| --- | --- | --- |
| **TextField / Compose UI** | Người dùng đang nhìn thấy nội dung nào. | Nội dung đã được ghi vào SQLite hay chưa. |
| **ViewModel StateFlow** | Màn hình đang ở trạng thái lưu/đã lưu/lỗi nào theo logic ứng dụng. | Lệnh DAO có thật sự commit nếu state được cập nhật sai thời điểm. |
| **Database Inspector** | Bảng SQLite hiện chứa hàng và giá trị cột nào trong cơ sở dữ liệu đang được kiểm tra. | Dữ liệu đã lên server hay thuộc đúng quyền người dùng nếu chỉ nhìn SQLite. |
| **DAO readback / Room Flow** | Tầng dữ liệu ứng dụng đọc được giá trị nào từ Room. | Các service khác có nhận và chấp nhận dữ liệu hay không. |
| **API/server hoặc dữ liệu đồng bộ** | Kết quả đồng bộ từ nguồn tin cậy theo hợp đồng API. | Không thay thế việc xác minh local save khi ứng dụng phải hỗ trợ offline. |

**Quy tắc:** Muốn khẳng định **đã lưu cục bộ**, hãy kiểm tra kết quả DAO/transaction và đọc lại dữ liệu từ kho. Database Inspector là công cụ **quan sát độc lập** rất hữu ích khi debug, giúp phát hiện những lỗi không dễ nhìn từ UI.

## 3. Database Inspector là gì?

**Database Inspector** là công cụ trong Android Studio hỗ trợ xem, truy vấn và chỉnh sửa SQLite database của ứng dụng **đang chạy**. Công cụ hoạt động với SQLite của Android và những thư viện dựa trên đó, bao gồm **Room**.

Theo hướng dẫn Android Developers, Database Inspector cần thiết bị/emulator chạy **Android API 26 trở lên** và sử dụng **SQLite library đi kèm hệ điều hành**. Nó không hỗ trợ mọi thư viện SQLite được ứng dụng tự đóng gói. Tên vị trí menu có thể thay đổi theo phiên bản Android Studio, nhưng luồng chính thường là:

~~~text
Android Studio
    │
    ▼
Run ứng dụng trên emulator/thiết bị (API 26+)
    │
    ▼
View → Tool Windows → App Inspection
    │
    ▼
Database Inspector
    │
    ▼
Chọn app process đang chạy
    │
    ▼
Databases → inspector_demo.db → notes
~~~

**Điều kiện thực hành:**

- Dùng **bản debug** có thể được Android Studio kiểm tra. Không truy cập dữ liệu của ứng dụng production hoặc ứng dụng bên thứ ba khi không có quyền.
- Chọn thiết bị/emulator **API 26+**, đã kết nối và đang chạy đúng tiến trình ứng dụng.
- Ứng dụng phải **mở kết nối tới database** thì database mới có thể xuất hiện trong danh sách; một file database chưa từng được mở có thể chưa được Inspector hiển thị.
- Nếu ứng dụng sử dụng nhiều database hoặc nhiều process, chọn đúng **process** và **tên file database**. Một dữ liệu giống nhau về tên bảng không chứng minh bạn đang xem đúng nguồn.
- Dùng dữ liệu giả để luyện tập; các ảnh chụp Inspector có thể lộ nội dung người dùng và thông tin tài khoản.

### 3.1. Các thao tác chính trong Inspector

| Thao tác | Công dụng | Chú ý |
| --- | --- | --- |
| **Mở bảng** | Xem các hàng và cột trực tiếp. | Sắp xếp bảng bằng tiêu đề cột có thể thay đổi thứ tự hiển thị, không phải thứ tự lưu. |
| **Open New Query tab** | Chạy truy vấn SQL tùy chỉnh như SELECT/COUNT. | Chọn đúng database trước khi Run. |
| **Run SQLite statement từ DAO** | Chạy một query được khai báo bằng @Query tại nơi IDE hỗ trợ. | Tham số bind cần được điền đúng; vẫn phải xác nhận database. |
| **Live updates** | Tự làm mới dữ liệu bảng khi ứng dụng thay đổi database. | Khi bật Live updates, bảng ở chế độ chỉ đọc theo hành vi công cụ. |
| **Refresh table** | Nạp lại dữ liệu bảng tại thời điểm cần xác minh. | Dùng khi Live updates tắt hoặc nghi ngờ đang nhìn dữ liệu cũ. |
| **Sửa ô dữ liệu** | Thử thay giá trị SQLite ngay từ Inspector. | Là thao tác **ghi thật** vào DB debug, có thể kích hoạt Room Flow. |
| **Offline mode / [DETACHED]** | Cho phép kiểm tra snapshot sau khi process ngắt kết nối ở cấu hình được hỗ trợ. | Không phải dữ liệu live; không chỉnh sửa được trong offline mode. |

Bạn nên dùng **SELECT và so sánh trước/sau** cho bài này trước khi thử tính năng sửa dữ liệu trực tiếp. Việc sửa ô hoặc chạy UPDATE trong Inspector là một hành động thay đổi dữ liệu, không phải chỉ xem.

## 4. Kịch bản kiểm thử cố định

Chúng ta dùng **một ghi chú id = 42** trong database tên **inspector_demo.db**, bảng **notes**:

| Cột | Kiểu dữ liệu SQLite | Ý nghĩa |
| --- | --- | --- |
| **id** | INTEGER | Khóa chính; trong bài luôn dùng **42**. |
| **title** | TEXT | Tiêu đề ghi chú. |
| **body** | TEXT | Nội dung ghi chú. |
| **updatedAtMillis** | INTEGER | Thời điểm cập nhật do ứng dụng đặt, tính bằng mili giây Unix. |
| **syncState** | TEXT | Trạng thái đồng bộ mô phỏng: PENDING hoặc SYNCED. |

Chuỗi thay đổi mong đợi:

~~~text
S0: Chưa có hàng id=42
       │
       ├── Nhấn "Tạo #42"
       ▼
S1: id=42, title="Ghi chú kiểm tra",
    body="Phiên bản 1", syncState="PENDING"
       │
       ├── Nhấn "Sửa #42"
       ▼
S2: id=42, title="Ghi chú kiểm tra",
    body="Phiên bản 2", syncState="PENDING"
       │
       ├── Nhấn "Đánh dấu SYNCED (mô phỏng)"
       ▼
S3: id=42, body="Phiên bản 2", syncState="SYNCED"
       │
       ├── Nhấn "Xóa #42"
       ▼
S4: Không còn hàng id=42
~~~

**Dữ kiện cố định:** chỉ một ID cần đối chiếu là **42**; không cộng dồn hàng ở những lần chạy độc lập. **updatedAtMillis** thay đổi theo thời gian máy nên không ấn định con số; chỉ cần kiểm tra nó là số hợp lệ và được cập nhật ở bước sửa. Nút **SYNCED** trong demo chỉ sửa một cột local để luyện cách quan sát dữ liệu, **không thực sự gọi server hoặc WorkManager**.

### 4.1. Truy vấn thống nhất dùng ở mọi mốc

~~~sql
SELECT
    id,
    title,
    body,
    updatedAtMillis,
    syncState
FROM notes
WHERE id = 42;
~~~

Trước khi thao tác, kết quả kỳ vọng là **0 hàng**. Sau INSERT/UPDATE, kết quả có **1 hàng**. Sau DELETE, trở về **0 hàng**. Dùng cùng một SELECT ở mọi mốc giúp so sánh có kiểm soát, tránh nhầm vì lần sau dùng một filter khác.

Truy vấn phụ để kiểm tra số bản ghi theo ID:

~~~sql
SELECT COUNT(*) AS matched_rows
FROM notes
WHERE id = 42;
~~~

Với id là khóa chính, kết quả chỉ có thể là **0 hoặc 1** trong bảng hợp lệ. Nếu nhìn thấy hai ghi chú trông giống nhau ở UI, chúng có thể mang **ID khác nhau**; nên kiểm tra thêm cột khóa chính trước khi kết luận có trùng ID.

## 5. Xây dựng mô hình Room tối giản

Ví dụ dùng các API **androidx.room** thông dụng với Kotlin Coroutines. Trong dự án Android Studio, thêm các dependency tương thích cho **Room runtime**, **Room compiler qua KSP**, **Lifecycle ViewModel**, **Lifecycle Runtime Compose**, **Activity Compose** và **Material 3**. Chọn phiên bản theo bộ Compose/Gradle và tài liệu Room của dự án thay vì sao chép một số version không được kiểm chứng.

### 5.1. Entity cho bảng notes

~~~kotlin
package com.example.roominspect

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String,
    val body: String,
    val updatedAtMillis: Long,
    val syncState: String = "PENDING"
)
~~~

Khi Room tạo bảng này trong SQLite, những thuộc tính được lưu thành cột theo tên tương ứng. **@PrimaryKey** bảo đảm mỗi id trong một bảng notes hợp lệ là duy nhất.

Không tự gán nghĩa nghiệp vụ cho **syncState = SYNCED** chỉ vì có chuỗi đó trong DB. Một giá trị như vậy chỉ đáng tin nếu luồng đồng bộ đã được triển khai để cập nhật nó **sau khi server xác nhận**. Ở demo, ta minh bạch ghi đây là mô phỏng.

### 5.2. DAO cho đọc, tạo, sửa, xóa và đánh dấu trạng thái

~~~kotlin
package com.example.roominspect

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {

    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    fun observeNote(id: Long): Flow<NoteEntity?>

    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    suspend fun findNote(id: Long): NoteEntity?

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(note: NoteEntity)

    @Query(
        "UPDATE notes SET title = :title, body = :body, " +
            "updatedAtMillis = :updatedAtMillis, " +
            "syncState = 'PENDING' WHERE id = :id"
    )
    suspend fun updateNote(
        id: Long,
        title: String,
        body: String,
        updatedAtMillis: Long
    ): Int

    @Query(
        "UPDATE notes SET syncState = 'SYNCED' WHERE id = :id"
    )
    suspend fun markSyncedForDemo(id: Long): Int

    @Query("DELETE FROM notes WHERE id = :id")
    suspend fun deleteById(id: Long): Int
}
~~~

**Những điểm cần chú ý:**

- **observeNote(id)** trả **Flow<NoteEntity?>** để UI có thể nhận giá trị mới sau khi Room nhận biết bảng thay đổi.
- **findNote(id)** là truy vấn một lần, phù hợp để xác nhận dữ liệu sau thao tác trong bài test.
- **insert** dùng **OnConflictStrategy.ABORT**: không âm thầm ghi đè bản cũ khi bạn bấm tạo lần nữa với cùng ID. Cách này giúp phát hiện thao tác tạo trùng trong demo.
- **updateNote** và **deleteById** trả **Int** là số hàng bị tác động; nếu trả **0**, không được tự báo “đã cập nhật ghi chú 42”.
- **markSyncedForDemo** chỉ cập nhật trạng thái local. Trong ứng dụng thật, một Worker/repository phải quyết định thời điểm cập nhật sau khi API xác nhận.

### 5.3. RoomDatabase với tên file cố định

~~~kotlin
package com.example.roominspect

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = false
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}

object NotesDatabaseProvider {
    @Volatile
    private var instance: NotesDatabase? = null

    fun get(context: Context): NotesDatabase =
        instance ?: synchronized(this) {
            instance ?: Room.databaseBuilder(
                context.applicationContext,
                NotesDatabase::class.java,
                "inspector_demo.db"
            ).build().also { instance = it }
        }
}
~~~

**Vì sao dùng tên file cố định?** Khi mở Database Inspector, bạn sẽ tìm **inspector_demo.db** thay vì phải đoán tên database do dự án đặt. **NotesDatabaseProvider** giúp dùng chung một RoomDatabase trong process demo thay vì tạo kết nối mới mỗi lần UI recompose.

**exportSchema = false** chỉ để bản demo dễ thiết lập. Với dự án production, nên **xuất schema**, quản lý phiên bản DB và viết migration/test migration; không xóa database hoặc dùng fallback destructive migration chỉ để “làm cho Inspector hiển thị đúng”.

**Lưu ý về bản cài đặt cũ:** Nếu trên thiết bị đã từng cài một phiên bản demo khác có cùng file database nhưng schema không tương thích, việc chạy ứng dụng có thể gặp lỗi migration. Hãy dùng một môi trường thử nghiệm rõ ràng; chỉ xóa dữ liệu ứng dụng khi biết chắc đó là **dữ liệu giả có thể xóa**.

## 6. ViewModel và màn hình Compose để tạo thay đổi có kiểm soát

Phần Room ở mục 5 là nguồn dữ liệu. Bây giờ ta tạo ViewModel điều khiển đúng bốn thao tác và một giao diện Compose để nhấn nút. **Không gọi lệnh ghi Room trực tiếp trong thân composable** vì recomposition có thể diễn ra nhiều lần.

### 6.1. ViewModel: cập nhật trạng thái sau khi DAO hoàn tất

~~~kotlin
package com.example.roominspect

import android.app.Application
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

sealed interface NoteLoadState {
    data object Loading : NoteLoadState
    data class Ready(val note: NoteEntity?) : NoteLoadState
    data class Failed(val message: String) : NoteLoadState
}

class NoteInspectorViewModel(
    private val dao: NoteDao
) : ViewModel() {
    companion object {
        const val DEMO_ID = 42L
    }

    val noteState: StateFlow<NoteLoadState> =
        dao.observeNote(DEMO_ID)
            .map<NoteEntity?, NoteLoadState> { note ->
                NoteLoadState.Ready(note)
            }
            .catch { error ->
                if (error is CancellationException) throw error
                emit(
                    NoteLoadState.Failed(
                        "Không đọc được dữ liệu Room."
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000L),
                initialValue = NoteLoadState.Loading
            )

    private val _busy = MutableStateFlow(false)
    val busy = _busy.asStateFlow()

    private val _message = MutableStateFlow(
        "Chọn thao tác và đối chiếu với Database Inspector."
    )
    val message = _message.asStateFlow()

    fun insertSample() = perform {
        dao.insert(
            NoteEntity(
                id = DEMO_ID,
                title = "Ghi chú kiểm tra",
                body = "Phiên bản 1",
                updatedAtMillis = System.currentTimeMillis(),
                syncState = "PENDING"
            )
        )
        "INSERT đã hoàn tất cho id = 42."
    }

    fun updateSample() = perform {
        val changed = dao.updateNote(
            id = DEMO_ID,
            title = "Ghi chú kiểm tra",
            body = "Phiên bản 2",
            updatedAtMillis = System.currentTimeMillis()
        )
        if (changed == 1) {
            "UPDATE đã thay đổi bản ghi id = 42."
        } else {
            "UPDATE không tác động hàng nào: chưa có id = 42."
        }
    }

    fun markSyncedForDemo() = perform {
        val changed = dao.markSyncedForDemo(DEMO_ID)
        if (changed == 1) {
            "Đã đánh dấu SYNCED trong Room (chỉ mô phỏng)."
        } else {
            "Không có ghi chú để đổi trạng thái."
        }
    }

    fun deleteSample() = perform {
        val deleted = dao.deleteById(DEMO_ID)
        if (deleted == 1) {
            "DELETE đã xóa id = 42."
        } else {
            "DELETE không tìm thấy id = 42."
        }
    }

    private fun perform(operation: suspend () -> String) {
        if (_busy.value) return
        _busy.value = true
        viewModelScope.launch {
            try {
                // Thông báo thành công chỉ sau khi DAO trả kết quả.
                _message.value = operation()
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _message.value =
                    "Thao tác thất bại: " +
                        (error.message ?: "Lỗi không xác định")
            } finally {
                _busy.value = false
            }
        }
    }
}

class NoteInspectorVmFactory(
    private val application: Application
) : ViewModelProvider.Factory {
    @Suppress("UNCHECKED_CAST")
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        require(
            modelClass.isAssignableFrom(
                NoteInspectorViewModel::class.java
            )
        )
        return NoteInspectorViewModel(
            NotesDatabaseProvider.get(application).noteDao()
        ) as T
    }
}
~~~

**Điểm đúng về mặt vòng đời và dữ liệu:**

- **DEMO_ID = 42L** giúp bài thực hành có một hàng cố định để truy vấn; không cần dựa vào ID tự tăng có thể khác giữa các lần thử.
- **insertSample()** chỉ báo thành công sau khi DAO **insert** hoàn tất; nếu bản ghi đã tồn tại, chiến lược ABORT khiến thao tác lỗi thay vì âm thầm ghi đè.
- **updateSample()** và **deleteSample()** kiểm tra số hàng trả về từ SQL. Nếu **0 hàng**, không được nói rằng ghi chú đã được cập nhật/xóa.
- **NoteLoadState.Loading** tách khỏi **Ready(note = null)**. Trạng thái “chưa tải xong câu SELECT” không được nhầm với “không có bản ghi”.
- **StateFlow** mang dữ liệu Room để Compose vẽ lại; **message** chỉ là phản hồi thao tác, không phải bằng chứng duy nhất. Trong debug, ta kiểm tra cùng kết quả bằng Inspector.
- **CancellationException** được truyền đi để coroutine vẫn tuân theo cơ chế hủy vòng đời. Không biến cancellation thành lỗi nghiệp vụ rồi tiếp tục phát hành động tác ghi khác.

**Phạm vi bản demo:** các hàm thao tác là một lệnh Room đơn lẻ. Với nghiệp vụ sửa nhiều bảng, hãy dùng transaction thích hợp như phần sau. ViewModel không giữ ViewBinding hay Activity; DAO được lấy từ database singleton theo application context.

### 6.2. Activity và màn hình Compose

~~~kotlin
package com.example.roominspect

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

class MainActivity : ComponentActivity() {
    private val vm: NoteInspectorViewModel by viewModels {
        NoteInspectorVmFactory(application)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                InspectorDemoScreen(vm)
            }
        }
    }
}

@Composable
private fun InspectorDemoScreen(vm: NoteInspectorViewModel) {
    val loadState by vm.noteState.collectAsStateWithLifecycle()
    val busy by vm.busy.collectAsStateWithLifecycle()
    val message by vm.message.collectAsStateWithLifecycle()

    val ready = loadState is NoteLoadState.Ready
    val existingNote =
        (loadState as? NoteLoadState.Ready)?.note

    Scaffold { insets ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(insets)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                "Kiểm tra Room trước / sau lưu",
                style = MaterialTheme.typography.headlineSmall
            )
            Text("Database: inspector_demo.db; bảng: notes; id: 42")

            when (val current = loadState) {
                NoteLoadState.Loading -> {
                    Text("Đang đọc Room...")
                }
                is NoteLoadState.Failed -> {
                    Text(current.message)
                }
                is NoteLoadState.Ready -> {
                    val note = current.note
                    if (note == null) {
                        Text("Room: hiện không có ghi chú id = 42.")
                    } else {
                        Text("Room: id = " + note.id)
                        Text("Tiêu đề: " + note.title)
                        Text("Nội dung: " + note.body)
                        Text("updatedAtMillis: " + note.updatedAtMillis)
                        Text("syncState: " + note.syncState)
                    }
                }
            }

            Button(
                onClick = vm::insertSample,
                enabled = ready && existingNote == null && !busy,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("Tạo ghi chú #42")
            }
            Button(
                onClick = vm::updateSample,
                enabled = existingNote != null && !busy,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("Sửa ghi chú #42")
            }
            Button(
                onClick = vm::markSyncedForDemo,
                enabled = existingNote != null && !busy,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("Đánh dấu SYNCED (mô phỏng)")
            }
            Button(
                onClick = vm::deleteSample,
                enabled = existingNote != null && !busy,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("Xóa ghi chú #42")
            }

            Text(message)
        }
    }
}
~~~

### 6.3. Tổ chức file và chuẩn bị chạy

Bạn có thể bố trí thành các file Kotlin trong cùng package **com.example.roominspect**:

~~~text
app/src/main/java/com/example/roominspect/
    NoteEntity.kt
    NoteDao.kt
    NotesDatabase.kt
    NoteInspectorViewModel.kt
    MainActivity.kt
~~~

Các đoạn code ở mục 5–6 đã có **package** và imports theo từng thành phần. Khi đưa vào một file lớn, không lặp lại nhiều câu **package** và nhóm import giữa file; khi tách thành file riêng, giữ đúng import.

Để chạy:

1. Bật plugin **KSP** phù hợp phiên bản Kotlin và khai báo Room runtime/compiler theo hướng dẫn dự án.
2. Dùng một emulator hoặc điện thoại **API 26+**.
3. Chạy bản **debug** trên thiết bị bằng Android Studio.
4. Giữ màn hình **Kiểm tra Room trước / sau lưu** mở để collector Room bắt đầu và database được truy cập.
5. Vào App Inspection → Database Inspector, chọn process đang chạy và database **inspector_demo.db**.

**Không cần quyền INTERNET** cho bản demo này, vì nó không gửi mạng. Chức năng **SYNCED (mô phỏng)** không liên quan đến một API thật. Khi làm sản phẩm đầy đủ, mới tích hợp Retrofit/WorkManager và xác minh thêm trạng thái server.

## 7. Quy trình đối chiếu trước và sau lưu

Phần này là trọng tâm thực hành. Mỗi bước luôn gồm:

1. **Đặt trạng thái trước** và chụp lại kết quả truy vấn.
2. **Thực hiện một thao tác** qua UI, chờ lệnh DAO hoàn tất.
3. **Refresh hoặc Run lại SELECT** và ghi nhận trạng thái sau.
4. **So sánh** với kết quả kỳ vọng; không dựa duy nhất vào dòng status trên màn hình.

### Bước 0 — Kiểm tra đúng process và database

Trong Database Inspector:

- Chọn tiến trình **com.example.roominspect** (hoặc application ID thật của dự án).
- Mở **inspector_demo.db** trong Databases.
- Xác nhận có bảng **notes** và các cột **id**, **title**, **body**, **updatedAtMillis**, **syncState**.
- Nếu chưa thấy file DB, để ứng dụng chạy và chờ Room thực hiện truy vấn ban đầu; có thể kiểm tra tiến trình/bản cài đặt trước khi kết luận database lỗi.

Để xem schema của bảng:

~~~sql
PRAGMA table_info('notes');
~~~

Kết quả cho phép kiểm tra tên cột, kiểu, thuộc tính NOT NULL và cột khóa chính. Đây là **bằng chứng cấu trúc schema**, không phải bằng chứng nội dung đã được lưu.

### Bước 1 — Đưa dữ liệu về trạng thái S0

Trong ứng dụng, nếu đang có ghi chú #42, nhấn **Xóa ghi chú #42** và chờ thao tác hoàn tất. Nếu nút Xóa đang bị vô hiệu hóa vì không có bản ghi, có thể bỏ qua thao tác.

Trong Inspector, chạy:

~~~sql
SELECT id, title, body, updatedAtMillis, syncState
FROM notes
WHERE id = 42;
~~~

Kỳ vọng: **0 hàng**.

Chạy thêm:

~~~sql
SELECT COUNT(*) AS matched_rows
FROM notes
WHERE id = 42;
~~~

Kỳ vọng: **matched_rows = 0**. Đây là mốc **S0**; ghi lại trước khi bấm Tạo.

**Không xóa toàn bộ dữ liệu ứng dụng hoặc dùng DROP TABLE chỉ để thiết lập S0.** Nút Xóa của demo chỉ tác động id=42, an toàn hơn khi cùng database còn dữ liệu thử khác.

### Bước 2 — Tạo ghi chú, đối chiếu S0 → S1

Trong Compose, nhấn **Tạo ghi chú #42** rồi chờ dòng trạng thái cho biết INSERT hoàn tất. Mở lại tab Query và **Run đúng SELECT đã dùng ở S0**.

Kỳ vọng:

| Cột | S0 trước lưu | S1 sau INSERT |
| --- | --- | --- |
| id | Không có hàng | **42** |
| title | Không có hàng | **Ghi chú kiểm tra** |
| body | Không có hàng | **Phiên bản 1** |
| updatedAtMillis | Không có hàng | Số thời gian Unix ms do app tạo. |
| syncState | Không có hàng | **PENDING** |
| COUNT id=42 | **0** | **1** |

Lệnh **@Insert(ABORT)** phải hoàn tất trước khi message thành công được ghi nhận. Nếu UI báo thành công nhưng Inspector vẫn không có hàng, cần xác minh đang xem đúng DB/process, đã Run lại truy vấn chưa, DAO có thật sự được gọi và có exception hay rollback nào không.

### Bước 3 — Sửa ghi chú, đối chiếu S1 → S2

Nhấn **Sửa ghi chú #42**. DAO thực thi UPDATE theo id=42; kết quả mong muốn là **1 hàng được cập nhật**. Chạy lại:

~~~sql
SELECT id, body, updatedAtMillis, syncState
FROM notes
WHERE id = 42;
~~~

Kỳ vọng: **id vẫn là 42**, **body đổi từ “Phiên bản 1” sang “Phiên bản 2”**, **updatedAtMillis** được gán lại theo thời điểm mới và **syncState = PENDING**.

**Chú ý thời gian:** Nếu hai thao tác xảy ra trong cùng một mili giây, updatedAtMillis có thể bằng nhau dù UPDATE có chạy. Vì vậy, **body** và số hàng bị tác động mới là dấu hiệu trực tiếp hơn cho bài kiểm tra cập nhật; muốn chứng minh timestamp tăng thì có thể tạo khoảng cách thời gian rõ ràng giữa hai thao tác hoặc dùng đồng hồ/test clock được điều khiển.

### Bước 4 — Đánh dấu mô phỏng, đối chiếu S2 → S3

Nhấn **Đánh dấu SYNCED (mô phỏng)**. Chạy:

~~~sql
SELECT id, body, syncState
FROM notes
WHERE id = 42;
~~~

Kỳ vọng: **body vẫn là “Phiên bản 2”**, **syncState đổi sang SYNCED**. Đây là bằng chứng rằng cột local được cập nhật, **không phải bằng chứng dữ liệu đã được server xác nhận**.

Trong ứng dụng thật, WorkManager có thể gọi API sau khi mạng hoạt động; repository chỉ nên đặt trạng thái SYNCED khi hợp đồng API trả kết quả xác nhận hợp lệ. Khi thất bại, ghi chú vẫn có thể ở **PENDING** hoặc một trạng thái đồng bộ khác tùy thiết kế.

### Bước 5 — Xóa, đối chiếu S3 → S4

Nhấn **Xóa ghi chú #42**, chờ DAO trả kết quả **deleted = 1**. Run lại truy vấn:

~~~sql
SELECT id, title, body, syncState
FROM notes
WHERE id = 42;
~~~

Kỳ vọng: **không có hàng nào**. **COUNT id=42** trở về **0**.

**Không đồng nhất hai thao tác:** DELETE trong Room xóa bản ghi local; nó không tự tạo một lệnh xóa trên server. Nếu hệ thống có đồng bộ hai chiều, cần một chính sách xóa (ví dụ tombstone hoặc outbox command) để WorkManager có thể chuyển hành động xóa sang backend mà không làm mất thông tin trước khi gửi.

### 7.1. Bảng tổng hợp bằng chứng

| Mốc | Hành động | Số hàng id=42 | body | syncState |
| --- | --- | ---: | --- | --- |
| **S0** | Xác lập dữ liệu đầu vào | 0 | — | — |
| **S1** | INSERT #42 | 1 | Phiên bản 1 | PENDING |
| **S2** | UPDATE #42 | 1 | Phiên bản 2 | PENDING |
| **S3** | Đánh dấu mô phỏng | 1 | Phiên bản 2 | SYNCED |
| **S4** | DELETE #42 | 0 | — | — |

Đây là **kết quả kỳ vọng suy ra từ code demo**, chưa phải số đo đã chạy trên thiết bị. Khi thực hành, ghi lại dữ liệu Inspector thực tế và so sánh. Nếu khác, tìm nguyên nhân thay vì sửa bảng kết quả cho khớp.

## 8. Live updates, Refresh table và Query: dùng đúng công cụ

Database Inspector cung cấp nhiều cách xem dữ liệu. Chúng có thể cho trải nghiệm khác nhau nếu database đang thay đổi:

### 8.1. Xem trực tiếp bảng

Mở **inspector_demo.db → notes** bằng cách nhấp vào bảng. Danh sách các cột và hàng được hiển thị. Bạn có thể sắp xếp bằng tiêu đề cột để xem theo id hoặc thời gian.

Nếu bật **Live updates**, Database Inspector cố gắng tự cập nhật hiển thị bảng khi ứng dụng thay đổi DB. Theo hành vi công cụ được Android Developers mô tả, **bảng ở chế độ chỉ đọc khi Live updates bật**, vì vậy không thể chỉnh sửa ô trực tiếp trong chế độ này.

Nếu tắt Live updates, nhấn **Refresh table** sau mỗi thao tác. Đây là cách rõ ràng để bảo đảm bạn đang xem dữ liệu mới thay vì ảnh chụp trước đó.

**Không nên kết luận “Room không ghi” chỉ vì một tab bảng chưa tự cập nhật.** Chạy lại một SELECT trực tiếp và kiểm tra DB/process trước khi tìm lỗi DAO.

### 8.2. Chạy cùng truy vấn trong New Query

Trong tab **New Query**, chọn đúng database, nhập:

~~~sql
SELECT id, title, body, updatedAtMillis, syncState
FROM notes
WHERE id = 42;
~~~

Nhấn **Run** trước khi thao tác và nhấn **Run** lần nữa sau thao tác. Kết quả trong một tab query đã chạy **không nên được coi là luôn tự cập nhật chỉ vì UI đang mở**. Đây là lý do quy trình S0–S4 yêu cầu chạy lại truy vấn.

Bạn cũng có thể dùng một truy vấn tổng quát có thứ tự xác định:

~~~sql
SELECT id, title, syncState
FROM notes
ORDER BY id ASC;
~~~

**ORDER BY** quan trọng khi bạn muốn so sánh danh sách nhiều hàng. Nếu không có ORDER BY, SQLite không cam kết thứ tự trả về theo một thứ tự nghiệp vụ cố định.

### 8.3. Chạy query khai báo trong DAO

Với những phiên bản Android Studio hỗ trợ, khi mở code DAO, bạn có thể thấy hành động **Run SQLite statement in Database Inspector** cạnh một phương thức **@Query**. IDE có thể hỏi giá trị bind parameter và database cần chạy.

Ví dụ:

~~~kotlin
@Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
suspend fun findNote(id: Long): NoteEntity?
~~~

Khi nhập **id = 42**, kết quả SQL tương ứng giúp đối chiếu cùng điều kiện với DAO. Tính năng gutter action này thuận tiện nhưng không bắt buộc; nếu giao diện IDE khác phiên bản, bạn vẫn có thể nhập SELECT tương đương trong **New Query**.

### 8.4. Chỉnh sửa bằng Inspector là thay đổi dữ liệu thật

Khi Live updates đang tắt và phiên Inspector đang kết nối live, bạn có thể chỉnh sửa ô hoặc dùng SQL ghi:

~~~sql
UPDATE notes
SET body = 'Được sửa trực tiếp từ Inspector'
WHERE id = 42;
~~~

Trong ứng dụng có Room Flow đang quan sát bảng, thay đổi này có thể khiến UI cập nhật khi Room nhận được tín hiệu invalidation phù hợp. Tuy nhiên, **đây là thao tác debug đã thay đổi SQLite thật**, không phải phản hồi do nút **Sửa #42** của ứng dụng tạo ra.

Để kiểm thử riêng quy trình lưu của app, **không dùng UPDATE trực tiếp trong Inspector giữa hai mốc** rồi gán thay đổi đó cho DAO. Nếu thử chỉnh sửa thủ công, hãy đánh dấu một nhánh thử riêng, sau đó khôi phục trạng thái dữ liệu có kiểm soát trước khi tiếp tục.

**Cảnh báo:** Inspector có thể chấp nhận các câu lệnh ghi như INSERT, UPDATE, DELETE. Không chạy truy vấn thay đổi trên database thực chứa dữ liệu cá nhân hoặc trên một môi trường không được phép chỉnh sửa. Dùng bản debug và dữ liệu giả.

## 9. Transaction và trạng thái “trước commit”

Một thay đổi SQLite không nhất thiết hiển thị cho mọi truy vấn ngay thời điểm code bắt đầu thao tác. **Transaction** có thể chứa nhiều câu lệnh rồi mới commit; chỉ các thay đổi đã commit và phù hợp khả năng cô lập mới là trạng thái ổn định cho việc so sánh từ một kết nối khác.

Ví dụ ứng dụng cần cập nhật cả nội dung ghi chú và nhật ký thao tác:

~~~text
BEGIN TRANSACTION
    UPDATE notes SET body = 'Phiên bản 2' WHERE id = 42
    INSERT INTO change_log (...)
COMMIT
~~~

Nếu commit thành công, hai thay đổi phải được quan sát như một đơn vị nghiệp vụ. Nếu lỗi khiến transaction rollback, không nên có tình huống ghi chú đổi nội dung nhưng dòng nhật ký bắt buộc lại bị mất.

### 9.1. @Transaction trong Room

Với trường hợp cần phối hợp nhiều DAO statement, có thể định nghĩa một hàm transaction tại tầng database/repository thích hợp. Ví dụ ý tưởng:

~~~kotlin
@Dao
interface NoteWriteDao {
    @Query(
        "UPDATE notes SET body = :body, " +
            "updatedAtMillis = :now WHERE id = :id"
    )
    suspend fun updateBody(
        id: Long,
        body: String,
        now: Long
    ): Int

    @Query(
        "INSERT INTO change_log(noteId, kind) " +
            "VALUES (:id, 'EDIT')"
    )
    suspend fun insertChangeLog(id: Long)

    @Transaction
    suspend fun updateAndLog(
        id: Long,
        body: String,
        now: Long
    ): Boolean {
        val changed = updateBody(id, body, now)
        if (changed != 1) return false
        insertChangeLog(id)
        return true
    }
}
~~~

**Đây là mẫu triển khai riêng cho một schema mở rộng**, cần tạo bảng **change_log** và khai báo @Database chứa entity tương ứng; không thể chạy trực tiếp với schema demo chỉ có bảng notes. Cần import **@Dao**, **@Query** và **@Transaction** của Room. Trong sản phẩm, việc transaction được hỗ trợ và proxy Room gọi đúng implementation phải tuân theo cấu trúc DAO/phiên bản Room đang dùng.

**Điều cần đối chiếu bằng Inspector:** sau commit, SELECT của **notes** và **change_log** phải nhất quán theo cùng ID. Nếu một thao tác trả lỗi và rollback, cả hai bảng không được phản ánh một nửa công việc. Muốn test rollback, dùng fault injection hoặc test repository với exception có chủ đích, thay vì thao tác xóa tùy tiện dữ liệu thật.

### 9.2. Room Flow không phải dòng sự kiện cho mỗi câu SQL

Flow quan sát bảng có thể phát lại khi bảng thay đổi. Nhưng không nên dùng số lần collect hoặc số lần recompose để suy ra chính xác số câu SQL đã chạy. Room có thể chạy lại query khi bảng bị invalidated, kể cả thay đổi xảy ra trên một hàng **không nằm trong kết quả**; các cơ chế gom/hủy/loại giá trị trùng còn có thể làm số lần UI render khác số lần ghi.

~~~text
Một giao dịch INSERT/UPDATE trong SQLite
            │
            ▼
Room phát hiện bảng thay đổi
            │
            ▼
Flow query được chạy lại theo cơ chế Room
            │
            ▼
ViewModel StateFlow có giá trị mới
            │
            ▼
Compose có thể recompose
~~~

Vì thế, khi muốn xác nhận **có đúng một bản ghi id=42**, hãy chạy **COUNT** và **SELECT theo ID**, không đếm số lần composable được gọi.

### 9.3. WAL và file dữ liệu trên đĩa

SQLite có thể dùng **Write-Ahead Logging (WAL)**. Khi cơ chế này được dùng, thay đổi đã commit có thể tạm nằm trong file **-wal** trước khi checkpoint về file database chính. Điều đó không có nghĩa thay đổi chưa được commit.

**Không mở riêng file .db trong một công cụ khác rồi kết luận dữ liệu mất chỉ vì chưa thấy những thay đổi trong file chính**, nhất là nếu bỏ qua WAL hoặc sao chép file khi app còn ghi.

Database Inspector kết nối với dữ liệu SQLite đang chạy và có thể truy vấn trạng thái đã commit phù hợp; bạn không cần tự xóa file **-wal** hay chạy checkpoint chỉ để xem nội dung sau lưu. Việc xóa file .db/-wal/-shm bằng tay khi app đang chạy có thể gây hỏng dữ liệu hoặc hành vi không xác định.

## 10. Khi Database Inspector không thấy dữ liệu mong đợi

Một lỗi quan sát không nhất thiết đồng nghĩa bug Room. Hãy kiểm tra có hệ thống:

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Không thấy Database Inspector | Đang xem sai tool window hoặc giao diện IDE khác phiên bản. | Mở **View → Tool Windows → App Inspection**, chọn tab Database Inspector. |
| Không thấy process | App chưa chạy, thiết bị không kết nối hoặc sai target. | Run đúng debug variant trên thiết bị/emulator, chọn lại app process. |
| Không thấy database | Room chưa mở kết nối, nhầm DB name, app dùng SQLite library không được hỗ trợ. | Kích hoạt DAO read, kiểm tra tên **inspector_demo.db** và điều kiện API 26+. |
| Bảng rỗng dù UI có text | TextField hiển thị bản nháp; chưa nhấn lưu hoặc DAO chưa commit. | Chạy SELECT sau khi lệnh lưu hoàn tất; kiểm tra status và exception. |
| Bảng vẫn chứa dữ liệu cũ | Live updates tắt, đang nhìn tab query cũ, hoặc đang ở **offline mode**. | Refresh table/Run lại query; kiểm tra process có nhãn **[DETACHED]** không. |
| Có hàng nhưng UI không cập nhật | Flow chưa được collect khi màn hình đang STARTED, UI dùng bản nháp hoặc khác DB. | Kiểm tra DAO observe, ViewModel state và lifecycle collection. |
| Chỉnh sửa từ Inspector nhưng app không đổi | App không quan sát Room Flow/LiveData hoặc quan sát bảng khác. | Thử một SELECT từ DAO, kiểm tra chính sách quan sát, không chỉ dựa vào UI. |
| Có hai hàng trông giống nhau | Hai ID khác nhau, INSERT nhiều lần hoặc nguồn dữ liệu khác. | SELECT id, title, body, COUNT với điều kiện đúng; không dựa vào nội dung giống nhau. |
| UPDATE không đổi hàng | WHERE chọn ID không tồn tại, sai database hoặc transaction rollback. | Kiểm tra số hàng ảnh hưởng; tìm theo id; đọc lỗi DAO. |
| Dữ liệu “mất” sau cài lại | Xóa dữ liệu app, uninstall hoặc destructive migration. | Kiểm tra quy trình cài đặt/migration; đừng xóa dữ liệu thật để thử. |
| Kết quả khác giữa hai máy | Hai emulator/database local độc lập. | So sánh cùng thiết bị, cùng application ID và cùng dữ liệu đầu vào. |

### 10.1. Database Inspector ở offline mode

Theo tài liệu Android Studio, Inspector có thể cho phép xem một **snapshot đã tải** khi process mất kết nối, với tên tiến trình hiển thị **[DETACHED]** trong những cấu hình được hỗ trợ. Ở chế độ này, kết quả không còn là trạng thái live và việc sửa dữ liệu bị hạn chế.

Nếu app đã bị kết thúc nhưng tab Inspector vẫn hiển thị một hàng, **không được coi đó là bằng chứng app mới vừa lưu**. Khởi động lại đúng tiến trình, kết nối lại và chạy SELECT để đối chiếu trạng thái hiện tại.

### 10.2. Keep database connections open

Database Inspector có tùy chọn **Keep database connections open** giúp giữ kết nối phục vụ debug khi ứng dụng thường mở/đóng DB. Tùy chọn này có thể hỗ trợ việc inspect, nhưng **không phải cơ chế lưu dữ liệu của ứng dụng** và có thể làm hành vi tài nguyên khác với chạy thông thường.

Nếu bạn chỉ kiểm tra bằng cách bật một chế độ giữ kết nối đặc biệt, hãy thử lại với cấu hình chạy thông thường khi có nghi ngờ liên quan tới lifecycle hoặc đóng database.

### 10.3. Debugger, emulator và phiên bản Android

Một số phiên bản emulator/Android Studio có vấn đề riêng khi gắn Database Inspector; tài liệu Android Developers từng ghi nhận trường hợp liên quan emulator Android 11. Nếu gặp crash hoặc Inspector không thể attach, hãy kiểm tra phiên bản IDE/emulator và tài liệu chính thức, thử thiết bị/AVD phù hợp trước khi quy kết cho DAO.

**Giới hạn công cụ:** Inspector hoạt động với SQLite được hệ điều hành Android cung cấp trên API 26+, không phải mọi SQLite engine được đóng gói riêng. Nếu ứng dụng sử dụng một thư viện mã hóa database hoặc cơ chế lưu trữ khác không tương thích, cần công cụ debug riêng hoặc DAO readback/test thay thế.

## 11. Phối hợp Inspector với ViewModel, Flow và đồng bộ ngoại tuyến

Một ứng dụng ghi chú thật không chỉ có thao tác tạo rồi sửa một hàng. Dữ liệu có thể được nhập khi offline, chuyển sang Room trước, rồi được WorkManager gửi tới server sau.

~~~text
Người dùng bấm Lưu khi offline
             │
             ▼
ViewModel → Repository
             │
             ▼
Room transaction commit
             │
             ├── Inspector thấy hàng, syncState=PENDING
             │
             └── Room Flow → UI thấy ghi chú đã lưu local
             │
             ▼
WorkManager chờ có mạng
             │
             ▼
API xác nhận đồng bộ thành công
             │
             ▼
Repository UPDATE syncState=SYNCED trong Room
             │
             ├── Inspector thấy SYNCED
             └── Flow → UI cập nhật trạng thái
~~~

**Hai thời điểm khác nhau:**

1. **Local save complete:** Room đã commit bản ghi; người dùng có thể mở lại ghi chú trên thiết bị ngay cả khi offline.
2. **Remote sync complete:** Server xác nhận kết quả theo hợp đồng; repository cập nhật trạng thái đồng bộ hoặc version remote trong Room.

Với một màn hình thực tế, nên biểu diễn hai thông tin này tách biệt, ví dụ **“Đã lưu trên thiết bị; đang chờ đồng bộ”** và sau đó **“Đã đồng bộ”**. Một dòng status đơn giản không được che giấu trạng thái mạng chưa rõ.

### 11.1. Khi API timeout sau khi server đã xử lý

Một request đồng bộ có thể được server xử lý thành công nhưng response bị mất trên mạng. WorkManager có thể retry; nếu đây là lệnh **tạo mới trên server**, cần hợp đồng **commandId/Idempotency-Key** để tránh tạo trùng.

**Database Inspector chỉ chứng minh trạng thái local**. Nếu bảng có **syncState=PENDING**, đó có thể là lệnh chưa gửi, đang gửi hoặc chưa nhận được xác nhận cuối; không suy ra server chưa làm gì. Sau khi đối soát được kết quả, repository cập nhật Room theo đúng trạng thái server.

### 11.2. Phân biệt UI state và database state khi xoay màn hình

Khi xoay, Activity/Compose có thể được tạo lại, nhưng Room database và dữ liệu đã commit không bị xóa chỉ vì thay đổi cấu hình. ViewModel có thể sống qua rotation và Room Flow phát dữ liệu hiện tại cho collector mới.

Để kiểm tra:

1. Tạo ghi chú #42 và xác minh bằng SELECT.
2. Xoay thiết bị dọc → ngang → dọc.
3. Không nhấn Tạo lại. Run SELECT lần nữa.
4. Xác minh chỉ một hàng id=42, không có thao tác ghi mới do composition được tạo lại.
5. Trong UI, ghi chú vẫn xuất hiện từ Room; nếu màn hình khôi phục sai nhưng Inspector đúng, lỗi có thể nằm ở ViewModel, UI state hoặc lifecycle collection.

**Không gọi dao.insert() trong thân hàm @Composable.** Recomposition không phải sự kiện người dùng yêu cầu lưu lần hai.

### 11.3. Dữ liệu phát lại từ Room Flow không đồng nghĩa INSERT chạy lại

Flow truy vấn Room có thể phát giá trị khi collector mới bắt đầu hoặc khi bảng bị thay đổi. Điều này là hành vi quan sát state. Nếu cứ mỗi lần Flow emit là gọi insert/update, bạn có thể tạo vòng lặp thay đổi dữ liệu không cần thiết.

**Thiết kế đúng:** **UI gửi sự kiện lưu → ViewModel/Repository gọi DAO → Room Flow cập nhật UI**. Không biến phần hiển thị state thành nguồn phát lệnh ghi mới.

## 12. Kiểm chứng bằng DAO readback và kiểm thử tự động

Database Inspector hữu ích vì nó cho lập trình viên **nhìn trực tiếp** dữ liệu trong app debug. Nhưng kiểm thử hồi quy cần chạy lại được trên CI và không phụ thuộc thao tác nhấp thủ công.

### 12.1. Đọc lại bằng DAO sau mỗi thao tác

DAO ở mục 5 đã có:

~~~kotlin
@Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
suspend fun findNote(id: Long): NoteEntity?
~~~

Trong một bài test, bạn có thể kiểm tra:

~~~kotlin
dao.insert(
    NoteEntity(
        id = 42L,
        title = "Ghi chú kiểm tra",
        body = "Phiên bản 1",
        updatedAtMillis = 1000L,
        syncState = "PENDING"
    )
)
check(dao.findNote(42L)?.body == "Phiên bản 1")

check(
    dao.updateNote(
        id = 42L,
        title = "Ghi chú kiểm tra",
        body = "Phiên bản 2",
        updatedAtMillis = 2000L
    ) == 1
)
check(dao.findNote(42L)?.body == "Phiên bản 2")
~~~

Đây là **đoạn thân test** giả định có **dao** và đang chạy trong coroutine thích hợp; không phải một hàm độc lập có thể chạy trong Activity main thread. Kết hợp với một database kiểm thử để tránh thao tác lên dữ liệu production.

### 12.2. Ví dụ instrumented test với database trong bộ nhớ

~~~kotlin
package com.example.roominspect

import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import android.content.Context
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteDaoTest {

    @Test
    fun insertUpdateDelete_producesExpectedRows() = runTest {
        val context = ApplicationProvider
            .getApplicationContext<Context>()

        val db = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()

        try {
            val dao = db.noteDao()
            assertNull(dao.findNote(42L))

            dao.insert(
                NoteEntity(
                    id = 42L,
                    title = "Ghi chú kiểm tra",
                    body = "Phiên bản 1",
                    updatedAtMillis = 1000L
                )
            )
            assertEquals("Phiên bản 1", dao.findNote(42L)?.body)

            val changed = dao.updateNote(
                42L, "Ghi chú kiểm tra", "Phiên bản 2", 2000L
            )
            assertEquals(1, changed)
            assertEquals("Phiên bản 2", dao.findNote(42L)?.body)

            val marked = dao.markSyncedForDemo(42L)
            assertEquals(1, marked)
            assertEquals("SYNCED", dao.findNote(42L)?.syncState)

            val deleted = dao.deleteById(42L)
            assertEquals(1, deleted)
            assertNull(dao.findNote(42L))
        } finally {
            db.close()
        }
    }
}
~~~

Ví dụ yêu cầu **androidTest** và các dependency AndroidX Test, JUnit, Room, Kotlin Coroutines Test tương thích. Cấu hình test runner và Kotlin/compiler của dự án phải được thiết lập trước khi chạy. Chưa có kết quả thử nghiệm nào được khẳng định cho mã trong bài.

**Rất quan trọng:** Database được tạo bằng **inMemoryDatabaseBuilder** chỉ phục vụ bài test và không tạo file **inspector_demo.db** như app demo. Không tìm bảng của test in-memory trong Inspector của process ứng dụng rồi kết luận test không lưu. Để kiểm thử trực tiếp bằng Database Inspector, dùng bản app debug với **databaseBuilder** tạo file như mục 5.

### 12.3. Vì sao cần cả kiểm thử tự động lẫn Inspector?

| Công cụ | Điểm mạnh | Điểm giới hạn |
| --- | --- | --- |
| **DAO test** | Có thể chạy lại nhiều lần, kiểm tra assertions, transaction, lỗi và dữ liệu có kiểm soát. | Không tự cho thấy màn hình app đang dùng đúng database/process. |
| **Database Inspector** | Xem trực tiếp SQLite của app đang chạy; kiểm tra schema, hàng và SQL thủ công. | Thao tác bằng tay, phụ thuộc môi trường debug, không phải test CI. |
| **Compose UI test** | Xác minh nút, TextField, trạng thái và thao tác người dùng. | Nếu chỉ kiểm tra Text trên UI, chưa chứng minh dữ liệu đã commit. |
| **End-to-end test với API** | Kiểm tra đường đi từ local save tới backend và sync. | Phức tạp hơn, cần mạng/server test và dữ liệu tách biệt. |

Một quy trình chất lượng thường phối hợp các tầng: **DAO test bảo vệ hành vi lưu**, **UI test bảo vệ thao tác**, **Inspector giúp tìm nguyên nhân khi debug**, và **integration test xác nhận luồng offline/sync**.

## 13. Mẫu biên bản đối chiếu trước/sau lưu

Khi thực hành, điền bảng dưới đây bằng **số liệu thực sự quan sát được**, không dùng số đo giả:

| Mốc | Thời điểm quan sát | SQL đã chạy | COUNT id=42 | body đọc được | syncState | Khớp kỳ vọng? |
| --- | --- | --- | ---: | --- | --- | --- |
| S0 | Trước khi bấm Tạo | SELECT theo id=42 | … | … | … | … |
| S1 | Sau khi INSERT hoàn tất | Cùng SELECT | … | … | … | … |
| S2 | Sau khi UPDATE hoàn tất | Cùng SELECT | … | … | … | … |
| S3 | Sau khi đổi state mô phỏng | Cùng SELECT | … | … | … | … |
| S4 | Sau khi DELETE hoàn tất | Cùng SELECT | … | … | … | … |

Ngoài các ô dữ liệu, ghi **tên process**, **tên database**, **ID thiết bị/AVD**, **phiên bản Android**, **phiên bản ứng dụng debug** và **cách làm mới dữ liệu trong Inspector**. Những thông tin đó giúp tái hiện kết quả khi hai người kiểm thử quan sát khác nhau.

Nếu dùng ảnh chụp:

- Chụp kèm tên database và kết quả query thích hợp.
- Không để lộ dữ liệu người dùng thật, email/token, thông tin tài khoản hoặc khóa API.
- Đặt tên ảnh theo mốc **S0–S4** để không đảo lẫn ảnh trước/sau.
- Không chỉnh sửa bằng chứng theo cách làm thay đổi số hàng hoặc giá trị được báo cáo.

**Không bắt buộc phải xuất toàn bộ database** để báo cáo lỗi một ghi chú. Một vài truy vấn chọn cột cần thiết thường giảm rủi ro lộ dữ liệu và dễ kiểm tra hơn.

## 14. Tình huống chẩn đoán thường gặp

### Trường hợp A — UI nói “Đã lưu” nhưng Inspector vẫn 0 hàng

Hãy kiểm tra theo thứ tự:

1. Có đang xem đúng **inspector_demo.db** của tiến trình vừa nhấn Lưu không?
2. Có dùng cùng **id = 42** trong SQL, DAO và UI không?
3. Có vừa **Run lại SELECT** hoặc Refresh table chưa?
4. DAO **insert** có trả thành công hay ném exception vì trùng khóa/migration?
5. Code UI có đặt “Đã lưu” **trước khi** gọi DAO hoặc trước khi chờ DAO hoàn tất không?
6. Có transaction bị rollback hoặc dữ liệu bị một thao tác khác xóa ngay sau đó không?

Nếu tất cả đều đúng mà không có hàng, hãy dùng debugger/test để xác định câu DAO thực sự chạy. **Không sửa tay một hàng trong Inspector để “chứng minh” app đã lưu**.

### Trường hợp B — Inspector thấy body mới nhưng Compose vẫn hiện body cũ

Khả năng tầng lưu đã làm đúng, nhưng màn hình đang hiển thị bản nháp hoặc StateFlow khác:

- UI có dùng **Room Flow** hay chỉ dùng một biến **remember** không cập nhật từ repository?
- Collector có chạy khi lifecycle STARTED không?
- ViewModel có đọc đúng **noteId** không?
- Có một cache riêng chưa được invalidated hoặc bị gắn sai account không?
- Có đang lấy UI state từ hai nguồn dữ liệu khác nhau, một từ local và một từ network không?

Trong trường hợp này, câu hỏi cần debug chuyển từ **“có lưu không?”** sang **“vì sao UI không quan sát dữ liệu đã lưu?”**.

### Trường hợp C — Nhấn Tạo hai lần nhưng chỉ có một hàng

Trong demo, khóa chính id=42 và INSERT ABORT khiến lần tạo thứ hai **không tạo thêm hàng id=42**. Đây là ràng buộc đúng của bảng, nhưng không chứng minh rằng ứng dụng đã **chặn lệnh nghiệp vụ trùng** trên server.

Trong hệ thống tạo ghi chú có ID do server tự cấp, hai request POST có thể tạo **hai ghi chú với hai ID khác nhau** nếu thiếu cơ chế idempotency. Vì vậy, hãy phân biệt **khóa chính Room** với **khóa chống thực hiện trùng cho lệnh API**.

### Trường hợp D — UI thay đổi trạng thái thành SYNCED nhưng server chưa có ghi chú

Nếu bạn đã bấm nút **Đánh dấu SYNCED (mô phỏng)** trong demo, hành vi này là **có chủ ý để luyện Inspector**, không có gọi mạng. Trong ứng dụng thật, việc đặt SYNCED trước khi API xác nhận là lỗi nghiệp vụ.

Đối chiếu đúng cần hai nguồn: **trạng thái Room local** và **kết quả API/backend**. Không lấy một giá trị text trong SQLite làm bằng chứng cho hành động ở hệ thống khác.

### Trường hợp E — UPDATE trả 0 nhưng UI báo thành công

Nguyên nhân có thể là thao tác sửa chạy trước khi tạo hoặc WHERE dùng sai id. Với DAO trả **Int**, phân biệt:

~~~kotlin
val rows = dao.updateNote(
    id = 42L,
    title = "Ghi chú kiểm tra",
    body = "Phiên bản 2",
    updatedAtMillis = System.currentTimeMillis()
)

val resultText = if (rows == 1) {
    "Đã sửa ghi chú 42."
} else {
    "Không tìm thấy ghi chú 42 để sửa."
}
~~~

Không gọi **update** thành công chỉ vì không có exception; số hàng bị tác động còn là một tín hiệu nghiệp vụ quan trọng.

## 15. Những sai lầm cần tránh khi dùng Database Inspector

### Sai lầm 1 — Xem TextField như bằng chứng lưu dữ liệu

Một bản nháp hiện trong TextField có thể chỉ nằm trong Compose hoặc ViewModel. **Cách sửa:** kiểm tra hàng trong Room sau khi DAO hoàn tất, và nếu cần dùng DAO readback.

### Sai lầm 2 — Chỉ nhìn một tab query đã chạy từ trước

Kết quả SELECT cũ không tự chứng minh trạng thái hiện tại. **Cách sửa:** Run lại cùng SQL sau thao tác hoặc làm mới bảng đúng cách.

### Sai lầm 3 — Chọn nhầm database hoặc tiến trình

Ứng dụng có thể có nhiều DB, nhiều build variant, nhiều thiết bị; một bảng cùng tên chưa chắc là đúng. **Cách sửa:** ghi nhận package/process, device và file DB ở mỗi lượt thử.

### Sai lầm 4 — Sửa dữ liệu trực tiếp trong Inspector rồi gán cho app

UPDATE từ Inspector cũng là ghi SQLite. **Cách sửa:** phân biệt dữ liệu do app tạo và dữ liệu được sửa trực tiếp bằng công cụ. Thiết lập lại dữ liệu giả trước khi chạy ca test khác.

### Sai lầm 5 — Bỏ qua số hàng bị tác động

UPDATE/DELETE trả 0 hàng nhưng code vẫn báo “Đã sửa/đã xóa”. **Cách sửa:** dùng kết quả affected rows và truy vấn SELECT theo khóa chính.

### Sai lầm 6 — Bỏ qua transaction và rollback

Lệnh bắt đầu không đồng nghĩa đã commit. **Cách sửa:** chỉ đối chiếu sau khi thao tác hoàn tất và kiểm tra tính nhất quán giữa các bảng nếu một nghiệp vụ sửa nhiều bảng.

### Sai lầm 7 — Đánh đồng local save và remote sync

Một hàng PENDING trong Room có thể đã lưu cục bộ thành công nhưng chưa được server xác nhận. **Cách sửa:** biểu diễn rõ hai trạng thái; xác minh remote qua API/kết quả đối soát.

### Sai lầm 8 — Nghĩ rằng mỗi lần Flow emit là một lần INSERT

Flow có thể phát lại state hoặc chạy lại query do invalidation. **Cách sửa:** dùng COUNT/SELECT và kiểm tra vị trí gọi DAO, không đếm số lần UI recompose.

### Sai lầm 9 — Xóa dữ liệu ứng dụng để “làm sạch lỗi”

Xóa app data hoặc dùng migration phá hủy có thể che khuất bug thật và làm mất dữ liệu người dùng. **Cách sửa:** thiết lập fixture thử bằng ID/SQL có kiểm soát; chỉ reset toàn bộ trên thiết bị test và khi biết chắc dữ liệu có thể xóa.

### Sai lầm 10 — Sao chép file .db khi còn WAL rồi tưởng đã đủ

SQLite có thể giữ phần dữ liệu commit trong WAL trước checkpoint. **Cách sửa:** dùng kết nối SQLite hợp lệ/Inspector hoặc phương án backup được hỗ trợ; không tự xóa file WAL.

### Sai lầm 11 — Dùng database in-memory của test để tìm file trên thiết bị

Database tạo bởi inMemoryDatabaseBuilder không có file như databaseBuilder. **Cách sửa:** phân biệt test in-memory với app demo lưu **inspector_demo.db**.

### Sai lầm 12 — Chụp toàn bộ bảng chứa thông tin nhạy cảm

Log, ảnh hoặc export DB có thể chứa nội dung ghi chú cá nhân. **Cách sửa:** tạo dữ liệu mẫu, chỉ chọn cột cần thiết và xử lý ảnh/DB export theo chính sách riêng tư của dự án.

## 16. Bài tập thực hành

### Bài 1 — Xây dựng chứng cứ trước và sau INSERT

Với database **inspector_demo.db**, bảng **notes** và id=42:

1. Viết hai câu SELECT: một câu lấy toàn bộ trường của ghi chú 42, một câu đếm số hàng theo id.
2. Chạy trước khi bấm Tạo, ghi kết quả.
3. Bấm **Tạo ghi chú #42**, chờ DAO hoàn tất, Run lại cùng SQL.
4. Giải thích vì sao nội dung hiện ở TextField hoặc dòng “Đã lưu” chưa thay thế được bước xác minh trong Inspector.

### Bài 2 — UPDATE có thực sự thay đổi đúng hàng?

Trước thao tác, Inspector cho:

~~~text
id=42, title="Ghi chú kiểm tra",
body="Phiên bản 1", syncState="PENDING"
~~~

Người dùng bấm **Sửa ghi chú #42**. Hãy lập bảng các cột phải giữ nguyên và phải thay đổi. Nếu **updatedAtMillis** không tăng nhưng body đã thành **Phiên bản 2**, có thể khẳng định UPDATE không chạy không? Giải thích.

### Bài 3 — So sánh hai ảnh khi Live updates tắt

Ảnh A của Inspector được chụp trước INSERT, có 0 hàng. Sau khi app lưu, ảnh B vẫn là tab A cũ và cũng hiển thị 0 hàng. Trong khi đó, DAO **findNote(42L)** trả về bản ghi vừa tạo.

Hãy xác định ít nhất ba việc nên kiểm tra trước khi kết luận Room ghi sai. Nêu cách làm mới dữ liệu và phân biệt snapshot với trạng thái live.

### Bài 4 — Kiểm tra tác động của transaction

Một thao tác sửa ghi chú cần vừa UPDATE bảng **notes** vừa INSERT vào bảng **change_log**. Nếu ghi change_log thất bại:

1. Có nên giữ kết quả UPDATE notes không?
2. Cần dùng cơ chế nào trong Room để bảo vệ tính nguyên tử?
3. Trong Inspector, bạn sẽ dùng những truy vấn nào để kiểm tra cả hai bảng sau commit hoặc rollback?

### Bài 5 — Offline-first

Người dùng nhập ghi chú khi không có mạng. Room đã có hàng:

~~~text
id=42, body="Phiên bản 2", syncState="PENDING"
~~~

WorkManager đang chờ mạng. Hãy cho biết:

1. Có thể nói “đã lưu trên thiết bị” không?
2. Có thể nói “đã đồng bộ với server” không?
3. Khi server trả thành công, repository nên cập nhật gì?
4. Nếu HTTP timeout sau khi server có thể đã xử lý, có nên tự tạo lệnh mới không?

### Bài 6 — Phân biệt bug UI và bug lưu dữ liệu

Sau khi bấm Tạo, Inspector có đúng một hàng id=42, body **Phiên bản 1**, nhưng Compose vẫn hiện **“Chưa có ghi chú”**. Hãy liệt kê các nơi cần kiểm tra trong đường đi **DAO Flow → ViewModel → collectAsStateWithLifecycle → Compose**.

### Bài 7 — Khóa chính và bản ghi giống nhau

Sau khi một người dùng nhấn Tạo nhiều lần, Inspector có:

~~~text
id=42, title="Ghi chú kiểm tra"
id=43, title="Ghi chú kiểm tra"
~~~

Có vi phạm khóa chính không? Đây có phải hai hàng riêng biệt không? Để tránh hai lệnh tạo ghi chú trên server do retry timeout, chỉ dùng khóa chính local có đủ không?

### Bài 8 — Viết kế hoạch kiểm thử đầy đủ

Thiết kế một kế hoạch sử dụng Database Inspector cho ứng dụng sổ tay có:

- Room lưu ghi chú và một bảng lệnh đồng bộ.
- Compose hiển thị danh sách ghi chú.
- ViewModel giữ state tải/lưu.
- WorkManager gửi lệnh qua API khi có mạng.

Yêu cầu kế hoạch có **mốc trước và sau**, **SQL kiểm tra**, **trạng thái lỗi mạng**, **thời điểm commit**, **cách phân biệt local/remote**, **bảo vệ dữ liệu cá nhân** và **ít nhất một kiểm thử xoay màn hình**.

### Gợi ý tự đối chiếu

- **Bài 1:** dùng SELECT với WHERE id=42 và COUNT id=42. Trước INSERT phải xác lập S0; sau INSERT phải có một hàng với các cột theo dữ liệu mẫu. UI state không thay thế dữ liệu đã commit.
- **Bài 2:** id/title giữ nguyên; body đổi sang Phiên bản 2; syncState thành PENDING. Timestamp có thể bằng nhau khi hai thao tác diễn ra rất sát hoặc đồng hồ không tiến theo giả định; xác nhận bằng body/affected rows và kết quả readback.
- **Bài 3:** Run lại SELECT hoặc Refresh table; kiểm tra Live updates, offline mode **[DETACHED]**, đúng process, DB và thiết bị. DAO readback trả bản ghi là bằng chứng đáng chú ý rằng tab đang xem có thể là snapshot cũ.
- **Bài 4:** nếu hai thay đổi là một đơn vị nghiệp vụ thì rollback cả hai khi một phần thất bại; dùng transaction của Room. Inspector kiểm tra bản ghi trong notes và change_log theo noteId trước/sau cùng một mốc commit.
- **Bài 5:** local save có thể thành công và vẫn PENDING; chưa được báo remote synced. Sau xác nhận server, cập nhật trạng thái/remote version phù hợp vào Room. Timeout không chứng minh server chưa commit; retry theo contract commandId/idempotency.
- **Bài 6:** kiểm tra DAO observeNote(42), Room Flow emission, ViewModel stateIn scope và UI collection theo lifecycle; không sửa thẳng SQLite chỉ để UI hiện đúng.
- **Bài 7:** hai ID khác nhau không vi phạm primary key, dù title giống nhau. Server cần cơ chế idempotency cho cùng lệnh API; khóa chính cục bộ không thay thế hợp đồng đó.
- **Bài 8:** cần SQL cố định và ảnh/biên bản S0–S4, kiểm tra cả bảng dữ liệu và outbox nếu có; chỉ coi SYNCED là remote success sau xác nhận API, và loại bỏ dữ liệu nhạy cảm khỏi báo cáo.

## 17. Checklist trước khi kết luận thao tác lưu đã đúng

- [ ] Chạy **đúng bản debug** trên thiết bị/emulator hỗ trợ Inspector (API 26+ và SQLite phù hợp).
- [ ] Chọn **đúng process**, **đúng database** và **đúng bảng**.
- [ ] Ghi rõ **khóa chính/WHERE** trước khi chạy SQL.
- [ ] Có kết quả **SELECT/COUNT trước thao tác** để làm mốc.
- [ ] Thao tác tạo/sửa/xóa được kích hoạt qua ứng dụng, không phải chỉnh tay từ Inspector.
- [ ] Chờ DAO hoàn tất và kiểm tra lỗi/affected rows.
- [ ] **Refresh table hoặc Run lại query** sau thao tác.
- [ ] Xác nhận các cột kỳ vọng và các cột không nên thay đổi.
- [ ] Kiểm tra **transaction/rollback** khi nghiệp vụ có nhiều bước.
- [ ] Không suy luận số lần ghi từ số lần Flow emit hoặc Compose recompose.
- [ ] Kiểm tra Room/Flow UI có phản ánh dữ liệu đã commit.
- [ ] Phân biệt **PENDING cục bộ** với **SYNCED được server xác nhận**.
- [ ] Xác minh xoay màn hình hoặc mở lại không tự sinh lệnh lưu trùng.
- [ ] Không phá hủy dữ liệu người dùng để sửa môi trường test.
- [ ] Không để lộ dữ liệu cá nhân trong log, ảnh hoặc file export.
- [ ] Có DAO/instrumented test cho các trường hợp INSERT/UPDATE/DELETE ngoài bước kiểm tra thủ công.

## 18. Tài liệu tham khảo chính thức

- **Android Developers – Debug your database with the Database Inspector:** https://developer.android.com/studio/inspect/database
- **Android Developers – Write asynchronous DAO queries:** https://developer.android.com/training/data-storage/room/async-queries
- **Android Developers – Persist data with Room (Compose codelab):** https://developer.android.com/codelabs/basic-android-kotlin-compose-persisting-data-room

Hướng dẫn thao tác và tên nút ở Android Studio có thể thay đổi theo phiên bản. Khi vị trí UI khác với mô tả, đối chiếu tài liệu Android Developers hiện hành; nguyên tắc kiểm tra bằng **cùng SELECT trước/sau commit** và phân biệt nguồn dữ liệu vẫn giữ nguyên.

## 19. Ghi nhớ

**Database Inspector giúp trả lời một câu hỏi cụ thể: SQLite của ứng dụng đang giữ dữ liệu gì tại thời điểm kiểm tra?** Khi kiểm thử Room, hãy bắt đầu bằng một trạng thái xác định, truy vấn theo khóa chính, kích hoạt thao tác qua app, chờ DAO hoàn tất và chạy lại **cùng truy vấn**. Đối chiếu số hàng và giá trị cột để phân biệt lỗi lưu dữ liệu với lỗi trình bày UI.

Trong ứng dụng Kotlin và Jetpack Compose, **ViewModel/StateFlow** cung cấp trạng thái cho màn hình, **Room/Flow** lưu và phát dữ liệu cục bộ, còn **WorkManager** có thể xử lý đồng bộ khi ngoại tuyến. **Đã lưu cục bộ không đồng nghĩa đã lên server**; việc xác minh trạng thái cần đúng tầng. Hãy kết hợp Inspector, DAO readback, kiểm thử transaction và test tự động để bảo đảm ứng dụng đáng tin cậy trước khi đo hiệu năng và phát hành qua Google Play.
