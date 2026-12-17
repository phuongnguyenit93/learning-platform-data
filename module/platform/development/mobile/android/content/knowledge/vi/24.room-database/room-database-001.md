# Thiết kế entity và khóa chính gồm accountId với noteId

Trong ứng dụng Android dùng **Kotlin, Jetpack Compose và Room**, một thiết bị có thể đăng nhập nhiều tài khoản ghi chú theo thời gian. Hai tài khoản khác nhau có thể dùng **cùng một mã `noteId`** vì mã ấy chỉ duy nhất **trong phạm vi tài khoản**. Nếu bảng Room chọn riêng `noteId` làm khóa chính, ghi chú của tài khoản sau có thể đụng khóa hoặc ghi đè dữ liệu tài khoản trước. Nếu một truy vấn chỉ lọc theo `noteId`, màn hình còn có nguy cơ đọc nhầm dữ liệu của tài khoản khác.

Giải pháp là thiết kế **khóa chính ghép (composite primary key)** gồm `accountId` và `noteId`, đồng thời sử dụng **cả hai giá trị** trong hợp đồng truy xuất và mọi thao tác ghi. Bài thuộc chương **Room** này giải thích ý nghĩa khóa, cách định nghĩa Entity/DAO, các quan hệ khóa ngoại, migration và kiểm thử cách ly tài khoản. Bài liên hệ với kiến trúc Android tổng thể: dữ liệu Room được quan sát qua Flow trong ViewModel và hiển thị bằng Compose; thay đổi offline được đồng bộ bằng WorkManager theo đúng tài khoản đang sở hữu.

## 1. Mục tiêu và quy ước ví dụ

Sau bài học, bạn có thể:

1. Phân biệt **khóa chính một cột** với **khóa chính ghép**, và nêu chính xác tính duy nhất mà mỗi cách bảo đảm.
2. Khai báo Room `@Entity(primaryKeys = ["accountId", "noteId"])`, không đặt `@PrimaryKey` riêng lên `noteId`.
3. Thiết kế DAO với tham số `accountId` trong các câu `SELECT, UPDATE, DELETE` để tránh truy xuất chéo tài khoản.
4. Dùng `Flow`, repository, ViewModel và Compose để chỉ hiển thị dữ liệu thuộc phiên đăng nhập được chọn.
5. Thiết kế quan hệ phụ thuộc, ví dụ tệp đính kèm, bằng **khóa ngoại ghép** cùng cặp account/note.
6. Viết kiểm thử Room chứng minh hai tài khoản dùng cùng một `noteId` nhưng dữ liệu vẫn độc lập; kiểm tra optimistic update, chuyển tài khoản và đồng bộ.
7. Nêu rủi ro migration từ khóa chính cũ và cách bảo vệ dữ liệu offline chưa đồng bộ.

**Quy ước học tập:** tài khoản A có `accountId = "acct-A"`, tài khoản B có `accountId = "acct-B"`. Cả hai đều có thể sở hữu `noteId = "n-42"`. Đây là **hai bản ghi độc lập**. `accountId` là định danh tài khoản ổn định do hệ thống danh tính cung cấp trong đúng namespace; không lấy email hoặc tên hiển thị làm khóa vì chúng có thể đổi. Nếu sản phẩm là đa tổ chức (*multi-tenant*), cần chắc chắn `accountId` đã mang đủ phạm vi tenant, hoặc mở rộng khóa để tránh trùng giữa các tenant.

## 2. Bài toán: một noteId không đủ xác định bản ghi

Giả sử hệ thống ghi chú trả dữ liệu sau cho hai tài khoản:

| accountId | noteId | title | Quan hệ |
| --- | --- | --- | --- |
| `acct-A` | `n-42` | Kế hoạch cá nhân | Ghi chú của A |
| `acct-A` | `n-99` | Việc cần làm | Ghi chú khác của A |
| `acct-B` | `n-42` | Kế hoạch nhóm B | Ghi chú của B |

Nếu chỉ khai báo:

```kotlin
// CÁCH KHÔNG PHÙ HỢP khi noteId chỉ duy nhất trong một tài khoản.
@Entity(tableName = "notes")
data class BadNoteEntity(
    @PrimaryKey val noteId: String,
    val accountId: String,
    val title: String
)
```

Hai ghi chú có ID `n-42` sẽ **tranh cùng một khóa chính**. Với chiến lược insert `ABORT`, lần thêm thứ hai bị từ chối; với chiến lược ghi đè, một ghi chú có thể thay thế ghi chú khác. Việc có thêm cột `accountId` **không giúp gì** nếu ràng buộc duy nhất và truy vấn vẫn chỉ dựa trên `noteId`.

Khóa chính ghép thay đổi quy tắc duy nhất:

```text
Khóa một cột:       UNIQUE(noteId)
                    n-42 chỉ xuất hiện một lần trong toàn bảng.

Khóa chính ghép:    UNIQUE(accountId, noteId)
                    (acct-A, n-42) khác (acct-B, n-42).
                    (acct-A, n-42) KHÔNG được lặp lại.
```

**Không hiểu lầm:** khóa chính ghép không tạo ra **hai khóa chính riêng**. Nó là **một khóa chính gồm hai cột**, bảo đảm duy nhất cho cả cặp. Hai bản ghi có thể cùng `accountId` hoặc cùng `noteId`, miễn là **không có cùng cặp**. Thứ tự cột trong khai báo còn quan trọng cho cách index của SQLite hỗ trợ truy vấn.

### 2.1. Khóa chính xử lý ba vấn đề khác nhau tới đâu?

| Yêu cầu | Khóa chính ghép có giúp không? | Cần thêm gì? |
| --- | --- | --- |
| Hai tài khoản có cùng noteId. | Có, không va chạm khóa. | Cần cùng kiểu dữ liệu/namespace ID. |
| Không tạo hai note cùng ID cho **một** tài khoản. | Có, ràng buộc DB chặn. | Chọn chính sách xử lý conflict. |
| Truy vấn của A không trả ghi chú B. | **Chỉ khi câu SQL có lọc accountId đúng.** | DAO/repository phải áp phạm vi tài khoản trong mọi truy vấn. |
| Tài khoản A không được gọi API đọc ghi chú B. | **Không.** Room là database trên thiết bị, không phải hệ thống phân quyền server. | Backend xác thực/ủy quyền theo phiên, ACL/tenant. |
| Dữ liệu cache không bị đọc trực tiếp từ thiết bị bị xâm nhập. | Không. | Chính sách lưu trữ, mã hóa khi cần, logout, backup và bảo mật thiết bị. |

## 3. Khai báo Entity với khóa chính gồm hai cột

Ví dụ Room tối giản nhưng đủ dùng cho thêm/sửa, quan sát danh sách và phát sinh thay đổi offline:

```kotlin
// com.example.notes.data.local.NoteEntity.kt
package com.example.notes.data.local

import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(value = ["accountId", "updatedAtMs", "noteId"])
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val content: String,
    val updatedAtMs: Long,
    val pendingSync: Boolean = false,
    val localRevision: Long = 0L
)
```

Đọc các thành phần:

