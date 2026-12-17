# Truyền dependency để thay nguồn thật bằng nguồn giả

Khi phát triển ứng dụng Android bằng **Kotlin và Jetpack Compose**, một màn hình ghi chú thường cần đọc, tạo và ghim dữ liệu thông qua repository. Trong sản phẩm, repository có thể dựa vào **Room**, kết hợp đồng bộ nền bằng **WorkManager** và một API mạng. Nhưng nếu `ViewModel` trực tiếp tạo Room database, mọi bài kiểm thử logic màn hình cũng sẽ phụ thuộc vào database và môi trường Android thật. Điều đó làm kiểm thử chậm, khó điều khiển tình huống lỗi và khó xác định nguyên nhân khi test thất bại.

**Dependency injection (DI — truyền đối tượng phụ thuộc)** giải quyết vấn đề bằng cách cho thành phần nhận thứ nó cần từ bên ngoài, thay vì tự tạo ra hoặc tìm trong một biến toàn cục. Khi phụ thuộc vào **hợp đồng** (interface), cùng một `NotesViewModel` có thể nhận `RoomNotesRepository` trong ứng dụng thật và nhận `FakeNotesRepository` trong unit test. Bài thuộc chương **Kiến trúc ứng dụng** này tập trung vào cách xác định ranh giới, truyền dependency, thay nguồn và xác minh rằng logic màn hình không bị phụ thuộc vào cách lưu trữ.

## 1. Mục tiêu học tập và điều kiện

Sau bài học, bạn có thể:

1. Nhận diện nơi đang **tự tạo dependency** và chuyển sang **constructor injection**.
2. Tạo interface repository đúng **nhu cầu của màn hình**, không để lớp giao diện phụ thuộc vào chi tiết Room/Retrofit/WorkManager.
3. Viết hai implementation của cùng một hợp đồng: **nguồn thật** sử dụng Room và **nguồn giả** dùng bộ nhớ/Flow để kiểm thử.
4. Tạo một **composition root** hoặc ViewModel factory để truyền implementation đúng cho từng môi trường.
5. Viết unit test kiểm chứng ViewModel với fake, điều khiển coroutine bằng `kotlinx-coroutines-test` mà không khởi động Room database thật.
6. Phân biệt ranh giới của fake, mock, stub và integration test; biết tình huống nào cần nguồn thật để kiểm chứng thêm.

Ví dụ trong bài giả định ứng dụng có danh sách ghi chú, mỗi ghi chú có `id`, `title` và `isPinned`. Người dùng có thể tạo ghi chú mới hoặc bật/tắt ghim. Lệnh lưu cục bộ dùng Room; phần đồng bộ mạng qua WorkManager được đề cập như một dependency riêng khi cần. Mã minh họa dùng Kotlin/Compose, Kotlin Coroutines, AndroidX Lifecycle và Room; phải có các dependency tương ứng trong dự án để chạy.

## 2. Vấn đề: phụ thuộc vào cách tạo đối tượng thay vì hành vi

Một thiết kế **khó kiểm thử** là để ViewModel tự tạo nguồn dữ liệu:

```kotlin
// Cách KHÔNG nên dùng: minh họa một thiết kế bị ghép cứng.
class BadNotesViewModel(application: Application) : AndroidViewModel(application) {
    private val database = Room.databaseBuilder(
        application,
        NotesDatabase::class.java,
        "notes.db"
    ).build()

    private val repository = RoomNotesRepository(database.noteDao())

    // Các hàm xử lý UI tiếp tục sử dụng repository ở đây.
}
```

Lớp trên biết cả tên file database, API khởi tạo Room, DAO và repository implementation. Khi muốn chạy bài kiểm thử với dữ liệu giả, bạn không có chỗ để truyền nó vào. Nếu constructor còn tự tạo HTTP client, WorkManager hoặc dispatcher, mỗi test sẽ phải xử lý thêm nhiều yếu tố ngoài phạm vi kiểm tra.

**Rút ra:** ViewModel nên biết **repository làm được gì**, không nhất thiết biết **repository lưu dữ liệu bằng cách nào**.

### 2.1. Dependency, injection và composition root

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Dependency | Đối tượng/thành phần mà lớp cần để hoạt động. | `NotesViewModel` cần `NotesRepository`. |
| Constructor injection | Caller truyền dependency qua constructor. | `NotesViewModel(repository)`. |
| Abstraction | Hợp đồng khai báo hành vi, không gắn implementation cụ thể. | `interface NotesRepository`. |
| Real implementation | Implementation dùng hạ tầng sản phẩm. | `RoomNotesRepository` dùng `NoteDao`. |
| Fake implementation | Implementation điều khiển được trong test, thường giữ state trong bộ nhớ. | `FakeNotesRepository` dùng `MutableStateFlow`. |
| Composition root | Nơi ứng dụng tạo và ghép các dependency. | `Application`/container hoặc bộ cấu hình DI. |