- `tableName = "notes"`: tên bảng SQLite mà Room sẽ tạo.
- `primaryKeys = ["accountId", "noteId"]`: cả hai cột tạo thành **một khóa chính**. Không thêm `@PrimaryKey` trên `noteId` hay `accountId` nữa.
- `accountId` và `noteId` được khai báo là `String` **không nullable**; Entity không cho phép khóa chính rỗng theo quy tắc nghiệp vụ nhưng **chuỗi rỗng vẫn là một String hợp lệ về mặt kiểu**, cần validate tại ranh giới ứng dụng.
- `updatedAtMs` là mốc dùng để sắp thứ tự danh sách, minh họa bằng số mili giây UTC; nếu backend quyết định thứ tự, phải thống nhất độ chính xác/nguồn thời gian.
- `pendingSync` thể hiện bản ghi có sửa đổi cục bộ cần đồng bộ; `localRevision` tăng khi có thay đổi cục bộ để phát hiện ghi đè/trạng thái gửi cũ.
- `Index(accountId, updatedAtMs, noteId)` hỗ trợ nhóm truy vấn danh sách theo account và thứ tự cập nhật. SQLite có index tự động phục vụ khóa chính ghép; index thứ hai chỉ nên thêm khi mẫu truy vấn thực tế cần nó.

### 3.1. SQL tương ứng

Về bản chất, phần khóa có thể hiểu qua SQLite:

```sql
CREATE TABLE notes (
    accountId TEXT NOT NULL,
    noteId TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    updatedAtMs INTEGER NOT NULL,
    pendingSync INTEGER NOT NULL,
    localRevision INTEGER NOT NULL,
    PRIMARY KEY (accountId, noteId)
);
```

Trong Room, **không tự chạy SQL tạo bảng này cùng với `@Entity`** khi khởi tạo database bình thường; Room tạo schema từ annotation và kiểm tra schema trong migration. SQL là cách nhìn cơ chế ở tầng SQLite. `Boolean` được Room ánh xạ qua kiểu lưu trữ tương thích SQLite; schema generated thực tế nên kiểm tra bằng xuất schema Room khi làm dự án.

### 3.2. Vì sao không dùng email làm accountId?

Một định danh bền vững cần không thay đổi khi người dùng đổi email, tên hiển thị hoặc chuyển phương thức đăng nhập. Nếu phía backend dùng `sub`/ID người dùng dưới một nhà cung cấp danh tính, cần xác định cả **issuer/tenant namespace** khi các định danh có thể trùng giữa môi trường. Tránh lưu token đăng nhập trực tiếp vào khóa chính: token thường hết hạn, có thể thay và là bí mật.

**Quy ước chính:** `accountId` được lấy từ **phiên đã xác thực của app**, không tin một tham số tài khoản do deep link hoặc form nhập gửi vào. Khóa chính ghép giúp tách bộ nhớ cục bộ, nhưng kiểm tra quyền truy cập vẫn phải được thực thi ở server.

## 4. DAO: mọi thao tác truy cập cần đủ hai thành phần khóa

Khai báo DAO gồm truy vấn quan sát danh sách, đọc chi tiết, insert, cập nhật có điều kiện, đánh dấu đã đồng bộ và xóa:

```kotlin
// com.example.notes.data.local.NoteDao.kt
package com.example.notes.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    // Danh sách của MỘT account: thứ tự rõ với noteId phá hòa.
    @Query("""
        SELECT * FROM notes
        WHERE accountId = :accountId
        ORDER BY updatedAtMs DESC, noteId DESC
    """)
    fun observeNotes(accountId: String): Flow<List<NoteEntity>>

    // Đọc đúng một bản ghi theo khóa chính ghép.
    @Query("""
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
    """)
    fun observeNote(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?>

    @Query("""
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
    """)
    suspend fun findNote(
        accountId: String,
        noteId: String
    ): NoteEntity?

    // Tạo bản ghi mới: lỗi nếu cặp khóa đã có.
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertNew(note: NoteEntity)

    // Dành cho các trường hợp upsert được kiểm soát.
    @Upsert
    suspend fun upsert(note: NoteEntity)

    // Tăng revision và đánh dấu sync trong cùng lệnh UPDATE.
    @Query("""
        UPDATE notes
        SET title = :newTitle,
            updatedAtMs = :nowMs,
            pendingSync = 1,
            localRevision = localRevision + 1
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND localRevision = :expectedRevision
    """)
    suspend fun renameIfRevisionMatches(
        accountId: String,
        noteId: String,
        expectedRevision: Long,
        newTitle: String,
        nowMs: Long
    ): Int

    // Chỉ xác nhận sạch nếu vẫn là revision đã được gửi.
    @Query("""
        UPDATE notes
        SET pendingSync = 0
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND localRevision = :sentRevision
    """)
    suspend fun markSyncedIfUnchanged(
        accountId: String,
        noteId: String,
        sentRevision: Long
    ): Int

    @Query("""
        SELECT * FROM notes
        WHERE accountId = :accountId AND pendingSync = 1
        ORDER BY updatedAtMs, noteId
    """)
    suspend fun pendingForAccount(
        accountId: String
    ): List<NoteEntity>

    @Query("""
        DELETE FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
    """)
    suspend fun deleteNote(
        accountId: String,
        noteId: String
    ): Int

    @Query("DELETE FROM notes WHERE accountId = :accountId")
    suspend fun deleteAccountCache(accountId: String): Int
}
```

**Ranh giới quan trọng:** mọi truy vấn tới **một ghi chú** dùng `WHERE accountId = :accountId AND noteId = :noteId`. Truy vấn danh sách/pending cũng bắt đầu bằng `accountId`. Không đặt một DAO đọc kiểu `findNote(noteId)` làm API chung nếu `noteId` chỉ duy nhất trong phạm vi account.

### 4.1. Vì sao UPDATE trả về Int?

Room cho phép một câu `UPDATE` qua `@Query` trả số hàng bị tác động. Với `renameIfRevisionMatches()`:

- Kết quả **1**: tìm đúng cặp khóa và revision đang bằng `expectedRevision`; dữ liệu được cập nhật.
- Kết quả **0**: bản ghi không có, thuộc account khác hoặc revision đã thay đổi; UI cần đọc lại và quyết định xử lý xung đột.
- Kết quả lớn hơn 1 **không nên xảy ra** với điều kiện khóa chính ghép đầy đủ.

Đừng diễn giải `0` là “chắc chắn đã bị xóa”. Cũng đừng tự động bỏ điều kiện revision rồi ghi đè thay đổi mới nhất của một màn hình/cửa sổ khác. `localRevision` trong ví dụ chỉ bảo vệ việc ghi cục bộ; để đồng bộ xuyên thiết bị, cần thêm **serverVersion/ETag hoặc cơ chế giải quyết xung đột backend**.

### 4.2. Insert, Upsert và nguy cơ ghi đè

`@Insert(onConflict = ABORT)` giúp nhận biết khi **cùng cặp khóa** đã tồn tại. `@Upsert` tiện khi nhận bản ghi từ nguồn đáng tin cậy, nhưng nó thường ghi toàn bộ các thuộc tính theo Entity được truyền; một snapshot cũ từ server có thể vô tình ghi đè `title`/`pendingSync` đang được người dùng sửa offline nếu áp dụng không có quy tắc.

**Không dùng `OnConflictStrategy.REPLACE` như một giải pháp chung để “merge dữ liệu”**: thay thế một hàng không đồng nghĩa với hợp nhất; ở SQLite, REPLACE có hành vi xóa bản ghi xung đột rồi chèn mới, có thể ảnh hưởng khóa ngoại/trigger. Với dữ liệu offline-first, cần chính sách merge theo phiên bản và transaction riêng, thay vì coi upsert là đủ.

### 4.3. Cẩn trọng khi xóa cache tài khoản

`deleteAccountCache(accountId)` chỉ phù hợp khi dữ liệu đó **thực sự là cache có thể tái tạo** hoặc quy trình đăng xuất/thu hồi dữ liệu đã xử lý mọi thay đổi chưa đồng bộ. Nếu bảng chứa ghi chú người dùng tạo offline với `pendingSync=true`, xóa vô điều kiện khi logout có thể làm mất dữ liệu vĩnh viễn. Nên có chính sách rõ về giữ nháp, xuất dữ liệu, hoàn tất đồng bộ hoặc xóa bảo mật; không mặc định “đăng xuất là DELETE tất cả”.

## 5. Khai báo RoomDatabase và nơi khởi tạo

Room cần một lớp `RoomDatabase` nêu các entity và cung cấp DAO. Trong bài này, database chứa bảng `notes` và bảng `attachments` (định nghĩa ở mục 8):

```kotlin
// com.example.notes.data.local.NotesDatabase.kt
package com.example.notes.data.local

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class, AttachmentEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun attachmentDao(): AttachmentDao
}
```

Tạo một instance theo phạm vi ứng dụng hoặc dependency injection container:

```kotlin
// com.example.notes.di.NotesDatabaseProvider.kt
package com.example.notes.di

import android.content.Context
import androidx.room.Room
import com.example.notes.data.local.NotesDatabase

fun provideNotesDatabase(applicationContext: Context): NotesDatabase =
    Room.databaseBuilder(
        applicationContext.applicationContext,
        NotesDatabase::class.java,
        "notes.db"
    ).build()
```

Trong sản phẩm, container/Hilt nên chỉ gọi hàm cung cấp DB **một lần trong phạm vi phù hợp**, thay vì khởi tạo database ở mỗi Composable, mỗi ViewModel hay mỗi lần recomposition. Nếu có nhiều Android process, singleton trong RAM không được tự coi là shared state giữa các process; phải kiểm tra khả năng đồng bộ/đọc cùng file theo cấu hình Room thực tế.

**Vì sao dùng exportSchema?** Room có thể xuất mô tả schema khi cấu hình KSP/KAPT và nơi lưu schema phù hợp. Bản schema theo từng version giúp kiểm tra migration, tránh chỉ tăng `version` rồi hy vọng database cũ vẫn đọc được. `fallbackToDestructiveMigration()` có thể xóa dữ liệu khi không có migration phù hợp và **không an toàn mặc định** cho ghi chú/offline edit của người dùng.

## 6. Repository giữ accountId trong mọi thao tác

Một repository có thể nhận DAO qua constructor rồi biến `NoteEntity` thành model phục vụ UI:

```kotlin
// com.example.notes.domain.Note.kt
package com.example.notes.domain

data class Note(
    val noteId: String,
    val title: String,
    val content: String,
    val pendingSync: Boolean,
    val localRevision: Long
)
```

```kotlin
// com.example.notes.data.RoomNotesRepository.kt
package com.example.notes.data

import com.example.notes.data.local.NoteDao
import com.example.notes.domain.Note
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class RoomNotesRepository(
    private val dao: NoteDao
) {
    fun observeForAccount(accountId: String): Flow<List<Note>> =
        dao.observeNotes(accountId).map { entities ->
            entities.map { entity ->
                Note(
                    noteId = entity.noteId,
                    title = entity.title,
                    content = entity.content,
                    pendingSync = entity.pendingSync,
                    localRevision = entity.localRevision
                )
            }
        }

    suspend fun rename(
        accountId: String,
        noteId: String,
        expectedRevision: Long,
        newTitle: String,
        nowMs: Long
    ): Boolean {
        require(accountId.isNotBlank())
        require(noteId.isNotBlank())
        return dao.renameIfRevisionMatches(
            accountId = accountId,
            noteId = noteId,
            expectedRevision = expectedRevision,
            newTitle = newTitle,
            nowMs = nowMs
        ) == 1
    }
}
```

**Câu hỏi quan trọng:** caller lấy `accountId` từ đâu? Trong ứng dụng thật, giá trị đó phải đến từ một **session/account provider đã được xác thực**. Nếu deep link có `noteId`, route chỉ truyền `noteId`; không cho phép deep link tự chỉ định account khác bằng cách điền `accountId` tùy ý rồi dùng trực tiếp vào DAO.

Có thể chọn hai cách truyền phạm vi tài khoản:

1. **Dependency theo phiên:** tạo một repository/session container dành cho tài khoản hiện hành, với accountId cố định. Khi đăng xuất/đổi tài khoản, hủy scope cũ và tạo scope mới. Điều này làm khó gọi nhầm tài khoản hơn.
2. **Tham số rõ ràng:** repository dùng các hàm `observeForAccount(accountId)`/`rename(accountId, noteId, ...)` như ví dụ; caller chỉ lấy ID từ `SessionStore` được tin cậy. Khi nhiều tài khoản cùng đăng nhập trong các task khác nhau, cần quản lý session context của từng task, không dựa vào một biến global dễ đổi bất ngờ.

Trong cả hai cách, các thao tác mạng cần **backend authorization** độc lập. Room không thể kiểm soát việc client bị sửa đổi hoặc người dùng có quyền trên server hay không.

## 7. Đổi tài khoản: tránh giữ Flow/UI của account cũ

ViewModel thường thu thập `Flow` từ Room rồi đưa ra `StateFlow` cho Compose. Nếu ViewModel được giữ sau khi tài khoản thay đổi nhưng vẫn quan sát `observeNotes("acct-A")`, màn hình của B có thể tiếp tục hiển thị dữ liệu A. Cần **hủy luồng cũ và chọn luồng mới theo phiên**.

Một ví dụ với `flatMapLatest`:

```kotlin
// com.example.notes.ui.NotesViewModel.kt
package com.example.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.data.RoomNotesRepository
import com.example.notes.domain.Note
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn

interface ActiveAccountStore {
    // null có nghĩa đã đăng xuất.
    val activeAccountId: Flow<String?>
}

sealed interface NotesUiState {
    data object SignedOut : NotesUiState
    data class Loading(val accountId: String) : NotesUiState
    data class Ready(
        val accountId: String,
        val notes: List<Note>
    ) : NotesUiState
}

@OptIn(ExperimentalCoroutinesApi::class)
class NotesViewModel(
    session: ActiveAccountStore,
    repository: RoomNotesRepository
) : ViewModel() {
    val uiState = session.activeAccountId
        .flatMapLatest { accountId ->
            if (accountId == null) {
                flowOf(NotesUiState.SignedOut)
            } else {
                repository.observeForAccount(accountId)
                    .map<List<Note>, NotesUiState> { notes ->
                        NotesUiState.Ready(accountId, notes)
                    }
                    .onStart {
                        emit(NotesUiState.Loading(accountId))
                    }
            }
        }
        .stateIn(
            viewModelScope,
            SharingStarted.WhileSubscribed(5_000),
            NotesUiState.SignedOut
        )
}
```

Ở mỗi giá trị `activeAccountId` mới, `flatMapLatest` hủy việc thu thập luồng Room của tài khoản trước và chuyển sang luồng của tài khoản hiện tại. `Loading(accountId)` phân biệt một phiên đang đổi với dữ liệu Ready có accountId cũ. Nhưng **một `StateFlow` có thể tạm giữ giá trị cuối cho tới khi luồng mới phát**, nên trong màn hình chứa dữ liệu nhạy cảm, UI cần **đối chiếu `state.accountId` với phiên hiện hành** hoặc xóa scope state/owner ngay khi logout, tránh một khung hình hiển thị dữ liệu A trong phiên B.