**DI không bắt buộc dùng framework.** Việc tạo `NotesViewModel(repository)` đã là constructor injection. Framework như Hilt có thể giúp quản lý đồ thị dependency khi ứng dụng lớn, nhưng cốt lõi vẫn là thiết kế interface và phạm vi sống hợp lý. Cũng không cần tạo interface cho **mọi** lớp: chỉ thêm abstraction khi có ranh giới kiến trúc thực sự, cần cô lập side effect hoặc có nhiều implementation phù hợp.

## 3. Thiết kế hợp đồng repository để thay được implementation

Đặt model và hợp đồng repository ở package độc lập với Room:

```kotlin
// com/example/notes/domain/NotesRepository.kt
package com.example.notes.domain

import kotlinx.coroutines.flow.Flow

data class Note(
    val id: Long,
    val title: String,
    val isPinned: Boolean = false
)

interface NotesRepository {
    fun observeNotes(): Flow<List<Note>>
    suspend fun create(title: String)
    suspend fun setPinned(id: Long, pinned: Boolean)
}
```

Ý nghĩa của mỗi phương thức:

- `observeNotes()` trả về **Flow dữ liệu ghi chú**; UI/ViewModel quan sát các giá trị theo thời gian.
- `create(title)` yêu cầu tạo bản ghi; ID có thể do lớp lưu trữ cấp trong ví dụ đơn giản.
- `setPinned(id, pinned)` nhận **giá trị đích**, không chỉ “đảo trạng thái” một cách mơ hồ. Điều này giúp test dự đoán kết quả và thuận tiện khi cập nhật theo state hiện tại.

Interface này **không chứa** `NoteEntity`, `RoomDatabase`, `Context`, `Retrofit` hay `WorkManager`. Những chi tiết đó là phương tiện triển khai, không phải dữ liệu mà ViewModel cần để hiển thị ghi chú.

### 3.1. Chọn ranh giới package và module

Một cấu trúc package trong **cùng Gradle module** có thể là:

```text
com.example.notes
├── domain/
│   └── NotesRepository.kt        # Note + hợp đồng
├── data/
│   ├── local/
│   │   ├── NoteEntity.kt
│   │   ├── NoteDao.kt
│   │   └── NotesDatabase.kt
│   └── RoomNotesRepository.kt    # implementation thật
├── ui/
│   ├── NotesViewModel.kt
│   ├── NotesScreen.kt
│   └── NotesRoute.kt
└── di/
    └── NotesContainer.kt        # ghép phụ thuộc khi chạy thật
```

Khi chuyển sang **nhiều Gradle module**, có thể đặt hợp đồng/domain ở module độc lập, implementation ở module dữ liệu và màn hình ở module feature. Hãy bảo đảm **module chứa ViewModel không phải import module Room chỉ để dùng một repository interface**. Nơi ghép các module có thể biết cả interface và implementation để cấu hình DI. Đừng biến sơ đồ này thành một vòng phụ thuộc Gradle, ví dụ `:feature:notes → :data` và `:data → :feature:notes`.

## 4. Nguồn thật: triển khai repository bằng Room

Implementation thật chuyển đổi giữa model dùng trong UI/domain và entity của database. Ví dụ Room tối giản:

```kotlin
// com/example/notes/data/local/NoteEntity.kt
package com.example.notes.data.local

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0L,
    val title: String,
    val isPinned: Boolean = false
)
```

```kotlin
// com/example/notes/data/local/NoteDao.kt
package com.example.notes.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY id DESC")
    fun observeAll(): Flow<List<NoteEntity>>

    @Insert
    suspend fun insert(note: NoteEntity): Long

    @Query("UPDATE notes SET isPinned = :pinned WHERE id = :id")
    suspend fun setPinned(id: Long, pinned: Boolean): Int
}
```

```kotlin
// com/example/notes/data/local/NotesDatabase.kt
package com.example.notes.data.local

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(entities = [NoteEntity::class], version = 1)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

Repository thật triển khai đúng hợp đồng domain:

```kotlin
// com/example/notes/data/RoomNotesRepository.kt
package com.example.notes.data

import com.example.notes.data.local.NoteDao
import com.example.notes.data.local.NoteEntity
import com.example.notes.domain.Note
import com.example.notes.domain.NotesRepository
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class RoomNotesRepository(private val dao: NoteDao) : NotesRepository {
    override fun observeNotes(): Flow<List<Note>> =
        dao.observeAll().map { entities ->
            entities.map { row ->
                Note(id = row.id, title = row.title, isPinned = row.isPinned)
            }
        }

    override suspend fun create(title: String) {
        dao.insert(NoteEntity(title = title))
    }

    override suspend fun setPinned(id: Long, pinned: Boolean) {
        val changedRows = dao.setPinned(id, pinned)
        if (changedRows == 0) {
            throw NoSuchElementException("Không tìm thấy ghi chú cần ghim")
        }
    }
}
```

Trong ứng dụng thật, Room là **nguồn dữ liệu cục bộ**. Khi DAO trả về Flow, những thay đổi phù hợp trong database có thể được phát lại tới ViewModel. Không nên giả định hàm `create()` luôn thành công: I/O, constraint hoặc database có thể báo lỗi; ViewModel cần xử lý kết quả và thông điệp.

Ví dụ tập trung vào **tạo/ghim ghi chú**, không bao phủ migration, conflict resolution hay mã ID server. Nếu ứng dụng có API đồng bộ, tầng data có thể phối hợp nhiều nguồn; vẫn giữ nguyên quy tắc rằng ViewModel cần hợp đồng phù hợp, không cần biết chi tiết query SQL.

## 5. Nguồn giả: triển khai cùng interface bằng bộ nhớ

Để kiểm tra logic màn hình, tạo một implementation **không khởi tạo Room, Context, network hoặc WorkManager**. Đặt trong `src/test` nếu chỉ dùng cho unit test, hoặc `src/androidTest` / test fixtures tương ứng khi dùng cho bài kiểm thử instrumented.

```kotlin
// src/test/.../FakeNotesRepository.kt
package com.example.notes.fakes