### 7.1. Compose chỉ hiển thị trạng thái thuộc đúng tài khoản

Một component nhận `NotesUiState` mà không trực tiếp query Room:

```kotlin
// com.example.notes.ui.NotesScreen.kt
package com.example.notes.ui

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier

@Composable
fun NotesScreen(
    state: NotesUiState,
    activeAccountId: String?
) {
    when {
        activeAccountId == null ->
            Text("Hãy đăng nhập để xem ghi chú")

        state is NotesUiState.Loading &&
            state.accountId == activeAccountId ->
            CircularProgressIndicator()

        state is NotesUiState.Ready &&
            state.accountId == activeAccountId -> {
            LazyColumn(modifier = Modifier.fillMaxSize()) {
                items(
                    items = state.notes,
                    key = { note -> note.noteId }
                ) { note ->
                    Text(note.title)
                }
            }
        }

        else -> Text("Đang chuyển tài khoản")
    }
}
```

`activeAccountId` trong component phải đến từ **cùng nguồn session** đã được tin cậy; nếu session chưa xác định sau process recreation, hãy coi là chưa có quyền hiển thị nội dung cho tới khi được xác nhận. Key `noteId` trong danh sách là đủ khi đang hiển thị **chỉ một account**; nếu UI có thể đồng thời trộn ghi chú của nhiều account, key phải bao gồm cả hai thành phần để tránh va chạm.

**Không đồng nhất lọc UI với bảo mật lưu trữ:** kể cả khi `NotesScreen` không hiển thị A, bản ghi A có thể vẫn nằm trong Room, backup, ảnh chụp hoặc một Flow khác. Chính sách logout, bảo mật dữ liệu trên thiết bị và xác thực backend vẫn là trách nhiệm riêng.

### 7.2. Một ghi chú có cùng noteId ở hai tài khoản

Giả sử A và B đều có `n-42`. Nếu URL chỉ mang `/note/n-42`, khi mở bằng A sẽ tra cứu khóa `(acct-A,n-42)`, còn khi mở bằng B sẽ tra cứu `(acct-B,n-42)`. Đây là hành vi hợp lý **nếu route được định nghĩa theo tài khoản hiện hành**. Với đường link chia sẻ công khai, backend có thể cần một **định danh tài nguyên toàn cục hoặc token chia sẻ riêng**, vì noteId chỉ duy nhất trong phạm vi account không xác định được tài nguyên của người gửi. Không tự thêm accountId từ URL rồi bỏ qua kiểm tra quyền.

## 8. Khóa ngoại ghép cho tệp đính kèm và quan hệ phụ thuộc

Ghi chú có thể có tệp đính kèm. Nếu bảng `attachments` chỉ chứa `noteId` và liên kết tới một cột `noteId` **không duy nhất toàn cục**, tệp đính kèm `n-42` có thể bị gắn nhầm vào ghi chú của tài khoản khác. Quan hệ phải dùng **cả accountId và noteId**:

```kotlin
// com.example.notes.data.local.AttachmentEntity.kt
package com.example.notes.data.local

import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index

@Entity(
    tableName = "attachments",
    primaryKeys = ["accountId", "noteId", "attachmentId"],
    foreignKeys = [
        ForeignKey(
            entity = NoteEntity::class,
            parentColumns = ["accountId", "noteId"],
            childColumns = ["accountId", "noteId"],
            onDelete = ForeignKey.CASCADE
        )
    ],
    indices = [Index(value = ["accountId", "noteId"])]
)
data class AttachmentEntity(
    val accountId: String,
    val noteId: String,
    val attachmentId: String,
    val uri: String
)
```

- Parent `notes` có **khóa chính ghép** đúng hai cột, nên có ràng buộc duy nhất thích hợp để tham chiếu.
- Child `attachments` chứa **cả hai cột**; `ForeignKey` yêu cầu cặp ở child phải tham chiếu một bản ghi parent hợp lệ, khi kiểm tra FK đang được bật.
- `onDelete = CASCADE` nghĩa là xóa **một ghi chú theo đúng cặp khóa** sẽ xóa tệp đính kèm thuộc ghi chú đó. Điều này phải phù hợp chính sách sản phẩm; không mặc định cascade khi cần giữ lịch sử hoặc outbox.
- Index child `(accountId, noteId)` giúp truy vấn/xóa liên kết theo cha hiệu quả và tránh cảnh báo hiệu năng khóa ngoại của Room.
- `uri` trong ví dụ chỉ là metadata tham chiếu; xóa hàng Room **không đồng nghĩa** xóa file vật lý hoặc tài nguyên cloud. Cần quy trình quản lý tệp riêng.

DAO cho tệp đính kèm:

```kotlin
// com.example.notes.data.local.AttachmentDao.kt
package com.example.notes.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface AttachmentDao {
    @Query("""
        SELECT * FROM attachments
        WHERE accountId = :accountId AND noteId = :noteId
        ORDER BY attachmentId
    """)
    fun observeForNote(
        accountId: String,
        noteId: String
    ): Flow<List<AttachmentEntity>>

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(attachment: AttachmentEntity)
}
```

### 8.1. JOIN cũng phải chứa cả hai thành phần

Một câu JOIN chỉ so sánh `noteId` có thể ghép nhầm dữ liệu:

```sql
-- SAI: hai tài khoản có thể cùng noteId.
SELECT n.title, a.attachmentId
FROM notes AS n
JOIN attachments AS a ON a.noteId = n.noteId;
```

Đúng hơn:

```sql
SELECT n.title, a.attachmentId
FROM notes AS n
JOIN attachments AS a
  ON a.accountId = n.accountId
 AND a.noteId = n.noteId
WHERE n.accountId = :accountId
  AND n.noteId = :noteId;
```

**Chú ý:** Room `@Relation` thường được diễn giải qua cột liên kết cụ thể trong một số API; khi quan hệ đòi **khóa ghép**, đừng mặc định chỉ chú thích `parentColumn = "noteId"` là đủ. Một `@Query` JOIN với cả hai cột là cách rõ ràng để bảo đảm đúng phạm vi.

## 9. Đồng bộ offline bằng WorkManager phải giữ đúng cặp khóa

Trong kiến trúc **offline-first**, người dùng có thể chỉnh sửa ghi chú khi mất mạng:

```text
Cửa sổ Compose A (account acct-A, note n-42)
                  │ yêu cầu lưu title
                  ▼
ViewModel → Repository → Room
                  │ UPDATE WHERE accountId='acct-A'
                  │          AND noteId='n-42'
                  │ pendingSync=1, localRevision tăng
                  ▼
Outbox hoặc Worker lập lịch đồng bộ
                  │ khi có kết nối / phiên phù hợp
                  ▼
Backend (xác thực + kiểm tra quyền tài khoản)
                  │
                  ├── thành công đúng revision
                  │      └── đánh dấu pendingSync=0 theo cả cặp khóa
                  └── lỗi mạng / 401 / 403 / xung đột
                         └── giữ trạng thái chờ hoặc lỗi thích hợp
```

Hai tài khoản có cùng `n-42` nhưng **không được đồng bộ nhầm**. Một worker không nên đọc:

```kotlin
// Anti-pattern: noteId không đủ xác định bản ghi cần sync.
// val note = dao.findByNoteIdOnly("n-42")
```

Thay vào đó, worker hoặc repository sync cần cặp `(accountId, noteId)` gắn với **đúng phiên và operation**:

```kotlin
// Mã nghiệp vụ minh họa, không phải toàn bộ CoroutineWorker.
suspend fun afterServerAccepted(
    dao: NoteDao,
    accountId: String,
    noteId: String,
    uploadedLocalRevision: Long
): Boolean {
    val changed = dao.markSyncedIfUnchanged(
        accountId = accountId,
        noteId = noteId,
        sentRevision = uploadedLocalRevision
    )
    return changed == 1
}
```

Nếu người dùng tiếp tục sửa từ revision 4 lên 5 **trong lúc request gửi revision 4 đang chạy**, thao tác `markSyncedIfUnchanged(..., sentRevision=4)` trả 0, giúp tránh đánh dấu revision 5 “đã đồng bộ” một cách sai lầm. Tuy nhiên, đây chỉ là kiểm tra trạng thái **cục bộ**; backend vẫn cần chính sách idempotency, phiên bản/ETag và xử lý xung đột.

### 9.1. Đổi tài khoản trong lúc worker chờ mạng

Giả sử WorkManager đã nhận công việc cho `(acct-A,n-42)`, sau đó người dùng đăng xuất A và đăng nhập B:

1. Không tự đổi yêu cầu của A thành `(acct-B,n-42)` chỉ vì một singleton `currentAccountId` hiện trả B.
2. Không gửi token của B để thực hiện thao tác lên bản ghi A; worker cần **kiểm tra phiên/ủy quyền phù hợp ở thời điểm chạy**, và chính sách an toàn khi A không còn đăng nhập.
3. Khi không có phiên hợp lệ cho A, có thể trì hoãn/cancel/đánh dấu cần đăng nhập lại theo yêu cầu sản phẩm. Không lặp vô hạn thao tác bị 403 như lỗi mất mạng tạm thời.
4. Dữ liệu offline của A chưa đồng bộ cần chính sách giữ/xóa rõ ràng khi logout; **không xóa âm thầm** chỉ vì màn hình đang hiển thị B.
5. Nếu dùng tên công việc unique, cần xét phạm vi tài khoản và operation để không nhầm việc của A với B. Ví dụ, tên mang `accountId` có thể hữu ích nội bộ nhưng cũng phải cân nhắc log/metadata; không đưa token bí mật vào tên.

**WorkManager lập lịch công việc bền vững**, không phải hệ thống phân quyền hoặc giao dịch phân tán. Khi ứng dụng bị thu hồi process, worker có thể chạy lại trong điều kiện hệ thống phù hợp; logic sync phải đọc trạng thái bền vững, không giữ tham chiếu Activity hoặc ViewModel cũ.

### 9.2. Outbox thay cho suy diễn từ một cờ pendingSync

`pendingSync` trong bài giúp thấy ý tưởng ở mức một ghi chú. Với ứng dụng có tạo, sửa, xóa, đính kèm và xung đột đồng bộ, một bảng **outbox** thường diễn đạt tốt hơn:

| accountId | operationId | noteId | operation | localRevision |
| --- | --- | --- | --- | ---: |
| `acct-A` | `op-01` | `n-42` | UPDATE_TITLE | 5 |
| `acct-B` | `op-02` | `n-42` | DELETE | 3 |

Outbox cần khóa/unique constraint phù hợp với **(accountId, operationId)**; liên kết tới ghi chú có thể dùng khóa ghép account/note nếu nghiệp vụ cho phép, nhưng với **thao tác xóa/tombstone** không nên tạo cascade làm xóa mất lịch sử công việc cần gửi. Ghi thay đổi ghi chú và bản ghi outbox trong **một Room transaction** để tránh ghi dữ liệu rồi quên lập lịch. Khi server xác nhận, đánh dấu chính operation đã được xử lý; không dùng `noteId` đơn lẻ để kết luận đã sync mọi thay đổi.

## 10. Migration từ khóa chính một cột sang khóa chính ghép

Nếu phiên bản cũ đã phát hành với:

```kotlin
@Entity(tableName = "notes")
data class OldNoteEntity(
    @PrimaryKey val noteId: String,
    val accountId: String,
    val title: String
)
```

thì chỉ sửa annotation thành `primaryKeys = ["accountId", "noteId"]` và tăng version **không tự biến đổi bảng SQLite đã lưu trên thiết bị**. SQLite thường cần **tạo bảng mới → sao chép có kiểm soát → thay bảng → tạo lại index/khóa ngoại** để thay đổi ràng buộc khóa chính.

### 10.1. Trường hợp có đủ dữ liệu accountId từ schema cũ

Giả sử **bảng cũ đã có sẵn** đủ các cột `accountId, noteId, title, content, updatedAtMs, pendingSync, localRevision`, chỉ khác khóa chính. SQL minh họa cho một bước migration:

```sql
-- Đoạn minh họa phần thay bảng trong một migration transaction.
-- Không chạy nguyên xi nếu bảng cũ/quan hệ FK không giống giả định.

CREATE TABLE notes_new (
    accountId TEXT NOT NULL,
    noteId TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    updatedAtMs INTEGER NOT NULL,
    pendingSync INTEGER NOT NULL,
    localRevision INTEGER NOT NULL,
    PRIMARY KEY (accountId, noteId)
);

INSERT INTO notes_new (
    accountId, noteId, title, content,
    updatedAtMs, pendingSync, localRevision
)
SELECT
    accountId, noteId, title, content,
    updatedAtMs, pendingSync, localRevision
FROM notes;

DROP TABLE notes;
ALTER TABLE notes_new RENAME TO notes;

CREATE INDEX index_notes_accountId_updatedAtMs_noteId
ON notes (accountId, updatedAtMs, noteId);
```

**Quan trọng:** đoạn SQL trên không phải migration hoàn chỉnh cho **mọi database**. Nếu bảng con có foreign key trỏ vào `notes`, phải lập kế hoạch rebuild/relink các bảng con và xử lý khóa ngoại, thứ tự thao tác, trigger, unique constraints trong transaction migration. Phải kiểm tra schema Room kỳ vọng sau migration; không chạy `DROP TABLE notes` tùy tiện trên dữ liệu thật.

### 10.2. Nếu dữ liệu cũ không có accountId đáng tin cậy?

Nếu schema cũ chỉ lưu `noteId` mà **không thể biết ghi chú thuộc tài khoản nào**, không được gán tất cả cho tài khoản **đang đăng nhập tại thời điểm nâng cấp** vì có thể làm lộ dữ liệu của người khác. Các phương án cần quyết định dựa trên dữ liệu và sản phẩm:

- Truy hồi account owner từ một nguồn cục bộ **đáng tin cậy và có bằng chứng** (nếu tồn tại).
- Đối với **cache thuần** có thể tải lại an toàn, xóa riêng cache bị thiếu namespace và tải lại theo phiên đã xác thực.
- Đối với ghi chú/bản nháp **chỉ có trên thiết bị, chưa đồng bộ**, cần phương án bảo toàn hoặc yêu cầu người dùng xử lý; không xóa tự động khi không biết owner.
- Nếu không thể phân loại an toàn, dừng migration/tính năng phù hợp và báo yêu cầu chuyển đổi dữ liệu thay vì suy đoán quyền sở hữu.

### 10.3. Checklist trước khi phát hành migration