import com.example.notes.domain.Note
import com.example.notes.domain.NotesRepository
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class FakeNotesRepository(
    initialNotes: List<Note> = emptyList()
) : NotesRepository {
    private val mutex = Mutex()
    private val notes = MutableStateFlow(initialNotes)
    private var nextId = (initialNotes.maxOfOrNull { it.id } ?: 0L) + 1L

    // Test có thể chủ động gây lỗi ở lần tạo ghi chú.
    var createFailure: Exception? = null

    override fun observeNotes(): Flow<List<Note>> = notes.asStateFlow()

    override suspend fun create(title: String) {
        createFailure?.let { throw it }
        mutex.withLock {
            val newNote = Note(id = nextId++, title = title)
            notes.value = notes.value + newNote
        }
    }

    override suspend fun setPinned(id: Long, pinned: Boolean) {
        mutex.withLock {
            if (notes.value.none { it.id == id }) {
                throw NoSuchElementException("Không tìm thấy ghi chú cần ghim")
            }
            notes.value = notes.value.map { note ->
                if (note.id == id) note.copy(isPinned = pinned) else note
            }
        }
    }
}
```

Fake này giữ danh sách qua `MutableStateFlow` và phát state mới mỗi khi tạo/ghim. `Mutex` giữ các bước đọc–sửa–ghi không bị chen ngang trong **cùng instance fake** khi nhiều coroutine truy cập. Nó không phải database bền vững; khởi tạo `FakeNotesRepository()` mới nghĩa là dữ liệu cũ không còn. Biến `createFailure` chỉ là điểm điều khiển test; khi thử concurrency phức tạp cần quản lý việc thay đổi biến này một cách có kiểm soát.

### 5.1. Fake, stub và mock khác nhau như thế nào?

| Loại test double | Mục đích chính | Ví dụ |
| --- | --- | --- |
| **Fake** | Cài đặt một phiên bản đơn giản nhưng có hành vi/state có thể kiểm thử. | Danh sách ghi chú trong `MutableStateFlow`, hỗ trợ create và setPinned. |
| **Stub** | Trả về dữ liệu/đáp ứng đã định sẵn để đưa hệ thống vào trạng thái mong muốn. | `observeNotes()` chỉ phát một danh sách cố định. |
| **Mock** | Theo dõi/tạo kỳ vọng về những lời gọi và tham số giữa các đối tượng. | Xác minh ViewModel đã gọi `repository.create("A")` đúng một lần. |

Không có nghĩa fake luôn tốt hơn mock: nếu muốn kiểm tra **kết quả cuối của UI state**, fake có bộ nhớ thường dễ đọc. Nếu muốn kiểm tra **tương tác với một giao diện rất nhỏ**, mock/stub có thể phù hợp. Đừng chỉ kiểm tra “đã gọi hàm” khi điều thực sự quan trọng là **state cuối, xử lý lỗi và việc phát dữ liệu**.

### 5.2. Hợp đồng phải thống nhất giữa nguồn thật và nguồn giả

Trong ví dụ, cả hai implementation đều:

- Phát `Flow<List<Note>>` cho danh sách ghi chú.
- Tạo ghi chú với tiêu đề được caller truyền vào.
- Đổi giá trị `isPinned` cho ID tồn tại.
- Báo lỗi khi `setPinned` tới ID không tồn tại.

Nhưng fake **không tự mô phỏng** SQLite constraint, migration, transaction, process death hay độ trễ mạng. Nếu ViewModel chạy đúng với fake, điều đó **chứng minh logic ViewModel trong những tình huống fake đã mô phỏng**; chưa chứng minh mapping Room và database thật cũng đúng. Cần kiểm thử tích hợp cho phần triển khai thật.

## 6. ViewModel nhận repository qua constructor

ViewModel không cần biết instance được đưa vào là Room hay fake. Nó chỉ nhận `NotesRepository` và dùng những phương thức trong hợp đồng:

```kotlin
// com/example/notes/ui/NotesViewModel.kt
package com.example.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.domain.Note
import com.example.notes.domain.NotesRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