1. Xác định schema **cũ thực tế** từ bản phát hành tương ứng; không chỉ nhìn class Entity hiện tại.
2. Viết migration đúng API Room đang dùng và tăng `@Database(version = ...)`.
3. Chạy test từ database v1 có dữ liệu A, B (nếu schema cũ hỗ trợ) sang v2, kiểm tra dữ liệu vẫn nguyên vẹn.
4. Kiểm tra foreign key, index, `NULL/NOT NULL`, bảng attachment/outbox và các trigger liên quan.
5. Kiểm tra bảng ghi chú chưa đồng bộ, tệp đính kèm cục bộ và backup sau migration.
6. Không sử dụng `fallbackToDestructiveMigration()` như phương án sửa nhanh cho dữ liệu người dùng quan trọng.

## 11. Index, thứ tự sắp xếp và tính đúng của ID

Khóa chính ghép thường tạo index duy nhất theo thứ tự `(accountId, noteId)`. Nó tốt cho:

```sql
SELECT * FROM notes
WHERE accountId = 'acct-A' AND noteId = 'n-42';
```

và cũng có thể hỗ trợ tìm tất cả ghi chú thuộc `acct-A` qua tiền tố accountId. Tuy nhiên, nếu UI thường hiển thị **mới cập nhật trước**, một index có `updatedAtMs` có thể giảm chi phí sắp xếp:

```sql
SELECT * FROM notes
WHERE accountId = 'acct-A'
ORDER BY updatedAtMs DESC, noteId DESC;
```

Index bổ sung trong `@Entity` gồm `(accountId, updatedAtMs, noteId)`; SQLite có thể quét theo chiều ngược phù hợp khi các khóa thứ tự đều giảm. Hãy đo query plan và số lượng bản ghi thực tế trước khi thêm quá nhiều index vì index làm tăng chi phí ghi và dung lượng database.

**Thứ tự tổng quát:** `updatedAtMs` có thể giống nhau, nên `noteId` làm khóa phá hòa trong **cùng account**. Nếu app phân trang theo cursor `(updatedAtMs, noteId)`, chú ý `updatedAtMs` thay đổi khi người dùng sửa note nên mục có thể nhảy vị trí giữa các trang; khóa phụ giải quyết hòa nhưng **không đóng băng thứ tự giữa các thời điểm**. Cần refresh hoặc snapshot nếu nghiệp vụ yêu cầu duyệt không trùng/thiếu trong lúc dữ liệu đổi.

### 11.1. Chính xác về namespace, kiểu và phép so sánh

| Thiết kế | Rủi ro nếu không nhất quán | Quy tắc |
| --- | --- | --- |
| `accountId` có thể đến từ nhiều identity provider. | Hai provider cấp cùng chuỗi ID nhưng khác người. | Dùng định danh đã được namespace hóa/issuer+subject theo hệ thống. |
| `noteId` lấy từ server hoặc UUID client. | Trùng giữa tài khoản/thiết bị hoặc dùng sai kiểu. | Xác định tính duy nhất **trong từng account**, hợp đồng cấp ID và merge khi sync. |
| `accountId`/`noteId` có thể là chuỗi rỗng. | SQLite chấp nhận giá trị không-null nhưng vô nghĩa. | Validate trước insert; quy định format/độ dài phù hợp. |
| Phân biệt chữ hoa/thường. | Client/backend coi `A` và `a` khác nhau trong khi kỳ vọng như nhau. | Quy định canonical ID và collation nhất quán, không tùy tiện lowercase token opaque. |
| Sửa `accountId` của một note đã có. | Đổi identity của bản ghi, có thể ảnh hưởng khóa ngoại. | Xem chuyển account là nghiệp vụ chuyển quyền riêng, không update khóa bừa bãi. |
| Dùng tự tăng ID SQLite làm noteId của backend. | ID cục bộ không có nghĩa toàn cục và khó sync. | Tách local surrogate key (nếu cần) khỏi server ID; vẫn có UNIQUE(accountId, noteId). |

### 11.2. Khi nào nên dùng surrogate primary key?

Khóa chính ghép không phải đáp án bắt buộc cho mọi bảng. Nếu ứng dụng cần row ID cục bộ phục vụ adapter, join phức tạp hoặc nhiều quan hệ, có thể chọn:

```kotlin
@Entity(
    tableName = "notes_with_local_id",
    indices = [
        Index(value = ["accountId", "noteId"], unique = true)
    ]
)
data class NoteWithLocalId(
    @PrimaryKey(autoGenerate = true) val localId: Long = 0,
    val accountId: String,
    val noteId: String,
    val title: String
)
```

Trường hợp này **không phải khóa chính ghép** nữa: khóa chính là `localId`, còn `UNIQUE(accountId,noteId)` bảo vệ tính duy nhất nghiệp vụ. Khi tạo khóa ngoại, phải quyết định rõ child tham chiếu `localId` hay cặp khóa unique; không được viết DAO bỏ accountId chỉ vì có localId. Bài học đang tập trung vào lựa chọn **khóa chính ghép**, nhưng hiểu lựa chọn thay thế giúp đánh giá kiến trúc khi dữ liệu lớn và nhiều quan hệ.

Đoạn `NoteWithLocalId` là ví dụ **độc lập**, cần các import Room `Entity`, `Index` và `PrimaryKey` thích hợp; không khai báo nó cùng một bảng `notes` hiện có trong dự án mẫu. Các điều chỉnh schema thực tế phải đi kèm migration.

## 12. Kiểm thử Room thật: hai tài khoản dùng chung noteId

Để biết khóa chính và câu SQL thực sự chạy đúng, cần **instrumented test** trên thiết bị/emulator hoặc môi trường hỗ trợ Room phù hợp. Dùng Room in-memory để không chạm database thật của người dùng; mỗi test tạo dữ liệu riêng rồi đóng database.

### 12.1. Tình huống cần chứng minh

| Bước | Tác vụ | Trạng thái mong đợi |
| --- | --- | --- |
| 1 | Insert `(acct-A,n-42)`, title “A”. | Thành công. |
| 2 | Insert `(acct-B,n-42)`, title “B”. | Thành công vì **cặp khóa khác**. |
| 3 | Đọc `findNote("acct-A","n-42")`. | Chỉ trả bản ghi A. |
| 4 | Đọc `findNote("acct-B","n-42")`. | Chỉ trả bản ghi B. |
| 5 | Sửa title A với `expectedRevision=0`. | 1 hàng cập nhật; A tăng revision và pendingSync. |
| 6 | Kiểm tra lại B. | Title và revision của B **không đổi**. |
| 7 | Sửa A lần nữa nhưng dùng revision cũ 0. | 0 hàng cập nhật, không ghi đè. |
| 8 | Xóa `(acct-A,n-42)`. | B vẫn còn nguyên. |

### 12.2. Instrumented test với Room in-memory

```kotlin
// src/androidTest/.../CompositeNoteKeyTest.kt
package com.example.notes.data.local

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class CompositeNoteKeyTest {
    private lateinit var db: NotesDatabase
    private lateinit var dao: NoteDao

    @Before
    fun setUp() {
        val context = ApplicationProvider
            .getApplicationContext<Context>()
        db = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()
        dao = db.noteDao()
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun sameNoteIdInTwoAccountsStaysIndependent() = runTest {
        dao.insertNew(
            NoteEntity(
                accountId = "acct-A",
                noteId = "n-42",
                title = "A",
                content = "Nội dung A",
                updatedAtMs = 1000L
            )
        )
        dao.insertNew(
            NoteEntity(
                accountId = "acct-B",
                noteId = "n-42",
                title = "B",
                content = "Nội dung B",
                updatedAtMs = 1000L
            )
        )

        assertEquals("A", dao.findNote("acct-A", "n-42")?.title)
        assertEquals("B", dao.findNote("acct-B", "n-42")?.title)
        assertEquals(1, dao.observeNotes("acct-A").first().size)
        assertEquals(1, dao.observeNotes("acct-B").first().size)

        val updated = dao.renameIfRevisionMatches(
            accountId = "acct-A",
            noteId = "n-42",
            expectedRevision = 0L,
            newTitle = "A đã sửa",
            nowMs = 2000L
        )
        assertEquals(1, updated)
        assertEquals(
            "A đã sửa",
            dao.findNote("acct-A", "n-42")?.title
        )
        assertEquals(
            1L,
            dao.findNote("acct-A", "n-42")?.localRevision
        )
        assertEquals(
            true,
            dao.findNote("acct-A", "n-42")?.pendingSync
        )
        assertEquals("B", dao.findNote("acct-B", "n-42")?.title)
        assertEquals(
            0L,
            dao.findNote("acct-B", "n-42")?.localRevision
        )

        val staleUpdate = dao.renameIfRevisionMatches(
            "acct-A", "n-42", 0L, "Ghi đè lỗi", 3000L
        )
        assertEquals(0, staleUpdate)
        assertEquals(
            "A đã sửa",
            dao.findNote("acct-A", "n-42")?.title
        )

        assertEquals(1, dao.deleteNote("acct-A", "n-42"))
        assertNull(dao.findNote("acct-A", "n-42"))
        assertNotNull(dao.findNote("acct-B", "n-42"))
        assertEquals("B", dao.findNote("acct-B", "n-42")?.title)
    }

    @Test
    fun attachmentsFollowAccountAndNoteTogether() = runTest {
        dao.insertNew(
            NoteEntity(
                "acct-A", "n-42",
                title = "Ghi chú A",
                content = "",
                updatedAtMs = 1000L
            )
        )
        db.attachmentDao().insert(
            AttachmentEntity(
                accountId = "acct-A",
                noteId = "n-42",
                attachmentId = "file-1",
                uri = "content://example/file-1"
            )
        )

        val attachmentsA = db.attachmentDao()
            .observeForNote("acct-A", "n-42").first()
        val attachmentsB = db.attachmentDao()
            .observeForNote("acct-B", "n-42").first()

        assertEquals(listOf("file-1"), attachmentsA.map {
            it.attachmentId
        })
        assertEquals(0, attachmentsB.size)

        dao.deleteNote("acct-A", "n-42")
        assertEquals(
            0,
            db.attachmentDao()
                .observeForNote("acct-A", "n-42")
                .first().size
        )
    }
}
```

**Phạm vi kiểm chứng:** test này thực sự chạy với schema SQLite/Room, kiểm tra cặp khóa, DAO, update có điều kiện và cascade đính kèm. Nó **không chứng minh** REST API backend của A từ chối B, không kiểm tra migration từ dữ liệu bản cũ và không mô phỏng đầy đủ hai tài khoản đổi phiên trong UI. Các bài test riêng phải bao phủ những ranh giới đó.

Với `kotlinx-coroutines-test`, nếu test dùng `runTest` và truy vấn Room có dispatcher riêng, cần cấu hình thư viện test tương thích, tránh dùng `Thread.sleep` để “đợi Room xong”. `Flow.first()` chỉ lấy giá trị đầu từ DAO rồi kết thúc, thích hợp kiểm tra kết quả sau khi commit. Nếu cần kiểm tra **từng lần phát Flow**, hãy thiết lập collector/TestDispatcher thích hợp và chờ những sự kiện có kiểm soát.

### 12.3. Những test bổ sung nên viết

1. Thêm một bản ghi `(acct-A,n-42)` lần thứ hai bằng `insertNew`: mong đợi **conflict ở đúng cặp khóa**, không âm thầm ghi đè.
2. Dùng `findNote("acct-C","n-42")`: phải trả null dù A và B có ghi chú ID đó.
3. Xóa `(acct-C,n-42)`: số hàng bị xóa là 0; không ảnh hưởng A/B.
4. Gọi `pendingForAccount("acct-B")` khi chỉ A có ghi chú pending: B nhận danh sách rỗng.
5. Gọi `markSyncedIfUnchanged` với revision cũ khi người dùng đã sửa tiếp: kết quả 0, pendingSync giữ true.
6. Thử insert attachment cho `(acct-B,n-42)` khi B **chưa có parent**: foreign key phải từ chối nếu kiểm tra FK được bật.
7. Khôi phục database từ schema cũ bằng công cụ migration test của Room: kiểm tra dữ liệu, index, foreign key và bảng outbox còn nguyên.

## 13. Ma trận kiểm tra end-to-end: UI, Room, tài khoản và mạng

| Tình huống | Bằng chứng cần ghi | Kết quả bắt buộc |
| --- | --- | --- |
| Cùng noteId ở hai account | Database có hai hàng với hai accountId. | Không va khóa, không dùng lẫn title. |
| Truy vấn chi tiết ở A | Log/DAO request có `acct-A,n-42`. | Không hiển thị ghi chú B. |
| Đổi từ A sang B | State/Flow chuyển theo session, UI đối chiếu account ID. | Không thoáng hiển thị cache A khi B đã được chọn. |
| Hai Activity mở cùng ghi chú của A | Hai ViewModel riêng có cùng cặp khóa. | Dữ liệu commit chia sẻ qua Room, draft theo cửa sổ. |
| Sửa với revision cũ | DAO trả 0 row. | Cảnh báo xung đột; không ghi đè. |
| Thêm attachment A | Foreign key chứa cả account và note. | Không xuất hiện trên ghi chú B có cùng noteId. |
| Xóa ghi chú A có attachment | FK CASCADE đúng cặp khóa. | Không xóa attachment của B. |
| Đồng bộ khi offline | Room pending/outbox của account A. | WorkManager chỉ gửi operation thuộc A khi có phiên phù hợp. |
| Đổi account lúc worker đang chạy | Worker input/phiên/backend response. | Không dùng token B để gửi dữ liệu A. |
| API trả 403/401 | Server trả lỗi tương ứng, client xử lý an toàn. | Không lấy Room A để hiển thị cho B trái quyền. |
| Mất mạng | Repository/worker báo lỗi tạm thời. | Không tự xóa ghi chú hoặc xác nhận “đã đồng bộ”. |
| Migration v1→v2 | Schema cũ có dữ liệu đa account/pending. | Không mất dữ liệu do rebuild PK/FK, hoặc có chính sách rõ khi không thể gán owner. |
| Xoay màn hình/process death | ViewModel re-create, Room vẫn bền. | Tải lại đúng cặp khóa theo session, không giữ account cũ. |

**Quan trọng về bảo mật:** Room composite key chỉ giúp phân vùng và tính nhất quán cục bộ; backend vẫn phải kiểm tra quyền đọc/ghi **mỗi yêu cầu**. Một client đã bị chỉnh sửa có thể gọi DAO hoặc gửi HTTP trực tiếp; không xem UI filter/khóa DB như cơ chế thay thế authorization.