data class NotesUiState(
    val notes: List<Note> = emptyList(),
    val errorMessage: String? = null
)

class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {
    private val errorMessage = MutableStateFlow<String?>(null)

    val uiState: StateFlow<NotesUiState> = combine(
        repository.observeNotes(),
        errorMessage
    ) { notes, error ->
        NotesUiState(notes = notes, errorMessage = error)
    }.stateIn(
        scope = viewModelScope,
        started = SharingStarted.Eagerly,
        initialValue = NotesUiState()
    )

    fun createNote(requestedTitle: String) {
        val title = requestedTitle.trim()
        if (title.isBlank()) {
            errorMessage.value = "Hãy nhập tiêu đề ghi chú"
            return
        }

        viewModelScope.launch {
            try {
                repository.create(title)
                errorMessage.value = null
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                errorMessage.value = "Không lưu được ghi chú"
            }
        }
    }

    fun setPinned(id: Long, pinned: Boolean) {
        viewModelScope.launch {
            try {
                repository.setPinned(id, pinned)
                errorMessage.value = null
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                errorMessage.value = "Không đổi được trạng thái ghim"
            }
        }
    }
}
```

**Điểm kiểm thử quan trọng:** constructor chỉ yêu cầu `NotesRepository`. Trong production, caller đưa vào `RoomNotesRepository`; trong unit test, caller đưa vào `FakeNotesRepository`. **Không cần tạo một `TestNotesViewModel` khác.**

`SharingStarted.Eagerly` được dùng để ví dụ/test bắt đầu thu thập Flow ngay khi ViewModel được tạo; dự án thực có thể chọn `WhileSubscribed(...)` để cân bằng vòng đời và tài nguyên. Nếu chọn `WhileSubscribed`, bài kiểm thử phải thực sự bắt đầu collector trước khi mong `StateFlow` cập nhật. Việc chọn chiến lược thu thập là một quyết định khác với DI.

Trường `errorMessage` ở đây là state đơn giản, thuận tiện cho demo. Trong sản phẩm, nếu cần thông điệp có thể tiêu thụ một lần hoặc định vị lỗi từng trường, nên thiết kế mô hình UI state/effect phù hợp; tránh để recomposition kích hoạt lại lệnh lưu.

## 7. Ghép dependency trong ứng dụng thật: container và factory

Việc tạo repository nên đặt tại **composition root**: nơi ứng dụng đủ thông tin để khởi tạo database và chọn implementation. Với một ứng dụng nhỏ, có thể tự viết container thay vì cài DI framework.

```kotlin
// com/example/notes/di/NotesContainer.kt
package com.example.notes.di

import com.example.notes.domain.NotesRepository

class NotesContainer(val notesRepository: NotesRepository)
```

```kotlin
// com/example/notes/NotesApplication.kt
package com.example.notes

import android.app.Application
import androidx.room.Room
import com.example.notes.data.RoomNotesRepository
import com.example.notes.data.local.NotesDatabase
import com.example.notes.di.NotesContainer

class NotesApplication : Application() {
    val container: NotesContainer by lazy {
        val database = Room.databaseBuilder(
            applicationContext,
            NotesDatabase::class.java,
            "notes.db"
        ).build()
        NotesContainer(RoomNotesRepository(database.noteDao()))
    }
}
```

Đăng ký lớp `NotesApplication` qua `android:name` trong phần `application` của `AndroidManifest.xml` để Android tạo đúng instance. Đây là **hướng dẫn**, không phải yêu cầu sửa manifest trong bài học. Database/repository thường nên được tạo với phạm vi ứng dụng hoặc container thích hợp; không xây database mới trong mỗi lần Composable recompose.

ViewModel có constructor chứa dependency nên cần **factory** hoặc DI framework để tạo:

```kotlin
// com/example/notes/ui/NotesViewModelFactory.kt
package com.example.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import com.example.notes.domain.NotesRepository

class NotesViewModelFactory(
    private val repository: NotesRepository
) : ViewModelProvider.Factory {
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        require(modelClass == NotesViewModel::class.java) {
            "Unsupported ViewModel: " + modelClass.name
        }
        @Suppress("UNCHECKED_CAST")
        return NotesViewModel(repository) as T
    }
}
```

Ví dụ này dùng overload `create(Class<T>)` đơn giản. Với các API/factory đời mới có `CreationExtras`, `SavedStateHandle` hoặc dependency phức tạp, cần dùng factory phù hợp với phiên bản Lifecycle của dự án. Framework như **Hilt** có thể thay phần ghép container/factory thủ công nhưng **không thay thế vai trò của interface và contract test**.

### 7.1. Tránh service locator ẩn trong ViewModel

Một biến toàn cục như `GlobalRepository.instance` hoặc `ServiceLocator.getNotesRepository()` có thể giúp viết ít tham số hơn, nhưng chuyển dependency sang dạng **ẩn**. Test phải biết cách thay global và rất dễ nhiễm state giữa các case, đặc biệt khi test song song. Ưu tiên constructor thể hiện dependency rõ ràng; ở ứng dụng lớn, DI container tạo dependency và truyền vào constructor.

## 8. Route Compose nhận state, component thuần nhận giá trị/callback

Lớp route kết nối ViewModel với UI, còn component hiển thị không cần biết nguồn thật hay nguồn giả:

```kotlin
// com/example/notes/ui/NotesRoute.kt
package com.example.notes.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.notes.domain.NotesRepository

@Composable
fun NotesRoute(repository: NotesRepository) {
    val factory = remember(repository) { NotesViewModelFactory(repository) }
    val vm: NotesViewModel = viewModel(factory = factory)
    val state by vm.uiState.collectAsStateWithLifecycle()

    NotesScreen(
        state = state,
        onCreateNote = vm::createNote,
        onPinnedChange = vm::setPinned
    )
}
```

Một UI thuần có thể hiển thị state được truyền vào và phát callback:

```kotlin
// com/example/notes/ui/NotesScreen.kt
package com.example.notes.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotesScreen(
    state: NotesUiState,
    onCreateNote: (String) -> Unit,
    onPinnedChange: (Long, Boolean) -> Unit
) {
    var title by rememberSaveable { mutableStateOf("") }

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            label = { Text("Tiêu đề ghi chú") },
            modifier = Modifier.fillMaxWidth()
        )
        Button(onClick = { onCreateNote(title) }) {
            Text("Lưu ghi chú")
        }

        state.errorMessage?.let { Text(text = it) }

        // List chiếm phần chiều cao còn lại, không tạo vùng cuộn vô hạn.
        LazyColumn(modifier = Modifier.weight(1f)) {
            items(state.notes, key = { note -> note.id }) { note ->
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(note.title, modifier = Modifier.weight(1f))
                    Switch(
                        checked = note.isPinned,
                        onCheckedChange = { pinned ->
                            onPinnedChange(note.id, pinned)
                        }
                    )
                }
            }
        }
    }
}
```

Mã này không tự khởi tạo repository hay database. Vì vậy `NotesScreen` có thể được cung cấp `NotesUiState` giả trong Compose Preview/test mà không cần setup Room. `rememberSaveable` chỉ giữ chuỗi nhập nhỏ khi hệ thống cấp saved state thích hợp, **không bảo đảm** bản nháp còn qua mọi lần rời màn hình; dữ liệu quan trọng cần lưu bền vững theo chính sách sản phẩm.

Trong `MainActivity`, composition root có thể truyền `(application as NotesApplication).container.notesRepository` cho `NotesRoute`, bên trong `setContent`. Không tạo `FakeNotesRepository` trong đường chạy production. Khi ViewModel đã được tạo và giữ bởi một `ViewModelStoreOwner`, đổi tham số repository của một factory mới **không có nghĩa** ViewModel hiện tại sẽ tự được thay instance. Test thay dependency bằng cách **tạo ViewModel mới**, còn navigation cần xác định scope ViewModel rõ ràng.

## 9. Unit test: thay Room bằng fake mà không sửa ViewModel

Kotlin Coroutines chạy trong `viewModelScope` sử dụng Main dispatcher; unit test JVM cần thiết lập test dispatcher để kiểm soát lịch chạy. Dùng thư viện `kotlinx-coroutines-test` phù hợp với phiên bản Coroutines của dự án.

### 9.1. Quy tắc thay Dispatchers.Main cho test

```kotlin
// src/test/.../MainDispatcherRule.kt
package com.example.notes.testing

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.rules.TestWatcher
import org.junit.runner.Description