## 14. Các lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Hướng khắc phục |
| --- | --- | --- |
| `@PrimaryKey val noteId` nhưng accountId là cột thường. | Cùng noteId ở hai tài khoản va khóa hoặc ghi đè. | `primaryKeys = ["accountId","noteId"]`. |
| Khai báo PK ghép nhưng DAO `WHERE noteId=:id`. | Đọc/xóa/sửa dữ liệu nhiều account cùng lúc. | Bắt buộc lọc đủ hai thành phần. |
| Dùng accountId lấy từ deep link thay vì phiên. | Dễ truy vấn sai phạm vi, rò dữ liệu. | Lấy account scope từ hệ thống xác thực; backend tự ủy quyền. |
| Dùng email làm khóa. | Đổi email dẫn đến sai owner/khó migration. | Stable ID được namespace hóa. |
| Gắn attachment chỉ theo noteId. | Tệp của account A nối nhầm sang B. | Foreign key và JOIN dùng cả accountId, noteId. |
| Dùng `REPLACE` để hòa giải mọi conflict. | Có thể xóa/reinsert, mất local pending hoặc ảnh hưởng FK. | Chọn conflict policy rõ, versioned merge. |
| Upsert snapshot server cũ lên ghi chú đang sửa offline. | Ghi đè title/pendingSync mới. | Tách remote snapshot, local revision, outbox và quy tắc merge. |
| Bật filter UI nhưng `StateFlow` còn dữ liệu account cũ. | Rò dữ liệu khi switch account. | Cancel flow cũ, reset scope, gate theo current account. |
| Tạo Room database trong Composable. | Tốn tài nguyên, vòng đời sai. | Khởi tạo ở app container/DI scope. |
| WorkManager chỉ mang noteId trong InputData. | Worker có thể chọn nhầm account. | Lưu operation/account scope bền, kiểm tra auth khi chạy. |
| Gửi token B cho bản ghi pending của A. | Sync trái quyền, lỗi bảo mật. | Worker gắn account/phiên thích hợp và xử lý đổi tài khoản. |
| Xóa tất cả khi logout bất kể pendingSync. | Mất ghi chú chưa từng gửi lên server. | Chính sách bảo toàn/xóa có thông tin rõ ràng. |
| Thay PK bằng annotation, không có migration. | Database cũ không phù hợp schema, có thể crash/mất dữ liệu. | Migration test và schema version. |
| Dùng `fallbackToDestructiveMigration` trong production note store. | Có thể xóa ghi chú người dùng. | Viết migration, đánh giá dữ liệu không thể phục hồi. |
| Cho rằng composite key là kiểm tra quyền đọc. | Backend vẫn có thể trả dữ liệu trái phép. | Server-side authentication/authorization mỗi request. |

## 15. Bài thực hành: cùng noteId nhưng không cùng dữ liệu

**Đề bài.** Ứng dụng Android Kotlin/Compose dùng Room để lưu ghi chú offline và WorkManager để đồng bộ nền. Hai tài khoản có các ghi chú sau:

| accountId | noteId | title | localRevision | pendingSync |
| --- | --- | --- | ---: | --- |
| `acct-A` | `n-42` | Kế hoạch của A | 0 | false |
| `acct-A` | `n-99` | Danh sách A | 0 | false |
| `acct-B` | `n-42` | Kế hoạch của B | 0 | false |

**Các nhiệm vụ:**

1. Viết `NoteEntity` dùng `primaryKeys = ["accountId","noteId"]` và giải thích vì sao cả `(acct-A,n-42)` lẫn `(acct-B,n-42)` đều được insert, còn bản sao thứ hai của `(acct-A,n-42)` bị từ chối theo chiến lược ABORT.
2. Viết DAO để đọc chi tiết, quan sát danh sách, sửa tiêu đề và xóa đúng một bản ghi. Với mỗi SQL, kiểm tra điều kiện `WHERE` phải chứa gì.
3. Trong một ca độc lập, A sửa `n-42` thành “Bản nháp A” bằng `expectedRevision=0`; mô tả title/revision/pendingSync của A và chứng minh B không đổi.
4. Trong một ca khác, A đã lên revision 1, nhưng cửa sổ thứ hai của A cố lưu bằng expectedRevision 0. Dự đoán số hàng được sửa và cách UI xử lý.
5. Tạo `AttachmentEntity` cho file `file-1` của `(acct-A,n-42)`. Khai báo composite foreign key và viết JOIN trả attachment theo đúng cặp; giải thích vì sao JOIN chỉ theo noteId là sai.
6. Chuyển phiên từ A sang B khi một `Flow` cũ vẫn đang được thu thập. Đề xuất thay đổi ViewModel/Compose để không rò dữ liệu A trong B.
7. Một Worker chuẩn bị đồng bộ `(acct-A,n-42)` revision 1 thì người dùng sửa lên revision 2. Sau khi server xác nhận revision 1, vì sao `markSyncedIfUnchanged` phải dùng `sentRevision=1` và dự kiến trả gì?
8. Nếu schema bản phát hành cũ dùng khóa chính chỉ `noteId`, lập kế hoạch migration. Nêu cách xử lý riêng khi dữ liệu cũ **không có accountId đáng tin cậy**.
9. Viết một instrumented test Room in-memory chứng minh ba hàng đầu bài tồn tại đúng, truy vấn theo accountId không trộn dữ liệu, và xóa ghi chú của A không xóa ghi chú của B.

### Gợi ý tự đối chiếu

| Câu hỏi | Kết quả mong đợi |
| --- | --- |
| Ba hàng ban đầu | Cả ba hợp lệ; cặp `(acct-A,n-42)` và `(acct-B,n-42)` là **hai khóa khác**. |
| Insert trùng cùng cặp | ABORT làm lệnh insert thất bại; không thay bản ghi cũ. |
| Đọc A/n-42 | Chỉ trả “Kế hoạch của A”, không phải của B. |
| Sửa lần đầu theo revision 0 | A trở thành title mới, `localRevision=1` và `pendingSync=true`; B không đổi. |
| Sửa A lần nữa bằng revision 0 | Cập nhật 0 hàng; cần đọc lại/version conflict. |
| Foreign key attachment | Phải chứa `(accountId,noteId)` ở parent/child; chỉ JOIN noteId dễ trộn A/B. |
| Switch A → B | Hủy flow/scope A, chọn flow B, chỉ render state có accountId khớp phiên. |
| Worker gửi revision 1 khi local đã là 2 | `markSyncedIfUnchanged(...,1)` trả 0; ghi chú vẫn pending. |
| Migration thiếu accountId tin cậy | Không gán nhầm cho account hiện tại; bảo toàn dữ liệu pending hoặc có chính sách an toàn. |
| Giới hạn của Room PK | Không thay thế xác thực/phân quyền server, không tự giải quyết xung đột đồng bộ giữa thiết bị. |

**Kết luận:** nếu `noteId` chỉ duy nhất trong phạm vi tài khoản, khóa chính Room đúng cho ghi chú là **cặp `(accountId, noteId)`**. Nhưng khai báo `@Entity(primaryKeys = ...)` mới là bước đầu: DAO, JOIN, foreign key, repository, ViewModel khi đổi phiên, WorkManager khi offline và migration đều phải giữ cùng phạm vi dữ liệu. Kết hợp test Room thật với kiểm tra quyền backend giúp ứng dụng Android hỗ trợ nhiều tài khoản mà không va khóa, không ghi đè nhầm và không lộ ghi chú của người dùng khác.