@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule(
    private val dispatcher: TestDispatcher = StandardTestDispatcher()
) : TestWatcher() {
    override fun starting(description: Description) {
        Dispatchers.setMain(dispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}
```

Quy tắc này thay Main dispatcher trong phạm vi mỗi test rồi phục hồi lại, tránh để những test sau bị ảnh hưởng. `StandardTestDispatcher` **không tự chạy ngay** các coroutine đã xếp lịch; dùng `advanceUntilIdle()` trong `runTest` để thực hiện các việc đã được lên lịch. Khi Main được thay trước `runTest`, test dispatcher có thể dùng chung `TestCoroutineScheduler`, giúp kết quả nhất quán.

### 9.2. Hai ca test: tạo ghi chú và từ chối tiêu đề trống

```kotlin
// src/test/.../NotesViewModelTest.kt
package com.example.notes.ui

import com.example.notes.fakes.FakeNotesRepository
import com.example.notes.testing.MainDispatcherRule
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class NotesViewModelTest {
    @get:Rule val mainRule = MainDispatcherRule()

    @Test
    fun createNoteTrimsInputAndUpdatesUi() = runTest {
        val fake = FakeNotesRepository()
        val vm = NotesViewModel(fake) // Không cần Room hay thiết bị.
        advanceUntilIdle()           // Cho Flow collector bắt đầu.

        vm.createNote("  Kế hoạch offline  ")
        advanceUntilIdle()

        val note = vm.uiState.value.notes.single()
        assertEquals("Kế hoạch offline", note.title)
        assertEquals(false, note.isPinned)

        vm.setPinned(note.id, true)
        advanceUntilIdle()
        assertEquals(true, vm.uiState.value.notes.single().isPinned)
    }

    @Test
    fun blankTitleShowsValidationErrorWithoutWriting() = runTest {
        val fake = FakeNotesRepository()
        val vm = NotesViewModel(fake)
        advanceUntilIdle()

        vm.createNote("   ")
        advanceUntilIdle()

        assertEquals(0, vm.uiState.value.notes.size)
        assertEquals(
            "Hãy nhập tiêu đề ghi chú",
            vm.uiState.value.errorMessage
        )
    }
}
```

Khi chạy bài test, các kết quả cần chứng minh là:

- ViewModel **không cần thay mã** khi nguồn dữ liệu là fake.
- Khi tạo ghi chú, ViewModel cắt khoảng trắng dư **theo quy tắc của ViewModel**, rồi fake phát danh sách mới qua `Flow`.
- Khi ghim, state cuối từ Flow có `isPinned = true`.
- Khi nhập toàn khoảng trắng, không có ghi chú được lưu vào fake và UI có thông báo lỗi.

### 9.3. Kiểm thử lỗi lưu bằng fake có thể điều khiển

`FakeNotesRepository` có `createFailure` để tạo lỗi có chủ đích:

```kotlin
@Test
fun repositoryFailureShowsFriendlyMessage() = runTest {
    val fake = FakeNotesRepository().apply {
        createFailure = IllegalStateException("Fake disk unavailable")
    }
    val vm = NotesViewModel(fake)
    advanceUntilIdle()

    vm.createNote("Ghi chú thử lỗi")
    advanceUntilIdle()

    assertEquals("Không lưu được ghi chú", vm.uiState.value.errorMessage)
    assertEquals(0, vm.uiState.value.notes.size)
}
```

Đoạn trên là **phần phương thức thêm vào lớp `NotesViewModelTest`** đã có `mainRule` và các import ở mục 9.2, không phải file test độc lập. Cách này kiểm tra rằng UI nhận **thông điệp an toàn và có nghĩa**, không phơi lỗi nội bộ ra màn hình. Nếu cần kiểm tra timeout/cancellation hoặc kết quả lưu bị trễ, có thể mở rộng fake với `CompletableDeferred`/test scheduler để điều khiển thời điểm kết thúc thao tác.

**Giới hạn của unit test:** không có SQLite thật nên không kiểm tra Room query, migration hay transaction. Không có WorkManager thật nên không kiểm tra lịch chạy sau process death. Cần các bài kiểm tra tích hợp riêng cho những ranh giới đó.

## 10. Test giao diện Compose và Preview không cần database

Vì `NotesScreen` chỉ nhận `NotesUiState` và callbacks, có thể dùng với dữ liệu trực tiếp trong Preview:

```kotlin
@Preview(showBackground = true)
@Composable
fun NotesScreenPreview() {
    MaterialTheme {
        NotesScreen(
            state = NotesUiState(
                notes = listOf(
                    Note(id = 1, title = "Kế hoạch offline"),
                    Note(id = 2, title = "Kiểm tra TalkBack", isPinned = true)
                )
            ),
            onCreateNote = {},
            onPinnedChange = { _, _ -> }
        )
    }
}
```

Trong file Preview, cần import `androidx.compose.ui.tooling.preview.Preview` và các kiểu `MaterialTheme`, `Composable`, `Note`, `NotesUiState`, `NotesScreen` theo package. Preview này **không dùng repository**, nên phù hợp để kiểm tra bố cục và states thông thường. UI tests có thể truyền callback ghi nhận sự kiện rồi xác minh khi click Ghim/Xóa/Lưu; còn hành vi ViewModel đã được unit test với fake.

Mô hình có thể chia rõ ba lớp kiểm thử:

| Lớp kiểm tra | Nguồn được dùng | Điều kiểm tra được |
| --- | --- | --- |
| **Unit test ViewModel** | `FakeNotesRepository` | Validation, luồng state, xử lý lỗi, callback nghiệp vụ và hành vi ViewModel. |
| **Compose UI test** | `NotesUiState` giả và callbacks | Cấu trúc màn hình, semantics, trạng thái, sự kiện người dùng. |
| **Integration test của data** | Room database test hoặc môi trường backend kiểm thử | Query thực, mapping, migration, xử lý transaction, giao tiếp API. |

Không dùng kết quả của một lớp kiểm thử để tự kết luận hai lớp còn lại đều chính xác. Chẳng hạn, Unit test ViewModel pass với fake nhưng một câu SQL trong DAO sai vẫn có thể khiến production không cập nhật giao diện đúng.

## 11. Mở rộng: thay dependency cho đồng bộ WorkManager và nguồn mạng

Trong một ứng dụng ghi chú offline-first, `RoomNotesRepository` có thể lưu dữ liệu cục bộ rồi lập lịch đồng bộ khi có mạng. Nếu lớp nghiệp vụ **tự gọi** `WorkManager.getInstance(context)` từ khắp nơi, unit test bị gắn vào Android framework và khó điều khiển lịch. Nên tách hợp đồng dành cho mục tiêu **lập lịch**, chẳng hạn:

```kotlin
interface NotesSyncScheduler {
    fun requestSync(noteId: Long)
}

// Implementation thật: dùng WorkManager để enqueue công việc.
// Implementation giả: lưu những noteId đã được yêu cầu đồng bộ.
class FakeNotesSyncScheduler : NotesSyncScheduler {
    val requestedNoteIds = mutableListOf<Long>()
    override fun requestSync(noteId: Long) {
        requestedNoteIds += noteId
    }
}
```

Trong production, `WorkManagerNotesSyncScheduler` sẽ dùng `WorkManager`, còn test truyền `FakeNotesSyncScheduler` để xem logic có yêu cầu đồng bộ đúng ID không. Nếu hệ thống có HTTP API, có thể tách thêm hợp đồng `RemoteNotesDataSource` để dùng fake HTTP result khi test repository; không nhất thiết ViewModel cần thấy cả ba nguồn `Room`, `HTTP`, `WorkManager`.

**Ranh giới phải giữ:** gọi `requestSync` không có nghĩa server đã đồng bộ thành công. Nếu việc lưu Room và enqueue Worker diễn ra riêng biệt, tiến trình có thể bị hủy giữa hai bước; khi yêu cầu chắc chắn không mất việc, cần một **outbox bền vững**/cơ chế quét phục hồi pending operations và idempotency thích hợp. DI giúp kiểm thử các nhánh xử lý nhưng không tự bảo đảm tính nhất quán phân tán.

### 11.1. Phạm vi sống của dependency

| Dependency | Phạm vi thường phù hợp | Ghi chú |
| --- | --- | --- |
| Room database | Application/container | Tránh tạo mỗi lần recompose; dùng application context. |
| Repository chung cho ghi chú | Container hoặc scope phù hợp với nghiệp vụ | Có thể dùng chung giữa nhiều ViewModel; tránh nắm Activity context lâu dài. |
| ViewModel | Scope của màn hình/navigation entry hoặc Activity tùy bài toán | Được ViewModelStore quản lý; không cần singleton toàn ứng dụng. |
| WorkManager scheduler | Container, dùng application context | Không giữ tham chiếu Composable/ViewModel. |
| Fake trong unit test | **Mới cho mỗi test** trừ khi có chủ đích | Tránh nhiễm dữ liệu giữa các bài test và phụ thuộc thứ tự chạy. |

Không tạo fake production chỉ bằng một cờ `if (isTesting)` nằm sâu trong repository: cách này làm nguồn dữ liệu khó kiểm soát. Việc chọn nguồn nên diễn ra ở **composition root/test setup**. Cũng không đưa `Context` vào abstraction domain nếu domain không cần hành vi Android.

## 12. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| ViewModel gọi `Room.databaseBuilder` trực tiếp. | Khó thay nguồn, unit test cần Android/Room. | Truyền `NotesRepository` qua constructor. |
| UI Composable tự tạo repository trong body. | Có thể tạo lại theo recomposition, mất kiểm soát scope và khó Preview. | Tạo dependency ở composition root, chỉ truyền state/callback cho UI. |
| Interface trả về `NoteEntity`/`RoomDatabase`. | ViewModel bị ghép vào lớp lưu trữ. | Hợp đồng dùng model/operation phù hợp domain. |
| Fake trả danh sách cố định trong khi nguồn thật có Flow cập nhật. | Test bỏ sót vấn đề reactivity. | Fake phát state bằng `MutableStateFlow` và mô phỏng hợp đồng quan sát. |
| Test dùng singleton fake chung. | Dữ liệu test này ảnh hưởng test khác. | Tạo fake mới cho mỗi test, reset rõ ràng nếu dùng fixture chung. |
| Mock chỉ xác nhận hàm `create` được gọi nhưng không kiểm tra UI state. | Test xanh dù kết quả hiển thị sai. | Kiểm tra state cuối hoặc chuỗi state thích hợp. |
| Không cấu hình `Dispatchers.Main` ở unit test. | Coroutine `viewModelScope` có thể lỗi hoặc không chạy theo dự kiến. | Dùng `MainDispatcherRule` và `runTest`. |
| Dùng `SharingStarted.WhileSubscribed` nhưng không có collector trong test. | Flow không thu thập, state không thay đổi như mong đợi. | Bắt đầu collector hoặc chọn strategy thích hợp cho mục tiêu test. |
| Fake cho kết quả thành công nhưng query Room sai. | Sản phẩm vẫn lỗi dù unit test pass. | Viết integration test cho DAO/repository thật. |
| Truyền fake vào production do cấu hình nhầm. | Người dùng không lưu được dữ liệu bền vững. | Tách cấu hình root theo build/test có kiểm soát; kiểm tra wiring release. |
| Dùng DI để che giấu các side effect không kiểm soát. | Tạo test dễ nhưng không hiểu lúc nào commit dữ liệu/đồng bộ. | Định nghĩa contract rõ về thành công, lỗi, idempotency và vòng đời. |

## 13. Kế hoạch kiểm thử có mục tiêu

Với bài toán tạo và ghim ghi chú, nên kiểm tra theo các tầng:

1. **ViewModel + fake:** tạo ghi chú hợp lệ, từ chối tiêu đề rỗng, đổi ghim, xử lý lỗi fake, nhận Flow mới.
2. **UI stateless:** tiêu đề hiển thị, nút Lưu phát callback, Switch phát giá trị đúng, nhãn accessibility có nghĩa.
3. **Room integration:** INSERT, UPDATE, Flow cập nhật, bản ghi ID không tồn tại, schema/migration cần thiết.
4. **Wiring production:** Application/container trả đúng repository thật; ViewModelFactory tạo được ViewModel.
5. **Offline-first/WorkManager nếu có:** công việc sync được lập lịch với ID phù hợp, retry/đối soát an toàn; không nhầm việc enqueue với đồng bộ thành công.

**Bằng chứng mong đợi** không phải “đã tạo fake”, mà là một test có thể chạy với `FakeNotesRepository`, chứng minh logic màn hình và xác nhận rằng khi thay thành `RoomNotesRepository`, code ViewModel vẫn nguyên vẹn.

## 14. Bài thực hành: thay nguồn thật bằng nguồn giả

**Bối cảnh:** ứng dụng Android Kotlin/Jetpack Compose có màn hình ghi chú, `NotesViewModel` đọc danh sách và xử lý Lưu/Ghim. Sản phẩm lưu ghi chú vào Room; khi có mạng sẽ đồng bộ bằng WorkManager. Test cần chạy được khi không có database thật hoặc API thật.

**Yêu cầu:**

1. Viết interface `NotesRepository` với `observeNotes()`, `create(title)` và `setPinned(id, pinned)`. Chỉ ra những kiểu dữ liệu **không nên** xuất hiện ở hợp đồng domain.
2. Tạo `RoomNotesRepository` dùng DAO và `FakeNotesRepository` dùng `MutableStateFlow`. Chứng minh cả hai trả `Flow<List<Note>>` và nhận cùng lệnh.
3. Sửa `NotesViewModel` để nhận `NotesRepository` qua constructor. Vẽ sơ đồ luồng từ Compose callback đến ViewModel, repository, rồi Flow quay về Compose.
4. Viết hai unit test: (a) tạo ghi chú có khoảng trắng đầu/cuối và xác nhận tiêu đề được chuẩn hóa; (b) nhập toàn khoảng trắng, xác nhận không ghi dữ liệu và hiện lỗi. Nếu có thể, thêm ca ghim và lỗi fake.
5. Mô tả nơi tạo repository thật trong app, nơi đưa fake vào test và vì sao **không khởi tạo nguồn dữ liệu trong composable**.
6. Nêu ít nhất một điều unit test với fake **không chứng minh** được, rồi chọn một integration test dùng Room thật để kiểm tra phần đó.
7. Nếu app còn đồng bộ bằng WorkManager, đề xuất một interface scheduler và cách test rằng đúng ghi chú được yêu cầu sync, **không đồng nhất** yêu cầu sync với sync thành công.

### Gợi ý tự đối chiếu

| Câu hỏi | Hướng trả lời |
| --- | --- |
| Lớp sở hữu hợp đồng | Package/module không phụ thuộc chi tiết Room; model `Note` là dữ liệu mà ViewModel cần. |
| Thay nguồn ở đâu? | Constructor injection và composition root/test setup; ViewModel không biết implementation cụ thể. |
| Fake cần có hành vi gì? | Lưu danh sách có trạng thái và phát Flow khi tạo/ghim, trả lỗi theo hợp đồng có thể thử. |
| Cách test coroutine | `MainDispatcherRule`, `runTest`, `advanceUntilIdle()` và assert trên `NotesUiState`. |
| UI có phải biết Room không? | Không; `NotesScreen` nhận state và callback. Route ghép ViewModel với UI. |
| Hạn chế của fake | Không chứng minh SQL, Room migration/transaction hoặc thực thi WorkManager thật. |
| Kiểm tra production | Tạo Room instance qua Application/container, có factory/DI; chạy thêm integration test. |

**Kết luận:** truyền dependency không đơn giản là “thêm interface để mock”. Đó là cách **đưa quyền quyết định nguồn dữ liệu ra khỏi lớp sử dụng dữ liệu**. Với hợp đồng `NotesRepository` và constructor injection, cùng một `NotesViewModel` có thể hoạt động với Room trong sản phẩm và fake trong test. Khi giữ Compose chỉ nhận state/callback, repository cô lập lưu trữ, WorkManager ở ranh giới tác vụ nền và kiểm tra lại cả fake lẫn implementation thật, kiến trúc ứng dụng trở nên dễ hiểu, dễ thử nghiệm và an toàn hơn khi thay đổi nguồn dữ liệu.
